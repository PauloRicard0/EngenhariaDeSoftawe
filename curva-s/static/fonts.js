/* Fontes disponíveis para os textos da planta (3D e 2D). Só pilhas locais: a rede da fábrica pode não ter acesso a fontes da internet.
   As chaves são as mesmas de office_catalog.FONTS no servidor. */
export const FONT_STACKS={
 sans:'"Segoe UI",system-ui,sans-serif',
 condensed:'Bahnschrift,"Arial Narrow","Roboto Condensed",sans-serif',
 humanist:'Candara,Calibri,"Gill Sans",sans-serif',
 rounded:'"Trebuchet MS","Segoe UI",sans-serif',
 serif:'Georgia,"Times New Roman",serif',
 mono:'Consolas,"Cascadia Mono",monospace'
};
export const FONT_NAMES={sans:'Padrão do sistema',condensed:'Condensada',humanist:'Humanista',rounded:'Arredondada',serif:'Com serifa',mono:'Monoespaçada'};
export const WEIGHTS=[[500,'Média'],[600,'Seminegrito'],[700,'Negrito'],[800,'Extranegrito'],[900,'Preto']];
export const defaultStyle={font:'sans',weight:800,scale:1,color:'auto',outline:'auto',uppercase:true,
 plates:true,percent:true,technicians:true,machines:true,shadows:true,
 palette:'auto',background:'auto',base:'auto',floor:'auto',building:'auto',structure:'auto',blocked:'auto'};
/* Cores gerais da planta (as mesmas chaves de office_catalog.SCENE_COLORS). */
export const SCENE_COLORS=[['background','Fundo da cena','Atrás da oficina'],['base','Base da planta','Laje sob todos os boxes'],
 ['floor','Piso das áreas','Piso dos boxes e das vias'],['building','Prédio','Paredes e telhado'],
 ['structure','Rampas e bancadas','Estruturas metálicas'],['blocked','Área indisponível','Áreas bloqueadas']];
export const PALETTE_NAMES={auto:'Seguir Layout e aparência',system:'Tema do sistema',blue:'Azul',sand:'Areia',graphite:'Grafite'};
export const isHex=value=>/^#[0-9a-f]{6}$/i.test(value||'');
