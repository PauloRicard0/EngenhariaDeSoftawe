// Stable cause codes preserve reporting when a catalog label is renamed.
export function impedimentCatalog(source){
 const rows=Array.isArray(source)?source:source?.impediment_catalog||source?.impediment_causes||[];
 return rows.filter(row=>row&&typeof row.code==='string'&&typeof row.label==='string');
}

export function impedimentValue(stage={},source=[]){
 const catalog=impedimentCatalog(source),text=stage.impediment||stage.block||'';
 const known=catalog.find(row=>row.code===stage.impediment_code)||catalog.find(row=>row.label===(stage.block_kind||text));
 if(known)return {code:known.code,note:stage.impediment_note??stage.block_note??''};
 return text?{code:'other',note:text}:{code:'',note:''};
}

export function reformImpedimentPayload(values,stage,catalog){
 const rows=impedimentCatalog(catalog);if(!rows.length)return {};
 const label=String(values.block_kind||'').trim(),note=String(values.block_note||'').trim();
 if(!label&&!note)return {impediment_code:'',impediment_note:''};
 const cause=rows.find(row=>row.label===label)||(stage.block_kind===label?rows.find(row=>row.code===stage.impediment_code):null);
 return cause?{impediment_code:cause.code,impediment_note:note}:{impediment_code:'other',impediment_note:[label,note].filter(Boolean).join(': ')};
}

export function createImpedimentFields(host,{catalog=[],stage={},required=false}={}){
 const rows=impedimentCatalog(catalog),current=impedimentValue(stage,rows);
 const group=document.createElement('div');group.className='impediment-fields';
 const field=(label,tag)=>{const wrap=document.createElement('label');wrap.textContent=label;const input=document.createElement(tag);wrap.append(input);group.append(wrap);return input;};
 if(!rows.length){
  const legacy=field('Impedimento / motivo','textarea');legacy.maxLength=500;legacy.value=stage.impediment||stage.block||'';
  host.append(group);return {element:group,refresh:({visible=true,enabled=true,required:mandatory=required}={})=>{group.hidden=!visible;legacy.disabled=!visible||!enabled;legacy.required=!legacy.disabled&&mandatory;},values:()=>({impediment:legacy.value.trim()})};
 }
 const cause=field('Causa do impedimento','select');cause.name='impediment_code';
 for(const row of [{code:'',label:required?'Selecione a causa':'Sem impedimento'},...rows.filter(row=>row.active!==false||row.code===current.code)]){
  const option=document.createElement('option');option.value=row.code;option.textContent=row.label+(row.active===false?' (inativa)':'');cause.append(option);
 }
 cause.value=current.code;
 const note=field('Observação · obrigatória para Outro','textarea');note.name='impediment_note';note.maxLength=500;note.value=current.note;
 const state={visible:true,enabled:true,required};
 const refresh=options=>{Object.assign(state,options);group.hidden=!state.visible;cause.disabled=!state.visible||!state.enabled;cause.required=!cause.disabled&&state.required;note.disabled=cause.disabled||!cause.value;note.required=!note.disabled&&cause.value==='other';};
 cause.addEventListener('change',()=>refresh());host.append(group);refresh();
 return {element:group,cause,note,refresh,values:()=>({impediment_code:cause.value,impediment_note:cause.value?note.value.trim():''})};
}
