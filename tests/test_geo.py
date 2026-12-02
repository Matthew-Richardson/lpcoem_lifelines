import unittest

from lpc_lifelines.geo import point_in_geometry


GEOMETRY = {
    "type": "Polygon",
    "coordinates": [[[-108, 37], [-107, 37], [-107, 38], [-108, 38], [-108, 37]]],
}


class GeoTests(unittest.TestCase):
    def test_inside(self):
        self.assertTrue(point_in_geometry(-107.5, 37.5, GEOMETRY))

    def test_outside(self):
        self.assertFalse(point_in_geometry(-106.9, 37.5, GEOMETRY))


if __name__ == "__main__":
    unittest.main()
