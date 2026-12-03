/* Cálculos do painel de custos. Só faz contas: recebe o que o servidor entrega em /api/costs e o recorte de frotas
   escolhido na tela e devolve totais, desvios, rankings e as séries diárias das curvas. Sem acesso à página.

   Dados do servidor (uma linha por peça, fornecedor ou funcionário):
     lines        [frota, O.S., sistema, código do item, descrição, quantidade, total, modo] (modo 0: apropriado nas datas da baseline pela O.S.;
                  modo 1: sem vínculo suficiente para apropriar)
     plan         {frota: custo planejado}
     planned_days {frota: {dia: valor}}    o planejado distribuído pelas horas do cronograma aprovado
     real_days    {frota: {dia: [por O.S., estimado]}}
     windows      {frota: [início, fim, origem]}   origem: baseline
   Negativos (estornos) abatem o total, como na planilha. */

export const BY_ORDER=0, BY_WINDOW=1;
export const WARN_AT=90, OVER_AT=100;
export const TOP_COUNT=10;

const cents=value=>Math.round(value*100)/100;

/* Situação frente ao planejado: sem planejado, dentro, perto do limite (90% ou mais) ou acima (mais de 100%). */
export function costStatus(real,planned){
 if(planned==null||!Number.isFinite(Number(planned))||Number(planned)<0)return 'none';
 if(Number(planned)===0)return real>0?'over':'ok';
 const share=real/planned*100;
 return share>OVER_AT?'over':share>=WARN_AT?'warn':'ok';
}

/* `fleets`: Map frota → {equipment, class, group} das frotas que a tela mostra (já com os filtros). */
export function summarize(data,fleets){
 const shown=fleet=>fleets.has(fleet);
 const real=new Map(), estimated=new Map(), unallocated=new Map(), counts=new Map();
 const systems=new Map(), items=new Map(), orders=new Set();
 let estimatedTotal=0, realTotal=0;
 for(const [fleet,order,system,code,item,qty,total,mode,day,source] of data.lines||[]){
  if(!shown(fleet))continue;
  real.set(fleet,(real.get(fleet)||0)+total);
  counts.set(fleet,(counts.get(fleet)||0)+1);
  realTotal+=total;
  if(mode===BY_WINDOW){
   estimated.set(fleet,(estimated.get(fleet)||0)+total);estimatedTotal+=total;
   unallocated.set(fleet,(unallocated.get(fleet)||0)+1);
  }
  if(order)orders.add(fleet+'|'+order);
  if(source==='balance')continue;
  systems.set(system,(systems.get(system)||0)+total);
  const key=(code||'')+'|'+(item||'');
  const entry=items.get(key)||{key,code:code||'',label:item||code||'Sem descrição',total:0,qty:0,fleets:new Set(),orders:new Set(),system};
  entry.total+=total;entry.qty+=qty;entry.fleets.add(fleet);entry.orders.add(fleet+'|'+order);
  items.set(key,entry);
 }
 const rows=[];
 let plannedTotal=0, plannedFleets=0;
 for(const [fleet,info] of fleets){
  const planned=data.plan?.[fleet]??null;
  const spent=real.get(fleet)||0;
  if(planned===null&&!counts.has(fleet))continue;
  if(planned!==null){plannedTotal+=planned;plannedFleets++;}
  rows.push({fleet,equipment:info.equipment||'',class:info.class||'',group:info.group||'',
   planned,real:cents(spent),lines:counts.get(fleet)||0,estimated:cents(estimated.get(fleet)||0),unallocatedLines:unallocated.get(fleet)||0,
   deviation:planned===null?null:cents(spent-planned),share:planned>0?spent/planned*100:null,
   status:costStatus(spent,planned),window:data.windows?.[fleet]||null});
 }
 const comparable=rows.filter(row=>row.planned!==null);
 const comparedReal=comparable.reduce((sum,row)=>sum+row.real,0);
 const totals={
  planned:cents(plannedTotal), real:cents(realTotal), comparedReal:cents(comparedReal),
  deviation:plannedFleets?cents(comparedReal-plannedTotal):null,
  share:plannedTotal>0?comparedReal/plannedTotal*100:null,
  status:costStatus(comparedReal,plannedFleets?plannedTotal:null),
  fleetsWithPlan:plannedFleets, fleetsWithCost:rows.filter(row=>row.lines>0).length,
  withoutPlan:rows.filter(row=>row.planned===null&&row.lines>0).length,
  over:comparable.filter(row=>row.status==='over').length, warn:comparable.filter(row=>row.status==='warn').length,
  estimated:cents(estimatedTotal), unallocatedLines:[...unallocated.values()].reduce((sum,count)=>sum+count,0), estimatedShare:realTotal>0?estimatedTotal/realTotal*100:0,
  lines:[...counts.values()].reduce((sum,value)=>sum+value,0), orders:orders.size,
 };
 return {totals,rows:rows.sort((a,b)=>b.real-a.real||a.fleet.localeCompare(b.fleet,'pt-BR',{numeric:true})),
  pareto:pareto(systems), topItems:topItems(items), topFleets:topFleets(rows), curve:curve(data,shown)};
}

/* Pareto: sistemas do mais caro ao mais barato, com a participação acumulada sobre o total dos custos positivos. */
export function pareto(systems){
 const list=[...systems].map(([system,total])=>({system,total:cents(total)})).filter(item=>item.total>0)
  .sort((a,b)=>b.total-a.total||a.system.localeCompare(b.system,'pt-BR'));
 const sum=list.reduce((acc,item)=>acc+item.total,0);
 let running=0;
 return list.map(item=>{running+=item.total;return {...item,share:sum?item.total/sum*100:0,cumulative:sum?running/sum*100:0};});
}

export function topItems(items,count=TOP_COUNT){
 return [...items.values()].filter(item=>item.total>0).sort((a,b)=>b.total-a.total||a.label.localeCompare(b.label,'pt-BR'))
  .slice(0,count).map(item=>({code:item.code,label:item.label,system:item.system,total:cents(item.total),qty:item.qty,
   fleets:item.fleets.size,orders:item.orders.size}));
}

export function topFleets(rows,count=TOP_COUNT){
 return rows.filter(row=>row.real>0).slice(0,count);
}

/* Séries diárias de todo o recorte ({dia: valor do dia}). O realizado sem referência
   permanece visível e é identificado separadamente pelo financialSnapshot. */
export function curve(data,shown){
 const planned={}, real={}, plan=data.plan||{};
 const comparable=Object.keys(plan).some(shown);
 const inCurve=fleet=>shown(fleet);
 let left=0;
 for(const [fleet,days] of Object.entries(data.planned_days||{}))if(inCurve(fleet))
  for(const [day,value] of Object.entries(days))planned[day]=(planned[day]||0)+value;
 for(const [fleet,days] of Object.entries(data.real_days||{})){
  if(!shown(fleet))continue;
  for(const [day,[byOrder,byWindow]] of Object.entries(days)){
   if(inCurve(fleet))real[day]=(real[day]||0)+byOrder+byWindow;
   else left+=byOrder+byWindow;
  }
 }
 return {planned,real,denominator:1,comparable,left:cents(left),observed:Object.keys(data.observed_first||{}).some(shown)};
}

/* "1.234,56", "R$ 1234,5", "1234.5" ou "1500" viram número; vazio vira null; texto inválido ou negativo vira NaN.
   Com vírgula, o ponto é separador de milhar; sem vírgula, um ponto seguido de três dígitos finais também é milhar. */
export function parseMoney(text){
 const clean=String(text??'').replace(/R\$|\s/g,'');
 if(!clean)return null;
 if(!/^\d[\d.,]*$/.test(clean)||/,.*[.,]/.test(clean))return NaN;
 let value;
 if(clean.includes(','))value=clean.replace(/\./g,'').replace(',','.');
 else if(/^\d{1,3}(\.\d{3})+$/.test(clean))value=clean.replace(/\./g,'');
 else value=clean;
 const number=Number(value);
 return Number.isFinite(number)&&number>=0?cents(number):NaN;
}

/* Texto da janela de execução de um equipamento: de onde vêm as datas usadas na distribuição dos custos. */
export const WINDOW_SOURCES={posting:'datas dos lançamentos',balance:'datas das coletas de saldo'};
