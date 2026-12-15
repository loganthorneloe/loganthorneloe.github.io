const root = document.documentElement;
const button = document.querySelector('.theme');
const pixelEl = document.getElementById('living-pixel');

// ==========================================================================
// THEME & MOBILE MENU CONTROLS
// ==========================================================================
function setTheme(theme, save = false) {
  const dark = theme === 'dark';
  root.dataset.theme = dark ? 'dark' : 'light';
  const label = dark ? 'Switch to light mode' : 'Switch to dark mode';
  if (button) {
    button.setAttribute('aria-label', label);
    button.title = label;
  }
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = getComputedStyle(root).getPropertyValue('--lb-canvas').trim();
  if (save) try { localStorage.setItem('logan-theme', root.dataset.theme); } catch {}
  if (typeof syncPixelColor === 'function') syncPixelColor();
}
setTheme(root.dataset.theme);
if (button) {
  button.addEventListener('click', () => setTheme(root.dataset.theme === 'dark' ? 'light' : 'dark', true));
}

const header = document.querySelector('.header');
const menuButton = document.querySelector('.menu-toggle');
const primaryNav = document.querySelector('#primary-nav');
if (header && menuButton && primaryNav) {
  header.setAttribute('data-lb-enhanced', '');
  function setMenu(open) {
    header.toggleAttribute('data-menu-open', open);
    menuButton.setAttribute('aria-expanded', String(open));
    menuButton.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    const path = menuButton.querySelector('path');
    if (path) path.setAttribute('d', open ? 'M6 6l12 12M6 18 18 6' : 'M4 8h16M4 16h16');
  }
  menuButton.addEventListener('click', () => setMenu(menuButton.getAttribute('aria-expanded') !== 'true'));
  primaryNav.addEventListener('click', (event) => {
    if (event.target.closest('a')) setMenu(false);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && menuButton.getAttribute('aria-expanded') === 'true') {
      setMenu(false);
      menuButton.focus();
    }
  });
  document.addEventListener('click', (event) => {
    if (!header.contains(event.target)) setMenu(false);
  });
  header.addEventListener('focusout', (event) => {
    if (header.hasAttribute('data-menu-open') && event.relatedTarget && !header.contains(event.relatedTarget)) {
      setMenu(false);
    }
  });
  window.matchMedia('(max-width:650px)').addEventListener('change', (event) => {
    if (event.matches && primaryNav.contains(document.activeElement)) menuButton.focus();
    setMenu(false);
  });
}

// ==========================================================================
// HERO PIXEL PLANET (Exact square cells on dark-navy rectangle)
// ==========================================================================
const PLANET = {
  pal: { A:'#8db7de', B:'#f5f4f0', C:'#9ac9a2', D:'#4d825d', E:'#4d78a3', F:'#1e3a2f', G:'#203352', H:'#ed7777' },
  grid: [
    '...................ABAAA.............',
    '.................BBBBBAAAA...........',
    '................BBBABAACCDD..........',
    '..B............BBBBBABACCCDE.........',
    '.BBB..........BBBBBABACCCDDFG........',
    'BBBCF.........BBBBCBAACAEDDDGBBBHHHEE',
    '.BCF.........CBCBABAAAAEEEEFFG..BBHHE',
    '..F.........EBBBABAAAAAAEEGFFF..BHHE.',
    '.........EHHBACCAAAAAEEEEGGGFFBHHE...',
    '.......EHHB..CCCAAAAAAEEEFGBHHE......',
    '......EHHBB..CAAAAAEEEBBHHEGFG.......',
    '......EEHHHBBBBBBHHHEEEFFFFFF........',
    '..............CDAEEEEGGFFFFFF........',
    '...............DEEEEFGGEGGGE.........',
    '................DGGGGGFGGGG..........',
    '.................GGGGGGGGG...........',
    '...................GGGGG.............'
  ]
};

function drawPlanet() {
  const cv = document.getElementById('planet-canvas');
  if (!cv) return;
  const ctx = cv.getContext('2d');
  if (!ctx) return;
  const box = cv.parentElement;
  const bw = box ? Math.round(box.clientWidth) : 468;
  const bh = box ? Math.round(box.clientHeight) : 320;
  if (bw < 20 || bh < 20) return;

  const dpr = Math.min(window.devicePixelRatio || 2, 2);
  cv.width = Math.round(bw * dpr);
  cv.height = Math.round(bh * dpr);

  ctx.fillStyle = '#131a2e';
  ctx.fillRect(0, 0, cv.width, cv.height);

  const step = Math.max(8, Math.min(cv.width / 45, cv.height / 25));
  const originX = (cv.width - 37 * step) / 2;
  const originY = (cv.height - 17 * step) / 2;

  ctx.strokeStyle = '#1e2842';
  ctx.lineWidth = 1;
  ctx.beginPath();
  const startC = Math.floor(-originX / step) - 1;
  const endC = Math.ceil((cv.width - originX) / step) + 1;
  for (let c = startC; c <= endC; c++) {
    const px = Math.round(originX + c * step) + 0.5;
    ctx.moveTo(px, 0); ctx.lineTo(px, cv.height);
  }
  const startR = Math.floor(-originY / step) - 1;
  const endR = Math.ceil((cv.height - originY) / step) + 1;
  for (let r = startR; r <= endR; r++) {
    const py = Math.round(originY + r * step) + 0.5;
    ctx.moveTo(0, py); ctx.lineTo(cv.width, py);
  }
  ctx.stroke();

  for (let r = 0; r < 17; r++) {
    const row = PLANET.grid[r];
    for (let c = 0; c < 37; c++) {
      const ch = row[c];
      if (ch === '.') continue;
      const x0 = Math.round(originX + c * step) + 1;
      const y0 = Math.round(originY + r * step) + 1;
      const x1 = Math.round(originX + (c + 1) * step);
      const y1 = Math.round(originY + (r + 1) * step);
      ctx.fillStyle = PLANET.pal[ch];
      ctx.fillRect(x0, y0, Math.max(1, x1 - x0), Math.max(1, y1 - y0));
    }
  }
}

const planetBox = document.querySelector('.hero-planet');
if (planetBox) {
  drawPlanet();
  if (typeof ResizeObserver !== 'undefined') {
    new ResizeObserver(drawPlanet).observe(planetBox);
  } else {
    window.addEventListener('resize', drawPlanet);
  }
}

// ==========================================================================
// BOUNCY RED SQUARE ENGINE (Calm Hop + Letter Play; respects reduced motion)
// ==========================================================================
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const periodEls = Array.from(document.querySelectorAll('[data-period-home]'));

function syncPixelColor() {
  if (!pixelEl) return;
  pixelEl.style.background = root.dataset.theme === 'dark' ? '#ed7777' : '#bf3030';
}

if (pixelEl && periodEls.length && !reducedMotion) {
  root.classList.add('pixel-travels');
  const sectionKeys = periodEls.map((el) => el.dataset.periodHome);
  const scrollKeys = sectionKeys.filter((k) => k !== 'work-er');

  const pix = {
    x: 0, y: 0, size: 10,
    sx: 1, sy: 1,
    homeKey: sectionKeys[0],
    navEl: null,
    navMode: null,
    anim: null,
    seqTimers: [],
    idleTimer: null,
    idleCount: 0,
    initialized: false,
    playing: false,
    hoverLocked: false,
    lockScrollY: 0
  };

  let lastPointerMoveAt = 0;
  let lastPointerTouch = false;
  window.addEventListener('pointermove', (e) => {
    lastPointerTouch = e.pointerType === 'touch';
    if (!lastPointerTouch) lastPointerMoveAt = performance.now();
  }, { passive: true });
  window.addEventListener('touchstart', () => { lastPointerTouch = true; }, { passive: true });

  function isRealPointerHover() {
    if (lastPointerTouch) return false;
    return lastPointerMoveAt === 0 || (performance.now() - lastPointerMoveAt) < 250;
  }

  function clearSeq() {
    pix.seqTimers.forEach((id) => clearTimeout(id));
    pix.seqTimers = [];
    pix.playing = false;
  }

  function getPeriodRect(key) {
    const el = document.querySelector(`[data-period-home="${key}"]`);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return null;
    return { el, x: r.left, y: r.top, size: Math.max(4, Math.round(r.width)) };
  }

  function renderPixel() {
    pixelEl.style.width = `${pix.size}px`;
    pixelEl.style.height = `${pix.size}px`;
    syncPixelColor();
    pixelEl.style.transform = `translate3d(${pix.x.toFixed(1)}px, ${pix.y.toFixed(1)}px, 0) scale(${pix.sx.toFixed(3)}, ${pix.sy.toFixed(3)})`;
  }

  function spawnSparks(cx, cy) {
    const color = root.dataset.theme === 'dark' ? '#ed7777' : '#bf3030';
    for (let i = 0; i < 3; i++) {
      const sp = document.createElement('div');
      sp.className = 'pixel-spark';
      sp.style.background = color;
      document.body.appendChild(sp);
      const angle = -Math.PI * 0.78 + (i / 2) * (Math.PI * 0.56);
      const dist = 12 + Math.random() * 8;
      const tx = Math.cos(angle) * dist;
      const ty = Math.sin(angle) * dist - 4;
      const start = performance.now();
      function tick(now) {
        const p = Math.min(1, (now - start) / 280);
        const ease = 1 - Math.pow(1 - p, 2);
        sp.style.transform = `translate3d(${cx + tx * ease}px, ${cy + ty * ease + p * p * 10}px, 0) scale(${1 - p * 0.55})`;
        sp.style.opacity = String(1 - p);
        if (p < 1) requestAnimationFrame(tick);
        else sp.remove();
      }
      requestAnimationFrame(tick);
    }
  }

  function hopTo(targetX, targetY, targetSize, opts = {}) {
    const fromX = pix.x, fromY = pix.y, fromSize = pix.size;
    const dx = targetX - fromX;
    const dy = targetY - fromY;
    const dist = Math.hypot(dx, dy);
    const duration = opts.duration || Math.max(250, Math.min(420, 230 + dist * 0.24));

    const rawArc = opts.arc != null ? opts.arc : Math.max(20, Math.min(48, 18 + dist * 0.08));
    const headroom = Math.max(12, Math.min(fromY, targetY) - 4);
    const arcY = Math.min(rawArc, headroom);

    const verticalRatio = dist > 12 ? Math.abs(dy) / dist : 0;
    const bowDir = dx < -8 ? -1 : 1;
    const bowX = opts.bowX != null
      ? opts.bowX
      : (verticalRatio > 0.65 && dist > 30 ? Math.min(28, dist * 0.11) * bowDir : 0);

    const rebound = opts.rebound != null ? opts.rebound : (dist > 20 ? 5 : 3);
    const start = performance.now();

    if (pix.anim) cancelAnimationFrame(pix.anim);

    function step(now) {
      const t = Math.min(1, (now - start) / duration);
      if (t < 0.12) {
        const u = t / 0.12;
        pix.x = fromX; pix.y = fromY; pix.size = fromSize;
        pix.sx = 1 + 0.28 * u;
        pix.sy = 1 - 0.28 * u;
      } else if (t < 0.72) {
        const u = (t - 0.12) / 0.60;
        const easeX = 1 - Math.pow(1 - u, 1.9);
        const lift = Math.sin(u * Math.PI);
        pix.x = fromX + dx * easeX + lift * bowX;
        pix.y = fromY + dy * easeX - lift * arcY;
        pix.size = fromSize + (targetSize - fromSize) * easeX;
        const apex = 1 - Math.abs(0.5 - u) * 2;
        pix.sx = 0.84 + apex * 0.14;
        pix.sy = 1.22 - apex * 0.18;
      } else if (t < 0.84) {
        const u = (t - 0.72) / 0.12;
        const impact = Math.sin(u * Math.PI);
        pix.x = targetX; pix.y = targetY; pix.size = targetSize;
        pix.sx = 1 + 0.30 * impact;
        pix.sy = 1 - 0.28 * impact;
      } else {
        const u = (t - 0.84) / 0.16;
        const pop = Math.sin(u * Math.PI);
        pix.x = targetX;
        pix.y = targetY - pop * rebound;
        pix.size = targetSize;
        pix.sx = 1 - 0.08 * pop;
        pix.sy = 1 + 0.10 * pop;
      }
      renderPixel();
      if (t < 1) {
        pix.anim = requestAnimationFrame(step);
      } else {
        pix.anim = null;
        pix.x = targetX; pix.y = targetY; pix.size = targetSize;
        pix.sx = 1; pix.sy = 1;
        renderPixel();
        if (opts.onLand) opts.onLand();
      }
    }
    pix.anim = requestAnimationFrame(step);
  }

  function getHoverCoords(el, mode) {
    const r = el.getBoundingClientRect();
    if (r.width === 0) return null;
    if (mode === 'left-center') {
      return { x: r.left - 12, y: r.top + r.height / 2 - 2.5, size: 5 };
    }
    return { x: r.left + r.width / 2 - 2.5, y: r.top + 1, size: 5 };
  }

  function dockTo(key, animate = true) {
    pix.homeKey = key;
    pix.navEl = null;
    pix.navMode = null;
    const info = getPeriodRect(key);
    if (!info) return;
    if (!animate || !pix.initialized) {
      pix.x = info.x; pix.y = info.y; pix.size = info.size;
      pix.sx = 1; pix.sy = 1;
      pix.initialized = true;
      pixelEl.classList.add('is-visible');
      renderPixel();
      return;
    }
    clearSeq();
    hopTo(info.x, info.y, info.size, {
      onLand: () => {
        const latest = getPeriodRect(key);
        if (latest) {
          pix.x = latest.x; pix.y = latest.y; pix.size = latest.size;
          renderPixel();
        }
      }
    });
  }

  function syncPosition() {
    if (pix.anim || pix.playing) return;
    if (pix.navEl) {
      const pos = getHoverCoords(pix.navEl, pix.navMode);
      if (pos) {
        pix.x = pos.x; pix.y = pos.y; pix.size = pos.size;
        renderPixel();
      }
      return;
    }
    const info = getPeriodRect(pix.homeKey);
    if (info) {
      pix.x = info.x; pix.y = info.y; pix.size = info.size;
      renderPixel();
    }
  }

  function playLetterDance(key) {
    if (pix.anim || pix.navEl || pix.playing) return;
    const info = getPeriodRect(key);
    if (!info || info.y < 16 || info.y > window.innerHeight - 40) return;
    const heading = info.el.closest('h1, h2, h3');
    const word = heading ? heading.querySelector('.hop-word') : null;
    if (!word) return;
    const wr = word.getBoundingClientRect();
    if (wr.width < 24) return;

    pix.playing = true;
    const sz = Math.max(5, Math.round(info.size * 0.82));
    const topY = wr.top + Math.round(wr.height * 0.08) - sz - 2;
    const p1x = wr.right - Math.min(24, wr.width * 0.24);
    const p2x = wr.left + Math.min(26, wr.width * 0.34);

    hopTo(p1x, topY, sz, {
      arc: 14, duration: 230, rebound: 2,
      onLand: () => {
        pix.seqTimers.push(setTimeout(() => {
          if (!pix.playing) return;
          hopTo(p2x, topY, sz, {
            arc: 16, duration: 240, rebound: 2,
            onLand: () => {
              pix.seqTimers.push(setTimeout(() => {
                if (!pix.playing) return;
                const latest = getPeriodRect(key);
                if (!latest) { pix.playing = false; return; }
                hopTo(latest.x, latest.y, latest.size, {
                  arc: 18, duration: 260,
                  onLand: () => { pix.playing = false; }
                });
              }, 300));
            }
          });
        }, 220));
      }
    });
  }

  function pokeSquare() {
    clearSeq();
    const baseX = pix.x, baseY = pix.y, sz = pix.size;
    hopTo(baseX, baseY, sz, {
      arc: 20, duration: 250,
      onLand: () => {
        spawnSparks(baseX + sz / 2, baseY);
      }
    });
  }

  function pickActiveHomeKey() {
    const keys = scrollKeys.filter((k) => getPeriodRect(k));
    if (!keys.length) return sectionKeys[0];
    if (window.scrollY < 40) return keys[0];
    const vh = window.innerHeight;
    const docH = document.documentElement.scrollHeight;
    if (window.scrollY + vh >= docH - 40) return keys[keys.length - 1];
    let best = null;
    let bestDist = Infinity;
    for (const k of keys) {
      const info = getPeriodRect(k);
      if (!info) continue;
      if (info.y >= 12 && info.y <= vh * 0.82) {
        const d = Math.abs(info.y - vh * 0.28);
        if (d < bestDist) { bestDist = d; best = k; }
      }
    }
    if (best) return best;
    let fallback = keys[0];
    for (const k of keys) {
      const info = getPeriodRect(k);
      if (info && info.y <= vh * 0.5) fallback = k;
    }
    return fallback;
  }

  let scrollTimer = null;
  window.addEventListener('scroll', () => {
    syncPosition();
    clearTimeout(scrollTimer);
    scrollTimer = setTimeout(() => {
      const moved = Math.abs(window.scrollY - pix.lockScrollY);
      if (pix.hoverLocked && moved <= 40) return;
      pix.hoverLocked = false;
      const next = pickActiveHomeKey();
      if (pix.navEl || next !== pix.homeKey) dockTo(next, true);
    }, 95);
  }, { passive: true });
  window.addEventListener('resize', syncPosition);

  function scheduleIdle() {
    clearTimeout(pix.idleTimer);
    pix.idleTimer = setTimeout(() => {
      if (!pix.anim && !pix.navEl && !pix.playing) {
        pix.idleCount += 1;
        if (pix.idleCount % 2 === 0) {
          playLetterDance(pix.homeKey);
        } else {
          const info = getPeriodRect(pix.homeKey);
          if (info && info.y > 16 && info.y < window.innerHeight - 20) {
            hopTo(info.x, info.y, info.size, { arc: 14, duration: 260, rebound: 3 });
          }
        }
      }
      scheduleIdle();
    }, 5800);
  }

  pixelEl.addEventListener('click', (e) => {
    e.stopPropagation();
    if (!pix.navEl && Math.random() < 0.5) playLetterDance(pix.homeKey);
    else pokeSquare();
  });

  function dockFromHover(key) {
    if (!isRealPointerHover()) return;
    pix.hoverLocked = true;
    pix.lockScrollY = window.scrollY;
    if (pix.navEl || pix.homeKey !== key) dockTo(key, true);
  }

  periodEls.forEach((el) => {
    const key = el.dataset.periodHome;
    const heading = el.closest('h1, h2, h3');
    el.addEventListener('click', (e) => {
      e.stopPropagation();
      pix.hoverLocked = true;
      pix.lockScrollY = window.scrollY;
      if (!pix.navEl && pix.homeKey === key) playLetterDance(key);
      else dockTo(key, true);
    });
    if (heading) {
      heading.addEventListener('mouseenter', () => dockFromHover(key));
    }
  });

  function bindSectionDock(selector, key) {
    document.querySelectorAll(selector).forEach((el) => {
      el.addEventListener('mouseenter', (e) => {
        if (e.target && e.target.closest && e.target.closest('[data-hover-dot], #primary-sub-form')) return;
        dockFromHover(key);
      });
    });
  }
  bindSectionDock('#hero, #hero .hero-copy p, #hero .hero-planet', 'hero');
  bindSectionDock('.afse-lead-copy, .afse-articles, .afse-article-link, .afse-resources, .afse-resource-tile', 'newsletter');
  bindSectionDock('#experience > h2', 'experience');
  bindSectionDock('#work-er, #work-er .experience-item', 'work-er');
  bindSectionDock('#work-community, #work-community .experience-item', 'work-community');
  bindSectionDock('#projects, #projects .experience-row-link', 'projects');
  bindSectionDock('.now-section', 'now');
  bindSectionDock('.about-section', 'about');

  function bindHoverDot(selector) {
    document.querySelectorAll(selector).forEach((el) => {
      el.addEventListener('mouseenter', () => {
        if (!isRealPointerHover()) return;
        clearSeq();
        const pos = getHoverCoords(el, 'above');
        if (!pos || pos.y < 0 || pos.y > window.innerHeight - 8) return;
        pix.hoverLocked = true;
        pix.lockScrollY = window.scrollY;
        if (pix.navEl === el && pix.navMode === 'above') return;
        pix.navEl = el;
        pix.navMode = 'above';
        hopTo(pos.x, pos.y, pos.size);
      });
    });
  }
  bindHoverDot('[data-nav-dot]');
  bindHoverDot('[data-hover-dot]');

  const primaryForm = document.getElementById('primary-sub-form');
  const primaryEmail = document.getElementById('primary-email');
  if (primaryForm && primaryEmail) {
    function dockLeftOfEmail() {
      clearSeq();
      const pos = getHoverCoords(primaryEmail, 'left-center');
      if (!pos || pos.y < 4 || pos.y > window.innerHeight - 8) return;
      const alreadyThere = pix.navEl === primaryEmail && pix.navMode === 'left-center';
      pix.hoverLocked = true;
      pix.lockScrollY = window.scrollY;
      pix.navEl = primaryEmail;
      pix.navMode = 'left-center';
      if (alreadyThere) {
        pix.x = pos.x; pix.y = pos.y; pix.size = pos.size;
        renderPixel();
        return;
      }
      hopTo(pos.x, pos.y, pos.size);
    }
    primaryForm.addEventListener('mouseenter', () => { if (isRealPointerHover()) dockLeftOfEmail(); });
    primaryEmail.addEventListener('focus', dockLeftOfEmail);
    primaryEmail.addEventListener('input', () => { if (pix.navEl !== primaryEmail) dockLeftOfEmail(); });
  }

  requestAnimationFrame(() => {
    dockTo(pickActiveHomeKey(), false);
    scheduleIdle();
    setTimeout(() => {
      if (!pix.navEl && !pix.anim) hopTo(pix.x, pix.y, pix.size, { arc: 16, duration: 260, rebound: 3 });
    }, 450);
  });
}
