import os

import hikari

from milo.logging import logger

# Initialize Discord bot.
bot = hikari.GatewayBot(token=os.environ["DISCORD_BOT_TOKEN"])


@bot.listen()
async def on_ready(event: hikari.StartedEvent) -> None:
    # Get the bot's user information.
    me = bot.get_me()
    assert me is not None

    # Log welcome message.
    logger.info(f"Logged in as {me} (ID: {me.id})")
    logger.info("------")
