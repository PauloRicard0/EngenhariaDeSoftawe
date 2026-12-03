import assert from 'node:assert/strict';
import fs from 'node:fs';
const source=fs.readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const {MENUS}=await import('../static/page-registry.js');
const menu=JSON.stringify(MENUS).replaceAll('\"',"'");
assert.match(menu,/\['Programação'[^\n]*\['week','Programação semanal'/);
assert.doesNotMatch(menu,/\['Planejamento'[^\n]*\['week'/);
// R2 (12.6): Administrador e Planejador abrem o Cronograma aprovado.
assert.match(source,/active==='cronograma-reforma'&&!canApproved\(\)/);
console.log('Agenda em Programação; rota e restrição administrativa preservadas.');
