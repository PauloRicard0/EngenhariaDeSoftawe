/* Formatos 3D dos equipamentos na Oficina.
   Uma só fonte para dois usos: o formato automático (pelo nome do equipamento e da classe), usado pela cena 3D e pela
   tela de Administração, e o desenho lateral que mostra cada formato nas listas de escolha. As chaves são as mesmas de
   office_catalog.MODELS (servidor) e de office.js (cena). */

const plain=value=>String(value??'').normalize('NFD').replace(/\p{M}/gu,'').toLowerCase();

export function specialEquipmentModel(...names){
 const text=plain(names.join(' '));
 if(/\barea (?:de )?vivencia\b/.test(text))return 'shelter';
 if(/aplicador.*(?:vinhaca|nonino)|vinhaca.*aplicador/.test(text))return 'applicator';
 if(/tanque.*vinhaca|vinhaca.*tanque/.test(text))return 'vinasse-tank';
 return '';
}

/** Formato escolhido pelo nome quando ninguém definiu um em Administração. */
export function autoModel(...names){
 const text=plain(names.join(' '));
 return specialEquipmentModel(...names)||(/\b(pipa|comboio|calda|tanque)\b/.test(text)?'tanker':text.includes('colhed')?'combine':text.includes('caminh')?'truck':
  text.includes('bomba')?'pump':text.includes('carretel')?'reel':
  /reboq|transbord/.test(text)?'trailer':/carrega|escava|niveladora/.test(text)?'loader':
  /veicul|\bcarros?\b|picape|pickup|utilitari/.test(text)?'car':/\bmoto(s|cicletas?)?\b/.test(text)?'bike':'tractor');
}

const wheel=(x,y=40,r=6)=>`<circle cx="${x}" cy="${y}" r="${r}"/><circle cx="${x}" cy="${y}" r="${r*.42}" fill="var(--surface,#fff)"/>`;
const glass=shape=>shape.replace(/\/>/g,' fill="var(--surface,#fff)" fill-opacity=".72"/>');

// Vista lateral, frente para a direita. Desenhos simples: servem para reconhecer o formato, não para medir.
const drawings={
 tractor:`<rect x="34" y="18" width="38" height="14" rx="2"/><rect x="14" y="8" width="24" height="24" rx="2"/>
  ${glass('<rect x="18" y="12" width="14" height="10" rx="1"/>')}<rect x="62" y="6" width="3" height="14"/>${wheel(25,35,11)}${wheel(70,38,7)}`,
 truck:`<rect x="4" y="12" width="52" height="24" rx="2"/><rect x="58" y="16" width="28" height="20" rx="3"/>
  ${glass('<rect x="70" y="19" width="13" height="9" rx="1"/>')}<rect x="3" y="35" width="84" height="4"/>${wheel(16)}${wheel(34)}${wheel(72)}`,
 tanker:`<rect x="4" y="10" width="54" height="26" rx="13"/><rect x="58" y="16" width="28" height="20" rx="3"/>
  ${glass('<rect x="70" y="19" width="13" height="9" rx="1"/>')}<rect x="3" y="35" width="84" height="4"/><rect x="27" y="6" width="8" height="5" rx="1"/>${wheel(16)}${wheel(34)}${wheel(72)}`,
 trailer:`<rect x="6" y="14" width="74" height="18" rx="2"/><rect x="4" y="12" width="78" height="4" rx="1"/><rect x="78" y="30" width="14" height="3"/>
  ${wheel(36,38,7)}${wheel(54,38,7)}`,
 loader:`<rect x="26" y="18" width="36" height="16" rx="2"/><rect x="28" y="6" width="22" height="14" rx="2"/>
  ${glass('<rect x="32" y="9" width="13" height="8" rx="1"/>')}<polygon points="58,20 84,28 84,32 58,28"/><polygon points="80,26 94,26 94,42 78,40"/>${wheel(34,37,9)}${wheel(60,37,9)}`,
 combine:`<rect x="12" y="10" width="46" height="24" rx="3"/><rect x="58" y="8" width="20" height="18" rx="2"/>
  ${glass('<rect x="63" y="11" width="12" height="9" rx="1"/>')}<polygon points="14,10 4,2 8,0 18,8"/><rect x="74" y="34" width="20" height="6" rx="1"/>${wheel(28,36,10)}${wheel(66,38,7)}`,
 pump:`<rect x="6" y="36" width="84" height="5"/><rect x="12" y="16" width="36" height="20" rx="6"/><circle cx="66" cy="26" r="13"/>
  <circle cx="66" cy="26" r="5" fill="var(--surface,#fff)"/><rect x="63" y="4" width="6" height="10"/><rect x="48" y="24" width="8" height="5"/>`,
 reel:`<circle cx="44" cy="24" r="19"/><circle cx="44" cy="24" r="7" fill="var(--surface,#fff)"/><circle cx="44" cy="24" r="13" fill="none" stroke="var(--surface,#fff)" stroke-width="2"/>
  <rect x="6" y="38" width="84" height="3"/>${wheel(20,40,5)}${wheel(70,40,5)}`,
 car:`<rect x="6" y="24" width="84" height="13" rx="4"/><polygon points="26,24 36,10 62,10 74,24"/>
  ${glass('<polygon points="31,23 38,13 48,13 48,23"/><polygon points="52,23 52,13 61,13 68,23"/>')}${wheel(26,38,7)}${wheel(70,38,7)}`,
 bike:`<g fill="none" stroke="currentColor" stroke-width="3.5"><circle cx="22" cy="34" r="9"/><circle cx="74" cy="34" r="9"/>
  <path d="M22 34 L38 22 L58 22 L74 34 M60 22 L66 10 M62 10 L74 8"/></g><rect x="40" y="14" width="16" height="9" rx="3"/><rect x="26" y="19" width="18" height="4" rx="2"/><rect x="40" y="26" width="14" height="10" rx="2"/>`,
 shelter:`<rect x="69" y="9" width="14" height="28"/><path d="M6 14 18 7h68v5H17L6 19z"/><rect x="12" y="35" width="71" height="4"/>
  <path d="M15 15h3v22h-3zM36 12h3v26h-3zM56 12h3v26h-3zM15 25h52v3H15zM16 30h51v3H16zM81 36l12-5v3l-12 6z"/>${wheel(31,39,6)}${wheel(47,39,6)}`,
 applicator:`<rect x="14" y="33" width="75" height="5"/><rect x="31" y="18" width="46" height="15" rx="5"/><path d="M39 17V5h2v12zm15 0V5h2v12zm19 0V5h2v12zM39 6h36v3H39zM39 11h36v2H39z"/>
  <path d="M7 23c6-15 16-15 18-7l5 17M18 29h62" fill="none" stroke="currentColor" stroke-width="3"/>${wheel(45)}${wheel(61)}${wheel(77)}`,
 'vinasse-tank':`<rect x="7" y="10" width="78" height="25" rx="12"/><rect x="38" y="6" width="10" height="5" rx="1"/>
  <path d="M5 32h87v5H5zM17 36h4v8h-4z"/>${wheel(54)}${wheel(69)}`,
 generic:`<rect x="18" y="12" width="54" height="24" rx="2"/><rect x="15" y="8" width="60" height="5" rx="1"/><rect x="36" y="2" width="18" height="7" rx="1"/>
  <rect x="6" y="30" width="12" height="3"/>${wheel(28,40,5)}${wheel(62,40,5)}`,
};

/** Desenho lateral (SVG inline, na cor do texto) de um formato 3D. */
export function shapeSvg(kind,label=''){
 const body=drawings[kind]||drawings.generic;
 return `<svg class="shape-art" viewBox="0 0 96 48" fill="currentColor" role="img" aria-label="${String(label).replace(/[<>&"]/g,'')||'Formato 3D'}">${body}</svg>`;
}
