import {createRoot} from 'react-dom/client';
import {BrowserRouter,Routes,Route} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {App} from '../features/antrean/App';
import {DetailApp} from '../features/detail/DetailApp';
import {SettingsRoute} from '../features/pengaturan/SettingsRoute';
import {AccountPage} from '../features/pengaturan/AccountPage';
import {RekapApp} from '../features/rekap/RekapApp';

if (/^\/timbangan\/transaksi\/\d+\/?$/.test(location.pathname)) await import('../styles/theme.scss');
else await import('../styles/canonical.scss');
const client=new QueryClient({defaultOptions:{queries:{retry:false,refetchOnReconnect:true}}});
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><BrowserRouter useTransitions={false} basename="/timbangan"><Routes><Route path="/akun" element={<AccountPage/>}/><Route path="/pengaturan" element={<SettingsRoute/>}/><Route path="/laporan" element={<RekapApp/>}/><Route path="/transaksi/:id" element={<DetailApp/>}/><Route path="*" element={<App/>}/></Routes></BrowserRouter></QueryClientProvider>);
