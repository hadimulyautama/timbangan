/** Read-only compatibility gate. Existing Native code alone owns drafts and
 * queued writes. Do not create/upgrade a DB, render/copy payloads, delete rows,
 * or send queued work from this standalone read application. */
export async function requiresNative(actor:string):Promise<boolean>{
 if(!/^[1-9][0-9]*$/.test(actor))return true;
 try{const old=JSON.parse(localStorage.getItem('timbangan-antrean')||'[]');if(!Array.isArray(old)||old.length)return true;}catch{return true;}
 if(!('indexedDB' in globalThis))return true;
 try{if(typeof indexedDB.databases==='function'&&!(await indexedDB.databases()).some(d=>d.name==='timbangan-luring-v2'))return false;}catch{return true;}
 return new Promise(resolve=>{
  let missing=false,done=false;let db:IDBDatabase|undefined;
  const finish=(needed:boolean)=>{if(done)return;done=true;db?.close();resolve(needed);};
  const timeout=setTimeout(()=>finish(true),1500);
  let open:IDBOpenDBRequest;
  try{open=indexedDB.open('timbangan-luring-v2');}catch{clearTimeout(timeout);finish(true);return;}
  open.onupgradeneeded=()=>{missing=true;open.transaction?.abort();};
  open.onerror=(event)=>{event.preventDefault();clearTimeout(timeout);finish(!missing);};
  open.onblocked=()=>{clearTimeout(timeout);finish(true);};
  open.onsuccess=()=>{
   db=open.result;if(done){db.close();return;}
   if(!db.objectStoreNames.contains('draf')||!db.objectStoreNames.contains('kiriman')){clearTimeout(timeout);finish(true);return;}
   try{
    const tx=db.transaction(['draf','kiriman'],'readonly');let needed=false;
    for(const store of ['draf','kiriman']){
     const cursor=tx.objectStore(store).openCursor();
     cursor.onsuccess=()=>{const c=cursor.result;if(!c)return;
      // Only inspect legacy owner/status metadata. Payload stays in its store.
      if(c.value.akun===actor&&(store==='draf'||c.value.status!=='terkirim'))needed=true;
      if(!needed)c.continue();
     };
    }
    tx.oncomplete=()=>{clearTimeout(timeout);finish(needed);};
    tx.onerror=tx.onabort=()=>{clearTimeout(timeout);finish(true);};
   }catch{clearTimeout(timeout);finish(true);}
  };
 });
}
