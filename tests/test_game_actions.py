import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from gameClasses.Field import Field
from gameClasses.Game import Game
from gameClasses.Tank import Tank


class GameActionTests(unittest.IsolatedAsyncioTestCase):
    def make_database(self, players, field):
        return SimpleNamespace(
            getPlayer=AsyncMock(side_effect=players.__getitem__),
            loadField=AsyncMock(return_value=field),
            addPlayer=AsyncMock(),
            deletePlayer=AsyncMock(),
            getPlayersInGame=AsyncMock(return_value=list(players.values())),
            saveField=AsyncMock(),
            updateGameState=AsyncMock(),
        )

    def make_field(self, *players):
        field = Field(10)
        grid = field.getField()
        for player in players:
            x, y = player.getPos()
            grid[x][y] = player.getID()
        return field

    async def test_move_requires_one_cardinal_tile_and_updates_field(self):
        player = Tank(1, 10, 3, 1, 5, 5, 2)
        field = self.make_field(player)
        db = self.make_database({player.getID(): player}, field)
        game = Game(10, 240)

        with patch("infra.Data.DatabaseManager.DatabaseManager", return_value=db):
            moved = await game.moves(player.getID(), (1, 0))

        self.assertTrue(moved)
        self.assertEqual(player.getPos(), (6, 5))
        self.assertEqual(player.getAp(), 0)
        self.assertEqual(field.getTile((5, 5)), "0")
        self.assertEqual(field.getTile((6, 5)), player.getID())
        db.saveField.assert_awaited_once_with(field)
        db.addPlayer.assert_awaited_once_with(player)

    async def test_move_rejects_diagonal_long_zero_and_out_of_bounds_moves(self):
        for position, direction in (
            ((5, 5), (1, 1)),
            ((5, 5), (2, 0)),
            ((5, 5), (0, 0)),
            ((0, 5), (-1, 0)),
        ):
            with self.subTest(position=position, direction=direction):
                player = Tank(1, 10, 3, 1, *position, 2)
                field = self.make_field(player)
                db = self.make_database({player.getID(): player}, field)

                with patch(
                    "infra.Data.DatabaseManager.DatabaseManager",
                    return_value=db,
                ):
                    moved = await Game(10, 240).moves(player.getID(), direction)

                self.assertFalse(moved)
                self.assertEqual(player.getPos(), position)
                self.assertEqual(player.getAp(), 1)
                db.addPlayer.assert_not_awaited()
                db.saveField.assert_not_awaited()

    async def test_move_rejects_occupied_destination_without_spending_ap(self):
        player = Tank(1, 10, 3, 1, 5, 5, 2)
        blocker = Tank(2, 10, 3, 1, 6, 5, 2)
        field = self.make_field(player, blocker)
        db = self.make_database(
            {player.getID(): player, blocker.getID(): blocker},
            field,
        )

        with patch("infra.Data.DatabaseManager.DatabaseManager", return_value=db):
            moved = await Game(10, 240).moves(player.getID(), (1, 0))

        self.assertFalse(moved)
        self.assertEqual(player.getAp(), 1)
        self.assertEqual(player.getPos(), (5, 5))
        self.assertEqual(field.getTile((6, 5)), blocker.getID())
        db.addPlayer.assert_not_awaited()
        db.saveField.assert_not_awaited()

    async def test_attack_requires_visible_occupied_tile_and_persists_damage(self):
        player = Tank(1, 10, 3, 1, 5, 5, 1)
        target = Tank(2, 10, 3, 1, 5, 6, 1)
        field = self.make_field(player, target)
        db = self.make_database(
            {player.getID(): player, target.getID(): target},
            field,
        )

        with patch("infra.Data.DatabaseManager.DatabaseManager", return_value=db):
            attacked = await Game(10, 240).attacks(player.getID(), (5, 6))

        self.assertTrue(attacked)
        self.assertEqual(player.getAp(), 0)
        self.assertEqual(target.getHp(), 2)
        self.assertEqual(db.addPlayer.await_args_list[0].args, (player,))
        self.assertEqual(db.addPlayer.await_args_list[1].args, (target,))

    async def test_lethal_attack_removes_player_and_finishes_game_with_last_player(self):
        player = Tank(1, 10, 3, 1, 5, 5, 1)
        target = Tank(2, 10, 1, 1, 5, 6, 1)
        field = self.make_field(player, target)
        db = self.make_database(
            {player.getID(): player, target.getID(): target},
            field,
        )
        db.getPlayersInGame = AsyncMock(return_value=[player])

        with patch("infra.Data.DatabaseManager.DatabaseManager", return_value=db):
            attacked = await Game(10, 240).attacks(player.getID(), (5, 6))

        self.assertTrue(attacked)
        self.assertEqual("0", field.getTile((5, 6)))
        db.deletePlayer.assert_awaited_once_with(target.getID())
        db.saveField.assert_awaited_once_with(field)
        db.updateGameState.assert_awaited_once_with(10, Game.FINISHED)
        db.addPlayer.assert_awaited_once_with(player)

    async def test_attack_and_aid_reject_targets_outside_visibility(self):
        player = Tank(1, 10, 3, 1, 1, 1, 1)
        target = Tank(2, 10, 3, 0, 10, 10, 1)
        field = self.make_field(player, target)
        db = self.make_database(
            {player.getID(): player, target.getID(): target},
            field,
        )
        game = Game(10, 240)

        with patch("infra.Data.DatabaseManager.DatabaseManager", return_value=db):
            attacked = await game.attacks(player.getID(), (10, 10))
            aided = await game.aid(player.getID(), (10, 10))

        self.assertFalse(attacked)
        self.assertFalse(aided)
        self.assertEqual(player.getAp(), 1)
        self.assertEqual(target.getHp(), 3)
        self.assertEqual(target.getAp(), 0)
        db.addPlayer.assert_not_awaited()

    async def test_aid_grants_ap_and_persists_both_players(self):
        player = Tank(1, 10, 3, 1, 5, 5, 1)
        target = Tank(2, 10, 3, 0, 5, 6, 1)
        field = self.make_field(player, target)
        db = self.make_database(
            {player.getID(): player, target.getID(): target},
            field,
        )

        with patch("infra.Data.DatabaseManager.DatabaseManager", return_value=db):
            aided = await Game(10, 240).aid(player.getID(), (5, 6))

        self.assertTrue(aided)
        self.assertEqual(player.getAp(), 0)
        self.assertEqual(target.getAp(), 1)
        self.assertEqual(db.addPlayer.await_count, 2)

    async def test_upgrade_spends_three_ap_and_rejects_insufficient_ap(self):
        player = Tank(1, 10, 3, 3, 5, 5, 2)
        db = self.make_database({player.getID(): player}, self.make_field(player))

        with patch("infra.Data.DatabaseManager.DatabaseManager", return_value=db):
            upgraded = await Game(10, 240).upgrades(player.getID())

        self.assertTrue(upgraded)
        self.assertEqual(player.getAp(), 0)
        self.assertEqual(player.getLevel(), 3)
        db.addPlayer.assert_awaited_once_with(player)

        player = Tank(1, 10, 3, 2, 5, 5, 2)
        db = self.make_database({player.getID(): player}, self.make_field(player))
        with patch("infra.Data.DatabaseManager.DatabaseManager", return_value=db):
            upgraded = await Game(10, 240).upgrades(player.getID())

        self.assertFalse(upgraded)
        self.assertEqual(player.getAp(), 2)
        self.assertEqual(player.getLevel(), 2)
        db.addPlayer.assert_not_awaited()

    async def test_actions_with_no_ap_do_not_change_state(self):
        player = Tank(1, 10, 3, 0, 5, 5, 1)
        target = Tank(2, 10, 3, 0, 5, 6, 1)
        field = self.make_field(player, target)
        players = {player.getID(): player, target.getID(): target}
        game = Game(10, 240)

        with patch(
            "infra.Data.DatabaseManager.DatabaseManager",
            return_value=self.make_database(players, field),
        ):
            self.assertFalse(await game.moves(player.getID(), (1, 0)))

        with patch(
            "infra.Data.DatabaseManager.DatabaseManager",
            return_value=self.make_database(players, field),
        ):
            self.assertFalse(await game.attacks(player.getID(), (5, 6)))

        with patch(
            "infra.Data.DatabaseManager.DatabaseManager",
            return_value=self.make_database(players, field),
        ):
            self.assertFalse(await game.aid(player.getID(), (5, 6)))

        with patch(
            "infra.Data.DatabaseManager.DatabaseManager",
            return_value=self.make_database(players, field),
        ):
            self.assertFalse(await game.upgrades(player.getID()))

        self.assertEqual(player.getAp(), 0)
        self.assertEqual(player.getPos(), (5, 5))
        self.assertEqual(player.getLevel(), 1)
        self.assertEqual(target.getHp(), 3)
        self.assertEqual(target.getAp(), 0)
