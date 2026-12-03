// Preserve the agenda and grid nodes during inspector-only changes. Forms are replaced
// when their generated contents change; actions use delegated event handlers.
export function updateAgenda(host,html){
 const template=document.createElement('template');template.innerHTML=html;
 const before=host.querySelector('.agenda-workspace'),after=template.content.querySelector('.agenda-workspace');
 if(!before||!after||host.childElementCount!==1||template.content.childElementCount!==1){host.replaceChildren(template.content);return;}
 const old=[...before.children],next=[...after.children];
 if(old.length!==next.length||old.some((a,i)=>a.tagName!==next[i].tagName||a.classList[0]!==next[i].classList[0])){host.replaceChildren(template.content);return;}
 for(const [i,a] of old.entries()){
  const b=next[i];if(a.outerHTML===b.outerHTML&&!a.matches('.agenda-shade'))continue;
  if(a.matches('.agenda-main')&&b.matches('.agenda-main')){
   const grid=a.querySelector('.agenda-grid-panel'),newGrid=b.querySelector('.agenda-grid-panel');
   if(grid&&newGrid&&grid.outerHTML===newGrid.outerHTML){
    a.className=b.className;
    for(const child of [...a.children])if(child!==grid)child.remove();
    for(const child of [...b.children])if(child!==newGrid){if(child.compareDocumentPosition(newGrid)&4)a.insertBefore(child,grid);else a.append(child);}
    continue;
   }
  }
  a.replaceWith(b);
 }
}
