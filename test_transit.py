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
