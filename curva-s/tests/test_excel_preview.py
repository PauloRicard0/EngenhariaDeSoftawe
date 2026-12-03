from io import BytesIO
import tempfile
from pathlib import Path
import unittest
from zipfile import ZipFile

from excel_preview import normalized, review_excel, use_bundled_reader
from excel_import import group_box_classes, read_catalog, prepare_catalog
from app import Store, save_excel_catalog, validate_config, validate_structure_dependencies

use_bundled_reader()

class ExcelPreviewTests(unittest.TestCase):
    def test_invalid_file(self):
        with self.assertRaisesRegex(ValueError, 'Excel válido|estrutura do Excel'):
            review_excel(b'Arquivo de texto',read_catalog)

    def test_legacy_output_tabs_do_not_supply_catalog_data(self):
        from openpyxl import Workbook
        workbook=Workbook()
        workbook.active.title='PLANEJAMENTO_CALCULADO'
        workbook.active.append(['FROTA','ID_ETAPA','Data calculada'])
        workbook.active.append(['099','01','2027-01-18'])
        stream=BytesIO()
        workbook.save(stream)
        with self.assertRaisesRegex(ValueError,'não contém registros de cadastro'):
            review_excel(stream.getvalue(),read_catalog)

    def test_template_is_empty(self):
        path=Path(__file__).resolve().parents[1]/'static'/'catalogo-cadastros.xlsx'
        with self.assertRaisesRegex(ValueError,'não contém registros de cadastro'):
            review_excel(path.read_bytes(),read_catalog)

    def test_rejects_archive_with_too_many_entries(self):
        file=BytesIO()
        with ZipFile(file,'w') as archive:
            for entry in range(1501):
                archive.writestr(str(entry),'')
        with self.assertRaisesRegex(ValueError,'limite de leitura'):
            review_excel(file.getvalue(),read_catalog)

    def test_normalizes_headings_with_accents(self):
        self.assertEqual(normalized('DURAÇÃO (DIAS)'),normalized('Duracao dias'))


    def test_group_with_only_fixed_stages_does_not_define_a_main_box(self):
        rules={'Área de Vivência': {'group':'CALDEIRARIA'}, 'Reboques': {'group':'REBOQUES'}}
        templates=[{'cls':'Area de vivencia','box':'ÁREA_EXTERNA'},
                   {'cls':'Reboques','box':'CALDEIRARIA'}, {'cls':'Reboques','box':'BOX_GRUPO'}]
        self.assertEqual(group_box_classes(rules,templates), {'reboques':['Reboques']})

    def test_imports_executantes_and_equipes_separately_from_same_sheet(self):
        from openpyxl import Workbook
        workbook=Workbook()
        roster=workbook.active
        roster.title='PADRONIZAÇÕES_OFICINA'
        roster.append(['Cadastro da oficina'])
        roster.append(['EQUIPES','SETOR ORIGEM','GRUPO DE ATENDIMENTO','PESSOAS','EXECUTANTES'])
        roster.append(['Equipe QA','Elétrica','DIVERSOS',1,'001 - Pessoa teste'])
        invalid=workbook.create_sheet('ESTRUTURA_MANUTENÇÃO')
        invalid.append(['Cabeçalho de teste'])
        invalid.append(['Inválido'])
        invalid.append(['Incompleto'])

        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'partial.sqlite3')
            with store.db(True) as db:
                config,_=store.config(db)
                def prepare(current, part):
                    sections=(part,)
                    return prepare_catalog(store,db,current,read_catalog(workbook,sections),
                                           validate_config,validate_structure_dependencies,
                                           '2026-11-19',{},sections=sections)
                with self.assertRaisesRegex(ValueError,'Cadastre a equipe'):
                    prepare(config,'people')
                after_teams,_,totals,_=prepare(config,'teams')
                self.assertEqual([item['label'] for item in totals],['Equipes'])
                self.assertEqual(after_teams['resources']['people'],[])
                after_people,_,totals,_=prepare(after_teams,'people')
                self.assertEqual([item['label'] for item in totals],['Executantes'])
                self.assertEqual(after_people['resources']['teams'],after_teams['resources']['teams'])
                self.assertEqual(after_people['resources']['people'][0]['team'],'Equipe QA')

    def test_catalog_preserves_specialized_box_and_capacity_periods(self):
        from datetime import date
        from openpyxl import Workbook
        from excel_import import read_catalog
        from motor import resource_on

        workbook=Workbook()
        workbook.remove(workbook.active)
        sheets=[
            ('PLANEJAMENTO',3,['CLASSE OPERACIONAL','BOX DO GRUPO','INICIO DE MANUTENÇÃO',
                              'FINAL DA MANUTENÇÃO','PRIORIDADE CLASSE'],
             [['Trator','Pátio',date(2027,1,4),date(2027,5,31),None]]),
            ('FROTA_MANUTENÇÃO',3,['EQUIPAMENTO','CLASSE OPERACIONAL','DSC.MODELO/VERSÃO'],
             [['F01','Trator','Trator teste']]),
            ('ESTRUTURA_MANUTENÇÃO',3,['CLASSE OPERACIONAL','ID_ETAPA','SETOR DE ORIGEM','PREDECESSORA',
                                     'BACKLOG_ATIVIDADE','DURAÇÃO (DIAS)','MÃO DE OBRA NECESSÁRIA','BOX NECESSÁRIO',
                                     'SISTEMA','ATIVIDADE','ESFORÇO MÃO DE OBRA (HH)','ÍNDICE','ETAPA OBRIGATÓRIA DA CLASSE? (S/N)'],
             [['Trator','01','Mecânica',None,2,0.25,1,'Lubrificação','Chassi','Lavar',2,'01-Trator','N'],
              ['Trator','02','Mecânica','01',2,0.25,1,'BOX_GRUPO','Chassi','Revisar',2,'02-Trator','S']]),
            ('PADRONIZAÇÕES_OFICINA',2,['EQUIPES','SETOR ORIGEM','GRUPO DE ATENDIMENTO',
                                       'ÍNICIO','FIM','PESSOAS','HORAS/DIA','EXECUTANTES'],
             [['Equipe','Mecânica','PÁTIO;reboques;REBOQUES',None,None,1,8,'001 - Pessoa teste']]),
            ('BOX SIMULTANEO',3,['BOX','CAPACIDADE SIMULTÂNEA','ÍNICIO','FIM'],
             [['Pátio',1,None,date(2027,3,31)],['Pátio',2,date(2027,4,1),None],['Lubrificação',1,None,None]]),
            ('FERIADOS',2,['DATA_FERIADO','BLOQUEIA PLANEJAMENTO?'],[[date(2027,4,21),'S']]),
        ]
        for name, header, columns, values in sheets:
            sheet=workbook.create_sheet(name)
            for _ in range(header-1):
                sheet.append([None])
            sheet.append(columns)
            for row in values:
                sheet.append(row)
        data=BytesIO()
        workbook.save(data)
        catalog=review_excel(data.getvalue(),read_catalog)
        self.assertEqual(catalog['equipment'],[
            dict(fleet='F01',equipment='Trator teste',group='Pátio',**{'class':'Trator'})])
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'teste.sqlite3')
            with store.db(True,actor='qa') as db:
                config,_=store.config(db)
                prepared=prepare_catalog(store,db,config,catalog,validate_config,
                                         validate_structure_dependencies,'2026-11-19',{})
                settings,changed,_,templates=prepared
                save_excel_catalog(db,config,settings,changed,templates)
                self.assertFalse(store.tasks(db))
                self.assertEqual(store.config(db)[0]['equipment'][0]['fleet'],'F01')
                self.assertEqual(settings['resources']['teams'][0]['group'], 'Pátio; Reboques')
                settings['resources']['teams'][0]['classes'] = ['Trator']
                settings['resources']['teams'][0]['class_capacity'] = {'Trator': 1}
                settings['resources']['teams'][0]['skills'] = ['Mecânica', 'Ar-condicionado']
                settings['resources']['people'][0].update(classes=['Trator'], secondary_classes=['Colhedora'],
                                                          skills=['Mecânica'])
                prepared = prepare_catalog(store, db, settings, review_excel(data.getvalue(), read_catalog),
                                           validate_config, validate_structure_dependencies, '2026-11-19', {})
                self.assertEqual(prepared[0]['resources']['teams'][0]['classes'], ['Trator'])
                self.assertEqual(prepared[0]['resources']['teams'][0]['class_capacity'], {'Trator': 1})
                self.assertEqual(prepared[0]['resources']['teams'][0]['skills'], ['Mecânica', 'Ar-condicionado'])
                self.assertEqual(prepared[0]['resources']['people'][0]['secondary_classes'], ['Colhedora'])
                self.assertEqual(prepared[0]['resources']['people'][0]['skills'], ['Mecânica'])
        self.assertEqual(catalog['structure'][1]['stage'],'02')
        self.assertEqual(catalog['structure'][1]['deps'],['01'])
        self.assertTrue(catalog['structure'][1]['mandatory'])
        self.assertEqual(catalog['structure'][1]['box'],'BOX_GRUPO')
        yard=next(row for row in catalog['resources']['boxes'] if row['id']=='Pátio')
        self.assertEqual(resource_on(yard,'2027-03-31')['capacity'],1)
        self.assertEqual(resource_on(yard,'2027-04-01')['capacity'],2)



if __name__=='__main__':
    unittest.main()
