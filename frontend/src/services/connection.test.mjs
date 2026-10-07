import assert from 'node:assert/strict';
import test from 'node:test';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
function setup(healthy) {
 const changes=[], calls=[], exports={}; let attempts=0;
 const offline={cachedResponse:()=>undefined,saveResponse:()=>{},clearOffline:()=>{},reportConnection:value=>changes.push(value)};
 const fetch=async (url)=>{calls.push(url);if(url.endsWith('/api/health/'))return {ok:healthy};if(++attempts===1)throw new Error('transient');return {ok:true,headers:{get:()=> 'application/json'},json:async()=>({pending_count:2})};};
 const source=readFileSync(new URL('./api.ts',import.meta.url),'utf8').replaceAll('import.meta.env.VITE_CUE_API_ORIGIN','"https://cue.example"');
 vm.runInNewContext(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText,{exports,require:()=>offline,fetch,navigator:{onLine:true},window:{setTimeout,clearTimeout},AbortController,DOMException,Date,URLSearchParams,clearTimeout});
 return {api:exports.api,changes,calls};
}
test('transient request failure verifies connectivity and retries without an offline warning',async()=>{
 const h=setup(true);assert.equal((await h.api.getInboxCount()).pending_count,2);
 assert.equal(h.calls.filter(url=>url.endsWith('/api/inbox/count/')).length,2);
 assert.equal(h.calls.filter(url=>url.endsWith('/api/health/')).length,1);
 assert.ok(h.changes.every(Boolean));
});
test('unreachable health check confirms connection failure',async()=>{
 const h=setup(false);await assert.rejects(h.api.getInboxCount());assert.deepEqual(h.changes,[false]);
});

