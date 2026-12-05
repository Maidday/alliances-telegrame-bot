import os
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

        # Reset the singleton so this test class uses the temporary database.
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
        self.assertTrue(await self.db.gameExists(game.chatID))

    async def test_tank_round_trip(self):
        tank = Tank(7, 12345, 2, 3, 12, 15, 5)
        await self.db.addPlayer(tank)
        loaded = await self.db.getPlayer(tank.getID())

        self.assertEqual(loaded.getPlayerId(), tank.getPlayerId())
        self.assertEqual(loaded.getGameId(), tank.getGameId())
        self.assertEqual(loaded.getHp(), tank.getHp())
        self.assertEqual(loaded.getAp(), tank.getAp())
        self.assertEqual(loaded.getPos(), tank.getPos())
        self.assertEqual(loaded.getLevel(), tank.getLevel())
        self.assertEqual(loaded.isDead(), tank.isDead())
        self.assertTrue(await self.db.playerExists(tank.getID()))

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
