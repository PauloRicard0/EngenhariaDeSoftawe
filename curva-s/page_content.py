"""Catálogo de apresentação: nunca concede ou revoga permissões de API."""
# ID estável, rótulo, seletor CSS fixo ou título exato (prefixo @).
PAGES = {
 'executive': ('Resumo Geral', [('day_brief','Decisão do dia','.day-brief'),('fleet_kpis','Indicadores de frotas','.exec-kpis:not(.exec-operational)'),('fleet_status','Situação das frotas','@Situação das frotas'),('deliveries_today','Términos físicos até hoje','@Términos físicos até hoje'),('physical','Avanço físico acumulado','.exec-physical-panel'),('deadlines','Cumprimento dos prazos','@Cumprimento dos prazos'),('operation','Indicadores operacionais','.exec-operational'),('delivery_chart','Evolução das entregas','.exec-delivery-panel'),('groups','Planejamento e desvios por grupo','.group-performance-panel'),('intelligence','Inteligência operacional','#pcm-intelligence'),('quality','Qualidade dos apontamentos','#pcm-quality'),('priorities','Prioridades do dia','#pcm-priorities'),('occupancy_state','Ocupação observada dos boxes','#pcm-occupancy-state'),('recorded_work','Tempos registrados por atividade e box','.pcm-recorded-work'),('indicator_dictionary','Dicionário dos indicadores','.pcm-indicator-dictionary')]),
 'curve': ('Curva S', [('graph','Gráfico de avanço físico','.curve-hero'),('summary','Planejado × realizado até hoje','@Planejado × realizado até hoje'),('queue','Fila por box','@Fila por box'),('impediments','Impedimentos operacionais','@Impedimentos operacionais'),('delay_kpis','Indicadores de atraso','[aria-label="Indicadores de atraso"]'),('delay_analysis','Onde está o atraso','@Onde está o atraso'),('podium','Pódio dos responsáveis','@Pódio dos responsáveis'),('labor','Esforço de mão de obra','@Esforço de mão de obra'),('losses','Perdas operacionais','@Perdas operacionais registradas'),('forecast','Projeção de conclusão','#pcm-forecast')]),
 'gantt': ('Gantt',[('counts','Contadores da linha do tempo','.gantt-counts'),('legend','Legenda','.gantt-key'),('events','Ocorrências nos boxes','.gantt-events')]),
 'office': ('Oficina 3D',[('kpis','Indicadores dos boxes','.office-kpis'),('map','Mapa da oficina','.office-plant-panel'),('queue','Fila por box','@Fila por box'),('flow','Fluxo e movimentações','.office-flow-panel'),('permanence','Permanência nos boxes','@Permanência nos boxes'),('impediments','Impedimentos','@Impedimentos operacionais'),('details','Detalhamento por box e ativo','.office-drill-details'),('risks','Alertas de ocupação','@Alertas de ocupação'),('recorded_work','Tempos registrados por atividade e box','.pcm-recorded-work'),('capacity_map','Mapa de capacidade e liberação','.twin-bay-fold')]),
 'costs': ('Painel de custos',[('kpis','Indicadores de custos','.cost-kpis'),('curve','Curva de custos','@Custos por período'),('ranking','Top 10 maiores custos','@Top 10 maiores custos'),('comparison','Planejado × realizado','@Planejado × realizado'),('pareto','Pareto dos sistemas','@Pareto dos sistemas mais caros'),('quality','Qualidade dos dados','@Qualidade dos dados'),('detail','Detalhamento por equipamento','@Detalhamento por equipamento'),('routine','Custos de manutenção de rotina','@Custos de manutenção de rotina'),('import','Importar custos realizados','#cost-import-panel')]),
 'reliability': ('Confiabilidade',[('filters','Período e filtros','.rel-toolbar'),('kpis','Indicadores de confiabilidade','.rel-kpis'),('availability_month','Disponibilidade mensal','.rel-monthly:not(.rel-monthly-mtbf):not(.rel-monthly-mttr)'),('mtbf_month','MTBF mensal','.rel-monthly-mtbf'),('mttr_month','MTTR mensal','.rel-monthly-mttr'),('trend','Disponibilidade por grupo','.rel-model-groups'),('mix','Composição das horas de manutenção','.rel-model-mix'),('worst','Top 10 equipamentos','.rel-model-ranking'),('fleet_history','Histórico de O.S.','.rel-fleet-history'),('method','Como os números são calculados','.rel-method'),('import','Importar O.S. e critérios','.rel-admin')]),
 'actions': ('Frotas',[('kpis','Indicadores de frotas','.fleet-ops-kpis'),('causes','Onde está o atraso','#frota-where'),('board','Cartões de frota','.fleet-ops-board')]),
 'week': ('Programação Semanal de Manutenção',[('filters','Filtros','.agenda-filter'),('kpis','Indicadores da semana','.agenda-kpis-new'),('legend','Legenda de modalidades','.agenda-category-legend'),('overview','Ocupação geral da semana','.week-overview'),('grid','Programação da equipe','.agenda-grid-panel'),('capacity','Capacidade detalhada e compromisso','[data-pcm-block="week-capacity"]'),('occupancy','Horas de equipe reservadas','@Horas de equipe reservadas'),('simulate','Simular atraso','[data-pcm-block="week-simulate"]'),('howto','Como editar a agenda','[data-pcm-block="week-howto"]'),('adherence','Aderência por grupo e setor','.agenda-adherence-grid'),('alerts','Reservas vencidas','.agenda-review-alert'),('live','Oficina ao vivo','.agenda-current'),('suspended','Suspensos e retirados','.agenda-suspended')]),
 'cronograma-reforma': ('Cronograma aprovado',[('filters','Filtros','[data-pcm-block="approved-filters"]'),('occupancy','Carga semanal do plano aprovado','@Carga semanal do plano aprovado'),('schedule','Atividades planejadas','[data-pcm-block="approved-schedule"]'),('legend','Legenda de status','.week-legend')]),
 'completed': ('Reformas finalizadas',[('metrics','Resumo de entregas','.completion-hero')]),
 'planning': ('Planejamento',[('generate','Simular cenário da reforma','.panel:has(> #simulation), [data-planning-simulation-settings]'),('sequence','Sequência por grupo','@Sequência por grupo'),('scenarios','Cenários para aprovação','@Cenários para aprovação'),('scope','Escopo do planejamento','@Escopo do planejamento')]),
 'summary': ('Resumo do planejamento',[('metrics','Indicadores do resumo','.planning-metrics'),('classes','Resumo por classe operacional','@Resumo por classe operacional')]),
 'plano-aprovado': ('Planejamento aprovado',[('current','Versão vigente','[data-pcm-block="approved-current"]'),('history','Versões anteriores','.plan-history'),('comparison','Comparação de versões','#pcm-baseline-comparison'),('network','Caminho crítico técnico','#pcm-network'),('capacity_sim','Simulador de capacidade','#pcm-capacity-sim'),('schedule','Atividades do plano vigente','@Atividades do plano vigente')]),
 'resources': ('Recursos e gargalos',[('team_load','Carga por equipe','@Carga por equipe'),('person_load','Carga por executante','@Carga por executante'),('boxes','Uso programado dos boxes','@Uso programado dos boxes'),('reservations','Reservas contínuas de box','@Reservas contínuas de box principal'),('simulation','Impedimentos da última simulação','.resource-simulation')]),
 'finance': ('Custos e materiais',[('status','Situação do cadastro de custos','.cost-status-row'),('entries','Lançamentos','@Lançamentos'),('weekly','Custos por semana','@Custos por semana'),('stages','Custos por etapa','@Custos por etapa'),('import','Importar custos realizados','#cost-import-panel')]),
 'settings': ('Central de Administração',[]), 'layout': ('Layout e Modo TV',[]), 'plant': ('Planta 3D',[]), 'history': ('Histórico de alterações',[]),
 'performance': ('Saúde do servidor',[('capacity','Capacidade em tempo real','@Capacidade em tempo real'),('routes','Rotas com maior tempo médio','@Rotas com maior tempo médio'),('security','Segurança e recuperação','@Segurança e recuperação'),('traffic','Volume por intervalo','@Volume por intervalo de 10 segundos'),('alerts','Alertas e política','@Alertas e política'),('certificate','Certificado HTTPS','@Certificado HTTPS'),('activity','Atividade autenticada recente','@Atividade autenticada recente'),('sessions','Sessões válidas por conta','@Sessões válidas por conta'),('events','Eventos de segurança','@Eventos de segurança')]),
}
# Controles de exibição das áreas introduzidas após o catálogo original.
ADDITIONAL_BLOCKS = {'executive': [('executive-kpis', 'Situação e totais da reforma', '[data-pcm-display-block="executive-kpis"]'),
               ('executive-progress',
                'Cartões de avanço, prazos e términos',
                '[data-pcm-display-block="executive-progress"]'),
               ('executive-trend',
                'Gráfico e tabela de tendência',
                '[data-pcm-display-block="executive-trend"]'),
               ('executive-groups',
                'Painel de análise por grupo',
                '[data-pcm-display-block="executive-groups"]'),
               ('weekly_matrix', 'Desempenho semanal por grupo', '#exec-group-week'),
               ('exceptions', 'Exceções da reforma', '[data-executive-exceptions]')],
 'curve': [('delay_team', 'Gráfico de atrasos por equipe', '#curve-lens-sector'),
           ('delay_group', 'Gráfico de atrasos por grupo', '#curve-lens-group'),
           ('delay_cause', 'Gráfico de atrasos por causa', '#curve-lens-cause')],
 'office': [('office-plant-2d', 'Planta 2D', '[data-pcm-display-block="office-plant-2d"]'),
            ('office-plant-3d', 'Planta 3D', '[data-pcm-display-block="office-plant-3d"]'),
            ('office-movements', 'Aba de movimentações', '[data-pcm-display-block="office-movements"]'),
            ('office-followup', 'Reformas fora da fila ativa', '#office-followup,.queue-followup'),
            ('office-analysis', 'Análises complementares', '#office-analysis')],
 'gantt': [('timeline', 'Linha do tempo do Gantt', '#gantt-view')],
 'finance': [('budget', 'Orçamento de trabalho', '#cost-plan-details')],
 'costs': [('source_note', 'Identificação da fonte e do corte', '.financial-context'),
           ('group_costs', 'Grupos e desvios financeiros', '[data-cost-overview=groups],[data-pcm-block=cost-groups-detail]'),
           ('traceability', 'Rastreabilidade dos custos', '#financial-traceability'),
           ('exceptions', 'Exceções de custos', '.cost-exceptions')],
 'reliability': [('context', 'Período, cobertura e fonte', '.rel-model-context'),
                 ('group_summary', 'Gráfico de disponibilidade dos grupos', '.rel-group-availability'),
                 ('detail_charts', 'Detalhamento dos indicadores', '.rel-detail'),
                 ('complementary', 'Análises complementares', '.rel-complementary'),
                 ('reconciliation', 'Conciliação das O.S.', '.rel-source-reconciliation'),
                 ('audit', 'Base do cálculo de confiabilidade', '.rel-audit')],
 'performance': [('system-health', 'Aplicação, HTTPS e backup', '[data-pcm-block="system-health"]'),
                 ('system-automations', 'Automações e ocorrências', '[data-pcm-block="system-automations"]'),
                 ('system-access', 'Acessos e segurança', '[data-pcm-block="system-access"]'),
                 ('system-performance', 'Painel de desempenho', '[data-pcm-block="system-performance"]')]}
UPDATED_BLOCKS = {'executive': {'groups': ('Planejamento e desvios por grupo', '.group-performance-panel')},
 'office': {'map': ('Plantas da oficina', '.office-plant-panel'),
            'kpis': ('Indicadores dos boxes', '.office-kpis,#office-decision-metrics'),
            'queue': ('Fila por box · painel detalhado', '@Fila por box')},
 'costs': {'kpis': ('Indicadores de custos', '#cost-curve-metrics'),
           'curve': ('Gráfico da Curva S financeira', '.panel:has(#cost-curve)'),
           'ranking': ('Top 10 maiores custos', '[data-cost-overview=equipment]'),
           'routine': ('Custos de manutenção de rotina', '#routine-cost-summary')}}
for page, (label, blocks) in PAGES.items():
    updates = UPDATED_BLOCKS.get(page, {})
    PAGES[page] = (label, [(key, *updates.get(key, (title, selector))) for key, title, selector in blocks]
                   + ADDITIONAL_BLOCKS.get(page, []))

# Páginas incorporadas a outras: configurações antigas seguem valendo na página nova (Central de segurança → Saúde do servidor).
MOVED={'security':'performance'}
ROLES=('geral','administrador','planejador','encarregado','gestor','tv')
# Blocos retirados das telas: somem da lista; uma configuração antiga que ainda os cite continua válida.
RETIRED={('curve','recorded_flow'),('reliability','failures'),('reliability','mtbf_mttr')}

def normalize(value):
    if value is None: return {}
    if not isinstance(value,dict): raise ValueError('Conteúdo por página inválido.')
    result={}
    for role,pages in value.items():
        if role not in ROLES or not isinstance(pages,dict): raise ValueError('Perfil de conteúdo inválido.')
        for page,blocks in pages.items():
            page=MOVED.get(page,page)
            if page not in PAGES or not isinstance(blocks,dict): raise ValueError('Página de conteúdo inválida.')
            allowed={b[0] for b in PAGES[page][1]}
            for block,shown in blocks.items():
                if (page,block) in RETIRED: continue
                if block not in allowed or type(shown) is not bool: raise ValueError('Bloco de conteúdo inválido.')
                result.setdefault(role,{}).setdefault(page,{})[block]=shown
    return result


def normalize_texts(value):
    if value is None: return {}
    if not isinstance(value, dict): raise ValueError('Textos de páginas inválidos.')
    result = {}
    for page, fields in value.items():
        if page in MOVED: continue   # o nome antigo da página incorporada deixa de existir no menu
        if page not in PAGES or not isinstance(fields, dict): raise ValueError('Página inválida.')
        result[page] = {}
        for key, text in fields.items():
            if key not in ('menu','title','description') or not isinstance(text,str): raise ValueError('Texto de página inválido.')
            limit = 500 if key == 'description' else 100
            if len(text)>limit: raise ValueError('Texto de página muito longo.')
            if text.strip(): result[page][key] = text.strip()
    return {k:v for k,v in result.items() if v}


def normalize_presentation(value):
    """Presentation only; role/page/block keys are restricted to the existing catalog."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError('Apresentação de blocos inválida.')
    result = {}
    for role, pages in value.items():
        if role not in ROLES or not isinstance(pages, dict):
            raise ValueError('Perfil inválido.')
        for page, blocks in pages.items():
            page = MOVED.get(page, page)
            if page not in PAGES or not isinstance(blocks, dict):
                raise ValueError('Página inválida.')
            for block, props in blocks.items():
                if (page,block) in RETIRED: continue
                if block not in {b[0] for b in PAGES[page][1]} or not isinstance(props, dict):
                    raise ValueError('Bloco inválido.')
                clean = {}
                for key, val in props.items():
                    if key == 'title' and isinstance(val, str) and len(val) <= 100:
                        if val.strip():
                            clean[key] = val.strip()
                    elif key == 'size' and val in ('auto', 'full', 'column'):
                        clean[key] = val
                    elif key == 'order' and type(val) is int and -100 <= val <= 100:
                        clean[key] = val
                    else:
                        raise ValueError('Propriedade de apresentação inválida.')
                if clean:
                    result.setdefault(role, {}).setdefault(page, {})[block] = clean
    return result
