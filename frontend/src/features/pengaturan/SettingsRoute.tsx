import {useLocation} from 'react-router-dom';
import {AccountPage} from './AccountPage';
import {SystemPage} from './SystemPage';
import {OperationalPage} from './OperationalPage';
import {CatalogPage} from './CatalogPage';
// Match Starlette QueryParams: duplicate keys resolve to the last value.
export function SettingsRoute(){const {search}=useLocation();const part=new URLSearchParams(search).getAll('bagian').at(-1);return part==='akun'?<AccountPage/>:part==='sistem'?<SystemPage/>:part==='operasional'?<OperationalPage/>:<CatalogPage/>;}
