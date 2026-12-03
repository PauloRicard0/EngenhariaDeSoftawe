// Navigation labels and page headings share one registry. Route IDs and permissions stay unchanged.
export const MENUS=[
 ['Visão geral',['executive','Resumo geral da reforma','home']],
 ['Operação',['office','Oficina digital','box'],['actions','Operação de frotas','truck'],['completed','Reformas finalizadas','check']],
 ['Programação',['week','Programação semanal','calendar']],
 ['Desempenho',['curve','Curva S física','trend'],['reliability','Confiabilidade','gauge']],
 ['Financeiro',['costs','Curva S financeira','cost'],['finance','Orçamento e materiais','cost']],
 ['Planejamento',['planning','Planejamento da reforma','plan'],['gantt','Gantt da reforma','gantt'],['summary','Resumo do planejamento','clipboard'],['plano-aprovado','Planejamento aprovado','lock'],['cronograma-reforma','Cronograma aprovado','calendar'],['resources','Recursos e gargalos','gauge']],
 ['Administração',['settings','Central de Administração','config'],['layout','Layout e Modo TV','palette'],['plant','Planta 3D','workshop'],['history','Histórico de alterações','time'],['performance','Central do sistema','gauge']]
];
export const HEADINGS={
 executive:['Resumo geral da reforma','Entregas, avanço físico e situação operacional do escopo.'],
 actions:['Operação de frotas',''],
 completed:['Reformas finalizadas','Somente equipamentos da reforma com todas as etapas encerradas.'],
 planning:['Planejamento da reforma','Organize o escopo e confira equipes, boxes e prazos antes de aprovar o plano.'],
 summary:['Resumo do planejamento','Confira janelas, carga e situação por classe operacional.'],
 'plano-aprovado':['Planejamento aprovado','Consulte a versão vigente e as aprovações anteriores.'],
 week:['Programação semanal','Programe reformas, corretivas e preventivas sem alterar a baseline.'],
 gantt:['Gantt da reforma','Compare o planejado aprovado com o realizado e navegue pela linha do tempo.'],curve:['Curva S física',''],
 office:['Oficina digital','Consulte a ocupação dos boxes e o avanço das frotas.'],
 reliability:['Confiabilidade','Disponibilidade, MTBF e MTTR das frotas cadastradas no PCM, a partir das ordens de serviço importadas.'],
 costs:['Curva S financeira','Compare o custo realizado de cada equipamento com o planejado e veja onde está o desvio.'],
 resources:['Recursos e gargalos','Consulte a carga aprovada e os impedimentos da simulação.'],
 finance:['Orçamento e materiais','Consulte os lançamentos, informe o custo planejado de cada equipamento e importe a planilha de custos realizados.'],
 settings:['Central de Administração','Pessoas, estrutura da oficina, regras e sistema.'],
 plant:['Planta 3D','Edite áreas, blocos, boxes vinculados e textos da planta. Mover, redimensionar, repartir e excluir valem para o mapa de todos.'],
 layout:['Layout e Modo TV','Cores, fontes, ícones, densidade e Modo TV. As mudanças valem para todos os usuários.'],
 security:['Central de segurança','Tráfego, sessões e auditoria de acesso.'],
 performance:['Central do sistema','Carga, tempo de resposta, sessões e segurança de acesso.'],
 history:['Histórico de alterações','Consulte quem alterou cada dado e em que momento.']
};

export const PAGE_TITLES=Object.fromEntries(MENUS.flatMap(group=>group.slice(1)).map(([id,title])=>[id,title]));
