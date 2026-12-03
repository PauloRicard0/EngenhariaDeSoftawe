"""V6.9.0: metas e tolerâncias, impedimento por lista, apontamento defasado e novas datas e causas do atraso."""
import unittest
from datetime import date, datetime, timedelta

import commitment
import freshness
import targets
from motor import STATES, annual_calendar
from test_scope import FLEETS, ScopeFixture
from support import freeze_module

setUpModule, tearDownModule = freeze_module()


class FollowUp(ScopeFixture, unittest.TestCase):
    def state(self, name='admin'):
        return self.request(self.login(name), 'state')[1]

    def apontar(self, key, **changes):
        state = self.request(self.admin, 'state')[1]
        version = state['actual'].get(key, {}).get('version', 0)
        body = dict(id=key, version=version, status=STATES[1], pct=30, actual_start=state['today'], owner='Equipe') | changes
        if body['status'] == STATES[2] and not state['actual'].get(key, {}).get('actual_start'):
            return self.historical_report(self.admin, body)
        return self.request(self.admin, 'actual', body)

    # -- responsável da frota ---------------------------------------------------------------------------------------
    def test_fleet_owner_comes_from_the_group_not_from_the_apontamento(self):
        """O responsável é o do grupo (Cadastros) e fica fixo: o apontamento não o pede e não apaga o que já havia gravado."""
        self.register_arrivals('0')
        key = '0|1'
        self.assertEqual(self.apontar(key, owner='Digitado na etapa')[0], 200)
        self.assertEqual(self.state()['actual'][key]['owner'], 'Digitado na etapa')
        # Sem o campo (a tela nova não o envia), o valor antigo continua guardado em vez de ser zerado.
        state = self.state()
        body = dict(id=key, version=state['actual'][key]['version'], status=STATES[1], pct=55, actual_start=state['today'])
        self.assertEqual(self.request(self.admin, 'actual', body)[0], 200)
        self.assertEqual(self.state()['actual'][key]['owner'], 'Digitado na etapa')
        self.assertEqual(self.state()['actual'][key]['pct'], 55)
        # A lista de etapas sem apontamento não traz mais o responsável da etapa: ele vem do grupo.
        for item in self.state()['stale_updates']:
            self.assertNotIn('owner', item)
        group = next(task['group'] for task in self.state()['tasks'] if task['id'] == key)
        saved = self.state()
        change = dict(owners={group: dict(owner='Wellygton', deputy='Marcos')}, revision=saved['revision'])
        self.assertEqual(self.request(self.admin, 'group-owners', change)[0], 200)
        self.assertEqual(self.state()['config']['group_owners'][group], {'owner': 'Wellygton', 'deputy': 'Marcos'})

    # -- metas e tolerâncias -----------------------------------------------------------------------------------------
    def test_targets_are_validated_saved_audited_and_kept(self):
        state = self.state()
        saved = state['config']['targets']
        self.assertEqual(saved['tolerance'], {'attention_pp': 2.0, 'critical_pp': 5.0})
        self.assertEqual(saved['stale_hours'], 16)
        self.assertEqual((saved['queue_fleets'], saved['queue_days']), (3, 5))
        self.assertIn('Box ocupado', saved['block_reasons'])
        change = dict(targets=saved, revision=state['revision'])
        self.assertEqual(self.request(self.login('livre'), 'targets', change)[0], 403)
        self.assertEqual(self.request(self.login('plano'), 'targets', change | dict(revision=state['revision'] - 1))[0], 409)
        for invalid in (dict(tolerance=dict(attention_pp=5, critical_pp=5)),
                        dict(tolerance=dict(attention_pp=-1, critical_pp=5)),
                        dict(tolerance=dict(attention_pp='x', critical_pp=5)),
                        dict(stale_hours=0), dict(stale_hours=241), dict(stale_hours='muitas'),
                        dict(queue_fleets=1), dict(queue_fleets=51), dict(queue_fleets='várias'),
                        dict(queue_days=0), dict(queue_days=91), dict(queue_days='muitos'),
                        dict(block_reasons=['Só um']), dict(block_reasons=['Box', 'box ']),
                        dict(block_reasons=[f'Motivo {n}' for n in range(21)]), dict(block_reasons='Peça'),
                        dict(block_reasons=['A' * 41, 'Peça'])):
            self.assertEqual(self.request(self.admin, 'targets', change | dict(targets=saved | invalid))[0], 422, invalid)
        self.assertEqual(self.request(self.admin, 'targets', change | dict(targets='texto'))[0], 422)
        wanted = saved | dict(stale_hours='24', tolerance=dict(attention_pp='1,5', critical_pp=4),
                              queue_fleets='4', queue_days=7, block_reasons=['  Peça  ', 'Box ocupado', 'Outro'])
        self.assertEqual(self.request(self.admin, 'targets', change | dict(targets=wanted))[0], 200)
        self.assertEqual(self.request(self.admin, 'targets', change | dict(targets=wanted))[0], 409)
        current = self.state()
        self.assertEqual(current['config']['targets'], dict(
            tolerance=dict(attention_pp=1.5, critical_pp=4.0), stale_hours=24,
            queue_fleets=4, queue_days=7, exit_grace_hours=4, block_reasons=['Peça', 'Box ocupado', 'Outro']))
        events = self.request(self.admin, 'history?entity=Metas+e+toler%C3%A2ncias')[1]['events']
        self.assertEqual(len(events), 1)
        # Quem só consulta recebe as metas; salvar o cadastro geral não as apaga; salvar igual não gera revisão.
        self.assertEqual(self.state('livre')['config']['targets'], current['config']['targets'])
        self.assertEqual(self.request(self.admin, 'config', dict(config=current['config'], revision=current['revision']))[0], 200)
        after = self.state()
        self.assertEqual(after['config']['targets'], current['config']['targets'])
        same = dict(targets=after['config']['targets'], revision=after['revision'])
        self.assertEqual(self.request(self.admin, 'targets', same)[0], 200)
        self.assertEqual(self.state()['revision'], after['revision'])

    def test_tolerance_decides_the_traffic_light(self):
        goals = targets.current({})
        self.assertEqual([targets.level(value, goals) for value in (3, 0, -0.1, -2, -2.01, -5, -5.01, None)],
                         ['ok', 'ok', 'ok', 'ok', 'attention', 'attention', 'critical', 'ok'])

    # -- impedimento e fila offline ----------------------------------------------------------------------------------
    def test_impediment_is_chosen_from_the_list_and_labor_hours_are_gone(self):
        self.register_arrivals('0')
        key = '0|1'
        self.assertEqual(self.apontar(key, block_kind='Inventado')[0], 422)
        self.assertEqual(self.apontar(key, block='texto livre antigo')[0], 422)
        self.assertEqual(self.apontar(key, block_note='só detalhe')[0], 422)
        self.assertEqual(self.apontar(key, block_kind='Box ocupado', block_note='x' * 201)[0], 422)
        self.assertEqual(self.apontar(key, block_kind=' box   OCUPADO ', block_note=' aguardando  saída ', labor_hours=9)[0], 200)
        record = self.state()['actual'][key]
        self.assertEqual((record['block_kind'], record['block_note'], record['block']),
                         ('Box ocupado', 'aguardando saída', 'Box ocupado: aguardando saída'))
        self.assertNotIn('labor_hours', record)
        self.assertEqual(self.apontar(key, pct=40)[0], 200)
        record = self.state()['actual'][key]
        self.assertEqual((record['block'], record['block_kind']), ('', ''))
        # Um motivo que saiu da lista continua aceito na etapa que já o tinha, mas não em outra.
        self.assertEqual(self.apontar(key, block_kind='Aguardando terceiro ou fornecedor')[0], 200)
        state = self.state()
        self.assertEqual(self.request(self.admin, 'targets', dict(
            targets=state['config']['targets'] | dict(block_reasons=['Peça', 'Outro']), revision=state['revision']))[0], 200)
        self.assertEqual(self.apontar(key, block_kind='Aguardando terceiro ou fornecedor', pct=45)[0], 200)
        self.assertEqual(self.apontar('10|1', block_kind='Aguardando terceiro ou fornecedor')[0], 422)

    def test_resending_the_same_request_does_not_duplicate_the_apontamento(self):
        self.register_arrivals('0')
        key = '0|1'
        sent = dict(request_id='fila-0001-aaaa-bbbb', pct=35)
        reply=self.apontar(key, **sent)[1]
        self.assertEqual({k:reply[k] for k in ('ok','released')}, {'ok': True, 'released': []})
        self.assertIsInstance(reply['schedule_advisory'],str)
        # A resposta se perdeu e a fila reenviou: o servidor reconhece o envio e não pede nova versão.
        answered = self.apontar(key, **sent | dict(version=0))
        self.assertEqual((answered[0], answered[1].get('duplicate')), (200, True))
        self.assertEqual({k:v for k,v in answered[1].items() if k!='duplicate'},reply)
        self.assertEqual((reply['receipt']['request_id'],reply['receipt']['activity']), (sent['request_id'],key))
        self.assertEqual(self.state()['actual'][key]['version'], 1)
        # Um reenvio antigo já processado é reconhecido, sem sobrescrever o registro posterior.
        self.assertEqual(self.apontar(key, pct=60)[0], 200)
        self.assertTrue(self.apontar(key, **sent | dict(version=0))[1]['duplicate'])
        self.assertEqual(self.state()['actual'][key]['pct'],60)
        for invalid in ('curto', 'x' * 65, 'com espaço invalido', 7, ['a']):
            self.assertEqual(self.apontar('10|1', request_id=invalid)[0], 422, invalid)

    def test_a_duplicate_does_not_bypass_the_fleet_scope(self):
        self.register_arrivals('30')
        sent = dict(id='30|1', version=0, status=STATES[1], pct=10, actual_start=self.state()['today'], request_id='escopo-0001-aaaa-bbbb')
        self.assertEqual(self.request(self.admin, 'actual', sent)[0], 200)
        self.assertEqual(self.request(self.login('grupoa'), 'actual', sent)[0], 403)
        self.assertEqual(self.request(self.login('avulsa'), 'actual', sent)[0],409)

    # -- apontamento defasado ----------------------------------------------------------------------------------------
    def test_working_hours_follow_the_calendar_shifts(self):
        calendar = annual_calendar() | dict(holidays=['2026-11-30'])
        moment = lambda day, clock: datetime.fromisoformat(f'{day}T{clock}')
        self.assertEqual(freshness.working_hours(moment('2026-11-20', '15:00'), moment('2026-11-23', '08:30'), calendar), 2.5)
        self.assertEqual(freshness.working_hours(moment('2026-11-21', '09:00'), moment('2026-11-22', '18:00'), calendar), 0)
        self.assertEqual(freshness.working_hours(moment('2026-11-27', '07:30'), moment('2026-12-01', '16:30'), calendar), 16)
        self.assertEqual(freshness.working_hours(moment('2026-11-23', '07:30'), moment('2026-11-23', '16:30'), calendar), 8)
        self.assertEqual(freshness.working_hours(moment('2026-11-23', '10:00'), moment('2026-11-23', '09:00'), calendar), 0)
        self.assertEqual(freshness.office_naive('2026-11-23T15:00:00+00:00'), moment('2026-11-23', '12:00'))

    def test_open_stages_without_recent_apontamento_are_listed_and_scoped(self):
        self.register_arrivals('0')
        state = self.state()
        listed = {item['id']: item for item in state['stale_updates']}
        self.assertEqual(set(listed), {f'{fleet}|1' for fleet, _, _ in FLEETS})      # o plano já devia ter começado, ninguém apontou
        self.assertTrue(all(item['kind'] == 'waiting' and item['hours'] >= 16 for item in listed.values()))
        # Apontar agora tira a etapa da lista; concluir também.
        self.assertEqual(self.apontar('0|1')[0], 200)
        self.assertNotIn('0|1', {item['id'] for item in self.state()['stale_updates']})
        self.assertEqual(self.apontar('10|1', status=STATES[2], pct=100, actual_end=state['today'])[0], 200)
        left = {item['id'] for item in self.state()['stale_updates']}
        self.assertEqual(left, {'20|1', '30|1', '40|1'})
        self.assertEqual({item['id'] for item in self.state('grupoa')['stale_updates']}, {'20|1'})
        self.assertEqual({item['id'] for item in self.state('avulsa')['stale_updates']}, {'30|1'})
        # O limite vem das metas: com 240 horas úteis nada está defasado.
        current = self.state()
        wanted = current['config']['targets'] | dict(stale_hours=240)
        self.assertEqual(self.request(self.admin, 'targets', dict(targets=wanted, revision=current['revision']))[0], 200)
        self.assertEqual(self.state()['stale_updates'], [])

    def test_stale_stage_with_stamp_counts_from_its_last_update(self):
        calendar, observed = annual_calendar(), datetime.fromisoformat('2026-11-25T10:00')
        row = dict(id='X|1', fleet='X', stage='1', sector='S', start='2026-11-16T07:30', end='2026-11-18T16:30', backlog=10)
        recent = {'X|1': dict(status=STATES[1], actual_start='2026-11-16', stamp='2026-11-25T11:00:00+00:00')}   # 08:00 local
        old = {'X|1': dict(status=STATES[1], actual_start='2026-11-16', stamp='2026-11-20T11:00:00+00:00')}
        self.assertEqual(freshness.stale_stages([row], recent, calendar, observed, 16), [])
        found = freshness.stale_stages([row], old, calendar, observed, 16)
        self.assertEqual((found[0]['kind'], found[0]['id']), ('running', 'X|1'))
        self.assertGreaterEqual(found[0]['hours'], 16)
        future = dict(row, start='2026-11-30T07:30')
        self.assertEqual(freshness.stale_stages([future], {}, calendar, observed, 1), [])
        done = {'X|1': dict(status=STATES[2], actual_end='2026-11-17', stamp='2026-11-01T00:00:00+00:00')}
        self.assertEqual(freshness.stale_stages([row], done, calendar, observed, 1), [])

    # -- nova data prometida e causas ------------------------------------------------------------------------------
    def promise(self, client, key, **changes):
        state = self.request(client, 'state')[1]
        previous = next((item['id'] for item in state['commitments'] if item['activity'] == key), None)
        promised = str(date.fromisoformat(state['today']) + timedelta(days=3))
        body = dict(activity=key, promised_end=promised, reason='Aguardando peça ou material', note='', previous=previous)
        return self.request(client, 'commitment', body | changes)

    def test_new_promised_dates_keep_history_and_change_the_cause(self):
        today = date.fromisoformat(self.state()['today'])
        livre = self.login('livre')
        self.assertEqual(self.promise(livre, '0|1', promised_end=str(today - timedelta(days=1)))[0], 422)
        self.assertEqual(self.promise(livre, '0|1', promised_end='quando der')[0], 422)
        self.assertEqual(self.promise(livre, '0|1', reason='Qualquer coisa')[0], 422)
        self.assertEqual(self.promise(livre, '0|1', reason='')[0], 422)
        self.assertEqual(self.promise(livre, '0|1', note='x' * 201)[0], 422)
        self.assertEqual(self.promise(livre, 'nao|existe')[0], 422)
        self.assertEqual(self.promise(self.login('avulsa'), '0|1')[0], 403)
        self.assertEqual(self.promise(self.login('classe'), '30|1')[0], 403)        # só consulta
        status, body = self.promise(livre, '0|1', note='  peça chega  terça ')
        self.assertEqual((status, body['duplicate']), (200, False))
        first = next(item for item in self.state()['commitments'] if item['activity'] == '0|1')
        self.assertEqual((first['status'], first['count'], first['note'], first['author'], first['previous']),
                         ('active', 1, 'peça chega terça', 'livre', []))
        causes = {item['id']: item for item in self.state()['delay_stages']}
        self.assertEqual((causes['0|1']['cause'], causes['0|1']['source'], causes['0|1']['commitment']),
                         ('Aguardando peça ou material', 'compromisso', 'active'))
        self.assertEqual((causes['10|1']['cause'], causes['10|1']['source']), (freshness.NO_UPDATE, 'defasado'))
        # Com promessa em vigor a etapa deixa de ser tratada como defasada.
        self.assertNotIn('0|1', {item['id'] for item in self.state()['stale_updates']})
        # Duas pessoas prometendo ao mesmo tempo: a segunda recebe conflito e a primeira data não é perdida.
        previous = first['id']
        self.assertEqual(self.promise(livre, '0|1', previous=None)[0], 409)
        again = self.promise(livre, '0|1', previous=previous, reason='Box ocupado', promised_end=str(today + timedelta(days=9)))
        self.assertEqual(again[0], 200)
        second = next(item for item in self.state()['commitments'] if item['activity'] == '0|1')
        self.assertEqual((second['count'], second['reason'], [old['promised_end'] for old in second['previous']]),
                         (2, 'Box ocupado', [first['promised_end']]))
        events = self.request(self.admin, 'history?entity=Nova+data+prometida')[1]['events']
        self.assertEqual(len(events), 2)
        # Quem enxerga só o grupo A não vê promessas de outro grupo.
        self.assertEqual(self.promise(livre, '30|1')[0], 200)
        self.assertEqual({item['activity'] for item in self.state('grupoa')['commitments']}, {'0|1'})
        self.assertEqual({item['activity'] for item in self.state('avulsa')['commitments']}, {'30|1'})
        self.assertEqual({item['id'] for item in self.state('grupoa')['delay_stages']}, {'0|1', '10|1', '20|1'})

    def test_resending_a_promise_is_idempotent_and_closed_stages_do_not_receive_one(self):
        livre = self.login('livre')
        sent = dict(request_id='promessa-0001-aaaa-bbbb')
        self.assertEqual(self.promise(livre, '0|1', **sent)[1]['duplicate'], False)
        self.assertEqual(self.promise(livre, '0|1', **sent | dict(previous=None))[1]['duplicate'], True)
        self.assertEqual(len(self.state()['commitments']), 1)
        today = self.state()['today']
        self.assertEqual(self.apontar('20|1', status=STATES[2], pct=100, actual_end=today)[0], 200)
        self.assertEqual(self.promise(livre, '20|1')[0], 422)

    def test_promise_status_follows_the_apontamento(self):
        today = date(2026, 11, 25)
        item = dict(promised_end='2026-11-27')
        self.assertEqual(commitment.status(item, {}, today), 'active')
        self.assertEqual(commitment.status(dict(promised_end='2026-11-25'), {}, today), 'active')
        self.assertEqual(commitment.status(dict(promised_end='2026-11-24'), {}, today), 'missed')
        done = dict(status=STATES[2], actual_end='2026-11-27T10:00')
        self.assertEqual(commitment.status(item, done, today), 'met')
        self.assertEqual(commitment.status(dict(promised_end='2026-11-26'), done, today), 'met_late')

    def test_delay_causes_prefer_the_promise_then_the_impediment(self):
        self.register_arrivals('20')
        self.assertEqual(self.apontar('20|1', block_kind='Falta de mão de obra')[0], 200)
        self.assertEqual(self.promise(self.login('livre'), '0|1', reason='Box ocupado')[0], 200)
        causes = {item['id']: item for item in self.state()['delay_stages']}
        self.assertEqual((causes['20|1']['cause'], causes['20|1']['source']), ('Falta de mão de obra', 'impedimento'))
        self.assertEqual((causes['0|1']['cause'], causes['0|1']['source']), ('Box ocupado', 'compromisso'))
        self.assertEqual((causes['30|1']['cause'], causes['30|1']['source']), (freshness.NO_UPDATE, 'defasado'))
        self.assertTrue(all(item['hours'] > 0 and item['days_late'] >= 0 for item in causes.values()))
        self.assertEqual(self.apontar('10|1', status=STATES[2], pct=100, actual_end=self.state()['today'])[0], 200)
        self.assertNotIn('10|1', {item['id'] for item in self.state()['delay_stages']})

    def test_physical_keeps_the_ranking_without_projections(self):
        self.register_arrivals('0', '30')
        for key in ('0|1', '30|1'):
            self.assertEqual(self.apontar(key, pct=50)[0], 200, key)
        state = self.state()
        ids = [row['id'] for row in state['baseline']['plan']['rows']]
        payload = dict(ids=ids, cut=state['today'], snapshot=state['snapshot'])
        result = self.request(self.admin, 'physical', payload | dict(by_group=True, forecast=True))[1]
        self.assertNotIn('forecast', result)
        groups = result['groups']
        self.assertAlmostEqual(sum(entry['realized_hours'] for entry in groups.values()), sum(result['real'].values()), places=6)
        for entry in groups.values():
            self.assertNotIn('forecast', entry)
            for fleet in entry['fleets'].values():
                self.assertNotIn('forecast', fleet)
        # Só as frotas sem apontamento recente entram na parte "possivelmente esquecida" do atraso do grupo.
        stale = {item['id'] for item in state['stale_updates']}
        self.assertEqual(stale, {'10|1', '20|1', '40|1'})
        for group, fleets in (('A', {'10', '20'}), ('B', {'40'})):
            entry = groups[group]
            self.assertGreater(entry['stale_behind_hours'], 0)
            for fleet, item in entry['fleets'].items():
                self.assertEqual(item['stale_behind_hours'] > 0, fleet in fleets, (group, fleet))
                behind = max(0.0, item['planned_hours'] - item['realized_hours'])
                self.assertLessEqual(item['stale_behind_hours'], behind + 1e-6)
        # Um corte no passado não tem "defasado": a regra olha para agora.
        past = str(date.fromisoformat(state['today']) - timedelta(days=1))
        before = self.request(self.admin, 'physical', payload | dict(by_group=True, cut=past))[1]
        self.assertTrue(all(entry['stale_behind_hours'] == 0 for entry in before['groups'].values()))
        # Quem só enxerga o grupo A recebe só o grupo A.
        only = self.request(self.login('grupoa'), 'physical', payload | dict(by_group=True))[1]
        self.assertEqual(set(only['groups']), {'A'})


if __name__ == '__main__':
    unittest.main()
