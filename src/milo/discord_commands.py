import asyncio
import os
import random

import hikari
import lightbulb

from milo.db import ChannelWebhook, Character
from milo.discord import bot
from milo.scene import Scene, current_scene

# Register commands framework.
client = lightbulb.client_from_app(bot)
bot.subscribe(hikari.StartingEvent, client.start)

# Initialize command groups.
rpx_group = lightbulb.Group("rpx", "Manage characters and scenes with Milo")
rpx_character_group = rpx_group.subgroup("character", "Manage characters with Milo")
rpx_character_avatar_group = rpx_group.subgroup(
    "avatar", "Manage character avatars with Milo"
)
rpx_scene_group = rpx_group.subgroup("scene", "Manage scenes with Milo")


def register_commands() -> None:
    guild_ids = [
        int(guild_id)
        for guild_id in (os.getenv("DISCORD_BOT_GUILD_IDS") or "").split(",")
        if guild_id
    ]
    client.register(rpx_group, guilds=guild_ids)


@rpx_character_group.register
class CharacterCreateCommand(
    lightbulb.SlashCommand,
    name="create",
    description="Create a new character template for simulating one or more characters in a scene",
):
    label = lightbulb.string(
        "label", "This character template's label, used in commands"
    )
    name = lightbulb.string(
        "name",
        "This character template's RP name. You can also add multiple names separated by commas.",
        max_length=2048,
    )
    personality = lightbulb.string(
        "personality",
        "This character template's personality, defining how they should act",
        max_length=2048,
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        try:
            # Check if a character with the same label already exists for this user.
            existing_character = Character.get_or_none(
                Character.user_id == ctx.user.id, Character.label == self.label
            )
            if existing_character is not None:
                await ctx.respond(
                    f"You already have a character template with the label `{self.label}`. Please choose a different label."
                )
                return

            # Create the new character template in the database.
            sanitized_names = ", ".join(
                name.strip() for name in self.name.split(",") if name.strip()
            )
            new_character = Character.create(
                user_id=ctx.user.id,
                label=self.label,
                names=sanitized_names,
                personality=self.personality,
            )
            await ctx.respond(
                f"Character template `{new_character.label}` created successfully."
            )
        except Exception as e:
            await ctx.respond(
                f"Oops! Sorry, there was an error creating the character template: {str(e)}"
            )


@rpx_character_group.register
class CharacterInfoCommand(
    lightbulb.SlashCommand,
    name="info",
    description="Get information about an existing character template",
):
    label = lightbulb.string(
        "label", "The label of the character template to get information about"
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        try:
            # Look up the character template in the database.
            character = Character.get_or_none(
                Character.user_id == ctx.user.id, Character.label == self.label
            )
            if character is None:
                await ctx.respond(
                    f"I couldn't find a character template with the label `{self.label}`. Please check the label and try again."
                )
                return

            # Respond with the character's information.
            names_label = (
                f"Names ({len(character.all_names())} total)"
                if character.has_multiple_names()
                else "Name"
            )
            names_display = (
                ", ".join(character.all_names()).strip()
                if character.has_multiple_names()
                else character.names
            )
            await ctx.respond(
                f"""
Here is the information for character template `{character.label}`:
- **Label:** `{character.label}`
- **{names_label}:** {names_display}
- **Personality:**
```
{character.personality}
```
                """
            )
        except Exception as e:
            await ctx.respond(
                f"Oops! Sorry, there was an error retrieving the character template: {str(e)}"
            )


@rpx_character_group.register
class CharacterEditCommand(
    lightbulb.SlashCommand,
    name="edit",
    description="Edit an existing character template",
):
    label = lightbulb.string("label", "The label of the character template to edit")
    property = lightbulb.string(
        "property",
        "The property of the character template to edit",
        choices=[
            lightbulb.Choice("Label", "label"),
            lightbulb.Choice("Name(s)", "name"),
            lightbulb.Choice("Personality", "personality"),
        ],
    )
    value = lightbulb.string(
        "value", "The new value for the specified property", max_length=2048
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        try:
            # Look up the character template in the database.
            character = Character.get_or_none(
                Character.user_id == ctx.user.id, Character.label == self.label
            )
            if character is None:
                await ctx.respond(
                    f"I couldn't find a character template with the label `{self.label}`. Please check the label and try again."
                )
                return

            # Update the specified property of the character template.
            if self.property == "label":
                # Check if another character with the new label already exists for this user.
                existing_character = Character.get_or_none(
                    Character.user_id == ctx.user.id, Character.label == self.value
                )
                if existing_character is not None:
                    await ctx.respond(
                        f"You already have a character template with the label `{self.value}`. Please choose a different label."
                    )
                    return
                character.label = self.value
                character.save()
                await ctx.respond(
                    f"Done! Character template label updated to `{character.label}`."
                )
            elif self.property == "name":
                sanitized_names = ", ".join(
                    name.strip() for name in self.value.split(",") if name.strip()
                )
                character.names = sanitized_names
                character.save()
                name_display = (
                    ", ".join(character.all_names()).strip()
                    if character.has_multiple_names()
                    else character.names
                )
                await ctx.respond(
                    f"Done! Character template name(s) updated to: {name_display}."
                )
            elif self.property == "personality":
                character.personality = self.value
                character.save()
                await ctx.respond(
                    f"""
Done! Character template personality updated:
```
{character.personality}
```
                    """
                )
            else:
                await ctx.respond(
                    f"The property `{self.property}` is not valid. Please choose a valid property to edit."
                )
                return
        except Exception as e:
            await ctx.respond(
                f"Oops! Sorry, there was an error editing the character template: {str(e)}"
            )


@rpx_character_group.register
class CharacterDeleteCommand(
    lightbulb.SlashCommand,
    name="delete",
    description="Delete an existing character template",
):
    label = lightbulb.string("label", "The label of the character template to delete")

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        try:
            # Look up the character template in the database.
            character = Character.get_or_none(
                Character.user_id == ctx.user.id, Character.label == self.label
            )
            if character is None:
                await ctx.respond(
                    f"I couldn't find a character template with the label `{self.label}`. Please check the label and try again."
                )
                return

            # Delete the character template from the database.
            character.delete_instance()
            await ctx.respond(
                f"Done! Character template `{self.label}` deleted successfully."
            )
        except Exception as e:
            await ctx.respond(
                f"Oops! Sorry, there was an error deleting the character template: {str(e)}"
            )


@rpx_character_group.register
class CharacterListCommand(
    lightbulb.SlashCommand,
    name="list",
    description="List all of your existing character templates",
):
    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        try:
            # Query the database for all character templates belonging to this user.
            characters = Character.select().where(Character.user_id == ctx.user.id)
            if not characters.exists():
                await ctx.respond(
                    "You don't have any character templates yet! Use `/rpx character create` to create your first one."
                )
                return

            # Respond with a list of the user's character templates.
            character_list = ", ".join(
                f"`{character.label}`" for character in characters
            )
            await ctx.respond(
                f"You have {len(characters)} character template(s): {character_list}"
            )
        except Exception as e:
            await ctx.respond(
                f"Oops! Sorry, there was an error retrieving your character templates: {str(e)}"
            )


@rpx_character_avatar_group.register
class CharacterAvatarAddCommand(
    lightbulb.SlashCommand,
    name="add",
    description="Add an avatar URL to a character template",
):
    label = lightbulb.string(
        "label", "The label of the character template to add an avatar to"
    )
    avatar = lightbulb.attachment(
        "avatar", "The image file to use as an avatar (must be a PNG or JPEG file)"
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        try:
            # Look up the character template in the database.
            character = Character.get_or_none(
                Character.user_id == ctx.user.id, Character.label == self.label
            )
            if character is None:
                await ctx.respond(
                    f"I couldn't find a character template with the label `{self.label}`. Please check the label and try again."
                )
                return

            # Add the new avatar URL to the character template's list of avatar URLs.
            existing_urls = (
                [url.strip() for url in character.avatar_urls.split(",")]
                if character.avatar_urls
                else []
            )
            existing_urls.append(self.avatar.proxy_url)
            character.avatar_urls = ", ".join(existing_urls)
            character.save()
            await ctx.respond(
                f"Done! Avatar {self.avatar.proxy_url} added to character template `{character.label}`.",
                attachment=self.avatar.proxy_url,
            )
        except Exception as e:
            await ctx.respond(
                f"Oops! Sorry, there was an error adding the avatar: {str(e)}"
            )


@rpx_character_avatar_group.register
class CharacterAvatarListCommand(
    lightbulb.SlashCommand,
    name="list",
    description="List all avatar URLs for a character template",
):
    label = lightbulb.string(
        "label", "The label of the character template to list avatars for"
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        try:
            # Look up the character template in the database.
            character = Character.get_or_none(
                Character.user_id == ctx.user.id, Character.label == self.label
            )
            if character is None:
                await ctx.respond(
                    f"I couldn't find a character template with the label `{self.label}`. Please check the label and try again."
                )
                return

            # Respond with a list of the character template's avatar URLs.
            if not character.avatar_urls:
                await ctx.respond(
                    f"Character template `{character.label}` doesn't have any avatar URLs yet! Use `/rpx avatar add` to add an avatar."
                )
                return
            avatar_urls = [url.strip() for url in character.avatar_urls.split(",")]
            avatar_list = "\n".join(
                f"- {i + 1}. {url}" for i, url in enumerate(avatar_urls)
            )
            await ctx.respond(
                f"Character template `{character.label}` has {len(avatar_urls)} avatar(s):\n{avatar_list}"
            )
        except Exception as e:
            await ctx.respond(
                f"Oops! Sorry, there was an error retrieving the avatar URLs: {str(e)}"
            )


@rpx_character_avatar_group.register
class CharacterAvatarDeleteCommand(
    lightbulb.SlashCommand,
    name="delete",
    description="Delete an avatar URL from a character template",
):
    label = lightbulb.string(
        "label",
        "The label of the character template to delete an avatar from",
    )
    index = lightbulb.integer(
        "index",
        "The index of the avatar URL to delete (use `/rpx avatar list` to see the indices)",
        min_value=1,
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        try:
            # Look up the character template in the database.
            character = Character.get_or_none(
                Character.user_id == ctx.user.id, Character.label == self.label
            )
            if character is None:
                await ctx.respond(
                    f"I couldn't find a character template with the label `{self.label}`. Please check the label and try again."
                )
                return

            # Delete the specified avatar URL from the character template's list of avatar URLs.
            if not character.avatar_urls:
                await ctx.respond(
                    f"Character template `{character.label}` doesn't have any avatar(s) to delete!"
                )
                return
            avatar_urls = [url.strip() for url in character.avatar_urls.split(",")]
            if self.index > len(avatar_urls):
                await ctx.respond(
                    f"Invalid index! Character template `{character.label}` only has {len(avatar_urls)} avatar(s). Use `/rpx avatar list` to see the valid indices."
                )
                return
            deleted_url = avatar_urls.pop(self.index - 1)
            character.avatar_urls = ", ".join(avatar_urls)
            character.save()
            await ctx.respond(
                f"Done! Avatar {deleted_url} deleted from character template `{character.label}`.",
            )
        except Exception as e:
            await ctx.respond(
                f"Oops! Sorry, there was an error deleting the avatar: {str(e)}"
            )


@rpx_scene_group.register
class SceneStartCommand(
    lightbulb.SlashCommand,
    name="start",
    description="Start a new RP scene in this channel",
):
    character = lightbulb.string(
        "character",
        "The initial character template to add to this scene (you can add more later)",
    )
    scenario = lightbulb.string(
        "scenario", "The scenario for the RP scene, describing the setting and context"
    )
    max_count = lightbulb.integer(
        "max_count",
        "The maximum number of characters to include in the scene (must be >= 1)",
        default=1,
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        try:
            global current_scene

            # Prevent starting a new scene if there is already an active scene in this channel.
            if current_scene is not None:
                await ctx.respond(
                    "There is already an active scene in this channel. Please end the current scene before starting a new one."
                )
                return

            # Validate that the specified initial character template exists for this user.
            character = Character.get_or_none(
                Character.user_id == ctx.user.id, Character.label == self.character
            )
            if character is None:
                await ctx.respond(
                    f"I couldn't find a character template with the label `{self.character}`. Please check the label and try again."
                )
                return

            # Fetch existing channel webhook, otherwise create a new one.
            webhook = ChannelWebhook.get_or_none(
                ChannelWebhook.channel_id == ctx.channel_id
            )
            if webhook is not None:
                try:
                    found_webhook = await ctx.client.rest.fetch_webhook(
                        webhook.webhook_id
                    )
                    assert isinstance(found_webhook, hikari.IncomingWebhook)
                except Exception as e:
                    webhook.delete_instance()
                    raise e
                webhook = found_webhook
            else:
                webhook = await ctx.client.rest.create_webhook(
                    channel=ctx.channel_id, name="Milo RP Webhook"
                )
                ChannelWebhook.create(channel_id=ctx.channel_id, webhook_id=webhook.id)

            # Create and set new current scene.
            try:
                current_scene = Scene(
                    channel_webhook=webhook,
                    scenario=self.scenario,
                    max_agents=self.max_count,
                )

                # Add initial characters as agents to the scene.
                current_scene.add_character(character.label)
                for _ in range(current_scene.max_agents):
                    current_scene.add_agent(character.label)

                await ctx.respond(
                    f"New RP scene started with `{character.label}` and scenario:\n```\n{current_scene.scenario}\n```"
                )
            except Exception as e:
                current_scene.paused = True
                current_scene = None
                raise e
        except Exception as e:
            await ctx.respond(
                f"Oops! Sorry, there was an error starting the RP scene: {str(e)}"
            )


@rpx_scene_group.register
class SceneEndCommand(
    lightbulb.SlashCommand,
    name="end",
    description="End the current RP scene in this channel",
):
    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        global current_scene
        if current_scene is None:
            await ctx.respond("There is no active scene in this channel to end.")
            return
        current_scene.paused = True
        current_scene = None
        await bot.update_presence(activity=None)
        await ctx.respond("The current RP scene has been ended.")


@client.task(lightbulb.uniformtrigger(seconds=5))
async def scene_loop():
    global current_scene
    if current_scene is None:
        return

    # Update bot presence with scene details.
    await bot.update_presence(
        activity=hikari.Activity(
            name=f"RP with {len(current_scene._agents)} character(s)...",
            type=hikari.ActivityType.PLAYING,
        )
    )

    # Process scene agents.
    if current_scene.can_process():
        for agent in current_scene._agents:
            if agent.can_process():
                await agent.process(delay=random.uniform(0.5, 4))
