import os

from milo.db import start_db
from milo.discord import bot
from milo.discord_commands import register_commands
from milo.logging import logger


def main():
    logger.info("Starting Milo database...")
    start_db()

    logger.info("Registering Discord commands...")
    register_commands()

    logger.info("Starting Milo bot...")
    try:
        bot.run()
    except KeyError:
        logger.error("Discord client token not found in environment.")
