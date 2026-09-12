import json
from pathlib import Path
import tempfile
import unittest

from run_eight_official_forever import active_candidates


class SelectionTests(unittest.TestCase):
    def test_selection_keeps_historical_catalog(self):
        catalog = [dict(key='old'), dict(key='new')]
        with tempfile.TemporaryDirectory() as tmp:
            selection = Path(tmp)/'active.json'
            selection.write_text('["new"]', encoding='utf-8')
            self.assertEqual(active_candidates(catalog, selection), [catalog[1]])
            self.assertEqual(len(catalog), 2)

    def test_bad_selection_cannot_start_unintended_strategies(self):
        with tempfile.TemporaryDirectory() as tmp:
            selection = Path(tmp)/'active.json'
            for value in ([], ['unknown'], ['new', 'new'], 'new', [1]):
                selection.write_text(json.dumps(value), encoding='utf-8')
                with self.assertRaises(ValueError):
                    active_candidates([dict(key='new')], selection)


if __name__ == '__main__':
    unittest.main()
