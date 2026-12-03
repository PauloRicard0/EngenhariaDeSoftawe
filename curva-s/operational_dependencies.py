"""Precedência por modalidade, inclusive a justificativa de liberação já aprovada."""


def issues(mode, *, predecessors=(), task=None, reports=None, record=None, moment=None, clock=None):
    if mode=='cc':
        # CC stages are independent by default; explicit dependencies use the same guard.
        return {i:('pendente',False) for i,p in enumerate(predecessors) if p.get('status')!='Encerrada'}
    if mode=='routine':
        return {i:('pendente',False) for i,p in enumerate(predecessors) if p.get('status')!='Encerrada'}
    if mode!='reform':raise ValueError('Modalidade de manutenção inválida.')
    from motor import restriction_in_execution
    from precedence_exception import applicable
    waived=applicable(task,record,moment)
    result={}
    for key in task.get('deps',[]):
        failure=restriction_in_execution(task,key,reports.get(key,{}),moment,clock)
        if failure:result[key]=(failure,key in waived)
    return result


def predecessors(stages, index, *, sequential=True):
    """Legacy routine keeps its full sequential guard; explicit lists allow branches."""
    stage=stages[index]
    if 'predecessors' not in stage:
        return list(stages[:index]) if sequential else []
    wanted=set(stage['predecessors'])
    return [s for i,s in enumerate(stages) if str(s.get('stage_id',i)) in wanted]


def normalize(stages, raw, *, sequential=True):
    """Persist stable IDs. Dependencies point backwards in the displayed stage order."""
    from operational_errors import DependencyPending
    known={str(s.get('stage_id',i)):i for i,s in enumerate(stages)}
    if len(known)!=len(stages):raise DependencyPending('Há etapas com identificadores repetidos.')
    for i,stage in enumerate(stages):
        value=raw[i] if i<len(raw) else None
        if value is None:
            default=[str(stages[i-1].get('stage_id',i-1))] if sequential and i else []
            value=default if stage.get('dependency_mode')=='sequence' else stage.get('predecessors',default)
            stage.setdefault('dependency_mode','sequence' if sequential else 'independent')
        else:stage['dependency_mode']='explicit'
        if not isinstance(value,list) or len(value)>len(stages):raise DependencyPending('Informe a lista de predecessoras da etapa.')
        result=[]
        for key in value:
            if type(key) is int:
                if not 0<=key<i:raise DependencyPending('Selecione somente etapas anteriores como predecessoras.')
                key=str(stages[key].get('stage_id',key))
            if not isinstance(key,str) or key not in known or known[key]>=i or key in result:
                raise DependencyPending('Predecessora inválida, repetida ou fora da sequência de cadastro.')
            result.append(key)
        stage['predecessors']=result
    for i,stage in enumerate(stages):
        if stage.get('status')!='Programada':continue
        for prior in predecessors(stages,i):
            if prior.get('status')=='Cancelada':raise DependencyPending('Uma predecessora está cancelada. Revise o vínculo.')
            limit=prior.get('actual_end') if prior.get('status')=='Encerrada' else prior.get('operational_end') or prior.get('end')
            if limit and stage.get('start') and stage['start']<limit:
                raise DependencyPending('A janela da etapa deve começar após a liberação das predecessoras.')


def descendant_indices(stages, index):
    selected={index}
    while True:
        ids={str(stages[i].get('stage_id',i)) for i in selected}
        more={i for i in range(index+1,len(stages)) if ids.intersection(str(p.get('stage_id',stages.index(p))) for p in predecessors(stages,i))}
        if more<=selected:return sorted(selected-{index})
        selected.update(more)
