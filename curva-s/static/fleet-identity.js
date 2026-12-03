// The authorized state is replaced on refresh, profile changes and database switches.
const indexes = new WeakMap();
export const missingEquipmentName = 'Nome do equipamento não cadastrado';

export function equipmentName(state, fleet, fallback = '') {
 let names = indexes.get(state);
 if (!names) {
  names = new Map();
  for (const rows of [state.config?.equipment, state.tasks, state.baseline?.plan?.rows]) {
   for (const row of rows || []) {
    if (row.archived || row.fleet == null) continue;
    const key = String(row.fleet);
    if (names.has(key)) continue;
    const name = row.equipment?.trim();
    if (name) names.set(key, name);
   }
  }
  indexes.set(state, names);
 }
 return names.get(String(fleet)) || fallback?.trim() || '';
}
