"""Permissões das operações HTTP da oficina."""

import json


WORK_PAGES = ('curve','gantt','office','actions','week')
PLAN_PAGES = ('planning','summary','plano-aprovado','resources')
ADMIN_PAGES = ('finance','settings','layout','plant','history')
COST_PAGE = 'costs'
RELIABILITY_PAGE = 'reliability'   # MTBF, MTTR e disponibilidade a partir das O.S. importadas
ROLE_PAGES = {
    'administrador': WORK_PAGES + PLAN_PAGES + ADMIN_PAGES + (COST_PAGE, RELIABILITY_PAGE),
    'planejador': WORK_PAGES + tuple(p for p in PLAN_PAGES if p!='plano-aprovado') + ('settings','plant',COST_PAGE,RELIABILITY_PAGE),
    'encarregado': WORK_PAGES + (RELIABILITY_PAGE,),
    'gestor': WORK_PAGES + (COST_PAGE, RELIABILITY_PAGE),
    'tv': WORK_PAGES + (COST_PAGE, RELIABILITY_PAGE),  # somente com liberação explícita; default_pages mantém o perfil sem custos
}
UTILITIES = ('tv','print')


def default_pages(role, grants):
    """Acessos de contas gravadas antes da escolha de telas."""
    pages = list(WORK_PAGES)
    if role == 'administrador' or role == 'planejador' and 'plan' in grants:
        pages.extend(p for p in PLAN_PAGES if role=='administrador' or p!='plano-aprovado')
    if role == 'administrador' and 'finance' in grants:
        pages.extend(['finance', COST_PAGE])  # custos são dados sensíveis: só quem já via Custos e materiais, até o administrador liberar
    if role in ('administrador','planejador','gestor'):
        pages.append(RELIABILITY_PAGE)
    if role in ('administrador','planejador') and 'config' in grants:
        pages.extend(['settings', 'plant'])
        if role == 'administrador':
            pages.extend(['layout', 'history'])
    return pages


def account_access(user, grants=None):
    """Saved choices are authoritative, including records from older releases.

    Empty access retains the established role defaults. A nonempty legacy JSON
    already records an explicit selection, so compatibility never grants another
    page on each read. No schema or bulk permission migration is necessary.
    """
    role = user['role']
    grants = json.loads(user['permissions']) if grants is None else grants
    if user['access']:
        access = json.loads(user['access'])
        pages = [page for page in access['pages'] if page in ROLE_PAGES[role]]
        return dict(pages=pages, utilities=access['utilities'])
    return dict(pages=default_pages(role,grants), utilities=list(UTILITIES))


def normalize_access(value, role):
    if not isinstance(value,dict):
        raise ValueError('Confira as telas e utilidades permitidas.')
    pages, utilities = value.get('pages'), value.get('utilities')
    if not isinstance(pages,list) or not pages or any(page not in ROLE_PAGES[role] for page in pages):
        raise ValueError('Selecione pelo menos uma tela disponível para o perfil.')
    if not isinstance(utilities,list) or any(item not in UTILITIES for item in utilities):
        raise ValueError('Confira as utilidades permitidas.')
    return json.dumps(dict(pages=[page for page in ROLE_PAGES[role] if page in pages],
                           utilities=[item for item in UTILITIES if item in utilities]))


ROUTES = {
    'GET': {
        '/api/session': (), '/api/state': (), '/api/account-overview': ('users',), '/api/routine': (), '/api/tv-status': ('config',), '/api/costs': (), '/api/performance': ('users',), '/api/security': ('users',), '/api/security-export': ('users',),
        '/api/history': (), '/api/history/detail': (), '/api/report.pdf': (), '/api/actual-times.xlsx': ('config',),
        '/api/data-maintenance': ('config',), '/api/config-package': ('config',),
        '/api/cost-order-review': ('finance',),
        '/api/office-asset': (),
    },
    'POST': {
        '/api/login': (), '/api/recover': (), '/api/pair': (), '/api/account-admin': ('users',), '/api/my-recovery-codes': (), '/api/confirm-identity': (), '/api/logout': (), '/api/routine': ('plan','edit'), '/api/tv-heartbeat': (), '/api/tv-refresh': ('config',), '/api/password': (), '/api/profile': (),
        '/api/user': ('users',), '/api/user-status': ('users',), '/api/security-revoke': ('users',),
        '/api/config': ('config',), '/api/equipment': ('config',), '/api/office-appearance': ('config',), '/api/office-looks': ('config',), '/api/group-owners': ('config',), '/api/targets': ('config',), '/api/commitment': ('edit',), '/api/mail': ('config',), '/api/mail-send': ('config',),
        '/api/layout': ('config',), '/api/plant': ('config',),
        '/api/catalog-archive': ('config',), '/api/catalog-reset': ('config',),
        '/api/data-maintenance': ('config',), '/api/config-package': ('config',),
        '/api/class-window': ('config',), '/api/catalog-scope': ('config',), '/api/names': ('config',),
        '/api/maintenance-structure': ('config',), '/api/task': ('config',),
        '/api/excel-preview': ('config',), '/api/excel-import': ('config',),
        '/api/planning-order': ('plan',), '/api/validate': ('plan',), '/api/simulation': ('plan',),
        '/api/approve': ('approve',), '/api/planning-clear': ('approve',),
        '/api/baseline-version': (), '/api/approved-schedule': (), '/api/fleet-qr': (), '/api/physical': (), '/api/report.pdf': (), '/api/fleet-progress': (), '/api/box-time': (), '/api/fleet-passport': (), '/api/order-review': ('edit',),
        '/api/outbox-receipts': ('edit',), '/api/actual': ('edit',), '/api/fleet-readiness': ('edit',),
        '/api/location': ('edit',), '/api/location-audit': ('config',), '/api/reform-queue': ('edit',),
        '/api/substitution': ('edit',), '/api/finance': ('finance',),
        '/api/replan': ('edit','approve'),
        '/api/cost-plan': ('config',), '/api/cost-preview': ('config',), '/api/cost-import': ('config',), '/api/cost-clear': ('config',),
        '/api/cost-order-review': ('finance',),
        '/api/reliability': (), '/api/reliability-settings': ('config',), '/api/reliability-preview': ('config',),
        '/api/reliability-import': ('config',), '/api/reliability-clear': ('config',),
        '/api/mail-test': ('config',), '/api/office-asset': ('config',), '/api/data-source': ('config',),
    },
}

OPERATION_ROUTES = {
    '/api/routine', '/api/outbox-receipts', '/api/reform-queue',
    '/api/tv-heartbeat', '/api/session', '/api/state', '/api/logout', '/api/password', '/api/profile', '/api/confirm-identity',
    '/api/physical', '/api/fleet-progress', '/api/box-time', '/api/fleet-passport',
    '/api/fleet-qr', '/api/approved-schedule', '/api/order-review',
    '/api/baseline-version',  # R2 (12.6): consulta da baseline por perfil; nomes e escopo filtrados no servidor
    '/api/actual', '/api/fleet-readiness', '/api/location', '/api/substitution', '/api/replan', '/api/commitment', '/api/report.pdf',
    '/api/costs', '/api/reliability',
}
# GET /api/office-asset (ícone próprio) vale para qualquer sessão: a imagem aparece em todas as telas da oficina.
OPERATION_ROUTES_GET = {'/api/office-asset'}

# Só o Administrador usa estas rotas, mesmo que o perfil tenha a permissão marcada.
ADMIN_ONLY = {
    '/api/account-admin', '/api/my-recovery-codes', '/api/account-overview',
    '/api/tv-status', '/api/tv-refresh', '/api/location-audit', '/api/performance', '/api/security', '/api/security-export', '/api/security-revoke',
    '/api/user', '/api/user-status', '/api/approve', '/api/finance', '/api/history', '/api/history/detail',
    '/api/names', '/api/catalog-reset', '/api/reliability-clear', '/api/mail-test', '/api/data-source', '/api/planning-clear', '/api/layout', '/api/cost-clear', '/api/data-maintenance', '/api/config-package',
    '/api/cost-order-review',
}
# Fora das rotas de operação, só o Administrador e o Planejador (com as permissões Cadastros e Simulação).
PLANNING_ROLES = ('administrador', 'planejador')

ROUTE_PAGES = {
    '/api/routine': ('week',),
    '/api/performance': ('settings',), '/api/security': ('settings',), '/api/security-export': ('settings',), '/api/security-revoke': ('settings',),
    '/api/history': ('history',), '/api/history/detail': ('history',),
    '/api/actual-times.xlsx': ('settings',),
    '/api/user': ('settings',), '/api/user-status': ('settings',), '/api/account-admin': ('settings',), '/api/account-overview': ('settings',),
    '/api/config': ('settings',), '/api/equipment': ('settings',), '/api/office-appearance': ('office','settings'), '/api/office-looks': ('office','settings'), '/api/group-owners': ('settings',), '/api/targets': ('settings',), '/api/mail': ('settings',), '/api/mail-send': ('settings',), '/api/report.pdf': ('curve',),
    '/api/tv-status': ('layout',), '/api/tv-refresh': ('layout',), '/api/layout': ('layout',), '/api/plant': ('office','settings','plant'),
    '/api/catalog-archive': ('settings',), '/api/catalog-reset': ('settings',),
    '/api/data-maintenance': ('settings',), '/api/config-package': ('settings',),
    '/api/class-window': ('settings',), '/api/catalog-scope': ('settings','planning'),
    '/api/names': ('settings',), '/api/maintenance-structure': ('settings',),
    '/api/task': ('planning','settings'),
    '/api/excel-preview': ('settings',), '/api/excel-import': ('settings',),
    '/api/planning-order': ('planning',), '/api/validate': ('planning',), '/api/simulation': PLAN_PAGES,
    '/api/approve': ('planning','plano-aprovado'), '/api/planning-clear': ('planning',),
    '/api/baseline-version': WORK_PAGES + PLAN_PAGES, '/api/approved-schedule': ('week',),
    '/api/physical': ('curve','actions'), '/api/fleet-progress': ('curve','actions','office'),
    '/api/box-time': ('actions',), '/api/fleet-qr': ('actions',), '/api/order-review': WORK_PAGES, '/api/fleet-passport': ('actions','office','completed','week','curve'), '/api/location-audit': ('office','actions'),
    '/api/outbox-receipts': WORK_PAGES, '/api/actual': WORK_PAGES, '/api/fleet-readiness': ('actions',), '/api/commitment': WORK_PAGES, '/api/location': WORK_PAGES, '/api/reform-queue': WORK_PAGES,
    '/api/substitution': ('office',), '/api/finance': ('finance',), '/api/replan': ('actions','planning'),
    '/api/costs': (COST_PAGE,), '/api/cost-plan': (COST_PAGE,), '/api/cost-preview': (COST_PAGE,),
    '/api/cost-import': (COST_PAGE,), '/api/cost-clear': (COST_PAGE,),
    '/api/cost-order-review': (COST_PAGE, 'finance'),
    '/api/reliability': (RELIABILITY_PAGE,), '/api/reliability-settings': (RELIABILITY_PAGE,),
    '/api/reliability-preview': (RELIABILITY_PAGE,), '/api/reliability-import': (RELIABILITY_PAGE,),
    '/api/reliability-clear': (RELIABILITY_PAGE,), '/api/mail-test': ('settings',),
    '/api/data-source': (RELIABILITY_PAGE, COST_PAGE, 'settings'),
}


DEVICE_READ_POST = frozenset({
    '/api/physical', '/api/fleet-progress', '/api/box-time', '/api/fleet-passport',
    '/api/fleet-qr', '/api/approved-schedule', '/api/baseline-version', '/api/reliability',
    '/api/logout', '/api/tv-heartbeat',
})


def authorize(method,path,user,payload):
    if 'device_readonly' in user.keys() and user['device_readonly'] and method=='POST' and path not in DEVICE_READ_POST:
        raise PermissionError('A TV pareada é somente leitura. Acesse sua conta pessoal para registrar ou autorizar operações.')
    grants=json.loads(user['permissions'])
    required=ROUTES[method][path]
    if path not in OPERATION_ROUTES and not (method=='GET' and path in OPERATION_ROUTES_GET):
        if user['role'] not in PLANNING_ROLES or (user['role']!='administrador' and path in ADMIN_ONLY):
            raise PermissionError('Esta área é exclusiva do perfil Administrador.')
    if path=='/api/simulation' and payload.get('action')=='status':
        required=('plan','approve')
    if required and not any(permission in grants for permission in required):
        raise PermissionError('Seu perfil não tem permissão para esta operação.')
    screens=ROUTE_PAGES.get(path)
    if path=='/api/location' and payload.get('box'):
        screens=WORK_PAGES
    # Routine execution is also exposed from the fleet and workshop pages.
    # Scheduling, configuration and finance remain restricted to their own screens.
    if method=='POST' and path=='/api/routine' and payload.get('action') in ('enter','start','progress','finish','exit','resume','suspend','ready_return','reopen','edit_details','correct_os','swap_crew','crew_alternatives'):
        screens=WORK_PAGES
        if 'edit' not in grants:raise PermissionError('Seu perfil não tem permissão de apontamento.')
    if method=='POST' and path=='/api/routine' and payload.get('action') in ('agenda_resume','agenda_reactivate','agenda_suspend','agenda_withdraw','agenda_priority'):
        screens=WORK_PAGES
        action=payload['action']
        if action=='agenda_priority' and 'plan' not in grants:
            raise PermissionError('Alterar a prioridade exige permissão de planejar.')
        if action in ('agenda_resume','agenda_reactivate') and 'edit' not in grants:
            raise PermissionError('Seu perfil não tem permissão de apontamento.')
        if action in ('agenda_suspend','agenda_withdraw'):
            from operational_permissions import require
            require(grants,'attendance_manage',edit=action=='agenda_suspend')
    if path=='/api/simulation' and payload.get('action') not in ('status','get'):
        screens=('planning',)
    if screens and not set(screens).intersection(account_access(user,grants)['pages']):
        raise PermissionError('Seu usuário não tem acesso à tela desta operação.')
    return grants
