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
            data = {"park": [{"id": "test", "availablecar": 0, "availablemotor": -9}],
                    "UPDATETIME": "Mon Oct 19 10:26:00 CST 2020"}
            get.return_value.json.return_value = {"data": data}
            old = unpack(transit.parking(False))
            self.assertEqual(old[1], {})
            self.assertEqual(old[3]["test"], [0, -9])
            transit.retry.clear()
            now = datetime.now(timezone(timedelta(hours=8)))
            data["UPDATETIME"] = now.strftime("%a %b %d %H:%M:%S CST %Y")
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
            self.assertEqual(len(unpack(transit.parking(False))), 3)
