import {dateKey} from './util.js';
export const recordHour=value=>value?.slice(11,16)||'';
export function actualDatePayload(values,row){
 const result={...values};
 for(const [field,label] of [['actual_start','início real'],['actual_end','fim real']]){
  const day=values[field],hour=values[field+'_time'];
  const existingDateOnly=day===dateKey(row[field])&&!recordHour(row[field]);
  if(hour&&!day)throw new Error('Informe a data do '+label+'.');
  if(day&&!hour&&!existingDateOnly)throw new Error('Informe a hora do '+label+'.');
  result[field]=hour?day+'T'+hour:day;
  delete result[field+'_time'];
 }
 if('people' in values){
  const chosen=values.people?values.people.split(','):[];
  result.people=chosen;
  result.actual_roster_explicit=true;
 }
 return result;
}
