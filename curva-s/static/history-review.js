// Historical corrections are explicit user actions; retries preserve the server review token.
export function historicalAction(previous={},record={}){
 if(!previous.actual_start&&record.status==='Encerrada')return 'register';
 if(['actual_start','actual_end'].some(key=>previous[key]&&previous[key]!==record[key]))return 'correct';
 const people=value=>[...new Set(value||[])].sort().join('\u0000');
 if(previous.status==='Encerrada'&&(record.status!==previous.status||people(record.people)!==people(previous.people)))return 'correct';
 return '';
}

export function historyReviewText(review,people=[]){
 const names=new Map(people.map(person=>[person.id,person.name||person.id]));
 const conflicts=(review.conflicts||[]).map(item=>[
  names.get(item.person)||item.person||'Executante',
  item.label||(item.fleet?'Frota '+item.fleet:'Outra atividade'),
  String(item.start||'').replace('T',' ')+' a '+String(item.end||'').replace('T',' '),
  item.declared_interval?'Intervalo declarado; pode incluir pausas':'Intervalo individual registrado'
 ].join(' · '));
 return ['Confirmar revisão do histórico com intervalos sobrepostos?',...conflicts,review.note||'',
  'A justificativa e a sua aprovação serão registradas no histórico.'].filter(Boolean).join('\n\n');
}

export async function withHistoricalReview(send,payload,{approve=false,people=[],confirm}={}){
 try{return await send(payload);}catch(error){
  const review=error.body?.historical_review;
  if(error.body?.code!=='HISTORICAL_REVIEW'||!review?.token||payload.history_conflicts_confirmed)throw error;
  if(!approve)throw Object.assign(new Error('A correção tem intervalos sobrepostos. Um usuário com a autorização Revisar conflitos de histórico deve revisar e confirmar esta correção.'),{status:error.status,body:error.body});
  if(!confirm||!await confirm(historyReviewText(review,people)))throw Object.assign(new Error('Revisão do histórico cancelada. Os dados não foram alterados.'),{status:422,body:{}});
  return send({...payload,history_token:review.token,history_conflicts_confirmed:true});
 }
}
