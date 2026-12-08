import '@testing-library/jest-dom/vitest';
import {vi} from 'vitest';
Object.defineProperty(window,'matchMedia',{value:vi.fn().mockImplementation((q:string)=>({matches:false,media:q,addEventListener:vi.fn(),removeEventListener:vi.fn(),addListener:vi.fn(),removeListener:vi.fn()})),writable:true});
class Observer {observe(){}disconnect(){}unobserve(){}}
vi.stubGlobal('IntersectionObserver',Observer);
Element.prototype.scrollIntoView=vi.fn();
