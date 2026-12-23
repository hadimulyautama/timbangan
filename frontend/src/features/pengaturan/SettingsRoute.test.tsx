import {afterEach,expect,it,vi} from 'vitest';
import {render,screen,cleanup,fireEvent} from '@testing-library/react';
import {MemoryRouter,Link} from 'react-router-dom';
import {SettingsRoute} from './SettingsRoute';
vi.mock('./OperationalPage',()=>({OperationalPage:()=> <p>operational-marker</p>}));
vi.mock('./SystemPage',()=>({SystemPage:()=> <p>system-marker</p>}));
vi.mock('./AccountPage',()=>({AccountPage:()=> <p>account-marker</p>}));vi.mock('./CatalogPage',()=>({CatalogPage:()=> <p>catalogue-marker</p>}));
afterEach(cleanup);
it.each([['/pengaturan?bagian=operasional','operational-marker'],['/pengaturan','catalogue-marker'],['/pengaturan?bagian=akun','account-marker'],['/pengaturan?bagian=sistem','system-marker'],['/pengaturan?bagian=akun&bagian=sistem','system-marker'],['/pengaturan?bagian=sistem&bagian=akun','account-marker'],['/pengaturan?bagian=printer&bagian=akun','account-marker'],['/pengaturan?bagian=akun&bagian=printer','catalogue-marker']])('matches Native last-value query at %s',(url,marker)=>{render(<MemoryRouter initialEntries={[url]}><SettingsRoute/></MemoryRouter>);expect(screen.getByText(marker)).toBeVisible();});
it('reacts to search changes without replacing the shared route',async()=>{render(<MemoryRouter initialEntries={['/pengaturan']}><Link to="/pengaturan?bagian=akun">own-account</Link><Link to="/pengaturan">catalogue</Link><SettingsRoute/></MemoryRouter>);fireEvent.click(screen.getByRole('link',{name:'own-account'}));await screen.findByText('account-marker');fireEvent.click(screen.getByRole('link',{name:'catalogue'}));await screen.findByText('catalogue-marker');});

it('moves catalogue → system → account → catalogue with the existing shared route',async()=>{render(<MemoryRouter initialEntries={['/pengaturan']}><Link to="/pengaturan?bagian=sistem">system</Link><Link to="/pengaturan?bagian=akun">account</Link><Link to="/pengaturan">catalogue</Link><SettingsRoute/></MemoryRouter>);fireEvent.click(screen.getByRole('link',{name:'system'}));await screen.findByText('system-marker');fireEvent.click(screen.getByRole('link',{name:'account'}));await screen.findByText('account-marker');fireEvent.click(screen.getByRole('link',{name:'catalogue'}));await screen.findByText('catalogue-marker');});
