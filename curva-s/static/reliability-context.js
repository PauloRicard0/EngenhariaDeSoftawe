// Shared display contract for the analytical page and presentation mode.
export const RELIABILITY_DEFAULT_PRESET='90';
export const RELIABILITY_PRESETS=[
 ['7','Últimos 7 dias'],['15','Últimos 15 dias'],['30','Últimos 30 dias'],
 ['90','Últimos 90 dias'],['180','Últimos 6 meses'],['365','Últimos 12 meses'],
 ['year','Ano atual'],['custom','Período personalizado']
];
export const RELIABILITY_TV_PAGES={
 reliability:[{key:'reliability'},{key:'rel_availability_monthly',title:'Disponibilidade mês a mês'}],
 rel_groups:[{key:'rel_groups'},{key:'rel_groups_monthly',title:'Disponibilidade mensal por grupo'}],
 rel_times:[{key:'rel_times',title:'MTBF mês a mês'},{key:'rel_mttr',title:'MTTR mês a mês'}],
 rel_story_investigate:[{key:'rel_story_investigate',title:'Sistemas com mais falhas'},{key:'rel_story_fleets',title:'Frotas para investigação'}]
};
export function defaultReliabilityTvFilters(){
 return {preset:RELIABILITY_DEFAULT_PRESET,exclude_groups:[],rank:'availability'};
}
export function reliabilityPeriodLabel(preset){
 return RELIABILITY_PRESETS.find(([key])=>key===preset)?.[1]||'Período informado';
}
export function reliabilityFilterLabels(filters={}){
 const names={group:'Grupo',class:'Classe',equipment:'Frota',workshop:'Oficina',category:'Categoria'};
 const labels=Object.entries(names).filter(([key])=>filters[key]).map(([key,label])=>label+': '+filters[key]);
 if(filters.exclude_groups?.length)labels.push('Excluídos: '+filters.exclude_groups.join(', '));
 return labels.length?labels:['Todas as frotas permitidas'];
}
