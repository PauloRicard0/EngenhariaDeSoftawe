import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {esc} from '../static/util.js';

const app=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const portion=(start,end)=>{
 const from=app.indexOf(start),to=app.indexOf(end,from);
 assert.ok(from>=0&&to>from,'Os limites do editor devem existir');
 return app.slice(from,to);
};
let permission=true;
const data={
 tasks:[{id:'50|7',stage:'7',class:'A',activity:'Inspeção <b>técnica</b>'},{id:'50|8',stage:'8',class:'A'}],
 archived_tasks:[{id:'50|5',stage:'5',activity:'Etapa arquivada'}],
 baseline:{plan:{rows:[{id:'50|6',stage:'6',activity:'Etapa da baseline'}]}},
 activity_titles:{A:{8:'Montagem'}}
};
const ctx=vm.createContext({data,esc,states:['Não iniciada','Em andamento','Concluída'],
 can:grant=>{assert.ok(['approve','technical_approve'].includes(grant));return permission;},recordedDateTime:value=>value});
// Use the production renderer, event binder and stage-title helpers without a browser.
vm.runInContext(app.match(/^const plan=.*$/m)[0]+'\n'+app.match(/^function activityTitle\(row\).*$/m)[0]+'\n'+
 portion('function activityStageTitle(row){','function actionDependency(')+
 portion('function exceptionFields(r){','function physicalEntryField('),ctx);
const base={id:'50|9',version:7,status:'Não iniciada',deps:['50|7','50|8'],dependency_rules:{'50|8':{type:'II',lag:30}}};
const render=row=>{ctx.row=row;return vm.runInContext('exceptionFields(row)',ctx);};
const decode=value=>value.replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&');
const attr=(text,key)=>decode(text.match(new RegExp('(?:^|\\s)'+key+'="([^"]*)"'))?.[1]||'');
const plain=value=>JSON.parse(JSON.stringify(value));

function mount(row=base,{reason='  Análise técnica registrada  ',confirm=true,response=()=>({})}={}){
 const html=render(row),notice={textContent:''},calls=[],confirmations=[],reopened=[],notes=[];
 const buttons=[...html.matchAll(/<button\b([^>]*)>([\s\S]*?)<\/button>/g)].filter(match=>attr(match[1],'data-exception-action')).map(match=>({
  dataset:{exceptionAction:attr(match[1],'data-exception-action')},disabled:/\sdisabled\b/.test(match[1]),hidden:/\shidden\b/.test(match[1]),textContent:match[2]
 }));
 const choices=[...html.matchAll(/<input\b([^>]*)>/g)].filter(match=>attr(match[1],'name')==='exception_dependency').map(match=>({value:attr(match[1],'value'),checked:false,disabled:false}));
 const reasonField=html.includes('name="exception_reason"')?{value:reason,disabled:false}:null;
 const selection=html.includes('data-exception-selection')?{textContent:''}:null;
 const editor={
  querySelectorAll(selector){
   if(selector==='[data-exception-action]')return buttons;
   if(selector==='[name="exception_dependency"]')return choices;
   throw Error('Seletor inesperado: '+selector);
  },
  querySelector(selector){
   if(selector==='[name="exception_reason"]')return reasonField;
   if(selector==='[name="exception_expires_at"]')return {value:''};
   if(selector==='[data-exception-selection]')return selection;
   throw Error('Seletor inesperado: '+selector);
  }
 };
 const result={html,notice,calls,confirmations,reopened,notes,buttons,choices,reasonField,selection,closed:0,loads:0};
 ctx.dialog={querySelector(selector){
  if(selector==='[data-exception-editor]')return html.includes('data-exception-editor')?editor:null;
  if(selector==='.notice')return notice;
  throw Error('Seletor inesperado: '+selector);
 },close(){result.closed++;}};
 ctx.api=async(path,body)=>{calls.push([path,plain(body)]);return response();};
 ctx.dialogConfirm=async message=>{confirmations.push(message);return confirm;};
 ctx.load=async()=>{result.loads++;};ctx.openActual=(...args)=>reopened.push(args);ctx.note=message=>notes.push(message);
 vm.runInContext('bindExceptionEditor(row)',ctx);
 result.button=action=>buttons.find(button=>button.dataset.exceptionAction===action);
 result.select=(...ids)=>{choices.forEach(choice=>{choice.checked=ids.includes(choice.value);});choices[0]?.onchange();};
 return result;
}

const html=render(base);
assert.match(html,/Etapa 7 · Inspeção &lt;b&gt;técnica&lt;\/b&gt;/);
assert.match(html,/Etapa 8 · Montagem/);assert.match(html,/ID 50\|7 · Aguarda o término/);
assert.match(html,/ID 50\|8 · Aguarda o início \+ 30 min/);
assert.match(html,/aria-label="Proteção da dependência"/);assert.match(html,/aria-label="Liberação desta execução"/);
assert.match(html,/mesmo sem bloqueio atual/);assert.match(html,/capacidade do box e disponibilidade dos executantes/);
assert.match(html,/name="exception_reason" maxlength="500"/);assert.doesNotMatch(html,/<textarea[^>]*\brequired\b/,'Salvar o apontamento comum não deve exigir justificativa de exceção');
assert.doesNotMatch(html,/Proteger como obrigatória|Retirar proteção|Aprovar paralelismo|<b>técnica<\/b>/);
assert.match(render({...base,deps:['50|5','50|6','desconhecida']}),/Etapa arquivada[\s\S]*Etapa da baseline[\s\S]*ID desconhecida/);
assert.equal(render({...base,deps:[]}), '');

for(const changed of [{actual_start:'2026-12-02T09:00'},{status:'Em andamento'},{precedence_exception:{used_at:'2026-12-02T09:00'}}]){
 const view=render({...base,...changed});assert.doesNotMatch(view,/data-exception-action|name="exception_dependency"/);
}
permission=false;
assert.doesNotMatch(render(base),/data-exception-action|name="exception_dependency"/);permission=true;
const audit=render({...base,precedence_exception:{state:'revoked',at:'2026-12-01T08:00',author:'Original',revoked_at:'2026-12-02T09:00',revoked_by:'Revisor <A>',reason:'Análise <registrada>'}});
assert.match(audit,/Autorização cancelada<\/b> · Revisor &lt;A&gt; · 2026-12-02T09:00/);assert.match(audit,/Análise &lt;registrada&gt;/);

const protectedRow={...base,precedence_exception:{state:'classified',protected:['50|8']}};
let editor=mount(protectedRow);
assert.ok(editor.buttons.every(button=>button.disabled&&!button.hidden),'Sem seleção, as ações permanecem desabilitadas');
editor.select('50|7');
assert.equal(editor.button('protect').hidden,false);assert.equal(editor.button('unprotect').hidden,true);
assert.equal(editor.button('authorize').disabled,false);assert.equal(editor.button('independent').disabled,false);
editor.select('50|8');
assert.equal(editor.button('protect').hidden,true);assert.equal(editor.button('unprotect').hidden,false);
assert.equal(editor.button('authorize').disabled,true);assert.equal(editor.button('independent').disabled,true);
assert.match(editor.selection.textContent,/1 com liberação bloqueada/);
await editor.button('authorize').onclick();assert.equal(editor.calls.length,0,'Uma seleção protegida não envia liberação');
editor.select('50|7','50|8');
assert.equal(editor.button('protect').hidden,false);assert.equal(editor.button('unprotect').hidden,false);
assert.equal(editor.button('protect').disabled,false);assert.equal(editor.button('unprotect').disabled,false);
assert.equal(editor.button('authorize').disabled,true);assert.equal(editor.button('independent').disabled,true);
editor.select();assert.ok(editor.buttons.every(button=>button.disabled));

for(const action of ['protect','unprotect','authorize','independent']){
 editor=mount(action==='unprotect'?protectedRow:base);
 const dependency=action==='unprotect'?'50|8':'50|7';editor.select(dependency);
 await editor.button(action).onclick();
 assert.deepEqual(editor.calls,[['actual',{id:'50|9',version:7,exception_action:action,exception_reason:'Análise técnica registrada',exception_dependencies:[dependency]}]]);
 assert.equal(editor.confirmations.length,action==='independent'?1:0,'Somente a confirmação de independência técnica existente deve ser usada');
 assert.equal(editor.closed,1);assert.equal(editor.loads,1);assert.deepEqual(editor.reopened,[['50|9',true]]);
}
editor=mount(protectedRow);editor.select('50|7','50|8');await editor.button('unprotect').onclick();
assert.deepEqual(editor.calls[0][1].exception_dependencies,['50|7','50|8'],'Classificação mista mantém a seleção e o contrato do backend');

for(const reason of ['  ','x'.repeat(501)]){
 editor=mount(base,{reason});editor.select('50|7');await editor.button('authorize').onclick();
 assert.equal(editor.calls.length,0);assert.match(editor.notice.textContent,/justificativa técnica/);assert.equal(editor.button('authorize').disabled,false);
}
editor=mount(base,{confirm:false});editor.select('50|7');await editor.button('independent').onclick();
assert.equal(editor.confirmations.length,1);assert.equal(editor.calls.length,0);assert.equal(editor.closed,0);
assert.equal(editor.button('independent').disabled,false);assert.equal(editor.choices[0].checked,true);

editor=mount(protectedRow,{response:()=>{throw Error('Versão alterada. Reabra a atividade.');}});editor.select('50|8');
await editor.button('unprotect').onclick();assert.match(editor.notice.textContent,/Versão alterada/);
assert.equal(editor.closed,0);assert.equal(editor.reasonField.value,'  Análise técnica registrada  ');
assert.equal(editor.choices[1].checked,true);assert.equal(editor.button('unprotect').disabled,false);assert.equal(editor.button('authorize').disabled,true);

let finish;
const pending=new Promise(resolve=>{finish=resolve;});
editor=mount(base,{response:()=>pending});editor.select('50|7');const saving=editor.button('authorize').onclick();
assert.ok(editor.buttons.every(button=>button.disabled));assert.ok(editor.choices.every(choice=>choice.disabled));assert.equal(editor.reasonField.disabled,true);
await editor.button('protect').onclick();assert.equal(editor.calls.length,1,'Um envio em andamento impede ações concorrentes');
finish({});await saving;assert.equal(editor.closed,1);

editor=mount({...base,precedence_exception:{state:'authorized',mode:'independent',dependencies:{'50|7':['TI',0]},protected:[],at:'2026-12-02T08:00'}});
assert.match(editor.html,/Execução em paralelo autorizada/);assert.match(editor.html,/Incluída na autorização/);
assert.equal(editor.buttons.length,1);assert.equal(editor.button('revoke').textContent,'Cancelar autorização');
assert.equal(editor.choices.length,0);assert.equal(editor.reasonField,null);
await editor.button('revoke').onclick();
assert.deepEqual(editor.calls,[['actual',{id:'50|9',version:7,exception_action:'revoke',exception_reason:''}]]);
assert.equal(editor.confirmations.length,0);

console.log('V16.3.1 dependências: nomes/escape, proteção e liberação separadas, permissões, seleção, payload/versionamento, confirmação e recuperação de erros: OK');
