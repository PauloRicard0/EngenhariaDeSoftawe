// Funções puras de data, número e ordenação usadas por toda a tela (sem estado e sem DOM).
// Escapa texto para HTML. Uma única definição, usada por todas as telas.
export const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const numberFormats=new Map();
export function fmt(value,digits=1){
  if(!numberFormats.has(digits))numberFormats.set(digits,new Intl.NumberFormat('pt-BR',{maximumFractionDigits:digits}));
  return numberFormats.get(digits).format(value);
}
export const dateKey=value=>value?.slice(0,10)||'';
export const date=v=>v?dateKey(v).split('-').reverse().join('/'):'—';
export const dateObj=d=>new Date(d.slice(0,10)+'T12:00:00Z');
export const iso=d=>d.toISOString().slice(0,10);
export const add=(date,n)=>iso(new Date(dateObj(date).getTime()+n*86400000));
export const days=(a,b)=>Math.round((dateObj(b)-dateObj(a))/86400000);
export const monday=d=>add(d,-((dateObj(d).getUTCDay()+6)%7));
export const sum=arr=>arr.reduce((a,b)=>a+b,0);
export const unique=arr=>[...new Set(arr.filter(Boolean))].sort((a,b)=>a.localeCompare(b,'pt-BR'));
// Nome de exibição da equipe: o nome cadastrado; sem ele, o código (OFC_CAMINHOES).
export const teamName=(resources,id)=>{const t=(resources?.teams||[]).find(x=>x.id===id);return t?.name?.trim()||id||'';};
export const natural=new Intl.Collator('pt-BR',{numeric:true,sensitivity:'base'});
export function compareFleets(a,b){
 const first=a.match(/\d+/)?.[0],second=b.match(/\d+/)?.[0];
 if(first&&second){const order=natural.compare(first,second);if(order)return order;}
 else if(first||second)return first?-1:1;
 return natural.compare(a,b)||a.localeCompare(b,'pt-BR');
}
export const fleetOptions=values=>[...new Set(values.filter(Boolean))].sort(compareFleets);
export const compareFleetRows=(a,b)=>compareFleets(a.fleet,b.fleet)||natural.compare(a.stage??'',b.stage??'');
