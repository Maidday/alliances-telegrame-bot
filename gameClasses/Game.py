from asyncio.locks import Lock
from gameClasses.Tank import Tank
from gameClasses.Field import Field

class Game:
    PLAYER_COLORS = ("red", "blue", "green", "cyan", "orange", "pink", "purple", "yellow")
    WAITING = "WAITING"
    ONGOING = "ONGOING"
    FINISHED = "FINISHED"

    def __init__(
        self,
        chatID: int,
        step: int | None = None,
        free_colors: list[str] | None = None,
        state: str = WAITING,
    ):
        self.chatID = chatID
        self.step = 240 if step is None else step
        self.__state = state
        self.free_colors = list(
            self.PLAYER_COLORS if free_colors is None else free_colors
        )
        self.__lock = Lock()

    def getState(self) -> str:
        return self.__state

    def setState(self, state: str) -> None:
        self.__state = state

    def isOngoing(self) -> bool:
        return self.__state == self.ONGOING

    def isFinished(self) -> bool:
        return self.__state == self.FINISHED

    def getFreeColors(self) -> list[str]:
        return self.free_colors.copy()

    def takeFreeColor(self) -> str | None:
        if not self.free_colors:
            return None
        return self.free_colors.pop(0)

    @staticmethod
    def _visible_tiles(player: Tank, field: Field) -> list[tuple[int, int]]:
        tank_x, tank_y = player.getPos()
        level = player.getLevel()
        return [
            (x, y)
            for x, row in enumerate(field.getField())
            for y, _ in enumerate(row)
            if abs(x - tank_x) <= level and abs(y - tank_y) <= level
        ]

    async def sees(self, playerId : str) -> list[tuple[int, int]]:
        async with self.__lock:
            from infra.Data.DatabaseManager import DatabaseManager

            db = DatabaseManager()
            player: Tank = await db.getPlayer(playerId)
            field: Field = await db.loadField(player.getGameId())
            return self._visible_tiles(player, field)

    async def moves(self, playerId : str, dir : tuple[int, int]) -> bool:
        async with self.__lock:
            from infra.Data.DatabaseManager import DatabaseManager
            db = DatabaseManager()
            player : Tank = await db.getPlayer(playerId)

            dx, dy = dir
            if abs(dx) + abs(dy) != 1:
                return False

            field: Field = await db.loadField(player.getGameId())
            old_x, old_y = player.getPos()
            destination = (old_x + dx, old_y + dy)
            if not await player.trySpendAp():
                return False
            if not await field.movePlayer(player.getID(), (old_x, old_y), destination):
                await player.addAp()
                return False

            await player.setPos(destination)
            await db.saveField(field)
            await db.addPlayer(player)
            return True

    async def attacks(self, playerId : str, tile : tuple[int, int]) -> bool:
        async with self.__lock:
            from infra.Data.DatabaseManager import DatabaseManager
            db : DatabaseManager = DatabaseManager()

            player : Tank = await db.getPlayer(playerId)
            field : Field = await db.loadField(player.getGameId())
            if tile not in self._visible_tiles(player, field):
                return False

            target : str = field.getTile(tile)

            if target == "0":
                return False

            targetPlayer : Tank = await db.getPlayer(target)

            if not await player.trySpendAp():
                return False

            target_is_dead = await targetPlayer.harm()
            await db.addPlayer(player)
            if target_is_dead:
                if not await field.removePlayer(targetPlayer.getID()):
                    raise RuntimeError(
                        f"Dead player {targetPlayer.getID()} was missing from the field"
                    )
                await db.saveField(field)
                await db.deletePlayer(targetPlayer.getID())
                remaining_players = await db.getPlayersInGame(player.getGameId())
                if len(remaining_players) <= 1:
                    await db.updateGameState(player.getGameId(), self.FINISHED)
            else:
                await db.addPlayer(targetPlayer)

            return True

    async def aid(self, playerId : str, tile : tuple[int, int]) -> bool:
        async with self.__lock:
            from infra.Data.DatabaseManager import DatabaseManager
            db : DatabaseManager = DatabaseManager()

            player : Tank = await db.getPlayer(playerId)
            field : Field = await db.loadField(player.getGameId())
            if tile not in self._visible_tiles(player, field):
                return False

            target : str = field.getTile(tile)
            if target == "0":
                return False

            targetPlayer : Tank = await db.getPlayer(target)
            if not await player.trySpendAp():
                return False
            await targetPlayer.addAp()
            await db.addPlayer(player)
            await db.addPlayer(targetPlayer)
            return True

    async def upgrades(self, playerId : str) -> bool:
        async with self.__lock:
            from infra.Data.DatabaseManager import DatabaseManager

            db = DatabaseManager()

            player : Tank = await db.getPlayer(playerId)

            if player.getAp() < 3:
                return False

            if not await player.upgrade():
                return False

            await db.addPlayer(player)
            return True


