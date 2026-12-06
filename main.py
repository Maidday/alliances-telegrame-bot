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
from aiogram.types import CallbackQuery
from aiogram.types import InlineKeyboardButton
from aiogram.types import InlineKeyboardMarkup
from aiogram.exceptions import TelegramAPIError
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
PAYOUT_CHECK_INTERVAL_SECONDS = 5 * 60


@dp.message(CommandStart())
async def command_start_handler(message: Message) -> None:
    await message.answer(f"Hello, this is Alliances game!")

@dp.message(Command("rules"))
async def rules_command_handler(message : Message) -> None:
    await message.answer(
        f'''
        Welcome to the Alliances! Your goal is to be the last Tank standing.\n
        Each player starts with 3 HP and 1 AP in a random tile on a 20x20 grid.\n
        Players can perform actions at any moment they want as long as they have enough AP.\n
        Moving a tile, attacking and giving someone an AP point costs 1 AP.\n
        By spending 3 AP you can increase your influence range(3 at base), which determines how far can you reach.\n
        All players are awarded an additional AP point every 240 hours.\n
        Dead players join jurors and vote each round. All players with at least 3 votes recieve an additional AP.(Work in progress)\n
        May you be the last tank standing!\n
        '''
    )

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

    await db.deletePlayersInGame(game_id)
    createdGame = Game(game_id)
    await db.addGame(createdGame)
    await db.saveField(Field(createdGame.chatID))
    await message.answer(f"Awaiting for players now!\nType /join to join game in this group.\nType /begin when everyone is ready.\nType /rules for game rules.")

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
    player: Tank = Tank(message.from_user.id, gameId, 3, 1, 0, 0, 3, color)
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
    if len(players) < 2:
        await message.answer("At least two players are required to start a game.")
        return

    game.setState(Game.ONGOING)
    await db.updateGameState(gameId, game.getState())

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
        await sendPlayerSecret(player, message.bot)


def player_controls(player: Tank) -> InlineKeyboardMarkup:
    player_id = player.getID()
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Up",
                    callback_data=f"move:{player_id}:-1:0",
                )
            ],
            [
                InlineKeyboardButton(
                    text="Left",
                    callback_data=f"move:{player_id}:0:-1",
                ),
                InlineKeyboardButton(
                    text="Down",
                    callback_data=f"move:{player_id}:1:0",
                ),
                InlineKeyboardButton(
                    text="Right",
                    callback_data=f"move:{player_id}:0:1",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="Attack",
                    callback_data=f"target:attack:{player_id}",
                ),
                InlineKeyboardButton(
                    text="Aid",
                    callback_data=f"target:aid:{player_id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="Upgrade",
                    callback_data=f"upgrade:{player_id}",
                )
            ],
        ]
    )


async def sendPlayerSecret(player: Tank, bot: Bot) -> None:
    renderer = Renderer()
    renderedForPlayer = await renderer.renderFieldForPlayer(player.getID())
    await bot.send_photo(
        chat_id=player.getGameId(),
        photo=FSInputFile(renderedForPlayer),
        ephemeral_message_parameters=EphemeralMessageParameters(
            receiver_user_id=player.getPlayerId()
        ),
        caption=(
            f"HP = {player.getHp()}\n"
            f"AP = {player.getAp()}\n"
            f"Level = {player.getLevel()}"
        ),
        reply_markup=player_controls(player),
    )


async def sendGameUpdate(gameId: int, bot: Bot) -> None:
    from infra.Data.DatabaseManager import DatabaseManager

    db = DatabaseManager()
    renderer = Renderer()
    renderedField = await renderer.renderField(gameId)
    game: Game = await db.getGame(gameId)
    players: list[Tank] = await db.getPlayersInGame(gameId)
    caption = None
    if game.isFinished():
        if len(players) == 1:
            caption = f"Game over! Player {players[0].getPlayerId()} is the last tank standing."
        else:
            caption = "Game over! No players remain."

    await bot.send_photo(
        chat_id=gameId,
        photo=FSInputFile(renderedField),
        caption=caption,
    )

    for player in players:
        await sendPlayerSecret(player, bot)


async def payout_scheduler(bot: Bot) -> None:
    from infra.Data.DatabaseManager import DatabaseManager

    db = DatabaseManager()
    while True:
        for game_id in await db.getDueGameIds():
            next_payout = await db.awardDuePayout(game_id)
            if next_payout is None:
                continue
            try:
                await bot.send_message(
                    chat_id=game_id,
                    text=(
                        "Each player received 1 AP. "
                        f"Next payout is scheduled for {next_payout} UTC."
                    ),
                )
            except TelegramAPIError:
                logger.exception(
                    "Could not send payout notification for game %s",
                    game_id,
                )
            for player in await db.getPlayersInGame(game_id):
                await sendPlayerSecret(player, bot)
        await asyncio.sleep(PAYOUT_CHECK_INTERVAL_SECONDS)


@dp.callback_query()
async def handle_player_action(callback: CallbackQuery) -> None:
    if callback.data is None:
        await callback.answer("Invalid control.", show_alert=True)
        return

    parts = callback.data.split(":")
    action = parts[0]
    if action == "target" and len(parts) == 3 and parts[1] in {"attack", "aid"}:
        player_id = parts[2]
    elif action == "move" and len(parts) == 4:
        player_id = parts[1]
    elif action in {"attack", "aid"} and len(parts) == 4:
        player_id = parts[1]
    elif action == "upgrade" and len(parts) == 2:
        player_id = parts[1]
    elif action == "controls" and len(parts) == 2:
        player_id = parts[1]
    else:
        await callback.answer("Invalid control.", show_alert=True)
        return

    from infra.Data.DatabaseManager import DatabaseManager

    db = DatabaseManager()
    if not await db.playerExists(player_id):
        await callback.answer("Player not found.", show_alert=True)
        return

    player: Tank = await db.getPlayer(player_id)
    if player.getPlayerId() != callback.from_user.id:
        await callback.answer("These controls belong to another player.", show_alert=True)
        return

    game: Game = await db.getGame(player.getGameId())
    if not game.isOngoing():
        await callback.answer("This game is not in progress.", show_alert=True)
        return

    if action == "target":
        target_action = parts[1]
        field: Field = await db.loadField(player.getGameId())
        visible_tiles = await game.sees(player_id)
        target_buttons: list[InlineKeyboardButton] = []
        for x, y in visible_tiles:
            target_id = field.getTile((x, y))
            if target_id == "0" or target_id == player_id:
                continue
            target: Tank = await db.getPlayer(target_id)
            target_buttons.append(
                InlineKeyboardButton(
                    text=f"Tank {target.getPlayerId()}",
                    callback_data=f"{target_action}:{player_id}:{x}:{y}",
                )
            )

        if not target_buttons:
            await callback.answer("No visible players to target.", show_alert=True)
            return

        target_buttons.append(
            InlineKeyboardButton(
                text="Cancel",
                callback_data=f"controls:{player_id}",
            )
        )
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[[button] for button in target_buttons]
        )
        await callback.answer()
        await callback.bot.send_message(
            chat_id=player.getGameId(),
            text=f"Choose a player to {target_action}.",
            reply_markup=keyboard,
            ephemeral_message_parameters=EphemeralMessageParameters(
                receiver_user_id=player.getPlayerId()
            ),
        )
        return

    if action == "controls":
        await callback.answer()
        await sendPlayerSecret(player, callback.bot)
        return

    if action in {"move", "attack", "aid"}:
        try:
            target = (int(parts[2]), int(parts[3]))
        except ValueError:
            await callback.answer("Invalid control.", show_alert=True)
            return

    if action == "move":
        succeeded = await game.moves(player_id, target)
    elif action == "attack":
        succeeded = await game.attacks(player_id, target)
    elif action == "aid":
        succeeded = await game.aid(player_id, target)
    else:
        succeeded = await game.upgrades(player_id)

    await callback.answer(
        "Action completed." if succeeded else "Action could not be completed."
    )
    await sendGameUpdate(player.getGameId(), callback.bot)




async def main() -> None:
    bot = Bot(token=botToken, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

    polling_task = asyncio.create_task(dp.start_polling(bot))
    payout_task = asyncio.create_task(payout_scheduler(bot))
    tasks = (polling_task, payout_task)
    try:
        done, _ = await asyncio.wait(
            tasks,
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in done:
            task.result()
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

if __name__ == "__main__":
    logger.info("Start bot")
    asyncio.run(main())
