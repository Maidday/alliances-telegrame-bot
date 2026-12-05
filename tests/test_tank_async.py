import unittest

from gameClasses.Field import Field
from gameClasses.Tank import Tank


class TankAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_async_mutators_update_tank_state(self):
        tank = Tank(1, 10, 3, 1, 5, 5, 4)

        await tank.setLevel(6)
        await tank.setPos((7, 8))
        self.assertEqual(tank.getLevel(), 6)
        self.assertEqual(tank.getPos(), (7, 8))
        self.assertEqual(await tank.spendAp(), 0)
        self.assertEqual(await tank.addAp(), 1)
        self.assertFalse(await tank.harm())
        self.assertEqual(tank.getHp(), 2)

    async def test_random_pos_awaits_field_addition(self):
        tank = Tank(1, 10, 3, 1, 0, 0, 4)
        field = Field(10)

        await tank.randomPos(field)

        x, y = tank.getPos()
        self.assertEqual(field.getField()[x][y], tank.getID())

    async def test_upgrade_cannot_make_ap_negative(self):
        tank = Tank(1, 10, 3, 2, 5, 5, 4)

        self.assertFalse(await tank.upgrade())
        self.assertEqual(tank.getAp(), 2)
        self.assertEqual(tank.getLevel(), 4)
