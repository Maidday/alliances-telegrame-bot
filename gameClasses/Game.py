from asyncio.locks import Lock
from gameClasses.Tank import Tank
from gameClasses.Field import Field

class Game:
    def __init__(self, chatID : int, step : int):
        self.chatID = chatID
        self.step = 240 if step is None else step
        self.__lock = Lock()

    async def sees(self, playerId : str) -> list[tuple[int, int]]:
        async with self.__lock:
            from infra.Data.DatabaseManager import DatabaseManager

            db = DatabaseManager()
            player: Tank = await db.getPlayer(playerId)
            level = player.getLevel()
            field: Field = await db.loadField(player.getGameId())
            tank_x, tank_y = player.getPos()

            return [
                (x, y)
                for x, row in enumerate(field.getField())
                for y, _ in enumerate(row)
                if abs(x - tank_x) <= level and abs(y - tank_y) <= level
            ]

    async def moves(self, playerId : str, dir : tuple[int, int]) -> bool:
        async with self.__lock:
            from infra.Data.DatabaseManager import DatabaseManager
            db = DatabaseManager()
            player : Tank = await db.getPlayer(playerId)

            if player.getAp() < 1:
                return False

            else:
                await player.spendAp()
                await player.setPos(dir)
                await db.addPlayer(player)
                return True

    async def attacks(self, playerId : str, tile : tuple[int, int]) -> bool:
        async with self.__lock:
            from infra.Data.DatabaseManager import DatabaseManager
            db : DatabaseManager = DatabaseManager()

            player : Tank = await db.getPlayer(playerId)
            field : Field = await db.loadField(player.getGameId())
            game : Game = await db.getGame(player.getGameId())

            sees = await game.sees(playerId)

            if tile not in sees:
                return False

            target : str = field.getTile(tile)

            if target == "0":
                return False

            if player.getAp() < 1:
                return False

            targetPlayer : Tank = await db.getPlayer(target)

            await player.spendAp()

            await targetPlayer.harm()

            return True

    async def aid(self, playerId : str, tile : tuple[int, int]) -> bool:
            async with self.__lock:
                from infra.Data.DatabaseManager import DatabaseManager
                db : DatabaseManager = DatabaseManager()
    
                player : Tank = await db.getPlayer(playerId)
                field : Field = await db.loadField(player.getGameId())
                game : Game = await db.getGame(player.getGameId())
    
                sees = await game.sees(playerId)
    
                if tile not in sees:
                    return False
    
                target : str = field.getTile(tile)
    
                if target == "0":
                    return False
    
                if player.getAp() < 1:
                    return False
    
                targetPlayer : Tank = await db.getPlayer(target)
    
                await player.spendAp()
    
                await targetPlayer.addAp()
    
                return True

    async def upgrades(self, playerId : str) -> bool:
        with self.__lock:
            from infra.Data.DatabaseManager import DatabaseManager

            db = DatabaseManager()

            player : Tank = db.getPlayer(playerId)

            if player.getAp() < 3:
                return False

            else:
                player.upgrade()
                return True


