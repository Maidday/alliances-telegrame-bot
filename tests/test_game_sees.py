import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from gameClasses.Field import Field
from gameClasses.Game import Game
from gameClasses.Tank import Tank


class GameSeesTests(unittest.IsolatedAsyncioTestCase):
    async def test_returns_square_with_radius_equal_to_level(self):
        tank = Tank(1, 10, 3, 1, 5, 5, 2)
        database = SimpleNamespace(
            getPlayer=AsyncMock(return_value=tank),
            loadField=AsyncMock(return_value=Field("10")),
        )

        with patch(
            "infra.Data.DatabaseManager.DatabaseManager",
            return_value=database,
        ):
            visible = await Game(10, 240).sees(tank.getID())

        expected = [
            (x, y)
            for x in range(3, 8)
            for y in range(3, 8)
        ]
        self.assertEqual(visible, expected)
        database.getPlayer.assert_awaited_once_with(tank.getID())
        database.loadField.assert_awaited_once_with(tank.getGameId())

    async def test_clips_visible_square_to_field_edges(self):
        tank = Tank(1, 10, 3, 1, 0, 0, 1)
        database = SimpleNamespace(
            getPlayer=AsyncMock(return_value=tank),
            loadField=AsyncMock(return_value=Field("10")),
        )

        with patch(
            "infra.Data.DatabaseManager.DatabaseManager",
            return_value=database,
        ):
            visible = await Game(10, 240).sees(tank.getID())

        self.assertEqual(visible, [(0, 0), (0, 1), (1, 0), (1, 1)])
