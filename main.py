import asyncio
import logging


from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.types import FSInputFile
from aiogram.types import EphemeralMessageParameters
import yaml

from gameClasses.Field import Field
from gameClasses.Game import *
from gameClasses.Tank import *
from infra.Graphics.Renderer import Renderer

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
    game_id = message.chat.id
    from infra.Data.DatabaseManager import DatabaseManager
    db = DatabaseManager()
    if await db.gameExists(game_id):
        current_game = await db.getGame(game_id)
        if current_game.isOngoing():
            await message.answer("A game is already in progress in this group.")
            return

    createdGame = Game(game_id)
    await db.addGame(createdGame)
    await db.saveField(Field(createdGame.chatID))
    await message.answer(f"Awaiting for players now!\nType /join to join game in this group.\nType /begin when everyone is ready.")

@dp.message(Command("join"))
async def join_game_command_handler(message: Message) -> None:
    gameId = message.chat.id
    from infra.Data.DatabaseManager import DatabaseManager
    db = DatabaseManager()
    if not await db.gameExists(gameId):
        await message.answer(f"There is no game in this group.")
        return

    game = await db.getGame(gameId)
    if game.isOngoing():
        await message.answer("You cannot join because the game is already in progress.")
        return

    player_id = f"{message.from_user.id}_{gameId}"
    if await db.playerExists(player_id):
        await message.answer("You have already joined this game.")
        return

    color = await db.getFreeColor(gameId)
    if color is None:
        await message.answer("No more player colors are available in this game.")
        return
    player: Tank = Tank(message.from_user.id, gameId, 3, 1, 0, 0, 4, color)
    await db.addPlayer(player)
    await message.answer(f"You are entering game as {color}. Relax and wait for everyone to be ready.")

@dp.message(Command("begin"))
async def begin_game_session_command_handler(message: Message) -> None:
    gameId = message.chat.id
    from infra.Data.DatabaseManager import DatabaseManager
    db = DatabaseManager()

    if not await db.gameExists(gameId):
        await message.answer(f"There is no game in this group. Type /startgame to begin gathering players.")
        return
    game : Game = await db.getGame(gameId)
    if game.isOngoing():
        await message.answer("This game is already in progress.")
        return

    if await db.fieldExists(gameId):
        field: Field = await db.loadField(gameId)
    else:
        field = Field(gameId)

    players : list[Tank] = await db.getPlayersInGame(gameId)
    game.setState(Game.ONGOING)
    await db.updateGameState(gameId, game.getState())

    #if len(players)<2:
    #    await message.answer(f"Not enough players in game.")

    for player in players:
        await player.randomPos(field)
        await db.addPlayer(player)

    await db.saveField(field)

    renderer = Renderer()

    imgPath : str = await renderer.renderField(field.getGameId())

    renderedField = FSInputFile(imgPath)

    

    await message.answer_photo(
        photo=renderedField,
        caption=f"The game has started! Next point is in {await db.nextPayout(gameId)}"
    )

    for player in players:
        renderedForPlayer = await renderer.renderFieldForPlayer(player.getID())
        await message.answer_photo(
            photo=FSInputFile(renderedForPlayer),
            ephemeral_message_parameters=EphemeralMessageParameters(
                receiver_user_id=player.getPlayerId()
            )
        )




async def main() -> None:
    bot = Bot(token=botToken, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

    await dp.start_polling(bot)

if __name__ == "__main__":
    logger.info("Start bot")
    asyncio.run(main())
