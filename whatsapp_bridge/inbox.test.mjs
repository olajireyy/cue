import test from 'node:test';
import assert from 'node:assert/strict';
import {createInboxQueue} from './inbox.mjs';
import {incomingBatch} from './session.mjs';
test('burst is saved in order and retried without discarding later messages',async()=>{
 let stored=[],failed=false;const delivered=[];
 const queue=createInboxQueue({load:()=>[],save:rows=>{stored=structuredClone(rows)},sleep:async()=>{},deliver:async row=>{if(row.id==='b'&&!failed){failed=true;throw new Error('temporary')}delivered.push(row.id)}});
 queue.enqueue([{id:'a'},{id:'b'},{id:'c'}]);await queue.start();
 assert.deepEqual(delivered,['a','b','c']);assert.deepEqual(stored,[]);
});
test('restart recovers queued messages and duplicate provider IDs are ignored',async()=>{
 let stored=[{id:'a'},{id:'b'}];const delivered=[];
 const queue=createInboxQueue({load:()=>stored,save:rows=>{stored=structuredClone(rows)},deliver:async row=>delivered.push(row.id)});
 queue.enqueue([{id:'b'},{id:'c'}]);await queue.start();assert.deepEqual(delivered,['a','b','c']);
});
test('permanent failure retains messages for recovery instead of dropping the queue',async()=>{
 let stored=[];const queue=createInboxQueue({load:()=>[],save:rows=>{stored=structuredClone(rows)},deliver:async()=>{throw Object.assign(new Error('bad auth'),{permanent:true})}});
 queue.enqueue([{id:'a'},{id:'b'}]);await queue.start();assert.equal(stored.length,2);
});
test('recent append batches are accepted without replaying old history',()=>{
 const message=(id,time)=>({key:{remoteJid:'123@s.whatsapp.net',id},messageTimestamp:time,message:{conversation:'Meeting tomorrow at 5pm'}});
 assert.deepEqual(incomingBatch([message('old',10),message('new',101),message('next',102)],'append',100).map(x=>x.id),['123@s.whatsapp.net:new','123@s.whatsapp.net:next']);
});
test('instance replacement restores server queue without local files and drains to empty', async () => {
  let durableStored = [{ id: 'restored-1', text: 'Meeting 1' }, { id: 'restored-2', text: 'Meeting 2' }];
  const delivered = [];
  let localStored = [];
  const queue = createInboxQueue({
    load: () => localStored,
    save: rows => {
      localStored = structuredClone(rows);
      durableStored = structuredClone(rows);
    },
    deliver: async row => delivered.push(row.id),
  });
  queue.enqueue(durableStored);
  await queue.start();
  assert.deepEqual(delivered, ['restored-1', 'restored-2']);
  assert.deepEqual(localStored, []);
  assert.deepEqual(durableStored, []);
});

