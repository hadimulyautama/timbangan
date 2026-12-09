import {createRoot} from 'react-dom/client';
import {BrowserRouter,Routes,Route} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {App} from '../features/antrean/App';
import {DetailApp} from '../features/detail/DetailApp';
import {RekapApp} from '../features/rekap/RekapApp';
import '../styles/theme.scss';
const client=new QueryClient({defaultOptions:{queries:{retry:false,refetchOnReconnect:true}}});
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><BrowserRouter useTransitions={false} basename="/timbangan"><Routes><Route path="/laporan" element={<RekapApp/>}/><Route path="/transaksi/:id" element={<DetailApp/>}/><Route path="*" element={<App/>}/></Routes></BrowserRouter></QueryClientProvider>);
