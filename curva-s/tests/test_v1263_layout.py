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

    def test_reliability_is_one_item_in_the_tv_catalog(self):
        self.assertNotIn('reliability', layout.DEFAULT_TV_SECTIONS)   # não entram sozinhas em TVs já configuradas
        js = (ROOT / 'static' / 'tv-layout.js').read_text(encoding='utf-8')
        for key in ('costs', 'reliability', 'week_occupancy'):
            self.assertIn(key + ':', js)
        for legacy in layout.LEGACY_RELIABILITY_TV_SECTIONS:
            self.assertNotIn(legacy + ':', js)
            self.assertNotIn(legacy, layout.TV_SECTIONS)

    def test_legacy_tv_reports_consolidate_without_reordering_other_screens(self):
        schedule = [{'start': '22:00', 'end': '05:00', 'screen': 'rel_times'},
                    {'start': '09:00', 'end': '10:30', 'screen': 'rel_story_profile'}]
        saved = {'tv': {'playlist_version': 3, 'explicitPlaylist': True, 'showCostGroups': False,
                        'playlist': ['overview', 'rel_times', 'costs', 'rel_groups', 'week_occupancy', 'reliability'],
                        'profiles': {
                            'gestor': {'playlist': ['rel_story_profile', 'costs', 'rel_times'],
                                       'durations': {'rel_times': 30, 'rel_story_profile': 45, 'costs': 20},
                                       'schedule': schedule},
                            'tv': {'playlist': ['rel_story_balance', 'reliability', 'rel_fleets'],
                                   'durations': {'rel_story_balance': 20, 'reliability': 55}}}}}
        tv = layout.current({'layout': saved})['tv']
        self.assertEqual(tv['playlist'], ['overview', 'reliability', 'costs', 'week_occupancy'])
        self.assertFalse(tv['showCostGroups'])
        gestor = tv['profiles']['gestor']
        self.assertEqual(gestor['playlist'], ['reliability', 'costs'])
        self.assertEqual(gestor['durations'], {'reliability': 45, 'costs': 20})
        self.assertEqual(gestor['schedule'], [{**slot, 'screen': 'reliability'} for slot in schedule])
        self.assertEqual(tv['profiles']['tv']['durations'], {'reliability': 55})
        self.assertEqual(layout.current({'layout': {'tv': tv}})['tv'], tv)
        with self.assertRaisesRegex(ValueError, 'Cada tela'):
            layout.normalize_layout({'tv': {'playlist': ['costs', 'rel_times', 'costs']}})

    def test_print_stylesheet_is_linked_for_print_only(self):
        html = (ROOT / 'static' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('href="/print.css" media="print"', html)
        css = (ROOT / 'static' / 'style.css').read_text(encoding='utf-8')
        self.assertIn('button:not(:is(.kpi-link', css)    # botões que carregam informação continuam no papel
        self.assertNotIn('overflow-wrap:anywhere}\n thead', css)
