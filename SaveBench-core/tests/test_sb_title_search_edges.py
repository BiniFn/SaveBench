"""Regression tests for local title catalogue search."""
import pathlib
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'engine'))
import sb_transfer


class TitleSearchEdges(unittest.TestCase):
    def setUp(self):
        self.items = [
            {'titleId': 'PPSA01234', 'name': 'Example', 'contentId': 'CONTENT', 'platform': 'ps5'},
            {'titleId': 'CUSA01234', 'name': 'Example Two', 'contentId': '', 'platform': 'ps4'},
        ]
        self.catalogue = patch.object(sb_transfer, '_ensure_titles', return_value=({}, self.items))
        self.catalogue.start()
        self.addCleanup(self.catalogue.stop)

    def test_nonfinite_limit_uses_default(self):
        for limit in (float('inf'), float('-inf'), float('nan'), None):
            with self.subTest(limit=limit):
                self.assertEqual(len(sb_transfer.search_titles('Example', limit=limit)), 2)

    def test_normalized_id_and_platform_filter(self):
        results = sb_transfer.search_titles(' ppsa01234_00 ', platform=' PS5 ')
        self.assertEqual([item['titleId'] for item in results], ['PPSA01234'])
        self.assertEqual(sb_transfer.search_titles('PPSA01234', platform='ps4'), [])

    def test_limit_and_result_copies(self):
        results = sb_transfer.search_titles('Example', limit=0)
        self.assertEqual(len(results), 1)
        results[0]['name'] = 'Changed'
        self.assertTrue(all(item['name'] != 'Changed' for item in self.items))


if __name__ == '__main__':
    unittest.main()
