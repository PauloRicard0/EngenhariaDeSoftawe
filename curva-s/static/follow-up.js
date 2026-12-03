// Regras de acompanhamento e cobrança, sem DOM e sem estado da tela: semáforo com tolerância,
// Pareto das causas de atraso e a fila de envios offline. Conferidas contra o Python em tests/check_follow_up.mjs.
import {officeWindows} from './resource-calendar.js';

export const VERDICTS={
 ok:{label:'Dentro da tolerância',tone:'green'},
 attention:{label:'Atenção',tone:'amber'},
 critical:{label:'Crítico',tone:'red'},
 stale:{label:'Verificar apontamento',tone:'grey'}
};
export const DEFAULT_TARGETS={tolerance:{attention_pp:2,critical_pp:5},stale_hours:16,queue_fleets:3,queue_days:5,exit_grace_hours:4,block_reasons:[]};
export const targetsOf=config=>({...DEFAULT_TARGETS,...(config?.targets||{}),tolerance:{...DEFAULT_TARGETS.tolerance,...(config?.targets?.tolerance||{})}});

// Espelha targets.level(desvio_pp, metas): desvio positivo ou dentro da tolerância de atenção é "ok".
export function toleranceLevel(deviationPp,targets){
 if(!Number.isFinite(deviationPp))return 'ok';
 const behind=-deviationPp;
 if(behind>targets.tolerance.critical_pp)return 'critical';
 if(behind>targets.tolerance.attention_pp)return 'attention';
 return 'ok';
}
// Espelha targets.verdict: o desvio que só passa da tolerância por etapas sem apontamento recente vira "verificar apontamento".
export function verdict(deviationPp,stalePp,targets){
 if(toleranceLevel(deviationPp,targets)==='ok')return 'ok';
 const confirmed=toleranceLevel(deviationPp+(stalePp||0),targets);
 return confirmed==='ok'?'stale':confirmed;
}
// Cor de um valor em pontos percentuais: vermelho e âmbar só depois da tolerância; adiantado fica verde.
export function deviationTone(deviationPp,targets){
 const level=toleranceLevel(deviationPp,targets);
 return level==='critical'?'red':level==='attention'?'amber':Math.round(deviationPp*10)>0?'green':'muted';
}

// Espelha report.pareto: causas por horas pendentes, da maior para a menor, com o percentual acumulado.
export function pareto(stages){
 const byCause=new Map();
 for(const item of stages){
  const entry=byCause.get(item.cause)||{cause:item.cause,stages:0,hours:0};
  entry.stages++;entry.hours+=item.hours;
  byCause.set(item.cause,entry);
 }
 const ordered=[...byCause.values()].sort((a,b)=>b.hours-a.hours||a.cause.localeCompare(b.cause,'pt-BR'));
 const whole=ordered.reduce((total,entry)=>total+entry.hours,0)||1;
 let running=0;
 return ordered.map(entry=>{
  running+=entry.hours;
  return {...entry,hours:Math.round(entry.hours*10)/10,share:100*entry.hours/whole,cumulative:100*running/whole};
 });
}

// Estado das etapas atrasadas diante das datas prometidas: o que ainda precisa de cobrança.
export function collection(stages){
 const count={none:0,active:0,missed:0};
 for(const item of stages)count[item.commitment||'none']++;
 return {...count,uncommitted:stages.filter(item=>!item.commitment),broken:stages.filter(item=>item.commitment==='missed')};
}

// ---- Horários do apontamento ----------------------------------------------------------------------------------------
// Mesmo critério de workhours.reason: por que um horário com data e hora não cai no expediente cadastrado ('' quando cai).
const WEEKDAY_NAMES=['segunda-feira','terça-feira','quarta-feira','quinta-feira','sexta-feira','sábado','domingo'];
const minutesOf=clock=>{const [hour,minute]=clock.split(':');return Number(hour)*60+Number(minute);};
export function scheduleReason(stamp,calendar){
 if(!stamp||stamp.length!==16||calendar?.open_24h||!calendar?.shifts?.length)return '';
 if((calendar.holidays||[]).includes(stamp.slice(0,10)))return 'cai em feriado';
 const [year,month,day]=stamp.slice(0,10).split('-').map(Number);
 const weekday=(new Date(Date.UTC(year,month-1,day)).getUTCDay()+6)%7;
 if(!calendar.weekdays.includes(weekday))return 'cai em '+WEEKDAY_NAMES[weekday]+', dia sem expediente';
 const at=minutesOf(stamp.slice(11)), shifts=calendar.shifts;
 if(shifts.some(([first,last])=>first>last)){
  return officeWindows(calendar,stamp.slice(0,10)).some(([first,last])=>first<=at&&at<=last)?'':'cai fora do horário padrão da oficina';
 }
 if(shifts.some(([first,last])=>minutesOf(first)<=at&&at<=minutesOf(last)))return '';
 if(at<minutesOf(shifts[0][0]))return 'é antes do início do turno ('+shifts[0][0]+')';
 if(at>minutesOf(shifts.at(-1)[1]))return 'é depois do fim do turno ('+shifts.at(-1)[1]+')';
 for(let index=0;index<shifts.length-1;index++){
  if(minutesOf(shifts[index][1])<at&&at<minutesOf(shifts[index+1][0]))return 'cai no intervalo entre turnos ('+shifts[index][1]+' às '+shifts[index+1][0]+')';
 }
 return '';
}

// Mesmo cálculo de motor.dependency_limit: o que cada predecessora já registrou e o primeiro início aceito nesta etapa.
const stampMs=stamp=>{
 const [day,clock='00:00:00']=stamp.split('T'), [year,month,date]=day.split('-').map(Number), [hour,minute,second=0]=clock.split(':').map(Number);
 return Date.UTC(year,month-1,date,hour,minute,second);
};
export function limitAfter(point,lag){
 if(!lag)return point;
 return new Date(stampMs(point.length>10?point:point+'T23:59:59')+lag*60000).toISOString().slice(0,16);
}
export function precedenceInfo(row,byId,finished){
 const items=[];
 for(const dep of row.deps||[]){
  const rule=row.dependency_rules&&Object.hasOwn(row.dependency_rules,dep)?row.dependency_rules[dep]:{type:'TI',lag:0};
  const previous=byId.get(dep)||{};
  const start=rule.type==='II';
  const point=start?previous.actual_start||'':previous.status===finished&&previous.pct===100?previous.actual_end||'':'';
  items.push({id:dep,type:rule.type,lag:rule.lag||0,event:start?'início':'término',point,limit:point?limitAfter(point,rule.lag||0):'',previous});
 }
 const limits=items.map(item=>item.limit).filter(Boolean);
 const key=stamp=>stamp.length>10?stamp:stamp+'T00:00';
 const earliest=limits.length?limits.reduce((a,b)=>key(b)>key(a)?b:a):'';
 return {items,earliest,waiting:items.filter(item=>!item.point).map(item=>item.id)};
}

// ---- Fila de envios offline -----------------------------------------------------------------------------------------
// Apontamentos e novas datas feitos sem rede ficam neste aparelho e seguem em ordem quando a conexão volta. Cada envio tem um
// identificador próprio: se a resposta se perdeu depois de o servidor gravar, o reenvio é reconhecido e não duplica.
export function newRequestId(random=globalThis.crypto){
 if(random?.randomUUID)return random.randomUUID();
 if(random?.getRandomValues)return Array.from(random.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
 return Array.from({length:32},()=>Math.floor(Math.random()*16).toString(16)).join('');
}
// Falha de rede ou servidor indisponível: vale guardar e tentar de novo. Erros de validação (422) e conflitos (409) não.
export function isNetworkFailure(error){
 return error instanceof TypeError||error?.name==='AbortError'||[0,502,503,504].includes(error?.status);
}
export function createOutbox(storage,key='pcm.outbox'){
 const rejectedKey=key+'.rejected';
 const read=()=>{
  const raw=JSON.parse(storage.getItem(key)||'[]');
  if(raw?.schema===2&&Array.isArray(raw.pending)&&Array.isArray(raw.rejected))return raw;
  const rejected=JSON.parse(storage.getItem(rejectedKey)||'[]');
  if(!Array.isArray(raw)||!Array.isArray(rejected))throw new Error('Fila local inválida. Preserve os dados e solicite suporte.');
  return {schema:2,pending:raw,rejected};
 };
 const safe=()=>{try{return read();}catch{return {pending:[],rejected:[]};}};
 const mutate=fn=>{try{const state=read();fn(state);storage.setItem(key,JSON.stringify(state));return true;}catch{return false;}};
 const belongs=(item,user,database)=>item.user===user&&(database===undefined||(item.database??null)===database);
 const advance=(state,done)=>{
  if(done.path!=='actual')return;
  state.pending=state.pending.map(item=>item.id!==done.id&&item.path==='actual'&&belongs(item,done.user,done.database??null)&&item.body.id===done.body.id&&item.body.version<=done.body.version
   ?{...item,body:{...item.body,version:done.body.version+1}}:item);
 };
 return {
  healthy(){try{read();return true;}catch{return false;}},
  list:(user,database)=>safe().pending.filter(item=>belongs(item,user,database)),
  rejected:(user,database)=>safe().rejected.filter(item=>belongs(item,user,database)),
  add(item){return mutate(s=>{if(!s.pending.some(x=>x.id===item.id)&&!s.rejected.some(x=>x.id===item.id))s.pending.push(item);});},
  remove(id){return mutate(s=>{s.pending=s.pending.filter(x=>x.id!==id);});},
  patch(id,change){return mutate(s=>{s.pending=s.pending.map(x=>x.id===id?{...x,...change}:x);});},
  reject(item,message){return mutate(s=>{s.pending=s.pending.filter(x=>x.id!==item.id);s.rejected=s.rejected.filter(x=>x.id!==item.id);s.rejected.push({...item,message});});},
  dismiss(id){return mutate(s=>{s.pending=s.pending.filter(x=>x.id!==id);s.rejected=s.rejected.filter(x=>x.id!==id);});},
  advance(done){return mutate(s=>advance(s,done));},
  acknowledge(done){return mutate(s=>{advance(s,done);s.pending=s.pending.filter(x=>x.id!==done.id);});}
 };
}
// Envia os envios guardados de `user`, do mais antigo ao mais novo. Para na primeira falha de rede.
export async function flushOutbox(box,user,send,database){
 const result={sent:[],rejected:[],offline:false,storageError:false,authRequired:false};
 if(box.refresh)await box.refresh();
 if(!box.healthy()){result.storageError=true;return result;}
 for(const item of box.list(user,database)){
  const current=box.list(user,database).find(entry=>entry.id===item.id);
  if(!current)continue;
  try{
   await send(current.path,{...current.body,request_id:current.id,
    ...(database?{database_id:database,queue_user:user}:{})});
   if(!await box.acknowledge(current)){result.storageError=true;break;}
   result.sent.push(current);
  }catch(error){
   if(isNetworkFailure(error)){result.offline=true;break;}
   if(error?.status===401){result.authRequired=true;break;}
   if(error.body?.date_review){
    if(!await box.patch(current.id,{review:error.body}))result.storageError=true;
    break;
   }
   if(!await box.reject(current,error.message||'O servidor não aceitou o envio.')){result.storageError=true;break;}
   result.rejected.push({...current,message:error.message});
  }
 }
 return result;
}
// Campos dos apontamentos guardados, por etapa, para a tela mostrar o que o aparelho já registrou enquanto o envio espera.
export function pendingPatches(items){
 const patches=new Map();
 for(const item of items){
  if(item.path!=='actual')continue;
  const body=item.body, fields=patches.get(body.id)||{queued:0};
  for(const name of ['status','pct','actual_start','actual_end','paused','notes','owner','block_kind','block_note','people'])if(name in body)fields[name]=body[name];
  const at=item.queued&&new Intl.DateTimeFormat('sv-SE',{dateStyle:'short',timeStyle:'short',timeZone:'America/Sao_Paulo'})
   .format(new Date(item.queued)).replace(' ','T');
  if(at&&body.now&&!fields.actual_start)fields.actual_start=at;
  if(at&&body.now==='end')fields.actual_end=at;
  if('block_kind' in body)fields.block=body.block_kind?body.block_kind+(body.block_note?': '+body.block_note:''):'';
  fields.queued++;
  patches.set(body.id,fields);
 }
 return patches;
}
