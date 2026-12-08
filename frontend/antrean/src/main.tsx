import {createRoot} from 'react-dom/client';
import {BrowserRouter} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {App} from './App';
import './styles.scss';
const client=new QueryClient({defaultOptions:{queries:{retry:false,refetchOnReconnect:true}}});
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><BrowserRouter basename="/timbangan"><App/></BrowserRouter></QueryClientProvider>);
