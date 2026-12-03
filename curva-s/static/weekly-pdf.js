/* PDF A3 paisagem, sem dependências externas. Mesma projeção e filtros do PowerPoint. */
import {exportRange,exportProjection,corporatePages,corporateTeamStats} from './weekly-powerpoint.js';
import {summarizeAdherence} from './agenda-adherence.js';
import {date,fmt} from './util.js';
const W=1190.55,H=841.89,M=32,green='124638',ink='17362E',muted='526B63',line='C9DDD4';
const rgb=h=>[0,2,4].map(i=>(parseInt(h.slice(i,i+2),16)/255).toFixed(3)).join(' ');
const hex=s=>Array.from(String(s??'—'),c=>{const n=c.codePointAt(0),special={'–':150,'—':151,'…':133,'‘':145,'’':146,'“':147,'”':148,'€':128,'•':149};return (special[c]??(n>=32&&n<=255?n:63)).toString(16).padStart(2,'0');}).join('');
// Conservative wrapping, no ellipses: all activity text remains in the document.
function wrap(s,n){return String(s??'—').split('\n').flatMap(v=>{const a=[];let t='';for(const word of v.split(/\s+/).filter(Boolean)){for(let i=0;i<word.length;i+=n){const w=word.slice(i,i+n);if(t&&t.length+w.length+1>n){a.push(t);t='';}t+=(t?' ':'')+w;}}a.push(t);return a;});}
const pct=(a,b)=>b?fmt(100*a/b,1)+'%':'—';
const hours=v=>fmt(v,1)+' h';
const weekdays=['DOM','SEG','TER','QUA','QUI','SEX','SÁB'];
class PDF {
 constructor(){this.pages=[];}
 page(){this.ops=[];this.pages.push(this.ops);}
 rect(x,y,w,h,fill,stroke=null){this.ops.push(`${rgb(fill)} rg ${stroke?rgb(stroke)+' RG 0.6 w ':''}${x.toFixed(2)} ${(H-y-h).toFixed(2)} ${w.toFixed(2)} ${h.toFixed(2)} re ${stroke?'B':'f'}`);}
 text(x,y,s,size=10,color=ink,bold=false){this.ops.push(`BT /F${bold?2:1} ${size} Tf ${rgb(color)} rg 1 0 0 1 ${x.toFixed(2)} ${(H-y).toFixed(2)} Tm <${hex(s)}> Tj ET`);}
 lines(x,y,ls,size=10,color=ink,bold=false,step=13){ls.forEach((s,i)=>this.text(x,y+i*step,s,size,color,bold));}
 bytes(){const objects=['<< /Type /Catalog /Pages 2 0 R >>','', '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>'];const kids=[];for(const ops of this.pages){const id=objects.length+1,stream=ops.join('\n')+'\n';kids.push(id+' 0 R');objects.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${W} ${H}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${id+1} 0 R >>`,`<< /Length ${stream.length} >>\nstream\n${stream}endstream`);}objects[1]=`<< /Type /Pages /Count ${kids.length} /Kids [${kids.join(' ')}] >>`;let out='%PDF-1.4\n';const offsets=[0];objects.forEach((o,i)=>{offsets.push(out.length);out+=`${i+1} 0 obj\n${o}\nendobj\n`;});const pos=out.length;out+=`xref\n0 ${offsets.length}\n0000000000 65535 f \n${offsets.slice(1).map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')}trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${pos}\n%%EOF\n`;return new TextEncoder().encode(out);}
}
export function buildWeeklyPdf(p){
 const pdf=new PDF(),period=`${date(p.range.start)} a ${date(p.range.end)}`,bodyW=W-2*M;
 function header(title,sub){pdf.page();pdf.rect(0,0,W,91,green);pdf.text(M,28,'PCM | PLANEJAMENTO E CONTROLE DA MANUTENÇÃO',12,'FFFFFF',true);pdf.text(M,58,title,24,'FFFFFF',true);pdf.text(M,77,sub,11,'FFFFFF');pdf.lines(M,107,wrap(p.filterText,150),9,muted,false,11);const y=107+wrap(p.filterText,150).length*11;return y+10;}
 function footer(){pdf.rect(M,H-38,bodyW,0.8,line);pdf.text(M,H-22,`Programação operacional • ${period} • ${p.now.replace('T',' ').slice(0,16)} • ${p.restricted?'Visão restrita':'Reservas acessíveis'}`,9,muted);pdf.text(W-82,H-22,`Pág. ${pdf.pages.length}`,9,muted);}
 const groups=new Map();for(const page of corporatePages(p,{wrapWidth:23,maxLines:36})){const key=JSON.stringify([page.teamId,page.team,page.days]);if(!groups.has(key))groups.set(key,{...page,blocks:[]});groups.get(key).blocks.push(...page.blocks);}
 for(const page of groups.values()){
  const stats=corporateTeamStats(p,page),cap=stats.reduce((n,s)=>n+s.capacity,0),used=stats.reduce((n,s)=>n+s.used,0),show=!p.restricted&&page.teamId!=null;
  const personW=176,dayW=(bodyW-personW)/page.days.length;let y;
  function begin(){y=header('Programação semanal | '+page.team,period+' • Oficina agrícola');const cards=[['HH disponíveis',show?hours(cap):'—'],['HH ocupadas',show?hours(used)+' / '+hours(cap):'—'],['HH livres',show?hours(Math.max(0,cap-used)):'—']];cards.forEach(([k,v],i)=>{const w=(bodyW-20)/3,x=M+i*(w+10);pdf.rect(x,y,w,54,'EFF5F2',line);pdf.text(x+12,y+17,k,10,muted,true);pdf.text(x+12,y+40,v,20,green,true);});y+=67;pdf.rect(M,y,personW,42,green);pdf.text(M+10,y+25,'EXECUTANTE',11,'FFFFFF',true);page.days.forEach((d,i)=>{const x=M+personW+i*dayW,s=stats[i];pdf.rect(x,y,dayW,42,green);pdf.text(x+8,y+16,weekdays[new Date(d+'T12:00:00Z').getUTCDay()]+' '+date(d).slice(0,5),11,'FFFFFF',true);pdf.text(x+8,y+29,show&&s.capacity?pct(s.used,s.capacity)+' ocupado':'—',9,'FFFFFF');});y+=42;}
  begin();for(const b of page.blocks){const ls=[...wrap(b.person.name||b.person.id,25),...(b.person.id?[String(b.person.id)]:[]),...(b.person.scale?['Escala: '+b.person.scale]:[]),'Ocupação: '+b.load,...(b.parts>1?[`Continuação ${b.part}/${b.parts}`]:[])];const rh=Math.max(55,16+ls.length*12,...b.cols.map(c=>28+c.lines.length*11));if(y+rh>H-48){footer();begin();}pdf.rect(M,y,personW,rh,'EFF5F2',line);pdf.lines(M+9,y+15,ls,10,ink,false,12);b.cols.forEach((c,i)=>{const x=M+personW+i*dayW;pdf.rect(x,y,dayW,rh,c.off?'F9E1E2':c.busy?'E8F3EC':'FFFFFF',line);pdf.text(x+7,y+14,c.header,9,c.off?'9C3039':green,true);c.lines.forEach((s,j)=>pdf.text(x+7,y+29+j*11,s,9,/CORRETIVA/i.test(s)?'B26916':/PREVENTIVA/i.test(s)?'3873A3':/ATRASADA|CONFLITO/i.test(s)?'B53C47':ink,/OS:|FROTA:/i.test(s)));});y+=rh;}footer();
 }
 if(!groups.size){let y=header('Programação semanal',period);pdf.text(M,y+30,'Nenhum registro para o período e os filtros selecionados.',14);footer();}
 for(const [dim,title] of [['group','Grupo de equipamentos'],['sector','Setor']]){const rows=summarizeAdherence(p.commitments||[],dim,p.data.config);let y;const widths=[410,140,140,140,140,bodyW-970],headers=[title,'Compromissos','Vencidos','No prazo','Extras','Aderência'];function begin(){y=header('Aderência | '+title,period+' • Compromisso original; extras excluídos do indicador');let x=M;headers.forEach((h,i)=>{pdf.rect(x,y,widths[i],30,green);pdf.text(x+8,y+19,h,11,'FFFFFF',true);x+=widths[i];});y+=30;}begin();for(const r of rows){const ls=wrap(r.name,58),rh=Math.max(28,ls.length*13+12);if(y+rh>H-48){footer();begin();}let x=M;[ls,[r.total-r.extra],[r.due],[r.met],[r.extra],[pct(r.met,r.due)]].forEach((v,i)=>{pdf.rect(x,y,widths[i],rh,'F4F8F6',line);pdf.lines(x+8,y+17,v,11,ink,i===5);x+=widths[i];});y+=rh;}if(!rows.length)pdf.text(M,y+26,'Sem compromissos auditados no período.',12,muted);footer();}
 return pdf.bytes();
}
export function downloadWeeklyPdf(data,view,rowsForWeek,works,now){const p=exportProjection(data,exportRange('selected',view.week),view,rowsForWeek,works,now),bytes=buildWeeklyPdf(p);const url=URL.createObjectURL(new Blob([bytes],{type:'application/pdf'}));const a=document.createElement('a');a.href=url;a.download=`programacao-semanal-${p.range.start}.pdf`;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);}
