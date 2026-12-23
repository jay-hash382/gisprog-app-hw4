import unittest
from concurrent.futures import ThreadPoolExecutor

import history


class HistoryTests(unittest.TestCase):
    def test_taipei(self):
        info = history.資料概況()
        self.assertEqual((info['快照數'], info['有效站次'], info['未配對站次']), (13, 23491, 39))
        table = history.鄉鎮小時('中山區')
        self.assertEqual(table.小時.dt.hour.tolist(), [20, 21, 22])
        self.assertEqual(table.快照數.tolist(), [4, 6, 3])
        self.assertEqual(table.站次.tolist(), [836, 1254, 627])
        self.assertEqual(table.空車站次.tolist(), [66, 88, 48])

    def test_input_is_a_value(self):
        self.assertTrue(history.鄉鎮小時("中山區' OR '1'='1").empty)

    def test_concurrent(self):
        areas = history.鄉鎮清單()
        expected = {a: history.鄉鎮小時(a) for a in areas}
        self.assertEqual(len(areas), 12)
        with ThreadPoolExecutor(max_workers=6) as pool:
            for area, result in zip(areas * 5, pool.map(history.鄉鎮小時, areas * 5)):
                self.assertTrue(result.equals(expected[area]))


if __name__ == "__main__":
    unittest.main()
