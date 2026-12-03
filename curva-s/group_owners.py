"""Responsáveis por grupo de equipamentos (Administração → Cadastros → Responsáveis por grupo).

Cada grupo pode ter um responsável e um substituto. Os nomes são texto livre: podem coincidir com uma pessoa do
cadastro de executantes ou com o nome de exibição de um usuário, mas também podem ser de quem não usa o sistema
(gerente, supervisor). A lista fica nos cadastros do SQLite, em `group_owners`, e aparece na Curva S, nas frotas
em atraso e na ficha da frota.
"""

import standards

MAX_GROUPS = 500
NAME_LIMIT = standards.MAX_NAME


def current(config, field='group_owners'):
    """Responsáveis gravados, sempre como `{grupo: {'owner': nome, 'deputy': nome}}`."""
    saved = config.get(field)
    return saved if isinstance(saved, dict) else {}


def normalize(value, groups, kind='grupo'):
    """Valida os responsáveis informados e devolve só os grupos que têm responsável.

    `groups` é o vocabulário dos grupos cadastrados (`standards.group_names`): um responsável só pode ser definido
    para um grupo que existe, e o grupo assume a grafia cadastrada. O substituto exige um responsável e não pode
    ser a mesma pessoa.
    """
    if value in (None, ''):
        return {}
    if not isinstance(value, dict):
        raise ValueError('Configuração de responsáveis inválida.')
    if len(value) > MAX_GROUPS:
        raise ValueError(f'Informe no máximo {MAX_GROUPS} responsáveis.')
    result = {}
    for name, item in value.items():
        if not isinstance(name, str) or not isinstance(item, dict):
            raise ValueError('Configuração de responsáveis inválida.')
        team = kind == 'equipe'
        article, of, registered = ('a', 'da', 'cadastrada') if team else ('o', 'do', 'cadastrado')
        label = standards.text(name, f'{article} {kind}')
        if not groups.knows(label):
            where = ' em Equipamentos' if kind == 'grupo' else ''
            raise ValueError(f'{article.upper()} {kind} {label} não está {registered}{where}.')
        label = groups.canonical(label)
        owner = standards.text(item.get('owner'), f'o responsável {of} {kind} {label}', limit=NAME_LIMIT, required=False)
        deputy = standards.text(item.get('deputy'), f'o substituto {of} {kind} {label}', limit=NAME_LIMIT, required=False)
        if deputy and not owner:
            raise ValueError(f'Informe o responsável {of} {kind} {label} antes do substituto.')
        if owner and deputy and standards.fold(owner) == standards.fold(deputy):
            raise ValueError(f'O substituto {of} {kind} {label} deve ser outra pessoa.')
        if label in result:
            raise ValueError(f'{article.upper()} {kind} {label} foi informad{"a" if team else "o"} mais de uma vez.')
        display = standards.text(item.get('display_name'), 'o nome no pódio', required=False) if team else ''
        record = {key: text for key, text in (('owner', owner), ('deputy', deputy), ('display_name', display)) if text}
        if record:
            result[label] = record
    return dict(sorted(result.items(), key=lambda entry: standards.fold(entry[0])))
