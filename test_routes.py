"""檢查隨 App 部署的路網格式、軌跡和站點對照。"""
from array import array
import gzip
import json
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).parent


class Routes(unittest.TestCase):
    def test_road_index(self):
        with gzip.open(ROOT/'public/taipei-road.bin.gz') as stream:
            n, = struct.unpack('<I', stream.read(4))
            self.assertGreater(n, 100000)
            stream.read(8*n)
            offsets = array('I', stream.read(4*(n+1)))
            edges = array('I', stream.read())
        if sys.byteorder != 'little':
            offsets.byteswap()
            edges.byteswap()
        self.assertEqual(offsets[-1],len(edges))
        self.assertTrue(all(i<=j for i,j in zip(offsets,offsets[1:])))
        self.assertLess(max(edges)>>4,n)
        for m in (1,2,4,8):
            self.assertTrue(any(e&m for e in edges))

    def test_transit_shapes(self):
        def load(file):
            with gzip.open(ROOT/file) as stream:
                return json.load(stream)
        rail = load('public/taipei-rail.json.gz')
        self.assertEqual(len(rail),82)
        self.assertGreater(len(rail['科技大樓|大安']),2)
        bus = load('public/taipei-bus.json.gz')
        self.assertTrue(bus.keys() <= load('network.json.gz')['stops'].keys())
        self.assertGreater(len(bus),750)
        self.assertTrue(all(len(v)>=2 for v in bus.values()))
