import assert from 'node:assert/strict';
import {pageSlices,buildPagePdf} from '../static/agenda-page-export.js';
const a=pageSlices(1700,700,{protectedRanges:[[680,710],[1350,1370]],cards:[[640,740]]});
assert.equal(a[0].y,0);assert.equal(a.at(-1).y+a.at(-1).h,1700);
for(let i=1;i<a.length;i++)assert.equal(a[i].y,a[i-1].y+a[i-1].h);
assert.ok(a[0].h<=680);assert.ok(a.every(x=>x.h>0&&x.h<=700));
const pdf=buildPagePdf([{width:1,height:1,data:'data:image/jpeg;base64,/9j/2Q=='}]);
const text=new TextDecoder().decode(pdf);assert.match(text,/^%PDF-1.4/);assert.match(text,/\/Count 1/);assert.match(text,/\/DCTDecode/);assert.match(text,/%%EOF/);
console.log('Captura de página: paginação contínua, preferência por limites sem texto cortado e estrutura PDF: OK');
