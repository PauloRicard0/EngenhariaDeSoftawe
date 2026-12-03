/* Análise consultiva: não grava dados nem substitui o motor de recursos. */
export function precedenceNetwork(rows){
 const nodes=new Map(rows.map(r=>[r.id,r]));
 if(!nodes.size||nodes.size!==rows.length)return {error:'Escopo vazio ou IDs duplicados.'};
 const incoming=new Map(), outgoing=new Map(), earliest=new Map(), duration=new Map();
 for(const [id,r] of nodes){
  const d=Number(r.duration)*60;
  if(!Number.isFinite(d)||d<0||!Array.isArray(r.deps))return {error:'Duração ou dependências indisponíveis.'};
  duration.set(id,d);incoming.set(id,0);outgoing.set(id,[]);earliest.set(id,0);
 }
 for(const [id,r] of nodes)for(const dep of new Set(r.deps)){
  if(!nodes.has(dep))return {error:'Predecessora fora da rede analisada.'};
  const rule=r.dependency_rules?.[dep]||{}, type=rule.type||'TI', lag=Number(rule.lag??0);
  if(!['TI','II'].includes(type)||!Number.isFinite(lag)||lag<0)return {error:'Regra de precedência não suportada.'};
  outgoing.get(dep).push({id,w:(type==='TI'?duration.get(dep):0)+lag});incoming.set(id,incoming.get(id)+1);
 }
 const order=[...nodes.keys()].filter(id=>incoming.get(id)===0);
 for(let i=0;i<order.length;i++)for(const edge of outgoing.get(order[i])){
  earliest.set(edge.id,Math.max(earliest.get(edge.id),earliest.get(order[i])+edge.w));
  incoming.set(edge.id,incoming.get(edge.id)-1);if(!incoming.get(edge.id))order.push(edge.id);
 }
 if(order.length!==nodes.size)return {error:'Rede circular.'};
 const end=order.reduce((n,id)=>Math.max(n,earliest.get(id)+duration.get(id)),0);
 const latest=new Map(order.map(id=>[id,end-duration.get(id)]));
 for(const id of [...order].reverse())for(const edge of outgoing.get(id))latest.set(id,Math.min(latest.get(id),latest.get(edge.id)-edge.w));
 return {hours:end/60,activities:order.map(id=>({id,earliest:earliest.get(id)/60,slack:Math.max(0,latest.get(id)-earliest.get(id))/60,critical:Math.abs(latest.get(id)-earliest.get(id))<1e-6}))};
}
export function theoreticalCapacity(people,hours,effort,demand){
 if(![people,hours,effort,demand].every(Number.isFinite)||!Number.isInteger(people)||people<1||hours<=0||hours>24||effort<=0||effort>100||demand<0)return null;
 const daily=people*hours*effort/100;return {daily,days:Math.ceil(demand/daily)};
}
