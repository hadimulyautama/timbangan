/* Shared UI chrome. The browser compositor owns the fixed bar position.
 * Only its border-box height is observed; scrolling never writes coordinates. */
export function installViewportShell(nav = document.querySelector('.tf-bottom')) {
  if (!nav) return () => {};
  const root = document.documentElement, mobile = matchMedia('(max-width:899px)');
  const oldHeight = root.style.getPropertyValue('--tf-nav-height');
  const mask = document.createElement('div');
  mask.className = 'tf-safe-top'; mask.setAttribute('aria-hidden','true'); mask.hidden = true;
  document.body.append(mask);
  let disposed = false;
  function clear() {
    delete nav.dataset.tfViewport;
    if (oldHeight) root.style.setProperty('--tf-nav-height',oldHeight);
    else root.style.removeProperty('--tf-nav-height');
    mask.hidden = true;
  }
  function measure() {
    if (disposed) return;
    if (!mobile.matches) { clear(); return; }
    nav.dataset.tfViewport = 'fixed';
    const size = nav.offsetHeight + 'px';
    if (root.style.getPropertyValue('--tf-nav-height') !== size) root.style.setProperty('--tf-nav-height',size);
    mask.hidden = false;
  }
  mobile.addEventListener('change',measure);
  window.addEventListener('pageshow',measure);
  const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(measure) : null;
  observer?.observe(nav,{box:'border-box'});
  measure();
  return () => {
    disposed = true; observer?.disconnect();
    mobile.removeEventListener('change',measure);
    window.removeEventListener('pageshow',measure);
    clear(); mask.remove();
  };
}
