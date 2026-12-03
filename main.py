import asyncio
import logging
import sys
from os import getenv

from aiogram import Bot, Dispatcher, html
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.filters import Command
from aiogram.types import Message
import yaml

from infra.Data.DatabaseManager import DatabaseManager
from gameClasses.Game import *

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logging.getLogger("root").setLevel(logging.INFO)
logger = logging.getLogger(__name__)
global games

with open("variables.yaml", "r") as file:
    data = yaml.load(file, Loader=yaml.FullLoader)

botToken = data["token"]

dp = Dispatcher()


@dp.message(CommandStart())
async def command_start_handler(message: Message) -> None:
    await message.answer(f"Hello, {html.bold(message.from_user.id)}")

@dp.message(Command("startgame"))
async def start_game_command_handler(message: Message) -> None:
    createdGame = Game(message.chat.id)
    await message.answer(f"Game created in chat {createdGame.chatID}")

async def main() -> None:
    dbmanager = DatabaseManager()
    bot = Bot(token=botToken, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

    await dp.start_polling(bot)

if __name__ == "__main__":
    logger.info("Start bot")
    asyncio.run(main())
