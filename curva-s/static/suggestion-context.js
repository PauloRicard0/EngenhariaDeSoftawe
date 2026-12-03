export function searchLimitsText(search){
 if(!search)return '';
 const details=[search.multi_shift?'Busca em vários turnos':'Busca em um turno',
  Number.isFinite(search.start_horizon_days)?'horizonte de início: '+search.start_horizon_days+' dias':'',
  Number.isFinite(search.attempts)?search.attempts+' de '+search.attempt_limit+' tentativas':'',
  Number.isFinite(search.combination_limit_per_team)?'até '+search.combination_limit_per_team+' combinações por equipe':'',
  Number.isFinite(search.result_limit)?'até '+search.result_limit+' alternativas':''];
 return details.filter(Boolean).join(' · ')+'. '+(search.truncated?'Busca limitada: outras opções podem existir. ':'')+'Não representa otimização global.';
}
