import {OPTIONAL_MODULES} from './navigation.js';
import {contentForm,readContentForm,PAGE_CONTENT,presentationForm,readPresentation} from '/page-content.js';
/* Tela Administração → Layout. Só monta o HTML e lê o formulário; quem salva e aplica é o app.js. */
import {TV_SECTIONS} from '/tv-layout.js';
import {tvBuilder,installTvBuilders,revealTvScope,tvEditorScope} from '/tv-playlist-editor.js';
import {EXECUTIVE_TV,configuredPlaylist,CARD_FIELDS,cardSettings} from '/tv-preferences.js';
const ALL_TV={...TV_SECTIONS,...EXECUTIVE_TV};
installTvBuilders(()=>ALL_TV);
const TV_ROLES={administrador:'Administrador',planejador:'Planejador',encarregado:'Encarregado',gestor:'Gestor',tv:'TV dedicada'};
import {iconGroups,paths} from '/icons.js';
import {COLOR_LABELS,DENSITY_LABELS,FONT_LABELS,FONT_STACKS,PLANT_PALETTE_LABELS,PRESET_LABELS,SHADOW_LABELS,STATUS_LABELS,layoutCss} from '/layout.js';

const sample={
 maity:['#103e30','#155a43','#edf4ef'],petroleo:['#0e3a52','#0f6a8f','#eaf1f5'],
 grafite:['#242c32','#3a5565','#eef0f1'],ambar:['#3b2b15','#b45f06','#f6f2ea']
};
const layoutAreas={
 tv:{title:'Modo TV',icon:'tv'},
 appearance:{title:'Aparência',icon:'palette',sections:[['tema','Tema','palette'],['cores','Cores','palette'],
  ['fonte','Tipografia','type'],['icones','Ícones','grid'],['aparencia','Formas','layout'],
  ['planta','Planta 3D','box'],['atualizacao','Atualização geral','time']]},
 screens:{title:'Telas e blocos',icon:'layout',sections:[['modulos','Visibilidade','layout'],
  ['conteudo','Conteúdo','layout'],['textos','Nomes e textos','layout'],['blocos','Dimensões e ordem','layout']]},
};
let activeLayoutArea='tv';

export function selectLayoutArea(form,id){
 if(!form||!Object.hasOwn(layoutAreas,id))return;
 activeLayoutArea=id;
 for(const panel of form.querySelectorAll('[data-layout-area-panel]'))panel.hidden=panel.dataset.layoutAreaPanel!==id;
 for(const button of form.querySelectorAll('[data-action="layout-area"]'))button.setAttribute('aria-pressed',String(button.dataset.id===id));
}

export function revealLayoutTarget(target){
 const area=target?.closest('[data-layout-area-panel]');
 if(area)selectLayoutArea(area.closest('form'),area.dataset.layoutAreaPanel);
 if(!target)return;
 revealTvScope(target);
 for(let details=target.closest('details');details;details=details.parentElement.closest('details'))details.open=true;
}

let validating=false;
document.addEventListener('invalid',event=>{
 const field=event.target;
 if(field.form?.id!=='layout-form'||validating)return;
 validating=true;queueMicrotask(()=>{validating=false;});
 revealLayoutTarget(field);
},true);

export function layoutPage({layout,esc,icon,btn,canEdit,draft='',editStatus='',conflict=false,tvConnections=''}){
 const dis=canEdit?'':' disabled';
 const radio=(name,value,label,checked,extra='')=>`<label class="layout-choice"><input type="radio" name="${name}" value="${esc(value)}"${checked?' checked':''}${dis}>${extra}<span>${esc(label)}</span></label>`;
 const range=(label,name,value,min,max,step,unit='',hint='')=>`<label class="layout-range"><span>${label} <output data-for="${name}">${value}${unit}</output></span>
  <input type="range" name="${name}" min="${min}" max="${max}" step="${step}" value="${value}" data-unit="${unit}"${dis}>${hint?`<small class="hint">${hint}</small>`:''}</label>`;
 const color=(name,label,value,auto)=>`<div class="layout-color"><label><span>${esc(label)}</span>
  <input type="color" name="color_${name}" value="${auto?'#155a43':value}"${dis}></label>
  ${auto===null?'':`<label class="layout-auto"><input type="checkbox" name="auto_${name}"${auto?' checked':''}${dis}><span>Automático (do tema)</span></label>`}</div>`;
 const check=(name,label,on,hint='')=>`<label class="layout-check"><input type="checkbox" name="${name}"${on?' checked':''}${dis}><span>${label}</span>${hint?`<small class="hint">${hint}</small>`:''}</label>`;
 const colors=layout.colors;
 const presets=Object.entries(PRESET_LABELS).map(([key,label])=>radio('preset',key,label,layout.preset===key,
  `<span class="layout-swatch" aria-hidden="true">${sample[key].map(c=>`<i style="background:${c}"></i>`).join('')}</span>`)).join('');
 const fontOptions=Object.entries(FONT_LABELS).map(([key,label])=>`<option value="${key}"${layout.font.family===key?' selected':''}>${esc(label)}</option>`).join('');
 const select=(name,options,value)=>`<select name="${name}"${dis}>${options}</select>`;
 const catalogue=Object.entries(iconGroups).map(([group,names])=>`<div class="icon-group"><h4>${esc(group)}</h4><ul>${names.filter(name=>paths[name]).map(name=>`<li title="${name}">${icon(name)}<code>${name}</code></li>`).join('')}</ul></div>`).join('');
 const status=Object.entries(STATUS_LABELS).map(([key,label])=>color(key,label,colors[key],null)).join('');
 const areaButtons=`<nav class="layout-area-nav no-print" aria-label="Áreas do layout">${Object.entries(layoutAreas).map(([id,{title,icon:areaIcon}])=>
  btn(title,'layout-area',areaIcon,'secondary',`id="layout-menu-${id}" data-id="${id}" aria-controls="layout-area-${id}" aria-pressed="${activeLayoutArea===id}"`)).join('')}</nav>`;
 const areaPanel=(id,body)=>{
  const links=layoutAreas[id].sections;
  const index=links?`<nav class="layout-index no-print" aria-label="Seções de ${layoutAreas[id].title}">${links.map(([key,label,i])=>btn(label,'layout-jump',i,'secondary',`data-id="${key}"`)).join('')}</nav>`:'';
  return `<section class="layout-area" id="layout-area-${id}" data-layout-area-panel="${id}" aria-labelledby="layout-menu-${id}"${activeLayoutArea===id?'':' hidden'}>${index}${body}</section>`;
 };
 const playlist=configuredPlaylist(layout.tv);
 const tvOptions=(title,body)=>`<details class="tv-layout-options"><summary>${title}</summary><div class="tv-layout-options-body">${body}</div></details>`;
 const previewTv=(role)=>btn('Pré-visualizar na TV','tv-preview','tv','secondary',`data-id="${role}"`);
 const profileRows=Object.entries(TV_ROLES).map(([role,label])=>{
  const saved=layout.tv.profiles?.[role], chosen=(saved?.playlist||playlist).filter(id=>ALL_TV[id]);
  const schedules=`<div class="v10-capacity-inputs">${Array.from({length:3},(_,i)=>{
   const slot=saved?.schedule?.[i];
   return `<fieldset><legend>Intervalo ${i+1}</legend><label>Início<input type="time" name="slot_start_${role}_${i}" value="${slot?.start||''}"${dis}></label>
    <label>Fim<input type="time" name="slot_end_${role}_${i}" value="${slot?.end||''}"${dis}></label><label>Tela<select name="slot_screen_${role}_${i}"${dis}>
    <option value="">Desativado</option>${chosen.map(id=>`<option value="${id}"${slot?.screen===id?' selected':''}>${esc(ALL_TV[id].title)}</option>`).join('')}</select></label></fieldset>`;
  }).join('')}</div>`;
  const display=`<div class="layout-grid">${range('Atualizar os dados a cada','refresh_'+role,saved?.refreshSeconds??layout.refresh,10,300,5,' s')}
   ${check('autoplay_'+role,'Rotação automática',saved?.autoplay??layout.tv.autoplay)}${check('contrast_'+role,'Alto contraste',saved?.contrast??false)}${check('compact_'+role,'Cabeçalho compacto',saved?.compactHeader??true)}</div>`;
  return `<section class="tv-admin-profile" data-tv-scope-panel="${role}" aria-label="${esc(label)}"${tvEditorScope===role?'':' hidden'}>
   <div class="tv-editor-actions">${check('profile_'+role,'Usar programação personalizada',!!saved)}${previewTv(role)}</div>
   <p class="tv-inherited" data-tv-inherited${saved?' hidden':''}>Este perfil usa a sequência do padrão global.</p>
   <fieldset class="tv-profile-settings" data-tv-profile-settings${saved?' data-tv-customized':' hidden disabled'}>
    ${tvBuilder({scope:role,chosen,all:ALL_TV,durations:saved?.durations||{},dwell:layout.tv.dwell,dis})}
    ${tvOptions('Horários especiais',`<p class="panel-copy">Escolha até três intervalos no horário da oficina para exibir uma tela fixa.</p>${schedules}`)}
    ${tvOptions('Exibição e atualização',display)}
   </fieldset></section>`;
 }).join('');
 const globalDisplay=`<div class="layout-grid">${range('Tempo em cada tela','tv_dwell',layout.tv.dwell,5,300,1,' s')}
  ${range('Retomar rotação após interação','tv_idle',layout.tv.idle,5,300,5,' s')}
  ${check('tv_autoplay','Iniciar com rotação automática',layout.tv.autoplay)}${check('tv_clock','Mostrar a hora da última atualização',layout.tv.clock)}
  ${check('tv_progress','Mostrar progresso e atalhos entre quadros',layout.tv.progress)}${check('tv_showPlantQueue','Mostrar fila na Planta 3D',layout.tv.showPlantQueue!==false)}</div>
  <fieldset><legend>Painel de custos</legend>${check('tv_showCostGroups','Mostrar Grupos e desvios',layout.tv.showCostGroups!==false)}
   ${check('tv_showCostEquipment','Mostrar Equipamentos mais caros',layout.tv.showCostEquipment!==false)}</fieldset>`;
 const cards=cardSettings(layout.tv.cards);
 const cardLabels={webQueue:'Fila Web',webStay:'Permanência Web por box',tvQueue:'Fila na TV por box',tvStay:'Permanência TV — máximo por box em cada quadro',tvOccupancy:'Ocupação na TV antes de Mostrar mais'};
 const cardControls=`${check('cards_autoQueue','Distribuir automaticamente a fila na TV',cards.autoQueue,'Até três frotas por box. Desmarque para usar o limite manual.')}
  <div class="layout-grid">${Object.entries(cardLabels).map(([key,label])=>`<label>${label}<input type="number" name="cards_limit_${key}" min="1" max="60" step="1" value="${cards.limits[key]}"${dis}></label>`).join('')}</div>
  ${Object.entries(CARD_FIELDS).map(([id,fields])=>`<details class="tv-layout-options"><summary>${id==='queue'?'Campos da fila por box':'Campos de permanência nos boxes'}</summary>
   <div class="tv-layout-options-body">${Object.entries(fields).map(([field,label])=>check('cards_field_'+id+'_'+field,label,cards.fields[id][field])).join('')}</div></details>`).join('')}`;
 const appearance=`
  <section id="layout-tema" class="panel" tabindex="-1"><div class="panel-head"><div><h2>Tema</h2><p class="panel-copy">Conjunto de cores do sistema. Cada pessoa continua escolhendo entre claro e escuro no botão da barra superior.</p></div></div>
   <div class="layout-choices layout-presets">${presets}</div></section>
  <section id="layout-cores" class="panel" tabindex="-1"><div class="panel-head"><div><h2>Cores</h2><p class="panel-copy">Marque Automático para seguir o tema escolhido. As cores de status valem na planta, na legenda e nas barras de avanço.</p></div></div>
   <div class="layout-grid">${color('accent',COLOR_LABELS.accent,colors.accent==='auto'?'#155a43':colors.accent,colors.accent==='auto')}
    ${color('header',COLOR_LABELS.header,colors.header==='auto'?'#103e30':colors.header,colors.header==='auto')}
    ${color('sidebar',COLOR_LABELS.sidebar,colors.sidebar==='auto'?'#103c2e':colors.sidebar,colors.sidebar==='auto')}</div>
   <h3 class="layout-sub">Cores de status</h3><div class="layout-grid layout-status">${status}</div></section>
  <section id="layout-fonte" class="panel" tabindex="-1"><div class="panel-head"><div><h2>Tipografia</h2><p class="panel-copy">Só fontes já instaladas no computador, para funcionar na rede da fábrica sem internet.</p></div></div>
   <div class="layout-grid"><label>Fonte do sistema${select('font_family',fontOptions,layout.font.family)}</label>
    <label>Peso dos títulos<select name="font_headings"${dis}>${[[600,'Seminegrito'],[700,'Negrito'],[800,'Extranegrito']].map(([v,l])=>`<option value="${v}"${layout.font.headings===v?' selected':''}>${l}</option>`).join('')}</select></label>
    ${range('Tamanho do texto','font_scale',layout.font.scale,85,130,5,'%','Escala todo o sistema.')}
    ${range('Tamanho do texto na TV','font_tvScale',layout.font.tvScale,90,160,5,'%','Aplicado no Modo TV, lido de longe.')}</div>
   ${check('font_tabular','Alinhar números em colunas (algarismos tabulares)',layout.font.tabular)}
   <p class="layout-type-sample" aria-hidden="true"><b>Avanço geral 42,5%</b> · QA-101 · Colhedora de cana · 1.234,5 h</p></section>
  <section id="layout-icones" class="panel" tabindex="-1"><div class="panel-head"><div><h2>Ícones</h2><p class="panel-copy">Todos os ícones usam a mesma grade (24 × 24), só traço e a cor do texto. Aqui você muda a espessura, o tamanho e o acabamento de todos de uma vez.</p></div></div>
   <div class="layout-grid">${range('Espessura do traço','icons_stroke',layout.icons.stroke,1.25,2.5,.05,'')}
    <fieldset class="layout-fieldset"><legend>Tamanho</legend><div class="layout-choices">${[['sm','Pequeno'],['md','Médio'],['lg','Grande']].map(([v,l])=>radio('icons_size',v,l,layout.icons.size===v)).join('')}</div></fieldset>
    <fieldset class="layout-fieldset"><legend>Acabamento</legend><div class="layout-choices">${[['round','Pontas arredondadas'],['square','Pontas retas']].map(([v,l])=>radio('icons_corner',v,l,layout.icons.corner===v)).join('')}</div></fieldset></div>
   <details class="layout-icons"><summary>Biblioteca de ícones (${Object.keys(paths).length})</summary>${catalogue}</details></section>
  <section id="layout-aparencia" class="panel" tabindex="-1"><div class="panel-head"><div><h2>Formas e densidade</h2></div><a class="btn secondary" href="/ui-catalog.html" target="_blank" rel="noopener">Abrir catálogo de componentes</a></div>
   <div class="layout-grid"><fieldset class="layout-fieldset"><legend>Densidade</legend><div class="layout-choices">${Object.entries(DENSITY_LABELS).map(([v,l])=>radio('density',v,l,layout.density===v)).join('')}</div></fieldset>
    ${range('Arredondamento dos cantos','radius',layout.radius,0,20,1,' px','0 deixa os cantos retos.')}
    <label>Sombras<select name="shadow"${dis}>${Object.entries(SHADOW_LABELS).map(([v,l])=>`<option value="${v}"${layout.shadow===v?' selected':''}>${l}</option>`).join('')}</select></label></div></section>
  <section id="layout-planta" class="panel" tabindex="-1"><div class="panel-head"><div><h2>Planta 3D</h2><p class="panel-copy">Paleta de base da Oficina 3D. Cores gerais, fontes, posições e tamanhos dos boxes ficam no editor da Planta 3D.</p></div>
   ${btn('Abrir Oficina 3D','go-office','box','secondary')}</div>
   <div class="layout-choices">${Object.entries(PLANT_PALETTE_LABELS).map(([v,l])=>radio('plant_palette',v,l,layout.plant.palette===v)).join('')}</div></section>
  <section id="layout-atualizacao" class="panel" tabindex="-1"><div class="panel-head"><div><h2>Atualização geral dos dados</h2><p class="panel-copy">Intervalo entre consultas em todas as telas, inclusive a TV.</p></div></div>
   <div class="layout-grid">${range('Atualizar a cada','refresh',layout.refresh??30,10,300,5,' s','Padrão: 30 s. A tela pausa a atualização enquanto alguém edita um formulário.')}</div></section>
`;
 const tv=`<section id="layout-tv" class="panel" tabindex="-1">
   <div class="panel-head"><h2>Modo TV</h2></div>
   <label class="tv-scope-field" for="layout-tv-scope">Programação
    <select id="layout-tv-scope" data-tv-scope aria-controls="layout-tv-programs">
     ${Object.entries({global:'Padrão global',...TV_ROLES}).map(([id,label])=>`<option value="${id}"${tvEditorScope===id?' selected':''}>${esc(label)}</option>`).join('')}
    </select></label>
   <div id="layout-tv-programs">
    <section class="layout-tv-groups" data-tv-scope-panel="global" aria-label="Padrão global"${tvEditorScope==='global'?'':' hidden'}>
     <div class="tv-editor-actions">${previewTv('')}</div>
     ${tvBuilder({scope:'global',chosen:playlist,all:ALL_TV,dwell:layout.tv.dwell,dis})}
     ${tvOptions('Exibição e rotação',globalDisplay)}
    </section>
    ${profileRows}
   </div>
   ${tvConnections}
  </section>
  <section id="layout-cards" class="panel" tabindex="-1">${tvOptions('Cartões e visibilidade da TV',cardControls)}</section>
`;
 const screens=`<section id="layout-modulos" class="panel" tabindex="-1"><div class="panel-head"><div><h2>Visibilidade das páginas no menu</h2><p class="panel-copy">Escolha as páginas que aparecem no menu global. As permissões ficam em Usuários.</p></div><a class="btn secondary" href="#settings/exibicao">Telas, plantas e gráficos</a></div><div class="layout-grid">${Object.entries(OPTIONAL_MODULES).map(([id,label])=>check('module_'+id,label,layout.optional_modules?.[id]!==false)).join('')}</div></section>
  <section id="layout-conteudo" class="panel" tabindex="-1"><div class="panel-head"><div><h2>Conteúdo por página e perfil</h2><p class="panel-copy">Defina quais blocos aparecem na navegação normal. O perfil herda o padrão geral, salvo quando escolher Exibir ou Ocultar. A programação de TV continua independente. Não substitui as permissões nem altera os dados.</p><p class="notice">Mais fácil: em qualquer página, use o botão <b>Personalizar esta tela</b> (ícone de paleta ao lado de Imprimir) para exibir, ocultar, renomear, mudar a largura e a ordem dos blocos vendo o resultado, e “Ver como” cada perfil.</p></div></div>${contentForm(layout,esc,dis)}</section>
  <section id="layout-textos" class="panel" tabindex="-1"><h2>Nomes e textos das páginas</h2><p class="panel-copy">Personalize o menu, título e descrição inicial de cada página. Deixe em branco para restaurar o padrão. Não muda permissões, rotas ou indicadores.</p>${Object.entries(PAGE_CONTENT).map(([id,[label]])=>{const t=layout.page_texts?.[id]||{};return `<details class="page-text-editor"><summary>${esc(label)}</summary><div class="layout-grid"><label>Nome no menu<input name="copy_menu_${id}" maxlength="100" value="${esc(t.menu||'')}" placeholder="${esc(label)}"${dis}></label><label>Título da página<input name="copy_title_${id}" maxlength="100" value="${esc(t.title||'')}" placeholder="Padrão da página"${dis}></label><label>Descrição da página<textarea name="copy_description_${id}" maxlength="500" rows="2"${dis}>${esc(t.description||'')}</textarea></label></div></details>`;}).join('')}</section>
  <section id="layout-blocos" class="panel" tabindex="-1"><h2>Dimensões, ordem e títulos dos blocos</h2><p class="panel-copy">Por página e perfil. Largura vale nas grades e ordem vale entre itens irmãos de grades ou grupos flexíveis. Não move blocos entre grupos nem altera o Modo TV. Campos vazios herdam o padrão geral.</p>${presentationForm(layout,esc,dis)}</section>
`;
 const actions=`<div class="layout-actions no-print" role="group" aria-label="Salvar layout">
   <p id="layout-status" class="layout-status" role="status">${esc(editStatus)}</p>
   ${canEdit?btn('Salvar layout','layout-save','save','primary',!draft||conflict?'disabled':'')+btn(conflict?'Carregar versão atual':'Descartar alterações','layout-discard','restore','secondary',draft?'':'disabled')+btn('Restaurar padrão','layout-default','clear','secondary'):'<p class="notice">Somente o Administrador altera o layout.</p>'}
  </div>`;
 const preview=`<aside class="panel layout-preview" aria-labelledby="layout-theme-sample"><div class="panel-head"><h2 id="layout-theme-sample">Amostra do tema</h2></div>
  <div class="layout-sample">
   <div class="kpi"><div class="kpi-title"><span>Avanço geral da reforma</span>${icon('gauge')}</div><strong class="green">42,5%</strong><small>12 boxes mapeados</small></div>
   <div class="layout-legend"><span><i style="background:var(--st-done)"></i>Concluído</span><span><i style="background:var(--st-progress)"></i>Em andamento</span><span><i style="background:var(--st-start)"></i>Fase inicial</span><span><i style="background:var(--st-critical)"></i>Crítico</span><span><i style="background:var(--st-free)"></i>Livre</span></div>
   <div class="table-wrap"><table><thead><tr><th>Setor / box</th><th>Avanço</th><th>Status</th></tr></thead><tbody>
    ${[['Lubrificação',0,'start','Aguardando'],['Ar-condicionado',91,'done','Quase pronto'],['Máquinas agrícolas',52,'progress','Em obra'],['Motobomba',17,'critical','Indisponível']].map(([n,p,s,t])=>
     `<tr><td><strong>${n}</strong></td><td><span class="drill-bar" style="--p:${p}%;--c:var(--st-${s})"><i></i></span> ${p}%</td><td><span class="state-chip" style="--c:var(--st-${s})">${t}</span></td></tr>`).join('')}</tbody></table></div>
   <p class="layout-icon-row">${['home','trend','box','calendar','alert','users','config','tv'].map(n=>icon(n)).join('')}</p>
   <h3>Título de seção</h3><p class="panel-copy">Texto de apoio com o tamanho e a fonte escolhidos. Números: 1.234,5 h · 98,7%.</p>
  </div></aside>`;
 return `<form id="layout-form" class="layout-form" autocomplete="off">
  ${areaButtons}
  ${areaPanel('tv',`<div class="layout-area-sections">${tv}</div>`)}
  ${areaPanel('appearance',`<div class="layout-shell"><div class="layout-area-sections">${appearance}</div>${preview}</div>`)}
  ${areaPanel('screens',`<div class="layout-area-sections">${screens}</div>`)}
  ${actions}</form>`;
}

/* Lê o formulário e devolve a configuração no formato do servidor. */
export function layoutFromForm(form,current,{validate=true}={}){
 const get=name=>form.elements.namedItem(name);
 const value=name=>get(name)?.value;
 const picked=name=>form.querySelector(`input[name="${name}"]:checked`)?.value;
 const flag=name=>Boolean(get(name)?.checked);
 const tint=(key,auto)=>auto&&flag('auto_'+key)?'auto':value('color_'+key);
 const invalid=(field,message)=>{revealLayoutTarget(field);field?.focus();throw new Error(message);};
 const next=structuredClone(current);
 next.preset=picked('preset')||current.preset;
 for(const key of ['accent','header','sidebar'])next.colors[key]=tint(key,true);
 for(const key of ['done','progress','start','critical','free'])next.colors[key]=value('color_'+key);
 next.font={family:value('font_family'),scale:Number(value('font_scale')),tvScale:Number(value('font_tvScale')),
  headings:Number(value('font_headings')),tabular:flag('font_tabular')};
 next.icons={stroke:Number(value('icons_stroke')),size:picked('icons_size')||current.icons.size,corner:picked('icons_corner')||current.icons.corner};
 next.density=picked('density')||current.density;
 next.radius=Number(value('radius'));
 next.shadow=value('shadow');
 next.plant={palette:picked('plant_palette')||current.plant.palette};
 next.refresh=Number(value('refresh'));
 next.tv={dwell:Number(value('tv_dwell')),idle:Number(value('tv_idle')),autoplay:flag('tv_autoplay'),clock:get('tv_clock')?flag('tv_clock'):current.tv.clock!==false,progress:flag('tv_progress'),
  showPlantQueue:get('tv_showPlantQueue')?flag('tv_showPlantQueue'):current.tv.showPlantQueue!==false,
  showCostGroups:get('tv_showCostGroups')?flag('tv_showCostGroups'):current.tv.showCostGroups!==false,
  showCostEquipment:get('tv_showCostEquipment')?flag('tv_showCostEquipment'):current.tv.showCostEquipment!==false,
  explicitPlaylist:true,playlist:[...form.querySelectorAll('[name=tv_section]:checked')].map(input=>input.value).sort((a,b)=>Number(value('global_order_'+a))-Number(value('global_order_'+b)))};
 if(validate&&!next.tv.playlist.length)invalid(form.querySelector('[data-tv-builder=global] [data-tv-search]'),'Selecione ao menos uma tela no padrão global.');
 const defaults=cardSettings(current.tv.cards);
 next.tv.cards={autoQueue:get('cards_autoQueue')?flag('cards_autoQueue'):defaults.autoQueue,limits:Object.fromEntries(Object.keys(defaults.limits).map(k=>[k,get('cards_limit_'+k)?Number(value('cards_limit_'+k)):defaults.limits[k]])),fields:Object.fromEntries(Object.entries(defaults.fields).map(([k,fields])=>[k,Object.fromEntries(Object.keys(fields).map(f=>[f,get('cards_field_'+k+'_'+f)?flag('cards_field_'+k+'_'+f):fields[f]]))]))};
 next.optional_modules=Object.fromEntries(Object.keys(OPTIONAL_MODULES).filter(id=>get('module_'+id)?!flag('module_'+id):current.optional_modules?.[id]===false).map(id=>[id,false]));
 next.page_content=readContentForm(form,current.page_content);
 next.block_presentation=readPresentation(form,current.block_presentation);
 next.page_texts=Object.fromEntries(Object.keys(PAGE_CONTENT).map(id=>[id,Object.fromEntries(['menu','title','description'].map(k=>[k,String(value('copy_'+k+'_'+id)||'').trim()]).filter(([,v])=>v))]));
 next.tv.profiles={};
 for(const role of Object.keys(TV_ROLES)){
  if(!flag('profile_'+role))continue;
  const ids=Object.keys(ALL_TV).filter(id=>flag('show_'+role+'_'+id)).sort((a,b)=>Number(value('order_'+role+'_'+a))-Number(value('order_'+role+'_'+b)));
  if(validate&&!ids.length)invalid(form.querySelector(`[data-tv-builder=${role}] [data-tv-search]`),'Selecione ao menos uma tela para '+TV_ROLES[role]+'.');
  const slots=Array.from({length:3},(_,i)=>({start:value('slot_start_'+role+'_'+i),end:value('slot_end_'+role+'_'+i),screen:value('slot_screen_'+role+'_'+i)}));
  const selected=slot=>slot.screen&&ids.includes(slot.screen);
  if(validate){
   const index=slots.findIndex(slot=>selected(slot)&&(!slot.start||!slot.end||slot.start===slot.end));
   if(index>=0){
    const part=slots[index].start?'end':'start';
    invalid(get(`slot_${part}_${role}_${index}`),'Informe horários diferentes de início e fim para cada intervalo de '+TV_ROLES[role]+'.');
   }
  }
  next.tv.profiles[role]={playlist:ids,durations:Object.fromEntries(ids.map(id=>[id,Number(value('time_'+role+'_'+id))])),refreshSeconds:Number(value('refresh_'+role)),autoplay:flag('autoplay_'+role),contrast:flag('contrast_'+role),compactHeader:flag('compact_'+role),schedule:slots.filter(selected)};
 }
 return next;
}
export const fontSampleStack=family=>FONT_STACKS[family];
export {layoutCss};
