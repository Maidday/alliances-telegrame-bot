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


