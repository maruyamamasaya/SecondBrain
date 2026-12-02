import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from static_assets import prepare_static_assets, asset_cache_control


class StaticAssetsTests(unittest.TestCase):
    def test_change_only_versions_changed_image_and_preserves_previous_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / 'source'; output = root / 'output'
            source.mkdir(); (source / 'one.svg').write_text('<svg>first</svg>'); (source / 'two.jpg').write_bytes(b'photo')
            first = prepare_static_assets(source, output)
            self.assertEqual(first, prepare_static_assets(source, root / 'same'))
            (source / 'one.svg').write_text('<svg>second</svg>')
            second = prepare_static_assets(source, output)
            self.assertNotEqual(first['one.svg'], second['one.svg'])
            self.assertEqual(first['two.jpg'], second['two.jpg'])
            self.assertEqual((output / first['one.svg']).read_text(), '<svg>first</svg>')
            self.assertEqual((output / second['one.svg']).read_text(), '<svg>second</svg>')
            for original, url in second.items():
                self.assertIn(hashlib.sha256((source / original).read_bytes()).hexdigest(), url)

    def test_literal_references_in_html_css_js_and_dynamic_catalog_use_same_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / 'source'; output = root / 'output'
            (source / 'css').mkdir(parents=True); (source / 'persona-headers').mkdir()
            (source / 'persona-headers/dawn.svg').write_text('<svg/>')
            (source / 'masaya-avatar.jpg').write_bytes(b'avatar')
            (source / 'index.html').write_text('<img src="persona-headers/dawn.svg#part"><img src="https://external.test/pic.jpg">')
            (source / 'css/theme.css').write_text("a{background:url(../persona-headers/dawn.svg)} b{background:url('../masaya-avatar.jpg')}")
            (source / 'sample.js').write_text("fetch('masaya-avatar.jpg');const external='https://external.test/pic.jpg';")
            catalog = Path(__file__).resolve().parents[1] / 'admin/persona-headers.js'
            (source / 'persona-headers.js').write_bytes(catalog.read_bytes())
            urls = prepare_static_assets(source, output)
            self.assertIn(urls['persona-headers/dawn.svg'] + '#part', (output / 'index.html').read_text())
            self.assertIn('https://external.test/pic.jpg', (output / 'index.html').read_text())
            self.assertIn('../' + urls['persona-headers/dawn.svg'], (output / 'css/theme.css').read_text())
            self.assertIn(urls['masaya-avatar.jpg'], (output / 'sample.js').read_text())
            script = "global.window={};" + (output / 'static-assets.js').read_text() + (output / 'persona-headers.js').read_text() + "console.log(JSON.stringify([window.SecondBrainPersonaHeaders.url('dawn'),window.SecondBrainPersonaHeaders.url('../../bad')]));"
            result = subprocess.check_output(['/opt/homebrew/bin/node', '-e', script], text=True)
            self.assertEqual(json.loads(result), [urls['persona-headers/dawn.svg'], ''])

    def test_cache_policy_and_overlapping_paths(self):
        self.assertEqual(asset_cache_control(Path('static-images/hash/photo.jpg')), 'public, max-age=31536000, immutable')
        self.assertEqual(asset_cache_control(Path('photo.jpg')), 'public, max-age=86400')
        for name in ['index.html', 'static-assets.js', 'config.js']:
            self.assertEqual(asset_cache_control(Path(name)), 'no-store')
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                prepare_static_assets(tmp, Path(tmp) / 'nested')


if __name__ == '__main__':
    unittest.main()
