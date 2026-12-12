import {useLocation} from 'react-router-dom';
import {AccountPage} from './AccountPage';
import {CatalogPage} from './CatalogPage';
// Match Starlette QueryParams: duplicate keys resolve to the last value.
export function SettingsRoute(){const {search}=useLocation();return new URLSearchParams(search).getAll('bagian').at(-1)==='akun'?<AccountPage/>:<CatalogPage/>;}
