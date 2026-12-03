"""Planta editável da Oficina 3D e configuração de layout (aparência)."""
import copy
import http.cookiejar
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from http.server import ThreadingHTTPServer

import layout as look
import office_catalog
import planning
from app import API, Store
from fixtures import populate_fixture


class Quiet(API):
    def log_message(self, *a): pass
    def log_request(self, *a, **k): pass


class Appearance(unittest.TestCase):
    def test_defaults_round_trip_and_fill_missing_sections(self):
        self.assertEqual(look.normalize_layout(None), look.DEFAULT_LAYOUT)
        self.assertEqual(look.normalize_layout(look.DEFAULT_LAYOUT), look.DEFAULT_LAYOUT)
        partial = look.normalize_layout({'preset': 'grafite', 'colors': {'done': '#00AA55'}})
        self.assertEqual(partial['preset'], 'grafite')
        self.assertEqual(partial['colors']['done'], '#00aa55')
        self.assertEqual(partial['font'], look.DEFAULT_LAYOUT['font'])

    def test_rejects_values_outside_the_allowed_lists_and_ranges(self):
        bad = [{'preset': 'neon'}, {'colors': {'accent': 'red'}}, {'colors': {'done': 'auto'}},
               {'font': {'family': 'Comic Sans'}}, {'font': {'scale': 300}}, {'font': {'tabular': 'sim'}},
               {'icons': {'stroke': 9}}, {'icons': {'size': 'xl'}}, {'density': 'denso'}, {'radius': -1},
               {'tv': {'dwell': 1}}, {'tv': {'autoplay': 1}}, {'plant': {'palette': 'rosa'}}, 'texto',
               {'refresh': 5}, {'refresh': 301}, {'refresh': 'rápido'}, {'refresh': True}]
        for value in bad:
            with self.subTest(value=value), self.assertRaises(ValueError):
                look.normalize_layout(value)

    def test_tv_playlist_keeps_order_and_rejects_empty_duplicate_or_unknown_screens(self):
        self.assertEqual(look.normalize_layout({'tv': {'dwell': 20}})['tv']['playlist'], list(look.DEFAULT_TV_SECTIONS))
        for valid in (['plant', 'late', 'overview'], ['fleets', 'schedule', 'costs', 'completed'], ['completed']):
            self.assertEqual(look.normalize_layout({'tv': {'playlist': valid}})['tv']['playlist'], valid)
        for playlist in ([], ['plant', 'plant'], ['gantt'], ['plant', {}], 'plant'):
            with self.subTest(playlist=playlist), self.assertRaises(ValueError):
                look.normalize_layout({'tv': {'playlist': playlist}})

    def test_tv_plant_queue_visibility_defaults_on_and_keeps_the_playlist(self):
        legacy = {'tv': {'playlist': ['plant', 'queue']}}
        self.assertIs(look.current({'layout': legacy})['tv']['showPlantQueue'], True)
        legacy['tv']['showPlantQueue'] = False
        saved = look.normalize_layout(legacy)
        self.assertIs(look.current({'layout': saved})['tv']['showPlantQueue'], False)
        self.assertEqual(saved['tv']['playlist'], ['plant', 'queue'])
        with self.assertRaises(ValueError):
            look.normalize_layout({'tv': {'showPlantQueue': 'false'}})

    def test_tv_podium_sections_join_legacy_curve_playlists_only_once(self):
        legacy = {'tv': {'playlist': ['plant', 'groups', 'overview', 'flow']}}
        self.assertEqual(look.current({'layout': legacy})['tv']['playlist'],
                         ['plant', 'groups', 'overview', 'podium_team', 'podium_group', 'flow'])
        legacy['tv']['playlist'] = ['plant', 'sectors', 'flow']
        self.assertEqual(look.current({'layout': legacy})['tv']['playlist'],
                         ['plant', 'sectors', 'podium_team', 'podium_group', 'flow'])
        legacy['tv']['playlist'] = ['plant', 'flow']
        self.assertEqual(look.current({'layout': legacy})['tv']['playlist'], ['plant', 'flow'])

        saved = look.normalize_layout({'tv': {'playlist': ['overview', 'podium_team']}})
        self.assertEqual(look.current({'layout': saved})['tv']['playlist'], ['overview', 'podium_team'])

    def test_data_refresh_interval_is_configurable_within_limits(self):
        self.assertEqual(look.DEFAULT_LAYOUT['refresh'], 30)
        self.assertEqual(look.normalize_layout(None)['refresh'], 30)
        self.assertEqual(look.normalize_layout({'refresh': 10})['refresh'], 10)
        self.assertEqual(look.normalize_layout({'refresh': 300})['refresh'], 300)
        self.assertEqual(look.normalize_layout({'refresh': 45.4})['refresh'], 45)

    def test_no_value_can_break_out_of_a_css_declaration(self):
        with self.assertRaises(ValueError):
            look.normalize_layout({'colors': {'accent': '#123456;} body{display:none'}})


class EquipmentLooks(unittest.TestCase):
    def test_looks_are_normalized_sorted_and_empty_classes_dropped(self):
        result = office_catalog.normalize_looks({'classes': {'  Tratores   leves ': {'model': 'car', 'icon': ''},
                                                             'Caminhões': {'icon': '19_caminhao_bau'}, 'Vazio': {}}})
        self.assertEqual(result, {'classes': {'Caminhões': {'icon': '19_caminhao_bau'}, 'Tratores leves': {'model': 'car'}}})
        self.assertEqual(office_catalog.normalize_looks(None), {'classes': {}})
        self.assertEqual(office_catalog.normalize_looks(result), result)

    def test_rejects_unknown_models_icons_names_and_shapes_of_data(self):
        bad = ['texto', {'classes': []}, {'classes': {'A': 'car'}}, {'classes': {'A': {'model': 'cubo'}}},
               {'classes': {'A': {'icon': '27_box_mecanica'}}}, {'classes': {'': {'model': 'car'}}},
               {'classes': {'x' * 81: {'model': 'car'}}}, {'classes': {'A\x00B': {'model': 'car'}}},
               {'classes': {f'C{index}': {'model': 'car'} for index in range(201)}}]
        for value in bad:
            with self.subTest(value=str(value)[:60]), self.assertRaises(ValueError):
                office_catalog.normalize_looks(value)

    def test_vinasse_and_shelter_art_are_selectable(self):
        expected = {'42_area_vivencia':'shelter', '43_aplicador_vinhaca_nonino':'applicator',
                    '44_tanque_vinhaca':'vinasse-tank'}
        models = {key:kind for key, _, kind in office_catalog.ICONS['fleet']}
        for key,kind in expected.items():
            self.assertEqual(office_catalog.icon(key,'fleet'),key)
            self.assertEqual(office_catalog.model(kind),models[key])
            self.assertTrue((Path(office_catalog.__file__).parent/'static'/'office-icons'/f'{key}.webp').is_file())
        self.assertEqual(office_catalog.icon('42_area_vivencia','box'),'42_area_vivencia')

    def test_every_catalog_icon_points_to_an_available_model(self):
        keys = {key for key, _ in office_catalog.MODELS}
        self.assertEqual(len(keys), len(office_catalog.MODELS))
        self.assertTrue({model for _, _, model in office_catalog.ICONS['fleet']} <= keys)
        for key in ('car', 'bike', 'tanker', 'generic'):
            self.assertIn(key, keys)


class PlantRules(unittest.TestCase):
    def plant(self):
        return copy.deepcopy(office_catalog.DEFAULT_PLANT)

    def test_default_plant_is_valid_and_exposes_linkable_positions_only(self):
        saved = office_catalog.normalize_plant(self.plant())
        self.assertEqual(len(saved['zones']), 23)
        self.assertEqual(saved['columns'], 12)
        positions = office_catalog.positions(saved)
        self.assertNotIn('predio-pcm', positions)
        self.assertNotIn('indisponivel-fundo', positions)
        self.assertIn('caminhoes', positions)

    def test_rejects_overlap_grid_violations_and_duplicates(self):
        overlap = self.plant(); overlap['zones'][1]['x'] = 0
        off_grid = self.plant(); off_grid['zones'][1]['w'] = 1.3
        outside = self.plant(); outside['zones'][1].update(x=39.5, w=2)
        duplicate = self.plant(); duplicate['zones'][1]['id'] = duplicate['zones'][0]['id']
        bad_id = self.plant(); bad_id['zones'][1]['id'] = 'Com Espaço'
        bad_icon = self.plant(); bad_icon['zones'][1]['icon'] = '../../etc/passwd'
        bad_fixture = self.plant(); bad_fixture['zones'][1]['fixture'] = 'nuclear'
        for name, plant in dict(overlap=overlap, off_grid=off_grid, outside=outside, duplicate=duplicate,
                                bad_id=bad_id, bad_icon=bad_icon, bad_fixture=bad_fixture).items():
            with self.subTest(name), self.assertRaises(ValueError):
                office_catalog.normalize_plant(plant)

    def test_split_resize_and_move_are_valid_when_the_areas_do_not_overlap(self):
        plant = self.plant()
        target = next(zone for zone in plant['zones'] if zone['id'] == 'caminhoes')
        target['w'] = 0.5
        plant['zones'].append({**target, 'id': 'caminhoes-2', 'name': 'Caminhões 2', 'x': target['x'] + 0.5, 'w': 0.5})
        office_catalog.normalize_plant(plant)
        target['w'] = 0.75  # agora invade a metade repartida
        with self.assertRaises(ValueError):
            office_catalog.normalize_plant(plant)

    def test_text_style_accepts_only_local_font_stacks(self):
        plant = self.plant()
        plant['style']['font'] = 'url(http://x)'
        with self.assertRaises(ValueError):
            office_catalog.normalize_plant(plant)
        plant['style'].update(font='condensed', weight=700, scale=1.2, color='#112233')
        self.assertEqual(office_catalog.normalize_plant(plant)['style']['font'], 'condensed')

    def test_general_colors_accept_hex_or_auto_and_a_known_palette(self):
        plant = self.plant()
        default = office_catalog.normalize_plant(plant)['style']
        self.assertEqual(default['palette'], 'auto')
        for key in office_catalog.SCENE_COLORS:
            self.assertEqual(default[key], 'auto')
        plant['style'].update(palette='sand', background='#102030', floor='#AABBCC', building='auto')
        saved = office_catalog.normalize_plant(plant)['style']
        self.assertEqual((saved['palette'], saved['background'], saved['floor'], saved['building']),
                         ('sand', '#102030', '#aabbcc', 'auto'))
        for bad in ({'background': 'red'}, {'floor': 'url(x)'}, {'blocked': '#12345'}, {'palette': 'neon'}):
            candidate = self.plant()
            candidate['style'].update(bad)
            with self.assertRaises(ValueError, msg=str(bad)):
                office_catalog.normalize_plant(candidate)

    def test_plants_saved_before_general_colors_still_open_with_automatic_colors(self):
        plant = self.plant()
        for key in ('palette', *office_catalog.SCENE_COLORS):
            plant['style'].pop(key, None)
        saved = office_catalog.normalize_plant(plant)['style']
        self.assertEqual(saved['palette'], 'auto')
        self.assertEqual(saved['floor'], 'auto')

    def test_boxes_lose_positions_that_were_removed_from_the_plant(self):
        plant = self.plant()
        plant['zones'] = [zone for zone in plant['zones'] if zone['id'] != 'caminhoes']
        boxes = [dict(id='Caminhões', kind='Principal', classes=[], capacity=1, positions=['caminhoes', 'eletrica'])]
        result = office_catalog.box_defaults(boxes, office_catalog.normalize_plant(plant))
        self.assertEqual(result[0]['positions'], ['eletrica'])


class Endpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.store = Store(Path(cls.tmp.name) / 'plant.sqlite3')
        populate_fixture(cls.store)
        for name, role in (('admin', 'administrador'), ('planner', 'planejador'), ('gestor', 'gestor'), ('tv', 'tv')):
            cls.store.user(name, f'{name}-pass-2026', role)
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        cls.server.store = cls.store
        cls.server.planning, cls.server.secure = planning.SimulationWorker(cls.store), False
        cls.server.login_lock, cls.server.attempts = threading.Lock(), {}
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.thread.join(); cls.server.server_close(); cls.tmp.cleanup()

    def setUp(self):
        self.server.attempts.clear()

    def request(self, client, route, payload=None):
        host, port = self.server.server_address
        body = None if payload is None else json.dumps(payload).encode()
        req = Request(f'http://{host}:{port}/api/{route}', data=body, headers={'Content-Type': 'application/json'})
        try:
            with client.open(req, timeout=5) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def login(self, name):
        client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request(client, 'login', dict(user=name, password=f'{name}-pass-2026'))[0], 200)
        return client

    def test_state_carries_the_default_layout_and_plant(self):
        admin = self.login('admin')
        state = self.request(admin, 'state')[1]
        self.assertEqual(state['layout'], look.DEFAULT_LAYOUT)
        self.assertEqual(len(state['plant']['zones']), 23)
        self.assertIn('layout', state['pages'])
        self.assertIn('fixtures', state['plant_options'])

    def test_only_the_administrator_changes_layout_and_stale_revisions_are_refused(self):
        admin, planner, viewer = self.login('admin'), self.login('planner'), self.login('gestor')
        state = self.request(admin, 'state')[1]
        chosen = {**state['layout'], 'preset': 'petroleo', 'density': 'compact'}
        self.assertEqual(self.request(planner, 'layout', dict(layout=chosen, revision=state['revision']))[0], 403)
        self.assertEqual(self.request(viewer, 'layout', dict(layout=chosen, revision=state['revision']))[0], 403)
        self.assertEqual(self.request(admin, 'layout', dict(layout={**chosen, 'preset': 'neon'}, revision=state['revision']))[0], 422)
        self.assertEqual(self.request(admin, 'layout', dict(layout=chosen, revision=state['revision']))[0], 200)
        self.assertEqual(self.request(admin, 'layout', dict(layout=chosen, revision=state['revision']))[0], 409)
        after = self.request(viewer, 'state')[1]
        self.assertEqual((after['layout']['preset'], after['layout']['density']), ('petroleo', 'compact'))
        history = self.request(admin, 'history?entity=Layout%20e%20apar%C3%AAncia')[1]['events']
        self.assertEqual(history[0]['action'], 'Alterou')
        restore = self.request(admin, 'layout', dict(layout=look.DEFAULT_LAYOUT, revision=after['revision']))
        self.assertEqual(restore[0], 200)

    def test_identity_form_keeps_layout_and_plant(self):
        admin = self.login('admin')
        state = self.request(admin, 'state')[1]
        self.assertEqual(self.request(admin, 'layout', dict(layout={**state['layout'], 'radius': 14}, revision=state['revision']))[0], 200)
        state = self.request(admin, 'state')[1]
        saved = self.request(admin, 'config', dict(config={**state['config'], 'organization': 'Oficina X'}, revision=state['revision']))
        self.assertEqual(saved[0], 200)
        state = self.request(admin, 'state')[1]
        self.assertEqual(state['layout']['radius'], 14)
        self.request(admin, 'layout', dict(layout=look.DEFAULT_LAYOUT, revision=state['revision']))

    def test_layout_edit_base_allows_other_settings_changes_and_rejects_layout_conflicts(self):
        admin = self.login('admin')
        _, state = self.request(admin, 'state')
        layout = {**state['layout'], 'radius': 17}
        settings = dict(config={**state['config'], 'organization': 'Oficina para teste de revisão'}, revision=state['revision'])
        self.assertEqual(self.request(admin, 'config', settings)[0], 200)
        payload = dict(layout=layout, revision=state['revision'], base=state['layout_base'])
        self.assertEqual(self.request(admin, 'layout', payload)[0], 200)
        self.assertEqual(self.request(admin, 'layout', payload)[0], 409)
        _, current = self.request(admin, 'state')
        self.assertEqual(current['config']['organization'], settings['config']['organization'])
        self.assertEqual(current['layout']['radius'], 17)
        self.assertEqual(self.request(admin, 'layout', dict(layout=state['layout'], base=current['layout_base']))[0], 200)

    def test_planner_edits_the_plant_and_links_follow_removed_areas(self):
        planner, viewer, admin = self.login('planner'), self.login('gestor'), self.login('admin')
        state = self.request(planner, 'state')[1]
        plant = copy.deepcopy(state['plant'])
        plant.pop('columns', None)
        box = state['config']['resources']['boxes'][0]['id']
        links = {'caminhoes': box, 'veiculos-leves': box}
        self.assertEqual(self.request(viewer, 'plant', dict(plant=plant, links=links, revision=state['revision']))[0], 403)
        self.assertEqual(self.request(planner, 'plant', dict(plant=plant, links={'predio-pcm': box}, revision=state['revision']))[0], 422)
        self.assertEqual(self.request(planner, 'plant', dict(plant=plant, links={'caminhoes': 'inexistente'}, revision=state['revision']))[0], 422)
        self.assertEqual(self.request(planner, 'plant', dict(plant=plant, links=links, revision=state['revision']))[0], 200)
        state = self.request(planner, 'state')[1]
        linked = next(row for row in state['config']['resources']['boxes'] if row['id'] == box)
        self.assertEqual(sorted(linked['positions']), ['caminhoes', 'veiculos-leves'])
        # Excluir uma área desvincula o box, sem apagar o cadastro do box.
        plant = copy.deepcopy(state['plant']); plant.pop('columns', None)
        plant['zones'] = [zone for zone in plant['zones'] if zone['id'] != 'caminhoes']
        self.assertEqual(self.request(planner, 'plant', dict(plant=plant, revision=state['revision']))[0], 200)
        state = self.request(planner, 'state')[1]
        linked = next(row for row in state['config']['resources']['boxes'] if row['id'] == box)
        self.assertEqual(linked['positions'], ['veiculos-leves'])
        self.assertEqual(len(state['plant']['zones']), 22)
        events = self.request(admin, 'history?entity=Planta%20da%20oficina')[1]['events']
        self.assertTrue(events)
        # Sobreposição é recusada no servidor, mesmo que a tela tenha deixado passar.
        broken = copy.deepcopy(state['plant']); broken.pop('columns', None)
        broken['zones'][1]['x'] = broken['zones'][0]['x']
        self.assertEqual(self.request(planner, 'plant', dict(plant=broken, revision=state['revision']))[0], 422)
        default = copy.deepcopy(office_catalog.DEFAULT_PLANT)
        self.assertEqual(self.request(planner, 'plant', dict(plant=default, revision=state['revision']))[0], 200)

    def test_zone_style_only_edit_is_saved_and_updates_the_plant_base(self):
        planner = self.login('planner')
        _, state = self.request(planner, 'state')
        plant = copy.deepcopy(state['plant'])
        plant['zones'][0]['color'] = '#a30b2e'
        original = dict(plant=plant, base=state['plant_base'], revision=state['revision'])
        self.assertEqual(self.request(planner, 'plant', original)[0], 200)
        _, current = self.request(planner, 'state')
        self.assertEqual(current['plant']['zones'][0]['color'], '#a30b2e')
        self.assertEqual(self.request(planner, 'plant', original)[0], 409)
        self.assertEqual(self.request(planner, 'plant', dict(plant=state['plant'], base=current['plant_base']))[0], 200)

    def test_layout_page_is_exclusive_to_the_administrator(self):
        pages = {name: self.request(self.login(name), 'state')[1]['pages'] for name in ('admin', 'planner', 'gestor', 'tv')}
        self.assertIn('layout', pages['admin'])
        for name in ('planner', 'gestor', 'tv'):
            self.assertNotIn('layout', pages[name])


if __name__ == '__main__':
    unittest.main()
