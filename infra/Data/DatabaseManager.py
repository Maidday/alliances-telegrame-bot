from singleton_decorator import singleton
from asyncio.locks import Lock
import traceback
from pathlib import Path
import sqlite3 as sql
import json
from gameClasses.Game import Game
from gameClasses.Tank import Tank
from gameClasses.Field import Field

@singleton
class DatabaseManager:

    __lock = Lock()
    
    def __init__(self):
        
        self.__createDB()
        self.__db : str = "Database/allgames.db"
        self.__initPlayersSheet()
        self.__initGamesSheet()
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
            state TEXT DEFAULT 'WAITING',
            started_at TEXT,
            next_payout TEXT,
            step INTEGER,
            free_colors TEXT
            )
        ''')
        cursor.execute("PRAGMA table_info(games)")
        columns = {row[1] for row in cursor.fetchall()}
        if "state" not in columns:
            cursor.execute(
                "ALTER TABLE games ADD COLUMN state TEXT DEFAULT 'WAITING'"
            )
        if "step" not in columns:
            cursor.execute("ALTER TABLE games ADD COLUMN step INTEGER DEFAULT 240")
            columns.add("step")
        if "free_colors" not in columns:
            cursor.execute("ALTER TABLE games ADD COLUMN free_colors TEXT")
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY)"
        )
        state_migration = "game_state_lifecycle_v1"
        cursor.execute(
            "SELECT 1 FROM schema_migrations WHERE name = ?",
            (state_migration,)
        )
        if cursor.fetchone() is None:
            cursor.execute(
                "UPDATE games SET state = ? WHERE state = ?",
                (Game.WAITING, Game.ONGOING)
            )
            cursor.execute(
                "INSERT INTO schema_migrations(name) VALUES(?)",
                (state_migration,)
            )
        cursor.execute("SELECT id FROM games WHERE free_colors IS NULL")
        for (game_id,) in cursor.fetchall():
            cursor.execute(
                "SELECT color FROM players WHERE game_id = ?",
                (game_id,)
            )
            assigned_colors = {
                Path(row[0]).stem for row in cursor.fetchall()
            }
            free_colors = [
                color
                for color in Game.PLAYER_COLORS
                if color not in assigned_colors
            ]
            cursor.execute(
                "UPDATE games SET free_colors = ? WHERE id = ?",
                (json.dumps(free_colors), game_id)
            )
        con.commit()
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
            level INTEGER DEFAULT 3,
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
            INSERT OR REPLACE INTO games(id, state, step, started_at, next_payout, free_colors)
            VALUES(?, ?, ?, DATETIME('now'), DATETIME('now', ?), ?)
            ''',
            (
                game.chatID,
                game.getState(),
                game.step,
                f'+{game.step} hours',
                json.dumps(game.getFreeColors()),
            )
            )
            con.commit()
            cursor.close()
            con.close()

    async def getFreeColor(self, gameId: int) -> str | None:
        async with self.__lock:
            con = self.__connect()
            cursor = con.cursor()
            try:
                cursor.execute("BEGIN IMMEDIATE")
                cursor.execute(
                    "SELECT free_colors FROM games WHERE id = ?",
                    (gameId,)
                )
                game_row = cursor.fetchone()
                if game_row is None:
                    raise LookupError(f"Game {gameId} was not found")

                free_colors = json.loads(game_row[0])
                game = Game(gameId, free_colors=free_colors)
                color = game.takeFreeColor()
                if color is None:
                    con.commit()
                    return None

                cursor.execute(
                    "UPDATE games SET free_colors = ? WHERE id = ?",
                    (json.dumps(game.getFreeColors()), gameId)
                )
                con.commit()
                return color
            except Exception:
                con.rollback()
                raise
            finally:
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
            color = Path(target.getColor()).stem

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

    async def deletePlayer(self, player_id: str) -> None:
        async with self.__lock:
            con = self.__connect()
            try:
                cursor = con.cursor()
                cursor.execute("DELETE FROM players WHERE id = ?", (player_id,))
                if cursor.rowcount == 0:
                    raise LookupError(f"Player {player_id} was not found")
                con.commit()
            finally:
                con.close()

    async def deletePlayersInGame(self, game_id: int) -> None:
        async with self.__lock:
            con = self.__connect()
            try:
                cursor = con.cursor()
                cursor.execute("DELETE FROM players WHERE game_id = ?", (game_id,))
                con.commit()
            finally:
                con.close()

    async def getPlayersInGame(self, gameId : int):
        async with self.__lock:
            con = self.__connect()
            cursor = con.cursor()
            cursor.execute(
                "SELECT * FROM players WHERE game_id = ?",
                (gameId,)
            )
            res = cursor.fetchall()
            cursor.close()
            con.close()
            playersInGame : list[Tank] = []

            for entry in res:
                newPlayer : Tank = Tank(entry[1], entry[2], entry[3], entry[4], entry[6], entry[7], entry[8], Path(entry[9]).stem,)
                playersInGame.append(newPlayer)

            return playersInGame
                

    async def getGame(self, id : int) -> Game:
        async with self.__lock:
            con = self.__connect()
            cursor = con.cursor()

            cursor.execute(
            'SELECT id, step, free_colors, state FROM games WHERE id = ?',
            (id,)
            )

            game = cursor.fetchone()

            cursor.close()
            con.close()

            if game is None:
                raise LookupError(f"Game {id} was not found")

            return Game(
                game[0],
                game[1],
                json.loads(game[2]),
                game[3] or Game.WAITING,
            )

    async def updateGameState(self, game_id: int, state: str) -> None:
        async with self.__lock:
            con = self.__connect()
            try:
                cursor = con.cursor()
                cursor.execute(
                    "UPDATE games SET state = ? WHERE id = ?",
                    (state, game_id)
                )
                if cursor.rowcount == 0:
                    raise LookupError(f"Game {game_id} was not found")
                con.commit()
            finally:
                con.close()

    async def nextPayout(self, id : int) -> str | None:
        async with self.__lock:
            con = self.__connect()
            cursor = con.cursor()

            cursor.execute(
                'SELECT next_payout FROM games WHERE id = ?',
                (id,)
            )

            time = cursor.fetchone()

            cursor.close()
            con.close()

            return None if time is None else time[0]

    async def getDueGameIds(self) -> list[int]:
        async with self.__lock:
            con = self.__connect()
            try:
                cursor = con.cursor()
                cursor.execute(
                    """
                    SELECT id FROM games
                    WHERE state = ?
                        AND next_payout IS NOT NULL
                        AND next_payout <= DATETIME('now')
                    ORDER BY id
                    """,
                    (Game.ONGOING,),
                )
                return [row[0] for row in cursor.fetchall()]
            finally:
                con.close()

    async def awardDuePayout(self, game_id: int) -> str | None:
        async with self.__lock:
            con = self.__connect()
            cursor = con.cursor()
            try:
                cursor.execute("BEGIN IMMEDIATE")
                cursor.execute(
                    """
                    SELECT COALESCE(step, 240) FROM games
                    WHERE id = ?
                        AND state = ?
                        AND next_payout IS NOT NULL
                        AND next_payout <= DATETIME('now')
                    """,
                    (game_id, Game.ONGOING),
                )
                game = cursor.fetchone()
                if game is None:
                    return None

                interval = f"+{game[0]} hours"
                cursor.execute(
                    """
                    UPDATE players SET ap = ap + 1
                    WHERE game_id = ? AND is_alive = 1
                    """,
                    (game_id,),
                )
                cursor.execute(
                    "UPDATE games SET next_payout = DATETIME('now', ?) WHERE id = ?",
                    (interval, game_id),
                )
                cursor.execute(
                    "SELECT next_payout FROM games WHERE id = ?",
                    (game_id,),
                )
                next_payout = cursor.fetchone()[0]
                con.commit()
                return next_payout
            finally:
                cursor.close()
                con.close()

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

            return Tank(
                player[1],
                player[2],
                player[3],
                player[4],
                player[6],
                player[7],
                player[8],
                Path(player[9]).stem,
            )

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
            





    
        



