import random
from asyncio.locks import Lock
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gameClasses.Field import Field

class Tank:

    __hp = 3
    __ap = 1
    __level = 3

    def __init__(
        self,
        playerID: int,
        gameID: int,
        hp: int,
        ap: int,
        X: int,
        Y: int,
        level: int,
        color: str = "white",
    ):
        self.__playerID = playerID
        self.__gameID = gameID
        self.__ID : str = str(playerID) +"_"+ str(gameID)
        self.__pos = (X, Y)
        self.__hp = hp
        self.__ap = ap
        self.__level = level
        self.__lock = Lock()
        self.__color = "assets/image/" + color + ".webp"


    async def setLevel(self, target : int) -> None:
        async with self.__lock:
            self.__level = target

    def getLevel(self) -> int:
        return self.__level

    def getColor(self) -> str:
        return self.__color

    def getID(self) -> str:
        return self.__ID

    def getPos(self) -> tuple[int, int]:
        return self.__pos


    async def setPos(self, direction : tuple[int, int]) -> None:
        async with self.__lock:
            self.__pos = direction

    async def randomPos(self, field : Field) -> None:
        async with self.__lock:
            while True:
                self.__pos = (random.randint(0, 19), random.randint(0, 19))
                if await field.addPlayer(self):
                    return

    def getPlayerId(self):
        return self.__playerID

    def getGameId(self):
        return self.__gameID

    def getHp(self):
        return self.__hp

    def getAp(self):
        return self.__ap

    async def harm(self) -> bool:
        async with self.__lock:
            self.__hp -= 1
            return self.isDead()

    def isDead(self) -> bool:
        if self.__hp <= 0:
            return True
        else: return False

    async def spendAp(self) -> int:
        async with self.__lock:
            if self.__ap > 0:
                self.__ap -= 1
            return self.__ap

    async def trySpendAp(self) -> bool:
        async with self.__lock:
            if self.__ap <= 0:
                return False
            self.__ap -= 1
            return True

    async def addAp(self) -> int:
        async with self.__lock:
            self.__ap += 1
            return self.__ap

    async def upgrade(self) -> bool:
        async with self.__lock:
            if self.__ap < 3:
                return False
            self.__ap -= 3
            self.__level += 1
            return True

    @staticmethod
    async def randomColor() -> str:
        pool = ["red", "blue", "green", "cyan", "orange", "pink", "purple", "yellow"]
        return random.choice(pool)
    