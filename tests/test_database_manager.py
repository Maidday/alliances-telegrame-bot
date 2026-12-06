import json
import os
import sqlite3
import tempfile
import unittest

from gameClasses.Field import Field
from gameClasses.Game import Game
from gameClasses.Tank import Tank
from infra.Data.DatabaseManager import DatabaseManager
class DatabaseManagerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous_dir = os.getcwd()
        os.chdir(self.temp_dir.name)
        DatabaseManager._instance = None

        self.db = DatabaseManager()

    async def asyncTearDown(self):
        DatabaseManager._instance = None
        os.chdir(self.previous_dir)
        self.temp_dir.cleanup()

    async def test_game_round_trip(self):
        game = Game(12345, 7)
        await self.db.addGame(game)
        loaded = await self.db.getGame(game.chatID)

        self.assertEqual(loaded.chatID, game.chatID)
        self.assertEqual(loaded.step, game.step)
        self.assertEqual(loaded.getFreeColors(), game.getFreeColors())
        self.assertTrue(await self.db.gameExists(game.chatID))

    async def test_game_state_round_trip_and_update(self):
        game = Game(12345)
        await self.db.addGame(game)

        loaded = await self.db.getGame(game.chatID)
        self.assertEqual(Game.WAITING, loaded.getState())

        await self.db.updateGameState(game.chatID, Game.ONGOING)
        loaded = await self.db.getGame(game.chatID)
        self.assertTrue(loaded.isOngoing())

    async def test_due_payout_awards_only_alive_players_and_reschedules(self):
        game = Game(12345, 1)
        await self.db.addGame(game)
        await self.db.updateGameState(game.chatID, Game.ONGOING)
        alive_player = Tank(1, game.chatID, 3, 1, 2, 2, 1)
        dead_player = Tank(2, game.chatID, 0, 5, 3, 3, 1)
        await self.db.addPlayer(alive_player)
        await self.db.addPlayer(dead_player)

        connection = sqlite3.connect("Database/allgames.db")
        try:
            connection.execute(
                "UPDATE games SET next_payout = DATETIME('now', '-1 minute') WHERE id = ?",
                (game.chatID,),
            )
            connection.commit()
        finally:
            connection.close()

        self.assertEqual([game.chatID], await self.db.getDueGameIds())
        old_payout = await self.db.nextPayout(game.chatID)
        self.assertIsInstance(old_payout, str)

        next_payout = await self.db.awardDuePayout(game.chatID)

        self.assertIsInstance(next_payout, str)
        self.assertGreater(next_payout, old_payout)
        self.assertEqual(2, (await self.db.getPlayer(alive_player.getID())).getAp())
        self.assertEqual(5, (await self.db.getPlayer(dead_player.getID())).getAp())
        self.assertEqual([], await self.db.getDueGameIds())

    async def test_free_colors_are_allocated_per_game_and_persisted(self):
        game = Game(12345, 7)
        another_game = Game(12346, 7)
        await self.db.addGame(game)
        await self.db.addGame(another_game)

        allocated = [
            await self.db.getFreeColor(game.chatID)
            for _ in range(len(Game.PLAYER_COLORS))
        ]

        self.assertEqual(list(Game.PLAYER_COLORS), allocated)
        self.assertIsNone(await self.db.getFreeColor(game.chatID))
        self.assertEqual([], (await self.db.getGame(game.chatID)).getFreeColors())
        self.assertEqual(
            list(Game.PLAYER_COLORS),
            (await self.db.getGame(another_game.chatID)).getFreeColors(),
        )

    async def test_migrates_existing_game_colors_from_players(self):
        legacy_directory = os.path.join(self.temp_dir.name, "legacy")
        database_directory = os.path.join(legacy_directory, "Database")
        os.makedirs(database_directory)
        connection = sqlite3.connect(
            os.path.join(database_directory, "allgames.db")
        )
        connection.executescript(
            """
            CREATE TABLE games (
                id INTEGER PRIMARY KEY,
                state TEXT,
                started_at TEXT,
                next_payout TEXT,
                step INTEGER
            );
            INSERT INTO games(id, step) VALUES(10, 240);
            CREATE TABLE players (
                id TEXT PRIMARY KEY,
                player_id INTEGER,
                game_id INTEGER,
                hp INTEGER,
                ap INTEGER,
                is_alive INTEGER,
                coordinate_x INTEGER,
                coordinate_y INTEGER,
                level INTEGER,
                color TEXT NOT NULL
            );
            INSERT INTO players(id, player_id, game_id, color)
            VALUES('1_10', 1, 10, 'assets/image/red.webp');
            """
        )
        connection.close()

        os.chdir(legacy_directory)
        DatabaseManager._instance = None
        migrated_db = DatabaseManager()
        migrated_game = await migrated_db.getGame(10)

        self.assertNotIn("red", migrated_game.getFreeColors())
        self.assertEqual(
            len(Game.PLAYER_COLORS) - 1,
            len(migrated_game.getFreeColors()),
        )
        migrated_player = await migrated_db.getPlayer("1_10")
        self.assertEqual("assets/image/red.webp", migrated_player.getColor())

    async def test_migrates_existing_games_without_step_or_state_columns(self):
        legacy_directory = os.path.join(self.temp_dir.name, "legacy_without_step")
        database_directory = os.path.join(legacy_directory, "Database")
        os.makedirs(database_directory)
        connection = sqlite3.connect(
            os.path.join(database_directory, "allgames.db")
        )
        connection.execute(
            """
            CREATE TABLE games (
                id INTEGER PRIMARY KEY,
                started_at TEXT,
                next_payout TEXT,
                free_colors TEXT
            )
            """
        )
        connection.execute(
            "INSERT INTO games(id, free_colors) VALUES(10, ?)",
            (json.dumps(Game.PLAYER_COLORS),),
        )
        connection.commit()
        connection.close()

        os.chdir(legacy_directory)
        DatabaseManager._instance = None
        migrated_db = DatabaseManager()
        existing_game = await migrated_db.getGame(10)

        self.assertEqual(240, existing_game.step)

        new_game = Game(11, 7)
        await migrated_db.addGame(new_game)
        loaded_new_game = await migrated_db.getGame(new_game.chatID)
        self.assertEqual(new_game.step, loaded_new_game.step)

    async def test_migrates_legacy_default_ongoing_state_once(self):
        legacy_directory = os.path.join(self.temp_dir.name, "legacy_ongoing_default")
        database_directory = os.path.join(legacy_directory, "Database")
        os.makedirs(database_directory)
        connection = sqlite3.connect(
            os.path.join(database_directory, "allgames.db")
        )
        connection.execute(
            """
            CREATE TABLE games (
                id INTEGER PRIMARY KEY,
                state TEXT DEFAULT ONGOING,
                started_at TEXT,
                next_payout TEXT,
                step INTEGER,
                free_colors TEXT
            )
            """
        )
        connection.execute(
            "INSERT INTO games(id, step, free_colors) VALUES(10, 240, ?)",
            (json.dumps(Game.PLAYER_COLORS),),
        )
        connection.commit()
        connection.close()

        os.chdir(legacy_directory)
        DatabaseManager._instance = None
        migrated_db = DatabaseManager()
        migrated_game = await migrated_db.getGame(10)
        self.assertEqual(Game.WAITING, migrated_game.getState())

        await migrated_db.updateGameState(10, Game.ONGOING)
        DatabaseManager._instance = None
        reloaded_db = DatabaseManager()
        self.assertTrue((await reloaded_db.getGame(10)).isOngoing())

    async def test_tank_round_trip(self):
        game = Game(12345, 7)
        await self.db.addGame(game)
        color = await self.db.getFreeColor(game.chatID)
        self.assertIsNotNone(color)
        tank = Tank(7, game.chatID, 2, 3, 12, 15, 5, color)
        await self.db.addPlayer(tank)
        loaded = await self.db.getPlayer(tank.getID())

        self.assertEqual(loaded.getPlayerId(), tank.getPlayerId())
        self.assertEqual(loaded.getGameId(), tank.getGameId())
        self.assertEqual(loaded.getHp(), tank.getHp())
        self.assertEqual(loaded.getAp(), tank.getAp())
        self.assertEqual(loaded.getPos(), tank.getPos())
        self.assertEqual(loaded.getLevel(), tank.getLevel())
        self.assertEqual(loaded.getColor(), tank.getColor())
        self.assertEqual(loaded.isDead(), tank.isDead())
        self.assertTrue(await self.db.playerExists(tank.getID()))

    async def test_get_players_in_game(self):
        game = Game(12345, 7)
        await self.db.addGame(game)
        color = await self.db.getFreeColor(game.chatID)
        tank = Tank(7, game.chatID, 2, 1, 4, 5, 4, color)
        await self.db.addPlayer(tank)

        players = await self.db.getPlayersInGame(game.chatID)

        self.assertEqual([tank.getID()], [player.getID() for player in players])
        self.assertEqual([tank.getPos()], [player.getPos() for player in players])

    async def test_field_round_trip(self):
        field = Field(12345)
        field.getField()[4][8] = "7_12345"
        await self.db.saveField(field)
        loaded = await self.db.loadField(field.getGameId())

        self.assertEqual(loaded.getGameId(), field.getGameId())
        self.assertEqual(loaded.getField(), field.getField())
        self.assertTrue(await self.db.fieldExists(field.getGameId()))

    async def test_missing_objects_raise_lookup_error(self):
        with self.assertRaises(LookupError):
            await self.db.getGame(999)
        with self.assertRaises(LookupError):
            await self.db.getPlayer("missing")
        with self.assertRaises(LookupError):
            await self.db.loadField(999)
