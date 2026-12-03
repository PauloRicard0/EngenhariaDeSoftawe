import assert from 'node:assert/strict';
import {operationalKpis,decisionPanel} from '../static/decision-kpis.js';
import {scenarioDates} from '../static/operational-insights.js';
const opts={isDone:r=>r.status==='Encerrada',isRunning:r=>r.status==='Em andamento'};
const rows=[{fleet:'A',backlog:2,pct:100,status:'Encerrada'},{fleet:'B',backlog:40,pct:20,status:'Em andamento',block:'peça'},{fleet:'B',backlog:null,pct:0,status:'Não iniciada'}];
const k=operationalKpis(rows,opts);assert.equal(k.closed,1);assert.equal(k.impeded,1);assert.equal(k.weighted,2);assert.ok(Math.abs(k.physical-1000/42)<1e-8);assert.match(decisionPanel(rows,opts),/2\/3 etapas/);assert.equal(operationalKpis([],opts).physical,null);
const projected=[{status:'Concluída',projected:'2026-12-01T10:00'},{status:'Projetada',projected:'2026-12-03T10:00'}];assert.deepEqual(scenarioDates(projected),{base:'2026-12-03',stress:'2026-12-06',days:3});assert.equal(scenarioDates([...projected,{projected:null}]),null);assert.equal(scenarioDates([projected[0]]).stress,'2026-12-01');console.log('Indicadores e cenários de sensibilidade: OK');
