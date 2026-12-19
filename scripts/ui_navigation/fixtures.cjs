// Synthetic read models only; evaluated against the actual production bundle.
const fs=require('fs'),ts=require('../../frontend/node_modules/typescript');
const ex={};new Function('exports',ts.transpileModule(fs.readFileSync(__dirname+'/../../frontend/src/features/riwayat/fixtures.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText)(ex);
const nav=[['/timbangan/','Beranda'],['/timbangan/tiket','Tiket Aktif'],['/timbangan/transaksi','Riwayat'],['/timbangan/laporan','Laporan'],['/timbangan/pengaturan','Pengaturan']].map(([href,label])=>({href,label}));
const c={contract:1,scope:'synthetic-company41-actor1',akun:'1',nama:'Operator Sintetis',peran:'Admin',zona:'Asia/Jakarta',versi:'143',perangkat:'UJI',navigasi:nav};
const home={...c,hari:'19 Desember 2026',cards:[],counts:{truk:1,partai:0},waiting:{truk:[],partai:[]},recent:[]};
const truk={...c,filter:{q:'',kegiatan:'',batas:20},halaman:1,ukuran:20,total:20,truk:123,partai:0,pilihan_kegiatan:[],baris:Array.from({length:20},(_,i)=>({id:i+1,kode:'SYN-'+(i+1),pihak:'Pihak Sintetis',jenis_kode:'BEBAS',jenis:'Jasa Timbang Bebas',arah:'BEBAS',jasa:false,nomor_polisi:'UJI '+(i+1),waktu:'2026-12-19T08:00:00+07:00',waktu_sistem:null,waktu_tampil:'19 Des 2026 08:00',kegiatan:'Jasa timbang',lama:false}))};
const history={...ex.historyBody,...c,rows:Array.from({length:20},(_,i)=>({...ex.historyRow,id:51+i,kode:'SYN-'+(51+i)})),pagination:{hal:1,per_halaman:20,total:20,jumlah_halaman:1}};
const reportContext={...c,defaults:{dari:'2026-12-01',sampai:'2026-12-19'}};
const filter={dari:'2026-12-01',sampai:'2026-12-19'};
const report={contract:1,scope:c.scope,filter,ringkasan:{jumlah:20,tiket_terbuka:1,perlu_periksa:0,pemeriksaan_terbuka:0,jumlah_pemeriksaan_terbuka:0,masuk_kg:'10000.000',keluar_kg:'0.000',total_barang_kg:'10000.000',total_selisih_kg:'0.000'}};
const page={contract:1,scope:c.scope,filter,total:0,halaman:1,ukuran:20,baris:[]};
const catalog={...c,kategori:[{kode:'akun',nama:'Akun saya',ket:'Profil sintetis'},{kode:'printer',nama:'Pos & printer',ket:'Perangkat sintetis'}],skema:null};
const partai={contract:1,scope:c.scope,filter:{q:'',batas:20},total:0,truk:123,partai:0,halaman:1,ukuran:20,baris:[]};
console.log(JSON.stringify({partai,context:c,home,truk,history,reportContext,report,page,catalog}));
