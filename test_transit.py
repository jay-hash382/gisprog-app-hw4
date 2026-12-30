import base64
import gzip
import json
import unittest
from unittest.mock import patch

import transit


def unpack(value):
    return json.loads(gzip.decompress(base64.b64decode(value)))


class TransitTests(unittest.TestCase):
    def test_replay(self):
        frames = unpack(transit.replay())
        self.assertEqual(len(frames), 13)
        self.assertEqual(sum(frames[0][1].values()), 143)

    def test_network(self):
        data = unpack(transit.network())
        self.assertEqual(len(data["exits"]), 390)
        self.assertTrue(data["stops"])

    @patch("transit.requests.get", side_effect=TimeoutError)
    def test_fallback(self, get):
        with patch.dict(transit.retry, clear=True), patch.dict(transit.last, clear=True):
            for gps in [False, True]:
                result = unpack(transit.arrivals(True, gps))
                self.assertFalse(result[1])
                self.assertTrue(result[2])
                self.assertEqual(get.call_count, int(gps))
                for _ in range(2):
                    self.assertEqual(unpack(transit.arrivals(False, gps)), result)
            self.assertEqual(get.call_count, 2)

    @patch("transit.requests.get")
    def test_parking(self, get):
        from datetime import datetime, timezone, timedelta
        with patch.dict(transit.retry, clear=True), patch.dict(transit.last, clear=True):
            lots, spaces, label = unpack(transit.parking(True))
            self.assertGreater(len(lots), 1200)
            self.assertTrue(spaces)
            get.assert_not_called()
            xml = ("<DATA><UPDATETIME>{}</UPDATETIME><PARK><ID>test</ID>"
                   "<AVAILABLECAR>0</AVAILABLECAR><AVAILABLEMOTOR>-9</AVAILABLEMOTOR></PARK></DATA>")
            get.return_value.content = xml.format("Mon Oct 19 10:26:00 CST 2020").encode()
            old = unpack(transit.parking(False))
            self.assertEqual(old[1], {})
            self.assertEqual(old[3]["test"], [0, -9])
            transit.retry.clear()
            now = datetime.now(timezone(timedelta(hours=8)))
            get.return_value.content = xml.format(now.strftime("%a %b %d %H:%M:%S CST %Y")).encode()
            for _ in range(2):
                self.assertEqual(unpack(transit.parking(False))[1]["test"], [0, -9])
            self.assertEqual(get.call_count, 2)
            transit.retry.clear()
            get.side_effect = TimeoutError()
            result = unpack(transit.parking(False))
            self.assertEqual(result[1], {})
            self.assertEqual(result[3]["test"], [0, -9])
            self.assertIn(now.strftime("%Y/%m/%d"), result[4])
            self.assertEqual(len(unpack(transit.parking(True))), 3)
            transit.last.clear()
            transit.retry.clear()
            fallback = unpack(transit.parking(False))
            self.assertEqual(fallback[1], {})
            self.assertEqual(fallback[3], spaces)
            self.assertIn('2026/12/30 21:15', fallback[4])

    @patch("transit.requests.get", side_effect=TimeoutError)
    def test_roadside_snapshot_and_failure(self, get):
        with patch.dict(transit.retry, clear=True), patch.dict(transit.last, clear=True):
            label, rows = unpack(transit.roadside(True))
            get.assert_not_called()
            self.assertEqual(len(rows), 2318)
            self.assertEqual(sum(r[1] is not None for r in rows), 2262)
            self.assertEqual(sum(r[5] is not None for r in rows), 316)
            self.assertEqual(sum(r[5] or 0 for r in rows), 1801)
            self.assertTrue(any(r[5] == 0 for r in rows))
            for _ in range(2):
                status, fallback = unpack(transit.roadside(False))
                self.assertIn("更新失敗", status)
                self.assertEqual(fallback, rows)
            self.assertEqual(get.call_count, 1)

    def test_bus_speed(self):
        fleet = unpack(transit.arrivals(True, True))[2]
        self.assertGreater(len(fleet), 1000)
        self.assertTrue(any(r[4] == 0 for r in fleet))
        self.assertTrue(any(r[4] and r[4] > 0 for r in fleet))
