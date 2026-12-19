import {installViewportShell} from '../../../app/timbangan/static/viewport-shell.js';
import '../../../app/timbangan/static/viewport-shell.css';
import {createContext,useContext,useEffect,useLayoutEffect,useRef,useState,type ReactNode,type KeyboardEvent} from 'react';
export type ShellContext={nama:string;peran:string;scope?:string;navigasi:{href:string;label:string}[]};
const SIZE_KEY='hmu.sidebar.lebar.timbangan',THEME_KEY='pd.tema.timbang';
const labels:Record<string,string>={'/timbangan/':'Beranda','/timbangan/tiket':'Tiket Aktif','/timbangan/transaksi':'Riwayat Timbang','/timbangan/laporan':'Laporan & Pemeriksaan','/timbangan/pengaturan':'Pengaturan'};
const icons:Record<string,string>={'/timbangan/':'M3 10l9-7 9 7v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M9 22V12h6v10','/timbangan/tiket':'M3 7h18v4a2 2 0 0 0 0 4v3H3v-3a2 2 0 0 0 0-4z M13 7v13','/timbangan/transaksi':'M4 4h16v16H4z M8 9h8 M8 13h8 M8 17h5','/timbangan/laporan':'M4 20V10 M10 20V4 M16 20v-7 M22 20H2','/timbangan/pengaturan':'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6 M4 12a8 8 0 0 1 .5-2.8L2.8 7.5l2-3.4 2.2.9A8 8 0 0 1 9.6 3.6L10 1.3h4l.4 2.3a8 8 0 0 1 2.6 1.4l2.2-.9 2 3.4-1.7 1.7A8 8 0 0 1 20 12 M20 12a8 8 0 0 1-.5 2.8l1.7 1.7-2 3.4-2.2-.9a8 8 0 0 1-2.6 1.4L14 22.7h-4l-.4-2.3a8 8 0 0 1-2.6-1.4l-2.2.9-2-3.4 1.7-1.7A8 8 0 0 1 4 12'};

export function sidebarWidth(value:string|null){const n=Number(value);return Number.isFinite(n)&&n>0?Math.max(220,Math.min(420,Math.round(n))):226;}
function preference(key:string){try{return localStorage.getItem(key);}catch{return null;}}
function Icon({href}:{href:string}){return <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={icons[href]||icons['/timbangan/']}/></svg>;}
/** Canonical base.html structure and CSS; authenticated navigation is the
 * allowlist. This frame owns appearance only, never business/query state. */
export type ShellConfig={context?:ShellContext;activePath:string;title:string;subtitle:string;openTickets?:number;wide?:boolean;backHref?:string;backLabel?:string;breadcrumbItems?:{label:string;href?:string}[];pageKind?:'detail';loading?:boolean};
export const ShellRegistry=createContext<((config:ShellConfig)=>void)|null>(null);
export function TeraFlowShell({children,...config}:ShellConfig&{children:ReactNode}){
 const register=useContext(ShellRegistry),c=config.context;
 // Register only chrome metadata, never page payloads or form state.
 const snapshot=JSON.stringify({...config,context:c?{nama:c.nama,peran:c.peran,scope:c.scope,navigasi:c.navigasi}:undefined});
 useLayoutEffect(()=>{register?.(JSON.parse(snapshot));},[register,snapshot]);
 return register?<>{children}</>:<ShellFrame {...config}>{children}</ShellFrame>;
}
export function ShellFrame({context,activePath,title,subtitle,openTickets,wide,backHref,backLabel,breadcrumbItems,pageKind,children}:ShellConfig&{children:ReactNode}){
 const [width,setWidth]=useState(()=>sidebarWidth(preference(SIZE_KEY))),[dark,setDark]=useState(()=>preference(THEME_KEY)==='dark'),[open,setOpen]=useState(false),[mobile,setMobile]=useState(()=>matchMedia('(max-width:899px)').matches);
 const menu=useRef<HTMLElement>(null),content=useRef<HTMLDivElement>(null),trigger=useRef<HTMLButtonElement>(null),close=useRef<HTMLButtonElement>(null),dragging=useRef(false),restoreFocus=useRef(false),bottom=useRef<HTMLElement>(null);
 const permitted=(context?.navigasi||[]).filter(n=>Object.hasOwn(labels,n.href));
 const company=document.querySelector<HTMLMetaElement>('meta[name="teraflow-company"]')?.content||'';
 const resize=(n:number,persist=false)=>{const next=sidebarWidth(String(n));setWidth(next);if(persist)try{localStorage.setItem(SIZE_KEY,String(next));}catch{}};
 useLayoutEffect(()=>{document.documentElement.style.setProperty('--sidebar',width+'px');},[width]);
 useLayoutEffect(()=>{document.body.classList.add('padiflow-ui','pd-timbang');document.body.classList.toggle('tf-pos',pageKind!=='detail'&&(activePath==='/timbangan/'||activePath==='/timbangan/tiket'||activePath==='/timbangan/transaksi'));document.body.classList.toggle('terik',!dark);document.documentElement.dataset.bsTheme=dark?'dark':'light';document.documentElement.style.colorScheme=dark?'dark':'light';const meta=document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');if(meta)meta.content=getComputedStyle(document.body).getPropertyValue('--pd-bg').trim();},[dark,activePath,pageKind]);
 useEffect(()=>{const media=matchMedia('(max-width:899px)');const change=()=>{setMobile(media.matches);setOpen(false);};const restore=()=>setOpen(false);media.addEventListener('change',change);window.addEventListener('pageshow',restore);return()=>{media.removeEventListener('change',change);window.removeEventListener('pageshow',restore);};},[]);
 useLayoutEffect(()=>{if(content.current)content.current.inert=open;if(bottom.current)bottom.current.inert=open;if(menu.current)menu.current.inert=mobile&&!open;document.body.classList.toggle('pd-drawer-open',open);if(open)close.current?.focus();else if(restoreFocus.current){restoreFocus.current=false;trigger.current?.focus();}return()=>{document.body.classList.remove('pd-drawer-open');if(content.current)content.current.inert=false;if(bottom.current)bottom.current.inert=false;};},[open,mobile]);
 useLayoutEffect(()=>installViewportShell(bottom.current),[]);
 const shut=(focus=true)=>{restoreFocus.current=focus;setOpen(false);};
 const keyboard=(e:KeyboardEvent)=>{if(!open)return;if(e.key==='Escape'){e.preventDefault();shut();}if(e.key==='Tab'&&menu.current){const nodes=[...menu.current.querySelectorAll<HTMLElement>('a[href],button:not([disabled])')].filter(n=>n.getClientRects().length);const first=nodes[0],last=nodes.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last?.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first?.focus();}}};
 const bootCount=Number(document.querySelector<HTMLMetaElement>('meta[name="teraflow-open-tickets"]')?.content||0);
 const total=openTickets??(Number.isSafeInteger(bootCount)&&bootCount>=0?bootCount:0);
 const badge=total? <span className="bawah__tanda">{total}</span>:null;
 const group=(caption:string,paths:string[])=> <><span className="bawah__label">{caption}</span>{permitted.filter(n=>paths.includes(n.href)).map(n=><a key={n.href} href={n.href} className={n.href===activePath?'aktif':undefined} aria-current={n.href===activePath?'page':undefined} onClick={()=>shut(false)}><span className="bawah__ikon"><Icon href={n.href}/></span><span className="bawah__teks">{labels[n.href]}</span>{n.href==='/timbangan/tiket'?badge:null}</a>)}</>;
 return <>
  <div className={'bingkai'+((wide??(activePath==='/timbangan/laporan'))?' lebar':'')+(pageKind==='detail'?' dk-bingkai':'')} ref={content}>
   <header className="bar"><div className="bar__dalam">
    <button ref={trigger} type="button" className="pd-menu" aria-label="Buka menu" aria-controls="menu-timbang" aria-expanded={open} onClick={()=>setOpen(true)}>☰</button>
    <div className="pd-shortcuts" aria-label="Akses cepat"><a href="/timbangan/pilih/MASUK">↙ Barang Masuk</a><a href="/timbangan/tiket">▤ Tiket Aktif</a><a href="/timbangan/transaksi">≡ Riwayat</a></div>
    {backHref&&<a className="pd-back-mobile" href={backHref} aria-label="Kembali"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M15 18l-6-6 6-6"/></svg></a>}
    <div className="bar__isi"><div className="bar__judul">{title}</div><div className="bar__sub">{subtitle}</div></div>
    <span className="pd-company">{company}</span>
    <button type="button" className="pd-theme" title="Ganti tema" aria-label={dark?'Aktifkan mode terang':'Aktifkan mode gelap'} onClick={()=>{const next=!dark;setDark(next);try{localStorage.setItem(THEME_KEY,next?'dark':'light');}catch{}}}>{dark?'☀':'☾'}</button>
    {context&&<a href="/timbangan/pengaturan" className="bar__avatar" title={'Pengaturan — '+context.nama}>{context.nama.slice(0,1).toUpperCase()}</a>}
   </div><div className="pd-crumb"><nav aria-label="Jejak halaman"><ol className="nav-rantai">{breadcrumbItems?breadcrumbItems.map((item,i)=><li key={i}>{i>0&&<span className="nav-rantai__pemisah" aria-hidden="true">›</span>}{item.href?<a href={item.href}>{item.label}</a>:<span aria-current="page">{item.label}</span>}</li>):<><li><a href="/timbangan/">Beranda</a></li><li><span className="nav-rantai__pemisah" aria-hidden="true">›</span><span aria-current="page">{title}</span></li></>}</ol></nav>{activePath!=='/timbangan/'&&<a className="pd-desktop-back" href={backHref||'/timbangan/'} aria-label={'Kembali ke '+(backLabel||'Beranda')}>← Kembali</a>}</div></header>
   {children}
  </div>
  <button type="button" className="pd-backdrop" aria-label="Tutup menu" tabIndex={-1} hidden={!open} onClick={()=>shut()}/>
  <nav ref={menu} className="bawah" id="menu-timbang" aria-label="Navigasi utama" role={open?'dialog':undefined} aria-modal={open?'true':undefined} onKeyDown={keyboard}>
   <div className="bawah__kepala"><img className="bawah__logo bawah__logo--terik" src="/timbangan/static/teraflow-logo.png" alt="TeraFlow"/><img className="bawah__logo bawah__logo--gelap" src="/timbangan/static/teraflow-logo.png" alt="TeraFlow"/><span className="bawah__app">Pos Timbang · HMU</span><button ref={close} type="button" className="pd-close" aria-label="Tutup menu" onClick={()=>shut()}>×</button></div>
   <div className="bawah__isi">{group('MENU UTAMA',['/timbangan/'])}{group('OPERASIONAL',['/timbangan/tiket','/timbangan/transaksi'])}{group('DATA & PENGATURAN',['/timbangan/laporan','/timbangan/pengaturan'])}</div>
   <div className="bawah__akun"><div className="bawah__nama">{context?.nama}</div><div className="bawah__peran">{context?.peran}</div></div>
   <div className="bawah__ukur" role="separator" tabIndex={0} aria-label="Ubah lebar sidebar" aria-orientation="vertical" aria-controls="menu-timbang" aria-valuemin={220} aria-valuemax={420} aria-valuenow={width}
    onKeyDown={e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();resize(width+(e.key==='ArrowRight'?16:-16),true);}}}
    onPointerDown={e=>{dragging.current=true;e.currentTarget.setPointerCapture(e.pointerId);e.preventDefault();}}
    onPointerMove={e=>{if(dragging.current)resize(e.clientX);}}
    onPointerUp={()=>{if(dragging.current){dragging.current=false;resize(width,true);}}} onPointerCancel={()=>{dragging.current=false;resize(width,true);}}/>
  </nav>
  <nav ref={bottom} className="tf-bottom" aria-label="Navigasi bawah">{permitted.filter(n=>n.href!=='/timbangan/pengaturan').map(n=><a key={n.href} href={n.href} aria-current={n.href===activePath?'page':undefined}><Icon href={n.href}/><span>{n.href==='/timbangan/transaksi'?'Riwayat':n.href==='/timbangan/laporan'?'Laporan':labels[n.href]}{n.href==='/timbangan/tiket'&&total?<> <small>{total}</small></>:null}</span></a>)}</nav>
 </>;
}
