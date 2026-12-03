export const TV_SECTIONS = {
  executive: {route: 'executive', title: 'Resumo geral da reforma'},
  intelligence: {route: 'executive', title: 'Inteligência operacional'},
  priorities: {route: 'executive', title: 'Prioridades do dia'},
  forecast: {route: 'curve', title: 'Projeção de conclusão'},
  overview: {route: 'curve', title: 'Evolução física'},
  podium_team: {route: 'curve', title: 'Pódio por equipe'},
  podium_group: {route: 'curve', title: 'Pódio por grupo'},
  groups: {route: 'curve', title: 'Atrasos por grupo'},
  labor: {route: 'curve', title: 'Esforço de mão de obra'},
  losses: {route: 'curve', title: 'Perdas operacionais'},
  impediments: {route: 'curve', title: 'Impedimentos operacionais'},
  permanence: {route: 'office', title: 'Permanência por box'},
  causes: {route: 'curve', title: 'Causas do atraso'},
  collections: {route: 'curve', title: 'Cobrança de prazos'},
  late: {route: 'curve', title: 'Frotas atrasadas'},
  sectors: {route: 'curve', title: 'Atrasos por equipe'},
  queue: {route: 'curve', title: 'Fila por box'},
  adherence: {route: 'curve', title: 'Aderência à programação'},
  in_boxes: {route: 'curve', title: 'Equipamentos nos boxes'},
  plant: {route: 'office', title: 'Planta da oficina'},
  flow: {route: 'office', title: 'Fluxo do box'},
  assets: {route: 'office', title: 'Detalhamento por box e ativo'},
  fleets: {route: 'actions', title: 'Frotas'},
  completed: {route: 'completed', title: 'Reformas finalizadas'},
  schedule: {route: 'week', title: 'Quadro semanal de manutenção'},
  week_day: {route: 'week', title: 'Programação por dia'},
  week_person: {route: 'week', title: 'Programação por executante'},
  week_team: {route: 'week', title: 'Programação por equipe'},
  rel_story_balance:{route:'reliability',title:'Balanço de horas'},
  rel_story_investigate:{route:'reliability',title:'Investigação de falhas'},
  rel_story_profile:{route:'reliability',title:'Perfil das manutenções'},
  rel_mix: {route: 'reliability', title: 'Composição das horas de O.S.'},
  rel_times: {route: 'reliability', title: 'MTBF e MTTR'},
  rel_groups: {route: 'reliability', title: 'Disponibilidade por grupo'},
  rel_fleets: {route: 'reliability', title: 'Disponibilidade por equipamento'},
  week_occupancy: {route: 'week', title: 'Ocupação geral da semana'},
  costs: {route: 'costs', title: 'Painel de custos'},
  reliability: {route: 'reliability', title: 'Confiabilidade'},
  reliability_critical: {route: 'reliability', title: 'Top 10 menores disponibilidades'}
};

// Cada página da apresentação começa e termina entre linhas de cartões.
const topSpace = 10, bottomSpace = 32;
const cardGrids = [
  '.exec-kpis', '.exec-grid', '.exec-groups', '.group-performance-grid', '.stage-grid', '.tv-fleet-cards', '.completion-cards', '.cost-kpis', '.tv-overview .kpis', '.curve-comparisons', '.curve-sectors', '.group-rank', '.pareto',
  '.curve-podium-grid', '.collection-fleets', '.box-queue', '.flow-board-grid', '.flow-act-list',
  '.tv-period-grid', '.weekly-tv-day .weekly-fleet-list', '.flow-idle ul', '.imp-grid', '.drill', '.stay-grid', '.measure-bars'
].join(',');

function cardRows(grid, slideTop) {
  const rows = [];
  for (const card of grid.children) {
    if (!card.getClientRects().length) continue;
    const rect = card.getBoundingClientRect();
    const row = rows.at(-1);
    if (row && Math.abs(row.top - (rect.top - slideTop)) < 1) {
      row.bottom = Math.max(row.bottom, rect.bottom - slideTop);
    } else {
      rows.push({first: card, top: rect.top - slideTop, bottom: rect.bottom - slideTop});
    }
  }
  return rows;
}

function keepRowsTogether(grid, slideTop, height) {
  const rows = cardRows(grid, slideTop);
  const gap = parseFloat(getComputedStyle(grid).rowGap) || 0;
  let shift = 0;
  for (const row of rows) {
    const top = row.top + shift;
    const bottom = row.bottom + shift;
    const page = Math.floor(top / height);
    const endsAt = (page + 1) * height;
    if (bottom <= endsAt - bottomSpace) continue;
    // Linha mais alta que uma tela não cabe em página nenhuma: empurrá-la só deixava a página atual
    // em branco (ex.: Fluxo do box só com o resumo). Ela começa onde está e continua na próxima.
    if (row.bottom - row.top > height - topSpace - bottomSpace) continue;
    const spacer = document.createElement(grid.matches('ul,ol') ? 'li' : 'div');
    spacer.className = 'tv-card-spacer';
    spacer.setAttribute('aria-hidden', 'true');
    spacer.setAttribute('role', 'presentation');
    const space = Math.max(0, Math.ceil(endsAt + topSpace - top - gap));
    spacer.style.height = space + 'px';
    grid.insertBefore(spacer, row.first);
    shift += space + gap;
  }
}

// Fila e permanência têm listas aninhadas de altura variável. Não deslocar
// uma estação inteira com espaçadores: repartir as listas por quadro real.
function queuePager(slide) {
  const grid = slide.querySelector('.tv-queue-grid,.permanence-grid');
  if (!grid || !slide.matches('.tv-scroll-slide')) return null;
  const wrapper = [...slide.children].find(el => el.contains(grid));
  const panel = grid.parentElement;
  if (!wrapper || panel.parentElement !== wrapper) return null;
  const stations = [...grid.children].filter(el => el.matches('.queue-station')).map(node => {
    const list = node.querySelector(':scope > .queue-tickets');
    return {node, list, entries: list ? [...list.children] : []};
  });
  if (!stations.length || stations.length !== grid.children.length || stations.some(s=>!s.list)) return null;
  const permanence = grid.classList.contains('permanence-grid');
  const before = [...panel.children].filter(el => el !== grid);
  function reset() {
    for (const station of stations) station.list.replaceChildren(...station.entries);
    slide.replaceChildren(wrapper);
    slide.classList.remove('tv-queue-paginated');
  }
  function paginate(height) {
    reset();
    slide.classList.add('tv-queue-paginated');
    slide.style.minHeight = '0px';
    wrapper.remove();
    const pages = [];
    // Fixar a largura das colunas antes de medir: inserir outro box não pode
    // reduzir a largura dos anteriores depois de decidir que cabem.
    const minWidth = permanence ? 290 : 300;
    const columns = Math.max(1, Math.min(stations.length, Math.floor((slide.clientWidth - 22 + 8)/(minWidth + 8))));
    let page, targetGrid;
    function newPage() {
      page = document.createElement('div');
      page.className = 'tv-queue-frame';
      page.style.minHeight = height+'px';
      const host = wrapper.cloneNode(false), framePanel = panel.cloneNode(false);
      targetGrid = grid.cloneNode(false);
      targetGrid.style.gridTemplateColumns = `repeat(${columns},minmax(0,1fr))`;
      if(columns===1) targetGrid.classList.add('tv-queue-single');
      framePanel.append(...before.map(el=>el.cloneNode(true)),targetGrid);
      host.append(framePanel);page.append(host);slide.append(page);pages.push(page);
    }
    function fits() {
      return page.firstElementChild.getBoundingClientRect().bottom - page.getBoundingClientRect().top <= height - 12;
    }
    function addStation(station, continuation) {
      const node = station.node.cloneNode(false);
      const list = station.list.cloneNode(false);
      for (const el of station.node.children) node.append(el===station.list?list:el.cloneNode(true));
      if (continuation) {
        const mark=document.createElement('small'); mark.className='tv-queue-continuation';mark.textContent='Continuação';
        node.querySelector('header')?.append(mark);
      }
      targetGrid.append(node);
      return {node,list};
    }
    // Tentar primeiro um quadro único: a distribuição é proporcional às filas,
    // com duas ou mais colunas internas para boxes de maior volume.
    // Respeita o teto manual quando configurado. Sem reduzir o zoom do usuário.
    const limit = station => Math.max(1,Math.min(60,Number(station.node.dataset.frameLimit)||60));
    function adaptive(target, cols, weighted) {
      target.classList.remove('tv-queue-single');
      target.classList.add('tv-queue-adaptive');
      target.style.gridTemplateColumns=`repeat(${cols},minmax(0,1fr))`;
      const nodes=[...target.children], counts=nodes.map(n=>n.querySelector('.queue-tickets').children.length);
      for(let i=0;i<nodes.length;i++){
        const node=nodes[i];
        const span=nodes.length===1?cols:weighted&&counts[i]>=4?Math.min(Math.max(1,cols-1),Math.ceil(counts[i]/3)):1;
        node.style.gridColumn=`span ${span}`;
        node.style.gridRow=weighted&&span>1&&nodes.length>1?`span ${Math.min(2,Math.ceil(counts[i]/span))}`:'';
        node.style.setProperty('--queue-ticket-cols',span);
      }
    }
    function clearAdaptive(target) {
      target.classList.remove('tv-queue-adaptive');
      target.style.gridTemplateColumns=`repeat(${columns},minmax(0,1fr))`;
      target.classList.toggle('tv-queue-single',columns===1);
      for(const node of target.children){node.style.gridColumn='';node.style.gridRow='';node.style.removeProperty('--queue-ticket-cols');}
    }
    function bestFit(target,frame) {
      const available=Math.max(1,Math.min(6,Math.floor((slide.clientWidth-26+8)/(permanence?300:300))));
      for(let n=available;n>=1;n--){
        for(const weighted of [true,false]){
          adaptive(target,n,weighted);
          if(frame.firstElementChild.getBoundingClientRect().bottom-frame.getBoundingClientRect().top<=height-12 &&
             [...target.querySelectorAll('.queue-ticket')].every(t=>t.scrollWidth<=t.clientWidth+1))return true;
        }
      }
      clearAdaptive(target);return false;
    }
    newPage();
    if(stations.every(station=>station.entries.length<=limit(station))){
      for(const station of stations){const part=addStation(station,false);part.list.append(...station.entries);}
      if(bestFit(targetGrid,page))return pages;
      targetGrid.replaceChildren();
    }
    for (const station of stations) {
      let part=addStation(station,false), inserted=0;
      const max=limit(station);
      for (const entry of station.entries) {
        if(part.list.children.length>=max){newPage();part=addStation(station,true);}
        part.list.append(entry);
        if (fits()) { inserted++; continue; }
        // A primeira ficha não cabe nesta página: mover o box sem deixar
        // cabeçalho isolado. Uma ficha maior que a tela fica visível no seu
        // próprio quadro, nunca é enviada repetidamente a páginas vazias.
        if (part.list.children.length===1 && targetGrid.children.length===1) { inserted++; continue; }
        entry.remove();
        if (!part.list.children.length) part.node.remove();
        newPage();part=addStation(station,inserted>0);part.list.append(entry);inserted++;
      }
      // Estações vazias normalmente têm um item "Sem frota em fila".
      if (!station.entries.length && !fits() && targetGrid.children.length>1) {
        part.node.remove();newPage();addStation(station,false);
      }
    }
    // Nas continuações com poucos boxes, não reservar colunas vazias.
    // Reavaliar cada quadro individualmente, preservando todas as fichas.
    for(const frame of pages){const target=frame.querySelector('.tv-queue-grid,.permanence-grid');bestFit(target,frame);}
    return pages;
  }
  return {paginate,reset};
}

// Fichas gerenciais: cada quadro recebe cartões inteiros, com cabeçalho repetido.
// Os nós originais são movidos (não clonados), inclusive durante o carregamento físico.
function groupPager(slide) {
  if (!slide.matches('.tv-group-performance')) return null;
  const grid=slide.querySelector('.group-performance-grid');
  const panel=grid?.parentElement, wrapper=panel?.parentElement;
  if(!grid||!wrapper||wrapper.parentElement!==slide) return null;
  const cards=[...grid.children].filter(el=>el.matches('.group-performance-card'));
  if(!cards.length) return null;
  const heading=[...panel.children].filter(el=>el!==grid);
  function reset(){grid.replaceChildren(...cards);panel.replaceChildren(...heading,grid);wrapper.replaceChildren(panel);slide.replaceChildren(wrapper);slide.classList.remove('tv-group-paginated');}
  function paginate(height){
    reset();slide.classList.add('tv-group-paginated');slide.style.minHeight='0px';wrapper.remove();
    const cols=Math.max(1,Math.min(cards.length,Math.floor((slide.clientWidth-40+10)/350)));
    const pages=[];let page, target;
    function newPage(){
      page=document.createElement('div');page.className='tv-group-frame';page.style.minHeight=height+'px';
      const host=wrapper.cloneNode(false), framePanel=panel.cloneNode(false);
      target=grid.cloneNode(false);target.style.gridTemplateColumns=`repeat(${cols},minmax(0,1fr))`;
      target.classList.toggle('tv-group-one-column',cols===1);
      framePanel.append(...heading.map(el=>el.cloneNode(true)),target);host.append(framePanel);page.append(host);slide.append(page);pages.push(page);
    }
    newPage();
    for(let i=0;i<cards.length;i+=cols){
      const row=cards.slice(i,i+cols);target.append(...row);
      const bottom=page.firstElementChild.getBoundingClientRect().bottom-page.getBoundingClientRect().top;
      if(bottom>height-12&&target.children.length>row.length){row.forEach(card=>card.remove());newPage();target.append(...row);}
    }
    return pages;
  }
  return {paginate,reset};
}

function reportPager(slide) {
  const host=slide.querySelector(':scope > [data-rel-tv],:scope > [data-tv-report]');
  const report=host?.querySelector(':scope > .rel-tv,:scope > .tv-report');
  if(!report)return null;
  const context=report.querySelector(':scope > .rel-tv-context');
  const panels=[...report.children].filter(child=>child!==context);
  if(!panels.length)return null;
  let pages=[], lastSize='';

  function paginate(height){
    slide.style.minHeight='0px';
    const size=slide.clientWidth+'x'+height;
    if(size===lastSize&&pages.every(frame=>frame.offsetHeight<=height+1))return pages;
    lastSize=size;
    slide.replaceChildren();
    slide.classList.add('tv-report-paginated');
    pages=[];
    function newPage(panel){
      const frame=document.createElement('div');
      frame.className=host.hasAttribute('data-rel-tv')?'tv-report-frame rel-tv-frame':'tv-report-frame';
      frame.style.minHeight=height+'px';
      const pageHost=host.cloneNode(false);
      const pageReport=report.cloneNode(false);
      const pagePanel=panel.cloneNode(true);
      if(context)pageReport.append(context.cloneNode(true));
      pageReport.append(pagePanel);
      pageHost.append(pageReport);
      frame.append(pageHost);
      slide.append(frame);
      pages.push(frame);
      return {frame,panel:pagePanel};
    }

    const rowSelector='[data-rel-tv-rows],[data-tv-report-rows]';
    const rowList=panel=>panel.matches(rowSelector)?panel:panel.querySelector(rowSelector);
    for(const panel of panels){
      const template=panel.cloneNode(true);
      const list=rowList(template);
      const rows=[...(list?.children||[])].filter(row=>!row.hasAttribute('data-rel-tv-repeat'));
      for(const row of rows)row.remove();
      if(!rows.length){newPage(template);continue;}
      for(let start=0;start<rows.length;){
        const {frame,panel:pagePanel}=newPage(template);
        const target=rowList(pagePanel), remaining=rows.slice(start);
        if(target.tagName==='OL' && start)target.start=start+1;
        target.append(...remaining);
        // Measure the batch together. Measuring after every insertion holds
        // up resizing large tables while the browser lays out each partial row set.
        const footer=frame.firstElementChild.getBoundingClientRect().bottom-target.getBoundingClientRect().bottom;
        const limit=frame.getBoundingClientRect().top+height-24-footer;
        const firstOverflow=remaining.findIndex(row=>row.getBoundingClientRect().bottom>limit);
        const kept=firstOverflow<0?remaining.length:Math.max(1,firstOverflow);
        for(const row of remaining.slice(kept))row.remove();
        start+=kept;
      }
    }
    return pages;
  }

  return {paginate};
}

export function frameAt(frames, top) {
  let current = 0;
  for (let index = 1; index < frames.length; index++) {
    if (top < (frames[index - 1].top + frames[index].top) / 2) break;
    current = index;
  }
  return frames[current];
}

export const tvPageKey = slide => slide.dataset.tvPage || slide.dataset.title;

export function mountTvLayout(deck, onLayout, restore) {
  const slides = [...deck.querySelectorAll(':scope > .tv-slide')];
  const pagers = new Map(slides.map(slide=>[slide,queuePager(slide)||groupPager(slide)]).filter(([,pager])=>pager));
  let frames = [], request = 0, lastSize = "";
  const mutations = new MutationObserver(schedule);
  const size = new ResizeObserver(schedule);
  function schedule() {
    if (!request) request = requestAnimationFrame(layout);
  }
  function layout() {
    request = 0;
    if (!deck.isConnected || !deck.clientHeight) return;
    mutations.disconnect();
    const oldTop = deck.scrollTop;
    const active = frames.length ? frameAt(frames, oldTop) : restore;
    const height = deck.clientHeight;
    const dimensions = deck.clientWidth + "x" + height;
    const resized = dimensions !== lastSize;
    lastSize = dimensions;
    deck.style.setProperty('--tv-frame-height', height + 'px');
    deck.querySelectorAll('.tv-card-spacer').forEach(spacer => spacer.remove());
    slides.forEach(slide => slide.style.minHeight = height + 'px');
    const result = [], counts = new Map();
    function addPages(slide, offsets) {
      const page = tvPageKey(slide);
      const firstPart = counts.get(page) || 0;
      offsets.forEach((top, index) => result.push({title: slide.dataset.title, section: slide.dataset.tvSection,
        page, part: firstPart + index, top}));
      counts.set(page, firstPart + offsets.length);
    }
    for (const slide of slides) {
      const pager = pagers.get(slide) || reportPager(slide);
      if(pager){
        pagers.set(slide, pager);
        const pages=pager.paginate(height);
        const offsets=pages.flatMap(page=>{
          const top=page.getBoundingClientRect().top-deck.getBoundingClientRect().top+deck.scrollTop;
          // Em viewport excepcionalmente baixo, manter acesso ao restante da ficha.
          const count=Math.max(1,Math.ceil(page.offsetHeight/height));
          return Array.from({length:count},(_,i)=>top+Math.min(i*height,Math.max(0,page.offsetHeight-height)));
        });
        addPages(slide, offsets);
        continue;
      }
      const executive = slide.matches('.tv-exec-overview,.tv-exec-performance,.tv-exec-groups');
      if (executive) slide.classList.remove('tv-exec-overflow');
      const executiveFits = executive && slide.scrollHeight <= height + 1 && [...slide.querySelectorAll('.exec-kpi,.exec-panel,.exec-group')].every(card=>card.scrollHeight <= card.clientHeight+1);
      if(executive && !executiveFits) slide.classList.add('tv-exec-overflow');
      // Nunca reduzir toda a tela: manter tipografia legível e paginar os painéis.
      const reliability=slide.querySelector('.rel-tv');
      if(reliability){
        reliability.style.removeProperty('zoom');
        const groups=reliability.querySelector('.rel-group-list');
        if(groups)groups.style.setProperty('--rel-group-cols',String(deck.clientWidth>=1450&&groups.children.length>8?2:1));
        // Cada bloco tem altura natural. Alinhar os blocos que cabem à próxima página.
        keepRowsTogether(reliability,slide.getBoundingClientRect().top,height);
      }
      const bounds = slide.getBoundingClientRect();
      if (!executiveFits && !['1','true'].includes(getComputedStyle(slide).getPropertyValue('--tv-fixed-overview').trim())) {
        for (const grid of slide.querySelectorAll(cardGrids)) {
          if (!grid.parentElement.closest(cardGrids)) keepRowsTogether(grid, bounds.top, height);
        }
      }
      const count = slide.matches('.tv-plant-slide,.tv-delivery-slide,.tv-box-single') ? 1 : Math.max(1, Math.ceil(slide.offsetHeight / height));
      slide.style.minHeight = count * height + 'px';
      const top = slide.offsetTop;
      addPages(slide, Array.from({length: count}, (_, part) => top + part * height));
    }
    for (const frame of result) frame.count = counts.get(frame.page);
    const unchanged = result.length === frames.length && result.every((frame,index) =>
      frame.top === frames[index].top && frame.page === frames[index].page && frame.title === frames[index].title);
    frames = result;
    const section = active ? frames.filter(frame => active.page ? frame.page === active.page :
      frame.section && active.section ? frame.section === active.section : frame.title === active.title) : [];
    const target = section[Math.min(active?.part || 0, section.length - 1)] || frames[0];
    deck.scrollTo({top: unchanged ? oldTop : target?.top || 0, behavior: 'instant'});
    mutations.observe(deck, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ['hidden', 'open']});
    onLayout(frames);
    // Após redimensionar, confirma os offsets novamente no próximo frame,
    // quando as alturas dependentes do viewport e a fonte já assentaram.
    if (resized) schedule();
  }
  size.observe(deck);
  layout();
  return () => {
    size.disconnect();
    mutations.disconnect();
    cancelAnimationFrame(request);
  };
}
