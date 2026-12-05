from singleton_decorator import singleton
from asyncio.locks import Lock
import traceback
from pathlib import Path
import sqlite3 as sql
from gameClasses.Game import Game
from gameClasses.Tank import Tank
from gameClasses.Field import Field

@singleton
class DatabaseManager:

    __lock = Lock()
    
    def __init__(self):
        
        self.__createDB()
        self.__db : str = "Database/allgames.db"
        self.__initGamesSheet()
        self.__initPlayersSheet()
        self.__initFieldsSheet()
        
        pass

    def __createDB(self):
        try:
            Path("Database/").mkdir(parents=True, exist_ok=True)
            con = sql.connect("Database/allgames.db")
            con.close()
        except:
            print(traceback.format_exc())

    def __connect(self):
        Path("Database/").mkdir(parents=True, exist_ok=True)
        return sql.connect(self.__db)

    def __initGamesSheet(self) -> None:
        con = self.__connect()
        cursor = con.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS games (
            id INTEGER PRIMARY KEY,
            state TEXT DEFAULT ONGOING,
            started_at TEXT,
            next_payout TEXT,
            step INTEGER
            )
        ''')
        cursor.close()
        con.close()

    def __initPlayersSheet(self) -> None:
        con = self.__connect()
        cursor = con.cursor()
        cursor.execute(
        '''
            CREATE TABLE IF NOT EXISTS players (
            id TEXT PRIMARY KEY,
            player_id INTEGER,
            game_id INTEGER,
            hp INTEGER DEFAULT 3,
            ap INTEGER DEFAULT 1,
            is_alive INTEGER DEFAULT 1,
            coordinate_x INTEGER,
            coordinate_y INTEGER,
            level INTEGER DEFAULT 4,
            color TEXT NOT NULL
            )
        '''
        )
        cursor.execute("PRAGMA table_info(players)")
        columns = {row[1] for row in cursor.fetchall()}
        if "level" not in columns:
            cursor.execute("ALTER TABLE players ADD COLUMN level INTEGER DEFAULT 4")
        cursor.close()
        con.close()

    def __initFieldsSheet(self):
        con = self.__connect()
        try:
            cursor = con.cursor()
            cursor.execute(
                '''
                CREATE TABLE IF NOT EXISTS fields(
                    game_id INTEGER PRIMARY KEY,
                    grid_json TEXT NOT NULL
                );
                '''
            )
            cursor.close()
            con.commit()
        finally:
            con.close()

    async def saveField(self, field: Field) -> None:
        async with self.__lock:
            game_id = field.getGameId()
            grid = field.to_data()
            con = self.__connect()
            try:
                cursor = con.cursor()
                cursor.execute(
                    '''
                    INSERT OR REPLACE INTO fields(game_id, grid_json)
                    VALUES(?, ?)
                    ''',
                    (game_id, grid)
                )
                con.commit()
                cursor.close()
            finally:
                con.close()

    async def loadField(self, id: int) -> Field:
        async with self.__lock:
            con = self.__connect()
            try:
                cursor = con.cursor()
                cursor.execute(
                    'SELECT game_id, grid_json FROM fields WHERE game_id = ?',
                    (id,)
                )
                field = cursor.fetchone()
                cursor.close()
            finally:
                con.close()

            if field is None:
                raise LookupError(f"Field for game {id} was not found")
            return Field.from_data(field[0], field[1])

    


    async def addGame(self, game : Game):
        async with self.__lock:
            con = self.__connect()
            cursor = con.cursor()
            cursor.execute(
            '''
            INSERT OR REPLACE INTO games(id, step, started_at, next_payout)
            VALUES(?, ?, DATETIME('now'), DATETIME('now', ?))
            ''',
            (game.chatID, game.step, f'+{game.step} hours')
            )
            con.commit()
            cursor.close()
            con.close()

    async def addPlayer(self, target : Tank):
        async with self.__lock:
            id = target.getID()
            gameId = target.getGameId()
            playerId = target.getPlayerId()
            X, Y = target.getPos()
            level = target.getLevel()

            hp = target.getHp()
            ap = target.getAp()
            isAlive = int(not target.isDead())
            color = target.getColor()

            con = self.__connect()
            cursor = con.cursor()

            cursor.execute(
            '''
            INSERT OR REPLACE INTO players(id, player_id, game_id, coordinate_x, coordinate_y, level, hp, ap, is_alive, color)
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            (id, playerId, gameId, X, Y, level, hp, ap, isAlive, color)
            )
            con.commit()

            cursor.close()
            con.close()

    async def getGame(self, id : int) -> Game:
        async with self.__lock:
            con = self.__connect()
            cursor = con.cursor()

            cursor.execute(
            'SELECT * FROM games WHERE id = ?',
            (id,)
            )

            game = cursor.fetchone()

            cursor.close()
            con.close()

            if game is None:
                raise LookupError(f"Game {id} was not found")

            return Game(game[0], game[4])

    async def getPlayer(self, id : str) -> Tank:
        async with self.__lock:
            con = self.__connect()
            cursor = con.cursor()

            cursor.execute(
                'SELECT * FROM players WHERE id = ?',
                (id,)
            )

            player = cursor.fetchone()

            cursor.close()
            con.close()

            if player is None:
                raise LookupError(f"Player {id} was not found")

            return Tank(player[1], player[2], player[3], player[4], player[6], player[7], player[8], player[9])

    async def playerExists(self, id : str) -> bool:
        async with self.__lock:
            con = self.__connect()
            cursor = con.cursor()

            cursor.execute("SELECT EXISTS(SELECT 1 FROM players WHERE id = ?)", (id,))
            exists = bool(cursor.fetchone()[0])
            cursor.close()
            con.close()

            return exists

    async def gameExists(self, id : int) -> bool:
            async with self.__lock:
                con = self.__connect()
                cursor = con.cursor()
    
                cursor.execute("SELECT EXISTS(SELECT 1 FROM games WHERE id = ?)", (id,))
                exists = bool(cursor.fetchone()[0])
                cursor.close()
                con.close()
    
                return exists

    async def fieldExists(self, id : int) -> bool:
                async with self.__lock:
                    con = self.__connect()
                    cursor = con.cursor()
        
                    cursor.execute("SELECT EXISTS(SELECT 1 FROM fields WHERE game_id = ?)", (id,))
                    exists = bool(cursor.fetchone()[0])
                    cursor.close()
                    con.close()
        
                    return exists
            





    
        



