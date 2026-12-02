const root = document.documentElement;
const button = document.querySelector('.theme');
const themeListeners = [];

function setTheme(theme, save = false) {
  const dark = theme === 'dark';
  root.dataset.theme = dark ? 'dark' : 'light';
  const label = dark ? 'Switch to light mode' : 'Switch to dark mode';
  button.setAttribute('aria-label', label);
  button.setAttribute('aria-pressed', String(dark));
  button.title = label;
  document.querySelector('meta[name="theme-color"]').content = getComputedStyle(root).getPropertyValue('--lb-canvas').trim();
  if (save) try { localStorage.setItem('logan-theme', root.dataset.theme); } catch {}
  themeListeners.forEach((fn) => fn());
}
setTheme(root.dataset.theme);
button.addEventListener('click', () => setTheme(root.dataset.theme === 'dark' ? 'light' : 'dark', true));

const header = document.querySelector('.header');
const menuButton = document.querySelector('.menu-toggle');
const primaryNav = document.querySelector('#primary-nav');
header.setAttribute('data-lb-enhanced', '');
function setMenu(open) {
  header.toggleAttribute('data-menu-open', open);
  menuButton.setAttribute('aria-expanded', String(open));
  menuButton.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
  menuButton.querySelector('path').setAttribute('d', open ? 'M6 6l12 12M6 18 18 6' : 'M4 8h16M4 16h16');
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
window.matchMedia('(max-width:650px)').addEventListener('change', (event) => {
  if (event.matches && primaryNav.contains(document.activeElement)) menuButton.focus();
  setMenu(false);
});

/* Deterministic 1D Wolfram Rule 30 micro colophons hashed from each tile title. */
function hashTitleToRow(text, width) {
  let hash = 2166136261;
  for (let i = 0; i < text.length; i++) {
    hash ^= text.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  const row = new Uint8Array(width);
  for (let i = 0; i < width; i++) {
    hash = Math.imul(hash ^ (hash >>> 13), 1274126177);
    row[i] = (hash >>> 16) & 1;
  }
  return row;
}

function renderColophons() {
  const canvases = document.querySelectorAll('.micro-colophon');
  if (!canvases.length) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const rootStyle = getComputedStyle(root);
  const ink = rootStyle.getPropertyValue('--lb-ink').trim() || '#101527';

  canvases.forEach((canvas) => {
    const owner = canvas.closest('[data-colophon]');
    if (!owner) return;
    const cssWidth = parseInt(canvas.getAttribute('width'), 10) || 52;
    const cssHeight = parseInt(canvas.getAttribute('height'), 10) || 16;
    canvas.style.width = `${cssWidth}px`;
    canvas.style.height = `${cssHeight}px`;
    canvas.width = Math.round(cssWidth * dpr);
    canvas.height = Math.round(cssHeight * dpr);

    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, cssWidth, cssHeight);

    const ownerStyle = getComputedStyle(owner);
    const accent = (
      ownerStyle.getPropertyValue('--colophon-accent').trim() ||
      ownerStyle.getPropertyValue('--accent').trim() ||
      ink
    );

    const cell = 2;
    const cols = Math.floor(cssWidth / cell);
    const rows = Math.floor(cssHeight / cell);
    let row = hashTitleToRow(owner.dataset.colophon || 'thorneloe', cols);

    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        if (row[x]) {
          ctx.fillStyle = y === 0 ? ink : accent;
          ctx.globalAlpha = 0.28 + (y / rows) * 0.46;
          ctx.fillRect(x * cell, y * cell, cell - 0.35, cell - 0.35);
        }
      }
      const next = new Uint8Array(cols);
      for (let x = 0; x < cols; x++) {
        const pattern = (row[(x - 1 + cols) % cols] << 2) | (row[x] << 1) | row[(x + 1) % cols];
        next[x] = (30 >> pattern) & 1;
      }
      row = next;
    }
    ctx.globalAlpha = 1;
  });
}

themeListeners.push(renderColophons);
renderColophons();

/* Quiet Paper Margin Drift — background Conway's Game of Life (B3/S23). */
(function initBackgroundLife() {
  const canvas = document.querySelector('.life-bg');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const toggleBtn = document.querySelector('.life-toggle');
  const statusEl = toggleBtn ? toggleBtn.querySelector('.life-status') : null;
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const isReadingPage = Boolean(document.querySelector('.about-page'));

  const CELL = 12;
  const STEP_MS = 270;
  let cols = 0;
  let rows = 0;
  let grid = new Uint8Array(0);
  let age = new Uint8Array(0);
  let gen = 0;
  let running = !reducedMotion.matches;
  let userPaused = reducedMotion.matches;
  let lastTick = 0;
  let rafId = 0;

  function setCell(x, y, val) {
    const cx = ((x % cols) + cols) % cols;
    const cy = ((y % rows) + rows) % rows;
    const idx = cy * cols + cx;
    grid[idx] = val;
    age[idx] = val ? 1 : 0;
  }

  function plantGlider(cx, cy, dx, dy) {
    [[0, 0], [1, 0], [2, 0], [2, -1], [1, -2]].forEach(([ox, oy]) => {
      setCell(cx + ox * dx, cy + oy * dy, 1);
    });
  }

  function plantLWSS(cx, cy) {
    [[1, 0], [4, 0], [0, 1], [0, 2], [4, 2], [0, 3], [1, 3], [2, 3], [3, 3]].forEach(([ox, oy]) => {
      setCell(cx + ox, cy + oy, 1);
    });
  }

  function seed() {
    grid = new Uint8Array(cols * rows);
    age = new Uint8Array(cols * rows);
    gen = 0;
    const count = Math.max(8, Math.min(26, Math.floor((cols * rows) / 520)));
    for (let i = 0; i < count; i++) {
      const rx = Math.floor(Math.random() * cols);
      const ry = Math.floor(Math.random() * rows);
      const pick = Math.random();
      if (pick < 0.52) {
        plantGlider(rx, ry, Math.random() < 0.5 ? 1 : -1, Math.random() < 0.5 ? 1 : -1);
      } else if (pick < 0.78) {
        plantLWSS(rx, ry);
      } else {
        [[1, 0], [2, 0], [0, 1], [1, 1], [1, 2]].forEach(([ox, oy]) => setCell(rx + ox, ry + oy, 1));
      }
    }
  }

  function syncToggleUI() {
    if (!toggleBtn || !statusEl) return;
    const paused = !running;
    toggleBtn.setAttribute('aria-pressed', String(paused));
    toggleBtn.title = paused ? 'Resume background automaton' : 'Pause background automaton';
    statusEl.textContent = `GEN ${String(gen).padStart(4, '0')} · ${paused ? 'PAUSED' : 'LIFE'}`;
  }

  function resize() {
    const width = window.innerWidth;
    const height = window.innerHeight;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.max(1, Math.floor(width * dpr));
    canvas.height = Math.max(1, Math.floor(height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const nextCols = Math.max(16, Math.ceil(width / CELL));
    const nextRows = Math.max(16, Math.ceil(height / CELL));
    if (nextCols !== cols || nextRows !== rows) {
      cols = nextCols;
      rows = nextRows;
      seed();
    }
    draw();
  }

  function step() {
    const next = new Uint8Array(cols * rows);
    const nextAge = new Uint8Array(cols * rows);
    let aliveCount = 0;

    for (let y = 0; y < rows; y++) {
      const yUp = ((y - 1 + rows) % rows) * cols;
      const yMid = y * cols;
      const yDown = ((y + 1) % rows) * cols;
      for (let x = 0; x < cols; x++) {
        const xL = (x - 1 + cols) % cols;
        const xR = (x + 1) % cols;
        const neighbors = (
          grid[yUp + xL] + grid[yUp + x] + grid[yUp + xR] +
          grid[yMid + xL] + grid[yMid + xR] +
          grid[yDown + xL] + grid[yDown + x] + grid[yDown + xR]
        );
        const idx = yMid + x;
        const alive = grid[idx];
        const born = !alive && neighbors === 3;
        const survive = alive && (neighbors === 2 || neighbors === 3);
        if (born || survive) {
          next[idx] = 1;
          nextAge[idx] = born ? 1 : Math.min(255, age[idx] + 1);
          aliveCount++;
        }
      }
    }

    grid = next;
    age = nextAge;
    gen = (gen + 1) % 10000;

    if (aliveCount < 16) {
      plantGlider(Math.floor(Math.random() * cols), Math.floor(Math.random() * rows), 1, 1);
    }
    syncToggleUI();
  }

  function draw() {
    const width = window.innerWidth;
    const height = window.innerHeight;
    ctx.clearRect(0, 0, width, height);

    const style = getComputedStyle(root);
    const ink = style.getPropertyValue('--lb-ink').trim() || '#101527';
    const red = style.getPropertyValue('--lb-red').trim() || '#bf3030';
    const dark = root.dataset.theme === 'dark';
    const baseAlpha = isReadingPage ? (dark ? 0.08 : 0.06) : (dark ? 0.11 : 0.09);
    const sparkAlpha = Math.min(0.32, baseAlpha * 2.15);
    const pad = 1.5;
    const size = CELL - pad * 2;

    for (let y = 0; y < rows; y++) {
      const rowOffset = y * cols;
      const py = y * CELL + pad;
      for (let x = 0; x < cols; x++) {
        const idx = rowOffset + x;
        if (!grid[idx]) continue;
        const newborn = age[idx] === 1;
        ctx.fillStyle = newborn ? red : ink;
        ctx.globalAlpha = newborn ? sparkAlpha : baseAlpha;
        ctx.fillRect(x * CELL + pad, py, size, size);
      }
    }
    ctx.globalAlpha = 1;
  }

  function tick(ts) {
    if (running && !document.hidden && ts - lastTick >= STEP_MS) {
      lastTick = ts;
      step();
      draw();
    }
    if (running) rafId = requestAnimationFrame(tick);
  }

  function setRunning(nextRunning) {
    running = nextRunning;
    syncToggleUI();
    cancelAnimationFrame(rafId);
    if (running) {
      lastTick = performance.now();
      rafId = requestAnimationFrame(tick);
    }
  }

  if (toggleBtn) {
    toggleBtn.addEventListener('click', () => {
      userPaused = running;
      setRunning(!running);
    });
  }

  const OPEN_PAPER_EXCLUSIONS = 'a, button, input, select, textarea, .lb-tile, .lb-row, .lb-header, .hero-copy, .hero-art, .lb-list, .hero-socials';
  const WAKE_MOTIFS = [
    [[0, 0], [1, 0], [0, 1], [1, -1]],
    [[0, 0], [-1, 0], [0, 1], [-1, -1]],
    [[0, 0], [1, 0], [0, -1], [1, 1]],
    [[0, 0], [0, 1], [1, 0]]
  ];
  let lastWakeTime = 0;
  let lastWakeX = -999;
  let lastWakeY = -999;

  function localPopulation(cx, cy, radius) {
    let total = 0;
    for (let dy = -radius; dy <= radius; dy++) {
      const y = ((cy + dy) % rows + rows) % rows;
      const rowOffset = y * cols;
      for (let dx = -radius; dx <= radius; dx++) {
        const x = ((cx + dx) % cols + cols) % cols;
        total += grid[rowOffset + x];
      }
    }
    return total;
  }

  document.addEventListener('pointermove', (event) => {
    if (!running || event.pointerType === 'touch') return;
    if (event.target.closest(OPEN_PAPER_EXCLUSIONS)) return;
    const now = performance.now();
    if (now - lastWakeTime < 85) return;
    const gx = Math.floor(event.clientX / CELL);
    const gy = Math.floor(event.clientY / CELL);
    if (Math.hypot(gx - lastWakeX, gy - lastWakeY) < 2) return;
    lastWakeTime = now;
    lastWakeX = gx;
    lastWakeY = gy;
    if (localPopulation(gx, gy, 3) >= 10) return;
    const motif = WAKE_MOTIFS[Math.floor(Math.random() * WAKE_MOTIFS.length)];
    motif.forEach(([ox, oy]) => setCell(gx + ox, gy + oy, 1));
    draw();
  }, { passive: true });

  document.addEventListener('click', (event) => {
    if (!running) return;
    if (window.getSelection && String(window.getSelection()).length > 0) return;
    if (event.target.closest(OPEN_PAPER_EXCLUSIONS)) {
      return;
    }
    const gx = Math.floor(event.clientX / CELL);
    const gy = Math.floor(event.clientY / CELL);
    plantGlider(gx, gy, Math.random() < 0.5 ? 1 : -1, Math.random() < 0.5 ? 1 : -1);
    draw();
  });

  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && running) {
      lastTick = performance.now();
      cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(tick);
    }
  });

  reducedMotion.addEventListener('change', (event) => {
    if (event.matches) {
      setRunning(false);
    } else if (!userPaused) {
      setRunning(true);
    }
  });

  let resizeTimer = 0;
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(resize, 120);
  });

  themeListeners.push(draw);
  resize();
  syncToggleUI();
  if (running) rafId = requestAnimationFrame(tick);
})();
