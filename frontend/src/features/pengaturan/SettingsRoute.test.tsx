import {afterEach,expect,it,vi} from 'vitest';
import {render,screen,cleanup,fireEvent} from '@testing-library/react';
import {MemoryRouter,Link} from 'react-router-dom';
import {SettingsRoute} from './SettingsRoute';
vi.mock('./AccountPage',()=>({AccountPage:()=> <p>account-marker</p>}));vi.mock('./CatalogPage',()=>({CatalogPage:()=> <p>catalogue-marker</p>}));
afterEach(cleanup);
it.each([['/pengaturan','catalogue-marker'],['/pengaturan?bagian=akun','account-marker'],['/pengaturan?bagian=printer&bagian=akun','account-marker'],['/pengaturan?bagian=akun&bagian=printer','catalogue-marker']])('matches Native last-value query at %s',(url,marker)=>{render(<MemoryRouter initialEntries={[url]}><SettingsRoute/></MemoryRouter>);expect(screen.getByText(marker)).toBeVisible();});
it('reacts to search changes without replacing the shared route',async()=>{render(<MemoryRouter initialEntries={['/pengaturan']}><Link to="/pengaturan?bagian=akun">own-account</Link><Link to="/pengaturan">catalogue</Link><SettingsRoute/></MemoryRouter>);fireEvent.click(screen.getByRole('link',{name:'own-account'}));await screen.findByText('account-marker');fireEvent.click(screen.getByRole('link',{name:'catalogue'}));await screen.findByText('catalogue-marker');});
