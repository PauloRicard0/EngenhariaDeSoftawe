"""12.6.3: catálogo de Layout cobre todas as páginas do menu; migração da Central de segurança; telas novas do Modo TV."""
import re
import json
import unittest
from pathlib import Path

import layout
import page_content

ROOT = Path(__file__).resolve().parents[1]


class Catalog(unittest.TestCase):
    def test_every_menu_page_is_in_the_catalog(self):
        app = (ROOT / 'static' / 'app.js').read_text(encoding='utf-8')
        self.assertIn("import {MENUS,HEADINGS} from './page-registry.js'", app)
        self.assertIn('const menus=MENUS;', app)
        registry = (ROOT / 'static' / 'page-registry.js').read_text(encoding='utf-8')
        block = registry[registry.index('export const MENUS=['):registry.index('];', registry.index('export const MENUS=['))]
        ids = set(re.findall(r"\['([a-z][\w-]*)','", block))
        self.assertTrue({'reliability', 'week', 'cronograma-reforma', 'performance'} <= ids)
        self.assertEqual(ids - set(page_content.PAGES), set(), 'página do menu sem entrada no catálogo do Layout')

    def test_block_ids_and_selectors(self):
        for page, (label, blocks) in page_content.PAGES.items():
            ids = [b[0] for b in blocks]
            self.assertEqual(len(ids), len(set(ids)), page)
            for block_id, name, selector in blocks:
                self.assertTrue(name and selector, (page, block_id))

    def test_visible_blocks_match_the_server_catalog(self):
        source=(ROOT/'static/page-content.js').read_text(encoding='utf-8')
        catalog=source.split('const PAGE_CONTENT = ',1)[1].split(';\nexport const CONTENT_ROLES',1)[0]
        self.assertEqual(json.loads(catalog),json.loads(json.dumps(page_content.PAGES)))

    def test_security_page_moves_to_performance(self):
        self.assertNotIn('security', page_content.PAGES)
        self.assertEqual(page_content.normalize({'gestor': {'security': {'traffic': False}}}), {'gestor': {'performance': {'traffic': False}}})
        self.assertEqual(page_content.normalize_presentation({'geral': {'security': {'activity': {'order': 2}}}}),
                         {'geral': {'performance': {'activity': {'order': 2}}}})
        self.assertEqual(page_content.normalize_texts({'security': {'menu': 'x'}, 'reliability': {'menu': 'Indicadores'}}),
                         {'reliability': {'menu': 'Indicadores'}})
        # Um layout salvo na 12.6.2 com a página antiga continua válido.
        saved = layout.normalize_layout({'page_content': {'geral': {'security': {'activity': False}}}})
        self.assertEqual(saved['page_content'], {'geral': {'performance': {'activity': False}}})

    def test_new_tv_screens(self):
        result = layout.normalize_layout({'tv': {'playlist': ['reliability', 'week_occupancy', 'reliability_critical'],
                                                 'profiles': {'gestor': {'playlist': ['reliability'], 'durations': {'reliability': 40}}}}})
        self.assertEqual(result['tv']['playlist'], ['reliability', 'week_occupancy', 'reliability_critical'])
        self.assertNotIn('reliability', layout.DEFAULT_TV_SECTIONS)   # não entram sozinhas em TVs já configuradas
        js = (ROOT / 'static' / 'tv-layout.js').read_text(encoding='utf-8')
        for key in ('reliability', 'reliability_critical', 'week_occupancy'):
            self.assertIn(key + ':', js)

    def test_print_stylesheet_is_linked_for_print_only(self):
        html = (ROOT / 'static' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('href="/print.css" media="print"', html)
        css = (ROOT / 'static' / 'style.css').read_text(encoding='utf-8')
        self.assertIn('button:not(:is(.kpi-link', css)    # botões que carregam informação continuam no papel
        self.assertNotIn('overflow-wrap:anywhere}\n thead', css)
