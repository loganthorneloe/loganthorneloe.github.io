/* Optional vanilla controls for theme toggle and mobile navigation. */
(() => {
  const root = document.documentElement;
  const storageKey = 'logan-brand-theme';
  let saved;
  try { saved = localStorage.getItem(storageKey); } catch { /* Storage can be disabled. */ }
  if (saved === 'light' || saved === 'dark') {
    root.dataset.theme = saved;
  } else {
    root.dataset.theme = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  function init() {
    const toggles = document.querySelectorAll('[data-lb-theme-toggle]');
    const syncLabels = () => toggles.forEach(button => {
      button.setAttribute('aria-label', `Switch to ${root.dataset.theme === 'dark' ? 'light' : 'dark'} mode`);
      button.hidden = false;
    });
    toggles.forEach(button => button.addEventListener('click', () => {
      root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
      try { localStorage.setItem(storageKey, root.dataset.theme); } catch { /* Keep the in-memory choice. */ }
      syncLabels();
    }));
    syncLabels();

    document.querySelectorAll('[data-lb-menu-toggle]').forEach(button => {
      const header = button.closest('.lb-header');
      const nav = document.getElementById(button.getAttribute('aria-controls'));
      if (!header || !nav || !header.contains(nav)) return;
      const iconPath = button.querySelector('path');
      const closedPath = iconPath ? iconPath.getAttribute('d') : '';
      const setOpen = open => {
        header.toggleAttribute('data-menu-open', open);
        button.setAttribute('aria-expanded', String(open));
        button.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
        if (iconPath && closedPath) iconPath.setAttribute('d', open ? 'M6 6l12 12M6 18 18 6' : closedPath);
      };
      const mobile = matchMedia('(max-width: 650px)');
      const syncCollapse = () => {
        if (mobile.matches) {
          header.setAttribute('data-lb-collapsed', '');
          return;
        }
        const wasOpen = header.hasAttribute('data-menu-open');
        header.removeAttribute('data-lb-collapsed');
        header.removeAttribute('data-menu-open');
        const overflows = header.scrollWidth > header.clientWidth + 1;
        header.toggleAttribute('data-lb-collapsed', overflows);
        if (overflows && wasOpen) header.setAttribute('data-menu-open', '');
        if (!overflows) setOpen(false);
      };
      button.hidden = false;
      header.setAttribute('data-lb-enhanced', '');
      setOpen(false);
      syncCollapse();
      if (typeof ResizeObserver === 'function') {
        new ResizeObserver(syncCollapse).observe(header);
      }
      window.addEventListener('resize', syncCollapse);
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(syncCollapse);
      button.addEventListener('click', () => setOpen(button.getAttribute('aria-expanded') !== 'true'));
      nav.addEventListener('click', event => {
        if (event.target.closest('a[href], button')) setOpen(false);
      });
      header.addEventListener('keydown', event => {
        if (event.key === 'Escape' && header.hasAttribute('data-menu-open')) {
          setOpen(false);
          button.focus();
        }
      });
      header.addEventListener('focusout', event => {
        if (header.hasAttribute('data-menu-open') && event.relatedTarget && !header.contains(event.relatedTarget)) {
          setOpen(false);
        }
      });
      document.addEventListener('click', event => {
        if (header.hasAttribute('data-menu-open') && !header.contains(event.target)) setOpen(false);
      });
      mobile.addEventListener('change', () => {
        if (mobile.matches && nav.contains(document.activeElement)) button.focus();
        setOpen(false);
        syncCollapse();
      });
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, { once: true });
  else init();
})();
