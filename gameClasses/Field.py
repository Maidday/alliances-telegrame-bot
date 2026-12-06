from asyncio.locks import Lock
from typing import TYPE_CHECKING
import json

if TYPE_CHECKING:
    from gameClasses.Tank import Tank

class Field:
    def __init__(self, game_id : int):
        self.__field = [
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"]
        ]
        self.__lock = Lock()
        self.__gameId = game_id

    async def addPlayer(self, target : Tank) -> bool:
        async with self.__lock:
            X, Y = target.getPos()
            if self.__field[X][Y] == "0":
                self.__field[X][Y] = target.getID()
                return True
            else: return False

    async def removePlayer(self, player_id: str) -> bool:
        async with self.__lock:
            for row_index, row in enumerate(self.__field):
                for column_index, occupant in enumerate(row):
                    if occupant == player_id:
                        self.__field[row_index][column_index] = "0"
                        return True
            return False

    async def movePlayer(
        self,
        player_id: str,
        origin: tuple[int, int],
        destination: tuple[int, int],
    ) -> bool:
        async with self.__lock:
            origin_x, origin_y = origin
            destination_x, destination_y = destination
            if not (
                0 <= origin_x < len(self.__field)
                and 0 <= origin_y < len(self.__field[origin_x])
                and 0 <= destination_x < len(self.__field)
                and 0 <= destination_y < len(self.__field[destination_x])
            ):
                return False
            if self.__field[origin_x][origin_y] != player_id:
                return False
            if self.__field[destination_x][destination_y] != "0":
                return False

            self.__field[origin_x][origin_y] = "0"
            self.__field[destination_x][destination_y] = player_id
            return True

    def getGameId(self) -> int:
        return self.__gameId

    def getField(self) -> list[list[str]]:
        return self.__field


    def to_data(self) -> str:
        return json.dumps(self.__field)

    def getTile(self, target : tuple[int, int]) -> str:
        X, Y = target

        return self.__field[X][Y]

    @classmethod
    def from_data(cls, game_id: int, data: str) -> "Field":
        grid = json.loads(data)
        if len(grid) != 20 or any(len(row) != 20 for row in grid):
            raise ValueError("Field grid must be 20x20")

        field = cls(game_id) 
        field.__field = grid
        return field