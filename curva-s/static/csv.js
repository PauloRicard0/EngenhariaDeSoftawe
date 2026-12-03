// Células para planilhas com separador de ponto e vírgula e decimal brasileiro.
export function csvCell(value){
 if(typeof value==='number')return '"'+String(value).replace('.',',')+'"';
 let text=String(value??'');
 if(/^\s*[=+@-]|^[\t\r\n]/.test(text))text="'"+text;
 return '"'+text.replaceAll('"','""')+'"';
}
