const labels={
 activity:'Atividade',actual_end:'Fim real',actual_start:'Início real',active:'Ativo',
 baseline:'Planejamento aprovado',box:'Box',class:'Classe',fleet:'Frota',group:'Grupo',
 name:'Nome',notes:'Observações',os:'Ordem de serviço',paused:'Pausado',pct:'Avanço (%)',
 people:'Executantes',planned_end:'Fim previsto',planned_start:'Início previsto',
 reason:'Motivo',role:'Perfil',stage:'Etapa',status:'Situação',team:'Equipe'
};

const record=value=>value!==null&&typeof value==='object'&&!Array.isArray(value);
const text=key=>Object.hasOwn(labels,key)?labels[key]:key.replaceAll('_',' ');

export function historyChanges(before,after,limit=40){
 const changes=[];
 const visit=(a,b,path)=>{
  if(changes.length>limit||a===b)return;
  if((record(a)||a==null)&&(record(b)||b==null)&&(record(a)||record(b))){
   const keys=new Set([...Object.keys(a??{}),...Object.keys(b??{})]);
   for(const key of keys){
    if(changes.length>limit)break;
    visit(Object.hasOwn(a??{},key)?a[key]:undefined,Object.hasOwn(b??{},key)?b[key]:undefined,[...path,text(key)]);
   }
  }else if(JSON.stringify(a)!==JSON.stringify(b)){
   changes.push({label:path.join(' · ')||'Registro',before:a,after:b});
  }
 };
 visit(before,after,[]);
 return {changes:changes.slice(0,limit),more:changes.length>limit};
}

export function historyValue(value){
 if(value==null)return '—';
 if(typeof value==='boolean')return value?'Sim':'Não';
 const display=typeof value==='string'?value:JSON.stringify(value);
 return display.length>240?display.slice(0,239)+'…':display;
}
