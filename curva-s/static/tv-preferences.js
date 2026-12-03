// Preferências de apresentação recebidas do servidor por perfil. Não ampliam permissões.
export const EXECUTIVE_TV = {
 executive: {route:'executive',title:'Resumo geral da reforma'},
 executive_performance: {route:'executive',title:'Avanço e prazos'},
 executive_deliveries: {route:'executive',title:'Evolução das entregas'},
 executive_groups: {route:'executive',title:'Planejamento e desvios por grupo'},
 executive_today:{route:'executive',title:'Entregas do dia'},
 executive_week:{route:'executive',title:'Compromissos da semana'}
};
export function expandPlaylist(ids){
 return [...new Set(ids.flatMap(id=>id==='executive'?Object.keys(EXECUTIVE_TV):[id]))];
}
export function configuredPlaylist(tv){const ids=tv?.playlist||[];return tv?.explicitPlaylist?ids.slice():expandPlaylist(ids);}
export function tvNumber(value, fallback, min, max){
 const n=Number(value);return value===null||value===undefined||value===''||!Number.isFinite(n)?fallback:Math.max(min,Math.min(max,Math.round(n)));
}
export function normalizeTv(raw, allowed, defaults={}){
 raw=raw&&typeof raw==='object'?raw:{};
 const permitted=new Set(allowed), playlist=[...new Set((Array.isArray(raw.playlist)?raw.playlist:allowed).filter(id=>permitted.has(id)))];
 const dwell=tvNumber(defaults.dwell,15,5,300), durations={};
 for(const id of allowed)durations[id]=tvNumber(raw.durations?.[id],dwell,5,300);
 return {label:typeof raw.label==='string'?raw.label.trim().slice(0,48):'',contrast:raw.contrast===true,profile:typeof raw.profile==='string'?raw.profile:'',playlist:playlist.length?playlist:allowed.slice(),durations,refreshSeconds:tvNumber(raw.refreshSeconds,tvNumber(defaults.refresh,30,10,300),10,300),refreshEnabled:raw.refreshEnabled!==false,autoplay:typeof raw.autoplay==='boolean'?raw.autoplay:defaults.autoplay!==false};
}

// Profiles are local presets; intersect with the authorized global layout.
export const TV_PROFILES={
 executive:{label:'Executiva',ids:['executive','executive_performance','executive_deliveries','executive_groups','executive_today','executive_week','overview']},
 workshop:{label:'Oficina',ids:['plant','flow','queue','in_boxes','permanence','impediments']},
 planning:{label:'Planejamento',ids:['executive_week','overview','late','groups','causes','collections','schedule','queue']},
 teams:{label:'Equipes',ids:['podium_team','sectors','labor','schedule','impediments','fleets']}
};
export function applyTvProfile(id,allowed,defaults={}){
 const preset=TV_PROFILES[id];if(!preset)return null;
 const playlist=preset.ids.filter(x=>allowed.includes(x));if(!playlist.length)return null;
 return normalizeTv({playlist,profile:id},allowed,defaults);
}
export function tvFreshness(last,now,seconds,paused,error){
 const elapsed=Number.isFinite(last)?Math.max(0,now-last):null;
 const stale=elapsed===null||elapsed>Math.max(30,seconds*2)*1000;
 return {elapsed,stale,error:!!error,paused:!!paused};
}
// Programação diária do administrador. Horário fixo da oficina (Maranhão).
export function scheduledPlaylist(profile,allowed,now=new Date()){
 if(!profile?.schedule?.length)return profile?.playlist;
 const parts=new Intl.DateTimeFormat('en-GB',{timeZone:'America/Fortaleza',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(now);
 const time=parts.find(p=>p.type==='hour').value+':'+parts.find(p=>p.type==='minute').value;
 const slot=profile.schedule.find(s=>allowed.includes(s.screen)&&(s.start<s.end?time>=s.start&&time<s.end:time>=s.start||time<s.end));
 return slot?[slot.screen]:profile.playlist;
}

// Limites de consulta Web e apresentação independentes. Campos são visuais, não permissões.
export const CARD_LIMITS={webQueue:3,webStay:6,tvQueue:3,tvStay:6,tvOccupancy:15};
export const CARD_FIELDS={queue:{image:'Imagem',model:'Modelo',reason:'Motivo / equipe sugerida',progress:'Avanço físico',activities:'Atividades concluídas'},permanence:{image:'Imagem',model:'Modelo',technicians:'Técnicos',progress:'Avanço físico',activities:'Atividades concluídas',planned:'Dias previstos',actual:'Dias atuais',gap:'Desvio de permanência',entry:'Data de entrada',exit:'Saída na baseline',impediments:'Impedimentos'}};
export function cardSettings(raw){
 return {autoQueue:raw?.autoQueue!==false,limits:Object.fromEntries(Object.entries(CARD_LIMITS).map(([k,v])=>[k,tvNumber(raw?.limits?.[k],v,1,60)])),fields:Object.fromEntries(Object.entries(CARD_FIELDS).map(([k,fields])=>[k,Object.fromEntries(Object.keys(fields).map(f=>[f,raw?.fields?.[k]?.[f]!==false]))]))};
}
