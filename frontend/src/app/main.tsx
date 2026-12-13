import {createRoot} from 'react-dom/client';
import {BrowserRouter,Routes,Route,useLocation} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {HomePage} from '../features/beranda/HomePage';
import {App} from '../features/antrean/App';
import {TrukApp} from '../features/antrean/TrukApp';
import {HistoryApp} from '../features/riwayat/HistoryApp';
import {DetailApp} from '../features/detail/DetailApp';
import {SettingsRoute} from '../features/pengaturan/SettingsRoute';
import {AccountPage} from '../features/pengaturan/AccountPage';
import {RekapApp} from '../features/rekap/RekapApp';

if (/^\/timbangan\/transaksi\/\d+\/?$/.test(location.pathname)) await import('../styles/theme.scss');
else await import('../styles/canonical.scss');
function TicketsRoute(){const {search}=useLocation();return new URLSearchParams(search).getAll('tab').at(-1)==='partai'?<App/>:<TrukApp/>;}
const client=new QueryClient({defaultOptions:{queries:{retry:false,refetchOnReconnect:true}}});
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><BrowserRouter useTransitions={false} basename="/timbangan"><Routes><Route path="/" element={<HomePage/>}/><Route path="/akun" element={<AccountPage/>}/><Route path="/pengaturan" element={<SettingsRoute/>}/><Route path="/laporan" element={<RekapApp/>}/><Route path="/transaksi" element={<HistoryApp/>}/><Route path="/transaksi/:id" element={<DetailApp/>}/><Route path="/tiket" element={<TicketsRoute/>}/><Route path="*" element={<App/>}/></Routes></BrowserRouter></QueryClientProvider>);
