import {esc} from './util.js';
const identity=(stage,index)=>stage.stage_id||index;
export function stagePredecessors(stages,index,{sequential=true}={}){
 const stage=stages[index];
 if(!Array.isArray(stage?.predecessors))return sequential?stages.slice(0,index):[];
 return stages.filter((other,i)=>stage.predecessors.some(key=>typeof key==='number'?key===i:key===String(identity(other,i))));
}
export const stageReady=(stages,index,options)=>stagePredecessors(stages,index,options).every(stage=>stage.status==='Encerrada');
export function stageDescendants(stages,index){
 const selected=new Set([stages[index]]);
 for(let i=index+1;i<stages.length;i++)if(stagePredecessors(stages,i).some(stage=>selected.has(stage)))selected.add(stages[i]);
 return [...selected].slice(1);
}
export function dependencyFields(stages,index,{sequential=true}={}){
 const stage=stages[index],mode=stage.dependency_mode||('predecessors' in stage?'explicit':sequential?'sequence':'independent');
 const selected=mode==='sequence'?(index?[identity(stages[index-1],index-1)]:[]):stage.predecessors||[];
 const options=stages.slice(0,index).map((other,i)=>{
  const id=identity(other,i),checked=selected.some(key=>key===id||typeof key==='number'&&key===i);
  return `<label class="check"><input type="checkbox" name="predecessor" data-dependency-check value="${esc(JSON.stringify(id))}"${checked?' checked':''}> Etapa ${i+1} · ${esc(other.name||'Sem nome')}${other.status==='Encerrada'?' · concluída':''}</label>`;
 }).join('');
 return `<fieldset class="routine-wide routine-dependencies" data-dependencies><legend>Predecessoras</legend><input type="hidden" name="dependency_mode" value="${esc(mode)}">${options||'<p class="panel-copy">Primeira etapa, sem predecessoras.</p>'}<p class="panel-copy">Marque as etapas que precisam terminar antes desta. Sem marcação, a etapa é independente. O paralelismo exige técnicos distintos, capacidade disponível e, na mesma frota, o mesmo box.</p></fieldset>`;
}
export function markDependencyEdit(target){
 if(target.matches?.('[data-dependency-check]'))target.closest('[data-dependencies]').querySelector('[name=dependency_mode]').value='explicit';
}
export function collectDependencies(field,previous={}){
 const mode=field.querySelector('[name=dependency_mode]')?.value;
 if(mode==='explicit')return {dependency_mode:mode,predecessors:[...field.querySelectorAll('[name=predecessor]:checked')].map(input=>JSON.parse(input.value))};
 return {...(previous.dependency_mode?{dependency_mode:previous.dependency_mode}:{}),...(Array.isArray(previous.predecessors)?{predecessors:[...previous.predecessors]}:{})};
}
export function removeDependencyStage(stages,index,offset=0){
 const id=identity(stages[index],index+offset);
 if(stages.some((stage,i)=>i!==index&&stage.dependency_mode==='explicit'&&(stage.predecessors||[]).some(key=>key===id||typeof key==='number'&&key===index+offset)))throw new Error('Esta etapa é predecessora de outra. Revise os vínculos antes de removê-la.');
 stages.splice(index,1);
 for(const stage of stages)if(Array.isArray(stage.predecessors)&&stage.dependency_mode==='explicit')stage.predecessors=stage.predecessors.map(key=>typeof key==='number'&&key>index+offset?key-1:key);
}
