/* Aparência do sistema: gera o CSS do tema a partir da configuração salva em Administração → Layout.
 *
 * O CSS gerado entra por último no <head>. Ele só troca variáveis (cores, raios, espaçamento, fonte e ícones):
 * nenhuma regra de estrutura muda. Todos os valores já foram validados no servidor (layout.py).
 */
export const FONT_STACKS={
 segoe:'"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,"Helvetica Neue",Roboto,Arial,sans-serif',
 system:'system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif',
 humanist:'Candara,Calibri,"Gill Sans","Gill Sans MT",Optima,"Segoe UI",sans-serif',
 condensed:'Bahnschrift,"Arial Narrow","Roboto Condensed","Helvetica Neue",Arial,sans-serif',
 rounded:'"Trebuchet MS","Segoe UI",Verdana,sans-serif',
 serif:'Georgia,"Times New Roman",Cambria,serif',
 mono:'ui-monospace,"Cascadia Mono","SF Mono",Consolas,"Liberation Mono",monospace'
};
export const FONT_LABELS={
 segoe:'Segoe UI (padrão)',system:'Fonte do sistema',humanist:'Humanista (Candara / Calibri)',
 condensed:'Técnica condensada (Bahnschrift)',rounded:'Arredondada (Trebuchet)',serif:'Serifada (Georgia)',mono:'Monoespaçada'
};
export const PRESET_LABELS={maity:'Verde Maity',petroleo:'Azul petróleo',grafite:'Grafite industrial',ambar:'Âmbar industrial'};
export const PLANT_PALETTE_LABELS={system:'Tema do sistema',blue:'Azul',sand:'Areia',graphite:'Grafite'};
export const DENSITY_LABELS={compact:'Compacta',comfortable:'Confortável',spacious:'Ampla'};
export const SHADOW_LABELS={none:'Sem sombra',soft:'Suave',strong:'Marcada'};
export const STATUS_LABELS={done:'Fase final (acima de 90%)',progress:'Em andamento (30 a 90%)',start:'Fase inicial (abaixo de 30%)',
 critical:'Indisponível ou crítico',free:'Box livre'};
export const COLOR_LABELS={accent:'Cor principal (botões)',header:'Barra superior',sidebar:'Menu lateral'};

// O verde Maity é o CSS base: um tema vazio mantém a aparência original.
const base={
 maity:{light:{},dark:{}},
 petroleo:{
  light:{'--bg':'#eaf1f5','--surface':'#fbfdfe','--line':'#cfdde6','--text':'#10283a','--muted':'#475f72','--subtle':'#e1ecf2',
   '--visual':'#0d5a7a','--visual-soft':'#d6e9f2','--accent':'#0f6a8f','--green':'#16755a','--blue':'#1f5fa8',
   '--sidebar':'#0f3347','--side-text':'#dcebf3','--sidebar-current':'#235a76','--masthead':'#0e3a52','--masthead-ink':'#f1f9fd','--masthead-muted':'#b7d4e3'},
  dark:{'--bg':'#0f1b24','--surface':'#172732','--line':'#31485a','--text':'#ecf4f9','--muted':'#aec3d1','--subtle':'#20323f',
   '--visual':'#8fd0ee','--visual-soft':'#213f50','--accent':'#1d7aa3','--sidebar':'#14293a','--side-text':'#d6e5ee','--sidebar-current':'#2f5a73',
   '--masthead':'#0e2433','--masthead-ink':'#f0f8fc','--masthead-muted':'#b4d0df'}
 },
 grafite:{
  light:{'--bg':'#eef0f1','--surface':'#ffffff','--line':'#d5d9dc','--text':'#1d2429','--muted':'#566068','--subtle':'#e6e9eb',
   '--visual':'#2f4858','--visual-soft':'#dde5ea','--accent':'#3a5565','--green':'#1b6a4f','--blue':'#2a5d96',
   '--sidebar':'#252d33','--side-text':'#e1e6e9','--sidebar-current':'#3d4a53','--masthead':'#242c32','--masthead-ink':'#f3f6f7','--masthead-muted':'#bcc6cc'},
  dark:{'--bg':'#14181b','--surface':'#1d2327','--line':'#373f45','--text':'#eceff1','--muted':'#b3bcc2','--subtle':'#272e33',
   '--visual':'#9fc3d6','--visual-soft':'#2c3b44','--accent':'#4c7184','--sidebar':'#1a2025','--side-text':'#dde3e6','--sidebar-current':'#36424b',
   '--masthead':'#181e22','--masthead-ink':'#f0f3f4','--masthead-muted':'#b8c2c8'}
 },
 ambar:{
  light:{'--bg':'#f6f2ea','--surface':'#fffdf9','--line':'#e3d9c8','--text':'#2b2113','--muted':'#6a5a42','--subtle':'#f0e8d8',
   '--visual':'#8a4b0d','--visual-soft':'#f6e4cb','--accent':'#b45f06','--green':'#2d6a3a','--blue':'#2b5d8f','--amber':'#8a5200',
   '--sidebar':'#3a2a14','--side-text':'#f0e6d6','--sidebar-current':'#5d4524','--masthead':'#3b2b15','--masthead-ink':'#fcf5e8','--masthead-muted':'#dcc9a8'},
  dark:{'--bg':'#1c1710','--surface':'#261f14','--line':'#4a3d28','--text':'#f6efe3','--muted':'#cdbfa6','--subtle':'#302718',
   '--visual':'#f1bf72','--visual-soft':'#4a3820','--accent':'#c46f12','--sidebar':'#2b2111','--side-text':'#f0e6d6','--sidebar-current':'#4a3a20',
   '--masthead':'#2a2012','--masthead-ink':'#fcf5e8','--masthead-muted':'#d8c6a4'}
 }
};
const decl=vars=>Object.entries(vars).map(([key,value])=>key+':'+value).join(';');
const lift=(color,amount=32)=>`color-mix(in srgb,${color} ${100-amount}%,white)`;
const icons={sm:[13,14,17,22],md:[14,16,19,24],lg:[16,18,22,28]};
const densities={compact:[12,10,6,36],comfortable:[18,15,10,40],spacious:[24,20,14,44]};
export function contrastInk(color){
 const raw=String(color||'').replace('#','');
 const hex=raw.length===3?[...raw].map(char=>char+char).join(''):raw;
 if(!/^[0-9a-f]{6}$/i.test(hex))return '#ffffff';
 const rgb=[0,2,4].map(i=>parseInt(hex.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
 const light=.2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2];
 const whiteRatio=1.05/(light+.05),darkRatio=(light+.05)/.0587;
 if(whiteRatio>=4.5)return '#ffffff';
 return darkRatio>=4.5?'#101820':'#000000';
}

export function layoutCss(layout){
 const preset=base[layout.preset]||base.maity;
 const {colors,font,icons:iconSet,density,radius,shadow}=layout;
 const light={...preset.light},dark={...preset.dark};
 if(colors.accent!=='auto'){light['--accent']=colors.accent;dark['--accent']=colors.accent;}
 if(colors.header!=='auto'){light['--masthead']=colors.header;dark['--masthead']=colors.header;}
 if(colors.sidebar!=='auto'){
  light['--sidebar']=colors.sidebar;dark['--sidebar']=colors.sidebar;
  light['--sidebar-current']=`color-mix(in srgb,${colors.sidebar} 78%,white)`;
  dark['--sidebar-current']=`color-mix(in srgb,${colors.sidebar} 78%,white)`;
 }
 for(const key of ['done','progress','start','critical','free']){
  light['--st-'+key]=colors[key];
  dark['--st-'+key]=lift(colors[key]);
 }
 const [pad,gap,cell,button]=densities[density]||densities.comfortable;
 const [xs,sm,md,lg]=icons[iconSet.size]||icons.md;
 const round=iconSet.corner==='round';
 const rootVars={
  '--r':radius+'px','--r-sm':Math.round(radius*.5)+'px','--r-md':(radius?radius+2:0)+'px','--r-lg':(radius?radius+6:0)+'px',
  '--r-xl':(radius?radius*2+4:0)+'px','--pad':pad+'px','--gap':gap+'px','--cell-y':cell+'px','--btn-h':button+'px',
  '--icon-xs':xs+'px','--icon-sm':sm+'px','--icon-md':md+'px','--icon-lg':lg+'px','--icon-stroke':iconSet.stroke,
  '--icon-cap':round?'round':'butt','--icon-join':round?'round':'miter',
  '--font-sans':FONT_STACKS[font.family]||FONT_STACKS.segoe,'--font-scale':font.scale+'%','--font-tv-scale':font.tvScale+'%',
  '--heading-weight':font.headings
 };
 light['--on-accent']=contrastInk(light['--accent']||'#155a43');
 dark['--on-accent']=contrastInk(dark['--accent']||'#15805c');
 const lightVars={...rootVars,...light},darkVars={...dark};
 if(shadow==='none'){lightVars['--shadow']='none';darkVars['--shadow']='none';}
 else if(shadow==='strong'){
  lightVars['--shadow']='0 2px 4px #0003,0 10px 28px #00000026';
  darkVars['--shadow']='0 6px 24px #0006';
 }
 return `:root{${decl(lightVars)}}\n:root[data-theme=dark]{${decl(darkVars)}}`+
  (font.tabular?'\nbody{font-variant-numeric:tabular-nums}':'');
}
let styleNode=null;
export function applyLayout(layout){
 if(!layout)return;
 const css=layoutCss(layout);
 if(!styleNode||!styleNode.isConnected){
  styleNode=document.getElementById('layout-theme')||Object.assign(document.createElement('style'),{id:'layout-theme'});
 }
 if(styleNode.textContent!==css)styleNode.textContent=css;
 document.head.append(styleNode); // sempre depois da folha de estilo principal
 document.documentElement.dataset.layout=layout.preset;
 return css;
}
export function cachedLayout(){
 try{
  const saved=JSON.parse(localStorage.getItem('curva-layout')||'null');
  return saved&&saved.preset?saved:null;
 }catch{return null;}
}
export function rememberLayout(layout){
 try{localStorage.setItem('curva-layout',JSON.stringify(layout));}catch{/* armazenamento indisponível */}
}
export const statusColors=()=>{
 const style=getComputedStyle(document.documentElement);
 const read=key=>style.getPropertyValue('--st-'+key).trim();
 return {done:read('done'),progress:read('progress'),start:read('start'),critical:read('critical'),free:read('free')};
};
/* Estado de avanço de um box/ativo a partir do percentual (0–100) e de impedimentos. */
export function progressState(percent,{blocked=false,empty=false}={}){
 if(blocked)return 'critical';
 if(empty||!Number.isFinite(percent))return 'free';
 if(percent>90)return 'done';
 if(percent>=30)return 'progress';
 return 'start';
}
export const STATE_NAMES={done:'Fase final',progress:'Em andamento',start:'Fase inicial',critical:'Indisponível / crítico',free:'Livre'};
