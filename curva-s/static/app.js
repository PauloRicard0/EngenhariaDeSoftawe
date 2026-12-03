import {mountFinancialTraceability} from './financial-traceability.js';
import {mountCostOrderReview} from './cost-order-review.js';
import {browserPerformance,observeBrowserPerformance} from './browser-performance.js';
import {financialSnapshot,financialCurve,budgetComparison} from './financial-model.js';
import {openFinancialApproval} from './financial-approval.js';
import {sendOperational,showCommitted} from './operation-feedback.js';
import {historyChanges,historyValue} from './history-view.js';
import {operationContextHtml,admissionSummary} from './operation-context.js';
import {effectivePermissionsHtml,bindPermissionPreview} from './effective-permissions.js';
import {MENUS,HEADINGS} from './page-registry.js';
import {RELIABILITY_DEFAULT_PRESET,defaultReliabilityTvFilters} from './reliability-context.js';
import {equipmentName,missingEquipmentName} from './fleet-identity.js';
import {reviewOrder} from '/order-review.js';
import {actualDatePayload,recordHour} from './execution-fields.js';
import {historicalAction,withHistoricalReview} from './history-review.js';
import {impedimentCatalog,reformImpedimentPayload} from './impediment-fields.js';
import {impedimentSettings,impedimentCauseRow,collectImpedimentCauses} from './impediment-settings.js';
import {periodsText,shiftDuration,validateShiftName,personShiftSummary,personShiftFields,bindPersonShiftFields,applyPersonShift,selectedShiftScale,legacyShiftGroups,convertLegacyShifts,shiftCatalogueCards,shiftPeriodEditor,readShiftPeriods,bindShiftPeriodEditor} from './shift-catalog-ui.js';
import {stageReady,stageDescendants} from './routine-dependencies.js';
import {operationAllowed,reformAdmissionState,reformLifecycleOptions,reformExecutionBox,reformCompatibleBoxes,DELEGATED_RIGHTS} from './operational-actions.js';
import {runReformLifecycle} from './reform-commands.js';
import {reformQueueOptions,reformQueueButtons,openReformQueueDialog,queueDetailsHtml,queueStateText,queueSourceText,reformPriorityLabel} from './reform-queue-ui.js';
import {planningContextHtml} from './planning-context.js';
import {WITHDRAW_LABEL,routineHasPresence,fleetPresence,withdrawalState,maintenancePresence,presenceSummaryHtml,withdrawalButtonHtml,movementIntent,confirmedMovement} from './physical-actions.js';
import {decisionPanel} from "/decision-kpis.js";
import {exceptionPanel} from '/exception-center.js';
import {deliveryPanel,queueHint,diagnosticPanel} from '/operational-insights.js';
import {boardDays,tvWeeklyBoard} from '/weekly-fleet-board.js';
import {navigationLinks,visibleRoutes} from './navigation.js';
import {civilSlots,clockOnDay,officeOpen,officeWindows,personWindows,shiftHours} from './resource-calendar.js';
import {crewCapacity} from '/agenda-workspace.js';
import {dateConfirmationText} from '/date-review.js';
import {occupancyDay} from '/agenda-workspace.js';
import {adherencePanel} from '/agenda-adherence.js';
import {weekCard,weekTable,personCells} from '/week-grid.js';
import {twinSnapshot,releaseTone,boxTwinPanel} from '/digital-twin.js';
import {twinControlModel,twinControlPanel,twinFloorLabel} from '/digital-twin-next.js';
import {passportDetails,physicalPositionLabel} from '/fleet-passport.js';
import {officeAgendaPanel} from '/office-agenda.js';
import {preferences,updatePreferences,personalLayout} from '/personal-preferences.js';
import {weekOverview} from '/week-overview.js';
import {weeklyDisplayPages,mountRoutine,captureAgendaScroll,restoreAgendaScroll,focusAgendaBox,focusMaintenance,routineEntries,routineRunning,scheduleRows as integratedScheduleRows,worksOn as agendaWorksOn,tag as routineTag} from '/routine-ui.js';
import {commandItems,recordedWork,mobileTasks} from '/command-center.js';
import {preparationState,preparationTone,capacityView,visitSequence,positionAt,plannedWindows} from '/office-intelligence.js';
import {CHECKS,OPTIONS,releaseText as technicalReleaseText,readinessCount} from '/readiness.js';
import {findWork,occupancySnapshot,INDICATORS,indicatorHint} from '/workspace.js';
import {precedenceNetwork,theoreticalCapacity} from '/advanced-planning.js';
import {forecast,comparePlans} from '/planning-intelligence.js';
import {bindPageContent,shown as pageBlockShown} from '/page-content.js';
import {bindDisplayOptions,displayOptionsPanel,displayOptionsPayload} from './display-options.js';
import * as pageEditor from '/page-editor.js';
import {validExecutionOS,askExecution,askChoice as dialogChoice,askText as dialogText,askConfirm as dialogConfirm,askProgress,askMaintenance,askRoutinePointing,askRoutineDetails,askRoutineReservation,askPresence,askReservationSuspension,askPassword} from '/maintenance-dialog.js';
import {securityEvents,securityEventResults,securityView} from '/security.js';
import {dayBrief} from '/day-brief.js';
import {performanceView} from '/performance.js';
import {systemAutomationsView,systemHealthView,systemMonitorDetails,systemTime} from './system-health.js';
import {executiveSummary,deliverySeries,deliveryGroupsAt,deliveryPeriod} from '/executive.js';
import {groupPerformance,groupPerformanceCards,groupPhysical,groupWeeklyMatrix,groupTimeline} from '/group-performance.js';
import {activeImpediments,impedimentsByFleet,impedimentLabel} from '/impediments.js';
import {operationalMetrics,permanenceTone,activityTone} from '/operational-metrics.js';
import {completedFleets,completionDelay,completionRange,groupCompletedFleets} from '/completed.js';
import {TV_SECTIONS as BASE_TV_SECTIONS,frameAt,mountTvLayout,tvPageKey} from '/tv-layout.js';
import {EXECUTIVE_TV,expandPlaylist,configuredPlaylist,normalizeTv,TV_PROFILES,applyTvProfile,tvFreshness,scheduledPlaylist,cardSettings} from '/tv-preferences.js';
import {fleetHistory} from '/fleet-history.js';
const TV_SECTIONS={...BASE_TV_SECTIONS,...EXECUTIVE_TV};
import {formatMoney,mountPhysicalChart,physicalTableRows} from '/physical-chart.js';
import {csvCell} from './csv.js';
import {WINDOW_SOURCES,costStatus,parseMoney,summarize} from '/costs.js';
import {compareBars,costOverview,importSummary,paretoChart,percentText,rankBars,statusChip,toggleCostOverviewRows,tvCostEquipment,tvCostGroups} from '/cost-views.js';
import {icon,iconGroups,paths} from '/icons.js';
import {boxArt,classLook,fleetArt,officeArt,setClassLooks} from '/office-icons.js';
import {autoModel,shapeSvg} from '/office-shapes.js';
import {applyLayout,cachedLayout,progressState,rememberLayout,STATE_NAMES,statusColors} from '/layout.js';
import {layoutFromForm,layoutPage,revealLayoutTarget,selectLayoutArea} from '/layout-page.js';
import {boardInsight,toneOrder} from '/office-board.js';
import {TONES,TONE_NAMES,plantSvg} from '/plant2d.js';
import {plantQueueList} from './plant-queue.js';
import {plantEditorBind,plantEditorDirty,plantEditorDispose,plantEditorHtml,plantEditorReset} from '/plant-editor.js';
import {openOutboxDatabase} from "/outbox-db.js";
import {VERDICTS,collection,deviationTone,flushOutbox,isNetworkFailure,newRequestId,pareto,pendingPatches,precedenceInfo,scheduleReason,targetsOf,toleranceLevel,verdict} from '/follow-up.js';
import {add,compareFleetRows,compareFleets,date,dateKey,dateObj,days,esc,fleetOptions,fmt,iso,monday,natural,sum,teamName,unique} from '/util.js';
const teamLabel=id=>id?teamName(data?.config?.resources,id)||standardName(id):'';
import {LEVEL_TEXT,officeTime,queueSince,queueWaitText,plannedBoxHandoffs,releasedFor,summarize as summarizeQueue,totals as queueTotals,waitText,waitingFleet} from '/box-queue.js';
import {STAGE_VIEWS,defaultView,fleetHours,fleetStartInfo,stageCounts,stageList,viewName} from '/fleet-stages.js';

const projectName='PCM - Planejamento e Controle da Manutenção';
const projectUnit='Oficina Agrícola - Maity';
const AWAITING_ENTRY='Etapa iniciada · falta confirmar a entrada';
const companyLogo='<img src="/maity-logo.png" width="640" height="396" alt="Maity Bioenergia">';
const root=document.querySelector('#root'), dialog=document.querySelector('#dialog'), toast=document.querySelector('#toast');
observeBrowserPerformance();
const menus=MENUS;
const headings=HEADINGS;
const states=['Não iniciada','Em andamento','Encerrada'];
const dateTime=v=>v?new Intl.DateTimeFormat('pt-BR',{dateStyle:'short',timeStyle:'short',timeZone:'America/Sao_Paulo'}).format(new Date(v)):'—';
const operationDay=new Intl.DateTimeFormat('sv-SE',{year:'numeric',month:'2-digit',day:'2-digit',timeZone:'America/Sao_Paulo'});
const operationClock=new Intl.DateTimeFormat('sv-SE',{year:'numeric',month:'2-digit',day:'2-digit',
 hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZone:'America/Sao_Paulo'});
const localMoment=value=>Date.parse(value+'-03:00');
// Nome de exibição: quem fez cada registro aparece pelo nome escolhido; sem nome, aparece o login.
const userName=login=>data?.user_names?.[login]||login||'';
const userInitials=text=>{
 const words=String(text||'').trim().split(/\s+/).filter(Boolean);
 // Um nome só (login): as duas primeiras letras. Nome composto: a inicial das duas primeiras palavras.
 return (words.length>1?words.slice(0,2).map(word=>[...word][0]).join(''):[...(words[0]||'?')].slice(0,2).join('')).toUpperCase();
};
const recordedDateTime=value=>value?recordHour(value)?officeDateTime(value):date(value)+' · hora não informada':'—';
// O servidor pode omitir listas e mapas vazios (perfil sem acesso, banco antigo): a tela sempre recebe todos eles.
const stateLists=['tasks','archived_tasks','substitutions','maintenance_structure','planning_candidates',
 'box_risks','finance','users','history'];
const stateMaps=['actual','operation_blockers','positions','box_positions','activity_titles','box_next_entries','box_queue','box_pressure','box_admission','reform_queue','reform_queue_followup'];
function sortState(state){
 if(!state||typeof state!=='object'||Array.isArray(state)||!state.config||typeof state.today!=='string')
  throw new Error('O servidor respondeu sem os dados da oficina. Confira se o servidor em execução é o desta versão (feche e abra o Servidor_Oficina) e atualize a página.');
 for(const key of stateLists)if(!Array.isArray(state[key]))state[key]=[];
 for(const key of stateMaps)if(!state[key]||typeof state[key]!=='object')state[key]={};
 if(!state.plant||!Array.isArray(state.plant.zones))state.plant={version:2,blocks:[],style:{},zones:[]};
 state.grants=Array.isArray(state.grants)?state.grants:[];
 state.tasks.sort(compareFleetRows);
 return state;
}
const working=(d,c)=>officeOpen(c,d);
let data, selected='', scopeSelection=null, mobile=false, simulation={}, sceneStop, toastTimer, chartRequest=0, jobTimer, modalAction, detailTrigger;
let flowOnlyQueue=true, flowDrag=null, queueFollowupExpanded=null; // Só boxes com fila ou pendência por padrão
// Arrastar uma frota da fila: enquanto dura, a atualização automática espera (e só espera 30 s, se o fim do arrastar se perder).
const flowDragging=()=>Boolean(flowDrag&&Date.now()-flowDrag.at<30000);
let officeProgress=null, officeModel=null, selectedBox='', syncState=null, syncPending=false, syncDue=0, officeLink=null;
let actionFleet=null, actionLens='all', drawerFleet=null, ganttStop, ganttLeftDay='', ganttFullscreen=false, tvMode=null;
const activitySaves=new Set();
// Intervalo entre as consultas de dados: vem de Layout e aparência (padrão de 30 s).
// Pré-visualização (Layout e Modo TV): o administrador vê a programação de um perfil, inclusive a ainda não salva.
let tvPreview=null;
const tvLayout=()=>tvPreview?.tv||data?.layout?.tv;
const tvProfile=()=>tvPreview?(tvPreview.role?tvPreview.tv.profiles?.[tvPreview.role]:null):data?.layout?.tv?.profiles?.[data?.role];
const tvAllowed=()=>canUse('tv')?(tvProfile()?.playlist||configuredPlaylist({...tvLayout(),playlist:tvLayout().playlist||Object.keys(BASE_TV_SECTIONS)})).filter(id=>TV_SECTIONS[id]&&canView(TV_SECTIONS[id].route)):[];
const tvPrefs=()=>{const profile=tvProfile(),allowed=tvAllowed();return {...normalizeTv(profile?{...profile,playlist:scheduledPlaylist(profile,allowed)}:profile,allowed,{...tvLayout(),refresh:data?.layout?.refresh}),compactHeader:profile?.compactHeader!==false};};
const refreshMs=()=>(tvMode?tvMode.preferences.refreshSeconds:(data?.layout?.refresh||30))*1000;
const tvPlaylist=()=>{const list=tvMode?normalizeTv(tvMode.preferences,tvAllowed(),tvLayout()).playlist:tvPrefs().playlist;return list;};
const availableTvPages=()=>[...new Set(tvPlaylist().map(id=>TV_SECTIONS[id].route))];
function tvRun(id){
 const list=tvPlaylist(), route=TV_SECTIONS[id]?.route, index=list.indexOf(id);
 if(index<0)return [];
 let start=index,end=index+1;
 while(start>0&&TV_SECTIONS[list[start-1]].route===route)start--;
 while(end<list.length&&TV_SECTIONS[list[end]].route===route)end++;
 return list.slice(start,end);
}
function tvSection(id,body,extra='',presentation={}){
 const title=presentation.title||TV_SECTIONS[id].title;
 return `<section class="tv-slide${extra?' '+extra:''}" data-title="${esc(title)}" data-tv-section="${esc(id)}" data-tv-page="${esc(presentation.key||id)}">${body}</section>`;
}
const editedForms=new WeakSet();
const cache=new Map();
const reduceMotion=matchMedia('(prefers-reduced-motion: reduce)');
function readPreference(key){try{return localStorage.getItem(key);}catch{return null;}}
let theme=readPreference('curva-tema')==='light'?'light':'dark';
const officePalette=()=>data?.layout?.plant?.palette||'system';
let layoutDraft=null,layoutEditBase=null,layoutStatus='',layoutSaving=false,layoutConflict=false;
function resetLayoutEdit(){layoutDraft=null;layoutEditBase=null;layoutStatus='';layoutSaving=false;layoutConflict=false;}
let officeArchitecture=readPreference('curva-oficina-estrutura')!=='simplificada';
let officeMode=readPreference('curva-oficina-vista')==='2d'||(!readPreference('curva-oficina-vista')&&window.matchMedia('(max-width:700px)').matches)?'2d':'3d';     // 3d ou 2d
const plantQueuePreference={web:'curva-oficina-fila-recolhida',tv:'curva-tv-oficina-fila-recolhida'};
const plantQueueCollapsed={
 web:readPreference(plantQueuePreference.web)==='1',
 tv:readPreference(plantQueuePreference.tv)==='1'
};
let officeWorkspaceView='boxes',officeSearch='',officeBoxFilter='';
const officeWorkspaceViews=[['boxes','Boxes','box'],['2d','Planta 2D','map','office-plant-2d'],['3d','Planta 3D','cube','office-plant-3d'],['movements','Movimentações','swap','office-movements']];
const officeAvailableViews=()=>officeWorkspaceViews.filter(([id,,,block])=>!block||
 layoutBlockVisible('office',block)&&(!['2d','3d'].includes(id)||layoutBlockVisible('office','map')));
// A Oficina 3D é uma tela só (V6.9.9): o quadro de fluxo e a planta. Estas opções só escolhem por que a planta é colorida.
const officeSections=[
 ['fila','Fluxo de frotas','Boxes com entrada prevista ou atrasada','time'],
 ['ocupacao','Oficina ao vivo','Boxes livres, ocupados e lotados','cube'],
 ['avanco','Avanço','Realizado frente ao plano','trend'],
 ['permanencia','Permanência','Dias úteis da visita confirmada','time'],
 ['atividades','Atividades','Atividades concluídas nas frotas','checklist'],
 ['impedimentos','Impedimentos','Paradas totais ou parciais registradas','alert'],
 ['equipes','Equipes','Técnicos em execução no box','users'],
 ['prontidao','Prontidão','Preparação: escopo, OS, materiais e ferramentas','checklist'],
 ['demanda','Demanda 7 dias','Entradas programadas futuras, fora da fila real','time'],
 ['liberacao','Liberação','Previsões condicionais de saída dos boxes','time']
];
let officeSection=(saved=>officeSections.some(([id])=>id===saved)?saved:'fila')(readPreference('curva-oficina-secao'));
let officeTone='';
const cachedTheme=cachedLayout();
if(cachedTheme){try{applyLayout(cachedTheme);}catch(error){console.warn('Preferências visuais antigas ignoradas.',error);}}
let stateTag='',deltaRaw=null,deltaTag='';
document.documentElement.dataset.theme=theme;
const previousActionRoutes=new Set(['tracking','tracking/pendencias','today','replan']);
const isAdmin=()=>data?.role==='administrador';
// Cronograma aprovado completo: Administrador e Planejador (decisão R2 da 12.6).
const canApproved=()=>['administrador','planejador'].includes(data?.role);
const planPages=['planning','summary','plano-aprovado','resources'];
const canView=id=>id==='cronograma-reforma'?Boolean(canApproved()&&data?.pages?.includes('week')):['performance','security'].includes(id)?Boolean(isAdmin()&&data?.grants?.includes('users')&&data?.pages?.includes('settings')):Boolean(data?.pages?.includes(id==='completed'?'actions':id==='executive'?'curve':id));
const canUse=id=>Boolean(data?.utilities?.includes(id));
const visibleMenus=()=>menus.map(([title,...links])=>[title,...links.filter(([id])=>canView(id)).map(([id,name,i])=>[id,esc(data?.layout?.page_texts?.[id]?.menu||name),i])]).filter(([,...links])=>links.length);
const mobileEntry=location.pathname==='/mobile';
if(mobileEntry)document.documentElement.classList.add('pcm-mobile');
const homePage=()=>{
 const shown=visibleMenus().flatMap(([,...links])=>visibleRoutes(links,'',data?.layout?.optional_modules));
 if(mobileEntry&&shown.some(([id])=>id==='actions'))return 'actions';
 const preferred=({encarregado:'actions',planejador:'planning',administrador:'settings',gestor:'executive',tv:'executive'})[data?.role]||'executive';
 return shown.some(([id])=>id===preferred)?preferred:(shown[0]?.[0]||(canView(preferred)?preferred:(data?.pages?.[0]||'curve')));
};
const WEEK_AREAS=new Set(['cronograma-reforma','programacao-rotina']);
// QR da etiqueta (12.6): /mobile#frota=QA-101 abre a frota direto em Operação.
let pendingFleetLink='';
// Chave do catálogo de Layout: o Cronograma aprovado usa a rota da Programação semanal, mas tem blocos próprios.
const contentPage=()=>{const p=page();return p==='week'&&!tvMode&&location.hash==='#cronograma-reforma'&&canApproved()?'cronograma-reforma':p;};
function layoutBlockVisible(page,id){
 if(tvMode)return true;
 const view=pageEditor.binding(page);
 return pageBlockShown(view?.content??data?.layout?.page_content,view?.role??data?.role,page,id);
}
function layoutBlock(page,id,html){
 const hidden=!layoutBlockVisible(page,id);
 return `<div data-pcm-display-block="${esc(id)}"${hidden?' class="pcm-content-hidden"':''}>${html}</div>`;
}
const page=()=>{
 const hashed=location.hash.slice(1);
 if(hashed.startsWith('frota=')&&canView('actions')){try{pendingFleetLink=decodeURIComponent(hashed.slice(6));}catch{pendingFleetLink=hashed.slice(6);}return 'actions';}
 const active=hashed.startsWith('settings/')?'settings':hashed;
 if(active==='cronograma-reforma'&&!canApproved())return canView('week')?'week':homePage();
 const route=active==='security'?'performance':previousActionRoutes.has(active)?'actions':active==='overview'?'curve':active==='baseline'?'plano-aprovado':['programacao-rotina','cronograma-reforma'].includes(active)?'week':active;
 return canView(route)?route:homePage();
};
const pageFilters=new Map();
function filters(route=page()){
 if(!pageFilters.has(route))pageFilters.set(route,{});
 return pageFilters.get(route);
}
function initializeFilters(route){
 const filter=filters(route);
 if(route==='gantt')filter.ganttMode??='fleet';
 if(['resources','finance'].includes(route)){
  filter.from??=[data.baseline?.plan.start||add(data.today,-21),...Object.values(data.actual).map(a=>dateKey(a.actual_start)).filter(d=>d&&d<=data.today)].sort()[0];
  filter.to??=[data.baseline?.plan.end||add(data.today,21),data.today].sort().at(-1);
 }
}
const go=p=>{location.hash=canView(p)?p:homePage();};
const can=p=>data?.grants.includes(p);
const performanceMode=()=>tvMode?'tv':page()==='office'&&officeWorkspaceView==='3d'?'3d':mobileEntry||matchMedia('(max-width:700px)').matches?'mobile':'desktop';
async function confirmQueueRedirection(error){
 const {fleet,wait_activity,wait_box,version,activity,box,activities}=error.body.queue_redirection;
 const before=(wait_activity||'Etapa sem vínculo')+' · '+(wait_box?boxName(wait_box):'Sem box vinculado');
 const after=(activities.length?activities.join(', '):'Entrada sem etapa vinculada')+' · '+boxName(box);
 const approved=await dialogConfirm([
  'Frota '+fleet,
  'Espera registrada: '+before,
  'Entrada a confirmar: '+after,
  'A espera anterior será encerrada como redirecionada.'
 ].join('\n'),'Confirmar redirecionamento da espera');
 if(!approved)throw new Error('Entrada cancelada. A espera registrada foi preservada.');
 return {confirmed:true,version,activity,box,activities};
}
async function api(url,body,signal,identityRetried=false){
 const timing=browserPerformance.start('api',url,{mode:performanceMode()});let apiOk=false,status=null,finished=false;
 const finishTiming=()=>{if(!finished){browserPerformance.finish(timing,{ok:apiOk,status});finished=true;}};
 try{
 if(url==='routine' && (Number.isInteger(body?.version)||Number.isInteger(body?.revision))){
  body={...body,replay_if_committed:true};
 }
 const res=await fetch('/api/'+url,body===undefined?{signal}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal});
 status=res.status;
 try{const result=await jsonResponse(res);apiOk=true;return result;}
 catch(error){
  // Decidir sobre histórico ou equipe pode levar minutos: esse tempo não é latência da API.
  finishTiming();
  if(!signal&&!identityRetried&&error.body?.code==='IDENTITY_CONFIRMATION_REQUIRED'){
   const password=await askPassword();
   if(password==null)throw Error('Confirmação de identidade cancelada.');
   await api('confirm-identity',{password});
   return api(url,body,signal,true);
  }
  if(!signal&&error.body?.code==='QUEUE_REDIRECTION_REQUIRED'&&!body?.queue_redirection){
   const queue_redirection=await confirmQueueRedirection(error);
   return api(url,{...body,queue_redirection});
  }
  if(!signal&&error.body?.code==='HISTORICAL_REVIEW')return withHistoricalReview(async next=>{
   if(next===body)throw error;return api(url,next);
  },body,{approve:can('approve')||can('history_review'),people:data?.config?.resources?.people,confirm:dialogConfirm});
  const choice=['start','resume','cc_start','cc_resume'].includes(body?.action);
  if(url!=='routine'||!choice||body?.people||error.status!==422)throw error;
  const {options}=await api('routine',{...body,action:'crew_alternatives',operation:body.action},signal);
  if(!options?.length)throw error;
  const names=new Map((data?.config?.resources?.people||[]).map(p=>[p.id,p.name||p.id]));
  const selected=await dialogChoice(error.message+' Escolha uma equipe disponível para confirmar.',
   options.map((crew,i)=>[String(i),crew.map(p=>names.get(p)||p).join(' · ')]));
  if(selected==null)throw error;
  return api(url,{...body,people:options[Number(selected)]},signal);
 }
 }finally{finishTiming();}
}
// sections: o que esta tela edita. Se outra pessoa salvou outra seção nesse meio-tempo, o servidor aplica só estas (12.6).
const saveConfig=async({organization,season,accent,attention,calendar,resources,shift_catalog},revision,sections,baseSections)=>{
 const base=baseSections||(revision===data?.revision?data?.config_sections:null);
 const payload={config:{organization,season,accent,attention,calendar,resources,...(shift_catalog!==undefined?{shift_catalog}:{})},revision,...(sections?.length&&base?{sections,base_sections:base}:{})};
 try{return await api('config',payload);}catch(error){
  if(!['REVISÃO DE ROTINA:','REVISÃO DE RECURSOS:'].some(prefix=>String(error.message).startsWith(prefix))||!confirm(error.message+'\n\nRegistrar a alteração de disponibilidade e sinalizar as ordens para revisão?'))throw error;
  return api('config',{...payload,confirm_resource_review:true});
 }
};
async function jsonResponse(res){
 let json;
 try{json=await res.json();}
 catch{
  // Proxy ou servidor devolvendo uma página de erro em vez de JSON (ex.: 502/503/504 do IIS).
  if(res.ok)throw new Error('Resposta inválida do servidor.');
  throw Object.assign(new Error('Servidor indisponível no momento.'),{status:res.status,body:{}});
 }
 if(!res.ok) throw Object.assign(new Error(json.error||'Confira os dados para continuar.'),{status:res.status,body:json});
 return json;
}
// Fila de envios offline (apontamentos e novas datas): o Wi-Fi da oficina cai, o registro não pode se perder.
function browserStorage(){try{const storage=window.localStorage;storage.getItem('pcm.outbox');return storage;}catch{return {getItem:()=>{throw new Error('Armazenamento persistente indisponível');},setItem:()=>{throw new Error('Armazenamento persistente indisponível');}};}}
const outbox=await openOutboxDatabase({storage:browserStorage(),notify:()=>outboxChanged()});
const withOutboxLock=fn=>globalThis.navigator?.locks?.request?navigator.locks.request('pcm.outbox.write',fn):Promise.resolve().then(fn);
window.addEventListener('storage',event=>{if(event.key==='pcm.outbox'||event.key===null)outboxChanged();});
let pendingMap=null, outboxCounts={pending:0,rejected:0,separate:0}, flushing=false;
const pendingFor=id=>{
 if(!data)return null;
 pendingMap??=pendingPatches(data.database_id?outbox.list(data.user,data.database_id):[]);
 return pendingMap.get(id)||null;
};
function outboxChanged(){
 pendingMap=null;
 if(data){
  const pending=data.database_id?outbox.list(data.user,data.database_id).length:0;
  outboxCounts={pending,rejected:data.database_id?outbox.rejected(data.user,data.database_id).length:0,
   separate:outbox.list(data.user).length-pending+outbox.rejected(data.user).length-(data.database_id?outbox.rejected(data.user,data.database_id).length:0)};
 }else outboxCounts={pending:0,rejected:0,separate:0};
 paintOutbox();
}
async function sendWithTimeout(path,body,ms=15000){
 const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),ms);
 try{return await api(path,body,controller.signal);}finally{clearTimeout(timer);}
}
// Envia já; se a rede falhar, guarda neste aparelho com o mesmo identificador (o reenvio não duplica o registro).
async function submit(path,body,label){
 const id=newRequestId(), user=data.user, database=data.database_id;
 const payload={...body,request_id:id,...(database?{database_id:database,queue_user:user}:{})};
 let attempted=payload;
 try{return await withHistoricalReview(async next=>{
  attempted=next;
  try{return await sendWithTimeout(path,next);}
  catch(error){
   if(error.body?.code!=='QUEUE_REDIRECTION_REQUIRED'||next.queue_redirection)throw error;
   const queue_redirection=await confirmQueueRedirection(error);
   attempted={...next,queue_redirection};
   return sendWithTimeout(path,attempted);
  }
 },payload,{approve:can('approve')||can('history_review'),people:data?.config?.resources?.people,confirm:dialogConfirm});}
 catch(error){
  if(!isNetworkFailure(error))throw error;
  if(!await withOutboxLock(()=>outbox.add({id,path,body:attempted,label,queued:new Date().toISOString(),user,database})))
   throw new Error('Sem conexão e não foi possível guardar o envio neste aparelho. Tente novamente quando a rede voltar.');
  outboxChanged();
  return {queued:true};
 }
}
async function flushNow(manual=false){
 if(flushing||!data?.database_id)return;
 const {user,database_id:database}=data;
 flushing=true;
 try{
  if(outbox.refresh)await outbox.refresh();
  outboxChanged();
  if(!outbox.healthy()||!outbox.list(user,database).length)return;
  const result=await withOutboxLock(()=>data?.user===user&&data?.database_id===database?flushOutbox(outbox,user,(path,body)=>sendWithTimeout(path,body),database):{sent:[],rejected:[]});
  outboxChanged();
  if(result.sent.length)await refreshData(true);
  if(result.storageError)note('Falha ao atualizar a fila local. Os registros foram preservados; libere espaço e confira antes de reenviar.');
  else if(result.authRequired)note('Sessão expirada. Entre novamente na mesma conta para sincronizar; os envios continuam guardados.');
  else if(result.rejected.length)note(result.rejected.length+(result.rejected.length===1?' envio guardado não foi aceito':' envios guardados não foram aceitos')+'. Abra os envios pendentes para ver o motivo.');
  else if(result.sent.length)note(result.sent.length+(result.sent.length===1?' envio guardado foi enviado.':' envios guardados foram enviados.'));
  else if(manual&&result.offline)note('Ainda sem conexão com o servidor. Os envios continuam guardados.');
 }finally{flushing=false;}
}
function paintOutbox(){
 const badge=document.querySelector('#outbox-status');
 if(!badge)return;
 const {pending,rejected,separate}=outboxCounts;
 badge.hidden=!pending&&!rejected&&!separate&&outbox.healthy();
 if(!outbox.healthy()){badge.classList.add('is-rejected');badge.textContent='Fila local precisa de atenção';return;}
 badge.classList.toggle('is-rejected',Boolean(rejected||separate));
 badge.textContent=[pending?pluralize(pending,'envio pendente','envios pendentes'):'',
  rejected?pluralize(rejected,'envio recusado','envios recusados'):'',
  separate?pluralize(separate,'envio para conferir','envios para conferir'):''].filter(Boolean).join(' · ');
}
async function reconcileRecovery(input){
 const file=input.files?.[0],account=data.user,database=data.database_id;
 if(!file)return;
 const host=dialog.querySelector('[data-recovery-result]');
 try{
  if(file.size>16*1024*1024)throw Error('Arquivo excede 16 MB.');
  const doc=JSON.parse(await file.text());
  if(doc.schema!==2||doc.user!==account||!Array.isArray(doc.pending)||!Array.isArray(doc.rejected))throw Error('Formato ou conta incompatível.');
  const records=[...doc.pending,...doc.rejected].filter(r=>r&&r.user===account&&r.database===database);
  const receipts=new Set();
  for(let i=0;i<records.length;i+=100){
   const batch=records.slice(i,i+100).map(r=>({id:r.id,path:r.path,key:r.body?.activity||r.body?.id}));
   const result=await api('outbox-receipts',{database_id:database,user:account,records:batch});
   for(const r of result.confirmed)receipts.add(JSON.stringify([r.path,r.key,r.id]));
  }
  if(data.user!==account||data.database_id!==database)throw Error('A sessão ou a base mudou.');
  await outbox.refresh();
  if(!outbox.healthy())throw Error('A fila local está indisponível.');
  const pending=new Set(outbox.list(account,database).map(r=>r.id));
  const rejected=new Set(outbox.rejected(account,database).map(r=>r.id));
  const results=[];
  for(const row of records){
   const key=row.body?.activity||row.body?.id;
   const confirmed=receipts.has(JSON.stringify([row.path,key,row.id]));
   const status=confirmed?'Confirmado pelo servidor':pending.has(row.id)?'Pendente neste aparelho':rejected.has(row.id)?'Recusado neste aparelho':'Conferir histórico da atividade';
   results.push(`<tr><td>${esc(key||'—')}</td><td>${esc(row.id||'—')}</td><td>${status}</td><td>${outboxActivityLink(row)}</td></tr>`);
  }
  host.innerHTML=results.length?`<div class="table-wrap"><table><thead><tr><th>Atividade</th><th>Envio</th><th>Situação</th><th>Consulta</th></tr></thead><tbody>${results.join('')}</tbody></table></div>`:'Nenhum registro desta conta e base.';
 }catch(e){host.textContent=e.message;}finally{input.value='';}
}
let outboxSearch='';
function outboxActivityLink(item){
 const id=item.body?.activity||item.body?.id;
 return canView('actions')&&item.database===data.database_id&&data.tasks.some(task=>task.id===id)?
  btn('Consultar atividade','actual','list','secondary',`data-id="${esc(id)}"`):'';
}
function filterOutbox(){
 const search=outboxSearch.trim().toLocaleLowerCase('pt-BR');
 for(const group of dialog.querySelectorAll('[data-outbox-group]')){
  const items=[...group.querySelectorAll('[data-outbox-search]')];
  for(const item of items)item.hidden=!item.dataset.outboxSearch.toLocaleLowerCase('pt-BR').includes(search);
  const visible=items.filter(item=>!item.hidden).length;
  group.querySelector('[data-outbox-count]').textContent=visible===items.length?String(visible):visible+' de '+items.length;
  group.querySelector('[data-outbox-empty]').hidden=Boolean(visible);
 }
}
function openOutbox(){
 const pending=data.database_id?outbox.list(data.user,data.database_id):[];
 const rejected=data.database_id?outbox.rejected(data.user,data.database_id):[];
 const separate=[...outbox.list(data.user),...outbox.rejected(data.user)].filter(item=>!data.database_id||item.database!==data.database_id);
 const legacyDetails=item=>{
  const body=item.body||{};
  const facts=item.path==='commitment'?
   [body.activity,body.promised_end&&'Data prometida: '+date(body.promised_end),body.reason,body.note]:
   [body.id,body.status,Number.isFinite(Number(body.pct))&&body.pct!==''&&body.pct!=null?'Avanço: '+fmt(Number(body.pct))+'%':'',
    body.actual_start&&'Início: '+recordedDateTime(body.actual_start),
    body.actual_end&&'Fim: '+recordedDateTime(body.actual_end),body.notes];
  return facts.filter(Boolean).map(value=>'<small>'+esc(value)+'</small>').join('');
 };
 const line=(item,extra='',link=false)=>`<li class="outbox-item" data-outbox-search="${esc([item.label,item.body?.activity,item.body?.id,item.id].filter(Boolean).join(' '))}"><div><strong>${esc(item.label||'Envio')}</strong>${extra}
  <details><summary>Dados do envio</summary><small>Guardado em ${dateTime(item.queued)}</small><small>Envio ${esc(item.id)}</small>${legacyDetails(item)}</details></div>
  <div class="actions">${link?outboxActivityLink(item):''}
  ${btn('Descartar','outbox-dismiss','trash','secondary',`data-id="${esc(item.id)}" aria-label="Descartar ${esc(item.label||'envio')}"`)}</div></li>`;
 const group=(title,rows,content,actions='')=>rows.length?`<section data-outbox-group><h3>${title} · <span data-outbox-count>${rows.length}</span></h3>
  <ul class="outbox-list">${rows.map(content).join('')}</ul><p class="empty" data-outbox-empty hidden>Nenhum envio coincide com a busca.</p>${actions}</section>`:'';
 const any=pending.length||rejected.length||separate.length;
 pageDetail('Envios guardados neste aparelho',`${outbox.healthy()?'':'<p class="red">Fila local inválida. Preserve os dados do navegador e solicite suporte.</p>'}
  ${any?input('Buscar por atividade ou envio','outbox-search',outboxSearch,'search','id="outbox-search"'):'<p class="panel-copy">Nenhum envio pendente ou recusado neste aparelho.</p>'}
  <details><summary>O que fazer com um envio guardado?</summary><ul>
   <li><b>Sem conexão.</b> Os envios desta conta e base seguem em ordem quando a conexão voltar.</li>
   <li><b>Envio recusado.</b> Leia o motivo e confira a atividade antes de registrar novamente.</li>
   <li><b>Banco restaurado.</b> Confira o histórico ou exporte o registro antes de registrar novamente na base ativa.</li>
  </ul><a href="/mobile-check" target="_blank" rel="noopener">Diagnosticar a conexão</a></details>
  ${can('edit')?`<details><summary>Conferir arquivo de recuperação</summary><label>Arquivo da conta atual <input id="pcm-reconcile" type="file" accept=".json,application/json"></label><p>Consulta por base e identificador. O histórico do servidor identifica os envios confirmados.</p><div data-recovery-result role="status"></div></details>`:''}
  ${any?`<div class="actions">${btn('Exportar registros para recuperação','outbox-export','download','secondary')}</div><p class="panel-copy">O arquivo contém dados operacionais desta conta. Guarde em local protegido. Não será importado automaticamente.</p>`:''}
  ${group('Aguardando conexão ou revisão',pending,item=>line(item,item.review?btn('Revisar alteração de datas','outbox-review','edit','secondary',`data-id="${esc(item.id)}"`):''),
   '<div class="actions">'+btn('Enviar agora','outbox-flush','upload','primary')+'</div>')}
  ${group('Recusados pelo servidor',rejected,item=>line(item,`<small class="red">${esc(item.message)}</small>`,true))}
  ${group('Envios para conferir',separate,item=>line(item,item.database?
   '<small>Envio de outra base ou de antes da restauração. Confira o registro na base ativa.</small>':
   '<small>Envio antigo sem base identificada. Confira a atividade na base correta.</small>'))}`);
 dialog.querySelector('#pcm-reconcile')?.addEventListener('change',event=>void reconcileRecovery(event.target));
 dialog.querySelector('#outbox-search')?.addEventListener('input',event=>{outboxSearch=event.target.value;filterOutbox();});
 filterOutbox();
}
async function discardOutbox(id){
 const pending=outbox.list(data.user).find(item=>item.id===id);
 const rejected=outbox.rejected(data.user).find(item=>item.id===id);
 const item=pending||rejected;
 if(!item)return;
 const state=item.database!==data.database_id?'Envio para conferir':rejected?'Recusado pelo servidor':'Guardado, aguardando conexão ou revisão';
 const confirmed=await dialogConfirm([
  item.label||'Envio '+item.id,state,'Guardado em '+dateTime(item.queued),
  'O descarte remove a cópia guardada neste aparelho. Volte para exportar ou conferir antes de descartar.'
 ].join('\n'),'Descartar envio guardado?');
 if(!confirmed)return;
 if(!await withOutboxLock(()=>outbox.dismiss(id))){note('Não foi possível descartar o envio.');return;}
 outboxChanged();openOutbox();note('Envio retirado deste aparelho.');
}
async function reviewOutbox(id){
 const item=outbox.list(data.user,data.database_id).find(entry=>entry.id===id);
 if(!item?.review)return;
 const confirm=async()=>{
  try{
   await sendWithTimeout(item.path,{...item.body,request_id:id,database_id:item.database,queue_user:item.user,confirmed:true,date_token:item.review.date_review.token});
  }catch(e){
   if(!e.body?.date_review)throw e;
   if(!await withOutboxLock(()=>outbox.patch(id,{review:e.body})))throw new Error('Não foi possível atualizar a revisão guardada.');return reviewOutbox(id);
  }
  if(!await withOutboxLock(()=>outbox.acknowledge(item)))throw new Error('Servidor confirmou, mas a fila local não pôde ser atualizada. Não descarte o registro; tente sincronizar novamente.');
  outboxChanged();dialog.close();await load();await flushNow();
 };
 confirmBox('Revisar alteração guardada',dateConfirmationText(item.review,recordedDateTime),'Confirmar alteração',confirm);
}
async function requestState(signal,conditional=false){
 const timing=browserPerformance.start('state','state',{mode:performanceMode()});let ok=false,status=null;
 try{
 const headers={'X-PCM-Delta':'1'};
 if(conditional&&deltaRaw&&deltaTag)headers['X-PCM-State-Base']=deltaTag;
 else if(conditional&&stateTag)headers['If-None-Match']=stateTag;
 const response=await fetch('/api/state',{signal,headers});
 status=response.status;
 if(response.status===304){ok=true;return null;}
 const payload=await jsonResponse(response);ok=true;
 if(payload.pcm_delta===1){
  if(payload.state){deltaRaw=payload.state;deltaTag=payload.tag;}
  else if(deltaRaw&&payload.base===deltaTag){
   if(!Object.keys(payload.changes).length&&!payload.removed.length){deltaTag=payload.tag;return null;}
   deltaRaw={...deltaRaw,...payload.changes};for(const key of payload.removed)delete deltaRaw[key];deltaTag=payload.tag;
  }else{deltaRaw=null;deltaTag='';return requestState(signal,false);}
  return {state:sortState(structuredClone(deltaRaw)),tag:''};
 }
 deltaRaw=null;deltaTag='';return {state:sortState(payload),tag:response.headers.get('ETag')||''};
 }finally{browserPerformance.finish(timing,{ok,status});}
}
function note(message){toast.textContent=message;toast.classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>toast.classList.remove('visible'),4100);}
function effectiveLayout(){
 // A cor principal antiga (Cadastros → Identidade) continua valendo até o Administrador escolher outra em Layout.
 const layout=structuredClone(data.layout);
 const legacy=data.config.accent;
 if(layout.colors.accent==='auto'&&/^#[0-9a-f]{6}$/i.test(legacy)&&legacy.toLowerCase()!=='#155a43')layout.colors.accent=legacy.toLowerCase();
 return layout;
}
async function load(officeView,signal){
 const timing=browserPerformance.start('load','initial',{mode:performanceMode()});let ok=false;
 try{
 const result=await requestState(signal);
 data=result.state;stateTag=result.tag;if(tvMode){const old=tvMode.preferences;tvMode.preferences=tvPrefs();if(old.autoplay!==tvMode.preferences.autoplay)tvMode.playing=tvMode.preferences.autoplay;}cache.clear();setClassLooks(data.config?.office_looks?.classes);
 outboxChanged();
 if(simulation.id&&!data.draft_id)simulation={};
 syncState={at:new Date(),error:false};syncDue=Date.now()+refreshMs();
 const effective=effectiveLayout();
 const userTheme=preferences(data).theme;if(!tvMode){theme=userTheme==='light'?'light':'dark';document.documentElement.dataset.theme=theme;}
 applyLayout(effective);rememberLayout(effective);
 document.documentElement.style.removeProperty('--accent');
 document.title=projectName+' | '+projectUnit;
 render(officeView);
 void flushNow();ok=true;
 }finally{browserPerformance.finish(timing,{ok});}
}
// Telas de acesso (12.6): entrar, recuperar acesso de administrador, parear TV, instalação sem contas e troca obrigatória.
let accessInfo={setup:'ready',environment:'producao'};
function accessShell(title,lead,body,foot=''){
 const env=accessInfo.environment&&accessInfo.environment!=='producao'?`<p class="env-badge" role="note">${esc(accessInfo.environment==='homologacao'?'Homologação — cópia de teste':accessInfo.environment)}</p>`:'';
 return `<main class="login">
  <section class="login-info" aria-labelledby="product-title">
   <div class="login-identity">
    <div class="login-mark">${companyLogo}</div>
    <p class="login-module">${projectUnit}</p>
    <h1 id="product-title">PCM<span>Planejamento e Controle da Manutenção</span></h1>
   </div>
  </section>
  <section class="login-form" aria-labelledby="login-title">
   <div class="login-panel">
    ${env}
    <div class="login-heading"><h2 id="login-title">${title}</h2><p>${lead}</p></div>
    ${body}
    ${foot?`<nav class="login-links" aria-label="Outras formas de acesso">${foot}</nav>`:''}
   </div>
  </section>
 </main>`;
}
const accessLink=(view,label)=>`<button type="button" class="link-button" data-action="access-view" data-id="${view}">${label}</button>`;
let accessUsername='';
const loginUserField=(id='login-user')=>`<div class="login-field">
      <label for="${id}">Usuário</label>
      <div class="login-control">${icon('user')}<input id="${id}" name="user" value="${esc(accessUsername)}" autocomplete="username" autocapitalize="none" autocorrect="off" spellcheck="false" maxlength="80" required></div>
     </div>`;
const passwordField=(id,name,label,auto)=>`<div class="login-field">
      <label for="${id}">${label}</label>
      <div class="login-control">${icon('lock')}<input id="${id}" name="${name}" type="password" autocomplete="${auto}" maxlength="256" ${auto==='new-password'?'minlength="12"':''} required data-caps="1"><button type="button" class="password-toggle" data-action="password" data-id="${id}" aria-label="Mostrar senha" aria-controls="${id}">${icon('eye')}</button></div>
      <small class="caps-warning" hidden>Caps Lock ativado</small>
     </div>`;
function login(view='login',{status='',focus=true}={}){
 const lastUser=root.querySelector('#login-user,#recover-user');
 if(lastUser)accessUsername=lastUser.value;
 document.title='Entrar | '+projectName;
 if(accessInfo.setup==='no_accounts'||accessInfo.setup==='no_admin'){
  root.innerHTML=accessShell('Configuração pendente',accessInfo.setup==='no_accounts'?'Este banco ainda não tem nenhuma conta.':'Nenhum administrador ativo neste banco.',
   `<ol class="setup-steps"><li>No computador servidor, abra o <strong>PCM Server</strong>.</li><li>Vá em <strong>Acesso e rede → Contas de administrador</strong>.</li><li>Crie o administrador e guarde os códigos de recuperação.</li></ol>
    <details class="hint"><summary>Alternativa para TI</summary><p>No servidor, rode <code>py -3 app.py admin --name SEU.LOGIN --db CAMINHO_DO_BANCO</code>.</p></details>
    <button class="primary login-submit" type="button" data-action="reload-data">Já criei, entrar ${icon('arrow')}</button>`);
  return;
 }
 if(view==='recover'){
  root.innerHTML=accessShell('Recuperar acesso','Para administradores: use um dos códigos de recuperação gerados na criação da conta.',
   `<form id="recover-form">
    <div class="login-fields">${loginUserField('recover-user')}
     <div class="login-field"><label for="recover-code">Código de recuperação</label><div class="login-control">${icon('key')}<input id="recover-code" name="code" autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" maxlength="40" placeholder="XXXX-XXXX-XXXX" required></div></div>
     ${passwordField('recover-new','new_password','Nova senha (12+ caracteres)','new-password')}
     ${passwordField('recover-repeat','repeat_password','Repita a nova senha','new-password')}
    </div>
    <p class="notice" role="alert"></p>
    <button class="primary login-submit" type="submit">Redefinir senha ${icon('arrow')}</button>
   </form>
   <p class="hint">Não é administrador? Peça ao administrador uma <strong>senha temporária</strong>. Sem códigos? No computador servidor, use o PCM Server → Contas de administrador.</p>`,
   accessLink('login','Voltar para entrar'));
  if(focus)root.querySelector(accessUsername?'#recover-code':'#recover-user')?.focus();
  return;
 }
 if(view==='pair'){
  root.innerHTML=accessShell('Parear esta TV','Digite o código de 6 dígitos gerado em Administração → Dispositivos e TVs. A TV entra sem senha e pode ser desconectada a qualquer momento.',
   `<form id="pair-form">
    <div class="login-fields"><div class="login-field"><label for="pair-code">Código de pareamento</label><div class="login-control">${icon('tv')}<input id="pair-code" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="7" aria-describedby="pair-format" required></div><small id="pair-format">Use os seis dígitos, com ou sem o espaço central.</small></div></div>
    <p class="notice" role="alert"></p>
    <button class="primary login-submit" type="submit">Parear ${icon('arrow')}</button>
   </form>`,accessLink('login','Entrar com usuário e senha'));
  if(focus)root.querySelector('#pair-code')?.focus();
  return;
 }
 root.innerHTML=accessShell('Entrar no sistema','Acesse sua área de trabalho.',
  `${status?`<p class="hint" role="status">${esc(status)}</p>`:''}<form id="login">
    <div class="login-fields">
     ${loginUserField()}
     ${passwordField('login-password','password','Senha','current-password')}
    </div>
    <p class="notice" role="alert"></p>
    <button class="primary login-submit" type="submit">Entrar ${icon('arrow')}</button>
   </form>`,
  accessLink('forgot','Esqueci minha senha')+accessLink('pair','Parear uma TV')+
   '<a class="link-button" href="/mobile-check">Diagnosticar conexão</a>');
 if(focus)root.querySelector(accessUsername?'#login-password':'#login-user')?.focus();
}
function forgotPassword(){
 dialog.className='';
 dialog.innerHTML=`<div class="modal forgot-modal"><h2 id="dialog-title">Esqueci minha senha</h2><div class="forgot-options">
   <section><h3>Conta comum da oficina</h3><p>Peça ao administrador uma <strong>senha temporária</strong> (Administração → Usuários). Ela vale 24 horas e você escolhe a sua no primeiro acesso.</p></section>
   <section><h3>Conta de administrador</h3><p>Use um dos <strong>códigos de recuperação</strong> guardados na criação da conta.</p>${btn('Usar código de recuperação','access-view','key','primary','data-id="recover"')}<p>Sem um código, redefina a senha no servidor em PCM Server → Acesso e rede → <strong>Contas de administrador</strong>.</p></section>
  </div><div class="actions">${btn('Fechar','close','check','secondary')}</div></div>`;
 dialog.showModal();
}
function forcePasswordChange(){
 root.innerHTML=accessShell('Defina sua senha','Você entrou com uma senha temporária. Escolha uma senha pessoal para continuar.',
  `<form id="force-password">
    <div class="login-fields">
     ${passwordField('force-current','current_password','Senha temporária','current-password')}
     ${passwordField('force-new','new_password','Nova senha (12+ caracteres)','new-password')}
     ${passwordField('force-repeat','repeat_password','Repita a nova senha','new-password')}
    </div>
    <p class="notice" role="alert"></p>
    <button class="primary login-submit" type="submit">Salvar e entrar ${icon('arrow')}</button>
   </form>`,btn('Sair','logout','exit','link-button'));
}
async function busyForm(form,label,work){
 if(!form||form.getAttribute('aria-busy')==='true')return;
 const submit=form.querySelector('.login-submit'),notice=form.querySelector('.notice'),original=submit.innerHTML;
 form.setAttribute('aria-busy','true');submit.disabled=true;submit.textContent=label;notice.textContent='';
 try{await work();}
 catch(error){if(form.isConnected)notice.textContent=error.message;else note(error.message);}
 finally{form.removeAttribute('aria-busy');submit.disabled=false;submit.innerHTML=original;}
}
async function recoverAccess(form,{user,code,new_password,repeat_password}){
 if(!matchingPasswords(form,new_password,repeat_password))return;
 await busyForm(form,'Conferindo…',async()=>{
  const result=await api('recover',{user,code,new_password});
  login('login',{status:`Senha redefinida. Restam ${result.remaining_codes} códigos de recuperação. Entre com a nova senha.`});
 });
}
function fieldError(field,message,relatedField){
 field.setCustomValidity(message);
 const clear=()=>{
  field.setCustomValidity('');
  field.removeEventListener('input',clear);
  relatedField?.removeEventListener('input',clear);
 };
 field.addEventListener('input',clear);
 relatedField?.addEventListener('input',clear);
 field.reportValidity();
}
function matchingPasswords(form,password,repeat){
 if(password===repeat)return true;
 fieldError(form.elements.repeat_password,'Repita exatamente a nova senha.',form.elements.new_password);
 return false;
}
async function pairDevice(form,{code}){
 if(!/^\d{3} ?\d{3}$/.test(code)){fieldError(form.elements.code,'Digite seis dígitos. O espaço central é opcional.');return;}
 await busyForm(form,'Pareando…',async()=>{await api('pair',{code:code.replace(' ','')});await boot();});
}
async function forcedChange(form,{current_password,new_password,repeat_password}){
 if(!matchingPasswords(form,new_password,repeat_password))return;
 await busyForm(form,'Salvando…',async()=>{
  await api('password',{current_password,new_password});
  await showCommitted({message:'Senha definida.',notify:note,close:()=>{
   root.innerHTML=accessShell('Senha definida','Carregando sua área de trabalho…','');
  },refresh:async()=>{await load();await restoreScenario(true);}});
 });
}
function clearSession(){
 if(dialog.open)dialog.close();
 if((tvMode||ganttFullscreen)&&document.fullscreenElement===document.documentElement)void document.exitFullscreen().catch(()=>{});
 tvMode=null;tvPreview=null;tvAck='';tvTab='';resetLayoutEdit();plantEditorReset();
 stopTvLayout?.();stopTvLayout=null;tvFrames=[];
 ganttFullscreen=false;
 sceneStop?.();sceneStop=null;clearTimeout(jobTimer);chartRequest++;cache.clear();
 ganttStop?.();ganttStop=null;ganttLeftDay='';actionFleet=null;
 data=null;simulation={};pageFilters.clear();historyQuery={};historyTokens=[0];historyResult=null;scopeSelection=null;queueFollowupExpanded=null;
 officeWorkspaceView='boxes';officeSearch='';officeBoxFilter='';officeCameraView=undefined;
 accessUsername='';outboxSearch='';monitorPaused=false;securityQuery={};systemMonitorTab='health';mailTestResult='';mailTestAddress='';
 financeSection='lancamentos';
 for(const kind of Object.keys(monitor))monitor[kind]=monitorReading();
 stateTag='';deltaRaw=null;deltaTag='';costRead=null;costComparison=null;costDraft=null;
 planningSelected.clear();
 openCollections.clear();
 selected='';selectedBox='';officeModel=null;mobile=false;mobilePerson='';
 login();
}
async function enter(credentials){
 const form=document.querySelector('#login');
 if(!form||form.getAttribute('aria-busy')==='true')return;
 const submit=form.querySelector('.login-submit');
 const notice=form.querySelector('.notice');
 form.setAttribute('aria-busy','true');
 submit.disabled=true;
 const label=submit.innerHTML;
 submit.textContent='Entrando…';
 notice.textContent='';
 try{
  const result=await api('login',credentials);
  if(result.must_change){forcePasswordChange();return;}
  await load();
  await restoreScenario(true);
 }catch(error){
  if(form.isConnected)notice.textContent=error.message;
  else note(error.message);
 }finally{
  form.removeAttribute('aria-busy');
  submit.disabled=false;
  submit.innerHTML=label;
 }
}
async function restoreScenario(restoreInputs=false){
 if(!planPages.some(canView)||(!can('plan')&&!can('approve')))return;
 simulation=await api('simulation',{action:'status'});
 if(simulation.id&&restoreInputs&&simulation.revision===data.revision&&simulation.parent===(data.baseline?.id??null)){
  const controls=filters('planning');
  controls.planMode=simulation.allow_late?'extend':'strict';
  controls.boxPriority=simulation.prioritize_box_release?'release':'standard';
  if(!simulation.execution_mark)scopeSelection=simulation.ids?new Set(simulation.ids):null;
 }
 if(['planning','summary','resources'].includes(page()))render();
 poll();
}
async function boot(){
 const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),30000);
 let step='Verificando sessão';
 try{
  const s=await api('session',undefined,controller.signal);
  accessInfo={setup:s.setup||'ready',environment:s.environment||'producao'};
  if(s.user&&s.must_change)forcePasswordChange();
  else if(s.user){step='Carregando dados';await load(undefined,controller.signal);await restoreScenario(true);}else login(new URLSearchParams(location.search).has('parear')?'pair':'login');
 }catch(e){
  console.error(e);
  const detail=e.name==='AbortError'?'Tempo limite de 30 segundos atingido.':e.message;
  root.innerHTML=`<main class="boot-error" role="alert"><h1>Não foi possível carregar o sistema</h1><p>${esc(step)}: ${esc(detail)}</p><p>Confira o servidor e a conexão HTTPS. Nenhum dado foi apagado.</p>${btn('Tentar de novo','reload-data','restore','primary')}</main>`;
 }finally{clearTimeout(timer);}
}
function btn(label,action,i,cls='',extra=''){
 const command=!cls||/(^|\s)(primary|secondary|danger)(\s|$)/.test(cls);
 return `<button type="button" class="${command?'btn ':''}${cls}" data-action="${action}" ${extra}>${i?icon(i):''}<span>${esc(label)}</span></button>`;
}
let hintCounter=0;
// A dica fica fora do nome acessível do campo e é lida por aria-describedby.
function hintFor(hint){const id='hint-'+(++hintCounter);return [id,hint?`<small class="hint" id="${id}">${hint}</small>`:''];}
function input(label,name,value='',type='text',extra='',hint=''){const [id,note]=hintFor(hint);return `<label>${label}<input aria-label="${esc(label)}" name="${name}" type="${type}" value="${esc(value)}" ${hint?`aria-describedby="${id}"`:''} ${extra}>${note}</label>`;}
function select(label,name,options,value='',all=null){return `<label>${label}<select aria-label="${esc(label)}" name="${name}">${all?'<option value="">'+all+'</option>':''}${options.map(o=>{const [id,caption]=Array.isArray(o)?o:[o,o];return `<option value="${esc(id)}" ${id===value?'selected':''}>${esc(caption)}</option>`;}).join('')}</select></label>`;}
function area(label,name,value='',hint=''){const [id,note]=hintFor(hint);return `<label class="wide">${label}<textarea aria-label="${esc(label)}" name="${name}" ${hint?`aria-describedby="${id}"`:''}>${esc(value)}</textarea>${note}</label>`;}
function table(headers,rows,empty='Nenhum registro encontrado para os filtros selecionados.'){return rows.length?`<div class="table-wrap"><table><thead><tr>${headers.map(h=>'<th scope="col">'+h+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`:`<p class="empty">${empty}</p>`;}
// Sem rolagem horizontal: cada célula recebe o nome da coluna e a tabela que não cabe na largura vira lista de cartões (CSS .is-stacked).
let tablesQueued=false;
function fitTables(){
 tablesQueued=false;
 const phone=matchMedia('(max-width:700px)').matches;
 for(const grid of document.querySelectorAll('.table-wrap table:not([data-labelled])')){
  const heads=[...grid.querySelectorAll(':scope>thead>tr:last-child>th')].map(cell=>cell.textContent.replace(/\s+/g,' ').trim());
  grid.dataset.labelled='1';
  if(!heads.length)continue;
  for(const row of grid.querySelectorAll(':scope>tbody>tr'))[...row.cells].forEach((cell,index)=>{
   if(!cell.dataset.label&&heads[index]&&cell.colSpan===1)cell.dataset.label=heads[index];
  });
 }
 for(const wrap of document.querySelectorAll('.table-wrap')){
  wrap.classList.remove('is-stacked');
  if(wrap.closest('.operational-week-grid,.tv-mode :is(.rel-model-ranking,.rel-model-groups,.cost-tv-report)'))continue;
  if(phone||wrap.scrollWidth>wrap.clientWidth+1)wrap.classList.add('is-stacked');
 }
}
function queueFitTables(){if(!tablesQueued){tablesQueued=true;requestAnimationFrame(fitTables);}}
new MutationObserver(records=>{
 if(records.some(record=>[...record.addedNodes].some(node=>node.nodeType===1)))queueFitTables();
}).observe(document.body,{childList:true,subtree:true});
addEventListener('resize',queueFitTables);
document.addEventListener('toggle',queueFitTables,true);
document.addEventListener('toggle',event=>{
 if(event.target.id==='office-queue-followup'&&event.target.isConnected)queueFollowupExpanded=event.target.open;
},true);
function panel(title,body,aux='',sub=''){const flow=['Fila por box','Permanência nos boxes'].includes(title);return `<section class="panel${flow?' flow-panel':''}"><div class="panel-head"><div><h2>${title}</h2>${sub&&!flow?'<p class="panel-copy">'+sub+'</p>':''}</div>${aux}</div>${body}${flow&&sub&&!tvMode?'<details class="flow-method"><summary>Critérios do painel</summary><p class="panel-copy">'+sub+'</p></details>':''}</section>`;}
// Marca um bloco para o catálogo de Layout (exibir/ocultar, título, largura e ordem por perfil): atributo no primeiro elemento.
const pcmBlock=(id,html)=>String(html).replace(/^(\s*<[a-z][\w-]*)/i,`$1 data-pcm-block="${id}"`);
function chip(v,c='muted'){return `<span class="chip ${c}">${esc(v)}</span>`;}
function badge(v){
 const i=Math.max(0,states.indexOf(v));
 return `<span class="chip ${['muted','blue','green'][i]}"><i class="dot ${statusShapes[i]}"></i>${esc(v)}</span>`;
}
function tvControls(){
 const full=tvMode.expanded||document.fullscreenElement===document.documentElement;
 const route=page(),filterCount=tvFilterCount(route);
 return `<div class="tv-controls" role="group" aria-label="Controles do modo TV">
  ${btn('Tela anterior','tv-prev','arrow','tv-back','title="Voltar para a tela anterior" aria-label="Tela anterior"')}
  ${btn(tvMode.playing?'Pausar':'Retomar','tv-pause',tvMode.playing?'pause':'play','secondary',`aria-pressed="${!tvMode.playing}" aria-label="${tvMode.playing?'Pausar rotação':'Retomar rotação'}" title="${tvMode.playing?'Pausar rotação':'Retomar rotação'}"`)}
  ${btn('Próxima tela','tv-next','arrow','tv-forward','title="Avançar para a próxima tela" aria-label="Próxima tela"')}
  <details class="tv-options">
   <summary data-tv-options-toggle aria-label="Opções do modo TV" title="Opções do modo TV">${icon('more')}<span>Opções</span></summary>
   <div class="tv-options-body">
    ${tvMode.preferences.label?`<strong class="tv-profile-label">${esc(tvMode.preferences.label)}</strong>`:''}
    <div class="tv-options-actions">
     ${btn(full?'Sair da tela cheia':'Tela cheia','tv-fullscreen',full?'collapse':'expand','secondary',`aria-pressed="${full}"`)}
     ${tvFiltersApplicable(route)?btn(filterCount?`Filtros (${filterCount})`:'Filtros','tv-filters','filter','secondary','aria-label="Filtros do modo TV" aria-haspopup="dialog"'):''}
     ${btn('Sair do modo TV','tv-exit','exit','secondary')}
    </div>
    ${tvFilterSummary(route)}
    <div data-tv-jumps-host hidden></div>
    <dl class="tv-options-status"><div><dt>Rotação</dt><dd id="tv-timer" class="tv-timer"></dd></div><div><dt>Intervalo do quadro</dt><dd id="tv-dwell"></dd></div><div><dt>Consulta</dt><dd id="tv-updated" class="tv-updated"></dd></div>
     ${tvLayout()?.clock!==false?'<div><dt>Última atualização</dt><dd id="tv-last-update"></dd></div>':''}
    </dl>
   </div>
  </details>
 </div>`;
}
function nav(){
 const p=page();
 const [baseTitle,baseSub]=p==='office'&&!tvMode?officeHeading():p==='week'&&!tvMode&&canApproved()&&location.hash==='#cronograma-reforma'?['Cronograma aprovado','Referência do planejamento da reforma.']:headings[p];
 const copy=data.layout?.page_texts?.[p==='week'&&!tvMode&&location.hash==='#cronograma-reforma'&&canApproved()?'cronograma-reforma':p]||{};
 document.title=(copy.title||baseTitle)+' | PCM Maity';
 const title=esc(copy.title||baseTitle), sub=esc(copy.description||(p==='planning'?'':baseSub));
 const action=p==='curve'&&canView('actions')&&can('edit')&&data.tasks.length?btn('Apontar atividades','open-actions','edit','primary'):
 p==='finance'&&can('finance')?btn('Cadastrar lançamento','finance','plus','primary'):
 p==='office'&&can('edit')&&plan().some(r=>r.box)?btn('Registrar troca de frota','substitution','swap','primary'):'';
 const navPage=!tvMode&&p==='week'&&location.hash==='#cronograma-reforma'&&canApproved()?'cronograma-reforma':p;
 const permitted=visibleMenus(), activeGroup=permitted.find(([,...links])=>links.some(([id])=>id===navPage))?.[0];
 const modules=permitted.map(([name,...links])=>[name,...visibleRoutes(links,navPage,data.layout?.optional_modules)]).filter(([, ...links])=>links.length), current=modules.find(([name])=>name===activeGroup)||modules[0]||[''];
 const moduleIcons={'Visão geral':'home','Programação':'calendar','Indicadores':'trend','Desempenho':'trend','Financeiro':'cost','Operação':'workshop','Planejamento':'plan','Administração':'config'};
 const moduleNav=tvMode?'':`<nav class="top-modules" aria-label="Módulos">${modules.map(([group,...links])=>{
     const active=group===current[0], target=active&&links.some(([id])=>id===navPage)?navPage:links[0][0];
     return `<a href="#${target}" class="module-link" ${active?'aria-current="true"':''}>${icon(moduleIcons[group]||'home')}<span>${group}</span></a>`;}).join('')}</nav>`;
 const pageLink=([id,name,i])=>`<a href="#${id}" ${id===navPage?'aria-current="page"':''}>${icon(i)}<span>${name}</span></a>`;
 const sideLink=([id,name,i])=>`<a href="#${id}" title="${name}" aria-label="${name}" ${id===navPage?'aria-current="page"':''}>${icon(i)}<span class="side-label">${name}</span></a>`;
 const pageBar=tvMode?'':`<nav class="pagebar" aria-label="Páginas de ${esc(current[0])}">${navigationLinks(visibleRoutes(current.slice(1),navPage,data.layout?.optional_modules),navPage,pageLink)}</nav>`;
 return `<div id="shell" class="${tvMode?'tv-mode'+(tvMode.expanded?' tv-expanded':'')+(tvMode.preferences.contrast?' tv-high-contrast':'')+(tvMode.preferences.compactHeader?' tv-compact-header':''):''}">
  <aside id="navigation" class="sidebar ${mobile?'open':''}">
   <div class="brand"><span class="brandmark">${companyLogo}</span><span class="side-label">
    <strong>PCM</strong><span class="brand-name">Planejamento e Controle da Manutenção</span><small>${projectUnit}</small></span></div>
   <nav class="side-pages" aria-label="Navegação principal">${modules.map(([group,...links])=>
    `<div class="nav-group">${group}</div>${navigationLinks(visibleRoutes(links.filter(([id])=>canView(id)),navPage,data.layout?.optional_modules),navPage,sideLink)}`).join('')}</nav>
   <div class="side-foot">${availableTvPages().length?btn('Modo TV','menu-tv-start','tv','side-phone-only'):''}${btn('Minhas preferências','menu-personal-settings','palette','side-phone-only')}${btn(theme==='dark'?'Tema claro':'Tema escuro','menu-theme',theme==='dark'?'sun':'moon','side-phone-only')}${btn('Alterar minha senha','change-password','lock','','aria-label="Alterar minha senha"')}${btn('Sair','logout','exit','','aria-label="Sair"')}</div>
  </aside>
  <div class="workspace" data-page="${p}">
   <header class="top">
    <div class="top-left">${tvMode?'':`<button type="button" data-action="menu" aria-controls="navigation" aria-expanded="${mobile}" aria-label="Alternar menu">${icon('menu')}</button>`}
     ${tvMode?`<span class="tv-company">${companyLogo}</span><div class="tv-screen-label"><span id="tv-position" class="tv-position" role="status">${esc(TV_SECTIONS[tvMode.section]?.title||baseTitle)}</span><span id="tv-data-alert" class="tv-data-alert" role="status"></span></div>`:
     `<a class="top-brand" href="#${homePage()}" aria-label="PCM Maity, ir para a tela inicial">
      <span class="brandmark">${companyLogo}</span><span><strong>PCM Maity</strong><small>Safra ${esc(data.config.season)} · ${projectUnit}</small></span></a>`}</div>
    ${moduleNav}
    ${tvMode?tvControls():`<div class="top-right">
     ${canView('actions')?`<a class="pcm-mobile-link" href="${mobileEntry?'/':'/mobile#actions'}" title="${mobileEntry?'PCM Web':'PCM Mobile'}" aria-label="${mobileEntry?'PCM Web':'PCM Mobile'}">${icon(mobileEntry?'home':'mobile')}<span>${mobileEntry?'PCM Web':'PCM Mobile'}</span></a>`:''}
     ${canView('actions')?btn('Buscar','global-search','search','secondary top-labelled','aria-label="Pesquisa global"'):''}
     ${availableTvPages().length?btn('Modo TV','tv-start','tv','secondary top-labelled','aria-label="Modo TV"'):''}
     <details class="account-menu">
      <summary class="profile-btn" title="Menu da conta · login ${esc(data.user)}" aria-label="Menu da conta. Conta atual: ${esc(userName(data.user))}">
       <span class="avatar" aria-hidden="true">${esc(userInitials(userName(data.user)))}</span><span class="top-user">${esc(userName(data.user))}</span>${icon('chevron')}</summary>
      <div class="account-menu-list" role="menu">
       <p class="account-menu-who"><strong>${esc(userName(data.user))}</strong><small>login ${esc(data.user)}</small></p>
       ${can('edit')?btn('Envios e recuperação','outbox','download'):''}
       ${btn('Meu nome de exibição','profile','user')}
       ${btn('Minhas preferências','personal-settings','palette')}
       <button type="button" data-action="theme" aria-label="${theme==='dark'?'Usar tema claro':'Usar tema escuro'}">${icon(theme==='dark'?'sun':'moon')}<span>${theme==='dark'?'Tema claro':'Tema escuro'}</span></button>
       ${btn('Alterar minha senha','change-password','lock')}
       ${isAdmin()?btn('Meus códigos de recuperação','my-recovery-codes','key'):''}
       ${btn('Sair','logout','exit','danger-item')}
      </div>
     </details></div>`}
   </header>
   ${pageBar}
   ${!tvMode?`<nav class="personal-shortcuts" aria-label="Favoritos">${(Array.isArray(preferences(data).favorites)?preferences(data).favorites:[]).filter(id=>canView(id)&&menus.flatMap(g=>g.slice(1)).some(x=>x[0]===id)).map(id=>`<a href="#${esc(id)}">${esc(menus.flatMap(g=>g.slice(1)).find(x=>x[0]===id)[1])}</a>`).join('')}</nav>`:''}
   <main>
    <div class="page-head"><div class="head-copy"><h1>${title}</h1>${sub?`<p>${sub}</p>`:''}</div>
     <div class="actions"><div class="data-sync"><span id="data-sync-status"></span><button type="button" id="outbox-status" class="outbox-status" data-action="outbox" hidden></button><progress id="data-sync-progress" max="${refreshMs()/1000}" value="0" aria-label="Progresso até a próxima atualização dos dados"></progress></div>${canUse('print')?btn('','print','printer','secondary icon-only','title="Imprimir aba" aria-label="Imprimir aba"'):''}${isAdmin()&&!tvMode&&pageEditor.editable(contentPage())?btn('','page-edit','palette','secondary icon-only',`title="Personalizar esta tela: exibir, ocultar, renomear e ordenar blocos por perfil" aria-label="Personalizar esta tela" aria-pressed="${pageEditor.active()}"`):''}${action}</div></div>
    <p class="print-meta">${esc(projectName)} · ${esc(data.config.organization||projectUnit)} · Safra ${esc(data.config.season)} · ${date(data.today)}</p>
    <p class="print-context" id="print-context"></p>
    <div id="content"></div>
   </main>
   ${!tvMode?phoneTabs():''}
  </div>
 </div>`;
}
// Celular (12.6): barra inferior com os destinos do dia a dia, ao alcance do polegar. Só aparece em telas estreitas.
function phoneTabs(){
 const tabs=visibleRoutes([['actions','Frotas','truck'],['week','Agenda','calendar'],['office','Oficina','box'],['executive','Resumo','home']].filter(([id])=>canView(id)),'',data.layout?.optional_modules);
 if(tabs.length<2)return '';
 const here=page();
 return `<nav class="phone-tabs no-print" aria-label="Atalhos do celular">${tabs.map(([id,label,i])=>`<a href="#${id}" ${here===id?'aria-current="page"':''}>${icon(i)}<span>${label}</span></a>`).join('')}
  <button type="button" data-action="menu" aria-label="Todas as telas">${icon('menu')}<span>Mais</span></button></nav>`;
}
function scopeNotice(){
 const scope=data.scope;
 if(!scope||tvMode)return '';
 const parts=scopeKinds.filter(([key])=>scope[key]?.length).map(([key,,one,many])=>{
  const names=scope[key];
  return (names.length===1?one:many)+' '+names.slice(0,8).join(', ')+(names.length>8?' e mais '+(names.length-8):'');
 });
 return `<p class="scope-notice" role="note">${icon('lock')}<span><b>Acesso restrito.</b> Você vê e altera somente ${esc(parts.join(' · '))}.</span></p>`;
}
let stopPageContent;
const lastShell={html:'',element:null};
function render(officeView){
 stopPageContent?.();stopPageContent=null;
 if(!data)return;
 const timing=browserPerformance.start('render',page(),{mode:performanceMode()});let ok=false;
 try{
 if(tvMode){
  const playlist=tvPlaylist();
  if(!playlist.length){
   tvMode=null;
   if(document.fullscreenElement===document.documentElement)void document.exitFullscreen().catch(()=>{});
  }else if(!playlist.includes(tvMode.section)||TV_SECTIONS[tvMode.section].route!==page()){
   tvMode.section=playlist.find(id=>TV_SECTIONS[id].route===page())||playlist[0];
   window.history.replaceState(null,'','#'+TV_SECTIONS[tvMode.section].route);
   tvMode.fresh=true;
  }
 }
 const currentLayout=effectiveLayout();
 applyLayout(tvPreview?.layout||(page()==='layout'?(layoutDraft||currentLayout):tvMode?currentLayout:personalLayout(data,currentLayout)));
 resizePhysicalChart=null;
 resizeTvCostChart?.disconnect();resizeTvCostChart=null;
 endPlanningDrag();
 if(location.hash==='#security'&&!tvMode&&canView('security'))systemMonitorTab='access';
 // Endereços antigos viram o da página atual; as duas abas da Programação mantêm o próprio endereço, porque é ele que
 // escolhe a aba (antes "#cronograma-reforma" era reescrito para "#week" e o cronograma detalhado nunca abria).
 if(location.hash&&location.hash.slice(1)!==page()&&!(page()==='settings'&&location.hash.startsWith('#settings/'))&&!(page()==='week'&&WEEK_AREAS.has(location.hash.slice(1))&&(location.hash!=='#cronograma-reforma'||canApproved())))
  window.history.replaceState(null,'','#'+page());
 const prevContent=root.querySelector('#content');
 const tvDeckFocused=tvMode&&prevContent?.classList.contains('tv-deck')&&prevContent.contains(document.activeElement);
 const tvQueueFocused=tvDeckFocused&&document.activeElement.matches('[data-action="tv-plant-queue-toggle"]');
 const tvControlFocused=tvMode&&document.activeElement?.closest('.tv-controls')?document.activeElement:null;
 const tvOptionsWereOpen=tvMode&&Boolean(root.querySelector('.tv-options[open]'));
 const officeFocused=page()==='office'&&!tvMode?captureOfficeFocus(prevContent):null;
 const agendaScroll=page()==='week'&&!tvMode?captureAgendaScroll(prevContent?.querySelector('#routine-view')):null;
 const officeFolds=page()==='office'&&!tvMode&&prevContent?.querySelector('#office-digital-inspector')?{id:selectedBox+'|'+selected,open:[...prevContent.querySelectorAll('.office-inspector-fold')].map(d=>d.open)}:null;
 const prevFleet=prevContent?.querySelector('[data-box-time-detail]')?.dataset.boxTimeDetail;
 const prevFolds=prevFleet&&actionFleet?.fleet===prevFleet?{box:!!prevContent.querySelector('.operation-fold[open]'),history:!!prevContent.querySelector('.fleet-history-events[open]')}:null;
 const openCompleted=new Set(page()==='completed'&&root.querySelector('[data-page="completed"]')?[...root.querySelectorAll('.completion-history[open]')].map(el=>el.closest('[data-completed-fleet]')?.dataset.completedFleet):[]);
 const keepFrame=tvMode&&!tvMode.fresh&&tvMode.route===page()?frameAt(tvFrames,tvDeck()?.scrollTop||0):null;
 const scrollKey=el=>[el.closest('.tv-slide')?.dataset.title,el.closest('[data-box]')?.dataset.box,el.dataset.tvBoxColumn|| (el.classList.contains('queue-tickets')?'tickets':el.classList.contains('tv-occupancy-grid')?'occupancy':el.classList.contains('movement-tv-list')?'flow':el.classList.contains('office-board')?'office':'queue')].join('|');
 const scrollSelector='.tv-queue-grid,.tv-occupancy-grid,.queue-tickets,.movement-tv-list,.tv-scroll-slide>.office-board,[data-tv-box-column]';
 const savedScroll=new Map(keepFrame?[...root.querySelectorAll(scrollSelector)].map(el=>[scrollKey(el),el.scrollTop]):[]);
 stopTvLayout?.();stopTvLayout=null;tvFrames=[];
 if(tvMode){tvMode.fresh=false;tvMode.route=page();}
 if(ganttFullscreen&&(page()!=='gantt'||tvMode)){
  ganttFullscreen=false;
  if(document.fullscreenElement===document.documentElement)void document.exitFullscreen().catch(()=>{});
 }
 sceneStop?.();sceneStop=null;
 ganttStop?.();ganttStop=null;
 officeProgress=null;
 initializeFilters(page());
 // Menu, abas e cabeçalho só são recriados quando mudam: a atualização automática troca apenas o conteúdo da página,
 // preservando foco, rolagem do menu e o estado de sincronização. O #content é sempre um elemento novo (sem ouvintes
 // nem classes da tela anterior). O Modo TV recria tudo e recompõe a navegação de cada conjunto de quadros.
 const shellHtml=nav();
 if(!tvMode&&shellHtml===lastShell.html&&lastShell.element?.isConnected){
  const fresh=document.createElement('div');fresh.id='content';root.querySelector('#content').replaceWith(fresh);
 }else{root.innerHTML=shellHtml;lastShell.html=tvMode?'':shellHtml;lastShell.element=root.querySelector('#shell');}
 const content=document.querySelector('#content');
 const fn={executive:executivePage,actions:actionsPage,completed:completedPage,planning,summary:planningSummary,'plano-aprovado':approvedPlan,week,gantt,curve,office,costs:costsPage,reliability:reliabilityPage,resources,finance,settings,layout:layoutScreen,plant:plantScreen,history,performance:performancePage,security:securityPage}[page()];
 try{content.innerHTML=scopeNotice()+fn();}
 catch(error){
  // Uma tela com defeito não derruba o sistema: o menu continua e o erro aparece no lugar do conteúdo.
  console.error('Tela '+page(),error);
  content.innerHTML=`<section class="panel page-error" role="alert"><h2>Não foi possível montar esta tela</h2>
   <p class="panel-copy">${esc(error.message)}</p><div class="actions">${btn('Tentar de novo','reload-data','restore','secondary')}${canView('curve')?btn('Abrir Curva S','go-curve','trend','secondary'):''}</div></section>`;
  paintSync();paintTv();
  return;
 }
 if(prevFolds){if(prevFolds.box)content.querySelector('.operation-fold')?.setAttribute('open','');if(prevFolds.history)content.querySelector('.fleet-history-events')?.setAttribute('open','');}
 if(page()==='plano-aprovado'&&data.baseline)bindApprovedVersion(content,data.baseline);
 for(const el of content.querySelectorAll('.completion-history'))if(openCompleted.has(el.closest('[data-completed-fleet]')?.dataset.completedFleet))el.open=true;
 if(!tvMode){
  if(pageEditor.active()&&!pageEditor.binding(contentPage()))pageEditor.stop(false);   // trocou de página: encerra a personalização
  const editing=pageEditor.binding(contentPage());
  stopPageContent=bindPageContent(content,editing?editing.content:data.layout?.page_content,editing?editing.role:data.role,contentPage(),editing?editing.presentation:data.layout?.block_presentation);
  if(editing)pageEditor.after();
 }
 if(tvMode){
  const fields=cardPrefs().fields;
  for(const card of content.querySelectorAll('.queue-ticket[data-fleet]')){
   const section=card.classList.contains('stay-ticket')?'permanence':'queue';
   for(const el of card.querySelectorAll('[data-tv-field]'))if(fields[section][el.dataset.tvField]===false)el.remove();
   for(const el of card.querySelectorAll('.stay-ticket-progress,footer'))if(!el.children.length)el.remove();
   if(section==='queue'&&!card.querySelector('.ticket-fleet-art'))card.classList.add('tv-no-art');
   if(section==='queue'&&!card.querySelector('.ticket-physical'))card.classList.add('tv-no-progress');
   if(section==='permanence'&&!card.querySelector('.ticket-fleet-art'))card.classList.add('tv-no-art');
  }
  const title=menus.flatMap(group=>group.slice(1)).find(([id])=>id===page())?.[1]||'';
  prepareTvDeck(content,title,tvMode.restore||keepFrame);
  const options=root.querySelector('.tv-options');
  if(options&&tvOptionsWereOpen&&keepFrame)options.open=true;
  if(tvControlFocused){
   const action=tvControlFocused.dataset.action;
   const control=[...root.querySelectorAll('.tv-controls [data-action]')].find(button=>
    button.dataset.action===action&&button.dataset.tvPage===tvControlFocused.dataset.tvPage&&
    (!button.closest('.tv-options')||options?.open));
   (control||options?.querySelector('summary'))?.focus({preventScroll:true});
  }
  if(tvDeckFocused)(tvQueueFocused&&content.querySelector('[data-action="tv-plant-queue-toggle"]')||content).focus({preventScroll:true});
  for(const el of content.querySelectorAll(scrollSelector))if(savedScroll.has(scrollKey(el)))el.scrollTop=savedScroll.get(scrollKey(el));
  delete tvMode.restore;
 }
 if(page()==='executive'&&content.querySelector('#executive-delivery-chart'))mountExecutiveDelivery(content);
 if(page()==='executive'&&!tvMode)void mountExecutiveFinance(content);
 if(page()==='planning'){
  markPartialFleets(content);
  void mountPlanningReview(content);
 }
 if(page()==='costs')hydrateCosts(content);
 const reliabilityAdmin=content.querySelector('#admin-reliability');
 if(reliabilityAdmin||(page()==='reliability'&&!tvMode)){
  const state=filters('reliability');
  const scopeFleets=data.scope?data.config?.equipment?.map(asset=>asset.fleet):null;
  const identity=JSON.stringify([data.database_id,data.user,data.role,data.grants,data.scope,scopeFleets]);
  if(state.memory?.identity!==identity)state.memory={identity,report:{},maintenance:{}};
  const host=reliabilityAdmin||content.querySelector('#reliability-root');
  const memory=state.memory;
  void import('/reliability.js').then(m=>{if(host?.isConnected)m.mountReliability(host,{api,can,isAdmin,canPrint:canUse('print'),maintenance:!!reliabilityAdmin,memory});});
 }
 if(page()==='reliability'&&tvMode)void import('/reliability-tv.js').then(m=>m.mountReliabilityTv(content.querySelector('[data-rel-tv]'),{api,settings:relTvFilter}));
 if(page()==='finance'&&content.querySelector('#finance-costs-root'))hydrateFinanceCosts(content);
 if(page()==='finance'&&content.querySelector('#finance-cost-order-review'))hydrateCostOrderReview(content);
 if(content.querySelector('#chart, #curve-physical-total, #curve-sector-progress, #curve-group-ranking, #curve-podium-group, #curve-podium-team, #executive-physical, [data-group-physical], #pcm-forecast-data')){
  renderPhysical(content);
  bindCompletedFleets(content);
 }
 if(page()==='curve'||page()==='actions'){
  const fleets=fleetOptions([...content.querySelectorAll('[data-fleet-progress]')].map(node=>node.dataset.fleetProgress));
  if(fleets.length)loadOfficeProgress(content,fleets);
 }
 if(page()==='actions'&&!tvMode)void loadBoxTimes(content);
 if(page()==='office'){
  if(!tvMode)bindOfficeWorkspace(content);
  const inspector=content.querySelector('#office-digital-inspector');
  if(inspector){inspector.dataset.selection=selectedBox+'|'+selected;if(officeFolds?.id===inspector.dataset.selection)inspector.querySelectorAll('.office-inspector-fold').forEach((d,i)=>{if(i<officeFolds.open.length)d.open=officeFolds.open[i];});}
  if((tvMode?officeMode==='3d':officeWorkspaceView==='3d')&&content.querySelector('#office-scene'))startOffice(officeView);
  else if(content.querySelector('[data-fleet-progress]')||content.querySelector('#plant2d-host'))loadOfficeProgress(content.querySelector('.office-shell')||content,officeModel?.fleets||[]);
  if(officeFocused)restoreOfficeFocus(content,officeFocused);
 }
 if(page()==='plant'){plantEditorBind(content);sceneStop=plantEditorDispose;}
 if(page()==='layout'&&layoutDraft){const form=content.querySelector('#layout-form');if(form)editedForms.add(form);}
 if(page()==='gantt') initGanttNavigation(content);
 if(page()==='week'){const target=content.querySelector('#week-view');if(target)void renderWeek(target);if(!tvMode){const agendaHost=content.querySelector('#routine-view');mountRoutine(agendaHost,data,api,reloadRoutine,agendaOccupancy,note);restoreAgendaScroll(agendaHost,agendaScroll);}}
 if(page()==='history')renderHistory();
 if(page()==='performance'){void loadPerformance();void loadSecurity();}
 if(pendingFleetLink&&page()==='actions'){const fleet=pendingFleetLink;pendingFleetLink='';
  if(data.tasks.some(task=>task.fleet===fleet))queueMicrotask(()=>showActionFleet(fleet));else note('Frota '+fleet+' não encontrada no seu escopo.');}
 if(page()==='settings'){
  mountCostSource(content);
  const displayForm=content.querySelector('#display-options-form');
  if(displayForm)bindDisplayOptions(displayForm,data.layout,filters('display-options'),dirty=>{
   if(dirty)editedForms.add(displayForm);else editedForms.delete(displayForm);
   paintUnsaved();paintSync();
  });
 }
 if(page()==='settings'){lastAdminSection=adminSection();if(['usuarios','dispositivos'].includes(lastAdminSection))void loadAccountOverview(true);}
 updatePrintContext();
 paintSync();
 paintTv();
 paintUnsaved();ok=true;
 }finally{browserPerformance.finish(timing,{ok});}
}
function reliabilityPage(){
 if(!tvMode)return '<div class="stack rel-root" id="reliability-root" aria-busy="true"><p class="empty">Calculando os indicadores…</p></div>';
 return tvSection('reliability','<div class="rel-tv-summary" data-rel-tv="reliability" aria-busy="true"><p class="empty">Calculando os indicadores…</p></div>',
  'tv-summary-single tv-reliability-slide');
}
/* O modo TV avança entre páginas compostas por linhas inteiras de cartões. */
let tvFrames=[], stopTvLayout;
function tvDwell(frame=frameAt(tvFrames,tvDeck()?.scrollTop||0)){
 const id=frame?.section||Object.keys(TV_SECTIONS).find(key=>TV_SECTIONS[key].title===frame?.title)||tvMode?.section;
 return (tvMode?.preferences?.durations?.[id]||data?.layout?.tv?.dwell||15)*1000;
}
const tvIdle=()=>(data?.layout?.tv?.idle||30)*1000;
const tvDeck=()=>root.querySelector('.tv-deck');
const tvSeconds=ms=>Math.max(0,Math.ceil(ms/1000));
function restartTvTimer(frame){if(tvMode)tvMode.nextAt=Date.now()+tvDwell(frame);}
function tvHold(){tvMode.holdUntil=Date.now()+tvIdle();}
function closeTvOptions(focus=false){
 const options=root.querySelector('.tv-options');
 if(!options)return;
 if(options.open&&tvMode?.playing&&tvMode.nextAt<=Date.now())restartTvTimer();
 options.open=false;
 if(focus)options.querySelector('summary').focus({preventScroll:true});
}
function tvAdvance(direction=1,focus){
 const deck=tvDeck();
 if(!deck||!tvFrames.length)return;
 const active=frameAt(tvFrames,deck.scrollTop);
 const board=[...deck.querySelectorAll('.tv-box-screen')].find(el=>el.closest('.tv-slide')?.dataset.title===active.title);
 if(board){
  const columns=[...board.querySelectorAll('[data-tv-box-column]')];
  const canScroll=columns.some(el=>direction>0?el.scrollTop<el.scrollHeight-el.clientHeight-3:el.scrollTop>3);
  if(canScroll){for(const el of columns)el.scrollTo({top:el.scrollTop+direction*Math.max(80,el.clientHeight-60),behavior:reduceMotion.matches?'instant':'smooth'});restartTvTimer();return;}
 }

 const bottom=Math.max(0,deck.scrollHeight-deck.clientHeight);
 // Os quadros de fila/permanência têm offsets medidos (podem ter altura variável).
 const target=frame=>Math.min(bottom,frame.top);
 const currentTop=target(active);
 const frame=direction>0?tvFrames.find(item=>target(item)>currentTop+3):tvFrames.findLast(item=>target(item)<currentTop-3);
 restartTvTimer();
 if(!frame){
  if(direction>0)nextTvPage(focus);
  else prevTvPage(focus);
  return;
 }
 restartTvTimer(frame);
 deck.scrollTo({top:target(frame),behavior:reduceMotion.matches?'instant':'smooth'});
 if(focus)root.querySelector('[data-action="'+focus+'"]')?.focus({preventScroll:true});
}
function prepareTvDeck(content,title,restore){
 content.classList.add('tv-deck');
 if(!content.querySelector('.tv-slide'))
  content.innerHTML=`<section class="tv-slide" data-title="${esc(title)}">${content.innerHTML}</section>`;
 const shell=content.closest('#shell');
 const sections=new Map([...content.querySelectorAll(':scope > .tv-slide')].map(slide=>[tvPageKey(slide),slide.dataset.title]));
 if(tvLayout()?.progress){
  shell.insertAdjacentHTML('beforeend','<div class="tv-progress" aria-hidden="true"><i></i></div>');
  const jumps=shell.querySelector('[data-tv-jumps-host]');
  if(jumps&&sections.size>1){
   jumps.hidden=false;
   jumps.innerHTML=`<nav class="tv-jumps" data-tv-jumps aria-label="Ir para um quadro">${[...sections].map(([key,label])=>
    `<button type="button" data-action="tv-slide" data-id="${esc(label)}" data-tv-page="${esc(key)}"><span>${esc(label)}</span></button>`).join('')}</nav>`;
  }
 }
 // A rotação só é suspensa por comandos explícitos de navegação ou Pausar.
 // Mouse, roda, foco e toque passivo não renovam o período manual.
 content.addEventListener('keydown',event=>{
  if(!['PageUp','PageDown'].includes(event.key))return;
  tvHold();
  const panel=event.target.closest('.tv-summary-single [tabindex="0"]');
  if(panel&&panel.scrollHeight>panel.clientHeight+1&&['auto','scroll'].includes(getComputedStyle(panel).overflowY))return;
  event.preventDefault();
  tvAdvance(event.key==='PageDown'?1:-1);
 });
 let painting=false;
 content.addEventListener('scroll',()=>{
  if(painting)return;
  painting=true;
  requestAnimationFrame(()=>{painting=false;if(content.isConnected)paintTvPosition();});
 },{passive:true});
 content.tabIndex=0;
 stopTvLayout=mountTvLayout(content,frames=>{
  tvFrames=frames;
  paintTvPosition();
  if(content.querySelector('.tv-delivery-slide,.tv-financial-curve'))resizePhysicalChart?.();
 },restore);
}
function paintTvPosition(){
 const deck=tvDeck(), label=document.querySelector('#tv-position');
 if(!deck||!label||!tvFrames.length)return;
 const frame=frameAt(tvFrames,deck.scrollTop), index=tvFrames.indexOf(frame);
 const text=frame.title+(frame.count>1?' · '+(frame.part+1)+'/'+frame.count:'');
 if(label.textContent!==text)label.textContent=text;
 if(tvMode&&tvMode.visiblePage!==frame.page){tvMode.visiblePage=frame.page;restartTvTimer(frame);}
 label.title=text;
 root.querySelectorAll('[data-tv-jumps] button').forEach(button=>button.setAttribute('aria-current',String(button.dataset.tvPage===frame.page)));
 const bar=root.querySelector('.tv-progress i');
 if(bar)bar.style.transform='scaleX('+((index+1)/tvFrames.length)+')';
}
function paintTv(){
 const timer=document.querySelector('#tv-timer');
 if(!tvMode||!timer)return;
 const clock=ms=>Math.floor(tvSeconds(ms)/60)+':'+String(tvSeconds(ms)%60).padStart(2,'0');
 const held=tvMode.holdUntil>Date.now();
 const optionsOpen=root.querySelector('.tv-options[open]');
 const text=!tvMode.playing?'Pausada':optionsOpen?'Manual · retoma ao fechar':held?'Manual · '+clock(tvMode.holdUntil-Date.now()):'Avança '+clock(tvMode.nextAt-Date.now());
 if(timer.textContent!==text)timer.textContent=text;
 const dwell=document.querySelector('#tv-dwell'),duration=tvDwell()/1000+' s';
 if(dwell&&dwell.textContent!==duration)dwell.textContent=duration;
 paintTvPosition();
 const stamp=document.querySelector('#tv-updated');
 if(stamp){
  const last=syncState?.at?operationClock.format(syncState.at).slice(-5):'—';
  const freshness=tvFreshness(syncState?.at?.getTime(),Date.now(),tvMode.preferences.refreshSeconds,!tvMode.preferences.refreshEnabled,syncState?.error);
  const firstLoad=syncPending&&!syncState?.at;
  const remaining=clock(syncDue-Date.now());
  const label=syncPending?'Consultando…':freshness.error?'Falha de consulta · nova tentativa em '+remaining:freshness.paused?'Dados pausados':'Próxima consulta em '+remaining;
  stamp.classList.toggle('tv-stale',!firstLoad&&(freshness.stale||freshness.error));
  stamp.classList.toggle('tv-data-paused',freshness.paused);
  if(stamp.textContent!==label)stamp.textContent=label;
  const lastUpdate=document.querySelector('#tv-last-update');
  if(lastUpdate&&lastUpdate.textContent!==last)lastUpdate.textContent=last;
  const alert=document.querySelector('#tv-data-alert');
  const warning=firstLoad?'':freshness.stale?'Dados desatualizados':freshness.error?'Falha de consulta':'';
  if(alert&&alert.textContent!==warning)alert.innerHTML=warning?icon('alert')+`<span>${warning}</span>`:'';
 }
 const full=tvMode.expanded||document.fullscreenElement===document.documentElement;
 const button=root.querySelector('[data-action="tv-fullscreen"]');
 if(button&&button.getAttribute('aria-pressed')!==String(full)){
  button.setAttribute('aria-pressed',String(full));
  button.innerHTML=icon(full?'collapse':'expand')+'<span>'+(full?'Sair da tela cheia':'Tela cheia')+'</span>';
 }
}
function showTvPage(section,focus,fromEnd=false){
 const next=TV_SECTIONS[section].route;
 const view=next===page()&&!tvMode.entering?sceneStop?.getView():undefined;
 delete tvMode.entering;
 tvMode.fresh=true;
 tvMode.section=section;
 tvMode.restore={section,title:TV_SECTIONS[section].title,part:fromEnd?Infinity:0};
 window.history.replaceState(null,'','#'+next);
 render(view);
 window.scrollTo(0,0);
 restartTvTimer();
 if(focus)root.querySelector('[data-action="'+focus+'"]')?.focus({preventScroll:true});
}
function nextTvPage(focus,step=1){
 const list=tvPlaylist(), run=tvRun(tvMode.section);
 const edge=list.indexOf(step>0?run.at(-1):run[0]);
 const next=list[(edge+step+list.length)%list.length];
 if(next)showTvPage(next,focus,step<0);
}
const prevTvPage=focus=>nextTvPage(focus,-1);
function toggleTvRotation(button){
 tvMode.playing=!tvMode.playing;
 tvMode.holdUntil=0;
 restartTvTimer();
 button.innerHTML=icon(tvMode.playing?'pause':'play')+'<span>'+(tvMode.playing?'Pausar':'Retomar')+'</span>';
 button.setAttribute('aria-pressed',String(!tvMode.playing));
 const label=tvMode.playing?'Pausar rotação':'Retomar rotação';
 button.setAttribute('aria-label',label);
 button.title=label;
 paintTv();
}
async function tvFullscreen(){
 const session=tvMode, html=document.documentElement;
 if(!session||session.fullscreenPending)return;
 closeTvOptions(true);
 const entering=!session.expanded&&document.fullscreenElement!==html;
 session.fullscreenWanted=entering;
 session.fullscreenPending=true;
 let timeout;
 try{
  const native=entering?html.requestFullscreen():document.fullscreenElement===html?document.exitFullscreen():null;
  if(native)await Promise.race([native.then(()=>{
   if(entering&&document.fullscreenElement===html&&(tvMode!==session||!session.fullscreenWanted))return document.exitFullscreen();
  }),new Promise(resolve=>{timeout=setTimeout(resolve,700);})]);
 }catch{/* A apresentação expandida também funciona quando o navegador recusa tela cheia. */}
 finally{clearTimeout(timeout);session.fullscreenPending=false;}
 if(tvMode!==session)return;
 session.expanded=entering&&document.fullscreenElement!==html;
 root.querySelector('#shell')?.classList.toggle('tv-expanded',session.expanded);
 paintTv();
}
async function exitTv(){
 const previewing=tvPreview;tvPreview=null;
 tvMode=null;syncDue=Date.now()+refreshMs();
 // Não esperar indefinidamente pela saída da tela cheia (alguns navegadores não resolvem a promessa): no máximo 0,8 s.
 if(document.fullscreenElement===document.documentElement)await Promise.race([document.exitFullscreen().catch(()=>{}),new Promise(done=>setTimeout(done,800))]);
 if(previewing&&location.hash!=='#layout')window.history.replaceState(null,'','#layout');
 render(sceneStop?.getView());
 if(previewing){
  note(layoutDraft?'Pré-visualização encerrada. As alterações do layout continuam em edição.':'Pré-visualização encerrada.');
  const previewButton=root.querySelector(`[data-action="tv-preview"][data-id="${previewing.role}"]`);
  previewButton?.scrollIntoView({block:'nearest',behavior:'instant'});
  previewButton?.focus({preventScroll:true});
  return;
 }
 const topButton=root.querySelector('[data-action="tv-start"]');
 const menuButton=root.querySelector('.top-left [data-action="menu"]');
 (topButton?.getClientRects().length?topButton:menuButton)?.focus({preventScroll:true});
}
document.addEventListener('fullscreenchange',paintTv);
const plan=()=>data.baseline?.plan.rows||[];
const cal=()=>data.baseline?.plan.calendar||data.config.calendar;
const getActual=id=>{
 const saved=data.actual[id]||{status:states[0],pct:0,version:0}, pending=pendingFor(id);
 return pending?{...saved,...pending}:saved;
};
function rowOf(task){
 return {...task,...getActual(task.id),equipment:equipmentName(data,task.fleet,task.equipment)};
}
// standardName:start
// Nome de equipe ou box no padrão de caixa dos cadastros. Só muda a exibição: o identificador continua o mesmo.
// Espelha standards.display_name(valor) e é conferido contra o Python em tests/check_office.mjs.
const nameConnectives=new Set('a as ao aos com da das de do dos e em na nas no nos o os para por sem'.split(' '));
const nameShortWords=new Set('ar box gas kit mao nao pa pe sao uso via'.split(' '));
const nameLetter=/\p{L}/u, nameDigit=/[0-9\u00b2\u00b3\u00b9\p{Nd}]/u;
const nameFold=text=>text.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/\s*([/\-–—])\s*/g,'$1');
const nameLetters=text=>[...text].filter(char=>nameLetter.test(char));
const nameUpper=text=>text===text.toUpperCase()&&text!==text.toLowerCase();
const nameLower=text=>text===text.toLowerCase()&&text!==text.toUpperCase();
function nameCapitalize(text){
 const index=[...text].findIndex(char=>nameLetter.test(char));
 if(index<0)return text;
 const chars=[...text];chars[index]=chars[index].toUpperCase();
 return chars.join('');
}
function namePiece(piece,starts){
 const letters=nameLetters(piece);
 if(!letters.length||nameDigit.test(piece))return piece;
 if(!starts&&nameConnectives.has(nameFold(piece)))return piece.toLowerCase();
 if(nameUpper(piece)){
  const acronym=letters.length<=3&&/^[\x00-\x7f]*$/.test(piece)&&!nameShortWords.has(nameFold(piece))&&!nameConnectives.has(nameFold(piece));
  return acronym?piece:nameCapitalize(piece.toLowerCase());
 }
 return nameLower(piece)?nameCapitalize(piece):piece;
}
function nameWord(word,first){
 return word.split('/').map((piece,slash)=>{
  const [head,...tail]=piece.split('-');
  const rest=tail.map(part=>nameUpper(part)&&nameLetters(part).length>3&&!nameDigit.test(part)?part.toLowerCase():part);
  return [namePiece(head,first&&slash===0||slash>0),...rest].join('-');
 }).join('/');
}
function standardName(value){
 const text=String(value??'').normalize('NFC').replace(/\u00a0/g,' ').replace(/[\u0000-\u0008\u000b-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060\ufeff]/g,'')
  .replace(/\s+/g,' ').trim().replace(/\s*\/\s*/g,'/');
 return text.split(' ').map((word,index)=>nameWord(word,index===0)).join(' ');
}
// standardName:end
function personLabel(id,resources=data.baseline?.plan.resources){
 const person=resources?.people?.find(p=>p.id===id);
 const name=person?.name||data.config.resources.people.find(p=>p.id===id)?.name;
 if(name)return id+' - '+name.toLocaleUpperCase('pt-BR');
 if(String(id).includes(' - '))return id;
 return /^\d+$/.test(id)?id+' - Nome pendente':'Matrícula pendente - '+id;
}
function technicianList(ids,resources){return (ids||[]).map(id=>personLabel(id,resources)).join(', ');}
function activityExecutors(row){
 const recorded=getActual(row.id).people;
 const label=Array.isArray(recorded)?'Executantes no apontamento':'Executantes no plano aprovado';
 return {label,names:technicianList(Array.isArray(recorded)?recorded:row.people)};
}
// Data de corte em AAAA-MM-DD. Qualquer outro valor (por exemplo o índice que .filter/.every passam como 2º argumento)
// volta para hoje: sem isso, rows.filter com overdue direto comparava datas com 0, 1, 2… e contava zero atrasos.
const cutDay=cut=>typeof cut==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(cut)?cut:data.today;
function realInFuture(value,cut=data.today){
 cut=cutDay(cut);
 const day=dateKey(value);
 return day>cut||day===cut&&cut===data.today&&recordHour(value)&&localMoment(value)>Date.now();
}
function inExecution(row){return !row.paused&&row.status!==states[0]&&!!row.actual_start&&!realInFuture(row.actual_start)&&!done(row);}
const fullStop=row=>Boolean(row.block&&row.block_scope!=='partial');
const productiveExecution=row=>inExecution(row)&&!fullStop(row);
function activityTitle(row){return (row.activity??data.activity_titles?.[row.class]?.[row.stage])||'Etapa '+row.stage+' · '+row.sector;}
function done(r,cut=data.today){cut=cutDay(cut);return r.status===states[2]&&!!r.actual_end&&!realInFuture(r.actual_end,cut);}
const activityOpen=row=>!done(row);
const approvedStart=row=>row.start;
const approvedDeadline=row=>row.end;
function overdue(r,cut=data.today){
 cut=cutDay(cut);
 const end=approvedDeadline(r), day=dateKey(end);
 return day&&activityOpen(r)&&(day<cut||day===cut&&cut===data.today&&recordHour(end)&&localMoment(end)<=Date.now());
}
function delayAge(end,until=''){
 const stop=until&&recordHour(until)?localMoment(until):Date.now();
 if(!recordHour(end))return fmt(days(dateKey(end),until?dateKey(until):data.today),0)+' d';
 const minutes=Math.floor((stop-localMoment(end))/60000);
 if(minutes<1)return '< 1 min';
 const hours=Math.floor(minutes/60);
 if(hours<24)return hours?fmt(minutes/60)+' h':fmt(minutes,0)+' min';
 const remainder=hours%24;
 return fmt(Math.floor(hours/24),0)+' d'+(remainder?' '+fmt(remainder,0)+' h':'');
}
function deadline(r){
 const end=approvedDeadline(r);
 if(!end||done(r))return '—';
 if(overdue(r))return chip('Atrasada','red');
 return days(data.today,dateKey(end))<=data.config.attention?chip('Atenção','amber'):chip('No prazo','green');
}
const searchKey=value=>String(value??'').normalize('NFD').replace(/\p{M}/gu,'').toLocaleLowerCase('pt-BR').trim();
// Filtros exclusivos da sessão de TV: começam limpos e sobrevivem à rotação e à atualização de dados.
const TV_FILTER_KEYS=['group','class','sector','fleet','search'];
let tvFilter={};
let relTvFilter=defaultReliabilityTvFilters();
const tvFiltersApplicable=route=>['executive','curve','actions','completed','week','costs','reliability'].includes(route);
const tvFilterKeys=route=>tvFiltersApplicable(route)?TV_FILTER_KEYS.filter(key=>route!=='costs'||key!=='sector'):[];
const tvFilterCount=(route=page())=>route==='reliability'?(relTvFilter.exclude_groups.length+(relTvFilter.preset!==RELIABILITY_DEFAULT_PRESET?1:0)):tvFilterKeys(route).filter(key=>tvFilter[key]).length;
const tvFilterLabels={group:'Grupo',class:'Classe',sector:'Setor',fleet:'Frota',search:'Busca'};
function tvFilterSummary(route){
 if(route==='reliability')return '';
 const parts=tvFilterKeys(route).filter(key=>tvFilter[key]).map(key=>tvFilterLabels[key]+': <b>'+esc(tvFilter[key])+'</b>');
 return parts.length?`<p class="tv-options-filters">${parts.join(' · ')}</p>`:'';
}
function openTvFilters(){
 const route=page();
 if(!tvFiltersApplicable(route))return;
 tvHold();
 closeTvOptions(true);
 if(route==='reliability'){
  const groups=unique((data.config.equipment||[]).map(x=>x.group||'Sem grupo'));
  const period=select('Período','rel_preset',[['7','Últimos 7 dias'],['15','Últimos 15 dias'],['30','Últimos 30 dias'],['90','Últimos 90 dias'],['180','Últimos 6 meses'],['365','Últimos 12 meses']],relTvFilter.preset);
  modal('Filtros de confiabilidade · Modo TV',`<div class="fields">${period}</div><fieldset><legend>Excluir grupos de equipamentos</legend><div class="rel-exclude-list">${groups.map((g,i)=>`<label><input type="checkbox" name="rel_ex_${i}" value="1"${relTvFilter.exclude_groups.includes(g)?' checked':''}> ${esc(g)}</label>`).join('')}</div></fieldset><div class="actions">${btn('Limpar filtros','tv-filters-clear','clear','secondary')}</div>`,'Aplicar filtros',async form=>{
   relTvFilter={preset:form.rel_preset||RELIABILITY_DEFAULT_PRESET,exclude_groups:groups.filter((g,i)=>form['rel_ex_'+i]==='1')};applyTvFilters();
  });return;
 }
 const rows=scopeRows();
 const keys=tvFilterKeys(route);
 const fields=keys.filter(key=>key!=='search').map(key=>
  select(tvFilterLabels[key],key,(key==='fleet'?fleetOptions:unique)(rows.map(row=>row[key])),tvFilter[key],'Todos')).join('')+
  input('Pesquisar frota','search',tvFilter.search,'search','maxlength="120" placeholder="Frota ou equipamento"');
 modal('Filtros do modo TV',`<div class="fields tv-filter-fields">${fields}</div>
  <div class="actions">${btn('Limpar filtros','tv-filters-clear','clear','secondary')}</div>`,'Aplicar filtros',async form=>{
  for(const key of keys){
   const value=String(form[key]||'').trim();
   if(value)tvFilter[key]=value;else delete tvFilter[key];
  }
  applyTvFilters();
 });
}
function clearTvFilters(){
 const route=page();
 if(route==='reliability')relTvFilter=defaultReliabilityTvFilters();
 else for(const key of tvFilterKeys(route))delete tvFilter[key];
 applyTvFilters();
}
function applyTvFilters(){
 if(dialog.open)dialog.close();
 if(!tvMode)return;
 tvMode.holdUntil=0;
 restartTvTimer();
 render(sceneStop?.getView());
 closeTvOptions(true);
}
function filterRows(rows){
 const selected=tvMode?tvFilter:filters();
 const query=searchKey(selected.search);
 return rows.filter(r=>['group','class','sector','fleet','status'].every(key=>!selected[key]||r[key]===selected[key])&&(!selected.team||delayTeam(r)===selected.team)&&
  matchesSearch(r,query));
}
const matchesSearch=(item,query)=>!query||searchKey(item.fleet).includes(query)||searchKey(item.equipment).includes(query);
function scopeRows(){
 const indexed=new Map(plan().map(r=>[r.id,r]));
 return data.tasks.map(t=>rowOf(indexed.has(t.id)?{...indexed.get(t.id),os:t.os,equipment:t.equipment,group:t.group,class:t.class}:t));
}
function filtersForm({range=false,curveMode=false,ganttMode=false,fleetOnly=false,rows=scopeRows(),extra='',financeLayout=false}={}){
 const all=[['group','Grupo'],['class','Classe'],...(curveMode||fleetOnly?[]:[['sector','Setor'],['fleet','Frota']])];
 let fields=all.map(([k,l])=>select(l,k,(k==='fleet'?fleetOptions:unique)(rows.map(t=>t[k])),filters()[k],'Todos')).join('');
 fields+=input('Pesquisar frota','search',filters().search,'search','maxlength="120" placeholder="Frota ou equipamento"');
 if(range)fields+=input('De','from',filters().from,'date','required')+input('Até','to',filters().to,'date','required');
 if(curveMode)fields+=select('Visualização','curveMode',[['daily','Diária acumulada'],['weekly','Semanal acumulada'],['weekly-flow','Semanal por período']],filters().curveMode||'daily');
 if(ganttMode)fields+=select('Agrupar por','ganttMode',[['fleet','Equipamento'],['task','Atividade']],filters().ganttMode)+select('Escala','scale',[['day','Diária'],['week','Semanal'],['month','Mensal']],filters().scale||'week');
 return `<form class="filters${financeLayout?' finance-filters':''}" id="filters">${fields}${extra}${btn('Limpar','clear')}<p class="notice" role="alert"></p></form>`;
}
// Dica de método no cartão: o mesmo texto do Dicionário dos indicadores.
const hintAttr=title=>{const hint=indicatorHint(title);return hint?` title="${esc(hint)}"`:'';};
function kpi(title,value,sub,i,color=''){
 return `<article class="kpi"${hintAttr(title)}><div class="kpi-title">${title}${icon(i)}</div><strong class="${color}">${value}</strong><small>${sub}</small></article>`;
}
function delayedFleets(rows){
 const groups=new Map();
 for(const row of rows){
  if(!overdue(row))continue;
  const current=groups.get(row.fleet)||{row,count:0};
  current.count++;
  if(approvedDeadline(row)<approvedDeadline(current.row))current.row=row;
  groups.set(row.fleet,current);
 }
 return [...groups.values()].sort((a,b)=>compareFleetRows(a.row,b.row));
}
function delayedFleetPanel(delays,total=delays.length){
 const cards=delays.map(({row,count})=>`<article class="stage-card is-late">
  <header><small>Frota ${esc(row.fleet)} · ${esc(row.group)}</small><h4>${esc(row.equipment)}</h4></header>
  <div class="drawer-status">${chip('Vencida há '+delayAge(approvedDeadline(row)),'red')}</div>
  <p class="stage-meta">Prazo mais antigo ${recordedDateTime(approvedDeadline(row))}</p>
  <div class="fleet-delay-physical" data-fleet-progress="${esc(row.fleet)}" data-progress-delay>Calculando…</div>
  <footer class="actions">${btn(pluralize(count,'atividade vencida','atividades vencidas'),'action-overdue','arrow','secondary',
   `data-id="${esc(row.fleet)}" aria-label="Ver atividades em atraso da frota ${esc(row.fleet)}"`)}</footer>
 </article>`).join('');
 return panel('Frotas com atividades em atraso',cards?`<div class="stage-grid">${cards}</div>`:
  '<p class="empty">Nenhuma frota com atividade em atraso para os filtros selecionados.</p>','',
  fmt(total,0)+(total===1?' frota com atividade vencida em aberto.':' frotas com atividades vencidas em aberto.'));
}
function delayOrder(a,b){
 return approvedDeadline(a.row).localeCompare(approvedDeadline(b.row))||compareFleetRows(a.row,b.row);
}
const delaySector=row=>row.sector||'Setor não informado';
// Team IDs come from the approved plan; custom labels are presentation only.
const delayTeam=row=>row.end&&row.team?row.team:'';
const delayTeamLabel=id=>teamOwner(id)?.display_name||standardName(id);
function teamOwnerCaption(id){const owner=teamOwner(id)?.owner;return owner?`<small class="group-owner">Responsável: ${esc(owner)}</small>`:'';}
function sectorDelays(rows,dimension=delaySector){
 const sectors=new Map();
 for(const row of rows){
  if(!overdue(row))continue;
  const sector=dimension(row);
  if(!sector)continue;
  const totals=sectors.get(sector)||{activities:0,hours:0};
  const progress=row.actual_start&&!realInFuture(row.actual_start)?(Number(row.pct)||0):0;
  totals.activities++;
  totals.hours+=row.backlog*(1-Math.min(100,Math.max(0,progress))/100);
  sectors.set(sector,totals);
 }
 return [...sectors].sort((a,b)=>b[1].hours-a[1].hours||b[1].activities-a[1].activities||natural.compare(a[0],b[0]));
}
function reformState(rows){
 const completed=rows.filter(row=>done(row));
 const open=rows.filter(activityOpen);
 const running=open.filter(inExecution);
 const actualStart=rows.reduce((first,row)=>{
  const start=row.actual_start;
  return start&&!realInFuture(start)&&(!first||start<first)?start:first;
 },'');
 const started=completed.length>0||Boolean(actualStart);
 const next=open.filter(row=>!inExecution(row)).sort((a,b)=>
  Number(Boolean(b.paused))-Number(Boolean(a.paused))||
  (approvedStart(a)||'9999').localeCompare(approvedStart(b)||'9999')||compareFleetRows(a,b))[0];
 return {inReform:started&&open.length>0,started,actualStart,completed,open,running,next};
}
function fleetReforms(groups){
 return new Map(Array.from(groups,([fleet,rows])=>[fleet,reformState(rows)]));
}
function compareReformPriority(a,b){
 return Number(Boolean(b?.inReform))-Number(Boolean(a?.inReform));
}
function reformStageLine(running,next,inBox){
 // Dentro de um box a linha mostra a etapa em curso; sem nenhuma em andamento, a próxima aparece não iniciada, com 0%.
 const current=running[0];
 if(current)return '<small class="next-reform-stage">'+esc(activityTitle(current))+' · Em andamento · '+fmt(current.pct)+'%'+(running.length>1?' (+'+(running.length-1)+')':'')+'</small>';
 if(!next)return '';
 const box=next.box||next.required_box;
 return '<small class="next-reform-stage">'+(inBox?'':'Próxima · '+esc(box?boxName(box)+' · ':''))+esc(activityTitle(next))+
  (inBox?' · '+states[0]+' · 0%':'')+'</small>';
}
function overviewBoxRows(reforms,rows){
 const positions=data.box_positions;
 const visible=new Map(rows.map(row=>[row.fleet,row]));
 return [...visible.values()].filter(row=>positions[row.fleet]?.box||reforms.get(row.fleet)?.inReform)
  .sort((a,b)=>compareReformPriority(reforms.get(a.fleet),reforms.get(b.fleet))||compareFleetRows(a,b));
}
function overviewBoxes(reforms,records){
 const positions=data.box_positions;
 if(tvMode){
  const grouped=[...records].sort((a,b)=>natural.compare(a.group||'',b.group||'')||natural.compare(a.class||'',b.class||'')||natural.compare(a.equipment||'',b.equipment||'')||compareFleets(a.fleet,b.fleet));
  const preview=listPreview(grouped,occupancyExpanded,"all",cardPrefs().limits.tvOccupancy);
  const cards=preview.visible.map(row=>{
   const {fleet}=row, {box}=positions[fleet]||{}, {running,next}=reforms.get(fleet);
   return `<article class="stage-card"><header><small>${box?esc(boxName(box)):'Aguardando box'}</small><h4>Frota ${esc(fleet)} · ${esc(row.equipment)}</h4></header>
    ${reformStageLine(running,next,!!box)}
    <span class="fleet-percent" data-fleet-progress="${esc(fleet)}" data-progress-compact>Calculando…</span>
    </article>`;
  }).join('');
  const toggle=preview.hidden||preview.expanded?btn(preview.expanded?"Mostrar menos":`Mostrar mais (${preview.hidden})`,"tv-occupancy-toggle","chevron","secondary"):'';
  const tools=`<div class="tv-occupancy-tools"><small>${pluralize(grouped.length,'equipamento','equipamentos')}</small>${toggle}</div>`;
  return panel('Equipamentos nos boxes',`<div class="stage-grid tv-occupancy-grid">${cards||'<p class="empty">Nenhum equipamento no recorte.</p>'}</div>`,tools);
 }
 const contents=records.map((row,index)=>{
  const {fleet}=row, {box,inferred}=positions[fleet]||{}, {running,next}=reforms.get(fleet);
  const label=running.map(item=>activityTitle(item)+' · '+fmt(item.pct)+'%').join('\n')||
   (next?'Próxima etapa · '+activityTitle(next)+' · '+states[0]+' · 0%':'Sem etapa em andamento no apontamento');
  const action=box?'overview-box':'fleet-drawer';
  return [
   (box?esc(boxName(box))+(inferred?'<small>Box sugerido pelo apontamento</small>':''):running.length?'Em execução · box a confirmar':'Entre etapas · aguardando entrada')+
    reformStageLine(running,next,!!box),
   `<span class="overview-fleet"><button type="button" data-action="${box&&canView('office')?action:'fleet-drawer'}" data-id="${esc(fleet)}" data-box="${esc(box)}"
    aria-describedby="box-tip-${index}">${icon('box')}<span><strong>${esc(fleet)}</strong><small>${esc(row.equipment)}</small></span>${icon('arrow')}</button>
    <span id="box-tip-${index}" class="fleet-tooltip" role="tooltip">${esc(label)}</span></span>`,
   `<span class="fleet-percent" data-fleet-progress="${esc(fleet)}" data-progress-compact>Calculando…</span>`
  ];
 });
 // Sem nenhum equipamento em box ou em reforma, o painel só ocuparia metade da linha: a tela mostra só os atrasos.
 return contents.length?panel('Equipamentos nos boxes','<div class="overview-box-table">'+table(['Posição e próxima etapa','Frota e equipamento','Avanço físico'],contents)+'</div>',
  canView('office')?btn('Ver Oficina 3D','go-office','box','secondary'):''):'';
}
function fleetSequence(scope,assets,sequence=data.baseline?data.baseline.plan.fleet_sequence:data.config.fleet_sequence){
 const starts=new Map(), priorities=new Map();
 for(const row of scope){
  if(row.start&&(!starts.has(row.fleet)||row.start<starts.get(row.fleet)))starts.set(row.fleet,row.start);
  priorities.set(row.fleet,Math.max(priorities.get(row.fleet)||0,row.priority||0));
 }
 const active=new Set(assets.map(asset=>asset.fleet));
 const order=(sequence||[]).filter(fleet=>active.delete(fleet));
 return order.concat([...active].sort((a,b)=>(starts.get(a)||'9999').localeCompare(starts.get(b)||'9999')||
  (!data.baseline?(priorities.get(b)||0)-(priorities.get(a)||0):0)||compareFleets(a,b)));
}
function sequenceRank(scope,assets){
 const groups=new Map(assets.map(asset=>[asset.fleet,asset.group]));
 const positions=new Map(), counts=new Map();
 for(const fleet of fleetSequence(scope,assets)){
  const group=groups.get(fleet);
  const position=(counts.get(group)||0)+1;
  counts.set(group,position);
  positions.set(fleet,position);
 }
 return positions;
}
function sequenceByStart(scope,field){
 const first=new Map();
 for(const row of scope){
  const start=row[field];
  if(!start||(field==='actual_start'&&realInFuture(start)))continue;
  if(!first.has(row.fleet)||start<first.get(row.fleet)[field])first.set(row.fleet,row);
 }
 const ordered=[...first.values()].sort((a,b)=>a[field].localeCompare(b[field])||compareFleetRows(a,b));
 return new Map(ordered.map((row,index)=>[row.fleet,{row,position:index+1}]));
}
function plannedByNow(row){
 return !!approvedDeadline(row)&&!realInFuture(approvedDeadline(row));
}
function curveComparison(label,symbol,measures){
 return `<section class="curve-comparison"><h3>${icon(symbol)}${label}</h3>
  <dl>${measures.map(([title,value,detail='',tone=''])=>`<div><dt>${title}</dt><dd class="${tone}">${value}</dd>
  ${detail?'<small>'+detail+'</small>':''}</div>`).join('')}</dl></section>`;
}
function curveSummary(rows,tools=''){
 const scheduled=rows.filter(row=>row.end);
 const fleets=groupByFleet(scheduled);
 const due=[...fleets.values()].filter(items=>items.every(plannedByNow)).length;
 const completed=[...fleets.values()].filter(items=>items.every(row=>done(row))).sort((a,b)=>compareFleetRows(a[0],b[0]));
 const completedCount=completed.length, dueTasks=scheduled.filter(plannedByNow).length, doneTasks=scheduled.filter(row=>done(row)).length;
 const list=completed.map(items=>{
  const row=items[0];
  const finished=items.map(item=>item.actual_end).sort().at(-1);
  return `<button type="button" class="curve-completed-fleet" data-action="fleet-drawer" data-id="${esc(row.fleet)}">
   <strong>${esc(row.fleet)}</strong><span>${esc(row.equipment)}</span><small>${recordedDateTime(finished)}</small></button>`;
 }).join('');
 const completedField=tvMode?fmt(completedCount,0):`<span class="curve-completion" id="curve-completion">
  <button type="button" class="curve-completed-trigger" aria-label="${fmt(completedCount,0)} frotas concluídas. Ver frotas"
   aria-expanded="false" aria-controls="curve-completed-fleets">${fmt(completedCount,0)}${icon('chevron')}</button>
  <span class="curve-completed-popover" id="curve-completed-fleets" hidden>
   <strong>Frotas concluídas</strong>${list?'<span class="curve-completed-grid">'+list+'</span>':
    '<span class="curve-none-completed">Nenhuma frota concluída no recorte.</span>'}</span></span>`;
 const delta=value=>[value>0?'+'+fmt(value,0):fmt(value,0),'',value<0?'red':value>0?'green':''];
 const fleetCard=curveComparison('Frotas','truck',[
  ['Programadas',fmt(due,0),fmt(fleets.size,0)+' no plano'],['Concluídas',completedField],['Desvio',...delta(completedCount-due)]
 ]);
 const taskCard=curveComparison('Atividades','checklist',[
  ['Planejadas',fmt(dueTasks,0),fmt(scheduled.length,0)+' no plano'],['Realizadas',fmt(doneTasks,0)],['Desvio',...delta(doneTasks-dueTasks)]
 ]);
 return panel('Planejado × realizado até hoje',
  `<div class="curve-comparisons">${fleetCard}${taskCard}</div>`,tools,
  tvMode?'':'Frotas e atividades contam pela conclusão. O avanço físico usa o backlog em horas.');
}
function bindCompletedFleets(content){
 const entry=content.querySelector('#curve-completion');
 if(!entry)return;
 const trigger=entry.querySelector('button'), list=entry.querySelector('#curve-completed-fleets');
 let pinned=false;
 const open=value=>{list.hidden=!value;trigger.setAttribute('aria-expanded',String(value));};
 entry.addEventListener('pointerenter',event=>{if(event.pointerType==='mouse')open(true);});
 entry.addEventListener('pointerleave',()=>{if(!pinned&&!list.contains(document.activeElement))open(false);});
 entry.addEventListener('focusout',event=>{
  if(!pinned&&!entry.contains(event.relatedTarget)&&!entry.matches(':hover'))open(false);
 });
 trigger.addEventListener('click',()=>{pinned=!pinned;open(pinned);});
 entry.addEventListener('keydown',event=>{
  if(event.key!=='Escape'||list.hidden)return;
  event.preventDefault();
  pinned=false;open(false);trigger.focus();
 });
}
function dashboardDelays(rows,reforms){
 return delayedFleets(rows).sort((a,b)=>
  compareReformPriority(reforms.get(a.row.fleet),reforms.get(b.row.fleet))||delayOrder(a,b));
}
// ---- Acompanhamento: apontamento defasado, novas datas prometidas, causas (V6.9.0) ----------------------------------
const followIndexes=new WeakMap();
function follow(){
 let index=followIndexes.get(data);
 if(!index){
  index={stale:new Map((data.stale_updates||[]).map(item=>[item.id,item])),promises:new Map((data.commitments||[]).map(item=>[item.activity,item])),
   delays:new Map((data.delay_stages||[]).map(item=>[item.id,item]))};
  followIndexes.set(data,index);
 }
 return index;
}
const goals=()=>targetsOf(data.config);
const hoursText=hours=>hours+(hours===1?' h útil':' h úteis');
// Etapas atrasadas e abertas do recorte, com a causa declarada, e as etapas sem apontamento recente.
function followScope(rows){
 const ids=new Set(rows.map(row=>row.id));
 return {delays:(data.delay_stages||[]).filter(item=>ids.has(item.id)),stale:(data.stale_updates||[]).filter(item=>ids.has(item.id))};
}
function followChips(row){
 const chips=[], stale=follow().stale.get(row.id), promise=follow().promises.get(row.id);
 if(stale&&!done(row))chips.push(chip('Sem apontamento há '+hoursText(stale.hours),'muted'));
 if(promise&&!done(row))chips.push(promise.status==='active'?chip('Nova data · '+date(promise.promised_end),'blue'):chip('Data vencida · '+date(promise.promised_end),'red'));
 if(row.queued)chips.push(chip('Aguardando envio','amber'));
 return chips.join('');
}
const canPromise=row=>can('edit')&&overdue(row)&&!done(row)&&data.baseline?.plan.rows.some(item=>item.id===row.id);
const promiseButton=row=>canPromise(row)?btn(follow().promises.has(row.id)?'Alterar data prometida':'Nova data prometida','promise-open','calendar','secondary',
 `data-id="${esc(row.id)}" aria-label="Nova data prometida · frota ${esc(row.fleet)} etapa ${esc(row.stage)}"`):'';
function promiseHistory(promise){
 if(!promise)return '';
 const lines=[...promise.previous.map(item=>[item,true]),[promise,false]].map(([item,old])=>
  `<li${old?' class="muted"':''}>${date(item.promised_end)} · ${esc(item.reason)}${item.author?' · '+esc(userName(item.author)):''}${old?' (substituída)':' (em vigor)'}</li>`);
 return `<div class="promise-history"><strong>Datas prometidas até agora</strong><ul>${lines.join('')}</ul></div>`;
}
function openPromise(id){
 const row=scopeRows().find(item=>item.id===id);
 if(!row||!canPromise(row))return;
 const promise=follow().promises.get(id), end=approvedDeadline(row);
 pageDetail('Nova data prometida · frota '+esc(row.fleet),`<p class="panel-copy">Etapa ${esc(row.stage)} · ${esc(row.sector)} · prazo aprovado ${recordedDateTime(end)} · atrasada há ${delayAge(end)}.</p>
  ${promiseHistory(promise)}
  <div class="fields">${input('Nova data prometida','promised_end','','date',`required min="${data.today}"`)}
   ${select('Motivo do atraso','reason',goals().block_reasons,'','Escolha o motivo')}
   ${input('Detalhe (opcional)','note','','text','maxlength="200"')}</div>
  <p class="panel-copy">A data prometida não altera o plano aprovado. Ela fica registrada, aparece no relatório e conta como cumprida ou furada.</p>`,'Registrar nova data',async obj=>{
  if(!obj.reason)throw new Error('Escolha o motivo do atraso na lista.');
  const saved=await submit('commitment',{activity:id,promised_end:obj.promised_end,reason:obj.reason,note:obj.note,previous:promise?.id??null},
   'Nova data · frota '+row.fleet+' · etapa '+row.stage);
  dialog.close();
  if(saved.queued)note('Sem conexão com o servidor. A nova data ficou guardada neste aparelho e será enviada quando a rede voltar.');
  else{await load();note('Nova data prometida registrada.');}
 });
 dialog.querySelector('[name="reason"]').required=true;
}
function causeBars(items,{limit=0}={}){
 if(!items.length)return '<p class="empty">Nenhuma etapa atrasada no recorte.</p>';
 const peak=Math.max(...items.map(item=>item.hours),0.0001), shown=limit?items.slice(0,limit):items;
 return '<ol class="pareto">'+shown.map(item=>{
  const kind=item.cause==='Sem apontamento recente'||item.cause==='Sem motivo informado'?' is-unexplained':'';
  const open=`<button type="button" class="link-button" data-action="cause-detail" data-id="${esc(item.cause)}"><strong>${esc(item.cause)}</strong></button>`;
  return `<li class="pareto-row${kind}"><div class="pareto-head">${open}
   <span>${fmt(item.stages,0)} ${item.stages===1?'etapa':'etapas'} · ${fmt(item.hours,0)} h · ${fmt(item.share,0)}%</span></div>
   <span class="pareto-bar" role="img" aria-label="${esc(item.cause)}: ${fmt(item.share,0)}% das horas pendentes, acumulado ${fmt(item.cumulative,0)}%" style="--w:${item.hours/peak*100}%"><i></i></span>
   <small>Acumulado ${fmt(item.cumulative,0)}%</small></li>`;
 }).join('')+(limit&&items.length>limit?`<li class="pareto-more">+${fmt(items.length-limit,0)} ${items.length-limit===1?'causa':'causas'}</li>`:'')+'</ol>';
}
function curveCausesPanel(rows){
 const {delays}=followScope(rows), causes=pareto(delays);
 const sub='Etapas atrasadas e abertas, somadas em horas pendentes, pelo motivo que o responsável informou (nova data prometida ou impedimento). '+
  '"Sem apontamento recente" e "Sem motivo informado" são o que ninguém explicou.';
 return panel('Causas do atraso',causeBars(causes,{limit:tvMode?7:0}),delays.length?`<span class="action-fleet-total">${fmt(delays.length,0)} etapas</span>`:'',sub);
}
function openCause(cause){
 if(goToFleets({cause},'late'))return;
 const {delays}=followScope(filterRows(scopeRows())), rows=delays.filter(item=>item.cause===cause);
 const index=new Map(scopeRows().map(row=>[row.id,row]));
 pageDetail('Causa do atraso · '+esc(cause),table(['Etapa','Grupo','Atraso','Pendente','Data prometida',''],rows.map(item=>{
  const row=index.get(item.id);
  return ['<strong>Frota '+esc(item.fleet)+'</strong><small>Etapa '+esc(item.stage)+'</small>',esc(item.group||'—'),item.days_late+' d',fmt(item.hours,0)+' h',
   item.promised?date(item.promised)+(item.commitment==='missed'?' <b class="red">vencida</b>':''):'<span class="muted">Sem data</span>',row?promiseButton(row):''];
 })));
}
// Cobrança por equipamento: um cartão por frota com as contagens; as etapas ficam em "Ver etapas", com as ações de cada uma.
const openCollections=new Set();
function collectionFleets(items,index){
 const fleets=new Map();
 for(const item of items){
  const row=index.get(item.id);
  if(!row)continue;
  const entry=fleets.get(item.fleet)||{fleet:item.fleet,row,items:[]};
  entry.items.push({...item,row});
  fleets.set(item.fleet,entry);
 }
 return [...fleets.values()];
}
function collectionCard(entry,kind,position){
 const {fleet,row,items}=entry, key=kind+':'+fleet, region='collection-'+kind+'-'+position, open=openCollections.has(key);
 const none=items.filter(item=>kind==='late'&&!item.commitment).length, missed=items.filter(item=>item.commitment==='missed').length;
 const hours=sum(items.map(item=>item.hours)), oldest=Math.max(...items.map(item=>kind==='late'?item.days_late:item.hours));
 const owner=row.group&&row.group!==NO_GROUP?groupOwnerLine(row.group):'';
 const counts=kind==='late'?
  chip(fmt(none,0)+' sem nova data',none?'red':'muted')+chip(fmt(missed,0)+(missed===1?' data vencida':' datas vencidas'),missed?'red':'muted'):
  chip(fmt(items.length,0)+(items.length===1?' etapa sem apontamento':' etapas sem apontamento'),'amber');
 const figures=kind==='late'?
  `<strong class="red">Maior atraso · ${fmt(oldest,0)} d</strong><small>${fmt(hours,0)} h pendentes</small>`:
  `<strong>Sem apontamento há ${hoursText(oldest)}</strong><small>${items.some(item=>item.kind==='running')?'Há etapa em andamento':'Etapas não iniciadas'}</small>`;
 const stageRows=items.slice().sort((a,b)=>Number(a.stage)-Number(b.stage)||String(a.id).localeCompare(String(b.id))).map(item=>{
  const stage=`<strong>${esc(activityStageTitle(item.row))}</strong>`;
  if(kind==='stale')return [stage,hoursText(item.hours),item.kind==='running'?'Em andamento':'Não iniciada',
   can('edit')?btn('Apontar','actual-edit','edit','secondary',`data-id="${esc(item.id)}" aria-label="Apontar frota ${esc(fleet)} etapa ${esc(item.stage)}"`):''];
  const known=item.source==='nenhum'||item.source==='defasado'?'':item.cause;
  const situation=item.commitment==='missed'?`<b class="red">Prometida para ${date(item.promised)}: venceu</b>${known?'<small>'+esc(known)+'</small>':''}`:
   `<b>Sem nova data</b>${known?'<small>'+esc(known)+'</small>':''}`;
  return [stage,`<b class="red">${item.days_late} d</b><small>${fmt(item.hours,0)} h pendentes</small>`,situation,promiseButton(item.row)];
 });
 const head=kind==='late'?['Etapa','Atraso','Situação','']:['Etapa','Sem apontamento há','Situação',''];
 return `<article class="collection-fleet is-${kind}" aria-label="Frota ${esc(fleet)}">
  <div class="collection-fleet-main">
   <div class="collection-fleet-identity"><h4>Frota ${esc(fleet)}</h4><span>${esc(row.equipment)}</span>
    <small>${esc([...new Set([row.group,row.class].filter(Boolean))].join(' · '))}</small>${owner}</div>
   <div class="collection-fleet-counts">${counts}</div>
   <div class="collection-fleet-figures">${figures}</div>
   <div class="collection-fleet-controls">${btn(open?'Recolher etapas':'Ver etapas','collection-stages','chevron','secondary collection-toggle',
    `data-id="${esc(key)}" aria-expanded="${open}" aria-controls="${region}" aria-label="Ver etapas da frota ${esc(fleet)}"`)}</div>
  </div>
  <div class="collection-stages" id="${region}"${open?'':' hidden'}>${table(head,stageRows)}</div></article>`;
}
function collectionSection(title,sub,entries,kind){
 if(!entries.length)return '';
 const limit=tvMode?entries.length:8, cards=entries.map((entry,position)=>collectionCard(entry,kind,position));
 const extra=cards.slice(limit), shown=openCollections.has('more:'+kind);
 return `<section class="collection-block" data-kind="${kind}"><h3>${esc(title)} <span class="muted">(${fmt(entries.length,0)} ${entries.length===1?'frota':'frotas'})</span></h3>
  ${sub?`<p class="panel-copy">${esc(sub)}</p>`:''}<div class="collection-fleets">${cards.slice(0,limit).join('')}</div>
  ${extra.length?`<div class="collection-fleets collection-extra" id="collection-more-${kind}"${shown?'':' hidden'}>${extra.join('')}</div>
   ${btn((shown?'Mostrar menos':'Mostrar as outras '+fmt(extra.length,0)+(extra.length===1?' frota':' frotas')),'collection-more','chevron','secondary',
    `data-id="more:${kind}" aria-expanded="${shown}" aria-controls="collection-more-${kind}"`)}`:''}</section>`;
}
function toggleCollection(button){
 const region=document.getElementById(button.getAttribute('aria-controls'));
 if(!region)return;
 const open=region.hidden;
 region.hidden=!open;
 button.setAttribute('aria-expanded',String(open));
 const key=button.dataset.id, more=key.startsWith('more:');
 if(more){
  const count=region.children.length;
  button.querySelector('span').textContent=open?'Mostrar menos':'Mostrar as outras '+fmt(count,0)+(count===1?' frota':' frotas');
 }else button.querySelector('span').textContent=open?'Recolher etapas':'Ver etapas';
 if(open)openCollections.add(key);else openCollections.delete(key);
}
// Cobrança em quatro números: o que ainda não tem nova data, o que a data prometida não cumpriu, o que está em vigor e o que ninguém apontou.
function collectionSummary(tally,stale){
 return `<div class="collection-summary">${chip(fmt(tally.none,0)+' sem nova data',tally.none?'red':'green')}${chip(fmt(tally.missed,0)+' datas vencidas',tally.missed?'red':'green')}
  ${chip(fmt(tally.active,0)+' datas em vigor','blue')}${chip(fmt(stale.length,0)+' sem apontamento',stale.length?'amber':'green')}</div>`;
}
function curveCollectionPanel(rows){
 const {delays,stale}=followScope(rows), tally=collection(delays), index=new Map(rows.map(row=>[row.id,row]));
 const byLate=collectionFleets([...tally.uncommitted,...tally.broken],index)
  .sort((a,b)=>Math.max(...b.items.map(item=>item.days_late))-Math.max(...a.items.map(item=>item.days_late))||
   sum(b.items.map(item=>item.hours))-sum(a.items.map(item=>item.hours))||compareFleets(a.fleet,b.fleet));
 const byStale=collectionFleets(stale,index)
  .sort((a,b)=>Math.max(...b.items.map(item=>item.hours))-Math.max(...a.items.map(item=>item.hours))||compareFleets(a.fleet,b.fleet));
 const summary=collectionSummary(tally,stale);
 const body=summary+collectionSection('Prazos a cobrar','Frotas com etapa atrasada sem nova data prometida ou com a data prometida vencida.',byLate,'late')+
  collectionSection('Sem apontamento recente','Frotas com etapa aberta que ninguém atualiza há mais tempo do que o limite das metas.',byStale,'stale');
 return panel('Cobrança de prazos e apontamentos',byLate.length||byStale.length?body:'<p class="empty">Nada a cobrar no recorte.</p>');
}
function curveGraph(){
 return `<section class="panel curve-hero" aria-labelledby="curve-chart-title">
  <div class="curve-heading"><h2 id="curve-chart-title">${!tvMode&&filters().curveMode==='weekly-flow'?'Evolução física semanal':'Evolução física acumulada'}</h2><small>Data de corte · ${esc(data.today.split('-').reverse().join('/'))}</small></div>
  <div id="chart" aria-live="polite"><p class="empty">Carregando evolução física…</p></div>
  
 </section>`;
}
function curveSectorPanel(){
 return panel('Atrasos por equipe','<div id="curve-sector-progress" aria-live="polite"><p class="empty">Carregando avanço por equipe…</p></div>','',
  'A barra verde mostra o realizado. A marca azul indica o previsto até hoje.');
}
function curveGroupPanel(sub=''){
 return panel('Atrasos por grupo','<div id="curve-group-ranking" aria-live="polite"><p class="empty">Carregando avanço por grupo…</p></div>','',sub);
}
const PODIUM_VIEWS=[['group','Por grupo'],['team','Por equipe']];
let podiumView='group';
const podiumPlaceholder=(id,hidden=false)=>`<div id="curve-podium-${id}" aria-live="polite"${hidden?' hidden':''}><p class="empty">Carregando pódio…</p></div>`;
function curvePodiumPanel(){
 const buttons=PODIUM_VIEWS.map(([id,label])=>`<button type="button" data-action="curve-podium-view" data-id="${id}"
  aria-controls="curve-podium-${id}" aria-pressed="${podiumView===id}">${label}</button>`).join('');
 const views=PODIUM_VIEWS.map(([id])=>podiumPlaceholder(id,podiumView!==id)).join('');
 return panel('Pódio dos responsáveis',views,`<div class="lens-tabs" role="group" aria-label="Agrupar pódio">${buttons}</div>`,
  'Avanço físico até '+date(data.today));
}
function tvPodiumPanel(section,dimension){
 return panel(TV_SECTIONS[section].title,podiumPlaceholder(dimension),'','Avanço físico até '+date(data.today));
}
function setCurvePodiumView(id){
 if(!PODIUM_VIEWS.some(([key])=>key===id))return;
 podiumView=id;
 for(const [key] of PODIUM_VIEWS){
  document.getElementById('curve-podium-'+key).hidden=key!==id;
  document.querySelector(`[data-action="curve-podium-view"][data-id="${key}"]`).setAttribute('aria-pressed',String(key===id));
 }
}
function curvePodium(series,dimension){
 const byTeam=dimension==='team';
 const entries=Object.entries(series||{}).flatMap(([id,item])=>{
   const registered=byTeam?teamOwner(id):groupOwner(id), owner=registered?.owner;
   if(!(item.denominator>0)||(!byTeam&&!owner))return [];
   const plannedWeight=byTeam?physicalToToday(item.planned):item.planned_hours;
   if(!(plannedWeight>=8))return []; // minimum 8 approved equivalent hours due by cutoff; zero completions still count
   const label=byTeam?delayTeamLabel(id):id;
   const planned=(byTeam?physicalToToday(item.planned):item.planned_hours)/item.denominator*100;
   const realized=(byTeam?physicalToToday(item.real):item.realized_hours)/item.denominator*100;
   return [{id,label,owner,planned,realized,gap:Math.round((realized-planned)*10)/10,count:item.completed_activities}];
  }).sort((a,b)=>b.gap-a.gap||b.count-a.count||natural.compare(a.label,b.label)||natural.compare(a.id,b.id)).slice(0,4);
 if(!entries.length)return '<p class="empty">'+(byTeam?'Nenhuma equipe alocada no plano aprovado para este recorte.':
  'Nenhum grupo com responsável cadastrado e avanço comparável neste recorte.')+'</p>';
 const metric=(label,value,tone)=>`<div class="podium-meter"><span>${label}</span>${progressMeter(value,100,tone)}<b>${fmt(value)}%</b></div>`;
 return `<ol class="curve-podium-grid">${entries.map(({id,label,owner,planned,realized,gap,count},index)=>
  `<li class="curve-podium-card" data-podium-label="${esc(id)}">
   <span class="podium-rank" aria-label="${index+1}º lugar">${index+1}º</span>
   <div class="podium-identity"><h3>${esc(owner||label)}</h3><p>${esc(owner?label:'Responsável a definir')}</p></div>
   <div class="podium-gap ${gap>0?'green':gap<0?'amber':'muted'}"><small>Desvio</small><strong>${gap>0?'+':''}${fmt(gap||0)} p.p.</strong></div>
   <div class="podium-comparison">${metric('Planejado',planned,'planned')}${metric('Realizado',realized,'realized')}</div>
   <p class="podium-activities">${icon('check')} <span><strong>${fmt(count,0)}</strong> ${count===1?'atividade concluída':'atividades concluídas'}</span></p>
  </li>`).join('')}</ol>
  <p class="panel-copy podium-note">Mínimo de 8 horas equivalentes previstas até o corte. Ordem pelo desvio em pontos percentuais; empate pelo total concluído.${byTeam?' O resultado de cada etapa é atribuído à equipe do plano aprovado.':''}</p>`;
}
// ---- Fila por box (V6.9.5) ---------------------------------------------------------------------------------------------------
// Solicitações e elegibilidade são separadas; um recorte de frotas não informa a capacidade livre global.
const queueBoxes=()=>summarizeQueue(data.box_pressure,goals(),Date.now()).map(item=>data.scope?{...item,free:null,level:item.waiting.length?'queue':'none'}:item);
function waitBand(entry,days){
 const critical=days*1440, attention=Math.ceil(critical/2);
 const dated=Number.isFinite(officeTime(queueSince(entry)));
 if(!dated)return {tone:'unknown',label:'Sem referência',time:'—'};
 const tone=entry.minutes>=critical?'critical':entry.minutes>=attention?'watch':'recent';
 return {tone,label:{critical:'Prolongada',watch:'Atenção',recent:'Recente'}[tone],time:waitText(entry.minutes)};
}
function queueLegend(days){
 const half=waitText(Math.ceil(days*720));
 return `<div class="wait-legend" aria-label="Faixas de espera"><span class="wait-recent">Recente · abaixo de ${esc(half)}</span>
  <span class="wait-watch">Atenção · a partir de ${esc(half)}</span><span class="wait-critical">Prolongada · a partir de ${fmt(days,0)} d</span></div>`;
}
// "Liberada para o Box 1 há 14 d" (predecessoras cumpridas) ou, sem predecessoras, "Aguardando entrada no Box 1 há 14 d".
const releaseText=wait=>!Number.isFinite(officeTime(queueSince(wait)))?'Aguardando entrada em '+boxName(wait.box)+' · início da espera não registrado':(wait.queued_at?'Na fila de ':wait.released_at?'Liberada para ':'Aguardando entrada em ')+boxName(wait.box)+' há '+waitText(wait.minutes)+(wait.estimated?' · estimativa':'');
// O que o ocupante do box está fazendo: sem andamento, ele segura a vaga e a fila inteira espera.
function occupantNote(fleet){
 const rows=scopeRows().filter(row=>row.fleet===fleet&&activityOpen(row));
 if(rows.some(inExecution)){
  const stale=(data.stale_updates||[]).find(item=>item.fleet===fleet);
  return stale?'sem apontamento há '+fmt(stale.hours,0)+' h úteis':'';
 }
 return rows.some(row=>data.operation_blockers?.[row.id])?'parada aguardando predecessora':'sem atividade em andamento';
}
// Linha compacta, com acesso direto ao apontamento e entrada manual (quando elegível).
function queueEditButton(entry,box=''){
 const id=entry.planned_id||entry.activity;
 const row=id&&data.tasks.find(r=>r.id===id);
 return !tvMode&&can('edit')&&row?btn('Apontar','maintenance-manage','edit','secondary queue-edit',`data-id="${esc(id)}" aria-label="Apontar atividade da frota ${esc(entry.fleet)}"`)+(data.reform_queue?fleetQueueControl(entry.fleet,id,box):''):'';
}
function queueTicket(entry,rank,assets,days,box,progress,destinationMissing=false){
 const band=waitBand(entry,days);
 if(tvMode){
  const routine=entry.routine;
  const returning=routine?.paused&&routine.removed_from_box;
  const task=data.tasks.find(row=>row.id===(entry.planned_id||entry.activity));
  const stage=routine?.name||task?.activity||task?.title||task?.sector||(task?.stage?'Etapa '+task.stage:'Etapa a confirmar');
  const reason=destinationMissing||entry.destination_review?'Revisar destino':entry.awaiting_entry?'Confirmar entrada':
   returning&&!routine.ready_at?(routine.impediment||'Aguardando retomada'):
   entry.canEnter?(entry.recommended_now?'Próxima recomendada':returning?'Pode retornar':'Pode entrar'):
   entry.entry_reason||routine?.impediment||entry.reason||queueStateText(entry);
  const wait=band.time==='—'?'Sem horário':(entry.estimated?'≈ ':'')+band.time;
  return `<li class="queue-ticket tv-queue-ticket wait-${band.tone}" data-fleet="${esc(entry.fleet)}">
   <div class="tv-queue-ticket-head"><span>${rank?`<small class="ticket-rank">${rank}º</small> `:''}<strong>${esc(entry.fleet)}</strong></span><b class="tv-queue-ticket-time">${esc(wait)}</b></div>
   <span class="tv-queue-ticket-stage">${esc(stage)}</span><small data-tv-field="reason" class="tv-queue-ticket-reason">${esc(reason)}</small></li>`;
 }
 const asset=assets.get(entry.fleet)||{};
 const identity=data.role==='tv'?`<strong>${esc(entry.fleet)}</strong>`:btn(entry.fleet,'fleet-passport','','office-fleet-link',`data-id="${esc(entry.fleet)}" aria-label="Abrir passaporte da frota ${esc(entry.fleet)}" title="Abrir passaporte"`);
 const name=asset.equipment?.trim()||missingEquipmentName;
 if(entry.routine){
  const routine=entry.routine;
  const order=(data.routine_orders||[]).find(o=>o.id===routine.order);
  const stages=order?.stages?.filter(s=>s.status!=='Cancelada')||[];
  const doneCount=stages.filter(s=>s.status==='Encerrada').length;
  const start=entry.canEnter&&routine.status==='Programada';
  const manage=!tvMode&&can('edit')&&order?btn(start?'Entrar e iniciar':'Apontar','maintenance-manage','edit','secondary queue-edit',`data-id="${esc(routine.order)}" data-stage="${routine.stageIndex}"`):'';
  const availability=entry.canEnter?'Pode entrar':entry.entry_reason||'Aguarda liberação';
  const reason=routine.paused&&routine.removed_from_box?(routine.ready_at?'Pronta para retornar · '+availability:routine.impediment||'Aguardando retomada'):availability;
  return `<li class="queue-ticket queue-equipment wait-${band.tone}" data-fleet="${esc(entry.fleet)}" title="${esc(reason)}">
   <span class="ticket-rank">${rank}º</span><img data-tv-field="image" class="ticket-fleet-art" src="${esc(fleetArt(asset))}" alt="" width="34" height="24">
   <div class="ticket-name">${identity}</div>
   <div class="queue-description"><small class="queue-model" data-tv-field="model">${esc(name)}</small>${routineTag(routine.type)}<small title="${esc(routine.name)}">${esc(routine.name)}</small><small data-tv-field="reason" class="${entry.canEnter?'':'amber'}">${esc(reason)}</small>${queueHint(data,box,entry)?`<small>${esc(queueHint(data,box,entry))}</small>`:''}</div>
   <span data-tv-field="progress" class="ticket-physical" title="Avanço da atividade">${fmt(routine.pct,1)}%</span>
   <div class="ticket-time"><strong>${esc(band.time)}</strong>${stages.length?`<small data-tv-field="activities" class="ticket-progress">${doneCount}/${stages.length} ativ.</small>`:''}</div>
   ${manage?`<div class="ticket-actions">${manage}</div>`:''}</li>`;
 }
 const status=entry.awaiting_entry?AWAITING_ENTRY:entry.canEnter?'Pode entrar':entry.entry_reason||'Aguarda vaga';
 const edit=queueEditButton(entry,box);
 const enter=entry.awaiting_entry?(flowEdit()?confirmOfficeEntry({fleet:entry.fleet,box}):''):entry.canEnter&&flowEdit()?btn('Entrar','box-enter','','secondary queue-entry',`data-id="${esc(entry.fleet)}" data-box="${esc(box)}" aria-label="Registrar entrada da frota ${esc(entry.fleet)}"`):'';
 const blockedRow=data.tasks.find(r=>r.id===(entry.planned_id||entry.activity));
 const alerts=blockedRow?activeImpediments([rowOf(blockedRow)],done):[];
 return `<li class="queue-ticket queue-equipment wait-${band.tone}" data-fleet="${esc(entry.fleet)}" title="${esc(status)}">
  <span class="ticket-rank">${rank}º</span><img data-tv-field="image" class="ticket-fleet-art" src="${esc(fleetArt(asset))}" alt="" width="34" height="24" decoding="async">
  <div class="ticket-name"><span class="imp-identity">${identity}${impedimentBadge(alerts)}${entry.exceptional?`<small title="Liberação excepcional autorizada">LIB. EXC.</small>`:''}</span></div>
   <div class="queue-description"><small class="queue-model" data-tv-field="model">${esc(name)}</small>${routineTag('Reforma')}${queueDetailsHtml(data,entry)}<small class="queue-current-state">${esc(queueStateText(entry))}</small>${entry.entry_reason?`<small data-tv-field="reason" class="amber" title="Motivo automático: ${esc(entry.entry_reason)}">${esc(entry.entry_reason)}</small>`:entry.staff_people?.length?`<small data-tv-field="reason" title="Equipe sugerida">${esc(technicianList(entry.staff_people))}</small>`:''}${queueHint(data,box,entry)?`<small>${esc(queueHint(data,box,entry))}</small>`:''}${alerts.length?`<small data-tv-field="reason" class="queue-registered-impediment" title="${esc(impedimentLabel(alerts))}">Impedimento registrado: ${esc(impedimentLabel(alerts))}</small>`:''}</div>
  <span data-tv-field="progress" class="ticket-physical" data-fleet-progress="${esc(entry.fleet)}" data-progress-card title="Avanço físico geral da frota">—</span>
  <div class="ticket-time"><strong>${esc(band.time)}</strong>${progress?`<small data-tv-field="activities" class="ticket-progress" title="Atividades concluídas / total">${progress.done}/${progress.total} ativ.</small>`:''}</div>
  ${edit||enter?`<div class="ticket-actions">${edit}${enter}</div>`:''}</li>`;
}
let queueSortMode='admission';
const occupancyExpanded=new Set();
const queueExpandedBoxes=new Set();
const stayExpandedBoxes=new Set();
const cardPrefs=()=>cardSettings(data?.layout?.tv?.cards);
const queuePreviewLimit=3;
function queueDisplayOrder(waiting,mode){
 const ranked=waiting.map((entry,index)=>({entry,rank:index+1}));
 return mode==='wait'?ranked.sort((a,b)=>b.entry.minutes-a.entry.minutes||a.rank-b.rank):ranked;
}
function listPreview(entries,expandedSet,key,limit=queuePreviewLimit){
 const expanded=expandedSet.has(String(key));
 return {expanded,visible:expanded?entries:entries.slice(0,limit),hidden:Math.max(0,entries.length-limit),total:entries.length};
}
function moreButton(actionBase,key,hidden,expanded){
 if(!hidden&&!expanded)return '';
 const unit=actionBase==='tv-queue'?(hidden===1?' frota':' frotas'):'';
 const label=expanded?'Mostrar menos':'Mostrar mais'+(hidden?` (${fmt(hidden,0)}${unit})`:'');
 return `<li class="queue-more"><button type="button" class="btn secondary queue-more-button" data-action="${actionBase}-${expanded?'less':'more'}" data-id="${esc(key)}" aria-expanded="${expanded}">${label}</button></li>`;
}
function queueStation(flow,assets,days,progressByFleet=new Map(),chunk=null){
 const {box,waiting,occupants,level}=flow;
 const ranked=chunk?chunk.entries:queueDisplayOrder(waiting,tvMode?'admission':queueSortMode);
 const preview=tvMode?{visible:ranked,hidden:0,expanded:false}:listPreview(ranked,queueExpandedBoxes,box.id,cardPrefs().limits.webQueue);
 const list=preview.visible.map(({entry,rank})=>queueTicket(entry,tvMode&&waiting.length===1?null:rank,assets,days,box.id,progressByFleet.get(entry.fleet),box.missing)).join('')||'<li class="queue-empty">Sem frota em fila</li>';
 const heading=`<li class="box-queue-row queue-station${tvMode?' tv-queue-box':''}" data-frame-limit="${cardPrefs().autoQueue?Math.min(queuePreviewLimit,cardPrefs().limits.tvQueue):cardPrefs().limits.tvQueue}" data-box="${esc(box.id)}" data-level="${level}">
  <header><strong>${esc(boxName(box.id))}</strong><b>${fmt(waiting.length,0)} em fila${chunk&&chunk.count>1?` · ${chunk.part+1}/${chunk.count}`:''}</b></header>`;
 if(tvMode)return `${heading}<ul class="queue-tickets">${list}</ul></li>`;
 const stats=queueWaitStats(waiting), ready=waiting.filter(entry=>entry.canEnter).length;
 const blocked=waiting.filter(entry=>entry.queue_state==='blocked').length;
 const upcoming=(data.box_queue?.[box.id]||[]).filter(entry=>!entry.queue_explicit&&!entry.late&&entry.planned_start&&!waiting.some(item=>item.fleet===entry.fleet));
 const longest=waiting.reduce((max,e)=>Math.max(max,Number.isFinite(officeTime(queueSince(e)))?e.minutes:-1),-1);
 return `${heading}
  <div class="station-occupancy">${box.missing?'Destino indisponível · altere o box da espera':!box.capacity?'Inativo':data.scope?`${occupants.filter(p=>!p.inferred).length} posição(ões) confirmada(s) no seu escopo · capacidade cadastrada ${box.capacity}`:`${occupants.filter(p=>!p.inferred).length}/${box.capacity} confirmadas${occupants.some(p=>p.inferred)?' · '+occupants.filter(p=>p.inferred).length+' sugerida(s)':''}`}</div>
  ${occupants.length?`<small class="station-occupancy">${esc(occupants.map(p=>p.fleet).join(' · '))}</small>`:''}
  ${upcoming.length?`<details class="station-upcoming"><summary>Próximas entradas</summary>${upcoming.map(e=>`<small>${esc(e.fleet)} · ${date(e.planned_start.slice(0,10))}</small>`).join('')}</details>`:''}
  <div class="station-mini-metrics"><span>${stats.estimated?'Idade média estimada':'Idade média da solicitação'} <b>${stats.average===null?'—':esc(waitText(stats.average))}</b></span><span>Solicitação mais antiga <b>${longest<0?'—':esc(waitText(longest))}</b></span>${blocked?`<span>Liberação pendente <b>${blocked}</b></span>`:''}</div>
  ${ready?`<div class="station-ready" role="status">${esc(admissionSummary(ready,data.scope?null:data.box_admission?.[box.id]?.free_slots))}</div>`:''}
  <ul class="queue-tickets">${list}${moreButton('tv-queue',box.id,preview.hidden,preview.expanded)}</ul></li>`;
}
function queueWaitStats(waiting){
 const byFleet=new Map();
 for(const entry of waiting){
  const dated=Number.isFinite(officeTime(queueSince(entry)));
  const minutes=dated?entry.minutes:null;
  if(!byFleet.has(entry.fleet)||minutes!==null&&(byFleet.get(entry.fleet).minutes??-1)<minutes)byFleet.set(entry.fleet,{minutes,estimated:!entry.queued_at&&!entry.queue_since});
 }
 const known=[...byFleet.values()].filter(value=>value.minutes!==null);
 return {count:byFleet.size,dated:known.length,estimated:known.filter(value=>value.estimated).length,average:known.length?Math.round(sum(known.map(value=>value.minutes))/known.length):null};
}
function tvQueueSummary(boxes,days){
 const queued=boxes.filter(flow=>flow.waiting.length);
 if(!queued.length)return panel('Fila por box','<p class="empty">Nenhuma solicitação aguardando entrada.</p>');
 const cards=queued.map(flow=>queueStation(flow,null,days)).join('');
 return panel('Fila por box','<ul class="box-queue compact-queue-grid tv-queue-grid">'+cards+'</ul>');
}
const QUEUE_FOLLOWUP_STATUS={
 awaiting_registration:'Espera a registrar',blocked:'Aguardando liberação',in_box:'Em um box',
 presence_review:'Presença a conferir',missing_box:'Sem box compatível',
 suspended:'Atendimento suspenso',removed:'Espera retirada'
};
function queueFollowupPanel(showOpen){
 const entries=Object.values(data.reform_queue_followup||{}).sort((a,b)=>
  Number(Boolean(b.can_enqueue))-Number(Boolean(a.can_enqueue))||compareFleets(a.fleet,b.fleet));
 if(!entries.length)return '';
 const tasks=new Map(data.tasks.map(row=>[row.id,row]));
 const item=entry=>{
  const task=tasks.get(entry.activity);
  const title=task?activityStageTitle(task):entry.stage?'Etapa '+entry.stage:'Conferir etapas em aberto';
  const status=QUEUE_FOLLOWUP_STATUS[entry.status]||'Conferir atendimento';
  const locations=[entry.current_box?'Presença em '+boxName(entry.current_box):'',entry.box&&entry.box!==entry.current_box?'Box da etapa '+boxName(entry.box):''].filter(Boolean).join(' · ');
  const enqueue=entry.can_enqueue&&task&&can('edit');
  const register=enqueue?btn('Registrar espera','reform-queue','list','secondary',
   `data-kind="queue_enqueue" data-id="${esc(entry.fleet)}" data-activity="${esc(entry.activity)}" data-box="${esc(entry.box)}" aria-label="Registrar espera da frota ${esc(entry.fleet)}"`):'';
  const consult=task&&canView('actions')?btn('Consultar etapa','actual','info','secondary',`data-id="${esc(task.id)}"`):'';
  const name=equipmentName(data,entry.fleet);
  return `<li class="queue-followup-item" data-followup-fleet="${esc(entry.fleet)}"><div class="queue-followup-identity">
   <strong>Frota ${esc(entry.fleet)}</strong>${name?`<small>${esc(name)}</small>`:''}
   </div><div class="queue-followup-stage"><strong>${esc(title)}</strong>${locations?`<small>${esc(locations)}</small>`:''}</div>
   <div class="queue-followup-condition"><strong>${esc(status)}</strong><small>${esc(entry.reason||'Confira a etapa e a posição da frota.')}</small></div>
   ${register||consult?`<div class="actions no-print">${register}${consult}</div>`:''}</li>`;
 };
 return `<details id="office-queue-followup" class="queue-followup"${(queueFollowupExpanded??showOpen)?' open':''}>
  <summary>Reformas fora da fila ativa <b>${entries.length}</b></summary>
  <p class="panel-copy">Confira a próxima etapa, o box e a ação disponível.</p>
  <ul class="queue-followup-list" tabindex="0" aria-label="Reformas fora da fila ativa">${entries.map(item).join('')}</ul>
 </details>`;
}
function boxQueuePanel(model=buildOfficeModel(scopeRows()),{followup=true}={}){
 const days=goals().queue_days;
 const boxes=boxFlowData(model,true).sort((a,b)=>b.press.oldest-a.press.oldest||b.waiting.length-a.waiting.length||natural.compare(a.box.id,b.box.id));
 model.queueCounts=new Map(boxes.map(flow=>[flow.box.id,flow.waiting.length]));
 if(tvMode)return tvQueueSummary(boxes,days);
 const progressByFleet=new Map();
 for(const row of model.scope){
  if(!progressByFleet.has(row.fleet))progressByFleet.set(row.fleet,{done:0,total:0});
  const count=progressByFleet.get(row.fleet);count.total++;if(done(row))count.done++;
 }
 // Tela normal: cartão só para box com fila real. A contagem de cadastrados continua disponível.
 const active=boxes.filter(flow=>flow.waiting.length);
 const cards=active.map(flow=>queueStation(flow,model.equipment,days,progressByFleet));

 const total=queueTotals(boxes);
 const links=(cards.length?`<label class="queue-order">Exibir por <select name="queueSortMode" aria-label="Ordenação visual da fila"><option value="admission"${queueSortMode==='admission'?' selected':''}>Ordem de entrada</option><option value="wait"${queueSortMode==='wait'?' selected':''}>Maior espera</option></select></label>`:'')+(total.fleets&&canView('actions')?btn('Ver frotas','kpi-go','list','secondary','data-target="actions" data-lens="queue"'):'')+(canView('office')&&page()!=='office'?btn('Abrir fluxo do box','kpi-go','arrow','secondary','data-target="office" data-section="fila"'):'');
 const primary=cards.length?`<div class="flow-queue-summary"><span><b>${total.fleets}</b> frotas em espera</span><span><b>${boxes.filter(b=>b.waiting.length).length}</b> boxes com fila</span><span><b>${boxes.filter(flow=>!flow.box.missing).length}</b> boxes cadastrados</span>${boxes.some(flow=>flow.box.missing)?`<span>${boxes.filter(flow=>flow.box.missing).length} destino(s) indisponível(is)</span>`:''}</div>`+queueLegend(days)+'<ul class="box-queue compact-queue-grid">'+cards.join('')+'</ul>':'<p class="empty">Nenhuma solicitação aguardando entrada.</p>';
 return panel('Fila por box',primary+(followup&&page()==='office'?queueFollowupPanel(!cards.length):''),links,
  pluralize(total.fleets,'frota esperando','frotas esperando')+' · Espera desde o registro na fila. Previsões legadas identificadas como estimativas. '+queueRule());
}
// ---- Curva S enxuta (V6.9.6): indicadores, gráficos, onde está o atraso e o fluxo do box --------------------------------------
// Cinco indicadores que levam a uma decisão; cada um abre a lista já filtrada (Ações) ou o fluxo do box.
function kpiLink(title,value,sub,glyph,color,attrs){
 return `<button type="button" class="kpi kpi-link" ${attrs}${hintAttr(title)}><span class="kpi-title">${title}${icon(glyph)}</span>
  <strong class="${color}">${value}</strong><small>${sub}</small></button>`;
}
function curveKpis(rows,delays){
 const late=rows.filter(row=>overdue(row)), hours=sum(sectorDelays(rows).map(([,item])=>item.hours));
 const running=new Set(rows.filter(productiveExecution).map(row=>row.fleet));
 const oldest=late.reduce((top,row)=>!top||approvedDeadline(row)<approvedDeadline(top)?row:top,null);
 const total=queueTotals(queueBoxes());
 const tile=(title,value,sub,glyph,color,attrs)=>tvMode?kpi(title,value,sub,glyph,color):kpiLink(title,value,sub,glyph,color,attrs);
 const lens='data-action="kpi-go" data-target="actions" data-lens="late"';
 return `<div class="grid kpis kpis-5" aria-label="Indicadores de atraso">
  ${tile('Frotas atrasadas',fmt(delays.length,0),'com atividade vencida em aberto','truck',delays.length?'red':'',lens)}
  ${tile('Frotas em execução',fmt(running.size,0),'com atividade produtiva','play',running.size?'blue':'','data-action="kpi-go" data-target="actions" data-lens="running"')}
  ${tile('Horas vencidas',fmt(hours,0)+' h','restantes nas atividades vencidas','time',hours?'red':'',lens)}
  ${oldest?tile('Maior atraso',esc(delayAge(approvedDeadline(oldest))),'frota '+esc(oldest.fleet)+' · '+esc(oldest.equipment||''),'calendar','amber',
   `data-action="fleet-drawer" data-id="${esc(oldest.fleet)}" data-view="late"`):
   tile('Maior atraso','—','nenhuma atividade vencida','calendar','','data-action="kpi-go" data-target="actions" data-lens="all"')}
  ${data.scope?'':tile('Boxes com fila alta',fmt(total.high,0),(total.boxes?'de '+fmt(total.boxes,0)+(total.boxes===1?' box com frota esperando':' boxes com frota esperando'):'nenhuma frota esperando box')+' · toda a oficina','box',total.high?'red':'',
   'data-action="kpi-go" data-target="office" data-section="fila"')}</div>`;
}
let curveLens='sector';
const CURVE_LENSES=[['sector','Equipe'],['group','Grupo'],['cause','Causa']];
// Setor, grupo e causa respondem à mesma pergunta (quem está atrasado e por quê): um painel só, com alternância.
function curveWhereParts(rows){
 const {delays}=followScope(rows), causes=pareto(delays);
 const keys={sector:'delay_team',group:'delay_group',cause:'delay_cause'};
 const lenses=CURVE_LENSES.filter(([id])=>layoutBlockVisible('curve',keys[id]));
 if(!lenses.length)return {tabs:'',body:''};
 if(!lenses.some(([id])=>id===curveLens))curveLens=lenses[0][0];
 const tabs=lenses.map(([id,label])=>`<button type="button" role="tab" id="curve-tab-${id}" data-action="curve-lens" data-id="${id}"
  aria-selected="${curveLens===id}" aria-controls="curve-lens-${id}">${label}</button>`).join('');
 const views={
  sector:'<p class="panel-copy">Equipes do planejamento aprovado, com os mesmos nomes do pódio.</p><div id="curve-sector-progress" aria-live="polite"><p class="empty">Carregando avanço por equipe…</p></div>',
  group:'<div id="curve-group-ranking" aria-live="polite"><p class="empty">Carregando avanço por grupo…</p></div>',
  cause:'<p class="panel-copy">Etapas atrasadas e abertas, somadas em horas pendentes, pelo motivo que o responsável informou. '+
   '“Sem apontamento recente” e “Sem motivo informado” são o que ninguém explicou.</p>'+causeBars(causes)
 };
 return {tabs:`<div class="lens-tabs" role="tablist" aria-label="Ver o atraso por">${tabs}</div>`,
  body:`<div class="lens-views">${lenses.map(([id])=>
   `<div role="tabpanel" id="curve-lens-${id}" aria-labelledby="curve-tab-${id}"${curveLens===id?'':' hidden'}>${views[id]}</div>`).join('')}</div>`};
}
function curveWhere(rows){
 const {tabs,body}=curveWhereParts(rows);
 return body?panel('Onde está o atraso',body,tabs):'';
}
// O resumo respeita grupo, classe e busca. Os atalhos filtram os cartões por equipe, grupo ou causa.
function actionOverviewRows(scope){
 const applied=filters(), query=searchKey(applied.search);
 return scope.filter(row=>(!applied.group||row.group===applied.group)&&(!applied.class||row.class===applied.class)&&matchesSearch(row,query));
}
// Regra R1 (12.6): concluir não retira a frota do box. Quem ainda está no box com a visita encerrada aparece aqui,
// com o tempo desde a conclusão; passado o prazo das Metas (exit_grace_hours), vira alerta. A retirada é sempre manual.
const canRegisterExit=()=>!tvMode&&operationAllowed(data,'edit');
function pendingExitsPanel(){
 const list=data.box_pending_exits||[];
 if(!list.length)return '';
 const late=list.filter(item=>item.overdue).length;
 const hours=value=>value<1?'menos de 1 h':value<48?fmt(value,0)+' h':fmt(value/24,0)+' dias';
 const rows=list.map(item=>`<li class="pending-exit${item.overdue?' is-late':''}">
   <span class="pending-exit-id"><strong>${esc(item.fleet)}</strong><small>${esc(boxName(item.box))}</small></span>
   <span class="pending-exit-time">${item.overdue?icon('alert'):icon('time')}<span>concluída há ${hours(item.waiting_hours)}</span></span>
   ${canRegisterExit()?btn('Registrar retirada','pending-exit','exit','secondary',`data-id="${esc(item.fleet)}" data-box="${esc(item.box)}"`):''}
  </li>`).join('');
 return `<section class="panel pending-exits${late?' has-late':''}" aria-labelledby="pending-exits-title">
  <div class="panel-head"><div><h2 id="pending-exits-title">${icon('box')} Concluídas, aguardando retirada do box <span class="count">${list.length}</span></h2>
  <p class="panel-copy">A conclusão não libera o box sozinha. ${late?`<strong>${pluralize(late,'frota passou','frotas passaram')} do prazo de ${fmt(goals().exit_grace_hours??4,0)} h.</strong> `:''}Registre a retirada quando a frota sair fisicamente.</p></div></div>
  <ul class="pending-exit-list">${rows}</ul></section>`;
}
function actionWhere(rows){
 const late=rows.filter(row=>overdue(row));
 const [team,impact]=sectorDelays(late,delayTeam)[0]||[];
 const cause=pareto(followScope(late).delays)[0];
 const group=late.reduce((counts,row)=>
  counts.set(row.group||NO_GROUP,(counts.get(row.group||NO_GROUP)||0)+1),new Map());
 const [groupName,groupCount]=[...group].sort((a,b)=>b[1]-a[1]||natural.compare(a[0],b[0]))[0]||[];
 const stat=(label,name,metric,key,id=name)=>`<button type="button" class="bottleneck-metric" data-action="bottleneck-filter"
  data-key="${key}" data-id="${esc(id)}" aria-label="${label}: ${esc(name)} · ${metric}"><small>${label}</small><strong>${esc(name)}</strong><span>${metric}</span>${icon('arrow')}</button>`;
 return `<section class="panel bottleneck" id="frota-where" aria-labelledby="bottleneck-title">
  <h2 id="bottleneck-title">${icon('alert')} Onde está o atraso</h2>
  ${late.length?`<div class="bottleneck-grid">
   ${impact?stat('Equipe com mais horas vencidas',delayTeamLabel(team),fmt(impact.hours)+' h','team',team):''}
   ${groupName?stat('Grupo com mais etapas vencidas',groupName,pluralize(groupCount,'etapa','etapas'),'group'):''}
   ${cause?stat('Principal causa',cause.cause,fmt(cause.hours)+' h','cause'):''}</div>`:
   '<p class="muted">Sem atividades vencidas.</p>'}</section>`;
}
function setCurveLens(id){
 if(!CURVE_LENSES.some(([key])=>key===id))return;
 curveLens=id;
 for(const tab of document.querySelectorAll('[data-action="curve-lens"]'))tab.setAttribute('aria-selected',String(tab.dataset.id===id));
 for(const view of document.querySelectorAll('.lens-views>[role=tabpanel]'))view.hidden=view.id!=='curve-lens-'+id;
}
// O critério de "fila alta" escrito na tela, com os valores das metas (Cadastros → Metas e tolerâncias).
const queueRule=()=>`Fila alta: ${fmt(goals().queue_fleets,0)} frotas ou mais, ou a mais antiga esperando ${fmt(goals().queue_days,0)} dias ou mais.`;
// Faixa do fluxo do box: quem está com fila e o caminho para o fluxo completo (Oficina 3D) e para a lista de frotas.
function operationMeasures(rows){
 return operationalMetrics(rows,plan(),data.today,row=>Boolean(row.actual_start&&!realInFuture(row.actual_start)),row=>done(row));
}
function laborPanel(rows){
 const m=operationMeasures(rows),hasPlan=Boolean(data.baseline),ratio=m.efficiency===null?'—':fmt(m.efficiency,1)+'%';
 const peak=Math.max(m.scheduled,m.recorded,m.earned,1);
 const meter=(label,v,cls,available)=>`<div class="measure-line"><span>${label}</span><b>${available?fmt(v,1)+' HH':'—'}</b><div class="measure-track"><i class="${cls}" style="width:${available?v/peak*100:0}%"></i></div></div>`;
 return panel('Esforço de mão de obra',`<div class="measure-kpis"><div><small>Planejadas até hoje</small><strong>${hasPlan?fmt(m.scheduled,1)+' HH':'—'}</strong></div><div><small>HH apontadas</small><strong>${m.hhCount?fmt(m.recorded,1)+' HH':'—'}</strong></div><div><small>Cobertura do apontamento</small><strong>${m.covered}/${m.started}</strong></div><div><small>Eficiência · amostra comparável</small><strong>${ratio}</strong></div></div><div class="measure-bars">${meter('HH planejadas até hoje',m.scheduled,'measure-plan',hasPlan)}${meter('HH apontadas',m.recorded,'measure-real',m.hhCount>0)}${meter('HH padrão equivalentes · amostra',m.earned,'measure-earned',m.paired>0)}</div><p class="panel-copy">Eficiência = HH padrão (duração programada × executantes × avanço) / HH apontadas nas mesmas ${m.paired} atividades. ${m.covered<m.started?'Cobertura parcial; não extrapolar para toda a reforma. ':''}Backlog físico não é HH. O planejado inclui as cargas do dia de hoje.</p>`,'','HH conferidas ou intervalos individuais com cobertura integral. Ausência de registro não é zero.');
}
// Keep active events separate from historical losses and simulated constraints.
function impedimentBadge(entries){
 if(!entries?.length)return '';
 const label='Impedimento ativo: '+impedimentLabel(entries);
 return `<span class="imp-alert${entries.every(e=>e.scope==='partial')?' imp-partial':''}" role="img" aria-label="${esc(label)}" title="${esc(label)}">!</span>`;
}
function impedimentPanel(rows){
 const entries=activeImpediments(rows,done), fleets=impedimentsByFleet(entries), known=entries.filter(e=>e.hours!==null);
 const cards=entries.map(e=>{
  const r=e.row, pos=data.box_positions?.[r.fleet], box=pos?.box&&!pos.inferred?pos.box:'', planned=r.box||r.required_box;
  const edit=!tvMode&&can('edit')?queueEditButton({fleet:r.fleet,activity:r.id}):'';
  return `<li class="imp-card"><header><img src="${esc(fleetArt(r))}" alt="" width="36" height="26"><div><strong>${esc(r.fleet)} ${impedimentBadge([e])}</strong><small>${esc(r.equipment||r.class||'Equipamento')}</small></div><b class="imp-duration">${e.hours===null?'—':fmt(e.hours,1)+' h'}</b></header><div class="imp-reason">${esc(e.reason)}</div><small>${esc(box?'Box confirmado: '+boxName(box):planned?'Box previsto: '+boxName(planned):'Sem box informado')} · ${esc(activityStageTitle(r))} · ${e.scope==='partial'?'Parcial':'Total'}</small><small>${esc(peopleShort(r.people)||'Sem técnico informado')} · ${e.start?'Desde '+esc(recordedDateTime(e.start)):'Início não registrado'}</small>${e.note?`<small class="imp-note" title="${esc(e.note)}">${esc(e.note)}</small>`:''}${edit}</li>`;
 }).join('');
 return panel('Impedimentos operacionais',`<div class="stay-summary"><span><b>${fleets.size}</b> frotas impedidas</span><span><b>${entries.length}</b> etapas impedidas</span><span><b>${entries.filter(e=>e.scope!=='partial').length}</b> paradas totais</span><span><b>${known.length?fmt(Math.max(...known.map(e=>e.hours)),1)+' h':'—'}</b> maior parada ativa</span></div>${cards?'<ul class="imp-grid">'+cards+'</ul>':'<p class="empty">Nenhum impedimento ativo no recorte.</p>'}`,'','Horas úteis por ocorrência, sem somar paradas simultâneas como tempo da oficina. Legado sem início fica sem duração.');
}
function lossBreakdown(rows){
 const dimensions=[['Grupo',r=>r.group||'Não informado'],['Equipe programada',r=>{const id=r.team;const team=data.config.resources.teams?.find(t=>t.id===id);return team?.name||id||'Não informada';}],['Box da atividade',r=>{const id=r.box||r.required_box;return id?boxName(id):'Sem box';}]];
 const unique=[...new Map(rows.map(r=>[r.id,r])).values()];
 return `<details class="imp-loss-details"><summary>Perdas por grupo, equipe e box</summary><div class="imp-grid">${dimensions.map(([title,key])=>{
  const totals=new Map();for(const r of unique){const h=sum(Object.values(r.loss_by_reason||{}));if(h>0){const label=key(r);totals.set(label,(totals.get(label)||0)+h);}}
  const sorted=[...totals].sort((a,b)=>b[1]-a[1]);return `<div class="imp-card"><strong>${title}</strong>${sorted.length?table(['Classificação','Horas úteis'],sorted.map(([label,h])=>[esc(label),fmt(h,1)])):'<small>Sem perdas medidas.</small>'}</div>`;
 }).join('')}</div><p class="panel-copy">Somente paradas totais registradas, atribuídas à classificação atual da atividade (não ao local físico histórico nem à equipe real no momento do evento). As três visões representam as mesmas perdas.</p></details>`;
}
function lossPanel(rows){
 const m=operationMeasures(rows),total=sum(m.losses.map(([,v])=>v)),peak=Math.max(1,...m.losses.map(([,v])=>v));
 let cumulative=0;
 const bars=m.losses.map(([name,v])=>{cumulative+=v;return `<div class="measure-line"><span>${esc(name)}</span><b>${fmt(v,1)} h · ${fmt(v/total*100,1)}% · acum. ${fmt(cumulative/total*100,1)}%</b><div class="measure-track"><i class="measure-loss" style="width:${v/peak*100}%"></i></div></div>`;}).join('');
 return panel('Perdas operacionais registradas',`<div class="measure-kpis"><div><small>Horas de perda registradas</small><strong>${m.lossCount?fmt(total,1)+' h':'—'}</strong></div><div><small>Atividades com medição</small><strong>${m.lossCount}/${m.started}</strong></div></div>${bars?'<div class="measure-bars">'+bars+'</div>':'<p class="empty">Nenhuma parada total registrada no recorte.</p>'}<p class="panel-copy">Paradas parciais: ${fmt(m.partialLoss||0,2)} h · Legado manual separado: ${fmt(m.legacyLoss||0,2)} h</p><p class="panel-copy">Paradas totais calculadas pelos eventos, em horas úteis por atividade. Paradas parciais e valores manuais antigos ficam separados. Não são HH nem tempo único de parada da oficina; atividades simultâneas podem se sobrepor.</p>${tvMode?'':lossBreakdown(rows)}`);
}
function forecastPanel(){return '<section class="panel" id="pcm-forecast"><h2>Projeção de conclusão</h2><div id="pcm-forecast-data" aria-live="polite"><p class="empty">Calculando projeção…</p></div></section>';}
function curveTv(rows,reforms,delays,summary){
 const boxes=overviewBoxRows(reforms,rows);
 const content={
  overview:()=>`<div class="tv-overview curve-dashboard curve-tv curve-focus">${curveGraph()}${summary}</div>`,
  forecast:()=>deliveryPanel(data,new Set(rows.map(r=>r.fleet)))||forecastPanel(),
  podium_team:()=>tvPodiumPanel('podium_team','team'),
  podium_group:()=>tvPodiumPanel('podium_group','group'),
  groups:()=>curveGroupPanel(),
  causes:()=>curveCausesPanel(rows),
  labor:()=>laborPanel(rows),
  losses:()=>lossPanel(rows),
  impediments:()=>impedimentPanel(rows),
  collections:()=>curveCollectionPanel(rows),
  late:()=>delayedFleetPanel(delays),
  sectors:()=>curveSectorPanel(),
  queue:()=>tvBoxScreen('queue'),
  adherence:()=>adherencePanel(data,monday(data.today),'sector','Todas',new Date().toLocaleString('sv-SE',{timeZone:'America/Sao_Paulo'}).replace(' ','T'),{tv:true}),
  in_boxes:()=>tvBoxViewport('in_boxes',overviewBoxes(reforms,boxes))
 };
 return tvRun(tvMode.section).map(id=>id==='overview'?tvSection(id,content[id](),'tv-overview-slide'):
  tvSection(id,`<div class="curve-tv">${content[id]()}</div>`,['queue','in_boxes'].includes(id)?'tv-box-single':id==='adherence'?'tv-scroll-slide':'' )).join('');
}
function curve(){
 const scope=scopeRows(), rows=filterRows(scope), reforms=fleetReforms(groupByFleet(scope));
 const delays=dashboardDelays(rows,reforms), summary=curveSummary(rows,tvMode||data.scope?'':btn('Exportar compromisso aprovado em PDF','curve-report','download','secondary'));
 if(tvMode)return curveTv(rows,reforms,delays,summary);
 return filtersForm({curveMode:true})+`<div class="stack curve-dashboard curve-focus">${curveGraph()}${summary}${curveWhere(rows)}<details class="panel curve-extra"><summary>Previsão operacional com restrições</summary>${deliveryPanel(data,new Set(rows.map(r=>r.fleet)))}</details><details class="panel curve-extra"><summary>Estimativa linear pelo ritmo histórico</summary>${forecastPanel()}</details><details class="panel curve-extra curve-operational-details"><summary>Fila dos boxes e impedimentos</summary><p class="panel-copy">A fila usa todo o escopo autorizado. Os impedimentos seguem os filtros da curva.</p>${boxQueuePanel()}${impedimentPanel(rows)}</details>
  <details class="panel curve-extra"><summary>Indicadores operacionais e atrasos</summary><div class="stack">${curveKpis(rows,delays)}<p class="panel-copy" id="curve-spi">Índice de prazo (SPI): —</p>${curvePodiumPanel()}</div></details>
  <details class="panel curve-extra"><summary>Mão de obra e perdas operacionais</summary><div class="stack">${laborPanel(rows)}${lossPanel(rows)}</div></details></div>`;
}
function curveSectorEntries(rows){
 const counts=new Map(), late=new Map(sectorDelays(rows,delayTeam));
 for(const row of rows){
  if(!row.end)continue;
  const label=delayTeam(row);
  if(!label)continue;
  const count=counts.get(label)||{all:0,due:0,done:0};
  count.all++;
  if(plannedByNow(row))count.due++;
  if(done(row))count.done++;
  counts.set(label,count);
 }
 return [...counts].map(([sector,count])=>({sector,count,delayed:late.get(sector)}))
  .sort((a,b)=>(b.delayed?.hours||0)-(a.delayed?.hours||0)||natural.compare(a.sector,b.sector));
}
function curveSectorProgress(sectors,entries){
 const available=entries.filter(({sector})=>Object.hasOwn(sectors||{},sector));
 if(!available.length)return '<p class="empty">Nenhuma equipe alocada no plano aprovado para este recorte.</p>';
 const meter=(title,unit,real,planned,total,places,showGap=true)=>{
  const pct=value=>total?Math.max(0,Math.min(100,value/total*100)):0;
  const difference=Math.round((real-planned)*10)/10||0;
  const display=value=>fmt(value,places)+unit;
  return `<div class="curve-sector-metric">
   <div class="curve-sector-head"><span>${title}</span>${showGap?`<b class="${difference<0?'red':difference>0?'green':'muted'}">
    Desvio ${difference>0?'+':''}${display(difference)}</b>`:''}</div>
   <div class="curve-sector-bar" role="img" aria-label="${title}. Realizado ${display(real)} de ${display(total)}. Previsto até hoje ${display(planned)}."
    style="--sector-real:${pct(real)}%;--sector-plan:${pct(planned)}%"><span></span><i></i></div>
   <p>${display(real)} realizado · ${display(planned)} previsto · ${display(total)} no plano</p></div>`;
 };
 // Do setor mais atrasado ao mais adiantado: o que precisa de atenção aparece primeiro.
 const cards=available.map(entry=>{
  const series=sectors[entry.sector];
  const planned=physicalToToday(series.planned), real=physicalToToday(series.real), total=series.denominator;
  return {...entry,planned,real,total,gap:real-planned};
 }).sort((a,b)=>(b.delayed?.hours||0)-(a.delayed?.hours||0)||a.gap-b.gap||a.sector.localeCompare(b.sector,'pt-BR'));
 // Fora da TV: uma linha por setor, com a barra realizadas · pendentes · vencidas e o desvio em pontos percentuais.
 if(!tvMode){
  return '<ul class="sector-rows">'+cards.map(({sector,count,delayed,total,gap})=>{
   const level=total?toleranceLevel(gap/total*100,goals()):'ok';
   const tone=level==='critical'?'is-late':level==='attention'?'is-behind':'is-ok';
   const status=level==='critical'?chip('Em atraso','red'):level==='attention'?chip('Abaixo do previsto','amber'):chip('Dentro da tolerância','green');
   const tally={total:count.all,done:count.done,open:count.all-count.done,late:Math.min(delayed?.activities||0,count.all-count.done)};
   const deviation=total?gap/total*100:0;
   const late=delayed?btn(pluralize(delayed.activities,'ativ. vencida','ativ. vencidas')+' · '+fmt(delayed.hours,0)+' h','team-delay','arrow','curve-sector-open',
    `data-id="${esc(sector)}"`):'<span class="muted">Sem atividades vencidas</span>';
   return `<li class="sector-row ${tone}" data-sector="${esc(sector)}" data-team="${esc(sector)}"><div class="sector-row-name"><strong>${esc(delayTeamLabel(sector))}</strong>${teamOwnerCaption(sector)}</div>
    <div class="sector-row-status">${status}</div>
    <div class="sector-row-bar">${tallyBar(tally)}<small>${esc(tallyText(tally))}</small></div>
    <div class="sector-row-late">${late}</div>
    <div class="sector-row-gap"><small>Desvio</small><b class="${deviation<-0.05?'red':deviation>0.05?'green':'muted'}">${signedPp(deviation)}</b></div></li>`;
  }).join('')+'</ul>';
 }
 const share=(value,total)=>total?fmt(Math.max(0,Math.min(100,value/total*100)),0)+'%':'—';
 return '<div class="curve-sectors">'+cards.map(({sector,count,delayed,planned,real,total,gap})=>{
  const level=total?toleranceLevel(gap/total*100,goals()):'ok';
  const tone=level==='critical'?'is-late':level==='attention'?'is-behind':'is-ok';
  const lateLabel=delayed?fmt(delayed.activities,0)+(delayed.activities===1?' atividade vencida':' atividades vencidas')+
   ' · '+fmt(delayed.hours)+' h restantes':'';
  const delay=delayed?btn(lateLabel,'team-delay','arrow','curve-sector-open',`data-id="${esc(sector)}"`):
   tvMode?'<p class="curve-sector-no-delay">Sem atividades vencidas</p>':'';
  const status=level==='critical'?chip('Em atraso','red'):level==='attention'?chip('Abaixo do previsto','amber'):chip('Dentro da tolerância','green');
  const deviation=Math.round(gap*10)/10||0;
  return `<article class="curve-sector ${tone}" data-sector="${esc(sector)}" data-team="${esc(sector)}">
   <header class="curve-sector-title"><strong>${esc(delayTeamLabel(sector))}</strong>${teamOwnerCaption(sector)}${tvMode?'':status}${tvMode?delay:''}</header>
   <div class="curve-sector-figures">
    <div><small>Realizado</small><b>${share(real,total)}</b></div>
    <div><small>Previsto hoje</small><b>${share(planned,total)}</b></div>
    <div><small>Desvio</small><b class="${deviation<0?'red':deviation>0?'green':'muted'}">${deviation>0?'+':''}${fmt(deviation,1)} h</b></div>
   </div>
   ${meter('Backlog em horas',' h',real,planned,total,1,false)}
   ${meter('Atividades','',count.done,count.due,count.all,0)}
   ${tvMode?'':delay}${tallyBlock({total:count.all,done:count.done,open:count.all-count.done,late:Math.min(delayed?.activities||0,count.all-count.done)})}</article>`;
 }).join('')+'</div>';
}
// Atrasos por grupo: quanto cada grupo de equipamentos pesa no desvio da Curva S. Impacto = (realizado − previsto) do grupo
// dividido pelo backlog total, em pontos percentuais; a soma dos grupos é o desvio do geral.
const openGroups=new Set();
const signedPp=(value,places=1)=>{
 const factor=10**places, rounded=Math.round(value*factor)/factor||0;
 return (rounded>0?'+':'')+fmt(rounded,places)+' pp';
};
// Atividades do plano por situação: realizadas, pendentes (todas as abertas) e, entre elas, as vencidas.
function activityTally(rows){
 const tally={total:0,done:0,open:0,late:0};
 for(const row of rows){
  if(!row.end)continue;
  tally.total++;
  if(done(row))tally.done++;
  else{tally.open++;if(overdue(row))tally.late++;}
 }
 return tally;
}
const pluralize=(count,one,many)=>fmt(count,0)+' '+(count===1?one:many);
const tallyText=tally=>pluralize(tally.done,'realizada','realizadas')+' · '+pluralize(tally.open,'pendente','pendentes')+(tally.late?' ('+pluralize(tally.late,'vencida','vencidas')+')':'');
function tallyBar(tally){
 if(!tally.total)return '';
 const share=count=>(count/tally.total*100).toFixed(2)+'%';
 const label=tallyText(tally)+' de '+fmt(tally.total,0)+' no plano';
 return `<span class="tally-bar" role="img" aria-label="${esc(label)}" title="${esc(label)}"><i class="is-done" style="width:${share(tally.done)}"></i><i class="is-open" style="width:${share(tally.open-tally.late)}"></i><i class="is-late" style="width:${share(tally.late)}"></i></span>`;
}
// Com `fleet`, cada parte do texto vira um botão que abre as etapas daquele tipo no detalhe da frota (V6.9.9).
function tallyLinks(tally,fleet){
 const link=(view,text)=>`<button type="button" class="tally-link" data-action="fleet-stages" data-id="${esc(fleet)}" data-view="${view}" title="Ver as etapas ${view==='done'?'realizadas':view==='late'?'vencidas':'pendentes'} da frota ${esc(fleet)}">${esc(text)}</button>`;
 return link('done',pluralize(tally.done,'realizada','realizadas'))+' · '+link('open',pluralize(tally.open,'pendente','pendentes'))+
  (tally.late?' <span class="tally-late">('+link('late',pluralize(tally.late,'vencida','vencidas'))+')</span>':'');
}
const tallyBlock=(tally,fleet='')=>tally.total?`<span class="tally">${tallyBar(tally)}<small>${fleet?tallyLinks(tally,fleet):esc(tallyText(tally))}</small></span>`:'';
const curveGroupEntries=new WeakMap();
const contributionPp=(item,total)=>total?(item.realized_hours-item.planned_hours)/total*100:0;
function curveImpactTop(stats){
 const groups=Object.entries(stats.groups||{}).map(([group,item])=>({group,impact:contributionPp(item,stats.denominator)}))
  .filter(item=>Math.round(item.impact*100)<0)
  .sort((a,b)=>a.impact-b.impact||natural.compare(a.group,b.group)).slice(0,3);
 if(!groups.length)return '';
 return `<section class="curve-impact-top" aria-label="Grupos com maior impacto negativo">
  <h3>Grupos que mais pesam no desvio</h3><ul>${groups.map(({group,impact})=>`
   <li><strong>${esc(group)}</strong><b class="red">${signedPp(impact,2)}</b>
    ${btn('Ver frotas','curve-impact-fleets','arrow','secondary',`data-id="${esc(group)}" aria-label="Ver frotas que pesam no desvio de ${esc(group)}"`)}
   </li>`).join('')}</ul></section>`;
}
function openCurveImpactFleets(group){
 const target=root.querySelector('#curve-group-ranking');
 const entry=curveGroupEntries.get(target)?.get(group);
 if(!entry)return;
 const fleets=entry.fleets.filter(fleet=>Math.round(fleet.impact*100)<0);
 pageDetail('Frotas com desvio · '+esc(group),fleets.length?curveGroupFleetCards({fleets},goals()):
  '<p class="empty">Nenhuma frota com impacto negativo no recorte.</p>','');
}
const curveGroupFleetCards=(entry,limits)=>`<div class="stage-grid">${entry.fleets.map(f=>`<article class="stage-card${f.late?' is-late':''}">
  <header><small>Frota ${esc(f.fleet)} · ${esc(f.class)}</small><h4>${esc(f.equipment||f.fleet)}</h4></header>
  <div class="drawer-status">${f.late?chip(pluralize(f.late,'atividade vencida','atividades vencidas'),'red'):chip('Sem atraso','green')}</div>
  <p class="stage-meta">Realizado ${fmt(f.real,0)}% · Planejado ${fmt(f.planned,0)}%</p>
  <p class="stage-meta">Desvio <b class="${deviationTone(f.own,limits)}">${signedPp(f.own)}</b> · Impacto <b class="${deviationTone(f.impact,limits)}">${signedPp(f.impact,2)}</b></p>
  ${f.stalePp>=0.05?`<p class="stage-meta">${fmt(f.stalePp)} pp sem apontamento recente</p>`:''}
  <footer class="actions">${btn(f.late?'Ver atividades vencidas':'Ver etapas',f.late?'action-overdue':'fleet-drawer','arrow','secondary',`data-id="${esc(f.fleet)}"`)}</footer>
 </article>`).join('')}</div>`;
function groupRanking(stats,rows,container){
 const groups=stats?.groups, total=stats?.denominator||0;
 if(!groups||!Object.keys(groups).length||!total)return '<p class="empty">Nenhum grupo com atividades planejadas no recorte.</p>';
 const info=new Map(), late=new Map(), tallies=new Map();
 for(const row of rows){
  if(!info.has(row.fleet))info.set(row.fleet,row);
  const key=row.group||NO_GROUP;
  tallies.set(key,[...(tallies.get(key)||[]),row]);
  if(!overdue(row))continue;
  const group=row.group||NO_GROUP, item=late.get(group)||{activities:0,hours:0,fleets:new Map()};
  const progress=row.actual_start&&!realInFuture(row.actual_start)?(Number(row.pct)||0):0;
  item.activities++;
  item.hours+=row.backlog*(1-Math.min(100,Math.max(0,progress))/100);
  item.fleets.set(row.fleet,(item.fleets.get(row.fleet)||0)+1);
  late.set(group,item);
 }
 const percent=(value,base)=>base?value/base*100:0, limits=goals();
 const entries=Object.entries(groups).map(([group,item])=>{
  const gap=item.realized_hours-item.planned_hours, own=late.get(group)||{activities:0,hours:0,fleets:new Map()};
  const fleets=Object.entries(item.fleets).map(([fleet,f])=>{
   const fleetGap=f.realized_hours-f.planned_hours, row=info.get(fleet)||{};
   return {fleet,equipment:row.equipment||'',class:row.class||'',late:own.fleets.get(fleet)||0,impact:percent(fleetGap,total),
    own:percent(fleetGap,f.denominator),real:percent(f.realized_hours,f.denominator),planned:percent(f.planned_hours,f.denominator),
    stalePp:percent(f.stale_behind_hours||0,f.denominator)};
  }).sort((a,b)=>Math.round(a.impact*100)-Math.round(b.impact*100)||b.late-a.late||compareFleets(a.fleet,b.fleet));
  const ownGap=percent(gap,item.denominator), stalePp=percent(item.stale_behind_hours||0,item.denominator);
  return {group,impact:contributionPp(item,total),own:ownGap,real:percent(item.realized_hours,item.denominator),
   planned:percent(item.planned_hours,item.denominator),late:own,fleets,stalePp,verdict:verdict(ownGap,stalePp,limits),
   tally:activityTally(tallies.get(group)||[])};
 }).sort((a,b)=>Math.round(a.impact*100)-Math.round(b.impact*100)||b.late.hours-a.late.hours||natural.compare(a.group,b.group));
 const gaps=Object.values(groups).map(item=>item.realized_hours-item.planned_hours);
 const overall=percent(sum(gaps),total);
 const realized=percent(sum(Object.values(groups).map(item=>item.realized_hours)),total);
 const planned=percent(sum(Object.values(groups).map(item=>item.planned_hours)),total);
 const peak=Math.max(...entries.map(entry=>Math.abs(entry.impact)),0.0001);
 const staleAll=percent(sum(Object.values(groups).map(item=>item.stale_behind_hours||0)),total);
 const summary=`<p class="group-rank-summary"><span>Desvio do geral</span> <b class="${deviationTone(overall,limits)}">${signedPp(overall)}</b>
  <small>Realizado ${fmt(realized)}% · previsto ${fmt(planned)}% · ${fmt(entries.length,0)} ${entries.length===1?'grupo':'grupos'}</small>
  <small>Tolerância: atenção a partir de ${fmt(limits.tolerance.attention_pp)} pp, crítico acima de ${fmt(limits.tolerance.critical_pp)} pp${staleAll>=0.05?' · '+fmt(staleAll)+' pp deste desvio vêm de etapas sem apontamento recente':''}</small></p>`;
 if(container)curveGroupEntries.set(container,new Map(entries.map(entry=>[entry.group,entry])));
 const items=entries.map((entry,index)=>{
  const {group,late}=entry, id='group-fleets-'+index, open=openGroups.has(group);
  const tone=deviationTone(entry.impact,limits), mark=VERDICTS[entry.verdict];
  const status=entry.verdict==='ok'&&entry.own>0.05?chip('Adiantado','green'):chip(mark.label,mark.tone==='grey'?'muted':mark.tone);
  const rowTone=entry.verdict==='critical'?'late':entry.verdict==='attention'?'behind':entry.verdict==='stale'?'stale':'ok';
  const lateText=late.activities?fmt(late.activities,0)+(late.activities===1?' atividade vencida':' atividades vencidas'):'Sem atividades vencidas';
  const delay=late.activities?btn(lateText,'group-delay','arrow','curve-sector-open',`data-id="${esc(group)}"`):
   `<b class="${late.activities?'red':'muted'}">${lateText}</b>`;
  const share=overall<-0.05&&entry.impact<0?fmt(entry.impact/overall*100,0)+'% do desvio do geral':entry.impact>0&&tone==='green'?'Adianta a Curva S':'';
  const heavy=entry.fleets.filter(f=>Math.round(f.impact*100)<0).slice(0,3);
  const fleetsLine=tvMode&&heavy.length?`<p class="group-row-fleets"><span>Frotas que mais pesam</span>${heavy.map(f=>
   `<b>${esc(f.fleet)}</b> <i class="${deviationTone(f.impact,limits)}">${signedPp(f.impact,2)}</i>`).join(' · ')}${entry.fleets.length>heavy.length?` · <small>+${fmt(entry.fleets.length-heavy.length,0)}</small>`:''}</p>`:'';
  return `<li class="group-row is-${rowTone}" data-group="${esc(group)}" data-verdict="${entry.verdict}">
   <div class="group-row-main">
    <span class="group-row-pos" aria-hidden="true">${index+1}</span>
    <div class="group-row-name"><strong>${esc(group)}</strong>${group===NO_GROUP?'':groupOwnerLine(group)}${tvMode?'':status}</div>
    <div class="group-row-cell"><small>Atraso</small>${delay}<small>${late.activities?fmt(late.hours)+' h restantes · '+fmt(late.fleets.size,0)+(late.fleets.size===1?' frota':' frotas'):''}</small>${tallyBlock(entry.tally)}</div>
    <div class="group-row-cell"><small>Avanço do grupo</small><b class="${deviationTone(entry.own,limits)}">${signedPp(entry.own)}</b>
     <small>Realizado ${fmt(entry.real,0)}% · previsto ${fmt(entry.planned,0)}%</small>
     ${entry.stalePp>=0.05?`<small class="stale-part">${fmt(entry.stalePp)} pp em etapas sem apontamento recente</small>`:''}</div>
    <div class="group-row-cell group-row-impact"><small>Impacto na Curva S</small><b class="${tone}">${signedPp(entry.impact)}</b>
     <span class="group-impact-bar${tone==='green'?' is-gain':''}" role="img" aria-label="Impacto de ${signedPp(entry.impact)} na Curva S" style="--w:${Math.min(100,Math.abs(entry.impact)/peak*100)}%"><i></i></span>
     <small>${share}</small></div>
    ${btn('Frotas ('+fmt(entry.fleets.length,0)+')','group-fleets','chevron','secondary group-fleets-toggle',
     `data-id="${esc(group)}" aria-expanded="${open}" aria-controls="${id}" aria-label="Ver as frotas do grupo ${esc(group)}"`)}
   </div>
   ${fleetsLine}
   <div class="group-fleets" id="${id}"${open?'':' hidden'}>${curveGroupFleetCards(entry,limits)}</div></li>`;
 }).join('');
 return summary+'<ol class="group-rank">'+items+'</ol>';
}
function toggleGroupFleets(button){
 const region=document.getElementById(button.getAttribute('aria-controls'));
 if(!region)return;
 const open=region.hidden;
 region.hidden=!open;
 button.setAttribute('aria-expanded',String(open));
 if(open)openGroups.add(button.dataset.id);else openGroups.delete(button.dataset.id);
}
function openGroupDelay(group){
 if(goToFleets(group===NO_GROUP?{}:{group},'late'))return;
 const rows=filterRows(scopeRows()).filter(row=>overdue(row)&&(row.group||NO_GROUP)===group)
  .sort((a,b)=>approvedDeadline(a).localeCompare(approvedDeadline(b))||compareFleetRows(a,b));
 pageDetail('Atividades vencidas · '+esc(group),pendingCards(rows),'');
}
function inRange(key){return key>=filters().from&&key<=filters().to;}
const physicalToToday=series=>sum(Object.entries(series).filter(([day])=>day<=data.today).map(([,hours])=>hours));
let resizePhysicalChart, resizeTvCostChart, physicalFrame=0;
window.addEventListener('resize',()=>{
 cancelAnimationFrame(physicalFrame);
 physicalFrame=requestAnimationFrame(()=>resizePhysicalChart?.());
});
async function renderPhysical(content){
 const sectors=content.querySelector('#curve-sector-progress'), groups=content.querySelector('#curve-group-ranking');
 const groupPodium=content.querySelector('#curve-podium-group'), teamPodium=content.querySelector('#curve-podium-team');
 const total=content.querySelector('#curve-physical-total'), chart=content.querySelector('#chart');
 const impact=content.querySelector('#curve-impact-top'), spi=content.querySelector('#curve-spi');
 const executive=content.querySelector('#executive-physical'), projection=content.querySelector('#pcm-forecast-data'), groupPanels=[...content.querySelectorAll('[data-group-physical]')];
 const groupGaps=[...content.querySelectorAll('[data-exec-group-gap]')];
 const matrix=content.querySelector('#group-weekly-matrix');
 const anchor=chart||total||sectors||groups||groupPodium||teamPodium||executive||projection||groupPanels[0]||matrix||groupGaps[0];
 const id=++chartRequest, rows=page()==='executive'?executiveRows():filterRows(scopeRows()), ids=rows.map(row=>row.id), bySector=false,
  byGroup=Boolean(groups||groupPodium||impact||groupPanels.length||matrix||groupGaps.length), byTeam=Boolean(teamPodium||sectors);
 const keyParts=['physical',data.snapshot,data.today,ids];
 const keyFor=(sector,group)=>JSON.stringify([...keyParts,sector,group,byTeam]);
 const key=keyFor(bySector,byGroup);
 try{
  let stats=cache.get(key)||cache.get(keyFor(true,true));
  if(!stats){stats=await api('physical',{cut:data.today,ids,snapshot:data.snapshot,by_sector:bySector,by_group:byGroup,by_team:byTeam});cache.set(key,stats);}
  if(id!==chartRequest||!anchor.isConnected)return;
  const p=physicalToToday(stats.planned), a=physicalToToday(stats.real), den=stats.denominator;
  const percent=value=>den?fmt(value/den*100)+'%':'—';
  if(executive)executive.innerHTML=executivePhysical(p,a,den);
  if(matrix)matrix.innerHTML=groupWeeklyMatrix(stats.groups,goals());
  for(const panel of groupPanels)panel.innerHTML=groupPhysical(stats.groups?.[panel.dataset.groupPhysical],goals());
  for(const cell of groupGaps){
   const group=stats.groups?.[cell.dataset.execGroupGap];
   cell.textContent=group?.denominator>0?signedPp(100*(group.realized_hours-group.planned_hours)/group.denominator):'Sem referência';
  }
  if(projection){const f=forecast(stats,data.today,cal());projection.innerHTML=f.reason?`<p class="panel-copy">${esc(f.reason)}</p>`:`<div class="measure-kpis"><div><small>Conclusão estimada</small><strong>${date(f.date)}</strong></div><div><small>Prazo aprovado</small><strong>${date(f.plannedEnd)}</strong></div><div><small>Dias úteis restantes</small><strong>${fmt(f.remaining,0)}</strong></div><div><small>Ritmo médio</small><strong>${fmt(f.rate,1)} h eq./dia</strong></div></div><p class="panel-copy">Estimativa linear baseada nos últimos ${f.sample} dias úteis completos (${f.positive} com avanço); não altera o plano nem é promessa de entrega. Usa a apropriação física atual e não simula novas restrições. ${f.delta===null?'':`Diferença estimada: ${f.delta>0?'+':''}${f.delta} dias corridos frente ao término planejado.`}</p>`;}

  if(spi)spi.textContent='Índice de prazo (SPI): '+(p>0?fmt(a/p,2):'—')+' · avanço realizado ÷ planejado até hoje';
  const gap=den?(a-p)/den*100:NaN, limits=goals();
  const deviation=den?officeDeviation(gap):'—';
  if(total)total.innerHTML=curveComparison('Avanço do escopo aprovado','trend',[
   [tvMode?'Planejado':'Planejado até hoje',percent(p),den?fmt(p)+(tvMode?' h':' h equivalentes'):'','blue'],
   [tvMode?'Realizado':'Realizado até hoje',percent(a),den?fmt(a)+(tvMode?' h':' h equivalentes'):'','green'],
   ['Desvio',deviation,den?'tolerância '+fmt(limits.tolerance.attention_pp)+' pp':'',den?deviationTone(gap,limits):'']
  ]);
  if(sectors)sectors.innerHTML=curveSectorProgress(stats.teams,curveSectorEntries(rows));
  if(groups)groups.innerHTML=groupRanking(stats,rows,groups);
  if(impact)impact.innerHTML=curveImpactTop(stats);
  if(groupPodium)groupPodium.innerHTML=curvePodium(stats.groups,'group');
  if(teamPodium)teamPodium.innerHTML=curvePodium(stats.teams,'team');
  if(!chart)return;
  if(!den&&!stats.operational_scope?.denominator){chart.innerHTML='<p class="empty">Sem escopo aprovado ou avanço adicional neste recorte.</p>';return;}
  if(tvMode&&!den){chart.innerHTML=`<p class="empty">Sem baseline física aprovada neste recorte.</p><p class="panel-copy">Escopo operacional adicional: ${fmt(stats.operational_scope?.denominator||0)} h. A comparação do compromisso será exibida após a aprovação de uma baseline.</p>`;return;}
  resizePhysicalChart=()=>{
   if(!chart.isConnected||id!==chartRequest)return;
   const fitted=tvMode&&matchMedia('(min-width:981px) and (min-height: 560px)').matches;
   const view=filters(), active=document.activeElement;
   const restoreScope=chart.contains(active)&&active.dataset.action==='physical-scope'?active.dataset.id:'';
   const restorePlot=chart.contains(active)&&active.matches('svg.chart');
   const operational=!tvMode&&(view.physicalScope==='operational'||!den),plot=operational?stats.operational_scope:stats;
   const mode=tvMode?'daily':view.curveMode||'daily';
   const title=operational?'Escopo operacional consolidado':'Curva S do escopo aprovado';
   mountPhysicalChart(chart,plot,{today:data.today,mode,television:!!tvMode,title,
    initialDate:tvMode?undefined:view.physicalDate,
    onSelectDate:tvMode?undefined:day=>{view.physicalDate=day;},
    chartHeight:fitted?Math.max(200,chart.clientHeight-65):undefined});
   if(!tvMode){
    chart.insertAdjacentHTML('beforeend',`<div class="scope-switch" role="group" aria-label="Escopo do gráfico"><button type="button" class="btn secondary" data-action="physical-scope" data-id="approved" aria-pressed="${!operational}"${den?'':' disabled'}>Compromisso aprovado</button><button type="button" class="btn secondary" data-action="physical-scope" data-id="operational" aria-pressed="${operational}">Operação com adicionais</button></div><p class="panel-copy chart-note">${den?fmt(den)+' h no compromisso aprovado. Seu denominador permanece fixo até uma nova aprovação.':'Sem baseline física aprovada neste recorte. Os indicadores de compromisso ficam sem comparação.'} ${operational?'Este gráfico consolida os adicionais; o desvio principal acima continua comparando o compromisso aprovado.':''}</p>`);
    if(stats.outside?.count)chart.insertAdjacentHTML('beforeend',`<p class="panel-copy chart-note">Adicionais: ${fmt(stats.outside.count,0)} etapa(s), ${fmt(stats.outside.backlog)} h de escopo e ${fmt(stats.outside.realized)} h equivalentes realizadas. Exibidos separadamente do compromisso aprovado.</p>`);
    mountPhysicalData(chart,plot,mode,title,view);
    if(restoreScope)chart.querySelector(`[data-action="physical-scope"][data-id="${restoreScope}"]`)?.focus({preventScroll:true});
    if(restorePlot)chart.querySelector('svg.chart')?.focus({preventScroll:true});
   }
   if(stats.issues.length){
    if(tvMode)chart.querySelector('.plot-header').append(Object.assign(document.createElement('small'),{className:'amber',textContent:pluralize(stats.issues.length,'atividade sem carga diária','atividades sem carga diária'),title:stats.issues.join('\n')}));
    else chart.insertAdjacentHTML('beforeend',stats.issues.map(issue=>'<p class="notice">'+esc(issue)+'</p>').join(''));
   }
  };
  resizePhysicalChart();
 }catch(e){
  if(id!==chartRequest||!anchor.isConnected)return;
  if(chart)chart.textContent=e.message;
  if(total)total.innerHTML='<p class="notice">'+esc(e.message)+'</p>';
  if(executive)executive.innerHTML='<p class="notice">'+esc(e.message)+'</p>';
  for(const panel of groupPanels)panel.textContent='Avanço físico indisponível: '+e.message;
  for(const cell of groupGaps)cell.textContent='Indisponível';
  if(matrix)matrix.textContent='Desempenho semanal indisponível: '+e.message;
  if(projection)projection.textContent=e.message;
  if(sectors)sectors.textContent=e.message;
  if(groups)groups.textContent=e.message;
  if(groupPodium)groupPodium.textContent=e.message;
  if(teamPodium)teamPodium.textContent=e.message;
  if(!tvMode)(chart||anchor).append(Object.assign(document.createElement('button'),{
   type:'button',className:'btn secondary',textContent:e.status===409?'Recarregar dados':'Tentar novamente',
   onclick:()=>e.status===409?load().catch(x=>note(x.message)):renderPhysical(content)
  }));
 }
}
function mountPhysicalData(chart,report,mode,title,view){
 const headers=['Início do período','Fim do período','Planejado (%)','Realizado (%)'];
 const rows=physicalTableRows(report,data.today,mode);
 const panel=document.createElement('details');
 panel.className='curve-data-table';
 panel.innerHTML='<summary>Consultar dados do gráfico</summary>'+
  '<button type="button" class="btn secondary">Baixar dados em CSV</button>';
 const button=panel.querySelector('button');
 button.addEventListener('click',()=>{
   const metadata=[['Escopo',title],['Corte',data.today],['Referência física',data.baseline?.id??'Sem referência aprovada'],
    ['Série',mode==='weekly-flow'?'Avanço por semana':mode==='weekly'?'Acumulado semanal':'Acumulado diário'],
    ['Grupo',view.group||'Todos'],['Classe',view.class||'Todas'],['Busca',view.search||''],['Denominador (h)',report.denominator]];
  const csv=[...metadata,headers,...rows].map(row=>row.map(csvCell).join(';')).join('\r\n');
  const url=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));
  const link=Object.assign(document.createElement('a'),{href:url,download:'pcm-curva-fisica.csv'});
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
 });
 panel.addEventListener('toggle',()=>{
  if(panel.open&&!panel.querySelector('table')){
   panel.insertAdjacentHTML('beforeend',table(headers,rows.map(([start,end,planned,real])=>[
    date(start),date(end),planned===null?'—':fmt(planned,2),real===null?'—':fmt(real,2)
   ])));
  }
 });
 chart.append(panel);
}
function openCurveReport(){
 if(tvMode||data.scope||!canView('curve'))return;
 const view=filters('curve'), selection=filterRows(scopeRows());
 const context={group:view.group||'',class:view.class||'',search:view.search||''};
 const request={ids:selection.map(row=>row.id),cut:data.today,snapshot:data.snapshot,filters:context,async:true,database_id:data.database_id};
 const details=[
  ['Corte',date(request.cut)],['Referência física',data.baseline?.id!=null?'Versão '+data.baseline.id:'Sem referência aprovada'],
  ['Grupo',context.group||'Todos'],['Classe',context.class||'Todas'],
  ['Busca',context.search||'Sem busca'],['Escopo','Compromisso aprovado, com adicionais em seção própria']
 ];
 const controller=new AbortController();
 let jobId='',status;
 modal('Exportar Curva S física',`<dl class="details">${details.map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>
  <p data-curve-report-status class="panel-copy" role="status"></p>`,
  'Baixar PDF',async()=>{
   const signal=AbortSignal.any([controller.signal,AbortSignal.timeout(120000)]);
   const active=()=>status?.isConnected&&dialog.open&&!controller.signal.aborted;
   const announce=message=>{if(status.textContent!==message)status.textContent=message;};
   try{
    let job;
    if(!jobId){
     announce('Solicitando geração…');
     job=await api('report.pdf',request,signal);
     if(typeof job?.id!=='string'||!job.id)throw Error('Não foi possível identificar o pedido de relatório.');
     jobId=job.id;
    }
    const path='report.pdf?job='+encodeURIComponent(jobId);
    while(active()&&job?.status!=='ready'){
     if(job?.status==='failed'){
      jobId='';
      throw Error(job.error||'Não foi possível gerar o relatório.');
     }
     if(job?.status)announce(job.status==='running'?'Gerando o PDF…':'Aguardando processamento…');
     await new Promise(resolve=>setTimeout(resolve,650));
     if(active())job=await api(path,undefined,signal);
    }
    if(!active())return;
    announce('Preparando download…');
    const response=await fetch('/api/'+path+'&download=1',{signal});
    if(!response.ok){
     const payload=await response.json().catch(()=>null);
     if(response.status===404)jobId='';
     throw Error(payload?.error||'Não foi possível baixar o relatório.');
    }
    const file=await response.blob();
    if(!active())return;
    const url=URL.createObjectURL(file);
    const link=Object.assign(document.createElement('a'),{href:url,download:'PCM-curva-fisica-'+request.cut+'.pdf'});
    document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
    dialog.close();
   }catch(error){
    if(!active())return;
    status.textContent='';
    if(error.status===404)jobId='';
    if(signal.aborted)throw Error('A geração está demorando. Clique em Baixar PDF para consultar o mesmo pedido.');
    if(error instanceof TypeError)throw Error('Conexão indisponível. Clique em Baixar PDF para tentar novamente.');
    throw error;
   }
  });
 status=dialog.querySelector('[data-curve-report-status]');
 dialog.addEventListener('close',()=>controller.abort(),{once:true});
}
function realDate(v){return recordedDateTime(v)+(realInFuture(v)?' '+chip('Futura','amber'):'');}
let actionInsight={causes:new Map()}, fleetLimit=24, fleetBoardScroll=0, fleetFiltersOpen=false;
function isoWeek(key){
 const target=dateObj(key);
 target.setUTCDate(target.getUTCDate()-((target.getUTCDay()+6)%7)+3);
 const thursday=target.valueOf();
 target.setUTCMonth(0,1);
 if(target.getUTCDay()!==4)target.setUTCMonth(0,1+((4-target.getUTCDay())+7)%7);
 return 1+Math.ceil((thursday-target)/604800000);
}
function approvedOrder(){
 const base=data.baseline?.plan;
 if(!base)return [];
 if(base.fleet_sequence?.length)return base.fleet_sequence;
 const first=new Map();
 for(const row of base.rows)if(!first.has(row.fleet)||(row.start||'9999')<first.get(row.fleet))first.set(row.fleet,row.start||'9999');
 return [...first.keys()].sort((a,b)=>first.get(a).localeCompare(first.get(b))||compareFleets(a,b));
}
const planGroups=()=>new Map(plan().map(row=>[row.fleet,row.group||'']));
const plannedBoxStart=(rows,fleet,box)=>rows.filter(row=>row.fleet===fleet&&row.box===box&&activityOpen(row)&&approvedStart(row))
 .map(approvedStart).sort()[0]||'';
// Por que a frota está vencida: outra frota ocupa o box dela antes da vez, ou o atraso é da própria execução.
function delayCauses(rows){
 const causes=new Map(), positions=data.box_positions||{}, occupants=new Map(), registered=new Map();
 for(const [fleet,position] of Object.entries(positions)){
  if(!position?.box)continue;
  if(!occupants.has(position.box))occupants.set(position.box,[]);
  occupants.get(position.box).push(fleet);
 }
 for(const change of data.substitutions||[])if(!registered.has(change.planned_fleet))registered.set(change.planned_fleet,change);
 for(const [fleet,items] of groupByFleet(rows)){
  const late=items.filter(row=>overdue(row));
  if(!late.length)continue;
  let cause=null;
  const change=registered.get(fleet);
  if(change&&late.some(row=>row.id===change.planned_id)&&positions[change.replacement_fleet]?.box===change.box&&positions[fleet]?.box!==change.box){
   cause={kind:'swap',other:change.replacement_fleet,box:change.box,since:change.stamp,registered:true};
  }
  for(const box of unique(late.map(row=>row.box))){
   if(cause)break;
   if(positions[fleet]?.box===box)continue;
   const present=occupants.get(box)||[];
   const resource=data.config.resources.boxes.find(item=>item.id===box);
   const capacity=resource&&resourceOn(resource,data.today)?.capacity;
   if(!capacity||present.length<capacity)continue;
   const intruder=present.find(other=>{
    if(other===fleet)return false;
    const planned=plannedBoxStart(rows,other,box);
    return planned&&realInFuture(planned);
   });
   if(!intruder)continue;
   const entered=positions[intruder].stamp||rows.filter(row=>row.fleet===intruder&&row.actual_start).map(row=>row.actual_start).sort()[0]||'';
   cause={kind:'occupancy',other:intruder,box,since:entered};
  }
  causes.set(fleet,cause||{kind:'execution'});
 }
 return causes;
}
const boxName=id=>{
 const box=data.config.resources.boxes.find(item=>item.id===id);
 return box?boxOption(box):standardName(id);
};
// Setor de uma equipe na data: o setor de origem da vigência, para mostrar poucos blocos em vez de um por equipe.
const sectorOf=(team,day)=>standardName(resourceOn(team,day)?.origin||team.origin||team.skills?.[0]||team.name||team.id);
// Da maior ocupação para a menor; empate pelo nome.
const byLoad=(a,b)=>(b.percent||0)-(a.percent||0)||(b.hours||0)-(a.hours||0)||natural.compare(a.id??a.name,b.id??b.name);
// Carga por setor e semana (horas programadas ÷ horas disponíveis) a partir das faixas de horário do plano.
// Com `only`, a capacidade soma só as equipes que atendem o recorte filtrado, e a carga vem das linhas recebidas.
function weekLoad(rows,weeks,only=null){
 const base=data.baseline?.plan, result=new Map(), load=new Map();
 // Quem vê só algumas frotas não tem a carga da oficina inteira: mostrar um percentual parcial enganaria.
 if(data.scope||!base?.resources)return result;
 for(const row of rows){
  const people=(row.people||[]).length||row.crew||0;
  if(!row.team||!people)continue;
  for(const slot of civilSlots(row.slots||[])){
   const week=monday(slot.day);
   if(!load.has(week))load.set(week,new Map());
   load.get(week).set(row.team,(load.get(week).get(row.team)||0)+slot.minutes/60*people);
  }
 }
 for(const week of weeks){
  const sectors=new Map();
  for(const team of base.resources.teams){
   if(only&&!only.has(team.id))continue;
   const capacity=resourceAvailability(team.id,week,add(week,6))?.hours||0;
   const hours=load.get(week)?.get(team.id)||0;
   if(!hours&&!capacity)continue;
   const id=sectorOf(team,week), sector=sectors.get(id)||{id,hours:0,capacity:0};
   sector.hours+=hours;
   sector.capacity+=capacity;
   sectors.set(id,sector);
  }
  const teams=[...sectors.values()].map(sector=>({...sector,percent:sector.capacity?100*sector.hours/sector.capacity:0})).sort(byLoad);
  const hours=sum(teams.map(team=>team.hours)), capacity=sum(teams.map(team=>team.capacity));
  result.set(week,{hours,capacity,percent:capacity?100*hours/capacity:0,teams});
 }
 return result;
}
const pct=value=>fmt(value,0)+'%';
const loadTone=value=>value>100?'red':value>90?'amber':'';
function causeChip(cause){
 if(!cause)return '';
 if(cause.kind==='swap')return chip('Troca registrada com a frota '+cause.other,'red');
 return cause.kind==='occupancy'?chip('Possível conflito de box','amber'):'';
}
function actionFilters(assets,current,sectors=[],causes=[],teams=[]){
 const active=[current.group,current.class,current.sector,current.team,current.cause].filter(Boolean).length;
 const mobileToggle=btn(active?`Filtros (${active})`:'Filtros','fleet-filters','filter','fleet-filter-toggle',
  `aria-expanded="${fleetFiltersOpen}" aria-controls="fleet-filter-options"`);
 return '<form class="filters action-filters" id="filters">'+
  `<div class="fleet-filter-options" id="fleet-filter-options" data-open="${fleetFiltersOpen}">`+
  select('Grupo','group',unique(assets.map(row=>row.group)),current.group,'Todos')+
  select('Classe','class',unique(assets.map(row=>row.class)),current.class,'Todas')+
  select('Setor','sector',sectors,current.sector,'Todos')+
  select('Equipe programada','team',teams.map(id=>[id,delayTeamLabel(id)]),current.team,'Todas')+
  select('Causa do atraso','cause',causes,current.cause,'Todas')+'</div>'+
  input('Frota ou equipamento','search',current.search,'search','maxlength="120" placeholder="Buscar"')+
  mobileToggle+btn('Limpar','clear','clear','fleet-filter-clear','aria-label="Limpar filtros"')+'<p class="notice" role="alert"></p></form>';
}
function groupByFleet(rows){
 const groups=new Map();
 for(const row of rows){
  if(!groups.has(row.fleet))groups.set(row.fleet,[]);
  groups.get(row.fleet).push(row);
 }
 return groups;
}
const stageLabel=row=>'Etapa '+row.stage+' · '+row.sector;
function actionBox(position,boxes){
 return physicalPositionLabel(position,id=>boxes.has(id)?boxOption(boxes.get(id)):id);
}
function actionStatus(rows,reform){
 if(reform.running.some(productiveExecution))return ['Em execução','blue'];
 if(reform.running.some(fullStop))return ['Parada total','amber'];
 if(reform.open.some(row=>row.paused))return ['Pausada','amber'];
 if(reform.inReform)return ['Entre etapas','blue'];
 if(rows.length&&!reform.open.length)return ['Reforma concluída','green'];
 return [rows.length?'Não iniciadas':'Sem atividades','muted'];
}
function progressMeter(value,max,tone=''){
 const width=max?Math.min(100,value/max*100):0;
 return `<span class="progress-meter ${tone}" aria-hidden="true"><i style="width:${width}%"></i></span>`;
}
function activityStageTitle(row){
 const title=activityTitle(row), prefix='Etapa '+row.stage+' · ';
 return title.startsWith(prefix)?title:prefix+title;
}
function actionDependency(row,activities){
 const blocker=data.operation_blockers[row.id];
 if(!blocker||!activityOpen(row))return null;
 const previous=activities.get(blocker.dependency);
 const name=previous?activityStageTitle(previous).replace(/^Etapa /,'etapa ')+' (frota '+previous.fleet+')':'predecessora';
 const event=blocker.type==='II'?'o início':'a conclusão';
 const reason=blocker.reason==='fora da ordem'?'Aguarda '+fmt(blocker.lag,0)+' min após '+event+' da '+name:
  'Aguarda '+event+' da '+name;
 return {reason,previous};
}
function actionDependencyButton(dependency){
 const previous=dependency?.previous;
 return previous?btn('Ver predecessora','actual','arrow','secondary',
  `data-id="${esc(previous.id)}" aria-label="${esc('Ver predecessora. '+activityTitle(previous))}"`):'';
}
function actionActivity(row,preview=false,dependency=null){
 const deadlineDate=approvedDeadline(row);
 const deadlineStatus=overdue(row)?chip('Vencida · '+delayAge(deadlineDate),'red'):deadline(row);
 const executors=activityExecutors(row);
 const edit=can('edit')&&!preview;
 const editor=edit?'Editar atividade':'Consultar atividade';
 const id=`data-id="${esc(row.id)}"`;
 const title=activityTitle(row), caption=stageLabel(row);
 const context=[
  ['Equipe',esc(teamLabel(row.team)||'—')],['O.S.',esc(row.os||'—')],
  ['Início previsto',recordedDateTime(row.start)],['Fim previsto',recordedDateTime(row.end)],
  ['Início real',realDate(row.actual_start)],['Fim real',realDate(row.actual_end)],
  ['Avanço',fmt(row.pct)+'%'],['Backlog',fmt(row.backlog)+' h'],
  ['Atualização',dateTime(row.stamp)+(row.author?' · '+esc(userName(row.author)):'')]
 ];
 return `<article class="action-activity" data-activity="${esc(row.id)}">
  <header class="action-activity-head">
   <div>${title===caption?'':`<span class="action-activity-code">${esc(caption)}</span>`}<h4>${esc(title)}</h4></div>
   <div class="action-badges">${stageStatus(row)}${deadlineStatus==='—'?'':deadlineStatus}${row.block?chip('Com impedimento','amber'):''}${followChips(row)}</div>
  </header>
  <dl class="action-activity-info">
   <div><dt>Prazo aprovado</dt><dd>${deadlineDate?recordedDateTime(deadlineDate):'Sem prazo aprovado'}</dd></div>
   <div><dt>Responsável</dt><dd>${esc(fleetOwnerText(row.group))}</dd></div>
   <div><dt>${executors.label}</dt><dd>${esc(executors.names||'A definir')}</dd></div>
  </dl>
  ${row.block||row.notes||dependency?`<div class="action-notes">${dependency?`<p class="amber">${esc(dependency.reason)}</p>`:''}
    ${row.block?`<p><strong>Impedimento</strong> ${esc(row.block)}</p>`:''}
    ${row.notes?`<p><strong>Observação</strong> ${esc(row.notes)}</p>`:''}</div>`:''}
  <footer class="action-activity-footer">
   <details class="action-record"><summary>Dados da execução</summary><dl class="action-activity-info">${context.map(([label,value])=>
    `<div><dt>${label}</dt><dd>${value}</dd></div>`).join('')}</dl></details>
   <div class="actions no-print">${actionDependencyButton(dependency)}${promiseButton(row)}${btn(editor,edit?'actual-edit':'actual','','secondary',id+' aria-label="'+editor+' · '+esc(activityTitle(row))+'"')}</div>
  </footer>
 </article>`;
}
function fleetHistoryPanel(fleet,rows){
 const saved=rows.map(row=>({...row,status:states[0],pct:0,actual_start:'',actual_end:'',impediment_history:[],...(data.actual[row.id]||{})})).map(row=>({...row,pct:row.actual_start&&!realInFuture(row.actual_start)?row.pct:0}));
 const model=fleetHistory(saved,[],{future:realInFuture,title:activityStageTitle});
 const hours=fleetHours(saved,{isDone:done});
 const approved=new Map(plan().map(r=>[r.id,r]));
 const windows=saved.map(r=>approved.get(r.id));
 const completePlan=windows.length&&windows.every(r=>r?.start&&r?.end);
 const start=completePlan?windows.map(r=>r.start).sort()[0]:'', end=completePlan?windows.map(r=>r.end).sort().at(-1):'';
 const realStart=saved.map(r=>r.actual_start).filter(x=>x&&!realInFuture(x)).sort()[0];
 const realEnd=saved.length&&saved.every(r=>done(r))?saved.map(r=>r.actual_end).sort().at(-1):'';
 const duration=(a,b)=>a&&b?Math.max(0,days(dateKey(a),dateKey(b))):null;
 const planned=duration(start,end), elapsed=duration(realStart,realEnd||data.today), gap=planned!=null&&elapsed!=null?elapsed-planned:null;
 const dval=v=>v==null?'—':fmt(v,0)+' d';
 const eventHtml=e=>`<li class="fleet-event ${esc(e.kind)}"><span class="fleet-event-dot" aria-hidden="true"></span><div><small>${e.at?esc(recordedDateTime(e.at)):'Data desconhecida'}${e.until?' → '+esc(recordedDateTime(e.until)):e.kind==='impediment'?' · Sem fim registrado':''}</small><b>${esc(e.label)}</b><p>${esc(e.detail)}</p>${!tvMode&&can('edit')&&e.activity?btn('Editar','actual-edit','edit','secondary history-edit',`data-id="${esc(e.activity)}"`):''}</div></li>`;
 return `<section class="fleet-history-panel"><header><h3>Histórico individual da frota</h3><p class="panel-copy">Eventos registrados no escopo visível. Inícios e fins informados; impedimentos não são somados como atraso.</p></header><div class="fleet-history-kpis"><div><small>Avanço físico · etapas visíveis</small><strong>${hours.total?fmt(hours.pct)+'%':'—'}</strong>${progressMeter(hours.pct,100)}</div><div><small>Etapas encerradas</small><strong>${saved.filter(r=>done(r)).length} / ${saved.length}</strong></div><div><small>Impedimentos registrados</small><strong>${saved.reduce((n,r)=>n+(r.impediment_history||[]).length,0)}</strong></div></div><div class="fleet-history-kpis"><div><small>Duração prevista · dias corridos</small><strong>${dval(planned)}</strong><small>${start?date(start)+' – '+date(end):'Sem plano completo'}</small></div><div><small>${realEnd?'Duração real':'Tempo decorrido'} · dias corridos</small><strong>${dval(elapsed)}</strong><small>${realStart?date(realStart)+' – '+date(realEnd||data.today):'Sem início registrado'}</small></div><div><small>Diferença de duração</small><strong class="${gap>0?'red':''}">${gap==null?'—':(gap>0?'+':'')+dval(gap)}</strong><small>Não equivale ao atraso de entrega</small></div></div><details class="fleet-history-events"><summary>Linha do tempo · ${model.events.length} eventos</summary>${canAuditMoves()?`<div class="actions">${btn('Editar movimentações','movement-audit','edit','secondary',`data-id="${esc(fleet)}"`)}</div>`:''}<ol>${model.events.map(eventHtml).join('')||'<li class="empty">Nenhum evento com data registrada.</li>'}</ol>${model.undated.length?'<h4>Registros sem data conhecida</h4><ol>'+model.undated.map(eventHtml).join('')+'</ol>':''}</details>${canView('actions')?`<div data-fleet-history-boxes="${esc(fleet)}"></div>`:''}</section>`;
}
function passportButton(fleet){
 return !tvMode&&data.role!=='tv'&&['actions','office','completed','week','curve'].some(canView)?`<div class="actions passport-launch">${btn('Abrir passaporte completo','fleet-passport','list','primary',`data-id="${esc(fleet)}"`)}</div>`:'';
}
function fleetWithdrawalControl(fleet){
 if(tvMode)return '';
 const presence=fleetPresence(data,fleet),claim=presence.routineClaims[0];
 return claim?withdrawalButtonHtml(withdrawalState(data,fleet,{mode:'routine',stage:claim.stage,order:claim.order,index:claim.index}),`data-action="maintenance-manage" data-id="${esc(claim.order)}" data-stage="${claim.index}" data-command="exit"`):
  withdrawalButtonHtml(withdrawalState(data,fleet),`data-action="box-exit" data-id="${esc(fleet)}"`);
}
async function openFleetPassport(fleet){
 pageDetail('Passaporte digital · '+esc(fleet),`<div id="passport-host" data-fleet="${esc(fleet)}" aria-busy="true"><p class="empty">Consultando registros da frota…</p></div>`);
 const host=dialog.querySelector('#passport-host');
 try{
  const model=await api('fleet-passport',{fleet},AbortSignal.timeout(25000));
  if(!host?.isConnected||!dialog.open)return;
  host.innerHTML=passportDetails(model,{queue:fleetQueuePositions(fleet),boxLabel:boxName,personLabel,canEdit:can('edit')&&['actions','office','week','curve','gantt'].some(canView),hasOrder:id=>data.routine_orders?.some(o=>o.id===id),canActions:canView('actions'),physicalActions:fleetWithdrawalControl(fleet)+(data.reform_queue?`<div class="actions no-print">${fleetQueueControl(fleet)}</div>`:'')});
 }catch(error){if(host?.isConnected)host.innerHTML=`<p class="notice" role="alert">${esc(error.message||'Não foi possível consultar o passaporte.')}</p>${btn('Tentar novamente','fleet-passport','refresh','secondary',`data-id="${esc(fleet)}"`)}`;}
 finally{if(host?.isConnected)host.setAttribute('aria-busy','false');}
}
function openFleetDrawer(fleet,view='all'){
 const scope=scopeRows(), rows=scope.filter(row=>row.fleet===fleet);
 const assets=equipmentCatalog(), asset=assets.find(item=>item.fleet===fleet)||rows[0];
 if(!asset)return;
 const selection=view==='late'?filterRows(rows).filter(row=>overdue(row)):rows;
 const reform=reformState(rows);
 const position=data.box_positions[fleet];
 const status=actionStatus(rows,reform);
 const allButton=selection.length<rows.length?btn('Ver todas as atividades','fleet-drawer','list','secondary',
  `data-id="${esc(fleet)}" data-view="all"`):'';
 const late=selection.filter(row=>overdue(row));
 const earliest=late.map(approvedDeadline).sort()[0];
 const stages=rows.filter(row=>approvedDeadline(row));
 const total=stages.length||rows.length, complete=stages.length?stages.filter(row=>done(row)).length:reform.completed.length;
 const boxes=new Map(data.config.resources.boxes.map(box=>[box.id,box]));
 const order=sequenceByStart(scope,'start').get(fleet)?.position, groupOrder=sequenceRank(scope,assets).get(fleet);
 const period=fleetScheduleWindows(stages).get(fleet);
 const cause=(page()==='actions'?actionInsight.causes:delayCauses(scope)).get(fleet)??null;
 drawerFleet={fleet,view};
 pageDetail('Frota '+esc(fleet),`<p class="panel-copy">${esc(asset.equipment)} · ${esc([...new Set([asset.group,asset.class].filter(Boolean))].join(' · '))}</p>
  ${operationContextHtml(data,fleet)}
  <div class="drawer-status">${chip(...status)}${earliest?chip('Atrasada · '+delayAge(earliest),'red'):''}${(()=>{const wait=releasedFor(data.box_pressure,fleet);
   return wait?chip(releaseText(wait),wait.late?'red':'blue'):'';})()}</div>
  <dl class="drawer-metrics">
   <div><dt>Posição atual</dt><dd>${esc(actionBox(position,boxes))}</dd></div>
   <div><dt>Etapas concluídas</dt><dd>${fmt(complete,0)} / ${fmt(total,0)}<small>${fmt(total-complete,0)} pendentes</small></dd></div>
  </dl>${total?progressMeter(complete,total):''}${reformStageLine(reform.running,reform.next,Boolean(position?.box))}
  ${fleetStartContext(asset.group,activeFleetStage(reform)?.sector,period?.start,reform)}
  ${period?`<p class="panel-copy">Período aprovado · ${recordedDateTime(period.start)} a ${recordedDateTime(period.end)}</p>`:''}
  ${cause?causeChip(cause):''}${canView('actions')&&!tvMode?btn('Abrir em Frotas','fleet-drawer','arrow','secondary',`data-id="${esc(fleet)}"`):passportButton(fleet)}${allButton?'<div class="actions drawer-actions">'+allButton+'</div>':''}
  <div class="drawer-activity-list"><h3>${view==='late'?'Atividades em atraso':'Atividades da frota'}</h3>
   ${selection.length?selection.map(row=>actionActivity(row,true)).join(''):'<p class="empty">Nenhuma atividade neste recorte.</p>'}</div>`);
}
const activeFleetStage=reform=>reform.running.length?reform.running.slice().sort(compareActivityDue)[0]:reform.next;
function compareActivityDue(a,b){
 return (approvedDeadline(a)||'9999').localeCompare(approvedDeadline(b)||'9999')||compareFleetRows(a,b);
}
function stageStatus(row){
 if(done(row))return chip('Concluída','green');
 if(row.paused)return chip(row.pause_reason?'Pausada · '+row.pause_reason:'Pausada','amber');
 if(inExecution(row))return chip('Em andamento','blue');
 if(row.actual_start&&realInFuture(row.actual_start))return chip('Início registrado para data futura','amber');
 return chip(row.status===states[2]?'Conclusão registrada':'Não iniciada');
}
function canEnterStage(id){
 return Object.values(data.box_admission||{}).some(b=>(b.operational||[]).some(e=>e.planned_id===id&&e.can_enter));
}
function stageEntryHold(row){return reformAdmissionState(data,row).reason;}
// Approved dates are a reference, never an operational permission for a reform.
function stageForConsultation(){return false;}
function stageQuickOptions(row,dependency,consult=stageForConsultation(row)){
 if(!can('edit')||done(row)||row.status===states[2]||row.queued||activitySaves.has(row.id))return [];
 const admission=reformAdmissionState(data,row);
 if(admission.suspended)return [['reactivate','Reativar atendimento','play','primary']];
 if(dependency&&!row.actual_start&&!row.paused&&(can('approve')||can('technical_approve')))return [['authorize','Autorizar exceção de dependência','edit','secondary']];
 if((row.actual_start&&realInFuture(row.actual_start))||dependency&&!inExecution(row)&&!row.paused)return [];
 if(row.paused)return [['resume','Retomar execução','play','primary']];
 if(inExecution(row))return [
  ['progress','Apontar avanço','edit','primary'],['pause','Pausar execução','pause','secondary'],['finish','Concluir etapa','check','secondary']
 ];
 if(admission.reason)return admission.reviewCrew?[['review_start','Revisar equipe e iniciar','user','primary']]:admission.chooseBox&&['BOX_CAPACITY','BOX_COMPATIBILITY'].includes(admission.code)?[['review_start','Escolher box e iniciar','box','primary']]:[];
 const combined=data.config.operational_policy?.combined_entry&&admission.box&&data.positions?.[row.fleet]?.box!==admission.box;
 return [['start',combined?'Entrar e iniciar':'Iniciar execução','play','primary']];
}
function stageQuickControls(row,dependency){
 const attrs=`data-id="${esc(row.id)}"`;
 return stageQuickOptions(row,dependency).map(([kind,label,glyph,style])=>{
  if(kind==='progress')return btn(label,'stage-progress',glyph,style,attrs);
  if(kind==='reactivate')return btn(label,'reform-lifecycle',glyph,style,attrs+` data-fleet="${esc(row.fleet)}" data-kind="reactivate"`);
  if(kind==='review_start')return btn(label,'actual-edit',glyph,style,attrs+' data-source="agenda"');
  if(kind==='authorize')return btn(label,'actual-edit',glyph,style,attrs+' data-source="agenda"');
  return btn(label,'stage-quick',glyph,style,attrs+` data-kind="${kind}"`);
 }).join('');
}
function reformWithdrawalControl(row){
 if(tvMode||!row||!row.paused&&!done(row))return '';
 const state=withdrawalState(data,row.fleet);
 if(row.queued){state.enabled=false;state.reason='Aguarde a sincronização do apontamento antes de confirmar a retirada.';}
 return withdrawalButtonHtml(state,`data-action="physical-withdraw" data-id="${esc(row.id)}"`);
}
async function runReformAction(fleet,action){
 const result=await runReformLifecycle(data,fleet,action,{api,confirm:dialogConfirm,text:dialogText,suspend:askReservationSuspension});
 if(!result)return;
 await showCommitted({close:()=>{if(dialog.open)dialog.close();},refresh:load,notify:note,
  message:action==='reactivate'?'Atendimento reativado. Confirme equipe e presença para iniciar ou retomar.':action==='suspend_attendance'?'Atendimento suspenso. Avanço e histórico preservados.':'Reserva retirada. A reforma continua disponível para a operação.'});
}
function fleetQueueControl(fleet,activity='',box=''){
 if(tvMode)return '';
 return reformQueueButtons(data,fleet,{activity,box});
}
function manageReformQueue(fleet='',activity='',box='',action='queue_enqueue'){
 if(tvMode)return;
 return openReformQueueDialog(data,{fleet,activity,box,action},{modal,root:()=>dialog.querySelector('#modal-form'),
  api:(path,payload)=>sendOperational(api,path,payload),
  loadCurrent:async()=>{await load(sceneStop?.getView?.(),AbortSignal.timeout(10000));return data;},
  onSaved:async(result,kind)=>{
   if(result?.queue?.fleet)(data.reform_queue??={})[result.queue.fleet]=result.queue;
   await showCommitted({close:()=>dialog.close(),refresh:load,notify:note,
    message:kind==='remove'?'Solicitação retirada da fila. Serviço, programação e posição física preservados.':
     result?.queue?.status==='suspended'?'Espera atualizada. O atendimento permanece suspenso.':
     kind==='change'?'Espera atualizada.':'Espera registrada. A fila mostra as condições atuais para entrar.'});
  }});
}
function manageReformPriority(fleet){
 if(!operationAllowed(data,'priority')||tvMode)return;
 const captured={fleet,revision:data.revision,database_id:data.database_id,request_id:newRequestId(),replay_if_committed:true};
 const prior=Number(data.operational_agenda?.priorities?.[fleet])||0;
 const priorReason=data.operational_agenda?.priority_details?.[fleet]?.reason||'';
 modal(reformPriorityLabel+' da frota '+esc(fleet),`<p class="panel-copy">Emergências e serviços em andamento vêm primeiro. Entre as demais frotas aptas, o maior valor tem precedência. A entrada exige equipe, dependências liberadas e vaga.</p><div class="fields">${input(reformPriorityLabel+' (0 a 100)','priority',prior,'number','required min="0" max="100" step="1"')}${area('Justificativa da alteração','reason',priorReason,'Use de 3 a 500 caracteres ao alterar a prioridade ou a justificativa.')}</div>`,'Salvar prioridade',async values=>{
  const priority=Number(values.priority),reason=String(values.reason||'').trim();
  if(!Number.isInteger(priority)||priority<0||priority>100)throw Error('Informe uma prioridade inteira entre 0 e 100.');
  if((priority!==prior||reason&&reason!==priorReason)&&reason.length<3)throw Error('Use pelo menos 3 caracteres na justificativa.');
  if(reason.length>500)throw Error('Use até 500 caracteres na justificativa.');
  await sendOperational(api,'routine',{...captured,action:'agenda_priority',priority,reason});
  await showCommitted({close:()=>dialog.close(),refresh:load,notify:note,message:'Prioridade registrada. A fila será apresentada conforme a política operacional.'});
 });
 const field=dialog.querySelector('[name="reason"]');if(field)field.maxLength=500;
}
async function withdrawReform(row,presence){
 if(!row||tvMode)return;
 const state=withdrawalState(data,row.fleet);
 if(!state.enabled||row.queued)return note(row.queued?'Aguarde a sincronização do apontamento.':state.reason);
 const captured=presence||state;
 return saveOfficeLocation(row.fleet,'',captured.previousId,undefined,{originBox:captured.box});
}
function stageCard(row,activities){
 const dependency=actionDependency(row,activities), late=overdue(row), deadline=approvedDeadline(row);
 const attrs=`data-id="${esc(row.id)}"`;
 const detail=can('edit')&&!row.queued?(done(row)?'Ver registro':'Ver etapa'):'Consultar';
 const progress=clampPct(done(row)?100:row.pct);
 const executors=activityExecutors(row);
 const admission=Object.values(data.box_admission||{}).flatMap(b=>b.operational||[]).find(e=>e.planned_id===row.id);
 return `<article class="stage-card${late?' is-late':row.paused||row.block?' is-attention':''}" data-activity="${esc(row.id)}">
  <header><small>${esc(row.sector)}</small><h4>${esc(activityStageTitle(row))}</h4></header>
  <div class="drawer-status">${stageStatus(row)}${late?chip('Vencida há '+delayAge(deadline),'red'):''}${followChips(row)}</div>
  <p class="stage-meta">${executors.names?executors.label+' · '+esc(executors.names):'Executantes a definir'}${deadline?' · Prazo '+recordedDateTime(deadline):''}</p>
  <div class="stage-gauge"><span>Avanço</span><b>${pct(progress)}</b>${progressMeter(progress,100)}</div>
  ${dependency?`<p class="stage-meta amber">${esc(dependency.reason)}</p>`:''}
  ${admission&&!inExecution(row)&&!done(row)?`<p class="stage-meta ${admission.can_enter?'green':'amber'}">${esc(admission.can_enter?'Entrada disponível · confirme equipe e presença':admission.entry_reason||'Aguardando recursos')}</p>`:''}
  ${admission?.schedule_advisory?`<p class="stage-meta">${esc(admission.schedule_advisory)}</p>`:''}
  ${row.block?`<p class="stage-meta amber">${esc(row.block)}</p>`:''}
  ${row.notes?`<p class="stage-note">${esc(row.notes)}</p>`:''}
  ${presenceSummaryHtml(maintenancePresence(data,row.fleet,row))}
  ${reformWithdrawalControl(row)}
  <footer class="actions no-print">${tvMode?'':stageQuickControls(row,dependency)}${btn(detail,'maintenance-manage','info','secondary',attrs)}${promiseButton(row)}</footer>
 </article>`;
}
function actionFleetWorkspace(reform,rows,activities){
 const rules={isDone:done,isLate:overdue,isRunning:inExecution,start:approvedStart,deadline:approvedDeadline};
 const counts=stageCounts(rows,rules);
 const shown=actionFleet.stageView?viewName(actionFleet.stageView):defaultView(counts);
 const listed=stageList(rows,shown,rules);
 return `<section class="stage-workspace" aria-labelledby="action-stages-heading">
   <div class="stage-toolbar"><h3 id="action-stages-heading" tabindex="-1">Etapas da frota</h3>
    <div class="lens-tabs no-print" role="group" aria-label="Filtrar etapas">${STAGE_VIEWS.map(([view,label])=>
     `<button type="button" data-action="stage-view" data-id="${view}" aria-pressed="${view===shown}">${label} <b>${fmt(counts[view],0)}</b></button>`).join('')}</div></div>
   ${listed.length?`<div class="stage-grid">${listed.map(row=>stageCard(row,activities)).join('')}</div>`:'<p class="empty">Nenhuma etapa neste recorte.</p>'}
  </section>`;
}
function fleetStartState(start,reform){
 return fleetStartInfo(start,data.today,reform.started,Boolean(recordHour(start)&&localMoment(start)<=Date.now()));
}
function fleetStartCard(start,reform,showNote=true){
 const actual=reform.actualStart;
 const shown=actual||start;
 const timeLabel=value=>`<time datetime="${esc(value)}">${date(value)}${recordHour(value)?' às '+esc(recordHour(value)):''}</time>`;
 const {tone,note}=fleetStartState(start,reform);
 return `<div class="fleet-tile-start" data-tone="${actual?'started':tone}">
  ${icon(actual?'check':'calendar')}<div class="fleet-start-copy">
   <div class="fleet-start-date"><span>${actual?'Iniciado em':'Início planejado'}</span>
    ${shown?timeLabel(shown):'<strong>Sem data aprovada</strong>'}</div>
   ${actual&&start?`<small class="fleet-start-reference">Previsto ${timeLabel(start)}</small>`:showNote&&note?`<small>${esc(note)}</small>`:''}
  </div></div>`;
}
function fleetStartContext(group,sector,start,reform,showNote=true){
 return `<div class="fleet-start-context">
  ${group||sector?`<dl class="fleet-context-tags">
   ${group?`<div><dt>Grupo</dt><dd>${esc(group)}</dd></div>`:''}
   ${sector?`<div><dt>Setor</dt><dd>${esc(sector)}</dd></div>`:''}
  </dl>`:''}
  ${fleetStartCard(start,reform,showNote)}
 </div>`;
}
function actionFleetTile(item,activities){
 const {asset,rows,reform,position,late,stale,span}=item, {fleet}=asset;
 const next=activeFleetStage(reform);
 const block=rows.find(row=>activityOpen(row)&&(row.paused||row.block));
 const critical=late[0]||activities.get(stale?.id)||block;
 const row=tvMode?critical||next:actionLens==='late'?late[0]:actionLens==='stale'?activities.get(stale?.id):actionLens==='critical'?critical:actionLens==='impediments'?rows.find(r=>activeImpediments([r],done).length):next;
 const wait=releasedFor(data.box_pressure,fleet);
 const finished=rows.length&&reform.completed.length===rows.length;
 const impediment=rows.find(row=>activityOpen(row)&&(row.block_kind||row.block));
 const start=fleetStartState(span?.start,reform);
 const lateStart=start.tone==='late'&&!impediment;
 const status=impediment?[(fullStop(impediment)?'Parada total: ':'Impedimento parcial: ')+(impediment.block_kind||impediment.block),late.length?'red':'amber','alert']:
  lateStart?[start.note.replace(/^Atraso de /,'Início atrasado há '),'red','calendar']:
  late.length?[late.length===1?'Etapa vencida há '+delayAge(approvedDeadline(late[0])):
   fmt(late.length,0)+' etapas vencidas · maior atraso '+delayAge(approvedDeadline(late[0])),'red','alert']:
  block?.paused?[block.pause_reason?'Pausada · '+block.pause_reason:'Etapa pausada','amber','pause']:stale?['Sem apontamento há '+hoursText(stale.hours),'amber','time']:
  finished?['Concluída','green','check']:next&&productiveExecution(next)?['Em execução','blue','play']:
  wait?['Na fila do box','amber','box']:rows.length?['No prazo','muted','calendar']:['Sem etapas','muted','info'];
 const hours=fleetHours(rows,{isDone:done});
 const consolidated=rows.length&&!rows.some(row=>row.queued);
 const dependency=row?actionDependency(row,activities):null;
 const quick=row&&!tvMode?stageQuickControls(row,dependency):'';
 const where=wait?releaseText(wait):position;
 return `<article class="action-fleet frota-card${late.length?' is-late':stale||block?' is-attention':''}" aria-label="Frota ${esc(fleet)}" data-fleet="${esc(fleet)}">
  <header class="fleet-ops-identity">
   <img src="${esc(fleetArt(asset))}" alt="" loading="lazy" width="56" height="46">
   <div><small>Frota <b>${esc(fleet)}</b></small><h3>${esc(equipmentName(data,fleet,asset.equipment)||missingEquipmentName)}</h3></div>
  </header>
  <div class="fleet-tile-status" data-tone="${status[1]}">${icon(status[2])}<strong>${esc(status[0])}</strong></div>
  ${fleetStartContext(asset.group,row?.sector,span?.start,reform,!lateStart)}
  <div class="fleet-tile-work"><div class="fleet-tile-task"><small>${row&&inExecution(row)?(fullStop(row)?'Parada total':'Etapa em execução'):row?.paused?'Etapa pausada':row&&overdue(row)?'Etapa vencida':'Próxima etapa'}</small>
   <strong>${row?esc(activityStageTitle(row)):finished?'Reforma concluída':'Sem etapa ativa'}</strong>
   ${row&&dependency?`<small class="amber">Aguarda predecessora</small>`:''}
   ${row?.queued?chip('Aguardando envio','amber'):''}</div>
  <div class="fleet-tile-location">${icon('box')} <span>${esc(where)}</span></div>
  ${!tvMode&&data.positions[fleet]?.box?`<small class="fleet-box-time-summary" data-box-time-summary="${esc(fleet)}" hidden></small>`:''}</div>
  <div class="fleet-tile-footer"><div class="stage-gauge"${consolidated?` data-fleet-progress="${esc(fleet)}" data-progress-fleet-gauge`:''}><span>Avanço da frota</span>
   <b>${consolidated?'—':fmt(hours.pct)+'%'}</b>${progressMeter(consolidated?0:hours.pct,100)}</div>
  ${tvMode?'':`<footer class="frota-card-actions">${quick}
   ${btn('Etapas','action-fleet','arrow','action-fleet-toggle secondary',`data-id="${esc(fleet)}" aria-label="Ver etapas da frota ${esc(fleet)}"`)}</footer>`}</div>
 </article>`;
}
// Onde a frota está em relação ao box: posição, reserva no Principal, lugar na fila e quem ocupa, ou o que falta para ser liberada.
function fleetQueuePositions(fleet){
 const positions=[];
 for(const group of queueBoxes()){
  const index=group.waiting.findIndex(entry=>entry.fleet===fleet);
  if(index<0)continue;
  const entry=group.waiting[index];
  positions.push({box:group.box,rank:entry.rank||index+1,total:group.waiting.length,occupants:group.occupants,
   reason:entry.awaiting_entry?AWAITING_ENTRY:entry.can_enter?'Pode entrar':entry.entry_reason||''});
 }
 return positions;
}
function fleetBoxLines(fleet){
 const boxes=new Map(data.config.resources.boxes.map(box=>[box.id,box]));
 const lines=[actionBox(data.box_positions[fleet],boxes)];
 const reserved=(data.box_reserved||[]).find(entry=>entry.fleet===fleet);
 if(reserved)lines.push(`Até a etapa ${reserved.until_stage} em ${boxName(reserved.box)}${reserved.next_box?' · próxima etapa '+reserved.next_stage+' em '+boxName(reserved.next_box):''}`);
 for(const entry of fleetQueuePositions(fleet)){
  const occupants=entry.occupants.map(id=>id+(occupantNote(id)?' ('+occupantNote(id)+')':'')).join(', ');
  lines.push(`Na fila de ${boxName(entry.box)} (${entry.rank}ª de ${entry.total}). ${occupants?'Ocupante: '+occupants+'.':'Box sem ocupante registrado.'}`);
 }
 for(const [box,list] of Object.entries(data.box_queue||{}))for(const entry of list)
  if(entry.fleet===fleet&&!entry.ready)lines.push(`Aguardando liberação para ${boxName(box)}: ${queueWaiting(entry).replace(/^Aguarda/,'aguarda')}.`);
 return lines;
}
// Mensagem de cobrança pronta para copiar: o sistema não envia nada, quem cobra escolhe o canal.
function nudgeText(fleet){
 const rows=scopeRows().filter(row=>row.fleet===fleet), first=rows[0]||{};
 const late=rows.filter(row=>overdue(row)).sort(compareActivityDue);
 const stale=(data.stale_updates||[]).filter(entry=>entry.fleet===fleet).sort((a,b)=>b.hours-a.hours);
 const owner=first.group&&first.group!==NO_GROUP?groupOwner(first.group):null;
 const lines=[`${owner?owner.owner+', ':''}frota ${fleet}${first.equipment?' · '+first.equipment:''}${first.group?' ('+first.group+')':''}.`];
 if(late.length)lines.push(`Atrasada há ${delayAge(approvedDeadline(late[0]))}: ${pluralize(late.length,'etapa vencida','etapas vencidas')}. `+
  late.slice(0,5).map(row=>`Etapa ${row.stage} ${row.sector}, prazo ${recordedDateTime(approvedDeadline(row))}`).join('; ')+'.');
 if(stale.length)lines.push(`${pluralize(stale.length,'etapa sem apontamento','etapas sem apontamento')}; a mais antiga há ${hoursText(stale[0].hours)}.`);
 lines.push('Peço o apontamento atualizado ou uma nova data prometida, com o motivo.');
 return lines.join('\n');
}
function openNudge(fleet){
 pageDetail('Mensagem de cobrança · frota '+esc(fleet),`<p class="panel-copy">Copie e envie pelo canal que você usa. O sistema não envia a mensagem.</p>
  <label class="wide">Mensagem<textarea readonly rows="8" id="nudge-text">${esc(nudgeText(fleet))}</textarea></label>
  <div class="actions">${btn('Copiar mensagem','nudge-copy','list','primary')}</div>`);
}
async function copyNudge(){
 const field=document.querySelector('#nudge-text');
 if(!field)return;
 field.focus();field.select();
 try{await navigator.clipboard.writeText(field.value);note('Mensagem copiada.');}
 catch{note(document.execCommand?.('copy')?'Mensagem copiada.':'Selecione o texto e use Ctrl+C para copiar.');}
}
const clampPct=value=>Math.min(100,Math.max(0,Number(value)||0));

const boxDays=value=>value==null?'—':fmt(value,2);
const boxDayGap=(planned,actual)=>planned==null||actual==null?null:Math.round((actual-planned)*100)/100;
function boxWorkSummary(work){
 const value=n=>n==null?'—':fmt(n,2)+' h';
 return `<div class="box-work-summary"><span><small>Horas programadas</small><b>${value(work?.planned)}</b></span><span><small>Horas realizadas*</small><b>${value(work?.actual)}</b></span>${work&&work.started>0?`<small class="work-coverage">${work.measured}/${work.started} atividades com cálculo${work.measured<work.started?' · parcial':''}</small>`:''}${work&&work.planned_count<work.total?`<small class="work-coverage">Plano: ${work.planned_count}/${work.total} atividades</small>`:''}</div>`;
}
function boxTimeCard(row,open,work){
 const {box,planned_days:planned,actual_days:actual,active,visits}=row;
 const gap=boxDayGap(planned,actual);
 const tone=gap>0?'amber':active?'blue':actual!=null?'green':'muted';
 const status=active?'No box agora':actual!=null?'Saída registrada':'Entrada não registrada';
 const realized=active?'Até agora':'Realizado';
 const signed=gap==null?'—':(gap>0?'+':gap<0?'−':'')+boxDays(Math.abs(gap));
 const scale=Math.max(planned||0,actual||0);
 const bar=(label,value,color='')=>`<div class="box-time-bar"><span>${label}</span>${progressMeter(value,scale,color)}<b>${boxDays(value)}</b></div>`;
 const showVisit=visit=>`Entrada ${recordedDateTime(visit.entry)} · ${visit.exit?'Saída '+recordedDateTime(visit.exit):'Em andamento'}`;
 const timeline=visits.length>1?`<details data-box-visit="${esc(box)}"${open?' open':''}><summary>${visits.length} visitas registradas</summary>
  <ol>${[...visits].reverse().map(visit=>`<li>${esc(showVisit(visit))} · ${boxDays(visit.days)} dias úteis</li>`).join('')}</ol></details>`:
  visits.length?`<p>${esc(showVisit(visits[0]))}</p>`:'';
 return `<article class="box-time-card ${gap>0?'box-time-alert':''}">
  <header><h4>${esc(boxName(box))}</h4>${chip(status,tone)}</header>
  <small class="box-time-window">${row.planned_start?esc(recordedDateTime(row.planned_start))+' → '+esc(recordedDateTime(row.planned_end)): 'Sem datas previstas'}</small>
  <dl class="box-time-metrics">
   <div><dt>Planejado</dt><dd>${boxDays(planned)}</dd></div>
   <div><dt>${realized}</dt><dd>${boxDays(actual)}</dd></div>
   <div><dt>Desvio</dt><dd class="${gap>0?'amber':gap<0&&!active?'green':''}">${signed}</dd></div>
  </dl>
  <div class="box-time-bars" aria-hidden="true">
   ${planned!=null?bar('Planejado',planned):''}${actual!=null?bar(realized,actual,tone):''}
  </div>
  ${boxWorkSummary(work)}
  ${timeline||planned==null?`<footer>${timeline}${planned==null?'<p>Sem permanência prevista no plano aprovado.</p>':''}</footer>`:''}
 </article>`;
}
async function loadBoxTimes(content){
 const detail=content.querySelector('[data-box-time-detail]');
 const summaries=[...content.querySelectorAll('[data-box-time-summary]')];
 const fleets=detail?[detail.dataset.boxTimeDetail]:summaries.map(node=>node.dataset.boxTimeSummary);
 if(!fleets.length)return;
 try{
  const pages=[];
  for(let start=0;start<fleets.length;start+=200){
   pages.push(api('box-time',{fleets:fleets.slice(start,start+200),detail:Boolean(detail)},AbortSignal.timeout(10000)));
  }
  const results=await Promise.all(pages);
  if(!content.isConnected)return;
  const records=new Map(results.flatMap(result=>Object.entries(result.fleets)));
  if(detail){
   if(detail.contains(document.activeElement))return;
   const fleet=detail.dataset.boxTimeDetail, boxes=records.get(fleet)||[];
   const open=new Set([...detail.querySelectorAll('details[open]')].map(node=>node.dataset.boxVisit));
   const warning=data.box_positions[fleet]?.inferred?'<p class="box-time-note amber">O box atual foi sugerido. Confirme a entrada na Oficina 3D para medir a permanência.</p>':'';
   const work=results[0].activity_hours?.[fleet]||{};
   const visits=boxes.flatMap(row=>(row.visits||[]).map(v=>({...v,box:row.box}))).sort((a,b)=>officeTime(a.entry)-officeTime(b.entry));
   const trajectory=visits.length?`<details class="movement-trajectory"><summary>Trajetória física · ${visits.length} visitas</summary><ol>${visits.map((v,i)=>`<li><b>${esc(boxName(v.box))}</b><small>${esc(recordedDateTime(v.entry))} → ${v.exit?esc(recordedDateTime(v.exit)):'Em aberto'} · ${boxDays(v.days)} d úteis</small>${canAuditMoves()?btn('Editar','movement-timeline-edit','edit','secondary history-edit',`data-id="${esc(fleet)}" data-box="${esc(v.box)}" data-entry="${esc(v.entry)}"`):''}${v.exit&&visits[i+1]&&officeTime(visits[i+1].entry)>=officeTime(v.exit)?`<small>Intervalo entre visitas: ${esc(waitText((officeTime(visits[i+1].entry)-officeTime(v.exit))/60000))} corrido(s)</small>`:''}</li>`).join('')}</ol></details>`:'';
   const history=content.querySelector('[data-fleet-history-boxes]');
   if(history){history.innerHTML=trajectory;}
   detail.innerHTML=warning+(history?'':trajectory)+(boxes.length?`<div class="box-time-grid">${boxes.map(row=>boxTimeCard(row,open.has(row.box),work[row.box])).join('')}</div>`:
    '<p class="empty">Ainda não há boxes planejados ou entradas registradas para esta frota.</p>')+
    `<p class="box-time-note">Um dia útil equivale a ${fmt(results[0].hours_per_day,2)} h de turno. A permanência soma as visitas registradas. *Horas realizadas estimadas pelos intervalos das atividades e escala dos executantes informados, sem medir pausas ou HH individuais.</p>`;
  }else{
   for(const node of summaries){
    const row=records.get(node.dataset.boxTimeSummary)?.find(box=>box.active);
    node.hidden=!row;
    if(!row)continue;
    node.textContent=boxName(row.box)+' · '+boxDays(row.actual_days)+
     (row.planned_days==null?'':' de '+boxDays(row.planned_days))+' dias úteis';
    node.classList.toggle('amber',boxDayGap(row.planned_days,row.actual_days)>0);
   }
  }
 }catch(error){
  if(detail?.isConnected)detail.innerHTML='<p class="notice">Tempo nos boxes indisponível. Atualize os dados para tentar novamente.</p>';
 }
}

const completionPageSize=8;
const completionListSize=24;
const completionLabels={'on-time':'No prazo','late':'Fora do prazo','unknown':'Sem prazo comparável'};
const completionTime=value=>value?`<time datetime="${esc(value)}"><span>${date(value)}</span>${recordHour(value)?`<small>${esc(recordHour(value))}</small>`:''}</time>`:'—';
function completionTiming(entry){return entry.timing==='late'?completionDelay(entry.end,entry.planned):completionLabels[entry.timing];}
const completionBadge=entry=>`<span class="completion-signal ${entry.timing}">${esc(completionTiming(entry))}</span>`;
const completionDetail=entry=>btn('Ver histórico e etapas','completed-detail','arrow','secondary',
 `data-id="${esc(entry.fleet)}" aria-label="Ver etapas da frota ${esc(entry.fleet)}"`);

function completionTimeline(fleet){
 const rows=scopeRows().filter(r=>r.fleet===fleet).map(r=>({...r,...(data.actual[r.id]||{})}));
 const model=fleetHistory(rows,[],{future:realInFuture,title:activityStageTitle});
 const event=e=>`<li class="fleet-event ${esc(e.kind)}"><span class="fleet-event-dot" aria-hidden="true"></span><div><small>${e.at?esc(recordedDateTime(e.at)):'Data desconhecida'}</small><b>${esc(e.label)}</b><p>${esc(e.detail)}${e.until?' · até '+esc(recordedDateTime(e.until)):''}</p>${can('edit')&&e.activity?btn('Editar','actual-edit','edit','secondary history-edit',`data-id="${esc(e.activity)}"`):''}</div></li>`;
 return `<ol class="completion-events">${model.events.map(event).join('')||'<li class="empty">Sem eventos com data registrada.</li>'}${model.undated.map(event).join('')}</ol>`;
}
function completionDelivery(rows,assets){
 return `<div class="completion-cards">${rows.map(entry=>{
  const {fleet,asset,end,stages,planned}=entry;
  return `<article class="completion-tile ${entry.timing} completion-compact" data-completed-fleet="${esc(fleet)}" aria-label="Frota ${esc(fleet)}">
   <div class="completion-asset">
    <div class="completion-tile-top"><span>Frota <b>${esc(fleet)}</b></span>${completionBadge(entry)}</div>
    <img src="${esc(fleetArt(assets.get(fleet)||asset))}" alt="" width="200" height="95" loading="lazy">
    <div class="completion-asset-copy"><h4>${esc(asset.equipment)}</h4><small>${fmt(stages,0)} ${stages===1?'etapa encerrada':'etapas encerradas'}</small></div>
   </div>
   <dl class="completion-dates">
    <div><dt>Término previsto</dt><dd>${completionTime(planned)}</dd></div>
    <div><dt>Término da manutenção</dt><dd>${completionTime(end)}</dd></div>
   </dl>
   <p class="panel-copy">${esc(technicalReleaseText(data.fleet_readiness?.[fleet]))}</p>${tvMode?'':`<footer>${completionDetail(entry)}<details class="completion-history"><summary>Linha do tempo</summary>${completionTimeline(fleet)}</details></footer>`}
  </article>`;
 }).join('')}</div>`;
}

function completionBreakdown(onTime,late,unknown){
 const slices=[['on-time','No prazo',onTime],['late','Fora do prazo',late],['unknown','Sem previsão completa',unknown]];
 const total=onTime+late+unknown;
 return `<div class="completion-breakdown">
  <div class="completion-breakdown-track" aria-hidden="true">${slices.filter(([, ,count])=>count).map(([tone,,count])=>
   `<i class="${tone}" style="width:${count*100/total}%"></i>`).join('')}</div>
  <ul class="completion-breakdown-legend">${slices.map(([tone,label,count])=>
   `<li class="${tone}"><span>${label}</span><b>${fmt(count,0)}</b></li>`).join('')}</ul>
 </div>`;
}

function completionGroupSection(group,entries,assets,index){
 const limit=tvMode?entries.length:filters('completed').groupLimits?.get(group)||completionPageSize;
 const visible=entries.slice(0,limit);
 const title='completion-group-'+index;
 return `<section class="completion-group${entries.length<=2?' is-compact':''}" data-completion-group="${esc(group)}" aria-labelledby="${title}">
  <header><div class="completion-group-name">${icon('box')}<h3 id="${title}">${esc(group)}</h3></div>
   <span class="completion-group-count"><b>${fmt(entries.length,0)}</b> ${entries.length===1?'frota finalizada':'frotas finalizadas'}</span></header>
  ${completionDelivery(visible,assets)}
  ${visible.length<entries.length?`<footer>
   <small>${fmt(visible.length,0)} de ${fmt(entries.length,0)} frotas exibidas</small>
   ${btn('Mostrar mais frotas','completed-more','down','secondary',
    `data-id="${esc(group)}" aria-label="Mostrar mais frotas de ${esc(group)}"`)}
  </footer>`:''}
 </section>`;
}

// Resumo executivo: filtros selecionam frotas inteiras; peso físico vem da mesma API da Curva S.
function executiveRows(){
 const rows=scopeRows(), f=tvMode?tvFilter:filters('executive'), query=searchKey(f.search);
 const selected=new Set(rows.filter(r=>['group','class','fleet','sector'].every(k=>!f[k]||(k==='group'?(r.group||'Sem grupo'):r[k])===f[k])&&matchesSearch(r,query)).map(r=>r.fleet));
 return rows.filter(r=>selected.has(r.fleet));
}
const queuedFleetIds=()=>Object.values(data.box_pressure||{}).flatMap(box=>box.waiting.map(entry=>entry.fleet));
function executiveData(rows=executiveRows()){
 const queued=queuedFleetIds();
 return executiveSummary(rows,{isDone:r=>done(r),isStarted:r=>!!r.actual_start&&!realInFuture(r.actual_start),isDue:plannedByNow,isLate:overdue,
  planIds:new Set(plan().map(r=>r.id)),today:data.today,impediments:activeImpediments(rows,done).map(e=>e.row.fleet),
  queued,positions:data.box_positions});
}
const executivePct=(n,d)=>d?fmt(n/d*100,1)+'%':'—';
function executivePhysical(p,a,den){
 const gap=den?(a-p)/den*100:NaN;
 return `<div class="exec-physical-kpis" title="Avanço ponderado pelas horas planejadas de cada etapa"><div><small>Planejado até hoje</small><strong class="blue">${executivePct(p,den)}</strong></div><div><small>Realizado até hoje</small><strong class="green">${executivePct(a,den)}</strong></div><div><small>Desvio físico</small><strong class="${gap<0?'red':gap>0?'green':''}">${den?signedPp(gap):'—'}</strong></div></div>${den?[[p,'start','Planejado'],[a,'done','Realizado']].map(([v,c,label])=>`<div class="exec-meter"><span>${label}</span><div><i class="exec-${c}" style="width:${Math.min(100,Math.max(0,v/den*100))}%"></i></div><b>${executivePct(v,den)}</b></div>`).join(''):'<p class="panel-copy">Sem base física aprovada para o recorte.</p>'}`;
}
function executiveRing(values,total,label){
 let offset=0;const circle=2*Math.PI*58;
 const arcs=values.map(([name,n,c])=>{const size=total?n/total*circle:0, start=offset;offset+=size;return size?`<circle cx="75" cy="75" r="58" class="exec-stroke-${c}" fill="none" stroke-width="17" stroke-dasharray="${size} ${Math.max(0,circle-size)}" stroke-dashoffset="${-start}" transform="rotate(-90 75 75)"><title>${esc(name)}: ${n}</title></circle>`:'';}).join('');
 return `<div class="exec-ring"><svg viewBox="0 0 150 150" role="img" aria-label="${esc(label)}"><circle cx="75" cy="75" r="58" fill="none" stroke="var(--line)" stroke-width="17"/>${arcs}<text x="75" y="72" text-anchor="middle" class="exec-ring-number">${esc(label)}</text><text x="75" y="88" text-anchor="middle" class="exec-ring-label">${values.length===3&&values[0][2]==='done'&&values[1][2]==='start'?'FROTAS':'NO PRAZO'}</text></svg><div class="exec-legend">${values.filter(([name,n])=>name!=='Sem referência'||n>0).map(([name,n,c,key])=>`<${!tvMode&&key?'button':'div'} ${!tvMode&&key?`type="button" data-action="executive-list" data-id="${key}"`:''}><i class="exec-${c}"></i><span>${esc(name)}<small>${name==='Sem referência'?'Fora da comparação':executivePct(n,total)}</small></span><b>${fmt(n,0)}</b></${!tvMode&&key?'button':'div'}>`).join('')}</div></div>`;
}
function executivePunctuality(m){
 const assessed=m.onTime+m.late, percentage=assessed?fmt(100*m.onTime/assessed,0)+'%':'—';
 const comparison=assessed
  ?`<progress max="${assessed}" value="${m.onTime}" aria-label="Frotas finalizadas dentro do prazo"></progress>
    <p>${fmt(m.onTime,0)} no prazo · ${fmt(m.late,0)} com atraso</p>`
  :'<p class="empty">Nenhuma frota finalizada com prazo aprovado.</p>';
 return `<section class="panel exec-panel exec-punctuality"><h2>Cumprimento dos prazos</h2>
  <div class="exec-punctuality-value"><strong>${percentage}</strong><span>No prazo · ${fmt(m.onTime,0)} de ${fmt(assessed,0)} avaliadas</span></div>
  ${comparison}<p class="exec-punctuality-outside">${pluralize(m.unknown,'frota sem prazo aprovado','frotas sem prazo aprovado')} · fora da avaliação</p></section>`;
}
function executiveDeliveryTable(report,today,completePlan){
 const dates=[...new Set([...Object.keys(report.planned),...Object.keys(report.real),today])].sort();
 let planned=0,actual=0;
 return table(['Data','Términos previstos acumulados','Términos confirmados acumulados','Desvio em frotas'],dates.map(day=>{
  planned+=report.planned[day]||0;actual+=report.real[day]||0;
  const comparable=day<=today&&completePlan;
  return [date(day),report.coverage?fmt(planned,0):'—',day<=today?fmt(actual,0):'—',comparable?fmt(actual-planned,0):'—'];
 }));
}
function executiveWeekly(m){
 if(!m.total)return '<p class="empty">Nenhuma frota no escopo.</p>';
 const asTable=!tvMode&&filters('executive').deliveryView==='table';
 const controls=tvMode?'':`<div class="segmented no-print" role="group" aria-label="Visão dos términos">
  ${[['trend','Tendência'],['table','Tabela']].map(([id,label])=>`<button type="button" data-action="executive-delivery-view" data-id="${id}" aria-pressed="${asTable===(id==='table')}" aria-controls="exec-delivery-${id}">${label}</button>`).join('')}</div>`;
 const tablePanel=tvMode?'':`<div id="exec-delivery-table"${asTable?'':' hidden'}>${executiveDeliveryTable(deliverySeries(m.entries,data.today),data.today,m.plannedCoverage===m.total)}</div>`;
 return controls+`<div id="exec-delivery-trend"${asTable?' hidden':''}>
  <div id="executive-delivery-chart" aria-label="Términos físicos acumulados em quantidade de frotas"><p class="empty">Carregando gráfico de términos físicos…</p></div>
  ${tvMode?'':'<div id="executive-delivery-groups" class="delivery-group-details"></div>'}</div>`+tablePanel+
  (m.plannedCoverage<m.total?`<p class="panel-copy delivery-note exec-warning">${pluralize(m.total-m.plannedCoverage,'frota sem prazo aprovado','frotas sem prazo aprovado')}. Desvio indisponível.</p>`:
   !tvMode&&!asTable?'<p class="panel-copy delivery-note">Use as setas do teclado ou selecione uma data no gráfico para consultar os grupos.</p>':'');
}
function mountExecutiveDelivery(content){
 const host=content.querySelector('#executive-delivery-chart'), detail=content.querySelector('#executive-delivery-groups');
 if(!host)return;
 const m=executiveData(), today=data.today, report=deliverySeries(m.entries,today), byDay=new Map();
 const getGroups=day=>{if(!byDay.has(day))byDay.set(day,deliveryGroupsAt(m.entries,day,today));return byDay.get(day);};
 let selected='';
 const showDetails=day=>{
  if(!detail||selected===day)return;
  selected=day;const groups=getGroups(day);
  detail.innerHTML=`<div class="delivery-detail-heading"><h3>Grupos com manutenção pendente</h3><small>${esc(date(day))}</small></div>${groups===null?'<p class="panel-copy">Data futura: ainda não há términos registrados para comparar.</p>':!groups.length?'<p class="panel-copy">Nenhum término previsto pendente no recorte desta data.</p>':`<div class="delivery-detail-scroll" tabindex="0" role="region" aria-label="Términos por grupo"><table><thead><tr><th>Grupo</th><th>Previstas</th><th>Encerradas</th><th>Previstas não encerradas</th><th>Déficit líquido</th></tr></thead><tbody>${groups.map(g=>`<tr><td>${esc(g.name)}</td><td>${g.planned}</td><td>${g.actual}</td><td class="amber">${g.missing}</td><td class="${g.deficit?'red':''}">${g.deficit?'-'+g.deficit:'0'}</td></tr>`).join('')}</tbody></table></div>`}${groups?.some(g=>g.missing>g.deficit)?'<p class="panel-copy">Outros términos do grupo reduziram o déficit líquido.</p>':''}`;
 };
 let fittedSize='';
 resizePhysicalChart=()=>{
  if(!host.isConnected)return;
  const options={today,count:true,completePlan:m.plannedCoverage===m.total,title:'Evolução acumulada dos términos físicos em frotas',television:!!tvMode,groupDetails:getGroups,onDate:showDetails};
  const fitted=!!host.closest('.tv-delivery-slide');
  const size=host.clientWidth+'x'+host.clientHeight;
  if(fitted&&size===fittedSize)return;
  if(fitted)fittedSize=size;
  mountPhysicalChart(host,report,{...options,chartHeight:fitted?Math.max(160,host.clientHeight-95):undefined});
  if(fitted){
   // A legenda pode quebrar em mais linhas conforme fonte, resolução e zoom.
   // Mede o espaço efetivo do SVG, não a altura total da janela.
   const svg=host.querySelector('svg.chart');
   const height=Math.max(160,Math.floor(svg?.getBoundingClientRect().height||host.clientHeight-95));
   mountPhysicalChart(host,report,{...options,chartHeight:height});
  }
 };
 resizePhysicalChart();
}
function executiveList(key,group=''){
 const m=executiveData(), list=m.entries.filter(r=>(key==='all'||r.state===key)&&(!group||r.group===group));
 modal('Frotas do resumo',`<p class="panel-copy">${list.length} frotas · ${esc(group||(key==='finished'?'Finalizadas':key==='running'?'Em reforma':key==='pending'?'Não iniciadas':'Escopo'))}</p><div class="exec-detail-list">${list.map(r=>canView('actions')?`<button type="button" data-action="fleet-drawer" data-id="${esc(r.fleet)}"><b>${esc(r.fleet)}</b><span>${esc(r.equipment)} · ${esc(r.group)}</span></button>`:`<p><b>${esc(r.fleet)}</b> · ${esc(r.equipment)} · ${esc(r.group)}</p>`).join('')||'<p class="empty">Nenhuma frota.</p>'}</div>`,'Fechar',async()=>dialog.close());
}
function setExecutiveView(key,action,id){
 filters('executive')[key]=id;
 for(const button of root.querySelectorAll(`[data-action="${action}"]`)){
  const active=button.dataset.id===id;
  button.setAttribute('aria-pressed',String(active));
  const panel=document.getElementById(button.getAttribute('aria-controls'));
  if(panel)panel.hidden=!active;
 }
}
function tvDeliveryPeriod(m,weekly){
 const start=weekly?monday(data.today):data.today,end=weekly?add(start,6):start;
 const stats=deliveryPeriod(m.entries,start,end,data.today);
 const metrics=[['Programadas no período',stats.planned,''],['Encerradas no período',stats.delivered,'green'],['Compromissos pendentes',stats.pending,'amber'],['Compromissos vencidos*',stats.overdue,'red']];
 const list=weekly?stats.commitments:stats.completed;
 return `<div class="executive-dashboard"><section class="panel exec-panel tv-period-panel"><div class="exec-groups-heading"><h2>${weekly?'Compromissos da semana':'Términos do dia'}</h2><small>${date(start)}${weekly?' – '+date(end):''}</small></div><div class="exec-kpis">${metrics.map(([label,n,c])=>`<div class="exec-kpi"><small>${label}</small><strong class="${c}">${fmt(n,0)}</strong></div>`).join('')}</div><p class="panel-copy">*Prazo em data anterior a hoje e manutenção ainda não encerrada. Términos incluem antecipações e atrasos de outros períodos.</p><div class="tv-period-grid">${list.map(r=>`<article class="box-time-card"><header><h4>${esc(r.fleet)} · ${esc(r.group)}</h4>${chip(r.actual?'Encerrada':dateKey(r.planned)<data.today?'Vencida':'Pendente',r.actual?'green':dateKey(r.planned)<data.today?'red':'amber')}</header><p>${esc(r.equipment||'')}</p><small>Prazo ${r.planned?date(r.planned):'—'} · Término ${r.actual?date(r.actual):'—'}</small></article>`).join('')||'<p class="empty">Nenhuma frota neste recorte.</p>'}</div></section></div>`;
}
function globalSearch(){
 if(!canView('actions')||tvMode)return;
 pageDetail('Pesquisa no escopo autorizado',`<label>Frota, OS, equipamento ou atividade<input type="search" id="pcm-global-query" maxlength="120" placeholder="Digite para pesquisar"></label><div id="pcm-global-results" aria-live="polite"></div>`);
 const input=dialog.querySelector('#pcm-global-query'), host=dialog.querySelector('#pcm-global-results');
 const rows=scopeRows();const paint=()=>{const q=input.value.trim();const found=findWork(rows,q,activityTitle);host.innerHTML=q?`<p class="panel-copy">${found.total} atividades encontradas${found.total>40?' · primeiras 40':''}</p><div class="quality-list">${found.rows.map(r=>`<div><b>${esc(r.fleet)}</b><span>${esc(activityTitle(r))} · OS ${esc(r.os||'—')}</span>${btn('Consultar','queue-fleet','arrow','secondary',`data-id="${esc(r.fleet)}"`)}</div>`).join('')}</div>`:'<p class="panel-copy">Informe o termo da consulta.</p>';};
 input.addEventListener('input',paint);input.addEventListener('keydown',e=>{if(e.key==='Enter')e.preventDefault();});paint();input.focus();
}
function indicatorDictionary(){return `<details class="panel pcm-indicator-dictionary"><summary><b>Dicionário dos indicadores</b></summary>${table(['Indicador','Método / critério','Origem','Unidade'],INDICATORS.map(row=>row.map(esc)))}<p class="panel-copy">A distribuição linear estimada não substitui o realizado oficial auditado. Nenhuma fórmula foi alterada.</p></details>`;}
function occupancyPanel(){
 const rows=scopeRows(), model=buildOfficeModel(rows), snapshot=occupancySnapshot(model.boxes,rows,done,inExecution);
 return `<section class="panel" id="pcm-occupancy-state"><h2>Ocupação observada dos boxes</h2><p class="panel-copy">Estado atual de todo o escopo autorizado, independente do filtro de grupo do Resumo Geral; não mede horas improdutivas. Saída requer confirmação. Sem classificação não significa ociosidade.${data.scope?' Vagas livres não são calculadas para escopo restrito.':''}</p>${table(['Box','Em execução','Impedimento registrado','Conferir saída','Sem classificação','Posição sugerida','Vagas livres'],snapshot.map(x=>[esc(boxName(x.box)),x.running,x.blocked,x.release,x.unknown,x.suggested,data.scope?'—':x.free]))}</section>`;
}
function operationalQuality(rows){
 const findings=[];
 for(const row of rows){
  if(row.status===states[2]&&!row.actual_end) findings.push({row,label:'Encerrada sem data final'});
  if(row.actual_start&&row.actual_end&&localMoment(row.actual_end)<localMoment(row.actual_start)) findings.push({row,label:'Término anterior ao início'});
  const actual=data.actual[row.id]||{};
  if(inExecution(row)&&!actual.people?.length) findings.push({row,label:'Em execução sem executante registrado'});
  if(row.status===states[1]&&!row.actual_start) findings.push({row,label:'Em andamento sem início informado'});
  if(row.status===states[2]&&!row.actual_start) findings.push({row,label:'Encerrada sem início informado'});
  if(row.status===states[0]&&Number(actual.pct)>0) findings.push({row,label:'Não iniciada com avanço registrado'});
  if(row.actual_start&&row.actual_end&&row.status!==states[2]) findings.push({row,label:'Data final informada sem encerramento'});
 }
 return findings;
}
function qualityPanel(rows){
 const issues=operationalQuality(rows);
 return `<section class="panel" id="pcm-quality"><div class="panel-head"><div><h2>Qualidade dos apontamentos</h2><p class="panel-copy">${issues.length} ocorrências no escopo visível · verificações de consistência, sem alteração automática.</p></div></div>${issues.length?'<div class="quality-list">'+issues.slice(0,15).map(({row,label})=>`<div><strong>${esc(row.fleet)}</strong><span>${esc(label)} · ${esc(activityTitle(row))}</span>${!tvMode&&can('edit')?btn('Corrigir','actual-edit','edit','secondary',`data-id="${esc(row.id)}"`):''}</div>`).join('')+'</div>':'<p class="empty">Nenhuma inconsistência nas verificações disponíveis.</p>'}${issues.length>15?`<p class="panel-copy">Primeiras 15 ocorrências de ${issues.length}.</p>`:''}</section>`;
}
function prioritiesPanel(rows){
 const model=buildOfficeModel(rows),flows=boxFlowData(model,true).map(f=>({...f,label:boxName(f.box.id)}));
 const items=commandItems(rows,{today:data.today,through:add(data.today,7),isDone:done,isLate:overdue,isRunning:inExecution,readiness:data.fleet_readiness,permanence:data.box_permanence,flows,scoped:!!data.scope||!canView('actions')});
 const labels=['Ação imediata','Conferir','Oportunidades'], tones=['red','amber','green'];
 return `<section class="panel" id="pcm-priorities"><h2>Central de comando · prioridades do dia</h2><p class="panel-copy">${items.length} ocorrências no recorte autorizado. Prazos de etapas e condições observadas, não previsão de atraso nem autorização de entrada. Apontamentos locais pendentes podem aparecer antes da sincronização.</p><div class="pcm-command-grid">${labels.map((label,i)=>{const subset=items.filter(x=>x.level===i);return `<section><h3 class="${tones[i]}">${esc(label)} · ${subset.length}</h3><div class="v10-priorities">${subset.slice(0,6).map(x=>`<article><div><b>${esc(x.fleet)} · ${esc(x.kind)}</b><small>${esc(x.detail)}</small></div>${!tvMode&&canView('actions')?btn('Consultar','fleet-drawer','arrow','secondary',`data-id="${esc(x.fleet)}"`):''}</article>`).join('')||'<p class="empty">Nenhuma ocorrência.</p>'}</div>${subset.length>6&&!tvMode?`<details><summary>Mostrar mais ${subset.length-6}</summary><div class="v10-priorities">${subset.slice(6).map(x=>`<article><div><b>${esc(x.fleet)} · ${esc(x.kind)}</b><small>${esc(x.detail)}</small></div>${canView('actions')?btn('Consultar','fleet-drawer','arrow','secondary',`data-id="${esc(x.fleet)}"`):''}</article>`).join('')}</div></details>`:subset.length>6?`<small>Primeiras 6 de ${subset.length}</small>`:''}</section>`}).join('')}</div></section>`;
}
function recordedWorkPanel(rows){
 const groups=recordedWork(rows,data.actual);
 return `<details class="panel pcm-recorded-work"><summary><b>Tempos registrados por atividade e box</b></summary><p class="panel-copy">HH das sessões confirmadas e horas úteis de impedimentos registrados. Somatórios de atividades podem se sobrepor e não equivalem a tempo improdutivo da vaga. Cobertura parcial, sem extrapolação; duração anterior ao início conhecido não é estimada.</p>${table(['Box da atividade','Atividades com HH / total','Rastreio completo','HH registradas','Paradas totais (h-atividade)','Parciais (h-atividade)','Eventos sem início histórico'],groups.map(g=>[esc(g.box==='Sem box'?g.box:boxName(g.box)),`${g.tracked}/${g.activities}`,g.complete,g.tracked?fmt(g.hh,2):'—',fmt(g.full,2),fmt(g.partial,2),g.unknownStops]))}</details>`;
}
let mobilePerson='';
function pointingSyncLabel(id,rejected){
 if(rejected.has(id))return '<small class="red">Envio recusado · conferir na fila</small>';
 if(pendingFor(id))return '<small class="amber">Aguardando sincronização</small>';
 return data.actual[id]?'<small>Apontamento confirmado</small>':'';
}
function mobileQuickWork(rows){
 const rejected=new Set(outbox.rejected(data.user,data.database_id).filter(r=>r.path==='actual').map(r=>r.body?.id));
 const selected=mobileTasks(rows,{isDone:done,isLate:overdue,isRunning:inExecution,person:mobilePerson,actual:data.actual});
 const ids=unique(rows.flatMap(r=>Array.isArray(data.actual[r.id]?.people)?data.actual[r.id].people:r.people||[]));
 return `<section class="panel pcm-mobile-work"><h2>Operação móvel · atividades prioritárias</h2><p class="panel-copy">${selected.total} atividades abertas. Filtro de executante para consulta; não altera suas permissões. A fila de envio existente continua em uso.</p><label>Executante<select id="pcm-mobile-person"><option value="">Todos do escopo</option>${ids.map(id=>`<option value="${esc(id)}" ${id===mobilePerson?'selected':''}>${esc(personLabel(id))}</option>`).join('')}</select></label><div class="pcm-mobile-task-list">${selected.rows.map(r=>`<article><div><b>${esc(r.fleet)} · ${esc(activityTitle(r))}</b><small>${esc(r.status||states[0])} · ${r.end?'Prazo '+esc(date(r.end)):'Sem prazo aprovado'}${r.block?' · Impedimento':''}</small></div>${Number.isFinite(r.pct)?`<div class="mobile-task-progress"><progress max="100" value="${Math.max(0,Math.min(100,r.pct))}" aria-label="Avanço da etapa"></progress><small>${fmt(r.pct,1)}% de avanço registrado</small></div>`:''}${pointingSyncLabel(r.id,rejected)}${btn(can('edit')?'Apontar / editar':'Consultar',can('edit')?'actual-edit':'actual','edit','primary',`data-id="${esc(r.id)}"`)}</article>`).join('')||'<p class="empty">Nenhuma atividade aberta neste filtro.</p>'}</div>${selected.total>12?'<p class="panel-copy">Primeiras 12 atividades; demais registros na consulta de frotas abaixo.</p>':''}</section>`;
}
function networkPanel(){
 const groups=groupByFleet(plan());
 const results=[...groups].map(([fleet,rows])=>({fleet,rows,result:precedenceNetwork(rows)}));
 const valid=results.filter(r=>!r.result.error);
 return `<section class="panel" id="pcm-network"><h2>Caminho crítico técnico e folgas</h2><p class="panel-copy">Rede nominal por frota, em horas de atividade. Considera TI/II e defasagens; não considera calendário, boxes, equipes compartilhadas ou conflitos de recursos. Não é o caminho crítico do cronograma operacional.</p><p class="panel-copy">${valid.length}/${results.length} redes calculáveis; dependências externas ou inválidas são sinalizadas.</p>${results.map(({fleet,rows,result})=>`<details class="v10-network"><summary>${esc(fleet)} · ${result.error?esc(result.error):fmt(result.hours,2)+' h · '+result.activities.filter(x=>x.critical).length+' etapas críticas'}</summary>${result.error?'':table(['Etapa','Início relativo (h)','Folga nominal (h)','Situação'],result.activities.map(x=>[esc(activityTitle(rows.find(r=>r.id===x.id))),fmt(x.earliest,2),fmt(x.slack,2),x.critical?'Crítica':'Com folga']))}</details>`).join('')||'<p class="empty">Sem plano aprovado.</p>'}</section>`;
}
function capacityPanel(){return `<section class="panel" id="pcm-capacity-sim"><h2>Simulador teórico de capacidade</h2><p class="panel-copy">Estimativa de HH, sem alterar a equipe ou o plano. Não considera precedências nem capacidade de box.</p><div class="v10-capacity-inputs"><label>Executantes<input type="number" min="1" max="1000" value="4" name="cap_people"></label><label>Jornada diária (h)<input type="number" min="0.5" max="24" step="0.5" value="8" name="cap_hours"></label><label>Aproveitamento (%)<input type="number" min="1" max="100" value="85" name="cap_effort"></label><label>Demanda (HH)<input type="number" min="0" value="480" name="cap_demand"></label></div><button type="button" class="secondary" data-action="capacity-calculate">Calcular</button><p id="pcm-capacity-result" role="status">27,2 HH/dia · 18 dias úteis teóricos</p></section>`;}
function intelligencePanel(){
 const rows=executiveRows(), late=rows.filter(row=>overdue(row)), track=followScope(rows), causes=pareto(track.delays), queue=queueTotals(queueBoxes());
 const fleetCount=items=>new Set(items.map(r=>r.fleet)).size;
 const soon=rows.filter(r=>!done(r)&&approvedDeadline(r)&&dateKey(approvedDeadline(r))>=data.today&&dateKey(approvedDeadline(r))<=add(data.today,7));
 const blocked=activeImpediments(rows,done), stale=track.stale;
 const [team,load]=sectorDelays(late,delayTeam)[0]||[];
 const cards=kpi('Frotas atrasadas',fleetCount(late),'Etapas vencidas','truck',late.length?'red':'')+kpi('Compromissos próximos',fleetCount(soon),'Frotas com etapas abertas nos próximos 7 dias','calendar',soon.length?'amber':'')+(!data.scope?kpi('Boxes com fila alta · oficina',queue.high,'Todo o escopo autorizado. Conforme metas cadastradas.','box',queue.high?'red':''):'')+kpi('Apontamentos defasados',stale.length,'Etapas sem atualização recente','time',stale.length?'amber':'');
 const recommendations=[team&&load?`Conferir a equipe ${delayTeamLabel(team).replace(/^equipe\s+/i,'')}: ${fmt(load.hours,1)} h restantes em etapas vencidas.`:'',blocked.length?`Revisar ${pluralize(blocked.length,'impedimento ativo','impedimentos ativos')} e suas liberações.`:'',!data.scope&&queue.high?`Conferir a admissão ${queue.high===1?'no box':'nos '+fmt(queue.high,0)+' boxes'} com fila alta.`:'',stale.length?'Atualizar apontamentos defasados antes de reprogramar.':''].filter(Boolean);
 return `<section class="panel" id="pcm-intelligence"><div class="panel-head"><div><h2>Inteligência operacional</h2><p class="panel-copy">Alertas a partir dos apontamentos e das metas do PCM.</p></div></div><div class="grid kpis">${cards}</div><div class="exec-grid"><section><h3>Causas registradas · horas pendentes</h3>${causes.length?causeBars(causes):'<p class="empty">Sem causas de atraso no recorte.</p>'}</section><section><h3>Ações sugeridas</h3>${recommendations.length?'<ul>'+recommendations.map(v=>'<li>'+esc(v)+'</li>').join('')+'</ul>':'<p class="empty">Sem alertas prioritários no recorte.</p>'}</section></div></section>${tvMode?'':prioritiesPanel(rows)}`;
}
function dayBriefPanel(){
 if(tvMode||!['administrador','planejador','encarregado','gestor'].includes(data.role))return '';
 return dayBrief(data,{today:data.today,late:unique(scopeRows().filter(row=>overdue(row)).map(row=>row.fleet)),boxName,personName:id=>personLabel(id,data.config.resources)}).html;
}
function executiveFinancePending(rows){
 const activities=new Set(rows.map(row=>row.id));
 return (data.finance||[]).filter(entry=>entry.reconciliation?.disposition==='pending'&&
  activities.has(entry.activity)&&dateKey(entry.date)<=data.today);
}
function openExecutiveFinancePending(){
 if(!canView('finance'))return;
 const pending=executiveFinancePending(executiveRows());
 if(!pending.length)return;
 pageFilters.set('finance',{
  group:filters('executive').group||'',financeStatus:'pending',
  from:pending.map(entry=>dateKey(entry.date)).sort()[0],to:data.today
 });
 goFinanceCosts('lancamentos');
}
async function mountExecutiveFinance(content){
 const host=content.querySelector('#executive-financial-context');
 if(!host)return;
 const selected=new Set(executiveRows().map(row=>row.fleet));
 try{
  const payload=await costData();
  if(!host.isConnected)return;
  const fleets=new Map([...costFleets(true)].filter(([fleet])=>selected.has(fleet)));
  const snapshot=financialSnapshot(payload,fleets);
  host.textContent=snapshot.hasReference
   ? 'Referência financeira '+snapshot.reference.id+' · desvio '+signedMoney(snapshot.deviation)+' no escopo orçado'
   : 'Sem referência financeira aprovada no recorte';
 }catch{
  if(host.isConnected)host.textContent='Referência financeira indisponível';
 }
}
function executiveGroupReview(rows,groups,details){
 const groupByFleet=new Map(rows.map(row=>[row.fleet,row.group||'Sem grupo']));
 const pendingByGroup=new Map();
 for(const fleet of new Set(rows.filter(row=>overdue(row)).map(row=>row.fleet))){
  const name=groupByFleet.get(fleet);
  pendingByGroup.set(name,(pendingByGroup.get(name)||0)+1);
 }
 const hasWeekly=layoutBlockVisible('executive','weekly_matrix');
 const weekly=hasWeekly&&filters('executive').groupView==='week';
 const review=table(['Grupo','Desvio físico','Términos pendentes','Frotas com etapa vencida','Ação'],groups.map(group=>[
  esc(group.name),`<span data-exec-group-gap="${esc(group.name)}">Calculando…</span>`,group.missingEnd,
  pendingByGroup.get(group.name)||0,canView('actions')?btn('Consultar frotas','executive-group-fleets','arrow','secondary',`data-id="${esc(group.name)}"`):'—'
 ]),'Nenhum grupo no recorte.');
 return `<section class="panel group-performance-panel"><div class="panel-head"><h2>Grupos a revisar</h2><small>Corte ${date(data.today)}</small></div>
  ${hasWeekly?`<div class="segmented no-print" role="group" aria-label="Período de análise de grupos">
   ${[['week','Semana'],['total','Acumulado']].map(([id,label])=>`<button type="button" data-action="executive-group-view" data-id="${id}" aria-pressed="${weekly===(id==='week')}" aria-controls="exec-group-${id}">${label}</button>`).join('')}
  </div>`:''}
  <div id="exec-group-total" class="executive-group-data"${weekly?' hidden':''}>${review}</div>
  ${hasWeekly?`<div id="exec-group-week"${weekly?'':' hidden'}><h3>Desempenho semanal por grupo</h3><div id="group-weekly-matrix" aria-live="polite">Calculando desvios…</div></div>`:''}
  <details><summary>Consultar planejamento e frotas por grupo</summary>${details}</details>
 </section>`;
}
function executivePage(){
 const previewRows=executiveRows();
 const rows=previewRows.map(r=>pendingFor(r.id)?{...r,status:states[0],pct:0,actual_start:'',actual_end:'',block:'',paused:false,...data.actual[r.id]}:r);
 const m=executiveData(rows), f=filters('executive'), dueByDay=m.entries.filter(r=>r.planned&&dateKey(r.planned)<=data.today).length, delta=m.finished-dueByDay;
 const metric=(title,value,detail,key,c)=>`<${!tvMode&&key?'button':'div'} class="exec-kpi"${hintAttr(title)} ${!tvMode&&key?`type="button" data-action="executive-list" data-id="${key}"`:''}><small>${title}</small><strong class="${c||''}">${value}</strong><span>${detail}</span></${!tvMode&&key?'button':'div'}>`;
 const top=`<div class="exec-kpis">${metric('Frotas no escopo',fmt(m.total,0),tvMode?'Escopo ativo':esc(f.group||'Todos os grupos'),'all')}${metric('Finalizadas',`${m.finished}/${m.total}`,executivePct(m.finished,m.total),'finished','green')}${metric('Em reforma',fmt(m.running,0),executivePct(m.running,m.total),'running','blue')}${metric('Não iniciadas',fmt(m.pending,0),executivePct(m.pending,m.total),'pending')}</div>`;
 const completion=`<section class="panel exec-panel"><h2>Términos físicos até hoje</h2><div class="exec-physical-kpis"><div><small>Planejadas</small><strong>${m.plannedCoverage?dueByDay:'—'}</strong></div><div><small>Realizadas</small><strong class="green">${m.finished}</strong></div><div><small>Desvio</small><strong class="${delta<0?'red':'green'}">${m.plannedCoverage===m.total&&m.total?(delta>0?'+':'')+delta:'—'}</strong></div></div><div class="exec-compact-stat"><span>Liberadas tecnicamente (não equivale à entrega)</span><b>${m.entries.filter(e=>data.fleet_readiness?.[e.fleet]?.release_status==='released').length}</b></div><div class="exec-compact-stat"><span>Atividades encerradas</span><b>${fmt(m.stepsDone,0)}/${fmt(m.steps,0)} · ${executivePct(m.stepsDone,m.steps)}</b></div>${m.plannedCoverage<m.total?`<p class="panel-copy exec-warning">${fmt(m.total-m.plannedCoverage,0)} ${m.total-m.plannedCoverage===1?'frota':'frotas'} sem prazo aprovado. Desvio indisponível.</p>`:''}${!tvMode&&canView('completed')?btn('Ver reformas finalizadas','executive-completed','arrow','secondary'):''}</section>`;
 const physical=`<section class="panel exec-panel exec-physical-panel"><h2>Avanço físico acumulado</h2><div id="executive-physical" aria-live="polite"><p class="panel-copy">Calculando avanço físico…</p></div></section>`;
 const punctuality=executivePunctuality(m);
 const lateByGroup=new Map(), lateSteps=groupByFleet(rows.filter(r=>overdue(r)));
 for(const fleet of m.entries.filter(f=>f.late)){
  if(!lateByGroup.has(fleet.group))lateByGroup.set(fleet.group,[]);
  lateByGroup.get(fleet.group).push(fleet);
 }
 const delays=`<section class="panel exec-delays"><h2>Frotas em atraso por grupo</h2>${[...lateByGroup].sort((a,b)=>b[1].length-a[1].length||a[0].localeCompare(b[0])).map(([name,fleets])=>`<details><summary>${esc(name)} · ${fleets.length} frota(s)</summary>${fleets.map(fleet=>`<article>${canView('actions')?btn(fleet.fleet,'fleet-drawer','truck','secondary',`data-id="${esc(fleet.fleet)}"`):esc(fleet.fleet)} ${(lateSteps.get(fleet.fleet)||[]).map(r=>esc(activityTitle(r))+(r.block?' · '+esc(r.block):'')).join(' · ')}</article>`).join('')}</details>`).join('')||'<p>Nenhuma frota em atraso no grupo selecionado.</p>'}</section>`;
 const operation=`<div class="exec-kpis exec-operational">${metric('Frotas atrasadas',m.delayed,'Etapas vencidas','','red')}${metric('Com impedimento',m.impeded,'Ocorrência ativa','','amber')}${metric('Em fila',m.queued,'Aguardando entrada','')}${metric('Nos boxes',m.occupied,'Posições confirmadas','')}</div>`;
 const chart=`<section class="panel exec-panel curve-hero exec-delivery-panel"><div class="curve-heading"><h2>Evolução acumulada dos términos físicos</h2><small>Data de corte · ${date(data.today)}</small></div>${executiveWeekly(m)}</section>`;
 const groupMetrics=groupPerformance(rows,plan(),{today:data.today,isDone:r=>done(r),isStarted:r=>!!r.actual_start&&!realInFuture(r.actual_start),positions:data.box_positions,queued:queuedFleetIds()});
 const groups=`<section class="panel exec-panel group-performance-panel"><div class="panel-head"><h2>Planejamento e desvios por grupo</h2><small>Corte ${date(data.today)}</small></div>${groupPerformanceCards(groupMetrics,{owner:name=>groupOwner(name)?.owner||'',tv:!!tvMode,canFleet:canView('actions'),canCurve:canView('curve')})}${tvMode?'':'<p class="panel-copy">Desvio líquido = realizado menos previsto. As pendências consideram as próprias frotas previstas, mesmo quando outras foram antecipadas. Datas e quantidades previstas vêm da baseline; avanço físico usa a mesma base da Curva S.</p>'}</section>`;
 if(tvMode){
  const status=`<section class="panel exec-panel"><h2>Situação das frotas</h2>${executiveRing([['Finalizadas',m.finished,'done','finished'],['Em reforma',m.running,'start','running'],['Não iniciadas',m.pending,'free','pending']],m.total,fmt(m.total,0))}</section>`;
  const operations=`<section class="panel exec-panel"><h2>Situação operacional</h2>${operation}</section>`;
  const dashboard=body=>`<div class="executive-dashboard">${body}</div>`;
  const slides={
   executive_today:()=>tvSection('executive_today',tvDeliveryPeriod(m,false)),
   executive_week:()=>tvSection('executive_week',tvDeliveryPeriod(m,true)),
   executive:()=>tvSection('executive',dashboard(top+status),'tv-exec-overview')+
    tvSection('executive',dashboard(completion),'tv-exec-performance',{key:'executive-completion',title:'Términos físicos até hoje'})+
    tvSection('executive',dashboard(operations),'tv-exec-performance',{key:'executive-operations',title:'Situação operacional'}),
   executive_performance:()=>tvSection('executive_performance',dashboard(physical),'tv-exec-performance',{key:'executive-physical',title:'Avanço físico acumulado'})+
    tvSection('executive_performance',dashboard(punctuality),'tv-exec-performance',{key:'executive-punctuality',title:'Cumprimento dos prazos'}),
   executive_deliveries:()=>tvSection('executive_deliveries',dashboard(chart),'tv-delivery-slide'),
   executive_groups:()=>tvSection('executive_groups',dashboard(groups),'tv-group-performance'),
   intelligence:()=>tvSection('intelligence',intelligencePanel()),
   priorities:()=>tvSection('priorities',prioritiesPanel(executiveRows()))
  };
  return (tvMode.section?tvRun(tvMode.section):Object.keys(EXECUTIVE_TV)).map(id=>slides[id]?.()||'').join('');
 }
 const summary=`<div class="exec-grid exec-progress-grid">${physical}${punctuality}${completion}</div>`;
 const reference=data.baseline?.id!=null?'Plano aprovado · versão '+data.baseline.id:'Sem plano aprovado';
 const pending=canView('finance')?executiveFinancePending(rows):[];
 const costDecision=pending.length?`<div class="actions"><span>${pluralize(pending.length,'lançamento a conciliar','lançamentos a conciliar')}</span>
  ${btn('Conferir conciliação','executive-finance-pending','list','secondary')}</div>`:'';
 const decisions=exceptionPanel(data,canView('actions'),new Set(rows.map(row=>row.fleet)),'O que pede decisão',costDecision);
 const brief=dayBriefPanel();
 const groupReview=executiveGroupReview(rows,groupMetrics,`<p class="panel-copy">Desvio líquido = realizado menos previsto. As pendências consideram as próprias frotas previstas, mesmo quando outras foram antecipadas.</p>`+groupPerformanceCards(groupMetrics,{owner:name=>groupOwner(name)?.owner||'',canFleet:canView('actions'),canCurve:canView('curve')})+delays);
 return `<div class="executive-dashboard"><div class="exec-context panel-copy"><b>${esc(f.group||'Todos os grupos autorizados')}</b><span>Corte ${date(data.today)}</span><span>${esc(reference)}</span>${canView('costs')?'<span id="executive-financial-context" aria-live="polite">Consultando referência financeira…</span>':''}</div>
  <form id="executive-filters" class="filters exec-filter">${select('Grupo','group',unique(scopeRows().map(r=>r.group||'Sem grupo')),f.group,'Todos')}${btn('Limpar','executive-clear','clear','secondary')}${canUse('print')?btn('Salvar relatório em PDF','print','printer','secondary'):''}<p class="notice" role="alert"></p></form>
  ${layoutBlock('executive','executive-kpis',top)}
  <div data-executive-exceptions>${decisions}</div>
  ${layoutBlock('executive','executive-progress',summary)}
  ${layoutBlock('executive','executive-groups',groupReview)}
  ${layoutBlock('executive','executive-trend',chart)}
  ${brief?`<details class="panel"><summary>Decisão do dia · todo o escopo autorizado</summary>${brief}</details>`:''}
  <details class="panel"><summary>Ocupação, execução e escopo da reforma</summary>${operation}${decisionPanel(rows,{isDone:done,isRunning:inExecution,pending:previewRows.filter(r=>pendingFor(r.id)).length})}</details>
  <details class="panel pcm-advanced-analysis"><summary>Análises complementares e critérios</summary>${intelligencePanel()}${qualityPanel(executiveRows())}${occupancyPanel()}${recordedWorkPanel(executiveRows())}${indicatorDictionary()}</details></div>`;
}
function completedPage(){
 const selection=tvMode?{...tvFilter,period:'all'}:filters('completed');
 const {all,matches,range}=completionSelection(selection);
 const groupView=tvMode||selection.view==='groups';
 const empty=all.length?'Nenhuma frota finalizada corresponde aos filtros.':'Nenhuma frota tem todas as etapas encerradas no escopo disponível.';
 let results=`<p class="empty">${empty}</p>`;
 if(matches.length){
  if(groupView){
   const assets=new Map(equipmentCatalog().map(asset=>[asset.fleet,asset]));
   results=`<div class="completion-groups">${groupCompletedFleets(matches).map(([group,entries],index)=>completionGroupSection(group,entries,assets,index)).join('')}</div>`;
  }else results=completionList(matches,selection);
 }
 const metrics=completionMetrics(matches);
 if(tvMode)return tvSection('completed',`<section class="completion-view" aria-label="Reformas finalizadas">${metrics}${results}</section>`);
 const period=selection.period||'30';
 const active=Boolean(selection.search||selection.group||selection.timing||period!=='30');
 const groupOptions=unique(all.map(entry=>entry.asset.group||'Sem grupo'));
 const rangeText=range.from&&range.to?` de ${date(range.from)} a ${date(range.to)}`:
  range.from?` desde ${date(range.from)}`:range.to?` até ${date(range.to)}`:' em todo o período';
 const summary=pluralize(matches.length,'frota encerrada','frotas encerradas')+rangeText;
 return `<section class="completion-view completion-register" aria-label="Reformas finalizadas">
  <header class="completion-register-head"><p role="status">${esc(summary)}</p>
   ${matches.length?btn('Exportar recorte','completed-export','download','secondary no-print','title="Baixar as reformas deste recorte em CSV"'):''}</header>
  <div class="completion-register-controls no-print">
   <form class="filters completion-register-filters" id="completed-filters" aria-label="Filtrar reformas finalizadas">
    ${input('Buscar frota ou O.S.','search',selection.search,'search','maxlength="120" placeholder="Frota, equipamento ou O.S."')}
    ${select('Período','period',[['30','Últimos 30 dias'],['all','Todo o período'],['custom','Personalizado']],period)}
    ${select('Grupo','group',groupOptions,selection.group,'Todos os grupos')}
    ${period==='custom'?input('Finalizada de','from',selection.from,'date')+input('Até','to',selection.to,'date'):''}
    <details class="completion-extra-filters"${selection.timing?' open':''}><summary>Prazo${selection.timing?' · '+esc(completionLabels[selection.timing]):''}</summary>
     ${select('Situação do prazo','timing',[['on-time','No prazo'],['late','Com atraso'],['unknown','Sem prazo comparável']],selection.timing,'Todas')}</details>
    ${active?btn('Limpar filtros','completed-clear','clear','secondary'):''}
    <p class="notice" role="alert"></p>
   </form>
   <div class="segmented completion-view-switch" role="group" aria-label="Forma de exibição">
    ${[['list','Lista'],['groups','Por grupo']].map(([id,label])=>btn(label,'completed-view','','',`data-id="${id}" aria-pressed="${groupView===(id==='groups')}" aria-controls="completed-results"`)).join('')}
   </div>
  </div>
  <div id="completed-results">${results}</div>
  <details class="completion-indicators"><summary>Indicadores do recorte</summary>${metrics}</details>
 </section>`;
}
function completionSelection(selection){
 const all=completedFleets(scopeRows(),row=>done(row)), query=searchKey(selection.search);
 const range=completionRange(selection,data.today);
 const matches=all.filter(entry=>(!selection.group||selection.group===(entry.asset.group||'Sem grupo'))&&
  (!range.from||dateKey(entry.end)>=range.from)&&(!range.to||dateKey(entry.end)<=range.to)&&
  (!selection.class||selection.class===entry.asset.class)&&(!selection.fleet||selection.fleet===entry.fleet)&&
  (!selection.sector||entry.sectors.includes(selection.sector))&&(!selection.timing||selection.timing===entry.timing)&&
  (matchesSearch(entry.asset,query)||entry.orders.some(os=>searchKey(os).includes(query))));
 if(selection.ascending)matches.sort((a,b)=>a.end.localeCompare(b.end)||compareFleets(a.fleet,b.fleet));
 return {all,matches,range};
}
function completionMetrics(matches){
 const onTime=matches.filter(entry=>entry.timing==='on-time').length;
 const late=matches.filter(entry=>entry.timing==='late').length;
 const evaluated=onTime+late;
 return `<div class="completion-hero">
   <div class="completion-heading"><h2>Reformas encerradas</h2><p class="panel-copy">Somente frotas da reforma. Encerramento físico não equivale à liberação técnica ou à entrega à operação.</p>
    <dl class="completion-metrics">
     <div><dt>Frotas finalizadas</dt><dd>${fmt(matches.length,0)}</dd></div>
     <div><dt>Encerradas no prazo</dt><dd>${evaluated?fmt(onTime/evaluated*100,0)+'% · '+onTime+'/'+evaluated:'—'}</dd></div>
     <div><dt>Liberadas tecnicamente</dt><dd>${fmt(matches.filter(e=>data.fleet_readiness?.[e.fleet]?.release_status==='released').length,0)}</dd></div><div><dt>Backlog encerrado</dt><dd>${fmt(sum(matches.map(entry=>entry.backlog)))+' h'}</dd></div>
    </dl>
   </div>
   ${completionBreakdown(onTime,late,matches.length-evaluated)}
  </div>`;
}
function completionList(matches,selection){
 const limit=selection.listLimit||completionListSize;
 const direction=selection.ascending?'ascending':'descending';
 const sortLabel=selection.ascending?'Ordenar do encerramento mais recente para o mais antigo':'Ordenar do encerramento mais antigo para o mais recente';
 return `<div class="table-wrap completion-list-wrap"><table class="completion-list-table" aria-label="Frotas encerradas" role="table">
  <thead role="rowgroup"><tr role="row"><th scope="col" role="columnheader">Frota</th><th scope="col" role="columnheader">Grupo</th>
   <th scope="col" role="columnheader" class="completion-sort" aria-label="Encerrada em" aria-sort="${direction}">
    <button type="button" class="completion-sort-button" data-action="completed-sort" aria-label="${sortLabel}">Encerrada em ${icon(selection.ascending?'up':'down')}</button>
    <span class="completion-sort-print">Encerrada em</span>
   </th><th scope="col" role="columnheader">Prazo</th><th scope="col" role="columnheader">Liberação técnica</th><th scope="col" role="columnheader" class="no-print">Detalhes</th></tr></thead>
  <tbody role="rowgroup">${matches.slice(0,limit).map(entry=>{
   const {fleet,asset,end}=entry;
   const release=data.fleet_readiness?.[fleet];
   const status=release?.release_status;
   const releaseLabel=status==='released'?'Liberada':status==='review'?'Revisar liberação':'A conferir';
   return `<tr role="row" data-completed-fleet="${esc(fleet)}">
    <td role="cell" data-label="Frota"><strong class="completion-fleet-id">${esc(fleet)}</strong>${asset.equipment?`<small>${esc(asset.equipment)}</small>`:''}</td>
    <td role="cell" data-label="Grupo">${esc(asset.group||'Sem grupo')}</td>
    <td role="cell" data-label="Encerrada em">${completionTime(end)}</td>
    <td role="cell" data-label="Prazo">${completionBadge(entry)}</td>
    <td role="cell" data-label="Liberação técnica"><span class="chip ${status==='released'?'green':'amber'}" title="${esc(technicalReleaseText(release))}">${releaseLabel}</span></td>
    <td role="cell" data-label="Detalhes" class="no-print">${btn('Ver ficha','completed-detail','chevronRight','completion-record-link',`data-id="${esc(fleet)}" aria-label="Ver ficha da frota ${esc(fleet)}"`)}</td></tr>`;
  }).join('')}</tbody></table></div>
  ${limit<matches.length?`<div class="actions completion-list-more no-print"><span>${fmt(limit,0)} de ${fmt(matches.length,0)} frotas</span>${btn('Mostrar mais frotas','completed-list-more','down','secondary')}</div>`:''}`;
}
function exportCompleted(){
 if(tvMode||!canView('completed'))return;
 const {matches}=completionSelection(filters('completed'));
 if(!matches.length)return;
 const records=[['Frota','Equipamento','Grupo','Encerrada em','Prazo','Término previsto','Liberação técnica','O.S.'],...matches.map(entry=>[
  entry.fleet,entry.asset.equipment,entry.asset.group||'Sem grupo',entry.end,completionTiming(entry),entry.planned,
  technicalReleaseText(data.fleet_readiness?.[entry.fleet]),entry.orders.join(', ')
 ])];
 const csv=records.map(row=>row.map(csvCell).join(';')).join('\r\n');
 const url=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));
 Object.assign(document.createElement('a'),{href:url,download:`pcm-reformas-finalizadas-${data.today}.csv`}).click();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
}

function readinessPanel(fleet){
 if(tvMode||!canView('actions')||data.role==='tv')return '';
 const r=data.fleet_readiness?.[fleet];
 const status=technicalReleaseText(r);
 const count=readinessCount(r);
 const ready=CHECKS.every(([key])=>['inspection','functional_test'].includes(key)?
  r?.checks?.[key]==='ready':['ready','not_applicable'].includes(r?.checks?.[key]));
 const tasks=scopeRows().filter(row=>row.fleet===fleet);
 const activitiesClosed=tasks.length>0&&tasks.every(row=>done(row)&&row.actual_start&&row.actual_end&&!row.block);
 const missing=[!activitiesClosed?'encerre as atividades ativas com início e término válidos':'',
  !ready?'conclua o checklist, incluindo inspeção e teste funcional':''].filter(Boolean);
 return `<details class="panel pcm-readiness"><summary>Prontidão e liberação técnica · ${count}/6 · ${esc(status)}</summary>
 <p class="panel-copy">Conferência declarada pelo responsável; não consulta estoque nem modifica a Curva S ou a movimentação física.</p>
 <div class="pcm-readiness-grid">${CHECKS.map(([key,label])=>`<div><small>${esc(label)}</small><strong>${esc(OPTIONS.find(([id])=>id===(r?.checks?.[key]||'unknown'))?.[1]||'Não conferido')}</strong></div>`).join('')}</div>
 ${r?.note?`<p>${esc(r.note)} · ${esc(r.author||'')} · ${esc(r.stamp||'')}</p>`:''}
 ${r?.release?`<p>${esc(status)} · ${esc(r.release.author)} · ${esc(r.release.stamp)} · ${esc(r.release.note)}</p>`:''}
 ${can('edit')&&isAdmin()&&missing.length?`<p class="panel-copy">Para registrar a liberação, ${esc(missing.join(' e '))}.</p>`:''}
 <div class="actions">${can('edit')&&(!r?.release||isAdmin())?btn('Conferir prontidão','readiness-edit','edit','secondary',`data-id="${esc(fleet)}"`):''}${can('edit')&&isAdmin()&&!missing.length?btn(r?.release?'Revalidar liberação':'Registrar liberação','readiness-release','check','secondary',`data-id="${esc(fleet)}"`):''}${can('edit')&&isAdmin()&&r?.release?btn('Revogar liberação','readiness-revoke','clear','secondary',`data-id="${esc(fleet)}"`):''}</div></details>`;
}
function editReadiness(fleet,action){
 const r=data.fleet_readiness?.[fleet];
 const fields=action==='checklist'?CHECKS.map(([key,label])=>select(label,key,OPTIONS,r?.checks?.[key]||'unknown')).join(''):'';
 modal(action==='checklist'?'Conferir prontidão':action==='release'?'Liberação técnica':'Revogar liberação',`<p>Frota ${esc(fleet)}. ${action==='release'?'Confirme pessoalmente a inspeção e o teste funcional. A API confere as atividades encerradas.':action==='checklist'?'Justifique os itens não aplicáveis e registre evidências.':'Informe o motivo da revogação.'}</p><div class="pcm-readiness-grid">${fields}</div><label>Justificativa / evidência<textarea name="note" required maxlength="1500">${action==='checklist'?esc(r?.note||''):''}</textarea></label>`,'Confirmar',async values=>{
  const payload={fleet,action,version:r?.version||0,database_id:data.database_id,note:values.note};
  if(action==='checklist')payload.checks=Object.fromEntries(CHECKS.map(([key])=>[key,values[key]]));
  await api('fleet-readiness',payload);
  await showCommitted({close:()=>dialog.close(),refresh:load,notify:note,message:'Registro técnico salvo.'});
 });
}
function actionFleetPanel(item,activities){
 const {asset,rows,reform,late,span}=item, {fleet}=asset;
 const owner=groupOwner(asset.group);
 return `<section class="panel frota-detail" id="action-detail" aria-labelledby="action-detail-title">
  <header class="frota-detail-head"><div>
   ${btn('Voltar às frotas','action-close','arrow','secondary')}
   <h2 id="action-detail-title" tabindex="-1">${esc(fleet)} · ${esc(asset.equipment||missingEquipmentName)}</h2>
   ${fleetStartContext(asset.group,activeFleetStage(reform)?.sector,span?.start,reform)}
   ${span?`<small>Período aprovado · ${date(span.start)} a ${date(span.end)}</small>`:''}</div>
   <div class="drawer-status">${chip(...actionStatus(rows,reform))}${late.length?chip(pluralize(late.length,'etapa vencida','etapas vencidas'),'red'):''}</div>
  </header>
  <div class="fleet-detail-metrics">
   <div class="fleet-sheet-progress" data-fleet-progress="${esc(fleet)}" data-progress-sheet>Calculando avanço…</div>
   <div><small>Responsável</small><strong>${esc(owner?.owner||'A definir')}</strong></div>
   <div><small>Box e fila</small>${fleetBoxLines(fleet).map(line=>'<strong>'+esc(line)+'</strong>').join('')}</div>
  </div>
  <div class="actions no-print">
   ${data.reform_queue?fleetQueueControl(fleet):''}
   ${late.length||item.stale?btn('Copiar cobrança','action-nudge','list','secondary',`data-id="${esc(fleet)}"`):''}
   ${canAuditMoves()?btn('Histórico de movimentações','movement-audit','list','secondary',`data-id="${esc(fleet)}"`):''}
   ${canView('office')?btn('Ver fluxo do box','fleet-in-flow','box','secondary',`data-id="${esc(fleet)}"`):''}
  </div>
  <details class="box-time-section operation-fold" aria-labelledby="box-time-title">
   <summary id="box-time-title">Tempo nos boxes · consultar</summary>
   <p class="panel-copy">Em ordem do primeiro início previsto por box · dias úteis · visitas repetidas agrupadas · horas programadas × realizadas estimadas</p>
   <div data-box-time-detail="${esc(fleet)}"><p class="empty">Calculando permanência…</p></div>
  </details>
  ${actionFleetWorkspace(reform,rows,activities)}
  ${readinessPanel(fleet)}
  ${passportButton(fleet)}
  <details class="fleet-history-fold"><summary>Consultar histórico de apontamentos</summary>${fleetHistoryPanel(fleet,rows)}</details>
 </section>`;
}
const ACTION_LENSES=[['all','Todas'],['critical','Pendências críticas'],['impediments','Impedimentos ativos'],['running','Em execução'],['late','Vencidas'],['stale','Sem apontamento'],['queue','Na fila']];
function actionsPage(){
 const scope=scopeRows(), assets=equipmentCatalog(), applied=tvMode?tvFilter:filters();
 const positions=data.box_positions, boxes=new Map(data.config.resources.boxes.map(box=>[box.id,box]));
 if(!tvMode)actionInsight={causes:delayCauses(scope)};
 const all=groupByFleet(scope), reforms=fleetReforms(all), activities=new Map(scope.map(row=>[row.id,row]));
 const windows=fleetScheduleWindows(plan()), query=searchKey(applied.search);
 const tracking=followScope(scope);
 const causesByFleet=new Map();
 for(const entry of tracking.delays){
  if(!causesByFleet.has(entry.fleet))causesByFleet.set(entry.fleet,new Set());
  causesByFleet.get(entry.fleet).add(entry.cause);
 }
 const lens=tvMode?'all':ACTION_LENSES.some(([id])=>id===actionLens)?actionLens:'all';
 const staleByFleet=new Map();
 for(const entry of tracking.stale)if(!staleByFleet.has(entry.fleet)||entry.hours>staleByFleet.get(entry.fleet).hours)staleByFleet.set(entry.fleet,entry);
 const build=asset=>{
  const fleet=asset.fleet, rows=all.get(fleet)||[];
  return {asset,rows,reform:reforms.get(fleet)||reformState(rows),position:actionBox(positions[fleet],boxes),
   span:windows.get(fleet),stale:staleByFleet.get(fleet),late:rows.filter(row=>overdue(row)&&(!applied.team||delayTeam(row)===applied.team)).sort(compareActivityDue)};
 };
 // A TV inclui frotas concluídas no recorte por setor.
 const inSector=item=>!applied.sector||item.rows.some(row=>(tvMode||(lens==='late'?overdue(row):!done(row)))&&delaySector(row)===applied.sector);
 const finishedIds=new Set(data.scope?[]:completedFleets(scope,row=>done(row)).filter(entry=>data.fleet_readiness?.[entry.fleet]?.release_status==='released').map(entry=>entry.fleet));
 const matching=assets.filter(asset=>
  (!applied.group||asset.group===applied.group)&&(!applied.class||asset.class===applied.class)&&(!applied.fleet||asset.fleet===applied.fleet)&&matchesSearch(asset,query)
 ).map(build).filter(item=>!finishedIds.has(item.asset.fleet)||Boolean(positions[item.asset.fleet]?.box)||(!tvMode&&Boolean(query||applied.fleet))).filter(inSector).filter(item=>!applied.team||item.rows.some(row=>(lens==='late'?overdue(row):!done(row))&&delayTeam(row)===applied.team)).filter(item=>!applied.cause||causesByFleet.get(item.asset.fleet)?.has(applied.cause))
 .sort((a,b)=>Number(Boolean(b.late.length))-Number(Boolean(a.late.length))||
  (a.late[0]&&b.late[0]?approvedDeadline(a.late[0]).localeCompare(approvedDeadline(b.late[0])):0)||
  compareReformPriority(a.reform,b.reform)||
  Number(Boolean(b.reform.open.length))-Number(Boolean(a.reform.open.length))||
  (windows.get(a.asset.fleet)?.start||'9999').localeCompare(windows.get(b.asset.fleet)?.start||'9999')||
  compareFleets(a.asset.fleet,b.asset.fleet));
 const queued=new Set(queuedFleetIds());
 const tests={all:()=>true,impediments:item=>activeImpediments(item.rows,done).length>0,running:item=>item.reform.running.some(productiveExecution),late:item=>item.late.length>0,stale:item=>Boolean(item.stale),queue:item=>queued.has(item.asset.fleet),
  critical:item=>Boolean(item.late.length||item.stale||item.reform.open.some(row=>row.paused||row.block))};
 if(tvMode){
  const cards=matching.map(item=>actionFleetTile(item,activities)).join('');
  return tvSection('fleets',panel('Frotas da reforma',
   cards?`<div class="action-fleets is-cartoes tv-fleet-cards">${cards}</div>`:'<p class="empty">Nenhuma frota neste recorte.</p>',
   '',pluralize(matching.length,'frota','frotas')+' · '+pluralize(matching.filter(tests.late).length,'atrasada','atrasadas')));
 }
 const visible=matching.filter(tests[lens]);
 const sectors=[...new Set(scope.map(row=>delaySector(row)).filter(Boolean))].sort(natural.compare);
 const causes=[...new Set(tracking.delays.map(entry=>entry.cause).filter(Boolean))].sort(natural.compare);
 const teams=unique(scope.map(delayTeam).filter(Boolean)).sort((a,b)=>natural.compare(delayTeamLabel(a),delayTeamLabel(b)));
 const controls=actionFilters(assets,applied,sectors,causes,teams);
 const tabs=ACTION_LENSES.map(([id,label])=>`<button type="button" data-action="action-lens" data-id="${id}" aria-pressed="${lens===id}">${label}
  <b>${fmt(matching.filter(tests[id]).length,0)}</b></button>`).join('');
 const chosen=actionFleet?assets.find(asset=>asset.fleet===actionFleet.fleet):null;
 if(chosen)return actionFleetPanel(build(chosen),activities);
 if(actionFleet)actionFleet=null;
 const count=Math.min(visible.length,fleetLimit);
 const late=matching.filter(tests.late), critical=matching.filter(tests.critical), running=matching.filter(tests.running), waiting=matching.filter(tests.queue);
 const tile=(label,items,caption,glyph,tone,id)=>kpiLink(label,fmt(items.length,0),caption,glyph,items.length?tone:'',
  `data-action="action-lens" data-id="${id}"`);
 const kpis=`<div class="grid kpis fleet-ops-kpis" aria-label="Indicadores de frotas">
  ${tile('Pendências críticas',critical,'Frotas vencidas, impedidas ou sem atualização','checklist','red','critical')}
  ${tile('Frotas atrasadas',late,'Com etapa vencida','alert','red','late')}
  ${tile('Em execução',running,'Frotas com etapa produtiva','play','','running')}
  ${tile('Na fila do box',waiting,'Frotas liberadas aguardando entrada','box','amber','queue')}</div>`;
 return `<div class="actions-page stack">${can('edit')&&!tvMode?btn('Regularizar O.S.','order-queue','edit','secondary'):''}${mobileEntry?mobileQuickWork(scope):kpis}${controls}${pendingExitsPanel()}${mobileEntry?'':actionWhere(actionOverviewRows(scope))}
  <section class="fleet-ops-board" aria-labelledby="action-list-title">
   <div class="fleet-ops-board-head"><h2 id="action-list-title">Cartões de frota <small>${fmt(visible.length,0)}</small></h2>${canView('completed')?btn('Consultar finalizadas','go-completed','check','secondary'):''}${!tvMode&&!mobileEntry&&canUse('print')?btn('Etiquetas QR','fleet-qr','grid','secondary',`data-id="${esc(visible.map(row=>row.fleet).join('\n'))}"`):''}
    <div class="lens-tabs" role="group" aria-label="Filtrar cartões de frota">${tabs}</div></div>
   ${visible.length?`<div class="action-fleets is-cartoes">${visible.slice(0,count).map(item=>actionFleetTile(item,activities)).join('')}</div>`:
   '<p class="panel empty">Nenhuma frota neste recorte.</p>'}
   ${count<visible.length?`<div class="fleet-more">${btn('Mostrar mais frotas','fleet-more','plus','secondary')}<small>${count} de ${visible.length}</small></div>`:''}
  </section></div>`;
}
// Leva a Frotas (lista já filtrada e, se for o caso, com o detalhe de uma frota aberto). Na TV e sem acesso a Frotas, devolve false.
function goToFleets(filter={},lens='all',fleet='',stageView=''){
 if(tvMode||!canView('actions'))return false;
 // Vindo da Curva S, o recorte da tela (grupo, classe e busca) acompanha quem clica.
 const from=filters(), carried=!fleet&&page()==='curve'?Object.fromEntries(['group','class','search'].filter(key=>from[key]).map(key=>[key,from[key]])):{};
 pageFilters.set('actions',{...carried,...filter});
 actionLens=lens;fleetLimit=24;fleetBoardScroll=0;
 actionFleet=fleet?{fleet,stageView:stageView||undefined}:null;
 if(dialog.open)dialog.close();
 if(page()==='actions'){
  render();
  // Vindo do painel "Onde está o atraso", a lista filtrada fica no alto da tela; vindo de fora, a página começa do topo.
  const list=fleet?null:document.querySelector('.fleet-ops-board');
  if(list)list.scrollIntoView({block:'start'});else window.scrollTo(0,0);
 }else go('actions');
 return true;
}
// Uma frota é sempre o mesmo objeto: clicar nela, em qualquer tela, abre o mesmo detalhe (a gaveta só resta na TV).
function openFleet(fleet,view='all'){
 if(!goToFleets({},view==='late'?'late':'all',fleet))openFleetDrawer(fleet,view);
}
function paintActionFleet(button){
 const fleet=button.dataset.id;
 if(page()!=='actions')return openFleet(fleet);
 if(actionFleet?.fleet!==fleet)return showActionFleet(fleet);
 closeActionFleet(fleet);
}
function closeActionFleet(fleet){
 actionFleet=null;
 render();
 window.scrollTo(0,fleetBoardScroll);
 [...document.querySelectorAll('.action-fleet-toggle')].find(item=>item.dataset.id===fleet)?.focus({preventScroll:true});
}
function showActionFleet(fleet){
 if(!actionFleet)fleetBoardScroll=window.scrollY;
 actionFleet={fleet,stageView:actionFleet?.fleet===fleet?actionFleet.stageView:undefined};
 render();
 window.scrollTo(0,0);
 document.getElementById('action-detail-title')?.focus({preventScroll:true});
}
// Realizadas, pendentes ou vencidas de uma frota: abre o detalhe dela já na lista daquele tipo de etapa.
function openFleetStages(fleet,view){
 if(page()!=='actions'){
  if(!goToFleets({},'all',fleet,viewName(view)))openFleetDrawer(fleet,view==='late'?'late':'all');
  return;
 }
 const same=actionFleet?.fleet===fleet;
 if(!actionFleet)fleetBoardScroll=window.scrollY;
 actionFleet={...(same?actionFleet:{fleet}),fleet,stageView:viewName(view)};
 const scroll=window.scrollY;
 render();
 const heading=document.getElementById('action-stages-heading');
 if(!heading)return;
 heading.focus({preventScroll:true});
 if(matchMedia('(max-width:1180px)').matches)window.scrollTo(0,0);
 else window.scrollTo(0,scroll);
 heading.scrollIntoView({block:'start',behavior:reduceMotion.matches?'auto':'smooth'});
}
// Troca o filtro dos cartões de etapa dentro do detalhe, sem sair do lugar.
function setStageView(view){
 if(!actionFleet)return;
 actionFleet={...actionFleet,stageView:viewName(view)};
 const scroll=window.scrollY;
 render();
 window.scrollTo(0,scroll);
 root.querySelector(`.stage-toolbar [data-id="${viewName(view)}"]`)?.focus({preventScroll:true});
}
root.addEventListener('dragstart',event=>{
 const item=event.target.closest?.('.flow-fleet[draggable="true"]');
 if(!item||!can('edit'))return;
 flowDrag={fleet:item.dataset.fleet,box:item.dataset.box,at:Date.now()};
 event.dataTransfer.setData('text/plain',flowDrag.fleet);
 event.dataTransfer.effectAllowed='move';
 item.classList.add('is-dragging');
 flowTargets(true);
});
root.addEventListener('dragend',event=>{
 event.target.closest?.('.flow-fleet')?.classList.remove('is-dragging');
 flowDrag=null;flowTargets(false);
});
root.addEventListener('dragover',event=>{
 const row=flowDrag&&event.target.closest?.('.flow-row.is-drop-ok');
 if(!row)return;
 event.preventDefault();
 event.dataTransfer.dropEffect='move';
 row.classList.add('is-drop-over');
});
root.addEventListener('dragleave',event=>{
 const row=event.target.closest?.('.flow-row');
 if(row&&!row.contains(event.relatedTarget))row.classList.remove('is-drop-over');
});
root.addEventListener('drop',event=>{
 const row=flowDrag&&event.target.closest?.('.flow-row.is-drop-ok');
 if(!row)return;
 event.preventDefault();
 flowDropped(row.dataset.box);
});
function outsidePlanningWindow(row){
 const end=row.end?.slice(0,10);
 const midnight=/T00:00(?::00(?:\.0+)?)?$/.test(row.end||'');
 return Boolean(end&&row.latest&&(midnight?add(end,-1):end)>row.latest);
}
function planTable(rows,resources,version){
 const titles=new Map(rows.map(row=>[row.id,activityTitle(row)]));
 return table(['Frota','Etapa / Setor','Backlog','Duração','Predecessoras','Equipe / Executantes','Box / Recurso','Início','Fim',...(version?['']:[])],[...rows].sort(compareFleetRows).map(r=>[
 '<strong>'+esc(r.fleet)+'</strong><small>'+esc(r.equipment)+'</small>',esc(r.stage)+'<small>'+esc(r.sector)+'</small>',fmt(r.backlog)+' h',fmt(r.duration,2)+' h / '+r.crew+' pessoa(s)',esc(r.deps.map(id=>titles.get(id)||id).join(', ')||'—'),esc(standardName(r.team)||'—')+'<small>'+esc(technicianList(r.people,resources))+'</small>',esc(standardName(r.box)||r.resource||'—'),recordedDateTime(r.start),recordedDateTime(r.end)+(outsidePlanningWindow(r)?'<small>Fora da janela · Prazo '+date(r.latest)+'</small>':''),
 ...(version?[btn('Ver atividade','approved-activity','list','',`data-id="${esc(r.id)}" data-version="${version}"
  aria-label="Ver atividade ${esc(r.stage)} da frota ${esc(r.fleet)}"`)]:[])
 ]));
}
function selectedPlanTasks(){
 return scopeSelection ? data.tasks.filter(task=>scopeSelection.has(task.id)) : data.tasks;
}
function omittedPredecessors(tasks){
 const selected=new Set(tasks.map(task=>task.id));
 return unique(tasks.flatMap(task=>task.deps.filter(id=>!selected.has(id))));
}
function planningScope(){
 const tasks=data.tasks, selected=selectedPlanTasks(), ids=new Set(selected.map(task=>task.id));
 const byClass=tasks.filter(task=>!filters().planClass||task.class===filters().planClass);
 const fleets=fleetOptions(byClass.map(task=>task.fleet));
 const visible=byClass.filter(task=>!filters().planFleet||task.fleet===filters().planFleet);
 const missing=omittedPredecessors(selected);
 const missingText=missing.length?`<p class="notice">${fmt(missing.length,0)} predecessora(s) fora do escopo · ${esc(missing.slice(0,6).join(', '))}${missing.length>6?'…':''}</p>`:'';
 const perFleet=new Map();
 for(const task of visible){
  if(!perFleet.has(task.fleet))perFleet.set(task.fleet,[]);
  perFleet.get(task.fleet).push(task);
 }
 const keep=can('plan')?'':'disabled';
 const rows=[...perFleet.values()].map(stages=>{
  const task=stages[0], count=stages.filter(row=>ids.has(row.id)).length;
  return [
   `<input type="checkbox" data-scope-fleet="${esc(task.fleet)}" data-mixed="${count>0&&count<stages.length}" aria-label="Incluir frota ${esc(task.fleet)}" ${count===stages.length?'checked':''} ${keep}>`,
   `<strong>${esc(task.fleet)}</strong><small>${esc(task.equipment)}</small>`,esc(task.class),
   `${count} de ${stages.length}`,fmt(sum(stages.map(row=>row.backlog)))+' h',
   btn('Etapas','scope-stages','list','',`data-id="${esc(task.fleet)}" aria-label="Etapas da frota ${esc(task.fleet)}"`)];
 });
 const actions=can('plan')?`<div class="actions planning-actions">${btn('Incluir frotas do filtro','scope-visible','plus','secondary')}
  ${btn('Selecionar todas','scope-all')}${btn('Limpar seleção','scope-none')}
  ${missing.length?btn('Incluir predecessoras','scope-deps'):''}</div>`:'';
 return `<div class="filters planning-filters">${select('Classe','planClass',unique(tasks.map(task=>task.class)),filters().planClass,'Todas')}
  ${select('Frota','planFleet',fleets,filters().planFleet,'Todas')}</div>
  <p id="scope-count" class="panel-copy" role="status"><strong>${unique(selected.map(task=>task.fleet)).length} frotas ·
  ${fmt(selected.length,0)} de ${fmt(tasks.length,0)} atividades · ${fmt(sum(selected.map(task=>task.backlog)))} h de backlog</strong></p>
  ${missingText}${actions}${table(['Incluir','Frota e equipamento','Classe','Etapas no escopo','Backlog',''],rows)}`;
}
function markPartialFleets(container){
 container.querySelectorAll('[data-mixed="true"]').forEach(check=>{check.indeterminate=true;});
}
function planningScopeContext(){
 const tasks=selectedPlanTasks();
 const omissions=omittedPredecessors(tasks).length;
 return pluralize(unique(tasks.map(task=>task.fleet)).length,'frota','frotas')+' · '+pluralize(tasks.length,'atividade selecionada','atividades selecionadas')+
  (omissions?' · '+pluralize(omissions,'predecessora fora do escopo','predecessoras fora do escopo'):'');
}
function paintPlanningScope(){
 const scope=document.querySelector('#planning-scope');
 if(!scope)return;
 scope.innerHTML=planningScope();
 markPartialFleets(scope);
 const context=document.querySelector('#planning-scope-context');
 if(context)context.textContent=planningScopeContext();
 const notice=document.querySelector('#simulation .notice');
 if(notice)notice.textContent='';
}
function planScopeActions(action){
 const tasks=data.tasks, selected=new Set(selectedPlanTasks().map(task=>task.id));
 if(action==='scope-all')scopeSelection=null;
 if(action==='scope-none')scopeSelection=new Set();
 if(action==='scope-visible'){
  for(const task of tasks){
   if((!filters().planClass||task.class===filters().planClass)&&(!filters().planFleet||task.fleet===filters().planFleet))selected.add(task.id);
  }
  scopeSelection=selected;
 }
 if(action==='scope-deps'){
  const byId=new Map(tasks.map(task=>[task.id,task]));
  const queue=[...selected];
  for(let i=0;i<queue.length;i++){
   for(const dep of byId.get(queue[i])?.deps||[]){
    if(byId.has(dep)&&!selected.has(dep)){selected.add(dep);queue.push(dep);}
   }
  }
  scopeSelection=selected;
 }
 paintPlanningScope();
 document.querySelector(`[data-action="${action}"]`)?.focus({preventScroll:true});
}
function planningStages(fleet){
 const tasks=data.tasks.filter(task=>task.fleet===fleet), ids=new Set(selectedPlanTasks().map(task=>task.id));
 const rows=tasks.map(task=>[
  `<input type="checkbox" data-scope="${esc(task.id)}" aria-label="Incluir etapa ${esc(task.stage)}" ${ids.has(task.id)?'checked':''} ${can('plan')?'':'disabled'}>`,
  esc(task.stage),esc(task.sector),esc(task.required_box||task.resource||'—'),fmt(task.backlog)+' h',
  fmt(task.duration,2)+' h / '+task.crew+' pessoa(s)',esc(task.deps.join(', ')||'—'),date(task.earliest)+' a '+date(task.latest),
  ...(can('config')?[btn('Editar cadastro','task','edit','',`data-id="${esc(task.id)}"`)]:[])]);
 pageDetail('Etapas da frota '+esc(fleet),table(['Incluir','Etapa','Setor','Box / Recurso','Backlog','Duração','Predecessoras','Janela',
  ...(can('config')?['']:[])],rows),'');
}
function simulationInput(form){
 const obj=Object.fromEntries(new FormData(form));
 const selected=selectedPlanTasks();
 if(!selected.length)throw new Error('Inclua pelo menos uma frota ou atividade no escopo.');
 if(omittedPredecessors(selected).length)throw new Error('Revise as predecessoras fora do escopo ou clique em Incluir predecessoras.');
 const {order,weeks}=planningSequence(), fleets=new Set(selected.map(task=>task.fleet));
 return {allow_late:obj.planMode==='extend',prioritize_box_release:obj.boxPriority==='release',
  revision:data.revision,fleet_sequence:order,
  fleet_weeks:Object.fromEntries(Object.entries(weeks).filter(([fleet])=>fleets.has(fleet))),
  ids:scopeSelection?selected.map(task=>task.id):undefined};
}
function fleetScheduleWindows(rows){
 const windows=new Map();
 for(const row of rows){
  if(!row.start||!row.end)continue;
  const window=windows.get(row.fleet);
  if(!window)windows.set(row.fleet,{start:row.start,end:row.end});
  else{
   if(row.start<window.start)window.start=row.start;
   if(row.end>window.end)window.end=row.end;
  }
 }
 return windows;
}
function stagedSequence(){
 const sequence=filters('planning').sequence;
 return sequence?.baseline===(data.baseline?.id??null)&&sequence.revision===data.revision?sequence:null;
}
const usesLegacyLoans=()=>Boolean(data.baseline?.plan.resources?.loans?.length);
function savedPlanningOrder(order,assets){
 const saved=data.config.group_sequences||{};
 const byGroup=new Map();
 for(const fleet of order){
  const group=assets.get(fleet).group;
  if(!Object.hasOwn(saved,group))continue;
  if(!byGroup.has(group))byGroup.set(group,[]);
  byGroup.get(group).push(fleet);
 }
 for(const [group,members] of byGroup){
  const allowed=new Set(members);
  const priority=saved[group].filter(fleet=>allowed.delete(fleet));
  byGroup.set(group,[...priority,...allowed].values());
 }
 return order.map(fleet=>byGroup.get(assets.get(fleet).group)?.next().value??fleet);
}
async function savePlanningGroup(group){
 if(!can('plan'))return;
 const {order}=planningSequence();
 const active=new Set(data.tasks.filter(row=>row.group===group).map(row=>row.fleet));
 const priority=order.filter(fleet=>active.has(fleet));
 const draft=stagedSequence();
 const result=await api('planning-order',{revision:data.revision,group,order:priority});
 if(draft)draft.revision=result.revision;
 await load();
 const stored=planningSequence(null);
 if(draft&&draft.order.join('|')===stored.order.join('|')&&
    JSON.stringify(draft.weeks)===JSON.stringify(stored.weeks)){
  delete filters('planning').sequence;
  paintPlanningSequence();
 }
 note('Prioridade salva para '+group+'. Gere um cenário para recalcular as entradas.');
}
function planningSequence(draft=stagedSequence()){
 const base=data.baseline?.id??null, rows=plan(), scope=scopeRows();
 const assets=new Map([...rows,...data.tasks].map(task=>[task.fleet,task]));
 const entries=[...assets.values()];
 const saved=simulation.parent===base&&simulation.revision===data.revision?simulation:null;
 const fixed=fleetSequence(scope,entries);
 const preferred=savedPlanningOrder(fixed,assets);
 const calculated=(saved?.fleet_sequence||[]).filter(fleet=>assets.has(fleet));
 const calculatedSet=new Set(calculated), byGroup=new Map();
 for(const fleet of calculated){
  const group=assets.get(fleet).group;
  if(!byGroup.has(group))byGroup.set(group,[]);
  byGroup.get(group).push(fleet);
 }
 for(const [group,items] of byGroup)byGroup.set(group,items.values());
 const proposed=preferred.map(fleet=>calculatedSet.has(fleet)?byGroup.get(assets.get(fleet).group).next().value:fleet);
 const order=draft?fleetSequence(scope,entries,draft.order):proposed;
 const approvedFleets=new Set(rows.map(task=>task.fleet));
 const approved=fixed.filter(fleet=>approvedFleets.has(fleet));
 const started=startedPlanFleets();
 const inherited=Object.fromEntries(Object.entries(data.baseline?.plan.fleet_weeks||{}).filter(([fleet])=>approvedFleets.has(fleet)&&!started.has(fleet)));
 const weeks=draft?.weeks||saved?.fleet_weeks||inherited;
 const changed=order.filter(fleet=>approvedFleets.has(fleet)).some((fleet,index)=>fleet!==approved[index])||
  [...new Set([...Object.keys(weeks),...Object.keys(inherited)])].some(fleet=>approvedFleets.has(fleet)&&weeks[fleet]!==inherited[fleet]);
 const approvedWindows=fleetScheduleWindows(rows);
 const recalculated=saved?.result?fleetScheduleWindows(saved.result.rows):null;
 return {order,assets,weeks,changed,approvedWindows,displayWindows:recalculated||approvedWindows,
  recalculated:!draft?recalculated:null, previewPlan:saved?.result||data.baseline?.plan};
}
const scheduledWeek=window=>window?monday(dateKey(window.start)):'';
const startedPlanFleets=()=>new Set(scopeRows().filter(row=>row.actual_start||row.actual_end||
 Number(row.pct)||row.status!==states[0]).map(row=>row.fleet));
const canMoveFleetWeek=fleet=>!startedPlanFleets().has(fleet);
const planningSelected=new Set();
// Ordem de entrada do grupo: pelo número da frota, de forma crescente ou decrescente.
const entryDirection=(fleets,sign)=>fleets.length>1&&fleets.every((fleet,index)=>!index||sign*compareFleets(fleets[index-1],fleet)<=0);
function planningGroupOf(assets){
 const groups=unique([...assets.values()].map(task=>task.group));
 const selected=filters('planning').sequenceGroup;
 return {groups,group:groups.includes(selected)?selected:groups[0]};
}
function sortPlanningEntry(sign){
 if(page()!=='planning'||!can('plan')||['running','cancelling'].includes(simulation.state))return;
 const {order,assets,weeks}=planningSequence(), {group}=planningGroupOf(assets);
 const peers=order.filter(fleet=>assets.get(fleet).group===group);
 const sorted=peers.slice().sort((a,b)=>sign*compareFleets(a,b));
 if(sorted.every((fleet,index)=>fleet===peers[index])){
  note('O grupo '+group+' já está em ordem '+(sign>0?'crescente':'decrescente')+'.');
  return;
 }
 stagePlanningSequence(order,sorted,{...weeks},null,0);
 document.querySelector('[data-action="planning-order"][data-id="'+(sign>0?'asc':'desc')+'"]')?.focus({preventScroll:true});
 note('Frotas do grupo '+group+' em ordem '+(sign>0?'crescente':'decrescente')+'. Salve a prioridade para manter a mudança.');
}
const currentBoxPriority=()=>filters('planning').boxPriority??(data.baseline?.plan.prioritize_box_release?'release':'standard');
const changedBoxPriority=()=>Boolean(data.baseline)&&
 (currentBoxPriority()==='release')!==Boolean(data.baseline.plan.prioritize_box_release);
const currentPlanMode=()=>filters('planning').planMode??(data.baseline?.plan.allow_late?'extend':'strict');
const canRecalculatePlanning=(changed)=>changed||(data.baseline&&!data.baseline.plan.dispatch_version)||(currentPlanMode()==='extend')!==Boolean(data.baseline?.plan.allow_late)||usesLegacyLoans()||changedBoxPriority()||data.planning_resources_changed||data.planning_calendar_changed;

function plannedHandoffLabel(wait){
 if(!wait)return '';
 return `<details class="sequence-box-wait"><summary>${esc(wait.box)} sem vaga antes da entrada</summary>
  <small>Entrada prevista em ${recordedDateTime(wait.entry)}</small>
  <ul>${wait.occupants.map(({fleet,end,stage})=>`<li><strong>Frota ${esc(fleet)}</strong>
    ${stage?` · ${esc(stage.sector)} · ${esc(stage.activity||'Etapa '+stage.stage)}`:''}
    <small>Liberação prevista em ${recordedDateTime(end)}</small></li>`).join('')}</ul></details>`;
}
function boxStaffingLabel(plan,fleet){
 const wait=plan?.entry_delays?.[fleet];
 const periods=plan?.entry_waits?.[fleet]||[];
 const history=periods.length?`<details class="sequence-box-wait"><summary>Espera observada antes da entrada · ${fmt(periods.reduce((sum,p)=>sum+p.minutes,0)/60)} h</summary>
 ${table(['Início','Fim','Restrições no intervalo'],periods.map(p=>[recordedDateTime(p.start),recordedDateTime(p.end),esc(p.reasons.join(' · '))]))}</details>`:'';
 if(!wait)return history;
 return history+`<details class="sequence-box-wait"><summary>Entrada no box e disponibilidade da equipe</summary>
 <small>${esc(wait.box)} · entrada ${recordedDateTime(wait.entry)} · início de ${esc(wait.sector)} em ${recordedDateTime(wait.start)}</small>
 ${wait.entry<wait.start&&wait.causes?.length?'<small>Restrições observadas na etapa · '+esc(wait.causes.join(', '))+'</small>':''}
 ${wait.waiting?.length?'<small>Frotas que aguardaram vaga nesse intervalo · '+esc(wait.waiting.join(', '))+'</small>':''}</details>`;
}
function planningDiagnostics(sim){
 const alerts=sim.deadline_alerts||[];
 const capacity=Object.entries(sim.capacity_details||{});
 const timing=sim.calculation?`<p class="panel-copy">Cálculo do motor · ${fmt(sim.calculation.seconds)} s · ${sim.calculation.passes} passagem(ns)</p>`:'';
 return timing+(alerts.length?`<details><summary>Folga das classes até o prazo (${alerts.length})</summary>
 <p class="panel-copy">Horas de mão de obra no cenário. Ao adiar o trabalho por um dia útil, as horas restantes ficam abaixo da necessidade.</p>${table(
 ['Classe e setor','Frotas','Dia crítico','Prazo','Horas necessárias','Disponíveis','Se adiar','Frotas concorrentes'],
 alerts.map(x=>[esc(x.cls)+' · '+esc(x.sector),esc(x.fleets.join(', ')),date(x.day),date(x.deadline),fmt(x.needed),fmt(x.available),fmt(x.tomorrow),esc(x.competing.join(', ')||'—')]))}</details>`:'')+
 (capacity.length?`<details><summary>Espera por capacidade simultânea da equipe (${capacity.length} etapas)</summary>${table(
 ['Frota e etapa','Equipe, ocupação e executante disponível'],capacity.map(([id,detail])=>[esc(id),esc(detail)]))}</details>`:'');
}
function plannedEntryRanks(plan){
 const first=new Map();
 for(const row of plan?.rows||[]){
  if(row.resource!=='Principal'||!row.box||!row.start)continue;
  if(!first.has(row.fleet)||row.start<first.get(row.fleet).start)first.set(row.fleet,row);
 }
 const priority=new Map((plan?.fleet_sequence||[]).map((fleet,index)=>[fleet,index]));
 const counts=new Map();
 return new Map([...first].sort(([a,x],[b,y])=>x.start.localeCompare(y.start)||
  (priority.get(a)??Infinity)-(priority.get(b)??Infinity)||compareFleets(a,b)).map(([fleet,row])=>{
   const rank=(counts.get(row.group)||0)+1;
   counts.set(row.group,rank);
   return [fleet,{rank,row}];
  }));
}
function planningSequencePanel(){
 const {order,assets,weeks:requested,changed,approvedWindows,displayWindows,recalculated,previewPlan}=planningSequence();
 const {groups,group}=planningGroupOf(assets);
 const running=['running','cancelling'].includes(simulation.state);
 const entries=order.filter(fleet=>assets.get(fleet).group===group);
 const canReorder=can('plan')&&!running;
 const byPriority=filters('planning').sequenceView==='priority';
 const savedOrders=data.config.group_sequences||{};
 const saved=Object.hasOwn(savedOrders,group)?savedOrders[group]:null;
 const active=unique(data.tasks.filter(row=>row.group===group).map(row=>row.fleet));
 const members=new Set(active);
 const planEntries=plannedEntryRanks(previewPlan);
 const plannedGroups=new Map((previewPlan?.rows||[]).map(row=>[row.fleet,row.group]));
 const planOrder=(previewPlan?.fleet_sequence||[]).filter(fleet=>plannedGroups.get(fleet)===group);
 const planPriority=new Map(planOrder.map((fleet,index)=>[fleet,index]));
 const passed=new Map();
 for(const [fleet,observation] of Object.entries(previewPlan?.entry_observations||{})){
  const before=planEntries.get(observation.passed_by), after=planEntries.get(fleet);
  if(before&&after&&before.row.group===group&&after.row.group===group&&before.row.start<after.row.start){
   if(!passed.has(observation.passed_by))passed.set(observation.passed_by,{fleet,observation});
  }
 }
 const pendingOrder=entries.filter(fleet=>members.has(fleet));
 const savedMembers=new Set(saved||[]);
 const unavailable=(saved||[]).filter(fleet=>!members.has(fleet));
 const added=saved?active.filter(fleet=>!savedMembers.has(fleet)):[];
 const dirty=Boolean(saved&&(pendingOrder.length!==saved.length||pendingOrder.some((fleet,i)=>fleet!==saved[i])));
 const sequenceState=stagedSequence()&&(!saved||dirty)?chip('Edição em aberto','amber'):
  saved&&dirty?chip('Ordem exibida difere da salva','amber'):
  saved?chip('Prioridade salva','green'):chip(data.baseline?'Prioridade do plano':'Ordem inicial');
 const save=canReorder&&active.length?btn('Salvar prioridade do grupo','planning-order-save','check','secondary',
  `data-id="${esc(group)}" ${saved&&!dirty?'disabled':''}`):'';
 const showChange=(label,fleets)=>fleets.length?`<details><summary>${label} · ${fmt(fleets.length,0)}</summary>
  <p>${fleets.map(esc).join(', ')}</p></details>`:'';
 const groupStatus=`<div class="sequence-state"><div>${sequenceState}<span>${fmt(active.length,0)} frotas no escopo</span>${save}</div>
  ${showChange('Frotas novas na sequência salva',added)}
  ${showChange('Frotas removidas do escopo ou movidas para outro grupo',unavailable)}
  <p>Uma vaga pode ser usada por uma frota elegível enquanto outra aguarda liberação.</p></div>`;
 function entryDetails(fleet,index){
  const info=planEntries.get(fleet);
  if(!info||info.row.group!==group)return '<p class="sequence-entry muted">Sem entrada prevista em box principal</p>';
  const {rank,row}=info;
  const plannedIndex=planPriority.get(fleet)??-1;
  const observation=previewPlan?.entry_observations?.[fleet], prior=observation&&planEntries.get(observation.passed_by);
  const advanced=passed.get(fleet);
  let reason='Motivo da diferença não identificado no cálculo';
  if(rank>plannedIndex+1&&prior&&prior.row.start<row.start&&prior.rank<rank){
   reason=esc(observation.reasons.join(' · '))+' · frota '+esc(observation.passed_by)+' entrou antes';
  }else if(rank<plannedIndex+1&&advanced){
   reason='Frota '+esc(advanced.fleet)+' aguardava liberação · '+esc(advanced.observation.reasons.join(' · '));
  }
  return `<aside class="sequence-entry">
   <span><strong>${fmt(rank,0)}ª entrada prevista</strong> · ${esc(boxName(row.box))}</span>
   <time datetime="${esc(row.start)}">${recordedDateTime(row.start)}</time>
   ${plannedIndex>=0&&plannedIndex+1!==rank?`<small class="sequence-entry-reason">${reason}</small>`:''}
   ${index!==plannedIndex&&plannedIndex>=0?`<small>Prioridade usada neste cálculo: ${fmt(plannedIndex+1,0)}ª</small>`:''}</aside>`;
 }
 const entryOrder=canReorder?`<div class="entry-order no-print"><span id="entry-order-label">Ordem de entrada</span>
  <div class="segmented" role="group" aria-labelledby="entry-order-label">
   ${btn('Crescente','planning-order','up','','data-id="asc" aria-pressed="'+entryDirection(entries,1)+'" title="Frotas em ordem crescente de número"')}
   ${btn('Decrescente','planning-order','down','','data-id="desc" aria-pressed="'+entryDirection(entries,-1)+'" title="Frotas em ordem decrescente de número"')}
  </div></div>`:'';
 const position=(fleet,index)=>canReorder?btn(String(index+1),'planning-position','edit','sequence-button',
  `data-id="${esc(fleet)}" aria-label="Alterar posição da frota ${esc(fleet)} no grupo ${esc(group)}"`):String(index+1);
 const shift=(fleet,delta,limit)=>{
  const label=(delta<0?'Subir':'Descer')+' a frota '+fleet+' no grupo';
  return btn('','planning-shift',delta<0?'up':'down','icon-btn',`data-id="${esc(fleet)}" data-delta="${delta}"
   aria-label="${esc(label)}" title="${esc(label)}" ${limit?'disabled':''}`);
 };
 const scopeFleets=new Set(data.tasks.map(row=>row.fleet));
 const approvedHandoffs=plannedBoxHandoffs(data.baseline?.plan);
 const simulatedHandoffs=recalculated?plannedBoxHandoffs(simulation.result):null;
 const windowLabel=window=>window?recordedDateTime(window.start)+'<small>Até '+recordedDateTime(window.end)+'</small>':'—';
 const board=()=>{
  const first=monday(data.today);
  const weeks=new Map((filters('planning').extraWeeks||[]).map(week=>[week,[]]));
  entries.forEach((fleet,index)=>{
   const week=requested[fleet]||scheduledWeek(displayWindows.get(fleet));
   if(!weeks.has(week))weeks.set(week,[]);
   weeks.get(week).push({fleet,index});
  });
  const dated=[...weeks.keys()].filter(week=>week>=first).sort();
  if(displayWindows.size&&dated.length<2){
   const next=dated.length?add(dated[0],7):first;
   if(!weeks.has(next))weeks.set(next,[]);
  }
  const lanes=byPriority?[['',entries.map((fleet,index)=>({fleet,index}))]]:
   [...weeks].sort(([a],[b])=>(a||'9999').localeCompare(b||'9999'));
  const started=startedPlanFleets();
  for(const fleet of planningSelected)if(started.has(fleet)||!entries.includes(fleet))planningSelected.delete(fleet);
  const count=planningSelected.size;
  const controls=canReorder&&!byPriority?`<div class="sequence-selection no-print">
   <p class="sequence-sort-hint">Use <kbd>Ctrl</kbd> + clique ou as caixas de seleção para mover várias frotas para outra semana.</p>
   <div data-week-selection-tools ${count?'':'hidden'} class="actions">
    <span class="sequence-selection-count" role="status">${count} ${count===1?'frota selecionada':'frotas selecionadas'}</span>
    ${btn('Mover para semana','planning-move-selected','calendar','secondary')}
    ${btn('Limpar seleção','planning-deselect','clear','secondary')}
   </div></div>`:'';
  return controls+`<div class="visual-board sequence-board${byPriority?' sequence-board-priority':''}" role="region"
   aria-label="${byPriority?'Sequência por prioridade':'Sequência por semana'}" tabindex="0">
   ${lanes.map(([week,items])=>
    `<section class="visual-lane" data-sequence-week="${esc(week)}"><header><h3>${byPriority?'Prioridade do grupo':week?'Semana de '+date(week):'Sem datas previstas'}</h3>${chip(String(items.length))}</header>
     <div class="sequence-cards">${items.map(({fleet,index})=>`<article class="sequence-card${planningSelected.has(fleet)?' is-selected':''}"
      ${canReorder?`data-sequence-fleet="${esc(fleet)}" data-sequence-index="${index}" data-week-movable="${!started.has(fleet)}"`:''}>
      <div class="sequence-card-top">
       ${canReorder?`<span class="sequence-grip" title="Arrastar para mudar a posição" aria-hidden="true">${icon('grip')}</span>`:''}
       <strong>Frota ${esc(fleet)}</strong><span class="sequence-priority"><small>Prioridade</small>${position(fleet,index)}</span></div>
      <p>${esc(assets.get(fleet).equipment)}</p>${entryDetails(fleet,index)}<div><small>Aprovado</small>${windowLabel(approvedWindows.get(fleet))}</div>
      ${requested[fleet]&&!recalculated?chip('Semana de destino · '+date(requested[fleet]),'blue'):''}
      ${recalculated?`<div><small>Recalculado</small>${windowLabel(recalculated.get(fleet))}</div>`:''}
      ${boxStaffingLabel(previewPlan,fleet)}
      ${plannedHandoffLabel((simulatedHandoffs||approvedHandoffs).get(fleet))}
      <footer class="sequence-card-actions">
       ${scopeFleets.has(fleet)?btn('Ver etapas','scope-stages','list','',`data-id="${esc(fleet)}"`):''}
       ${canReorder?`<span>${shift(fleet,-1,index===0)}${shift(fleet,1,index===entries.length-1)}</span>`:''}
      </footer>
      ${canReorder&&!byPriority?`<label class="sequence-week-choice no-print" data-week-choice title="${started.has(fleet)?'Frota com execução registrada':'Selecionar para mover de semana'}">
       <input type="checkbox" data-week-select aria-label="Selecionar frota ${esc(fleet)}" ${planningSelected.has(fleet)?'checked':''} ${started.has(fleet)?'disabled':''}>
       <span>Selecionar</span></label>`:''}</article>`).join('')||'<p class="sequence-lane-empty">Nenhuma frota nesta semana.</p>'}</div>
    </section>`).join('')}</div>`;
 };
 const button=can('plan')&&data.baseline?btn('Simular nova sequência','planning-resequence','calendar','primary',
  canRecalculatePlanning(changed)&&!running?'':'disabled'):'';
 const inputChanges=[];
 if(data.planning_calendar_changed){
  const before=data.baseline.plan.calendar, after=data.config.calendar;
  const formats={
   weekdays:['Dias úteis',days=>[...days].sort().map(day=>['seg','ter','qua','qui','sex','sáb','dom'][day]).join(', ')],
   shifts:['Turnos',shifts=>shifts.map(pair=>pair.join('–')).join(', ')],
   step:['Passo do cálculo',minutes=>minutes+' min'],
   box_move_minutes:['Deslocamento entre boxes',minutes=>(minutes||0)+' min']
  };
  for(const [field,[label,format]] of Object.entries(formats)){
   if(format(before[field])!==format(after[field]))inputChanges.push(label+' · '+format(before[field])+' → '+format(after[field]));
  }
  for(const day of after.holidays.filter(day=>!before.holidays.includes(day)))inputChanges.push('Feriado incluído · '+day.split('-').reverse().join('/'));
  for(const day of before.holidays.filter(day=>!after.holidays.includes(day)))inputChanges.push('Feriado retirado · '+day.split('-').reverse().join('/'));
 }
 if(data.planning_resources_changed){
  const oldBoxes=new Map(data.baseline.plan.resources.boxes.map(box=>[box.id,box]));
  for(const box of data.config.resources.boxes){
   const old=oldBoxes.get(box.id);
   if(old&&old.capacity!==box.capacity)inputChanges.push('Box '+box.id+' · '+old.capacity+' → '+box.capacity+' vagas');
  }
 }
 const changesList=inputChanges.length?'<details><summary>Alterações de calendário e capacidade dos boxes</summary><ul>'+
  inputChanges.map(change=>'<li>'+esc(change)+'</li>').join('')+'</ul></details>':'';
 const copy=data.planning_calendar_changed?'O calendário da oficina mudou. Atualize o planejamento para conferir as novas datas.':
  data.planning_resources_changed?'Os recursos cadastrados mudaram. Atualize o planejamento para aplicar as mudanças e conferir o cenário.':
  usesLegacyLoans()?'O plano aprovado contém cessões antigas. Atualize o planejamento para recalcular pela equipe de cada executante.':
  data.baseline?'Confira o cenário recalculado antes de aprovar as novas datas.':
  'Defina a prioridade das frotas no grupo antes de gerar o planejamento.';
 return panel('Sequência por grupo',groups.length?`<div class="filters planning-filters">
  ${select('Grupo da sequência','sequenceGroup',groups,group)}
  <div class="segmented sequence-views" role="group" aria-label="Exibição da sequência">
   ${btn('Por prioridade','planning-sequence-view','list','','data-id="priority" aria-pressed="'+byPriority+'"')}
   ${btn('Por semana','planning-sequence-view','calendar','','data-id="week" aria-pressed="'+!byPriority+'"')}
  </div>
  ${entryOrder}
  ${canReorder&&!byPriority?btn('Adicionar semana de destino','planning-week','calendar','secondary'):''}
  </div>${changesList}${groupStatus}${board()}`:
  '<p class="empty">Monte o escopo para ordenar as frotas.</p>',button,copy);
}
function editPlanningPosition(fleet){
 if(page()!=='planning'||!can('plan'))return;
 const {order,assets,weeks}=planningSequence(), group=assets.get(fleet)?.group;
 const peers=order.filter(item=>assets.get(item).group===group);
 const index=peers.indexOf(fleet);
 if(index<0)return;
 const baseline=data.baseline?.id, revision=data.revision;
 const movable=canMoveFleetWeek(fleet);
 pageDetail('Posição da frota '+esc(fleet),'<p class="panel-copy">Grupo '+esc(group)+'</p>'+
  input('Posição no grupo','position',index+1,'number',`required min="1" max="${peers.length}" step="1"`)+
  (movable?input('Data na semana de destino','week',weeks[fleet]||'','date',
   `min="${monday(data.today)}" max="${add(data.today,366)}"`,'Preencha para indicar a semana de início.'):''),
  'Guardar ordem',obj=>{
   if(data.baseline?.id!==baseline||data.revision!==revision)throw new Error('O planejamento mudou. Feche e abra a posição da frota para tentar novamente.');
   dialog.close();
   setPlanningPosition(fleet,Number(obj.position)-1,0,movable?(obj.week?monday(obj.week):''):null);
  });
}
function addPlanningWeek(){
 pageDetail('Adicionar semana de destino',input('Data na semana','week',data.today,'date',
  `required min="${monday(data.today)}" max="${add(data.today,366)}"`),'Mostrar semana',obj=>{
  const week=monday(obj.week), view=filters('planning');
  view.extraWeeks=[...new Set([...(view.extraWeeks||[]),week])];
  dialog.close();paintPlanningSequence();
  document.querySelector(`[data-sequence-week="${week}"]`)?.scrollIntoView({block:'nearest',inline:'nearest'});
 });
}
function setPlanningPosition(fleet,index,delta=0,week=null){
 if(page()!=='planning'||!can('plan')||['running','cancelling'].includes(simulation.state))return;
 const {order,assets,weeks}=planningSequence(), group=assets.get(fleet)?.group;
 const peers=order.filter(item=>assets.get(item).group===group), previous=peers.indexOf(fleet);
 const next=index??previous+delta;
 if(previous<0||!Number.isInteger(next)||next<0||next>=peers.length)return;
 const assigned={...weeks};
 if(week!==null&&canMoveFleetWeek(fleet)){
  if(week)assigned[fleet]=week;else delete assigned[fleet];
 }
 if(next===previous&&assigned[fleet]===weeks[fleet])return;
 peers.splice(previous,1);
 peers.splice(next,0,fleet);
 return stagePlanningSequence(order,peers,assigned,fleet,delta);
}
function stagePlanningSequence(order,peers,assigned,fleet,delta){
 const members=new Set(peers), remaining=peers.values();
 const updated=order.map(item=>members.has(item)?remaining.next().value:item);
 const original=planningSequence(null);
 if(updated.some((item,i)=>item!==original.order[i])||
  [...new Set([...Object.keys(assigned),...Object.keys(original.weeks)])].some(fleet=>assigned[fleet]!==original.weeks[fleet])){
  filters('planning').sequence={baseline:data.baseline?.id??null,revision:data.revision,order:updated,weeks:assigned};
 }else delete filters('planning').sequence;
 const scroll=document.querySelector('.sequence-board')?.scrollLeft||0;
 paintPlanningSequence();
 const board=document.querySelector('.sequence-board');
 if(board)board.scrollLeft=scroll;
 const buttons=[...document.querySelectorAll('#planning-sequence .sequence-button,#planning-sequence [data-action="planning-shift"]')];
 const sameFleet=buttons.filter(button=>button.dataset.id===fleet&&!button.disabled);
 (sameFleet.find(button=>Number(button.dataset.delta)===delta)||sameFleet[0])?.focus({preventScroll:true});
 return true;
}
function movePlanningGroup(ids,week){
 if(page()!=='planning'||!can('plan')||['running','cancelling'].includes(simulation.state))return;
 if(!week||week<monday(data.today)||week>add(data.today,366))throw new Error('Escolha uma semana entre a atual e os próximos 12 meses.');
 const {order,assets,weeks,displayWindows}=planningSequence();
 const group=assets.get(ids[0])?.group, selected=new Set(ids), started=startedPlanFleets();
 if(!ids.length||ids.some(fleet=>!assets.has(fleet)||assets.get(fleet).group!==group||started.has(fleet)))
  throw new Error('Selecione frotas do mesmo grupo e sem apontamento de execução.');
 const members=order.filter(fleet=>assets.get(fleet).group===group);
 const moving=members.filter(fleet=>selected.has(fleet));
 const peers=members.filter(fleet=>!selected.has(fleet));
 const weekOf=fleet=>weeks[fleet]||scheduledWeek(displayWindows.get(fleet));
 const last=peers.findLastIndex(fleet=>weekOf(fleet)===week);
 const next=last>=0?last+1:peers.findIndex(fleet=>(weekOf(fleet)||'9999')>week);
 peers.splice(next<0?peers.length:next,0,...moving);
 const assigned={...weeks};
 for(const fleet of moving)assigned[fleet]=week;
 planningSelected.clear();
 stagePlanningSequence(order,peers,assigned,moving[0],0);
 document.querySelector(`[data-sequence-week="${week}"]`)?.scrollIntoView({block:'nearest',inline:'nearest'});
 note(fmt(moving.length,0)+(moving.length===1?' frota movida':' frotas movidas')+' para a semana de '+date(week)+'.');
}
function choosePlanningGroupWeek(){
 if(!planningSelected.size)return;
 const fleets=[...planningSelected];
 pageDetail('Mover frotas para outra semana',input('Data na semana de destino','week',data.today,'date',
  `required min="${monday(data.today)}" max="${add(data.today,366)}"`),'Mover frotas',obj=>{
  movePlanningGroup(fleets,monday(obj.week));
  dialog.close();
 });
}
function paintPlanningSelection(){
 const tools=root.querySelector('[data-week-selection-tools]');
 if(!tools)return;
 tools.hidden=!planningSelected.size;
 tools.querySelector('.sequence-selection-count').textContent=fmt(planningSelected.size,0)+
  (planningSelected.size===1?' frota selecionada':' frotas selecionadas');
 for(const card of root.querySelectorAll(draggableSequenceCard)){
  const selected=planningSelected.has(card.dataset.sequenceFleet);
  card.classList.toggle('is-selected',selected);
  const check=card.querySelector('[data-week-select]');
  if(check)check.checked=selected;
 }
}
function selectPlanningFleet(card,chosen){
 if(chosen&&card.dataset.weekMovable!=='true'){
  note('Esta frota já tem apontamento de execução.');
  return;
 }
 const fleet=card.dataset.sequenceFleet;
 if(chosen)planningSelected.add(fleet);else planningSelected.delete(fleet);
 paintPlanningSelection();
}
function paintPlanningSequence(){
 endPlanningDrag();
 const host=document.querySelector('#planning-sequence');
 if(host)host.innerHTML=planningSequencePanel();
}
let planningDrag=null;
const draggableSequenceCard='.sequence-card[data-sequence-fleet]';
function markPlanningDrop(drag){
 const hit=document.elementFromPoint(drag.x,drag.y);
 const lane=hit?.closest('[data-sequence-week]');
 const source=drag.card.closest('[data-sequence-week]').dataset.sequenceWeek;
 const week=lane?.dataset.sequenceWeek;
 const inside=lane&&drag.board.contains(lane);
 const different=inside&&week!==source;
 const blocked=different&&(!week||week<drag.minimum||week>drag.maximum||drag.card.dataset.weekMovable!=='true');
 if(drag.fleets.length>1){
  if(drag.lane!==lane)drag.lane?.removeAttribute('data-sequence-target');
  drag.lane=inside?lane:null;
  drag.week=null;
  if(inside){
   const movable=week&&week>=drag.minimum&&week<=drag.maximum&&drag.cards.some(card=>card.closest('[data-sequence-week]')!==lane);
   lane.dataset.sequenceTarget=movable?'ready':'blocked';
   if(movable)drag.week=week;
  }
  return;
 }
 const card=inside&&hit.closest(draggableSequenceCard);
 const target=card&&card!==drag.card&&!blocked?card:null;
 if(drag.target!==target)drag.target?.removeAttribute('data-sequence-drop');
 if(drag.lane!==lane)drag.lane?.removeAttribute('data-sequence-target');
 drag.target=target;
 drag.lane=inside?lane:null;
 drag.position=null;
 drag.week=null;
 if(!inside)return;
 if(different){
  const state=blocked?'blocked':'ready';
  if(lane.dataset.sequenceTarget!==state)lane.dataset.sequenceTarget=state;
 }
 if(blocked||card===drag.card)return;
 const previous=Number(drag.card.dataset.sequenceIndex);
 if(!target){
  if(!different)return;
  const last=lane.querySelector('.sequence-card:last-child');
  const next=Array.from(drag.board.querySelectorAll('[data-sequence-week]')).find(column=>
   column.dataset.sequenceWeek>week&&column.querySelector(draggableSequenceCard));
  const end=last?Number(last.dataset.sequenceIndex)+1:Number(next?.querySelector(draggableSequenceCard).dataset.sequenceIndex??drag.total);
  drag.position=end-Number(previous<end);
  drag.week=week;
  return;
 }
 const bounds=target.getBoundingClientRect();
 const across=target.parentElement.clientWidth>target.offsetWidth+8;
 const after=across?drag.x>bounds.left+bounds.width/2:drag.y>bounds.top+bounds.height/2;
 const index=Number(target.dataset.sequenceIndex);
 drag.position=index+Number(after)-Number(previous<index);
 drag.week=different?week:null;
 const marker=across?(after?'right':'left'):(after?'bottom':'top');
 if(target.dataset.sequenceDrop!==marker)target.dataset.sequenceDrop=marker;
}
function trackPlanningDrag(){
 const drag=planningDrag, {x,y,board}=drag;
 const bounds=board.getBoundingClientRect();
 const edge=36;
 if(y>=bounds.top&&y<=bounds.bottom&&x>=bounds.left&&x<=bounds.right){
  if(board.scrollWidth>board.clientWidth){
   if(x<bounds.left+edge)board.scrollLeft-=10;
   if(x>bounds.right-edge)board.scrollLeft+=10;
  }
  if(y<edge&&bounds.top<edge)window.scrollBy(0,-10);
  if(y>window.innerHeight-edge&&bounds.bottom>window.innerHeight-edge)window.scrollBy(0,10);
 }
 markPlanningDrop(drag);
 drag.frame=requestAnimationFrame(trackPlanningDrag);
}
function endPlanningDrag(){
 if(!planningDrag)return;
 const drag=planningDrag;
 planningDrag=null;
 cancelAnimationFrame(drag.frame);
 drag.target?.removeAttribute('data-sequence-drop');
 drag.lane?.removeAttribute('data-sequence-target');
 for(const card of drag.cards)card.classList.remove('is-dragging');
 drag.board.classList.remove('is-sorting');
 if(drag.card.hasPointerCapture(drag.pointerId))drag.card.releasePointerCapture(drag.pointerId);
}
root.addEventListener('pointerdown',event=>{
 if(planningDrag||event.button!==0||!event.isPrimary||event.ctrlKey||event.metaKey||event.target.closest('button,a,input,select,textarea,label,details'))return;
 const card=event.target.closest(draggableSequenceCard);
 if(!card||(event.pointerType==='touch'&&!event.target.closest('.sequence-grip')))return;
 const board=card.closest('.sequence-board');
 const cards=planningSelected.has(card.dataset.sequenceFleet)?
  [...board.querySelectorAll(draggableSequenceCard+'.is-selected')]:[card];
 planningDrag={card,cards,fleets:cards.map(item=>item.dataset.sequenceFleet),board,pointerId:event.pointerId,
  minimum:monday(data.today),maximum:add(data.today,366),total:board.querySelectorAll(draggableSequenceCard).length,
  startX:event.clientX,startY:event.clientY,x:event.clientX,y:event.clientY,frame:0,position:null,target:null,lane:null,week:null};
 card.setPointerCapture(event.pointerId);
});
root.addEventListener('pointermove',event=>{
 const drag=planningDrag;
 if(!drag||event.pointerId!==drag.pointerId)return;
 drag.x=event.clientX;
 drag.y=event.clientY;
 if(drag.frame||Math.hypot(drag.x-drag.startX,drag.y-drag.startY)<6)return;
 for(const card of drag.cards)card.classList.add('is-dragging');
 drag.board.classList.add('is-sorting');
 trackPlanningDrag();
});
root.addEventListener('pointerup',event=>{
 const drag=planningDrag;
 if(!drag||event.pointerId!==drag.pointerId)return;
 if(drag.frame){
  drag.x=event.clientX;
  drag.y=event.clientY;
  markPlanningDrop(drag);
 }
 const blocked=drag.lane?.dataset.sequenceTarget==='blocked';
 endPlanningDrag();
 const fleet=drag.card.dataset.sequenceFleet;
 if(blocked){
  note(drag.card.dataset.weekMovable==='false'?'A frota já tem apontamento de execução.':'Escolha outra semana no quadro para mover as frotas.');
 }else if(drag.fleets.length>1&&drag.week&&drag.card.isConnected){
  try{movePlanningGroup(drag.fleets,drag.week);}catch(error){note(error.message);}
 }else if(drag.position!==null&&drag.card.isConnected&&setPlanningPosition(fleet,drag.position,0,drag.week))
  note('Frota '+fleet+(drag.week?' movida para a semana de '+date(drag.week):' movida para a posição '+(drag.position+1)+' no grupo')+'.');
});
for(const type of ['pointercancel','lostpointercapture']){
 root.addEventListener(type,event=>{if(event.pointerId===planningDrag?.pointerId)endPlanningDrag();});
}
window.addEventListener('blur',endPlanningDrag);
root.addEventListener('click',event=>{
 if(!(event.ctrlKey||event.metaKey)||event.target.closest('[data-week-choice]'))return;
 const card=event.target.closest(draggableSequenceCard);
 if(!card||!card.querySelector('[data-week-select]'))return;
 event.preventDefault();
 event.stopPropagation();
 selectPlanningFleet(card,!planningSelected.has(card.dataset.sequenceFleet));
});
root.addEventListener('change',event=>{
 const looks=event.target.closest?.('#office-looks-form tbody tr[data-look-class]');
 if(looks){paintLookRow(looks);return;}
 if(!event.target.matches('[data-week-select]'))return;
 selectPlanningFleet(event.target.closest(draggableSequenceCard),event.target.checked);
});
document.addEventListener('keydown',event=>{
 if(event.key!=='Escape')return;
 endPlanningDrag();
 if(!dialog.open&&planningSelected.size){planningSelected.clear();paintPlanningSelection();}
});
function resultGroups(sim,by){
 const groups=new Map();
 for(const [state,tasks] of [['rows',sim.rows],['errors',sim.errors]]){
  for(const task of tasks){
   const label=task[by]||'Sem classe';
   if(!groups.has(label))groups.set(label,{rows:[],errors:[],fleets:new Set(),finish:'',hours:0});
   const group=groups.get(label);
   group[state].push(task);
   group.fleets.add(task.fleet);
   group.hours+=task.backlog;
   if(task.end&&task.end>group.finish)group.finish=task.end;
  }
 }
 return [...groups].sort(([a],[b])=>by==='fleet'?compareFleets(a,b):natural.compare(a,b));
}
function simulationClass(name){
 const group=resultGroups(simulation.result,'class').find(([label])=>label===name)?.[1];
 if(!group)return;
 const rows=resultGroups(group,'fleet').map(([fleet,g])=>[
  esc(fleet)+'<small>'+esc((g.rows[0]||g.errors[0]).equipment)+'</small>',
  g.rows.length,g.errors.length,date(g.finish),
  btn('Ver etapas','sim-fleet','list','',`data-id="${esc(fleet)}" aria-label="Ver etapas simuladas da frota ${esc(fleet)}"`)]);
 pageDetail(esc(name),table(['Frota','Programadas','Pendentes','Término programado',''],rows),'');
}
function simulationFleet(fleet){
 const sim=simulation.result;
 const rows=sim.rows.filter(task=>task.fleet===fleet), errors=sim.errors.filter(task=>task.fleet===fleet);
 const cls=(rows[0]||errors[0])?.class;
 const back=btn('Voltar à classe','sim-class','','',`data-id="${esc(cls)}"`);
 pageDetail('Frota '+esc(fleet),`${back}<h3>Etapas programadas</h3>${planTable(rows)}${errors.length?
  '<h3>Etapas pendentes</h3>'+table(['Etapa','Setor','Motivo'],errors.map(task=>[esc(task.stage),esc(task.sector),esc(task.reason)])):''}`,'');
}
function simulationBlockers(sim,showAll=false){
 const impact=new Map();
 for(const task of sim.errors){
  for(const id of task.blockers||[]){
   if(!impact.has(id))impact.set(id,[]);
   impact.get(id).push(task);
  }
 }
 const primary=sim.errors.filter(task=>task.kind!=='dependency')
  .sort(compareFleetRows);
 const rows=(showAll?primary:primary.slice(0,8)).map(task=>[
  esc(task.fleet)+'<small>Etapa '+esc(task.stage)+' · '+esc(task.sector)+'</small>',esc(task.reason),
  impact.get(task.id)?.length||0,btn('Detalhes','sim-blocker','list','',`data-id="${esc(task.id)}"`)]);
 return `<p class="panel-copy">${primary.length} impedimentos diretos · ${sim.errors.length-primary.length} atividades aguardam predecessoras.</p>
  ${table(['Frota / Etapa','Motivo','Etapas afetadas',''],rows)}
  ${!showAll&&primary.length>8?btn('Ver todos os impedimentos','sim-blockers','list','secondary'):''}`;
}
function simulationBlocker(id){
 const sim=simulation.result, task=sim.errors.find(row=>row.id===id);
 if(!task)return;
 const affected=sim.errors.filter(row=>row.blockers?.includes(id));
 const guidance={
  window:'Confira a janela da etapa, o horizonte da simulação e o calendário de trabalho.',
  // Impedimentos de equipe, executantes e box já trazem a orientação no próprio motivo (motor.GUIDANCE).
  availability:'Na carga semanal, confira a disponibilidade dos executantes, os limites da equipe, a vigência dos boxes e a janela da etapa.'
 }[task.kind];
 pageDetail('Impedimento na frota '+esc(task.fleet),`<p>Etapa ${esc(task.stage)} · ${esc(task.sector)}. ${esc(task.reason)}</p>
  <p class="panel-copy">Janela da atividade de ${date(task.earliest)} a ${date(task.latest)}.</p>
  ${task.remaining_minutes!=null?`<p>Tempo produtivo restante após o início da etapa · ${fmt(task.remaining_minutes/60,2)} h</p>`:''}
  ${guidance?`<p>${guidance}</p>`:''}
  ${affected.length?'<h3>Etapas afetadas</h3>'+table(['Frota','Etapa','Predecessoras pendentes'],affected.map(row=>[esc(row.fleet),esc(row.stage),esc(row.deps.join(', '))])):''}
  ${btn('Ver etapas da frota','sim-fleet','list','',`data-id="${esc(task.fleet)}"`)}`,'');
}
function planningGroupComparison(groups){
 if(!groups?.length)return '';
 const pair=(before,after)=>`<span class="sequence-pair">${fmt(before,0)} → <b>${fmt(after,0)}</b></span>`;
 const finish=(before,after)=>{
  const delta=before&&after?days(dateKey(before),dateKey(after)):null;
  const effect=delta===null?'':delta===0?'Mesmo dia':fmt(Math.abs(delta),0)+(Math.abs(delta)===1?' dia ':' dias ')+(delta>0?'depois':'antes');
  return `<span>${date(before)} → <b>${date(after)}</b></span>${effect?`<small class="${delta>0?'red':delta<0?'green':'muted'}">${effect}</small>`:''}`;
 };
 return '<section class="sequence-compare"><h3>Comparativo por grupo</h3>'+
  '<p class="panel-copy">Plano vigente → cenário. Mudanças de posição consideram as frotas presentes nas duas ordens comparadas.</p>'+table(
  ['Grupo','Mudaram de prioridade','Mudaram de posição na entrada','Frotas fora do prazo','Etapas pendentes','Término previsto'],
  groups.map(({group,approved,scenario,priority_moves,entry_moves})=>[esc(group),
   priority_moves==null?'—':fmt(priority_moves,0),entry_moves==null?'—':fmt(entry_moves,0),
   approved.late_fleets==null||scenario.late_fleets==null?'—':pair(approved.late_fleets,scenario.late_fleets),
   pair(approved.pending,scenario.pending),finish(approved.finish,scenario.finish)]))+'</section>';
}
const simulationProgressLabel=()=>`${simulation.state==='cancelling'?'Cancelando…':'Alocando recursos…'} ${fmt((simulation.progress||0)*100,0)}%`;
function planningBlockReason(){
 const sim=simulation.result;
 if(!sim)return '';
 if(sim.routine_preview_only)return 'Cenário integrado para análise de impacto. A aprovação permanece bloqueada para preservar a referência oficial da Curva S.';
 if(sim.resources?.loans?.length||sim.resources?.teams?.some(team=>team.periods?.length||team.start||team.end)||
    sim.resources?.people?.some(person=>person.assignments?.length||person.start||person.end))
  return 'Este cenário foi calculado com cessões ou vínculos por vigência. Gere um novo cenário antes de aprovar.';
 if(stagedSequence())return 'Calcule o planejamento com a nova ordem para atualizar este resultado.';
 if(simulation.revision!==data.revision||simulation.parent!==(data.baseline?.id??null))
  return 'Os cadastros ou o plano oficial mudaram desde esta execução. Simule novamente antes de aprovar.';
 if(sim.errors.length)return 'Revise as pendências e gere o planejamento novamente.';
 if(!sim.rows.length)return 'Inclua atividades no escopo e gere um cenário com alocações.';
 return '';
}
function planningResult(showApproval=true){
 const sim=simulation.result;
 if(!sim){
  if(simulation.error)return panel('Resultado da simulação',`<p class="notice">${esc(simulation.error)}</p>`);
  if(simulation.state==='cancelled')return panel('Resultado da simulação','<p>Cálculo cancelado.</p>');
  if(simulation.state==='interrupted')return panel('Resultado da simulação','<p>O servidor foi encerrado durante o cálculo. Gere o cenário novamente.</p>');
  if(!['running','cancelling'].includes(simulation.state))return '';
  return panel('Resultado da simulação',`<p role="status" data-simulation-progress-label>${simulationProgressLabel()}</p><progress data-simulation-progress aria-label="Progresso da simulação" value="${simulation.progress||0}" max="1"></progress>`);
 }
 const invalidated=simulation.revision!==data.revision||simulation.parent!==(data.baseline?.id??null);
 const groups=resultGroups(sim,'class');
 const first=sim.rows.reduce((earliest,row)=>!earliest||row.start<earliest?row.start:earliest,'');
 const finish=sim.rows.reduce((last,row)=>row.end>last?row.end:last,'');
 const outside=sim.rows.filter(outsidePlanningWindow).length;
 const metrics=`<div class="grid kpis planning-metrics">${kpi('Frotas simuladas',new Set([...sim.rows,...sim.errors].map(task=>task.fleet)).size,'No escopo executado','truck')}
  ${kpi('Atividades programadas',fmt(sim.rows.length,0),'Com alocação concluída','calendar','green')}
  ${kpi('Atividades pendentes',fmt(sim.errors.length,0),'Para revisar antes da aprovação','alert',sim.errors.length?'amber':'')}
  ${kpi('Término programado',date(finish),recordHour(finish)?'Último horário alocado às '+recordHour(finish):'Última atividade alocada','time')}</div>`;
 const rows=groups.map(([name,g])=>[esc(name),g.fleets.size,g.rows.length,g.rows.filter(outsidePlanningWindow).length,
  g.errors.length,fmt(g.hours)+' h',recordedDateTime(g.finish),g.errors.length?chip(g.rows.length?'Parcial':'Pendente','amber'):chip('Programada','green'),
  btn('Ver frotas','sim-class','list','',`data-id="${esc(name)}" aria-label="Ver frotas da classe ${esc(name)}"`)]);
 const blocked=planningBlockReason();
 const hint=blocked||(can('approve')?'Revise as alocações antes de aprovar.':'Cenário salvo e disponível para aprovação.');
 return panel('Resultado da simulação',`<p class="panel-copy">${hint}</p>
  ${first?`<p class="panel-copy">Programação de <strong>${recordedDateTime(first)} a ${recordedDateTime(finish)}</strong>.</p>`:''}
  ${sim.allow_late?`<p class="panel-copy"><strong>${fmt(outside,0)} atividades programadas fora da janela</strong> da etapa.</p>`:''}
  ${sim.prioritize_box_release?'<p class="panel-copy">Borracharia priorizou a liberação de boxes e a conclusão de frotas.</p>':''}
  ${metrics}${sim.routine_impact?`<section class="sequence-compare"><h3>Impacto do cenário integrado</h3><p>${fmt(sim.routine_reservation_count,0)} reservas de rotina · ${fmt(sim.routine_impact.delayed,0)} etapas com término posterior · ${fmt(sim.routine_impact.advanced,0)} antecipadas · ${fmt(sim.routine_impact.finish_delta_hours??0,2)} h úteis de variação no término geral.</p><p class="panel-copy">Comparação com o plano vigente, não atribuição exclusiva às corretivas/preventivas nem caminho crítico.</p>${table(['Frota','Etapa','Antes','Depois','Variação útil'],(sim.routine_impact.largest_delays||[]).map(r=>[esc(r.fleet),esc(r.id),recordedDateTime(r.end_before),recordedDateTime(r.end_after),fmt(r.hours,2)+' h']))}</section>`:''}${planningDiagnostics(sim)}${!invalidated?planningGroupComparison(simulation.group_comparison):''}<h3>Resumo por classe</h3>${table(['Classe','Frotas','Programadas','Fora da janela','Pendentes','Backlog','Término programado','Situação',''],rows)}
  ${sim.errors.length?`<h3>O que travou o planejamento</h3>${simulationBlockers(sim)}`:''}
  <h3>Carga semanal simulada</h3><div id="simulation-load">${simulationLoad(sim)}</div>`,
  `<div class="actions">${btn('Ver resumo do cenário','scenario-summary','','secondary')}
  ${showApproval&&!blocked&&simulation.state==='ready'&&can('approve')?btn('Revisar e aprovar planejamento','approve','lock','primary',`data-id="${esc(simulation.id)}"`):''}</div>`);
}
const scopeFieldLabels={
 sector:'Setor de origem',duration:'Duração',backlog:'Backlog',crew:'Qtd. de executantes',
 resource:'Recurso',required_box:'Box específico',deps:'Predecessoras',dependency_rules:'Tipo e defasagem das dependências',
 preparation:'Prepara entrada no box'
};
function prepareCatalogScope(){
 const revision=data.revision;
 const classes=unique(data.config.equipment.filter(row=>!row.archived).map(row=>row.class));
 const label=field=>scopeFieldLabels[field]||field;
 modal('Montar escopo a partir do cadastro',
  '<p>Crie as atividades faltantes ou sincronize as etapas existentes com a estrutura de manutenção.</p>'+
  select('Classe','class',classes,filters().planClass,'Todas as classes')+
  select('Aplicar ao escopo','mode',[['sync','Criar faltantes e atualizar existentes'],['create','Só criar atividades faltantes']],'sync')+
  '<label class="check"><input type="checkbox" name="optional"> Criar também as etapas opcionais</label>'+
  '<p class="panel-copy">A sincronização preserva O.S., janelas individuais, apontamentos e atividades com data prometida. O planejamento aprovado continua vigente até uma nova aprovação.</p>',
  'Conferir alterações',async obj=>{
   const options={revision,optional:!!obj.optional,class:obj.class,synchronize:obj.mode==='sync'};
   const impact=await api('catalog-scope',{...options,preview:true});
   const list=(title,ids)=>ids.length?`<details><summary>${title} · ${fmt(ids.length,0)}</summary>
     <p>${ids.slice(0,20).map(esc).join(', ')}${ids.length>20?'…':''}</p></details>`:'';
   const details=impact.updated?`<h3>Campos atualizados</h3><ul>${Object.entries(impact.fields).map(([field,count])=>
    `<li>${esc(label(field))} · ${fmt(count,0)}</li>`).join('')}</ul>
    <details><summary>Ver exemplos por frota e etapa</summary><ul>${impact.examples.map(item=>
     `<li>${esc(item.id)} · ${esc(item.fields.map(label).join(', '))}</li>`).join('')}</ul></details>`:'';
   const message=`<p><strong>${fmt(impact.activities,0)} novas · ${fmt(impact.updated,0)} atualizadas · ${fmt(impact.fleets,0)} frotas</strong></p>`+details+
    list('Com apontamento ou data prometida preservadas',impact.protected)+
    list('Fora da estrutura atual e mantidas no escopo',impact.outside)+
    list('Arquivadas, mantidas no arquivo',impact.archived)+
    (impact.missing.length?'<p class="notice">Classes sem estrutura · '+esc(impact.missing.join(', '))+'</p>':'')+
    (impact.activities||impact.updated?'<p>Depois de aplicar, gere um novo planejamento para usar o escopo atualizado.</p>':
     '<p>Nenhuma alteração a aplicar para a seleção.</p>');
   modal('Conferir alterações do escopo',message,impact.activities||impact.updated?'Aplicar ao escopo':'',async()=>{
    const result=await api('catalog-scope',{...options,review:impact.review});
    scopeSelection=null;
    dialog.close();await load();
    note(fmt(result.activities,0)+' novas atividades e '+fmt(result.updated,0)+' atualizadas no escopo.');
   });
  });
}
const planningSteps=[['scope','Escopo'],['scenario','Cenário'],['approval','Aprovação']];
const planningDateRange=new Intl.DateTimeFormat('pt-BR',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
const planningReviewCache=new WeakMap();
function selectPlanningStep(step,focusPanel=false){
 if(!planningSteps.some(([id])=>id===step))return;
 filters('planning').workspaceStep=step;
 render();
 const target=focusPanel?'#planning-step-content':'[data-planning-step][aria-current="step"]';
 document.querySelector(target)?.focus({preventScroll:!focusPanel});
}
function planningChanges(sim){
 const fields=['start','end','backlog','duration','crew','deps','dependency_rules','box','team','people','slots'];
 const previous=new Map((data.baseline?.plan.rows||[]).map(row=>[row.id,row]));
 const changes=[];
 for(const row of sim.rows){
  const old=previous.get(row.id);
  previous.delete(row.id);
  if(old&&!fields.some(field=>JSON.stringify(old[field])!==JSON.stringify(row[field])))continue;
  const timeField=old?.start===row.start?'end':'start';
  const before=old?.[timeField],after=row[timeField];
  const hours=before&&after?(localMoment(after)-localMoment(before))/3600000:0;
  const moved=hours<0?'Antecipa ':hours>0?'Adia ':'';
  const impact=outsidePlanningWindow(row)?chip('Fora da janela','amber'):
   !old?chip('Nova etapa','blue'):moved?chip(moved+fmt(Math.abs(hours),2)+' h',hours<0?'green':'amber'):chip('Alocação alterada','blue');
  const caption=value=>recordedDateTime(value)+(timeField==='end'&&before!==after?'<small>Término previsto</small>':'');
  changes.push([`<strong>${esc(row.fleet)} · ${esc(row.stage)}</strong>`,caption(before),caption(after),impact]);
 }
 // Um cenário parcial deixa de fora atividades que ainda podem ser alocadas em novo cálculo.
 if(!sim.errors.length)for(const row of previous.values()){
  changes.push([`<strong>${esc(row.fleet)} · ${esc(row.stage)}</strong>`,recordedDateTime(row.start),'—',chip('Retirada proposta','amber')]);
 }
 const preview=changes.slice(0,3);
 const columns=['Frota / etapa','Antes','No cenário','Impacto'];
 const reference=data.baseline?'Referência aprovada · versão '+fmt(data.baseline.id,0):'Primeiro planejamento';
 return `<section class="planning-card"><header><h3>Mudanças em relação ao plano vigente</h3><small>${reference}</small></header>
  ${table(columns,preview,'Nenhuma mudança de alocação neste cenário.')}
  ${changes.length>preview.length?`<details class="planning-extra-changes"><summary>Ver mais ${fmt(changes.length-preview.length,0)} mudanças</summary>${table(columns,changes.slice(preview.length))}</details>`:''}</section>`;
}
function planningReviewLines(sim,blocked,impact,error){
 const issue=(mark,label)=>`<li><span class="planning-check ${mark}" aria-hidden="true">${mark==='green'?'✓':mark==='amber'?'!':'○'}</span>${esc(label)}</li>`;
 const protectedCount=new Set([...(impact?.protected_removed||[]),...(impact?.protected_changed||[])]).size;
 const conflicts=impact?.reservation_conflicts?.length||0;
 const waiting=blocked||!can('approve')?'Verificação na revisão para aprovação':error||'Conferindo os registros e as reservas…';
 return issue(sim.errors.length||!sim.rows.length?'amber':'green',sim.errors.length?pluralize(sim.errors.length,'etapa pendente','etapas pendentes'):sim.rows.length?'Escopo programado integralmente':'Nenhuma etapa programada')+
  issue(sim.errors.length||!sim.rows.length?'amber':'green',sim.errors.length?'Confira as pendências no cálculo':sim.rows.length?'Sem impedimentos de alocação na simulação':'Inclua atividades para verificar a alocação')+
  (impact?issue(protectedCount?'amber':'green',protectedCount?pluralize(protectedCount,'etapa com execução exige revisão','etapas com execução exigem revisão'):'Registros de execução protegidos')+
   issue(conflicts?'amber':'green',conflicts?pluralize(conflicts,'conflito com reserva de rotina','conflitos com reservas de rotina'):'Sem conflito com reservas de rotina'):
   issue(error?'amber':'muted',waiting));
}
async function mountPlanningReview(content){
 const list=content.querySelector('[data-planning-review]');
 const sim=simulation.result;
 if(!list||!can('approve')||simulation.state!=='ready'||planningBlockReason())return;
 const id=simulation.id;
 let request=planningReviewCache.get(data);
 if(request?.id!==id){
  const state=data;
  const promise=api('approve',{action:'review',id}).catch(error=>{
   if(planningReviewCache.get(state)?.id===id)planningReviewCache.delete(state);
   return {error:error.message||'Conferência indisponível. Abra a revisão para tentar novamente.'};
  });
  request={id,promise};
  planningReviewCache.set(state,request);
 }
 const impact=await request.promise;
 if(list.isConnected&&simulation.id===id)list.innerHTML=planningReviewLines(sim,'',impact.error?null:impact,impact.error);
}
function planningReviewCard(sim,blocked,outside){
 const warning=blocked||(outside===1?'Confira a etapa fora da janela antes de aprovar.':outside?
  'Confira as '+fmt(outside,0)+' etapas fora da janela antes de aprovar.':'');
 return `<aside class="planning-card planning-review"><h3>Conferência para aprovação</h3>
  <ul data-planning-review aria-live="polite">${planningReviewLines(sim,blocked)}</ul>
  ${warning?`<p class="planning-warning">${esc(warning)}</p>`:''}</aside>`;
}
function planningScenario(){
 const sim=simulation.result;
 if(!sim)return planningResult();
 const outside=sim.rows.filter(outsidePlanningWindow).length;
 const blocked=planningBlockReason();
 const metric=(label,value)=>`<div><dt>${label}</dt><dd>${value}</dd></div>`;
 const fleetCount=new Set([...sim.rows,...sim.errors].map(row=>row.fleet)).size;
 const hours=sim.rows.reduce((total,row)=>total+row.duration*row.crew,0);
 const baseline=data.baseline?'Versão '+fmt(data.baseline.id,0)+' vigente':'Sem versão aprovada';
 const action=simulation.state==='ready'&&!blocked&&can('approve')?
  btn('Revisar aprovação','approve','','primary',`data-id="${esc(simulation.id)}"`):'';
 return `<dl class="planning-scenario-metrics">
  ${metric('Frotas selecionadas',fmt(fleetCount,0))}
  ${metric('Etapas programadas',fmt(sim.rows.length,0)+' de '+fmt(sim.rows.length+sim.errors.length,0))}
  ${metric('Etapas fora da janela',fmt(outside,0))}
  ${metric('Esforço previsto',fmt(hours,2)+' HH')}</dl>
  <div class="planning-scenario-grid">${planningChanges(sim)}${planningReviewCard(sim,blocked,outside)}</div>
  <div class="planning-step-footer"><span>${baseline}</span>${action}</div>
  <details class="panel planning-scenario-details" ${sim.errors.length?'open':''}><summary><b>Detalhes do cenário</b></summary>
   ${planningResult(false)}</details>`;
}
function planningSimulationForm(){
 const running=['running','cancelling'].includes(simulation.state);
 const mode=currentPlanMode();
 return `<form class="filters" id="simulation">
  ${can('plan')?`${select('Critério de prazo','planMode',
    [['strict','Respeitar os prazos cadastrados'],['extend','Permitir alocação após o prazo']],mode)}
  ${select('Prioridade da Borracharia','boxPriority',
    [['standard','Seguir a sequência normal'],['release','Liberar boxes e concluir frotas']],currentBoxPriority())}
  <button class="primary" ${running?'disabled':''}>${icon('plan')} Simular cenário</button>
  ${btn('Validar dados','validate','list')}
  ${simulation.state==='running'?btn('Cancelar cálculo','cancel-sim'):''}${simulation.id&&!running?btn('Descartar cenário','delete-simulation'):''}`:''}
  <p class="notice" role="alert"></p></form>
  <p class="panel-copy" id="planning-scope-context" role="status">${planningScopeContext()}</p>
  <details><summary>Como simular e revisar</summary><p>Selecione o escopo e simule com os prazos vigentes ou com permissão para datas posteriores. Depois revise a alocação e as pendências. As datas oficiais só mudam após aprovação.</p></details>`;
}
function planning(){
 const saved=Boolean(simulation.id||simulation.result);
 const running=['running','cancelling'].includes(simulation.state);
 const step=filters('planning').workspaceStep||(saved?'scenario':!can('plan')&&can('approve')?'approval':'scope');
 const ready=Boolean(simulation.result);
 const label=planningSteps.find(([id])=>id===step)[1];
 const status=running?simulation.state==='cancelling'?'Cancelando cálculo':'Cálculo em andamento':
  simulation.state==='ready'?'Cenário calculado':simulation.state==='blocked'?'Cenário com pendências':
  simulation.state==='cancelled'?'Cálculo cancelado':simulation.state==='interrupted'?'Cálculo interrompido':'Sem cenário calculado';
 const start=simulation.result?.start||simulation.start,end=simulation.result?.end||simulation.end;
 const stepButton=(name,id,style='secondary')=>btn(name,'planning-step','',style,`data-id="${id}"`);
 const generateVisible=layoutBlockVisible('planning','generate');
 const scopeVisible=layoutBlockVisible('planning','scope');
 const tools=step==='scenario'&&can('plan')?
  (scopeVisible?stepButton('Editar escopo','scope'):'')+
  (ready&&generateVisible?`<button type="submit" form="simulation" class="btn secondary">Recalcular</button>`:''):'';
 const scopeContent=()=>panel('Escopo do planejamento','<div id="planning-scope">'+planningScope()+'</div>',
  '<div class="actions">'+(can('config')?btn('Cadastrar atividade','task','plus','secondary')+
    btn('Montar escopo a partir do cadastro','catalog-scope','plus','secondary'):'')+'</div>',
  'Selecione frotas inteiras ou abra as etapas para ajustar o escopo.')+
  `<div id="planning-sequence">${planningSequencePanel()}</div>
  <div class="planning-step-footer">${scopeVisible?`<span id="planning-scope-context" role="status">${planningScopeContext()}</span>`:''}
   ${stepButton(can('plan')&&generateVisible?'Continuar para simular':'Consultar cenário','scenario','primary')}</div>`;
 const scenarioContent=()=>ready?planningScenario()+
  (can('plan')?`<details class="panel planning-scenario-details" data-planning-simulation-settings><summary><h2>Opções de cálculo</h2></summary>${planningSimulationForm()}</details>`:''):
  panel('Simular cenário da reforma',planningSimulationForm(),'','As datas vêm dos períodos cadastrados e da disponibilidade de equipes, boxes e calendário.')+
  (planningScenario()||(!generateVisible?'<p class="empty">Nenhum cenário para consultar.</p>':''));
 const approvalContent=()=>panel('Aprovação do cenário',ready?
  planningReviewCard(simulation.result,planningBlockReason(),simulation.result.rows.filter(outsidePlanningWindow).length):
  '<p class="empty">'+(running?'Aguarde o término do cálculo para revisar a aprovação.':'Simule um cenário para iniciar a conferência de aprovação.')+'</p>',
  simulation.state==='ready'&&!planningBlockReason()&&can('approve')?
   btn('Revisar aprovação','approve','','primary',`data-id="${esc(simulation.id)}"`):stepButton(ready?'Voltar ao cenário':'Ir para Cenário','scenario'))+approvalQueue();
 return `<section class="planning-workspace" aria-label="Etapas do planejamento">
  <header class="planning-step-header">
   <span>${start&&end?'Cenário de '+planningDateRange.formatRange(dateObj(start),dateObj(end)):'Defina o escopo e confira o cenário antes de aprovar.'}</span>
   <span role="status">${chip(status,simulation.state==='blocked'?'amber':saved?'blue':'muted')}</span>
  </header>
  <div class="planning-step-control"><nav aria-label="Etapas do planejamento">${planningSteps.map(([id,name])=>
   btn(name,'planning-step','','planning-step-button',`data-id="${id}" data-planning-step ${id===step?'aria-current="step"':''}`)).join('')}</nav>
   ${tools?`<div class="actions">${tools}</div>`:''}</div>
  <div id="planning-step-content" class="planning-step-content" tabindex="-1" role="group" aria-label="${label}">
   ${step==='scope'?scopeContent():step==='scenario'?scenarioContent():approvalContent()}</div>
  ${isAdmin()&&can('approve')?`<details class="panel danger-zone"><summary><b>Zona de perigo</b> <small>ações irreversíveis do planejamento</small></summary>
   <p class="panel-copy">Remove o plano aprovado em vigor e os cenários em rascunho. O realizado é preservado. Exige digitar a confirmação.</p>
   ${btn('Excluir todo o planejamento','planning-clear','trash','planning-clear',running?'disabled':'')}</details>`:''}</section>`;
}
function approvalQueue(){
 if(!can('approve'))return '';
 const rows=(data.planning_candidates||[]).map(job=>{
  const current=job.revision===data.revision&&job.parent===(data.baseline?.id??null);
  return [esc(job.owner),current?
   btn('Revisar cenário','approve','lock','',`data-id="${esc(job.id)}"`):chip('Requer novo cálculo','amber')];
 });
 return panel('Cenários para aprovação',rows.length?table(['Responsável','Ação'],rows):
  '<p class="empty">Nenhum cenário de outro usuário aguardando aprovação.</p>',
  btn('Atualizar cenários','refresh-planning','','secondary'));
}
const approvedFilters=new Map();
const approvedFilterKey=version=>JSON.stringify([data.database_id,data.user,version]);
function approvedVersionContents(b){
 const rows=b.plan.rows;
 const active=approvedFilters.get(approvedFilterKey(b.id))||{};
 return `<div data-approved-table="${b.id}">
  <div class="filters">
   ${input('Localizar frota ou equipamento','approvedQuery',active.query,'search','maxlength="120"')}
   ${select('Setor','approvedSector',unique(rows.map(r=>r.sector)),active.sector,'Todos')}
   ${select('Box','approvedBox',unique(rows.map(r=>r.box).filter(Boolean)).map(id=>[id,standardName(id)]),active.box,'Todos')}
   <button type="button" class="btn secondary" data-approved-clear>Limpar recorte</button>
  </div><div data-approved-results>${approvedVersionRows(b,active)}</div></div>`;
}
function approvedVersionRows(b,active){
 const query=searchKey(active.query);
 const rows=b.plan.rows.filter(r=>matchesSearch(r,query)&&(!active.sector||r.sector===active.sector)&&(!active.box||r.box===active.box));
 return `<p class="panel-copy" role="status">${rows.length} de ${b.plan.rows.length} atividades · versão ${b.id}</p>`+
  (rows.length?planTable(rows,b.plan.resources,b.id):'<p class="empty">Nenhuma atividade corresponde ao filtro desta versão.</p>');
}
function bindApprovedVersion(host,b){
 const tableHost=host.querySelector(`[data-approved-table="${b.id}"]`);
 if(!tableHost)return;
 const query=tableHost.querySelector('[name="approvedQuery"]');
 const sector=tableHost.querySelector('[name="approvedSector"]');
 const box=tableHost.querySelector('[name="approvedBox"]');
 const update=()=>{
  const active={query:query.value,sector:sector.value,box:box.value};
  approvedFilters.set(approvedFilterKey(b.id),active);
  tableHost.querySelector('[data-approved-results]').innerHTML=approvedVersionRows(b,active);
 };
 query.addEventListener('input',update);
 query.addEventListener('keydown',event=>{if(event.key==='Enter')event.preventDefault();});
 sector.addEventListener('change',update);
 box.addEventListener('change',update);
 tableHost.querySelector('[data-approved-clear]').addEventListener('click',()=>{
  query.value=sector.value=box.value='';
  update();
  query.focus({preventScroll:true});
 });
}
async function openApprovedVersion(version,activity=''){
 const b=await api('baseline-version',{id:version});
 if(page()!=='plano-aprovado')return;
 pageDetail('Planejamento aprovado · Versão '+b.id,approvedVersionContents(b));
 bindApprovedVersion(dialog,b);
 if(activity)[...dialog.querySelectorAll('[data-action="approved-activity"]')].find(btn=>btn.dataset.id===activity)?.focus();
}
function approvedPlan(){
 const b=data.baseline;
 const previous=data.history.filter(version=>version.id!==b?.id);
 const history=previous.length?`<details class="panel plan-history"${filters('plano-aprovado').historyOpen?' open':''}><summary>Consultar versões anteriores (${fmt(previous.length,0)})</summary>
  ${table(['Versão','Data','Responsável','Plano'],previous.map(r=>[r.id,dateTime(r.approved),esc(userName(r.author)),btn('Consultar','baseline-version','list','',`data-id="${r.id}"`)]))}</details>`:'';
 if(!b)return '<div class="stack">'+panel('Plano oficial','<p class="empty">Nenhum planejamento aprovado.</p>',
  canView('planning')?btn('Abrir planejamento','go-planning','arrow'):'')+history+'</div>';
 const draft=simulation.result?`<div class="actions"><p class="panel-copy">Há um cenário salvo em Planejamento. Esta é a versão oficial aprovada.</p>
  ${canView('summary')?btn('Ver resumo do cenário','scenario-summary','','secondary'):''}</div>`:'';
 return `<div class="stack">${pcmBlock('approved-current',panel('Planejamento aprovado · Versão '+b.id,
  `<div class="pills">${chip('Vigente','green')}${chip(b.plan.rows.length+' atividades')}${chip(fmt(sum(b.plan.rows.map(r=>r.backlog)))+' h de backlog')}</div>
  <p class="panel-copy">Aprovada por ${esc(userName(b.author))} em ${dateTime(b.approved)}.</p>`,
  canView('planning')?btn('Abrir planejamento','go-planning','plan'):''))}
 ${draft}${panel('Atividades do plano vigente',approvedVersionContents(b))}${previous.length?`<section class="panel" id="pcm-baseline-comparison"><h2>Comparação de versões</h2><p class="panel-copy">Compare o plano vigente com uma versão anterior em modo de consulta.</p><div class="actions"><select id="pcm-compare-version" aria-label="Versão anterior">${previous.map(v=>`<option value="${v.id}">Versão ${v.id} · ${esc(dateTime(v.approved))}</option>`).join('')}</select>${btn('Comparar','baseline-compare','trend','secondary')}</div><div id="pcm-compare-result" aria-live="polite">Selecione uma versão anterior e clique em Comparar.</div></section>`:''}
 ${history}<details class="panel"><summary>Análises de dependências e capacidade teórica</summary>${networkPanel()}${capacityPanel()}</details></div>`;
}
async function approvedActivity(id,version){
 const inCurrent=version===data.baseline?.id;
 const approved=inCurrent?data.baseline:await api('baseline-version',{id:version});
 if(page()!=='plano-aprovado')return;
 const row=approved?.plan.rows.find(r=>r.id===id);
 if(!row)return;
 const periods=[...dailySlotTimes(row)].map(([day,intervals])=>[date(day),intervals.map(esc).join('<br>')]);
 const back=inCurrent?'':btn('Voltar à versão','baseline-version','arrow','secondary',`data-id="${version}" data-activity="${esc(id)}"`);
 pageDetail('Frota '+esc(row.fleet)+' · '+esc(activityTitle(row)),`<p class="panel-copy">Versão ${version} · ${esc(row.equipment)} · ${esc(row.sector)}</p>
  <dl class="activity-planned-window">
   <div><dt>Início planejado</dt><dd>${recordedDateTime(row.start)}</dd></div>
   <div><dt>Fim planejado</dt><dd>${recordedDateTime(row.end)}</dd></div>
  </dl>
  <p class="panel-copy">${esc([teamLabel(row.team),technicianList(row.people,approved.plan.resources),standardName(row.box)].filter(Boolean).join(' · '))}</p>
  ${table(['Dia','Horários aprovados'],periods,'Nenhum horário detalhado nesta versão.')}${back}`);
}
const weekReferenceId=()=>data.baseline?.id;
const weekCacheKey=id=>'cronograma:'+id;
const weekReference=()=>cache.get(weekCacheKey(weekReferenceId()));
function weekScope(approved=weekReference()?.plan){
 const orders=new Map(data.tasks.map(task=>[task.id,task.os]));
 return (approved?.rows||[]).map(row=>rowOf({...row,os:orders.get(row.id)??row.os}));
}
function defaultScheduleWeek(approved=weekReference()?.plan){
 const current=monday(data.today);
 const dates=(approved?.rows||[]).flatMap(row=>row.slots?.length?civilSlots(row.slots).map(slot=>slot.day):[dateKey(row.start)]);
 const weeks=unique(dates.filter(Boolean).map(monday));
 return weeks.find(day=>day>=current)||weeks.at(-1)||current;
}
function weekControls(lastDay){
 const current=filters().week===monday(data.today);
 const firstWeek=isoWeek(filters().week),lastWeek=isoWeek(lastDay);
 const range=firstWeek===lastWeek?'Semana '+firstWeek:'Semanas '+firstWeek+' a '+lastWeek;
 return `<div class="week-controls" data-end="${lastDay}"><strong class="week-range"><small>${range}${current?' · semana atual':''}</small>${date(filters().week)} a ${date(lastDay)}</strong><div class="actions" role="group" aria-label="Navegar por semanas">
  ${btn('Semana anterior','prev-week')}${btn('Semana atual','current-week','calendar',current?'primary':'secondary',current?'aria-current="date"':'')}${btn('Próxima semana','next-week')}
  <label>Ir para data <input type="date" name="approvedWeekDate" value="${filters().week}"></label>
  </div>${weekViews()}</div>`;
}
const weekStatuses=[['slate','Não iniciada'],['blue','Em andamento'],['green','Encerrada'],['red','Atrasada']];
const statusShapes=['dot-todo','dot-doing','dot-done','dot-doing'];
function weekStatus(row){return weekStatuses[overdue(row)?3:done(row)?2:inExecution(row)?1:0];}
function dailySlotTimes(row){
 const byDay=new Map();
 const ordered=civilSlots(row.slots||[]).sort((a,b)=>a.start.localeCompare(b.start));
 for(const slot of ordered){
  const {day}=slot;
  if(!byDay.has(day))byDay.set(day,[]);
  const ranges=byDay.get(day),last=ranges.at(-1);
  if(last&&slot.start<=last.end){
   if(slot.end>last.end)last.end=slot.end;
  }else ranges.push({start:slot.start,end:slot.end});
 }
 return new Map([...byDay].map(([day,ranges])=>[day,ranges.map(slot=>clockOnDay(slot.start,day)+' a '+clockOnDay(slot.end,day))]));
}
function plannedTimesOn(row,day,slots,calendar=cal()){
 if(slots.has(day))return slots.get(day);
 const start=row.start?.slice(0,10),end=row.end?.slice(0,10);
 if(slots.size||!start||!end||day<start||day>end||!working(day,calendar))return null;
 return start===end&&row.start.length>=16&&row.end.length>=16?
  ['Janela '+row.start.slice(11,16)+' a '+row.end.slice(11,16)]:[];
}
const dayLabels=['Seg','Ter','Qua','Qui','Sex','Sáb','Dom'];
const weekDayLabel=(day,index)=>dayLabels[index]+' '+date(day).slice(0,5)+(day===data.today?' · hoje':'');
const startClock=time=>time.match(/\d{2}:\d{2}/)?.[0]||'99:99';
function weekActivity(r,time,caption,technicians=''){
 const [tone,label]=weekStatus(r);
 return weekCard({attrs:`data-action="actual" data-id="${esc(r.id)}"`,tone,label,fleet:r.fleet,time,title:activityTitle(r),caption,technicians,shape:statusShapes[weekStatuses.findIndex(([,name])=>name===label)]});
}
function weekRows(source,daysOfWeek,{calendar,resources}){
 const index=new Map();
 const addEntry=(sector,technician,d,r,who,time)=>{
  if(!index.has(sector))index.set(sector,new Map());
  const names=index.get(sector);
  if(!names.has(technician))names.set(technician,{sector,technician,entries:new Map()});
  const {entries}=names.get(technician);
  if(!entries.has(d))entries.set(d,[]);
  entries.get(d).push({r,who,time,startClock:startClock(time)});
 };
 for(const r of source){
  if(!r.start||!r.end||r.start.slice(0,10)>daysOfWeek.at(-1)||r.end.slice(0,10)<daysOfWeek[0])continue;
  const names=r.people?.length?r.people.map(id=>personLabel(id,resources)):['Técnico não informado'];
  const times=dailySlotTimes(r);
  for(const d of daysOfWeek){
   const planned=plannedTimesOn(r,d,times,calendar);
   if(!planned)continue;
   for(const name of names)for(const time of planned.length?planned:[''])addEntry(r.sector,name,d,r,r.team,time);
  }
 }
 const headers=['Setor','Técnico',...daysOfWeek.map(weekDayLabel)];
 let ordered=[...index.values()].flatMap(names=>[...names.values()]).sort((a,b)=>a.sector.localeCompare(b.sector,'pt-BR',{numeric:true})||
  a.technician.localeCompare(b.technician,'pt-BR',{numeric:true}));
 if(tvMode){
  const priority=item=>[...item.entries.values()].flat().some(({r})=>overdue(r))?0:1;
  ordered.sort((a,b)=>priority(a)-priority(b));
 }
 const fixed=personCells(ordered,item=>item.sector,item=>item.technician);
 return [headers,ordered.map(({entries},pi)=>[...fixed[pi],...daysOfWeek.map(d=>{
  if(!entries.has(d)&&!working(d,calendar))return `<div class="week-cell">${chip('Bloqueado')}</div>`;
  const items=(entries.get(d)||[]).sort((a,b)=>a.startClock.localeCompare(b.startClock)||compareFleetRows(a.r,b.r)).map(
   ({r,who,time})=>weekActivity(r,time,standardName(who)));
  return `<div class="week-cell">${items.join('')||'—'}</div>`;
 })])];
}
function weekByDay(source,daysOfWeek,{calendar,resources}){
 const entries=new Map(daysOfWeek.map(day=>[day,[]]));
 for(const row of source){
  if(!row.start||!row.end||dateKey(row.start)>daysOfWeek.at(-1)||dateKey(row.end)<daysOfWeek[0])continue;
  const slots=dailySlotTimes(row);
  const technicians=technicianList(row.people,resources)||'Técnico não informado';
  for(const day of daysOfWeek){
   const times=plannedTimesOn(row,day,slots,calendar);
   if(times)for(const time of times.length?times:[''])entries.get(day).push({row,time,technicians,start:startClock(time)});
  }
 }
 if(![...entries.values()].some(items=>items.length))return '';
 return `<div class="visual-board day-board" role="region" aria-label="Atividades planejadas por dia" tabindex="0">${daysOfWeek.map((day,index)=>{
  const items=entries.get(day).sort((a,b)=>a.start.localeCompare(b.start)||compareFleetRows(a.row,b.row));
  const late=new Set(items.filter(({row})=>overdue(row)).map(({row})=>row.id)).size;
  const today=day===data.today;
  return `<section class="visual-lane${today?' is-today':''}${working(day,calendar)?'':' is-blocked'}" data-day="${day}"${today?' aria-current="date"':''}>
   <header><h3><span>${dayLabels[index]}</span> <small>${date(day).slice(0,5)}</small>${today?chip('Hoje','blue'):''}</h3>
    <span class="lane-counts">${late?chip(fmt(late,0)+' em atraso','red'):''}${chip(String(items.length))}</span></header>
   <div class="day-activities">${items.length?items.map(({row,time,technicians})=>weekActivity(row,time,teamLabel(row.team),technicians)).join(''):
    `<p class="panel-copy">${working(day,calendar)?'Sem atividades':'Dia bloqueado'}</p>`}</div></section>`;
 }).join('')}</div>`;
}
function week(){
 const placeholder='<div id="week-view"><p class="empty" role="status">Carregando o cronograma…</p></div>';
 // Modo TV: cronograma da semana e, se programada, a ocupação geral da semana (mesmo gráfico da Programação Semanal).
 if(tvMode)return tvRun(tvMode.section).map(id=>id==='week_occupancy'?tvSection(id,tvWeekOccupancy()):weeklyDisplayPages(id,data).map(body=>tvSection(id,body)).join('')).join('');
 return canApproved()&&location.hash==='#cronograma-reforma'?placeholder:'<div id="routine-view"></div>';
}
function tvWeekOccupancy(){
 const start=monday(data.today), rows=integratedScheduleRows(data,start,false);
 const days=boardDays(data,start,rows,add);
 return `<div class="tv-week-occupancy">${weekOverview(data,days,rows,agendaWorksOn,null,{tv:true})}</div>`;
}
function tvWeekSchedule(){
 const start=monday(data.today),end=add(start,6),rows=integratedScheduleRows(data,start,false);
 const days=boardDays(data,start,rows,add);
 return panel('Quadro semanal de manutenção',tvWeeklyBoard(data,days,rows),'',`${date(start)} a ${date(end)} · ${data.operational_agenda?.enabled?'Programação operacional':'Referência do plano aprovado + rotinas programadas'}`);
}

const weekFilterKeys=['group','class','sector','fleet','search'];
const teamGroups=team=>String(team.group||'').split(';').map(value=>value.trim()).filter(Boolean);
const specialtyKey=name=>searchKey(name).replace(/\s*([/-])\s*/g,'$1');
function specialtyLabel(name){
 const aliases=data.specialty_aliases||{}, key=specialtyKey(name);
 return Object.hasOwn(aliases,key)?aliases[key]:name;
}
// Equipes que atendem o recorte: as que têm atividade nas linhas filtradas e as que cobrem o setor ou o grupo escolhido.
function weekFilterTeams(rows,resources){
 const selected=filters(), teams=new Set(rows.map(row=>row.team).filter(Boolean));
 if(!selected.sector&&!selected.group&&!selected.class)return teams;
 for(const team of resources.teams){
  const periods=team.periods?.length?team.periods:[team];
  const klass=!selected.class||!team.classes?.length||team.classes.includes(selected.class);
  if(klass&&periods.some(period=>{
   const groups=teamGroups(period);
   const specialty=specialtyLabel(selected.sector);
   return (!selected.sector||team.skills.map(specialtyLabel).includes(specialty)&&
    (!team.periods?.length||specialtyLabel(period.origin)===specialty))&&
    (!selected.group||!groups.length||groups.includes(selected.group));
  }))teams.add(team.id);
 }
 return teams;
}
// Ocupação da semana por setor (setor de origem das equipes): poucos blocos em vez de um por equipe.
function weekOccupancy(rows,start,end,base,options=null){
 const resources=base.resources;
 const filtered=options?options.filtered:weekFilterKeys.some(key=>filters()[key]);
 const scope=options?options.scope:filtered?weekFilterTeams(rows,resources):null;
 const sectors=new Map(), sectorOfTeam=new Map();
 for(const team of resources.teams){
  if(scope&&!scope.has(team.id))continue;
  const name=sectorOf(team,start);
  if(!sectors.has(name))sectors.set(name,{name,people:new Map(),late:new Set(),capacity:0});
  sectors.get(name).capacity+=options?.person?Math.min(resourceAvailability(team.id,start,end,false,base)?.hours||0,resourceAvailability(options.person,start,end,true,base)?.hoursByTeam.get(team.id)||0):resourceAvailability(team.id,start,end,false,base)?.hours||0;
  sectorOfTeam.set(team.id,sectors.get(name));
 }
 const personIn=(sector,id)=>{
  if(!sector.people.has(id))sector.people.set(id,{name:personLabel(id,resources),hours:0,available:0,late:0});
  return sector.people.get(id);
 };
 for(const person of resources.people){
  if(options?.person&&person.id!==options.person)continue;
  const availability=resourceAvailability(person.id,start,end,true,base);
  for(const [id,hours] of availability.hoursByTeam){
   const sector=sectorOfTeam.get(id);
   if(sector)personIn(sector,person.id).available+=hours;
  }
 }
 let total=0;
 const late=new Set();
 for(const row of rows){
  const sector=sectorOfTeam.get(row.team);
  if(!sector)continue;
  const slots=civilSlots(row.slots||[],start,end);
  const hours=sum(slots.map(slot=>slot.minutes))/60;
  const overlaps=slots.length||(!row.slots?.length&&row.start&&row.end&&dateKey(row.start)<=end&&dateKey(row.end)>=start);
  if(!overlaps)continue;
  const delayed=options?row.operationalLate:overdue(row);
  if(delayed){sector.late.add(row.id);late.add(row.id);}
  for(const id of row.people||[]){
   const person=personIn(sector,id);
   person.hours+=hours;
   if(delayed)person.late++;
   total+=hours;
  }
 }
 if(options?.operationalLoads){
  total=0;
  for(const sector of sectors.values())for(const [id,person] of sector.people){
   const loads=options.operationalLoads.map(x=>x.perPerson.get(id)).filter(Boolean);
   person.hours=sum(loads.map(x=>x.used));person.available=sum(loads.map(x=>x.capacity));total+=person.hours;
  }
 }
 const capacity=sum([...sectors.values()].map(sector=>sector.capacity));
 const percent=(hours,available)=>available?fmt(100*hours/available)+'%':'—';
 const overdueLabel=count=>count?chip(fmt(count,0)+(count===1?' atividade em atraso':' atividades em atraso'),'red'):'';
 const tone=(hours,available)=>available&&hours>available?' is-over':'';
 const ratio=(hours,available)=>available?hours/available:hours?Infinity:0;
 const ordered=[...sectors.values()].filter(sector=>sector.people.size||sector.late.size)
  .map(sector=>({sector,people:[...sector.people.values()].sort((a,b)=>ratio(b.hours,b.available)-ratio(a.hours,a.available)||
    b.hours-a.hours||natural.compare(a.name,b.name))}))
  .map(item=>({...item,hours:sum(item.people.map(person=>person.hours))}))
  .sort((a,b)=>ratio(b.hours,b.sector.capacity)-ratio(a.hours,a.sector.capacity)||b.hours-a.hours||natural.compare(a.sector.name,b.sector.name));
 const detail=ordered.map(({sector,people,hours})=>{
  return `<section class="week-team">
   <header><h4>${esc(sector.name)}</h4><span class="${tone(hours,sector.capacity)}">${fmt(hours,1)} / ${fmt(sector.capacity,1)} h · <b>${percent(hours,sector.capacity)}</b></span></header>
   ${progressMeter(hours,sector.capacity,hours>sector.capacity?'over':'')}
   ${sector.late.size?`<p class="week-team-late">${fmt(sector.late.size,0)} ${sector.late.size===1?'atividade em atraso':'atividades em atraso'}</p>`:''}
   <ul class="week-person-list">${people.map(({name,hours,available,late})=>
    `<li${late?` title="${fmt(late,0)} ${late===1?'atividade em atraso':'atividades em atraso'}"`:''}><span class="person-name">${esc(name)}</span>
     <span class="person-hours">${fmt(hours,1)} / ${fmt(available,1)} h</span>
     <strong class="person-percent${tone(hours,available)}">${percent(hours,available)}</strong></li>`).join('')}</ul>
  </section>`;
 }).join('');
 const meters=(options?.mode||weekView())==='days'?ordered.map(({sector,hours})=>`<li class="week-sector-meter ${loadTone(sector.capacity?hours/sector.capacity*100:0)}">
  <strong>${esc(sector.name)}</strong>
  <div><span>${fmt(hours)} / ${fmt(sector.capacity)} h</span><b class="${tone(hours,sector.capacity)}">${percent(hours,sector.capacity)}</b></div>
  ${progressMeter(hours,sector.capacity,hours>sector.capacity?'over':'')}
  ${overdueLabel(sector.late.size)}
 </li>`).join(''):'';
 const empty=filtered?'Nenhum executante atende os filtros aplicados nesta semana.':'Nenhum executante disponível na semana.';
 return `<section class="panel week-occupancy">
  <div class="week-load-overview${meters?' has-sectors':''}">
  <div class="week-total-load">
   <div class="week-ring${total>capacity?' is-over':''}" style="--ring:${capacity?Math.min(100,total/capacity*100):0}" role="img"
    aria-label="Ocupação semanal ${percent(total,capacity)}"><strong>${percent(total,capacity)}</strong></div>
   <div class="week-total-text">
    <h2>${options?.operationalLoads?'Horas de equipe reservadas':'Carga semanal do plano aprovado'}</h2>
    <p>${fmt(total,2)} HH programadas de ${fmt(capacity,2)} HH disponíveis</p>
    <p class="panel-copy">${filtered?'Carga e capacidade dos setores que atendem os filtros aplicados.':'Carga sobre a capacidade da oficina.'}</p>
    ${overdueLabel(late.size)}
   </div>
  </div>
  ${meters?'<ul class="week-sector-meters" aria-label="Ocupação por setor">'+meters+'</ul>':''}
  </div>
  <details class="week-person-load"${(options?.mode||weekView())==='people'?' open':''}><summary>Executantes por setor</summary>${detail?'<div class="week-team-grid">'+detail+'</div>':'<p class="panel-copy">'+empty+'</p>'}</details>
 </section>`;
}
// Reuse approved schedule capacity visuals, but only operational time slots enter the numerator.
function agendaOccupancy(rows,start,view){
 if(data.scope)return '<p class="panel-copy">Ocupação global indisponível para perfis com escopo restrito.</p>';
 const original=data.config.resources;
 const {loans,...rest}=original;
 const res={...rest,teams:original.teams.map(({start,end,periods,...team})=>team),people:original.people.map(({start,end,assignments,...person})=>person)};
 const people=new Map(res.people.map(p=>[p.id,p]));
 const filtered=Boolean(view.fleet||view.box||view.team||view.person||view.group||view.klass||view.sector||view.type!=='Todas');
 const teams=new Set();const adapted=rows.flatMap(r=>{const by=new Map();for(const id of r.people){const team=people.get(id)?.team;if(!team||view.team&&team!==view.team||view.person&&id!==view.person)continue;if(!by.has(team))by.set(team,[]);by.get(team).push(id);teams.add(team);}return [...by].map(([team,ids])=>({...r,id:r.id||r.order+':'+r.stageIndex,team,people:ids,slots:(r.windows||[r]).map(w=>({...w,minutes:(Date.parse(w.end)-Date.parse(w.start))/60000})),operationalLate:!r.historical&&(r.rolling||r.unresolved||r.status!=='Encerrada'&&r.day<data.today)}));});
 for(const t of res.teams)if(view.team===t.id||view.person&&people.get(view.person)?.team===t.id||view.sector&&t.skills?.includes(view.sector))teams.add(t.id);
 const ids=new Set(res.people.filter(p=>(!view.team||view.team===p.team)&&(!view.person||view.person===p.id)&&(!filtered||teams.has(p.team))).map(p=>p.id));
 const operationalLoads=Array.from({length:7},(_,i)=>occupancyDay(data,add(start,i),rows,agendaWorksOn,ids));
 return weekOccupancy(adapted,start,add(start,6),{...data.config,resources:res},{filtered,scope:filtered?teams:null,mode:view.mode,person:view.person,operationalLoads});
}
// ---- Cronograma: quadro por semana (frotas por semana, carga por setor e pedidos de replanejamento) ----
const boardWeeks=4;
const weekViewList=[['people','Por executante'],['board','Quadro por semana']];
const weekView=()=>tvMode||!data.baseline?'people':(filters().weekView==='board'?'board':'people');
function weekViews(){
 if(tvMode||!data.baseline)return '';
 const current=weekView();
 return `<div class="week-views" role="group" aria-label="Modo de exibição">${weekViewList.map(([key,label])=>
  `<button type="button" data-action="week-view" data-id="${key}" aria-pressed="${key===current}">${label}</button>`).join('')}</div>`;
}
const fleetWeek=(windows,fleet)=>windows.has(fleet)?monday(dateKey(windows.get(fleet).start)):'';
function boardCard(fleet,windows,rows,groups,order){
 const span=windows.get(fleet), mine=rows.filter(row=>row.fleet===fleet);
 const late=mine.filter(row=>overdue(row)).length;
 const reform=reformState(mine), state=actionStatus(mine,reform);
 return '<article class="board-card'+(late?' is-late':'')+'" data-fleet="'+esc(fleet)+'">'+
  '<div class="board-card-head"><strong>'+esc(fleet)+'</strong>'+chip(...state)+'</div>'+
  '<small class="board-equipment">'+esc(mine[0]?.equipment||'')+'</small>'+
  '<small>'+date(span.start).slice(0,5)+' a '+date(span.end).slice(0,5)+' · '+esc(groups.get(fleet)||'sem grupo')+
  ' · posição '+(order.has(fleet)?order.get(fleet)+1:'—')+'</small>'+
  (late?'<small class="red">'+late+(late===1?' etapa vencida':' etapas vencidas')+'</small>':'')+
  btn('Ver frota','fleet-drawer','list','', 'data-id="'+esc(fleet)+'"')+'</article>';
}
function weekBoard(start){
 const all=scopeRows(), windows=fleetScheduleWindows(plan()), groups=planGroups();
 actionInsight={causes:delayCauses(all)};
 const shown=new Set(filterRows(all).map(row=>row.fleet));
 const order=new Map(approvedOrder().map((fleet,index)=>[fleet,index]));
 const weeks=Array.from({length:boardWeeks},(_,index)=>add(start,7*index));
 const loads=weekLoad(all,weeks), current=monday(data.today);
 const columns=weeks.map(week=>{
  const fleets=[...windows.keys()].filter(fleet=>shown.has(fleet)&&fleetWeek(windows,fleet)===week)
   .sort((a,b)=>windows.get(a).start.localeCompare(windows.get(b).start)||(order.get(a)??1e9)-(order.get(b)??1e9)||compareFleets(a,b));
  const load=loads.get(week), teams=(load?.teams||[]).filter(team=>team.hours||team.capacity);
  const tag=week===current?chip('Semana atual','blue'):week<current?chip('Passada'):'';
  const meters=teams.map(team=>`<li><span>${esc(teamLabel(team.id))}</span><b class="${loadTone(team.percent)}">${pct(team.percent)}</b>
   <i class="person-bar${team.percent>100?' is-over':''}" aria-hidden="true"><b style="width:${Math.min(100,team.percent)}%"></b></i></li>`).join('');
  const cards=fleets.map(fleet=>boardCard(fleet,windows,all,groups,order)).join('');
  return `<section class="board-column${week===current?' is-current':''}" data-week="${week}" aria-label="Semana ${isoWeek(week)}">
   <header class="board-head"><div class="board-title"><strong>Semana ${isoWeek(week)}</strong><span>${date(week).slice(0,5)} a ${date(add(week,6)).slice(0,5)}</span>${tag}</div>
    <small>${fmt(fleets.length,0)} ${fleets.length===1?'frota inicia':'frotas iniciam'}${load?.capacity?' · ocupação '+pct(load.percent):''}</small>
    ${meters?`<ul class="board-load" aria-label="Carga por setor">${meters}</ul>`:''}</header>
   <div class="board-cards">${cards||'<p class="empty">Nenhuma frota inicia nesta semana.</p>'}</div></section>`;
 }).join('');
 return panel('Quadro por semana',`<div class="week-board" style="--board-weeks:${boardWeeks}">${columns}</div>`,'',
  'Frotas por semana de início e ocupação das equipes no plano aprovado.');
}
async function renderWeek(element){
 // 12.6: a TV de qualquer perfil mostra o cronograma aprovado (sem nomes para consulta); a página dedicada é do Administrador e do Planejador.
 if(!tvMode&&!canApproved()){element.innerHTML='<p class="notice">Cronograma aprovado: Administrador e Planejador.</p>';return;}
 const id=weekReferenceId();
 try{
  let approved=weekReference();
  if(id&&!approved){
   approved=await api('approved-schedule',{id,labels:true});
   if(!element.isConnected)return;
   cache.set(weekCacheKey(id),approved);
  }
  const base=approved?.plan||data.config;
  const scope=weekScope(approved?.plan), source=filterRows(scope);
  if(tvMode){element.innerHTML=tvWeekSchedule();return;}
  const next=defaultScheduleWeek(approved?.plan);
  const start=filters().week??=next, end=add(start,6);
  const dayCount=base.calendar.open_24h===true?7:Math.max(5,Math.max(...base.calendar.weekdays)+1);
  const daysOfWeek=Array.from({length:dayCount},(_,i)=>add(start,i));
  const mode=weekView();
  const jump=next!==start?btn('Ir para semana com registros','week-available','calendar','secondary'):'';
  const empty='<p class="empty">Nenhuma atividade planejada nesta semana para os filtros aplicados.</p>'+jump;
  const legend='<div class="legend week-legend" aria-label="Status das atividades">'+
   weekStatuses.map(([tone,label],i)=>`<span class="${tone}"><i class="dot ${statusShapes[i]}"></i> ${label}</span>`).join('')+'</div>';
  const subtitle=approved?'Planejamento aprovado · Versão '+approved.id:'Aguardando aprovação do planejamento';
  let schedule;
  if(mode==='board')schedule=weekControls(add(start,7*boardWeeks-1))+weekBoard(start);
  else{
   let entries;
   if(mode==='days')entries=weekByDay(source,daysOfWeek,base);
   else{
    const [headers,rows]=weekRows(source,daysOfWeek,base);
    entries=rows.length?weekTable(headers,rows):'';
   }
   schedule=weekControls(daysOfWeek.at(-1))+(data.scope?'':weekOccupancy(source,start,end,base))+
    pcmBlock('approved-schedule',panel(mode==='days'?'Atividades planejadas por dia':'Atividades planejadas por executante',legend+(entries||empty),
     !approved&&canView('planning')?btn('Abrir planejamento','go-planning','plan','secondary'):'',subtitle));
  }
  element.innerHTML=pcmBlock('approved-filters',filtersForm({rows:scope}))+
   `<p class="notice"><strong>${esc(subtitle)}</strong> · Horários e recursos vêm do plano aprovado. O status e a O.S. refletem a situação atual. Para editar reservas, use Programação semanal.</p>`+schedule;
  updatePrintContext();
  paintTv();
 }catch(error){
  if(element.isConnected){
   element.innerHTML='<p class="notice">'+esc(error.message)+'</p>'+btn('Recarregar cronograma','week-retry');
   paintTv();
  }
 }
}
function ganttIntervals(row,reserved){
 const actualStart=row.actual_start?.slice(0,10);
 const actualEnd=row.actual_end?.slice(0,10)||(actualStart>data.today?actualStart:data.today);
 const ranges=[[dateKey(approvedStart(row)),dateKey(approvedDeadline(row))],[actualStart,actualEnd],[reserved?.start?.slice(0,10),reserved?.end?.slice(0,10)]];
 return ranges.map(([start,end])=>start&&end>=start?[start,end]:null);
}
function gantt(){
 const scope=scopeRows();
 const byActivity=filters().ganttMode==='task';
 const reforms=fleetReforms(groupByFleet(scope));
 // Todos os filtros valem para as atividades: com um setor escolhido, a barra da frota cobre só as atividades desse setor.
 const filtered=filterRows(scope);
 const visible=filtered;
 const bookings=new Map(Object.values(data.operational_agenda?.entries||{}).filter(e=>!e.unresolved).flatMap(e=>e.rows.map(r=>[r.id,r])));
 const selected=visible.map(row=>[row,ganttIntervals(row,bookings.get(row.id))]).filter(([,ranges])=>ranges.some(Boolean));
 selected.sort(([a],[b])=>compareReformPriority(reforms.get(a.fleet),reforms.get(b.fleet))||compareFleetRows(a,b));
 const intervals=new Map(selected);
 const rows=[...intervals.keys()];
 const limits=[...intervals.values()].flatMap(ranges=>ranges.filter(Boolean).flat()).sort();
 const from=limits[0]||data.today,to=limits.at(-1)||data.today;
 const length=days(from,to)+1;
 const visibleIds=new Set(rows.map(row=>row.id));
 const boxRisks=boxRiskEntries().filter(({risk})=>{
  const when=risk.planned_start?.slice(0,10);
  return visibleIds.has(risk.planned_id)&&when>=from&&when<=to;
 });
 const substitutions=substitutionsIn(from,to,scope);
 const groups=groupByFleet(rows);
 const scale=filters().scale||'week', offset=i=>i/length*100;
 const calendar=Array.from({length},(_,i)=>add(from,i));
 const monthParts=calendar.map((day,i)=>[day,i]).filter(([day,i])=>!i||day.endsWith('-01'));
 const monthStarts=new Set(monthParts.map(([,i])=>i));
 const monthFormat=new Intl.DateTimeFormat('pt-BR',{month:'short',year:'numeric',timeZone:'UTC'});
 const header=monthParts.map(([day,i],j)=>{
  const span=(monthParts[j+1]?.[1]??length)-i;
  return `<span style="left:${offset(i)}%;width:${offset(span)}%" title="${date(day)}">${esc(monthFormat.format(dateObj(day)))}</span>`;
 }).join('');
 const timelineWidth=Math.max(430,length*{day:42,week:11,month:3}[scale]);
 const spacing=Math.max(1,Math.ceil(42*length/timelineWidth));
 let lastTick=-spacing;
 const tickParts=[];
 for(const [i,day] of calendar.entries()){
  const daily=scale==='day';
  if(i&&!(daily||scale==='week'&&monday(day)===day||scale==='month'&&monthStarts.has(i)))continue;
  if(i-lastTick<spacing)continue;
  if(i&&length-i<spacing)continue;
  lastTick=i;
  tickParts.push([day,i]);
 }
 const ticks=tickParts.map(([day,i],j)=>{
  const width=offset((tickParts[j+1]?.[1]??length)-i);
  return `<span data-day="${day}" style="left:${offset(i)}%;width:${width}%" title="${date(day)}">${date(day).slice(0,2)}<i class="gantt-tick-month">${date(day).slice(2,5)}</i></span>`;
 }).join('');
 const gridDates=[...new Set([...monthStarts,...tickParts.map(([,i])=>i)])].filter(Boolean).sort((a,b)=>a-b);
 const gridStops=gridDates.map(i=>{
  const left=offset(i)+'%', right='calc('+left+' + 1px)';
  const color=monthStarts.has(i)?'var(--gantt-month-line)':'var(--gantt-day-line)';
  return `transparent ${left}, ${color} ${left} ${right}, transparent ${right}`;
 });
 const gridLines=gridStops.length?`linear-gradient(to right,${gridStops.join(',')},transparent 100%)`:'none';
 function bar(range,kind,row,wholeFleet=false){
  if(!range)return '';
  const [start,end]=range;
  const left=days(from,start),right=days(from,end)+1;
  const label=(kind==='a'?'Realizado':kind==='o'?'Agenda vigente':'Planejado')+' · '+row.fleet+' · '+(wholeFleet?row.equipment:activityTitle(row))+' · '+date(start)+' a '+date(end);
  const detail=kind==='o'?`title="${esc(label)}"`:kind==='a'?(wholeFleet?`title="${esc(label)}"`:
   `title="Realizado · ${esc(recordedDateTime(row.actual_start))} · ${row.actual_end?esc(recordedDateTime(row.actual_end)):'Em andamento'}"`):
   `data-planned-fleet="${esc(row.fleet)}" data-first-day="${start}" data-last-day="${end}"`;
  return `<span class="gantt-bar ${kind}" style="left:${offset(left)}%;width:${offset(right-left)}%" ${detail}
   role="button" tabindex="0" data-gantt-kind="${kind}" data-action="${wholeFleet?'action-fleet':'actual'}" data-id="${esc(wholeFleet?row.fleet:row.id)}" aria-label="${esc(label)}"></span>`;
 }
 const alternate=new Set();
 const ordered=byActivity?[...groups.values()].flatMap(group=>
  group.sort(compareFleetRows).map((row,index)=>{
   if(index%2)alternate.add(row);
   return row;
  })):[...groups.values()];
 const shown=ordered;
 function activityLine(row){
  const title=activityTitle(row), late=Boolean(overdue(row));
  const label=esc(['Consultar atividade',row.fleet,title,late?'Etapa vencida':''].filter(Boolean).join(' · '));
  const tone=alternate.has(row)?' gantt-activity-alternate':'';
  const [planned,actual,reserved]=intervals.get(row);
  const bars=bar(planned,'p',row)+bar(actual,'a',row)+bar(reserved,'o',row);
  return `<div class="gantt-label gantt-step${tone}">
   <button type="button" class="gantt-row-open" data-action="actual" data-id="${esc(row.id)}" aria-label="${label}">
    <span class="gantt-step-name" title="${esc(title)}">${esc(title)}</span>
    ${late?'<span class="dot red" aria-hidden="true" title="Etapa vencida"></span>':''}
   </button></div><div class="gantt-track${tone}" data-activity="${esc(row.id)}">${bars}</div>`;
 }
 function fleetLabel(fleet,group,extra='',span=0){
  const title=group[0].equipment;
  const late=groups.get(fleet).filter(row=>overdue(row)).length;
  const running=reforms.get(fleet)?.inReform;
  const warning=late?fmt(late,0)+(late===1?' etapa vencida':' etapas vencidas'):'';
  const label=esc(['Ver atividades',fleet,title,running?'Em execução':'',warning].filter(Boolean).join(' · '));
  return `<div class="gantt-label ${extra}" ${span?`style="grid-row:span ${span}"`:''}><button type="button" class="gantt-row-open" data-action="action-fleet" data-id="${esc(fleet)}" aria-label="${label}">
     <span class="gantt-row-copy" title="${esc(title)}"><strong>${esc(fleet)}${running?' <small class="gantt-fleet-status">Em execução</small>':''}</strong><span>${esc(title)}</span></span>
     ${late?`<span class="gantt-late" aria-hidden="true" title="${warning}">${fmt(late,0)}</span>`:''}
    </button></div>`;
 }
 const lines=byActivity?[...groupByFleet(shown)].map(([fleet,group])=>
  `<div class="gantt-fleet-group" role="group" aria-label="Frota ${esc(fleet)}">
   ${fleetLabel(fleet,group,'gantt-fleet',group.length)}
   ${group.map(activityLine).join('')}</div>`).join(''):
  shown.map((group,index)=>{
   const row=group[0], tone=index%2?'gantt-alternate':'';
   const span=kind=>{
    const spans=group.map(item=>intervals.get(item)[kind]).filter(Boolean);
    return spans.length?[spans.map(item=>item[0]).sort()[0],spans.map(item=>item[1]).sort().at(-1)]:null;
   };
   return fleetLabel(row.fleet,group,tone)+`<div class="gantt-track ${tone}" data-fleet="${esc(row.fleet)}">${bar(span(0),'p',row,true)}${bar(span(1),'a',row,true)}${bar(span(2),'o',row,true)}</div>`;
  }).join('');
 const counted=byActivity?rows.map(row=>[row]):[...groups.values()];
 const planCount=counted.filter(group=>group.some(row=>intervals.get(row)[0])).length;
 const actualCount=counted.filter(group=>group.some(row=>intervals.get(row)[1])).length;
 const lateCount=counted.filter(group=>group.some(row=>overdue(row))).length;
 const controls=!data.baseline&&canView('planning')?btn('Abrir planejamento','go-planning','plan','secondary'):'';
 const message=!data.baseline?'Gere e aprove um cenário em Planejamento para visualizar as datas planejadas.':
  'Nenhuma atividade com datas para os filtros aplicados.';
 const groupView=groupPerformance(visible,plan(),{today:data.today,isDone:done,isStarted:r=>!!r.actual_start&&!realInFuture(r.actual_start)});
 return filtersForm({ganttMode:true})+`<div class="stack">${panel('Janela aprovada por grupo',groupTimeline(groupView,data.today))}${panel('Linha do tempo',lines?
  `<section id="gantt-view" aria-label="Linha do tempo do Gantt" data-start="${from}" data-end="${to}" data-days="${length}">
   <div class="gantt-toolbar">
    <div class="legend gantt-key"><span><i class="gantt-swatch p"></i> Planejado aprovado</span><span><i class="gantt-swatch o"></i> Agenda vigente</span><span><i class="gantt-swatch a"></i> Realizado</span></div>
    <p class="gantt-counts"><span><b>${fmt(planCount,0)}</b> ${byActivity?'atividades planejadas':'frotas programadas'}</span><span><b>${fmt(actualCount,0)}</b> com execução</span>
     <span class="${lateCount?'red':''}"><b>${fmt(lateCount,0)}</b> vencidas</span></p>
    ${btn('Tela cheia','gantt-fullscreen','expand','secondary','aria-pressed="false"')}
   </div>
   <div class="actions"><label>Ir para data <input type="date" name="ganttDate" min="${from}" max="${to}" value="${data.today>=from&&data.today<=to?data.today:from}"></label>
    ${btn('Ir para hoje','gantt-today','calendar','secondary',data.today<from||data.today>to?'disabled':'')}</div>
   <p class="panel-copy">Em uma barra planejada, use as setas para ver as atividades por data. Enter ou espaço abre os detalhes.</p>
   <label class="gantt-navigation"><span>Navegar na linha do tempo</span>
    <input name="ganttScroll" type="range" min="0" max="0" value="0" step="1" aria-label="Navegar na linha do tempo">
    <output class="gantt-visible-dates"></output></label>
   <div class="gantt" tabindex="0" aria-label="Grade de atividades do Gantt">
    <div class="gantt-grid${byActivity?' gantt-grouped':''}" style="--gantt-grid-lines:${gridLines};--timeline-width:${timelineWidth}px">
    <div class="gantt-heading">${byActivity?'<span>Frota e equipamento</span><span>Atividade</span>':'Frota e equipamento'}</div><div class="gantt-axis"><div class="gantt-months">${header}</div><div class="gantt-ticks">${ticks}</div></div>
    ${lines}</div></div><div class="gantt-plan-tip" id="gantt-plan-tip" role="tooltip" hidden></div></section>`:
  '<p class="empty">'+esc(message)+'</p>',controls||(data.baseline?btn('Limpar filtros','clear','clear','secondary'):''))}
 ${boxRisks.length||substitutions.length?`<details class="panel gantt-events">
  <summary>Ocorrências nos boxes <span class="muted">${fmt(boxRisks.length+substitutions.length,0)}</span></summary>
  ${boxRisks.length?'<h3>Alertas de ocupação</h3>'+boxRiskTable(boxRisks):''}
  ${substitutions.length?'<h3>Trocas de frota</h3>'+substitutionTable(substitutions):''}</details>`:''}</div>`;
}
function initGanttTooltip(view,grid,start,length){
 const tooltip=view.querySelector('#gantt-plan-tip');
 const scope=scopeRows();
 const rows=filterRows(scope).filter(row=>approvedStart(row)&&approvedDeadline(row));
 const planned=new Map(rows.map(row=>[row.id,{row}]));
 const plannedByFleet=groupByFleet(rows);
 let current;
 function hide(){
  current?.bar.removeAttribute('aria-describedby');
  current=null;
  tooltip.hidden=true;
 }
 function place(){
  const {x,y}=current;
  tooltip.style.left=Math.max(8,Math.min(x+12,window.innerWidth-tooltip.offsetWidth-8))+'px';
  const top=y+18+tooltip.offsetHeight<=window.innerHeight?y+18:y-tooltip.offsetHeight-10;
  tooltip.style.top=Math.max(8,top)+'px';
 }
 function paint(){
  const {bar,day}=current, fleet=bar.dataset.plannedFleet;
  const candidates=bar.dataset.action==='actual'?[planned.get(bar.dataset.id)?.row]:(plannedByFleet.get(fleet)||[]);
  const activities=candidates.filter(Boolean).flatMap(row=>{
   const item=planned.get(row.id);
   const times=plannedTimesOn(row,day,item.slots??=dailySlotTimes(row));
   return times?`<li>${esc(activityTitle(row))}<small>${esc(times.join(' · ')||'Horário planejado não informado')}${row.box?' · '+esc(row.box):''}</small></li>`:[];
  });
  tooltip.innerHTML=`<strong>${date(day)} · Frota ${esc(fleet)}</strong>`+
   (activities.length?'<ul>'+activities.join('')+'</ul>':
    '<p>Nenhuma atividade planejada nesta data.</p>');
  place();
 }
 function show(bar,day,x,y){
  const changed=current?.day!==day||current?.bar!==bar;
  if(current?.bar!==bar){
   current?.bar.removeAttribute('aria-describedby');
   bar.setAttribute('aria-describedby',tooltip.id);
  }
  current={bar,day,x,y};
  if(bar===document.activeElement)bar.dataset.ganttFocusDay=day;
  tooltip.hidden=false;
  if(changed)paint();
  else place();
 }
 grid.addEventListener('pointermove',event=>{
  const bar=event.target.closest('[data-planned-fleet]');
  if(!bar){hide();return;}
  const track=bar.parentElement.getBoundingClientRect();
  const index=Math.min(length-1,Math.max(0,Math.floor((event.clientX-track.left)*length/track.width)));
  const day=add(start,index);
  show(bar,day<bar.dataset.firstDay?bar.dataset.firstDay:day>bar.dataset.lastDay?bar.dataset.lastDay:day,event.clientX,event.clientY);
 });
 const focusDay=(bar,day)=>{
  const rect=bar.getBoundingClientRect();
  show(bar,day,Math.max(0,rect.left),rect.bottom);
 };
 grid.addEventListener('focusin',event=>{
  const bar=event.target.closest('[data-planned-fleet]');
  if(bar)focusDay(bar,bar.dataset.ganttFocusDay||bar.dataset.firstDay);
 });
 grid.addEventListener('keydown',event=>{
  if(event.key==='Escape'){hide();return;}
  const entry=event.target.closest('.gantt-bar[data-action]');
  if(entry&&['Enter',' '].includes(event.key)){
   event.preventDefault();
   entry.click();
   return;
  }
  const bar=event.target.closest('[data-planned-fleet]');
  if(!bar||!['ArrowLeft','ArrowRight'].includes(event.key))return;
  event.preventDefault();
  const day=add(current?.bar===bar?current.day:bar.dataset.firstDay,event.key==='ArrowLeft'?-1:1);
  focusDay(bar,day<bar.dataset.firstDay?bar.dataset.firstDay:day>bar.dataset.lastDay?bar.dataset.lastDay:day);
 });
 function onScroll(){
  const bar=document.activeElement;
  if(!bar?.matches('[data-planned-fleet]')||!grid.contains(bar)){hide();return;}
  const bounds=grid.getBoundingClientRect(),rect=bar.getBoundingClientRect();
  if(rect.bottom<=bounds.top||rect.top>=bounds.bottom||rect.left>=bounds.right||rect.right<=bounds.left){hide();return;}
  focusDay(bar,current?.bar===bar?current.day:bar.dataset.firstDay);
 }
 grid.addEventListener('pointerleave',hide);
 grid.addEventListener('focusout',hide);
 grid.addEventListener('scroll',onScroll,{passive:true});
 window.addEventListener('scroll',onScroll,{passive:true});
 return ()=>window.removeEventListener('scroll',onScroll);
}
function initGanttNavigation(container){
 const view=container.querySelector('#gantt-view');
 if(!view){
  if(ganttFullscreen){
   ganttFullscreen=false;
   if(document.fullscreenElement===document.documentElement)void document.exitFullscreen().catch(()=>{});
  }
  return;
 }
 const grid=view.querySelector('.gantt'),axis=view.querySelector('.gantt-axis');
 const heading=view.querySelector('.gantt-heading'),slider=view.querySelector('[name="ganttScroll"]');
 const dates=view.querySelector('.gantt-visible-dates');
 const start=view.dataset.start,length=Number(view.dataset.days);
 const stopTooltip=initGanttTooltip(view,grid,start,length);
 if(ganttLeftDay)grid.scrollLeft=Math.max(0,days(start,ganttLeftDay))*axis.offsetWidth/length;
 const update=()=>{
  const max=Math.max(0,grid.scrollWidth-grid.clientWidth),left=grid.scrollLeft;
  slider.max=String(max);
  slider.value=String(Math.min(max,Math.round(left)));
  slider.disabled=!max;
  const perDay=axis.offsetWidth/length||1, visible=Math.max(0,grid.clientWidth-heading.offsetWidth);
  const first=add(start,Math.min(length-1,Math.floor(left/perDay+1e-6)));
  const last=add(start,Math.min(length-1,Math.max(0,Math.ceil((left+visible)/perDay)-1)));
  ganttLeftDay=left>0?first:'';
  dates.value=first===last?date(first):date(first)+' a '+date(last);
  slider.setAttribute('aria-valuetext',dates.value);
 };
 slider.addEventListener('input',()=>{grid.scrollLeft=Number(slider.value);update();});
 grid.addEventListener('scroll',update,{passive:true});
 const resize=new ResizeObserver(update);
 resize.observe(grid);
 resize.observe(axis);
 ganttStop=()=>{
  stopTooltip();
  resize.disconnect();
  document.body.classList.remove('gantt-scroll-lock');
 };
 syncGanttFullscreen();
 update();
}
function jumpGantt(day){
 const view=document.querySelector('#gantt-view');
 if(!view||day<view.dataset.start||day>view.dataset.end)return;
 const axis=view.querySelector('.gantt-axis');
 view.querySelector('.gantt').scrollLeft=days(view.dataset.start,day)*axis.offsetWidth/Number(view.dataset.days);
 view.querySelector('[name="ganttDate"]').value=day;
}
function syncGanttFullscreen(){
 const view=document.querySelector('#gantt-view');
 if(!view)return;
 const full=ganttFullscreen;
 view.classList.toggle('gantt-fullscreen',full);
 const button=view.querySelector('[data-action="gantt-fullscreen"]');
 button.setAttribute('aria-pressed',String(full));
 button.innerHTML=icon(full?'collapse':'expand')+'<span>'+(full?'Sair da tela cheia':'Tela cheia')+'</span>';
 document.body.classList.toggle('gantt-scroll-lock',view.classList.contains('gantt-fullscreen'));
}
async function toggleGanttFullscreen(){
 if(!document.querySelector('#gantt-view'))return;
 ganttFullscreen=!ganttFullscreen;
 syncGanttFullscreen();
 if(ganttFullscreen){
  try{await document.documentElement.requestFullscreen();}catch{}
 }else if(document.fullscreenElement===document.documentElement)await document.exitFullscreen();
}
document.addEventListener('fullscreenchange',()=>{
 if(ganttFullscreen&&!document.fullscreenElement){
  ganttFullscreen=false;
  syncGanttFullscreen();
 }
});
document.addEventListener('keydown',event=>{
 if(event.key!=='Escape'||dialog.open||event.defaultPrevented)return;
 if(tvMode&&root.querySelector('.tv-options[open]')){
  event.preventDefault();
  closeTvOptions(true);
  return;
 }
 if(!tvMode&&page()==='week'&&!document.fullscreenElement){const close=root.querySelector('.agenda-drawer [data-routine=close-drawer],.agenda-selection [data-routine=close-drawer]');if(close){event.preventDefault();close.click();return;}}
 if(page()==='office'&&(selectedBox||selected)&&!tvMode){
  event.preventDefault();
  clearOfficeSelection();
  return;
 }
 if(document.fullscreenElement)return;
 if(ganttFullscreen)void toggleGanttFullscreen();
 else if(tvMode?.expanded)void tvFullscreen();
 else if(tvMode){event.preventDefault();exitTv();}
});
function pendingCards(rows){
 return rows.length?`<div class="stage-grid">${rows.map(row=>actionActivity(row)).join('')}</div>`:'<p class="empty">Nenhuma atividade neste recorte.</p>';
}
function openSectorDelay(sector){
 if(goToFleets({sector},'late'))return;
 const scope=scopeRows();
 const filtered=filterRows(scope);
 const rows=filtered.filter(row=>overdue(row)&&delaySector(row)===sector)
  .sort((a,b)=>approvedDeadline(a).localeCompare(approvedDeadline(b))||compareFleetRows(a,b));
 pageDetail('Atividades vencidas · '+esc(sector),pendingCards(rows),'');
}
function openTeamDelay(team){
 if(goToFleets({team},'late'))return;
 const rows=filterRows(scopeRows()).filter(row=>overdue(row)&&delayTeam(row)===team)
  .sort((a,b)=>approvedDeadline(a).localeCompare(approvedDeadline(b))||compareFleetRows(a,b));
 pageDetail('Atividades vencidas · '+esc(delayTeamLabel(team)),pendingCards(rows),'');
}
const loadKinds=[['teams','Equipe'],['people','Executante'],['boxes','Box']];
const isEffective=(r,d)=>(!r.start||d>=r.start)&&(!r.end||d<=r.end);
const resourceOn=(r,d)=>r.periods?r.periods.find(p=>isEffective(p,d)):(isEffective(r,d)?r:null);
const planTimestamp=value=>Date.parse(value+'Z');
function simulationWeek(sim){
 const first=monday(sim.start), last=monday(sim.end);
 return filters().simWeek>=first&&filters().simWeek<=last?filters().simWeek:first;
}
function weeklyLoad(sim,week,kind){
 const start=sim.start>week?sim.start:week;
 const sunday=add(week,6), end=sim.end<sunday?sim.end:sunday;
 const items=new Map(sim.resources[kind].map(item=>[item.id,{item,fleets:new Map(),intervals:new Map(),capacity:0}]));
 const isBox=kind==='boxes';
 const addHours=(entry,fleet,hours)=>entry.fleets.set(fleet,(entry.fleets.get(fleet)||0)+hours);
 const addInterval=(box,fleet,from,to)=>{
  const entry=items.get(box);
  if(!entry||from>=to)return;
  if(!entry.intervals.has(fleet))entry.intervals.set(fleet,[]);
  entry.intervals.get(fleet).push([from,to]);
 };
 for(const row of sim.rows){
  if(row.start.slice(0,10)>end||row.end.slice(0,10)<start)continue;
  const slots=civilSlots(row.slots,start,end);
  if(isBox){
   if(row.box)for(const slot of slots)addInterval(row.box,row.fleet,planTimestamp(slot.start),planTimestamp(slot.end));
  }else if(slots.length){
   const hours=sum(slots.map(slot=>slot.minutes))/60;
   for(const id of kind==='people'?row.people:[row.team]){
    const entry=items.get(id);
    if(entry)addHours(entry,row.fleet,hours*(kind==='teams'?row.people.length:1));
   }
  }
 }
 if(isBox){
  const stays=sim.stays.filter(row=>row.start.slice(0,10)<=end&&row.end.slice(0,10)>=start);
  for(let d=start;d<=end;d=add(d,1)){
   const midnight=planTimestamp(d+'T00:00');
   for(const [from,to] of officeWindows(sim.calendar,d)){
    const first=midnight+from*60000, last=midnight+to*60000;
    for(const entry of items.values()){
     entry.capacity+=(last-first)/3600000*(resourceOn(entry.item,d)?.capacity||0);
    }
    for(const stay of stays){
     addInterval(stay.box,stay.fleet,Math.max(first,planTimestamp(stay.start)),Math.min(last,planTimestamp(stay.end)));
    }
   }
  }
  for(const entry of items.values()){
   for(const [fleet,spans] of entry.intervals){
    spans.sort((a,b)=>a[0]-b[0]);
    let hours=0, last=-Infinity;
    for(const [from,to] of spans){
     if(to>last){hours+=(to-Math.max(from,last))/3600000;last=to;}
    }
    addHours(entry,fleet,hours);
   }
  }
 }else{
  for(const entry of items.values()){
   entry.capacity=resourceAvailability(entry.item.id,start,end,kind==='people',sim)?.hours??null;
  }
 }
 return [...items.values()].map(entry=>({...entry,hours:sum([...entry.fleets.values()])}))
  .sort((a,b)=>b.hours-a.hours||a.item.id.localeCompare(b.item.id,'pt-BR'));
}
function simulationLoad(sim){
 const week=simulationWeek(sim), kind=filters().simLoad||'teams';
 const weeks=[];
 for(let d=monday(sim.start),last=monday(sim.end);d<=last;d=add(d,7)){
  weeks.push([d,date(d)+' a '+date(add(d,6))]);
 }
 const rows=weeklyLoad(sim,week,kind).map(entry=>{
  const utilization=entry.capacity>0?entry.hours/entry.capacity*100:0;
  return [esc(kind==='people'?personLabel(entry.item.id,sim.resources):standardName(entry.item.id)),
   fmt(entry.hours)+' h',fmt(entry.capacity)+' h',
   entry.capacity>0?`<div class="planning-utilization"><progress aria-label="Utilização de ${esc(entry.item.id)}" value="${Math.min(100,utilization)}" max="100"></progress><span>${fmt(utilization)}%</span></div>`:'—',
   entry.fleets.size?btn('Ver frotas','sim-load-resource','list','',`data-id="${esc(entry.item.id)}" aria-label="Ver frotas do recurso ${esc(entry.item.id)}"`):'—'];
 });
 const hint=kind==='boxes'?'Horas de ocupação por frota, incluindo reservas contínuas concluídas nos turnos.':
  kind==='teams'?'Carga e capacidade de equipe em horas de mão de obra (HH).':'Carga e capacidade em horas por executante.';
 return `<div class="filters planning-filters">${select('Semana simulada','simWeek',weeks,week)}${select('Recurso','simLoad',loadKinds,kind)}</div>
  <p class="panel-copy">${hint}${sim.errors.length?' A carga considera as atividades que tiveram alocação concluída.':''}</p>
  ${table(['Recurso','Carga simulada','Capacidade','Utilização',''],rows)}`;
}
function simulationLoadResource(id){
 const sim=simulation.result, kind=filters().simLoad||'teams', week=simulationWeek(sim);
 const entry=weeklyLoad(sim,week,kind).find(row=>row.item.id===id);
 if(!entry)return;
 const rows=[...entry.fleets].sort(([a],[b])=>compareFleets(a,b)).map(([fleet,hours])=>[esc(fleet),fmt(hours)+' h',
  btn('Ver etapas','sim-fleet','list','',`data-id="${esc(fleet)}"`)]);
 pageDetail(esc(kind==='people'?personLabel(id,sim.resources):standardName(id)),`<p class="panel-copy">${date(week)} a ${date(add(week,6))}</p>${table(['Frota','Carga simulada',''],rows)}`,'');
}
function resourceAvailability(id,start,end,person=false,base=data.baseline?.plan){
 if(!base)return null;
 const c=base.calendar,res=base.resources;
 if(!res)return null;
 const item=(person?res.people:res.teams).find(r=>r.id===id);
 if(!item)return null;
 const teamOn=(p,d)=>isEffective(p,d)?(res.loans?.find(l=>l.person===p.id&&isEffective(l,d))?.team||
  (p.assignments?p.assignments.find(a=>isEffective(a,d))?.team:p.team)):null;
 const config={calendar:c,resources:res};
 let hours=0;
 const teams=new Set();
 const hoursByTeam=new Map();
 for(let d=start;d<=end;d=add(d,1)){
  if(person){
   const teamId=teamOn(item,d);
   if(teamId&&res.teams.some(t=>t.id===teamId&&resourceOn(t,d))){
    teams.add(teamId);
    const dayHours=sum(personWindows(item,d,config).map(([a,b])=>b-a))/60;
    if(dayHours){
     hours+=dayHours;
     hoursByTeam.set(teamId,(hoursByTeam.get(teamId)||0)+dayHours);
    }
   }
  }else{
   const active=resourceOn(item,d);
   if(active)hours+=crewCapacity(res.people.filter(p=>teamOn(p,d)===id).map(p=>personWindows(p,d,config)),active.capacity);
  }
 }
 return {hours,teams:unique([...teams]),hoursByTeam};
}
function approvedLoad(row){
 return sum(civilSlots(row.slots||[],filters().from,filters().to).map(slot=>slot.minutes))/60;
}
function resourceTable(rows,person=false){
 const totals=new Map(), base=data.baseline?.plan.resources;
 for(const item of ((person?base?.people:base?.teams)||[]))totals.set(item.id,0);
 for(const r of rows){
  if(!r.team)continue;
  const people=r.people||[];
  const hours=approvedLoad(r);
  if(!hours)continue;
  for(const id of person?people:[r.team])totals.set(id,(totals.get(id)||0)+hours*(person?1:people.length));
 }
 const capacityOf=id=>resourceAvailability(id,filters().from,filters().to,person)?.hours;
 const usage=([id,hours])=>capacityOf(id)?hours/capacityOf(id):-1;
 const ordered=[...totals].sort((a,b)=>usage(b)-usage(a)||b[1]-a[1]||natural.compare(String(a[0]),String(b[0])));
 const labels=person?['Executante','Equipe no período']:['Recurso'];
 const unit=person?' h':' HH';
 return table([...labels,'Carga aprovada no recorte','Capacidade total no período','Carga do recorte / capacidade',''],ordered.map(([id,h])=>{
  const availability=resourceAvailability(id,filters().from,filters().to,person);
  const cap=availability?.hours;
  const name=person?[esc(personLabel(id)),esc(availability?.teams.map(standardName).join(' · ')||'—')]:[esc(standardName(id))];
  return [...name,fmt(h)+unit,cap==null?'Sem capacidade cadastrada':fmt(cap)+unit,cap?`<div class="story-util"><b class="${h>cap?'red':''}">${fmt(h/cap*100)}%</b><div class="story-util-track" aria-hidden="true"><i class="${h>cap?'is-over':''}" style="width:${Math.min(100,Math.max(0,h/cap*100))}%"></i></div></div>`:cap===0?'Sem jornada no período':'—',
   btn('Ver carga','resource-detail','list','',`data-id="${esc(id)}" data-kind="${person?'person':'team'}"
    aria-label="Ver carga de ${esc(person?personLabel(id):standardName(id))}"`)];
 }));
}
const resourceViews=[['team','Equipes'],['person','Executantes'],['box','Boxes']];
function resources(){
 const rows=filterRows(scopeRows());
 const baseline=data.baseline;
 const selected=filters().resourceView||'team';
 const controls=`<div class="layout-switch resource-switch" role="group" aria-label="Recurso a consultar">
  ${resourceViews.map(([key,label])=>`<button type="button" data-action="resource-view" data-id="${key}" aria-pressed="${key===selected}">${label}</button>`).join('')}</div>`;
 const byBox=new Map();
 for(const r of rows)if(r.box)for(const s of civilSlots(r.slots||[],filters().from,filters().to)){
  if(!byBox.has(r.box))byBox.set(r.box,new Map());
  const key=r.fleet+'|'+s.start, slots=byBox.get(r.box);
  slots.set(key,Math.max(slots.get(key)||0,s.minutes));
 }
 const boxes=table(['Box','Horas com tarefa alocada'],[...byBox].map(([key,slots])=>[
  esc(standardName(key)),fmt(sum([...slots.values()])/60)+' h'
 ]));
 const reservations=table(['Frota','Box','Entrada planejada','Liberação planejada'],(data.baseline?.plan.stays||[])
  .filter(x=>rows.some(r=>r.fleet===x.fleet&&r.box===x.box)&&dateKey(x.start)<=filters().to&&dateKey(x.end)>=filters().from)
  .map(x=>[esc(x.fleet),esc(standardName(x.box)),recordedDateTime(x.start),recordedDateTime(x.end)]));
 const view=(key,body)=>`<div class="stack resource-view${selected===key?'':' is-inactive'}">${body}</div>`;
 const result=simulation.result;
 const stale=result&&(simulation.parent!==(baseline?.id??null)||simulation.revision!==data.revision);
 const status=stale?'O último cenário usa uma referência ou cadastro anterior. Gere um novo cálculo.':
  result?(result.errors.length?'Impedimentos no cenário atual.':'Cálculo concluído sem impedimentos no cenário atual.'):
  ['running','cancelling'].includes(simulation.state)?simulationProgressLabel():
  simulation.state==='cancelled'?'O último cálculo foi cancelado.':
  simulation.state==='interrupted'?'O último cálculo foi interrompido.':'Nenhuma simulação concluída disponível.';
 const errors=result?.errors.length?table(['Frota e etapa','Impedimento'],result.errors.map(r=>[esc(r.fleet+' · '+activityTitle(r)),esc(r.reason)])):'';
 return filtersForm({range:true})+`<div class="stack">
  ${baseline?`<p class="notice">Planejamento aprovado · versão ${baseline.id}. Os filtros alteram a carga do recorte. A capacidade representa todo o recurso no período selecionado.</p>${controls}
  ${view('team',panel('Carga por equipe',resourceTable(rows)))}
  ${view('person',panel('Carga por executante',resourceTable(rows,true)))}
  ${view('box',panel('Uso programado dos boxes',boxes,'','Horas com tarefa alocada por frota e box.')+panel('Reservas contínuas de box principal',reservations))}`:
   panel('Carga programada','<p class="empty">Nenhum planejamento aprovado para consultar.</p>',canView('planning')?btn('Abrir planejamento','go-planning','arrow','secondary'):'')}
  <details class="panel resource-simulation"><summary>Impedimentos da última simulação</summary><p class="panel-copy" role="status">${esc(status)}</p>${errors}</details></div>`;
}
function resourceDetail(id,kind){
 const person=kind==='person';
 const rows=filterRows(scopeRows()).filter(r=>person?r.people?.includes(id):r.team===id)
  .map(row=>[row,approvedLoad(row)*(person?1:(row.people?.length||0))]).filter(([,hours])=>hours);
 const name=person?personLabel(id):standardName(id);
 const when=`<p class="panel-copy">${date(filters().from)} a ${date(filters().to)} · ${fmt(sum(rows.map(([,hours])=>hours)),2)} HH programadas</p>`;
 pageDetail('Carga de '+esc(name),when+table(['Frota','Atividade','Equipe','Carga no período'],
  rows.sort(([a],[b])=>compareFleetRows(a,b)).map(([row,hours])=>[
   esc(row.fleet),esc(activityTitle(row)),esc(teamLabel(row.team)),fmt(hours,2)+' HH'
  ]),'Nenhuma atividade alocada no recorte.'));
}
const financeMoney=value=>value==null?'Não informado':value.toLocaleString('pt-BR',{style:'currency',currency:'BRL'});
const financeHelp=()=>'<a href="/manual-geral.html#curva-s-financeira-e-orcamento" target="_blank" rel="noopener">Manual de custos e orçamento</a>';
// Custos e materiais (Administração): lançamentos de materiais e, para quem cadastra, o custo planejado e a importação da planilha.
const FINANCE_SECTIONS=[['lancamentos','Lançamentos'],['planejado','Orçamento de trabalho'],['importar','Importar planilha'],['conferir-os','O.S. para conferir']];
let financeSection='lancamentos';
// O cadastro de custos mora aqui quando a conta vê Custos e materiais e o Painel de custos; sem isso o Painel mantém os formulários.
const costsInFinance=()=>canView('finance')&&canView('costs')&&can('config');
const canReviewCostOrders=()=>!tvMode&&isAdmin()&&can('finance')&&canView('finance');
const financeSections=()=>FINANCE_SECTIONS.filter(([id])=>id==='lancamentos'||(id==='conferir-os'?canReviewCostOrders():costsInFinance()));
function financeTabs(section){
 const list=financeSections();
 return list.length>1?`<div class="lens-tabs finance-tabs no-print" role="group" aria-label="Seções de Custos e materiais">${list.map(([id,label])=>
  `<button type="button" data-action="finance-section" data-id="${id}" aria-pressed="${section===id}">${label}</button>`).join('')}</div>`:'';
}
function goFinanceCosts(section){
 const allowed=financeSections().some(([id])=>id===section);
 if(!allowed||!canView('finance'))return;
 financeSection=section;
 if(page()==='finance'){
  render();root.querySelector(`.finance-tabs [data-id="${section}"]`)?.focus({preventScroll:true});
 }else go('finance');
}
function openCostTrace(kind){
 const trace=document.querySelector('#financial-traceability');
 if(!trace)return;
 const section=trace.closest('details');
 if(section)section.open=true;
 trace.dispatchEvent(new CustomEvent('financial-trace-kind',{detail:kind}));
 trace.querySelector('summary')?.focus({preventScroll:true});
 trace.scrollIntoView({block:'start'});
}
function finance(){
 const section=financeSections().some(([id])=>id===financeSection)?financeSection:'lancamentos';
 if(section==='conferir-os')return financeTabs(section)+'<div id="finance-cost-order-review" aria-busy="true"></div>';
 if(section!=='lancamentos')return financeTabs(section)+(section==='planejado'?filtersForm({fleetOnly:true}):'')+'<div class="stack" id="finance-costs-root" aria-busy="true"><p class="empty">Carregando os custos…</p></div>';
 return financeTabs(section)+financeRecords();
}
function hydrateCostOrderReview(content){
 if(!canReviewCostOrders())return;
 const host=content.querySelector('#finance-cost-order-review');
 mountCostOrderReview(host,{api,authorized:canReviewCostOrders,confirm:dialogConfirm,stamp:dateTime,onChanged:()=>{
  costRead=null;costReadGeneration++;
  const current=root.querySelector('#finance-cost-order-review');
  if(current&&current!==host)current.dispatchEvent(new Event('cost-order-review-refresh'));
  if(page()==='costs'&&root.querySelector('#costs-root'))void hydrateCosts(root);
 }});
}
function financeActivity(activity,item=[...(data.tasks||[]),...(data.archived_tasks||[])].find(row=>row.id===activity)){
 return item?'Frota '+item.fleet+' · Etapa '+item.stage+(item.activity||item.sector?' · '+(item.activity||item.sector):''):activity;
}
function financeRecords(){
 const allRows=[...scopeRows(),...(data.archived_tasks||[]).map(rowOf)];
 const rows=new Map(filterRows(allRows).map(r=>[r.id,r]));
 const {financeCategory,financeSearch,financeStatus}=filters(), query=searchKey(financeSearch);
 const records=data.finance.filter(r=>rows.has(r.activity)&&inRange(dateKey(r.date))&&
  (!financeCategory||r.category===financeCategory)&&(!financeStatus||r.reconciliation?.disposition===financeStatus)&&[r.label,r.os].some(value=>searchKey(value).includes(query)))
  .sort((a,b)=>compareFleetRows(rows.get(a.activity),rows.get(b.activity))||a.date.localeCompare(b.date));
 const extra=select('Categoria','financeCategory',unique(data.finance.map(r=>r.category)),financeCategory,'Todas')+
  select('Conciliação','financeStatus',[['pending','A conciliar'],['additional','Adicional'],['duplicate','Já incluído'],['excluded','Fora do realizado']],financeStatus,'Todas')+
  input('Descrição ou O.S.','financeSearch',financeSearch,'search','maxlength="120"');
 const totals=new Map(), perStage=new Map();
 for(const r of records)if(r.amount!=null&&r.category!=='Material'){
  const key=monday(r.date)+'|'+r.category, stage=rows.get(r.activity).stage+'|'+r.category;
  totals.set(key,(totals.get(key)||0)+r.amount);
  perStage.set(stage,(perStage.get(stage)||0)+r.amount);
 }
 return filtersForm({range:true,extra,financeLayout:true,rows:allRows})+`<div class="stack">
  ${panel('Lançamentos',`<p class="panel-copy">O realizado da Curva S soma a importação aos lançamentos manuais conciliados como adicionais. Confira a situação de cada registro para evitar duplicidade.</p>`+table(['Atividade','Descrição','Categoria','Valor','Conciliação','Disponibilidade','O.S.','Data e hora',''],
   records.map(r=>[esc(financeActivity(r.activity,rows.get(r.activity))),esc(r.label),esc(r.category),financeMoney(r.amount),financeReconciliationStatus(r),esc(r.stock||'Não informado'),
    esc(r.os),recordedDateTime(r.date),btn(r.reconciliation?'Conciliar / detalhes':'Detalhes','finance-detail','list','secondary',`data-id="${r.id}"`)])))}
  <details class="panel financial-detail"><summary>Totais dos lançamentos</summary><p class="panel-copy">Inclui os valores lançados neste recorte, exceto os registros classificados como Material. Consulte o realizado conciliado na Curva S financeira.</p>
   <details><summary>Por semana</summary>${table(['Semana de','Categoria','Valor lançado'],[...totals].map(([k,v])=>[date(k.split('|')[0]),esc(k.split('|')[1]),financeMoney(v)]))}</details>
   <details><summary>Por etapa</summary>${table(['Etapa','Categoria','Valor lançado'],[...perStage].map(([k,v])=>[esc(k.split('|')[0]),esc(k.split('|')[1]),financeMoney(v)]))}</details>
  </details></div>`;
}
function financeReconciliationStatus(entry){
 const row=entry.reconciliation;
 if(!row)return entry.category==='Realizado'?chip('Revisar valor e vínculo','amber'):'—';
 const tone={pending:'amber',additional:'blue',duplicate:'muted',excluded:'muted'}[row.disposition]||'amber';
 return chip(row.status,tone)+(row.stale?'<small>Importação ou vínculo alterado: revisar</small>':'');
}
function financeDetail(id){
 const entry=data.finance.find(item=>item.id===id);
 if(!entry)return;
 const fields=[['Atividade',financeActivity(entry.activity)],['Identificador da atividade',entry.activity],['Categoria',entry.category],['Valor',financeMoney(entry.amount)],
  ['Disponibilidade',entry.stock||'Não informado'],['Ordem de serviço',entry.os||'A definir'],['Data e hora',recordedDateTime(entry.date)]];
 const row=entry.reconciliation,editable=Boolean(row&&can('finance'));
 let detail=`<dl class="details">${fields.map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>`;
 if(row){
  detail+=`<h3>Conciliação do realizado</h3><p>${financeReconciliationStatus(entry)}</p>
   <p class="panel-copy">Marque como adicional apenas o gasto que ainda não está no arquivo importado. Uma nova importação desta frota e O.S. exige nova conferência dos valores adicionais e duplicados.</p>
   ${!row.valid_order?'<p class="notice">A O.S. do lançamento não coincide com a atividade atual. Regularize o vínculo antes de adicioná-lo ao realizado.</p>':''}
   ${row.reviewed_at?`<p class="panel-copy">Última decisão de ${esc(userName(row.reviewer))} em ${esc(dateTime(row.reviewed_at))}.</p>`:''}
   ${canView('costs')?'<div data-finance-comparison aria-live="polite"><p>Consultando a importação da frota e O.S.…</p></div>':''}`;
  if(editable)detail+=`<div class="fields">${select('Tratamento no painel','disposition',[
   ['pending','Manter a conciliar'],['additional','Adicionar ao realizado: fora da importação'],
   ['duplicate','Já incluído no arquivo importado'],['excluded','Excluir do realizado consolidado']],row.disposition)}
   <label class="span">Justificativa<textarea name="reason" required minlength="5" maxlength="500" rows="3">${esc(row.reason)}</textarea></label></div>`;
  else if(row.reason)detail+=`<p>${esc(row.reason)}</p>`;
 }
 pageDetail(esc(entry.label),detail,editable?'Salvar conciliação':'',editable?async obj=>{
  await api('finance',{action:'reconcile',finance_id:entry.id,version:row.version,source_token:row.source_token,
   database_id:data.database_id,disposition:obj.disposition,reason:obj.reason});
  costRead=null;
  await showCommitted({close:()=>dialog.close(),refresh:load,notify:note,message:'Conciliação salva.'});
 }:undefined);
 const comparison=dialog.querySelector('[data-finance-comparison]');
 if(comparison)void financeImportedComparison(entry,comparison);
}
async function financeImportedComparison(entry,host){
 try{
  const payload=await costData();
  if(!host.isConnected)return;
  const fleet=entry.reconciliation.fleet;
  const orderKey=os=>String(os||'').toUpperCase().replace(/[^0-9A-Z]/g,'').replace(/^0+(?=\d+$)/,'');
  const os=orderKey(entry.os||entry.reconciliation.os);
  const lines=(payload.lines||[]).filter(line=>fleet===line[0]&&os===orderKey(line[1])&&line[9]!=='manual');
  host.innerHTML='<p class="panel-copy">Candidatos da importação para a mesma frota e O.S. Compare com o lançamento manual acima.</p>'+
   table(['Origem','Data','Descrição','Valor'],lines.map(line=>[line[9]==='balance'?'Saldo observado':'Linha importada',
    esc(line[8]||'Sem data'),esc(line[4]||line[3]||'Sem descrição'),financeMoney(line[6])]),'Nenhuma linha importada nesta frota e O.S.');
 }catch{
  if(!host.isConnected)return;
  host.innerHTML='<p class="notice">A comparação com a importação está indisponível.</p><button type="button" class="secondary">Consultar novamente</button>';
  host.querySelector('button').onclick=()=>void financeImportedComparison(entry,host);
 }
}
/* ===== Painel de custos ===== */
const COST_TTL=60000;
let costRead=null, costComparison=null, costDraft=null, costBudgetSaving=false;
let costReadGeneration=0;
function budgetDraft(){
 const key=JSON.stringify([data.database_id,data.user]);
 if(costDraft?.key!==key)costDraft={key,values:new Map(),search:'',page:0};
 return costDraft;
}
async function costData(force=false){
 if(!force&&costRead&&costRead.snapshot===data.snapshot&&Date.now()-costRead.at<COST_TTL)return costRead.payload;
 const generation=costReadGeneration,snapshot=data.snapshot;
 const payload=await api('costs');
 if(generation===costReadGeneration&&snapshot===data?.snapshot)costRead={at:Date.now(),snapshot,payload};
 return payload;
}
const signedMoney=value=>(value>0.004?'+':value<-0.004?'−':'')+formatMoney(Math.abs(value));
const plainMoney=value=>new Intl.NumberFormat('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2}).format(value);
// Frotas que a tela considera: as do PCM (com ou sem atividade) que passam por Grupo, Classe e Pesquisa.
function costFleets(all=false){
 const selected=all?{}:tvMode?tvFilter:filters(), query=searchKey(selected.search);
 return new Map(equipmentCatalog().filter(row=>['group','class'].every(key=>!selected[key]||row[key]===selected[key])&&(!selected.fleet||row.fleet===selected.fleet)&&matchesSearch(row,query))
  .map(row=>[row.fleet,{equipment:row.equipment||'',class:row.class||'',group:row.group||''}]));
}
const COST_SELECTION=['group','class','fleet','search'];
function clearCostSelection(){
 const selected=filters('costs');
 for(const name of COST_SELECTION)delete selected[name];
 render();
 root.querySelector('#filters [name="group"]')?.focus();
}
function openCostPhysical(){
 if(page()!=='costs'||!canView('curve'))return;
 const selected=filters('costs'), physical=filters('curve');
 for(const name of [...COST_SELECTION,'curveMode'])physical[name]=selected[name]||'';
 // A comparison starts with the cost selection, even after visiting the curve via other shortcuts.
 for(const name of ['sector','team','status','physicalDate'])delete physical[name];
 go('curve');
}
function costFilters(){
 const rows=equipmentCatalog(),selected=filters();
 const group=select('Grupo','group',unique(rows.map(row=>row.group)),selected.group,'Todos');
 const mode=select('Visualização','curveMode',[['daily','Diária acumulada'],['weekly','Semanal acumulada'],['weekly-flow','Semanal por período']],selected.curveMode||'daily');
 const extra=[
  select('Classe','class',unique(rows.map(row=>row.class)),selected.class,'Todas'),
  select('Frota','fleet',fleetOptions(rows.map(row=>row.fleet)),selected.fleet,'Todas'),
  input('Pesquisar frota','search',selected.search,'search','maxlength="120" placeholder="Frota ou equipamento"')
 ].join('');
 const active=['class','fleet','search'].filter(name=>selected[name]).length;
 return `<form class="filters cost-overview-filters" id="filters">
  <div class="cost-filter-main">${group}${mode}</div>
  <details id="cost-filter-extra"${selected.costFiltersOpen?' open':''}><summary>Mais filtros${active?' ('+active+')':''}</summary>
    <div class="cost-filter-fields">${extra}</div>
  </details>${btn('Limpar','clear')}<p class="notice" role="alert"></p>
 </form>`;
}
document.addEventListener('click',event=>{
 const summary=event.target.closest?.('#cost-filter-extra > summary');
 if(summary&&!event.defaultPrevented)filters('costs').costFiltersOpen=!summary.parentElement.open;
});
function costsPage(){
 const placeholder='<div class="stack cost-dashboard" id="costs-root" aria-busy="true"><p class="empty">Carregando os custos…</p></div>';
 if(tvMode)return tvSection('costs',placeholder,'tv-summary-single tv-financial-curve');
 return costFilters()+placeholder;
}
async function hydrateCosts(content){
 const id=++chartRequest, host=content.querySelector('#costs-root');
 try{
  const payload=await costData();
  if(id!==chartRequest||!host.isConnected)return;
  paintCosts(host,payload);
 }catch(error){
  if(id!==chartRequest||!host.isConnected)return;
  host.removeAttribute('aria-busy');
  host.innerHTML='<section class="panel" role="alert"><p class="notice">'+esc(error.message)+'</p><div class="actions">'+btn('Tentar de novo','reload-data','restore','secondary')+'</div></section>';
 }
}
async function refreshCosts(){
 const host=document.querySelector('#costs-root')||document.querySelector('#finance-costs-root');
 if(!host)return;
 const top=window.scrollY;
 const payload=await costData(true);
 if(!host.isConnected)return;
 (host.id==='costs-root'?paintCosts:paintFinanceCosts)(host,payload);
 window.scrollTo(0,top);
}
async function hydrateFinanceCosts(content){
 const id=++chartRequest, host=content.querySelector('#finance-costs-root');
 try{
  const payload=await costData();
  if(id!==chartRequest||!host.isConnected)return;
  paintFinanceCosts(host,payload);
 }catch(error){
  if(id!==chartRequest||!host.isConnected)return;
  host.removeAttribute('aria-busy');
  host.innerHTML='<section class="panel" role="alert"><p class="notice">'+esc(error.message)+'</p><div class="actions">'+btn('Tentar de novo','reload-data','restore','secondary')+'</div></section>';
 }
}
// Quanto do cadastro de custos já está feito, para quem abre Custos e materiais saber o que falta.
function financeCostStatus(payload){
 const fleets=[...costFleets(financeSection==='importar').keys()];
 const planned=fleets.filter(fleet=>Object.hasOwn(payload.plan||{},fleet)).length;
 const draft=fleets.filter(fleet=>Object.hasOwn(payload.draft_plan||{},fleet)).length;
 const reference=payload.financial_baseline,last=payload.imported;
 const items=[
  ['Orçamento de trabalho salvo',fmt(draft,0)+' de '+fmt(fleets.length,0)+' equipamentos',draft?'green':'amber'],
  ['Referência financeira aprovada',reference?fmt(planned,0)+' equipamentos · versão '+reference.id+' · '+dateTime(reference.stamp):'Aguardando aprovação',reference?'green':'amber'],
  ['Custos realizados',payload.lines.length?fmt(payload.lines.length,0)+' linhas importadas':'Nenhuma planilha importada',payload.lines.length?'green':'amber']];
 if(payload.unmatched.length)items.push(['Códigos sem frota',fmt(payload.unmatched.length,0)+' na planilha','amber']);
 return `<div class="cost-status-row" role="status">${items.map(([label,value,tone])=>`<span class="cost-status-item ${tone}"><small>${esc(label)}</small><b>${esc(value)}</b></span>`).join('')}
  ${last?`<span class="cost-status-item"><small>Última importação</small><b>${esc(dateTime(last.stamp))}</b></span>`:''}
  ${canView('costs')?btn('Ver no Painel de custos','go-costs','cost','secondary no-print'):''}</div>`;
}
function paintFinanceCosts(host,payload){
 host.removeAttribute('aria-busy');
 const planned=financeSection==='planejado';
 host.innerHTML=financeCostStatus(payload)+(planned?costPlanPanel(payload,true,true):costUploadPanel(payload))+routineCostSummary(payload);
 paintBudgetDraft(host.querySelector('#cost-plan-form'),payload);
}
function costTopItems(view){
 return rankBars(view.topItems.map(item=>({label:item.label,sub:[item.code,item.system].filter(Boolean).join(' · '),value:item.total,
  note:item.fleets>1?item.fleets+' equipamentos':''})),{empty:'Nenhum item com custo no recorte.'});
}
const costCompareRows=()=>costComparison?costComparison.fleets.filter(row=>row.hasPlan).map(row=>({
 ...row,share:row.planned>0?row.real/row.planned*100:null,status:costStatus(row.real,row.planned)
})).sort((a,b)=>(b.share??0)-(a.share??0)||b.real-a.real).slice(0,12):[];
function showCostCompare(mode){
 filters().costCompare=mode;
 const body=document.querySelector('#cost-compare-body');
 if(body)body.innerHTML=compareBars(costCompareRows(),{mode,empty:'Informe o custo planejado dos equipamentos para compará-lo com o realizado.'});
 document.querySelectorAll('[data-action="cost-compare"]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.id===mode)));
}
function gotoCostSection(id){
 const target=document.getElementById(id);
 if(!target)return;
 if(target.tagName==='DETAILS'){target.open=true;filters().costPlanOpen=true;}
 target.querySelector(id==='cost-plan-details'?'#cost-plan-search':'[name="workbook"]')?.focus({preventScroll:true});
 target.scrollIntoView({behavior:reduceMotion.matches?'auto':'smooth',block:'start'});
}
const costWindowText=window=>window?date(window[0])+(window[1]!==window[0]?' a '+date(window[1]):'')+'<small>'+esc(WINDOW_SOURCES[window[2]]||'')+'</small>':'—';
function costCurveMetrics(snapshot,scope,hasDatedCosts){
 if(scope==='total')return hasDatedCosts?`<span class="plot-real"><i aria-hidden="true"></i>Realizado total até o corte <b>${formatMoney(snapshot.real)}</b></span>`:'';
 const percent=snapshot.deviationPercent==null?'':` <small>(${snapshot.deviationPercent>0?'+':''}${fmt(snapshot.deviationPercent,1)}%)</small>`;
 return `<span class="plot-planned"><i aria-hidden="true"></i>Planejado até o corte <b>${formatMoney(snapshot.planned)}</b></span>
  <span class="plot-real"><i aria-hidden="true"></i>Realizado comparável <b>${formatMoney(snapshot.comparableReal)}</b></span>
  <span class="cost-overview-deviation">Desvio <b${snapshot.deviation>0?' class="red"':''}>${signedMoney(snapshot.deviation)}</b>${percent}</span>`;
}
function financialSourceNote(snapshot,payload){
 const base=payload.balance_mode?'Saldos observados nas datas de coleta e lançamentos conciliados. O primeiro valor é o saldo inicial.':
  'Realizado pelas datas dos lançamentos vinculados e conciliados.';
 return `<div class="financial-context"><span>${esc(base)}</span><span>Realizado total datado ${formatMoney(snapshot.real)} · Importado ${formatMoney(snapshot.imported)} · Manual conciliado ${formatMoney(snapshot.manual)}</span></div>`+
  (snapshot.hasReference?`<p class="panel-copy">Orçamento aprovado de ${formatMoney(snapshot.budget)}. Saldo de ${formatMoney(snapshot.remaining)} após custos datados e sem data das frotas orçadas.</p>
  <p class="panel-copy">O desvio compara apenas frotas com orçamento aprovado. Custo abaixo do previsto pode acompanhar atraso de execução.</p>`:'')+
  (snapshot.undated?'<p class="panel-copy">Custos vinculados sem data entram no total financeiro e ficam fora da Curva S.</p>':'');
}
function costExceptions(snapshot){
 const review=canReviewCostOrders()&&canView('costs');
 const entries=[
  snapshot.unplannedReal&&`<span><b>${formatMoney(snapshot.unplannedReal)}</b> datados sem referência financeira</span>`+
   btn('Ver custos sem referência','cost-trace','','secondary no-print','data-id="unplanned"'),
  snapshot.pendingCount&&`<span><b>${formatMoney(snapshot.pending)}</b> em ${pluralize(snapshot.pendingCount,'lançamento manual a conciliar','lançamentos manuais a conciliar')}</span>`+
   (canView('finance')?btn('Conferir lançamentos a conciliar','cost-pending','','secondary no-print'):''),
  snapshot.undated&&`<span><b>${formatMoney(snapshot.undated)}</b> vinculados sem data</span>`+
   btn('Ver custos sem data','cost-trace','','secondary no-print','data-id="undated"'),
  review?'<span data-cost-review-count aria-live="polite"></span>'+btn('Conferir O.S.','finance-section','','secondary no-print','data-id="conferir-os"'):''
 ].filter(Boolean);
 return entries.length?`<section class="cost-exceptions" aria-label="Exceções de custos">${chip('Exceções','amber')}
  <ul>${entries.map(item=>`<li>${item}</li>`).join('')}</ul></section>`:'';
}
async function paintCostReviewCount(host,fleets){
 const status=host.querySelector('[data-cost-review-count]');
 if(!status)return;
 status.textContent='Consultando O.S. pendentes…';
 try{
  const {items}=await api('cost-order-review');
  if(!status.isConnected)return;
  const count=items.filter(item=>item.status==='pending'&&fleets.has(item.fleet)).length;
  status.textContent=count?pluralize(count,'O.S. pendente no recorte','O.S. pendentes no recorte'):'Nenhuma O.S. pendente no recorte';
 }catch{
  if(status.isConnected)status.textContent='Abra a conferência para consultar as O.S.';
 }
}
function financialGroups(snapshot){
 const rows=snapshot.groups.filter(g=>g.hasPlan||g.real).map(g=>({...g,totalReal:g.real,real:g.comparableReal,fleet:g.label,equipment:g.unplannedReal?formatMoney(g.unplannedReal)+' sem referência':'',planned:g.hasPlan?g.planned:null}));
 const values=table(['Grupo','Planejado até o corte','Realizado comparável','Sem referência','Realizado total','Desvio R$','Desvio %'],rows.map(g=>[esc(g.label),g.hasPlan?formatMoney(g.planned):'—',g.hasPlan?formatMoney(g.comparableReal):'—',formatMoney(g.unplannedReal),formatMoney(g.totalReal),g.deviation==null?'—':signedMoney(g.deviation),g.share==null?'—':((g.share-100)>0?'+':'')+fmt(g.share-100,1)+'%']));
 return pcmBlock('cost-groups-detail',panel('Desvio por grupo',compareBars(rows.filter(g=>g.hasPlan),{mode:'money',empty:'Sem referência financeira neste recorte.'})+
  `<details><summary>Ver valores em tabela</summary>${values}</details>`,'','Planejado e desvio usam o mesmo escopo orçado.'));
}

function costTable(view,snapshot){
 const facts=new Map(view.rows.map(row=>[row.fleet,row]));
 const rows=snapshot.fleets.filter(row=>row.hasPlan||row.real||facts.has(row.fleet));
 return panel('Detalhamento por equipamento',table(['Equipamento','Orçamento aprovado','Planejado até o corte','Realizado datado','Desvio até o corte','Período observado'],rows.map(row=>[
  '<strong>'+esc(row.fleet)+'</strong>'+(row.equipment?'<small>'+esc(row.equipment)+'</small>':''),
  row.hasPlan?formatMoney(row.budget):'—',row.hasPlan?formatMoney(row.planned):'—',
  formatMoney(row.real)+(facts.get(row.fleet)?.unallocatedLines?'<small>'+formatMoney(facts.get(row.fleet).estimated)+' sem apropriação na curva</small>':''),
  row.deviation==null?'—':'<span class="'+(row.deviation>0?'red':'green')+'">'+signedMoney(row.deviation)+'</span><small>'+percentText(row.deviationPercent)+'</small>',
  costWindowText(facts.get(row.fleet)?.window)]),'Nenhum equipamento com custo ou planejado no recorte.'),'',
  'Desvio até '+date(snapshot.cut)+' = realizado datado − planejado no mesmo corte, nas frotas com orçamento aprovado.');
}
function costQuality(view,payload){
 const {totals}=view, items=[];
 if(payload.lines.length){
  items.push(totals.unallocatedLines?'<p><strong>'+formatMoney(totals.estimated)+'</strong> do realizado em '+
   pluralize(totals.unallocatedLines,'linha','linhas')+' não possui data de lançamento. Esses valores estão no total vinculado, mas não na curva.</p>':
   (payload.balance_mode?'<p>O realizado observado usa datas de coleta, não datas contábeis. O primeiro valor é saldo inicial; a ausência de uma O.S. não zera seu saldo.</p>':'<p>O realizado temporal utiliza as datas dos lançamentos.</p>'));
  if(totals.withoutPlan)items.push('<p>'+pluralize(totals.withoutPlan,'equipamento com custo sem referência aprovada','equipamentos com custo sem referência aprovada')+
   '. O custo datado entra no realizado total. A comparação orçamentária usa as frotas com referência aprovada.</p>');
 }
 if(payload.legacy_alias_orders)items.push('<p>'+pluralize(payload.legacy_alias_orders,'O.S. com grafias em lotes anteriores','O.S. com grafias em lotes anteriores')+
  '. O total usa o lote mais recente de cada par código e O.S.</p>');
 if(payload.unmatched?.length){
  items.push('<h3>Lançamentos sem vínculo confirmado com a reforma</h3><p class="panel-copy">Fora dos indicadores de custos da reforma. Confira a associação no cadastro da frota e da O.S. ou corrija a planilha.</p>'+
   btn('Conferir '+pluralize(payload.unmatched.length,'vínculo pendente','vínculos pendentes'),'cost-unmatched','list','secondary','data-id="0"'));
 }
 return items.length?panel('Qualidade dos dados',items.join('')):'';
}
function showUnmatchedCosts(index=0){
 const items=costRead?.payload?.unmatched||[],size=25;
 const pages=Math.max(1,Math.ceil(items.length/size));
 const current=Math.max(0,Math.min(Number(index)||0,pages-1));
 const rows=items.slice(current*size,(current+1)*size).map(item=>[
  esc(item.code),fmt(item.lines,0),formatMoney(item.total),esc(item.reasons?.join(' · ')||'Frota ou O.S. sem correspondência'),
  item.fleet&&canView('actions')?btn('Conferir frota','fleet-drawer','list','secondary',`data-id="${esc(item.fleet)}"`):
   canView('settings')?'<a href="#settings">Consultar cadastros</a>':'Consulte quem administra os cadastros'
 ]);
 pageDetail('Vínculos de custos pendentes',table(['Frota ou código / O.S.','Linhas','Valor','Motivo','Conferência'],rows)+
  `<div class="actions">${current?btn('Anterior','cost-unmatched','','secondary',`data-id="${current-1}"`):''}<span>Página ${current+1} de ${pages}</span>${current+1<pages?btn('Próxima','cost-unmatched','','secondary',`data-id="${current+1}"`):''}${btn('Atualizar vínculos','cost-unmatched-refresh','restore','secondary',`data-id="${current}"`)}</div>`);
}
function costPlanPanel(payload,open,fixed=false){
 const head=`<div><h2>Orçamento de trabalho por equipamento</h2>
  <p class="panel-copy">A referência financeira usa apenas orçamentos aprovados. Digite 0 para registrar orçamento zero. Para retirar um valor, deixe o campo vazio. ${financeHelp()}</p></div>`;
 const draft=budgetDraft();
 const body=`<form id="cost-plan-form" class="cost-plan-form"><div class="cost-plan-tools">
  <label>Localizar equipamento<input type="search" id="cost-plan-search" autocomplete="off" maxlength="120" placeholder="Frota ou equipamento" value="${esc(draft.search)}"></label>
  <button class="primary" type="submit">${icon('save')}<span>Salvar orçamento de trabalho</span></button>
  ${isAdmin()&&can('finance')&&can('approve')?'<button type="button" class="btn secondary" data-financial-approve>Aprovar referência financeira</button>':''}</div>
  <details class="financial-detail" data-budget-review><summary>Alterações do orçamento</summary><div data-budget-changes></div></details>
  <p class="notice" role="alert"></p><div class="cost-plan-fields">${budgetFields(payload)}</div></form>`;
 return fixed?`<section class="panel cost-admin" id="cost-plan-details"><div class="panel-head">${head}</div>${body}</section>`:
  `<details class="panel cost-admin" id="cost-plan-details" ${open?'open':''}><summary class="panel-head">${head}</summary>${body}</details>`;
}
function budgetFields(payload){
 const draft=budgetDraft(),query=searchKey(draft.search),size=24;
 const entries=[...costFleets()].filter(([fleet,info])=>!query||searchKey(fleet+' '+info.equipment).includes(query)).sort(([a],[b])=>compareFleets(a,b));
 const pages=Math.max(1,Math.ceil(entries.length/size));
 draft.page=Math.min(draft.page,pages-1);
 const rows=entries.slice(draft.page*size,(draft.page+1)*size);
 draft.visible=new Set(rows.map(([fleet])=>fleet));
 const fields=rows.map(([fleet,info])=>{
  const before=payload.draft_plan?.[fleet]??null;
  const value=draft.values.get(fleet)?.input??(before==null?'':plainMoney(before));
  return `<label data-cost-fleet><span>${esc(fleet)}</span>${info.equipment?'<small>'+esc(info.equipment)+'</small>':''}
   <input name="plan:${esc(fleet)}" inputmode="decimal" autocomplete="off" placeholder="Sem valor" value="${esc(value)}" data-was="${before??''}" aria-label="Orçamento de trabalho de ${esc(fleet)} em reais"></label>`;
 }).join('');
 const pageButton=(label,offset,disabled)=>`<button type="button" class="secondary" data-budget-page="${offset}"${disabled?' disabled':''}>${label}</button>`;
 return (fields||'<p class="empty">Nenhum equipamento no recorte.</p>')+
  (pages>1?`<div class="actions"><span>Página ${draft.page+1} de ${pages}</span>${pageButton('Anterior',-1,!draft.page)}${pageButton('Próxima',1,draft.page+1>=pages)}</div>`:'');
}
function paintBudgetDraft(form,payload=costRead?.payload){
 if(!form||!payload)return;
 const draft=budgetDraft(),diff=[...draft.values],saved=payload.draft_plan||{};
 const hidden=diff.filter(([fleet])=>!draft.visible.has(fleet)).length;
 const changed=diff.some(([fleet,item])=>(saved[fleet]??null)!==item.before);
 form.querySelector('[data-budget-review] summary').textContent=pluralize(diff.length,'alteração pendente','alterações pendentes')+(hidden?' · '+hidden+' fora da página ou do filtro':'');
 form.querySelector('[data-budget-changes]').innerHTML=diff.length?table(['Frota','Valor de origem','Valor salvo agora','Seu rascunho'],diff.map(([fleet,item])=>[
  esc(fleet),item.before==null?'Sem valor':formatMoney(item.before),saved[fleet]==null?'Sem valor':formatMoney(saved[fleet]),esc(item.input||'Remover valor')
 ]))+'<div class="actions"><button type="button" class="secondary" data-budget-action="discard">Descartar rascunho</button>'+
  (changed?'<button type="button" class="secondary" data-budget-action="rebase">Revisar valores salvos</button>':'')+'</div>':'<p class="panel-copy">As alterações permanecem disponíveis ao trocar de aba ou filtro.</p>';
 form.querySelector('[type="submit"]').disabled=costBudgetSaving||!diff.length;
}
function redrawBudget(form){
 if(!costRead?.payload||!form)return;
 form.querySelector('.cost-plan-fields').innerHTML=budgetFields(costRead.payload);
 paintBudgetDraft(form);
}
// Do Painel de custos, os botões levam ao cadastro em Custos e materiais; sem acesso a essa tela, rolam até os formulários do próprio painel.
function costBudgetButton(label){
 return costsInFinance()?btn(label,'finance-section','edit','secondary','data-id="planejado"'):
  btn(label,'cost-goto','edit','secondary','data-id="cost-plan-details"');
}
function costImportButton(){
 return costsInFinance()?btn('Importar planilha','finance-section','upload','secondary','data-id="importar"'):
  btn('Importar planilha','cost-goto','upload','secondary','data-id="cost-import-panel"');
}
const costAdminButtons=()=>costImportButton()+costBudgetButton('Editar orçamento de trabalho');
function costUploadPanel(payload){
 const last=payload.imported, admin=data.role==='administrador';
 return `<div class="cost-admin" id="cost-import-panel">${panel('Importar custos realizados',`
  <form id="cost-upload" class="excel-form">
   <label>Arquivo Excel<input type="file" name="workbook" accept=".xlsm,.xlsx" aria-describedby="cost-help" required></label>
   <label>Modo de importação<select name="cost_mode" aria-describedby="cost-mode-help"><option value="auto">Automático (por ID, quando disponível)</option><option value="snapshot">Retrato completo por frota/O.S.</option></select></label><button class="primary" type="submit">${icon('search')}<span>Analisar planilha</span></button>
   <button class="secondary" type="submit" value="saved_link" formnovalidate>Analisar link cadastrado</button>
  </form>
  <p id="cost-help" class="panel-copy">Base de saldos: Código(EQP/AGD/C.CUSTO), O.S. e Total Geral (R$). A data da coleta é registrada automaticamente; não exige data nem ID de lançamento. Arquivos detalhados continuam aceitos; atualização incremental exige ID estável. Limite: 12 MB.</p>
  <dl id="cost-mode-help" class="details"><div><dt>Automático</dt><dd>Com IDs estáveis, atualiza as linhas informadas. Exemplo: corrigir o valor do lançamento 42 preserva os demais IDs. Em uma base de saldos, registra a coleta e preserva os saldos ausentes.</dd></div>
  <div><dt>Retrato completo</dt><dd>Substitui as linhas dos pares frota/O.S. informados. Exemplo: envie todas as peças da frota 101 e da O.S. 458 para substituir esse conjunto.</dd></div></dl>
  <p>${btn('Baixar modelo de planilha','cost-template','download','secondary')} ${financeHelp()}</p>
  ${last?`<p class="cost-import-meta">Última importação: ${esc(dateTime(last.stamp))} por ${esc(userName(last.author))}${last.lines!=null?' · '+fmt(last.lines,0)+' linhas':''}${last.total!=null?' · '+formatMoney(last.total):''}.</p>`:''}
  <p class="panel-copy" id="cost-status" role="status"></p><p class="notice" id="cost-error" role="alert"></p>
  <div class="excel-results" id="cost-results"></div>
  ${admin&&payload.lines.length+payload.unmatched.length?`<div class="cost-actions-row">${btn('Excluir custos importados','cost-clear','trash','secondary')}</div>`:''}
  ${admin&&canView('settings')?'<a href="#settings/fonte-custos">Cadastrar ou alterar o link de custos</a>':''}`)}</div>`;
}
async function downloadCostTemplate(){
 const {xlsx}=await import('./xlsx-writer.js');
 const file=xlsx([{name:'Lançamentos',rows:[['Código do equipamento','O.S.','Total Geral (R$)','Data do lançamento','ID do lançamento','Descrição do item']]}]);
 const url=URL.createObjectURL(file),link=document.createElement('a');
 link.href=url;link.download='PCM-modelo-importacao-custos.xlsx';link.click();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function paintTvCosts(host,payload,fleets,snapshot){
 resizeTvCostChart?.disconnect();resizeTvCostChart=null;
 const title='Curva S financeira';
 const curve=financialCurve(payload,fleets,{scope:snapshot.hasReference?'comparable':'total',planRows:plan()});
 const hasReal=Object.keys(curve.real).length>0;
 const hasCurve=hasReal||Object.keys(curve.planned).length>0;
 const summary=budgetComparison(snapshot,snapshot.hasReference);
 const percent=summary.deviationPercent==null?'':` <small>(${summary.deviationPercent>0?'+':''}${fmt(summary.deviationPercent,1)}%)</small>`;
 const metrics=`<span class="plot-planned">${summary.planned===null?'':'<i aria-hidden="true"></i>'}Planejado total
   ${summary.planned===null?'<small>Sem orçamento aprovado</small>':`<b>${formatMoney(summary.planned)}</b>`}</span>
  <span class="plot-real"><i aria-hidden="true"></i>${snapshot.hasReference?'Realizado no escopo orçado':'Realizado total'}
   <b>${formatMoney(summary.realized)}</b></span>
  <span class="cost-overview-deviation">Desvio <b${summary.deviation>0?' class="red"':''}>${summary.deviation===null?'—':signedMoney(summary.deviation)}</b>${percent}</span>`;
 const layout=tvLayout();
 const reports=(layout?.showCostGroups!==false?tvCostGroups(snapshot):'')+
  (layout?.showCostEquipment!==false?tvCostEquipment(snapshot):'');
 host.classList.add('cost-tv-dashboard');
 host.tabIndex=0;
 host.setAttribute('role','region');
 host.setAttribute('aria-label','Painel de custos');
 host.innerHTML=`<section class="panel cost-tv-curve"><header class="cost-tv-curve-head">
   <h2>${title}</h2><p>Período geral</p></header>
  <div class="cost-curve-metrics cost-tv-curve-metrics">${metrics}</div>
  ${hasCurve?'<div id="cost-curve"></div>':'<p class="empty">Sem custos datados no recorte.</p>'}</section>
  ${reports?`<div class="cost-tv-reports">${reports}</div>`:''}`;
 const plot=host.querySelector('#cost-curve');
 if(!plot)return;
 let plottedSize='';
 resizePhysicalChart=()=>{
  if(!plot.isConnected||!plot.clientWidth||!plot.clientHeight)return;
  const size=plot.clientWidth+'x'+plot.clientHeight;
  if(size===plottedSize)return;
  plottedSize=size;
  mountPhysicalChart(plot,curve,{today:snapshot.cut,mode:'weekly',television:true,money:true,
   completePlan:curve.comparable,title,chartHeight:Math.max(110,plot.clientHeight)});
 };
 resizeTvCostChart=new ResizeObserver(resizePhysicalChart);
 resizeTvCostChart.observe(plot);
 resizePhysicalChart();
}
function routineCostSummary(payload){
 if(!payload.routine_costs)return '';
 const rows=Object.entries(payload.routine_costs).map(([kind,r])=>[routineTag(kind),fmt(r.with_cost,0)+'/'+fmt(r.orders,0),formatMoney(r.planned_cents/100),formatMoney(r.actual_cents/100)]);
 return `<details class="panel financial-detail" id="routine-cost-summary"><summary>Custos de manutenção de rotina · todas as ordens autorizadas</summary>
  <p class="panel-copy">Valores manuais das ordens de rotina. Os filtros deste painel se aplicam à reforma.</p>
  ${table(['Modalidade','Ordens com valor','Previsto','Realizado'],rows)}</details>`;
}
// Fonte automática da planilha de peças e serviços (OneDrive), só Administrador.
function mountCostSource(host){
 const target=host?.querySelector('[data-source-host=costs]');
 if(target&&isAdmin())void import('/data-source-ui.js').then(m=>m.mountDataSource(target,{api,dataset:'costs',manualReview:true,localCopy:accessInfo.environment==='homologacao',onReview:()=>costsInFinance()?goFinanceCosts('importar'):go('costs')}));
}
function financialReferencePanel(payload,fleets){
 const ref=payload.financial_baseline;
 const orders=new Map();
 for(const line of payload.lines||[]){if(!fleets.has(line[0]))continue;const key=JSON.stringify([line[0],line[1]]),o=orders.get(key)||{fleet:line[0],os:line[1],total:0,lines:[]};o.total+=line[6];o.lines.push(line);orders.set(key,o);}
 const stages=(payload.stages||[]).filter(s=>fleets.has(s.fleet));
 const stageTable=table(['Frota','Etapa','Orçamento','Realizado diretamente vinculado'],stages.map(s=>[esc(s.fleet),esc(s.id),formatMoney(s.planned),s.real==null?'Sem apropriação direta':formatMoney(s.real)]),'Sem referência financeira aprovada.');
 const unassigned=Object.entries(payload.stage_unassigned||{}).filter(([f])=>fleets.has(f)).reduce((n,[,v])=>n+v,0);
 const orderRows=[...orders.values()].sort((a,b)=>b.total-a.total).slice(0,10).map(o=>`<details class="cost-order-detail"><summary>${esc(o.fleet)} · O.S. ${esc(o.os)} — ${formatMoney(o.total)}</summary>${table(['Data de referência','Item','Valor'],o.lines.map(l=>[esc(l[8]||'Sem data'),esc(l[4]||l[3]),formatMoney(l[6])]))}</details>`).join('');
 const balanceRows=(payload.balance_history||[]).filter(h=>fleets.has(h.fleet)).sort((a,b)=>Number(b.missing)-Number(a.missing));
 const balancePanel=balanceRows.length?`<details class="panel"><summary class="panel-head">Histórico de saldos por O.S. (${balanceRows.length})</summary>${balanceRows.map(h=>`<details class="cost-order-detail"><summary>${esc(h.fleet)} · O.S. ${esc(h.os)} — ${formatMoney(h.values.at(-1)[1])}${h.missing?' · Ausente na última coleta (saldo mantido)':''}</summary>${table(['Coleta','Saldo observado','Variação','Vínculo desta coleta'],h.values.map(([stamp,value],i)=>{const link=h.links?.[i];const attribution=link?.shared_routine?'Compartilhada com rotina':link?.stages?.length?link.stages.join(' · '):'Sem apropriação';return [esc(dateTime(stamp)),formatMoney(value),i?signedMoney(value-h.values[i-1][1]):'Saldo inicial',esc(attribution)+(link?.origin==='reconstruido_na_migracao'?' · reconstruído na migração':link?.origin==='legado_sem_vinculo_comprovado'?' · sem evidência suficiente no acervo legado':'')];}))}</details>`).join('')}</details>`:'';
 return balancePanel+panel('Referência financeira aprovada',`<p class="panel-copy">${ref?'Versão '+esc(String(ref.id))+' · '+(ref.physical_id==null?'Escopo financeiro independente':'Baseline física de origem '+esc(String(ref.physical_id)))+' · '+esc(String(ref.method||'').replaceAll('_',' ')):'A curva usa o orçamento de trabalho depois que a referência financeira é aprovada.'}</p>${ref?.stamp?`<p class="panel-copy">Aprovada em ${esc(dateTime(ref.stamp))}.</p>`:''}${ref?.reason?`<p class="panel-copy">${esc(ref.reason)}</p>`:''}${ref?.window?`<p class="panel-copy">Período de apropriação de ${esc(date(ref.window.start))} a ${esc(date(ref.window.end))}.</p>`:''}`)+`<details class="panel"><summary class="panel-head">Orçamento e apropriação por etapa</summary>${stageTable}<p class="panel-copy">${formatMoney(unassigned)} em O.S. compartilhadas, sem rateio por etapa.</p></details><details class="panel"><summary class="panel-head">Top 10 O.S. por custo</summary>${orderRows||'<p class="empty">Sem lançamentos vinculados.</p>'}</details>`;
}
function costCurvePanel(snapshot){
 return `<section class="panel cost-curve-panel"><header class="cost-curve-head">
  <div><h2>Curva S financeira</h2><p class="panel-copy">Corte em ${date(snapshot.cut)}</p></div>
  <div id="cost-curve-controls"></div></header>
  <div id="cost-curve-metrics" class="cost-curve-metrics" aria-live="polite"></div><div id="cost-curve"></div>
  <footer class="cost-curve-footer">
  <p class="panel-copy chart-note" id="cost-curve-note" role="status"></p>
  <div class="actions no-print">${canView('curve')?btn('Conferir avanço físico','cost-physical','trend','secondary'):''}${financeHelp()}</div>
  </footer></section>`;
}
function paintCosts(host,payload){
 host.removeAttribute('aria-busy');
 const fleets=costFleets();
 const snapshot=financialSnapshot(payload,fleets);
 if(tvMode)return paintTvCosts(host,payload,fleets,snapshot);
 const view=summarize(payload,fleets), editable=can('config');
 costComparison=snapshot;
 const hasData=payload.lines.length>0||payload.unmatched.length>0||payload.source_summary?.pending_count>0||Object.keys(payload.plan||{}).length>0||Object.keys(payload.draft_plan||{}).length>0;
 const planOpen=filters().costPlanOpen??!Object.keys(payload.plan||{}).length;
 const overview=costCurvePanel(snapshot)+costOverview(snapshot,filters().costOverviewExpanded)+costExceptions(snapshot);
 const adminForms=editable&&!costsInFinance()?costPlanPanel(payload,planOpen)+costUploadPanel(payload):'';
 if(!hasData){
  host.innerHTML=overview+(editable?'<div class="actions">'+costImportButton()+'</div>':'')+adminForms+routineCostSummary(payload);
  paintBudgetDraft(host.querySelector('#cost-plan-form'),payload);
  paintCostCurve(host,payload,fleets,snapshot);
  void paintCostReviewCount(host,fleets);
  return;
 }
 const hasDetail=payload.lines.some(l=>l[9]!=='balance');
 const comparable=costCompareRows(), compareMode=filters().costCompare||'percent';
 const compareToggle='<div class="cost-toggle" role="group" aria-label="Escala do gráfico">'+[['percent','% do planejado'],['money','Valores em R$']].map(([id,label])=>
  `<button type="button" data-action="cost-compare" data-id="${id}" aria-pressed="${compareMode===id}">${label}</button>`).join('')+'</div>';
 const tools=editable?`<div class="cost-toolbar"><p class="cost-import-meta">${payload.imported?'Última importação: '+esc(dateTime(payload.imported.stamp))+' por '+esc(userName(payload.imported.author))+'.':'Nenhuma planilha importada ainda.'}</p>
  <div class="actions">${costAdminButtons()}</div></div>`:'';
 host.innerHTML=overview+
  `<details class="panel financial-detail" id="cost-other-details"><summary>Detalhes dos custos</summary>${tools}
   <div id="financial-traceability"></div><div class="cost-grid">${financialGroups(snapshot)}
   ${hasDetail?panel('Itens com maior custo',`<div id="cost-top-items">${costTopItems(view)}</div>`):''}
   ${panel('Planejado × realizado',`<div id="cost-compare-body">${compareBars(comparable,{mode:compareMode,empty:'Informe o custo planejado dos equipamentos para compará-lo com o realizado.'})}</div>`,comparable.length?compareToggle:'',
    comparable.length?'Os 12 equipamentos mais próximos ou acima do planejado até o corte. O traço azul da escala percentual marca 100%.':'')}
   ${hasDetail?panel('Pareto dos sistemas mais caros','<div id="cost-pareto"></div>','','Somente custos detalhados com sistema.'):''}
   ${costQuality(view,payload)}</div></details>`+
  `<details class="panel financial-detail"><summary>Detalhamento financeiro e referência aprovada</summary>${financialSourceNote(snapshot,payload)+financialReferencePanel(payload,fleets)+costTable(view,snapshot)}</details>`+adminForms+routineCostSummary(payload);
 mountFinancialTraceability(host.querySelector('#financial-traceability'),payload,fleets,{cut:snapshot.cut,selection:filters().financialTrace??={}});
 paintBudgetDraft(host.querySelector('#cost-plan-form'),payload);
 paintCostCurve(host,payload,fleets,snapshot);
 void paintCostReviewCount(host,fleets);
 const pareto=host.querySelector('#cost-pareto');
 if(pareto)pareto.innerHTML=paretoChart(view.pareto,Math.max(280,pareto.clientWidth||520));
}
function paintCostCurveControls(controls,payload,fleets,snapshot,scope){
 if(snapshot.hasReference){
  if(!controls.firstElementChild)controls.innerHTML=`<div class="scope-switch" role="group" aria-label="Escopo financeiro do gráfico">
   <button type="button" class="btn secondary" data-action="cost-curve-scope" data-id="comparable" aria-controls="cost-curve">Escopo com orçamento</button>
   <button type="button" class="btn secondary" data-action="cost-curve-scope" data-id="total" aria-controls="cost-curve">Realizado total</button></div>`;
  for(const button of controls.querySelectorAll('[data-action="cost-curve-scope"]'))button.setAttribute('aria-pressed',String(button.dataset.id===scope));
  return;
 }
 const hasSelection=COST_SELECTION.some(key=>filters('costs')[key]);
 const hasDraft=[...fleets.keys()].some(fleet=>Object.hasOwn(payload.draft_plan||{},fleet));
 const permission=can('config');
 const guide=!fleets.size?'Nenhuma frota corresponde aos filtros.':payload.financial_baseline?'As frotas deste recorte estão sem orçamento aprovado.':
  hasDraft?'O orçamento de trabalho aguarda aprovação da referência financeira.':
  permission?'Cadastre os valores do orçamento de trabalho para aprovação.':'Solicite à administração a aprovação da referência financeira.';
 const clear=hasSelection?btn('Limpar filtros dos custos','cost-clear-selection','clear','secondary'):'';
 const budget=permission&&fleets.size?costBudgetButton('Abrir orçamento de trabalho'):'';
 controls.innerHTML=`<p class="panel-copy"><strong>Escopo com orçamento indisponível.</strong> ${guide}</p>
  ${clear||budget?`<div class="actions no-print">${clear}${budget}</div>`:''}`;
}
function paintCostCurve(host,payload,fleets,snapshot){
 const curveScope=!snapshot.hasReference||filters().costCurveScope==='total'?'total':'comparable';
 const curve=financialCurve(payload,fleets,{scope:curveScope,planRows:plan()}),curveHost=host.querySelector('#cost-curve'),curveNote=host.querySelector('#cost-curve-note');
 const hasDatedCosts=Object.keys(curve.real).length>0;
 host.querySelector('#cost-curve-metrics').innerHTML=costCurveMetrics(snapshot,curveScope,hasDatedCosts);
 paintCostCurveControls(host.querySelector('#cost-curve-controls'),payload,fleets,snapshot,curveScope);
 resizePhysicalChart=null;
 if(hasDatedCosts||Object.keys(curve.planned).length){
  let width=0;
  const mode=filters().curveMode||'daily';
  resizePhysicalChart=()=>{
   if(!curveHost.isConnected||!curveHost.clientWidth||curveHost.clientWidth===width)return;
   width=curveHost.clientWidth;
   mountPhysicalChart(curveHost,curve,{today:snapshot.cut,mode,money:true,completePlan:curve.comparable,chartHeight:width<560?232:238,
    comparisonUnavailable:snapshot.hasReference?'Desvio indisponível no realizado total':'Sem referência financeira aprovada',
    title:curveScope==='comparable'?'Curva S financeira · escopo orçado':'Curva financeira · realizado total'});
   curveHost.querySelector('.plot-today-label').textContent='Corte';
  };
  resizePhysicalChart();
  curveNote.textContent='Período exibido de '+date(curve.horizon.from)+' a '+date(curve.horizon.to)+'.'+
   (payload.balance_mode?' Valores nas datas de coleta de saldo.':'')+
   (curveScope==='total'&&snapshot.hasReference?' Selecione Escopo com orçamento para consultar o planejado.':'');
 }else{
  const notice=!fleets.size?'Selecione outro grupo, classe ou frota para consultar a curva.':
   payload.lines.some(line=>fleets.has(line[0])&&!line[8])?'Há custos sem data de lançamento. Eles aparecem no detalhamento e ficam fora da curva.':
   'Sem custos realizados com data até '+date(snapshot.cut)+' neste recorte.';
  curveHost.innerHTML='<p class="empty">'+esc(notice)+'</p>';
  curveNote.textContent=snapshot.hasReference&&curveScope==='total'?'Selecione Escopo com orçamento para consultar o planejado.':'';
 }
}
function changeCostCurveScope(id){
 const host=document.querySelector('#costs-root');
 if(!host||!costRead?.payload||!costComparison||!['total','comparable'].includes(id)||(id==='comparable'&&!costComparison.hasReference))return;
 filters().costCurveScope=id;
 paintCostCurve(host,costRead.payload,costFleets(),costComparison);
}
function openPendingFinance(){
 const payload=costRead?.payload,current=filters(),fleets=costFleets();
 const pending=(payload?.source_summary?.records||[]).filter(row=>row.disposition==='pending'&&fleets.has(row.fleet)&&row.day&&row.day<=payload?.today);
 const target=filters('finance');
 Object.assign(target,{group:current.group,class:current.class,fleet:current.fleet,search:current.search,
  sector:'',financeSearch:'',financeCategory:'',financeStatus:'pending',to:payload?.today||data.today});
 target.from=pending.map(row=>row.day).sort()[0]||target.to;
 goFinanceCosts('lancamentos');
}
root.addEventListener('click',async event=>{
 const button=event.target.closest('[data-financial-approve]');if(!button)return;
 button.disabled=true;
 try{
  const payload=await costData(true);
  if(budgetDraft().values.size){note('Salve as alterações do orçamento antes de aprovar.');return;}
  openFinancialApproval(payload,{modal,root:()=>dialog.querySelector('#modal-form'),onConfirm:async command=>{
   await api('cost-plan',command);
   await showCommitted({close:()=>dialog.close(),refresh:refreshCosts,notify:note,message:'Referência financeira aprovada e preservada no histórico.'});
  }});
 }catch(error){note(error.message);}finally{button.disabled=false;}
});
async function saveCostPlan(form){
 if(costBudgetSaving)return;
 const notice=form.querySelector('.notice');
 notice.textContent='';
 const draft=budgetDraft(),items=[...draft.values],values=Object.create(null),expected=Object.create(null);
 if(!items.length){note('Nenhum valor foi alterado.');return;}
 for(const [fleet,item] of items){
  const value=parseMoney(item.input);
  if((!Number.isFinite(value)&&value!==null)||value>1_000_000_000){
   const field=form.elements.namedItem('plan:'+fleet);
   field?.setAttribute('aria-invalid','true');field?.focus();
   form.querySelector('[data-budget-review]').open=true;
   notice.textContent='Confira o orçamento da frota '+fleet+'. Use um valor entre zero e um bilhão, por exemplo 12.500,50.';
   return;
  }
  values[fleet]=value;expected[fleet]=item.before;
 }
 const hidden=items.filter(([fleet])=>!draft.visible.has(fleet)).length;
 const removals=items.filter(([fleet])=>values[fleet]===null);
 costBudgetSaving=true;paintBudgetDraft(form);
 try{
  if((hidden||removals.length)&&!await dialogConfirm(
   pluralize(items.length,'alteração será salva','alterações serão salvas')+(hidden?'. '+hidden+' fora da página ou do filtro':'')+
   (removals.length?'. Retirar o valor registrado em '+removals.map(([fleet])=>fleet).join(', ')+'. A referência aprovada permanece vigente.':''),
   'Confirmar alterações do orçamento'))return;
  const result=await api('cost-plan',{values,expected_values:expected,database_id:data.database_id});
  for(const [fleet,item] of items){
   const current=draft.values.get(fleet);
   if(!current||current.input===item.input)draft.values.delete(fleet);
   else draft.values.set(fleet,{before:values[fleet],input:current.input});
   const field=form.elements.namedItem('plan:'+fleet);
   if(field)field.dataset.was=values[fleet]??'';
  }
  if(costRead?.payload){const plan=costRead.payload.draft_plan||={};for(const [fleet,value] of Object.entries(values)){if(value===null)delete plan[fleet];else plan[fleet]=value;}}
  await showCommitted({refresh:refreshCosts,notify:note,message:pluralize(result.saved,'valor do orçamento salvo.','valores do orçamento salvos.')});
 }catch(error){
  notice.textContent=error.status?error.message:'A confirmação do servidor não chegou. Confira o orçamento salvo antes de reenviar.';
  if(error.status===409||!error.status){
   const button=document.createElement('button');button.type='button';button.className='secondary';button.textContent='Consultar valores salvos';
   button.onclick=async()=>{try{await refreshCosts();document.querySelector('[data-budget-review]')?.setAttribute('open','');}catch{note('Os valores salvos ainda estão indisponíveis. Tente consultar novamente.');}};
   notice.append(' ',button);
  }
 }finally{costBudgetSaving=false;paintBudgetDraft(document.querySelector('#cost-plan-form'));}
}
async function analyseCosts(form,file,fromLink=false){
 const status=document.querySelector('#cost-status'), error=document.querySelector('#cost-error'), results=document.querySelector('#cost-results');
 error.textContent='';status.textContent='';results.replaceChildren();
 if(!fromLink&&(!file?.size||!/\.(xlsm|xlsx)$/i.test(file.name))){error.textContent='Selecione um arquivo Excel válido no formato .xlsm ou .xlsx.';return;}
 if(!fromLink&&file.size>12*1024*1024){error.textContent='O arquivo excede o limite de 12 MB.';return;}
 const mode=form.elements.cost_mode?.value||'auto';
 const workbookBody=fromLink?JSON.stringify({source:'saved_link'}):file;
 const headers={'Content-Type':fromLink?'application/json':'application/octet-stream','X-Cost-Mode':mode};
 const sourceName=fromLink?'do link cadastrado':esc(file.name);
 const controls=[...form.elements];
 controls.forEach(control=>control.disabled=true);
 form.setAttribute('aria-busy','true');
 status.textContent='Analisando a planilha…';
 try{
  const response=await fetch('/api/cost-preview',{method:'POST',headers,body:workbookBody});
  const result=await response.json().catch(()=>null);
  if(!response.ok||!result)throw new Error(result?.error||'Não foi possível analisar a planilha.');
  const review=result.costs;
  results.innerHTML=importSummary(review)+`<button id="cost-import" type="button" class="primary">${icon('upload')}<span>Importar custos</span></button>`;
  status.textContent='Prévia concluída. Nada foi gravado ainda.';
  results.querySelector('#cost-import').addEventListener('click',()=>{
   modal('Confirmar importação de custos',`<p>Gravar <strong>${fmt(review.lines,0)}</strong> linhas da planilha <strong>${sourceName}</strong>?</p>
    <p>${review.mode==='balance'?'Saldo acumulado; valores ausentes permanecem e o histórico é preservado.':review.mode==='incremental'?'Atualização por ID estável de lançamento.':'Retrato completo de cada par frota/O.S. Confirme que a planilha contém todos os lançamentos dos pares informados.'} ${fmt(review.replaced_lines,0)} linha(s) anterior(es) serão arquivadas. Total da base: <strong>${formatMoney(review.total_after)}</strong>.</p>`,'Importar custos',async()=>{
     const upload=await fetch('/api/cost-import',{method:'POST',headers:{...headers,'X-Cost-Review':review.review},body:workbookBody});
     const done=await upload.json().catch(()=>null);
     if(!upload.ok||!done){
      if(upload.status===409)results.querySelector('#cost-import')?.remove();
      throw new Error(done?.error||'Não foi possível concluir a importação.');
     }
     await showCommitted({close:()=>{dialog.close();form.reset();results.replaceChildren();},refresh:refreshCosts,notify:note,message:'Custos importados com sucesso.'});
    });
  });
 }catch(failure){
  status.textContent='';
  error.textContent=failure instanceof TypeError?'Não foi possível enviar o arquivo. Confira a conexão.':failure.message;
 }finally{
  form.removeAttribute('aria-busy');
  controls.forEach(control=>control.disabled=false);
 }
}
function reviewCostClear(){
 confirmBox('Excluir custos importados','<p>Os saldos correntes serão retirados de todas as frotas e a curva observada será reiniciada na próxima importação. Os registros anteriores permanecem no histórico interno de auditoria. O orçamento aprovado não é alterado.</p><p><strong>Esta ação não pode ser desfeita.</strong> Para recuperar a série ativa anterior, use um backup anterior à exclusão; uma nova importação inicia outro saldo inicial.</p>','Excluir custos',async()=>{
  const result=await api('cost-clear',{confirmed:true});
  await showCommitted({close:()=>dialog.close(),refresh:refreshCosts,notify:note,message:fmt(result.removed,0)+' linhas de custo excluídas.'});
 });
}
// Alterações não salvas (12.6): barra fixa enquanto houver formulário editado na tela, aviso ao trocar de tela ou fechar a aba.
// Só telas de trabalho: formulários de entrada, filtros e o login nunca contam como "alteração não salva".
const savingForm=form=>!['cost-plan-form','layout-form'].includes(form.id)&&!/(search|filter)/i.test(form.id||'')&&!!form.querySelector('[data-action$="-save"],button.primary,[type=submit].primary');
const unsavedForms=()=>data&&root?[...root.querySelectorAll('#shell main form')].filter(form=>editedForms.has(form)&&form.isConnected&&!form.closest('.login')&&savingForm(form)):[];
function paintUnsaved(){
 let bar=document.querySelector('#unsaved-bar');
 const forms=unsavedForms();
 if(!forms.length){bar?.remove();return;}
 if(!bar){bar=document.createElement('div');bar.id='unsaved-bar';bar.className='unsaved-bar no-print';bar.setAttribute('role','status');document.body.append(bar);}
 bar.innerHTML=`${icon('info')}<span>${forms.length===1?'Há alterações não salvas nesta tela.':forms.length+' formulários com alterações não salvas.'}</span>`+
  `<button type="button" class="secondary" data-unsaved="show">Mostrar</button><button type="button" class="secondary" data-unsaved="discard">Descartar</button>`;
}
document.addEventListener('click',event=>{
 const choice=event.target.closest('[data-unsaved]')?.dataset.unsaved;
 if(choice==='show'){const form=unsavedForms()[0];form?.scrollIntoView({block:'center'});form?.querySelector('input,select,textarea')?.focus({preventScroll:true});return;}
 if(choice==='discard'){for(const form of unsavedForms())editedForms.delete(form);paintUnsaved();render();return;}
 const link=event.target.closest('a[href^="#"]');
 if(link&&unsavedForms().length&&!confirm('Há alterações não salvas nesta tela. Sair sem salvar?')){event.preventDefault();event.stopPropagation();return;}
 if(link)queueMicrotask(()=>{for(const form of unsavedForms())editedForms.delete(form);paintUnsaved();});
},true);
addEventListener('beforeunload',event=>{if(unsavedForms().length||costDraft?.values.size||layoutDraft||plantEditorDirty()){event.preventDefault();event.returnValue='';}});
// Menus ⋯ das linhas: fecham ao escolher uma ação, ao clicar fora ou com Esc.
document.addEventListener('click',event=>{
 for(const menu of document.querySelectorAll('details.row-menu[open],details.account-menu[open]'))
  if(!menu.contains(event.target)||event.target.closest('.row-menu-list button,.account-menu-list button'))menu.open=false;
});
document.addEventListener('keydown',event=>{if(event.key==='Escape')for(const menu of document.querySelectorAll('details.row-menu[open],details.account-menu[open]'))menu.open=false;});
// Aviso de Caps Lock nos campos de senha das telas de acesso (12.6).
for(const type of ['keydown','keyup'])document.addEventListener(type,event=>{
 const field=event.target;
 if(!field?.dataset?.caps||typeof event.getModifierState!=='function')return;
 const warning=field.closest('.login-field')?.querySelector('.caps-warning');
 if(warning)warning.hidden=!event.getModifierState('CapsLock');
});
root.addEventListener('input',event=>{
 const field=event.target;
 if(field.form?.id!=='cost-plan-form')return;
 const draft=budgetDraft();
 if(field.id==='cost-plan-search'){draft.search=field.value;draft.page=0;redrawBudget(field.form);return;}
 if(!field.name.startsWith('plan:'))return;
 const fleet=field.name.slice(5),stored=draft.values.get(fleet),before=stored?stored.before:field.dataset.was===''?null:Number(field.dataset.was);
 if(parseMoney(field.value)===before)draft.values.delete(fleet);
 else draft.values.set(fleet,{before,input:field.value});
 field.removeAttribute('aria-invalid');paintBudgetDraft(field.form);
});
root.addEventListener('click',async event=>{
 const field=event.target.closest('[data-budget-page],[data-budget-action]');
 if(!field||costBudgetSaving)return;
 const form=field.closest('form'),draft=budgetDraft();
 if(field.dataset.budgetPage){draft.page+=Number(field.dataset.budgetPage);redrawBudget(form);form.querySelector('.cost-plan-fields input')?.focus();return;}
 if(field.dataset.budgetAction==='discard'){
  if(!await dialogConfirm('Descartar os valores digitados no orçamento de trabalho?','Descartar rascunho'))return;
  draft.values.clear();
 }else{
  if(!await dialogConfirm('Usar os valores salvos agora como ponto de partida e manter os valores que você digitou? Confira a lista antes de salvar.','Revisar o orçamento'))return;
  for(const [fleet,item] of draft.values){
   const before=costRead?.payload.draft_plan?.[fleet]??null;
   if(before===parseMoney(item.input))draft.values.delete(fleet);
   else draft.values.set(fleet,{before,input:item.input});
  }
 }
 redrawBudget(form);
});
root.addEventListener('keydown',event=>{if(event.key==='Enter'&&event.target.id==='cost-plan-search')event.preventDefault();});
document.addEventListener('toggle',event=>{
 if(event.target.id==='cost-plan-details')filters('costs').costPlanOpen=event.target.open;
},true);
const catalogPartLabels={
 fleets:'Frotas',class_rules:'Janelas e prioridade por classe',structure:'Estrutura de manutenção',
 teams:'Equipes',people:'Executantes',boxes:'Boxes',holidays:'Feriados bloqueantes',
 activities:'Atividades do escopo',absences:'Ausências',loans:'Cessões antigas'
};
const importParts=['fleets','class_rules','structure','teams','people','boxes','holidays'];
const retirementParts=['fleets','activities','structure','class_rules','teams','people','boxes','absences','holidays','loans'];
const chosenCatalogParts=form=>new FormData(form).getAll('sections');

function catalogPartPicker(title,parts,checked=false){
 return `<fieldset class="catalog-part-picker">
  <legend>${esc(title)}</legend>
  <div class="catalog-part-actions">${btn('Marcar todas','catalog-parts-all','','secondary')}
   ${btn('Desmarcar todas','catalog-parts-none','','secondary')}</div>
  <div class="catalog-part-grid">${parts.map(part=>`<label class="check">
   <input type="checkbox" name="sections" value="${part}" ${checked?'checked':''}>
   ${esc(catalogPartLabels[part])}</label>`).join('')}</div>
 </fieldset>`;
}
function clearExcelReview(){
 document.querySelector('#excel-results')?.replaceChildren();
 for(const id of ['excel-status','excel-error']){
  const label=document.getElementById(id);
  if(label)label.textContent='';
 }
}
root.addEventListener('change',event=>{
 if(event.target.form?.id==='excel-preview')clearExcelReview();
});
function toggleCatalogParts(form,checked){
 if(!form)return;
 for(const field of form.querySelectorAll('input[name="sections"]'))field.checked=checked;
 if(form.id==='excel-preview')clearExcelReview();
 if(form.id==='catalog-retirement')form.querySelector('.notice').textContent='';
}
function excelPreviewPanel(){
 return panel('Atualizar cadastros por Excel',`
  <form id="excel-preview" class="excel-form">
   <label>Arquivo Excel<input type="file" name="workbook" accept=".xlsm,.xlsx" aria-describedby="excel-help" required></label>
   ${catalogPartPicker('Partes a importar',importParts,true)}
   <button class="primary" type="submit">${icon('search')}<span>Analisar seleção</span></button>
  </form>
  <p id="excel-help" class="panel-copy">Selecione um arquivo .xlsm ou .xlsx de até 12 MB e marque as partes a carregar. Para importar só executantes, as equipes habituais precisam estar cadastradas.</p>
  <p><a class="file-link" href="/catalogo-cadastros.xlsx" download>${icon('download')}<span>Baixar modelo de cadastros</span></a></p>
  <p class="panel-copy" id="excel-status" role="status"></p>
  <p class="notice" id="excel-error" role="alert"></p>
  <div class="excel-results" id="excel-results"></div>`);
}
function excelValue(value){
 return esc(typeof value==='number'?fmt(value,2):value);
}
function excelPreviewResult({catalog}){
 if(catalog.error)return '<p class="notice">'+esc(catalog.error)+'</p>';
 const rows=catalog.totals.map(row=>[esc(row.label),excelValue(row.created),excelValue(row.updated),excelValue(row.removed||0),excelValue(row.unchanged)]);
 const changes=catalog.totals.some(row=>row.created||row.updated||row.removed);
 return '<p class="panel-copy">Prévia das partes selecionadas. Os registros ausentes da planilha são preservados.</p>'+
  table(['Cadastro','Novos','Atualizados','Retirados','Iguais'],rows)+
  (changes?'<button id="excel-import" type="button" class="primary">'+icon('upload')+'<span>Importar cadastros</span></button>':
   '<p class="panel-copy">Todos os cadastros desta planilha já estão atualizados.</p>');
}
function configPackagePanel(){
 return panel('Transferir configuração',`<p class="panel-copy">Leve a planta, os boxes, os cadastros, a estrutura, o escopo e as preferências da oficina para outra instalação PCM. A importação sincroniza o destino com o arquivo, inclusive as retiradas indicadas na revisão.</p>
  <a class="file-link" href="/api/config-package" download>${icon('download')}<span>Exportar configuração atual</span></a>
  <form id="config-package-form" class="excel-form"><label>Pacote de configuração PCM<input type="file" name="package" accept=".json,application/json" required></label>
  <button class="secondary" type="submit">Analisar pacote</button><p class="notice" role="alert"></p></form>`);
}
async function reviewConfigPackage(form){
 const file=form.elements.package.files[0];
 if(!file||file.size>31*1024*1024)throw new Error('Selecione um pacote PCM de até 31 MiB.');
 const contents=await file.text();
 try{JSON.parse(contents);}catch{throw new Error('Arquivo JSON inválido. Selecione o pacote exportado pelo PCM.');}
 // Keep the exported numeric representation when validating the package checksum.
 const transfer=async options=>jsonResponse(await fetch('/api/config-package',{method:'POST',
  headers:{'Content-Type':'application/json'},body:JSON.stringify(options).slice(0,-1)+',"package":'+contents+'}'}));
 const result=await transfer({action:'review'});
 const labels={organization:'Organização',season:'Safra',accent:'Cor',attention:'Alerta de prazo',calendar:'Calendário',shift_catalog:'Turnos cadastrados',
 resources:'Recursos e ausências',equipment:'Equipamentos',class_rules:'Janelas',fleet_sequence:'Sequência',group_sequences:'Prioridade por grupo',
 layout:'Layout',plant:'Planta da oficina',office_looks:'Ícones e modelos 3D',group_owners:'Responsáveis por grupo',
 sector_owners:'Responsáveis por setor',team_owners:'Responsáveis por equipe',targets:'Metas'};
 const rows=Object.entries(result.stats).map(([key,c])=>[esc(key),c.added,c.updated,c.removed]);
 const summary=table(['Cadastro','Incluir','Atualizar','Retirar'],rows)+
  (result.fields.length?'<p>Configurações alteradas · '+result.fields.map(k=>esc(labels[k]||k)).join(', ')+'.</p>':'');
 if(!result.changed){modal('Configuração já sincronizada',summary,'');return;}
 confirmBox('Revisar importação da configuração',summary+'<p>Ao confirmar, o PCM fará uma cópia do banco e aplicará as alterações nesta instalação.</p>',
  'Aplicar configuração',async()=>{
   const saved=await transfer({action:'apply',review:result.review,confirmed:true});
   dialog.close();await load();await restoreScenario();
   note(saved.backup?'Configuração importada. Cópia em backups/'+saved.backup:'Configuração já sincronizada.');
  });
}
function catalogResetPanel(){
 return panel('Retirada de cadastros',`<form id="catalog-retirement">
   ${catalogPartPicker('Partes a retirar',retirementParts)}
   <button type="submit" class="secondary">${icon('list')} Revisar retirada</button>
   <p class="notice" role="alert"></p></form>`,
  btn('Retirar todos os cadastros','catalog-reset','trash','secondary'),
  'Confira as quantidades e os vínculos antes de retirar cadastros ativos.');
}
function dataMaintenancePanel(){
 return panel('Manutenção da base',
  '<div id="data-maintenance-content" aria-live="polite"><p class="empty">Consulte os arquivos desta instalação para ver o espaço ocupado.</p></div>',
  btn('Ver armazenamento','data-maintenance-load','list','secondary'),
  'Revise backups e logs antigos desta instalação. A limpeza remove só os arquivos que você selecionar.');
}
function storageSize(bytes){
 if(bytes<1024)return fmt(bytes,0)+' B';
 if(bytes<1024**2)return fmt(bytes/1024,1)+' KiB';
 if(bytes<1024**3)return fmt(bytes/1024**2,1)+' MiB';
 return fmt(bytes/1024**3,2)+' GiB';
}
const maintenanceAreaLabels={database:'Banco em uso',backups:'Backups',logs:'Logs',other:'Outros arquivos em dados'};
function maintenanceRows(entries,selection=false){
 return entries.map(item=>[
  ...(selection?[item.protected?'':`<input type="checkbox" name="file" value="${esc(item.id)}" aria-label="Selecionar ${esc(item.name)}">`]:[]),
  esc(item.name),esc(maintenanceAreaLabels[item.area]),esc(officeDateTime(item.modified)),storageSize(item.size),
  ...(selection?[esc(item.protected||'Disponível para retirada')]:[])
 ]);
}
async function showDataMaintenance(message=''){
 const container=document.getElementById('data-maintenance-content');
 if(!container)return;
 const {areas,entries}=await api('data-maintenance');
 const total=Object.values(areas).reduce((sum,value)=>sum+value,0);
 container.innerHTML=`<dl class="maintenance-storage">
  ${[['Total medido',total],...Object.entries(areas).map(([area,size])=>[maintenanceAreaLabels[area],size])]
   .map(([label,size])=>`<div><dt>${esc(label)}</dt><dd>${storageSize(size)}</dd></div>`).join('')}</dl>
  <p class="panel-copy">Medição dos arquivos diretamente em dados, backups e logs. Cópias de outras instalações ficam fora desta tela.</p>
  <form id="data-maintenance-form">
  ${table(['Selecionar','Arquivo','Pasta','Modificado em','Tamanho','Situação'],maintenanceRows(entries,true),
   'Nenhum backup ou log encontrado nesta instalação.')}
  <p class="notice" role="alert"></p>
  ${entries.some(item=>!item.protected)?'<div class="actions"><button type="submit" class="secondary">Revisar arquivos selecionados</button></div>':''}
  </form>${message?'<p class="panel-copy" role="status">'+esc(message)+'</p>':''}`;
}
async function reviewDataMaintenance(form){
 const ids=new FormData(form).getAll('file');
 if(!ids.length)throw new Error('Selecione pelo menos um arquivo para revisar.');
 const {files,size,review}=await api('data-maintenance',{action:'review',ids});
 confirmBox('Retirar arquivos selecionados',
  `<p>Serão excluídos permanentemente ${files.length} arquivo(s), liberando ${storageSize(size)}.</p>`+
  table(['Arquivo','Pasta','Modificado em','Tamanho'],maintenanceRows(files)),
  'Excluir arquivos',async()=>{
   const result=await api('data-maintenance',{action:'clean',ids,review,confirmed:true});
   dialog.close();
   const failed=result.failed.map(item=>item.name);
   await showDataMaintenance(`${result.removed.length} arquivo(s) retirado(s). Espaço liberado de ${storageSize(result.size)}.`+
    (failed.length?' Arquivos alterados ou indisponíveis: '+failed.join(', ')+'.':''));
  });
}
async function reviewCatalogReset(sections=null){
 if(sections&&!sections.length)throw new Error('Marque pelo menos uma parte para retirar.');
 const selection=sections?{sections}:{};
 const status=await api('catalog-reset',{action:'preview',...selection});
 const rows=Object.entries(status.counts).map(([key,count])=>[esc(catalogPartLabels[key]),fmt(count,0)]);
 const state=status.reason?'<p class="notice">'+esc(status.reason)+'</p>':
  '<p>Uma cópia do banco será gravada na pasta <strong>backups</strong>.</p>'+
  (sections?((status.counts.fleets||status.counts.activities)?'<p>As frotas e atividades selecionadas serão arquivadas e poderão ser restauradas em Cadastros.</p>':'')+
   (status.updated_windows?'<p>'+fmt(status.updated_windows,0)+' atividade(s) terão as janelas ou a prioridade herdada atualizadas no cadastro.</p>':'')+
   (status.baseline?'<p>O plano aprovado vigente permanece disponível.</p>':''):
   '<p>Cenários salvos serão retirados da área de trabalho.</p>'+
   (status.baseline?'<p>A versão '+status.baseline+' do planejamento ficará disponível no histórico.</p>':''))+
  input('Digite RETIRAR CADASTROS','confirmation','','text','required pattern="RETIRAR CADASTROS" autocomplete="off"');
 modal(sections?'Retirar partes selecionadas':'Retirar todos os cadastros',
  table(['Cadastro','Quantidade'],rows)+state,status.reason?'':'Confirmar retirada',async obj=>{
  const result=await api('catalog-reset',{revision:status.revision,confirmation:obj.confirmation,...selection});
  scopeSelection=null;
  pageFilters.delete('planning');pageFilters.delete('summary');pageFilters.delete('week');pageFilters.delete('office');
  dialog.close();await load();await restoreScenario();
  note('Cadastros retirados. Cópia salva em '+result.backup+'.');
 });
}
function namesPanel(){
 return panel('Padronização geral de nomes','<p class="panel-copy">Deixa em um único padrão os nomes de colaboradores, equipes (oficinas), setores, grupos de equipamentos, classes, tipos de recurso, equipamentos, sistemas, atividades e boxes: caixa (Caldeiraria, não CALDEIRARIA), espaços e acentos das palavras conhecidas (Hidráulica, Máquinas Agrícolas, João). A equipe ganha um nome de exibição a partir do código (OFC_CAMINHOES → Caminhões), que você pode trocar depois em Equipes. Você confere cada troca e desmarca o que não quiser. Matrícula, frota, código da equipe, box, etapa e os planejamentos aprovados não mudam.</p>',
  btn('Revisar nomes','names','list','secondary'));
}
async function reviewNames(keep=[]){
 const report=await api('names',{action:'preview',keep});
 const blocked=report.blocked||report.conflicts[0];
 const approved=report.approved_plan&&!report.applied?
  '<p class="panel-copy">O planejamento aprovado em uso tem '+fmt(report.approved_plan,0)+' nome(s) fora do padrão. Ele não é alterado: passa a ser exibido no padrão.</p>':'';
 if(!report.pending||blocked){
  const message=blocked?'<p class="notice">'+esc(blocked)+'</p>':'<p>Todos os nomes já estão padronizados.</p>';
  modal('Padronização geral de nomes',message+(report.conflicts.length>1?'<ul>'+report.conflicts.slice(1).map(item=>'<li>'+esc(item)+'</li>').join('')+'</ul>':''),'');
  return;
 }
 const records=report.records;
 const parts=[[records.activities,'atividade(s)'],[records.structure,'etapa(s) da estrutura'],[records.settings?1:0,'conjunto de cadastros'],[records.scenarios,'cenário(s) salvo(s)']]
  .filter(([count])=>count).map(([count,label])=>fmt(count,0)+' '+label);
 const kinds=unique(report.changes.map(row=>row.label));
 const groups=kinds.map(label=>{
  const rows=report.changes.filter(row=>row.label===label);
  return `<details class="names-group" open><summary><b>${esc(label)}</b> <small>${fmt(rows.length,0)} troca(s)</small></summary>
   <label class="check names-all"><input type="checkbox" data-names-all="${esc(label)}" checked> Aplicar todas de ${esc(label.toLocaleLowerCase('pt-BR'))}</label>
   <div class="table-wrap"><table class="names-table"><thead><tr><th scope="col">Aplicar</th><th scope="col">Antes</th><th scope="col">Depois</th><th scope="col">Ocorrências</th></tr></thead><tbody>${
   rows.map(row=>`<tr><td><input type="checkbox" data-names-keep="${esc(JSON.stringify([row.kind,row.before]))}" data-names-label="${esc(label)}" checked aria-label="Aplicar ${esc(row.before)} → ${esc(row.after)}"></td><td>${esc(row.before)}</td><td><strong>${esc(row.after)}</strong></td><td class="num">${fmt(row.count,0)}</td></tr>`).join('')}</tbody></table></div></details>`;
 }).join('');
 const merges=report.merges.length?'<h3>Grafias que passam a ser um só nome</h3>'+table(['Tipo','Grafias encontradas','Nome final'],
  report.merges.map(row=>[esc(row.label),esc(row.before.join(' · ')),esc(row.after)])):'';
 modal('Padronização geral de nomes',
  '<p><strong>'+fmt(report.occurrences,0)+'</strong> nome(s) serão ajustados em '+(parts.join(', ')||'cadastros')+'. Desmarque o que deve ficar como está: a escolha é lembrada nas próximas padronizações.</p>'+
  groups+(report.hidden?'<p class="panel-copy">E mais '+fmt(report.hidden,0)+' troca(s) não exibidas; aplique estas e revise de novo.</p>':'')+merges+approved+
  '<p>Uma cópia do banco será gravada na pasta <strong>backups</strong>. Depois da padronização, recalcule o planejamento para que as equipes e os boxes passem a atender os nomes unificados.</p>',
  'Padronizar nomes',async()=>{
   const refused=[...dialog.querySelectorAll('[data-names-keep]')].filter(box=>!box.checked).map(box=>JSON.parse(box.dataset.namesKeep));
   const result=await api('names',{action:'apply',revision:report.revision,confirmed:true,keep:[...keep,...refused]});
   dialog.close();await load();note('Nomes padronizados. Cópia salva em '+result.backup+'.');
  });
 if(!dialog.dataset.namesWired){
  dialog.dataset.namesWired='1';
  dialog.addEventListener('change',event=>{
   const all=event.target.closest('[data-names-all]');
   if(all)dialog.querySelectorAll(`[data-names-label="${CSS.escape(all.dataset.namesAll)}"]`).forEach(box=>{box.checked=all.checked;});
  });
 }
}
async function analyseExcel(form,file){
 const status=document.querySelector('#excel-status');
 const error=document.querySelector('#excel-error');
 const results=document.querySelector('#excel-results');
 clearExcelReview();
 const sections=chosenCatalogParts(form);
 if(!sections.length){error.textContent='Marque pelo menos uma parte para importar.';return;}
 if(!file?.size||!/\.(xlsm|xlsx)$/i.test(file.name)){
  error.textContent='Selecione um arquivo Excel válido no formato .xlsm ou .xlsx.';
  return;
 }
 if(file.size>12*1024*1024){
  error.textContent='O arquivo excede o limite de 12 MB.';
  return;
 }
 const controls=[...form.elements];
 controls.forEach(control=>control.disabled=true);
 form.setAttribute('aria-busy','true');
 status.textContent='Analisando a planilha…';
 try{
  const headers={'Content-Type':'application/octet-stream','X-Excel-Sections':sections.join(',')};
  const response=await fetch('/api/excel-preview',{method:'POST',headers,body:file});
  const result=await response.json().catch(()=>null);
  if(!response.ok||!result)throw new Error(result?.error||'Não foi possível analisar a planilha.');
  results.innerHTML=excelPreviewResult(result);
  status.textContent='Prévia concluída.';
  results.querySelector('#excel-import')?.addEventListener('click',()=>{
   const labels=result.catalog.sections.map(part=>catalogPartLabels[part]).join(' · ');
   modal('Confirmar importação',`<p>Gravar as partes selecionadas de <strong>${esc(file.name)}</strong> conforme a prévia?</p>
    <p>${esc(labels)}</p>`,'Confirmar importação',async()=>{
    const response=await fetch('/api/excel-import',{method:'POST',headers:{
     ...headers,'X-Excel-Review':result.catalog.review},body:file});
    const imported=await response.json().catch(()=>null);
    if(!response.ok||!imported){
     if(response.status===409)results.querySelector('#excel-import')?.remove();
     throw new Error(imported?.error||'Não foi possível concluir a importação.');
    }
    scopeSelection=null;
    if(!data.baseline){
     delete filters('week').week;
    }
    dialog.close();
    await load();
    const status=document.querySelector('#excel-status');
    if(status)status.textContent='Cadastros importados com sucesso.';
    note('Cadastros importados com sucesso.');
   });
  });
 }catch(err){
  status.textContent='';
  error.textContent=err instanceof TypeError?'Não foi possível enviar o arquivo. Confira a conexão.':err.message;
 }finally{
  form.removeAttribute('aria-busy');
  controls.forEach(control=>control.disabled=false);
 }
}
const absenceKinds=['Férias','Atestado médico','Licença','Folga compensatória','Treinamento','Outro'];
const workScales=['5x1','6x1','4x2','5x2','6x2','3x3'];
const configurationLabels={teams:['Equipes e especialidades','equipe'],people:['Executantes e escalas','executante'],
 absences:['Ausências e férias','ausência'],boxes:['Boxes e capacidade','box'],calendar:['Calendário e feriados','calendário']};
const weekdays=['Segunda','Terça','Quarta','Quinta','Sexta','Sábado','Domingo'];
const boxPeriods=box=>box.periods?.length?box.periods:[box];
const boxOption=box=>box.name||standardName(box.id);
function equipmentCatalog(){
 const stored=new Map((data.config.equipment||[]).filter(row=>!row.archived).map(row=>[row.fleet,row]));
 const rows=new Map(stored);
 for(const task of data.tasks)rows.set(task.fleet,task);
 return [...rows.values()].map(row=>{
  const asset=stored.get(row.fleet);
  return {...row,equipment:equipmentName(data,row.fleet,row.equipment),office_icon:asset?.office_icon||'',office_model:asset?.office_model||''};
 }).sort(compareFleetRows);
}
// Formato 3D efetivo, do mais específico ao mais geral: escolha da frota, ícone da frota, escolha da classe, ícone da classe, nome do equipamento.
function iconModel(icon){return (data.office_icons?.fleet||[]).find(([key])=>key===icon)?.[2]||'';}
function effectiveModel(row,own=row,byClass=classLook(row.class)){
 return own.office_model||iconModel(own.office_icon)||byClass.model||iconModel(byClass.icon)||autoModel(row.equipment,row.class);
}
const modelLabel=kind=>customModel(kind)?.label||(data.office_models||[]).find(([key])=>key===kind)?.[1]||kind;
function lookChoices(list,value,automatic){
 return '<option value="">'+automatic+'</option>'+list.map(([id,label])=>`<option value="${esc(id)}"${id===value?' selected':''}>${esc(label)}</option>`).join('');
}
// Administração → Cadastros → Ícones e formatos 3D: uma linha por classe de equipamento.
function officeLooksPanel(){
 const editing=can('config'), disabled=editing?'':' disabled';
 const catalog=equipmentCatalog();
 const looks=data.config.office_looks||{};
 const saved=looks.classes||{};
 const classes=unique(catalog.map(row=>row.class).filter(Boolean)).sort((a,b)=>natural.compare(a,b));
 const own=(data.office_assets||[]).map(([id,label])=>[id,'★ '+label]);
 const icons=[...own,...(data.office_icons?.fleet||[]).map(([id,label])=>[id,label])];
 const customs=looks.models||[];
 const models=[...customs.map(item=>[item.id,'★ '+item.label]),...(data.office_models||[]).map(([id,label])=>[id,label])];
 const rows=classes.map(name=>{
  const fleets=catalog.filter(row=>row.class===name), choice=saved[name]||{}, custom=fleets.filter(row=>row.office_icon||row.office_model).length;
  const sample=fleets[0];
  return `<tr data-look-class="${esc(name)}" data-sample="${esc(sample.equipment)}">
   <td><strong>${esc(name)}</strong><small>${fmt(fleets.length,0)} ${fleets.length===1?'frota':'frotas'}${custom?' · '+fmt(custom,0)+' com escolha própria':''}</small></td>
   <td><div class="look-choice"><img class="office-icon-preview" alt="" src="${esc(fleetArt({class:name,equipment:sample.equipment,office_icon:choice.icon||''},{byClass:false}))}">
    <select name="look_icon" aria-label="Ícone da classe ${esc(name)}"${disabled}>${lookChoices(icons,choice.icon,'Automático')}</select></div></td>
   <td><div class="look-choice"><span class="shape-preview">${lookShape(choice.model||iconModel(choice.icon)||autoModel(sample.equipment,name))}</span>
    <select name="look_model" aria-label="Formato 3D da classe ${esc(name)}"${disabled}>${lookChoices(models,choice.model,'Automático')}</select></div></td>
   <td>${editing?btn('Retirar','office-look-clear','clear','secondary',`aria-label="Voltar ${esc(name)} ao automático"`):''}</td>
  </tr>`;
 }).join('');
 const modelRows=customs.map(customModelRow).join('');
 const library=`<section class="look-library" aria-labelledby="look-icons-title"><h3 id="look-icons-title">Ícones próprios</h3>
  <p class="panel-copy">Envie uma imagem PNG, JPEG ou WebP (até 300 KB; de preferência quadrada e com fundo transparente). Ela passa a aparecer nas listas de ícone, marcada com ★. Ao excluir, as classes e frotas que a usavam voltam ao automático.</p>
  <ul class="look-assets">${(data.office_assets||[]).map(([id,label])=>`<li data-asset="${esc(id)}"><img src="${esc(officeArt(id))}" alt="" width="48" height="36"><span>${esc(label)}</span>
   ${editing?`<span class="actions">${btn('Renomear','office-asset-rename','edit','secondary')}${btn('Trocar imagem','office-asset-replace','upload','secondary')}${btn('Excluir','office-asset-delete','trash','secondary')}</span>`:''}</li>`).join('')||'<li class="empty">Nenhum ícone próprio.</li>'}</ul>
  ${editing?`<div class="actions"><input type="file" accept="image/png,image/jpeg,image/webp" id="office-asset-file" hidden>${btn('Enviar ícone','office-asset-upload','upload','secondary')}</div>`:''}</section>`;
 const shapes=`<section class="look-library" aria-labelledby="look-models-title"><h3 id="look-models-title">Formatos 3D próprios</h3>
  <p class="panel-copy">Um formato próprio parte de um formato do catálogo e muda a cor e as proporções (comprimento, largura e altura, de 0,5 a 2,5 vezes). Ele aparece nas listas de formato, marcado com ★, e vale na Oficina 3D.</p>
  <div class="table-wrap"><table class="look-table look-models"><thead><tr><th scope="col">Nome</th><th scope="col">Base</th><th scope="col">Cor</th><th scope="col">Comprimento</th><th scope="col">Largura</th><th scope="col">Altura</th><th scope="col"></th></tr></thead>
  <tbody id="office-models">${modelRows||''}</tbody></table></div>
  ${editing?`<div class="actions">${btn('Novo formato','office-model-add','plus','secondary')}</div>`:''}</section>`;
 const body=`<form id="office-looks-form" autocomplete="off">${classes.length?`<div class="table-wrap"><table class="look-table">
  <thead><tr><th scope="col">Classe</th><th scope="col">Ícone na Oficina</th><th scope="col">Formato 3D</th><th scope="col"></th></tr></thead><tbody>${rows}</tbody></table></div>`:
  '<p class="empty">Cadastre equipamentos para escolher ícones e formatos por classe.</p>'}
  ${shapes}
  <p class="notice" id="office-looks-notice" role="alert"></p>
  ${editing?`<div class="actions no-print">${btn('Salvar ícones e formatos','office-looks-save','save','primary')}
   ${btn('Voltar tudo ao automático','office-looks-auto','restore','secondary')}${btn('Descartar alterações','office-looks-discard','clear','secondary')}</div>`:''}</form>${library}`;
 return panel('Ícones e formatos 3D dos equipamentos',body,'',
  'Vale para todas as frotas da classe, na Oficina 3D e na planta 2D. Automático segue o nome do equipamento. A escolha feita na própria frota (Editar equipamento ou Ícone da frota) vale mais que a da classe.');
}
const customModels=()=>data.config.office_looks?.models||[];
const customModel=id=>customModels().find(item=>item.id===id)||null;
function lookShape(kind){
 const custom=customModel(kind);
 return custom?`<span style="color:${esc(custom.color)}">${shapeSvg(custom.base,custom.label)}</span>`:shapeSvg(kind,modelLabel(kind));
}
function customModelRow(item){
 const editing=can('config'), dis=editing?'':' disabled';
 const bases=(data.office_models||[]).map(([id,label])=>`<option value="${esc(id)}"${id===item.base?' selected':''}>${esc(label)}</option>`).join('');
 const scale=item.scale||[1,1,1];
 return `<tr data-model="${esc(item.id)}"><td><input name="m_label" value="${esc(item.label||'')}" maxlength="40" required aria-label="Nome do formato"${dis}></td>
  <td><select name="m_base" aria-label="Formato de base"${dis}>${bases}</select></td>
  <td><input name="m_color" type="color" value="${esc(item.color||'#3c738f')}" aria-label="Cor"${dis}></td>
  ${['Comprimento','Largura','Altura'].map((label,i)=>`<td><input name="m_scale" type="number" min="0.5" max="2.5" step="0.05" value="${esc(scale[i])}" aria-label="${label}"${dis}></td>`).join('')}
  <td>${editing?btn('Excluir','office-model-remove','trash','secondary'):''}</td></tr>`;
}
function paintLookRow(row){
 const classValue=row.dataset.lookClass, sample=row.dataset.sample;
 const icon=row.querySelector('[name="look_icon"]').value, model=row.querySelector('[name="look_model"]').value;
 row.querySelector('.office-icon-preview').src=fleetArt({class:classValue,equipment:sample,office_icon:icon},{byClass:false});
 const kind=model||iconModel(icon)||autoModel(sample,classValue);
 row.querySelector('.shape-preview').innerHTML=lookShape(kind);
}
async function saveOfficeLooks(){
 const form=document.querySelector('#office-looks-form'), notice=form?.querySelector('#office-looks-notice');
 if(!form||!can('config'))return;
 const classes={};
 for(const row of form.querySelectorAll('tbody tr[data-look-class]')){
  const icon=row.querySelector('[name="look_icon"]').value, model=row.querySelector('[name="look_model"]').value;
  if(icon||model)classes[row.dataset.lookClass]={icon,model};
 }
 const models=[...form.querySelectorAll('#office-models tr[data-model]')].map(row=>({id:row.dataset.model,label:row.querySelector('[name=m_label]').value.trim(),
  base:row.querySelector('[name=m_base]').value,color:row.querySelector('[name=m_color]').value,scale:[...row.querySelectorAll('[name=m_scale]')].map(input=>Number(input.value))}));
 const ids=new Set(models.map(item=>item.id));
 for(const choice of Object.values(classes))if(choice.model?.startsWith('c-')&&!ids.has(choice.model))choice.model='';
 try{
  await api('office-looks',{looks:{classes,models},revision:data.revision});
  editedForms.delete(form);
  await load();
  note('Ícones e formatos 3D salvos.');
 }catch(error){if(notice)notice.textContent=error.message;}
}
async function officeAssetAction(action,target){
 const item=target.closest('[data-asset]'), id=item?.dataset.asset;
 const pickImage=()=>new Promise(resolve=>{const input=document.querySelector('#office-asset-file')||Object.assign(document.createElement('input'),{type:'file',accept:'image/png,image/jpeg,image/webp'});
  input.value='';input.onchange=()=>resolve(input.files?.[0]||null);input.click();});
 const read=file=>new Promise((resolve,reject)=>{if(file.size>300*1024)return reject(new Error('A imagem deve ter até 300 KB.'));const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(new Error('Não foi possível ler a imagem.'));reader.readAsDataURL(file);});
 try{
  if(action==='upload'){
   const file=await pickImage();if(!file)return;
   const label=prompt('Nome do ícone (até 40 caracteres)',file.name.replace(/\.[a-z0-9]+$/i,'').slice(0,40));if(!label?.trim())return;
   await api('office-asset',{action:'upload',label,data:await read(file)});
  }else if(action==='rename'){
   const label=prompt('Novo nome do ícone',item.querySelector('span').textContent);if(!label?.trim())return;
   await api('office-asset',{action:'rename',id,label});
  }else if(action==='replace'){
   const file=await pickImage();if(!file)return;
   await api('office-asset',{action:'replace',id,data:await read(file)});
  }else if(action==='delete'){
   if(!confirm('Excluir este ícone? Classes e frotas que o usam voltam ao ícone automático.'))return;
   await api('office-asset',{action:'delete',id});
  }
  await load();note('Ícones próprios atualizados.');
 }catch(error){alert(error.message);}
}
// Responsáveis por grupo de equipamentos (Administração → Cadastros → Responsáveis por grupo).
const NO_GROUP='Sem grupo';
const groupOwners=()=>data?.config?.group_owners||{};
const groupOwner=group=>groupOwners()[group]||null;
const teamOwner=team=>data.config.team_owners?.[team]||null;
// "Maria Souza · substituto João Lima", ou vazio quando o grupo não tem responsável.
const groupOwnerText=group=>{const own=groupOwner(group);return own?own.owner+(own.deputy?' · substituto '+own.deputy:''):'';};
function groupOwnerLine(group,{label=true}={}){
 const own=groupOwner(group);
 return own?`<small class="group-owner">${label?'Responsável: ':''}<b>${esc(own.owner)}</b>${own.deputy?' · substituto '+esc(own.deputy):''}</small>`:
  `<small class="group-owner is-empty">Sem responsável definido</small>`;
}
// O responsável de uma frota é o do grupo de equipamentos dela (Cadastros → Responsáveis por grupo) e vale para todas as etapas.
// Fica fixo até o cadastro mudar: não se digita mais responsável a cada apontamento.
const fleetOwner=group=>groupOwner(group)?.owner||'';
const fleetOwnerText=(group,empty='A definir')=>groupOwnerText(group)||empty;
// "Grupo Irrigação · Maria Souza": o grupo da frota e quem responde por ele, para saber quem cobrar.
function groupLine(group){
 if(!group)return '';
 const own=groupOwner(group);
 return `<small class="group-owner">Grupo ${esc(group)}${own?' · <b>'+esc(own.owner)+'</b>':''}</small>`;
}
function groupOwnersPanel(dimension='group'){
 const editing=can('config'), disabled=editing?'':' disabled';
 const catalog=equipmentCatalog(), byTeam=dimension==='team';
 const title=byTeam?'Equipe':'Grupo', prefix=dimension+'-owners';
 const entries=unique(byTeam?data.config.resources.teams.map(team=>team.id):catalog.map(row=>row.group)).sort(natural.compare);
 const people=unique([...(data.config.resources.people||[]).map(person=>person.name),...Object.values(data.user_names||{})]);
 const rows=entries.map(id=>{
  const fleets=byTeam?[]:catalog.filter(row=>row.group===id);
  const own=(byTeam?teamOwner(id):groupOwner(id))||{}, classes=unique(fleets.map(row=>row.class));
  const name=byTeam?standardName(id):id;
  const context=byTeam?id:fmt(fleets.length,0)+' '+(fleets.length===1?'frota':'frotas')+(classes.length?' · '+classes.join(', '):'');
  return `<tr data-owner-${dimension}="${esc(id)}">
   <td><strong>${esc(name)}</strong>${context!==name?`<small>${esc(context)}</small>`:''}</td>
   ${byTeam?`<td><input name="display_name" aria-label="Nome no pódio da equipe ${esc(name)}" value="${esc(own.display_name||'')}" maxlength="80" placeholder="${esc(name)}"${disabled}></td>`:''}
   <td><input name="owner" aria-label="Responsável ${esc(name)}" value="${esc(own.owner||'')}" list="${prefix}-names" maxlength="80" autocomplete="off" placeholder="Nome do responsável"${disabled}></td>
   <td><input name="deputy" aria-label="Substituto ${esc(name)}" value="${esc(own.deputy||'')}" list="${prefix}-names" maxlength="80" autocomplete="off" placeholder="Opcional"${disabled}></td>
  </tr>`;
 }).join('');
 const body=entries.length?`<form id="${prefix}-form" autocomplete="off"><div class="table-wrap"><table class="look-table owner-table">
  <thead><tr><th scope="col">${title}</th>${byTeam?'<th scope="col">Nome no pódio</th>':''}<th scope="col">Responsável</th><th scope="col">Substituto</th></tr></thead><tbody>${rows}</tbody></table></div>
  <datalist id="${prefix}-names">${people.map(name=>`<option value="${esc(name)}"></option>`).join('')}</datalist>
  <p class="notice" id="${prefix}-notice" role="alert"></p>
  ${editing?`<div class="actions no-print">${btn('Salvar responsáveis','group-owners-save','save','primary',`data-id="${dimension}"`)}
   ${btn('Descartar alterações','group-owners-discard','clear','secondary')}</div>`:''}</form>`:
  '<p class="empty">'+(byTeam?'Cadastre equipes para definir os responsáveis.':'Cadastre equipamentos com grupo para definir os responsáveis.')+'</p>';
 return panel(byTeam?'Responsáveis por equipe':'Responsáveis por grupo de equipamentos',body,'',
  byTeam?'Informe o responsável e, se quiser, use um nome de exibição para a equipe no pódio.':
   'Quem responde por cada grupo aparece na Curva S, nas frotas em atraso e na ficha da frota. O substituto é opcional.');
}
async function saveGroupOwners(dimension){
 const prefix=dimension==='team'?'team-owners':'group-owners';
 const form=document.getElementById(prefix+'-form'), notice=form?.querySelector('.notice');
 if(!form||!can('config'))return;
 const owners=Object.create(null);
 for(const row of form.querySelectorAll('tbody tr')){
  const values=Object.fromEntries([...row.querySelectorAll('input')].map(input=>[input.name,input.value.trim()]).filter(([,value])=>value));
  if(Object.keys(values).length)owners[row.dataset.ownerGroup??row.dataset.ownerTeam]=values;
 }
 try{
  await api('group-owners',{owners,dimension,revision:data.revision});
  editedForms.delete(form);
  await load();
  note('Responsáveis por '+(dimension==='team'?'equipe':'grupo')+' salvos.');
 }catch(error){if(notice)notice.textContent=error.message;}
}

// ---- Cadastros: metas e tolerâncias, e-mails e relatórios (V6.9.0) ------------------------------------------------------------
function targetsPanel(){
 const t=goals();
 if(!can('config')){
  return panel('Metas, tolerâncias e prazos',`<dl class="drawer-metrics">
   <div><dt>Atenção a partir de</dt><dd>${fmt(t.tolerance.attention_pp)} pp</dd></div><div><dt>Crítico acima de</dt><dd>${fmt(t.tolerance.critical_pp)} pp</dd></div>
   <div><dt>Aviso de apontamento</dt><dd>${fmt(t.stale_hours,0)} h úteis</dd></div></dl>`);
 }
 const body=`<form id="targets-form" autocomplete="off"><div class="fields">
  ${input('Atenção a partir de (pp)','attention_pp',t.tolerance.attention_pp,'number','required min="0" max="50" step="0.1"','Atraso físico, em pontos percentuais, aceito antes de virar Atenção. Abaixo disso o semáforo fica verde.')}
  ${input('Crítico acima de (pp)','critical_pp',t.tolerance.critical_pp,'number','required min="0.1" max="100" step="0.1"','Acima deste atraso o semáforo fica vermelho. Precisa ser maior que o de atenção.')}
  ${input('Aviso de apontamento após (horas úteis)','stale_hours',t.stale_hours,'number','required min="1" max="240" step="1"','Etapa aberta sem atualização por mais que isso entra em "sem apontamento recente". 16 h são dois dias úteis de 8 h.')}
  ${input('Fila alta a partir de (frotas)','queue_fleets',t.queue_fleets,'number','required min="2" max="50" step="1"','Um box entra em "Fila alta" quando tem esta quantidade de frotas liberadas esperando.')}
  ${input('Fila alta após (dias de espera)','queue_days',t.queue_days,'number','required min="1" max="90" step="1"','Também vira "Fila alta" quando a frota mais antiga espera há tantos dias, mesmo com poucas frotas.')}
  ${input('Prazo para retirar a frota do box (horas)','exit_grace_hours',t.exit_grace_hours??4,'number','required min="1" max="72" step="1"','Depois de concluída a visita, a frota aparece em "Aguardando retirada do box"; passado este prazo, vira alerta.')}
  ${area('Motivos de alteração do prazo (um por linha)','block_reasons',t.block_reasons.join('\n'),'De 2 a 20 motivos para justificar uma nova data prometida. As causas de impedimento da execução são cadastradas separadamente abaixo.')}
 </div><p class="notice" id="targets-notice" role="alert"></p>
 <div class="actions no-print">${btn('Salvar metas','targets-save','save','primary')}${btn('Descartar alterações','targets-discard','clear','secondary')}</div></form>`;
 return panel('Metas, tolerâncias e prazos',body,'','O semáforo, o aviso de apontamento e os motivos de novo prazo usam estes valores. Mudar a tolerância só muda a cor e a classificação.')+impedimentSettings(impedimentCatalog(data.impediment_catalog));
}
async function saveTargets(){
 const form=document.querySelector('#targets-form'), notice=form?.querySelector('#targets-notice');
 if(!form||!can('config')||!form.reportValidity())return;
 const v=Object.fromEntries(new FormData(form));
 const saved={tolerance:{attention_pp:v.attention_pp,critical_pp:v.critical_pp},stale_hours:v.stale_hours,queue_fleets:v.queue_fleets,queue_days:v.queue_days,exit_grace_hours:v.exit_grace_hours,
  block_reasons:v.block_reasons.split(/\r?\n/).map(line=>line.trim()).filter(Boolean)};
 try{
  await api('targets',{targets:saved,revision:data.revision});
  editedForms.delete(form);
  await load();
  note('Metas e tolerâncias salvas.');
 }catch(error){if(notice)notice.textContent=error.message;}
}
const weekdayNames=['Segunda-feira','Terça-feira','Quarta-feira','Quinta-feira','Sexta-feira','Sábado','Domingo'];
const mailKinds={weekly:'Relatório semanal',daily:'Cobrança diária',test:'Teste de envio',shift:'Programação do turno',changes:'Alterações confirmadas',reliability:'Confiabilidade',costs:'Custos da reforma',company:'Síntese gerencial'};
let mailTestResult='',mailTestAddress='',mailTestRunning=false;
function mailGroups(){return unique(equipmentCatalog().map(row=>row.group)).sort((a,b)=>natural.compare(a,b));}
function mailRecipientRow(item={}){
 const groups=mailGroups(), chosen=new Set(item.groups||[]), reports=new Set(item.reports||['weekly','daily']);
 return `<tr data-recipient>
  <td><input name="r_name" aria-label="Nome" value="${esc(item.name||'')}" maxlength="80" placeholder="Nome"><input name="r_email" type="email" aria-label="E-mail" value="${esc(item.email||'')}" maxlength="120" placeholder="nome@empresa.com.br" required></td>
  <td>${select('Função','r_role',['PCM','Encarregado','Líder de box','COA','Engenharia','Gerência','Controladoria','Diretoria'],item.role||'','Selecionar')}${select('Equipe para avisos de alteração','r_team',data.config.resources.teams.map(t=>[t.id,t.name||t.id]),item.team||'','Todas do escopo')}</td>
  <td><div class="mail-groups">${groups.map(group=>`<label class="check"><input type="checkbox" name="r_group" value="${esc(group)}"${chosen.has(group)?' checked':''}> ${esc(group)}</label>`).join('')||'<small>Nenhum grupo cadastrado</small>'}</div>
   <label class="check"><input type="checkbox" name="r_corporate"${item.corporate?' checked':''}> Autorizo escopo corporativo</label></td>
  <td>${Object.entries(data.mail.reports).map(([kind,label])=>`<label class="check"><input type="checkbox" name="r_report" value="${esc(kind)}"${reports.has(kind)?' checked':''}> ${esc(label)}</label>`).join('')}</td>
  <td class="mail-row-actions">${btn('Teste','mail-test','upload','secondary','aria-label="Enviar mensagem de teste"')}${btn('Remover','mail-remove','trash','secondary','aria-label="Remover destinatário"')}</td></tr>`;
}
// Resumo do que está gravado: para cada e-mail, quais envios, quando e de quais grupos.
function mailSummary(mail){
 if(!mail.recipients.length)return '<p class="notice">Nenhum destinatário cadastrado: nenhum e-mail é enviado.</p>';
 const weekly=`${weekdayNames[mail.weekly.weekday]} a partir das ${String(mail.weekly.hour).padStart(2,'0')}h`;
 const daily=`${mail.daily.weekdays_only?'Segunda a sexta':'Todos os dias'} a partir das ${String(mail.daily.hour).padStart(2,'0')}h · só se houver pendência`;
 const schedule={weekly,daily,shift:'Diário às '+mail.shift_hour+'h',changes:'Após confirmação',reliability:weekly,costs:'No fechamento autorizado',company:'No fechamento autorizado'};
 const rows=mail.recipients.map(r=>[esc(r.name||r.email),esc(r.email),(r.reports||[]).map(k=>esc(mailKinds[k]+' · '+schedule[k])).join('<br>'),esc(r.corporate?'Corporativo autorizado':r.groups?.join(', ')||'Pendente de revisão • envio suspenso')]);
 return `<details class="mail-summary"><summary>Quem recebe o quê · ${mail.enabled?'Ativo':'Desligado'}</summary>${table(['Nome','E-mail','Relatórios e frequência','Escopo'],rows)}</details>`;
}
function mailPanel(){
 const mail=data.mail;
 if(!mail||!can('config'))return '';
 const smtp=mail.smtp;
 const status=item=>item.status==='sent'?chip('Enviado','green'):item.status==='uncertain'?chip('Entrega incerta','amber'):item.status==='failed'?chip('Falhou','red'):item.status==='closed_unverified'?chip('Encerrado sem confirmação','muted'):chip('Sem pendências','muted');
 const log=mail.log.length?table(['Quando','Envio','Destinatário','Situação','Detalhe'],mail.log.map(item=>[dateTime(item.stamp),esc(mailKinds[item.kind]||item.kind),esc(item.recipient),status(item),esc(item.detail||'—')])):
  '<p class="empty">Nenhum envio registrado.</p>';
 const pending=mail.delivery_attention||[];
 const reconciliation=pending.length?`<h3>Entregas a conciliar</h3><p class="panel-copy">Confira a entrega no serviço de e-mail antes de registrar a decisão.</p>${table(['Quando','Relatório','Edição','Destinatário','Ação'],pending.map((item,index)=>[
  dateTime(item.stamp),esc(mailKinds[item.kind]||item.kind),esc(item.edition),esc(item.address),isAdmin()?btn('Conciliar','mail-reconcile','check','secondary',`data-id="${index}"`):'Administrador'
 ]))}`:'';
 const body=`<form id="mail-form" autocomplete="off">
  <label class="check mail-enabled"><input type="checkbox" name="enabled"${mail.enabled?' checked':''}> Enviar relatórios por e-mail automaticamente</label>
  <h3>Conexão SMTP</h3><div class="fields">
   ${input('Servidor SMTP','host',smtp.host,'text','maxlength="120" autocomplete="off" placeholder="smtp.empresa.com.br"')}
   ${input('Porta','port',smtp.port,'number','min="1" max="65535"')}
   ${select('Segurança da conexão','security',[['starttls','STARTTLS (porta 587)'],['ssl','SSL/TLS (porta 465)'],['none','Nenhuma (só rede interna)']],smtp.security)}
   ${input('Usuário do SMTP','user',smtp.user,'text','autocomplete="off"')}
   ${input('Senha do SMTP','password','','password',`autocomplete="new-password" placeholder="${smtp.password_from_env?'Vem da variável PCM_SMTP_PASSWORD':smtp.has_password?'Gravada · deixe em branco para manter':''}"${smtp.can_store_password===false?' disabled':''}`,smtp.can_store_password===false?'Configure um segredo gerenciado na conta que executa o PCM.':'')}
   ${input('Remetente','sender',smtp.sender,'email','maxlength="120" placeholder="pcm@empresa.com.br"')}
   ${input('Endereço do sistema nos e-mails','link',mail.link,'text','maxlength="200" placeholder="http://servidor:8080"','Opcional. Entra no fim das mensagens para abrir o PCM.')}
   ${smtp.has_password?`<label class="check"><input type="checkbox" name="clear_password"> Remover a senha gravada</label>`:''}
  </div>
  <h3>Quando enviar</h3>
  <div class="fields">
   ${select('Relatório semanal: dia','weekday',weekdayNames.map((name,index)=>[String(index),name]),String(mail.weekly.weekday))}
   ${input('Relatório semanal: hora','weekly_hour',mail.weekly.hour,'number','min="0" max="23" step="1" required')}
   ${input('Programação do turno: hora','shift_hour',mail.shift_hour??6,'number','min="0" max="23" required')}
   ${input('Cobrança diária: hora','daily_hour',mail.daily.hour,'number','min="0" max="23" step="1" required')}
   <label class="check"><input type="checkbox" name="weekdays_only"${mail.daily.weekdays_only?' checked':''}> Cobrança só em dias úteis (segunda a sexta)</label>
  </div>
  <h3>Quem recebe e o quê</h3>
  <p class="panel-copy">Indique grupos específicos ou autorize o escopo corporativo. Programação atende encarregados e COA. Alterações seguem para os responsáveis inscritos do grupo da frota. Confiabilidade atende engenharia. Custos e síntese gerencial são liberados no fechamento pela pessoa autorizada.</p>
  ${mailSummary(mail)}
  <div class="table-wrap"><table class="look-table mail-table"><thead><tr><th scope="col">Destinatário</th><th scope="col">Responsabilidade</th><th scope="col">Grupos</th><th scope="col">Recebe</th><th scope="col"></th></tr></thead>
   <tbody id="mail-recipients">${mail.recipients.map(mailRecipientRow).join('')}</tbody></table></div>
  <div class="actions no-print">${btn('Adicionar destinatário','mail-add','plus','secondary')}</div>
  <p class="notice" id="mail-notice" role="alert"></p>
  <div class="actions no-print">${btn('Salvar e-mails','mail-save','save','primary')}${btn('Descartar alterações','mail-discard','clear','secondary')}
   ${btn('Enviar relatório semanal agora','mail-send','upload','secondary','data-kind="weekly"')}${btn('Enviar cobrança agora','mail-send','upload','secondary','data-kind="daily"')}
   ${can('finance')?['costs','company'].map(k=>btn('Publicar fechamento · '+mailKinds[k],'mail-send','upload','secondary',`data-kind="${k}"`)).join(''):''}
   ${btn('Baixar PDF','report-pdf','download','secondary')}</div></form>
  <section class="mail-diagnose no-print" aria-labelledby="mail-diagnose-title"><h3 id="mail-diagnose-title">Testar e-mail</h3>
   <p class="panel-copy">Confere a configuração gravada passo a passo: nome do servidor, conexão, segurança, login, remetente e destinatário. <strong>Diagnosticar</strong> não envia nada; <strong>Enviar teste</strong> manda uma mensagem curta para o endereço informado (não precisa estar na lista). <strong>Prévia</strong> mostra o assunto e o texto como sairiam agora.</p>
   <div class="fields">${input('E-mail para o teste','mail_test_to',mailTestAddress,'email','maxlength="200" autocomplete="off" placeholder="voce@empresa.com.br"')}</div>
   <div class="actions">${btn('Diagnosticar sem envio','mail-diagnose','search','secondary')}${btn('Enviar mensagem de teste','mail-diagnose-send','upload','secondary')}</div>
   <details><summary>Conferir o conteúdo de um relatório</summary>
   ${select('Escopo da prévia','preview_recipient',mail.recipients.map(r=>[r.email,r.name||r.email]),'','Corporativo')}
   <div class="actions">${Object.entries(mail.reports).filter(([k])=>can('finance')||!['costs','company'].includes(k)).map(([k,label])=>btn('Prévia · '+label,'mail-preview','eye','secondary',`data-kind="${esc(k)}"`)).join('')}</div></details>
   <div id="mail-diagnose-result" role="status">${mailTestResult}</div></section>
  ${reconciliation}<h3>Registro de envios</h3><div class="actions no-print">${btn('Atualizar registro','mail-refresh','restore','secondary')}</div>${log}`;
 return panel('E-mails e relatórios',body,'','A senha do SMTP fica no perfil da conta que executa o servidor. A variável PCM_SMTP_PASSWORD tem precedência. Depois de transferir o projeto para outro computador, cadastre a credencial novamente. Os e-mails só aparecem para quem tem a permissão Cadastros.');
}
function mailPayload(form){

 const recipients=[...form.querySelectorAll('tr[data-recipient]')].map(row=>{
  const groups=[...row.querySelectorAll('[name="r_group"]:checked')].map(box=>box.value);
  return {role:row.querySelector('[name=r_role]').value,team:row.querySelector('[name=r_team]').value,name:row.querySelector('[name="r_name"]').value,email:row.querySelector('[name="r_email"]').value,groups,corporate:row.querySelector('[name=r_corporate]').checked,
   reports:[...row.querySelectorAll('[name=r_report]:checked')].map(el=>el.value)};
 });
 const field=name=>form.elements.namedItem(name);
 return {shift_hour:field('shift_hour').value,enabled:field('enabled').checked,link:field('link').value,
  smtp:{host:field('host').value,port:field('port').value,security:field('security').value,user:field('user').value,sender:field('sender').value,
   password:field('password').value,clear_password:field('clear_password')?.checked===true},
  weekly:{weekday:field('weekday').value,hour:field('weekly_hour').value},daily:{hour:field('daily_hour').value,weekdays_only:field('weekdays_only').checked},recipients};
}
async function saveMail(){
 const form=document.querySelector('#mail-form'), notice=form?.querySelector('#mail-notice');
 if(!form||!can('config')||!form.reportValidity())return;
 try{
  await api('mail',{mail:mailPayload(form),revision:data.mail.revision});
  editedForms.delete(form);
  mailTestResult='';
  form.querySelectorAll('button').forEach(button=>button.disabled=true);
  await showCommitted({refresh:load,notify:note,message:'Configuração de e-mails salva.'});
 }catch(error){if(notice)notice.textContent=error.message;}
}
async function sendMail(action,email=''){
 const form=document.querySelector('#mail-form'), notice=form?.querySelector('#mail-notice');
 if(!form||!can('config'))return;
 if(editedForms.has(form)){if(notice)notice.textContent='Salve as alterações antes de enviar: o envio usa a configuração gravada.';return;}
 if(notice)notice.textContent='';
 try{
  if(['costs','company'].includes(action)&&!await dialogConfirm('Publicar a edição mensal de '+mailKinds[action]+' com os dados conciliados atuais?'))return;
  await api('mail-send',{action,email});
  if(action==='test')await showCommitted({refresh:load,notify:note,message:'Mensagem de teste aceita pelo servidor SMTP para '+email+'.'});
  else note('Envio iniciado. Use "Atualizar registro" para ver o resultado.');
 }catch(error){if(notice)notice.textContent=error.message;}
}
async function mailDiagnose(send){
 const form=document.querySelector('#mail-form'), host=document.querySelector('#mail-diagnose-result');
 if(!host||!can('config')||mailTestRunning)return;
 if(form&&editedForms.has(form)){host.innerHTML='<p class="notice">Salve a configuração antes de testar: o teste usa o que está gravado.</p>';return;}
 const field=document.querySelector('[name="mail_test_to"]'),email=field.value.trim();
 if(send&&!email){fieldError(field,'Informe o e-mail que vai receber o teste.');return;}
 if(!field.reportValidity())return;
 mailTestAddress=email;mailTestRunning=true;
 const controls=[...host.closest('section').querySelectorAll('button')];
 for(const control of controls)control.disabled=true;
 host.innerHTML='<p class="panel-copy">Testando… pode levar até 15 segundos por etapa.</p>';
 try{
  const result=await api('mail-test',{action:send?'send':'diagnose',email});
  if(!host.isConnected)return;
  mailTestResult=host.innerHTML=`<p class="${result.ok?'panel-copy':'notice'}">${result.ok?
   (send?'Mensagem aceita pelo servidor SMTP. Confira a caixa de entrada e o lixo eletrônico.':
    email?'Servidor, remetente e destinatário conferidos. O diagnóstico terminou sem envio.':'Servidor e remetente conferidos. Informe um destinatário para validar o endereço sem enviar.'):
   'O teste parou na etapa marcada com ✕. Siga a orientação e teste novamente.'}</p>
   <ol class="mail-steps">${result.steps.map(item=>`<li class="${item.ok?'is-ok':'is-fail'}"><b>${item.ok?'✓':'✕'} ${esc(item.step)}</b><span>${esc(item.detail)}</span>${item.hint?`<small>${esc(item.hint)}</small>`:''}</li>`).join('')}</ol>`;
  if(send&&result.ok)await showCommitted({refresh:load,notify:note,message:'Mensagem de teste aceita pelo servidor SMTP.'});
 }catch(error){if(host.isConnected)mailTestResult=host.innerHTML='<p class="notice">'+esc(error.message)+'</p>';}
 finally{mailTestRunning=false;for(const control of controls)control.disabled=false;}
}
function reconcileMail(index){
 const item=data.mail?.delivery_attention?.[Number(index)];
 if(!item||!isAdmin()||!can('config'))return;
 modal('Conciliar entrega de e-mail',`<p class="panel-copy">${esc(mailKinds[item.kind]||item.kind)} · edição ${esc(item.edition)} · ${esc(item.address)}</p>
  ${select('Decisão','decision',[['confirm_sent','Confirmei que a mensagem foi entregue'],['close_unverified','Encerrar sem confirmação']],'','Selecione uma decisão')}
  ${input('Motivo','reason','','text','required minlength="3" maxlength="300"')}`, 'Registrar conciliação', async values=>{
  await api('mail-test',{action:'reconcile',kind:item.kind,edition:item.edition,address:item.address,...values});
  await showCommitted({close:()=>dialog.close(),refresh:load,notify:note,message:'Conciliação registrada.'});
 });
}
async function mailPreview(kind){
 const host=document.querySelector('#mail-diagnose-result');if(!host)return;
 host.innerHTML='<p class="panel-copy">Montando a prévia…</p>';
 try{
  const result=await api('mail-test',{action:'preview',kind,recipient:document.querySelector('[name=preview_recipient]')?.value||''});
  host.innerHTML=`<article class="mail-preview"><p><b>Assunto:</b> ${esc(result.subject)}${result.attachment?' · com PDF anexo':''}</p><pre>${esc(result.body)}</pre></article>`;
 }catch(error){host.innerHTML='<p class="notice">'+esc(error.message)+'</p>';}
}
function plantCatalogue(boxes){
 const assigned=new Map(boxes.flatMap(box=>(box.positions||[]).map(id=>[id,box])));
 const rows=plantZones().map(zone=>{
  const box=assigned.get(zone.id), attrs=`data-id="${esc(zone.id)}"`;
  const actions=canConfigureOffice()?
   box?boxAppearanceButton(box):
   `<div class="actions">${btn('Cadastrar box','office-plant-register','plus','',attrs)}
    ${boxes.length?btn('Vincular','office-plant-connect','box','secondary',attrs):''}</div>`:'';
  return [esc(zone.name),box?esc(boxOption(box)):'Sem vínculo',actions];
 });
 return `<details class="plant-catalogue"><summary>Posições da planta</summary>
  ${table(['Posição física','Box cadastrado',''],rows)}</details>`;
}
// Equipes e executantes num painel só: um cartão por equipe, com as pessoas dentro (recolhidas). Cada registro continua editável no mesmo formulário.
function teamsPanel(){
 const c=data.config, editing=can('config'), teams=c.resources.teams||[], people=c.resources.people||[];
 const ids=unique([...teams.map(team=>team.id),...people.map(person=>person.team||'')]);
 const cards=ids.map((id,index)=>{
  const own=teams.filter(team=>team.id===id), crew=people.filter(person=>(person.team||'')===id);
  const key='equipe|'+id, region='team-people-'+index, open=openGroups.has(key);
  const origins=unique(own.map(team=>team.origin).filter(Boolean)), skills=unique(own.flatMap(team=>team.skills||[]).map(specialtyLabel));
  const coverage=own.map(team=>`<small><strong>Classes atendidas</strong> · ${esc(team.classes?.join(', ')||'Todas no grupo')}</small>
   <small><strong>Grupos de atendimento</strong> · ${esc(teamGroups(team).join(', ')||'Todos os grupos')}</small>
   ${Object.keys(team.class_capacity||{}).length?`<small><strong>Limites por classe</strong> · ${esc(Object.entries(team.class_capacity).map(([name,limit])=>name+' '+limit).join(', '))}</small>`:''}`).join('');
  const edits=own.map(team=>btn('Equipe','config-list','edit','secondary',
   `data-id="teams" data-index="${teams.indexOf(team)}" aria-label="Editar equipe ${esc(standardName(id))}"`));
  const person=item=>{
   const scale=['Turno: '+personShiftSummary(item,c),item.scale?'Escala '+item.scale+' · ciclo '+date(item.cycle_start):'Dias padrão'].join(' · ');
   const classes=item.classes?.length||item.secondary_classes?.length;
   const originSkills=own.map(team=>specialtyLabel(team.origin)).filter(origin=>skills.includes(origin));
   const specialties=item.skills?.length?unique([...originSkills,...item.skills.map(specialtyLabel)]):[];
   return `<li class="structure-stage structure-fleet structure-person"><strong>${esc(item.id)}</strong><span>${esc(item.name||'')}</span>
    <small>${esc(scale)} · ${classes?esc([
     item.classes?.length&&'Principal: '+item.classes.join(', '),
     item.secondary_classes?.length&&'Apoio: '+item.secondary_classes.join(', ')
    ].filter(Boolean).join(' · ')):'Classes da equipe'}<br>
    ${specialties.length?'Especialidades: '+esc(specialties.join(', ')):'Especialidades da equipe'}</small>
    ${editing?btn('Editar','config-list','edit','small-action',`data-id="people" data-index="${people.indexOf(item)}" aria-label="Editar executante ${esc(item.id)}"`):''}</li>`;
  };
  return `<li class="group-row structure-group" data-team="${esc(id)}">
   <div class="group-row-main">
    <span class="group-row-pos" aria-hidden="true">${index+1}</span>
    <div class="group-row-name"><strong>${esc(id?teamLabel(id):'Sem equipe')}</strong>${origins.length?`<small>Origem: ${esc(origins.join(', '))}</small>`:''}${coverage}</div>
    <div class="group-row-cell"><small>Capacidade simultânea</small><b>${own.length?fmt(own[0].capacity,0):'—'}</b></div>
    <div class="group-row-cell"><small>Especialidades</small><b>${fmt(skills.length,0)}</b>${skills.length?`<small>${esc(skills.slice(0,3).join(', ')+(skills.length>3?'…':''))}</small>`:''}</div>
    <div class="group-row-cell"><small>Executantes habituais</small><b>${fmt(crew.length,0)}</b></div>
    <div class="structure-actions">${editing?edits.join(''):''}
     ${crew.length?btn('Executantes ('+fmt(crew.length,0)+')','structure-stages','chevron','secondary group-fleets-toggle',
      `data-id="${esc(key)}" aria-expanded="${open}" aria-controls="${region}" aria-label="Ver os executantes da equipe ${esc(id)}"`):''}</div>
   </div>
   ${crew.length?`<div class="group-fleets structure-stages" id="${region}"${open?'':' hidden'}><ol class="structure-stage-list">${crew.map(person).join('')}</ol></div>`:''}</li>`;
 }).join('');
 const actions=editing?'<div class="actions">'+btn('Adicionar equipe','config-list','plus','secondary','data-id="teams"')+
  btn('Adicionar executante','config-list','plus','secondary','data-id="people"')+'</div>':'';
 return panel('Equipes e executantes',cards?'<ol class="group-rank structure-rank">'+cards+'</ol>':'<p class="empty">Nenhuma equipe cadastrada.</p>',actions,
  fmt(teams.length,0)+' equipe(s) · '+fmt(people.length,0)+' executante(s)');
}
function configurationPanel(key){
 const c=data.config;
 const [label,singular]=configurationLabels[key];
  const entries=key==='calendar'?[c.calendar]:c.resources[key]||[];
  const columns=key==='calendar'?['open_24h','weekdays','shifts','holidays','step']:key==='absences'?['person','kind','start','end']:key==='teams'?['id','name','origin','skills','capacity','start','end']:key==='boxes'?['id','kind','positions','classes','capacity','start','end']:['id','name','team','scale','start','end'];
  const headers={id:key==='people'?'Matrícula':key==='teams'?'Código':'Identificação',name:key==='teams'?'Nome de exibição':'Nome',origin:'Setor de origem',skills:'Especialidades',
   capacity:'Capacidade',positions:'Posições na planta',start:'Início da vigência',end:'Fim da vigência',person:'Executante',team:'Equipe',kind:'Tipo',
   classes:'Classes',open_24h:'Abertura física',weekdays:'Dias padrão',holidays:'Feriados da jornada padrão',shifts:'Horários padrão',step:'Intervalo em minutos',scale:'Escala'};
  const header=field=>key==='absences'&&field==='start'?'Primeiro dia':key==='absences'&&field==='end'?'Último dia':headers[field];
  const display=(value,field)=>esc(field==='person'?personLabel(value,c.resources):field==='weekdays'?value.map(day=>weekdays[day]).join(', '):
   field==='open_24h'?(value===true?'24 h, todos os dias':'Conforme expediente padrão'):
   field==='shifts'?periodsText(value):field==='holidays'?value.map(date).join(', '):
   ['start','end'].includes(field)?date(value):Array.isArray(value)?value.join(', '):value??'—');
  if(key==='people')return '';
  if(key==='teams')return teamsPanel();
  const editing=can('config');
  const actions=editing?btn(key==='calendar'?'Editar calendário':'Adicionar '+singular,'config-list',key==='calendar'?'calendar':'plus',
   'secondary',`data-id="${key}"`):'';
  const rows=entries.map((record,index)=>[...columns.map(field=>{
   if(key==='boxes'&&field==='id')return esc(boxOption(record))+(record.name&&record.name!==record.id?'<small>'+esc(record.id)+'</small>':'');
   if(field==='team'||key==='teams'&&field==='id')return esc(standardName(record[field]));
   if(key==='people'&&field==='scale')return esc(record.scale?record.scale+' desde '+date(record.cycle_start):'Calendário da oficina');
   if(key==='boxes'&&field==='positions'){
    const names=plantZones().filter(zone=>record.positions?.includes(zone.id)).map(zone=>zone.name);
    // 12.6: a posição só aparece quando diz algo além do nome do box.
    return names.length===1&&searchKey(names[0])===searchKey(record.name||record.id)?'—':esc(names.join(', ')||'Sem posição');
   }
   if(key==='boxes'&&['capacity','start','end'].includes(field))return boxPeriods(record)
    .map((period,i)=>i?'<small>'+display(period[field],field)+'</small>':display(period[field],field)).join('');
   return display(record[field],field);
  }),
   ...(editing&&key!=='calendar'?[btn('Editar','config-list','edit','',`data-id="${key}" data-index="${index}"
    aria-label="Editar ${esc(record.id||personLabel(record.person,c.resources))}"`)]:[])]);
  // Coluna sem nenhum valor (vigência, classes, feriados que ninguém preencheu) não ocupa espaço: aparece quando alguém a usar.
  const plain=cell=>String(cell).replace(/<[^>]*>/g,'').trim();
  const used=columns.map((_,index)=>rows.some(row=>!['','—'].includes(plain(row[index]))));
  const content=rows.length?table([...columns.filter((_,index)=>used[index]).map(header),...(editing&&key!=='calendar'?['']:[])],
   rows.map(row=>row.filter((_,index)=>index>=columns.length||used[index]))):
   '<p class="empty">Nenhum registro cadastrado.</p>';
  const caption=key==='boxes'&&!editing?'A edição do cadastro exige permissão de Cadastros.':
   key==='calendar'?'':fmt(entries.length,0)+' registro(s)';
  return panel(label,content+(key==='boxes'?plantCatalogue(entries):''),actions,caption);
 }

function shiftsPanel(){
 const c=data.config,editable=can('config'),groups=legacyShiftGroups(c);
 const actions=editable?'<div class="actions">'+btn('Adicionar turno','shift-edit','plus','secondary')+
  (groups.length?btn('Aproveitar jornadas atuais','shift-reuse','restore','secondary'):'')+'</div>':'';
 return panel('Turnos',`<p class="panel-copy">Cadastre horários e uma escala opcional. Cada executante informa o início do próprio ciclo.</p>`+
  (groups.length?`<p class="shift-legacy-note">Horários individuais cadastrados para ${pluralize(groups.reduce((total,group)=>total+group.people.length,0),'executante','executantes')}.</p>`:'')+
  shiftCatalogueCards(c,{editable}),actions);
}
function editShift(id=''){
 if(!can('config'))return;
 const c=data.config,revision=data.revision,baseSections={...data.config_sections};
 const entries=c.shift_catalog||[],record=entries.find(row=>row.id===id),editing=Boolean(record);
 if(id&&!record)return;
 const linked=editing?c.resources.people.filter(person=>person.shift_id===id):[];
 pageDetail(editing?'Editar turno · '+esc(record.name):'Adicionar turno',
  `<div class="fields">${input('Nome do turno','shift_name',record?.name||'','text','required maxlength="80" autocomplete="off"','Ex.: Administrativo ou Turno A.')}
   ${input('Escala do turno (opcional)','shift_scale',record?.scale||'','text','maxlength="5" autocomplete="off" list="shift-work-scales"','Ex.: 5x1 são cinco dias de trabalho e um de folga.')}
   <label class="check"><input type="checkbox" name="shift_active"${record?.active!==false?' checked':''}> Disponível para novos vínculos</label></div>`+
  suggestedValues('shift-work-scales',workScales)+
  shiftPeriodEditor(record?.periods)+
  (linked.length?`<p class="shift-impact"><strong>${pluralize(linked.length,'executante vinculado','executantes vinculados')}.</strong> Alterações de horários ou escala valem para todos os vínculos. Para usar a escala do turno, informe o início do ciclo no cadastro de quem estiver sem essa data. O plano aprovado e o histórico são preservados.</p>`:''),
  editing?'Salvar turno':'Cadastrar turno',async fields=>{
   const updated={id:record?.id||'shift_'+newRequestId(),name:validateShiftName(fields.shift_name,c,record?.id),periods:readShiftPeriods(dialog),active:fields.shift_active==='on'};
   const scale=fields.shift_scale?.trim()||'';
   if(editing||scale)updated.scale=scale;
   const catalogue=editing?entries.map(row=>row.id===record.id?updated:row):[...entries,updated];
   await saveConfig({...c,shift_catalog:catalogue},revision,['shifts'],baseSections);
   dialog.close();await load();note(editing?'Turno atualizado. Confira a disponibilidade antes de recalcular a programação.':'Turno cadastrado. Selecione-o nos colaboradores.');
  });
 bindShiftPeriodEditor(dialog,c.calendar.shifts);
}
async function toggleShift(id){
 if(!can('config'))return;
 const c=data.config,revision=data.revision,baseSections={...data.config_sections},record=(c.shift_catalog||[]).find(row=>row.id===id);
 if(!record)return;
 const active=record.active===false;
 await saveConfig({...c,shift_catalog:c.shift_catalog.map(row=>row.id===id?{...row,active}:row)},revision,['shifts'],baseSections);
 await load();note(active?'Turno disponível para novos vínculos.':'Turno desativado para novos vínculos. Colaboradores atuais foram mantidos.');
}
function reuseLegacyShifts(){
 if(!can('config'))return;
 const c=data.config,revision=data.revision,baseSections={...data.config_sections},groups=legacyShiftGroups(c);
 if(!groups.length){note('Não há jornadas individuais para aproveitar.');return;}
 const fields=groups.map((group,index)=>`<fieldset class="actual-group shift-convert-group" data-shift-convert="${index}">
  <legend><label class="check"><input type="checkbox" name="reuse_${index}" checked> Jornada ${index+1} · ${fmt(group.people.length,0)} colaborador(es)</label></legend>
  <p><strong>${esc(periodsText(group.periods))}</strong> · ${esc(shiftDuration(group.periods))}</p>
  <div class="fields">${select('Destino','reuse_target_'+index,[['','Criar novo turno'],...group.matches.map(row=>[row.id,row.name])],group.matches[0]?.id||'')}
   ${input('Nome do novo turno','reuse_name_'+index,'Jornada '+(index+1),'text','maxlength="80" autocomplete="off"')}</div>
  <details><summary>Conferir colaboradores</summary><ul>${group.people.map(person=>`<li>${esc(person.id)} · ${esc(person.name)}</li>`).join('')}</ul></details></fieldset>`).join('');
 pageDetail('Aproveitar jornadas atuais',`<p class="panel-copy">Jornadas iguais foram agrupadas para conferência. Escolha nomes ou turnos existentes com os mesmos horários. Ao salvar, os colaboradores selecionados serão vinculados sem mudar seus horários, escalas ou folgas.</p>${fields}`,'Salvar turnos e vínculos',async form=>{
  const decisions=groups.flatMap((group,index)=>form['reuse_'+index]==='on'?[{key:group.key,target_id:form['reuse_target_'+index],name:form['reuse_name_'+index]}]:[]);
  const next=convertLegacyShifts(c,decisions,()=>'shift_'+newRequestId());
  await saveConfig(next,revision,['shifts','people'],baseSections);
  dialog.close();await load();note('Turnos e vínculos salvos. Os horários atuais foram preservados.');
 });
 for(const fieldset of dialog.querySelectorAll('[data-shift-convert]')){
  const target=fieldset.querySelector('select'),name=fieldset.querySelector('input[type=text]');
  const update=()=>{name.closest('label').hidden=Boolean(target.value);};
  target.addEventListener('change',update);update();
 }
}
function operationalPolicyPanel(){
 const p=data.config.operational_policy||{first_entry:true,combined_entry:true,reservation_minutes:30};
 return panel('Política operacional da oficina',`<form id="operational-policy-form"><div class="fields">
 <label class="wide check"><input type="checkbox" name="first_entry" ${p.first_entry?'checked':''}> Sugerir automaticamente a primeira entrada de reforma</label>
 <label class="wide check"><input type="checkbox" name="combined_entry" ${p.combined_entry?'checked':''}> Permitir confirmar entrada e iniciar na mesma operação</label>
 ${input('Validade da reserva de executantes (minutos)','reservation_minutes',p.reservation_minutes,'number','min="5" max="240" required')}
 </div><p class="panel-copy">Precedências, impedimentos, escalas e vagas continuam obrigatórios para confirmar a entrada.</p><details><summary>Ordem de prioridades operacionais</summary><ol><li>Emergências operacionais</li><li>Continuidade das atividades iniciadas</li><li>${reformPriorityLabel} da frota</li><li>Prioridade dos grupos de equipamentos</li><li>Compromissos da programação semanal</li><li>Atendimento do grupo principal</li><li>Maior tempo de espera</li><li>Atendimento de apoio</li></ol><p class="panel-copy">As reservas válidas e as atividades em execução são preservadas.</p></details><div class="actions"><button class="primary">Salvar política</button></div><p class="notice" role="status"></p></form>`);
}
function settings(){
 const c=data.config;
 const identity=`<form id="identity" data-revision="${data.revision}" data-base="${esc(data.config_sections?.identity||'')}"><div class="fields">${input('Organização','organization',c.organization,'text','maxlength="160" autocomplete="off"','Nome que aparece nas impressões.')}${input('Safra','season',c.season,'text','required maxlength="20" autocomplete="off"','Ex.: 26/27.')}${input('Alerta de prazo (dias corridos)','attention',c.attention,'number','min="1" max="7" required','Atividades que vencem em até esse prazo aparecem como Atenção.')}</div><div class="actions" style="margin-top:12px">${can('config')?'<button class="primary">'+icon('check')+'<span>Salvar identidade</span></button>':''}</div><p class="notice" role="status"></p></form>`;
 const can3d=can('config')||isAdmin();
 const sections=adminSections({
  usuarios:isAdmin()&&can('users')?usersPanel():'',
  dispositivos:isAdmin()&&can('users')?devicesPanel():'',
  exibicao:isAdmin()&&can('config')&&canView('layout')?displayOptionsPanel(data.layout,data.revision,data.layout_base):'',
  equipamentos:classesPanel()+(can('config')?archivedCatalog():''),
  equipes:configurationPanel('teams'),
  turnos:shiftsPanel(),
  boxes:configurationPanel('boxes'),
  calendario:configurationPanel('calendar'),
  ausencias:configurationPanel('absences'),
  politica:isAdmin()&&can('config')?operationalPolicyPanel():'' ,
  metas:targetsPanel(),
  responsaveis:groupOwnersPanel()+groupOwnersPanel('team'),
  identidade:panel('Identidade da safra',identity),
  importacao:can('config')?excelPreviewPanel()+(isAdmin()?namesPanel()+configPackagePanel():''):'',
  'fonte-custos':isAdmin()&&can('config')?panel('Fonte de custos','<div data-source-host="costs"><p role="status">Carregando fonte de custos…</p></div>'):'',
  confiabilidade:can('config')?'<div id="admin-reliability"><p class="empty" role="status">Carregando fontes de confiabilidade…</p></div>':'',
  emails:mailPanel(),
  'tempos-reais':can('config')?panel('Tempos reais por atividade',
   '<p class="panel-copy">Exporte os apontamentos gravados com início, fim, duração corrida e resumo por etapa. A planilha sinaliza registros sem horário e traz a duração aprovada em uma coluna separada.</p>',
   `<a class="file-link" href="/api/actual-times.xlsx" download>${icon('download')}<span>Baixar tempos reais (Excel)</span></a>`):'',
  aparencia3d:can3d?officeLooksPanel():'',
  diagnostico:isAdmin()&&can('config')?diagnosticPanel(data):'',
  base:isAdmin()&&can('config')?dataMaintenancePanel():'',
  perigo:isAdmin()&&can('config')?dangerZone():''
 });
 const current=sections.find(([id])=>id===adminSection())||sections[0];
 if(!current)return '<p class="empty">Nenhuma área de administração liberada para o seu perfil.</p>';
 const links=visibleRoutes([['layout','Layout e Modo TV','palette'],['plant','Planta 3D','workshop'],['history','Histórico de alterações','time'],['performance','Central do sistema','gauge']].filter(([id])=>canView(id)),'',data.layout?.optional_modules);
 const nav=ADMIN_GROUPS.map(([group,items])=>{
  const visible=items.filter(([id])=>sections.some(([key])=>key===id));
  const extra=group==='Sistema'?links:[];
  if(!visible.length&&!extra.length)return '';
  return `<div class="admin-nav-group"><p>${group}</p>${visible.map(([id,label,i])=>{
   const count=adminCount(id);
   return `<a href="#settings/${id}" class="${id===current[0]?'is-current':''}${id==='perigo'?' is-danger':''}" ${id===current[0]?'aria-current="page"':''}>${icon(i)}<span>${esc(label)}</span>${count!==''?`<em>${count}</em>`:''}</a>`;
  }).join('')}${extra.map(([id,label,i])=>`<a href="#${id}" class="is-external">${icon(i)}<span>${esc(label)}</span>${icon('chevronRight')}</a>`).join('')}</div>`;
 }).join('');
 return `<div class="admin-center">
  <nav class="admin-nav no-print" aria-label="Áreas da administração">${nav}</nav>
  <div class="admin-main stack"><section id="cadastro-${current[0]}" class="catalog-section admin-section stack" tabindex="-1" aria-label="${esc(current[1])}">${current[2]}</section></div>
 </div>`;
}
// Central de Administração (12.6): uma área por assunto, agrupada por intenção, com endereço próprio (#settings/<área>).
const ADMIN_GROUPS=[
 ['Pessoas e acesso',[['usuarios','Usuários','users'],['dispositivos','Dispositivos e TVs','tv']]],
 ['Exibição',[['exibicao','Telas, plantas e gráficos','palette']]],
 ['Estrutura da oficina',[['equipamentos','Equipamentos e etapas','truck'],['equipes','Equipes e executantes','users'],['turnos','Turnos','time'],['boxes','Boxes','box'],['calendario','Calendário da oficina','calendar'],['ausencias','Ausências','today']]],
 ['Regras e metas',[['politica','Política operacional','gauge'],['metas','Metas e prazos','gauge'],['responsaveis','Responsáveis','user'],['identidade','Safra','clipboard']]],
 ['Integrações',[['importacao','Importar e padronizar','excel'],['confiabilidade','Confiabilidade · fontes de O.S.','calendar'],['fonte-custos','Fonte de custos','excel'],['emails','E-mails e relatórios','info'],['tempos-reais','Tempos reais','download']]],
 ['Sistema',[['diagnostico','Diagnóstico operacional','alert'],['aparencia3d','Ícones e formatos 3D','cube'],['base','Arquivos e armazenamento','archive'],['perigo','Zona de perigo','alert']]]
];
const ADMIN_LABELS=new Map(ADMIN_GROUPS.flatMap(([,items])=>items.map(([id,label])=>[id,label])));
function adminSections(bodies){return ADMIN_GROUPS.flatMap(([,items])=>items).map(([id,label])=>[id,label,bodies[id]||'']).filter(([,,body])=>body);}
function adminSection(){
 const [route,section]=location.hash.slice(1).split('/');
 if(route==='settings'&&section&&ADMIN_LABELS.has(section))return section;
 return lastAdminSection||(isAdmin()&&can('users')?'usuarios':'equipamentos');
}
let lastAdminSection='';
function openAdminSection(id){if(ADMIN_LABELS.has(id)){lastAdminSection=id;location.hash='settings/'+id;}}
function adminCount(id){
 const r=data.config.resources;
 const n={usuarios:data.users?.length,equipamentos:equipmentCatalog().length,equipes:r.teams?.length,turnos:data.config.shift_catalog?.length||0,boxes:r.boxes?.length,ausencias:r.absences?.length}[id];
 return Number.isFinite(n)?fmt(n,0):'';
}
function dangerZone(){
 return `<div class="danger-zone stack"><p class="danger-intro">${icon('alert')}<span><strong>Ações que apagam ou retiram dados.</strong> Faça uma cópia de segurança antes (PCM Server → Dados e backups → Fazer backup agora). Tudo fica registrado no histórico.</span></p>${catalogResetPanel()}</div>`;
}

function editClassWindow(cls){
 const revision=data.revision, rule=data.config.class_rules[cls]||{};
 pageDetail('Período de planejamento · '+esc(cls),
  '<div class="fields">'+input('Início permitido','earliest',rule.earliest,'date')+
  input('Fim permitido','latest',rule.latest,'date')+
  input('Prioridade da classe','priority',rule.priority,'number','min="0" max="100" step="1"')+'</div>'+
  '<p class="panel-copy">As atividades que usam o período da classe serão atualizadas para as próximas simulações. O planejamento aprovado continua disponível para comparação.</p>',
  'Salvar período',async fields=>{
   const result=await api('class-window',{...fields,class:cls,revision});
   dialog.close();await load();
   note('Período salvo.'+(result.activities?' Atividades atualizadas · '+fmt(result.activities,0)+'.':''));
  });
}
// Classes operacionais no desenho de Atrasos por grupo: período, frotas e etapas de manutenção de cada classe num só cartão.
// As frotas e as etapas ficam recolhidas dentro do cartão; abrir uma delas não fecha a outra.
function structureStage(row,dayHours){
 const box=row.box_mode==='group'?'Box do grupo':standardName(row.box)||'';
 const numbers=[['Backlog',fmt(row.backlog,2)+' h'],['Duração',fmt(row.days*dayHours,2)+' h'],['Pessoas',row.crew],['Esforço',fmt(row.effort,2)+' HH']];
 const tags=[dependencyText(row).replaceAll('\n','; ')&&'Predecessoras: '+dependencyText(row).replaceAll('\n','; '),box&&'Box: '+box,
  row.mandatory&&'Obrigatória',row.preparation&&'Preparação'].filter(Boolean);
 return `<li class="structure-stage"><span class="structure-stage-number" title="Etapa ${esc(row.stage)}">${esc(row.stage)}</span>
  <div class="structure-stage-title"><strong>${esc(row.activity)}</strong><small>${esc([row.system,row.sector].filter(Boolean).join(' · '))}</small></div>
  <dl class="structure-stage-facts">${numbers.map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(String(value))}</dd></div>`).join('')}</dl>
  ${tags.length?`<p class="structure-stage-tags">${tags.map(tag=>`<span class="chip muted">${esc(tag)}</span>`).join('')}</p>`:''}
  ${btn('Editar','maintenance-entry','edit','small-action',`data-id="${esc(row.stage)}" data-class="${esc(row.cls)}" aria-label="Editar etapa ${esc(row.stage)} de ${esc(row.cls)}"`)}</li>`;
}
function structureFleet(row,editing){
 return `<li class="structure-stage structure-fleet"><strong>${esc(row.fleet)}</strong><span>${esc(row.equipment)}</span><small>${esc(row.group)}</small>
  ${editing?btn('Editar','equipment','edit','small-action',`data-id="${esc(row.fleet)}" aria-label="Editar equipamento ${esc(row.fleet)}"`):''}</li>`;
}
function classesPanel(){
 const editing=can('config');
 const fleets=equipmentCatalog();
 const templates=editing?(data.maintenance_structure||[]):[];
 const rules=editing?(data.config.class_rules||{}):{};
 const classes=unique([...fleets.map(row=>row.class),...templates.map(row=>row.cls),...Object.keys(rules)]).filter(Boolean)
  .sort((a,b)=>a.localeCompare(b,'pt-BR'));
 const selected=classes.includes(filters().structureClass)?filters().structureClass:'';
 const filter=select('Classe operacional','structureClass',classes,selected,'Todas as classes');
 const dayHours=shiftHours(data.config.calendar);
 const shown=classes.filter(name=>!selected||name===selected);
 const cell=(label,value,detail='')=>`<div class="group-row-cell"><small>${label}</small><b>${value}</b>${detail?`<small>${detail}</small>`:''}</div>`;
 const groups=shown.map((name,index)=>{
  const own=fleets.filter(row=>row.class===name), stages=templates.filter(row=>row.cls===name), rule=rules[name]||{};
  const fleetKey='frotas|'+name, stageKey='estrutura|'+name;
  const fleetOpen=Boolean(selected)&&own.length&&!stages.length||openGroups.has(fleetKey), stageOpen=Boolean(selected)&&stages.length>0||openGroups.has(stageKey);
  const toggle=(label,count,key,id,open)=>btn(label+' ('+fmt(count,0)+')','structure-stages','chevron','secondary group-fleets-toggle',
   `data-id="${esc(key)}" aria-expanded="${open}" aria-controls="${id}" aria-label="${label} da classe ${esc(name)}"`);
  const period=[rule.earliest&&'a partir de '+date(rule.earliest),rule.latest&&'até '+date(rule.latest)].filter(Boolean).join(' · ');
  const groupsOf=unique(own.map(row=>row.group).filter(Boolean));
  return `<li class="group-row structure-group" data-class="${esc(name)}">
   <div class="group-row-main">
    <span class="group-row-pos" aria-hidden="true">${index+1}</span>
    <div class="group-row-name"><strong>${esc(name)}</strong>${groupsOf.length?`<small>${esc(groupsOf.join(', '))}</small>`:''}</div>
    ${cell('Frotas',fmt(own.length,0))}
    ${editing?cell('Período',period?'':'Sem limite',period?esc(period)+(rule.priority!=null?' · prioridade '+rule.priority:''):rule.priority!=null?'Prioridade '+rule.priority:''):''}
    ${editing?cell('Etapas',fmt(stages.length,0),stages.length?fmt(stages.reduce((sum,row)=>sum+row.backlog,0),1)+' h · '+fmt(stages.reduce((sum,row)=>sum+row.effort,0),1)+' HH':'Sem estrutura'):''}
    <div class="structure-actions">
     ${editing?btn('Período','class-window','calendar','secondary',`data-class="${esc(name)}" aria-label="Editar período de ${esc(name)}"`):''}
     ${own.length?toggle('Frotas',own.length,fleetKey,'structure-fleets-'+index,fleetOpen):''}
     ${stages.length?toggle('Etapas',stages.length,stageKey,'structure-stages-'+index,stageOpen):''}
    </div>
   </div>
   ${own.length?`<div class="group-fleets structure-fleets" id="structure-fleets-${index}"${fleetOpen?'':' hidden'}><ol class="structure-stage-list">${own.map(row=>structureFleet(row,editing)).join('')}</ol></div>`:''}
   ${stages.length?`<div class="group-fleets structure-stages" id="structure-stages-${index}"${stageOpen?'':' hidden'}><ol class="structure-stage-list">${stages.map(row=>structureStage(row,dayHours)).join('')}</ol></div>`:''}</li>`;
 }).join('');
 const body=classes.length?'<div class="filters" id="structure-filters">'+filter+'</div>'+
  '<p class="print-context">'+esc(selected||'Todas as classes')+'</p><ol class="group-rank structure-rank">'+groups+'</ol>':
  '<p class="empty">Cadastre um equipamento ou importe a aba ESTRUTURA_MANUTENÇÃO do Excel.</p>';
 const actions=editing?'<div class="actions">'+btn('Cadastrar equipamento','equipment','plus','secondary')+
  btn('Cadastrar etapa da classe','maintenance-entry','plus','secondary')+'</div>':'';
 return panel('Classes, equipamentos e etapas',body,actions,classes.length?
  fmt(fleets.length,0)+' equipamentos em '+fmt(classes.length,0)+' classes'+(editing?' · '+fmt(templates.length,0)+' etapas de manutenção. O período limita as próximas simulações; datas em branco deixam o limite aberto.':'.'):'');
}
function archivedCatalog(){
 const equipment=(data.config.equipment||[]).filter(row=>row.archived);
 const closedFleets=new Set(equipment.map(row=>row.fleet));
 const activities=(data.archived_tasks||[]).filter(row=>!closedFleets.has(row.fleet));
 const rows=[...equipment.sort(compareFleetRows).map(row=>[row.fleet,row.equipment,'equipment']),
  ...activities.sort(compareFleetRows).map(row=>[row.id,row.sector,'activity'])].map(([id,label,kind])=>[
  esc(id),esc(label),btn('Restaurar','catalog-restore','restore','',`data-id="${esc(id)}" data-kind="${kind}" aria-label="Restaurar ${esc(id)}"`)]);
 if(!rows.length)return '';
 return panel('Cadastros arquivados',table(['Frota ou atividade','Descrição','Ação'],rows));
}

function generatedPlanningSummary(source){
 const sim=source==='simulation'?simulation.result:source==='baseline'?data.baseline?.plan:null;
 const baseRows=sim?sim.rows:selectedPlanTasks();
 const missing=sim?.errors??[];
 const groups=new Map();
 for(const row of [...baseRows,...missing]){
  const key=JSON.stringify([row.class,row.group]);
  if(!groups.has(key))groups.set(key,{cls:row.class,group:row.group,fleets:new Set(),entries:[],
    activities:0,backlog:0,effort:0,earliest:'',latest:'',first:'',finish:'',outside:sim?0:null,pending:sim?0:null});
  const item=groups.get(key);
  item.entries.push(row);
  item.fleets.add(row.fleet);
  item.activities++;
  item.backlog+=row.backlog;
  item.effort=row.duration==null||row.crew==null||item.effort==null?null:item.effort+row.duration*row.crew;
  if(row.earliest&&(!item.earliest||row.earliest<item.earliest))item.earliest=row.earliest;
  if(row.latest&&row.latest>item.latest)item.latest=row.latest;
  if(row.start&&(!item.first||row.start<item.first))item.first=row.start;
  if(row.end&&row.end>item.finish)item.finish=row.end;
  if(sim&&outsidePlanningWindow(row))item.outside++;
  if(sim&&row.reason)item.pending++;
 }
 return [...groups.values()].map(item=>({...item,fleets:item.fleets.size,
  situation:sim?(item.pending||item.outside?'Revisar programação':'Programada'):'Escopo cadastrado'}))
  .sort((a,b)=>a.cls.localeCompare(b.cls,'pt-BR'));
}
function summaryFilters(source){
 const config=filters('summary');
 (config.bySource??={})[source]??={};
 return config.bySource[source];
}
function planningSummary(){
 const sources=[];
 const currentScenario=simulation.id&&simulation.parent===(data.baseline?.id??null)&&simulation.revision===data.revision;
 if(data.baseline&&!currentScenario)sources.push(['baseline','Planejamento aprovado']);
 if(simulation.id)sources.push(['simulation','Cenário gerado no site']);
 if(data.baseline&&currentScenario)sources.push(['baseline','Planejamento aprovado']);
 sources.push(['scope','Escopo atual do planejamento']);
 const source=sources.some(([id])=>id===filters().summarySource)?filters().summarySource:sources[0][0];
 const pending=source==='simulation'&&!simulation.result;
 const all=pending?[]:generatedPlanningSummary(source);
 const groups=unique(all.map(row=>row.group)), classes=unique(all.map(row=>row.cls||row.class));
 const recorte=summaryFilters(source);
 const group=groups.includes(recorte.summaryGroup)?recorte.summaryGroup:'';
 const cls=classes.includes(recorte.summaryClass)?recorte.summaryClass:'';
 const label=sources.find(([id])=>id===source)[1];
 const controls='<div class="filters" id="summary-filters">'+select('Fonte do resumo','summarySource',sources,source)+
  select('Grupo de frotas','summaryGroup',groups,group,'Todos os grupos')+
  select('Classe do resumo','summaryClass',classes,cls,'Todas as classes')+'</div>'+
  '<p class="print-context">'+esc([label,group,cls].filter(Boolean).join(' · '))+'</p>';
 if(pending)return controls+planningResult();
 const rows=all.filter(row=>(!group||row.group===group)&&(!cls||row.cls===cls));
 const numberOrDash=(n,d=1)=>n==null?'—':fmt(n,d);
 const total=key=>rows.some(row=>row[key]!=null)?sum(rows.map(row=>row[key]??0)):null;
 const hour=(n,unit='h')=>n==null?'—':fmt(n,2)+' '+unit;
 const scheduled=source!=='scope';
 const fields=['Classe operacional','Grupo de frotas','Frotas','Início da janela','Fim da janela',
  'Atividades','Backlog (h)','Esforço (HH)'];
 if(scheduled)fields.push('Início programado','Término programado','Fora da janela');
 if(source==='simulation')fields.push('Pendentes');
 fields.push('Situação','');
 const values=rows.map(row=>[esc(row.cls),esc(row.group),numberOrDash(row.fleets,0),date(row.earliest),date(row.latest),
  numberOrDash(row.activities,0),numberOrDash(row.backlog,2),numberOrDash(row.effort,2),
  ...(scheduled?[recordedDateTime(row.first),recordedDateTime(row.finish),numberOrDash(row.outside,0)]:[]),
  ...(source==='simulation'?[numberOrDash(row.pending,0)]:[]),esc(row.situation),
  btn('Ver frotas','summary-detail','list','',`data-source="${source}" data-class="${esc(row.cls)}" data-group="${esc(row.group)}"`)]);
 const context=source==='baseline'?'Planejamento aprovado · Versão '+data.baseline.id+'.':
  source==='simulation'?'Cenário gerado em Planejamento · '+(simulation.state==='blocked'?'Com atividades pendentes':
   simulation.revision!==data.revision||simulation.parent!==(data.baseline?.id??null)?'Requer novo cálculo':'Aguardando aprovação')+'.':
  'Frotas e etapas selecionadas no Planejamento.';
 const effortGroups=rows.filter(row=>row.effort!=null).length;
 const effortHint=effortGroups===rows.length?'Horas-homem':`Subtotal · ${effortGroups}/${rows.length} grupos com esforço estimado`;
 return controls+`<p class="notice" role="status">${esc(context)}</p>`+
  '<div class="grid kpis planning-metrics">'+
  kpi('Frotas no recorte',numberOrDash(total('fleets'),0),rows.length+' classes / grupos','truck')+
  kpi('Atividades',numberOrDash(total('activities'),0),'Etapas por frota','checklist')+
  kpi('Backlog',hour(total('backlog')),'Carga das atividades','gauge')+
  kpi('Esforço estimado',hour(total('effort'),'HH'),effortHint,'users')+
  '</div>'+panel('Resumo por classe operacional',
   rows.length?'<div class="wide-report">'+table(fields,values)+'</div>':'<p class="empty">Nenhuma classe corresponde ao recorte da fonte selecionada.</p>',
   rows.length?'':btn('Limpar filtros','summary-clear','clear','secondary'),
   'Backlog é a carga cadastrada. O esforço em HH multiplica duração e número de executantes. Os limites da janela abrangem todo o grupo.');
}
function planningSummaryDetail(source,cls,group){
 const item=generatedPlanningSummary(source).find(row=>row.cls===cls&&row.group===group);
 if(!item)return;
 const rows=resultGroups({rows:item.entries,errors:[]},'fleet').map(([fleet,details])=>[
  '<strong>'+esc(fleet)+'</strong><small>'+esc(details.rows[0].equipment)+'</small>',
  details.rows.map(row=>esc(activityTitle(row))).join('<br>'),
  fmt(details.hours,2)+' h',...(source==='scope'?[]:[recordedDateTime(details.finish)])
 ]);
 pageDetail(esc(cls),`<p class="panel-copy">${esc(group)} · ${item.fleets} frota(s) · ${item.activities} atividade(s)</p>
  ${table(['Frota e equipamento','Atividades','Backlog',...(source==='scope'?[]:['Fim programado'])],rows)}`);
}

let historyQuery={}, historyTokens=[0], historyRequest=0, historyResult=null;
const historyEntity=value=>value==='Baseline'?'Planejamento aprovado':value;
const historyLabels={actor:'Usuário',entity:'Registro',action:'Ação'};
const historyOptions=(field,options)=>options.map(value=>[value,field==='entity'?historyEntity(value):field==='actor'?userName(value):value]);
function historyRows({result,query,index}){
 const tableRows=result.events.map(row=>[dateTime(row.stamp),esc(userName(row.actor)),esc(historyEntity(row.entity)),
  esc(row.record_key),esc(row.action),btn('Ver alterações','history-detail','list','',`data-id="${row.id}"`)]);
 const summary=[...Object.keys(historyLabels).filter(key=>query[key]).map(key=>historyLabels[key]+' '+(key==='entity'?historyEntity(query[key]):key==='actor'?userName(query[key]):query[key])),
  query.from&&'Desde '+date(query.from),query.to&&'Até '+date(query.to),query.reference&&'Referência '+query.reference].filter(Boolean);
 return `<p class="panel-copy">Página ${index} · ${pluralize(result.events.length,'evento exibido','eventos exibidos')}${summary.length?' · '+esc(summary.join(' · ')):''}</p>
  ${table(['Data e hora','Usuário','Registro','Identificação','Ação',''],tableRows)}
  <div class="actions">${index>1?btn('Página anterior','history-back','arrow'):''}
   ${result.next?btn('Próxima página','history-more','arrow','',`data-id="${result.next}"`):''}</div>`;
}
function history(){
 const controls=Object.entries(historyLabels).map(([key,label])=>select(label,key,historyOptions(key,historyResult?.result.options[key]??[]),historyQuery[key],'Todos')).join('');
 return panel('Alterações registradas',`<form class="filters" id="history-filters">${controls}
  ${input('De','from',historyQuery.from||'','date')}${input('Até','to',historyQuery.to||'','date')}
  ${input('Referência do registro','reference',historyQuery.reference||'','search','maxlength="120"')}
  ${btn('Limpar','history-clear')}<p class="notice" role="alert"></p></form>
  <p id="history-status" class="panel-copy" role="status">Carregando histórico…</p>
  ${btn('Tentar novamente','history-retry','','secondary','id="history-retry" hidden')}
  <div id="history-data">${historyResult?historyRows(historyResult):''}</div>`,
  '', 'Consulte por data da oficina, usuário e referência. Abra um evento para conferir os campos alterados.');
}
async function renderHistory(){
 const id=++historyRequest;
 const node=document.querySelector('#history-data');
 const status=document.querySelector('#history-status'),retry=document.querySelector('#history-retry');
 if(!node||!status)return;
 const query={...historyQuery},index=historyTokens.length;
 const args=new URLSearchParams(query);
 args.set('before',historyTokens.at(-1));
 status.textContent='Atualizando histórico…';retry.hidden=true;node.setAttribute('aria-busy','true');
 for(const button of node.querySelectorAll('[data-action="history-back"],[data-action="history-more"]'))button.disabled=true;
 try{
  const result=await api('history?'+args);
  if(!node.isConnected||id!==historyRequest)return;
  historyResult={result,query,index};
  const form=document.getElementById('history-filters');
  for(const key of Object.keys(historyLabels)){
   const control=form.elements.namedItem(key),value=control.value;
   control.replaceChildren(new Option('Todos',''),...historyOptions(key,result.options[key]).map(([value,label])=>new Option(label,value)));
   control.value=value;
  }
  node.innerHTML=historyRows(historyResult);
  status.textContent=result.events.length?'Histórico atualizado.':'Nenhum evento neste recorte.';
 }catch(error){
  if(!node.isConnected||id!==historyRequest)return;
  status.textContent=error.message+(historyResult?' A tabela mantém a última consulta.':'');
  retry.hidden=false;
 }finally{if(node.isConnected&&id===historyRequest)node.removeAttribute('aria-busy');}
}
async function historyDetail(id){
 const event=await api('history/detail?id='+encodeURIComponent(id));
 const {changes,more}=historyChanges(event.before_data,event.after_data);
 const rows=changes.map(({label,before,after})=>[esc(label),esc(historyValue(before)),esc(historyValue(after))]);
 const showKeys=(_,value)=>value&&typeof value==='object'&&!Array.isArray(value)?Object.fromEntries(
  Object.entries(value).map(([key,item])=>[key.replace('baseline','planejamento_aprovado'),item])):value;
 const render=value=>value?'<pre class="history-values">'+esc(JSON.stringify(value,showKeys,2))+'</pre>':'<p class="panel-copy">Sem valor nesta versão.</p>';
 pageDetail(esc(historyEntity(event.entity))+' · '+esc(event.record_key),'<p>'+esc(userName(event.actor))+' · '+dateTime(event.stamp)+' · '+esc(event.action)+
  '</p><h3>Campos alterados</h3>'+table(['Campo','Antes','Depois'],rows,'Nenhuma diferença de valor neste evento.')+
  (more?'<p class="panel-copy">Consulte os dados técnicos para ver os demais campos.</p>':'')+
  '<details><summary>Dados técnicos completos</summary><div class="history-pair"><section><h3>Antes</h3>'+render(event.before_data)+
  '</section><section><h3>Depois</h3>'+render(event.after_data)+'</section></div></details>','');
}
function removeSimulation(){
 const id=simulation.id;
 confirmBox('Descartar cenário','<p>Descartar este cenário salvo? O histórico registrará a operação.</p>','Descartar cenário',async()=>{
  simulation=await api('simulation',{action:'delete',id,confirmed:true});
  dialog.close();
  delete filters('summary').summarySource;
  render();
  note('Cenário descartado.');
 });
}
function clearPlanning(){
 if(!isAdmin()||!can('approve'))return;
 const baseline=data.baseline?.id??null, revision=data.revision;
 modal('Excluir todo o planejamento',
  '<p>Esta ação retira a programação vigente e descarta os cenários de todos os usuários. As versões anteriores ficam no histórico. Cadastros, posições e apontamentos continuam disponíveis.</p>'+
  input('Digite EXCLUIR PLANEJAMENTO','confirmation','','text','required pattern="EXCLUIR PLANEJAMENTO" autocomplete="off"'),
  'Confirmar exclusão',async obj=>{
   await api('planning-clear',{baseline,revision,confirmation:obj.confirmation});
   simulation={};
   delete filters('planning').sequence;
   delete filters('planning').extraWeeks;
   pageFilters.delete('week');
   pageFilters.delete('summary');
   dialog.close();
   await load();
   note('Programação vigente retirada.');
  });
}

function syncPaused(){
 if(tvMode)return false;
 if(mailTestRunning&&page()==='settings'&&adminSection()==='emails')return true;
 if(page()==='performance'&&(monitorPaused||document.activeElement?.closest('.monitor-panel,.monitor-toolbar,.system-tabs')))return true;
 return dialog.open||!!document.querySelector('.maintenance-command[open],#routine-view .agenda-drawer:has(#routine-form),#routine-view .agenda-drawer:has(#agenda-fleet-search),.rel-settings[data-dirty]:focus-within,#routine-view[data-routine-pending=true],#routine-view[data-routine-dragging=true]')||activitySaves.size>0||[...root.querySelectorAll('main form')].some(form=>editedForms.has(form)&&savingForm(form))||
  document.activeElement?.matches('#filters input[type="search"]')||
  (page()==='office'&&(sceneStop?.isInteracting()||flowDragging()))||page()==='plant'||
  (page()==='planning'&&(planningDrag||['running','cancelling'].includes(simulation.state)));
}
const timeOf=value=>new Date(value).toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'});
function paintSync(){
 const status=document.querySelector('#data-sync-status');
 if(!status)return;
 paintOutbox();
 const period=refreshMs()/1000;
 const seconds=Math.max(0,Math.min(period,Math.ceil((syncDue-Date.now())/1000)));
 const countdown=Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');
 // Texto curto no cabeçalho; a frase completa fica na dica (title).
 let text='Atualiza em '+countdown, full='Próxima atualização em '+countdown;
 if(syncPending)text=full='Consultando o servidor…';
 else if(syncPaused())text='Pausada',full='Atualização pausada durante o uso desta tela';
 else if(syncState?.error)text='Sem conexão · '+countdown,full='Servidor indisponível · Nova tentativa em '+countdown;
 const last=syncState?.at?' · '+timeOf(syncState.at):'', lastFull=syncState?.at?' · Última consulta: '+dateTime(syncState.at):'';
 if(status.textContent!==text+last)status.textContent=text+last;
 if(status.title!==full+lastFull)status.title=full+lastFull;
 document.querySelector('#data-sync-progress').value=period-seconds;
}
function activityTimeChanged(previous,current){
 if(!previous)return false;
 const crossed=value=>{
  if(dateKey(value)!==data.today||!recordHour(value))return false;
  const time=localMoment(value);
  return time>previous&&time<=current;
 };
 const showingFleets=page()==='actions';
 return plan().some(row=>activityOpen(getActual(row.id))&&
  (crossed(approvedDeadline(row))||(showingFleets&&crossed(approvedStart(row)))))||
  Object.values(data.actual).some(row=>crossed(row.actual_start)||crossed(row.actual_end));
}
async function refreshData(automatic=false){
 if(!data||dialog.open||syncPending||
    (automatic&&(document.hidden||syncPaused()||(tvMode&&!tvMode.preferences.refreshEnabled))))return;
 if(!automatic&&unsavedForms().length&&!confirm('Atualizar os dados e descartar as alterações ainda não salvas nesta tela?'))return;
 const timing=browserPerformance.start('refresh',automatic?'automatic':'manual',{mode:performanceMode()});let ok=true;
 syncPending=true;
 paintSync();
 const previous=data;
 const element=document.querySelector('#content');
 const stillViewing=()=>element?.isConnected&&data===previous&&!dialog.open&&
  (!automatic||(!document.hidden&&!syncPaused()&&(!tvMode||tvMode.preferences.refreshEnabled)));
 try{
  const update=await requestState(AbortSignal.timeout(10000),automatic);
  if(!stillViewing()){deltaRaw=null;deltaTag='';return;}
  const now=new Date(), crossed=activityTimeChanged(syncState?.at,now);
  syncState={at:now,error:false};
  syncDue=Date.now()+refreshMs();
  const scheduleChanged=tvMode&&JSON.stringify(tvPrefs().playlist)!==JSON.stringify(tvMode.preferences.playlist);
  if(update||crossed||scheduleChanged||!automatic){
   const view=sceneStop?.getView?.();
   const height=window.scrollY;
   const focused=document.activeElement?.closest('[data-action]');
   if(update){data=update.state;stateTag=update.tag;applyLayout(effectiveLayout());rememberLayout(effectiveLayout());setClassLooks(data.config?.office_looks?.classes);if(tvMode){const previous=tvMode.preferences;tvMode.preferences=tvPrefs();if(previous.autoplay!==tvMode.preferences.autoplay)tvMode.playing=tvMode.preferences.autoplay;if(JSON.stringify(previous.durations)!==JSON.stringify(tvMode.preferences.durations))restartTvTimer();syncDue=Date.now()+refreshMs();}}
   if(tvMode&&scheduleChanged&&!update){tvMode.preferences=tvPrefs();restartTvTimer();}
   cache.clear();
   if(simulation.id&&!data.draft_id)simulation={};
   if(tvMode&&!tvMode.preferences.playlist.includes(tvMode.section)){const first=tvMode.preferences.playlist[0];if(first)showTvPage(first);else{tvMode=null;render(view);}}else render(view);
   window.scrollTo(0,height);
   if(focused){
    const target=[...root.querySelectorAll('[data-action]')].find(el=>
     el.dataset.action===focused.dataset.action&&el.dataset.id===focused.dataset.id&&el.dataset.ganttKind===focused.dataset.ganttKind);
    if(target&&focused.dataset.ganttFocusDay){
     const day=focused.dataset.ganttFocusDay;
     target.dataset.ganttFocusDay=day<target.dataset.firstDay?target.dataset.firstDay:day>target.dataset.lastDay?target.dataset.lastDay:day;
    }
    target?.focus({preventScroll:true});
   }
  }else if(page()==='actions'&&!tvMode){
   void loadBoxTimes(element);
  }else if(tvMode&&page()==='costs'&&Date.now()-(costRead?.at||0)>=COST_TTL){
   void hydrateCosts(element);
  }
 }catch(error){
  ok=false;
  if(!stillViewing())return;
  if(error.status===401){
   clearSession();
   note('Sessão encerrada. Entre para acompanhar a atualização dos dados.');
   return;
  }
  syncState={at:syncState?.at,error:true};
  syncDue=Date.now()+refreshMs();
  if(!automatic)note(error.message);
 }finally{
  browserPerformance.finish(timing,{ok});
  syncPending=false;
  paintSync();
 }
}
async function reloadRoutine(){
 const height=window.scrollY, origin=location.hash;
 try{await load(undefined,AbortSignal.timeout(10000));}
 catch(error){if(error.status===401)clearSession();throw error;}
 if(location.hash===origin)window.scrollTo(0,height);
}
for(const event of ['input','change']){
 root.addEventListener(event,e=>{
  const field=e.target;
  if(field.matches?.('[data-block-toggle]'))syncBlockToggle(field.form,'change');
  if(field.matches?.('[data-tv-scope],[data-tv-search]'))return;
  if(field.id==='layout-form'||field.form?.id==='layout-form'){
   const form=field.form||field;editedForms.add(form);layoutPreview(form,e);return;
  }
  if(field.form?.id==='display-options-form')return;
  if(field.form?.id==='simulation'&&['planMode','boxPriority'].includes(field.name)){
   filters('planning')[field.name]=field.value;
   const button=document.querySelector('[data-action="planning-resequence"]');
   if(button)button.disabled=['running','cancelling'].includes(simulation.state)||
    !canRecalculatePlanning(planningSequence().changed);
  }
  if(field.form&&!liveFilterForms.has(field.form.id)&&savingForm(field.form)){editedForms.add(field.form);paintSync();paintUnsaved();}
 });
}
window.addEventListener('online',()=>void flushNow());
setInterval(()=>{if(data&&!document.hidden)void flushNow();},20000);
setInterval(()=>{
 if(data&&!document.hidden){
  const now=Date.now();
  if(now>=syncDue&&(!tvMode||tvMode.preferences.refreshEnabled))void refreshData(true);
  if(tvMode?.playing&&now>=tvMode.nextAt&&!syncPaused()&&!syncPending&&!dialog.open&&!root.querySelector('.tv-options[open]')){
   if(now>=(tvMode.holdUntil||0))tvAdvance(1);
   else tvMode.nextAt=tvMode.holdUntil;
  }
 }
 paintSync();
 paintTv();
},1000);

const monitorReading=()=>({sample:null,error:'',due:0,request:null});
const monitor={performance:monitorReading(),security:monitorReading()};
let monitorPaused=false,securityQuery={},systemMonitorTab='health';
const systemTitles={health:'Saúde',automations:'Automações',access:'Acessos',performance:'Desempenho'};
function monitorSections(){
 const editing=pageEditor.binding(contentPage());
 const config=editing?editing.content:data.layout?.page_content,role=editing?editing.role:data.role;
 return Object.entries(systemTitles).filter(([key])=>(key!=='access'||canView('security'))&&
  (key!=='automations'||canView('settings')&&can('config')&&!data.scope)&&
  pageBlockShown(config,role,'performance','system-'+key));
}
function monitorBody(kind,reading,section=kind){
 const status=reading.error?('<p role="status" class="notice">'+esc((reading.sample?'Leitura anterior preservada. ':'')+reading.error)+
  ' Use Atualizar agora para consultar de novo.</p>'):'';
 const view={health:systemHealthView,automations:systemAutomationsView,
  performance:sample=>performanceView(sample,browserPerformance.snapshot()),
  security:sample=>securityView(sample,{embedded:page()==='performance',query:securityQuery})};
 const body=reading.sample?view[section](reading.sample):
  reading.error?'':'<p class="panel-copy">Aguardando a primeira leitura…</p>';
 return status+body;
}
function monitorPanel(kind,label,section=kind){
 return `<div id="${section}-root" class="monitor-panel" data-monitor-sample="${kind}" data-monitor-section="${section}"
  role="region" aria-label="${label}">${monitorBody(kind,monitor[kind],section)}</div>`;
}
function monitorToolbar(){
 return '<div class="actions monitor-toolbar">'+btn(monitorPaused?'Retomar atualização':'Pausar atualização','monitor-pause','pause','secondary',`aria-pressed="${monitorPaused}"`)+
  btn('Atualizar agora','monitor-refresh','restore','secondary')+
  btn('Consultar logs','monitor-logs','list','secondary')+
  '<span class="panel-copy" data-monitor-status role="status">'+(monitorPaused?'Atualização automática pausada.':'Atualização automática a cada 10 segundos.')+'</span></div>';
}
function performancePage(){
 const sections=monitorSections();
 if(!sections.length)return '<p class="notice">As seções da Central estão ocultas no layout deste perfil.</p>';
 if(!sections.some(([key])=>key===systemMonitorTab))systemMonitorTab=sections[0][0];
 return monitorToolbar()+`<div class="system-tabs segmented" role="tablist" aria-label="Seções da Central do sistema">${sections.map(([key,label])=>
  `<button type="button" role="tab" id="system-tab-${key}" data-action="monitor-tab" data-id="${key}" aria-controls="system-panel-${key}"
   aria-selected="${key===systemMonitorTab}" tabindex="${key===systemMonitorTab?0:-1}">${label}</button>`).join('')}</div>
  <div class="system-panels">${sections.map(([key,label])=>`<section role="tabpanel" class="system-tabpanel" id="system-panel-${key}" data-pcm-block="system-${key}"
   aria-labelledby="system-tab-${key}" tabindex="0"${key===systemMonitorTab?'':' hidden'}>
   ${key==='access'?monitorPanel('security','Segurança e tráfego'):monitorPanel('performance',label,key)}</section>`).join('')}</div>`;
}
function securityPage(){return monitorToolbar()+monitorPanel('security','Central de segurança');}
function selectMonitorTab(key){
 const chosen=document.getElementById('system-tab-'+key);
 if(!chosen)return;
 systemMonitorTab=key;
 for(const tab of document.querySelectorAll('.system-tabs [role="tab"]')){
  const active=tab===chosen;
  tab.tabIndex=active?0:-1;tab.setAttribute('aria-selected',String(active));
  document.getElementById(tab.getAttribute('aria-controls')).hidden=!active;
 }
 chosen.focus({preventScroll:true});
 if(key==='access'&&!monitor.security.sample)void loadSecurity();
}
function openMonitorDetail(key){
 const row=systemMonitorDetails(monitor.performance.sample,key);
 if(!row)return;
 const link=row.route&&canView('settings')&&can('config')?
  btn(row.route==='emails'?'Abrir E-mails e relatórios':'Abrir configuração e histórico','monitor-related','arrow','secondary',`data-id="${esc(row.route)}"`):'';
 pageDetail(esc(row.name),`<p class="notice">${esc(row.status)}${row.stamp?' · '+esc(systemTime(row.stamp)):''}</p>
  <p>${esc(row.detail||'Aguardando a leitura do servidor.')}</p>
  ${row.reference?`<p class="panel-copy">Referência ${esc(row.reference)}</p>`:''}
  ${row.finished?`<p class="panel-copy">Término ${esc(systemTime(row.finished))}</p>`:''}
  ${row.next?`<h3>Próxima ação</h3><p>${esc(row.next)}</p>`:''}<div class="actions">${link}</div>`);
}
function openMonitorLogs(){
 const access=document.getElementById('system-tab-access')?btn('Abrir eventos de acesso','monitor-tab','list','secondary','data-id="access"'):'';
 const automations=document.getElementById('system-tab-automations')?btn('Abrir automações recentes','monitor-tab','list','secondary','data-id="automations"'):'';
 pageDetail('Consultar logs',`<p>Esta Central mostra eventos de acesso e resultados de automações conforme as permissões do perfil.</p>
  <div class="actions">${access}${automations}</div><h3>Logs do servidor</h3>
  <p>No computador servidor, abra PCM Server → Manutenção → Visualizar logs. Use o log do supervisor para comunicação e o log de backup para cópias e réplicas.</p>`);
}
document.addEventListener('keydown',event=>{
 const selected=event.target.closest('.system-tabs [role="tab"]');
 if(!selected||!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
 const tabs=[...selected.parentElement.querySelectorAll('[role="tab"]')],index=tabs.indexOf(selected);
 const next=event.key==='Home'?0:event.key==='End'?tabs.length-1:
  (index+(event.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length;
 event.preventDefault();selectMonitorTab(tabs[next].dataset.id);
});
async function loadMonitor(kind,{manual=false,propagate=false}={}){
 const state=monitor[kind],hosts=[...document.querySelectorAll(`[data-monitor-sample="${kind}"]`)];
 const defer=()=>!manual&&(monitorPaused||dialog.open||hosts.some(host=>host.contains(document.activeElement)));
 if(!hosts.length||!canView(kind)||defer())return;
 if(state.request){
  if(!manual)return;
  await state.request;
  if(state!==monitor[kind]||!hosts.some(host=>host.isConnected))return;
 }
 const request=async()=>{
  state.due=Date.now()+10000;
  try{
   const sample=await api(kind,undefined,AbortSignal.timeout(10000));
   if(defer())return;
   state.sample=sample;state.error='';
  }catch(error){
   if(defer())return;
   state.error=error.message||'Falha ao consultar a Central do sistema.';
   if(propagate)throw error;
  }finally{
   for(const host of hosts)if(state===monitor[kind]&&host.isConnected&&!defer()){
    const focused=document.activeElement?.dataset.securityFilter;
    host.innerHTML=monitorBody(kind,state,host.dataset.monitorSection);
    if(focused)host.querySelector(`[data-security-filter="${focused}"]`)?.focus({preventScroll:true});
   }
  }
 };
 state.request=request();
 try{await state.request;}finally{state.request=null;}
}
const loadPerformance=()=>loadMonitor('performance');
const loadSecurity=()=>systemMonitorTab==='access'||page()==='security'?loadMonitor('security'):undefined;
setInterval(()=>{
 if(!data||document.hidden||monitorPaused||!['security','performance'].includes(page()))return;
 if(Date.now()>=monitor.performance.due)void loadPerformance();
 if(Date.now()>=monitor.security.due)void loadSecurity();
},1000);
document.addEventListener('change',event=>{
 const select=event.target.closest('select[data-security-filter]');
 if(!select||!canView('security')||!monitor.security.sample)return;
 securityQuery[select.dataset.securityFilter]=select.value;
 document.querySelector('[data-security-event-results]').innerHTML=securityEventResults(monitor.security.sample,securityQuery);
});
document.addEventListener('click',async event=>{
 const revoke=event.target.closest('[data-security-revoke]'),exp=event.target.closest('[data-security-export]');
 if((!revoke&&!exp)||!canView('security')||!['security','performance'].includes(page()))return;
 if(revoke){
  const account=revoke.dataset.securityRevoke,count=Number(revoke.dataset.sessionCount);
  confirmBox('Revogar sessões de '+esc(account),
   '<p>A leitura atual mostra '+pluralize(count,'sessão válida','sessões válidas')+
   '. Ao confirmar, as sessões válidas da conta serão encerradas. Quem estiver usando a conta precisará entrar novamente.</p>',
   'Revogar sessões',async()=>{
    const result=await api('security-revoke',{account});
    await showCommitted({close:()=>dialog.close(),refresh:()=>loadMonitor('security',{manual:true,propagate:true}),notify:note,
     message:pluralize(result.revoked,'sessão revogada','sessões revogadas')+' para '+account+'.'});
   });
  return;
 }
 exp.disabled=true;
 try{
  const query={...securityQuery},sampledAt=monitor.security.sample?.sampled_at;
  const report=await api('security-export');
  const history=securityEvents(report.history,query,sampledAt||report.exported_at);
  const payload={...report,history,filters:query,filter_reference:sampledAt||report.exported_at};
  const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));
  const link=document.createElement('a');link.href=url;link.download='pcm-seguranca.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
 }catch(error){note(error.message);}finally{exp.disabled=false;}
});

function officeProgressMark(fleet,detail=false){
 const tag=detail?'div':'small';
 return `<${tag} class="${detail?'office-progress-detail':'office-progress-inline'}" data-fleet-progress="${esc(fleet)}" ${detail?'data-progress-detail':''}>Calculando avanço…</${tag}>`;
}
function officePercent(value){
 return Number.isFinite(value)?fmt(value)+'%':'—';
}
function officeDeviation(value){
 if(!Number.isFinite(value))return '—';
 const rounded=Math.round(value*10)/10||0;
 return (rounded>0?'+':'')+fmt(rounded)+' pp';
}
const outsideCountedText=stats=>stats.outside_counted===1?'1 etapa adicional apontada fora do escopo aprovado':fmt(stats.outside_counted,0)+' etapas adicionais apontadas fora do escopo aprovado';
// O avanço é do equipamento inteiro: soma as horas feitas em todas as etapas, em qualquer box, inclusive as parciais.
function accumulatedNote(stats){
 if(!Number.isFinite(stats.realized_hours)||!Number.isFinite(stats.backlog_hours))return '';
 return `<p class="panel-copy">Avanço físico equivalente: ${fmt(stats.realized_hours,1)} h padrão de ${fmt(stats.backlog_hours,1)} h, somando todas as etapas e boxes.`+
  (stats.outside_counted>0?' '+outsideCountedText(stats)+'.':'')+'</p>';
}
function fillOfficeProgress(container){
 if(sceneStop&&(container.id==='office-scene'||container.id==='content')){
  const executing=new Set((tvMode?scopeRows():filterRows(scopeRows())).filter(inExecution).map(row=>row.fleet));
  sceneStop.setProgress(officeProgress,executing);
 }
 if(!officeProgress)return;
 for(const node of container.querySelectorAll('[data-fleet-progress]')){
  const stats=officeProgress.get(node.dataset.fleetProgress);
  const plate=node.hasAttribute('data-progress-plate');
  if(node.hasAttribute('data-progress-fleet-gauge')){
   node.querySelector('b').textContent=officePercent(stats?.realized_pct);
   node.querySelector('.progress-meter i').style.width=clampPct(stats?.realized_pct)+'%';
   continue;
  }
  if(!stats){
   node.textContent=plate||node.hasAttribute('data-progress-compact')||node.hasAttribute('data-progress-delay')||node.hasAttribute('data-progress-gap')||node.hasAttribute('data-progress-total')||node.hasAttribute('data-progress-card')?'—':'Avanço indisponível';
   if(plate)node.title='Avanço indisponível';
   continue;
  }
  const negative=Number.isFinite(stats.deviation_pp)&&Math.round(stats.deviation_pp*10)<0;
  const deviation=officeDeviation(stats.deviation_pp);
  const planned=officePercent(stats.planned_pct),realized=officePercent(stats.realized_pct);
  const catalog=stats.basis==='catalog';
  if(plate){
   node.textContent=realized;
   node.title='Realizado '+realized+(Number.isFinite(stats.planned_pct)&&!catalog?' · Planejado '+planned+' · Desvio '+deviation:'');
  }else if(node.hasAttribute('data-progress-compact')){
   // Avanço real, o que estava planejado até hoje e a diferença em pontos percentuais.
   const behind=negative?'red':Number.isFinite(stats.deviation_pp)&&Math.round(stats.deviation_pp*10)>0?'green':'muted';
   node.innerHTML=`<strong>${realized}</strong>`+(Number.isFinite(stats.planned_pct)&&!catalog?
    `<small>Planejado ${planned}</small>${chip(deviation,behind)}`:'');
  }else if(node.hasAttribute('data-progress-card')){
   node.innerHTML=Number.isFinite(stats.realized_pct)?`<strong>${realized}</strong>${progressMeter(stats.realized_pct,100)}`:'—';
  }else if(node.hasAttribute('data-progress-sheet')){
   const plan=Number.isFinite(stats.planned_pct)&&!catalog;
   const ahead=Number.isFinite(stats.deviation_pp)&&Math.round(stats.deviation_pp*10)>0;
   node.innerHTML=`<div class="fleet-sheet-progress-head"><strong>Avanço até ${date(data.today)}</strong>${plan?chip(deviation,negative?'red':ahead?'green':'muted'):''}</div>
    ${plan?`<div class="fleet-sheet-bar is-planned"><span>Planejado</span><b>${planned}</b>${progressMeter(stats.planned_pct,100)}</div>`:''}
    <div class="fleet-sheet-bar is-realized"><span>Realizado</span><b>${realized}</b>${progressMeter(Number.isFinite(stats.realized_pct)?stats.realized_pct:0,100)}</div>
    ${accumulatedNote(stats)}
    ${catalog?'<p class="panel-copy">Fora do plano aprovado: sem comparação com o planejado.</p>':''}`;
  }else if(node.hasAttribute('data-progress-total')){
   // Avanço físico da frota: percentual realizado sobre o total do backlog, com as horas por trás do percentual.
   const hours=Number.isFinite(stats.realized_hours)&&Number.isFinite(stats.backlog_hours)?
    `<small>${fmt(stats.realized_hours)} h de ${fmt(stats.backlog_hours)} h</small>`+(stats.outside_counted>0?`<small>${outsideCountedText(stats)}</small>`:''):'';
   node.innerHTML=Number.isFinite(stats.realized_pct)?
    `<span class="action-fleet-physical-head"><span>Avanço físico</span><strong>${realized}</strong></span>${progressMeter(stats.realized_pct,100)}${hours}`:
    '<small>Sem avanço calculável</small>';
  }else if(node.hasAttribute('data-progress-gap')){
   // Ações: desvio em pp, realizado e planejado e as horas por trás do percentual (avanço físico da frota).
   const hours=Number.isFinite(stats.realized_hours)&&Number.isFinite(stats.backlog_hours)?`<small>${fmt(stats.realized_hours)} h de ${fmt(stats.backlog_hours)} h</small>`:'';
   node.innerHTML=Number.isFinite(stats.deviation_pp)&&!catalog?
    `${chip(deviation,negative?'red':'muted')}<small>Frota · Realizado ${realized} · planejado ${planned}</small>${hours}`:
    Number.isFinite(stats.realized_pct)?`<strong>${realized}</strong>${hours}`:'<small>—</small>';
  }else if(node.hasAttribute('data-progress-delay')){
   node.innerHTML=Number.isFinite(stats.deviation_pp)&&!catalog?
    `${chip(deviation,negative?'red':'muted')}<small>Realizado ${realized} · planejado ${planned}</small>`:'<small>—</small>';
  }else if(node.hasAttribute('data-progress-detail')){
   const hours=Number.isFinite(stats.backlog_hours)?fmt(stats.backlog_hours)+' h de backlog':'Backlog indisponível';
   const outside=stats.outside_activity_count>0&&!catalog?`<p class="panel-copy">Atividades fora do plano aprovado · ${fmt(stats.outside_activity_count,0)}${stats.outside_counted>0?' ('+fmt(stats.outside_counted,0)+' com apontamento contam no avanço)':''}.</p>`:'';
   const issues=stats.issues?.length?`<ul class="office-progress-issues">${stats.issues.map(issue=>`<li>${esc(issue)}</li>`).join('')}</ul>`:'';
   const pctStyle=value=>Number.isFinite(value)?Math.max(0,Math.min(100,value)):0;
   const bars=`<div class="office-progress-bars" aria-hidden="true"><span><i style="width:${pctStyle(stats.planned_pct)}%"></i></span><span><i style="width:${pctStyle(stats.realized_pct)}%"></i></span></div>`;
   node.innerHTML=`<h3>Avanço da frota até ${date(data.today)}</h3><dl class="office-progress-values"><div><dt>Planejado</dt><dd>${planned}</dd></div><div><dt>Realizado</dt><dd>${realized}</dd></div><div><dt>Desvio</dt><dd class="${negative?'red':''}">${deviation}</dd></div></dl>${bars}<p class="panel-copy">${catalog?'Fora do plano aprovado · referência do cadastro':'Planejamento aprovado'} · ${hours}</p>${catalog?'<p class="panel-copy">Sem desvio de referência.</p>':''}${outside}${issues}`;
  }else{
   node.classList.toggle('office-progress-behind',negative);
   node.textContent=Number.isFinite(stats.realized_pct)?
    `Realizado ${realized} · ${catalog?'Fora do plano aprovado':`Desvio ${deviation}`}`:
    (catalog?'Sem avanço calculável · Fora do plano aprovado':'Sem avanço calculável');
  }
 }
}
function substitutionsIn(from,to,scope,{includePlanned=true}={}){
 const visible=filterRows(scope);
 const fleets=new Set(visible.map(row=>row.fleet));
 const ids=new Set(visible.map(row=>row.id));
 return (data.substitutions||[]).filter(change=>{
  if(!ids.has(change.planned_id)&&!fleets.has(change.replacement_fleet))return false;
  const day=operationDay.format(new Date(change.stamp));
  const planned=includePlanned&&change.planned_start?.slice(0,10)<=to&&change.planned_end?.slice(0,10)>=from;
  return (day>=from&&day<=to)||planned;
 });
}
function substitutionTable(changes){
 if(!changes.length)return '<p class="empty">Nenhuma troca de frota no período selecionado.</p>';
 const ordered=[...changes].sort((a,b)=>compareFleets(a.planned_fleet,b.planned_fleet)||b.stamp.localeCompare(a.stamp));
 return table(['Registrada em','Box','Frota prevista','Frota que entrou','Situação da frota prevista','Detalhe'],ordered.map(change=>[
  dateTime(change.stamp),esc(change.box),`<strong>${esc(change.planned_fleet)}</strong><small>Plano aprovado · Versão ${esc(change.baseline)}</small>`,
  `<strong>${esc(change.replacement_fleet)}</strong>${change.replacement_in_baseline?'':`<small>${chip('Fora do plano','amber')}</small>`}`,
  esc(change.disposition),btn('Ver troca','substitution-detail','list','',`data-id="${esc(change.id)}" aria-label="Ver troca de ${esc(change.planned_fleet)} por ${esc(change.replacement_fleet)}"`)
 ]));
}
function boxRiskEntries(){
 return (data.box_risks||[]).map((risk,index)=>({risk,index}));
}
function boxRiskLabel(){
 return 'Saída a confirmar';
}
function boxRiskButton(risk,index,cls=''){
 const label=boxRiskLabel();
 return btn(label,'box-risk','alert',cls,`data-id="${index}" aria-label="${esc(label+' para '+risk.planned_fleet+' no '+risk.box)}"`);
}
function officeDateTime(value){
 if(!value)return '—';
 return dateTime(/(?:Z|[+-]\d\d:\d\d)$/.test(value)?value:value+'-03:00');
}
function boxRiskTable(entries){
 const ordered=[...entries].sort((a,b)=>compareFleets(a.risk.planned_fleet,b.risk.planned_fleet));
 return table(['Box','Próxima frota afetada','Entrada planejada','Alerta'],ordered.map(({risk,index})=>[
  esc(risk.box),esc(risk.planned_fleet),officeDateTime(risk.planned_start),boxRiskButton(risk,index,'box-risk-alert')
 ]));
}
function confirmOfficeEntry(position,label='Confirmar entrada'){
 return btn(label,'confirm-location','edit','',`data-id="${esc(position.fleet)}"
  data-box="${esc(position.box)}" aria-label="${esc(label+' da frota '+position.fleet+' no box '+boxName(position.box))}"`);
}
const boxLabels={livre:'Livre no registro',ocupado:'Ocupado',limite:'Lotado',excesso:'Acima do limite',inativo:'Fora de vigência'};
const boxTones={livre:'green',ocupado:'blue',limite:'amber',excesso:'red',inativo:'muted'};
const plantZones=()=>data.plant.zones.filter(zone=>!(data.plant_options?.unlinked||['blocked','pcm']).includes(zone.fixture));
const canConfigureOffice=()=>!tvMode&&can('config')&&(isAdmin()||data.role==='planejador');

function buildOfficeModel(scope){
 const activeRoutine=new Map(routineRunning(data).map(r=>[r.fleet,r]));
 const positions={...data.box_positions};

 const zones=plantZones(), zonesById=new Map(zones.map(zone=>[zone.id,zone]));
 const equipmentByFleet=new Map(equipmentCatalog().map(asset=>[asset.fleet,asset]));
 const technicians=new Map(), impediments=impedimentsByFleet(activeImpediments(scope,done));
 for(const row of scope){
  if(!positions[row.fleet]?.box||!inExecution(row)||!row.people?.length||(row.block&&(row.block_scope||'total')==='total'))continue;
  const activityBox=row.box||row.required_box;
  if(activityBox&&activityBox!==positions[row.fleet].box)continue;
  if(!technicians.has(row.fleet))technicians.set(row.fleet,new Set());
  for(const id of row.people)technicians.get(row.fleet).add(id);
 }
 const equipment=new Map(), activityTotals=new Map();
 for(const row of scope){
  if(!equipment.has(row.fleet))equipment.set(row.fleet,row);
  if(!activityTotals.has(row.fleet))activityTotals.set(row.fleet,new Map());
  activityTotals.get(row.fleet).set(row.id,row);
 }

 // Display-only rows. Never inserted into reform tasks, reports or planning.
 const displayScope=scope.filter(row=>!activeRoutine.has(row.fleet));
 for(const [fleet,r] of activeRoutine){
  const asset=equipmentByFleet.get(fleet)||{};
  const row={...asset,fleet,id:'routine-view:'+r.order+':'+r.stageIndex,stage:String(r.stageIndex+1),activity:r.name,sector:r.sector,box:r.box,people:r.people,pct:r.pct,status:r.status,actual_start:r.actual_start,start:r.start,end:r.end,backlog:0,block:r.impediment||'',routine:r};
  equipment.set(fleet,row);activityTotals.set(fleet,new Map([[row.id,row]]));technicians.set(fleet,new Set(r.status==='Em andamento'&&!r.paused&&!r.impediment?r.people:[]));displayScope.push(row);
 }
 const realByBox=new Map();
 for(const position of Object.values(positions)){
  if(!position.box)continue;
  if(!realByBox.has(position.box))realByBox.set(position.box,[]);
  realByBox.get(position.box).push(position);
 }
 const boxes=data.config.resources.boxes.map(item=>{
  const capacity=resourceOn(item,data.today)?.capacity??0;
  const actual=realByBox.get(item.id)||[];
  const records=actual.map(position=>equipment.get(position.fleet)).filter(Boolean);
  const rows=records.map(row=>{
   const own=equipmentByFleet.get(row.fleet)||{};
   const office_icon=own.office_icon||classLook(row.class).icon||'';
   const activities=[...(activityTotals.get(row.fleet)?.values()||[])];
   const chosenModel=effectiveModel(row,own), custom=customModel(chosenModel);
   return {...row,box:item.id,office_icon,sceneModel:custom?custom.base:chosenModel,sceneColor:custom?.color||'',sceneScale:custom?.scale||null,
    activityDone:activities.filter(activity=>done(activity)).length,activityTotal:activities.length,positionSuggested:Boolean(positions[row.fleet]?.inferred),
    impediment:row.routine?row.routine.impediment:impedimentLabel(impediments.get(row.fleet)||[]), impedimentPartial:!row.routine&&(impediments.get(row.fleet)||[]).every(e=>e.scope==='partial'),
    technicians:[...(technicians.get(row.fleet)||[])].map(id=>personLabel(id))};
  }).sort(compareFleetRows);
  const count=actual.length;
  // "Lotado" só faz sentido com mais de uma vaga: em um box de uma vaga, uma frota é o estado normal de ocupado.
  const state=!capacity?'inativo':count>capacity?'excesso':count===capacity&&capacity>1?'limite':count?'ocupado':'livre';
  const positionIds=item.positions||[];
  const box={...item,capacity,count,state,label:boxLabels[state],actual,rows,positionIds,
   plantIcon:zonesById.get(positionIds[0])?.icon};
  return {...box,art:boxArt(box)};
 });
 const mapped=new Set(boxes.flatMap(box=>box.positionIds));
 const placeholders=zones.filter(zone=>!mapped.has(zone.id)).map(zone=>({
  id:'planta|'+zone.id,name:zone.name,kind:zone.kind,zone,state:'unregistered',label:'Sem box vinculado',
  rows:[],actual:[],positionIds:[zone.id],art:officeArt(zone.icon)
 }));
 const sceneBoxes=[...boxes,...placeholders];
 const insight=boardInsight({boxes,rows:displayScope,isDone:done,isRunning:inExecution});
 for(const box of boxes){
  const item=insight.byBox.get(box.id);
  box.tone=item.tone;box.pct=item.pct;
 }
 const fleets=fleetOptions(boxes.flatMap(box=>box.rows.map(row=>row.fleet)));
 const lookup=new Map(sceneBoxes.map(box=>[box.id,box]));
 return {boxes,sceneBoxes,fleets,lookup,positions,equipment:equipmentByFleet,scope,insight,impediments,activeRoutine};
}
function officeIllustration(url,fallback){
 return url?`<img class="office-inspector-art" src="${esc(url)}" alt="" decoding="async">`:
  `<span class="office-inspector-symbol">${icon(fallback)}</span>`;
}
const showPlantQueue=()=>!tvMode||tvLayout()?.showPlantQueue!==false;
const officeAllowedSections=()=>officeSections.filter(([id])=>
 (id!=='prontidao'||(!tvMode&&data?.role!=='tv'&&canView('actions')))&&(id!=='fila'||showPlantQueue()));
const activeSection=()=>{const id=tvMode?(tvMode.plantLayer||'avanco'):officeSection;return officeAllowedSections().some(([key])=>key===id)?id:'avanco';};
function officeHeading(){
 return ['Oficina digital',''];
}
/* Fila de entrada de todos os boxes em uma lista só: uma entrada por frota (a mais cedo), na ordem do horário planejado.
   O atraso é refeito com o relógio da tela, para não esperar a próxima atualização dos dados. */
function entryQueueItems(){
 const now=Date.now(),best=new Map();
 for(const [box,list] of Object.entries(data.box_queue||{}))for(const item of list){
  const start=item.planned_start?localMoment(item.planned_start):NaN;
  const late=Number.isFinite(start)?start<=now:Boolean(item.late);
  const released=item.released_at?officeTime(item.released_at):NaN;
  const entry={...item,box,start,late,minutes:late&&Number.isFinite(start)?Math.max(0,Math.floor((now-start)/60000)):0,
   early:Boolean(item.early)&&!late,releasedMinutes:Number.isFinite(released)?Math.max(0,Math.floor((now-released)/60000)):0};
  const current=best.get(item.fleet);
  if(!current||(Number.isFinite(start)&&!(start>=current.start)))best.set(item.fleet,entry);
 }
 return [...best.values()].sort((a,b)=>(Number.isFinite(a.start)?a.start:Infinity)-(Number.isFinite(b.start)?b.start:Infinity)||compareFleets(a.fleet,b.fleet));
}
// Situação do box na visão Fila: entrada em atraso, entrada prevista ou sem fila.
function queueBoxTone(box,items=entryQueueItems()){
 if(box.zone||!box.capacity)return 'free';
 const mine=officeModel?.realQueue?.get(box.id)||items.filter(entry=>entry.box===box.id&&entry.ready===true);
 return mine.some(entry=>entry.late)?'critical':mine.length?'progress':'free';
}
// Situação do avanço da frota frente ao plano aprovado. Sem plano ou sem cálculo, a frota fica como "sem comparação".
function fleetPlanTone(fleet){
 const stats=officeProgress?.get(fleet);
 if(stats&&Number.isFinite(stats.deviation_pp)&&stats.basis!=='catalog')return Math.round(stats.deviation_pp*10)<0?'critical':'done';
 return 'start';
}
function planBoxTone(box){
 if(box.zone||!box.rows.length)return 'free';
 if(box.state==='inativo'||officeModel?.insight.byBox.get(box.id)?.fleets.some(info=>info.blocked))return 'critical';
 const tones=box.rows.map(row=>row.routine?'start':fleetPlanTone(row.fleet));
 return tones.includes('critical')?'critical':tones.every(tone=>tone==='start')?'start':'done';
}
const occupancyTone={livre:'free',ocupado:'start',limite:'progress',excesso:'critical',inativo:'critical'};
const toneChip={done:'green',progress:'amber',start:'blue',critical:'red',free:'muted'};
const toneCaption={done:'Concluído',progress:'Em andamento',start:'Fase inicial',critical:'Crítico',free:'Sem frota'};
function officeDemandCount(box){
 const now=Date.now(), horizon=now+7*86400000;
 const waiting=new Set((officeModel?.realQueue?.get(box.id)||[]).map(entry=>entry.fleet));
 return new Set((data.box_queue?.[box.id]||[]).filter(e=>!waiting.has(e.fleet)&&officeTime(e.planned_start)>now&&officeTime(e.planned_start)<=horizon).map(e=>e.fleet)).size;
}
const boxTone=box=>{
 const section=activeSection();
 if(section==='liberacao')return releaseTone(box,officeModel?.twin);
 if(section==='prontidao')return preparationTone(box.rows,data.fleet_readiness);
 if(section==='impedimentos')return box.rows.some(row=>row.impediment&&!row.impedimentPartial)?'critical':box.rows.some(row=>row.impediment)?'progress':box.rows.length?'done':'free';
 if(section==='equipes')return !box.rows.length?'free':box.rows.every(row=>row.technicians?.length)?'done':box.rows.some(row=>row.technicians?.length)?'progress':'start';
 if(section==='demanda')return officeDemandCount(box)>0?'progress':'free';
 return section==='avanco'?planBoxTone(box):section==='fila'?queueBoxTone(box):section==='permanencia'?permanenceTone(box,data.box_permanence):section==='atividades'?activityTone(box,officeModel?.scope||[],row=>done(row)):occupancyTone[box.state]||'free';
};
function officeLegend(model){
 const section=activeSection();
 const items=entryQueueItems();
 const counts=new Map();
 for(const box of model.boxes){
  const tone=section==='fila'?queueBoxTone(box,items):boxTone(box);
  counts.set(tone,(counts.get(tone)||0)+1);
 }
 const sets={
  avanco:['Avanço frente ao plano',[['critical','Abaixo do plano','Desvio negativo, frota bloqueada ou box fora de vigência'],['done','No plano ou adiantado',''],
   ...(counts.get('start')?[['start','Sem comparação com o plano','Sem plano aprovado ou avanço indisponível']]:[]),['free','Box livre','']]],
  fila:['Fila real por box',[['critical','Entrada em atraso','Horário planejado de entrada ultrapassado'],['progress','Frota liberada em espera',''],['free','Sem fila','']]],
  permanencia:['Permanência nos boxes',[['critical','Acima do planejado',''],['progress','80% ou mais do prazo',''],['done','Dentro do prazo',''],['start','Sem comparação confirmada',''],['free','Livre','']]],
  atividades:['Atividades das frotas no box',[['done','Todas concluídas',''],['progress','Conclusão parcial',''],['start','Nenhuma concluída ou sem dados',''],['free','Livre','']]],
  prontidao:['Prontidão para manutenção',[['critical','Item pendente','Escopo, OS, materiais ou ferramentas'],['start','Sem conferência','Há frota sem conferência de preparação'],['progress','Conferência parcial',''],['done','Preparação conferida','Não significa liberação técnica'],['free','Sem frota','']]],
  impedimentos:['Impedimentos ativos',[['critical','Parada total',''],['progress','Parada parcial',''],['done','Sem impedimento',''],['free','Livre','']]],
  equipes:['Equipes no box',[['done','Todas as frotas com técnicos',''],['progress','Parte das frotas com técnicos',''],['start','Sem técnico em execução',''],['free','Livre','']]],
  liberacao:['Liberação estimada',[['critical','Saída indeterminada ou box inativo','Impedimento ou ausência de reserva válida'],['progress','Saída estimada','Referência da reserva vigente'],['start','Posição sugerida ou dados insuficientes',''],['free','Sem ocupação confirmada','']]],
  demanda:['Demanda futura',[['progress','Entradas previstas em 7 dias corridos','Não é capacidade prevista'],['free','Sem entrada futura no horizonte','']]],
  ocupacao:['Ocupação dos boxes',[['free','Livre no registro',''],['start','Ocupado','Frota no box, com ou sem vaga livre'],['progress','Lotado','Todas as vagas ocupadas em um box com mais de uma vaga'],['critical','Acima do limite ou fora de vigência','']]]
 };
 const [label,list]=sets[section];
 const blocked=data.plant.zones.filter(zone=>zone.fixture==='blocked').length;
 return `<div class="plant-key no-print" role="group" aria-label="${label}">
  ${list.map(([key,caption,hint])=>`<button type="button" data-action="office-tone" data-id="${key}" style="--tone:var(--st-${key})"
   aria-pressed="${officeTone===key}" title="${esc(hint||caption)}"><i></i><span>${esc(caption)}</span><b>${counts.get(key)||0}</b></button>`).join('')}
  ${section==='fila'&&blocked?`<span class="plant-key-note"><i class="blocked"></i>Indisponível<b>${blocked}</b></span>`:''}</div>`;
}
function officePlantMap(model){
 const zoneBox=new Map(model.sceneBoxes.flatMap(box=>box.positionIds.map(id=>[id,box])));
 const cells={},dim=[],chosen=[];
 const matching=!tvMode&&(officeSearch.trim()||officeBoxFilter)?new Set(officeMatchingBoxes(model.workspaceFlows).map(item=>item.box.id)):null;
 for(const zone of data.plant.zones){
  const box=zoneBox.get(zone.id);
  if(!box){cells[zone.id]={tone:'free',name:zone.name};continue;}
  const tone=box.zone?'free':boxTone(box);
  cells[zone.id]={tone,name:box.zone?zone.name:boxOption(box),pct:activeSection()==='avanco'?box.pct:undefined,count:box.count||0,impediments:box.rows.filter(r=>r.impediment).length,icon:box.art};
  if((officeTone&&tone!==officeTone)||(matching&&!matching.has(box.id)))dim.push(zone.id);
  if(box.id===selectedBox)chosen.push(zone.id);
  if(activeSection()==='fila')cells[zone.id].count=model.queueCounts?.get(box.id)||0;
 }
 return plantSvg(activeSection()==='ocupacao'?data.plant:{...data.plant,zones:data.plant.zones.map(z=>({...z,color:undefined}))},{cells,selected:chosen,dim,action:'office-zone',style:{},label:'Planta 2D da oficina'});
}
// "390004 - BIANCA REIS" vira "Bianca Reis": a matrícula só atrapalha na tabela.
const personShort=label=>label.replace(/^\S+\s+[-–—]\s+/,'').toLocaleLowerCase('pt-BR').replace(/(^|\s)\p{L}/gu,letter=>letter.toLocaleUpperCase('pt-BR'));
const peopleShort=ids=>(ids||[]).map(id=>personShort(personLabel(id))).join(', ');
// Contagem por atividade, não por peso físico. Uma etapa parcial não conta como encerrada.
function drillActivityProgress(rows){
 const unique=[...new Map(rows.map(row=>[row.id,row])).values()], total=unique.length, finished=unique.filter(row=>done(row)).length;
 const label=fmt(finished,0)+'/'+fmt(total,0), title=label+' atividades concluídas';
 const bar=total>0&&total<=20?`<span class="drill-segments" aria-hidden="true">${Array.from({length:total},(_,i)=>`<i${i<finished?' class="is-done"':''}></i>`).join('')}</span>`:`<span class="drill-bar activity-bar" style="--p:${total?finished/total*100:0}%"><i></i></span>`;
 return `<span class="drill-progress drill-activity-progress" role="img" aria-label="${esc(title)}" title="${esc(title)}">${bar}<b>${label}</b></span>`;
}
function drillCurrentStage(rows,box){
 const order=(a,b)=>(a.start||'9999').localeCompare(b.start||'9999')||natural.compare(String(a.stage),String(b.stage));
 const local=rows.filter(row=>row.box===box||(!row.box&&row.required_box===box));
 const active=local.filter(productiveExecution).sort(order), pending=local.filter(activityOpen).sort(order);
 const running=active[0], next=pending[0], current=running||next;
 const label=running?'Em execução':next?(fullStop(next)?'Parada total':next.paused?'Pausada':'Aguardando início'):rows.every(row=>done(row))?'Concluída':'Sem etapa em execução';
 return `<span class="drill-stage"><strong>${esc(label)}</strong>${current?`<small title="${esc(activityStageTitle(current))}">${esc(activityStageTitle(current))}${active.length>1?' · +'+(active.length-1):''}</small>`:''}</span>`;
}
function officeDrill(model){
 const lines=[];
 for(const item of [...model.insight.byBox.values()]){
  const box=item.box;
  if(!item.fleets.length){
   if(!officeTone||officeTone==='free')if(officeTone==='free'||box.state==='inativo')lines.push({box,item,empty:true,tone:box.state==='inativo'?'critical':'free'});
   continue;
  }
  for(const info of item.fleets)if(!officeTone||(activeSection()==='avanco'?(fleetPlanTone(info.fleet)===officeTone||(officeTone==='critical'&&info.blocked)):boxTone(box)===officeTone))lines.push({box,item,info,tone:info.tone});
 }
 lines.sort((a,b)=>toneOrder(a.tone)-toneOrder(b.tone)||boxOption(a.box).localeCompare(boxOption(b.box),'pt-BR',{numeric:true})||(a.info?.fleet||'').localeCompare(b.info?.fleet||'','pt-BR',{numeric:true}));
 if(!lines.length)return `<p class="empty">${officeTone?'Nenhuma frota nesta situação.':'Nenhuma frota em box no momento.'}</p>`;
 let last='';
 const rows=lines.map(({box,item,info,empty,tone})=>{
  const first=tvMode||last!==box.id;last=box.id;
  const boxCell=`<span class="drill-box">${first?`<strong>${esc(boxOption(box))}</strong><small>${esc(box.label)} · ${box.count}/${box.capacity}</small>`:''}</span>`;
  if(empty)return `<div class="drill-item tone-${tone}" data-box="${esc(box.id)}"><div class="drill-line">${boxCell}<span class="drill-asset muted">Sem frota no box</span><span></span><span></span><span></span><span></span>
   <span class="drill-status"><span class="state-chip" style="--c:var(--st-${tone})">${toneCaption[tone]}</span></span></div></div>`;
  const row=info.rows[0],active=info.rows.filter(inExecution);
  if(row?.routine){const r=row.routine;return `<div class="drill-item" data-box="${esc(box.id)}"><div class="drill-line">${boxCell}<span><b>${esc(r.fleet)}</b>${routineTag(r.type)}</span><span>${esc(technicianList(r.people))}</span><span>${esc(r.name)}</span><span>Em execução</span><span>${fmt(r.pct,1)}%</span><span>${r.impediment?esc(r.impediment):'Presença física'}</span></div></div>`;}
  const people=[...new Set(active.flatMap(item=>item.people||[]))];
  const os=info.rows.find(item=>item.os)?.os;
  const disciplines=info.sectors.map(sector=>{
   const p=Number.isFinite(sector.pct)?Math.round(sector.pct):0;
   const state=sector.blocked?'critical':sector.done?'done':sector.running?'progress':p?'progress':'start';
   const label=sector.blocked?'Bloqueada':sector.done?'Concluída':sector.running?'Em execução':p?'Em andamento':'Não iniciada';
   return `<li><span class="drill-discipline">${esc(standardName(sector.name))}</span>
    ${drillActivityProgress(info.rows.filter(row=>(row.sector||row.team||'Atividades')===sector.name))}
    <span class="drill-who">${esc(peopleShort(sector.people)||'—')}</span><span class="state-chip" style="--c:var(--st-${state})">${label}</span></li>`;
  }).join('');
  const on=info.fleet===selected;
  return `<details class="drill-item tone-${tone}${on?' is-selected':box.id===selectedBox&&!selected?' is-box':''}" data-box="${esc(box.id)}" data-fleet="${esc(info.fleet)}"${on?' open':''}>
   <summary class="drill-line" data-action="office-drill" data-id="${esc(info.fleet)}" data-box="${esc(box.id)}">${boxCell}
    <span class="drill-asset"><strong>${esc(info.fleet)} ${impedimentBadge(model.impediments.get(info.fleet))}</strong><small>${esc(row?.equipment||'')}${os?' · OS '+esc(os):''}</small></span>
    <span class="drill-who">${esc(peopleShort(people)||'—')}</span>
    ${drillCurrentStage(info.rows,box.id)}${drillActivityProgress(info.rows)}
    <span class="drill-physical" data-fleet-progress="${esc(info.fleet)}" data-progress-card title="Avanço físico geral da frota">—</span>
    <span class="drill-status"><span class="state-chip" style="--c:var(--st-${tone})">${toneCaption[tone]}</span></span></summary>
   <div class="drill-disciplines"><h4>Processos por disciplina</h4><ul>${disciplines}</ul>
    ${info.blocked?`<p class="notice">${esc(info.rows.find(item=>item.block&&!done(item)).block)}</p>`:''}</div></details>`;
 }).join('');
 return `<div class="drill" role="table" aria-label="Detalhamento por box e ativo">
  <div class="drill-line drill-head" role="row"><span role="columnheader">Setor / Box</span><span role="columnheader">Ativo / OS</span><span role="columnheader">Responsável</span><span role="columnheader">Etapa atual</span><span role="columnheader">Atividades</span><span role="columnheader">Avanço geral</span><span role="columnheader">Status</span></div>${rows}</div>`;
}
// Camadas mais usadas sempre à vista; as demais ficam em "Mais camadas". A camada ativa aparece sempre na linha principal.
const OFFICE_PRIMARY_SECTIONS=['fila','ocupacao','impedimentos'];
function officeColorChoices(color){
 const sections=officeAllowedSections(), active=activeSection();
 const main=sections.filter(([id])=>OFFICE_PRIMARY_SECTIONS.includes(id)||id===active), more=sections.filter(item=>!main.includes(item));
 return `<div class="segmented" role="group" aria-labelledby="office-color-label">${main.map(color).join('')}</div>${more.length?`<details class="office-more-layers"><summary>Mais camadas <small>${more.length}</small></summary><div class="segmented" role="group" aria-label="Outras camadas">${more.map(color).join('')}</div></details>`:''}`;
}
function officeMapControls(){
 const color=([id,title,hint])=>`<button type="button" data-action="office-section" data-id="${id}" aria-pressed="${activeSection()===id}" title="${esc(hint)}"><span>${title}</span></button>`;
 return `<div class="office-modes no-print"><div class="office-color"><span class="office-color-label" id="office-color-label">Colorir por</span>
   ${officeColorChoices(color)}</div></div>`;
}
function officeCompact(model){
 const active=model.boxes.filter(box=>box.capacity);
 const slots=sum(active.map(box=>box.capacity)),used=sum(active.map(box=>Math.min(box.count,box.capacity)));
 const confirmed=model.boxes.reduce((n,box)=>n+box.actual.filter(position=>!position.inferred).length,0);
 const suggested=model.boxes.reduce((n,box)=>n+box.actual.filter(position=>position.inferred).length,0);
 return `<p class="office-compact">${icon('truck')}<span><b>${confirmed}</b> frotas confirmadas</span>${suggested?`<span><b>${suggested}</b> entradas a confirmar</span>`:''}${icon('box')}<span><b>${fmt(slots-used,0)}</b> de ${fmt(slots,0)} vagas disponíveis</span></p>`;
}
// Current physical visits and active service at other stations are distinct metrics.
// Equivalent activity days use summed activity hours, never physical occupancy or HH.
function serviceStayRows(model, physical){
 const boxes=new Map(model.boxes.map(box=>[box.id,box]));
 const physicalBox=new Map(physical.map(row=>[row.fleet,row.box.id]));
 const groups=new Map();
 for(const row of new Map(model.scope.map(r=>[r.id,r])).values()){
  const box=boxes.get(row.box||row.required_box);
  if(!box||physicalBox.get(row.fleet)===box.id||!(inExecution(row)||(row.paused&&row.actual_start&&!done(row)&&!realInFuture(row.actual_start))))continue;
  const key=JSON.stringify([row.fleet,box.id]);
  if(!groups.has(key))groups.set(key,{box,fleet:row.fleet,services:[],parallel:true,physicalBox:physicalBox.get(row.fleet)});
  groups.get(key).services.push(row);
 }
 const hours=shiftHours(data.config?.calendar);
 return [...groups.values()].map(row=>{
  const work=data.box_activity_hours?.[row.fleet]?.[row.box.id];
  const planned=hours>0&&work?.planned!=null&&work.planned_count===work.total?work.planned/hours:null;
  const actual=hours>0&&work?.actual!=null&&work.measured===work.started?work.actual/hours:null;
  return {...row,planned,actual,gap:planned!=null&&actual!=null?actual-planned:null,record:null,release:{late:false}};
 });
}
// Um quadro por painel da TV, com rolagem dos cartões antes de avançar a playlist.
function tvBoxViewport(kind,body){
 return `<div class="tv-box-screen"><div class="tv-box-column" data-tv-box-column="${kind}" tabindex="0" role="region" aria-label="${esc(TV_SECTIONS[kind].title)}">${body}</div></div>`;
}
function tvBoxScreen(kind,model=buildOfficeModel(scopeRows())){
 return tvBoxViewport(kind,kind==='permanence'?boxPermanencePanel(model):boxQueuePanel(model));
}
function boxPermanencePanel(model){
 const physical=model.boxes.flatMap(box=>box.actual.filter(position=>!position.inferred&&!position.routine).map(position=>{
  const fleet=position.fleet, time=data.box_permanence?.[fleet];
  const record=time?.box===box.id?time:null;
  const planned=record?.planned_days??null, actual=record?.actual_days??null;
  const gap=planned!==null&&actual!==null?actual-planned:null;
  const release=flowRelease(position,box,model.scope);
  return {box,fleet,record,planned,actual,gap,release};
 }));
 for(const r of routineRunning(data)){const box=model.boxes.find(b=>b.id===r.box);if(!box||physical.some(p=>p.fleet===r.fleet))continue;const planned=r.physical_planned_days??r.planned_days??null,actual=r.physical_days??r.actual_days??null;physical.push({box,fleet:r.fleet,planned,actual,gap:planned===null||actual===null?null:actual-planned,routine:r});}
 const rows=[...physical,...serviceStayRows(model,physical)].sort((a,b)=>(b.gap??-Infinity)-(a.gap??-Infinity)||natural.compare(a.fleet,b.fleet));
 const serviceCount=rows.length-physical.length;
 const inferred=model.boxes.reduce((n,box)=>n+box.actual.filter(position=>position.inferred).length,0);
 const exceeded=physical.filter(row=>row.gap>0.000001).length;
 const serviceExceeded=rows.filter(row=>row.parallel&&row.gap>0.000001).length;
 const measured=rows.filter(row=>row.actual!==null).length;
 const withoutTarget=rows.filter(row=>row.gap===null).length;
 const renderCard=({box,fleet,record,planned,actual,gap,release,parallel,physicalBox,services=[],routine})=>{
  const comparable=planned!==null&&actual!==null;
  const scale=Math.max(planned||0,actual||0,0.01);
  const meter=(label,value,cls)=>`<div data-tv-field="${cls==='stay-plan'?'planned':'actual'}" class="stay-meter"><small>${label}</small><span class="stay-track${comparable?'':' stay-unmeasured'}" aria-hidden="true"><i class="${cls}" style="width:${!comparable||value===null?0:100*value/scale}%"></i></span><b>${value===null?'—':fmt(value,2)+' d'}</b></div>`;
  const tone=gap===null?'unknown':gap>0.000001?'late':planned>0&&actual/planned>=.8?'watch':'ok';
  const reason=parallel?'Horas de atividade sem cobertura completa ou sem plano':!record?'Registro da visita indisponível':record.reference_reason==='no_baseline'?'Nenhuma baseline aprovada':record.reference_reason==='no_visit'?'Sem visita planejada para esta frota neste box':record.reference_reason==='ambiguous_visit'?'Mais de uma visita planejada ('+record.candidate_count+'); não foi possível identificar a visita atual':'Tempo planejado indisponível';
  const status=tone==='unknown'?'Sem comparação':tone==='late'?'Acima do planejado':tone==='watch'?'Atenção ao tempo':'Dentro do tempo';
  if(routine){const asset=model.equipment.get(fleet)||{};return `<li class="queue-ticket stay-ticket stay-${tone}" data-fleet="${esc(fleet)}" data-stay-kind="physical"><div class="stay-ticket-head"><img data-tv-field="image" class="ticket-fleet-art" src="${esc(fleetArt(asset))}" width="34" height="24" alt=""><div class="ticket-name"><strong>${esc(fleet)}</strong>${routineTag(routine.type)}<small data-tv-field="model">${esc(asset.equipment||asset.class||'Equipamento')}</small></div><div data-tv-field="technicians" class="stay-ticket-person"><small>Técnico(s)</small><b>${esc(routine.people.map(personLabel).join(' · '))}</b></div><div class="stay-ticket-progress"><span data-tv-field="progress" class="ticket-physical">${fmt(routine.pct,1)}%</span></div></div><div class="stay-ticket-status"><span class="stay-status">${esc(status)}</span><small class="stay-presence">${routine.exit_pending?'Saída física pendente':'Presença física'} · ${esc(routine.name)}</small></div>${meter('Dias prev.',planned,'stay-plan')}${meter('Dias atuais',actual,tone==='late'?'stay-over':tone==='watch'?'stay-watch-bar':'stay-real')}<div data-tv-field="gap" class="stay-gap">${gap===null?'Sem comparação':'Desvio de permanência: '+(gap>0?'+':'')+fmt(gap,2)+' d úteis'}</div>${routine.impediment?`<small data-tv-field="impediments" class="imp-stay">Impedimento: ${esc(routine.impediment)}</small>`:''}<footer><small data-tv-field="entry">Entrada: ${esc(officeDateTime(routine.physical_start||routine.actual_start))}</small><small data-tv-field="exit">${routine.exit_pending||routine.operational_hold?'Saída a confirmar':'Previsão de saída: '+esc(officeDateTime(routine.operational_end||routine.end))}</small></footer>${!tvMode&&canView('week')?btn('Gerenciar','maintenance-focus','','secondary',`data-id="${esc(routine.order)}" data-stage="${routine.stageIndex}"`):''}</li>`;}
  // Saída prevista desta visita = entrada real + duração planejada. A data da baseline só é citada quando a frota entrou antes dela.
  const early=record?.planned_start&&record.entry&&officeTime(record.planned_start)-officeTime(record.entry)>864e5?' · entrada antecipada (baseline '+officeDateTime(record.planned_start).slice(0,5)+')':'';
  const estimate=record?.expected_exit?(officeTime(record.expected_exit)<Date.now()?'Saída prevista vencida: ':'Saída prevista: ')+officeDateTime(record.expected_exit)+early:'Saída a confirmar';
  const asset=box.rows.find(row=>row.fleet===fleet)||model.equipment.get(fleet)||services[0]||{};
  const name=asset.equipment||asset.class||'Equipamento';
  const work=data.box_activity_hours?.[fleet]?.[box.id];
  const names=(parallel?[...new Set(services.flatMap(row=>data.actual?.[row.id]?.people||[]))].map(id=>personLabel(id)):(asset.technicians||[])).map(personShort).join(' · ')||'Sem técnico em execução';
  const fleetRows=[...new Map(model.scope.filter(row=>row.fleet===fleet).map(row=>[row.id,row])).values()];
  const local=fleetRows.filter(row=>(row.box||row.required_box)===box.id&&!done(row));
  const current=services[0]||local.find(inExecution)||local[0];
  const blockers=(model.impediments.get(fleet)||[]).filter(e=>!parallel||services.some(r=>r.id===e.row?.id));
  const presence=parallel?(physicalBox?'Serviço paralelo · em '+boxName(physicalBox):'Serviço · posição a confirmar'):'Presença física';
  const edit=current?queueEditButton({fleet,activity:current.id}):'';
  const identity=tvMode?`<strong>${esc(fleet)}</strong>`:btn(fleet,'queue-fleet','','office-fleet-link',`data-id="${esc(fleet)}" aria-label="Consultar frota ${esc(fleet)}"`);
  return `<li class="queue-ticket stay-ticket stay-${tone}" data-fleet="${esc(fleet)}" data-stay-kind="${parallel?'service':'physical'}">
   <div class="stay-ticket-head"><img data-tv-field="image" class="ticket-fleet-art" src="${esc(fleetArt(asset))}" width="34" height="24" decoding="async" alt=""><div class="ticket-name"><span class="imp-identity">${identity}${impedimentBadge(blockers)}</span>${routineTag('Reforma')}<small data-tv-field="model" title="${esc(name)}">${esc(name)}</small></div>
   <div data-tv-field="technicians" class="stay-ticket-person" title="${esc(names)}"><small>Técnico(s)</small><b>${esc(names)}</b></div>
   <div class="stay-ticket-progress"><span data-tv-field="progress" class="ticket-physical" data-fleet-progress="${esc(fleet)}" data-progress-card title="Avanço físico geral da frota">—</span><small data-tv-field="activities" title="Atividades concluídas / total">${fleetRows.filter(row=>done(row)).length}/${fleetRows.length} ativ.</small></div></div>
   <div class="stay-ticket-status"><span class="stay-status">${esc(status)}</span><small class="stay-presence${parallel?' stay-service':''}" title="${esc(presence)}">${esc(presence)}</small>${edit?`<div class="ticket-actions">${edit}</div>`:''}</div>
   <div class="stay-meters">${meter(parallel?'Previsto*':'Previsto',planned,'stay-plan')}${meter(parallel?'Executado*':'Atual',actual,tone==='late'?'stay-over':tone==='watch'?'stay-watch-bar':'stay-real')}</div>
   <div data-tv-field="gap" class="stay-gap">${gap===null?esc(reason):(parallel?'Desvio de serviço: ':'Desvio de permanência: ')+(gap>0?'+':'')+fmt(gap,2)+(parallel?' d eq.':' d úteis')}</div>
   ${tvMode?'':`<details class="stay-detail"><summary>Horas e detalhes</summary>${boxWorkSummary(work)}</details>`}
   ${blockers.map(e=>`<small data-tv-field="impediments" class="imp-stay" title="${esc(e.reason)}">${impedimentBadge([e])} ${esc(e.reason)} · ${e.hours===null?'Sem início conhecido':fmt(e.hours,1)+' h úteis'}</small>`).join('')}
   ${parallel?'':`<footer><small data-tv-field="entry">${record?'Entrada: '+esc(officeDateTime(record.entry)):'Entrada sem horário disponível'}</small><small data-tv-field="exit">${esc(estimate)}</small></footer>`}</li>`;
 };
 const groups=new Map();
 for(const row of rows){if(!groups.has(row.box.id))groups.set(row.box.id,[]);groups.get(row.box.id).push(row);}
 const sections=[...groups.values()].sort((a,b)=>natural.compare(boxName(a[0].box.id),boxName(b[0].box.id))).map(group=>{
  const box=group[0].box, visits=group.filter(row=>!row.parallel), services=group.filter(row=>row.parallel), known=visits.filter(row=>row.actual!==null), late=group.filter(row=>row.gap>0.000001).length;
  const average=known.length?sum(known.map(row=>row.actual))/known.length:null;
  const waiting=model.queueCounts?.get(box.id)??0;
  const ordered=[...group].sort((a,b)=>natural.compare((model.equipment.get(a.fleet)?.equipment||model.equipment.get(a.fleet)?.class||''),(model.equipment.get(b.fleet)?.equipment||model.equipment.get(b.fleet)?.class||''))||natural.compare(a.fleet,b.fleet));
  // Tela normal: serviço paralelo é frota que já tem cartão no box onde está; fica recolhido para não repetir cartões.
  const folded=!tvMode&&services.length&&visits.length?services:[];
  const preview=tvMode?{visible:ordered,hidden:0,expanded:false}:listPreview(ordered.filter(row=>!folded.includes(row)),stayExpandedBoxes,box.id,cardPrefs().limits.webStay);
  const foldedList=folded.length?`<li class="stay-services"><details><summary>${pluralize(folded.length,'serviço paralelo','serviços paralelos')} · frotas com cartão no box onde estão</summary><ul class="queue-tickets stay-cards">${folded.map(renderCard).join('')}</ul></details></li>`:'';
  return `<li class="box-queue-row queue-station stay-station${tvMode?' tv-queue-box':''}" data-frame-limit="${cardPrefs().limits.tvStay}" data-box="${esc(box.id)}" data-level="${late?'high':'none'}"><header><strong>${esc(boxName(box.id))}</strong><b>${fmt(visits.length,0)}/${fmt(box.capacity,0)} ocupadas${services.length?' · '+pluralize(services.length,'serviço','serviços'):''}</b></header>
   <div class="station-mini-metrics"><span>Média física <b>${average===null?'—':fmt(average,2)+' d úteis'}</b></span><span>Acima (visitas) <b class="${visits.some(r=>r.gap>0.000001)?'red':''}">${visits.filter(r=>r.gap>0.000001).length}</b></span>${services.length?`<span>Serviços acima <b>${services.filter(r=>r.gap>0.000001).length}</b></span>`:''}<span>Em fila <b>${waiting}</b></span></div>
   ${known.length<visits.length?`<small class="station-occupancy">Média de ${known.length}/${visits.length} entradas com tempo medido</small>`:''}
   <ul class="queue-tickets stay-cards">${preview.visible.map(renderCard).join('')}${moreButton('tv-stay',box.id,preview.hidden,preview.expanded)}${foldedList}</ul></li>`;
 }).join('');
 return panel('Permanência nos boxes',`<div class="stay-summary"><span><b>${fmt(physical.length,0)}</b> em box</span>${serviceCount?`<span><b>${serviceCount}</b> ${serviceCount===1?'serviço paralelo':'serviços paralelos'}</span>`:''}<span class="${exceeded?'red':''}"><b>${fmt(exceeded,0)}</b> ${exceeded===1?'visita acima':'visitas acima'} do planejado</span>${inferred?`<span><b>${inferred}</b> aguardando confirmação</span>`:''}</div><details class="flow-method"><summary>Cobertura e serviços</summary><p class="panel-copy">${measured} com tempo medido · ${serviceExceeded} ${serviceExceeded===1?'serviço acima':'serviços acima'} do planejado · ${withoutTarget} sem comparação</p></details>${sections?'<ul class="box-queue compact-queue-grid permanence-grid">'+sections+'</ul>':'<p class="empty">Nenhuma visita confirmada ou serviço em andamento nos boxes.</p>'}`,'','Presença física: visita atual em dias úteis. Serviço: soma de horas de atividades da frota no box (todas as visitas) dividida pela jornada atual; não representa ocupação nem HH (*dias equivalentes). Sem cobertura completa, não há comparação. Saída prevista = entrada real + duração planejada da visita.');
}
function digitalInspector(model){
 const box=model.lookup.get(selectedBox);
 const row=box?.rows.find(item=>item.fleet===selected);
 if(!box)return `<div class="digital-inspector-empty"><b>Inspeção operacional</b><p>Selecione um equipamento ou box na planta para consultar os dados sem sair desta visão.</p><small>As placas exibem o avanço físico geral. ! indica impedimento ativo.</small></div>`;
 const queue=model.queueCounts.get(box.id)||0;
 const heading=`<header class="digital-inspector-heading"><div><small>${row?'Frota selecionada':'Box selecionado'}</small><h3 tabindex="-1">${esc(row?.fleet||box.name||box.id)}</h3></div>${btn('Limpar','office-clear','clear','digital-clear')}</header>`;
 if(!row){
  const c=capacityView(box), waiting=model.realQueue?.get(box.id)||[];
  return heading+`<div class="digital-inspector-metrics"><div><small>Confirmadas</small><b>${c.confirmed}/${c.capacity}</b></div><div><small>Sugeridas</small><b>${c.suggested}</b></div><div><small>Livres*</small><b>${c.free}</b></div><div><small>Em fila</small><b>${queue}</b></div></div>
   ${c.over?`<p class="digital-inspector-alert">${c.over} posições acima da capacidade.</p>`:''}<p class="panel-copy">*Saldo cadastral após posições sugeridas, não autorização de entrada. ${officeDemandCount(box)} entradas previstas em 7 dias corridos.</p>
   ${!data.scope&&data.queue_forecast?.[box.id]?`<p class="panel-copy">${esc(data.queue_forecast[box.id].reason)}${data.queue_forecast[box.id].first_vacancy?' · '+esc(dateTime(data.queue_forecast[box.id].first_vacancy)):''}</p>`:''}${boxTwinPanel(box,model.twin,!!data.scope)}<details class="office-inspector-fold" open><summary>Equipamentos no box · ${box.rows.length}</summary><div class="office-inspector-assets">${box.rows.map(asset=>`<button class="digital-asset-choice" data-action="office-map-fleet" data-id="${esc(asset.fleet)}" data-box="${esc(box.id)}"><strong>${esc(asset.fleet)}</strong><span>${esc(asset.equipment||asset.class||'')}${asset.positionSuggested?' · A confirmar':''}</span></button>`).join('')||'<p class="empty">Sem frota visível.</p>'}</div></details>
   <details class="office-inspector-fold" data-plant-queue-detail><summary>Fila operacional · ${waiting.length}</summary><ol class="office-inspector-queue">${waiting.map(e=>`<li>${esc(e.fleet)} · ${esc(queueWaitText(e))}<small>${esc(e.canEnter?'Entrada autorizada pelas regras atuais':e.entry_reason||'Aguarda liberação')}</small>${canView('actions')?btn('Consultar','office-see-progress','','secondary',`data-id="${esc(e.fleet)}"`):''}</li>`).join('')||'<li>Sem fila.</li>'}</ol></details>${btn('Enquadrar box','scene-focus','box','secondary')}`;
 }

 if(row.routine){const r=row.routine;return heading+`<div class="digital-asset-hero"><img src="${esc(fleetArt(row))}" alt=""><div><b>${esc(row.equipment||row.class||'Equipamento')}</b>${routineTag(r.type)}</div></div><div class="digital-inspector-metrics"><div><small>Avanço da etapa</small><b>${fmt(r.pct,1)}%</b></div><div><small>Permanência atual</small><b>${r.actual_days==null?'—':fmt(r.actual_days,2)+' d'}</b></div></div><p>${esc(r.name)} · O.S. ${esc(r.os)}</p><p>${esc(technicianList(r.people))}</p>${r.impediment?`<p class="digital-inspector-alert">${esc(r.impediment)}</p>`:''}${can('edit')?btn('Apontar','maintenance-manage','edit','primary',`data-id="${esc(r.order)}" data-stage="${r.stageIndex}"`):''}${passportButton(row.fleet)}`;}
 const activity=officeActivity(row.fleet,box.id),work=data.box_activity_hours?.[row.fleet]?.[box.id],stay=data.box_permanence?.[row.fleet];
 const days=stay?.box===box.id&&!row.positionSuggested?stay.actual_days:null;
 const target=stay?.box===box.id&&!row.positionSuggested?stay.planned_days:null;
 const prep=preparationState(data.fleet_readiness?.[row.fleet]);
 const independent=!!data.operational_agenda?.enabled;
 const windows=plannedWindows(independent?(data.operational_agenda.entries?.[row.fleet]?.rows||[]):plan().filter(r=>r.fleet===row.fleet));
 const next=windows.find(r=>!done(model.scope.find(x=>x.id===r.id)||r)&&r.box!==box.id&&r.start>=data.today);
 const rows=model.scope.filter(r=>r.fleet===row.fleet);
 const hours=n=>n==null?'—':fmt(n,2)+' h';
 return heading+`<div class="digital-asset-hero"><img src="${esc(fleetArt(model.equipment.get(row.fleet)||row))}" alt="" decoding="async"><div><b>${esc(row.equipment||row.class||'Equipamento')}</b>${routineTag('Reforma')}<small>${esc(box.name||box.id)} · ${row.positionSuggested?'Entrada a confirmar':'Posição registrada'}</small></div></div>
  <div class="digital-inspector-metrics"><div><small>Avanço físico geral</small><b data-fleet-progress="${esc(row.fleet)}" data-progress-plate>—</b></div><div><small>Atividades</small><b>${row.activityDone}/${row.activityTotal}</b></div></div>
  <dl class="digital-inspector-list"><div><dt>Executantes atuais</dt><dd>${esc(row.technicians?.map(personShort).join(' · ')||'Sem técnico em execução')}</dd></div><div><dt>Etapa atual / próxima</dt><dd>${activity?esc(activityTitle(activity)):'—'}</dd></div><div><dt>Permanência · prevista / realizada</dt><dd>${target==null?'—':fmt(target,2)+' d úteis'} / ${days==null?'—':fmt(days,2)+' d úteis'}</dd></div></dl><details class="office-inspector-fold"><summary>Programação e medições</summary><dl class="digital-inspector-list"><div><dt>Próximo box programado*</dt><dd>${next?esc(boxName(next.box))+' · '+esc(recordedDateTime(next.start)):'Sem próximo início futuro identificado'}</dd></div>${canView('actions')&&data.role!=='tv'?`<div><dt>Prontidão</dt><dd>${esc({done:'Preparação conferida',critical:'Item pendente',start:'Sem conferência',progress:'Parcial'}[prep])}</dd></div>`:''}<div><dt>Horas programadas no box</dt><dd>${hours(work?.planned)}</dd></div><div><dt>Horas realizadas estimadas</dt><dd>${hours(work?.actual)}</dd></div></dl></details>
  ${row.impediment?`<p class="digital-inspector-alert">${impedimentBadge(model.impediments.get(row.fleet))} ${esc(row.impediment)}</p>`:''}
  ${activity?`<div class="actions">${btn(can('edit')?'Apontar':'Consultar atividade','maintenance-manage','edit','primary',`data-id="${esc(activity.id)}"`)}</div>`:''}
  <details class="office-inspector-fold"><summary>Sequência prevista · ${windows.length} etapas com box</summary><p class="panel-copy">*Datas ${independent?'da programação semanal vigente':'do plano aprovado'}; intervalos podem ocorrer em paralelo. Não é ordem de transferência autorizada.</p><ol class="office-inspector-route">${windows.map(r=>`<li><b>${esc(boxName(r.box))}</b><small>${esc(activityStageTitle(r))} · ${esc(recordedDateTime(r.start))} → ${esc(recordedDateTime(r.end))}</small></li>`).join('')||'<li>Sem datas previstas.</li>'}</ol></details>
  <details class="office-inspector-fold"><summary>Atividades · ${rows.length}</summary>${rows.map(r=>`<div class="office-inspector-task"><b>${esc(activityStageTitle(r))}</b><small>${esc(r.status||'')} · ${fmt(r.pct||0)}%</small></div>`).join('')}</details>
  ${canView('actions')?`<details class="office-inspector-fold"><summary>Histórico de atividades</summary>${completionTimeline(row.fleet)}</details>`:''}
  <div class="actions">${passportButton(row.fleet)}${btn('Enquadrar box','scene-focus','box','secondary')}</div>`;
}
function paintDigitalInspector(){
 const el=document.querySelector('#office-digital-inspector');
 if(!el||!officeModel)return;
 if(el.closest('.has-plant-queue'))el.hidden=!officeModel.lookup.has(selectedBox);
 const identity=selectedBox+'|'+selected;
 const open=el.dataset.selection===identity?[...el.querySelectorAll('.office-inspector-fold')].map(d=>d.open):null;
 el.innerHTML=digitalInspector(officeModel);el.dataset.selection=identity;
 if(open)el.querySelectorAll('.office-inspector-fold').forEach((d,i)=>{if(i<open.length)d.open=open[i];});
 fillOfficeProgress(el);
}

const officeSearchKey=value=>String(value||'').normalize('NFD').replace(/\p{Diacritic}/gu,'').toLocaleLowerCase('pt-BR').trim();
const officeRegisteredWait=entry=>entry.queue_explicit===true||Boolean(entry.queued_at)||Boolean(entry.routine&&entry.queue_since);
function officeMatchingBoxes(items){
 const needle=officeSearchKey(officeSearch);
 return items.filter(({box,waiting,occupants})=>{
  if(officeBoxFilter&&box.id!==officeBoxFilter)return false;
  if(!needle)return true;
  const fleets=[...waiting,...occupants].map(item=>item.fleet);
  return [box.id,box.name,boxName(box.id),...fleets,...fleets.map(fleet=>officeModel.equipment.get(fleet)?.equipment)].some(value=>officeSearchKey(value).includes(needle));
 });
}
function officePlantQueue(model){
 const flows=tvMode?[...model.workspaceFlows]:officeMatchingBoxes(model.workspaceFlows);
 flows.sort((a,b)=>b.press.oldest-a.press.oldest||b.waiting.length-a.waiting.length||natural.compare(a.box.id,b.box.id));
 return plantQueueList(flows,{selectedBox,television:Boolean(tvMode),boxName});
}
const plantQueueButtonTitle=collapsed=>(collapsed?'Expandir':'Recolher')+' fila por box';
function plantQueueSidebar(model,inspector){
 const collapsed=plantQueueCollapsed[tvMode?'tv':'web'];
 return `<div class="digital-map-sidebar"><section class="plant-queue" aria-label="Fila por box">
  <h3><button type="button" class="plant-queue-toggle" data-action="${tvMode?'tv-':''}plant-queue-toggle"
   data-office-focus="plant-queue-toggle" aria-controls="office-plant-queue" aria-expanded="${!collapsed}"
   title="${plantQueueButtonTitle(collapsed)}"><span>Fila por box</span>${icon('chevron')}</button></h3>
  <div id="office-plant-queue"${collapsed?' hidden':''}>${officePlantQueue(model)}</div>
 </section>${inspector}</div>`;
}
function togglePlantQueue(button){
 const list=document.getElementById('office-plant-queue');
 if(!list)return;
 const mode=tvMode?'tv':'web',collapsed=!list.hidden;
 plantQueueCollapsed[mode]=collapsed;
 try{localStorage.setItem(plantQueuePreference[mode],collapsed?'1':'0');}catch{}
 button.setAttribute('aria-expanded',String(!collapsed));
 button.title=plantQueueButtonTitle(collapsed);
 list.hidden=collapsed;
 if(tvMode)tvHold();
}
function paintPlantQueue(){
 const host=document.querySelector('#office-plant-queue');
 if(!host)return;
 const scrollTop=host.querySelector('.plant-queue-scroll')?.scrollTop||0;
 host.innerHTML=officePlantQueue(officeModel);
 const scroll=host.querySelector('.plant-queue-scroll');
 if(scroll)scroll.scrollTop=scrollTop;
}
function captureOfficeFocus(content){
 const field=document.activeElement;
 if(!content?.contains(field)||!field.dataset.officeFocus)return null;
 return {key:field.dataset.officeFocus,start:field.selectionStart,end:field.selectionEnd};
}
function restoreOfficeFocus(content,focus){
 const field=[...content.querySelectorAll('[data-office-focus]')].find(node=>node.dataset.officeFocus===focus.key);
 field?.focus({preventScroll:true});
 if(focus.start!==null)field?.setSelectionRange?.(focus.start,focus.end);
}
function officeQueueCondition(entry){
 if(entry.awaiting_entry)return 'Presença a conferir';
 if(entry.canEnter)return entry.recommended_now?'Apta agora · recomendada':'Apta agora';
 return entry.entry_reason||queueStateText(entry);
}
function officePresenceButton(fleet,box){
 const state=fleetPresence(data,fleet);
 if(!flowEdit())return '';
 if(state.divergent)return canAuditMoves()?btn('Conferir presença','movement-audit','alert','secondary',`data-id="${esc(fleet)}"`):'';
 if(state.inferred)return confirmOfficeEntry({fleet,box},'Conferir presença');
 return '';
}
function officeQueueAction(entry,flow){
 if(!flowEdit())return '';
 if(entry.awaiting_entry)return officePresenceButton(entry.fleet,flow.box.id);
 if(!entry.canEnter)return '';
 return entry.routine?btn('Conferir entrada','maintenance-manage','arrow','primary',`data-id="${esc(entry.routine.order)}" data-stage="${entry.routine.stageIndex}" data-command="enter"`):
  btn('Conferir entrada','office-decide-entry','arrow','primary',`data-id="${esc(entry.fleet)}" data-box="${esc(flow.box.id)}" data-office-focus="entry-${esc(flow.box.id)}-${esc(entry.fleet)}"`);
}
function officePointingAction(fleet,box,activity){
 const routine=officeModel.activeRoutine.get(fleet);
 if(routine)return btn(flowEdit()?'Apontar':'Consultar atividade','maintenance-manage','edit','secondary',`data-id="${esc(routine.order)}" data-stage="${routine.stageIndex}"`);
 if(!activity)return '';
 return btn(flowEdit()?'Apontar':'Consultar atividade',flowEdit()?'actual-edit':'actual','edit','secondary',`data-id="${esc(activity.id)}" data-office-focus="point-${esc(box)}-${esc(fleet)}"`);
}
function officeDecisionRow(flow){
 const {box,waiting,occupants}=flow;
 const {confirmed,suggested,capacity}=capacityView(box);
 const pending=occupants.find(item=>item.inferred||fleetPresence(data,item.fleet).divergent);
 const exit=(data.box_pending_exits||[]).find(item=>item.box===box.id);
 const real=waiting.filter(officeRegisteredWait), entry=real.find(candidate=>candidate.canEnter)||real[0];
 const task=entry&&data.tasks.find(row=>row.id===(entry.planned_id||entry.activity));
 const stage=task?activityStageTitle(task):entry?.routine?.name||'';
 const occupant=occupants.length===1?occupants[0]:null;
 const activity=occupant?officeActivity(occupant.fleet,box.id):null;
 const execution=activity?.paused?'Etapa pausada':activity&&inExecution(activity)?'Em execução':'';
 const label=box.missing?'Destino indisponível':pending?'Presença a conferir':exit?'Retirada a confirmar':!capacity?'Fora de vigência':entry?officeQueueCondition(entry):execution||'Sem espera registrada';
 const tone=box.missing?'red':pending||exit?'amber':entry?.canEnter?'green':entry?'amber':'gray';
 const presence=box.missing?'—':data.scope?`${confirmed} confirmada(s) no escopo`:`${confirmed} de ${capacity}`;
 const detail=btn(entry?'Ver espera':'Ver box','office-decision-box','box','secondary',`data-id="${esc(box.id)}" data-office-focus="detail-${esc(box.id)}"`);
 const action=(pending?officePresenceButton(pending.fleet,box.id):exit&&flowEdit()?fleetWithdrawalControl(exit.fleet):entry?officeQueueAction(entry,flow):execution?officePointingAction(occupant.fleet,box.id,activity):'')||detail;
 return `<tr role="row"${selectedBox===box.id?' class="is-selected"':''}><th role="rowheader" scope="row">${btn(boxName(box.id),'office-decision-box','','office-decision-link',`data-id="${esc(box.id)}" aria-pressed="${selectedBox===box.id}" data-office-focus="box-${esc(box.id)}"`)}</th>
  <td role="cell" data-label="Presença">${esc(presence)}${suggested?`<small>${suggested} a conferir</small>`:''}</td>
  <td role="cell" data-label="Etapa em espera">${entry?`<strong>Frota ${esc(entry.fleet)}</strong>${stage?`<small>${esc(stage)}</small>`:''}${real.length>1?`<small>+${real.length-1} na fila</small>`:''}`:'—'}</td>
  <td role="cell">${chip(label,tone)}</td><td role="cell">${action}</td></tr>`;
}
function officeDecisionList(){
 const items=officeMatchingBoxes(officeModel.workspaceFlows);
 if(!items.length)return `<p class="empty">${officeBoxFilter||officeSearch?'Nenhum box corresponde ao filtro.':'Nenhum box cadastrado no recorte.'}</p>`;
 const rank=item=>item.occupants.some(p=>p.inferred)?0:item.waiting.some(e=>officeRegisteredWait(e)&&e.canEnter)?1:item.waiting.some(officeRegisteredWait)?2:3;
 items.sort((a,b)=>rank(a)-rank(b)||natural.compare(boxName(a.box.id),boxName(b.box.id)));
 return `<table class="office-decision-table" role="table" aria-label="Situação dos boxes"><thead role="rowgroup"><tr role="row"><th role="columnheader" scope="col">Box</th><th role="columnheader" scope="col">Presença</th><th role="columnheader" scope="col">Etapa em espera</th><th role="columnheader" scope="col">Condição</th><th role="columnheader" scope="col">Ação</th></tr></thead>
  <tbody role="rowgroup">${items.map(officeDecisionRow).join('')}</tbody></table>`;
}
function officeDecisionDetail(model){
 const flow=model.workspaceFlows.find(item=>item.box.id===selectedBox);
 if(!flow)return '';
 const visibleOccupants=flow.occupants.map(item=>{
  const routine=model.activeRoutine.get(item.fleet), activity=officeActivity(item.fleet,flow.box.id);
  const action=officePresenceButton(item.fleet,flow.box.id)||officePointingAction(item.fleet,flow.box.id,activity);
  const withdrawal=flowEdit()&&!item.inferred?fleetWithdrawalControl(item.fleet):'';
  return `<li><div><strong>Frota ${esc(item.fleet)}</strong><small>${esc(item.inferred?'Posição a conferir':routine?.name||(activity&&activityStageTitle(activity))||'Presença registrada')}</small></div><div class="actions">${action}${withdrawal}</div></li>`;
 }).join('');
 const waiting=flow.waiting.map(entry=>`<li><div><strong>Frota ${esc(entry.fleet)}</strong><small>${esc(officeQueueCondition(entry))}</small>${queueDetailsHtml(data,entry)}</div><div class="actions">${officeQueueAction(entry,flow)}${queueEditButton(entry,flow.box.id)}</div></li>`).join('');
 return `<section id="office-box-detail" class="office-box-detail" aria-labelledby="office-box-detail-title"><header><h3 id="office-box-detail-title" data-office-focus="detail-heading-${esc(flow.box.id)}" tabindex="-1">${esc(boxName(flow.box.id))}</h3>${btn('Fechar detalhe','office-clear','clear','secondary')}</header>
  <h4>Fila para este box</h4>${waiting?`<ul>${waiting}</ul>`:'<p class="empty">Sem solicitação de entrada.</p>'}
  <h4>Presenças no box</h4>${visibleOccupants?`<ul>${visibleOccupants}</ul>`:'<p class="empty">Sem presença registrada no recorte.</p>'}</section>`;
}
function officeWorkspaceControls(model){
 const choices=officeAvailableViews().map(([id,label,i])=>`<button type="button" data-action="office-view" data-id="${id}" data-office-focus="view-${id}" aria-pressed="${officeWorkspaceView===id}">${icon(i)}<span>${label}</span></button>`).join('');
 const options=model.workspaceFlows.map(({box})=>[box.id,boxName(box.id)]).sort((a,b)=>natural.compare(a[1],b[1]));
 const filter=`<label for="office-box-filter">Filtrar por box<select id="office-box-filter" data-office-focus="box-filter"><option value="">Todos os boxes</option>${options.map(([id,name])=>`<option value="${esc(id)}"${officeBoxFilter===id?' selected':''}>${esc(name)}</option>`).join('')}</select></label>`;
 const search=`<label for="office-workspace-search">Buscar frota ou box<input type="search" id="office-workspace-search" data-office-focus="search" value="${esc(officeSearch)}" spellcheck="false"></label>`;
 return `<div class="office-workspace-toolbar"><div class="segmented" role="group" aria-label="Visões da oficina">${choices}</div>${flowEdit()&&data.reform_queue?btn('Colocar na fila','reform-queue','list','primary','data-kind="queue_enqueue"'):''}</div>
  <div class="office-workspace-filters">${filter}${search}<small id="office-workspace-result" role="status">${officeWorkspaceResult()}</small></div>`;
}
function officeWorkspaceResult(){
 if(!officeSearch.trim()&&!officeBoxFilter)return '';
 return pluralize(officeMatchingBoxes(officeModel.workspaceFlows).length,'box encontrado','boxes encontrados');
}
function officeDecisionMetrics(model){
 const items=officeMatchingBoxes(model.workspaceFlows);
 const total=items.reduce((result,item)=>{
  const capacity=capacityView(item.box);
  ['free','suggested','confirmed'].forEach(key=>result[key]+=capacity[key]);
  result.waiting+=item.waiting.filter(officeRegisteredWait).length;
  return result;
 },{free:0,suggested:0,confirmed:0,waiting:0});
 const values=[[data.scope?'Presenças confirmadas no escopo':'Vagas físicas livres',data.scope?total.confirmed:total.free],['Esperas registradas',total.waiting],['Presenças a conferir',total.suggested]];
 return `<dl class="office-decision-metrics">${values.map(([label,value])=>`<div><dt>${label}</dt><dd>${fmt(value,0)}</dd></div>`).join('')}</dl>`;
}
function paintOfficeResults(){
 const result=document.querySelector('#office-workspace-result');
 if(result)result.textContent=officeWorkspaceResult();
 const list=document.querySelector('#office-decision-list');
 if(list)list.innerHTML=officeDecisionList();
 const metrics=document.querySelector('#office-decision-metrics');
 if(metrics)metrics.innerHTML=officeDecisionMetrics(officeModel);
 if(officeWorkspaceView==='movements')paintFlowBoard();
 if(officeWorkspaceView==='2d')paintOfficeBoard();
 if(officeWorkspaceView==='3d'){
  paintOfficeSceneFilter();
  paintPlantQueue();
 }
}
function paintOfficeSceneFilter(){
 const matches=new Set(officeMatchingBoxes(officeModel.workspaceFlows).map(item=>item.box.id));
 for(const plate of document.querySelectorAll('#office-scene [data-office-box]'))plate.classList.toggle('office-filter-dim',Boolean(officeSearch.trim()||officeBoxFilter)&&!matches.has(plate.dataset.officeBox));
}
function bindOfficeWorkspace(content){
 const search=content.querySelector('#office-workspace-search'),filter=content.querySelector('#office-box-filter');
 search?.addEventListener('input',()=>{officeSearch=search.value;paintOfficeResults();});
 search?.addEventListener('keydown',event=>{
  if(event.key!=='Enter')return;
  const matches=officeMatchingBoxes(officeModel.workspaceFlows);
  if(matches.length!==1)return;
  event.preventDefault();
  const exactFleet=matches[0].occupants.find(item=>officeSearchKey(item.fleet)===officeSearchKey(officeSearch));
  showOfficeBox(matches[0].box.id,exactFleet?.fleet||'');
 });
 filter?.addEventListener('change',()=>{officeBoxFilter=filter.value;paintOfficeResults();});
}
async function openOfficeTrajectory(fleet){
 if(!canView('actions')||!officeModel?.fleets.includes(fleet))return;
 pageDetail('Trajetória física · '+esc(fleet),`<p class="panel-copy">Visitas físicas registradas. A planta representa a geometria atual; não reconstrói a estrutura antiga nem presume fila ou posição em períodos sem dados.</p><div id="office-trajectory-body" role="status">Consultando visitas…</div>`);
 const host=dialog.querySelector('#office-trajectory-body');
 try{
  const result=await api('box-time',{fleets:[fleet],detail:true},AbortSignal.timeout(15000));
  if(!host.isConnected||!dialog.open)return;
  const visits=visitSequence(result.fleets?.[fleet]);
  const first=visits[0]?.entry.slice(0,10)||data.today;
  host.innerHTML=`<label>Data de consulta (fim do dia, ou agora para hoje)<input type="date" id="office-trajectory-date" min="${esc(first)}" max="${esc(data.today)}" value="${esc(data.today)}"></label><div id="office-trajectory-map"></div><details class="office-inspector-fold"><summary>Visitas registradas · ${visits.length}</summary><ol class="office-inspector-route">${visits.map(v=>`<li><b>${esc(boxName(v.box))}</b><small>${esc(recordedDateTime(v.entry))} → ${v.exit?esc(recordedDateTime(v.exit)):'Em aberto'}</small></li>`).join('')||'<li>Sem registro físico.</li>'}</ol></details>`;
  const input=host.querySelector('#office-trajectory-date'),map=host.querySelector('#office-trajectory-map');
  const paint=()=>{
   if(!input.value||!input.validity.valid)return;
   const instant=input.value===data.today?new Date(Date.now()-3*3600000).toISOString().slice(0,19):input.value+'T23:59:59';
   const result=positionAt(visits,instant);
   const zones=data.config.resources.boxes.find(b=>b.id===result.box)?.positions||[];
   const cells=Object.fromEntries(data.plant.zones.map(z=>[z.id,{tone:zones.includes(z.id)?'done':'free',name:z.name}]));
   const label=result.state==='recorded'?'Posição registrada: '+boxName(result.box):result.state==='ambiguous'?'Registros sobrepostos — posição indeterminada':'Sem visita registrada nesta data';
   map.innerHTML=`<p class="notice">${esc(label)}${result.box&&!zones.length?' · Box sem vínculo na planta atual':''}</p>${plantSvg({...data.plant,zones:data.plant.zones.map(z=>({...z,color:undefined}))},{cells,selected:zones,label:'Trajetória na geometria atual'})}`;
  };
  input.addEventListener('change',paint);paint();
 }catch(error){if(host.isConnected)host.innerHTML=`<p class="notice" role="alert">${esc(error.message||'Não foi possível consultar as visitas.')}</p>${btn('Tentar novamente','office-trajectory','refresh','secondary',`data-id="${esc(fleet)}"`)}`;}
}
function office(){
 const scope=scopeRows();
 const model=officeModel=buildOfficeModel(scope);
 model.twin=twinSnapshot(data);
 const realFlows=boxFlowData(model,true);
 model.queueCounts=new Map(realFlows.map(item=>[item.box.id,item.waiting.length]));
 model.realQueue=new Map(realFlows.map(item=>[item.box.id,item.waiting]));
 model.twinControl=twinControlModel(data,model);
 model.workspaceFlows=realFlows;
 if(!tvMode){
  if(!officeAvailableViews().some(([id])=>id===officeWorkspaceView))officeWorkspaceView='boxes';
  if(officeBoxFilter&&!realFlows.some(item=>item.box.id===officeBoxFilter))officeBoxFilter='';
 }
 if(!model.fleets.includes(selected))selected='';
 if(!model.lookup.has(selectedBox)&&!realFlows.some(item=>item.box.id===selectedBox))selectedBox='';
 if(selected&&!model.lookup.get(selectedBox)?.rows.some(row=>row.fleet===selected)){
  selectedBox=model.boxes.find(box=>box.rows.some(row=>row.fleet===selected))?.id||selectedBox;
 }
 const section=activeSection();
 const plantView=tvMode?officeMode:officeWorkspaceView;
 const plant3d=plantView==='3d';
 const plantHasQueue=plant3d&&showPlantQueue();
 const inspector=tvMode?'':`<aside id="office-digital-inspector" class="digital-inspector" aria-label="Inspeção da oficina" ${plant3d&&!model.lookup.has(selectedBox)?'hidden':''}>${digitalInspector(model)}</aside>`;
 const sidebar=plantHasQueue?plantQueueSidebar(model,inspector):inspector;
 const cameraButtons=[['Girar à esquerda','scene-left','rotateLeft'],['Girar à direita','scene-right','rotateRight'],
  ['Aproximar','scene-in','zoomIn'],['Afastar','scene-out','zoomOut']];
 const toolbar=`<div class="office-map-toolbar no-print" id="office-camera-controls" role="group" aria-label="Controles da planta" ${plantView==='3d'?'':'hidden'}>
  ${cameraButtons.map(([label,action,image])=>`<button type="button" class="office-icon" data-action="${action}"
   aria-label="${label}" title="${label}">${icon(image)}</button>`).join('')}
  ${btn('Enquadrar','scene-reset','box','secondary','title="Enquadrar todos os boxes"')}
  ${btn('Galpão','scene-architecture','layers','secondary',`aria-pressed="${officeArchitecture}" title="Mostrar ou ocultar a estrutura do galpão"`)}
  ${selectedBox||selected?btn('Limpar seleção','office-clear','clear'):''}${btn('','scene-fullscreen','expand','secondary icon-only','title="Tela cheia" aria-label="Tela cheia"')}</div>`;
 const scene=`${tvMode?officeCompact(model)+`<div class="tv-plant-layers segmented" aria-label="Camadas da planta">${officeAllowedSections().map(([id,label,hint])=>`<button type="button" data-action="office-section" data-id="${id}" title="${esc(hint)}" aria-pressed="${activeSection()===id}">${esc(label)}</button>`).join('')}</div>`:officeMapControls()}
  <div class="digital-map-layout${plantHasQueue?' has-plant-queue':''}"><div class="digital-map-main"><div id="office-scene-box" ${plant3d?'':'hidden'}>${tvMode?'':toolbar}<div class="office-scene-scroll" tabindex="0" aria-label="Mapa interativo da oficina"><div id="office-scene" class="office"></div></div></div>
  <div id="plant2d-host" class="plant2d-host" ${plantView==='2d'?'':'hidden'}>${plantView==='2d'?officePlantMap(model):''}</div></div>${sidebar}</div>
  <div id="office-scene-message" class="office-scene-message" role="status"></div>
  <div class="office-legend-row"><div id="office-legend">${officeLegend(model)}</div></div>
  <div id="office-progress-status" class="office-progress-status" role="status"></div>`;
 const tvCamera=tvMode&&plantView==='3d'?`<div class="actions tv-plant-camera">
  ${btn('Enquadrar boxes','scene-reset','box','secondary')}${btn('Vista de cima','scene-top','map','secondary')}</div>`:'';
 const mapPanel=panel('Planta da oficina',scene,tvCamera,'Clique no box ou na frota para ver o que está em execução. Marcador ! na placa: vermelho, parada total; âmbar, parcial.');
 if(tvMode){
  const content={
   plant:()=>`<div class="office-plant-panel">${mapPanel}</div>`,
   flow:()=>tvBoxViewport('flow',boxFlowPanel(model)),
   assets:()=>`<section class="panel office-drill-panel"><div class="panel-head"><div><h2>Detalhamento por box e ativo</h2>
    <p class="panel-copy">Toque em uma linha para ver os processos de cada disciplina.</p></div></div><div id="office-drill">${officeDrill(model)}</div></section>`,
   permanence:()=>tvBoxScreen('permanence',model)
  };
  return tvRun(tvMode.section).map(id=>tvSection(id,`<div class="office-board stack">${content[id]()}</div>`,id==='plant'?'tv-plant-slide':['permanence','flow'].includes(id)?'tv-box-single':'')).join('');
 }
 const boxes=officeWorkspaceView==='boxes'?`<section id="office-boxes" class="panel office-workspace-boxes"><div id="office-decision-metrics">${officeDecisionMetrics(model)}</div>
  <div id="office-decision-list">${officeDecisionList()}</div><div id="office-decision-detail">${officeDecisionDetail(model)}</div></section>`:'';
 const movements=officeWorkspaceView==='movements'?layoutBlock('office','office-movements',`<div id="office-view-movements" class="stack">${boxFlowPanel(model)}<details class="panel"><summary>Fila por box · tempos e critérios</summary>${boxQueuePanel(model,{followup:false})}</details></div>`):'';
 const map=plantView==='2d'||plantView==='3d'?layoutBlock('office','office-plant-'+plantView,`<div id="office-view-${plantView}" class="office-plant-panel">${mapPanel}</div>`):'';
 const followup=layoutBlockVisible('office','office-followup')?`<div id="office-followup">${queueFollowupPanel(officeWorkspaceView==='boxes'&&!realFlows.some(item=>item.waiting.some(officeRegisteredWait)))}</div>`:'';
 const analysis=layoutBlockVisible('office','office-analysis')?officeAnalysis(model):'';
 return `<section class="office-shell office-section-${section} stack">
  <div id="office-workspace" class="stack">${officeWorkspaceControls(model)}${boxes}${movements}${map}</div>${followup}${analysis}</section>`;
}
function officeAnalysis(model){
 const risks=boxRiskEntries(),week=monday(data.today),substitutions=substitutionsIn(week,add(week,6),model.scope,{includePlanned:false});
 return `<details id="office-analysis" class="panel office-analysis"><summary>Análises da oficina</summary><div class="stack">
  ${twinControlPanel(model.twinControl)}${boxPermanencePanel(model)}${recordedWorkPanel(model.scope)}${impedimentPanel(filterRows(model.scope))}
  <details class="panel office-table-details office-drill-details"><summary>Detalhamento por box e ativo</summary><div id="office-drill">${officeDrill(model)}</div></details>
  ${risks.length?panel('Alertas de ocupação',boxRiskTable(risks)):''}
  ${substitutions.length?`<details class="panel office-table-details"><summary>Trocas registradas na semana</summary>${substitutionTable(substitutions)}</details>`:''}</div></details>`;
}
// Dados de uma frota para os cartões e a ficha: etapas concluídas, em execução e a próxima do plano.
function fleetPhase(fleet){
 const rows=officeModel.scope.filter(row=>row.fleet===fleet)
  .sort((a,b)=>(a.start||'9999').localeCompare(b.start||'9999')||natural.compare(String(a.stage),String(b.stage)));
 const active=rows.filter(productiveExecution);
 return {rows,total:rows.length,finished:rows.filter(row=>done(row)),active,blocked:rows.find(row=>activityOpen(row)&&fullStop(row)),
  next:rows.find(row=>!done(row)&&!active.includes(row))||null};
}
const stampClock=new Intl.DateTimeFormat('pt-BR',{hour:'2-digit',minute:'2-digit',timeZone:'America/Sao_Paulo'});
function entryStamp(fleet){
 if(officeModel.positions[fleet]?.inferred)return {label:'Entrada sugerida',value:'pela atividade em andamento'};
 const stamp=data.positions[fleet]?.stamp||officeModel.positions[fleet]?.stamp;
 if(!stamp)return null;
 const moment=new Date(stamp),same=operationDay.format(moment)===data.today;
 return {label:'Entrada registrada',value:(same?'':date(operationDay.format(moment)).slice(0,5)+' ')+stampClock.format(moment).replace(':','h')};
}
function officeFleetCard(row){
 if(row.routine){const r=row.routine;return `<article class="office-fleet-card"><b>${esc(row.fleet)}</b>${routineTag(r.type)}<small>${esc(r.name)} · ${fmt(r.pct,1)}%</small>${presenceSummaryHtml(maintenancePresence(data,row.fleet,r,{mode:'routine',order:r.order,index:r.stageIndex}))}${!tvMode&&r?btn('Gerenciar','maintenance-manage','','secondary',`data-id="${esc(r.order)}" data-stage="${r.stageIndex}"`):''}</article>`;}
 const phase=fleetPhase(row.fleet),stamp=entryStamp(row.fleet),running=phase.active[0];
 const everything=phase.total&&phase.finished.length===phase.total;
 const own=officeModel.equipment.get(row.fleet)||row;
 return `<article class="office-fleet-card${row.fleet===selected?' is-selected':''}">
  <button type="button" class="office-fleet-card-head" data-action="office-select" data-id="${esc(row.fleet)}" aria-pressed="${row.fleet===selected}">
   ${officeIllustration(fleetArt(own),'box')}<span class="office-fleet-card-name"><small>Frota ${esc(row.fleet)}</small><strong>${esc(row.equipment)}</strong></span>
   <span class="office-fleet-card-pct" data-fleet-progress="${esc(row.fleet)}" data-progress-card>—</span></button>
  <dl class="office-fleet-facts">
   <div><dt>${running?'Em execução':phase.blocked?'Parada total':'Situação'}</dt><dd>${esc(running?activityTitle(running):phase.blocked?activityTitle(phase.blocked):everything?'Todas as etapas concluídas':'Aguardando início')}</dd></div>
   ${stamp?`<div><dt>${stamp.label}</dt><dd>${esc(stamp.value)}</dd></div>`:''}
   ${phase.next?`<div><dt>Próxima etapa</dt><dd>${esc(activityTitle(phase.next))}</dd></div>`:''}</dl>
  <div class="office-inspector-actions actions no-print">${btn('Ver avanço da frota','office-see-progress','arrow','primary',`data-id="${esc(row.fleet)}"`)}</div></article>`;
}
function queueWaiting(entry){
 if(entry.reason)return entry.reason;
 const planned=data.operation_blockers?.[entry.planned_id];
 const task=planned?.dependency&&data.tasks.find(item=>item.id===planned.dependency);
 if(!task)return 'Aguardando condição de liberação';
 const event=planned.type==='II'?'início':'conclusão';
 const lag=planned.lag?` + ${fmt(planned.lag,0)} min`:'';
 return `Aguarda ${event} de ${activityStageTitle(task)}${lag}`;
}
function boxFlowData(model,overview=false){
 const pressure=new Map(queueBoxes().map(item=>[item.box,item]));
 const reserved=new Map((data.box_reserved||[]).map(item=>[item.fleet,item]));
 const admissions=data.box_admission||{};
 const current=Date.now();
 const transitionFleets=new Set(Object.values(admissions).flatMap(item=>item.automatic.map(entry=>entry.fleet)));
 const boxes=[...model.boxes],known=new Set(boxes.map(box=>box.id));
 for(const [id,state] of pressure)if(state.waiting.length&&!known.has(id)){
  boxes.push({id,capacity:null,missing:true,actual:Object.entries(data.box_positions||{}).filter(([,position])=>position.box===id).map(([fleet,position])=>({fleet,...position}))});
 }
 return boxes.filter(box=>overview||box.capacity||pressure.get(box.id)?.waiting.length).map(box=>{
  const press=pressure.get(box.id);
  const occupants=box.actual.map(position=>({...position,reserved:reserved.get(position.fleet)||null,note:overview?'':occupantNote(position.fleet)}));
  const admission=admissions[box.id]||{free:Math.max(0,box.capacity-box.actual.length),used:box.actual.length,manual_free:0,automatic:[]};
  const plannedQueue=press?.waiting||[], byFleet=new Map(plannedQueue.map(entry=>[entry.fleet,entry]));
  let waiting=admission.automatic.map(item=>({
   ...(byFleet.get(item.fleet)||waitingFleet({fleet:item.fleet,planned_id:item.activity,planned_start:item.planned_start,released_at:item.released_at},current)),
   automatic:false,canEnter:item.can_enter
  }));
  const blocked=(data.box_queue?.[box.id]||[]).filter(entry=>!entry.ready&&!transitionFleets.has(entry.fleet)&&!plannedQueue.some(item=>item.fleet===entry.fleet));
  const manual=plannedQueue.filter(entry=>!transitionFleets.has(entry.fleet)).sort((a,b)=>
   String(queueSince(a)||'').localeCompare(String(queueSince(b)||''))||compareFleets(a.fleet,b.fleet));
  let free=admission.manual_free;
  for(const entry of manual){
   const classification=model.equipment.get(entry.fleet)?.class;
   if(box.classes?.length&&!box.classes.includes(classification)){
    blocked.push({...entry,reason:'A classe da frota não é compatível com este box'});
   }else{
    waiting.push({...entry,canEnter:free>0,automatic:false});
    free--;
   }
  }
  // FIFO operacional entre frotas liberadas, sem alterar a baseline.
  waiting.sort((a,b)=>b.minutes-a.minutes||String(a.released_at||a.planned_start||'9999').localeCompare(String(b.released_at||b.planned_start||'9999'))||compareFleets(a.fleet,b.fleet));
  waiting.forEach((entry,index)=>{entry.canEnter=index<admission.free;});
  if(Array.isArray(admission.operational)){
   waiting=plannedQueue.map(entry=>({
    ...entry,canEnter:entry.can_enter===true,
    routine:entry.routine_order?routineEntries(data).find(r=>r.order===entry.routine_order&&r.stageIndex===entry.stage_index):null
   }));
  }
  // A missing reservation is planning advice; it does not create an admission hold or a waiting clock.
  for(const entry of data.box_queue?.[box.id]||[]){if(entry.awaiting_entry&&!waiting.some(w=>w.fleet===entry.fleet))waiting.push({...waitingFleet(entry,current),canEnter:false,awaiting_entry:true,entry_reason:AWAITING_ENTRY});}
  waiting.sort((a,b)=>Number(!!b.awaiting_entry)-Number(!!a.awaiting_entry)||(a.rank??Infinity)-(b.rank??Infinity)||b.minutes-a.minutes||compareFleets(a.fleet,b.fleet));
  const oldest=Math.max(0,...waiting.map(entry=>entry.minutes));
  const level=data.scope?(waiting.length?'queue':'none'):press?.level||(waiting.length?(admission.free?'open':'queue'):'none');
  const exits=overview&&!tvMode?null:new Map(occupants.map(item=>[item.fleet,flowRelease(item,box,model.scope)]));
  return {box,press:{oldest},level,waiting,blocked,occupants,exits,free:admission.free,used:admission.used};
 });
}
function flowRelease(item,box,scope){
 if(item.routine){const r=routineRunning(data).find(s=>s.fleet===item.fleet);return {fleet:item.fleet,closing:r?{activity:r.name,stage:String(r.stageIndex+1)}:null,reference:r&&!r.operational_hold&&!r.exit_pending&&officeTime(r.operational_end||r.end)>Date.now()?(r.operational_end||r.end):'',stale:false,late:!!r&&officeTime(r.end)<Date.now(),pending:1};}
 const open=scope.filter(row=>row.fleet===item.fleet&&!done(row)&&
  (row.box===box.id||!row.box&&row.required_box===box.id));
 const reference=data.box_release_references?.[item.fleet];
 const end=reference?officeTime(reference):NaN;
 const matching=Number.isFinite(end)?open.find(row=>officeTime(row.end)===end):null;
 const closing=matching||open.slice().sort((a,b)=>(b.end||'').localeCompare(a.end||'')||natural.compare(b.stage,a.stage))[0];
 const stale=(data.stale_updates||[]).some(row=>row.fleet===item.fleet);
 const late=open.some(row=>overdue(row));
 return {fleet:item.fleet,closing,reference:!late&&end>Date.now()?reference:'',stale,late,
  pending:open.length};
}
function flowReleaseText(info){
 return info.reference?'Liberação planejada em '+officeDateTime(info.reference):'Saída a confirmar';
}
function flowReleaseStage(info){
 return info?.closing?activityStageTitle(info.closing):'Etapa de liberação a confirmar';
}
// Quadro de fluxo (V6.9.7): uma linha por box, da esquerda para a direita: Box · Fila · No box · Saída.
function flowOccupantCell(item){
 const {fleet,inferred,note}=item;
 if(item.routine){const r=routineRunning(data).find(s=>s.fleet===fleet);return `<span class="flow-occupant"><b>${esc(fleet)}</b>${r?routineTag(r.type)+`<small>${esc(r.name)} · ${fmt(r.pct,1)}%</small>`:''}${!tvMode&&r?btn('Gerenciar','maintenance-manage','','secondary',`data-id="${esc(r.order)}" data-stage="${r.stageIndex}"`):''}</span>`;}
 const equipment=officeModel.equipment.get(fleet)?.equipment||'';
 const info=inferred?'<small class="amber">Entrada sugerida pela atividade em andamento · falta confirmar</small>':note?`<small class="amber">${esc(note)}</small>`:'';
 const phase=fleetPhase(fleet), running=phase.active[0], hours=fleetHours(phase.rows,{isDone:done}), tally=activityTally(phase.rows);
 const now=running?`<small class="flow-running"><b>Em execução:</b> ${esc(activityTitle(running))} · ${fmt(running.pct)}%</small>`:
  phase.next?`<small class="muted">Nada em execução · próxima: ${esc(activityTitle(phase.next))}</small>`:phase.total?'<small class="muted">Todas as etapas concluídas</small>':'';
 const progress=tally.total?`<span class="flow-progress">${progressMeter(hours.pct,100)}<small>Realizado <b>${fmt(hours.pct,0)}%</b> · ${tallyLinks(tally,fleet)}</small></span>`:'';
 return `<span class="flow-occupant">${btn(fleet+(equipment?' · '+equipment:''),'queue-fleet','','office-fleet-link',`data-id="${esc(fleet)}"`)}${now}${progress}${info}</span>`;
}
// Saída: o que se sabe da saída da frota (reserva no Principal ou prazo da etapa em curso) e as ações de saída e de troca de box.
function flowExitCell(item,box,release){
 const {fleet,inferred,reserved,note}=item;
 if(item.routine){const r=routineRunning(data).find(s=>s.fleet===fleet);return `<span class="flow-exit"><small>A vaga permanece ocupada até confirmar a retirada física.</small>${r&&!tvMode?withdrawalButtonHtml(withdrawalState(data,fleet,{mode:'routine',stage:r,order:r.order,index:r.stageIndex}),`data-action="maintenance-manage" data-id="${esc(r.order)}" data-stage="${r.stageIndex}" data-command="exit"`):''}${r&&!tvMode?btn('Gerenciar','maintenance-manage','','secondary',`data-id="${esc(r.order)}" data-stage="${r.stageIndex}"`):''}</span>`;}
 const row=officeActivity(fleet,box.id);
 const live=row&&!done(row)&&row.end?row:null;
 const lines=[];
 if(reserved)lines.push(`<small>Até a etapa ${esc(reserved.until_stage)} neste box · próxima etapa ${esc(reserved.next_stage)}${reserved.next_box?' em '+esc(boxName(reserved.next_box)):''}</small>`);
 if(live)lines.push(`<small class="${overdue(live)?'red':''}">Prazo da etapa em andamento · ${esc(recordedDateTime(approvedDeadline(live)))}</small>`);
 const exit=`<span class="flow-release-callout" data-confirmed-plan="${Boolean(release.reference)}">
  <small>Frota ${esc(fleet)} · ${release.closing?'Última etapa do box':'Liberação a confirmar'}</small>
  <b>${esc(flowReleaseStage(release))}</b><span>${esc(flowReleaseText(release))}</span></span>`;
 const edit=flowEdit();
 const actions=tvMode?'':(edit&&inferred?confirmOfficeEntry(item):'')+
  withdrawalButtonHtml(withdrawalState(data,fleet),`data-action="box-exit" data-id="${esc(fleet)}"`)+
  (edit&&reserved?.ready&&reserved.next_box?btn('Mover para '+boxName(reserved.next_box),'box-move','arrow','secondary',`data-id="${esc(fleet)}" data-box="${esc(reserved.next_box)}"`):'');
 return `<span class="flow-exit">${exit}${lines.join('')}${actions?`<span class="flow-actions no-print">${actions}</span>`:''}</span>`;
}
function flowWaiting(entry,index,flowBox){
 const since=entry.queued_at?'na fila há '+waitText(entry.minutes):entry.awaiting_entry?'iniciada há '+waitText(entry.minutes):entry.released_at?'liberada há '+waitText(entry.minutes):entry.late?'atrasada há '+waitText(entry.minutes):
  entry.planned_start?'esperando há '+waitText(entry.minutes):'liberada para entrada';
 const band=waitBand(entry,goals().queue_days);
 const edit=flowEdit();
 const canEnter=edit&&entry.canEnter&&!entry.routine;
 if(entry.routine)return queueTicket(entry,index+1,new Map(data.config.equipment.map(a=>[a.fleet,a])),goals().queue_days,flowBox.box.id);
 return `<li class="flow-fleet${entry.late?' is-late':''}" data-fleet="${esc(entry.fleet)}" data-box="${esc(flowBox.box.id)}"${canEnter?` draggable="true" title="Arraste até o ${esc(boxName(flowBox.box.id))} para registrar a entrada"`:''}><b class="flow-rank">${entry.rank||index+1}</b>
  <span>${btn('Frota '+entry.fleet,'queue-fleet','','office-fleet-link',`data-id="${esc(entry.fleet)}"`)}
   <small class="flow-wait wait-${band.tone}">${band.tone==='unknown'?'Espera sem referência':esc(since)}${entry.early?' · antecipada':''}</small>${queueDetailsHtml(data,entry)}${entry.entry_reason?`<small class="amber">${esc(entry.entry_reason)}</small>`:entry.staff_people?.length?`<small>${esc(technicianList(entry.staff_people))}</small>`:''}
   </span>
  <span class="ticket-physical flow-physical" data-fleet-progress="${esc(entry.fleet)}" data-progress-card title="Avanço físico geral da frota">—</span>${entry.hours>0?`<small>${fmt(entry.hours)} h por fazer</small>`:''}${queueEditButton(entry,flowBox.box.id)}
  ${entry.awaiting_entry&&edit?confirmOfficeEntry({fleet:entry.fleet,box:flowBox.box.id}):canEnter?btn('Entrar','box-enter','arrow','secondary',`data-id="${esc(entry.fleet)}" data-box="${esc(flowBox.box.id)}"`):''}</li>`;
}
function flowQueueCell(flowBox){
 const {waiting,blocked}=flowBox;
 const ready=waiting.map((entry,index)=>({entry,index})).filter(({entry})=>entry.canEnter);
 const heldEntries=waiting.map((entry,index)=>({entry,index})).filter(({entry})=>!entry.canEnter&&entry.queue_state==='blocked');
 const queued=waiting.map((entry,index)=>({entry,index})).filter(({entry})=>!entry.canEnter&&entry.queue_state!=='blocked');
 const lane=(title,tone,items)=>items.length?`<section class="flow-lane is-${tone}"><h4>${title} <b>${fmt(items.length,0)}</b></h4>
  <ol class="flow-queue">${items.map(({entry,index})=>flowWaiting(entry,index,flowBox)).join('')}</ol>
  </section>`:'';
 const held=blocked.length?`<section class="flow-lane is-held"><h4>Aguardando liberação <b>${fmt(blocked.length,0)}</b></h4><ul class="flow-blocked">${blocked.map(entry=>`<li>${btn('Frota '+entry.fleet,'queue-fleet','','office-fleet-link',`data-id="${esc(entry.fleet)}"`)}
  <small>${esc(queueWaiting(entry))}</small>${queueEditButton(entry)}</li>`).join('')}</ul></section>`:'';
 return {ready:lane('Aptas individualmente','ready',ready),waiting:lane('Aguardando vaga ou equipe','waiting',queued)+lane('Aguardando liberação','held',heldEntries)+held};
}
// Um cartão por box com movimento (V6.9.11): quem está no box, com o que executa e quanto já fez, e a fila. Os boxes livres e sem
// fila ficam juntos numa faixa só, para não ocupar a tela com cartões vazios.
const flowIdle=item=>!item.occupants.length&&!item.waiting.length&&!item.blocked.length;
function flowRow(flowBox){
 const {box,level,waiting,blocked,occupants,free,used,press,exits}=flowBox;
 const on=selectedBox===box.id;
 let chipTone=level==='high'?'red':level==='open'?'blue':level==='queue'?'amber':'green';
 const idleOccupant=level==='none'&&!blocked.length&&occupants.some(p=>p.note);
 const label=level==='none'?(blocked.length?'Aguardando liberação':idleOccupant?'Conferir ocupante':'Sem fila'):LEVEL_TEXT[level];
 if(idleOccupant)chipTone='amber';
 const confirmed=occupants.filter(p=>!p.inferred).length, inferred=occupants.length-confirmed;
 const slots=box.missing?'Destino indisponível · altere o box da espera':data.scope?`${confirmed} posição(ões) confirmada(s) no seu escopo · capacidade cadastrada ${box.capacity}`:`${confirmed}/${box.capacity} confirmadas${inferred?' · '+inferred+(inferred===1?' sugerida':' sugeridas'):''} · ${free} disponíveis`;
 // O cartão já mostra a fila na própria coluna; o painel do box embutido não a repete.
 const detail=on&&!tvMode&&!box.missing?`<div id="office-detail" class="flow-detail">${officeDetails(flowBox,{queue:false})}</div>`:'';
 if(tvMode){
  const entries=[...occupants.map(item=>({fleet:item.fleet,label:item.inferred?'Posição sugerida':'No box',detail:flowReleaseStage(exits.get(item.fleet)),tone:item.inferred?'amber':'green'})),...waiting.map((item,index)=>({fleet:item.fleet,label:`${item.rank||index+1}º · ${queueStateText(item)}`,detail:queueWaitText(item)+' · '+queueSourceText(item)+(item.entry_reason?' · '+item.entry_reason:''),tone:item.canEnter?'green':'amber'})),...blocked.map(item=>({fleet:item.fleet,label:'Aguardando liberação',detail:queueWaiting(item),tone:'muted'}))];
  const size=Math.max(1,entries.length),count=1;
  return Array.from({length:count},(_,part)=>`<article class="flow-row flow-compact is-${level} flow-tv-page" data-box="${esc(box.id)}" data-level="${level}"><header class="flow-card-head"><b>${esc(boxName(box.id))}</b>${chip(label,chipTone)}<small>${esc(slots)}${count>1?' · '+(part+1)+'/'+count:''}</small></header><div class="movement-tv-list">${entries.slice(part*size,(part+1)*size).map(e=>`<div><b>${esc(e.fleet)}</b><span>${esc(e.label)}</span><small>${esc(e.detail)}</small></div>`).join('')||'<small>Sem movimentação.</small>'}</div></article>`).join('');
 }
 if(box.missing){
  const queue=flowQueueCell(flowBox);
  return `<article class="flow-row is-queue" data-box="${esc(box.id)}"><header class="flow-card-head"><b>${esc(boxName(box.id))} · destino indisponível</b><small>Altere o box da espera para um destino cadastrado e compatível.</small></header><div class="flow-queue-cell flow-queue-backlog">${queue.ready}${queue.waiting}</div></article>`;
 }
 if(!on){
  const ready=waiting.filter(entry=>entry.canEnter).length;
  const first=waiting[0];
  return `<article class="flow-row flow-compact is-${level}" data-box="${esc(box.id)}" data-free="${free}" data-level="${level}">
   <header class="flow-card-head"><button type="button" class="flow-box-name" data-action="flow-box-select" data-id="${esc(box.id)}" aria-pressed="false">${esc(boxName(box.id))}</button>${chip(label,chipTone)}</header>
   <div class="flow-compact-metrics"><span><small>${data.scope?'Posições no escopo':'Ocupação'}</small><b>${box.missing?'Indisponível':data.scope?confirmed:confirmed+'/'+box.capacity}</b></span><span><small>Fila</small><b>${waiting.length}</b></span><span><small>Aptas individualmente</small><b>${ready}</b></span><span><small>Bloqueadas</small><b>${blocked.length+waiting.filter(entry=>entry.queue_state==='blocked').length}</b></span></div>
   ${ready?`<div class="station-ready">${esc(admissionSummary(ready,data.scope?null:data.box_admission?.[box.id]?.free_slots))}</div>`:''}
   <div class="flow-compact-foot"><small>${occupants.length?'Posições: '+esc(occupants.map(item=>item.fleet+(item.inferred?' (sug.)':'')+(item.note?' · '+item.note:'')).join(', ')):'Sem ocupante'}</small>${first?`<small class="wait-${waitBand(first,goals().queue_days).tone}">Próxima: <b>${esc(first.fleet)}</b> · ${esc(queueWaitText(first))}</small>`:''}${btn('Ver detalhes','flow-box-select','chevron','secondary',`data-id="${esc(box.id)}"`)}</div>
  </article>`;
 }
 const inside=occupants.map(item=>`<div class="flow-in">${flowOccupantCell(item)}</div>`).join('');
 const releases=occupants.map(item=>flowExitCell(item,box,exits.get(item.fleet))).join('');
 const slotsFree=!data.scope&&free?'<span class="flow-free">'+esc(pluralize(free,'vaga livre','vagas livres'))+'</span>':'';
 const queue=flowQueueCell(flowBox);

 return `<article class="flow-row is-${level}${on?' is-selected':''}" data-box="${esc(box.id)}" data-free="${free}" data-level="${level}" aria-label="${esc(boxName(box.id))}">
  <header class="flow-card-head">
   <button type="button" class="flow-box-name" data-action="flow-box-select" data-id="${esc(box.id)}" aria-pressed="${on}" title="Mostrar o ${esc(boxName(box.id))} na planta">${esc(boxName(box.id))}</button>
   ${chip(label,chipTone)}<small class="flow-slots">${esc(slots)}${waiting.length?' · '+esc(pluralize(waiting.length,'frota esperando','frotas esperando'))+' · maior espera '+esc(waitText(press.oldest)):''}</small></header>
  <div class="flow-card-body">
   <section class="flow-column flow-in-box" aria-label="Ocupação de ${esc(boxName(box.id))}"><div class="flow-in-heading"><h4>No box</h4>${slotsFree}</div>
    ${inside||'<small class="muted">Sem frota registrada.</small>'}</section>
   <section class="flow-column flow-release-column" aria-label="Liberação da vaga"><div class="flow-in-heading"><h4>O que libera a vaga</h4></div>
    ${releases||'<small class="muted">Nenhum ocupante visível para liberar a vaga.</small>'}</section>
   <section class="flow-column flow-ready-column" aria-label="Aptas individualmente">
    ${queue.ready||'<div class="flow-in-heading"><h4>Aptas individualmente</h4></div><small class="muted">Nenhuma frota elegível neste momento. Vaga e equipe serão reavaliadas na confirmação.</small>'}</section>
  </div>
  ${queue.waiting?`<div class="flow-queue-cell flow-queue-backlog">${queue.waiting}</div>`:''}
  ${detail}</article>`;
}
function flowIdleStrip(items,title=data.scope?'Boxes sem movimento visível no seu escopo':'Boxes livres, sem fila'){
 if(!items.length)return '';
 return `<section class="flow-idle" aria-label="${esc(title)}"><h3>${esc(title)} <b>${fmt(items.length,0)}</b></h3>
  <ul>${items.map(item=>`<li><button type="button" class="flow-idle-box" data-action="flow-box-select" data-id="${esc(item.box.id)}" aria-pressed="${selectedBox===item.box.id}"
   title="Mostrar o ${esc(boxName(item.box.id))} na planta">${esc(boxName(item.box.id))}</button><small>${data.scope?'Capacidade cadastrada: '+fmt(item.box.capacity,0):item.occupants?.length?`${fmt(item.occupants.filter(p=>!p.inferred).length,0)}/${fmt(item.box.capacity,0)}`:`${fmt(item.box.capacity,0)} ${item.box.capacity===1?'vaga':'vagas'}`}</small></li>`).join('')}</ul></section>`;
}
// Por que a frota espera (V6.9.11): há vaga e é só entrar, ou o box está cheio e quem o segura (com o prazo da etapa e o último
// apontamento), ou ela está na vez de outra frota da fila.
// Resumo da fila e onde atuar primeiro (V6.9.11): quantas frotas esperam entrada, por quê e há quanto tempo.
function flowSummary(items){
 const waiting=items.flatMap(item=>item.waiting), stats=queueWaitStats(waiting);
 const ready=waiting.filter(entry=>entry.canEnter).length, held=waiting.filter(entry=>entry.queue_state==='blocked').length+sum(items.map(item=>item.blocked.length));
 return `<div class="flow-summary compact-flow-summary" aria-label="Resumo da fila de entrada"><span><b>${stats.count}</b> em fila</span><span><b>${ready}</b> aptas individualmente</span><span><b>${held}</b> aguardam liberação</span><span>Idade média da solicitação <b>${stats.average===null?'—':esc(waitText(stats.average))}</b></span></div>`;
}
function movementOverview(items){
 const confirmed=item=>item.occupants.filter(p=>!p.inferred).length;
 const risks=items.filter(item=>item.free>0&&item.waiting.some(e=>e.canEnter)||item.occupants.some(p=>p.inferred)||item.occupants.some(p=>data.box_permanence?.[p.fleet]?.planned_days!=null&&data.box_permanence?.[p.fleet]?.actual_days>data.box_permanence?.[p.fleet]?.planned_days));
 const now=Date.now(), horizon=now+7*86400000;
 const future=items.map(item=>({item,entries:(data.box_queue?.[item.box.id]||[]).filter(e=>!item.waiting.some(w=>w.fleet===e.fleet)&&officeTime(e.planned_start)>now&&officeTime(e.planned_start)<=horizon)})).filter(x=>x.entries.length);
 return `<div class="movement-overview"><section><h3>Capacidade dos boxes</h3><p class="panel-copy">Posição confirmada, reserva sugerida e vagas disponíveis.</p><div class="movement-capacity">${items.map(item=>{const c=confirmed(item),suggested=item.occupants.length-c;return `<button type="button" data-action="flow-box-select" data-id="${esc(item.box.id)}"><b>${esc(boxName(item.box.id))}</b><span class="movement-slots" aria-hidden="true">${Array.from({length:item.box.capacity},(_,i)=>`<i class="${i<c?'occupied':i<c+suggested?'suggested':''}"></i>`).join('')}</span><small>${item.box.missing?'Destino indisponível':c+'/'+item.box.capacity+' confirmadas'}${suggested?' · '+suggested+' sugeridas':''} · ${item.waiting.length} fila</small></button>`}).join('')}</div></section><section><h3>Alertas de movimentação <b>${risks.length}</b></h3>${risks.map(item=>`<button type="button" class="movement-alert" data-action="flow-box-select" data-id="${esc(item.box.id)}"><b>${esc(boxName(item.box.id))}</b><small>${[item.free>0&&item.waiting.some(e=>e.canEnter)?'Vaga livre com fila':'',item.occupants.some(p=>p.inferred)?'Entrada a confirmar':'',item.occupants.some(p=>data.box_permanence?.[p.fleet]?.planned_days!=null&&data.box_permanence?.[p.fleet]?.actual_days>data.box_permanence?.[p.fleet]?.planned_days)?'Permanência excedida':''].filter(Boolean).join(' · ')}</small></button>`).join('')||'<p class="empty">Sem alertas destes tipos.</p>'}</section><section><h3>Demanda futura · 7 dias corridos</h3><p class="panel-copy">Próxima etapa prevista por frota, sem somar à fila real. Não é previsão de liberação nem capacidade diária.</p>${future.map(({item,entries})=>`<details><summary>${esc(boxName(item.box.id))} · <b>${entries.length}</b></summary>${entries.map(e=>`<p>${esc(e.fleet)} · ${esc(recordedDateTime(e.planned_start))} · ${e.ready?'Início futuro':'Aguarda liberação'}</p>`).join('')}</details>`).join('')||'<p class="empty">Sem próximas etapas no horizonte.</p>'}</section></div>`;
}
function openMovementCenter(){
 const items=boxFlowData(officeModel), entries=items.flatMap(item=>item.waiting.map(e=>({item,e}))).sort((a,b)=>b.e.minutes-a.e.minutes);
 const occupants=items.flatMap(item=>item.occupants.map(p=>({item,p})));
 const entryRows=entries.map(({item,e})=>`<div class="movement-center-row"><b>${esc(e.fleet)}</b><span>${esc(boxName(item.box.id))} · ${esc(queueWaitText(e))}</span>${e.canEnter?(e.routine?btn('Confirmar entrada','maintenance-manage','arrow','secondary',`data-id="${esc(e.routine.order)}" data-stage="${e.routine.stageIndex}" data-command="enter"`):btn('Confirmar entrada','box-enter','arrow','secondary',`data-id="${esc(e.fleet)}" data-box="${esc(item.box.id)}"`)):`<small>${esc(e.entry_reason||'Aguarda vaga')}</small>`}</div>`).join('');
 const exitRows=occupants.map(({item,p})=>{const routine=routineRunning(data).find(row=>row.fleet===p.fleet);return `<div class="movement-center-row"><b>${esc(p.fleet)}</b><span>${esc(boxName(item.box.id))} · ${p.inferred?'Entrada sugerida':esc(flowReleaseStage(item.exits.get(p.fleet)))}</span>${routine?withdrawalButtonHtml(withdrawalState(data,p.fleet,{mode:'routine',stage:routine,order:routine.order,index:routine.stageIndex}),`data-action="maintenance-manage" data-id="${esc(routine.order)}" data-stage="${routine.stageIndex}" data-command="exit"`):withdrawalButtonHtml(withdrawalState(data,p.fleet),`data-action="box-exit" data-id="${esc(p.fleet)}"`)}${!routine?btn('Transferir / conferir','locate-any-fleet','edit','secondary',`data-id="${esc(p.fleet)}"`):''}</div>`;}).join('');
 pageDetail('Central de movimentações',`<details open><summary>Entradas · ${entries.length}</summary>${entryRows||'<p>Sem fila real.</p>'}</details><details><summary>Saídas e transferências · ${occupants.length}</summary>${exitRows||'<p>Sem ocupantes.</p>'}</details><div class="actions">${btn('Movimentar outra frota','locate-any','edit','secondary')}${canAuditMoves()?btn('Auditoria','movement-audit','list','secondary'):''}</div>`);
}
function flowBoard(model){
 let items=boxFlowData(model);
 if(!tvMode&&(officeSearch.trim()||officeBoxFilter))items=officeMatchingBoxes(items);
 const rank={high:0,queue:1,open:2,none:3};
 const pending=item=>item.waiting.length||item.blocked.length||item.occupants.some(position=>position.inferred||position.reserved||position.note);
 const total=items.length;
 items.sort((a,b)=>Number(b.waiting.some(entry=>entry.canEnter))-Number(a.waiting.some(entry=>entry.canEnter))||rank[a.level]-rank[b.level]||b.waiting.length-a.waiting.length||natural.compare(a.box.id,b.box.id));
 const idle=items.filter(flowIdle);
 let cards=items.filter(item=>!flowIdle(item));
 // Filtro ligado: os ocupados sem pendência saem dos cartões, mas continuam numa faixa (todo box aparece em algum lugar).
 const shown=item=>pending(item)||item.box.id===selectedBox;   // o box escolhido sempre aparece
 const calm=flowOnlyQueue?cards.filter(item=>!shown(item)):[];
 if(flowOnlyQueue)cards=cards.filter(shown);
 const idleShown=flowOnlyQueue?[]:idle;
 const orphan=selectedBox&&officeModel.lookup.has(selectedBox)&&!cards.some(item=>item.box.id===selectedBox)?`<div id="office-detail" class="flow-detail flow-detail-alone">${officeDetails(items.find(item=>item.box.id===selectedBox))}</div>`:'';
 const summary=flowSummary(items)+(!tvMode?`<details class="movement-overview-fold"><summary>Capacidade, alertas e demanda dos próximos 7 dias</summary>${movementOverview(items)}</details>`:'');
 if(!cards.length&&!idleShown.length)return `${summary}<p class="empty">${total?'Nenhum box com fila, reserva ou ocupante a confirmar.':'Nenhum box com capacidade cadastrado.'}</p>${flowIdleStrip(flowOnlyQueue?[...idle,...calm]:[],'Sem pendência')}${orphan}`;
 return `${summary}${cards.length?`<div class="flow-board-grid">${cards.map(flowRow).join('')}</div>`:'<p class="empty flow-nothing">Nenhum box com frota ou fila neste momento.</p>'}${flowIdleStrip(idleShown)}${flowIdleStrip(flowOnlyQueue?[...idle,...calm]:[],'Sem pendência')}${orphan}`;
}
const flowEdit=()=>can('edit')&&!tvMode;
function boxFlowPanel(model){
 const edit=flowEdit();
 const pickers=tvMode?'':`<details class="flow-filters no-print"><summary>${icon('filter')} Localizar box ou frota</summary>
  <div class="office-pickers">${select('Localizar box','officeBox',model.sceneBoxes.map(box=>[box.id,boxOption(box)+(box.zone?' · sem vínculo':'')]),selectedBox,'Selecionar box')}
   ${select('Localizar frota','officeFleet',model.fleets,selected,'Selecionar frota')}</div>
  <details class="flow-rules"><summary>Como a fila funciona</summary><span>Colocar na fila registra a espera por uma etapa e um box, mesmo sem programação. A fila mostra quem pode entrar, quem aguarda vaga ou equipe e quem aguarda liberação. Entrada física e início continuam sendo confirmações próprias. Previsões legadas aparecem identificadas e seu tempo é estimado. ${esc(queueRule())}</span></details></details>`;
 return `<section class="panel office-flow-panel"><div class="panel-head"><div><h2>Fluxo e movimentações</h2>
  ${edit?'<p class="panel-copy">Para registrar a entrada, use “Entrar” ou arraste uma frota liberada até o box.</p>':''}</div>
  <div class="flow-tools no-print">${pickers}<button type="button" class="chip-toggle" data-action="flow-filter" aria-pressed="${flowOnlyQueue}">Só boxes com fila ou pendência</button>${edit?btn('Colocar reforma na fila','reform-queue','list','secondary','data-kind="queue_enqueue"')+btn('Central de movimentações','movement-center','list','primary'):''}${canAuditMoves()?btn('Auditoria de movimentações','movement-audit','list','secondary'):''}</div></div>
  ${tvMode?'':`<p class="flow-hint" id="flow-hint" role="status" aria-live="polite"></p>${queueLegend(goals().queue_days)}`}
  <div id="flow-board">${flowBoard(model)}</div></section>`;
}
function paintFlowBoard(){
 const host=document.querySelector('#flow-board');
 if(host&&officeModel){host.innerHTML=flowBoard(officeModel);fillOfficeProgress(host);}
}
// Arrastar: só o box da fila da frota aceita a soltura, e só com vaga livre; a entrada é confirmada antes de gravar.
function flowTargets(on){
 const target=on&&flowDrag?boxFlowData(officeModel).find(item=>item.box.id===flowDrag.box):null;
 const available=target?.waiting.some(entry=>entry.fleet===flowDrag.fleet&&entry.canEnter);
 for(const row of document.querySelectorAll('.flow-row')){
  const ok=available&&row.dataset.box===flowDrag.box;
  row.classList.toggle('is-drop-ok',Boolean(ok));
  row.classList.toggle('is-drop-no',Boolean(on&&!ok));
  if(!on)row.classList.remove('is-drop-over');
 }
 const hint=document.querySelector('#flow-hint');
 if(hint)hint.textContent=on&&flowDrag?(()=>{
  return available?`Solte a frota ${flowDrag.fleet} no ${boxName(flowDrag.box)} para registrar a entrada.`:
   `A frota ${flowDrag.fleet} ainda aguarda a sua vez no ${boxName(flowDrag.box)}.`;
 })():'';
}
function flowDropped(box){
 const drag=flowDrag;
 flowDrag=null;flowTargets(false);
 if(!drag||drag.box!==box||!can('edit')||!officeModel)return;
 const target=boxFlowData(officeModel).find(item=>item.box.id===box);
 const entry=target?.waiting.find(item=>item.fleet===drag.fleet);
 if(!entry?.canEnter)return;
 void boxFlowAction(drag.fleet,box,null,{fromQueue:true});
}
async function boxFlowAction(fleet,box,button,{fromQueue=false}={}){
 if(!can('edit')||tvMode)return;
 const previousId=data.positions[fleet]?.id??null;
 if(button)button.disabled=true;
 try{await saveOfficeLocation(fleet,box,previousId,undefined,{fromQueue});}
 catch(error){note(error.message);}
 finally{if(button)button.disabled=false;}
}
function selectedBoxDetails(box,flow,{queue:showQueue=true}={}){
 if(!box)return '';
 const focus=box.positionIds.length?btn('Focar box','scene-focus','box'):'';
 const heading=`<div class="office-box-title"><div class="office-figure-label">
  ${officeIllustration(box.art,'workshop')}<div><h3>${esc(boxOption(box))}</h3></div></div>
  ${chip(box.label,boxTones[box.state]||'muted')}</div>`;
 if(box.zone){
  const slot=`data-id="${esc(box.zone.id)}"`;
  const setup=canConfigureOffice()&&canView('settings')?
   btn('Cadastrar box','office-plant-register','plus','primary',slot)+
   (officeModel.boxes.length?btn('Vincular box','office-plant-connect','box','secondary',slot):''):'';
  return `<section class="office-box-summary">${heading}<p class="panel-copy">Capacidade a definir no cadastro do box.</p>
   <div class="office-inspector-actions actions no-print">${setup}${focus}</div></section>`;
 }
 const actual=box.actual.map(item=>item.fleet+(item.inferred?' (sugerido)':''));
 const cards=box.rows.map(officeFleetCard).join('');
 if(!flow)flow=boxFlowData({...officeModel,boxes:[box]},true)[0];
 if(!flow.exits)flow.exits=new Map(flow.occupants.map(item=>[item.fleet,flowRelease(item,box,officeModel.scope)]));
 const queue=showQueue?flow?.waiting||[]:[];
 const list=queue.length?`<ul class="queue-tickets">${queue.map((entry,index)=>queueTicket(entry,index+1,officeModel.equipment,goals().queue_days,box.id)).join('')}</ul>`:'<p class="panel-copy">Sem fila.</p>';
 return `<section class="office-box-summary">${heading}
  <p class="office-box-slots">${data.scope?`<b>${actual.length}</b> presenças visíveis no seu escopo`:`<b>${box.count}</b> de ${box.capacity} ${box.capacity===1?'vaga ocupada':'vagas ocupadas'}`}</p>
  ${!data.scope&&data.queue_forecast?.[box.id]?`<p class="panel-copy">${esc(data.queue_forecast[box.id].reason)}${data.queue_forecast[box.id].first_vacancy?' · '+esc(dateTime(data.queue_forecast[box.id].first_vacancy)):''}</p>`:''}
  ${cards?`<div class="office-fleet-cards">${cards}</div>`:`<dl class="details office-box-compare"><div><dt>Frotas no box</dt><dd>${esc(actual.join(', ')||'Sem frota no box')}</dd></div></dl>`}
  ${showQueue?`<section class="office-queue-detail"><h4>Fila de entrada</h4>${list}</section>`:''}
  <div class="office-inspector-actions actions no-print">${focus}${boxAppearanceButton(box)}</div>
  </section>`;
}
function officeActivity(fleet,box){
 if(officeModel.activeRoutine?.has(fleet))return null;
 const rows=officeModel.scope.filter(row=>row.fleet===fleet);
 const inBox=row=>row.box===box||row.required_box===box;
 const active=rows.filter(inExecution);
 return active.find(inBox)||active[0]||rows.find(row=>!done(row)&&inBox(row))||rows.find(row=>!done(row))||rows[0];
}
function officeDetails(flow,options){
 const box=officeModel?.lookup.get(selectedBox);
 const overview=selectedBoxDetails(box,flow,options);
 if(officeModel.activeRoutine?.has(selected))return overview;
 if(!selected)return overview||'<p class="empty office-detail-empty">Selecione um box para consultar as frotas e a ocupação atual.</p>';
 const rows=officeModel.scope.filter(row=>row.fleet===selected);
 const row=rows[0];
 if(!row)return overview;
 const position=officeModel.positions[selected];
 const inferred=officeModel.positions[selected]?.inferred?officeModel.positions[selected]:null;
 const active=rows.filter(inExecution);
 const editRow=officeActivity(selected,selectedBox);
 const figure=`<div class="office-figure-label office-equipment-card">${officeIllustration(fleetArt(officeModel.equipment.get(selected)||row),'box')}
  <div><strong>${esc(row.fleet)}</strong><small>${esc(equipmentName(data,row.fleet,row.equipment)||missingEquipmentName)}</small></div></div>`;
 const pairs=[['Grupo / Classe',row.group+' / '+row.class],
   ['Posição física',physicalPositionLabel(position,boxName)],
   ['Última movimentação',position?dateTime(position.stamp):'']];
 const activityRows=[...active,...rows.filter(t=>!active.includes(t))];
 const edit=editRow?btn(can('edit')?'Apontar':'Consultar atividade','maintenance-manage','edit','primary',`data-id="${esc(editRow.id)}"`):'';
 return figure+officeProgressMark(row.fleet,true)+'<dl class="details">'+pairs.filter(x=>x[1]).map(([key,value])=>
  `<div><dt>${key}</dt><dd>${esc(value)}</dd></div>`).join('')+'</dl>'+
  (inferred&&can('edit')?'<div class="office-inspector-actions actions no-print">'+confirmOfficeEntry(inferred)+'</div>':'')+
  `<div class="office-inspector-actions actions no-print">${edit}${passportButton(selected)}${boxAppearanceButton(box)}
  ${canConfigureOffice()?btn('Ícone da frota','office-fleet-appearance','box','secondary',`data-id="${esc(selected)}"`):''}</div>`+
  `<details class="office-activities" ${activityRows.length<=4||active.length?'open':''}><summary>Atividades da frota (${activityRows.length})</summary>`+
  activityRows.map(t=>`<div class="line-item"><div><strong>${esc(activityTitle(t))}</strong>
  <p class="panel-copy">${esc(teamLabel(t.team))}${t.people?' · '+esc(technicianList(t.people)):''}</p>
  ${t.start?`<p class="panel-copy">Planejado ${recordedDateTime(t.start)} a ${recordedDateTime(t.end)}</p>`:''}
  ${t.actual_start?`<p class="panel-copy">Realizado ${realDate(t.actual_start)} a ${realDate(t.actual_end)}</p>`:''}
  ${t.block?'<p class="panel-copy">'+(fullStop(t)?'Parada total: ':'Impedimento parcial: ')+esc(t.block)+'</p>':''}
  ${t.stamp?'<p class="panel-copy">'+dateTime(t.stamp)+'</p>':''}</div><div>${badge(t.status)}<br>${fmt(t.pct)}%${t.id!==editRow?.id?btn(can('edit')?'Editar':'Consultar',can('edit')?'actual-edit':'actual','','',`data-id="${esc(t.id)}" aria-label="${can('edit')?'Editar':'Consultar'} etapa ${esc(t.stage)}"`):''}</div></div>`).join('')+'</details>';
}
function paintOfficeBoard(){
 if(!officeModel)return;
 const drill=document.querySelector('#office-drill');
 if(drill){const top=drill.scrollTop;drill.innerHTML=officeDrill(officeModel);drill.scrollTop=top;}
 const host=document.querySelector('#plant2d-host');
 if(host&&!host.hidden)host.innerHTML=officePlantMap(officeModel);
 const legend=document.querySelector('#office-legend');
 if(legend)legend.innerHTML=officeLegend(officeModel);
 if(drill)fillOfficeProgress(drill);
 paintDigitalInspector();
}
let officeCameraView;
function setOfficeMode(mode){
 if(tvMode||mode===officeWorkspaceView||!officeAvailableViews().some(([id])=>id===mode))return;
 if(officeWorkspaceView==='3d')officeCameraView=sceneStop?.getView?.();
 if(mode==='2d'||mode==='3d'){officeMode=mode;try{localStorage.setItem('curva-oficina-vista',mode);}catch{}}
 officeWorkspaceView=mode;
 render(officeCameraView);
 document.querySelector(`[data-office-focus="view-${mode}"]`)?.focus({preventScroll:true});
}
function showOfficeBox(box,fleet=''){
 if(!officeModel.lookup.has(box)&&!officeModel.workspaceFlows.some(item=>item.box.id===box))return;
 if(selectedBox!==box||fleet)selected=fleet;
 selectedBox=box;
 paintOfficeSelection();
 sceneStop?.move('focus',box);
 const details=document.querySelector('#office-box-detail-title,#office-digital-inspector h3,#office-detail h3');
 if(details){details.tabIndex=-1;details.focus();}
}
function showPlantQueueBox(id){
 if(tvMode||officeWorkspaceView!=='3d'||!officeModel?.lookup.get(id)?.positionIds?.length)return;
 selected='';
 showOfficeBox(id);
 const details=document.querySelector('#office-digital-inspector [data-plant-queue-detail]');
 if(details)details.open=true;
}
function officeConferEntry(fleet,box){
 if(!flowEdit())return;
 const lookup=()=>officeModel?.workspaceFlows.find(item=>item.box.id===box)?.waiting.find(entry=>entry.fleet===fleet);
 const entry=lookup();
 if(!entry?.canEnter){note(entry?.entry_reason||'Confira a situação atual da espera.');return;}
 showOfficeBox(box);
 const task=data.tasks.find(row=>row.id===(entry.planned_id||entry.activity));
 const stage=task?` · ${esc(activityStageTitle(task))}`:'';
 pageDetail('Confirmar entrada física',`<p><strong>Frota ${esc(fleet)}${stage}</strong><br>${esc(boxName(box))}</p>
  <label class="check"><input name="confirmed_entry" type="checkbox" required> Confirmo que a frota chegou ao box selecionado.</label>
  <div class="actions" data-office-entry-review hidden>${btn('Atualizar opções','office-review-entry','restore','secondary')}</div>`,
 'Registrar somente a entrada',async ({confirmed_entry})=>{
  if(confirmed_entry!=='on')throw Error('Confirme a chegada da frota ao box.');
  try{
   const current=lookup();
   if(!current?.canEnter||(current.planned_id||current.activity)!==(entry.planned_id||entry.activity))throw Error(current?.entry_reason||'A espera mudou. Atualize a situação antes de confirmar.');
   await saveOfficeLocation(fleet,box,data.positions[fleet]?.id??null,undefined,{fromQueue:true,confirmed:true});
  }
  catch(error){
   const form=dialog.querySelector('#modal-form');
   const review=form.querySelector('[data-office-entry-review]');
   if(review){review.hidden=false;form.elements.confirmed_entry.checked=false;}
   throw error;
  }
 });
 const form=dialog.querySelector('#modal-form');
 form.querySelector('[data-action="office-review-entry"]').onclick=async event=>{
  const button=event.currentTarget;button.disabled=true;
  const notice=form.querySelector('.notice');
  try{
   await load(sceneStop?.getView?.(),AbortSignal.timeout(10000));
   const current=lookup();
   const same=Boolean(current)&&(current.planned_id||current.activity)===(entry.planned_id||entry.activity);
   const canConfirm=same&&current.canEnter;
   const field=form.elements.confirmed_entry;
   field.disabled=!canConfirm;
   form.querySelector(':scope > .actions .primary').disabled=!canConfirm;
   notice.textContent=canConfirm?'As condições foram atualizadas. Confira a chegada antes de confirmar.':same?officeQueueCondition(current):'A espera mudou. Volte à Oficina para conferir a etapa e o destino atuais.';
  }catch(error){notice.textContent=error.message;}
  finally{button.disabled=false;}
 };
}
function selectOfficeBox(box,fleet=''){
 if(!officeModel?.lookup.has(box))return;
 selectedBox=box;selected=fleet;
 paintOfficeSelection();
}
function clearOfficeSelection(){
 const previous=selectedBox,focused=document.activeElement;
 const inside=focused?.closest('#office-decision-detail');
 const plantInspector=focused?.closest('.has-plant-queue #office-digital-inspector');
 selectedBox='';selected='';
 paintOfficeSelection();
 if(inside)[...document.querySelectorAll('[data-office-focus]')].find(node=>node.dataset.officeFocus==='box-'+previous)?.focus();
 if(plantInspector){
  const box=[...document.querySelectorAll('#office-plant-queue:not([hidden]) [data-action="plant-queue-box"]')].find(node=>node.dataset.id===previous);
  (box||document.querySelector('.office-scene-scroll'))?.focus({preventScroll:true});
 }
}
function selectOfficeMap(box,fleet='',open=false){
 if(!box){clearOfficeSelection();return;}
 if(open){
  selectOfficeBox(box,fleet);
  if(!fleet){
   const zone=officeModel?.lookup.get(box)?.zone;
   if(zone)openPlantBox(zone.id);
   else editOfficeAppearance('box',box);
   return;
  }
  if(officeModel?.activeRoutine?.has(fleet)){if(!tvMode&&can('edit')){const r=officeModel.activeRoutine.get(fleet);void openMaintenance(r.order,r.stageIndex).catch(e=>note(e.message));}return;}
  const activity=officeActivity(fleet,box);
  if(activity&&!tvMode)void openMaintenance(activity.id).catch(e=>note(e.message));
 }else if(box===selectedBox&&fleet===selected)clearOfficeSelection();
 else selectOfficeBox(box,fleet);
}
function paintFlowSelection(){
 paintFlowBoard();
 const details=document.querySelector('#office-detail');
 if(officeProgress)fillOfficeProgress(document.querySelector('#content'));
 else if(details)fillOfficeProgress(details);
 // Com planta e quadro lado a lado, escolher o box na planta traz a linha dele para a tela.
 // Keep the camera and inspector visible when choosing a fleet; do not jump to the flow board.
}
function paintOfficeSelection(){
 const box=document.querySelector('[name="officeBox"]'),fleet=document.querySelector('[name="officeFleet"]');
 paintFlowSelection();
 if(box)box.value=selectedBox;
 if(fleet)fleet.value=selected;
 const list=document.querySelector('#office-decision-list'),detail=document.querySelector('#office-decision-detail');
 if(list)list.innerHTML=officeDecisionList();
 if(detail)detail.innerHTML=officeDecisionDetail(officeModel);
 const clear=document.querySelector('[data-action="office-clear"]');
 if(clear)clear.disabled=!selectedBox&&!selected;
 for(const button of document.querySelectorAll('#office-plant-queue [data-action="plant-queue-box"]')){
  button.setAttribute('aria-pressed',String(button.dataset.id===selectedBox));
 }
 sceneStop?.setSelection(selectedBox,selected);
 paintOfficeBoard();
}
function selectOffice(fleet){
 if(!officeModel?.fleets.includes(fleet)){
  selected='';paintOfficeSelection();return;
 }
 const current=officeModel.lookup.get(selectedBox);
 if(current?.rows.some(row=>row.fleet===fleet)){selectOfficeBox(current.id,fleet);return;}
 const box=officeModel.boxes.find(box=>box.rows.some(row=>row.fleet===fleet));
 if(box){selectOfficeBox(box.id,fleet);return;}
 selectedBox='';selected=fleet;paintOfficeSelection();
}
async function startOffice(view){
 const el=document.querySelector('#office-scene');
 const model=officeModel;
 // Na visão de avanço a cor do box depende do desvio de cada frota: espera o cálculo antes de desenhar a planta.
 if(model.fleets.length){
  const loading=loadOfficeProgress(el,model.fleets);
  if(activeSection()==='avanco')await loading;
 }
 const fallback=()=>{
  if(!el.isConnected)return;
  sceneStop?.();sceneStop=null;
  if(tvMode){
   document.querySelector('#office-scene-box').hidden=true;
   const host=document.querySelector('#plant2d-host');
   host.innerHTML=officePlantMap(model);host.hidden=false;
   const controls=document.querySelector('.tv-plant-camera');
   if(controls)controls.hidden=true;
   document.querySelector('#office-scene-message').textContent='Planta 2D em exibição porque a cena 3D está indisponível.';
  }else{
   document.querySelector('#office-scene-box').hidden=true;
   const host=document.querySelector('#plant2d-host');host.innerHTML=officePlantMap(model);host.hidden=false;
   document.querySelector('#office-scene-message').textContent='Planta 2D em exibição porque a cena 3D está indisponível.';
  }
 };
 try{
  const {makeOffice}=await import('/office.js');
  if(el.isConnected){
   const section=activeSection(),visibleQueue=showPlantQueue();
   const shown=model.sceneBoxes.map(box=>({...box,queueCount:visibleQueue?(model.queueCounts.get(box.id)||0):0,
    tone:box.zone||section==='ocupacao'?undefined:boxTone(box),futureCount:section==='demanda'?officeDemandCount(box):null,twinLabel:section==='liberacao'?twinFloorLabel(model.twinControl?.boxes.find(b=>b.id===box.id)):''}));
   sceneStop=makeOffice(el,shown,section==='ocupacao'?data.plant:{...data.plant,zones:data.plant.zones.map(z=>({...z,color:undefined}))},selectOfficeMap,theme,view,fallback,{palette:officePalette(),status:data.layout?.colors,architecture:officeArchitecture,canTour:()=>!tvMode||tvMode.playing});
   fillOfficeProgress(el);
   sceneStop.setSelection(selectedBox,selected);
   if(!tvMode)paintOfficeSceneFilter();
  }
 }catch(error){console.error('Oficina 3D',error);fallback();}
}

async function loadOfficeProgress(el,fleets){
 const queued=page()==='office'?[...(officeModel?.realQueue?.values()||[])].flat().map(entry=>entry.fleet):[];
 fleets=fleetOptions([...fleets,...queued,...[...document.querySelectorAll('#content [data-fleet-progress]')].map(node=>node.dataset.fleetProgress)]);
 const payload={fleets,cut:data.today,snapshot:data.snapshot,revision:data.revision};
 const key=JSON.stringify(['office-progress',payload]);
 const status=document.querySelector('#office-progress-status');
 try{
  const saved=cache.get(key)||await api('fleet-progress',payload);
  if(!el.isConnected)return;
  cache.set(key,saved);
  officeProgress=new Map(Object.entries(saved.fleets||{}));
  fillOfficeProgress(document.querySelector('#content'));
  if(page()==='office')paintOfficeBoard();
  if(status)status.textContent='';
 }catch(e){
  if(!el.isConnected)return;
  officeProgress=new Map();
  fillOfficeProgress(document.querySelector('#content'));
  if(status)status.innerHTML=`<p class="notice">${esc(e.message||'Não foi possível calcular o avanço por frota.')}</p>${btn('Atualizar dados','refresh-office-progress')}`;
 }
}
function presentDialog(inDrawer){
 const drawer=inDrawer&&!tvMode;
 const alreadyOpen=dialog.open;
 dialog.classList.toggle('detail-drawer',drawer);
 if(!alreadyOpen)dialog.showModal();
 if(drawer||alreadyOpen){
  dialog.scrollTop=0;
  dialog.querySelector('#dialog-title')?.focus({preventScroll:true});
 }
}
function fitPointingViewport(){
 const viewport=window.visualViewport;
 if(!dialog.open||!dialog.querySelector('.actual-compact-editor'))return;
 if(viewport&&viewport.scale===1){
  dialog.style.setProperty('--actual-viewport-height',viewport.height+'px');
  dialog.style.setProperty('--actual-viewport-top',viewport.offsetTop+'px');
 }else{
  dialog.style.removeProperty('--actual-viewport-height');
  dialog.style.removeProperty('--actual-viewport-top');
 }
}
function modal(title,inside,submit,run,variant='',inDrawer=false){
 if(!dialog.open)detailTrigger=document.activeElement;
 modalAction=run;
 const pointing=variant==='actual-compact-editor';
 const notice=`<p class="notice" role="alert"${pointing?' tabindex="-1"':''}></p>`;
 const footer=inDrawer&&!submit?'':`<div class="actions${pointing?' actual-compact-footer':''}">${pointing?notice+'<p class="actual-compact-status" role="status"></p>':''}${btn(submit?'Cancelar':'Fechar','close')}
  ${submit?`<button class="primary" type="submit">${icon('check')}<span>${submit}</span></button>`:''}</div>`;
 const body=pointing?`<div class="actual-compact-scroll">${inside}</div>`:inside+notice;
 dialog.innerHTML=`<form id="modal-form" class="modal${variant?' '+variant:''}"><div class="detail-heading">
  <h2 id="dialog-title" tabindex="-1">${title}</h2>
  ${inDrawer?`<button type="button" data-action="close" class="icon-btn detail-close" aria-label="Fechar detalhes" title="Fechar detalhes">${icon('clear')}</button>`:''}
  </div>${body}${footer}</form>`;
 presentDialog(inDrawer);
 if(pointing)fitPointingViewport();
 paintPeople(dialog.querySelector('#modal-form'));paintActualHints(dialog.querySelector('#modal-form'));syncBlockToggle(dialog.querySelector('#modal-form'),'restore');
}
const pageDetail=(title,inside,submit='',run)=>modal(title,inside,submit,run,'',true);
function confirmBox(title,copy,yes,run){
 modal(title,copy,yes,run);
 dialog.querySelector('[data-action="close"] span').textContent='Não, revisar';
}
function actualDateFields(label,name,value){
 return input(label,name,dateKey(value),'date')+
  input('Hora do '+label.toLocaleLowerCase('pt-BR'),name+'_time',recordHour(value),'time');
}
// Frase sobre a saída ou permanência da frota após concluir uma atividade.
function movedNote(released){
 return (released||[]).map(item=>item.to===item.box?'Frota '+item.fleet+' segue no box '+standardName(item.box)+' com a próxima atividade, ainda não iniciada (0%)':
  !item.box&&item.to?'Frota '+item.fleet+' entrou no box '+standardName(item.to)+', com a próxima atividade não iniciada (0%)':
  item.to?'Frota '+item.fleet+' saiu do box '+standardName(item.box)+' e foi para o box '+standardName(item.to)+', com a próxima atividade não iniciada (0%)':
  item.box?'Frota '+item.fleet+' saiu do box '+standardName(item.box):'').filter(Boolean).join('. ');
}
const actualForPage=id=>(page()==='week'?weekScope():scopeRows()).find(row=>row.id===id)||(page()==='week'?scopeRows().find(row=>row.id===id):undefined);
function actualPlanWindow(r){
 return approvedStart(r)||approvedDeadline(r)?
  `<dl class="activity-planned-window">
   <div><dt>Início planejado</dt><dd>${recordedDateTime(approvedStart(r))}</dd></div>
   <div><dt>Fim planejado</dt><dd>${recordedDateTime(approvedDeadline(r))}</dd></div></dl>`:
  '<p class="activity-planned-window panel-copy">Sem datas planejadas para esta atividade.</p>';
}
function consultActual(id){
 const r=actualForPage(id)||scopeRows().find(row=>row.id===id);
 if(!r)return note('Atividade não encontrada na base atual.');
 const fleet=drawerFleet?btn('Voltar à frota','fleet-drawer','arrow','secondary',
  `data-id="${esc(drawerFleet.fleet)}" data-view="${drawerFleet.view}"`):'';
 const edit=can('edit')&&!r.queued?btn('Editar apontamento','actual-edit','edit','primary',`data-id="${esc(id)}"`):'';
 pageDetail(esc(activityTitle(r)),`${actualDetails(r)}<div class="actions drawer-actions">${fleet}${edit}</div>`);
}
function actualDetails(r){
 const daysLate=overdue(r)?chip('Atrasada · '+delayAge(approvedDeadline(r)),'red'):'';
 const fields=[
  ['Equipe',teamLabel(r.team)||'A definir'],['Box',standardName(r.box)||'—'],
  ['Backlog planejado',fmt(r.backlog)+' h'],['Avanço realizado',pct(r.pct)],
  ['Início real',recordedDateTime(r.actual_start)],['Fim real',recordedDateTime(r.actual_end)],
  ['Ordem de serviço',r.os||'A definir'],['Responsável',fleetOwnerText(r.group)]
 ];
 const metrics=`<dl class="drawer-metrics">${fields.map(([label,value])=>
  `<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>`;
 const executors=activityExecutors(r);
 const remarks=[['Impedimento',r.block],['Observações',r.notes]].filter(([,value])=>value)
  .map(([label,value])=>`<p class="drawer-notes"><strong>${label}</strong><br>${esc(value)}</p>`).join('');
 const recorded=r.stamp?`<p class="panel-copy">Última atualização · ${dateTime(r.stamp)}${r.author?' · '+esc(userName(r.author)):''}</p>`:'';
 return `<p class="panel-copy">Frota ${esc(r.fleet)} · Etapa ${esc(r.stage)} · ${esc(r.sector)}</p>
  <div class="drawer-status">${stageStatus(r)}${daysLate}${r.block?chip('Com impedimento','amber'):''}</div>
  ${actualPlanWindow(r)}${metrics}<p class="panel-copy"><strong>${executors.label}</strong><br>${esc(executors.names||'A definir')}</p>${remarks}${recorded}`;
}
// 50% de 4 h padrão = 2 h de avanço físico equivalente, não horas efetivamente trabalhadas.
const progressHoursText=(percent,backlog)=>{
 const total=Number(backlog)||0;
 return total>0?`${fmt(total*Math.min(100,Math.max(0,percent))/100,1)} h padrão agregadas de ${fmt(total,1)} h previstas`:'';
};
function actualProgressField(value,backlog){
 const current=Math.min(100,Math.max(0,Number(value)||0));
 const prefix='actual-progress';
 return `<div class="actual-progress wide" data-backlog="${Number(backlog)||0}">
  <div class="actual-progress-head"><label for="${prefix}-slider">Percentual realizado</label>
   <output id="${prefix}-output" for="${prefix}-slider ${prefix}-value">${fmt(current,2)}%</output></div>
  <p class="actual-progress-hours muted">${esc(progressHoursText(current,backlog))}</p>
  <div class="actual-progress-controls">
   <div><input class="actual-progress-slider" id="${prefix}-slider" type="range"
    min="0" max="100" step="1" value="${current}" style="--actual-fill:${current}%"
    aria-valuetext="${fmt(current,2)}%">
    <div class="actual-progress-scale" aria-hidden="true"><span>0%</span><span>100%</span></div></div>
   ${input('Valor (%)','pct',current,'number',`id="${prefix}-value" required min="0" max="100" step="any"`)}
  </div></div>`;
}
function paintActualProgress(form){
 const number=form.elements.namedItem('pct'), slider=form.querySelector('.actual-progress-slider');
 if(!number||!slider)return;
 const output=form.querySelector('.actual-progress output'), hours=form.querySelector('.actual-progress-hours');
 if(!number.value||!number.validity.valid){output.value='—';if(hours)hours.textContent='';return;}
 const percent=number.valueAsNumber;
 if(hours)hours.textContent=progressHoursText(percent,form.querySelector('.actual-progress').dataset.backlog);
 slider.value=String(percent);
 slider.style.setProperty('--actual-fill',percent+'%');
 output.value=fmt(percent,2)+'%';
 slider.setAttribute('aria-valuetext',output.value);
}
function changeActualProgress(field){
 const form=field.form;
 if(!form?.querySelector('.actual-progress'))return;
 if(field.matches('.actual-progress-slider'))form.elements.namedItem('pct').value=field.value;
 else if(field.name!=='pct')return;
 paintActualProgress(form);
}
function syncBlockToggle(form,mode){
 const toggle=form?.querySelector('[data-block-toggle]'), kind=form?.elements.namedItem('block_kind'), note=form?.elements.namedItem('block_note');
 if(!toggle||!kind)return;
 if(mode==='restore')toggle.checked=Boolean(kind.value||note?.value.trim());
 if(mode==='change'&&!toggle.checked){kind.value='';if(note)note.value='';}
 form.querySelector('.actual-block-field').hidden=!toggle.checked;
 toggle.closest('.actual-group')?.classList.toggle('is-blocked',toggle.checked);
 kind.required=toggle.checked;
 if(mode==='change'&&toggle.checked)kind.focus();
}
// Motivos de impedimento da lista cadastrada; um motivo antigo já gravado na etapa continua aparecendo para não se perder.
function blockReasons(current=''){
 const catalog=impedimentCatalog(data?.impediment_catalog);
 const list=catalog.length?catalog.filter(row=>row.active!==false).map(row=>row.label):goals().block_reasons||[];
 return current&&!list.includes(current)?[...list,current]:list;
}
// Registros anteriores à lista tinham só o texto livre: ele vira o detalhe e o motivo precisa ser escolhido.
const blockDetail=r=>r.block_kind?(r.block_note||''):(r.block||'');
// Predecessoras com o que já registraram (horário real de início ou término) e a partir de quando esta etapa pode começar.
function precedenceBlock(r){
 if(!r.deps?.length)return '';
 const info=precedenceInfo(r,new Map(scopeRows().map(row=>[row.id,row])),states[2]);
 const when=stamp=>stamp.length>10?recordedDateTime(stamp):date(stamp);
 const rule=item=>(item.type==='II'?'início → início':'término → início')+(item.lag?' + '+fmt(item.lag,0)+' min':'');
 const items=info.items.map(item=>{
  const name=item.previous.id?activityStageTitle(item.previous)+' · frota '+item.previous.fleet:item.id;
  const facts=item.point?(item.event==='início'?'Início':'Término')+' real '+when(item.point)+
   (item.previous.stamp?' · apontado em '+dateTime(item.previous.stamp)+(item.previous.author?' por '+userName(item.previous.author):''):''):
   'Ainda sem '+item.event+' real'+(item.event==='término'?' (a etapa precisa estar encerrada com 100%)':'');
  return `<li><strong>${esc(name)}</strong><small>${esc(rule(item))}</small><small>${esc(facts)}</small>${item.limit?
   `<small class="actual-limit">Esta etapa pode começar a partir de ${esc(when(item.limit))}</small>`:''}</li>`;
 }).join('');
 const summary=r.precedence_exception?.state==='authorized'&&!data.operation_blockers?.[r.id]?'Liberação excepcional registrada. As dependências originais continuam no planejamento.':info.waiting.length?'Ainda não pode ser iniciada: aguarda '+info.waiting.map(id=>esc(id)).join(', ')+'.':
  'Início aceito a partir de <b>'+esc(when(info.earliest))+'</b>.';
 return `<section class="actual-precedence" aria-label="Predecessoras"><h4>Predecessoras</h4><ul>${items}</ul>
  <p class="actual-precedence-summary">${summary}</p></section>`;
}
// Avisos ao vivo sob as datas: início antes do aceito pela predecessora e horário fora do expediente cadastrado.
function paintActualHints(form){
 const holder=form?.querySelector?.('.actual-hints'), mark=form?.querySelector('[data-actual-id]');
 if(!holder||!mark)return;
 const row=form._actualRow||(form._actualRow=scopeRows().find(r=>r.id===mark.dataset.actualId));
 if(!row)return;
 const info=form._precedence||(form._precedence=precedenceInfo(row,new Map(scopeRows().map(item=>[item.id,item])),states[2]));
 const lines=[];
 for(const [field,label] of [['actual_start','Início real'],['actual_end','Fim real']]){
  const day=form.elements.namedItem(field)?.value, hour=form.elements.namedItem(field+'_time')?.value;
  if(!day||!hour)continue;
  const stamp=day+'T'+hour;
  if(field==='actual_start'&&info.earliest.length>10&&stamp<info.earliest)
   lines.push(['late',label+' '+recordedDateTime(stamp)+' é antes do horário aceito pela predecessora ('+recordedDateTime(info.earliest)+').']);
  const why=stamp!==(row[field]||'')?scheduleReason(stamp,data.config.calendar):'';
  if(why)lines.push(['warn',label+' '+recordedDateTime(stamp)+' '+why+'. Ao salvar, o sistema pede confirmação.']);
 }
 holder.innerHTML=lines.map(([tone,text])=>`<p class="actual-hint is-${tone}" role="status">${icon('alert')}<span>${esc(text)}</span></p>`).join('');
}
const plannedPeople=row=>data.operational_agenda?.entries?.[row.fleet]?.rows?.find(item=>item.id===row.id)?.people||plan().find(item=>item.id===row.id)?.people||[];
function executionHistory(r){
 const rows=r.executor_history||[];
 const calendarLabel=source=>({session_snapshot:'Jornada registrada na sessão',captured_calendar:'Jornada registrada na sessão',effective_history:'Histórico de vigência',record_snapshot:'Jornada registrada no apontamento',legacy_catalog_at_cutover:'Estimativa legada preservada',current_catalog_legacy:'Estimativa com cadastro atual'}[source]||'Sem jornada histórica identificada');
 return `<details class="measurement-fields"><summary>Histórico individual · ${rows.length} intervalo(s)</summary>${r.tracked_hh_note?`<p class="panel-copy${r.calendar_history_complete?'':' amber'}">${esc(r.tracked_hh_note)}</p>`:''}${rows.length?table(['Técnico','Entrada','Saída','HH úteis','Base de jornada'],rows.map(e=>[esc(personLabel(e.person,data.config.resources)),esc(recordedDateTime(e.start)),e.end?esc(recordedDateTime(e.end)):'Em execução',e.hours==null?'—':fmt(e.hours,2),esc(calendarLabel(e.calendar_source))])):'<p class="empty">Sem intervalos registrados.</p>'}</details>`;
}
function impedimentHistory(r){
 const rows=r.impediment_history||[];
 return `<details class="measurement-fields"${rows.length?' open':''}><summary>Histórico de impedimentos · ${rows.length}</summary>${rows.length?table(['Motivo','Abrangência','Início','Fim','Horas úteis'],rows.map(e=>[esc(e.reason)+(e.note?' · '+esc(e.note):'')+(e.legacy_start_unknown?' · início anterior desconhecido':''),e.scope==='partial'?'Parcial':'Total',esc(recordedDateTime(e.start)),e.end?esc(recordedDateTime(e.end)):'Ativo',fmt(e.hours,2)])):'<p class="empty">Sem ocorrências registradas.</p>'}${r.reported_loss_h!=null?`<p class="panel-copy">Legado manual (separado): ${fmt(r.reported_loss_h,2)} h · ${esc(r.reported_loss_reason||'Sem motivo')}</p>`:''}</details>`;
}
function executorsGroup(r,{compact=false}={}){
 const planned=plannedPeople(r), reserved=data.entry_staff?.[r.id], confirmation=r.start_confirmation;
 return `<fieldset class="wide actual-group actual-executors" data-planned="${esc(planned.join(','))}" data-team="${esc(r.team||'')}"><legend>Executantes${compact?` · <span data-executor-count data-required="${Math.max(1,Number(r.crew)||1)}"></span>`:''}</legend>
  ${compact?'':`<p class="panel-copy">Equipe de referência (agenda ou plano): <b>${esc(technicianList(planned)||'sem executante programado')}</b>. Informe abaixo os executantes reais. ${reserved?.length?` Reserva de entrada: <b>${esc(technicianList(reserved))}</b>.`: ''} A troca não altera a baseline. Ao salvar uma inclusão ou retirada, o sistema registra o horário de entrada ou saída do técnico. A equipe programada é preenchida automaticamente quando não há seleção real; revise se necessário.</p>`}
  <input type="hidden" name="people" value="${esc((!r.actual_start?(reserved?.length?reserved:r.people?.length?r.people:planned):(r.people||[])).join(','))}">
  <div class="actual-people" aria-live="polite"></div>
  <div class="actual-people-tools"><label>Incluir executante<select data-people-add aria-label="Incluir executante"></select></label>
   ${btn('Voltar ao programado','people-reset','restore','secondary actual-people-reset')}<button type="button" class="btn secondary" data-crew-options>Sugerir equipe disponível</button></div>${compact?'':`${confirmation?`<p class="panel-copy">Equipe confirmada no início: <b>${esc(technicianList(confirmation.people)||'—')}</b> · ${esc(recordedDateTime(confirmation.at))} · ${esc(userName(confirmation.by||''))}</p>`:''}${executionHistory(r)}`}</fieldset>`;
}
// Desenha os executantes escolhidos (com botão de retirar) e a lista de quem ainda pode ser incluído, a equipe da etapa primeiro.
function paintPeople(form){
 const box=form?.querySelector?.('.actual-executors');
 if(!box)return;
 const field=form.elements.namedItem('people'), chosen=field.value?field.value.split(','):[];
 const planned=box.dataset.planned?box.dataset.planned.split(','):[];
 const count=box.querySelector('[data-executor-count]');
 if(count)count.textContent=chosen.length+' de '+count.dataset.required;
 box.querySelector('.actual-people').innerHTML=chosen.length?chosen.map(id=>
  `<span class="chip actual-person">${esc(personLabel(id,data.config.resources))}<button type="button" data-action="people-remove" data-id="${esc(id)}"
    aria-label="Retirar ${esc(personLabel(id,data.config.resources))}">${icon('clear')}</button></span>`).join(''):
  '<span class="muted">Nenhum executante. Escolha ao menos um ou volte ao programado.</span>';
 const free=data.config.resources.people.filter(person=>!chosen.includes(person.id));
 const option=person=>`<option value="${esc(person.id)}">${esc(personLabel(person.id,data.config.resources))}</option>`;
 const own=free.filter(person=>person.team===box.dataset.team), others=free.filter(person=>person.team!==box.dataset.team);
 box.querySelector('[data-people-add]').innerHTML='<option value="">Escolher…</option>'+
  (own.length?`<optgroup label="Equipe da etapa">${own.map(option).join('')}</optgroup>`:'')+
  (others.length?`<optgroup label="Outras equipes">${others.map(option).join('')}</optgroup>`:'');
 box.querySelector('.actual-people-reset').hidden=chosen.join()===planned.join();
}
// Datas e horas do apontamento reavaliam os avisos; escolher alguém na lista inclui o executante.
function actualFieldChanged(field,type){
 const form=field.form;
 if(!form?.querySelector?.('[data-actual-id]'))return;
 syncHistoricalEditor(form);
 syncPhysicalEntry(form);
 if(/^actual_(start|end)(_time)?$/.test(field.name))paintActualHints(form);
 if(type==='change'&&field.matches('[data-people-add]')&&field.value){
  const id=field.value;
  changePeople(form,list=>list.includes(id)?list:[...list,id]);
 }
}
function changePeople(form,change){
 const field=form.elements.namedItem('people'), chosen=field.value?field.value.split(','):[];
 field.value=change(chosen).join(',');
 const confirmation=form.elements.namedItem('confirm_start_roster');if(confirmation)confirmation.checked=false;
 paintPeople(form);
 field.dispatchEvent(new Event('input',{bubbles:true}));
}
function exceptionFields(r){
 const grant=r.precedence_exception;
 if(!r.deps?.length&&!grant)return '';
 const status=r.precedence_exception_status;
 const active=status?.active??grant?.state==='authorized',protectedDeps=new Set(grant?.protected||[]);
 const revoked=grant?.state==='revoked';
 const summary=grant?`<p class="panel-copy dependency-summary"><b>${active?(grant.mode==='independent'?'Execução em paralelo autorizada':'Início antecipado autorizado'):revoked?'Autorização cancelada':status?.state==='expired'?'Autorização expirada':status?.state==='scope_changed'?'Regras alteradas · renovar avaliação':'Proteção das dependências atualizada'}</b> · ${esc((revoked?grant.revoked_by:grant.author)||'')} · ${esc(recordedDateTime((revoked?grant.revoked_at:grant.at)||''))}<br>${esc(grant.reason||'')}${grant.used_at?' · Utilizada':''}${grant.expires_at?'<br>Prazo para iniciar: '+esc(recordedDateTime(grant.expires_at)):''}${status?.reason?'<br>'+esc(status.reason):''}</p>`:'';
 const change=(can('approve')||can('technical_approve'))&&!r.actual_start&&!grant?.used_at&&(r.status||states[0])===states[0];
 const activities=new Map([...(data.archived_tasks||[]),...plan(),...(data.tasks||[])].map(row=>[row.id,row]));
 const choices=(r.deps||[]).map(dep=>{
  const previous=activities.get(dep),rule=r.dependency_rules?.[dep]||{},lag=Number(rule.lag)||0;
  const relation=(rule.type==='II'?'Aguarda o início':'Aguarda o término')+(lag?' + '+lag+' min':'');
  const protection=protectedDeps.has(dep)?'Liberação excepcional bloqueada':active&&grant.dependencies?.[dep]?'Incluída na autorização':'Exceção sujeita a avaliação';
  const content=`<span><strong>${esc(previous?activityStageTitle(previous):'Etapa predecessora')}</strong><small>ID ${esc(dep)} · ${esc(relation)}</small><small class="dependency-state">${protection}</small></span>`;
  return change&&!active?`<label class="dependency-choice"><input type="checkbox" name="exception_dependency" value="${esc(dep)}">${content}</label>`:`<div class="dependency-choice is-readonly">${content}</div>`;
 }).join('');
 const controls=active?'<button type="button" class="btn secondary" data-exception-action="revoke">Cancelar autorização</button>':`
  <p class="panel-copy dependency-selection" data-exception-selection role="status">Selecione ao menos uma predecessora para escolher a ação.</p>
  <label class="wide dependency-reason">Justificativa técnica obrigatória<textarea name="exception_reason" maxlength="500" rows="2" placeholder="Explique a avaliação das dependências selecionadas."></textarea></label>
  <label class="wide">Prazo para iniciar <span class="muted">(opcional)</span><input type="datetime-local" name="exception_expires_at"><small>Sem preenchimento: 24 horas. Limite: sete dias. Após o uso válido, a autorização permanece vinculada àquela execução.</small></label>
  <div class="dependency-actions">
   <section class="dependency-action-group" aria-label="Proteção da dependência"><h4>Proteção da dependência</h4>
    <p class="panel-copy">Permitir avaliação mantém a regra de precedência vigente.</p>
    <div class="dependency-buttons"><button type="button" class="btn secondary" data-exception-action="protect" disabled>Bloquear liberação excepcional</button><button type="button" class="btn secondary" data-exception-action="unprotect" disabled>Permitir avaliar exceção</button></div>
   </section>
   <section class="dependency-action-group" aria-label="Liberação desta execução"><h4>Liberação desta execução</h4>
    <div class="dependency-option"><button type="button" class="btn secondary" data-exception-action="authorize" disabled>Autorizar início antecipado</button><small>Libera os bloqueios selecionados que impedem o início agora.</small></div>
    <div class="dependency-option"><button type="button" class="btn secondary" data-exception-action="independent" disabled>Autorizar execução em paralelo</button><small>Registra a independência técnica dos vínculos, mesmo sem bloqueio atual.</small></div>
   </section>
  </div>`;
 return `<fieldset class="wide actual-group dependency-editor" data-exception-editor><legend>Dependências operacionais</legend>${summary}<div class="dependency-list">${choices}</div>${change?`<p class="panel-copy dependency-scope">Ações válidas para esta etapa, antes do início. A baseline permanece; posição física, capacidade do box e disponibilidade dos executantes continuam obrigatórias. Salva somente a ação escolhida.</p>${controls}`:''}</fieldset>`;
}
function bindExceptionEditor(r){
 const editor=dialog.querySelector('[data-exception-editor]');if(!editor)return;
 const buttons=[...editor.querySelectorAll('[data-exception-action]')],choices=[...editor.querySelectorAll('[name="exception_dependency"]')];
 const protectedDeps=new Set(r.precedence_exception?.protected||[]),reasonField=editor.querySelector('[name="exception_reason"]');
 const selection=editor.querySelector('[data-exception-selection]');
 let busy=false;
 const selected=()=>choices.filter(input=>input.checked).map(input=>input.value);
 const refresh=()=>{
  const deps=selected(),protectedCount=deps.filter(dep=>protectedDeps.has(dep)).length;
  for(const button of buttons){
   const action=button.dataset.exceptionAction;
   button.hidden=!!deps.length&&(action==='protect'&&protectedCount===deps.length||action==='unprotect'&&!protectedCount);
   button.disabled=busy||(action!=='revoke'&&(!deps.length||(['authorize','independent'].includes(action)&&!!protectedCount)));
  }
  choices.forEach(input=>{input.disabled=busy;});if(reasonField)reasonField.disabled=busy;
  if(selection)selection.textContent=!deps.length?'Selecione ao menos uma predecessora para escolher a ação.':protectedCount?`${deps.length} selecionada(s) · ${protectedCount} com liberação bloqueada. Permita avaliar a exceção ou ajuste a seleção para autorizar a execução.`:`${deps.length} predecessora(s) selecionada(s). As autorizações exigem justificativa técnica.`;
 };
 choices.forEach(input=>{input.onchange=refresh;});refresh();
 for(const button of buttons)button.onclick=async()=>{
  if(busy||button.disabled||button.hidden)return;
  const action=button.dataset.exceptionAction;
  const reason=reasonField?.value.trim()||'',deps=selected();
  const notice=dialog.querySelector('.notice');
  if(action!=='revoke'&&(!reason||reason.length>500||!deps.length)){notice.textContent='Selecione uma predecessora e informe a justificativa técnica (até 500 caracteres).';return;}
  busy=true;refresh();notice.textContent='';
  try{
   if(action==='independent'&&!await dialogConfirm('Confirma a independência técnica destes vínculos? A execução paralela deve ser segura e fisicamente viável.')){busy=false;refresh();return;}
   await api('actual',{id:r.id,version:r.version,exception_action:action,exception_reason:reason,...(action==='revoke'?{}:{exception_dependencies:deps}),...(['authorize','independent'].includes(action)&&editor.querySelector('[name="exception_expires_at"]')?.value?{exception_expires_at:editor.querySelector('[name="exception_expires_at"]').value}:{})});
   dialog.close();await load();openActual(r.id,true);note('Dependências operacionais atualizadas.');
  }catch(error){notice.textContent=error.message;busy=false;refresh();}
 };
}
function physicalEntryField(row,{mode='editor',compact=false}={}){
 const task=(data.tasks||[]).find(item=>item.id===row.id)||row;
 if(!task.resource||tvMode||!can('edit')||done(row))return '';
 const box=reformExecutionBox(data,row);
 if(box&&data.positions[row.fleet]?.box===box)return '';
 const choices=reformCompatibleBoxes(data,row);
 if(!choices.length)return '<p class="wide notice">Não há box compatível e vigente para esta etapa. Confira recurso, classe e box obrigatório no cadastro.</p>';
 const chooseBox=!box||!task.required_box&&choices.length>1;
 const previousId=data.positions[row.fleet]?.id??null;
 const combined=data.config.operational_policy?.combined_entry!==false&&!data.positions[row.fleet]?.box;
 return `<fieldset class="wide actual-group" data-physical-entry data-entry-mode="${mode}"${mode==='record'?' hidden':''}><legend>Entrada física</legend>
  ${chooseBox?`<label>Box para a entrada<select name="entry_box" data-entry-box-choice><option value="">Selecione o box compatível</option>${choices.map(item=>`<option value="${esc(item.id)}"${item.id===box?' selected':''}>${esc(item.name||item.id)}</option>`).join('')}</select></label>`:''}
  ${combined?`<label class="wide check" data-entry-combined${mode==='start'?'':' hidden'}><input type="checkbox" name="confirmed_physical_entry" value="yes"${mode==='start'?' required':' disabled'}><span data-entry-caption>Confirmo que a frota ${esc(row.fleet)} já está fisicamente no box ${esc(box||'selecionado')}. Registrar a entrada junto com a execução.</span></label>
   <input type="hidden" name="entry_previous_id" value="${esc(String(previousId))}"${mode==='start'?'':' disabled'}>`:''}
  <button type="button" class="btn secondary btn-default" data-entry-box="${esc(box)}" data-entry-previous-id="${esc(String(previousId))}">${combined?'Registrar somente a entrada':'Confirmar entrada da frota '+esc(row.fleet)+(chooseBox?'':' no box '+esc(box))}</button>
  <p class="panel-copy" role="status">${compact?'Confirme quando o equipamento estiver no box.':`${combined?'A entrada pode ser registrada ao iniciar ou separadamente, sem iniciar a etapa. ':''}Confirme somente quando o equipamento estiver no box. A confirmação dos executantes é independente da presença física.`}</p></fieldset>`;
}
function combinedEntryPayload(values){
 if(values.confirmed_physical_entry!=='yes')return {confirmed_physical_entry:false};
 const previous=values.entry_previous_id;
 if(previous!=='null'&&(!/^\d+$/.test(String(previous))||!Number.isSafeInteger(Number(previous))))
  throw new Error('A referência da posição física não está disponível. Reabra o apontamento e confira a entrada.');
 return {confirmed_physical_entry:true,entry_previous_id:previous==='null'?null:Number(previous),...(values.entry_box?{entry_box:String(values.entry_box)}:{})};
}
function syncPhysicalEntry(form){
 const group=form?.querySelector?.('[data-physical-entry]'),label=group?.querySelector('[data-entry-combined]');
 if(!group)return;
 const row=form._actualRow;if(!row)return;
 const field=form.elements.namedItem('confirmed_physical_entry'),previous=form.elements.namedItem('entry_previous_id');
 let live=group.dataset.entryMode==='start';
 if(!live){
  try{
   const values=actualDatePayload(Object.fromEntries(new FormData(form)),row);
   const clearingBlock=row.block&&!(values.block_kind||values.block_note||values.block);
   live=!historicalAction(row,values)&&values.status===states[1]&&!values.actual_end&&!row.paused&&
    (!row.actual_start||row.status!==states[1]||clearingBlock);
  }catch{live=false;}
 }
 const box=reformExecutionBox(data,row);
 const registered=!!box&&data.positions[row.fleet]?.box===box;
 if(group.dataset.entryMode==='record')group.hidden=!live||registered;
 if(!label)return;
 const enabled=live&&!registered;
 label.hidden=!enabled;field.disabled=previous.disabled=!enabled;field.required=enabled;
 const choice=group.querySelector('[data-entry-box-choice]');if(choice)choice.required=enabled;
 if(!enabled)field.checked=false;
}
function bindPhysicalEntry(row){
 const button=dialog.querySelector('[data-entry-box]');
 if(!button)return;
 const form=button.closest('form');
 form._actualRow=row;
 const previousId=button.dataset.entryPreviousId==='null'?null:Number(button.dataset.entryPreviousId);
 const boxChoice=form.querySelector('[data-entry-box-choice]');
 if(boxChoice){
  const updateDestination=()=>{
   button.dataset.entryBox=boxChoice.value;
   const caption=form.querySelector('[data-entry-caption]');
   if(caption)caption.textContent='Confirmo que a frota '+row.fleet+' já está fisicamente no box '+
    (boxChoice.value?(boxChoice.selectedOptions?.[0]?.textContent||boxChoice.value):'selecionado')+'. Registrar a entrada junto com a execução.';
  };
  boxChoice.onchange=updateDestination;
  updateDestination();
 }
 syncPhysicalEntry(form);
 const registeredBox=reformExecutionBox(data,row);
 if(registeredBox&&data.positions[row.fleet]?.box===registeredBox){
  button.hidden=true;
  button.parentElement.querySelector('[role="status"]').textContent='Entrada registrada no box '+registeredBox+'. Continue o apontamento.';
 }
 button.onclick=async()=>{
  if(button.disabled||button.hidden)return;
  const box=button.dataset.entryBox;
  if(!box){const notice=form.querySelector('.notice');if(notice)notice.textContent='Selecione o box compatível antes de confirmar a entrada.';boxChoice?.focus();return;}
  const message=button.parentElement.querySelector('[role="status"]');
  const people=form.elements.namedItem('people');
  const entryPeople=people?(people.value?people.value.split(','):[]):undefined;
  button.disabled=true;
  try{
   const saved=await registerOfficeLocation(row.fleet,box,previousId,undefined,{entryActivity:row.id,entryPeople});
   if(!saved){button.disabled=false;return;}
   button.hidden=true;
   syncPhysicalEntry(form);
   message.textContent='Entrada registrada no box '+box+'. Continue o apontamento.';
   const notice=form.querySelector('.notice');
   if(notice&&/^(Confirme a entrada física|Entrada não liberada:)/.test(notice.textContent))notice.textContent='';
  }catch(error){message.textContent=error.message;button.disabled=false;}
 };
}
function actualEditorFields(r,{actions,action,order,body,blocked}){
 const task=data.tasks?.find(item=>item.id===r.id);
 if(task)r={...r,deps:task.deps,dependency_rules:task.dependency_rules};
 const dependency=data.operation_blockers?.[r.id];
 const fold=(label,content)=>content?`<details class="actual-compact-fold"><summary>${label}</summary><div>${content}</div></details>`:'';
 const reference=plannedPeople(r),confirmation=r.start_confirmation;
 const approved=[approvedStart(r),approvedDeadline(r)],reservation=data.operational_agenda?.entries?.[r.fleet]?.rows?.find(item=>item.id===r.id);
 const dates=items=>items.filter(Boolean).map(recordedDateTime).join(' → ');
 const forecast=dates(approved),booked=reservation?dates([reservation.start,reservation.end]):'';
 const planning=[forecast?['Referência aprovada',forecast]:null,booked?['Reserva vigente',booked===forecast?'Nas datas da referência aprovada':booked]:null,
  reference.length?['Equipe prevista',technicianList(reference)]:null].filter(Boolean);
 const actualHistory=`${r.stamp?`<p class="panel-copy">Última atualização · ${dateTime(r.stamp)} · ${esc(userName(r.author||''))}</p>`:''}
  ${confirmation?`<p class="panel-copy">Equipe confirmada no início: <b>${esc(technicianList(confirmation.people)||'—')}</b> · ${esc(recordedDateTime(confirmation.at))} · ${esc(userName(confirmation.by||''))}</p>`:''}
  ${executionHistory(r)}${impedimentHistory(r)}`;
 const exceptions=exceptionFields(r);
 const correctOS=r.actual_start&&(!validExecutionOS(r.os)||can('approve')||can('order_correct'))?
  '<button type="button" class="btn secondary" data-correct-os>Regularizar / corrigir O.S.</button>':'';
 const more=correctOS+reformWithdrawalControl(r);
 const presence=withdrawalState(data,r.fleet);
 return `<header class="actual-compact-identity">
  <strong>Frota ${esc(r.fleet)}</strong><b>${esc(activityStageTitle(r))}</b><span>${esc(r.equipment||missingEquipmentName)}</span>
  <div>${stageStatus(r)}${r.deps?.length&&!dependency?chip('Dependências atendidas','green'):''}</div>
  ${(presence.present||presence.inferred||presence.divergent)?`<p class="actual-compact-presence">${esc(presence.text)}</p>`:''}
 </header>
 ${blocked?`<p class="actual-compact-blocker" role="status">${esc(blocked)}</p>`:''}
 <div class="fields actual-compact-intent">${select('Ação','pointing_action',actions,action)}${order}</div>
 <div class="fields actual-editor-fields" data-actual-id="${esc(r.id)}">${body}</div>
 <div class="actual-compact-details">
  ${fold('Planejamento',planning.length?`<dl class="actual-compact-planning">${planning.map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>`:'<p class="panel-copy">Sem referência ou reserva nesta etapa.</p>')}
  ${fold('Dependências',precedenceBlock(r)+(exceptions?`<details><summary>Autorizações e proteções</summary>${exceptions}</details>`:''))}
  ${fold('Histórico',actualHistory)}
 </div>
 ${more?`<details class="actual-compact-more"><summary>Mais ações</summary><div class="actions">${more}</div></details>`:''}`;
}
function actualHistoricalFields(r){
 const blocked=Boolean((r.block||'').trim());
 const group=(title,body,extra='')=>`<fieldset class="wide actual-group${extra}"><legend>${title}</legend>${body}</fieldset>`;
 const execution=`<div class="fields">${actualDateFields('Início real','actual_start',r.actual_start)}
  ${actualDateFields('Fim real','actual_end',r.actual_end)}</div><div class="actual-hints" aria-live="polite"></div>
  <div class="fields">${actualProgressField(r.pct,r.backlog)}</div>`;
 const impediment=`<label class="check actual-block-toggle"><input type="checkbox" data-block-toggle${blocked?' checked':''}> Há impedimento nesta etapa</label>
  <div class="actual-block-field fields"${blocked?'':' hidden'}>
   ${select('Motivo do impedimento','block_kind',blockReasons(r.block_kind||''),r.block_kind||'','Escolha o motivo')}
   ${select('Abrangência','block_scope',[['total','Parada total da atividade'],['partial','Parada parcial (equipe continua)']],r.block_scope||'total')}
   ${input('Detalhe (opcional)','block_note',blockDetail(r),'text','maxlength="200"')}</div>
   <p class="panel-copy">Ao salvar, a parada total suspende os intervalos dos executantes. A parada parcial mantém a equipe em execução.</p>`;
 return `
  ${select('Status operacional','status',states,r.status)}
  ${group('Execução',execution)}
  <fieldset class="wide actual-group actual-history" data-history-fields hidden><legend>Histórico explícito</legend>
   <p class="panel-copy" data-history-hint></p>
   ${select('Intenção do registro','history_action',[['register','Registrar histórico'],['correct','Corrigir histórico']],'','Selecione a intenção')}
   <label class="wide">Justificativa do histórico<textarea name="history_reason" minlength="3" maxlength="500" placeholder="Explique o lançamento ou a correção de datas, status ou executantes."></textarea></label>
  </fieldset>
  ${group('Impedimento',impediment,blocked?' is-blocked':'')}
  ${executorsGroup(r,{compact:true})}
  ${physicalEntryField(r,{mode:'record',compact:true})}
  ${!r.actual_start?`<label class="wide check start-roster-confirmation"><input type="checkbox" name="confirm_start_roster" value="yes"> Confirmo os executantes para registrar o início real.</label>`:''}`;
}
function syncHistoricalEditor(form){
 const group=form?.querySelector('[data-history-fields]'),mark=form?.querySelector('[data-actual-id]');if(!group||!mark)return;
 const row=form._actualRow||scopeRows().find(item=>item.id===mark.dataset.actualId);if(!row)return;
 const roster=form.querySelector('.start-roster-confirmation'),confirm=form.elements.namedItem('confirm_start_roster');
 if(roster&&confirm){
  const needed=form.elements.namedItem('status')?.value!==states[0];
  roster.hidden=confirm.disabled=!needed;confirm.required=needed;
 }
 let action='';try{action=historicalAction(row,actualDatePayload(Object.fromEntries(new FormData(form)),row));}catch{return;}
 const choice=form.elements.namedItem('history_action'),reason=form.elements.namedItem('history_reason');
 group.hidden=!action;choice.disabled=reason.disabled=!action;choice.required=reason.required=!!action;
 choice.setCustomValidity(action&&choice.value!==action?'Escolha '+(action==='register'?'Registrar histórico':'Corrigir histórico')+' para esta alteração.':'');
 group.querySelector('[data-history-hint]').textContent=action==='register'?'Esta etapa será registrada já encerrada. Informe quando o trabalho ocorreu e por que o lançamento está sendo feito agora.':'Datas, equipe ou status do histórico serão corrigidos. A alteração preservará uma trilha de auditoria e poderá exigir revisão de sobreposição.';
}
const saveActualRecord=(row,obj,confirmed)=>{
 const values=actualDatePayload(obj,row),action=historicalAction(row,values);
 delete values.confirmed_physical_entry;delete values.entry_previous_id;delete values.pointing_action;
 if(action&&(obj.history_action!==action||String(obj.history_reason||'').trim().length<3))throw Error('Escolha '+(action==='register'?'Registrar histórico':'Corrigir histórico')+' e informe a justificativa (3 a 500 caracteres).');
 return submit('actual',{notes:row.notes||'',...values,...reformImpedimentPayload(values,row,data.impediment_catalog),id:row.id,
  version:row.version,os_before:row.os,confirmed,start_roster_confirmed:obj.confirm_start_roster==='yes',
  ...(action?{}:combinedEntryPayload(obj))},'Apontamento · frota '+row.fleet+' · etapa '+row.stage);
};
// Guardado sem rede: a tela mostra o que o aparelho registrou e não consulta o servidor.
async function afterSave(saved,message='Apontamento gravado.'){
 if(saved.queued){render();return true;}
 return (await showCommitted({refresh:load,message})).refreshed;
}
function noteActualSaved(saved,row){
 if(saved.queued){
  const identity=row?'Frota '+row.fleet+' · etapa '+row.stage+' · '+dateTime(new Date().toISOString())+'. ':'';
  note('Apontamento guardado neste dispositivo. '+identity+'Aguardando conexão para enviar.');return;
 }
 const moved=movedNote(saved.released);
 note('Atualização salva com sucesso.'+(moved?' '+moved+', pois a atividade foi concluída.':''));
}
// Os cartões usam a mesma gravação versionada do editor e os horários do servidor.
function stagePayload(row,changes){
 return {id:row.id,version:row.version,status:row.status,pct:row.pct,
  actual_start:row.actual_start||'',actual_end:row.actual_end||'',notes:row.notes||'',
  keep_impediment:true,...changes};
}
async function saveStageCard(row,changes){
 if(!validExecutionOS(changes.os||row.os)&&changes.paused!==true){const os=await dialogText('Informe a O.S. desta atividade para apontar.','','Ordem de serviço');if(!validExecutionOS(os))throw Error('Informe uma O.S. válida.');changes={...changes,os};}
 return submit('actual',stagePayload(row,changes),'Apontamento · frota '+row.fleet+' · etapa '+row.stage);
}
const stageWrites={
 start:{status:states[1],now:'start'},
 pause:{paused:true},
 resume:{paused:false},
 finish:{status:states[2],pct:100,now:'end',paused:false}
};
function confirmStageStart(row,resume=false,present=modal){
 const compact=present!==modal;
 const revision=data.revision,database_id=data.database_id;
 const box=reformExecutionBox(data,row),position=data.positions?.[row.fleet]?.box;
 const needsEntry=(row.resource||row.required_box||box)&&(!box||position!==box);
 if(resume&&row.block&&needsEntry&&(data.config.operational_policy?.combined_entry===false||position)){
  present('Resolver impedimento antes do retorno',`${compact?'':`<p class="panel-copy">Frota <b>${esc(row.fleet)}</b> · ${esc(activityStageTitle(row))}</p>`}
   <p>A entrada precisa ser confirmada separadamente. Registre primeiro a resolução do impedimento, mantendo a etapa pausada. Em seguida, confira a equipe e confirme a presença física para retomar.</p>
   <label class="check"><input type="checkbox" name="confirm_impediment_resolved" value="yes" required> Confirmo que o impedimento foi resolvido: ${esc(row.block)}.</label>`, 'Encerrar impedimento e continuar',async values=>{
    if(values.confirm_impediment_resolved!=='yes')throw new Error('Confirme a resolução do impedimento antes de continuar.');
    const saved=await saveStageCard(row,{...stageWrites.pause,close_impediment:true});
    dialog.close();if(!await afterSave(saved,'Impedimento encerrado. A etapa permanece pausada.'))return;
    if(saved.queued)return noteActualSaved(saved,row);
    const latest=scopeRows().find(item=>item.id===row.id);
    if(latest)return compact?openActual(latest.id,true):confirmStageStart(latest,true);
    note('Impedimento encerrado; etapa permanece pausada. Abra a etapa novamente para confirmar o retorno.');
   },'start-roster-modal');
  return;
 }
 const booked=resume&&data.operational_agenda?.entries?.[row.fleet]?.resume_booked;
 const regularizeOrder=resume&&!validExecutionOS(row.os);
 const command=resume?'retomar':'iniciar';
 const roster=`${regularizeOrder?'<label class="wide">Justificativa para regularizar a O.S.<textarea name="os_reason" minlength="3" maxlength="500" required></textarea></label>':''}
  ${executorsGroup(row,{compact})}${physicalEntryField(row,{mode:'start',compact})}
  ${compact?'<label class="wide check"><input type="checkbox" name="confirm_start_roster" value="yes" required> Confirmo os executantes acima</label>':''}
  ${resume&&row.block?`<label class="wide check"><input type="checkbox" name="confirm_impediment_resolved" value="yes" required> Confirmo que o impedimento foi resolvido: ${esc(row.block)}.</label>`:''}`;
 const content=compact?roster:`<p class="panel-copy">Frota <b>${esc(row.fleet)}</b> · ${esc(row.equipment||missingEquipmentName)} · ${esc(activityStageTitle(row))}</p>
  <p class="panel-copy">Confira os executantes reais. Necessários: <b>${fmt(row.crew||1,0)}</b>.</p>
  <div class="fields" data-actual-id="${esc(row.id)}">${validExecutionOS(row.os)?'':input('Ordem de serviço (O.S.)','os','','text','required maxlength="120"')}${roster}</div>
  <p class="panel-copy">${resume?'A retomada preserva o avanço e o histórico da pausa.':'O início será registrado no horário do servidor.'}</p>`;
 present('Confirmar equipe e '+command,content,compact?(resume?'Confirmar retomada':'Confirmar início'):'Confirmar equipe e '+command,async values=>{
   const people=values.people?values.people.split(','):[];
   if(people.length<Math.max(1,Number(row.crew)||1))throw new Error('Selecione todos os executantes necessários para '+command+'.');
   if(compact&&values.confirm_start_roster!=='yes')throw new Error('Confirme os executantes selecionados.');
   if(!validExecutionOS(values.os||row.os))throw new Error('Informe uma O.S. válida para '+command+'.');
   const orderReason=String(values.os_reason||'').trim();
   if(regularizeOrder&&(orderReason.length<3||orderReason.length>500))throw new Error('Justifique a regularização da O.S. (3 a 500 caracteres).');
   const orderUpdate=values.os?{os:values.os,...(regularizeOrder?{os_before:row.os||'',os_reason:orderReason}:{})}:{};
   if(resume&&row.block&&values.confirm_impediment_resolved!=='yes')throw new Error('Confirme a resolução do impedimento antes de retomar.');
   const closeImpediment=resume&&!!row.block&&values.confirm_impediment_resolved==='yes';
   const physical=combinedEntryPayload(values);
   const saved=booked?await api('routine',{action:'agenda_resume',fleet:row.fleet,activity:row.id,people,versions:{[row.id]:row.version},revision,database_id,start_roster_confirmed:true,confirmed_entry:physical.confirmed_physical_entry,previous_id:physical.entry_previous_id,...(physical.entry_box?{entry_box:physical.entry_box}:{}),close_impediment:closeImpediment,...orderUpdate}):
    await saveStageCard(row,{...(resume?stageWrites.resume:stageWrites.start),...orderUpdate,people,actual_roster_explicit:true,start_roster_confirmed:true,...(closeImpediment?{close_impediment:true}:{}),...physical});
   dialog.close();if(await afterSave(saved))noteActualSaved(saved,row);
 },'start-roster-modal');
 bindPhysicalEntry(row);
}
// Pausar exige motivo (mesma lista do impedimento): sem ele a pausa aparecia como "Sem causa" nas análises de atraso.
function confirmStagePause(row,present=modal){
 const compact=present!==modal;
 const pos=data.positions?.[row.fleet]?{...data.positions[row.fleet]}:null,box=reformExecutionBox(data,row);
 const leavingState=withdrawalState(data,row.fleet,{exclude:['reform:'+row.id]});
 const canLeave=pos?.box&&(!box||pos.box===box)&&leavingState.enabled;
 const place=canLeave?(compact?`<fieldset class="actual-pause-presence"><legend>Posição após a pausa</legend>
  <label class="check"><input name="pause_presence" type="radio" value="keep" checked> Permanece no box ${esc(boxName(pos.box))}</label>
  <label class="check"><input name="pause_presence" type="radio" value="exit"> Confirmo que a frota saiu fisicamente</label></fieldset>`:
  select('Equipamento após a pausa','pause_presence',[['keep','Permanece no box '+boxName(pos.box)],['exit','Saiu fisicamente do box '+boxName(pos.box)]],'keep')):
  `<p class="panel-copy">${esc(leavingState.text)}. ${esc(leavingState.reason||'A posição física não corresponde ao box desta etapa.')}</p>`;
 present('Pausar etapa',`${compact?'':`<p class="panel-copy">Frota <b>${esc(row.fleet)}</b> · ${esc(row.equipment||missingEquipmentName)} · ${esc(activityStageTitle(row))}</p>`}
  <div class="fields">${select('Motivo da pausa','pause_reason',blockReasons(),'','Escolha o motivo')}
   ${input('Detalhe','pause_note','','text','maxlength="200"','Obrigatório quando o motivo for “Outro”.')}${place}</div>
  <p>Avanço mantido em ${fmt(row.pct||0,1)}%. ${compact?'A vaga só é liberada com a saída confirmada.':'Se o equipamento permanecer no box, a vaga continuará ocupada.'}</p>`,'Confirmar pausa',async values=>{
   const reason=String(values.pause_reason||'').trim(),detail=String(values.pause_note||'').trim();
   if(!reason)throw new Error('Escolha o motivo da pausa.');
   if(reason.toLocaleLowerCase('pt-BR')==='outro'&&!detail)throw new Error('Descreva o motivo quando escolher Outro.');
   const leaving=canLeave&&values.pause_presence==='exit';
   const saved=await saveStageCard(row,{...stageWrites.pause,pause_reason:reason,pause_note:detail,...reformImpedimentPayload({block_kind:reason,block_note:detail},row,data.impediment_catalog),...(leaving?{pause_exit_id:pos.id,confirmed_exit:true}:{})});
   dialog.close();if(!await afterSave(saved,'Pausa registrada.'))return;
   if(saved.queued)noteActualSaved(saved,row);
   else note(leaving?'Etapa pausada. Retirada física registrada; vaga e equipe liberadas.':'Etapa pausada. Avanço preservado e equipe liberada desta etapa.'+(leavingState.present?' O equipamento permanece no box; a vaga continua ocupada.':''));
 },'pause-reason-modal');
}
function applyStageQuick(button){
 const row=button.dataset.source==='agenda'?scopeRows().find(r=>r.id===button.dataset.id):actualForPage(button.dataset.id);
 return runStageQuick(row,button.dataset.kind,button);
}
async function runStageQuick(row,kind,button){
 if(!row||!can('edit')||!Object.hasOwn(stageWrites,kind)||row.queued||activitySaves.has(row.id))return;
 if(kind==='start'){
  const hold=stageEntryHold(row);
  if(hold){if(reformAdmissionState(data,row).reviewCrew||reformAdmissionState(data,row).chooseBox)return confirmStageStart(row);return note(hold);}
  return confirmStageStart(row);
 }
 if(kind==='pause')return confirmStagePause(row);
 if(kind==='resume'&&data.operational_agenda?.withdrawn?.[row.fleet]?.kind==='suspended')return runReformAction(row.fleet,'reactivate');
 if(kind==='resume')return confirmStageStart(row,true);
 const changes=stageWrites[kind];
 if(kind==='finish'&&!await dialogConfirm('Concluir a etapa '+row.stage+' da frota '+row.fleet+' e registrar 100% de avanço?'))return;
 const card=button?.closest('article,.agenda-selection,.agenda-drawer')||button?.parentElement;
 const controls=card?[...card.querySelectorAll('[data-action="stage-quick"]')]:[];
 const scroll=window.scrollY;
 activitySaves.add(row.id);
 controls.forEach(control=>{control.disabled=true;});
 card?.setAttribute('aria-busy','true');
 let saved;
 try{
  saved=await saveStageCard(row,changes);
 }catch(error){
  if(error.status===409&&!error.body?.schedule&&!error.body?.future){
   activitySaves.delete(row.id);
   await load();
  }
  throw error;
 }finally{
  activitySaves.delete(row.id);
  controls.forEach(control=>{control.disabled=false;});
  card?.removeAttribute('aria-busy');
 }
 if(!await afterSave(saved))return;
 if(page()==='actions'){
  window.scrollTo(0,scroll);
  const key=actionFleet?'activity':'fleet', value=actionFleet?row.id:row.fleet;
  const updated=[...root.querySelectorAll(`article[data-${key}]`)].find(item=>item.dataset[key]===value);
  (updated?.querySelector('[data-action="stage-quick"], .action-fleet-toggle, [data-action="actual"]')||
   root.querySelector('#action-stages-heading, .fleet-ops-board [aria-pressed="true"]'))?.focus({preventScroll:true});
 }
 noteActualSaved(saved);
}
async function openStageProgress(id,operational=false){
 const row=operational?scopeRows().find(r=>r.id===id):actualForPage(id);
 if(!can('edit'))return note('Sem permissão para registrar avanço.');
 if(!row)return note('Atividade não encontrada na base atual. Atualize a página.');
 if(row.queued)return note('Há um apontamento pendente de sincronização para esta atividade.');
 if(!inExecution(row))return note('A atividade não está em execução. Confira o status e o horário de início.');
 if(activitySaves.has(row.id))return;
 const values=await askProgress({...row,name:activityStageTitle(row),equipment:row.equipment||missingEquipmentName},
  {reform:true,requireOrder:!validExecutionOS(row.os)});
 if(!values||activitySaves.has(row.id))return;
 activitySaves.add(row.id);
 let saved;
 try{saved=await saveStageCard(row,values);}
 finally{activitySaves.delete(row.id);}
 if(await afterSave(saved))noteActualSaved(saved);
}
// Avisos que o servidor devolve para confirmar: horário futuro e horário fora do expediente cadastrado.
const confirmTitle=body=>body.date_review?'Confirmar correção e atualizar cronograma':body.schedule?.length?'Confirme o horário informado':'Confirme a data e hora futura';
// Universal maintenance entry: one identity resolution, permission-aware commands, versioned writes.
async function openMaintenance(id,stageIndex,initial){
 if(stageIndex===undefined){
  const rows=scopeRows(),r=rows.find(t=>t.id===id);if(!r)return note('Atividade não encontrada na base atual.');
  const dependency=data.operation_blockers?.[id]?actionDependency(r,new Map(rows.map(task=>[task.id,task]))):null;
  const consult=stageForConsultation(r);
  const options=stageQuickOptions(r,dependency,consult).map(([kind,label])=>[kind,label]);
  for(const option of reformLifecycleOptions(data,r.fleet))if(!options.some(([key])=>key===option[0]))options.push(option);
  if(data.reform_queue)options.push(...reformQueueOptions({...data,device_readonly:data.device_readonly||!!tvMode},r.fleet));
  const physical=maintenancePresence(data,r.fleet,r);
  if(physical.withdrawal.visible)options.push(['physical_exit',WITHDRAW_LABEL,r.queued?'Aguarde a sincronização do apontamento.':physical.withdrawal.reason]);
  if(can('edit')&&!r.queued){
   if(!options.some(([kind])=>kind==='authorize'))options.push(['edit','Editar registro']);
  }
  options.push(['details','Consultar registro']);
  if(canView('week'))options.push(['agenda','Ver na programação']);
  const who=activityExecutors(r);
  const hold=!r.paused&&!inExecution(r)&&!done(r)?stageEntryHold(r):'';
  const reason=r.queued?'Este apontamento aguarda sincronização.':r.paused?(r.pause_reason||'Etapa pausada')+(r.pause_note?' · '+r.pause_note:''):
   dependency?dependency.reason+'.':
   hold||((consult&&!done(r))?'Início programado para '+recordedDateTime(approvedStart(r))+'.':'');
  const action=await askMaintenance({fleet:r.fleet,number:r.stage,title:activityTitle(r),equipment:r.equipment||missingEquipmentName,
   status:r.paused?'Pausada':r.status,progress:fmt(r.pct||0,1)+'%',os:r.os||'A definir',
   box:standardName(reformExecutionBox(data,r))||'Sem box definido',crewLabel:who.label||'Executantes',
   crew:who.names||'A definir',reason,presence:physical.presence.text,programming:physical.programming},options);
  if(!action)return;
  const latest=scopeRows().find(row=>row.id===id);
  if(!latest||latest.version!==r.version)return note('A etapa mudou. Abra o apontamento novamente.');
  if(action==='physical_exit')return withdrawReform(latest,physical.presence);
  if(action.startsWith('queue_'))return manageReformQueue(r.fleet,r.id,'',action);
  if(['reactivate','suspend_attendance','withdraw_reservation'].includes(action))return runReformAction(r.fleet,action);
  if(action==='reprogram'){focusMaintenance(data,{fleet:r.fleet,activity:id});if(page()==='week')render();else go('week');return;}
  if(action==='review_start')return confirmStageStart(latest);
  if(Object.hasOwn(stageWrites,action))return runStageQuick(latest,action);
  if(action==='progress')return openStageProgress(id,true);if(action==='edit'||action==='authorize')return openActual(id,true);if(action==='details')return consultActual(id);
  if(action==='agenda'){if(dialog.open)dialog.close();focusMaintenance(data,{fleet:r.fleet,activity:id});if(page()==='week')render();else go('week');}return;
 }
 const order=data.routine_orders?.find(o=>o.id===id),stage=order?.stages?.[Number(stageIndex)];
 if(!stage)return note('Manutenção não encontrada. Atualize a página.');
 const options=[];
 const physical=maintenancePresence(data,order.fleet,stage,{mode:'routine',order:id,index:Number(stageIndex)});
 const leave=withdrawalState(data,order.fleet,{mode:'routine',stage,order:id,index:Number(stageIndex),exclude:['routine:'+id+':'+Number(stageIndex)]});
 const ready=stageReady(order.stages,Number(stageIndex))&&!stage.dependency_hold;
 if(stage.status==='Programada'&&!routineHasPresence(stage))options.push(['enter','Confirmar entrada no box',!can('edit')?'Seu perfil não tem permissão de apontamento.':physical.presence.divergent?'Confira a presença física na Auditoria de movimentações.':!ready?'Aguarde a liberação das predecessoras e uma janela válida.':'']);
 if(can('edit')&&(stage.status==='Em andamento'&&!stage.paused||stage.status==='Programada'&&ready))options.push(['point','Apontar execução / avanço']);
 if(can('edit')&&['Programada','Em andamento','Encerrada'].includes(stage.status))options.push(['details',stage.status==='Encerrada'?'Corrigir apontamento · atividade, O.S. ou término':'Editar atividade / O.S.']);
 if(canView('week')&&can('plan')){
  if(stage.status==='Programada'||stage.paused&&stage.status==='Em andamento')options.push(['reservation','Editar executantes, horários e backlog']);

  if(stage.status==='Programada')options.push(['withdraw','Excluir etapa e sucessoras da programação']);
  if(stage.status==='Programada'&&order.stages.every(s=>s.status==='Programada'))options.push(['orderEdit','Editar ordem ou remover uma etapa individual']);

 }
 if(can('edit')&&stage.status==='Em andamento'&&!stage.paused)options.push(['pause','Pausar execução']);
 if(can('edit')&&stage.paused&&stage.removed_from_box&&!stage.ready_at)options.push(['ready_return','Marcar pronta para retornar']);
 if(can('edit')&&stage.paused&&stage.status==='Em andamento'&&(!stage.removed_from_box||!stage.impediment))options.push(['resumeReservation',physical.presence.present?'Retomar execução':'Confirmar retorno e retomar']);
 if(can('edit')&&stage.status==='Encerrada')options.push(['reopen','Reabrir etapa']);
 if(physical.withdrawal.visible&&(stage.paused||stage.exit_pending||stage.entry_confirmed_at))options.push(['exit',WITHDRAW_LABEL,physical.withdrawal.reason]);
 if(canView('week'))options.push(['agenda','Consultar programação e demais ações']);
 const info=`Frota ${order.fleet} · ${equipmentName(data,order.fleet)||missingEquipmentName} · ${order.type}\n${stage.name}\n${stage.status}${stage.paused?' · Pausada':''} · ${fmt(stage.pct||0,1)}%\nO.S. ${order.os||'A DEFINIR'}\nBox: ${standardName(stage.box)||'—'}\nExecutantes: ${(stage.people||[]).map(p=>data.config.resources.people.find(x=>x.id===p)?.name||p).join(' · ')||'—'}`;
 if(!options.length)return pageDetail('Manutenção',`<p class="panel-copy" style="white-space:pre-line">${esc(info)}</p>`);
 const actionNames={pause:'suspend',resumeReservation:'resume'};
 const choices=options.flatMap(([key,label,reason])=>key==='point'?(stage.status==='Programada'?['start']:['progress','finish','swap_crew']):[[actionNames[key]||key,label,reason]]);
 const request={id,stage:Number(stageIndex),version:order.version,database_id:data.database_id};
 const choice=await askExecution({order,stage,summary:info,actions:choices,catalog:data.impediment_catalog,physical,leaveReason:leave.reason,initial,
  chooseCrew:async cmd=>(await api('routine',{...cmd,...request,action:'crew_alternatives',operation:cmd.action})).options});
 if(!choice)return;
 const action=choice.action;
 if(['enter','start','resume','progress','finish','swap_crew','suspend','exit','ready_return'].includes(action)){
  await api('routine',{...request,...choice});await load();note(action==='exit'?'Retirada física confirmada. A vaga foi liberada; avanço e pausa preservados.':action==='enter'?'Entrada confirmada. O equipamento ocupa a vaga; a execução ainda não começou.':action==='suspend'?(choice.remove_box?'Execução pausada e retirada física confirmada. Vaga liberada.':'Execução pausada. O equipamento permanece no box; a vaga continua ocupada.'):'Manutenção atualizada.');return;
 }
 if(action==='agenda'){if(dialog.open)dialog.close();focusMaintenance(data,{order:id,stage:Number(stageIndex)});if(page()==='week')render();else go('week');return;}
 let values;
 if(action==='orderEdit'){focusMaintenance(data,{editOrder:id});if(page()==='week')render();else go('week');return;}
 if(action==='ready_return'){values={action:'ready_return'};}else if(action==='reopen'){
  const reason=await dialogText('A etapa voltará pausada com o avanço anterior. A posição física registrada será preservada. Informe o motivo da correção.','','Desfazer encerramento');
  if(!reason?.trim())return;
  values={action:'reopen',reason};
 }else if(action==='reservation'){
  const edit=await askRoutineReservation(stage,order,data.config);if(!edit)return;
  const operation=stage.paused?'rebook_balance':'rebook_stage';
  const request={...edit,id,stage:Number(stageIndex),version:order.version,database_id:data.database_id,cascade:true};
  const preview=await api('routine',{...request,action:'preview_rebook',operation});
  const changes=preview.changes.map(x=>x.name+' · '+x.start.replace('T',' ')+' a '+x.end.replace('T',' '));
  if(!await dialogConfirm(['Salvar nova programação?',stage.name+' · '+edit.start.replace('T',' ')+' a '+edit.end.replace('T',' '),'Executantes: '+edit.people.map(id=>data.config.resources.people.find(p=>p.id===id)?.name||id).join(', '),'Backlog: '+(edit.backlog_hours||'Sem estimativa')+(edit.backlog_hours?' HH':''),...changes].join('\n')))return;
  values={...request,action:operation,preview_token:preview.preview_token};
 }else if(action==='withdraw'){
  const count=[stage,...stageDescendants(order.stages,Number(stageIndex))].filter(s=>s.status==='Programada').length;
  const reason=await dialogText('Excluir esta etapa e suas sucessoras programadas ('+count+' ao todo)? Informe o motivo. O histórico será preservado.');if(!reason)return;
  values={action:'cancel_stage',reason};
 } else if(action==='details'){const v=await askRoutineDetails(stage,order.os);if(v){if(order.stages.some(s=>s.actual_start)&&v.os!==order.os){if(v.name!==stage.name||v.actual_end){note('Corrija a O.S. separadamente; depois edite os demais dados.');return;}if(await reviewOrder(api,data.database_id,{mode:'routine',id,version:order.version,os_before:order.os,subject:order.fleet,proposed:v.os}))await load();return;}else values={action:'edit_details',...v};}}

 if(!values)return;
 if(['start','progress','finish','resume'].includes(values.action)&&!validExecutionOS(values.os||order.os)){const os=await dialogText('Informe a O.S. desta manutenção.','','Ordem de serviço');if(!validExecutionOS(os))return;values.os=os;}
 await api('routine',{...values,id,stage:Number(stageIndex),version:order.version,database_id:data.database_id});await load();note('Manutenção atualizada.');
}
function openActual(id,operational=false,{drafts=new Map(),intent='',message=''}={}){
 if(!can('edit'))return consultActual(id);
 const r=operational?scopeRows().find(row=>row.id===id):actualForPage(id)||scopeRows().find(row=>row.id===id);
 if(!r)return note('Atividade não encontrada na base atual.');
 if(r.queued)return note('Aguarde a sincronização do apontamento anterior.');
 const actions=[];
 if(r.status!==states[2]&&r.paused)actions.push(['resume','Retomar etapa']);
 else if(inExecution(r))actions.push(['progress','Registrar avanço'],['pause','Pausar etapa'],['finish','Concluir etapa']);
 else if(!r.actual_start&&r.status!==states[2])actions.push(['start','Iniciar etapa']);
 actions.push(['record',r.actual_start?'Editar datas e impedimento':'Registrar com datas']);
 const dependency=data.operation_blockers?.[r.id]?actionDependency(r,new Map(scopeRows().map(row=>[row.id,row]))):null;
 const admission=reformAdmissionState(data,r);
 const title='Apontar atividade';
 let selected=actions.some(([action])=>action===intent)?intent:actions[0][0];
 const restore=(form,draft)=>{
  if(!draft)return;
  for(const field of form.querySelectorAll('input[name],select[name],textarea[name]')){
   if(field.type==='checkbox'||field.type==='radio')field.checked=draft.getAll(field.name).includes(field.value);
   else if(!field.readOnly&&!field.disabled&&field.name!=='pointing_action'&&draft.has(field.name))field.value=draft.get(field.name);
  }
 };
 const review=form=>{
  if(form.querySelector('[data-actual-review]'))return;
  const footer=form.querySelector('.actual-compact-footer');
  const button=document.createElement('button');
  button.type='button';button.className='btn secondary';button.dataset.actualReview='';button.textContent='Atualizar opções';
  footer.prepend(button);
  button.onclick=async()=>{
   const draft=new FormData(form),notice=form.querySelector('.notice');
   for(const field of ['confirm_start_roster','confirmed_physical_entry','confirm_impediment_resolved'])draft.delete(field);
   if(draft.get('pause_presence')==='exit')draft.set('pause_presence','keep');
   drafts.set(selected,draft);
   button.disabled=true;
   try{
    await load(sceneStop?.getView?.(),AbortSignal.timeout(10000));
    if(!form.isConnected||!dialog.open)return;
    openActual(id,operational,{drafts,intent:selected,message:'Dados atualizados. Confira os campos e confirme novamente se a ação ainda se aplicar.'});
   }catch(error){notice.textContent=error.message;notice.focus();}
   finally{button.disabled=false;}
  };
 };
 const bind=form=>{
  form._actualRow=r;
  form.addEventListener('invalid',event=>{event.target.setAttribute('aria-invalid','true');},true);
  form.addEventListener('input',event=>{if(event.target.validity?.valid)event.target.removeAttribute('aria-invalid');});
  paintActualProgress(form);paintPeople(form);paintActualHints(form);
  syncBlockToggle(form,'restore');syncHistoricalEditor(form);
  bindExceptionEditor(r);bindPhysicalEntry(r);
  const selector=form.elements.namedItem('pointing_action');
  selector.onchange=()=>{
   drafts.set(selected,new FormData(form));
   selected=selector.value;render();
   dialog.querySelector('[name="pointing_action"]')?.focus({preventScroll:true});
  };
  const crewButton=form.querySelector('[data-crew-options]');
  if(crewButton)crewButton.onclick=async()=>{
   crewButton.disabled=true;
   try{
    const result=await api('actual',{id:r.id,version:r.version,action:'crew_options'});
    if(!form.isConnected||!dialog.open)return;
    if(!result.options?.length){note('Nenhuma equipe completa disponível neste momento. Revise as reservas ou aguarde.');return;}
    const crew=result.options[0];
    if(await dialogConfirm('Equipe sugerida: '+technicianList(crew)+'. Aplicar ao formulário?')&&form.isConnected&&dialog.open)changePeople(form,()=>crew);
   }catch(error){note(error.message);}finally{crewButton.disabled=false;}
  };
  const correctOS=form.querySelector('[data-correct-os]');
  if(correctOS)correctOS.onclick=async()=>{
   if(await reviewOrder(api,data.database_id,{mode:'reform',id:r.id,version:r.version,os_before:r.os,subject:r.fleet})){
    dialog.close();await showCommitted({refresh:load,notify:note,message:'O.S. atualizada. Histórico preservado.'});
   }
  };
 };
 const save=async(obj,confirmed=false)=>{
  try{
   const saved=await saveActualRecord(r,obj,confirmed);dialog.close();
   if(await afterSave(saved))noteActualSaved(saved,r);
  }
  catch(e){
   if(e.body?.future||e.body?.schedule||e.body?.date_review){
    const form=dialog.querySelector('#modal-form');
    const draft=form.querySelector('[name="pointing_action"]')?new FormData(form):drafts.get('record');
    if(draft)drafts.set('record',draft);
    confirmBox(confirmTitle(e.body),dateConfirmationText(e.body,recordedDateTime),'Sim, confirmar',async()=>{
     try{await save({...obj,date_token:e.body.date_review?.token||obj.date_token},true);}
     catch(error){
      if(error.uncertain||![409,422].includes(error.status))throw error;
      openActual(id,operational,{drafts,intent:'record',message:error.message});
      const active=dialog.querySelector('.actual-compact-editor');
      if(active)review(active);
     }
    });
    dialog.querySelector('[data-action="close"]').dataset.action='review-actual';
    dialog.querySelector('[data-action="review-actual"]').onclick=()=>{
     selected='record';render();
     const fields=dialog.querySelector('[data-history-fields]');
     if(fields&&!fields.hidden)fields.querySelector('select')?.focus();
    };
    return;
   }
   throw e;
  }
 };
 const commit=async changes=>{
  const saved=await saveStageCard(r,changes);
  dialog.close();if(await afterSave(saved))noteActualSaved(saved,r);
 };
 const render=()=>{
  const starts=selected==='start'||selected==='resume';
  const hold=starts?(admission.suspended?admission.reason:dependency?.reason||
   (selected==='start'&&!admission.reviewCrew&&!admission.chooseBox?admission.reason:'')):'';
  const blocked=hold||dependency?.reason||r.block||'';
  const editableOrder=selected==='record'||!validExecutionOS(r.os)||selected==='start';
  const order=selected==='pause'?'':input('Ordem de serviço (O.S.)','os',r.os||'','text','maxlength="120"'+
   (editableOrder?(selected==='record'?'':' required'):' readonly'));
  const present=(_heading,body,label,submit)=>{
   modal(title,actualEditorFields(r,{actions,action:selected,order,body,blocked}),label,async values=>{
    const active=dialog.querySelector('.actual-compact-editor');
    try{await submit(values);}
    catch(error){
     if(active?.isConnected&&dialog.open&&!error.uncertain&&[409,422].includes(error.status))review(active);
     throw error;
    }
   },'actual-compact-editor',true);
   const form=dialog.querySelector('#modal-form');
   restore(form,drafts.get(selected));bind(form);
   if(message){form.querySelector('.actual-compact-status').textContent=message;message='';}
   if(hold)form.querySelector(':scope > .actions .primary').disabled=true;
  };
  if(hold)return present('', '',selected==='start'?'Confirmar início':'Confirmar retomada',()=>{throw Error(hold);});
  if(starts)return confirmStageStart(r,selected==='resume',present);
  if(selected==='pause')return confirmStagePause(r,present);
  if(selected==='progress')return present('',input('Avanço da atividade (%)','pct',r.pct||0,'number','required min="0" max="99.99" step="0.01"'),
   'Salvar avanço',values=>commit({pct:Number(values.pct),os:values.os}));
  if(selected==='finish'){
   const presence=withdrawalState(data,r.fleet);
   return present('',`<p class="wide">O avanço será registrado em 100% com o fim real no horário do servidor.</p>
    ${presence.present?`<p class="wide actual-compact-presence">O equipamento permanece no box ${esc(presence.boxName)} até a retirada física confirmada.</p>`:''}`,
   'Confirmar conclusão',values=>commit({...stageWrites.finish,os:values.os}));
  }
  return present('',actualHistoricalFields(r),'Salvar registro',save);
 };
 render();
}
function suggestedValues(id,values){
 return '<datalist id="'+id+'">'+unique(values).map(value=>'<option value="'+esc(value)+'"></option>').join('')+'</datalist>';
}
function dependencyText(row){
 return (row.deps||[]).map(key=>{
  const rule=row.dependency_rules&&Object.hasOwn(row.dependency_rules,key)?row.dependency_rules[key]:null;
  return rule?key+' ['+rule.type+' '+rule.lag+']':key;
 }).join('\n');
}
function parseDependencies(value){
 const deps=[],dependency_rules=Object.create(null);
 for(const entry of value.split(/[,;\n]/).map(part=>part.trim()).filter(Boolean)){
  const match=entry.match(/^(.+?)\s+\[(TI|II)\s+(\d+)\]$/i);
  if(!match&&/\[|\]/.test(entry))throw new Error('Use o formato 02 [II 30] para indicar tipo e defasagem.');
  const key=match?match[1]:entry;
  deps.push(key);
  if(match)dependency_rules[key]={type:match[2].toUpperCase(),lag:Number(match[3])};
 }
 return {deps,dependency_rules};
}
const dependencyHelp='<p class="panel-copy">A regra padrão é término–início. Use, por exemplo, <strong>02 [II 30]</strong> para indicar início–início com 30 minutos de defasagem.</p>';
function archiveCatalog(kind,id,restore=false){
 const label=kind==='equipment'?'frota':'atividade';
 const verb=restore?'Restaurar':'Arquivar';
 const revision=data.revision;
 const context=restore?'O cadastro voltará a aparecer no escopo disponível.':
  kind==='equipment'?'A frota e suas etapas ativas sairão do escopo e poderão ser restauradas em Cadastros arquivados.':
  'A atividade sairá do escopo e poderá ser restaurada em Cadastros arquivados.';
 confirmBox(verb+' '+label,`<p>${verb} <strong>${esc(id)}</strong>?</p><p>${context}</p>`,verb,async()=>{
  await api('catalog-archive',{kind,id,revision,restore,confirmed:true});
  dialog.close();await load();note(restore?'Cadastro restaurado.':'Cadastro arquivado.');
 });
}
function archiveButton(kind,id,label){
 return '<div class="actions config-management">'+btn(label,'catalog-archive','archive','',
  `data-id="${esc(id)}" data-kind="${kind}"`)+'</div>';
}
function editEquipment(fleet){
 if(!can('config'))return;
 const catalog=equipmentCatalog();
 const record=catalog.find(row=>row.fleet===fleet)||{};
 const revision=data.revision;
 const fields=input('Frota','fleet',record.fleet,'text',(fleet?'required readonly':'required')+' maxlength="40" autocomplete="off"','Identificação da frota. Ex.: TR-204. Não use | , ; [ ].')+
  input('Equipamento','equipment',record.equipment,'text','required maxlength="160" autocomplete="off"','Modelo ou descrição. Ex.: Trator John Deere 6110J.')+
  input('Grupo','group',record.group,'text','required maxlength="80" autocomplete="off" list="catalog-groups"','Grupo de atendimento e box principal. Ex.: Colhedoras.')+
  input('Classe operacional','class',record.class,'text','required maxlength="80" autocomplete="off" list="catalog-classes"','Se já existir, o sistema usa a grafia cadastrada.');
 const suggestions=suggestedValues('catalog-groups',catalog.map(row=>row.group))+
  suggestedValues('catalog-classes',[...catalog.map(row=>row.class),...(data.maintenance_structure||[]).map(row=>row.cls)]);
 pageDetail(fleet?'Editar equipamento':'Cadastrar equipamento',
  '<div class="fields">'+fields+iconPicker('fleet',record)+'</div>'+suggestions+(fleet?archiveButton('equipment',fleet,'Arquivar frota'):''),fleet?'Salvar equipamento':'Cadastrar equipamento',async obj=>{
   await api('equipment',{...obj,editing:!!fleet,revision});
   dialog.close();await load();note('Equipamento salvo.');
  });
}
function editMaintenanceEntry(cls,stage){
 if(!can('config'))return;
 const records=data.maintenance_structure||[];
 const record=records.find(row=>row.cls===cls&&row.stage===stage)||{};
 const dayHours=shiftHours(data.config.calendar);
 const hours=record.days==null?'':Number((record.days*dayHours).toPrecision(10));
 const revision=data.revision;
 const fields=input('Classe operacional','cls',record.cls||filters().structureClass,'text',(stage?'required readonly':'required list="maintenance-classes"')+' maxlength="80" autocomplete="off"')+
  input('ID da etapa','stage',record.stage,'text',(stage?'required readonly':'required')+' maxlength="40" autocomplete="off"','Ex.: 01. Único na classe. Não use | , ; [ ].')+
  input('Sistema','system',record.system,'text','required maxlength="160" autocomplete="off"','Conjunto atendido. Ex.: Transmissão.')+
  input('Atividade','activity',record.activity,'text','required maxlength="160" autocomplete="off"','Nome da tarefa. Ex.: Trocar óleo e filtros.')+
  input('Setor de origem','sector',record.sector,'text','required maxlength="80" autocomplete="off" list="maintenance-sectors"','Igual à especialidade da equipe. Ex.: Elétrica.')+
  input('Backlog em horas','backlog',record.backlog??0,'number','required min="0" step="any"','Peso da etapa no avanço físico.')+
  input('Duração produtiva em horas','durationHours',hours,'number','required min="0" step="any"','Tempo de execução. 0,5 equivale a 30 minutos.')+
  input('Executantes necessários','crew',record.crew||1,'number','required min="1" max="100"','Pessoas trabalhando ao mesmo tempo.')+
  input('Esforço em HH','effort',record.effort??0,'number','required min="0" step="any"','Horas-homem. Duração × executantes.')+
  select('Obrigatória','mandatory',[['yes','Sim'],['no','Não']],record.mandatory===false?'no':'yes')+
  select('Vínculo do box','box_mode',[['none','Sem box'],['group','Box do grupo'],['fixed','Box específico']],record.box_mode||'none')+
  select('Preparação para entrada no box','preparation',[['no','Não'],['yes','Sim']],record.preparation?'yes':'no')+
  input('Box específico','box',record.box,'text','list="maintenance-boxes"')+
  area('Predecessoras da classe (um ID por linha)','deps',dependencyText(record));
 const suggestions=suggestedValues('maintenance-classes',[...equipmentCatalog().map(row=>row.class),...records.map(row=>row.cls)])+
  suggestedValues('maintenance-sectors',[...data.config.resources.teams.map(row=>row.origin),...records.map(row=>row.sector)])+
  suggestedValues('maintenance-boxes',[...data.config.resources.boxes.map(row=>row.id),...records.map(row=>row.box)]);
 const remove=stage?`<div class="actions config-management">${btn('Excluir etapa da estrutura','maintenance-delete','trash','',
  `data-id="${esc(stage)}" data-class="${esc(cls)}"`)}</div>`:'';
 pageDetail(stage?'Editar etapa da classe':'Cadastrar etapa da classe',
  '<div class="fields">'+fields+'</div>'+dependencyHelp+suggestions+remove,stage?'Salvar etapa':'Cadastrar etapa',async obj=>{
   const {durationHours,...fields}=obj;
   const days=Number(durationHours)===hours?record.days:Number(durationHours)/dayHours;
   await api('maintenance-structure',{...fields,days,...parseDependencies(obj.deps),preparation:obj.preparation==='yes',
    mandatory:obj.mandatory==='yes',editing:!!stage,revision});
   filters('settings').structureClass=obj.cls.trim();
   dialog.close();await load();note('Etapa da classe salva.');
  });
}
function deleteMaintenanceEntry(cls,stage){
 const revision=data.revision;
 confirmBox('Excluir etapa da estrutura',`<p>Excluir a etapa ${esc(stage)} de <strong>${esc(cls)}</strong>?</p>`,
  'Excluir etapa',async()=>{
   await api('maintenance-structure',{action:'delete',cls,stage,revision,confirmed:true});
   dialog.close();await load();note('Etapa excluída da estrutura.');
  });
}
function taskBoxOptions(kind,classification){
 return data.config.resources.boxes.filter(box=>kind&&box.kind===kind&&
  (!classification||!box.classes.length||box.classes.includes(classification))).map(box=>[box.id,boxOption(box)]);
}
function openTask(id){
 const t=data.tasks.find(x=>x.id===id)||{};
 const revision=data.revision;
 const preparation=t.preparation??data.maintenance_structure.find(row=>row.cls===t.class&&row.stage===t.stage)?.preparation??false;
 const roles=unique([...data.config.resources.boxes.map(box=>box.kind),t.resource]);
 const boxes=taskBoxOptions(t.resource,t.class);
 if(t.required_box&&!boxes.some(([key])=>key===t.required_box))boxes.push([t.required_box,t.required_box+' · vínculo anterior']);
 const labels={fleet:'Frota',stage:'ID da etapa',equipment:'Equipamento',group:'Grupo',class:'Classe',sector:'Setor / especialidade',os:'Ordem de serviço'};
 const taskHints={fleet:'Ex.: TR-204.',stage:'Ex.: 01. Não use | , ; [ ].',os:'Mantenha A DEFINIR até existir uma O.S. real.'};
 const fields=Object.entries(labels).map(([key,label])=>input(label,key,t[key]||(key==='os'?'A DEFINIR':''),'text',(key==='os'?'':'required')+(id&&['fleet','stage'].includes(key)?' readonly':'')+' maxlength="'+(['equipment','group','class','sector','os'].includes(key)?(key==='os'?120:160):40)+'" autocomplete="off"',taskHints[key]||'')).join('')+
 select('Tipo de recurso','resource',roles,t.resource,'Sem box')+
 select('Box específico','required_box',boxes,t.required_box,'Qualquer box compatível')+
 input('Backlog físico em horas','backlog',t.backlog,'number','min="0" step="any" required')+
 input('Duração produtiva em horas','duration',t.duration,'number','min="0.01" step="any" required')+
 input('Executantes necessários','crew',t.crew||1,'number','min="1" max="100" required')+
 input('Prioridade da atividade','priority',t.priority,'number','min="0" max="100"')+
 select('Preparação para entrada no box','preparation',[['no','Não'],['yes','Sim']],preparation?'yes':'no')+
 input('Início permitido','earliest',t.earliest,'date')+input('Fim permitido','latest',t.latest,'date')+
 area('Predecessoras (uma chave FROTA|ETAPA por linha)','deps',dependencyText(t));
 pageDetail(id?'Editar atividade':'Cadastrar atividade','<div class="fields">'+fields+'</div>'+
  dependencyHelp+'<p class="panel-copy">A escolha do box vale para a próxima geração de planejamento.</p>'+
  (id?archiveButton('activity',id,'Arquivar atividade'):''),id?'Salvar atividade':'Cadastrar atividade',async obj=>{
  const payload={...obj,...parseDependencies(obj.deps),preparation:obj.preparation==='yes'};
  if(id)Object.assign(payload,{revision,os_before:t.os});
  if(obj.priority==='')delete payload.priority;
  await api('task',payload);dialog.close();await load();note('Atividade salva.');
 });
 const type=dialog.querySelector('[name="resource"]');
 const classification=dialog.querySelector('[name="class"]');
 const specific=dialog.querySelector('[name="required_box"]');
 const update=()=>{
  const previous=specific.value;
  const options=taskBoxOptions(type.value,classification.value.trim());
  specific.replaceChildren(new Option('Qualquer box compatível',''),...options.map(([key,label])=>new Option(label,key)));
  if(options.some(([key])=>key===previous))specific.value=previous;
  specific.disabled=!type.value;
 };
 if(!type.value)specific.disabled=true;
 type.addEventListener('change',update);
 classification.addEventListener('input',update);
}
function editFinance(){
 const list=data.tasks.map(r=>[r.id,r.fleet+' · '+r.sector+' · '+r.stage]);
 if(!list.length){note('Cadastre uma atividade antes de registrar um lançamento.');return;}
 const timestamp=operationClock.format(new Date()).replace(' ','T');
 pageDetail('Cadastrar lançamento',`<p class="panel-copy">Custos realizados passam por conciliação após o cadastro para confirmar se já constam na importação.</p><div class="fields">${select('Atividade','id',list)}${select('Categoria','category',['Orçamento','Planejado','Comprometido','Realizado','Material'])}${input('Descrição','label','','text','required')}${input('Valor em reais','amount','','number','min="0" step="0.01"')}${input('Disponibilidade / estoque','stock')}${input('Data e hora','date',timestamp,'datetime-local','required')}</div>`,'Cadastrar lançamento',async obj=>{
  const saved=await api('finance',obj);costRead=null;
  const message=saved.needs_reconciliation?'Lançamento salvo. Confira a conciliação para incluí-lo no realizado.':'Lançamento salvo.';
  const result=await showCommitted({close:()=>dialog.close(),refresh:load,notify:note,message});
  if(result.refreshed&&saved.needs_reconciliation)financeDetail(saved.id);
 });
}
function entryBlockDialog(fleet,box,why,mayApprove){
 const panel=document.createElement('dialog');
 panel.setAttribute('aria-labelledby','entry-block-title');
 panel.setAttribute('aria-describedby','entry-block-reason');
 panel.innerHTML=`<form method="dialog" class="modal"><h2 id="entry-block-title">Entrada pendente · Frota ${esc(fleet)}</h2>
  <p><strong>Box ${esc(box)}</strong></p><p id="entry-block-reason">${esc(why)}</p>
  ${mayApprove?`<details><summary>Autorizar entrada excepcional</summary>
   <p>Esta autorização registra a entrada física com justificativa. A execução continua sujeita às dependências, à disponibilidade da equipe e à capacidade do box.</p>
   <label>Justificativa<textarea maxlength="500" required></textarea></label>
   <button type="button" class="primary" data-authorize>Autorizar entrada</button></details>`:
   '<p>Seu usuário não tem a permissão “Autorizar entrada excepcional”. Solicite a avaliação ao Administrador ou a um responsável autorizado.</p>'}
  <div class="actions"><button type="button" autofocus data-return>Voltar</button></div></form>`;
 document.body.append(panel);
 return new Promise(resolve=>{
  let reason='';
  panel.addEventListener('close',()=>{panel.remove();resolve(reason);},{once:true});
  panel.querySelector('[data-return]').onclick=()=>panel.close();
  if(mayApprove)panel.querySelector('[data-authorize]').onclick=()=>{
   const field=panel.querySelector('textarea');
   field.value=field.value.trim();
   if(!field.reportValidity())return;
   reason=field.value;panel.close();
  };
  panel.showModal();
 });
}
async function registerOfficeLocation(fleet,box,previousId,suggestedActivity,options={}){
 if(!can('edit')||tvMode)throw new Error('Seu perfil não pode registrar movimentações.');
 const state=withdrawalState(data,fleet);
 if(!box&&!state.enabled)throw new Error(state.reason);
 if(state.divergent)throw new Error(state.reason);
 let queueActivity;
 if(options.fromQueue){
  if(state.present||state.inferred)throw new Error('A frota já tem uma posição no box. Confira a posição atual.');
  const admission=data.box_admission?.[box];
  const candidate=admission?.operational?.find(entry=>entry.fleet===fleet&&!entry.routine_order);
  if(candidate?.can_enter!==true||admission.free_slots===0)
   throw new Error(candidate?.entry_reason||'A entrada ainda não está liberada. Confira a vaga e a equipe no quadro.');
  queueActivity=candidate.planned_id||candidate.activity;
 }
 const intent=movementIntent(data,{fleet,box,previousId,suggestedActivity,originBox:options.originBox});
 if(queueActivity||options.entryActivity)intent.payload.entry_activity=queueActivity||options.entryActivity;
 if(Array.isArray(options.entryPeople))intent.payload.entry_people=[...options.entryPeople];
 if(intent.from&&intent.from!==box&&!state.enabled)throw new Error(state.reason);
 const payload=options.confirmed?intent.payload:await confirmedMovement(intent,dialogConfirm);
 if(!payload)return null;
 let saved;
 try{saved=await api('location',payload);}catch(error){
  const prefix='Entrada não liberada:';
  if(!box||(error.body?.code!=='ENTRY_NOT_READY'&&!error.message.startsWith(prefix)))throw error;
  let why=(error.message.startsWith(prefix)?error.message.slice(prefix.length):error.message).trim()
   .replace(/\. Aguarde a liberação ou solicite autorização excepcional\.$/,'');
  if(options.fromQueue||options.inferred)throw new Error(why+' Confira o estado atual no quadro antes de confirmar.');
  const reason=await entryBlockDialog(fleet,box,why,can('approve')||can('entry_approve'));
  if(!reason)throw new Error(why);
  saved=await api('location',{...payload,entry_exception_reason:reason.trim()});
 }
 if(saved?.position?.fleet===fleet&&Number.isInteger(saved.position.id)&&saved.position.box===box){
  (data.positions??={})[fleet]={...saved.position};
  if(box)(data.box_positions??={})[fleet]={...saved.position,inferred:false};
  else if(data.box_positions)delete data.box_positions[fleet];
  if(saved.entry_activity&&Array.isArray(saved.staff_people))(data.entry_staff??={})[saved.entry_activity]=[...saved.staff_people];
 }
 return saved;
}
const officeMovementPending=new Set();
async function saveOfficeLocation(fleet,box,previousId,suggestedActivity,options={}){
 if(officeMovementPending.has(fleet))return null;
 officeMovementPending.add(fleet);
 try{
  const view=sceneStop?.getView?.(),scroll=window.scrollY;
  const saved=await registerOfficeLocation(fleet,box,previousId,suggestedActivity,options);
  if(!saved)return null;
  const message=box?'Entrada da frota '+fleet+' registrada em '+boxName(box)+'.'+
   (saved.staff_people?.length?' Executantes reservados: '+technicianList(saved.staff_people)+'.':''):
   'Retirada da frota '+fleet+' confirmada. Vaga liberada.';
  await showCommitted({message,close:()=>{if(dialog.open)dialog.close();},notify:note,refresh:async()=>{
   await load(view,AbortSignal.timeout(10000));
   if(page()==='office')window.scrollTo(0,scroll);
  }});
  return saved;
 }finally{officeMovementPending.delete(fleet);}
}
async function confirmOfficeLocation(fleet,box,button){
 const position=data.box_positions[fleet];
 if(!position?.inferred||position.box!==box)return;
 button.disabled=true;
 try{await saveOfficeLocation(fleet,box,data.positions[fleet]?.id??null,position.activity,{inferred:true});}
 finally{button.disabled=false;}
}
let movementAuditState=null, movementAuditFleet='';
const canAuditMoves=()=>!tvMode&&isAdmin()&&can('config')&&!data.scope&&(canView('office')||canView('actions'));
const movementClock=new Intl.DateTimeFormat('sv-SE',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23',timeZone:'America/Sao_Paulo'});
const movementLocal=value=>value?movementClock.format(new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value)?value:value+'-03:00')).replace(' ','T'):'';
const movementLabel=value=>value?movementLocal(value).replace('T',' · '):'Em aberto';
async function openMovementAudit(fleet='',entry='',box=''){
 if(!canAuditMoves())return;
 const result=await api('location-audit',{fleet:fleet||null});
 movementAuditState=result;movementAuditFleet=fleet;
 const all=result.fleets||[], suspects=all.filter(f=>f.suspect||f.flags.length), visits=result.visits||[];
 const options=all.map(f=>[f.fleet,`${f.fleet} · ${f.visits} visitas${f.suspect||f.flags.length?' · Revisar':''}`]);
 const suspectIds=visits.filter(v=>v.flags.length&&!v.invalid).map(v=>v.id);
 const current=all.find(f=>f.fleet===fleet);
 const rows=visits.map(v=>`<article class="box-time-card"><header><h4>${esc(boxName(v.box))} · #${v.id}</h4>${chip(v.invalid?'Invalidada':v.confirmed?'Conferida':v.flags.length?'Revisar':'Registrada',v.invalid?'gray':v.confirmed?'green':v.flags.length?'amber':'gray')}</header>
 <p>Entrada: <strong>${esc(movementLabel(v.entry))}</strong> · Saída: <strong>${esc(v.invalid?'—':movementLabel(v.exit))}</strong></p><p>Origem: ${esc(v.author)}${v.direct_transfer?' · Saída vinculada à próxima entrada':''}</p>
 ${v.flags.map(flag=>`<p class="amber">${esc(flag)}</p>`).join('')}${v.reason?`<p>Última revisão: ${esc(v.corrected_by)} · ${esc(v.reason)}</p>`:''}
 ${v.invalid?btn('Restaurar visita','movement-restore','check','secondary',`data-id="${v.id}"`):`<div class="actions">${btn('Confirmar','movement-confirm','check','secondary',`data-id="${v.id}"`)}${btn('Corrigir horários','movement-adjust','edit','secondary',`data-id="${v.id}"`)}${btn('Invalidar visita','movement-invalidate','clear','secondary',`data-id="${v.id}"`)}</div>`}</article>`).join('');
 const discrepancies=(result.physical_cases||[]).map(c=>`<article class="box-time-card"><h4>Frota ${esc(c.fleet)}</h4><p>${c.claims.map(v=>esc((v.mode==='reform'?'Reforma':'Rotina')+' · '+boxName(v.box))).join(' / ')}</p><button class="btn secondary" data-physical-review="${esc(c.fleet)}">Conferir presença no local</button></article>`).join('');
 pageDetail('Auditoria de movimentações',`<p class="panel-copy">Revise as entradas automáticas antigas e visitas suspeitas. A posição, fila e permanência usam somente os registros válidos. Nenhum registro é apagado.</p>
 ${discrepancies?`<section><h3>Registros físicos divergentes</h3>${discrepancies}</section>`:''}
 <div class="box-time-grid"><article class="box-time-card"><h4>Frotas com ocorrência</h4><strong>${suspects.length}</strong></article><article class="box-time-card"><h4>Visitas suspeitas</h4><strong>${all.reduce((n,f)=>n+f.suspect,0)}</strong></article></div>
 <div class="fields">${select('Frota','fleet',options,fleet,'Selecionar frota')}</div>
 ${!fleet?`<label>Pesquisar ocorrências<input type="search" id="movement-search" placeholder="Número da frota"></label><div class="actions movement-suspects">${suspects.map(f=>btn(f.fleet+' · '+(f.suspect+f.flags.length)+' alerta(s)','movement-audit','list','secondary',`data-id="${esc(f.fleet)}"`)).join('')}</div>`:''}
 ${current?`<p>Posição: <strong>${esc(current.box||'Fora do box')}</strong>${current.inferred?' · Sugerida, não confirmada':''}</p>${current.flags.map(f=>`<p class="amber">${esc(f)}</p>`).join('')}`:''}
 ${suspectIds.length>1?btn('Confirmar todas as suspeitas desta frota','movement-batch','check','secondary'):''}
 ${fleet?`<div class="box-time-grid">${rows||'<p class="empty">Sem visitas registradas.</p>'}</div>`:''}
 ${result.corrections?.length?`<details><summary>Histórico de correções (${result.corrections.length})</summary>${result.corrections.map(c=>`<p>#${c.location_id} · ${esc(movementLabel(c.recorded))} · ${esc(c.actor)} · ${c.invalid?'Invalidada':'Conferida/corrigida'} · ${esc(c.reason)}</p>`).join('')}</details>`:''}`, 'Consultar frota',async ({fleet})=>openMovementAudit(fleet));
 for(const button of dialog.querySelectorAll('[data-physical-review]'))button.onclick=async()=>{
  const c=result.physical_cases.find(v=>v.fleet===button.dataset.physicalReview);
  const choices=c.claims.map((v,i)=>[String(i),(v.mode==='reform'?'Reforma':'Rotina')+' · '+boxName(v.box)]);
  choices.push(['none','Ausência física confirmada em todos os boxes listados']);
  const index=await dialogChoice('Identifique a presença conferida da frota '+c.fleet,choices);if(index==null)return;
  const reason=await dialogText('Registre o que foi conferido. As demais presenças serão encerradas agora e as rotinas em execução afetadas serão pausadas.');
  if(!reason?.trim())return;
  try{await api('location-audit',{operation:'reconcile',fleet:c.fleet,token:c.token,keep:index==='none'?[]:c.claims[Number(index)].key,confirmed:true,reason});await load();await openMovementAudit(c.fleet);}
  catch(e){note(e.message);}
 };
 const search=dialog.querySelector('#movement-search');
 if(search)search.addEventListener('input',()=>{for(const b of dialog.querySelectorAll('.movement-suspects button'))b.hidden=!b.dataset.id.includes(search.value.trim());});
 if(entry){const matches=visits.filter(v=>!v.invalid&&v.box===box&&officeTime(v.entry)===officeTime(entry));if(matches.length===1)changeMovement('adjust',matches[0].id);else note('Visita não identificada de forma única. Selecione o registro na auditoria.');}
}
function changeMovement(operation,id){
 const result=movementAuditState,fleet=movementAuditFleet;
 if(!result||!fleet)return;
 const v=result.visits.find(row=>row.id===Number(id));
 const ids=id==='batch'?result.visits.filter(row=>row.flags.length&&!row.invalid).map(row=>row.id):[Number(id)];
 if(!ids.length||(!v&&id!=='batch'))return;
 const title=operation==='restore'?'Restaurar visita':operation==='adjust'?'Corrigir horários':operation==='invalidate'?'Invalidar visita':'Confirmar movimentação';
 const fields=operation==='adjust'?`<div class="fields">${input('Entrada','entry',movementLocal(v.entry),'datetime-local','step="1" required')}${v.exit&&!v.direct_transfer?input('Saída','exit',movementLocal(v.exit),'datetime-local','step="1" required'):''}</div>`:'';
 modal(title,`<p>${esc(fleet)} · ${v?esc(boxName(v.box)):ids.length+' visitas suspeitas'}</p>${operation==='invalidate'?'<p class="notice amber">A visita e sua saída exclusiva serão desconsideradas. Se a entrada também fechou uma visita anterior, a posição anterior poderá voltar a valer. Confira a posição física após salvar.</p>':''}${fields}<label>Justificativa<textarea name="reason" maxlength="500" required></textarea></label>`,title,async obj=>{
  await api('location-audit',{fleet,revision:result.revision,operation,ids,...obj});
  dialog.close();await load();note('Movimentação revisada.');await openMovementAudit(fleet);
 });
}
function editLocation(initialFleet=''){
 const assets=new Map(data.tasks.map(task=>[task.fleet,task]));
 if(!assets.size){note('Cadastre uma frota com atividades para movimentá-la.');return;}
 const recorded=Object.fromEntries(Object.entries(data.positions||{}).map(([fleet,position])=>[fleet,{...position}])),origins=Object.fromEntries([...assets.keys()].map(fleet=>[fleet,fleetPresence(data,fleet).box]));
 const destinations='<label>Destino<select name="destination" aria-label="Destino" required></select></label>';
 modal('Movimentar frota',`<div class="fields">
  ${select('Frota','fleet',fleetOptions([...assets.keys()]),initialFleet,'Selecionar frota')}${destinations}
  </div><p id="office-location-current" class="panel-copy"></p>`,
  'Confirmar movimentação física',async ({fleet,destination})=>{
   await saveOfficeLocation(fleet,destination==='exit'?'':destination.slice(4),recorded[fleet]?.id??null,undefined,{confirmed:true,originBox:origins[fleet]});
  },'physical-movement-modal');
 const fleetField=dialog.querySelector('[name="fleet"]'), destination=dialog.querySelector('[name="destination"]');
 const save=dialog.querySelector('.primary'), currentStatus=dialog.querySelector('#office-location-current');
 fleetField.required=true;
 const update=()=>{
  const fleet=fleetField.value, current=recorded[fleet]?.box, suggested=data.box_positions[fleet]?.box;
  const choices=[new Option('Selecionar destino','')];
  let preferred='';
  choices[0].disabled=true;
  if(current||suggested)choices.push(new Option('Dar saída do box','exit'));
  if(fleet)for(const box of data.config.resources.boxes){
   const active=resourceOn(box,data.today);
   const occupants=Object.values(data.box_positions).filter(position=>position.fleet!==fleet&&position.box===box.id).length;
   const reason=box.id===current?'box atual':!active?'fora de vigência':
    box.classes.length&&!box.classes.includes(assets.get(fleet).class)?'classe incompatível':
    occupants>=active.capacity?'lotado':'';
   const option=new Option(boxOption(box)+(reason?' · '+reason:''),'box:'+box.id);
   option.disabled=Boolean(reason);
   if(!reason&&!current&&box.id===suggested)preferred=option.value;
   choices.push(option);
  }
  destination.replaceChildren(...choices);
  destination.value=preferred;
  destination.disabled=!fleet;
  save.disabled=!fleet||!destination.value;
  describe();
 };
 const describe=()=>{const fleet=fleetField.value,dest=destination.value;if(!fleet||!dest){currentStatus.textContent=fleet?'Selecione o destino e confira a presença física antes de confirmar.':'';return;}const intent=movementIntent(data,{fleet,box:dest==='exit'?'':dest.slice(4),previousId:recorded[fleet]?.id??null,originBox:origins[fleet]});currentStatus.textContent=intent.description;currentStatus.style.whiteSpace='pre-line';};
 fleetField.addEventListener('change',update);
 destination.addEventListener('change',()=>{save.disabled=!destination.value;describe();});
 update();
}
function openBoxRisk(id){
 const risk=(data.box_risks||[])[Number(id)];
 if(!risk)return;
 const occupants=(risk.blocking||[]).map(blocker=>`<li><strong>${esc(blocker.fleet)}</strong></li>`).join('');
 const summary='O box está ocupado. Confira as saídas registradas antes da entrada programada.';
 pageDetail(boxRiskLabel(),`<p class="panel-copy">${summary}</p>
  <dl class="details"><div><dt>Box</dt><dd>${esc(risk.box)}</dd></div>
  <div><dt>Frota planejada</dt><dd>${esc(risk.planned_fleet)}</dd></div>
  <div><dt>Entrada planejada</dt><dd>${officeDateTime(risk.planned_start)}</dd></div></dl>
  ${occupants?`<h3 class="box-risk-occupants-title">Frotas que já estão no box</h3><ul class="box-risk-occupants">${occupants}</ul>`:''}`,'');
}
function openSubstitution(){
 const baseline=data.baseline;
 const positions=Object.fromEntries(Object.entries(data.positions||{}).map(([fleet,position])=>[fleet,{...position}]));
 const allocations=plan().filter(row=>row.box);
 if(!can('edit')||!baseline||!allocations.length)return;
 allocations.sort((a,b)=>compareFleetRows(a,b)||(a.start||'').localeCompare(b.start||''));
 const plannedFleets=new Set(plan().map(row=>row.fleet));
 const assets=[...new Map(data.tasks.map(row=>[row.fleet,row])).values()];
 const plannedOptions=allocations.map(row=>[row.id,`${standardName(row.box)} · ${row.fleet} · ${row.sector} · ${recordedDateTime(row.start)} a ${recordedDateTime(row.end)}`]);
 const replacementOptions=assets.map(row=>[row.fleet,`${row.fleet} · ${row.equipment}${plannedFleets.has(row.fleet)?'':' · Fora do plano'}`]);
 const request_id=newRequestId();
 const fields=`<div class="fields substitution-fields">${select('Alocação prevista','planned_id',plannedOptions,'','Selecione o box e a frota prevista')}${select('Frota que entrou no box','replacement_fleet',replacementOptions,'','Selecione a frota')}${select('Situação da frota prevista','disposition',['Adiada','Remanejada','Aguardando nova data'],'','Selecione a situação')}${area('Motivo da troca','reason')}</div><p class="panel-copy" data-substitution-warning role="status"></p><p class="physical-context" data-substitution-presence></p><label class="check"><input type="checkbox" name="confirmed_physical" required> Confirmo a saída da frota substituída quando presente e a entrada física da frota indicada no destino.</label><p class="panel-copy">A troca registra somente os movimentos confirmados. O avanço segue na atividade da frota que entrou.</p>`;
 modal('Registrar troca de frota',fields,'Registrar troca',async obj=>{
  if(!obj.reason.trim())throw new Error('Informe o motivo da troca.');
  if(obj.confirmed_physical!=='on')throw new Error('Confirme as movimentações físicas antes de registrar a troca.');
  const planned=allocations.find(row=>row.id===obj.planned_id);
  await api('substitution',{...obj,baseline:baseline.id,request_id,planned_previous_id:positions[planned?.fleet]?.id??null,replacement_previous_id:positions[obj.replacement_fleet]?.id??null,confirmed_entry:true,confirmed_exit:true});
  dialog.close();
  await load();
  note('Troca de frota registrada.');
 });
 for(const field of dialog.querySelectorAll('select,textarea'))field.required=true;
 const plannedField=dialog.querySelector('[name="planned_id"]');
 const replacementField=dialog.querySelector('[name="replacement_fleet"]');
 dialog.querySelector('[name="reason"]').maxLength=500;
 const update=()=>{
  const row=allocations.find(item=>item.id===plannedField.value);
  if(row&&replacementField.value===row.fleet)replacementField.value='';
  for(const option of replacementField.options)option.disabled=option.value===row?.fleet;
  const box=data.config.resources.boxes.find(item=>item.id===row?.box);
  const replacement=assets.find(item=>item.fleet===replacementField.value);
  dialog.querySelector('[name="confirmed_physical"]').checked=false;
  dialog.querySelector('[data-substitution-presence]').textContent=row&&replacement?'Frota '+replacement.fleet+' · origem: '+(positions[replacement.fleet]?.box||'Fora do box')+' → destino: '+boxName(row.box)+'. '+(positions[row.fleet]?.box===row.box?'A frota '+row.fleet+' sairá desse box. ':'')+'A vaga de destino ficará ocupada pela frota '+replacement.fleet+'.':'';
  dialog.querySelector('[data-substitution-warning]').textContent=box?.classes?.length&&replacement&&!box.classes.includes(replacement.class)?
   'A classe da frota que entrou está fora da compatibilidade cadastrada para esse box. O alerta ficará registrado na troca.':'';
 };
 plannedField.onchange=replacementField.onchange=update;
 update();
 plannedField.focus();
}
function openSubstitutionDetail(id){
 const change=(data.substitutions||[]).find(row=>String(row.id)===id);
 if(!change)return;
 const isCurrent=data.positions[change.replacement_fleet]?.id===change.location_id&&!!change.location_id;
 const details=[['Box',change.box],['Frota prevista',change.planned_fleet],['Frota que entrou',change.replacement_fleet],
  ['Situação da frota prevista',change.disposition],['Motivo da troca',change.reason],
  ['Alocação de referência',`Plano aprovado v. ${change.baseline} · ${date(change.planned_start)} a ${date(change.planned_end)}`],
  ['Registrada em',dateTime(change.stamp)],['Responsável pelo registro',userName(change.author)]];
 const badges=[change.replacement_in_baseline?'':chip('Fora do plano','amber'),change.compatibility_warning?chip('Classe fora da compatibilidade cadastrada','amber'):'',
  isCurrent?chip('Posição atual no box','green'):'',change.planned_departure?chip('Saída da frota prevista registrada'):''].filter(Boolean).join('');
 pageDetail('Detalhe da troca de frota',`<div class="pills">${badges}</div><dl class="details substitution-details">${details.map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>`,'');
}
const rights={config:'Alterar cadastros',plan:'Planejar e programar (inclui gestão legada de reservas)',approve:'Aprovar planejamento (inclui autorizações operacionais herdadas)',
 edit:'Registrar apontamentos e posições',...DELEGATED_RIGHTS,finance:'Lançar custos e materiais',users:'Gerenciar usuários'};
const userUtilities={tv:'Exibir Modo TV',print:'Imprimir abas'};
const pageLabels=new Map(menus.flatMap(([, ...links])=>links.map(([key,label])=>[key,label])));
const userProfiles=[['administrador','Administrador'],['planejador','Planejador'],['encarregado','Encarregado'],
 ['gestor','Gestor'],['tv','TV / somente leitura']];
// ---- Acesso restrito a frotas: o administrador define por frota, grupo ou classe; o servidor filtra os dados ----
const restrictableProfiles=['encarregado','gestor'];
const scopeKinds=[['fleets','Frotas','frota','frotas'],['groups','Grupos','grupo','grupos'],['classes','Classes','classe','classes']];
function scopeLabel(scope){
 if(!scope)return 'Todas as frotas';
 const parts=scopeKinds.filter(([key])=>scope[key]?.length).map(([key,,one,many])=>scope[key].length+' '+(scope[key].length===1?one:many));
 return chip(parts.join(' · ')||'Sem frotas','amber');
}
function scopeOptions(){
 const assets=equipmentCatalog();
 return {fleets:fleetOptions(assets.map(item=>item.fleet)),groups:unique(assets.map(item=>item.group)),classes:unique(assets.map(item=>item.class))};
}
function scopePicker([key,title],options,chosen=[]){
 const checked=new Set(chosen);
 return `<fieldset class="scope-picker" data-scope-kind="${key}"><legend>${title} <small data-scope-count></small></legend>
  ${key==='fleets'?'<input type="search" class="scope-search" placeholder="Filtrar frotas" aria-label="Filtrar frotas" autocomplete="off">':''}
  <div class="scope-list">${options.map(value=>`<label class="check"><input type="checkbox" name="scope_${key}" value="${esc(value)}"${checked.has(value)?' checked':''}> ${esc(value)}</label>`).join('')||'<p class="panel-copy">Nada cadastrado.</p>'}</div></fieldset>`;
}
function scopeFieldset(entry){
 const options=scopeOptions(), scope=entry?.scope;
 return `<fieldset class="scope-fieldset" data-scope hidden><legend>Frotas deste usuário</legend>
  <label class="check"><input type="checkbox" name="scope_restricted"${scope?' checked':''}> Restringir a algumas frotas</label>
  <p class="panel-copy">Sem restrição, o usuário vê a oficina inteira. Com restrição, só vê e aponta nas frotas escolhidas (por frota, grupo ou classe), em todas as telas.</p>
  <div class="scope-pickers" hidden>${scopeKinds.map(kind=>scopePicker(kind,options[kind[0]],scope?.[kind[0]])).join('')}</div></fieldset>`;
}
// O Gestor pode receber aprovação de entrada por usuário, inclusive no seu escopo de frotas.
function syncScopeForm(form){
 const role=form.querySelector('[name="role"]').value;
 const restrictable=restrictableProfiles.includes(role);
 const box=form.querySelector('[data-scope]'), on=restrictable&&form.querySelector('[name="scope_restricted"]').checked;
 box.hidden=!restrictable;
 box.querySelector('.scope-pickers').hidden=!on;
 for(const picker of box.querySelectorAll('[data-scope-kind]')){
  picker.querySelector('[data-scope-count]').textContent='('+picker.querySelectorAll('input[type="checkbox"]:checked').length+' escolhidas)';
 }
 for(const field of form.querySelectorAll('[name="permission"]')){
  const scopedPermission=field.value==='edit'||role==='gestor'&&Object.hasOwn(DELEGATED_RIGHTS,field.value);
  const permitted=role==='administrador'||role==='planejador'&&['config','plan','edit'].includes(field.value)||
   restrictable&&scopedPermission;
  const locked=!permitted||on&&!scopedPermission;
  if(locked)field.checked=false;
  field.disabled=locked;
  field.closest('label').hidden=locked;
 }
 const pages=data.access_profiles[role].pages;
 for(const group of form.querySelectorAll('.account-page-group')){
  for(const field of group.querySelectorAll('input')){
   field.disabled=!pages.includes(field.value);
   field.closest('label').hidden=field.disabled;
   if(field.disabled)field.checked=false;
  }
  group.hidden=!group.querySelector('input:not(:disabled)');
 }
}
function scopePayload(form){
 const role=form.querySelector('[name="role"]').value;
 if(!restrictableProfiles.includes(role)||!form.querySelector('[name="scope_restricted"]').checked)return {restricted:false};
 const scope={restricted:true};
 for(const [key] of scopeKinds)scope[key]=[...form.querySelectorAll('[name="scope_'+key+'"]:checked')].map(field=>field.value);
 if(!scopeKinds.some(([key])=>scope[key].length))throw new Error('Escolha ao menos uma frota, grupo ou classe, ou desmarque a restrição.');
 return scope;
}
// Contas (12.6): último acesso, sessões, troca pendente e TVs pareadas vêm de /api/account-admin (carregado depois da tela).
let accountOverview=null, accountOverviewAt=0;
async function loadAccountOverview(force=false){
 if(!isAdmin()||!can('users')||page()!=='settings')return;
 if(!force&&accountOverview&&Date.now()-accountOverviewAt<15000)return paintAccountOverview();
 try{accountOverview=await api('account-overview');accountOverviewAt=Date.now();paintAccountOverview();}
 catch(error){for(const host of document.querySelectorAll('[data-account-cell]'))host.textContent='—';console.warn(error);}
}
const relativeMoment=value=>{
 if(!value)return 'nunca';
 const minutes=Math.round((Date.now()-Date.parse(value))/60000);
 if(minutes<2)return 'agora';if(minutes<60)return 'há '+minutes+' min';
 const hours=Math.round(minutes/60);if(hours<24)return 'há '+hours+' h';
 const days=Math.round(hours/24);return 'há '+days+(days===1?' dia':' dias');
};
function paintAccountOverview(){
 const info=accountOverview?.accounts||{};
 for(const cell of document.querySelectorAll('[data-account-cell]')){
  const record=info[cell.dataset.accountCell];if(!record){cell.textContent='—';continue;}
  const stale=record.last_login&&Date.now()-Date.parse(record.last_login)>60*86400000;
  cell.innerHTML=`<span class="${stale?'account-stale':''}">${esc(relativeMoment(record.last_login))}</span>`+
   (record.sessions?`<small>${pluralize(record.sessions,'sessão ativa','sessões ativas')}</small>`:'')+
   (record.must_change?`<small class="account-flag">${record.temp_expired?'senha temporária expirada':'troca de senha pendente'}</small>`:'')+
   (record.failures?`<small class="account-flag">${pluralize(record.failures,'tentativa falha','tentativas falhas')}</small>`:'');
 }
 const alerts=document.querySelector('#account-alerts');
 if(alerts){
  const list=Object.entries(info);
  const idle=list.filter(([,r])=>r.last_login&&Date.now()-Date.parse(r.last_login)>60*86400000).length;
  const temp=list.filter(([,r])=>r.temp_expired).length;
  const collisions=accountOverview.collisions||[];
  const parts=[idle&&pluralize(idle,'conta sem acesso há mais de 60 dias','contas sem acesso há mais de 60 dias'),
   temp&&pluralize(temp,'senha temporária expirada','senhas temporárias expiradas'),
   collisions.length&&('logins que só diferem em maiúsculas: '+collisions.map(group=>group.join(' / ')).join('; '))].filter(Boolean);
  alerts.hidden=!parts.length;alerts.innerHTML=parts.length?icon('alert')+'<span>'+esc(parts.join(' · '))+'</span>':'';
 }
 const devices=document.querySelector('#device-list');
 if(devices)devices.innerHTML=devicesTable(accountOverview?.devices||[]);
}
// Menu de ações secundárias da linha (⋯): mantém a tabela com uma ação visível e o resto a um clique.
function rowMenu(items){
 const list=items.filter(Boolean);
 return list.length?`<details class="row-menu"><summary aria-label="Mais ações">${icon('more')}</summary><div class="row-menu-list" role="menu">${list.join('')}</div></details>`:'';
}
function devicesTable(list){
 if(!list.length)return '<p class="empty">Nenhuma TV pareada. Gere um código e digite-o na TV em "Parear uma TV".</p>';
 return table(['TV','Conta','Pareada em','Último sinal','Situação',''],list.map(device=>[
  `<strong>${esc(device.label)}</strong>`,esc(userName(device.account)),esc(dateTime(device.created)),esc(relativeMoment(device.last_seen)),
  device.revoked?chip('Desconectada','muted'):device.active?chip('Conectada','green'):chip('Sem sessão','amber'),
  device.revoked?'':btn('Desconectar','device-revoke','clear','secondary',`data-id="${esc(device.id)}" data-label="${esc(device.label)}"`)]));
}
function devicesPanel(){
 return panel('Dispositivos e TVs',`<div id="device-list"><p class="panel-copy">Consultando…</p></div>
  <p class="panel-copy">A TV pareada entra sem senha, com uma conta de perfil TV ou Gestor (somente leitura), e não expira no meio do turno. Desconectar encerra o acesso na hora.</p>`,
  btn('Parear nova TV','device-pair','tv','primary'));
}
function pairDeviceDialog(){
 const accounts=data.users.filter(user=>user.active&&['tv','gestor'].includes(user.role)&&!user.permissions?.length).map(user=>[user.name,userName(user.name)+' · '+(new Map(userProfiles).get(user.role)||user.role)]);
 if(!accounts.length){note('Cadastre antes uma conta de perfil TV (somente leitura) em Usuários.');return;}
 modal('Parear nova TV','<div class="fields">'+input('Nome da TV','label','','text','required maxlength="60" placeholder="Ex.: TV Box Central"')+
  select('Conta usada pela TV','account',accounts,accounts[0][0])+'</div>','Gerar código',async({label,account})=>{
  const result=await api('account-admin',{action:'pairing',label,account});
  dialog.className='';
  dialog.innerHTML=`<div class="modal pairing-code"><h2 id="dialog-title">Código para ${esc(label)}</h2>
   <p class="pairing-digits" aria-label="Código de pareamento">${esc(result.code.slice(0,3))} ${esc(result.code.slice(3))}</p>
   <p class="panel-copy">Na TV, abra o PCM, toque em <strong>Parear uma TV</strong> e digite o código. Vale por ${result.minutes} minutos e uma única vez.</p>
   <div class="actions">${btn('Concluído','device-paired','check','primary')}</div></div>`;
 });
}
function temporaryPasswordDialog(name){
 confirmBox('Gerar senha temporária',`<p>Gerar uma senha temporária para <strong>${esc(userName(name))}</strong>?</p><p class="panel-copy">A senha atual deixa de valer, as sessões abertas são encerradas e a pessoa escolhe a própria senha no primeiro acesso. A temporária vale 24 horas.</p>`,'Gerar senha',async()=>{
  const result=await api('account-admin',{action:'temporary_password',name});
  dialog.className='';
  dialog.innerHTML=`<div class="modal pairing-code"><h2 id="dialog-title">Senha temporária de ${esc(userName(name))}</h2>
   <p class="pairing-digits temporary-password">${esc(result.password)}</p>
   <p class="panel-copy">Entregue pessoalmente ou por um canal privado. Vale ${result.expires_hours} horas e só para o primeiro acesso.</p>
   <div class="actions">${btn('Copiar','copy-temporary','copy','secondary',`data-id="${esc(result.password)}"`)}${btn('Concluído','device-paired','check','primary')}</div></div>`;
  accountOverview=null;
 });
}
// "Ver como" (12.6): o mapa do que a conta enxerga, montado com as mesmas regras do menu, sem trocar de sessão.
function previewAccount(name){
 const user=data.users.find(entry=>entry.name===name);if(!user)return;
 const profiles=new Map(userProfiles);
 const groups=menus.map(([title,...items])=>[title,items.filter(([id])=>user.pages.includes(id==='cronograma-reforma'?'week':id==='executive'?'curve':id==='completed'?'actions':id))]).filter(([,items])=>items.length);
 const operations=[...user.permissions.map(permission=>rights[permission]),...user.utilities.map(key=>userUtilities[key])].filter(Boolean);
 const home=({encarregado:'Frotas',planejador:'Planejamento',administrador:'Central de Administração',gestor:'Resumo Geral',tv:'Resumo Geral'})[user.role]||'Resumo Geral';
 dialog.className='';
 dialog.innerHTML=`<div class="modal account-preview"><h2 id="dialog-title">O que ${esc(userName(name))} acessa</h2>
  <p class="panel-copy">${esc(profiles.get(user.role)||user.role)} · ${esc(scopeLabel(user.scope).replace(/<[^>]*>/g,''))} · abre em <strong>${esc(home)}</strong>${user.active?'':' · <strong>conta desativada</strong>'}</p>
  <div class="account-preview-grid">${groups.map(([title,items])=>`<section><h3>${esc(title)}</h3><ul>${items.map(([,label,i])=>`<li>${icon(i)}<span>${esc(label)}</span></li>`).join('')}</ul></section>`).join('')||'<p class="empty">Nenhuma tela liberada.</p>'}</div>
  <h3>Pode fazer</h3><p>${esc(operations.join(' · ')||'Somente consulta')}</p>
  ${effectivePermissionsHtml(user.effective_operations||[])}
  <p class="panel-copy">${['gestor','tv'].includes(user.role)?'Vê a baseline aprovada sem os nomes dos executantes.':'Vê a baseline aprovada com os executantes.'}</p>
  <div class="actions">${btn('Fechar','device-paired','check','primary')}</div></div>`;
 dialog.showModal();
}
async function fleetQrLabels(list){
 const fleets=[...new Set(String(list||'').split('\n').filter(Boolean))];
 if(!fleets.length){note('Nenhuma frota na lista atual.');return;}
 const names=new Map(equipmentCatalog().map(row=>[row.fleet,row.equipment]));
 const sheet=window.open('','_blank');
 if(!sheet){note('Permita a abertura de janelas para imprimir as etiquetas.');return;}
 sheet.document.write('<!doctype html><title>Gerando etiquetas…</title><p style="font:16px sans-serif">Gerando etiquetas…</p>');
 try{
  const {labels}=await api('fleet-qr',{origin:location.origin,fleets});
  const cards=labels.map(label=>`<figure><svg viewBox="0 0 ${label.size} ${label.size}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/><path d="${label.path}" fill="#000"/></svg>
   <figcaption><b>${esc(label.fleet)}</b><span>${esc(names.get(label.fleet)||'')}</span><small>Aponte a câmera para abrir no PCM</small></figcaption></figure>`).join('');
  sheet.document.open();
  sheet.document.write(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Etiquetas QR · ${esc(projectName)}</title><style>
   @page{size:A4;margin:10mm}body{margin:0;font-family:"Segoe UI",system-ui,sans-serif;color:#111}
   header{display:flex;justify-content:space-between;align-items:center;margin:0 0 6mm}header button{font:inherit;padding:6px 14px}
   main{display:grid;grid-template-columns:repeat(3,1fr);gap:6mm}figure{margin:0;border:1px dashed #999;border-radius:3mm;padding:4mm;display:grid;grid-template-columns:30mm 1fr;gap:3mm;align-items:center;break-inside:avoid}
   svg{width:30mm;height:30mm}figcaption{display:grid;gap:1mm}b{font-size:16pt}span{font-size:9pt}small{font-size:7pt;color:#555}
   @media print{header{display:none}}</style></head><body><header><strong>${labels.length} etiquetas · ${esc(location.origin)}</strong><span>Ctrl+P para imprimir</span></header><main>${cards}</main></body></html>`);
  sheet.document.close();
  sheet.focus();setTimeout(()=>{try{sheet.print();}catch{}},400);
 }catch(error){sheet.close();note(error.message);}
}
function myRecoveryCodes(){
 confirmBox('Meus códigos de recuperação','<p>Gerar 10 códigos novos? Os anteriores deixam de valer.</p><p class="panel-copy">Cada código permite redefinir a sua senha uma vez, na tela de entrada, se você a esquecer.</p>','Gerar códigos',async()=>{
  const {codes}=await api('my-recovery-codes',{});
  dialog.className='';
  dialog.innerHTML=`<div class="modal pairing-code"><h2 id="dialog-title">Códigos de recuperação</h2>
   <p class="panel-copy">Mostrados só agora. Imprima ou guarde num cofre de senhas.</p>
   <ol class="recovery-codes">${codes.map(code=>`<li><code>${esc(code)}</code></li>`).join('')}</ol>
   <div class="actions">${btn('Copiar todos','copy-temporary','copy','secondary',`data-id="${esc(codes.join('\n'))}"`)}${btn('Concluído','device-paired','check','primary')}</div></div>`;
 });
}
function usersPanel(){
 const profiles=new Map(userProfiles);
 const items=data.users.map(user=>[`<strong>${esc(userName(user.name))}</strong>${user.display?`<small class="user-login">Login ${esc(user.name)}</small>`:''}`,esc(profiles.get(user.role)||user.role),
  `<details class="account-pages-summary"><summary>${user.pages.length} ${user.pages.length===1?'tela':'telas'}</summary>
   <small>${esc(user.pages.map(page=>pageLabels.get(page)).join(' · '))}</small></details>`,
  esc([...user.permissions.map(permission=>rights[permission]),...user.utilities.map(key=>userUtilities[key])].filter(Boolean).join(', ')||'Consulta'),
  scopeLabel(user.scope),
  `<span class="account-last" data-account-cell="${esc(user.name)}">…</span>`,
  chip(user.active?'Ativo':'Desativado',user.active?'green':'muted'),
  user.name===data.user?`<div class="row-actions"><span class="chip muted">Sessão atual</span>${rowMenu([btn('Editar meu nome','profile','edit'),btn('Códigos de recuperação','my-recovery-codes','key')])}</div>`:`<div class="row-actions">${btn('Editar','user','edit','secondary',`data-id="${esc(user.name)}"`)}
   ${rowMenu([btn('Ver o que esta conta acessa','user-preview','eye','',`data-id="${esc(user.name)}"`),user.active?btn('Gerar senha temporária','user-temporary','key','',`data-id="${esc(user.name)}"`):'',
    btn(user.active?'Desativar acesso':'Reativar acesso','user-status',user.active?'clear':'restore',user.active?'danger-item':'',`data-id="${esc(user.name)}"`)])}</div>`]);
 return panel('Usuários e permissões',`<p class="account-alerts" id="account-alerts" role="note" hidden></p>`+table(['Usuário','Perfil','Telas','Utilidades e operações','Frotas','Último acesso','Situação','Ações'],items),
  btn('Cadastrar usuário','user','plus','primary'));
}
function editUserStatus(name){
 const user=data.users.find(entry=>entry.name===name);
 if(!user||user.name===data.user)return;
 const active=!user.active, action=active?'Reativar':'Desativar';
 confirmBox(action+' usuário',`<p>${action} o acesso de <strong>${esc(user.name)}</strong>?</p>`,action,async()=>{
  await api('user-status',{name,active});
  dialog.close();await load();note(active?'Usuário reativado.':'Usuário desativado.');
 });
}
function changeOwnPassword(){
 modal('Alterar minha senha','<div class="fields">'+
  passwordField('account-current-password','current_password','Senha atual','current-password')+
  passwordField('account-new-password','new_password','Nova senha (12+ caracteres)','new-password')+
  passwordField('account-repeat-password','repeat_password','Repita a nova senha','new-password')+
  '</div>','Alterar senha',async({current_password,new_password,repeat_password})=>{
   if(!matchingPasswords(dialog.querySelector('form'),new_password,repeat_password))return;
   await api('password',{current_password,new_password});
   await showCommitted({close:()=>dialog.close(),refresh:load,notify:note,message:'Senha alterada.'});
  });
}
function editOwnName(){
 modal('Meu nome de exibição','<div class="fields">'+
  input('Nome de exibição','display',data.user_names?.[data.user]||'','text','maxlength="80" autocomplete="name"',
   'Aparece no topo e nos registros que você fizer. Deixe vazio para usar o login ('+esc(data.user)+').')+'</div>',
  'Salvar nome',async({display})=>{
   await api('profile',{display});
   dialog.close();await load();note('Nome salvo.');
  });
}
function editUser(name){
 const entry=data.users.find(u=>u.name===name);
 const role=entry?.role||'gestor', profile=data.access_profiles[role];
 const check=(name,id,label,chosen)=>`<label class="check"><input name="${name}" type="checkbox" value="${id}"
  ${chosen.includes(id)?'checked':''}>${esc(label)}</label>`;
 const screens=menus.map(([label,...items])=>`<div class="account-page-group"><h3>${label}</h3>
  ${items.map(([id,title])=>check('screen',id,title,entry?.pages||profile.defaults)).join('')}</div>`).join('');
 const fields=`<div class="fields">${input('Usuário (login)','name',entry?.name,'text','required maxlength="80"'+(entry?' readonly':''),entry?'O login não muda depois de criado.':'É o que a pessoa digita para entrar.')}${input('Nome de exibição','display',entry?.display||'','text','maxlength="80" autocomplete="off"','Opcional. Aparece no topo e nos registros no lugar do login.')}${select('Perfil','role',userProfiles,role)}${input(entry?'Nova senha (opcional)':'Senha inicial','password','','password',(entry?'':'required ')+'minlength="12" maxlength="256" autocomplete="new-password"','Mínimo de 12 caracteres.')}${input('Repita a senha','repeat_password','','password','minlength="12" maxlength="256" autocomplete="new-password"')}</div>
  <label class="check account-temporary"><input type="checkbox" name="temporary" value="1" checked>Exigir troca da senha no primeiro acesso (recomendado: só a pessoa conhece a senha final)</label>
  <fieldset><legend>Telas permitidas</legend><div class="account-pages">${screens}</div></fieldset>
  <fieldset><legend>Utilidades e operações</legend><div class="account-utilities">
   ${Object.entries(userUtilities).map(([id,label])=>check('utility',id,label,entry?.utilities||profile.utilities)).join('')}
   ${Object.entries(rights).map(([id,label])=>check('permission',id,label,entry?.permissions||profile.permissions)).join('')}
  </div><p class="panel-copy">As delegações específicas começam desativadas. As permissões amplas existentes podem conceder essas mesmas operações por herança; confira o resultado abaixo antes de salvar. Perfil, telas e frotas permitidas continuam obrigatórios.</p><div data-effective-permissions></div></fieldset>
  ${scopeFieldset(entry)}${entry?'<p class="panel-copy">Salvar encerra as sessões abertas desta conta.</p>':''}`;
 modal(entry?'Editar usuário':'Cadastrar usuário',fields,entry?'Salvar usuário':'Cadastrar usuário',async obj=>{
  const form=dialog.querySelector('form');
  const selected=name=>[...form.querySelectorAll(`[name="${name}"]:checked:not(:disabled)`)].map(field=>field.value);
  const pages=selected('screen');
  if(!pages.length)throw new Error('Selecione pelo menos uma tela disponível para o perfil.');
  const permissions=selected('permission');
  if(permissions.some(grant=>Object.hasOwn(DELEGATED_RIGHTS,grant))&&!permissions.includes('edit'))throw new Error('Para conceder autorizações específicas, habilite também Registrar apontamentos e posições.');
  if((obj.password||obj.repeat_password)&&obj.password!==obj.repeat_password)throw new Error('Confira a repetição da senha.');
  await api('user',{name:obj.name,display:obj.display,role:obj.role,password:obj.password,permissions,
   scope:scopePayload(form),access:{pages,utilities:selected('utility')},temporary:Boolean(obj.password&&obj.temporary)});
  dialog.close();await load();note('Usuário salvo.');
 },'account-modal');
 const form=dialog.querySelector('form');
 const syncPermissions=bindPermissionPreview(form,data.operational_permission_rules||{});
 const sync=()=>{syncScopeForm(form);syncPermissions();};
 form.querySelector('[name="role"]').addEventListener('change',event=>{
  const choice=data.access_profiles[event.target.value];
  for(const [name,values] of [['permission',choice.permissions],['screen',choice.defaults],['utility',choice.utilities]])
   for(const field of form.querySelectorAll(`[name="${name}"]`))field.checked=values.includes(field.value);
  form.querySelector('[name="scope_restricted"]').checked=false;
  sync();
 });
 form.querySelector('[name="scope_restricted"]').addEventListener('change',sync);
 form.querySelector('[data-scope]').addEventListener('change',sync);
 form.querySelector('.scope-search')?.addEventListener('input',event=>{
  const term=event.target.value.trim().toLocaleLowerCase('pt-BR');
  for(const label of form.querySelectorAll('[data-scope-kind="fleets"] .scope-list label'))label.hidden=!!term&&!label.textContent.toLocaleLowerCase('pt-BR').includes(term);
 });
 sync();
}
function boxPeriodFields(period={}){
 return `<fieldset data-box-period class="box-period"><legend>Vigência</legend><div class="fields">
  ${input('Início da vigência','period_start',period.start,'date')}
  ${input('Fim da vigência','period_end',period.end,'date')}
  ${input('Capacidade','period_capacity',period.capacity,'number','required min="1" step="1"')}
  </div>${btn('Remover vigência','remove-box-period','clear','secondary')}</fieldset>`;
}
function editBox(index,zone){
 const c=data.config,revision=data.revision,entries=c.resources.boxes;
 const editing=index!==undefined;
 const aliases=zone?[zone.box,...(data.office_box_aliases?.[zone.box]||[])].map(searchKey):[];
 const groups=zone?unique(equipmentCatalog().map(row=>row.group).filter(group=>aliases.includes(searchKey(group)))):[];
 const proposed=zone&&(groups.length===1?groups[0]:zone.box);
 const seed=zone?{id:entries.some(box=>searchKey(box.id)===searchKey(proposed))?zone.name:proposed,
  name:zone.name,kind:zone.kind,positions:[zone.id]}:{};
 const record=editing?entries[index]:seed;
 if(!record)return;
 const types=unique(['Principal',...entries.map(box=>box.kind),...data.tasks.map(task=>task.resource)]);
 const taken=new Set(entries.filter(box=>box!==record).flatMap(box=>box.positions||[]));
 const positions=plantZones().map(zone=>
  '<label class="check"><input type="checkbox" name="plant_position" value="'+esc(zone.id)+'"'+
  (record.positions?.includes(zone.id)?' checked':'')+(taken.has(zone.id)?' disabled':'')+'> '+esc(zone.name)+'</label>').join('');
 const fields=`<div class="fields">
  ${input('Identificação do box','id',record.id,'text',(editing?'required readonly':'required')+' maxlength="40" autocomplete="off"','Se o box é o do grupo de atendimento, use o nome do grupo.')}
  ${input('Nome do box','name',record.name,'text','maxlength="80" autocomplete="off"','Nome exibido na planta e nos painéis.')}
  ${input('Tipo de recurso','kind',record.kind,'text','required maxlength="80" autocomplete="off" list="box-resource-types"','Principal para boxes de grupo. Outros tipos seguem a etapa.')}
  ${input('Classes compatíveis (separe por vírgulas)','classes',record.classes?.join(', '),'text','autocomplete="off"','Em branco, o box aceita todas as classes.')}
  ${iconPicker('box',{...record,plantIcon:plantZones().find(zone=>zone.id===record.positions?.[0])?.icon})}
  </div>${suggestedValues('box-resource-types',types)}
  <p class="panel-copy">Deixe as classes em branco para aceitar todas. Datas em branco indicam vigência aberta.</p>
  <fieldset><legend>Posições na planta</legend><div class="box-plant-positions">${positions}</div>
  <p class="panel-copy">Vincular uma posição muda sua localização no mapa. A capacidade é definida pelas vigências.</p></fieldset>
  <div id="box-periods">${boxPeriods(record).map(boxPeriodFields).join('')}</div>
  <div class="actions">${btn('Adicionar vigência','add-box-period','plus','secondary')}
  ${editing?btn('Excluir box','config-remove','trash','secondary',`data-id="boxes" data-index="${index}"`):''}</div>`;
 pageDetail(editing?'Editar box · '+esc(boxOption(record)):'Adicionar box',fields,editing?'Salvar box':'Cadastrar box',async fields=>{
  const periods=[...dialog.querySelectorAll('[data-box-period]')].map(row=>({
   start:row.querySelector('[name="period_start"]').value,end:row.querySelector('[name="period_end"]').value,
   capacity:Number(row.querySelector('[name="period_capacity"]').value)
  })).sort((a,b)=>a.start.localeCompare(b.start));
  const update={...record,...periods[0],id:fields.id.trim(),name:fields.name.trim(),kind:fields.kind.trim(),
   office_icon:fields.office_icon,
   classes:unique(fields.classes.split(',').map(value=>value.trim())),
   positions:[...dialog.querySelectorAll('[name=plant_position]:checked')].map(node=>node.value)};
  if(periods.length>1)update.periods=periods;
  else delete update.periods;
  const boxes=editing?entries.map((box,i)=>i===index?update:box):[...entries,update];
  await saveConfig({...c,resources:{...c.resources,boxes}},revision,['boxes']);
  const view=sceneStop?.getView?.();
  if(zone)selectedBox=update.id;
 dialog.close();await load(zone&&view?.box?{...view,box:update.id}:view);
 note((editing?'Box salvo.':'Box cadastrado.')+(data.planning_resources_changed?' Atualize o planejamento para aplicar as mudanças.':''));
 });
 updateBoxPeriodControls();
}
function updateBoxPeriodControls(){
 const rows=[...dialog.querySelectorAll('[data-box-period]')];
 for(const [index,row] of rows.entries()){
  row.querySelector('legend').textContent='Vigência '+(index+1);
  row.querySelector('[data-action="remove-box-period"]').hidden=rows.length===1;
 }
}
function iconPicker(kind,record){
 const fleet=kind==='fleet', automatic=fleet?fleetArt({...record,office_icon:''}):boxArt({...record,office_icon:''});
 const current=officeArt(record.office_icon)||automatic;
 const options=(data.office_icons?.[kind]||[]).map(([id,label])=>[id,label]);
 const picker=`<div class="wide office-appearance-choice">
  ${select(fleet?'Ícone do equipamento':'Ícone do box','office_icon',options,record.office_icon,fleet?'Automático (pela classe)':'Automático')}
  <img class="office-icon-preview" src="${esc(current)}" data-automatic-icon="${esc(automatic)}" alt="Prévia do ícone">
 </div>`;
 if(!fleet)return picker;
 const shape=effectiveModel(record);
 return picker+`<div class="wide office-appearance-choice office-model-choice">
  ${select('Formato 3D','office_model',(data.office_models||[]).map(([id,label])=>[id,label]),record.office_model,'Automático (pela classe)')}
  <span class="shape-preview" data-class="${esc(record.class||'')}" data-equipment="${esc(record.equipment||'')}">${shapeSvg(shape,modelLabel(shape))}</span>
 </div>`;
}
function boxAppearanceButton(box){
 return box&&!box.zone&&canConfigureOffice()?btn('Editar aparência do box','office-box-appearance','edit','secondary',
  `data-id="${esc(box.id)}"`):'';
}
function editOfficeAppearance(kind,id){
 if(!canConfigureOffice())return;
 const fleet=kind==='fleet', revision=data.revision;
 const record=fleet?equipmentCatalog().find(row=>row.fleet===id):data.config.resources.boxes.find(box=>box.id===id);
 if(!record||record.zone)return;
 const title=fleet?'Ícone e formato 3D da frota '+id:'Aparência do box';
 const name=fleet?'<p class="panel-copy">'+esc(record.equipment)+'</p>':
  input('Nome do box','name',boxOption(record),'text','required maxlength="80" autocomplete="off"');
 const plantIcon=fleet?undefined:plantZones().find(zone=>zone.id===record.positions?.[0])?.icon;
 pageDetail(esc(title),`<div class="fields"><div class="wide">${name}</div>${iconPicker(kind,{...record,plantIcon})}</div>`,'Salvar aparência',async fields=>{
  await api('office-appearance',{kind,id,revision,icon:fields.office_icon,name:fields.name,model:fields.office_model});
  const view=sceneStop?.getView?.();
  dialog.close();await load(view);note('Aparência atualizada.');
 });
}
function openPlantBox(position){
 if(!canConfigureOffice()||!canView('settings'))return;
 const zone=plantZones().find(item=>item.id===position);
 if(zone)editBox(undefined,zone);
}
function connectPlantBox(position){
 if(!canConfigureOffice()||!canView('settings'))return;
 const zone=plantZones().find(item=>item.id===position);
 const {config,revision}=data, entries=config.resources.boxes;
 if(!zone||!entries.length||entries.some(box=>box.positions?.includes(position)))return;
 pageDetail('Vincular box · '+esc(zone.name),select('Box cadastrado','box',
  entries.map(box=>[box.id,boxOption(box)]),undefined,'Selecionar box'),'Vincular posição',async ({box:id})=>{
   if(!entries.some(box=>box.id===id))throw new Error('Selecione um box cadastrado.');
   const boxes=entries.map(box=>box.id===id?{...box,positions:[...(box.positions||[]),position]}:box);
   await saveConfig({...config,resources:{...config.resources,boxes}},revision,['boxes']);
   const view=sceneStop?.getView?.();
   selectedBox=id;
   dialog.close();await load(view?.box?{...view,box:id}:view);note('Posição vinculada.');
 });
}
function editConfiguration(section,index){
 const c=data.config,revision=data.revision,baseSections={...data.config_sections};
 const labels=configurationLabels[section];
 if(!can('config')||!labels)return;
 if(section==='boxes')return editBox(index);
 if(section==='calendar'){
  const cal=c.calendar;
  const checks=weekdays.map((label,i)=>`<label class="check"><input name="weekday" type="checkbox" value="${i}" ${cal.weekdays.includes(i)?'checked':''}>${label}</label>`).join('');
  const fields=`<fieldset class="actual-group"><legend>Abertura física</legend>
   <label class="check"><input name="open_24h" type="checkbox" ${cal.open_24h===true?'checked':''} aria-describedby="calendar-open-24h-hint"> Oficina aberta 24 h por dia</label>
   <p id="calendar-open-24h-hint" class="panel-copy">Inclui fins de semana e feriados. Os executantes continuam usando seus turnos e escalas.</p></fieldset>
   <fieldset class="actual-group"><legend>Jornada padrão</legend><p class="panel-copy">Horários para quem usa o turno padrão. Dias e feriados para quem segue o calendário padrão.</p>
    <div role="group" aria-label="Dias padrão" class="actions">${checks}</div>
    <div class="fields">${area('Horários (um período por linha)','shifts',cal.shifts.map(s=>s.join('-')).join('\n'),'Ex.: 07:30-11:30.')}${area('Feriados (um por linha)','holidays',cal.holidays.map(date).join('\n'),'Use DD/MM/AAAA.')}</div></fieldset>
   <details class="config-person-coverage"><summary>Parâmetros de programação</summary><div class="fields">${input('Intervalo da simulação (minutos)','step',cal.step,'number','required min="5" max="120"','Passo do cálculo. 30 é o padrão.')}${input('Deslocamento mínimo entre boxes (min)','box_move_minutes',cal.box_move_minutes||0,'number','required min="0" max="1440"','Tempo para a mesma frota trocar de box.')}</div></details>`;
  return pageDetail('Configurar calendário',fields,'Salvar calendário',async form=>{
   // O servidor aceita DD/MM/AAAA e AAAA-MM-DD e grava datas e turnos no formato padrão.
   const calendar={...cal,
    open_24h:form.open_24h==='on',
    weekdays:[...dialog.querySelectorAll('[name="weekday"]:checked')].map(x=>Number(x.value)),
    shifts:form.shifts,
    holidays:form.holidays.split('\n').map(s=>s.trim()).filter(Boolean),step:Number(form.step),box_move_minutes:Number(form.box_move_minutes)
   };
   await saveConfig({...c,calendar},revision,['calendar'],baseSections);dialog.close();await load();note('Calendário salvo.');
  });
 }
 const specs={
  teams:[['id','Código da equipe'],['name','Nome de exibição'],['origin','Setor de origem'],['capacity','Capacidade nominal','number']],
  people:[['id','Matrícula'],['name','Nome'],['team','Equipe habitual'],['scale','Escala de trabalho (opcional)'],['cycle_start','Início do ciclo','date']],
  absences:[['person','Executante'],['kind','Tipo da ausência']]
 };
 const entries=c.resources[section]||[],editing=index!==undefined,stored=editing?entries[index]:null;
 if(editing&&!stored)return;
 const record=stored||{};
 const description=stored&&(stored.id||personLabel(stored.person,c.resources));
 const columns=section==='absences'?[...specs[section],['start','Primeiro dia da ausência','date'],
  ['end','Último dia da ausência','date']]:specs[section];
 const renderField=([key,label,type='text'])=>{
  const value=record[key];
  if(key==='team')return select(label,key,c.resources.teams.map(row=>[row.id,teamLabel(row.id)]),value,'Selecione');
  if(key==='person')return select(label,key,c.resources.people.map(row=>[row.id,personLabel(row.id,c.resources)]),value,'Selecione');
  const required=['id','kind','capacity'].includes(key)||(section==='absences'&&['start','end'].includes(key));
  const hints={teams:{id:'Código fixo, referenciado por pessoas e planos. Ex.: OFC_CAMINHOES.',name:'Como a equipe aparece nas telas e exportações. Ex.: Veículos Automotivos.',origin:'Setor padrão. Ex.: Mecânica.',capacity:'Pessoas que a equipe pode alocar ao mesmo tempo.'},
   people:{scale:'Ex.: 5x2 são 5 dias de trabalho e 2 de folga. Em branco, valem os dias padrão.',
    cycle_start:'Primeiro dia de trabalho. A escala conta o dia em que o plantão começa.'},
   absences:{kind:'Escolha um tipo da lista ou digite outro.',start:'Primeiro dia fora. Esse dia conta como ausência.',end:'Último dia fora. Esse dia também conta como ausência.'}}[section]?.[key]||'';
  const extra=(required?'required ':'')+(type==='number'?'min="1" step="1"':'')+(['id','origin','name','kind'].includes(key)?' maxlength="80" autocomplete="off"':'')+
   (key==='scale'?' maxlength="5" autocomplete="off" placeholder="5x1" list="work-scales"':'')+(section==='absences'&&key==='kind'?' list="absence-kinds"':'');
  return input(label,key,value,type,extra,hints);
 };
 const scheduleField=([key])=>key==='scale'||key==='cycle_start';
 const fields=columns.filter(column=>!scheduleField(column)).map(renderField).join('');
 const scheduleFields=section==='people'?columns.filter(scheduleField).map(renderField).join(''):'';
 const hint=section==='absences'?'Informe o executante, o tipo e o período. Nesses dias o executante não é programado.':
  section==='teams'?'A capacidade é compartilhada por todas as classes da equipe.':'';
 const suggestions=section==='people'?suggestedValues('work-scales',workScales):
  section==='absences'?suggestedValues('absence-kinds',[...absenceKinds,...(c.resources.absences||[]).map(row=>row.kind)]):'';
 const selectedGroups=teamGroups(record);
 const groupOptions=section==='teams'?unique([
  ...equipmentCatalog().map(row=>row.group),...Object.values(c.class_rules||{}).map(row=>row.group),
  ...c.resources.teams.flatMap(teamGroups),...selectedGroups
 ]):[];
 const groupCoverage=section==='teams'?`<fieldset class="actual-group"><legend>Grupos de atendimento</legend>
  <p class="panel-copy">Os grupos valem para a cobertura padrão. Executantes com classe Principal ou Apoio podem atender essa classe em outro grupo. Sem seleção, valem todos os grupos compatíveis.</p>
  <div class="actions">${groupOptions.map(name=>
   `<label class="check"><input type="checkbox" name="team_group" value="${esc(name)}"${selectedGroups.includes(name)?' checked':''}>${esc(name)}</label>`
  ).join('')}</div></fieldset>`:'';
 const specialties=section!=='absences'?unique((data.specialty_options||[
  ...c.resources.teams.flatMap(team=>team.skills||[]),...(record.skills||[])
 ]).map(specialtyLabel)):[];
 const selectedSpecialties=new Set((record.skills||[]).map(name=>specialtyKey(specialtyLabel(name))));
 const specialtyCoverage=section!=='absences'?`<fieldset class="actual-group"><legend>${section==='teams'?'Especialidades da equipe':'Especialidades individuais'}</legend>
  <p class="panel-copy">${section==='teams'?'Selecione os setores das etapas que a equipe executa. A lista inclui os setores da Árvore de Estruturas de Manutenção.':
   'A especialidade de origem da equipe continua valendo. Marque as outras especialidades da pessoa. Sem seleção, ela segue todas as especialidades da equipe.'}</p>
  ${specialties.length?`<div class="actions">${specialties.map(name=>
   `<label class="check"><input type="checkbox" name="specialty" value="${esc(name)}"${selectedSpecialties.has(specialtyKey(name))?' checked':''}>${esc(name)}</label>`
  ).join('')}</div>`:'<p class="empty">Cadastre o setor de origem na Estrutura de Manutenção.</p>'}
  </fieldset>`:'';
 const classes=section==='absences'?[]:unique([...equipmentCatalog().map(row=>row.class),...Object.keys(data.activity_titles||{}),
  ...Object.keys(c.class_rules||{}),...c.resources.boxes.flatMap(box=>box.classes||[]),...(record.classes||[]),
  ...(record.secondary_classes||[]),...Object.keys(record.class_capacity||{})].filter(Boolean)).sort(natural.compare);
 const coverage=section==='teams'?`<fieldset class="actual-group"><legend>Classes atendidas</legend>
  <p class="panel-copy">Com tudo desmarcado, a equipe atende qualquer classe compatível com seu grupo e suas especialidades.</p>
  ${classes.length?`<div class="actions">${classes.map(name=>`<label class="check"><input type="checkbox" name="team_class" value="${esc(name)}"${record.classes?.includes(name)?' checked':''}>${esc(name)}</label>`).join('')}</div>`:
   '<p class="empty">Cadastre uma classe operacional para restringir o atendimento.</p>'}</fieldset>
   ${classes.length?`<fieldset class="actual-group"><legend>Limites simultâneos por classe</legend>
    <p class="panel-copy">Informe quantas pessoas podem atuar ao mesmo tempo em cada classe. Em branco, vale o limite da equipe.</p>
    <div class="fields">${classes.map((name,i)=>input(esc(name),'class_limit_'+i,record.class_capacity?.[name],'number','min="1" step="1"')).join('')}</div>
    </fieldset>`:''}`:section==='people'?`<fieldset class="actual-group"><legend>Classes atendidas</legend>
    <p class="panel-copy">Principal tem prioridade sobre Apoio entre as opções disponíveis. Uma classe marcada pode ser atendida em outro grupo. Com a lista em branco, vale a cobertura da equipe.</p>
    <div class="fields">${classes.map((name,i)=>select(esc(name),'person_class_'+i,[['primary','Principal'],['secondary','Apoio']],
     record.classes?.includes(name)?'primary':record.secondary_classes?.includes(name)?'secondary':'','—')).join('')}</div>
   </fieldset>`:'';
 const save=async records=>{
  await saveConfig({...c,resources:{...c.resources,[section]:records}},revision,[section],baseSections);
  const changesAvailability=section==='teams'||section==='absences'||section==='people';
  dialog.close();await load();
  note((editing?'Cadastro atualizado.':'Cadastro incluído.')+(changesAvailability?' Recalcule o planejamento para aplicar a disponibilidade.':''));
 };
 const singular=labels[1];
 const title=editing?'Editar '+singular+' · '+esc(description):'Adicionar '+singular;
 const manage=editing?`<div class="actions config-management">${btn('Excluir '+singular,'config-remove','trash','',`data-id="${section}" data-index="${index}"`)}</div>`:'';
 const identity=`<div class="fields config-entry-fields">${fields}</div>`;
 const configuration=section==='people'?identity+personShiftFields(record,c,scheduleFields)+
  `<details class="config-person-coverage"><summary>Cobertura individual</summary>${specialtyCoverage}${coverage}</details>`:
  identity+groupCoverage+specialtyCoverage+coverage;
 pageDetail(title,`${hint?`<p class="panel-copy">${hint}</p>`:''}${configuration}${suggestions}${manage}`,editing?'Salvar '+singular:'Cadastrar '+singular,async form=>{
  if(section==='people'&&!form.team)throw new Error('Selecione uma equipe.');
  if(section==='absences'){
   if(!form.person||!form.kind.trim()||!form.start||!form.end)throw new Error('Informe o executante, o tipo e as datas da ausência.');
   if(form.start>form.end)throw new Error('O último dia da ausência não pode ser anterior ao primeiro.');
  }
  const sharedScale=section==='people'?selectedShiftScale(form.person_shift,c):'';
  if(section==='people'&&(sharedScale||form.scale?.trim())&&!form.cycle_start)throw new Error('Informe o primeiro dia de trabalho do ciclo da escala.');
  const update={...record,...Object.fromEntries(columns.map(([key])=>{
   const value=(form[key]||'').trim();
   return [key,key==='capacity'?Number(value):value];
  }))};
  if(section==='people'){
   const linked=applyPersonShift(record,form.person_shift,c);
   if(sharedScale)update.scale=sharedScale;
   delete update.shift_id;delete update.shifts;
   if(Object.hasOwn(linked,'shift_id'))update.shift_id=linked.shift_id;
   if(linked.shifts)update.shifts=linked.shifts;
  }
  if(section!=='absences')update.skills=[...dialog.querySelectorAll('[name="specialty"]:checked')].map(field=>field.value);
  if(section==='teams'){
   if(!update.skills.length)throw new Error('Selecione ao menos uma especialidade para a equipe.');
   update.group=[...dialog.querySelectorAll('[name="team_group"]:checked')].map(field=>field.value).join('; ');
   const selected=[...dialog.querySelectorAll('[name="team_class"]:checked')].map(field=>field.value);
   if(selected.length||record.classes?.length)update.classes=selected;
   update.class_capacity=Object.fromEntries(classes.flatMap((name,i)=>form['class_limit_'+i]?
    [[name,Number(form['class_limit_'+i])]]:[]));
  }
  if(section==='people'){
   update.classes=classes.filter((_,i)=>form['person_class_'+i]==='primary');
   update.secondary_classes=classes.filter((_,i)=>form['person_class_'+i]==='secondary');
  }
  await save(editing?entries.map((entry,i)=>i===index?update:entry):[...entries,update]);
 });
 if(section==='people')bindPersonShiftFields(dialog,record,c);
}
function removeConfiguration(section,index){
 if(!can('config'))return;
 const c=data.config,revision=data.revision,entries=c.resources[section];
 const record=entries?.[index];
 if(!record)return;
 const label=record.id||personLabel(record.person,c.resources);
 confirmBox('Excluir cadastro','<p>Excluir o registro <strong>'+esc(label)+'</strong>?</p><p>O histórico de alterações guarda o conteúdo anterior.</p>','Excluir registro',async()=>{
  await saveConfig({...c,resources:{...c.resources,[section]:entries.filter((_,i)=>i!==index)}},revision,[section]);
  dialog.close();await load();
  note('Cadastro excluído.'+(section==='absences'?' Recalcule o planejamento para aplicar a disponibilidade.':''));
 });
}
async function approve(id){
 const impact=await api('approve',{action:'review',id});
 const {baseline,owner,start,end,added,changed,removed,scheduled,outside}=impact;
 const protectedIds=[...new Set([...impact.protected_removed,...impact.protected_changed])];
 const showIds=ids=>esc(ids.slice(0,20).join(', '))+(ids.length>20?' e mais '+(ids.length-20):'');
 const notes=`<p>Cenário de <strong>${esc(owner)}</strong> · ${date(start)} a ${date(end)}.</p>
  <p class="panel-copy">${baseline?'Planejamento vigente v. '+baseline:'Sem planejamento aprovado'} · ${fmt(scheduled,0)} atividades programadas</p>
  <p>${fmt(added,0)} adicionadas · ${fmt(changed,0)} alteradas · ${fmt(removed.length,0)} retiradas.</p>
  ${outside?`<p><strong>${fmt(outside,0)} atividades terminam após o prazo da etapa.</strong></p>`:''}
  ${removed.length?`<p>Retiradas do plano vigente · ${showIds(removed)}.</p>`:''}
  ${protectedIds.length?`<p class="notice">Etapas com execução registrada exigem revisão do escopo · ${showIds(protectedIds)}.</p>`:''}`;
 const conflicts=impact.reservation_conflicts||[];
 const reservations='<p>Etapas do plano vigente com execução registrada: '+fmt(impact.execution_count,0)+'. Conflitos em reservas de corretivas e preventivas: '+fmt(conflicts.length,0)+'.</p>'+conflicts.map(c=>'<p class="notice">'+esc([c.fleet,c.name,c.start,c.reason].join(' · '))+'</p>').join('');
 const preview=impact.changes.length?`<p class="panel-copy">Até 40 atividades adicionadas ou alteradas.</p>${planTable(impact.changes)}`:'';
 const consent=removed.length&&!protectedIds.length?'<label><input type="checkbox" name="allow_removals" value="yes" required> Confirmo a retirada das atividades indicadas do plano vigente.</label>':'';
 const strategy=impact.prioritize_box_release?'<p>O cenário prioriza a liberação de boxes e a conclusão de frotas na Borracharia.</p>':'';
 modal('Aprovar novo planejamento',notes+reservations+strategy+planningGroupComparison(impact.group_comparison)+preview+consent,protectedIds.length||conflicts.length||impact.routine_preview_only?'':'Aprovar planejamento',async obj=>{
  const saved=await api('approve',{id:impact.id,baseline,confirmed:true,allow_removals:obj.allow_removals==='yes'});
  if(simulation.id===impact.id)simulation={};
  delete filters('planning').sequence;
  delete filters('week').week;
  const origin=location.hash;
  await showCommitted({close:()=>dialog.close(),refresh:async()=>{
   await load();
   if(location.hash===origin)go('plano-aprovado');
  },notify:note,message:saved?.id?'Planejamento aprovado · versão '+saved.id+'.':'Planejamento aprovado.'});
 });
}
async function generateScenario(request,inputs,replace){
 const current=await api('simulation',{...request,replace});
 simulation=current;
 const planningFilters=filters('planning');
 Object.assign(planningFilters,inputs);
 planningFilters.workspaceStep='scenario';
 delete planningFilters.sequence;
 delete planningFilters.simWeek;
 resetScenarioSummary();
 dialog.close();render();poll();
}
function requestScenario(request,options){
 const previous=simulation.id;
 if(!previous)return generateScenario(request,options);
 confirmBox('Substituir cenário','<p>O novo cálculo substituirá o cenário salvo.</p>','Gerar novo cenário',
  ()=>generateScenario(request,options,previous));
}
function recalculatePlanningSequence(){
 if(page()!=='planning'||!can('plan')||!data.baseline)return;
 const {order,weeks,changed,approvedWindows}=planningSequence();
 if(!canRecalculatePlanning(changed))return;
 const boxPriority=currentBoxPriority();
 const planMode=currentPlanMode();
 return requestScenario({action:'resequence',baseline:data.baseline.id,revision:data.revision,
  fleet_sequence:order,fleet_weeks:Object.fromEntries(Object.entries(weeks).filter(([fleet])=>approvedWindows.has(fleet))),
  allow_late:planMode==='extend',prioritize_box_release:boxPriority==='release'},{planMode,boxPriority});
}
function resetScenarioSummary(){
 const summary=filters('summary');
 summary.summarySource='simulation';
}
function poll(){
 clearTimeout(jobTimer);
 if(!['running','cancelling'].includes(simulation.state))return;
 jobTimer=setTimeout(async()=>{
  try{
   const previous=simulation;
   const status=await api('simulation',{action:'status'});
   if(simulation.id!==previous.id||simulation.state!==previous.state)return;
   simulation=status;
   if(['planning','resources','summary'].includes(page())){
    if(previous.id!==status.id||previous.state!==status.state)render();
    else{
     const bar=document.querySelector('[data-simulation-progress]');
     const label=document.querySelector('[data-simulation-progress-label]');
     if(bar)bar.value=simulation.progress||0;
     if(label&&label.textContent!==simulationProgressLabel())label.textContent=simulationProgressLabel();
    }
   }
   poll();
  }
  catch(e){note(e.message);poll();}
 },450);
}
function plantScreen(){
 const iconUrl=id=>officeArt(id)||'';
 return plantEditorHtml({plant:data.plant,defaultPlant:data.plant_default,options:data.plant_options,
  boxes:data.config.resources.boxes.map(box=>({id:box.id,name:boxOption(box),positions:box.positions||[],kind:box.kind||'',
   icon:iconUrl(box.office_icon)})),icons:data.office_icons?.box||[],revision:data.revision,base:data.plant_base,esc,icon,btn,panel,
  canEdit:can('config')&&canView('plant'),theme,palette:officePalette(),status:data.layout?.colors,
  save:payload=>api('plant',payload),reload:()=>load()});
}
function layoutScreen(){
 const canEdit=isAdmin()&&can('config');
 const tvConnections=canEdit?`<details class="tv-layout-options" id="pcm-tv-status">
  <summary>TVs conectadas</summary>
  <div class="tv-layout-options-body">
   <div class="actions">${btn('Consultar TVs','tv-admin-list','restore','secondary')}</div>
   <div id="pcm-tv-devices" aria-live="polite"></div>
  </div>
 </details>`:'';
 return layoutPage({layout:layoutDraft||effectiveLayout(),draft:Boolean(layoutDraft),editStatus:layoutStatus,conflict:layoutConflict,esc,icon,btn,canEdit,tvConnections});
}
async function loadTvDevices(){
 const host=document.querySelector('#pcm-tv-devices');if(!host)return;
 const button=document.querySelector('[data-action="tv-admin-list"]');
 if(button?.disabled)return;
 if(button)button.disabled=true;
 host.setAttribute('aria-busy','true');
 host.innerHTML='<p class="empty" role="status">Consultando TVs…</p>';
 try{
  const result=await api('tv-status');if(!host.isConnected)return;
  host.innerHTML=result.devices.length?table(['Dispositivo','Conta / perfil','Tela','Último sinal','Situação','Ação'],result.devices.map(r=>[esc(r.id.slice(0,8)),esc(r.user+' / '+r.role),esc(TV_SECTIONS[r.section]?.title||r.section),esc(dateTime(r.stamp)),r.online?(r.healthy?chip('Conectada','green'):chip('Dados com erro','amber')):chip('Sem sinal','red'),r.online?btn(r.pending?'Solicitar novamente':'Atualizar dados','tv-admin-refresh','restore','secondary',`data-id="${esc(r.id)}"`):'—'])):'<p class="empty">Nenhuma TV enviou sinal nesta instância.</p>';
 }catch(error){host.innerHTML=`<p class="notice" role="alert">${esc(error.message)} Use Consultar TVs para tentar novamente.</p>`;}
 finally{host.removeAttribute('aria-busy');if(button)button.disabled=false;}
}
let tvHeartbeatBusy=false,tvAck='',tvTab='';
function tvTabId(){if(!tvTab){tvTab=Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('');}return tvTab;}
async function heartbeatTv(){
 if(!tvMode||tvPreview||!data||tvHeartbeatBusy)return;tvHeartbeatBusy=true;const mode=tvMode;
 try{const value=await api('tv-heartbeat',{tab:tvTabId(),section:mode.section||'',ack:tvAck,healthy:!syncState?.error},AbortSignal.timeout(8000));
  if(tvMode===mode&&value.command&&value.command!==tvAck&&!syncPending){await load(sceneStop?.getView());tvAck=value.command;}
 }catch(error){console.debug('Sinal da TV indisponível',error.message);}finally{tvHeartbeatBusy=false;}
}
setInterval(()=>{void heartbeatTv();},15000);
function layoutPreview(form,event){
 const field=event?.target;
 for(const group of form.querySelectorAll('.tv-screen-group')){const checks=[...group.querySelectorAll('input[type=checkbox]')];group.querySelector('[data-tv-group-count]').textContent=checks.filter(c=>c.checked).length+'/'+checks.length+' selecionadas';}
 // Mexer na cor desliga o "Automático" daquela cor.
 if(field?.name?.startsWith('color_')){const auto=form.elements.namedItem('auto_'+field.name.slice(6));if(auto)auto.checked=false;}
 setLayoutDraft(layoutFromForm(form,effectiveLayout(),{validate:false}));
 for(const output of form.querySelectorAll('output[data-for]')){
  const control=form.elements.namedItem(output.dataset.for);
  output.textContent=control.value+(control.dataset.unit||'');
 }
}
function setLayoutStatus(message){
 layoutStatus=message;
 const status=document.getElementById('layout-status');if(status)status.textContent=message;
}
function setLayoutDraft(next){
 layoutEditBase??={revision:data.revision,base:data.layout_base};
 layoutDraft=next;
 applyLayout(next);
 if(!layoutConflict&&!layoutSaving)setLayoutStatus('Alterações ainda não salvas.');
 const save=document.querySelector('[data-action="layout-save"]');if(save)save.disabled=layoutConflict||layoutSaving;
 const discard=document.querySelector('[data-action="layout-discard"]');if(discard)discard.disabled=layoutSaving;
}
async function saveLayout(){
 const form=document.querySelector('#layout-form');
 if(!form||!layoutDraft||layoutConflict||layoutSaving||!form.reportValidity())return;
 const draft=layoutDraft,user=data.user;
 const button=form.querySelector('[data-action="layout-save"]');
 const discard=form.querySelector('[data-action="layout-discard"]');
 try{
  const next=layoutFromForm(form,effectiveLayout());
  layoutSaving=true;button.disabled=true;discard.disabled=true;setLayoutStatus('Salvando o layout…');
  const result=await api('layout',{layout:next,...layoutEditBase});
  if(data?.user!==user)return;
  if(layoutDraft===draft)resetLayoutEdit();
  else{layoutEditBase={revision:data.revision,base:result.base};layoutSaving=false;}
  setLayoutStatus(layoutDraft?'Layout salvo. Há novas alterações em edição.':'Layout salvo para todos os usuários.');
  try{await load();}
  catch{setLayoutStatus('Layout salvo. Atualize os dados para consultar a versão mais recente.');}
 }catch(error){
  if(data?.user!==user)return;
  layoutConflict=error.status===409;
  if(layoutConflict)discard.querySelector('span').textContent='Carregar versão atual';
  setLayoutStatus(error.message);
 }finally{
  layoutSaving=false;
  const save=document.querySelector('[data-action="layout-save"]');if(save)save.disabled=!layoutDraft||layoutConflict;
  const discard=document.querySelector('[data-action="layout-discard"]');if(discard)discard.disabled=!layoutDraft;
 }
}
async function discardLayout(){
 if(!layoutDraft||layoutSaving||!confirm('Descartar as alterações ainda não salvas do layout?'))return;
 if(layoutConflict){
  try{await load();}
  catch(error){setLayoutStatus(error.message);return;}
 }
 resetLayoutEdit();setLayoutStatus('Alterações descartadas.');render();
}
const liveFilterForms=new Set(['filters','history-filters','completed-filters','executive-filters']);
let filterTimer;
async function updateFilters(form,field){
 clearTimeout(filterTimer);
 if(!form.isConnected)return;
 const values=Object.fromEntries(new FormData(form));
 const notice=form.querySelector('.notice');
 if(!form.checkValidity()){
  notice.textContent='Preencha as datas do recorte.';return;
 }
 const completedRange=form.id==='completed-filters';
 if(completedRange){
  if(values.period!=='custom'){delete values.from;delete values.to;}
  else if(!Object.hasOwn(values,'from')){
   const previous=filters('completed');
   values.from=previous.from??add(data.today,-29);
   values.to=previous.to??data.today;
  }
 }
 const historyRange=form.id==='history-filters';
 if(values.from&&values.to&&(values.to<values.from||!completedRange&&!historyRange&&days(values.from,values.to)>739)){
  notice.textContent=completedRange||historyRange?'A data final deve ser igual ou posterior à inicial.':'Selecione um período válido de até 740 dias.';
  return;
 }
 if(historyRange){
  notice.textContent='';historyQuery=values;historyTokens=[0];return renderHistory();
 }
 const focus=field===document.activeElement;
 const selection=focus&&field.type==='search'?[field.selectionStart,field.selectionEnd]:null;
 const scroll=window.scrollY;
 Object.assign(filters(),values);
 if(completedRange){delete filters().groupLimits;delete filters().listLimit;}
 if(page()==='actions'){actionFleet=null;fleetLimit=24;}
 render(sceneStop?.getView());
 window.scrollTo(0,scroll);
 if(focus&&document.activeElement===document.body){
  const replacement=document.getElementById(form.id)?.elements.namedItem(field.name);
  replacement?.focus({preventScroll:true});
  if(selection)replacement?.setSelectionRange(...selection);
 }
}
root.addEventListener('input',event=>{
 const field=event.target;
 if(field.type!=='search'||!liveFilterForms.has(field.form?.id))return;
 const form=field.form;
 clearTimeout(filterTimer);
 filterTimer=setTimeout(()=>void updateFilters(form,field),180);
});
async function commitAdminForm(form,save,message){
 const button=form.querySelector('button.primary');
 if(!button||button.disabled)return;
 const status=form.querySelector('.notice');
 button.disabled=true;status.textContent='Salvando…';
 try{
  await save();
  editedForms.delete(form);paintUnsaved();status.textContent=message;
  await showCommitted({message,refresh:load,notify:note});
 }finally{button.disabled=false;}
}
async function saveDisplayOptions(form){
 const content=displayOptionsPayload(form),fields=form.querySelector('[data-display-fields]');
 const submit=form.querySelector('button[type="submit"]');
 if(submit.disabled||fields.disabled)return;
 fields.disabled=true;
 try{
  await commitAdminForm(form,()=>api('layout',{layout:{...data.layout,...content},
   base:form.dataset.base||undefined,revision:Number(form.dataset.revision)}),'Exibição salva para todos os perfis configurados.');
 }catch(error){
  if(error.status===409){
   form.dataset.displayConflict='true';submit.disabled=true;
   form.querySelector('[data-action="display-options-refresh"]').hidden=false;
  }
  throw error;
 }finally{fields.disabled=false;}
}
root.addEventListener('submit',async event=>{
 const form=event.target;event.preventDefault();
 const obj=Object.fromEntries(new FormData(form));
 try{
  if(form.id==='login'){await enter(obj);return;}
  if(form.id==='recover-form'){await recoverAccess(form,obj);return;}
  if(form.id==='pair-form'){await pairDevice(form,obj);return;}
  if(form.id==='force-password'){await forcedChange(form,obj);return;}
  if(form.id==='display-options-form'){await saveDisplayOptions(form);return;}
  if(liveFilterForms.has(form.id)){await updateFilters(form,document.activeElement);return;}
  if(form.id==='config-package-form'){form.querySelector('.notice').textContent='';await reviewConfigPackage(form);return;}
  if(form.id==='excel-preview'){await analyseExcel(form,obj.workbook);return;}
  if(form.id==='catalog-retirement'){
   form.querySelector('.notice').textContent='';
   await reviewCatalogReset(chosenCatalogParts(form));return;
  }
  if(form.id==='data-maintenance-form'){
   form.querySelector('.notice').textContent='';
   await reviewDataMaintenance(form);return;
  }
  if(form.id==='cost-upload'){await analyseCosts(form,obj.workbook,event.submitter?.value==='saved_link');return;}
  if(form.id==='cost-plan-form'){await saveCostPlan(form);return;}
  if(form.id==='simulation'){
   const notice=form.querySelector('.notice');
   notice.textContent='';
   try{await requestScenario(simulationInput(form),obj);}
   catch(error){
    const options=form.closest('[data-planning-simulation-settings]');
    if(options)options.open=true;
    notice.textContent=error.message;
   }
   return;
  }
  if(form.id==='operational-policy-form'){
   const operational_policy={first_entry:obj.first_entry==='on',combined_entry:obj.combined_entry==='on',reservation_minutes:Number(obj.reservation_minutes)};
   await commitAdminForm(form,()=>api('config',{revision:data.revision,operational_policy}),'Política operacional salva.');return;
  }
  if(form.id==='impediment-catalog-form'){
   if(event.submitter?.name==='add_cause'){
    form.querySelector('[data-cause-rows]').insertAdjacentHTML('beforeend',impedimentCauseRow());
    form.querySelector('[data-impediment-cause]:last-child [name=cause_label]').focus();return;
   }
   if(!form.reportValidity())return;
   await api('config',{revision:data.revision,impediment_causes:collectImpedimentCauses(form)});await load();note('Catálogo de causas salvo.');return;
  }
  if(form.id==='identity'){
   const identity={...data.config,...obj,attention:Number(obj.attention)};
   const base=form.dataset.base?{identity:form.dataset.base}:undefined;
   await commitAdminForm(form,()=>saveConfig(identity,Number(form.dataset.revision),['identity'],base),'Identidade da safra salva.');
  }
 }catch(e){const notice=form.querySelector('.notice');if(notice)notice.textContent=e.message;else note(e.message);}
});
window.visualViewport?.addEventListener('resize',fitPointingViewport);
window.visualViewport?.addEventListener('scroll',fitPointingViewport);
dialog.addEventListener('cancel',event=>{
 if(dialog.querySelector('.actual-compact-editor[aria-busy="true"]'))event.preventDefault();
});
dialog.addEventListener('submit',async e=>{
 e.preventDefault();
 e.stopPropagation();
 const form=e.target, pointing=form.matches('.actual-compact-editor');
 const button=pointing?form.querySelector('.actual-compact-footer [type="submit"]'):form.querySelector('button[type="submit"],button:not([type])');
 if(pointing&&form.getAttribute('aria-busy')==='true')return;
 if(button)button.disabled=true;
 const status=pointing?form.querySelector('.actual-compact-status'):null;
 const values=Object.fromEntries(new FormData(form));
 const locked=status?[...form.querySelectorAll('[name="pointing_action"],[data-action="close"]')].filter(control=>!control.disabled):[];
 if(status){form.setAttribute('aria-busy','true');status.textContent='Registrando…';form.querySelector('.notice').textContent='';locked.forEach(control=>{control.disabled=true;});}
 try{await modalAction?.(values);}
 catch(err){const message=form.querySelector('.notice');if(form.isConnected&&message){message.textContent=err.message;if(pointing)message.focus();}}
 finally{if(button)button.disabled=false;if(status){form.removeAttribute('aria-busy');status.textContent='';locked.forEach(control=>{control.disabled=false;});}}
});
dialog.addEventListener('input',event=>{changeActualProgress(event.target);actualFieldChanged(event.target,'input');});
dialog.addEventListener('change',event=>{
 const field=event.target;
 if(field.matches?.('[data-block-toggle]'))syncBlockToggle(field.form,'change');
 actualFieldChanged(field,'change');
 if(!['office_icon','office_model','class','equipment'].includes(field.name))return;
 if(field.name==='office_icon'){
  const preview=field.closest('.office-appearance-choice')?.querySelector('.office-icon-preview');
  if(preview)preview.src=officeArt(field.value)||preview.dataset.automaticIcon;
 }
 const form=field.form, shape=form?.querySelector('.office-model-choice .shape-preview');
 if(!shape)return;
 const row={class:form.elements.class?.value??shape.dataset.class,equipment:form.elements.equipment?.value??shape.dataset.equipment};
 const kind=effectiveModel(row,{office_icon:form.elements.office_icon?.value,office_model:form.elements.office_model?.value});
 shape.innerHTML=shapeSvg(kind,modelLabel(kind));
});
dialog.addEventListener('close',()=>{
 if(dialog.open)return;
 const trigger=detailTrigger;
 detailTrigger=null;
 drawerFleet=null;
 if(dialog.classList.contains('detail-drawer'))trigger?.focus({preventScroll:true});
});
dialog.addEventListener('click',event=>{
 if(event.target===dialog&&dialog.classList.contains('detail-drawer')&&!modalAction&&
   event.clientX<dialog.getBoundingClientRect().left)dialog.close();
});
document.addEventListener('keydown',e=>{
 // Áreas do mapa 2D são botões SVG: Enter e Espaço fazem o mesmo que o clique.
 const zone=e.target.closest?.('.pz[data-action]');
 if(zone&&(e.key==='Enter'||e.key===' ')){e.preventDefault();zone.dispatchEvent(new MouseEvent('click',{bubbles:true}));}
});
document.addEventListener('click',async e=>{
 if(tvMode){
  const options=root.querySelector('.tv-options');
  if(e.target.closest('[data-tv-options-toggle]')){
   if(options?.open){e.preventDefault();closeTvOptions(true);}
   else tvHold();
  }
  else if(options?.open&&!options.contains(e.target))closeTvOptions();
 }
 if(mobile&&e.target.closest('.sidebar .side-pages a')){
  mobile=false;
  root.querySelector('.sidebar')?.classList.remove('open');
  root.querySelector('[data-action="menu"]')?.setAttribute('aria-expanded','false');
 }
 const target=e.target.closest('[data-action]');if(!target)return;
 const action=target.dataset.action,id=target.dataset.id;
 if(tvMode&&!action.startsWith('tv-')&&!(action==='close'&&dialog.open&&dialog.contains(target)))return;
 try{
  if(action.startsWith('go-')){go(action.slice(3));return;}
  const steps={
   'tv-start':()=>{
    const playlist=tvPlaylist();
    if(!playlist.length)return;
    if(dialog.open)dialog.close();
    const preferences=tvPrefs();
    tvMode={preferences,playing:preferences.autoplay,nextAt:Date.now()+(preferences.durations[playlist[0]]||15)*1000,holdUntil:0,expanded:false,fresh:true,entering:true};
    syncDue=Date.now()+refreshMs();
    const first=playlist[0];
    tvFilter={};relTvFilter=defaultReliabilityTvFilters();
    showTvPage(first,'tv-next');void heartbeatTv();
   },
   'tv-next':()=>{tvHold();tvAdvance(1,'tv-next');},
   'tv-prev':()=>{tvHold();tvAdvance(-1,'tv-prev');},
   'tv-plant-queue-toggle':()=>togglePlantQueue(target),
   'tv-slide':()=>{
    const frame=tvFrames.find(item=>item.page===target.dataset.tvPage);
    closeTvOptions(true);
    if(frame){tvHold();restartTvTimer(frame);tvDeck()?.scrollTo({top:frame.top,behavior:reduceMotion.matches?'instant':'smooth'});}
   },
   'tv-pause':()=>toggleTvRotation(target),
   'tv-filters':openTvFilters,
   'tv-filters-clear':clearTvFilters,
   'capacity-calculate':()=>{const el=target.closest('#pcm-capacity-sim');const read=k=>{const v=el.querySelector('[name=cap_'+k+']');return v.value===''?NaN:Number(v.value);};const result=theoreticalCapacity(read('people'),read('hours'),read('effort'),read('demand'));el.querySelector('#pcm-capacity-result').textContent=result?fmt(result.daily,2)+' HH/dia · '+fmt(result.days,0)+' dias úteis teóricos':'Confira os valores informados.';},
   'tv-fullscreen':tvFullscreen,
   'tv-exit':exitTv,
   'tv-preview':()=>{
    const form=document.querySelector('#layout-form');
    let draft;try{draft=form?layoutFromForm(form,effectiveLayout()):effectiveLayout();}catch(error){note(error.message);return;}
    tvPreview={role:id||'',tv:draft.tv,layout:draft};
    if(!tvPlaylist().length){tvPreview=null;note('Nenhuma tela desta programação está liberada para a sua conta.');return;}
    steps['tv-start']();
    note('Pré-visualização do Modo TV'+(id?' · perfil '+id:' · padrão global')+'. Use Sair do modo TV para voltar ao Layout.');
   },
   'tv-occupancy-toggle':()=>{if(occupancyExpanded.has('all'))occupancyExpanded.delete('all');else occupancyExpanded.add('all');tvHold();render();},
   'tv-queue-more':()=>{queueExpandedBoxes.add(String(id));render();},
   'tv-queue-less':()=>{queueExpandedBoxes.delete(String(id));render();},
   'tv-stay-more':()=>{stayExpandedBoxes.add(String(id));render();},
   'tv-stay-less':()=>{stayExpandedBoxes.delete(String(id));render();},
   'global-search':globalSearch,
   'physical-scope':()=>{filters().physicalScope=id==='operational'?'operational':'approved';renderPhysical(document.querySelector('#content'));},
   'cost-curve-scope':()=>changeCostCurveScope(id),
   'cost-overview-more':()=>{(filters().costOverviewExpanded??={})[id]=toggleCostOverviewRows(target);},
   'cost-clear-selection':clearCostSelection,
   'cost-trace':()=>openCostTrace(id),
   'cost-pending':openPendingFinance,
   'cost-unmatched':()=>showUnmatchedCosts(id),
   'cost-unmatched-refresh':async()=>{await costData(true);showUnmatchedCosts(id);},
   'cost-template':downloadCostTemplate,
   'cost-physical':openCostPhysical,
   'order-queue':async()=>{if(await reviewOrder(api,data.database_id))await load();},
   'maintenance-manage':async()=>{
    const passport=target.closest('#passport-host');
    const origin=page(),initial=data,fleet=passport?.dataset.fleet;
    await openMaintenance(id,target.dataset.stage,target.dataset.command);
    if(fleet&&initial!==data&&dialog.open&&passport.isConnected&&page()===origin)await openFleetPassport(fleet);
   },
   'maintenance-focus':()=>{if(!canView('week'))return;if(target.dataset.stage!==undefined)return openMaintenance(id,target.dataset.stage);if(target.dataset.activity)return openMaintenance(target.dataset.activity);focusMaintenance(data,target.dataset.stage!==undefined?{order:id,stage:+target.dataset.stage}:{fleet:id,activity:target.dataset.activity});if(page()==='week'){render();}else go('week');},
   'agenda-box-focus':()=>{if(!canView('week'))return;focusAgendaBox(data,id,target.dataset.day);if(page()==='week'){render();}else go('week');},
   'agenda-office-focus':()=>{if(!canView('office'))return;officeLink={box:id,fleet:''};go('office');},
   'personal-settings':()=>{const p=preferences(data);dialog.className='';dialog.innerHTML=`<div class="modal personal-modal"><h2 id="dialog-title">Minhas preferências</h2><p>Somente neste navegador e nesta conta. O layout geral e o Modo TV não são alterados.</p><label>Densidade<select name="personal-density"><option value="">Padrão da empresa</option>${[['compact','Compacta'],['comfortable','Confortável'],['spacious','Espaçosa']].map(([k,v])=>`<option value="${k}" ${p.density===k?'selected':''}>${v}</option>`).join('')}</select></label><label>Tema<select name="personal-theme"><option value="dark" ${theme==='dark'?'selected':''}>Escuro</option><option value="light" ${theme==='light'?'selected':''}>Claro</option></select></label><h3>Páginas favoritas</h3><div class="personal-favorites">${menus.flatMap(g=>g.slice(1)).filter(([k])=>canView(k)).map(([k,n])=>`<label><input type="checkbox" name="favorite" value="${esc(k)}" ${Array.isArray(p.favorites)&&p.favorites.includes(k)?'checked':''}> ${esc(n)}</label>`).join('')}</div><div class="actions">${btn('Salvar preferências','personal-save','check','primary')}${btn('Cancelar','close','clear','secondary')}</div><p id="personal-error" role="alert"></p></div>`;dialog.showModal();},
   'personal-save':()=>{const density=dialog.querySelector('[name=personal-density]').value,t=dialog.querySelector('[name=personal-theme]').value,favorites=[...dialog.querySelectorAll('[name=favorite]:checked')].map(x=>x.value).filter(canView);if(!updatePreferences(data,{density,theme:t,favorites})){dialog.querySelector('#personal-error').textContent='Armazenamento local indisponível.';return;}theme=t;document.documentElement.dataset.theme=t;applyLayout(effectiveLayout());dialog.close();render();},
   'readiness-edit':()=>editReadiness(id,'checklist'),
   'readiness-release':()=>editReadiness(id,'release'),
   'readiness-revoke':()=>editReadiness(id,'revoke'),
   'reload-data':()=>boot(),
   'pending-exit':()=>{
    const fleet=id,box=target.dataset.box,previousId=data.positions[fleet]?.id;
    if(data.positions[fleet]?.box!==box){note('A posição mudou. Atualize a tela antes de registrar a retirada.');return;}
    return saveOfficeLocation(fleet,'',previousId,undefined,{originBox:box});
   },
   'reform-lifecycle':()=>runReformAction(target.dataset.fleet,target.dataset.kind),
   'reform-queue':()=>manageReformQueue(id||'',target.dataset.activity||'',target.dataset.box||'',target.dataset.kind||'queue_enqueue'),
   'reform-priority':()=>manageReformPriority(id),
   'physical-withdraw':()=>withdrawReform(scopeRows().find(row=>row.id===id)),
   'user-temporary':()=>temporaryPasswordDialog(id),
   'user-preview':()=>previewAccount(id),
   'fleet-qr':()=>fleetQrLabels(id),
   'my-recovery-codes':myRecoveryCodes,
   'device-pair':pairDeviceDialog,
   'device-paired':()=>{dialog.close();void loadAccountOverview(true);},
   'device-revoke':()=>confirmBox('Desconectar TV',`<p>Desconectar <strong>${esc(target.dataset.label)}</strong>? A tela volta para a entrada e precisa ser pareada de novo.</p>`,'Desconectar',async()=>{
    await api('account-admin',{action:'revoke_device',id});dialog.close();await loadAccountOverview(true);note('TV desconectada.');}),
   'copy-temporary':async()=>{try{await navigator.clipboard.writeText(id);note('Copiado.');}catch{note('Não foi possível copiar; selecione o texto.');}},
   'admin-section':()=>openAdminSection(id),
   'access-view':()=>{if(dialog.open)dialog.close();id==='forgot'?forgotPassword():login(id);},
   password:()=>{
    const field=document.getElementById(id||'login-password');
    const show=field.type==='password';
    field.type=show?'text':'password';
    target.setAttribute('aria-label',show?'Ocultar senha':'Mostrar senha');
    target.innerHTML=icon(show?'eyeOff':'eye');
   },
   logout:async()=>{
    await api('logout',{});
    clearSession();
   },
   menu:()=>{
    mobile=!mobile;
    root.querySelector('.sidebar')?.classList.toggle('open',mobile);
    target.setAttribute('aria-expanded',String(mobile));
    if(mobile)root.querySelector('.side-pages [aria-current=page]')?.focus();
   },
   theme:()=>{theme=theme==='light'?'dark':'light';document.documentElement.dataset.theme=theme;updatePreferences(data,{theme});render();[...root.querySelectorAll('[data-action="theme"],[data-action="menu-theme"]')].find(el=>el.offsetParent)?.focus();},
   clear:()=>{
    const route=page();
    pageFilters.delete(route);
    if(route==='actions')actionFleet=null;
    if(route==='gantt')ganttLeftDay='';
    render(sceneStop?.getView());
   },
   print:()=>{if(canUse('print'))window.print();},
   'page-edit':()=>{
    if(!isAdmin())return;
    if(pageEditor.active()){pageEditor.stop();return;}
    pageEditor.start(contentPage(),data.layout,{host:()=>document.querySelector('#content'),rerender:()=>render(),note,ask:dialogText,confirm:dialogConfirm,
     save:async(page_content,block_presentation)=>{await api('layout',{layout:{...data.layout,page_content,block_presentation},revision:data.revision});await load();}});
   },
   'open-actions':()=>{actionFleet=null;go('actions');},
   'executive-list':()=>executiveList(id),
   'executive-finance-pending':openExecutiveFinancePending,
   'executive-group-fleets':()=>executiveList('all',id),
   'executive-group-view':()=>{
    filters('executive').groupView=id;
    for(const button of root.querySelectorAll('[data-action="executive-group-view"]')){
     const active=button.dataset.id===id;
     button.setAttribute('aria-pressed',String(active));
     const panel=document.getElementById(button.getAttribute('aria-controls'));
     if(panel)panel.hidden=!active;
    }
   },
   'executive-delivery-view':()=>{
    filters('executive').deliveryView=id;
    for(const button of root.querySelectorAll('[data-action="executive-delivery-view"]')){
     const active=button.dataset.id===id;
     button.setAttribute('aria-pressed',String(active));
     const panel=document.getElementById(button.getAttribute('aria-controls'));
     if(panel)panel.hidden=!active;
    }
    if(id==='trend')resizePhysicalChart?.();
   },
   'executive-group':()=>{filters('executive').group=id;render();},
   'executive-group-curve':()=>{if(canView('curve')){pageFilters.set('curve',{group:id});go('curve');}},
   'executive-clear':()=>{pageFilters.delete('executive');render();},
   'executive-completed':()=>{pageFilters.set('completed',{group:filters('executive').group||'',period:'all'});go('completed');},
   'completed-detail':()=>openFleetDrawer(id),
   'completed-view':()=>{
    filters('completed').view=id==='groups'?'groups':'list';
    render();
    root.querySelector('[data-action="completed-view"][aria-pressed="true"]')?.focus({preventScroll:true});
   },
   'completed-sort':()=>{
    const selection=filters('completed');
    selection.ascending=!selection.ascending;
    delete selection.listLimit;
    render();
    root.querySelector('[data-action="completed-sort"]')?.focus({preventScroll:true});
   },
   'completed-export':exportCompleted,
   'completed-list-more':()=>{
    const selection=filters('completed'), previous=selection.listLimit||completionListSize;
    selection.listLimit=previous+completionListSize;
    render();
    root.querySelectorAll('.completion-list-table [data-action="completed-detail"]')[previous]?.focus();
   },
   'completed-more':()=>{
    const options=filters('completed'), limits=options.groupLimits??=new Map();
    const previous=limits.get(id)||completionPageSize;
    limits.set(id,previous+completionPageSize);
    render();
    const section=[...root.querySelectorAll('[data-completion-group]')].find(group=>group.dataset.completionGroup===id);
    section?.querySelectorAll('[data-action="completed-detail"]')[previous]?.focus();
   },
   'completed-clear':()=>{
    const {view,ascending}=filters('completed');
    pageFilters.set('completed',{view,ascending});
    render();
    root.querySelector('#completed-filters [name="search"]')?.focus({preventScroll:true});
   },
   'kpi-go':()=>{
    const {target:to,lens,section}=target.dataset;
    if(to==='actions'){actionLens=lens||'all';actionFleet=null;go('actions');if(page()==='actions')render();}
    else if(to==='office'){
     if(section&&officeSections.some(([key])=>key===section)){officeSection=section;officeTone='';localStorage.setItem('curva-oficina-secao',section);}
     go('office');
    }
   },
   'curve-lens':()=>setCurveLens(id),
   'curve-impact-fleets':()=>openCurveImpactFleets(id),
   'curve-podium-view':()=>setCurvePodiumView(id),
   'action-lens':()=>{actionLens=id;actionFleet=null;fleetLimit=24;render();root.querySelector(`[data-action="action-lens"][data-id="${id}"]`)?.focus({preventScroll:true});},
   'fleet-drawer':()=>openFleet(id,target.dataset.view||'all'),
   'fleet-passport':()=>openFleetPassport(id),
   'fleet-stages':()=>openFleetStages(id,target.dataset.view),
   'stage-view':()=>setStageView(id),
   'action-fleet':()=>paintActionFleet(target),
   'action-close':()=>{if(actionFleet)closeActionFleet(actionFleet.fleet);},
   'action-nudge':()=>openNudge(id),
   'nudge-copy':copyNudge,
   'fleet-in-flow':()=>{
    const queued=Object.entries(data.box_queue||{}).find(([,list])=>list.some(entry=>entry.fleet===id))?.[0];
    const box=queued||data.box_positions[id]?.box||'';
    officeSection='fila';officeTone='';localStorage.setItem('curva-oficina-secao','fila');
    officeLink={fleet:'',box,view:'movements'};
    go('office');
   },
    'stage-quick':()=>applyStageQuick(target),
   'stage-progress':()=>openStageProgress(id,target.dataset.source==='agenda'),
   'fleet-filters':()=>{
    fleetFiltersOpen=!fleetFiltersOpen;
    target.setAttribute('aria-expanded',String(fleetFiltersOpen));
    root.querySelector('#fleet-filter-options').dataset.open=String(fleetFiltersOpen);
   },
   'fleet-more':()=>{
    const previous=fleetLimit;
    fleetLimit+=24;render();
    const first=root.querySelectorAll('.frota-card')[previous];
    first?.querySelector('.action-fleet-toggle')?.focus();
   },
   'bottleneck-filter':()=>{
    const previous=filters();
    const {sector,team,cause,...rest}=previous;
    goToFleets({...rest,[target.dataset.key]:id==='Sem grupo'?'':id},'late');
   },
   'action-overdue':()=>openFleet(id,'late'),
   'queue-fleet':()=>['actions','office','week','curve','completed'].some(canView)?openFleetPassport(id):openFleet(id,'all'),
   'sector-delay':()=>openSectorDelay(id),
   'team-delay':()=>openTeamDelay(id),
   'group-delay':()=>openGroupDelay(id),
   'group-fleets':()=>toggleGroupFleets(target),
   'structure-stages':()=>toggleGroupFleets(target),
   'gantt-fullscreen':toggleGanttFullscreen,
   'gantt-today':()=>jumpGantt(data.today),
   'week-view':()=>{filters().weekView=id;render();},
   'week-available':()=>{filters().week=defaultScheduleWeek();render();},
   'week-retry':()=>render(),
   'overview-box':()=>{officeLink={fleet:id,box:target.dataset.box};go('office');},
   close:()=>dialog.close(),
   'prev-week':()=>{filters().week=add(filters().week,-7);render(sceneStop?.getView());},
   'current-week':()=>{filters().week=monday(data.today);render(sceneStop?.getView());},
   'next-week':()=>{filters().week=add(filters().week,7);render(sceneStop?.getView());},
   actual:()=>consultActual(id),
   'actual-edit':()=>openActual(id,target.dataset.source==='agenda'),
   'planning-position':()=>editPlanningPosition(id),
   'planning-sequence-view':()=>{
    if(!['priority','week'].includes(id))return;
    filters('planning').sequenceView=id;
    planningSelected.clear();
    paintPlanningSequence();
    root.querySelector(`[data-action="planning-sequence-view"][data-id="${id}"]`)?.focus({preventScroll:true});
   },
   'planning-order-save':()=>savePlanningGroup(id),
   'planning-shift':()=>setPlanningPosition(id,null,Number(target.dataset.delta)),
   'planning-order':()=>sortPlanningEntry(id==='desc'?-1:1),
   'planning-move-selected':choosePlanningGroupWeek,
   'planning-deselect':()=>{planningSelected.clear();paintPlanningSelection();},
   'planning-week':addPlanningWeek,
   'planning-clear':clearPlanning,
   'planning-resequence':recalculatePlanningSequence,
   'change-password':changeOwnPassword,
   'profile':editOwnName,
   task:()=>openTask(id),
   equipment:()=>editEquipment(id),
   'catalog-reset':()=>reviewCatalogReset(),
   'catalog-parts-all':()=>toggleCatalogParts(target.form,true),
   'catalog-parts-none':()=>toggleCatalogParts(target.form,false),
   names:reviewNames,
   'catalog-scope':()=>prepareCatalogScope(),
   'data-maintenance-load':()=>showDataMaintenance(),
   'catalog-jump':()=>{
    const section=document.getElementById('cadastro-'+id);
    section?.focus({preventScroll:true});
    section?.scrollIntoView({block:'start'});
   },
   'catalog-archive':()=>archiveCatalog(target.dataset.kind,id),
   'catalog-restore':()=>archiveCatalog(target.dataset.kind,id,true),
   'class-window':()=>editClassWindow(target.dataset.class),
   'maintenance-entry':()=>editMaintenanceEntry(target.dataset.class,id),
   'maintenance-delete':()=>deleteMaintenanceEntry(target.dataset.class,id),
   user:()=>editUser(id),
   'user-status':()=>editUserStatus(id),
   'scope-all':()=>planScopeActions(action),
   'scope-none':()=>planScopeActions(action),
   'scope-visible':()=>planScopeActions(action),
   'scope-deps':()=>planScopeActions(action),
   'scope-stages':()=>planningStages(id),
   'sim-class':()=>simulationClass(id),
   'sim-fleet':()=>simulationFleet(id),
   'sim-blocker':()=>simulationBlocker(id),
   'sim-blockers':()=>pageDetail('Impedimentos da simulação',simulationBlockers(simulation.result,true),''),
   'sim-load-resource':()=>simulationLoadResource(id),
   finance:editFinance,
   'finance-detail':()=>financeDetail(Number(id)),
   'resource-view':()=>{
    filters().resourceView=id;
    const scroll=window.scrollY;
    render();
    window.scrollTo(0,scroll);
    root.querySelector('[data-action="resource-view"][aria-pressed="true"]')?.focus({preventScroll:true});
   },
   'resource-detail':()=>resourceDetail(id,target.dataset.kind),
   'summary-detail':()=>planningSummaryDetail(target.dataset.source,target.dataset.class,target.dataset.group),
   'confirm-location':()=>confirmOfficeLocation(id,target.dataset.box,target),
   'box-risk':()=>openBoxRisk(id),
   substitution:openSubstitution,
   'substitution-detail':()=>openSubstitutionDetail(id),
   'locate-any':()=>editLocation(selected),
   'locate-any-fleet':()=>editLocation(id),
   'movement-center':()=>openMovementCenter(),
   'movement-audit':()=>openMovementAudit(id||''),
   'movement-timeline-edit':()=>openMovementAudit(id,target.dataset.entry,target.dataset.box),
   'movement-confirm':()=>changeMovement('confirm',id),
   'movement-adjust':()=>changeMovement('adjust',id),
   'movement-invalidate':()=>changeMovement('invalidate',id),
   'movement-restore':()=>changeMovement('restore',id),
   'movement-batch':()=>changeMovement('confirm','batch'),
   'config-list':()=>editConfiguration(id,target.dataset.index===undefined?undefined:Number(target.dataset.index)),
   'config-remove':()=>removeConfiguration(id,Number(target.dataset.index)),
   'shift-edit':()=>editShift(id),
   'shift-status':()=>toggleShift(id),
   'shift-reuse':reuseLegacyShifts,
   'add-box-period':()=>{
    const periods=dialog.querySelector('#box-periods');
    periods.insertAdjacentHTML('beforeend',boxPeriodFields());
    updateBoxPeriodControls();periods.lastElementChild.querySelector('input').focus();
   },
   'remove-box-period':()=>{target.closest('[data-box-period]').remove();updateBoxPeriodControls();},
   'delete-simulation':removeSimulation,
   'history-detail':()=>historyDetail(id),
   'history-clear':()=>{
    clearTimeout(filterTimer);historyQuery={};historyTokens=[0];
    const form=target.closest('form');
    for(const control of form.querySelectorAll('input,select'))control.value='';
    form.querySelector('.notice').textContent='';
    return renderHistory();
   },
   'history-retry':()=>renderHistory(),
   'monitor-tab':()=>{
    if(dialog.open){
     dialog.addEventListener('close',()=>selectMonitorTab(id),{once:true});
     dialog.close();
    }else selectMonitorTab(id);
   },
   'monitor-detail':()=>openMonitorDetail(id),
   'monitor-logs':openMonitorLogs,
   'monitor-related':()=>{if(canView('settings')&&can('config')){dialog.close();openAdminSection(id);}},
   'monitor-pause':()=>{
    monitorPaused=!monitorPaused;
    target.setAttribute('aria-pressed',String(monitorPaused));
    const label=target.querySelector('span');
    if(label)label.textContent=monitorPaused?'Retomar atualização':'Pausar atualização';
    document.querySelector('[data-monitor-status]').textContent=monitorPaused?
     'Atualização automática pausada.':'Atualização automática a cada 10 segundos.';
    if(!monitorPaused)return Promise.all([loadMonitor('performance',{manual:true}),loadMonitor('security',{manual:true})]);
   },
   'monitor-refresh':async()=>{
    target.disabled=true;
    try{await Promise.all([loadMonitor('performance',{manual:true}),loadMonitor('security',{manual:true})]);}
    finally{target.disabled=false;}
   },
   'history-back':()=>{historyTokens.pop();return renderHistory();},
   'history-more':()=>{historyTokens.push(Number(id));return renderHistory();},
   'planning-step':()=>selectPlanningStep(id,!target.hasAttribute('data-planning-step')),
   'cancel-sim':async()=>{simulation=await api('simulation',{action:'cancel',id:simulation.id});render();poll();},
   'refresh-planning':async()=>{await load();await restoreScenario();},
   'scenario-summary':()=>{resetScenarioSummary();go('summary');},
   'summary-clear':()=>{const source=document.querySelector('[name="summarySource"]')?.value;if(source){const state=summaryFilters(source);delete state.summaryGroup;delete state.summaryClass;}render();document.querySelector('[name="summaryGroup"]')?.focus();},
   validate:async()=>{
    const form=document.querySelector('#simulation');
    if(!form.reportValidity())return;
    const notice=form.querySelector('.notice');
    notice.textContent='';
    try{
     const result=await api('validate',simulationInput(form));
     if(!result.capacity?.length){note(result.message);return;}
     pageDetail('Capacidade até o prazo',`<p>${esc(result.message)}</p>
      <p>Déficit mínimo das etapas que só uma equipe pode executar, em horas de mão de obra.</p>
      ${table(['Equipe','Até','Demanda','Disponível','Déficit'],result.capacity.map(item=>[
       esc(item.team),date(item.deadline),fmt(item.required)+' h',fmt(item.available)+' h',fmt(item.deficit)+' h']))}`,'');
    }
    catch(error){notice.textContent=error.message;}
   },
   approve:()=>approve(id),
   'baseline-compare':async()=>{
    const host=document.querySelector('#pcm-compare-result'), selector=document.querySelector('#pcm-compare-version');
    const version=Number(selector?.value), current=data.baseline;
    if(!host||!current||!version)return;
    host.textContent='Comparando a versão '+version+' com a versão '+current.id+'…';
    target.disabled=true;
    try{
     const old=await api('baseline-version',{id:version});
     if(!host.isConnected||Number(selector.value)!==version)return;
     const c=comparePlans(old.plan,current.plan), lines=[['Atividades',c.previous.activities,c.current.activities],['Frotas',c.previous.fleets,c.current.fleets],['Backlog (h)',fmt(c.previous.backlog,1),fmt(c.current.backlog,1)],['Término planejado',date(c.previous.end),date(c.current.end)]];
     host.innerHTML=table(['Indicador','Versão '+version,'Versão '+current.id],lines)+`<p class="panel-copy">${c.added.length} atividades incluídas · ${c.removed.length} removidas · ${c.moved.length} com alteração de data, box ou executantes.</p>`+(c.moved.length?table(['Frota','Etapa','Término anterior','Término atual'],c.moved.slice(0,100).map(r=>[esc(r.fleet),esc(r.stage),esc(recordedDateTime(r.oldEnd)),esc(recordedDateTime(r.newEnd))])):'')+(c.moved.length>100?'<p class="panel-copy">Exibindo as primeiras 100 alterações.</p>':'');
    }catch(error){
     if(host.isConnected&&Number(selector.value)===version)host.textContent='Falha ao consultar a versão '+version+'. Selecione Comparar para tentar novamente. '+error.message;
    }finally{target.disabled=false;}
   },
   'baseline-version':()=>openApprovedVersion(Number(id),target.dataset.activity),
   'approved-activity':()=>approvedActivity(id,Number(target.dataset.version)),
   'office-select':()=>selectOfficeMap(selectedBox,id),
   outbox:openOutbox,
   'promise-open':()=>openPromise(id),
   'cause-detail':()=>openCause(id),
   'people-remove':()=>changePeople(target.closest('form'),list=>list.filter(item=>item!==id)),
   'people-reset':()=>{
    const form=target.closest('form'), planned=form.querySelector('.actual-executors').dataset.planned;
    changePeople(form,()=>planned?planned.split(','):[]);
   },
   'collection-stages':()=>toggleCollection(target),
   'collection-more':()=>toggleCollection(target),
   'cost-compare':()=>showCostCompare(id),
   'cost-goto':()=>gotoCostSection(id),
   'finance-section':()=>goFinanceCosts(id),
   'cost-clear':reviewCostClear,
   'report-pdf':()=>{const link=Object.assign(document.createElement('a'),{href:'/api/report.pdf',download:''});document.body.append(link);link.click();link.remove();},
   'curve-report':openCurveReport,
   'targets-save':saveTargets,
   'targets-discard':()=>render(),
   'mail-save':saveMail,
   'mail-discard':()=>render(),
   'mail-refresh':()=>load(),
   'mail-add':()=>{const body=document.querySelector('#mail-recipients');body.insertAdjacentHTML('beforeend',mailRecipientRow());editedForms.add(document.querySelector('#mail-form'));body.lastElementChild.querySelector('[name="r_name"]').focus();},
   'mail-remove':()=>{target.closest('tr[data-recipient]').remove();editedForms.add(document.querySelector('#mail-form'));},
   'mail-test':()=>sendMail('test',target.closest('tr[data-recipient]').querySelector('[name="r_email"]').value),
   'mail-reconcile':()=>reconcileMail(id),
   'mail-send':()=>sendMail(target.dataset.kind),
   'mail-diagnose':()=>mailDiagnose(false),
   'mail-diagnose-send':()=>mailDiagnose(true),
   'mail-preview':()=>mailPreview(target.dataset.kind),
   'outbox-flush':()=>flushNow(true).then(openOutbox),
   'outbox-review':()=>reviewOutbox(id),
   'outbox-export':async()=>{const user=data.user;if(outbox.refresh)await outbox.refresh();if(!outbox.healthy()||data?.user!==user){note('Fila indisponível. Preserve o armazenamento e solicite suporte.');return;}if(!window.confirm('Exportar os apontamentos desta conta? O arquivo contém dados operacionais; guarde-o em local protegido.'))return;const file={schema:2,exported_at:new Date().toISOString(),user,pending:outbox.list(user),rejected:outbox.rejected(user)};const url=URL.createObjectURL(new Blob([JSON.stringify(file,null,2)],{type:'application/json'}));const link=Object.assign(document.createElement('a'),{href:url,download:'PCM-recuperacao-apontamentos.json'});document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);},
   'outbox-dismiss':()=>discardOutbox(id),
   'group-owners-save':()=>saveGroupOwners(id),
   'group-owners-discard':()=>render(),
   'office-looks-save':saveOfficeLooks,
   'office-look-clear':()=>{const row=target.closest('tr[data-look-class]');for(const field of row.querySelectorAll('select'))field.value='';paintLookRow(row);const form=row.closest('form');if(form)editedForms.add(form);},
   'office-model-add':()=>{const body=document.querySelector('#office-models');if(!body)return;const id='c-'+Math.random().toString(36).slice(2,10);body.insertAdjacentHTML('beforeend',customModelRow({id,label:'',base:'generic',color:'#3c738f',scale:[1,1,1]}));body.lastElementChild.querySelector('input')?.focus();editedForms.add(body.closest('form'));},
   'office-model-remove':()=>{const row=target.closest('tr[data-model]'),form=row.closest('form');row.remove();if(form)editedForms.add(form);},
   'office-asset-upload':()=>officeAssetAction('upload',target),
   'office-asset-rename':()=>officeAssetAction('rename',target),
   'office-asset-replace':()=>officeAssetAction('replace',target),
   'office-asset-delete':()=>officeAssetAction('delete',target),
   'office-looks-auto':()=>{for(const row of document.querySelectorAll('#office-looks-form tbody tr[data-look-class]')){for(const field of row.querySelectorAll('select'))field.value='';paintLookRow(row);}document.querySelector('#office-looks-form')&&editedForms.add(document.querySelector('#office-looks-form'));},
   'office-looks-discard':()=>render(),
   'office-box-appearance':()=>editOfficeAppearance('box',id),
   'office-fleet-appearance':()=>editOfficeAppearance('fleet',id),
   'office-plant-register':()=>openPlantBox(id),
   'office-plant-connect':()=>connectPlantBox(id),
   'office-clear':clearOfficeSelection,
   'office-view':()=>setOfficeMode(id),
   'plant-queue-toggle':()=>togglePlantQueue(target),
   'plant-queue-box':()=>showPlantQueueBox(id),
   'office-decision-box':()=>showOfficeBox(id),
   'office-decide-entry':()=>officeConferEntry(id,target.dataset.box),
   'office-trajectory':()=>openOfficeTrajectory(id),
   'office-section':()=>{
    if(!officeAllowedSections().some(([key])=>key===id)||id===activeSection())return;
    if(tvMode){tvMode.plantLayer=id;officeTone='';render(sceneStop?.getView());return;}
    officeSection=id;officeTone='';
    localStorage.setItem('curva-oficina-secao',officeSection);
    render(sceneStop?.getView());
   },
   'office-see-progress':()=>openFleet(id),
   'office-enter':()=>editLocation(id),
   'flow-box-select':()=>{if(selectedBox===id)clearOfficeSelection();else selectOfficeBox(id);},
   'flow-filter':()=>{flowOnlyQueue=!flowOnlyQueue;target.setAttribute('aria-pressed',String(flowOnlyQueue));paintFlowBoard();},
   'box-exit':()=>boxFlowAction(id,'',target),
   'box-move':()=>boxFlowAction(id,target.dataset.box,target),
   'box-enter':()=>boxFlowAction(id,target.dataset.box,target,{fromQueue:true}),
   'office-tone':()=>{officeTone=officeTone===id?'':id;paintOfficeBoard();},
   'office-drill':()=>{
    const box=target.closest('[data-box]')?.dataset.box;
    e.preventDefault();
    selectOfficeMap(box,id);
   },
   'office-zone':()=>{
    const box=officeModel?.sceneBoxes.find(item=>item.positionIds.includes(id));
    if(box)selectOfficeMap(box.id,'',false);
   },
   'office-box-select':()=>{
    selectOfficeMap(id);
    document.querySelector('#office-detail')?.scrollIntoView({block:'nearest'});
   },
   'office-neighbor':()=>{
    if(officeModel?.fleets.includes(id)){
     selectOffice(id);
     document.querySelector('#office-detail')?.scrollIntoView({block:'nearest'});
    }else paintActionFleet(target);
   },
   'layout-tv-order':()=>{
    const item=target.closest('li'), up=Number(target.dataset.step)<0;
    const neighbor=up?item.previousElementSibling:item.nextElementSibling;
    if(!neighbor)return;
    if(up)neighbor.before(item);else neighbor.after(item);
    const form=item.closest('form');
    editedForms.add(form);
    layoutPreview(form);
    target.focus({preventScroll:true});
   },
   'tv-admin-list':loadTvDevices,
   'tv-admin-refresh':async()=>{await api('tv-refresh',{id});note('Solicitação de atualização enviada; aguarde o próximo sinal.');await loadTvDevices();},
   'layout-save':saveLayout,
   'display-options-refresh':()=>{const form=target.closest('form');if(form&&confirm('Carregar a configuração atual e descartar este rascunho?')){editedForms.delete(form);void load().catch(error=>{editedForms.add(form);note(error.message);});}},
   'layout-discard':discardLayout,
   'layout-default':()=>{
    if(layoutSaving||layoutConflict||layoutDraft&&!confirm('Substituir as alterações em edição pelo layout padrão?'))return;
    setLayoutDraft(structuredClone(data.layout_defaults));setLayoutStatus('Padrão carregado. Salve o layout para aplicar a todos.');render();
   },
   'layout-area':()=>selectLayoutArea(target.closest('form'),id),
   'layout-jump':()=>{
    const section=document.getElementById('layout-'+id);
    revealLayoutTarget(section);
    section?.focus({preventScroll:true});section?.scrollIntoView({block:'start',behavior:reduceMotion.matches?'auto':'smooth'});
   },
   'refresh-office-progress':()=>refreshData(),
   'office-map-fleet':()=>selectOfficeMap(target.dataset.box,id),
   'scene-fullscreen':async()=>{
    const host=document.querySelector('.digital-map-layout');
    try{if(document.fullscreenElement)await document.exitFullscreen();else if(host?.requestFullscreen)await host.requestFullscreen();else note('Tela cheia indisponível neste navegador.');}catch(error){note('Não foi possível abrir a tela cheia.');}
   },
   'scene-top':()=>sceneStop?.move('top'),
   'scene-reset':()=>sceneStop?.move('reset'),
   'scene-architecture':()=>{
    officeArchitecture=!officeArchitecture;
    localStorage.setItem('curva-oficina-estrutura',officeArchitecture?'galpao':'simplificada');
    render(sceneStop?.getView());
    root.querySelector('[data-action=scene-architecture]')?.focus({preventScroll:true});
   },
   'scene-focus':()=>sceneStop?.move('focus',selectedBox),
   'scene-left':()=>sceneStop?.move('left'),
   'scene-right':()=>sceneStop?.move('right'),
   'scene-in':()=>sceneStop?.move('in'),
   'scene-out':()=>sceneStop?.move('out'),
  };
  // Atalhos do menu lateral no celular: ações próprias (seletores do topo continuam únicos), mesmo efeito.
  // A ação conclui o uso do menu: ele fecha antes, para não ficar aberto sobre a tela ou sob o diálogo.
  if(action.startsWith('menu-')){
   mobile=false;
   root.querySelector('.sidebar')?.classList.remove('open');
   root.querySelector('[data-action="menu"]')?.setAttribute('aria-expanded','false');
  }
  await steps[{'menu-theme':'theme','menu-personal-settings':'personal-settings','menu-tv-start':'tv-start'}[action]||action]?.();
 }catch(err){note(err.message);}
});
document.addEventListener('change',e=>{
 const check=e.target;
 if(check.id==='pcm-compare-version'){document.querySelector('#pcm-compare-result').textContent='Selecione Comparar para carregar esta versão.';return;}
 if(liveFilterForms.has(check.form?.id)){if(check.type!=='search')void updateFilters(check.form,check);return;}
 if(check.name==='ganttDate'&&check.value&&check.checkValidity()){jumpGantt(check.value);return;}
 if(check.name==='approvedWeekDate'&&check.value){
  filters().week=monday(check.value);
  const week=document.querySelector('#week-view');
  if(week)void renderWeek(week).then(()=>week.querySelector('[name="approvedWeekDate"]')?.focus({preventScroll:true}));
  return;
 }
 if(check.name==='sequenceGroup'&&check.closest('#planning-sequence')){
  filters('planning').sequenceGroup=check.value;
  planningSelected.clear();
  paintPlanningSequence();
  document.querySelector('[name="sequenceGroup"]')?.focus({preventScroll:true});
  return;
 }
 if(check.name==='queueSortMode'){queueSortMode=check.value==='wait'?'wait':'admission';render();document.querySelector('[name="queueSortMode"]')?.focus({preventScroll:true});return;}
 if(check.name==='officeBox'){if(check.value)selectOfficeBox(check.value);else clearOfficeSelection();return;}
 if(check.name==='officeFleet'){selectOffice(check.value);return;}
 if(check.form?.id==='excel-preview'){
  document.querySelector('#excel-error').textContent='';
  document.querySelector('#excel-status').textContent='';
  document.querySelector('#excel-results').replaceChildren();
  return;
 }
 if(['planClass','planFleet'].includes(check.name)&&check.closest('#planning-scope')){
  filters()[check.name]=check.value;
  if(check.name==='planClass')delete filters().planFleet;
  paintPlanningScope();
  document.querySelector(`[name="${check.name}"]`)?.focus({preventScroll:true});
  return;
 }
 if(['simWeek','simLoad'].includes(check.name)&&check.closest('#simulation-load')){
  filters()[check.name]=check.value;
  document.querySelector('#simulation-load').innerHTML=simulationLoad(simulation.result);
  document.querySelector(`[name="${check.name}"]`)?.focus({preventScroll:true});
  return;
 }
 if(check.closest('#summary-filters,#structure-filters')){
  const name=check.name;
  const source=check.closest('#summary-filters')?.querySelector('[name="summarySource"]')?.value;
  if(source&&name!=='summarySource')summaryFilters(source)[name]=check.value;
  else filters()[name]=check.value;
  render();
  document.querySelector(`[name="${name}"]`)?.focus({preventScroll:true});
  return;
 }
 const {scope,scopeFleet}=check.dataset;
 if(!scope&&!scopeFleet)return;
 scopeSelection??=new Set(data.tasks.map(row=>row.id));
 const ids=scope?[scope]:data.tasks.filter(row=>row.fleet===scopeFleet).map(row=>row.id);
 for(const id of ids){
  if(check.checked)scopeSelection.add(id);
  else scopeSelection.delete(id);
 }
 paintPlanningScope();
 if(scopeFleet){
  [...document.querySelectorAll('[data-scope-fleet]')].find(row=>row.dataset.scopeFleet===scopeFleet)?.focus({preventScroll:true});
 }
});
document.addEventListener('toggle',e=>{
 if(e.target.matches?.('.plan-history'))filters('plano-aprovado').historyOpen=e.target.open;
},true);
function updatePrintContext(){
 const context=document.querySelector('#print-context');
 if(!context)return;
 const parts=[];
 const main=document.querySelector('main');
 for(const field of main.querySelectorAll('#filters input, #filters select, #summary-filters select')){
  const value=field.value;
  if(!value||['from','to','week'].includes(field.name))continue;
  const label=field.getAttribute('aria-label')||'Pesquisa';
  parts.push(label+' '+(field.selectedOptions?.[0]?.textContent||value));
 }
 if(main.querySelector('#filters [name=from]')){
  const {from,to}=filters();
  if(from&&to)parts.push('Período de '+date(from)+' a '+date(to));
  else if(from||to)parts.push((from?'A partir de ':'Até ')+date(from||to));
 }
 const timeline=main.querySelector('#gantt-view');
 if(timeline)parts.push('Linha do tempo de '+date(timeline.dataset.start)+' a '+date(timeline.dataset.end));
 const weekEnd=main.querySelector('.week-controls')?.dataset.end;
 if(weekEnd)parts.push('Semana de '+date(filters().week)+' a '+date(weekEnd));
 context.textContent=parts.join(' · ');
}
window.addEventListener('beforeprint',updatePrintContext);
window.addEventListener('hashchange',()=>{
 mobile=false;
 if(dialog.open)dialog.close();
 if(tvMode&&!availableTvPages().includes(page())){
  tvMode=null;
  if(document.fullscreenElement===document.documentElement)void document.exitFullscreen();
 }
 const link=page()==='office'?officeLink:null;
 officeLink=null;
 if(page()!=='actions')actionFleet=null;
 if(page()!=='planning')planningSelected.clear();
 if(link){
  if(link.view)officeWorkspaceView=link.view;
  selectedBox=link.box||'';
  selected=link.fleet||'';
 }
 render();
 window.scrollTo(0,0);
 if(page()==='actions'&&actionFleet)document.getElementById('action-detail-title')?.focus({preventScroll:true});
 if(link){
  const rows=scopeRows().filter(row=>row.fleet===link.fleet);
  const id=officeModel?.positions[link.fleet]?.activity;
  const activity=rows.find(row=>row.id===id)||rows.find(inExecution)||rows.find(row=>!done(row))||rows[0];
  if(activity)openActual(activity.id);
 }
});
boot();

// Consulta móvel: seleção temporária, sem alterar escopo ou atribuição.
root.addEventListener('change',event=>{if(event.target.id==='pcm-mobile-person'){mobilePerson=event.target.value;render();}});
