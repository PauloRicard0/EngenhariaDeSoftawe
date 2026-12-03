/* All permitted pages are visible by default. Menu visibility is a global
 * administrator preference, not an access-control boundary. */
import {PAGE_TITLES} from './page-registry.js';
export const OPTIONAL_MODULES=Object.fromEntries(Object.entries(PAGE_TITLES).filter(([id])=>!['settings','layout'].includes(id)));
export function visibleRoutes(links,active,modules={}){
 return links.filter(([id])=>!Object.hasOwn(OPTIONAL_MODULES,id)||modules[id]!==false);
}
export function navigationLinks(links,active,render){return links.map(render).join('');}
