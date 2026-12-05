import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from PIL import Image

from gameClasses.Field import Field
from gameClasses.Tank import Tank
from infra.Graphics.Renderer import Renderer


class RendererTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous_dir = os.getcwd()
        os.chdir(self.temp_dir.name)
        Renderer._instance = None
        self.renderer = Renderer()

    async def asyncTearDown(self):
        Renderer._instance = None
        os.chdir(self.previous_dir)
        self.temp_dir.cleanup()

    async def test_renders_occupied_tile_at_grid_coordinate(self):
        field = Field(12345)
        field.getField()[4][8] = "7_12345"
        player = Tank(7, 12345, 3, 1, 4, 8, 2, "red")
        database = SimpleNamespace(
            loadField=AsyncMock(return_value=field),
            getPlayer=AsyncMock(return_value=player),
        )

        with patch(
            "infra.Data.DatabaseManager.DatabaseManager",
            return_value=database,
        ):
            output = await self.renderer.renderField(12345)

        database.loadField.assert_awaited_once_with(12345)
        database.getPlayer.assert_awaited_once_with("7_12345")

        with Image.open(output) as image:
            red_pixel = image.convert("RGB").getpixel((850, 450))
            white_pixel = image.convert("RGB").getpixel((50, 50))
            rendered = image.convert("RGB")

        self.assertLess(red_pixel[1], 20)
        self.assertLess(red_pixel[2], 20)
        self.assertEqual(white_pixel, (255, 255, 255))
        vertical_line_pixel = rendered.getpixel((0, 50))
        horizontal_line_pixel = rendered.getpixel((50, 0))
        self.assertLess(max(vertical_line_pixel), 10)
        self.assertLess(max(horizontal_line_pixel), 10)
