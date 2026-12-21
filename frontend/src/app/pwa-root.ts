/** Keep the Home URL in the existing /timbangan/ manifest scope.
 * Runs before BrowserRouter and before its popstate listener sees old entries.
 * Only the legacy bare root is normalized; state, query/hash and history length
 * are retained. No reload, storage, network, form or device operation is used.
 */
export function keepRootWithinPwaScope(browser:Window=window){
 const canonicalize=()=>{
  if(browser.location.pathname!=='/timbangan')return;
  browser.history.replaceState(browser.history.state,'','/timbangan/'+browser.location.search+browser.location.hash);
 };
 canonicalize();
 browser.addEventListener('popstate',canonicalize,true);
 return()=>browser.removeEventListener('popstate',canonicalize,true);
}
