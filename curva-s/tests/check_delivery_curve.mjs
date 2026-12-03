import assert from 'node:assert/strict';
import {deliverySeries,deliveryGroupsAt} from '../static/executive.js';
const today='2026-11-25';
const entries=[
 {group:'Reboques',planned:'2026-11-24 10:00',actual:''},
 {group:'Reboques',planned:'2026-11-30 16:00',actual:'2026-11-24 12:00'},
 {group:'Colhedoras',planned:'2026-11-23',actual:'2026-11-25'},
 {group:'Colhedoras',planned:'2026-11-24',actual:''},
 {group:'Colhedoras',planned:'2026-11-25 17:00',actual:''},
 {group:'Irrigação',planned:'',actual:'2026-11-23'},
 {group:'Irrigação',planned:'2027-01-11',actual:'2027-01-11'}
];
const report=deliverySeries(entries,today);
assert.equal(report.planned['2026-11-22'],0);
assert.equal(report.planned['2026-11-24'],2);
assert.equal(report.planned['2026-11-25'],1);
assert.equal(report.real['2026-11-24'],1);
assert.equal(report.real['2027-01-11'],undefined);
assert.equal(report.coverage,6);
assert.deepEqual(deliveryGroupsAt(entries,today,today).map(g=>[g.name,g.planned,g.actual,g.missing,g.deficit]),[['Colhedoras',3,1,2,2],['Reboques',1,1,1,0]]);
assert.deepEqual(deliveryGroupsAt(entries,'2026-11-23',today).map(g=>[g.name,g.missing,g.deficit]),[['Colhedoras',1,1]]);
assert.equal(deliveryGroupsAt(entries,'2026-11-26',today),null);
assert.deepEqual(deliveryGroupsAt([],today,today),[]);
assert.equal(deliverySeries([],today).planned['2026-11-24'],0);
assert.equal(deliverySeries([],today).coverage,0);
console.log('12 verificações: quantidades inteiras, ponto zero, corte, ano futuro, cobertura, antecipação, pendências e déficit por grupo: OK');
