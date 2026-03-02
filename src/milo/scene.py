import asyncio
import os
import pathlib
import pprint
import random
from time import time

from hikari import IncomingWebhook

from milo.ai import client
from milo.db import Character

SYSTEM_PROMPT_PATH = pathlib.Path(os.environ["PROMPT_SYSTEM_PATH"])
TURN_PROMPT_PATH = pathlib.Path(os.environ["PROMPT_TURN_PATH"])

MAX_SCENE_AGENTS = int(os.getenv("SCENE_MAX_AGENTS", 5))
MAX_SCENE_MESSAGE_HISTORY = int(os.getenv("SCENE_MAX_MESSAGE_HISTORY", 30))


class Scene:
    def __init__(
        self,
        channel_webhook: IncomingWebhook,
        scenario: str,
        max_agents: int = 1,
    ) -> None:
        self.channel_webhook = channel_webhook
        self.scenario = scenario
        self.characters = []
        self.max_agents = min(max_agents, MAX_SCENE_AGENTS)
        self.message_history = []
        self.available_character_names = {}
        self.available_character_avatars = {}
        self._agents = []
        self.paused = False

    def add_character(self, character_label: str):
        character = Character.get(label=character_label)
        self.characters.append(character_label)
        self.available_character_names[character_label] = character.all_names()
        self.available_character_avatars[character_label] = character.all_avatars()

    def add_agent(self, character_label: str):
        if character_label not in self.characters:
            raise ValueError(
                f"Character template with label '{character_label}' is not part of the scene."
            )
        if len(self.available_character_names[character_label]) == 0:
            raise ValueError(
                f"Character template with label '{character_label}' doesn't have any available character names to assign to the agent."
            )

        # Pick random character name and remove from available pool.
        character_name = random.choice(self.available_character_names[character_label])
        self.available_character_names[character_label].remove(character_name)

        # Pick random character avatar (if any) and remove from available pool.
        character_avatar = ""
        if len(self.available_character_avatars[character_label]) > 0:
            character_avatar = random.choice(
                self.available_character_avatars[character_label]
            )
            self.available_character_avatars[character_label].remove(character_avatar)

        agent = SceneAgent(self, character_label, character_name, character_avatar)
        self._agents.append(agent)
        return agent

    def add_message_to_history(self, name: str, message: str):
        self.message_history.append(f"{name}: {message}")
        if len(self.message_history) > MAX_SCENE_MESSAGE_HISTORY:
            self.message_history.pop(0)

    def generate_characters_prompt(self, exclude_character: str | None = None) -> str:
        characters_prompt = ""
        for agent in self._agents:
            if (
                agent.character_name is None
                or agent.character_name == exclude_character
            ):
                continue
            character = agent.get_character()
            characters_prompt += f"Name: {agent.character_name}\nPersonality: {character.personality}\n\n"
        return characters_prompt

    def generate_history_prompt(self) -> str:
        return "\n".join(self.message_history)

    def can_process(self) -> bool:
        has_active_agents = len(self._agents) > 0
        return has_active_agents and not self.paused


class SceneAgent:
    def __init__(
        self,
        scene: Scene,
        character_label: str,
        character_name: str,
        character_avatar: str = "",
    ) -> None:
        self.scene = scene
        self.character_label = character_label
        self.character_name = character_name
        self.character_avatar = character_avatar
        self.processing = False
        self.next_process_time = 0

    def get_character(self) -> Character:
        character = Character.get(label=self.character_label)
        return character

    def generate_system_prompt(self) -> str:
        # Get current character information (and initialize character name if not already set).
        character = self.get_character()
        character_prompt = (
            f"Name: {self.character_name}\nPersonality: {character.personality}\n"
        )

        # Get current scene information.
        scene_prompt = self.scene.scenario

        # Get information regarding other characters in the current scene.
        other_characters_prompt = self.scene.generate_characters_prompt(
            exclude_character=self.character_name  # type: ignore
        )

        # Get the scene's message history.
        scene_history_prompt = self.scene.generate_history_prompt()

        system_prompt = SYSTEM_PROMPT_PATH.read_text().format(
            character=character_prompt,
            scene=scene_prompt,
            other_characters=other_characters_prompt,
            scene_history=scene_history_prompt,
        )
        return system_prompt

    def generate_continue_prompt(self) -> str:
        continue_prompt = TURN_PROMPT_PATH.read_text()
        return continue_prompt

    def can_process(self) -> bool:
        # Do not process if the current scene is paused.
        if self.scene.paused:
            return False

        # Do not process if currently already processing to prevent multiple concurrent executions.
        if self.processing:
            return False

        # Do not process if current time is before the next allowed process time (if set) to prevent
        # processing too frequently.
        if time() < self.next_process_time:
            return False

        return True

    async def process(self, delay: float = 0):
        # Do not process if currently already processing to prevent multiple concurrent executions.
        if self.processing:
            return
        self.processing = True

        # Wait a random short delay before processing to add some variability to the timing of agent responses.
        await asyncio.sleep(delay)

        # Process the agent's turn.
        completion = await client.chat.completions.create(
            model=os.environ["OPENAI_MODEL"],
            messages=[
                {"role": "system", "content": self.generate_system_prompt()},
                {"role": "user", "content": self.generate_continue_prompt()},
            ],
        )
        response = completion.choices[0].message.content
        if response is not None:
            response = response.strip()
            self.scene.add_message_to_history(self.character_name, response)  # type: ignore
            await self.scene.channel_webhook.execute(
                content=response,
                username=self.character_name,
                avatar_url=self.character_avatar,
            )  # type: ignore

        # Add random delay to next processing time.
        self.next_process_time = time() + random.uniform(1, 10)

        # Release currently processing flag.
        self.processing = False


current_scene: Scene | None = None
