import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const src=readFileSync(new URL('../static/performance.js',import.meta.url),'utf8');
const {performanceView}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'));
const value={sampled_at:'2026-11-26T00:00:00Z',uptime_seconds:10000,users_recent:18,editors_recent:5,mean_ms:125,p95_ms:310,requests:220,conflicts:2,database_busy:1,errors_5xx:1,rss_bytes:104857600,connections:4,worker_limit:24,cpu_pct:11.5,active_requests:3,queue_limit:64,rejected_total:0,requests_total:450,disconnects:0,unauthorized:0,slow_routes:[{route:'/api/state',count:20,mean_ms:128,errors:0}],security:{transport:'iis',secure_cookie:true,password_hash:'PBKDF2-SHA256',latest_local_backup:'2026-11-25'}};
const view=performanceView(value);assert.match(view,/Usuários ativos/);assert.match(view,/18/);assert.match(view,/125 ms/);assert.match(view,/4\/24/);assert.match(view,/25\/11\/2026/);assert.match(view,/Não verificada/);assert.doesNotMatch(view,/NaN|undefined/);
const empty=performanceView({...value,mean_ms:null,p95_ms:null,cpu_pct:null,rss_bytes:null,slow_routes:[],security:{...value.security,transport:'local_http',secure_cookie:false,latest_local_backup:null}});assert.match(empty,/HTTP local/);assert.match(empty,/Nenhuma localizada/);assert.doesNotMatch(empty,/NaN|undefined/);
const injected=performanceView({...value,slow_routes:[{route:'<script>alert(1)</script>',count:1,mean_ms:1,errors:0}]});assert.doesNotMatch(injected,/<script>/);
if(process.argv[2])process.stdout.write(view);else console.log('OK: métricas, ausência de dados, estados de segurança e escape de HTML');
