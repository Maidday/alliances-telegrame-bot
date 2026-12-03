import random
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gameClasses.Field import Field

class Tank:

    __hp = 3
    __ap = 1

    def __init__(self, playerID: int, gameID: int, X: int, Y: int):
        self.__playerID = playerID
        self.__gameID = gameID
        self.__ID : str = str(playerID) +"_"+ str(gameID)
        self.__pos = (X, Y)

    def __init__(self, playerID: int, gameID: int, hp : int, ap : int, X: int, Y: int):
        self.__playerID = playerID
        self.__gameID = gameID
        self.__ID : str = str(playerID) +"_"+ str(gameID)
        self.__pos = (X, Y)
        self.__hp = hp
        self.__ap = ap


    def getID(self) -> str:
        return self.__ID

    def getPos(self) -> tuple[int, int]:
        return self.__pos

    def randomPos(self, field : Field):
        while True:
            self.__pos = (random.randint(0, 19), random.randint(0, 19))
            if field.addPlayer(self):
                break

    def getPlayerId(self):
        return self.__playerID

    def getGameId(self):
        return self.__gameID

    def getHp(self):
        return self.__hp

    def getAp(self):
        return self.__ap
