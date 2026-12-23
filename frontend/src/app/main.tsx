import {keepRootWithinPwaScope} from './pwa-root';
import {PersistentShell} from '../components/PersistentShell';
import {SecondPage} from '../features/timbang-kedua/SecondPage';
import {createRoot} from 'react-dom/client';
import {BrowserRouter,Routes,Route,useLocation,useParams} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {ReturnPage} from '../features/retur-masuk/ReturnPage';
import {PartaiPage} from '../features/partai-form/PartaiPage';
import {TransferPage} from '../features/transfer-ui/TransferPage';
import {FreeWeighPage} from '../features/jasa-timbang/FreeWeighPage';
import {JasaPage} from '../features/jasa-masuk/JasaPage';
import {ShippingPage} from '../features/pengiriman/ShippingPage';
import {InboundPage} from '../features/barang-masuk/InboundPage';
import {HomePage} from '../features/beranda/HomePage';
import {App} from '../features/antrean/App';
import {TrukApp} from '../features/antrean/TrukApp';
import {HistoryApp} from '../features/riwayat/HistoryApp';
import {DetailApp} from '../features/detail/DetailApp';
import {SettingsRoute} from '../features/pengaturan/SettingsRoute';
import {AccountPage} from '../features/pengaturan/AccountPage';
import {RekapApp} from '../features/rekap/RekapApp';
import {AuditPage} from '../features/audit/AuditPage';

await import('../styles/canonical.scss');
keepRootWithinPwaScope();
function FirstWeighRoute(){const {kind}=useParams(),family=document.getElementById('root')?.dataset.firstFamily;return family==='transfer-ui'?<TransferPage/>:family==='jasa-timbang'?<FreeWeighPage/>:family==='retur-keluar'?<ReturnPage direction="RETUR_KELUAR"/>:family==='retur-masuk'?<ReturnPage/>:kind?.toUpperCase()==='PENGIRIMAN'?<ShippingPage/>:<InboundPage/>;}
function TicketsRoute(){const {search}=useLocation();return new URLSearchParams(search).getAll('tab').at(-1)==='partai'?<App/>:<TrukApp/>;}
const client=new QueryClient({defaultOptions:{queries:{retry:false,refetchOnReconnect:true}}});
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><BrowserRouter useTransitions={false} basename="/timbangan/"><PersistentShell><Routes><Route path="/partai/:kind/baru" element={<PartaiPage/>}/><Route path="/partai/:id" element={<PartaiPage continuing/>}/><Route path="/pilih/TRANSFER" element={<TransferPage selection/>}/><Route path="/pilih/BEBAS" element={<FreeWeighPage selection/>}/><Route path="/pilih/RETUR_MASUK" element={<ReturnPage selection/>}/><Route path="/pilih/RETUR_KELUAR" element={<ReturnPage selection direction="RETUR_KELUAR"/>}/><Route path="/pilih/MASUK" element={<InboundPage selection/>}/><Route path="/jasa/:kind" element={<JasaPage/>}/><Route path="/timbang/:kind" element={<FirstWeighRoute/>}/><Route path="/" element={<HomePage/>}/><Route path="/akun" element={<AccountPage/>}/><Route path="/pengaturan" element={<SettingsRoute/>}/><Route path="/laporan" element={<RekapApp/>}/><Route path="/audit" element={<AuditPage/>}/><Route path="/transaksi" element={<HistoryApp/>}/><Route path="/transaksi/:id" element={<DetailApp/>}/><Route path="/tiket/:id" element={<SecondPage/>}/><Route path="/tiket" element={<TicketsRoute/>}/><Route path="*" element={<App/>}/></Routes></PersistentShell></BrowserRouter></QueryClientProvider>);
