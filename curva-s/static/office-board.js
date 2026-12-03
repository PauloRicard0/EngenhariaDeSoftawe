/* Cálculo do painel da Oficina 3D: avanço e situação de cada frota e de cada box, e os indicadores do topo.
   Só faz contas. O app.js entrega as linhas de atividade e diz o que é "concluída" e "em execução". */
/* Situação pelo avanço: acima de 90% concluído, de 30% a 89% em andamento, abaixo de 30% fase inicial. */
export function toneFor(pct,{critical=false,empty=false}={}){
 if(critical)return 'critical';
 if(empty||!Number.isFinite(pct))return 'free';
 return pct>90?'done':pct>=30?'progress':'start';
}

/* Avanço de um conjunto de atividades, ponderado pelas horas de backlog (sem horas, média simples). */
export function weighted(rows){
 let hours=0,earned=0,sum=0,count=0;
 for(const row of rows){
  const weight=Number(row.backlog)||0,pct=Math.max(0,Math.min(100,Number(row.pct)||0));
  hours+=weight;earned+=weight*pct;sum+=pct;count++;
 }
 return hours>0?earned/hours:count?sum/count:null;
}

/* Horas já feitas e horas totais de um conjunto de atividades: 50% de uma atividade de 4 h são 2 h realizadas. */
export function hoursOf(rows){
 let hours=0,earned=0;
 for(const row of rows){
  const weight=Number(row.backlog)||0;
  hours+=weight;earned+=weight*Math.max(0,Math.min(100,Number(row.pct)||0))/100;
 }
 return {hours,earned};
}

const order={critical:0,start:1,progress:2,done:3,free:4};
export const toneOrder=tone=>order[tone]??9;

/* boxes: caixas com `rows` (uma linha por frota), `state`, `count`. rows: todas as atividades do escopo.
   Devolve o avanço e a situação por frota e por box, e os quatro indicadores do esboço. */
export function boardInsight({boxes,rows,isDone,isRunning}){
 const byFleetRows=new Map();
 for(const row of rows){
  if(!byFleetRows.has(row.fleet))byFleetRows.set(row.fleet,[]);
  byFleetRows.get(row.fleet).push(row);
 }
 const fleetInfo=(fleet,inactive)=>{
  const list=byFleetRows.get(fleet)||[];
  const blocked=list.some(row=>row.block&&!isDone(row));
  const pct=weighted(list);
  const sectors=new Map();
  for(const row of list){
   const key=row.sector||row.team||'Atividades';
   if(!sectors.has(key))sectors.set(key,[]);
   sectors.get(key).push(row);
  }
  return {fleet,rows:list,pct,...hoursOf(list),blocked,tone:toneFor(pct,{critical:blocked||inactive,empty:!list.length}),
   sectors:[...sectors].map(([name,items])=>({name,pct:weighted(items),...hoursOf(items),count:items.length,
    blocked:items.some(row=>row.block&&!isDone(row)),running:items.some(isRunning),done:items.every(isDone),
    people:[...new Set(items.filter(isRunning).flatMap(row=>row.people||[]))]}))};
 };
 const byFleet=new Map(),byBox=new Map();
 for(const box of boxes){
  const inactive=box.state==='inativo';
  const fleets=box.rows.map(row=>{
   const info=fleetInfo(row.fleet,inactive);
   byFleet.set(row.fleet,{...info,box:box.id});
   return byFleet.get(row.fleet);
  });
  const all=fleets.flatMap(info=>info.rows);
  const pct=weighted(all);
  const critical=inactive&&Boolean(fleets.length)||fleets.some(info=>info.blocked);
  byBox.set(box.id,{box,fleets,pct,critical,tone:toneFor(pct,{critical,empty:!fleets.length&&!inactive})});
 }
 const withFleet=[...byBox.values()].filter(item=>item.fleets.length);
 const blockedFleets=[...byFleet.values()].filter(info=>info.blocked).length;
 const inactiveWithFleet=withFleet.filter(item=>item.box.state==='inativo').length;
 return {byFleet,byBox,
  kpis:{overall:weighted(rows),running:rows.filter(isRunning).length,doneBoxes:withFleet.filter(item=>item.tone==='done').length,
   boxesWithFleet:withFleet.length,attention:blockedFleets+inactiveWithFleet,blockedFleets,inactiveWithFleet}};
}
