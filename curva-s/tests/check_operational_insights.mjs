import assert from 'node:assert/strict';
import {deliveryPanel,queueHint,diagnosticPanel} from '../static/operational-insights.js';
const row={fleet:'50',group:'Motobombas',approved:'2026-12-01T07:30:00-03:00',projected:'2026-12-02T07:30:00-03:00',status:'Projetada',remaining:1,delta_days:1};
const data={delivery_projection:{fleets:[row,{...row,fleet:'7',projected:null,reason:'Sem reserva'}]},queue_forecast:{M:{free:0,first_vacancy:'2026-12-02T07:30:00-03:00'}},operational_diagnostics:[{fleet:'50',kind:'Entrada',detail:'<script>teste</script>'}],pages:['actions']};
assert.match(deliveryPanel(data),/Indeterminada/);assert.match(deliveryPanel(data,new Set(['50'])),/02\/12/);assert.doesNotMatch(deliveryPanel(data,new Set(['50'])),/<b>7<\/b>/);
assert.match(queueHint(data,'M',{}),/Possível vaga/);assert.equal(queueHint(data,'M',{canEnter:true}),'');assert.match(diagnosticPanel(data),/&lt;script&gt;/);assert.doesNotMatch(diagnosticPanel(data),/<script>/);console.log('Operational insights: OK');
