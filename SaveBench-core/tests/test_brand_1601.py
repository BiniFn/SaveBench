"""Keep SaveBench branding and the upstream license notice visible."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
ATTRIBUTION = 'Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)'
ASTRAXO_ATTRIBUTION = 'Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN'
SOURCE_URL = 'https://github.com/NotHGM/save-garage'
MODIFIED = 'unofficial modified version of Save Garage'


class BrandAndNotices(unittest.TestCase):
    def test_required_attribution_is_visible_in_readmes_and_app(self):
        root_readme = (ROOT.parent / 'README.md').read_text('utf-8')
        core_readme = (ROOT / 'README.md').read_text('utf-8')
        credits = (ROOT / 'CREDITS.md').read_text('utf-8')
        index = (ROOT / 'ui' / 'index.html').read_text('utf-8')
        app = (ROOT / 'ui' / 'app.js').read_text('utf-8')
        for source in (root_readme, core_readme, credits, index, app):
            self.assertIn(ATTRIBUTION, source)
            self.assertIn(SOURCE_URL, source)
            self.assertIn(ASTRAXO_ATTRIBUTION, source)

    def test_app_and_setup_identify_this_as_a_modified_build(self):
        root_readme = (ROOT.parent / 'README.md').read_text('utf-8')
        core_readme = (ROOT / 'README.md').read_text('utf-8')
        credits = (ROOT / 'CREDITS.md').read_text('utf-8')
        index = (ROOT / 'ui' / 'index.html').read_text('utf-8')
        app = (ROOT / 'ui' / 'app.js').read_text('utf-8')
        for source in (root_readme, core_readme, credits, index, app):
            self.assertIn(MODIFIED, source)
            self.assertRegex(source.lower(), r'not the (official )?save garage app')

if __name__ == '__main__':
    unittest.main()
