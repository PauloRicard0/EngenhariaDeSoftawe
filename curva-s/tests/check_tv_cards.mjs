import assert from 'node:assert/strict';
import {cardSettings,CARD_LIMITS} from '../static/tv-preferences.js';
assert.deepEqual(cardSettings().limits,CARD_LIMITS);
let cfg=cardSettings({limits:{webQueue:4,tvQueue:9,tvStay:100},fields:{queue:{progress:false},permanence:{technicians:false}}});
assert.equal(cfg.limits.webQueue,4);assert.equal(cfg.limits.tvQueue,9);assert.equal(cfg.limits.tvStay,60);
assert.equal(cfg.fields.queue.progress,false);assert.equal(cfg.fields.permanence.progress,true);assert.equal(cfg.fields.permanence.technicians,false);
console.log('Limites e visibilidade de cartões: OK');
