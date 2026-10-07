// Ordered, persisted ingestion. A temporary server failure must not discard
// later messages already acknowledged by the WhatsApp transport.
export function createInboxQueue({load,save,deliver,onError=()=>{},sleep=ms=>new Promise(r=>setTimeout(r,ms))}) {
  let rows=load(), running=null, stopped=false, blocked=false;
  async function drain() {
    while(rows.length && !stopped) {
      try {
        await deliver(rows[0]);
        const next=rows.slice(1);save(next);rows=next;
      } catch(error) {
        onError(error,rows.length);
        if(error.permanent) {blocked=true;return;} // Preserve the queue for a repaired restart.
        await sleep(30000);
      }
    }
  }
  const queue = {
    enqueue(payloads) {
      const ids=new Set(rows.map(row=>row.id));
      const added=payloads.filter(row=>!ids.has(row.id) && ids.add(row.id));
      if(rows.length+added.length>1000) throw new Error('Pending inbox capacity reached');
      const next=[...rows,...added];
      if(Buffer.byteLength(JSON.stringify(next))>4*1024*1024)throw new Error('Pending inbox byte limit reached');
      save(next);rows=next;
      this.start();
    },
    start() { if(!running && !blocked && !stopped) running=drain().finally(()=>{running=null;if(rows.length && !blocked && !stopped)queue.start();});return running; },
    stop() {stopped=true;},
    get pending(){return rows.length;},
  };
  return queue;
}
