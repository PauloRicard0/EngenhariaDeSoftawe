import {specialEquipmentModel} from './office-shapes.js';

const specialIcons={
 shelter:'42_area_vivencia',
 applicator:'43_aplicador_vinhaca_nonino',
 'vinasse-tank':'44_tanque_vinhaca'
};
const fleetIcons=[
 [/eletrobomba|casa de vinhaca/,'12_eletrobomba_casa_vinhaca'],
 [/motobomba/,'02_motobomba_tca_10_12'],
 [/colhedora|colheitadeira/,'01_colhedora_cana_john_deere'],
 [/carretel/,'09_carretel_irrigabras'],
 [/transbord|autodescarregavel tasi/,'03_transbordo_santa_izabel_22t'],
 [/reboqu/,'10_reboque_canavieiro'],
 [/motoniveladora/,'07_motoniveladora_caterpillar'],
 [/retroescavadeira/,'16_retroescavadeira'],
 [/escavadeira/,'08_escavadeira_caterpillar'],
 [/pulverizador|uniport/,'17_pulverizador'],
 [/carregadeira de cana/,'18_carregadeira_cana'],
 [/carregadeira/,'06_pa_carregadeira_l60w'],
 [/basculante/,'04_caminhao_atego_2730_basculante'],
 [/\bbau\b/,'19_caminhao_bau'],
 [/\bpipa\b/,'20_caminhao_pipa'],
 [/munck|guindauto/,'21_caminhao_munck'],
 [/\bprancha\b/,'22_caminhao_prancha'],
 [/\bcomboio\b/,'23_caminhao_comboio'],
 [/\bcalda\b/,'24_caminhao_calda'],
 [/trator leve/,'13_trator_leve'],
 [/trator medio/,'14_trator_medio'],
 [/trator pesado/,'15_trator_pesado'],
];
const boxIcons=[
 [/\barea (?:de )?vivencia\b/,'42_area_vivencia'],
 [/ar[ -]?condicionado|climatizacao/,'05_oficina_ar_condicionado'],
 [/borrach|rodante|pit[ -]?stop/,'11_pit_stop_borracharia'],
 [/eletrobomba|casa de vinhaca/,'40_box_eletrobomba'],
 [/motobomba/,'36_box_motobomba'],
 [/colhedora|colheitadeira/,'35_box_colhedora'],
 [/carretel/,'34_box_carretel'],
 [/transbord/,'39_box_transbordos'],
 [/reboqu/,'38_box_reboques'],
 [/caminh/,'33_box_caminhoes'],
 [/maquina|tratores/,'37_box_maquinas'],
 [/caldeiraria|estrutural|solda/,'29_box_caldeiraria'],
 [/eletric/,'28_box_eletrica'],
 [/lubrific|lavagem/,'30_box_lubrificacao'],
 [/pintura/,'31_box_pintura'],
 [/externo|patio/,'32_box_externo'],
 [/mecanic|principal/,'27_box_mecanica'],
];
const normalize=value=>String(value??'').normalize('NFD').replace(/\p{Diacritic}/gu,'').toLowerCase();
// Ícones do catálogo (NN_nome) ou próprios, enviados em Administração (u-xxxxxxxxxx, servidos pela API com sessão).
export const officeArt=key=>/^[0-9]{2}_[a-z0-9_]+$/.test(String(key??''))?'/office-icons/'+key+'.webp':/^u-[a-z0-9]{10}$/.test(String(key??''))?'/api/office-asset?id='+key:'';
function matchIcon(rules,...values){
 for(const value of values){
  const text=normalize(value);
  const match=rules.find(([pattern])=>pattern.test(text));
  if(match)return match[1];
 }
}
// Ícones definidos por classe em Administração. A escolha da própria frota vale mais que a da classe.
let classLooks={};
export const setClassLooks=value=>{classLooks=value&&typeof value==='object'?value:{};};
export const classLook=name=>classLooks[name]||{};
export function fleetArt(row,{byClass=true}={}){
 const chosen=officeArt(row.office_icon)||(byClass?officeArt(classLook(row.class).icon):'');
 if(chosen)return chosen;
 const special=specialIcons[specialEquipmentModel(row.equipment,row.class)];
 if(special)return officeArt(special);
 const match=matchIcon(fleetIcons,row.class,row.equipment,row.group);
 if(match)return officeArt(match);
 const text=normalize([row.class,row.equipment,row.group].join(' '));
 if(/caminh/.test(text))return officeArt('25_caminhao_servico');
 if(/trator/.test(text))return officeArt('14_trator_medio');
 return officeArt('26_equipamento_servico');
}
export function boxArt(box){
 return officeArt(box.office_icon)||officeArt(box.plantIcon)||
  officeArt(matchIcon(boxIcons,box.id,box.kind,box.name)||'41_box_servico');
}
