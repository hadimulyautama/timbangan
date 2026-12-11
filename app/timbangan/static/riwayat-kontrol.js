/* Panduan berbagi kerangka tampilan. Form GET asli tidak diintersep. */
(() => {
  // Form GET tanpa nomor halaman mengulang dari halaman pertama. Tidak
  // memuat halaman berikutnya sebelum dipilih dan tidak menyimpan transaksi.
  const ukuran=document.querySelector('[data-rh-page-size]');
  if(ukuran&&typeof ukuran.requestSubmit==='function'){
    ukuran.querySelector('select').addEventListener('change',()=>ukuran.requestSubmit());
    ukuran.querySelector('[data-rh-page-size-submit]').hidden=true;
  }
  // Penyegaran Native memorf atribut dari HTML server. Pasang ulang hanya
  // kontrol ini; lepas listener lama agar simpul yang dipertahankan tidak
  // menukar panel dua kali setelah beberapa pembaruan.
  let lepaskan=()=>{};
  function pasangKontrol(){
    lepaskan();
    const listeners=[];
    const on=(node,type,fn)=>{node.addEventListener(type,fn);listeners.push(()=>node.removeEventListener(type,fn));};
    lepaskan=()=>listeners.forEach(off=>off());
    const filter=document.querySelector('#rh-filters'),trigger=document.querySelector('[data-rh-filter]');
    if(filter&&trigger){
      trigger.hidden=false;filter.querySelector('summary').hidden=true;
      trigger.setAttribute('aria-controls',filter.id);
      const sync=()=>trigger.setAttribute('aria-expanded',String(filter.open));
      on(trigger,'click',()=>{filter.open=!filter.open;sync();});
      on(filter,'toggle',sync);sync();
    }
    const dialog=document.querySelector('#rh-panduan'),button=document.querySelector('[data-rh-guide]');
    const fallback=document.querySelector('[data-rh-guide-fallback]');
    const content=fallback?.querySelector('[data-rh-guide-content]')||dialog?.querySelector('[data-rh-guide-content]');
    if(!dialog||!button||!fallback||!content)return;
    if(typeof dialog.showModal!=='function'){button.hidden=true;fallback.hidden=false;return;}
    dialog.querySelector('[data-rh-guide-slot]').append(content);
    fallback.hidden=true;button.hidden=false;
    button.setAttribute('aria-controls',dialog.id);button.setAttribute('aria-haspopup','dialog');
    on(button,'click',()=>dialog.showModal());
    on(dialog.querySelector('[data-rh-close]'),'click',()=>dialog.close());
    on(dialog,'close',()=>button.focus());
  }
  window.addEventListener('teraflow:data',pasangKontrol);
  window.addEventListener('pageshow',pasangKontrol);
  window.addEventListener('pagehide',()=>lepaskan());
  pasangKontrol();
})();

/* Kartu ponsel dibaca bertahap. Hanya satu GET halaman aktif berikutnya,
 * tanpa prefetch arsip atau menyalin skrip/form tulis dari respons baru. */
(() => {
  let hentikan=()=>{};
  function pasang(){
  hentikan();
  const nav=document.querySelector('.rh-pagination'),more=document.querySelector('[data-rh-more]');
  const table=document.querySelector('.rh-table tbody'),form=document.querySelector('#form-hapus-massal');
  if(!nav||!more||!table||!window.IntersectionObserver||!matchMedia('(max-width:1199px)').matches)return;
  const status=more.querySelector('[data-rh-more-status]'),button=more.querySelector('[data-rh-load-more]');
  const context=nav.dataset.rhContext,version=document.documentElement.dataset.versi;
  const initial=location.pathname+location.search,size=Number(nav.dataset.rhSize),total=Number(nav.dataset.rhTotal);
  const first=Number(nav.dataset.rhPage),seen=new Set(Array.from(table.querySelectorAll('.rh-item'),r=>r.dataset.riwayatId));
  let last=Number(nav.dataset.rhLoaded||first),link=nav.hasAttribute('data-rh-next')?nav.dataset.rhNext:nav.querySelector('[rel=next]')?.href;
  let busy=false,failed=false,scrolled=false,controller,aktif=true;
  const changed=()=>!aktif||location.pathname+location.search!==initial;
  function hasDraft(){
    return !!form?.querySelector('[data-baris-pilih]:checked,details[open]')||
      Array.from(form?.querySelectorAll('textarea,[name=konfirmasi]')||[]).some(n=>n.value.trim());
  }
  function ready(){
    if(!aktif)return;
    more.hidden=false;
    button.disabled=busy||!link||hasDraft();
    if(!link){status.textContent='Semua hasil filter sudah ditampilkan.';button.hidden=true;}
    else if(hasDraft())status.textContent='Selesaikan pilihan atau isian tindakan sebelum memuat kartu berikutnya.';
  }
  async function load(){
    if(busy||!link||changed()||!matchMedia('(max-width:1199px)').matches||hasDraft())return ready();
    const target=new URL(link,location.href);
    if(target.origin!==location.origin||target.pathname!==location.pathname)return;
    busy=true;failed=false;controller=new AbortController();button.disabled=true;
    status.textContent='Memuat kartu berikutnya…';
    const timeout=setTimeout(()=>controller.abort(),15000);
    try{
      const r=await fetch(target.href,{credentials:'same-origin',cache:'no-store',signal:controller.signal});
      if(changed())return;
      if(r.redirected||!r.ok)throw Error('Kartu berikutnya belum dapat dibaca.');
      const doc=new DOMParser().parseFromString(await r.text(),'text/html');
      if(changed())return;
      const next=doc.querySelector('.rh-pagination'),rows=Array.from(doc.querySelectorAll('.rh-table tbody .rh-item'));
      if(!next||next.dataset.rhContext!==context||doc.documentElement.dataset.versi!==version||
         Number(next.dataset.rhPage)!==last+1||Number(next.dataset.rhSize)!==size||Number(next.dataset.rhTotal)!==total||
         !rows.length||rows.length>size||rows.some(row=>seen.has(row.dataset.riwayatId)))
        throw Error('Daftar atau sesi berubah. Muat ulang untuk membaca hasil terbaru.');
      if(hasDraft())throw Error('Pilihan atau isian tindakan sedang berubah. Selesaikan dahulu, lalu Coba lagi.');
      for(const row of rows){
        const copy=document.importNode(row,true);
        copy.querySelectorAll('[data-baris-pilih]').forEach(n=>n.checked=false);
        seen.add(row.dataset.riwayatId);table.append(copy);
      }
      last++;link=next.querySelector('[rel=next]')?.href;
      nav.dataset.rhLoaded=String(last);nav.dataset.rhNext=link||'';
      nav.querySelector('[data-rh-range]').textContent=`${(first-1)*size+1}–${Math.min(last*size,total)} dari ${total} transaksi`;
      status.textContent=`${rows.length} kartu ditambahkan. Gulir untuk melanjutkan.`;
      window.dispatchEvent(new CustomEvent('teraflow:data',{detail:{riwayatAppend:true}}));
    }catch(e){
      if(!changed()){failed=true;status.textContent=e.name==='AbortError'?'Pembacaan terlalu lama. Coba lagi.':e.message;button.textContent='Coba lagi';}
    }finally{clearTimeout(timeout);busy=false;ready();}
  }
  const observer=new IntersectionObserver(entries=>{
    if(entries.some(e=>e.isIntersecting)&&scrolled&&!failed)load();
  },{rootMargin:'120px 0px'});
  // Tidak memuat kelompok lain hanya karena daftar pertama pendek.
  function gulir(){
    scrolled=true;
    const rect=more.getBoundingClientRect();
    if(rect.top<innerHeight+120&&rect.bottom>0&&!failed)load();
  }
  function coba(){failed=false;load();}
  document.addEventListener('scroll',gulir,{passive:true,capture:true});
  button.addEventListener('click',coba);
  form?.addEventListener('change',ready);form?.addEventListener('input',ready);
  hentikan=()=>{
    aktif=false;controller?.abort();observer.disconnect();
    document.removeEventListener('scroll',gulir,true);button.removeEventListener('click',coba);
    form?.removeEventListener('change',ready);form?.removeEventListener('input',ready);
  };
  nav.classList.add('rh-infinite');
  nav.querySelector('[data-rh-size-unit]').textContent='kartu per muat';
  ready();observer.observe(more);
  }
  // Pembaruan native dapat memorf daftar kembali ke halaman URL asal.
  // Ambil ulang node, total dan cursor; respons lama tidak boleh memasang data.
  window.addEventListener('teraflow:data',e=>{if(!e.detail?.riwayatAppend)pasang();});
  window.addEventListener('pagehide',()=>hentikan());
  window.addEventListener('pageshow',pasang);
  pasang();
})();
