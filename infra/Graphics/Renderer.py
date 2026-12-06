from singleton_decorator import singleton
import asyncio
from PIL import Image
from PIL import ImageDraw
import traceback
from pathlib import Path
from gameClasses.Field import Field
from gameClasses.Tank import Tank
from gameClasses.Game import Game

@singleton
class Renderer:
    __lock = asyncio.Lock()

    __cellWidth, __cellHeight = 100, 100
    __bgColor = (255, 255, 255)
    __rows, __cols = 20, 20
    __assetRoot = Path(__file__).resolve().parents[2]
    __whiteImage = __assetRoot / "assets" / "image" / "white.webp"
    

    def __init__(self):
        self.__initFolders()
        pass

    def __initFolders(self):
        try:
            Path("tmp/").mkdir(parents=True, exist_ok=True)
            self.__tmp : str = "tmp/"

        except:
            print(traceback.format_exc)

    async def renderField(self, FieldId : int) -> str:
        from infra.Data.DatabaseManager import DatabaseManager
        db = DatabaseManager()

        async with self.__lock:
            field : Field = await db.loadField(FieldId)

        data = field.getField()

        canvasWidth = self.__cols * self.__cellWidth
        canvasHeight = self.__rows * self.__cellHeight

        grid = Image.new("RGB", (canvasWidth, canvasHeight), self.__bgColor)

        for row in range(self.__rows):
            for col in range(self.__cols):
                path = data[row][col]

                if path == "0":
                    continue

                async with self.__lock:
                    player = await db.getPlayer(path)
                imagePath = self.__resolveAssetPath(player.getColor())

                img = Image.open(imagePath).convert("RGB")
                img = img.resize((self.__cellWidth, self.__cellHeight))

                x = col * self.__cellWidth
                y = row * self.__cellHeight
                grid.paste(img, (x, y))

        draw = ImageDraw.Draw(grid)
        for row in range(self.__rows + 1):
            y = row * self.__cellHeight
            draw.line((0, y, canvasWidth, y), fill="black", width=5)
        for col in range(self.__cols + 1):
            x = col * self.__cellWidth
            draw.line((x, 0, x, canvasHeight), fill="black", width=5)

        output = Path("tmp") / f"{FieldId}.jpg"
        output.parent.mkdir(parents=True, exist_ok=True)
        grid.save(output)
        return str(output)

    def __resolveAssetPath(self, path: str) -> Path:
        assetPath = Path(path)
        if assetPath.is_absolute():
            return assetPath
        return self.__assetRoot / assetPath

    async def renderFieldForPlayer(self, playerId: str) -> str:
        async with self.__lock:
            from infra.Data.DatabaseManager import DatabaseManager
            db = DatabaseManager()

            player: Tank = await db.getPlayer(playerId)

            field: Field = await db.loadField(player.getGameId())
            game: Game = await db.getGame(player.getGameId())

            sees = await game.sees(playerId)

        with Image.open(await self.renderField(field.getGameId())) as fieldImage:
            renderedField = fieldImage.convert("RGBA")

        with Image.open(self.__resolveAssetPath("assets/image/red.webp")) as redImage:
            overlay = redImage.convert("RGBA").resize(
                (self.__cellWidth, self.__cellHeight)
            )
        overlay.putalpha(128)

        for row, col in sees:
            renderedField.alpha_composite(
                overlay,
                (col * self.__cellWidth, row * self.__cellHeight),
            )

        output = Path("tmp") / f"{playerId}.jpg"
        output.parent.mkdir(parents=True, exist_ok=True)
        renderedField.convert("RGB").save(output)
        return str(output)






    