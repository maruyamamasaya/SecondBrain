import importlib.util
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('embed_web_icons', ROOT / 'scripts/embed_web_icons.py')
icons = importlib.util.module_from_spec(spec)
spec.loader.exec_module(icons)

class SVGInventory(HTMLParser):
    def __init__(self):
        super().__init__(); self.symbols=[]; self.refs=[]; self.icons=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='symbol': self.symbols.append(attrs['id'])
        if tag=='use': self.refs.append(attrs.get('href',''))
        if tag=='svg' and ('data-ui-icon' in attrs or 'data-aws-icon' in attrs): self.icons.append(attrs)

class WebIconTests(unittest.TestCase):
    def test_embedded_symbols_cover_static_controls_and_official_aws_services(self):
        source=(ROOT/'admin/index.html').read_text(); inventory=SVGInventory();inventory.feed(source)
        self.assertEqual(len(inventory.symbols),69)
        self.assertEqual(len(set(inventory.symbols)),69)
        self.assertGreater(len(inventory.refs),120)
        self.assertTrue(all(ref.startswith('#') and ref[1:] in inventory.symbols for ref in inventory.refs))
        self.assertGreater(sum('data-aws-icon' in a for a in inventory.icons),20)
        self.assertTrue(all(a.get('aria-hidden')=='true' and a.get('focusable')=='false' for a in inventory.icons))
        self.assertIn('AWS Architecture Icons',(ROOT/'admin/icon-licenses.txt').read_text())
        self.assertIn('ISC License',(ROOT/'admin/icon-licenses.txt').read_text())
    def test_generation_is_repeatable_and_preserves_labels(self):
        source=(ROOT/'admin/index.html').read_text()
        generated=icons.decorate_html(source)
        self.assertEqual(icons.decorate_html(generated),generated)
        self.assertEqual(icons.icon_name('ホーム',panel='workspace'),'house')
        self.assertEqual(icons.icon_name('本文をコピー'),'copy')
        self.assertEqual(icons.icon_name('このAIを削除'),'trash-2')
        self.assertIsNone(icons.icon_name('本人',identity='self-profile-avatar'))
    def test_external_or_executable_svg_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'bad.svg'
            for body in ['<script>alert(1)</script>','<path onload="run()"/>','<use href="https://example.com/x.svg"/>']:
                path.write_text('<svg xmlns="http://www.w3.org/2000/svg">'+body+'</svg>')
                with self.assertRaises(ValueError): icons.symbol(path)

if __name__=='__main__': unittest.main()
