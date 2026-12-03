"""Gera MANUAL_GERAL_PCM.html a partir de MANUAL_GERAL_PCM.md (a fonte). Uso: python tools/gerar_manual_html.py

Requer o pacote `markdown` só na máquina de quem mantém a documentação; o sistema não depende dele.
"""
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
STYLE = ("body{font-family:'Segoe UI',Arial,sans-serif;max-width:940px;margin:40px auto;padding:0 24px;line-height:1.65;color:#182c23;"
         "background:#f6f9f7}h1{font-size:2rem;color:#174e36;border-bottom:3px solid #2f8b60;padding-bottom:12px;margin-top:48px}"
         "h2{color:#174e36;border-bottom:1px solid #bccfc4;padding-bottom:6px;margin-top:36px}h3{color:#275a40}a{color:#20674b}"
         "blockquote{margin:16px 0;padding:10px 16px;border-left:4px solid #2f8b60;background:#e8f2ec}table{border-collapse:collapse;"
         "width:100%;background:#fff;font-size:.95rem}td,th{padding:8px 10px;border:1px solid #cddbd3;text-align:left;vertical-align:top}"
         "th{background:#e0ede5}pre{background:#20382d;color:#edf8f0;padding:14px;border-radius:8px;overflow:auto;white-space:pre-wrap}"
         "code{font-family:Consolas,monospace;overflow-wrap:anywhere}li{margin-bottom:6px}@media print{body{max-width:none;"
         "background:#fff;margin:0}pre{color:#000;background:#eee}h2{break-after:avoid}tr{break-inside:avoid}}")


def main():
    import json
    version = json.loads((ROOT / 'release.json').read_text(encoding='utf-8'))['version']
    body = markdown.markdown((ROOT / 'MANUAL_GERAL_PCM.md').read_text(encoding='utf-8'), extensions=['tables', 'fenced_code'])
    html = (f'<!doctype html>\n<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,'
            f'initial-scale=1"><title>PCM Maity | Manual geral V{version}</title><style>{STYLE}</style></head>\n<body>\n'
            f'<!-- Gerado a partir de MANUAL_GERAL_PCM.md (fonte). Não edite este arquivo à mão. -->\n{body}\n</body></html>\n')
    (ROOT / 'MANUAL_GERAL_PCM.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    main()
