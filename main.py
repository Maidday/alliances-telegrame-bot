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
from gameClasses.Tank import *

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
    await message.answer(f"Hello, this is Alliances game!")

@dp.message(Command("startgame"))
async def start_game_command_handler(message: Message) -> None:
    createdGame = Game(message.chat.id)
    from infra.Data.DatabaseManager import DatabaseManager
    db = DatabaseManager()
    await db.addGame(createdGame)
    await message.answer(f"Awaiting for players now!\nType /join to join game in this group.\nType /begin when everyone is ready.")

@dp.message(Command("join"))
async def join_game_command_handler(message: Message) -> None:
    gameId = message.chat.id
    from infra.Data.DatabaseManager import DatabaseManager
    db = DatabaseManager()
    if not await db.gameExists(gameId):
        await message.answer(f"There is no game in this group.")
    else:
        color = await db.getFreeColor(gameId)
        if color is None:
            await message.answer("No more player colors are available in this game.")
            return
        player : Tank = Tank(message.from_user.id, gameId, 3, 1, 0, 0, 4, color)
        await db.addPlayer(player)
        await message.answer(f"You are entering game as {color}. Relax and wait for everyone to be ready.")


async def main() -> None:
    dbmanager = DatabaseManager()
    bot = Bot(token=botToken, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

    await dp.start_polling(bot)

if __name__ == "__main__":
    logger.info("Start bot")
    asyncio.run(main())
