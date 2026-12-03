// Rendering isolated from the rest of the application; all decisions enforced by API.
export const CHECKS=[['scope','Escopo conferido'],['work_order','Ordem de serviço'],['materials','Materiais separados'],['tools','Ferramentas disponíveis'],['inspection','Inspeção técnica'],['functional_test','Teste funcional']];
export const OPTIONS=[['unknown','Não conferido'],['pending','Pendente'],['ready','Confirmado'],['not_applicable','Não se aplica']];
export const releaseText=r=>({released:'Liberação técnica registrada',review:'Liberação exige revisão',not_released:'Sem liberação técnica'}[r?.release_status]||'Sem liberação técnica');
export const readinessCount=r=>CHECKS.filter(([key])=>['ready','not_applicable'].includes(r?.checks?.[key])).length;
