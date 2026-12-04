import os
import tempfile
import unittest

from gameClasses.Field import Field
from gameClasses.Tank import Tank
from infra.Data.DatabaseManager import DatabaseManager


class DatabaseManagerFieldTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        manager_class = DatabaseManager.__wrapped__
        self.manager = object.__new__(manager_class)
        self.manager._DatabaseManager__db = os.path.join(
            self.temp_dir.name, "test.db"
        )
        self.manager._DatabaseManager__initFieldsSheet()

    async def asyncTearDown(self):
        self.temp_dir.cleanup()

    async def test_save_and_load_field_preserves_grid(self):
        field = Field("123")
        tank = Tank(42, 123, 3, 1, 7, 9)
        self.assertTrue(await field.addPlayer(tank))

        await self.manager.saveField(field)
        loaded = await self.manager.loadField(123)

        self.assertEqual(loaded.getGameId(), "123")
        self.assertEqual(loaded.to_data(), field.to_data())
        self.assertFalse(await loaded.addPlayer(tank))

    async def test_load_missing_field_raises_lookup_error(self):
        with self.assertRaisesRegex(LookupError, "Field for game 999 was not found"):
            await self.manager.loadField(999)
