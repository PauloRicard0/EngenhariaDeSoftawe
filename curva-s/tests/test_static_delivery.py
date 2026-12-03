"""Versão de build dos arquivos estáticos: referências reescritas, cache imutável só para a build atual."""
import os
import tempfile
import unittest
from pathlib import Path

import static_delivery as sd

ROOT = Path(__file__).resolve().parents[1]


class StaticDelivery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name) / 'static'
        self.folder.mkdir()
        (self.folder / 'app.js').write_text("import {a} from '/util.js';\nimport('/office.js?v=10607');\nconst x='/nao-existe.js';\n")
        (self.folder / 'util.js').write_text('export const a=1;\n')
        (self.folder / 'routine.js').write_text("import {a} from './util.js';\nexport {a};\n")
        (self.folder / 'office.js').write_text('export {};\n')
        (self.folder / 'index.html').write_text('<link href="/style.css?v=12100"><script src="/app.js"></script>')
        (self.folder / 'style.css').write_text('body{background:url(/logo.png)}')
        (self.folder / 'logo.png').write_bytes(b'png')

    def test_every_known_reference_gets_the_current_build(self):
        build = sd.build_id(self.folder)
        body = sd.representation(self.folder / 'app.js', '', build)[0].decode()
        self.assertIn(f"'/util.js?v={build}'", body)
        self.assertIn(f"'/office.js?v={build}'", body)  # versão manual antiga é substituída
        self.assertIn("'/nao-existe.js'", body)  # o que não está em static/ fica como está
        html = sd.representation(self.folder / 'index.html', '', build)[0].decode()
        self.assertIn(f'"/style.css?v={build}"', html)
        self.assertIn(f'"/app.js?v={build}"', html)
        css = sd.representation(self.folder / 'style.css', '', build)[0].decode()
        self.assertIn(f'url(/logo.png?v={build})', css)

    def test_relative_imports_get_the_same_url_as_absolute_ones(self):
        # O navegador identifica módulos pela URL: './util.js' e '/util.js?v=…' seriam duas instâncias do módulo.
        build = sd.build_id(self.folder)
        body = sd.representation(self.folder / 'routine.js', '', build)[0].decode()
        self.assertIn(f"from '/util.js?v={build}'", body)

    def test_every_served_module_reference_is_versioned(self):
        import re
        folder = ROOT / 'static'
        build = sd.build_id(folder)
        for path in folder.glob('*.js'):
            body = sd.representation(path, '', build)[0].decode('utf-8')
            refs = re.findall(r'''^\s*(?:import|export)\b[^;'"]*\bfrom\s*['"]([^'"]+)['"]''', body, re.M)
            refs += re.findall(r'''\bimport\(\s*['"]([^'"]+)['"]\s*\)''', body)
            for ref in refs:
                if path.name == "pptxgen-bundle.js" and ref.startswith("node:"):
                    continue  # Recursos internos do Node na distribuição universal.
                self.assertTrue(ref.endswith(f'?v={build}'), f'{path.name}: {ref} sem a versão da build')

    def test_any_change_in_static_changes_the_build(self):
        before = sd.build_id(self.folder)
        self.assertEqual(sd.build_id(self.folder), before)
        path = self.folder / 'util.js'
        path.write_text('export const a=2;\n')
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
        self.assertNotEqual(sd.build_id(self.folder), before)

    def test_only_the_current_build_is_immutable(self):
        build = sd.build_id(self.folder)
        self.assertEqual(sd.cache_control(f'v={build}', build), sd.IMMUTABLE)
        self.assertEqual(sd.cache_control('v=antiga', build), sd.REVALIDATE)
        self.assertEqual(sd.cache_control('', build), sd.REVALIDATE)

    def test_sources_carry_no_manual_version(self):
        # A versão vem do servidor; ?v= escrito à mão envelhece e mistura arquivos de releases diferentes.
        for path in (ROOT / 'static').glob('*'):
            if path.suffix in ('.js', '.css', '.html'):
                self.assertNotRegex(path.read_text(encoding='utf-8'), r'''['"(]/[a-z0-9-]+\.(?:js|css)\?v=''', path.name)

    def test_media_queries_use_only_the_layout_tiers(self):
        import re
        allowed = {380, 480, 700, 980, 1180, 1380, 1590}
        for path in (ROOT / 'static').glob('*'):
            if path.suffix not in ('.css', '.js'):
                continue
            for kind, value in re.findall(r'\((max|min)-width: *(\d+)px\)', path.read_text(encoding='utf-8')):
                width = int(value) - (1 if kind == 'min' else 0)
                self.assertIn(width, allowed, f'{path.name}: ({kind}-width:{value}px) fora das faixas de layout')


if __name__ == '__main__':
    unittest.main()
