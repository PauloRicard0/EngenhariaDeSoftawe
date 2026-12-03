"""tools/empacotar_release.py: monta o ZIP da release e recusa o que não está pronto."""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]

import empacotar_release as release_tool
import release_fingerprint
import update_center

VERSION = '9.1.2'
REPORT = (f'PCM V{VERSION} — validação automática (tests/run_all.py)\n- static: 3 verificações: OK\n'
          '- python: 3 testes em 1 módulos: OK\n- node: 2 verificações: OK\n')


def write(path, content=b'x'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode('utf-8') if isinstance(content, str) else content)


class Package(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'projeto'
        self.out = Path(self.tmp.name) / 'saida'
        root = self.root
        write(root / 'release.json', json.dumps({'version': VERSION, 'schema': 12, 'update_protocol': 1, 'channel': 'teste'}))
        write(root / 'storage.py', 'SCHEMA_VERSION = 12\n')
        write(root / 'CHANGELOG.md', f'# Histórico\n\n## {VERSION} — 2030-01-01 — teste\n\n- algo\n')
        write(root / 'MANUAL_GERAL_PCM.md', f'## V{VERSION} — teste\n')
        write(root / 'docs' / 'resultados' / f'RESULTADOS_TESTES_V{VERSION}.txt', REPORT)
        write(root / 'app.py', 'print(1)\n')
        write(root / 'static' / 'app.js', 'export {}\n')
        write(root / 'Lancador.exe', b'MZ-lancador')
        write(root / 'SHA256SUMS', hashlib.sha256(b'MZ-lancador').hexdigest() + ' *Lancador.exe\n')
        write(root / 'dados' / 'LEIA-ME.txt', 'sem banco')
        write(root / '.github' / 'workflows' / 'tests.yml', 'name: Testes\n')  # o CI acompanha o projeto
        # o que nunca entra no pacote
        for junk in ['dados/oficina.sqlite3', 'dados/oficina.sqlite3-wal', 'dados/backup.bak', '__pycache__/app.cpython-313.pyc',
                     'tests/__pycache__/x.pyc', 'node_modules/pacote/index.js',
                     '.ruff_cache/0.1/a', 'dist/antigo.zip', 'corporate.json', 'certificados/servidor.pem', 'chave.key',
                     'logs/servidor.log', 'x.sqlite3', 'backups/b.zip']:
            write(root / junk, b'segredo')
        self.stamp_report()

    def stamp_report(self, report=REPORT):
        """Grava o relatório com a impressão digital do código da pasta, como faz tests/run_all.py --report."""
        write(self.root / 'docs' / 'resultados' / f'RESULTADOS_TESTES_V{VERSION}.txt',
              report + f'Código: {release_fingerprint.fingerprint(self.root)}\n')

    def run_tool(self, *extra):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = release_tool.main(['--raiz', str(self.root), '--saida', str(self.out), *extra])
        return code, buffer.getvalue()

    def names(self, archive):
        with zipfile.ZipFile(archive) as z:
            return sorted(z.namelist())

    def test_builds_the_zip_with_the_folder_the_update_center_expects(self):
        code, text = self.run_tool()
        self.assertEqual(code, 0, text)
        archive = self.out / f'PCM-Maity-V{VERSION}.zip'
        self.assertEqual(self.names(archive), sorted('curva-s/' + n for n in [
            '.github/workflows/tests.yml', 'CHANGELOG.md', 'Lancador.exe', 'MANUAL_GERAL_PCM.md', 'SHA256SUMS', 'app.py',
            'dados/LEIA-ME.txt',
            f'docs/resultados/RESULTADOS_TESTES_V{VERSION}.txt', 'release.json', 'static/app.js', 'storage.py']))
        recorded = (self.out / (archive.name + '.sha256')).read_text(encoding='utf-8')
        self.assertEqual(recorded, f'{hashlib.sha256(archive.read_bytes()).hexdigest()} *{archive.name}\n')

    def test_the_update_center_rules_are_the_ones_that_apply(self):
        for name in update_center.EXCLUDE:
            with self.subTest(name=name):
                self.assertTrue(release_tool.excluded(Path(name) / 'qualquer.txt'), name)
        self.assertFalse(release_tool.excluded(Path('corporate.json.example')))
        self.assertFalse(release_tool.excluded(Path('security-policy.json.example')))

    def test_check_only_does_not_write(self):
        code, text = self.run_tool('--check')
        self.assertEqual(code, 0, text)
        self.assertIn('Nada foi gravado', text)
        self.assertFalse(self.out.exists())

    def test_the_label_goes_after_the_version(self):
        code, _ = self.run_tool('--nome', 'Teste-Piloto')
        self.assertEqual(code, 0)
        self.assertTrue((self.out / f'PCM-Maity-V{VERSION}-Teste-Piloto.zip').is_file())

    def test_the_same_folder_gives_the_same_bytes(self):
        self.run_tool()
        first = (self.out / f'PCM-Maity-V{VERSION}.zip').read_bytes()
        other = Path(self.tmp.name) / 'outra'
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            release_tool.main(['--raiz', str(self.root), '--saida', str(other)])
        self.assertEqual((other / f'PCM-Maity-V{VERSION}.zip').read_bytes(), first)

    def refused(self, *fragments):
        code, text = self.run_tool()
        self.assertEqual(code, 1, text)
        self.assertIn('NÃO está pronta', text)
        for fragment in fragments:
            self.assertIn(fragment, text)
        self.assertFalse(self.out.exists(), 'recusou, mas gravou algo')

    def test_refuses_without_the_test_results(self):
        (self.root / 'docs' / 'resultados' / f'RESULTADOS_TESTES_V{VERSION}.txt').unlink()
        self.refused('Falta o arquivo de resultados')

    def test_refuses_results_of_another_version_or_with_failures(self):
        path = self.root / 'docs' / 'resultados' / f'RESULTADOS_TESTES_V{VERSION}.txt'
        write(path, 'PCM V1.0.0 — validação automática\n- python: 3 testes em 1 módulos: OK\n')
        self.refused('não é desta versão')
        write(path, REPORT.replace(': OK', ': FALHOU em test_x'))
        self.refused('registra verificações com falha')

    def test_refuses_a_report_older_than_the_code(self):
        write(self.root / 'app.py', 'print(2)\n')
        self.refused('foi gerado para outro código')

    def test_refuses_a_report_without_fingerprint_or_without_a_step(self):
        write(self.root / 'docs' / 'resultados' / f'RESULTADOS_TESTES_V{VERSION}.txt', REPORT)
        self.refused('impressão digital')
        self.stamp_report(REPORT.replace('- node: 2 verificações: OK\n', ''))
        self.refused('etapa "node"')

    def test_refuses_a_changelog_without_the_version(self):
        write(self.root / 'CHANGELOG.md', '# Histórico\n\n## 1.0.0 — antiga\n')
        self.refused(f'CHANGELOG.md não tem a seção "## {VERSION} — ')

    def test_refuses_an_invalid_release_manifest(self):
        write(self.root / 'release.json', json.dumps({'version': VERSION, 'schema': 12, 'update_protocol': 99}))
        self.refused('release.json')
        write(self.root / 'release.json', json.dumps({'version': VERSION, 'schema': 11, 'update_protocol': 1}))
        self.refused('release.json')

    def test_refuses_an_executable_that_changed_or_is_not_registered(self):
        write(self.root / 'Lancador.exe', b'MZ-outro')
        self.refused('Lancador.exe não bate com o SHA256SUMS')
        write(self.root / 'Lancador.exe', b'MZ-lancador')
        write(self.root / 'Novo.exe', b'MZ-novo')
        self.refused('Novo.exe não está no SHA256SUMS')
        (self.root / 'Novo.exe').unlink()
        (self.root / 'Lancador.exe').unlink()
        self.refused('SHA256SUMS cita Lancador.exe')

    def test_refuses_symbolic_links(self):
        try:
            os.symlink(self.root / 'app.py', self.root / 'atalho.py')
        except (OSError, NotImplementedError):
            self.skipTest('este sistema não cria links simbólicos')
        self.refused('Links simbólicos')

    def test_warns_when_the_manual_does_not_mention_the_version(self):
        write(self.root / 'MANUAL_GERAL_PCM.md', '## V1.0.0\n')
        code, text = self.run_tool('--check')
        self.assertEqual(code, 0, text)
        self.assertIn(f'aviso: O MANUAL_GERAL_PCM.md não cita V{VERSION}', text)


if __name__ == '__main__':
    unittest.main()
