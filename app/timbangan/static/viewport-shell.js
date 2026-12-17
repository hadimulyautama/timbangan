/* UI only. Document coordinates avoid iOS fixed-layer drift after viewport
 * changes. No scroll interception, storage, requests, or form state. */
export function installViewportShell(nav = document.querySelector('.tf-bottom')) {
  const view = window.visualViewport;
  if (!nav || !view) return () => {};
  const root = document.documentElement, mobile = matchMedia('(max-width:899px)');
  const previous = Object.fromEntries(['top','left','width'].map(k => [k,nav.style[k]]));
  const oldHeight = root.style.getPropertyValue('--tf-nav-height');
  const mask = document.createElement('div');
  mask.className = 'tf-safe-top'; mask.setAttribute('aria-hidden','true'); mask.hidden = true;
  document.body.append(mask);
  let frame = 0, disposed = false;
  const pixel = (node,key,value) => { const next = value + 'px'; if (node.style[key] !== next) node.style[key] = next; };
  function clear() {
    delete nav.dataset.tfViewport;
    for (const key of ['top','left','width']) nav.style[key] = previous[key];
    if (oldHeight) root.style.setProperty('--tf-nav-height',oldHeight);
    else root.style.removeProperty('--tf-nav-height');
    mask.hidden = true;
  }
  function update() {
    frame = 0;
    if (disposed) return;
    if (!mobile.matches) { clear(); return; }
    const top = view.pageTop, left = view.pageLeft, height = view.height, width = view.width;
    if (![top,left,height,width].every(Number.isFinite) || height <= 0 || width <= 0) return;
    nav.dataset.tfViewport = 'ready';
    pixel(nav,'width',width);
    const barHeight = nav.offsetHeight;
    pixel(nav,'top',Math.max(0,top + height - barHeight));
    pixel(nav,'left',Math.max(0,left));
    const size = barHeight + 'px';
    if (root.style.getPropertyValue('--tf-nav-height') !== size) root.style.setProperty('--tf-nav-height',size);
    mask.hidden = false; pixel(mask,'top',top); pixel(mask,'left',left); pixel(mask,'width',width);
  }
  function schedule() { if (!disposed && !frame) frame = requestAnimationFrame(update); }
  const events = [[view,'resize'],[view,'scroll'],[window,'resize'],[window,'scroll'],[window,'orientationchange'],[window,'pageshow']];
  for (const [target,name] of events) target.addEventListener(name,schedule,{passive:true});
  mobile.addEventListener('change',schedule);
  const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(schedule) : null;
  // Insets change padding while the content box can remain unchanged.
  observer?.observe(nav,{box:'border-box'});
  update();
  return () => {
    disposed = true; cancelAnimationFrame(frame); observer?.disconnect();
    for (const [target,name] of events) target.removeEventListener(name,schedule);
    mobile.removeEventListener('change',schedule); clear(); mask.remove();
  };
}
