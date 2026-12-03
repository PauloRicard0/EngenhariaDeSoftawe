// Accessible, nonblocking dialog shared by maintenance commands; values are never interpolated as HTML.
import {createImpedimentFields} from './impediment-fields.js';
import {WITHDRAW_LABEL} from './physical-actions.js';
export function validExecutionOS(value){
 if(typeof value!=='string'&&!Number.isInteger(value))return false;
 const raw=String(value).trim();
 const key=raw.normalize('NFKD').replace(/[^a-z0-9]/gi,'').toUpperCase();
 return raw.length<=120&&!!key&&!/^0+$/.test(key)&&!['ADEFINIR','SEMOS','NAOINFORMADA','PENDENTE','NA'].includes(key);
}
let pending=null;
function ask(title,{value,options=null,accept='Confirmar',type='text',heading='Gestão de manutenção'}={}){
 if(pending)return Promise.resolve(null);
 return new Promise(resolve=>{
  const dialog=document.createElement('dialog');dialog.className='maintenance-command';
  const form=document.createElement('form');form.method='dialog';
  const head=document.createElement('h2');head.textContent=heading;head.id='pcm-command-heading';dialog.setAttribute('aria-labelledby',head.id);
  const label=document.createElement('label');label.textContent=title;label.style.whiteSpace='pre-line';
  let field=null;
  if(options){field=document.createElement('select');for(const [v,t] of options){const o=document.createElement('option');o.value=v;o.textContent=t;field.append(o);}label.append(field);}
  else if(value!==undefined){field=document.createElement('input');field.type=type;field.value=value;label.append(field);
   if(type==='password'){field.required=true;field.maxLength=256;field.autocomplete='current-password';}}
  const buttons=document.createElement('div');buttons.className='actions';
  for(const [v,t,c] of [['cancel','Voltar','secondary'],['ok',accept,'primary']]){const b=document.createElement('button');b.value=v;b.type='submit';b.formNoValidate=v==='cancel';b.className='btn '+c+(/^(Confirmar entrada|Confirmar transferência|Confirmar retirada)/.test(heading)?v==='ok'?' btn-large':' btn-default':'');b.textContent=t;buttons.append(b);}
  form.append(head,label,buttons);dialog.append(form);document.body.append(dialog);pending=dialog;
  dialog.addEventListener('close',()=>{const result=dialog.returnValue==='ok'?(field?field.value:true):null;if(type==='password')field.value='';pending=null;dialog.remove();resolve(result);},{once:true});
  // Enter confirma (antes, o primeiro botão do formulário — Voltar — era o padrão e o Enter cancelava).
  if(field&&field.tagName==='INPUT')field.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();if(field.reportValidity())dialog.close('ok');}});
  dialog.showModal();if(field){field.focus();if(field.type==='text')field.select();}
 });
}
export const askText=(title,value='',heading)=>ask(title,{value,heading:heading||undefined,type:title.includes('AAAA-MM-DDTHH:MM')?'datetime-local':title.includes('AAAA-MM-DD')?'date':'text'});
export const askPassword=()=>ask('Senha atual',{value:'',type:'password',heading:'Confirmar identidade',accept:'Confirmar identidade'});
export const askConfirm=async(title,heading)=>(await ask(title,{heading:heading||undefined}))===true;
export const askPresence=async(pause=false)=>{const value=await ask('Situação física do equipamento'+(pause?' · a pausa mantém a vaga até a retirada confirmada.':''),{options:[['keep','Permanece fisicamente no box · vaga ocupada'],['remove','Confirmo que saiu fisicamente · liberar a vaga']]});return value===null?null:value==='remove';};
export const askChoice=(title,options)=>ask(title,{options});

// Suspending the fleet reservation affects all its live reform stages; it is not a stage pause.
export function askReservationSuspension({fleet,presence,leaveReason=''}){
 if(pending)return Promise.resolve(null);
 const dialog=document.createElement('dialog'),form=document.createElement('form');
 dialog.className='maintenance-command';form.method='dialog';
 const head=document.createElement('h2');head.id='pcm-reservation-suspension';head.textContent='Suspender atendimento da frota '+fleet;dialog.setAttribute('aria-labelledby',head.id);
 const context=document.createElement('p');context.className='panel-copy';context.textContent='Suspende a demanda desta frota, pausa as etapas em execução e retira suas reservas operacionais. O serviço, o avanço e o histórico são preservados. Reativar o atendimento é uma ação separada de programar ou confirmar a entrada.';
 const physical=document.createElement('p');physical.className='physical-context';physical.textContent=presence.text;
 const cause=document.createElement('label');cause.textContent='Motivo da suspensão';
 const reason=document.createElement('textarea');reason.required=true;reason.maxLength=200;cause.append(reason);
 const location=document.createElement('label');location.textContent='Situação física após a suspensão';
 const choice=document.createElement('select');choice.required=true;choice.add(new Option('Selecione',''));choice.add(new Option(presence.present?'Permanece no box · vaga ocupada':'Não registrar retirada física','keep'));
 const exit=new Option('Confirmo que saiu fisicamente · liberar a vaga','exit');exit.disabled=!!leaveReason;choice.add(exit);location.append(choice);
 const effect=document.createElement('p');effect.className='panel-copy physical-effect';effect.setAttribute('role','status');
 const refresh=()=>{effect.textContent=choice.value==='exit'?'Frota '+fleet+' · origem: '+presence.boxName+' → Fora do box. A vaga será liberada.':choice.value==='keep'?presence.present?'O equipamento permanece no box '+presence.boxName+'. A vaga continua ocupada até confirmar a retirada.':'A suspensão não registra uma saída física.':'Escolha se o equipamento permanece no box ou já saiu fisicamente.';};
 choice.onchange=refresh;refresh();
 const actions=document.createElement('div');actions.className='actions';
 const back=document.createElement('button');back.type='button';back.textContent='Voltar';back.className='btn secondary btn-default';back.onclick=()=>dialog.close('cancel');
 const save=document.createElement('button');save.type='submit';save.textContent='Confirmar suspensão';save.className='btn primary btn-large';actions.append(back,save);
 form.append(head,context,physical,cause,location,effect);
 if(leaveReason){const hint=document.createElement('p');hint.className='panel-copy physical-reason';hint.textContent='Retirada indisponível: '+leaveReason;form.append(hint);}
 form.append(actions);dialog.append(form);pending=dialog;document.body.append(dialog);
 return new Promise(resolve=>{
  let values=null;
  form.onsubmit=event=>{event.preventDefault();if(!form.reportValidity()||!reason.value.trim()||leaveReason&&choice.value==='exit')return;values={reason:reason.value.trim(),remove_box:choice.value==='exit',...(choice.value==='exit'?{confirmed_exit:true}:{})};dialog.close('ok');};
  dialog.addEventListener('close',()=>{pending=null;dialog.remove();resolve(values);},{once:true});dialog.showModal();reason.focus();
 });
}

// One form, one transaction: no sequence of modal prompts for one progress record.
export function askProgress(stage,{reform=false,requireOrder=false,catalog=[]}={}){
 if(pending)return Promise.resolve(null);
 return new Promise(resolve=>{
  const dialog=document.createElement('dialog');dialog.className='maintenance-command';
  const form=document.createElement('form');form.method='dialog';
  const head=document.createElement('h2');head.id='progress-title';head.textContent='Apontar avanço';
  dialog.setAttribute('aria-labelledby',head.id);
  const subtitle=document.createElement('p');subtitle.className='panel-copy';
  subtitle.textContent=[stage.fleet&&'Frota '+stage.fleet,stage.equipment,stage.name,stage.os&&!requireOrder&&'O.S. '+stage.os].filter(Boolean).join(' · ');
  form.append(head,subtitle);
  const field=(title,name,type,value)=>{const label=document.createElement('label');label.textContent=title;const input=document.createElement('input');input.name=name;input.type=type;input.value=value??'';label.append(input);form.append(label);return input;};
  const pct=field('Avanço da atividade (%)','pct','number',stage.pct??0);pct.min='0';pct.max='99.99';pct.step='0.01';pct.required=true;
  let os;
  if(requireOrder){
   os=field('Ordem de serviço (O.S.)','os','text','');os.maxLength=120;os.required=true;
   os.oninput=()=>os.setCustomValidity(os.value&&!validExecutionOS(os.value)?'Informe uma O.S. válida.':'');
  }
  const impediment=reform?null:createImpedimentFields(form,{catalog,stage});
  const buttons=document.createElement('div');buttons.className='actions';
  const back=document.createElement('button');back.type='button';back.className='btn secondary';back.textContent='Voltar';back.onclick=()=>dialog.close('cancel');
  const save=document.createElement('button');save.type='submit';save.className='btn primary';save.value='ok';save.textContent='Salvar avanço';buttons.append(back,save);form.append(buttons);
  dialog.append(form);document.body.append(dialog);pending=dialog;
  dialog.addEventListener('close',()=>{
   const result=dialog.returnValue==='ok'?{pct:Number(pct.value)}:null;
   if(result&&os)result.os=os.value.trim();
   if(result&&impediment)Object.assign(result,impediment.values());
   pending=null;dialog.remove();resolve(result);
  },{once:true});
  dialog.showModal();pct.focus({preventScroll:true});
 });
}

export function askRoutineDetails(stage,os){
 if(pending)return Promise.resolve(null);
 return new Promise(resolve=>{
  const dialog=document.createElement('dialog');dialog.className='maintenance-command';
  const form=document.createElement('form');form.method='dialog';
  const head=document.createElement('h2');head.textContent=stage.status==='Encerrada'?'Corrigir atividade encerrada':'Editar atividade';form.append(head);
  const hint=document.createElement('p');hint.textContent='A O.S. é compartilhada por todas as etapas da ordem.';form.append(hint);
  const field=(title,value,max)=>{const label=document.createElement('label');label.textContent=title;const input=document.createElement('input');input.value=value??'';input.maxLength=max;label.append(input);form.append(label);return input;};
  const name=field('Atividade',stage.name,200);name.required=true;
  const order=field('Ordem de serviço',os==='A DEFINIR'?'':os,100);order.placeholder='A DEFINIR';
  const end=stage.status==='Encerrada'?field('Término real',stage.actual_end,16):null;
  if(end){end.type='datetime-local';end.required=true;end.min=stage.actual_start;}
  let historyReason=null;
  if(end){
   const label=document.createElement('label');label.textContent='Justificativa da correção histórica';label.hidden=true;
   historyReason=document.createElement('textarea');historyReason.name='history_reason';historyReason.minLength=3;historyReason.maxLength=500;
   label.append(historyReason);form.append(label);
   const refresh=()=>{const changed=end.value!==stage.actual_end;label.hidden=!changed;historyReason.disabled=!changed;historyReason.required=changed;};
   end.addEventListener('input',refresh);refresh();
  }
  const buttons=document.createElement('div');buttons.className='actions';
  const cancel=document.createElement('button');cancel.type='button';cancel.className='btn secondary';cancel.textContent='Voltar';cancel.onclick=()=>dialog.close('cancel');
  const save=document.createElement('button');save.type='submit';save.className='btn primary';save.textContent='Salvar';save.value='ok';buttons.append(cancel,save);form.append(buttons);
  dialog.append(form);document.body.append(dialog);pending=dialog;
  dialog.addEventListener('close',()=>{const result=dialog.returnValue==='ok'?{name:name.value,os:order.value||'A DEFINIR',...(end&&end.value!==stage.actual_end?{actual_end:end.value,history_action:'correct',history_reason:historyReason.value.trim()}:{})}:null;pending=null;dialog.remove();resolve(result);},{once:true});dialog.showModal();name.focus({preventScroll:true});
 });
}

// Routine pointing panel: same execution hierarchy as the reform editor, using routine lifecycle commands.
export function askRoutinePointing(stage,order,config){
 if(pending)return Promise.resolve(null);
 return new Promise(resolve=>{
  const dialog=document.createElement('dialog');dialog.className='maintenance-command routine-pointing-dialog';
  const form=document.createElement('form');form.method='dialog';
  const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n;};
  const group=(title)=>{const f=el('fieldset',null,'actual-group');f.append(el('legend',title));form.append(f);return f;};
  const field=(host,title,name,type,value)=>{const l=el('label',title),i=el('input');i.type=type;i.name=name;i.value=value??'';l.append(i);host.append(l);return i;};
  const select=(host,title,options)=>{const l=el('label',title),s=el('select');for(const [v,t] of options){const o=el('option',t);o.value=v;s.append(o);}l.append(s);host.append(l);return s;};
  const stamp=v=>v?String(v).replace('T',' '):'—';
  form.append(el('h2','Apontamento · Frota '+order.fleet),el('p',order.type+' · '+stage.name,'panel-copy'));
  const info=group('Identificação');const name=field(info,'Atividade','name','text',stage.name);name.required=true;name.maxLength=200;const os=field(info,'Ordem de serviço (O.S.)','os','text',order.os);os.maxLength=100;
  const exec=group('Execução');const running=stage.status==='Em andamento'&&!stage.paused;
  const status=select(exec,'Status operacional',running?[['progress','Em andamento'],['finish','Encerrada']]:[['start','Iniciar atividade']]);
  const times=el('div',null,'routine-pointing-times');for(const [k,v] of [['Início previsto',stage.start],['Fim previsto',stage.end],['Início real',stage.actual_start],['Fim real',stage.actual_end]]){const item=el('div');item.append(el('small',k),el('b',stamp(v)));times.append(item);}exec.append(times);
  const progress=el('div',null,'actual-progress');const head=el('div',null,'actual-progress-head');const output=el('output');head.append(el('strong','Percentual realizado'),output);progress.append(head);const slider=field(progress,'Avanço','slider','range',stage.pct??0);slider.min='0';slider.max='100';slider.step='1';slider.className='actual-progress-slider';const pct=field(progress,'Valor (%)','pct','number',stage.pct??0);pct.min='0';pct.max='100';pct.step='any';pct.required=true;exec.append(progress);
  const block=group('Impedimento');const check=field(block,'Há impedimento nesta etapa','blocked','checkbox','');check.checked=!!stage.impediment;const reason=createImpedimentFields(block,{catalog:config,stage,required:true});
  const people=group('Executantes e box');const resources=config.resources||{};people.append(el('p',(stage.people||[]).map(id=>resources.people?.find(p=>p.id===id)?.name||id).join(' · ')||'Sem executante'),el('p','Box: '+(resources.boxes?.find(b=>b.id===stage.box)?.name||stage.box||'—'),'panel-copy'));
  const physical=group('Presença física');const presence=select(physical,'Após a conclusão',[['','Selecione'],['keep','Manter equipamento no box'],['exit','Confirmar saída física e liberar vaga']]);const confirm=field(physical,'Confirmo a entrada física e o início agora','entry','checkbox','');
  let lastProgress=Number(stage.pct)||0,previousAction=status.value;const refresh=()=>{const finish=status.value==='finish',start=status.value==='start';if(previousAction==='finish'&&!finish&&!start){pct.value=String(lastProgress);slider.value=pct.value;}previousAction=status.value;if(finish){pct.value='100';slider.value='100';}else if(start){pct.value='0';slider.value='0';}else if(Number(pct.value)>=100){pct.value='99';slider.value='99';}pct.disabled=slider.disabled=finish||start;check.disabled=start||finish;reason.refresh({visible:check.checked,enabled:!check.disabled});physical.hidden=!finish&&!start;presence.parentElement.hidden=!finish;presence.required=finish;confirm.parentElement.hidden=!start;confirm.required=start;output.value=Number(pct.value).toLocaleString('pt-BR',{maximumFractionDigits:2})+'%';slider.style.setProperty('--actual-fill',pct.value+'%');};
  const update=()=>{if(Number(pct.value)===100&&running)status.value='finish';else if(pct.value!==''&&Number(pct.value)<100)lastProgress=Number(pct.value);refresh();};slider.oninput=()=>{pct.value=slider.value;update();};pct.oninput=()=>{slider.value=pct.value;update();};status.onchange=check.onchange=refresh;refresh();
  const buttons=el('div',null,'actions'),back=el('button','Voltar','btn secondary'),save=el('button','Salvar apontamento','btn primary');back.type='button';back.onclick=()=>dialog.close('cancel');save.type='submit';save.value='ok';buttons.append(back,save);form.append(buttons);dialog.append(form);document.body.append(dialog);pending=dialog;
  dialog.addEventListener('close',()=>{const action=status.value;const result=dialog.returnValue==='ok'?{action,name:name.value,os:os.value||'A DEFINIR',...(action==='progress'?{pct:Number(pct.value),...(check.checked?reason.values():{impediment:'',impediment_code:'',impediment_note:''})}:action==='finish'?{confirmed_exit:presence.value==='exit',keep_box:presence.value==='keep'}:{confirmed_entry:confirm.checked})}:null;pending=null;dialog.remove();resolve(result);},{once:true});dialog.showModal();status.focus({preventScroll:true});
 });
}

// One common management panel; existing editors retain their transactional contracts.
export function askMaintenance(stage,options){
 if(pending)return Promise.resolve(null);
 const dialog=document.createElement('dialog'), form=document.createElement('form');
 dialog.className='maintenance-command universal-maintenance';
 dialog.setAttribute('aria-labelledby','pcm-stage-title');
 form.method='dialog';
 const element=(tag,text,style)=>{
  const node=document.createElement(tag);node.textContent=text;
  if(style)node.className=style;
  return node;
 };
 const header=element('header','','stage-dialog-head');
 const identity=element('div','');
 identity.append(element('small','Frota '+stage.fleet+' · Reforma · Etapa '+stage.number,'stage-dialog-fleet'));
 const title=element('h2',stage.title);title.id='pcm-stage-title';title.tabIndex=-1;
 identity.append(title);
 if(stage.equipment)identity.append(element('p',stage.equipment,'stage-dialog-equipment'));
 const close=element('button','×','stage-dialog-close');close.type='button';close.setAttribute('aria-label','Fechar');close.onclick=()=>dialog.close('cancel');
 header.append(identity,close);
 const state=element('div','','stage-dialog-state');
 state.append(element('strong',stage.status),element('span',stage.progress+' de avanço'));
 const facts=element('dl','','stage-dialog-facts');
 for(const [name,value] of [['O.S.',stage.os],['Box da etapa',stage.box],[stage.crewLabel,stage.crew]]){
  const cell=element('div','');cell.append(element('dt',name),element('dd',value));facts.append(cell);
 }
 form.append(header,state,facts);
 if(stage.reason)form.append(element('p',stage.reason,'stage-dialog-reason'));
 const groups=[['Execução',new Set(['start','progress','pause','resume','finish','authorize','review_start'])],
  ['Fila e presença',new Set(['queue_enqueue','queue_change','queue_remove','physical_exit'])],
  ['Atendimento',new Set(['reactivate','suspend_attendance'])],
  ['Programação e consulta',new Set()]].map(([label,keys])=>{const section=element('section','','command-action-group');section.append(element('h3',label));const actions=element('div','','actions stage-dialog-operations');section.append(actions);return {keys,section,actions};});
 const preferred=['reactivate','progress','resume','start','review_start','authorize'].find(key=>options.some(([id,,reason])=>id===key&&!reason));
 for(const [value,label,reason] of options){
  const group=groups.find(item=>item.keys.has(value))||groups.at(-1);
  const button=element('button',label,'btn '+(value===preferred?'primary':'secondary')+(value==='physical_exit'?' btn-default':''));
  button.type='submit';button.value=value;group.actions.append(button);
  if(reason){button.disabled=true;const hint=element('small',reason,'physical-reason');group.actions.append(hint);}
 }
 if(stage.presence){const physical=element('div','','physical-context');physical.append(element('p',stage.presence),...(stage.programming?[element('p',stage.programming,'panel-copy')]:[]));form.append(physical);}
 for(const group of groups)if(group.actions.childElementCount)form.append(group.section);
 dialog.append(form);document.body.append(dialog);pending=dialog;
 return new Promise(resolve=>{
  dialog.addEventListener('close',()=>{const v=dialog.returnValue;pending=null;dialog.remove();resolve(v&&v!=='cancel'?v:null);},{once:true});
  dialog.showModal();title.focus({preventScroll:true});
 });
}

export function askRoutineReservation(stage,order,config){
 if(pending)return Promise.resolve(null);
 const dialog=document.createElement('dialog'),form=document.createElement('form');
 dialog.className='maintenance-command';form.method='dialog';
 const heading=document.createElement('h2');heading.textContent='Editar programação · '+order.fleet;
 const caption=document.createElement('p');caption.textContent=order.type+' · '+stage.name;
 form.append(heading,caption);
 function field(label,type,value){
  const box=document.createElement('label'),input=document.createElement('input');
  box.textContent=label;input.type=type;input.value=value??'';box.append(input);form.append(box);return input;
 }
 const start=field('Início da reserva','datetime-local',stage.start),end=field('Fim da reserva','datetime-local',stage.end);
 start.required=end.required=true;
 const backlog=field('Backlog da etapa (HH)','number',stage.backlog_hours);
 backlog.min='0.01';backlog.max='2000';backlog.step='0.01';
 const roster=document.createElement('fieldset'),legend=document.createElement('legend');
 legend.textContent='Executantes · marque para incluir ou desmarque para retirar';roster.append(legend);
 const selected=new Set(stage.people||[]);
 for(const person of config.resources.people){
  const label=document.createElement('label'),input=document.createElement('input');
  input.type='checkbox';input.value=person.id;input.checked=selected.has(person.id);
  label.append(input,document.createTextNode(person.name||person.id));roster.append(label);
 }
 form.append(roster);
 const actions=document.createElement('div');actions.className='actions';
 for(const [value,text] of [['back','Voltar'],['ok','Validar alterações']]){
  const b=document.createElement('button');b.className='btn '+(value==='ok'?'primary':'secondary');b.textContent=text;b.value=value;b.formNoValidate=value==='back';actions.append(b);
 }
 form.append(actions);dialog.append(form);document.body.append(dialog);pending=dialog;
 return new Promise(resolve=>{
  dialog.addEventListener('close',()=>{const values=dialog.returnValue==='ok'?{start:start.value,end:end.value,backlog_hours:backlog.value,people:[...roster.querySelectorAll(':checked')].map(p=>p.value)}:null;pending=null;dialog.remove();resolve(values);},{once:true});dialog.showModal();
 });
}

// Oficina, agenda e passaporte enviam a mesma intenção e os mesmos campos.
export function askExecution({order,stage,actions,summary,mode='routine',initial,chooseCrew,catalog=[],physical,leaveReason=''}){
 if(pending)return Promise.resolve(null);
 const resident=mode==='routine'&&physical?.presence?.present&&physical.presence.box===stage.box;
 const labels={enter:'Confirmar entrada no box',start:mode==='cc'?'Iniciar':resident?'Iniciar execução':'Entrar e iniciar',swap_crew:'Substituir equipe',progress:'Registrar avanço',suspend:'Pausar execução',resume:resident?'Retomar execução':'Confirmar retorno e retomar',finish:'Concluir',exit:WITHDRAW_LABEL,ready_return:'Marcar pronta para retornar'};
 const dialog=document.createElement('dialog');
 dialog.className='maintenance-command';
 const form=document.createElement('form');form.method='dialog';
 const heading=document.createElement('h2');heading.id='pcm-execution-heading';dialog.setAttribute('aria-labelledby',heading.id);heading.textContent=order.fleet?'Frota '+order.fleet:order.label||order.description;
 const context=document.createElement('p');context.className='panel-copy';context.textContent=summary||[order.equipment,stage.name,stage.status,stage.pct+'%'].filter(Boolean).join(' · ');
 form.append(heading,context);
 if(mode==='routine'&&physical){const state=document.createElement('div');state.className='physical-context';for(const text of ['Execução: '+physical.execution+(physical.reason?' · '+physical.reason:''),physical.presence.text,physical.programming].filter(Boolean)){const p=document.createElement('p');p.textContent=text;state.append(p);}form.append(state);}
 function control(label,kind,type){
  const wrap=document.createElement('label'),input=document.createElement(kind);
  wrap.textContent=label;if(type)input.type=type;wrap.append(input);form.append(wrap);return input;
 }
 const command=control('Ação','select');
 const disabled=new Map();
 for(const entry of actions){const [key,label,reason]=Array.isArray(entry)?entry:[entry,labels[entry]];const option=new Option(label||labels[key],key);option.disabled=!!reason;command.add(option);if(reason)disabled.set(key,reason);}
 const firstEnabled=[...command.options].find(option=>!option.disabled);if(firstEnabled)command.value=firstEnabled.value;
 if(initial)command.value=initial;
 for(const [key,reason] of disabled){const message=document.createElement('p');message.className='panel-copy physical-reason';message.textContent=(labels[key]||key)+': '+reason;form.append(message);}
 const os=control('O.S.','input','text');os.maxLength=100;os.value=order.os||'';
 const pct=control('Avanço (%)','input','number');pct.min='0';pct.max='99.99';pct.step='0.01';pct.value=stage.pct||0;
 const impediment=createImpedimentFields(form,{catalog,stage});
 const presence=control('Presença do equipamento após a ação','select');presence.add(new Option('Selecione',''));presence.add(new Option('Permanece no box · vaga ocupada','keep'));const exitOption=new Option('Saiu fisicamente do box · liberar a vaga','exit');exitOption.disabled=!!leaveReason;presence.add(exitOption);
 const physicalEffect=document.createElement('p');physicalEffect.className='panel-copy physical-effect';physicalEffect.setAttribute('role','status');form.append(physicalEffect);
 const confirm=control('Confirmo a situação informada','input','checkbox');
 const team=control('Equipe','select');
 const status=document.createElement('p');status.setAttribute('role','status');
 const options=document.createElement('button');options.type='button';options.className='btn secondary';options.textContent='Consultar equipes disponíveis';
 const controls=document.createElement('div');controls.className='actions';
 const back=document.createElement('button');back.type='button';back.textContent='Voltar';back.className='btn secondary btn-default';back.onclick=()=>dialog.close('cancel');
 const save=document.createElement('button');save.type='submit';save.textContent='Confirmar';save.className='btn primary';
 controls.append(back,save);form.append(options,status,controls);dialog.append(form);
 const show=(input,visible,required=false)=>{input.parentElement.hidden=!visible;input.disabled=!visible;input.required=visible&&required;};
 const key=()=>command.value;
 function data(){
  const action=key(),out={action};
  if(!os.disabled)out.os=os.value.trim();
  if(!pct.disabled)out.pct=Number(pct.value);
  if(['progress','suspend'].includes(action))Object.assign(out,impediment.values());
  if(action==='suspend'){
   out.reason=out.impediment??[impediment.cause?.selectedOptions?.[0]?.textContent,out.impediment_note].filter(Boolean).join(': ');
   if(mode==='routine'){out.remove_box=presence.value==='exit';if(out.remove_box)out.confirmed_exit=true;}
  }
  if(action==='finish'&&mode==='routine'){out.keep_box=presence.value==='keep';out.confirmed_exit=!out.keep_box;}
  if(action==='exit')out.confirmed_exit=confirm.checked;
  if(['enter','start','resume'].includes(action)){if(mode==='routine')out.confirmed_entry=confirm.checked;if(action==='resume')out.resolved=confirm.checked;}
  if(!team.disabled&&team.value)out.people=JSON.parse(team.value);
  return out;
 }
 function refresh(){
  const a=key(),productive=['start','resume','progress','finish','swap_crew'].includes(a),crewAction=['start','resume','swap_crew'].includes(a);
  show(os,productive&&mode!=='reform',true);
  os.readOnly=validExecutionOS(order.os);
  show(pct,a==='progress',true);impediment.refresh({visible:['progress','suspend'].includes(a),required:a==='suspend'});
  show(presence,mode==='routine'&&['suspend','finish'].includes(a),true);
  show(confirm,(crewAction&&a!=='swap_crew')||a==='exit'||a==='enter',true);confirm.checked=false;
  confirm.parentElement.firstChild.textContent=a==='resume'?(mode==='cc'?'Impedimento resolvido. Retomar o saldo.':resident?'Impedimento resolvido. O equipamento permanece no box; confirmar retomada.':'Impedimento resolvido. Confirmo o retorno físico ao box e a retomada.'):
   a==='exit'?'Confirmo que a frota '+order.fleet+' saiu fisicamente do box '+stage.box+'.':a==='enter'?'Confirmo que a frota '+order.fleet+' está fisicamente no box '+stage.box+'.':mode==='cc'?'Confirmo o início do serviço.':resident?'O equipamento permanece no box. Confirmo o início da execução.':'Confirmo a entrada física e o início.';
  save.disabled=disabled.has(a)||!a;
  save.className='btn primary '+(mode==='routine'&&['enter','start','resume','exit','suspend','finish'].includes(a)?'btn-large':'btn-default');
  effect();
  status.textContent='';team.options.length=0;team.add(new Option((stage.people||[]).join(' · ')||'Equipe atual',''));
  show(team,a==='swap_crew',a==='swap_crew');options.hidden=!chooseCrew||!crewAction;
 }
 function effect(){
  const a=key();physicalEffect.hidden=mode!=='routine'||!['enter','start','resume','exit','suspend','finish'].includes(a);
  physicalEffect.textContent=a==='exit'?'Origem: '+stage.box+' → Fora do box. A retirada libera a vaga e preserva avanço, pausa e motivo.':
   a==='enter'?'Destino: '+stage.box+'. A entrada ocupa a vaga sem iniciar a execução.':
   ['suspend','finish'].includes(a)?(presence.value==='exit'?'A retirada física será registrada e a vaga será liberada.':presence.value==='keep'?'O equipamento permanece no box. A vaga continua ocupada; confirme a retirada quando ele sair.':'Escolha se o equipamento permanece no box ou já saiu fisicamente.')+(leaveReason?' Retirada indisponível: '+leaveReason:''):
   resident?'Presença já confirmada no box '+stage.box+'. Não será criada uma nova entrada.':'A presença no box '+stage.box+' e a disponibilidade dos recursos serão validadas antes da execução.';
 }
 presence.onchange=effect;
 command.onchange=refresh;
 options.onclick=async()=>{
  const action=key();options.disabled=true;
  try{
   const crews=await chooseCrew({...data(),confirmed_entry:true,resolved:true});
   if(!dialog.open||key()!==action)return;
   team.options.length=0;team.add(new Option('Manter equipe atual',''));
   for(const crew of crews)team.add(new Option(crew.join(' · '),JSON.stringify(crew)));
   show(team,crews.length>0||action==='swap_crew',action==='swap_crew');status.textContent=crews.length?'A equipe será revalidada ao confirmar.':'Nenhuma equipe disponível para esta janela.';
  }catch(e){status.textContent=e.message;}finally{options.disabled=false;}
 };
 refresh();pending=dialog;document.body.append(dialog);
 return new Promise(resolve=>{
  let value=null;
  form.onsubmit=e=>{e.preventDefault();if(save.disabled||!form.reportValidity()||leaveReason&&presence.value==='exit'&&!presence.disabled)return;value=data();dialog.close('ok');};
  dialog.addEventListener('close',()=>{pending=null;dialog.remove();resolve(value);},{once:true});
  dialog.showModal();command.focus();
 });
}
