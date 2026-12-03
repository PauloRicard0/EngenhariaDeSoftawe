import unittest
import json
from pathlib import Path
import page_content,layout,state_delta,tv_registry

class PageContent(unittest.TestCase):
    def test_default_legacy_and_roundtrip(self):
        self.assertEqual(layout.normalize_layout({})['page_content'],{})
        v={'geral':{'curve':{'queue':False}},'gestor':{'curve':{'queue':True}}}
        self.assertEqual(layout.normalize_layout({'page_content':v})['page_content'],v)
    def test_unknown_and_nonboolean_rejected(self):
        for v in [{'x':{}},{'geral':{'fake':{}}},{'geral':{'curve':{'queue':0}}},{'geral':{'settings':{'users':False}}}]:
            with self.subTest(v=v),self.assertRaises(ValueError):layout.normalize_layout({'page_content':v})
    def test_page_texts_validation(self):
        value={'actions':{'menu':' Operação ativa ','title':'Frotas em reforma','description':'Acompanhamento diário'}}
        self.assertEqual(layout.normalize_layout({'page_texts':value})['page_texts']['actions']['menu'],'Operação ativa')
        for bad in [{'unknown':{}},{'actions':{'title':3}},{'actions':{'menu':'x'*101}},{'actions':{'route':'office'}}]:
            with self.subTest(bad=bad),self.assertRaises(ValueError): layout.normalize_layout({'page_texts':bad})
    def test_frontend_catalog_matches_server(self):
        s=(Path(__file__).resolve().parents[1]/'static/page-content.js').read_text()
        catalog=json.loads(s.split('export const PAGE_CONTENT = ')[1].split(';\nexport const CONTENT_ROLES')[0])
        self.assertEqual(catalog,json.loads(json.dumps(page_content.PAGES)))

class Incremental(unittest.TestCase):
    def test_diff_removed_and_no_change(self):
        d=state_delta.DeltaCache();first=d.envelope('a',{'tasks':[1],'actual':{},'users':[2]},'')
        next=d.envelope('a',{'tasks':[1],'actual':{'x':2}},first['tag'])
        self.assertEqual(next['changes'],{'actual':{'x':2}});self.assertEqual(next['removed'],['users'])
        same=d.envelope('a',{'actual':{'x':2},'tasks':[1]},next['tag']);self.assertEqual(same['changes'],{})
    def test_session_separation_and_eviction(self):
        d=state_delta.DeltaCache(limit=1);a=d.envelope('a',{'secret':1},'');b=d.envelope('b',{'visible':2},a['tag'])
        self.assertEqual(b['state'],{'visible':2});self.assertEqual(d.envelope('a',{'secret':3},a['tag'])['state'],{'secret':3})

class TV(unittest.TestCase):
    def test_heartbeat_remote_refresh_ack_and_expiry(self):
        now=[100.];r=tv_registry.Registry(clock=lambda:now[0]);tab='a'*32
        self.assertEqual(r.heartbeat('token','view','tv',tab,'overview')['command'],'')
        key=r.listing()[0]['id'];self.assertTrue(r.listing()[0]['online']);r.refresh(key)
        cmd=r.heartbeat('token','view','tv',tab,'overview')['command'];self.assertTrue(cmd)
        self.assertEqual(r.heartbeat('token','view','tv',tab,'overview',cmd)['command'],'')
        now[0]+=46;self.assertFalse(r.listing()[0]['online'])
        with self.assertRaises(ValueError):r.refresh(key)
    def test_separate_sessions(self):
        r=tv_registry.Registry();tab='a'*32
        r.heartbeat('a','a','tv',tab,'overview');key=r.listing()[0]['id'];r.refresh(key)
        self.assertEqual(r.heartbeat('b','b','tv',tab,'overview')['command'],'')
        with self.assertRaises(ValueError):r.heartbeat('a','a','tv','bad','overview')
if __name__=='__main__':unittest.main()
