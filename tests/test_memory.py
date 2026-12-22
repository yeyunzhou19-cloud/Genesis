import unittest

from genesis.memory import Memory


class MemoryTests(unittest.TestCase):
    def test_correct_one_event_once(self):
        m = Memory(3)
        p = (1, 2, 3, 4, 5)
        ticket = m.write(p, 6)
        m.write(p, 6)
        m = Memory.restore(m.dump())
        self.assertTrue(m.confirm(ticket, 7))
        self.assertFalse(m.confirm(ticket, 8))
        for n in range(2, 6):
            self.assertEqual(m.read(p[-n:]), {6: 1, 7: 1})
        self.assertFalse(Memory.restore(m.dump()).confirm(ticket, 8))

    def test_stale(self):
        m = Memory(1)
        old = m.write([1, 2], 3)
        m.write([1, 2], 4)
        m = Memory.restore(m.dump())
        self.assertFalse(m.confirm(old, 9))
        self.assertEqual(m.read([1, 2]), {4: 1})

    def test_routing(self):
        m = Memory(2)
        m.write([1, 2, 3], 4)
        m.write([9, 2, 3], 5)
        self.assertEqual(m.read([1, 2, 3]), {4: 1})
        self.assertEqual(m.read([0, 2, 3]), {4: 1, 5: 1})
        self.assertFalse(m.read([1, 0, 3]))
        self.assertFalse(m.read([2, 4]))
        m.write([1, 9], 8)
        self.assertEqual(m.read([1, 2, 3]), {5: 1})
        self.assertNotIn((1, 2, 3), m.index)

    def test_read_only(self):
        m = Memory(2)
        m.write([3, 4], 1)
        before = m.dump()
        m.read([3, 4]).clear()
        self.assertEqual(m.read([3, 4]), {1: 1})
        self.assertEqual(before, m.dump())
