/**
 * Motor Visual Vectorial High-DPI — Mundo Ranuk v5.0
 * Atlas cartográfico vivo con costas orgánicas suavizadas, batimetría, gratícula náutica,
 * Rosa de los Vientos, barra de escala, ríos con corriente animada, streamlines de viento,
 * red persistente de comercio/diplomacia, iluminación nocturna, minimapa interactivo,
 * zoom anclado sin deriva, inercia de arrastre, soporte nativo mouse/trackpad y clic derecho.
 */
import {
  META_ESTACION,
  dibujarEstacionOverlay2D,
  dibujarRutasMaritimas2D,
  dibujarObjetosMundo2D,
  dibujarInteracciones2D,
} from './v5/atlas2d/v5_layers.js?v=70';
import { escudoSVG } from './vectores_svg.js';

const AGUA = 0, ARENA = 1, PASTO = 2, BOSQUE = 3, PIEDRA = 4, MONTANA = 5;

const BIOMA_COLOR = {
  oceano: '#0e3252',
  costa: '#18547d',
  playa: '#ebd192',
  duna: '#dfb874',
  estepa: '#a3b65e',
  pradera: '#57b854',
  pantano: '#3d825e',
  bosque: '#2d8544',
  selva: '#217341',
  bosque_alto: '#2e7048',
  tundra: '#7da1a4',
  colina: '#7b8590',
  roca_viva: '#828b96',
  ceniza: '#665e66',
  montana: '#606a78',
  volcan: '#52444d',
};

const TERRENO_FALLBACK = {
  [AGUA]: '#113857',
  [ARENA]: '#dcc188',
  [PASTO]: '#4d9b5c',
  [BOSQUE]: '#2a6f42',
  [PIEDRA]: '#757f8a',
  [MONTANA]: '#5a6370',
};

const COLOR_OFICIO = {
  granjero: '#d8c45e', recolector: '#7fd685', pescador: '#4fc5d8',
  talador: '#3ba66b', constructor: '#eb9d4d', sacerdote: '#f5e8c7',
  erudito: '#6ab4f0', guardia: '#e55863', mercader: '#f0c451', alquimista: '#b482ff',
};

function h2(x, y, s = 0) {
  let n = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(s, 1274126177);
  n = (n ^ (n >>> 13)) >>> 0;
  return (n % 10000) / 10000;
}

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function truncarPalabra(txt, max = 36) {
  const s = String(txt || '').trim();
  if (s.length <= max) return s;
  const cut = s.slice(0, max);
  const idx = cut.lastIndexOf(' ');
  return (idx > max * 0.45 ? cut.slice(0, idx) : cut).replace(/[,;:\-]+$/, '') + '…';
}

export class MotorVectorial {
  constructor(canvas, opts = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.tooltipEl = opts.tooltipEl || null;
    this.onSelect = opts.onSelect || null;
    this.onContextMenu = opts.onContextMenu || null;
    this.onSnapshot = opts.onSnapshot || null;
    this.onConnection = opts.onConnection || null;

    this.mapa = null;
    this.elevacion = null;
    this.biomas = null;
    this.rios = [];
    this.fertilidad = null;
    this.ancho = 96;
    this.alto = 60;
    this.snap = null;
    this.versionMapa = -1;
    this.capaMapa = 'superficie';
    this.subsuelo = null;
    this.mineralesMapa = {};

    // Capas vectoriales configurables desde la UI
    this.capas = {
      contornos: true,
      rios: true,
      vectores: true,
      rutas_comercio: true,
      territorios: true,
      halos_ilustres: true,
      facciones_territorio: false,
      fertilidad: false,
      etiquetas: true,
      pensamientos: true,
      atmosfera: true,
      minimapa: true,
      brujula: true,
    };

    // Cámara suave en coordenadas de mundo (tile units)
    this.cam = { x: 32, y: 20, zoom: 18, gx: 32, gy: 20, gzoom: 18 };
    this.vel = { x: 0, y: 0 }; // inercia al soltar arrastre
    this.seguirModo = null; // null | 'lider' | 'ciudad' | 'arco'

    // Modo de rueda/trackpad: 'auto' | 'mouse' | 'trackpad'
    try {
      this.modoControl = localStorage.getItem('ranuk_control_mode') || 'auto';
    } catch (_) {
      this.modoControl = 'auto';
    }

    this.dragging = false;
    this.draggingMinimap = false;
    this.dragMoved = false;
    this.dragDist = 0;
    this.lastMouse = { x: 0, y: 0 };
    this.lastMoveTs = 0;
    this.mouseScreen = { x: 0, y: 0 };
    this.hoverHit = null;
    this.keys = {};
    this._minimapRect = { x: 0, y: 0, w: 168, h: 105 };

    // Offscreen cache del mapa base
    this.tilePx = 28;
    this.terrainCanvas = document.createElement('canvas');
    this.terrainDirty = true;

    // Entidades interpoladas a 60 FPS
    this.agentesVis = new Map();
    this.criaturasVis = new Map();
    this.caravanasVis = new Map();
    this.flashes = [];
    this._cambiosVistos2D = new Set();
    this.particulasCoC = [];
    this.particulasEst = Array.from({ length: 42 }, (_, i) => ({
      x: (i * 9.7) % 64,
      y: (i * 5.3) % 40,
      vx: 0.45 + (i % 3) * 0.25,
      vy: 0.85 + (i % 4) * 0.35,
    }));
    this.bandadas = Array.from({ length: 5 }, (_, i) => ({
      x: (i * 13 + 7) % 64,
      y: 6 + (i * 7) % 28,
      vx: 1.4 + (i % 3) * 0.45,
      vy: (i % 2 === 0 ? 0.22 : -0.18),
      n: 3 + (i % 3),
      ph: i * 1.7,
    }));
    this.cambiosVistos = new Set();

    // Partículas de clima, nubes, streamlines de viento y humo
    this.nubes = Array.from({ length: 10 }, (_, i) => ({
      x: h2(i, 1) * 64, y: h2(i, 2) * 40, rx: 3.5 + h2(i, 3) * 4.5, ry: 1.6 + h2(i, 4) * 2.2, spd: 0.12 + h2(i, 5) * 0.2,
    }));
    this.gotas = Array.from({ length: 150 }, (_, i) => ({
      x: h2(i, 7) * 1.2, y: h2(i, 8) * 1.2, spd: 0.35 + h2(i, 9) * 0.45,
    }));
    this.vientos = Array.from({ length: 24 }, (_, i) => ({
      x: h2(i, 41) * 64, y: h2(i, 42) * 40, len: 3.5 + h2(i, 43) * 4.5, spd: 4.5 + h2(i, 44) * 4.0, phase: h2(i, 45) * 6.28,
    }));
    this.luciernagas = Array.from({ length: 34 }, (_, i) => ({
      x: 4 + h2(i, 61) * 56, y: 4 + h2(i, 62) * 32, ph: h2(i, 63) * 6.28, sp: 0.6 + h2(i, 64) * 1.1,
    }));
    this._eraAnterior = null;
    this._eraPulse = 0; // 0..1 destello dorado cuando cambia de era
    this._rayoAlpha = 0; // destello sutil de relámpago en tormenta

    this.running = true;
    this.pausedRender = false;
    this.time = 0;
    this.lastFrame = performance.now();
    this.es = null;
    this._bindEvents();
    this.resize();
  }

  setModoControl(modo) {
    if (!['auto', 'mouse', 'trackpad'].includes(modo)) return;
    this.modoControl = modo;
    try { localStorage.setItem('ranuk_control_mode', modo); } catch (_) {}
  }

  setCapaMapa(capa) {
    this.capaMapa = capa === 'subsuelo' ? 'subsuelo' : 'superficie';
  }

  setSubsuelo(subData) {
    if (subData && subData.tiles) this.subsuelo = subData;
  }

  _drawUnderground2D(g, z) {
    const sub = this.subsuelo;
    if (!sub || !sub.tiles) return;
    const w = Number(sub.ancho) || this.ancho;
    const h = Number(sub.alto) || this.alto;
    const tiles = sub.tiles;
    const COL_SUB = {
      '.': '#090b12',
      '0': '#1e2330',
      '1': '#394158',
      '2': '#1b89b8',
      '3': '#7cf0ff',
      '4': '#d6a44a',
      '5': '#ff521c',
      '6': '#48f09c',
      '7': '#b896ff',
    };
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const ch = tiles[y * w + x] || '.';
        g.fillStyle = COL_SUB[ch] || '#090b12';
        g.fillRect(x * z, y * z, z + 0.5, z + 0.5);
        if (ch === '3' || ch === '6' || ch === '5') {
          g.fillStyle = ch === '3' ? 'rgba(180,250,255,0.45)' : ch === '6' ? 'rgba(120,255,190,0.42)' : 'rgba(255,180,70,0.48)';
          const r = z * (0.24 + Math.sin(this.time * 2.8 + x + y) * 0.08);
          g.beginPath();
          g.arc((x + 0.5) * z, (y + 0.5) * z, Math.max(1.5, r), 0, Math.PI * 2);
          g.fill();
        }
      }
    }
    for (const acc of (sub.accesos || [])) {
      g.save();
      g.strokeStyle = '#ffd966';
      g.lineWidth = Math.max(1.5, z * 0.14);
      g.beginPath();
      g.arc((acc.x + 0.5) * z, (acc.y + 0.5) * z, z * 0.65, 0, Math.PI * 2);
      g.stroke();
      g.restore();
    }
    for (const asub of (sub.asentamientos || [])) {
      g.fillStyle = '#fff1b8';
      g.fillRect((asub.x + 0.2) * z, (asub.y + 0.2) * z, z * 0.6, z * 0.6);
    }
    for (const cr of (sub.criaturas_visibles || [])) {
      g.fillStyle = '#a0f2ff';
      g.beginPath();
      g.arc((cr.x + 0.5) * z, (cr.y + 0.5) * z, Math.max(2, z * 0.22), 0, Math.PI * 2);
      g.fill();
    }
  }

  pausarRender() {
    this.pausedRender = true;
    if (this.tooltipEl) this.tooltipEl.style.opacity = '0';
  }

  reanudarRender() {
    this.pausedRender = false;
    this.lastFrame = performance.now();
    this.resize();
  }

  // ---------- Eventos Mouse / Trackpad / Teclado ----------

  _inMinimap(sx, sy) {
    if (!this.capas.minimapa || this.cssW < 520) return false;
    const r = this._minimapRect;
    return sx >= r.x && sx <= r.x + r.w && sy >= r.y && sy <= r.y + r.h;
  }

  _flyFromMinimap(sx, sy) {
    const r = this._minimapRect;
    const u = clamp((sx - r.x) / r.w, 0, 1);
    const v = clamp((sy - r.y) / r.h, 0, 1);
    this.cam.gx = u * this.ancho;
    this.cam.gy = v * this.alto;
    this.vel.x = 0;
    this.vel.y = 0;
    this.seguirModo = null;
  }

  _bindEvents() {
    const c = this.canvas;
    window.addEventListener('resize', () => this.resize());

    // Wheel / Trackpad: zoom proporcional anclado al cursor (0 deriva!) + pan fluido
    c.addEventListener('wheel', (e) => {
      if (this.pausedRender) return;
      e.preventDefault();

      const rect = c.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;

      // Normalizar delta según deltaMode (0=px, 1=lines, 2=pages)
      const scale = e.deltaMode === 1 ? 26 : e.deltaMode === 2 ? 120 : 1;
      const dx = e.deltaX * scale;
      const dy = e.deltaY * scale;

      const esPinch = e.ctrlKey; // macOS Safari & Chrome pinch-to-zoom
      const esAltZoom = e.altKey || e.metaKey;
      const tieneHorizontal = Math.abs(dx) > 1.5;

      let hacerPan = false;
      if (esPinch || esAltZoom) {
        hacerPan = false;
      } else if (this.modoControl === 'trackpad') {
        hacerPan = true;
      } else if (this.modoControl === 'mouse') {
        hacerPan = tieneHorizontal && Math.abs(dx) > Math.abs(dy) * 1.4;
      } else {
        // Modo 'auto': deslizamiento horizontal/diagonal en trackpad mueve el mapa;
        // scroll vertical puro o rueda de ratón hace zoom suave anclado al cursor.
        hacerPan = tieneHorizontal && Math.abs(dx) >= Math.abs(dy) * 0.45;
      }

      this.vel.x = 0;
      this.vel.y = 0;
      this.seguirModo = null;

      if (hacerPan) {
        const zRef = Math.max(8, this.cam.gzoom);
        this.cam.gx += dx / zRef;
        this.cam.gy += dy / zRef;
        return;
      }

      // Zoom proporcional continuo sin deriva lateral: anclado contra cam.gx/gy/gzoom!
      const clampedDy = clamp(dy, -110, 110);
      const sens = esPinch ? 0.011 : 0.0026;
      const prevGzoom = this.cam.gzoom;
      const nextGzoom = clamp(prevGzoom * Math.exp(-clampedDy * sens), 7.5, 68);
      if (Math.abs(nextGzoom - prevGzoom) < 1e-4) return;

      const worldAnchor = this.screenToWorldTarget(sx, sy);
      const ratio = nextGzoom / prevGzoom;
      this.cam.gzoom = nextGzoom;
      this.cam.gx = worldAnchor.x - (worldAnchor.x - this.cam.gx) / ratio;
      this.cam.gy = worldAnchor.y - (worldAnchor.y - this.cam.gy) / ratio;
    }, { passive: false });

    // Safari GestureEvent (pinch nativo en macOS Safari cuando gesturechange se dispara)
    let safariBaseZoom = null;
    c.addEventListener('gesturestart', (e) => {
      if (this.pausedRender) return;
      e.preventDefault();
      safariBaseZoom = this.cam.gzoom;
    });
    c.addEventListener('gesturechange', (e) => {
      if (this.pausedRender || safariBaseZoom == null) return;
      e.preventDefault();
      const prev = this.cam.gzoom;
      const next = clamp(safariBaseZoom * e.scale, 7.5, 68);
      const anchor = this.screenToWorldTarget(this.mouseScreen.x, this.mouseScreen.y);
      const ratio = next / prev;
      this.cam.gzoom = next;
      this.cam.gx = anchor.x - (anchor.x - this.cam.gx) / ratio;
      this.cam.gy = anchor.y - (anchor.y - this.cam.gy) / ratio;
      this.seguirModo = null;
    });
    c.addEventListener('gestureend', () => { safariBaseZoom = null; });

    c.addEventListener('mousedown', (e) => {
      if (this.pausedRender) return;
      const rect = c.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      this.mouseScreen = { x: sx, y: sy };

      if (e.button === 0 && this._inMinimap(sx, sy)) {
        this.draggingMinimap = true;
        this._flyFromMinimap(sx, sy);
        c.style.cursor = 'grabbing';
        return;
      }
      if (e.button !== 0 && e.button !== 1) return;
      if (e.button === 1) e.preventDefault();
      this.dragging = true;
      this.dragMoved = false;
      this.dragDist = 0;
      this.vel.x = 0;
      this.vel.y = 0;
      this.lastMouse = { x: e.clientX, y: e.clientY };
      this.lastMoveTs = performance.now();
      c.style.cursor = 'grabbing';
    });

    window.addEventListener('mousemove', (e) => {
      if (this.pausedRender) return;
      const rect = c.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      this.mouseScreen = { x: sx, y: sy };

      if (this.draggingMinimap) {
        this._flyFromMinimap(sx, sy);
        return;
      }

      if (this.dragging) {
        const now = performance.now();
        const dt = Math.max(0.004, Math.min(0.06, (now - this.lastMoveTs) / 1000));
        const dx = e.clientX - this.lastMouse.x;
        const dy = e.clientY - this.lastMouse.y;
        this.dragDist += Math.hypot(dx, dy);
        if (this.dragDist > 4) this.dragMoved = true;

        const dwx = -dx / Math.max(7.5, this.cam.zoom);
        const dwy = -dy / Math.max(7.5, this.cam.zoom);
        this.cam.gx += dwx;
        this.cam.gy += dwy;
        // Seguimiento inmediato al arrastrar (sin latencia gomosa)
        this.cam.x += dwx * 0.72;
        this.cam.y += dwy * 0.72;

        // Velocidad suavizada para inercia al soltar
        this.vel.x = this.vel.x * 0.55 + (dwx / dt) * 0.45;
        this.vel.y = this.vel.y * 0.55 + (dwy / dt) * 0.45;

        this.seguirModo = null;
        this.lastMouse = { x: e.clientX, y: e.clientY };
        this.lastMoveTs = now;
        if (this.tooltipEl) this.tooltipEl.style.opacity = '0';
      } else if (e.target === c) {
        if (this._inMinimap(sx, sy)) {
          c.style.cursor = 'pointer';
          if (this.tooltipEl) this.tooltipEl.style.opacity = '0';
          return;
        }
        this._actualizarTooltip();
      }
    });

    window.addEventListener('mouseup', (e) => {
      if (this.pausedRender) return;
      if (this.draggingMinimap) {
        this.draggingMinimap = false;
        c.style.cursor = 'grab';
        return;
      }
      if (this.dragging) {
        // Si el mouse se quedó quieto >90ms antes de soltar, anular inercia
        if (performance.now() - this.lastMoveTs > 90) {
          this.vel.x = 0;
          this.vel.y = 0;
        } else {
          this.vel.x = clamp(this.vel.x, -45, 45);
          this.vel.y = clamp(this.vel.y, -45, 45);
        }
        if (!this.dragMoved && e.target === c && e.button === 0) {
          const w = this.screenToWorld(this.mouseScreen.x, this.mouseScreen.y);
          this._clickMundo(w.x, w.y);
        }
      }
      this.dragging = false;
      c.style.cursor = this.hoverHit ? 'pointer' : 'grab';
    });

    // Doble clic: acercar suavemente al punto clickeado (o recentrar si ya está muy cerca)
    c.addEventListener('dblclick', (e) => {
      if (this.pausedRender) return;
      const rect = c.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      if (this._inMinimap(sx, sy)) return;
      const w = this.screenToWorld(sx, sy);
      this.vel.x = 0;
      this.vel.y = 0;
      if (this.cam.gzoom >= 38) {
        this.recentrar();
      } else {
        this.enfocar(w.x, w.y, Math.min(44, Math.max(24, this.cam.gzoom * 1.75)));
      }
    });

    // Menú contextual con clic derecho sobre el mapa
    c.addEventListener('contextmenu', (e) => {
      if (this.pausedRender) return;
      e.preventDefault();
      const rect = c.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      if (this._inMinimap(sx, sy)) return;
      const w = this.screenToWorld(sx, sy);
      const ix = clamp(Math.floor(w.x), 0, this.ancho - 1);
      const iy = clamp(Math.floor(w.y), 0, this.alto - 1);
      const bio = this.biomas?.[iy]?.[ix] || 'tierra';
      const hit = this._hitTest(w.x, w.y);
      if (this.onContextMenu) {
        this.onContextMenu({
          screenX: sx, screenY: sy, clientX: e.clientX, clientY: e.clientY,
          worldX: w.x, worldY: w.y, tileX: ix, tileY: iy, bioma: bio, hit,
        });
      }
    });

    c.addEventListener('mouseleave', () => {
      if (this.tooltipEl) this.tooltipEl.style.opacity = '0';
    });

    // Soporte táctil completo (Telegram Mini App / celular): 1 dedo pan, 2 dedos pinch-zoom, tap selección
    let touchState = null;
    c.addEventListener('touchstart', (e) => {
      if (this.pausedRender) return;
      const rect = c.getBoundingClientRect();
      if (e.touches.length === 1) {
        const t = e.touches[0];
        touchState = {
          mode: 'pan', x: t.clientX, y: t.clientY,
          sx: t.clientX - rect.left, sy: t.clientY - rect.top,
          moved: false, dist: 0,
        };
        this.vel.x = 0; this.vel.y = 0;
        this.seguirModo = null;
      } else if (e.touches.length === 2) {
        e.preventDefault();
        const t0 = e.touches[0], t1 = e.touches[1];
        const d = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY);
        const mx = (t0.clientX + t1.clientX) * 0.5 - rect.left;
        const my = (t0.clientY + t1.clientY) * 0.5 - rect.top;
        touchState = {
          mode: 'pinch', d0: Math.max(10, d), z0: this.cam.gzoom,
          mx, my, moved: true,
        };
      }
    }, { passive: false });

    c.addEventListener('touchmove', (e) => {
      if (this.pausedRender || !touchState) return;
      const rect = c.getBoundingClientRect();
      if (e.touches.length === 1 && touchState.mode === 'pan') {
        e.preventDefault();
        const t = e.touches[0];
        const dx = t.clientX - touchState.x;
        const dy = t.clientY - touchState.y;
        touchState.dist += Math.hypot(dx, dy);
        if (touchState.dist > 8) touchState.moved = true;
        touchState.x = t.clientX;
        touchState.y = t.clientY;
        const zRef = Math.max(8, this.cam.gzoom);
        this.cam.gx -= dx / zRef;
        this.cam.gy -= dy / zRef;
      } else if (e.touches.length === 2) {
        e.preventDefault();
        const t0 = e.touches[0], t1 = e.touches[1];
        const d = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY);
        const mx = (t0.clientX + t1.clientX) * 0.5 - rect.left;
        const my = (t0.clientY + t1.clientY) * 0.5 - rect.top;
        if (touchState.mode !== 'pinch') {
          touchState = { mode: 'pinch', d0: Math.max(10, d), z0: this.cam.gzoom, mx, my, moved: true };
          return;
        }
        const prev = this.cam.gzoom;
        const next = clamp(touchState.z0 * (d / touchState.d0), 7.5, 68);
        const anchor = this.screenToWorldTarget(mx, my);
        const ratio = next / prev;
        this.cam.gzoom = next;
        this.cam.gx = anchor.x - (anchor.x - this.cam.gx) / ratio;
        this.cam.gy = anchor.y - (anchor.y - this.cam.gy) / ratio;
      }
    }, { passive: false });

    c.addEventListener('touchend', (e) => {
      if (this.pausedRender || !touchState) return;
      if (touchState.mode === 'pan' && !touchState.moved && e.touches.length === 0) {
        const w = this.screenToWorld(touchState.sx, touchState.sy);
        this._clickMundo(w.x, w.y);
      }
      if (e.touches.length === 0) touchState = null;
    });

    window.addEventListener('keydown', (e) => {
      if (this.pausedRender) return;
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) return;
      const k = e.key.toLowerCase();
      if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(k)) {
        this.keys[k] = true;
      } else if (k === '+' || k === '=') {
        this.zoomRel(1.22);
      } else if (k === '-' || k === '_') {
        this.zoomRel(0.82);
      } else if (k === '0' || k === 'r') {
        this.recentrar();
      }
    });
    window.addEventListener('keyup', (e) => {
      this.keys[e.key.toLowerCase()] = false;
    });
  }

  resize() {
    const parent = this.canvas.parentElement;
    if (!parent) return;
    const rect = parent.getBoundingClientRect();
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    this.cssW = Math.max(300, rect.width);
    this.cssH = Math.max(200, rect.height);
    this.canvas.width = Math.floor(this.cssW * dpr);
    this.canvas.height = Math.floor(this.cssH * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    // Posición del minimapa (esquina inferior derecha, sobre la barra inferior)
    const mw = Math.min(182, Math.max(132, Math.floor(this.cssW * 0.175)));
    const mh = Math.round(mw * (this.alto / Math.max(1, this.ancho)));
    this._minimapRect = { x: this.cssW - mw - 14, y: this.cssH - mh - 56, w: mw, h: mh };

    if (!this._fitted) {
      this.recentrar();
      this._fitted = true;
    }
  }

  worldToScreen(wx, wy) {
    return {
      x: (wx - this.cam.x) * this.cam.zoom + this.cssW * 0.5,
      y: (wy - this.cam.y) * this.cam.zoom + this.cssH * 0.5,
    };
  }

  screenToWorld(sx, sy) {
    return {
      x: (sx - this.cssW * 0.5) / this.cam.zoom + this.cam.x,
      y: (sy - this.cssH * 0.5) / this.cam.zoom + this.cam.y,
    };
  }

  screenToWorldTarget(sx, sy) {
    return {
      x: (sx - this.cssW * 0.5) / this.cam.gzoom + this.cam.gx,
      y: (sy - this.cssH * 0.5) / this.cam.gzoom + this.cam.gy,
    };
  }

  recentrar() {
    this.seguirModo = null;
    this.vel.x = 0;
    this.vel.y = 0;
    this.cam.gx = this.ancho * 0.5;
    this.cam.gy = this.alto * 0.5;
    const zx = (this.cssW * 0.90) / this.ancho;
    const zy = (this.cssH * 0.82) / this.alto;
    this.cam.gzoom = clamp(Math.min(zx, zy), 10, 26);
  }

  enfocar(wx, wy, zoom = 28) {
    if (typeof wx !== 'number' || typeof wy !== 'number') return;
    this.seguirModo = null;
    this.vel.x = 0;
    this.vel.y = 0;
    this.cam.gx = clamp(wx, 0, this.ancho);
    this.cam.gy = clamp(wy, 0, this.alto);
    this.cam.gzoom = clamp(Math.max(this.cam.gzoom, zoom), 8, 66);
  }

  zoomRel(factor) {
    this.cam.gzoom = clamp(this.cam.gzoom * factor, 7.5, 68);
  }

  seguir(modo) {
    this.seguirModo = modo;
    this.vel.x = 0;
    this.vel.y = 0;
    if (modo === 'ciudad' && this.snap) {
      const ciu = (this.snap.lugares || []).filter(l => l.ciudad && !l.caida).sort((a, b) => (b.obras || 0) - (a.obras || 0));
      if (ciu[0]) this.enfocar(ciu[0].x + 0.5, ciu[0].y + 0.5, 28);
    } else if (modo === 'arco' && this.snap && this.snap.arcos?.length) {
      const a = this.snap.arcos[0];
      this.enfocar(a.x, a.y, 26);
    }
  }

  setCapa(nombre, valor) {
    this.capas[nombre] = !!valor;
    if (['contornos', 'rios', 'fertilidad'].includes(nombre)) {
      this.terrainDirty = true;
    }
  }

  // ---------- Red & Datos ----------

  async iniciar() {
    await this.cargarEstadoInicial();
    this.conectarStream();
    this._loop(performance.now());
  }

  async cargarEstadoInicial() {
    try {
      const d = await (await fetch('/api/state')).json();
      if (d.mapa) {
        this.mapa = d.mapa;
        this.elevacion = d.elevacion || null;
        this.biomas = d.biomas || null;
        this.rios = d.rios || [];
        this.fertilidad = d.fertilidad || null;
        this.ancho = d.ancho || 64;
        this.alto = d.alto || 40;
        this.terrainDirty = true;
      }
      if (d.snapshot) this.recibirSnapshot(d.snapshot, d);
      if (this.onConnection) this.onConnection(true, d);
    } catch (e) {
      if (this.onConnection) this.onConnection(false, null);
    }
  }

  conectarStream() {
    if (this.es) { try { this.es.close(); } catch (_) {} }
    this.es = new EventSource('/stream');
    this.es.onopen = () => { if (this.onConnection) this.onConnection(true); };
    this.es.onmessage = (ev) => {
      try {
        const s = JSON.parse(ev.data);
        this.recibirSnapshot(s);
      } catch (_) {}
    };
    this.es.onerror = () => {
      if (this.onConnection) this.onConnection(false);
      try { this.es.close(); } catch (_) {}
      setTimeout(() => this.conectarStream(), 2500);
    };
  }

  recibirSnapshot(s, fullState = null) {
    if (!s) return;
    if (this._eraAnterior && s.era && s.era !== this._eraAnterior) {
      this._eraPulse = 1.0;
    }
    if (s.era) this._eraAnterior = s.era;
    const cambioMapa = this.versionMapa !== (s.version_mapa || 0);
    this.snap = s;
    if (cambioMapa) {
      this.versionMapa = s.version_mapa || 0;
      if (fullState?.mapa) {
        this.mapa = fullState.mapa;
        this.elevacion = fullState.elevacion || this.elevacion;
        this.biomas = fullState.biomas || this.biomas;
        this.rios = fullState.rios || this.rios;
        this.fertilidad = fullState.fertilidad || this.fertilidad;
        this.terrainDirty = true;
      } else {
        fetch('/api/state').then(r => r.json()).then(d => {
          if (d.mapa) {
            this.mapa = d.mapa;
            this.elevacion = d.elevacion || this.elevacion;
            this.biomas = d.biomas || this.biomas;
            this.rios = d.rios || this.rios;
            this.fertilidad = d.fertilidad || this.fertilidad;
            this.terrainDirty = true;
          }
        }).catch(() => {});
      }
    }

    // Sincronizar agentes interpolados
    const vivos = new Set();
    for (const a of (s.agentes || [])) {
      vivos.add(a.i);
      const prev = this.agentesVis.get(a.i);
      if (!prev) this.agentesVis.set(a.i, { x: a.x, y: a.y, tx: a.x, ty: a.y, phase: Math.random() * 6, data: a });
      else { prev.tx = a.x; prev.ty = a.y; prev.data = a; }
    }
    for (const id of this.agentesVis.keys()) if (!vivos.has(id)) this.agentesVis.delete(id);

    // Sincronizar criaturas
    const cVivas = new Set();
    for (const c of (s.criaturas || [])) {
      cVivas.add(c.i);
      const prev = this.criaturasVis.get(c.i);
      if (!prev) this.criaturasVis.set(c.i, { x: c.x, y: c.y, tx: c.x, ty: c.y, phase: Math.random() * 6, data: c });
      else { prev.tx = c.x; prev.ty = c.y; prev.data = c; }
    }
    for (const id of this.criaturasVis.keys()) if (!cVivas.has(id)) this.criaturasVis.delete(id);

    // Sincronizar caravanas
    const carVivas = new Set();
    for (const car of (s.caravanas || [])) {
      carVivas.add(car.id);
      const prev = this.caravanasVis.get(car.id);
      if (!prev) this.caravanasVis.set(car.id, { x: car.x, y: car.y, tx: car.x, ty: car.y, data: car });
      else { prev.tx = car.x; prev.ty = car.y; prev.data = car; }
    }
    for (const id of this.caravanasVis.keys()) if (!carVivas.has(id)) this.caravanasVis.delete(id);

    // Flashes visuales de nuevos eventos
    for (const ch of (s.cambios || [])) {
      const k = `${ch.tick}:${ch.tipo}:${JSON.stringify(ch.centro || ch.nombre || '')}`;
      if (this.cambiosVistos.has(k)) continue;
      this.cambiosVistos.add(k);
      if (this.cambiosVistos.size > 300) this.cambiosVistos = new Set([...this.cambiosVistos].slice(-150));
      if (ch.centro) {
        this.flashes.push({
          x: ch.centro[0], y: ch.centro[1],
          color: ch.color || (ch.tipo === 'erupcion' ? '#ff6a00' : ch.tipo === 'terremoto' ? '#e07a38' : '#e8b856'),
          titular: ch.titular || ch.tipo,
          logica: ch.logica || 'logica',
          t: 0, max: 3.6,
        });
        if (this.flashes.length > 8) this.flashes.splice(0, this.flashes.length - 8);
      }
    }

    if (this.onSnapshot) this.onSnapshot(s, fullState);
  }

  // ---------- Pre-renderizado Vectorial del Terreno ----------

  _esAgua(x, y) {
    if (x < 0 || y < 0 || x >= this.ancho || y >= this.alto) return true;
    return this.mapa[y][x] === AGUA;
  }

  _buildTerrainLayer() {
    if (!this.mapa) return;
    const tp = this.tilePx;
    const W = this.ancho * tp;
    const H = this.alto * tp;
    this.terrainCanvas.width = W;
    this.terrainCanvas.height = H;
    const g = this.terrainCanvas.getContext('2d');

    // 0. Fondo abisal profundo con gradiente náutico
    const grad = g.createRadialGradient(W * 0.5, H * 0.5, W * 0.08, W * 0.5, H * 0.5, W * 0.72);
    grad.addColorStop(0, '#133d5c');
    grad.addColorStop(0.55, '#0b253b');
    grad.addColorStop(1, '#061524');
    g.fillStyle = grad;
    g.fillRect(0, 0, W, H);

    // 0b. Gratícula cartográfica (meridianos y paralelos sutiles en el océano)
    if (this.capas.contornos) {
      g.save();
      g.strokeStyle = 'rgba(130, 198, 236, 0.075)';
      g.lineWidth = 1;
      g.setLineDash([5, 7]);
      for (let x = 8; x < this.ancho; x += 8) {
        g.beginPath(); g.moveTo(x * tp, 0); g.lineTo(x * tp, H); g.stroke();
      }
      for (let y = 8; y < this.alto; y += 8) {
        g.beginPath(); g.moveTo(0, y * tp); g.lineTo(W, y * tp); g.stroke();
      }
      g.restore();
    }

    // 1a. Halos orgánicos de batimetría (plataforma continental + aguas someras turquesa)
    for (let y = 0; y < this.alto; y++) {
      for (let x = 0; x < this.ancho; x++) {
        if (this.mapa[y][x] === AGUA) continue;
        const cx = (x + 0.5) * tp, cy = (y + 0.5) * tp;
        const tocaAgua = this._esAgua(x - 1, y) || this._esAgua(x + 1, y) || this._esAgua(x, y - 1) || this._esAgua(x, y + 1);
        if (!tocaAgua) continue;
        g.fillStyle = 'rgba(26, 98, 138, 0.24)';
        g.beginPath();
        g.arc(cx, cy, tp * 1.45, 0, Math.PI * 2);
        g.fill();
        g.fillStyle = 'rgba(64, 178, 214, 0.20)';
        g.beginPath();
        g.arc(cx, cy, tp * 0.92, 0, Math.PI * 2);
        g.fill();
      }
    }

    // 1b. Tierra con esquinas costeras orgánicas suavizadas
    for (let y = 0; y < this.alto; y++) {
      for (let x = 0; x < this.ancho; x++) {
        const t = this.mapa[y][x];
        if (t === AGUA) continue;
        const bio = this.biomas?.[y]?.[x];
        const col = (bio && BIOMA_COLOR[bio]) || TERRENO_FALLBACK[t] || '#4d9b5c';
        const px = x * tp, py = y * tp;

        const wN = this._esAgua(x, y - 1);
        const wS = this._esAgua(x, y + 1);
        const wW = this._esAgua(x - 1, y);
        const wE = this._esAgua(x + 1, y);
        const rTL = (wN && wW) ? tp * 0.42 : 0;
        const rTR = (wN && wE) ? tp * 0.42 : 0;
        const rBR = (wS && wE) ? tp * 0.42 : 0;
        const rBL = (wS && wW) ? tp * 0.42 : 0;

        g.fillStyle = col;
        g.beginPath();
        g.roundRect(px - 0.5, py - 0.5, tp + 1, tp + 1, [rTL, rTR, rBR, rBL]);
        g.fill();

        // Variación orgánica de textura
        const v = h2(x, y, 3);
        g.fillStyle = v > 0.5 ? 'rgba(255,255,255,0.032)' : 'rgba(0,0,0,0.042)';
        g.fill();

        // Mapa de calor de fertilidad opcional
        if (this.capas.fertilidad && this.fertilidad?.[y]?.[x] !== undefined) {
          const f = clamp((this.fertilidad[y][x] - 0.3) / 1.5, 0, 1);
          g.fillStyle = `rgba(${Math.round(230 * (1 - f))}, ${Math.round(210 * f)}, 80, 0.34)`;
          g.fill();
        }

        // Espuma costera suave
        if (wN || wS || wW || wE) {
          g.strokeStyle = 'rgba(195, 240, 255, 0.42)';
          g.lineWidth = 2.0;
          g.lineCap = 'round';
          if (wN) { g.beginPath(); g.moveTo(px + rTL * 0.6, py + 1); g.lineTo(px + tp - rTR * 0.6, py + 1); g.stroke(); }
          if (wS) { g.beginPath(); g.moveTo(px + rBL * 0.6, py + tp - 1); g.lineTo(px + tp - rBR * 0.6, py + tp - 1); g.stroke(); }
          if (wW) { g.beginPath(); g.moveTo(px + 1, py + rTL * 0.6); g.lineTo(px + 1, py + tp - rBL * 0.6); g.stroke(); }
          if (wE) { g.beginPath(); g.moveTo(px + tp - 1, py + rTR * 0.6); g.lineTo(px + tp - 1, py + tp - rBR * 0.6); g.stroke(); }
        }
      }
    }

    // 2. Curvas de nivel topográficas suaves (interpolación de contornos)
    if (this.capas.contornos && this.elevacion) {
      g.strokeStyle = 'rgba(255, 246, 224, 0.14)';
      g.lineWidth = 1.05;
      const niveles = [0.34, 0.48, 0.62, 0.76, 0.86];
      for (const lv of niveles) {
        g.beginPath();
        for (let y = 0; y < this.alto - 1; y++) {
          for (let x = 0; x < this.ancho - 1; x++) {
            const a = this.elevacion[y][x] >= lv;
            const b = this.elevacion[y][x + 1] >= lv;
            const c = this.elevacion[y + 1][x] >= lv;
            const d = this.elevacion[y + 1][x + 1] >= lv;
            // Segmentos diagonales suaves (marching squares simplificado)
            const pts = [];
            if (a !== b) pts.push([(x + 0.5) * tp, y * tp]);
            if (b !== d) pts.push([(x + 1) * tp, (y + 0.5) * tp]);
            if (c !== d) pts.push([(x + 0.5) * tp, (y + 1) * tp]);
            if (a !== c) pts.push([x * tp, (y + 0.5) * tp]);
            if (pts.length === 2) {
              g.moveTo(pts[0][0], pts[0][1]);
              g.lineTo(pts[1][0], pts[1][1]);
            }
          }
        }
        g.stroke();
      }
    }

    // 3. Ríos vectoriales con curvas suaves
    if (this.capas.rios && this.rios?.length) {
      for (const rio of this.rios) {
        if (rio.length < 2) continue;
        g.save();
        g.lineCap = 'round';
        g.lineJoin = 'round';
        // Ribera húmeda
        g.strokeStyle = 'rgba(22, 92, 118, 0.32)';
        g.lineWidth = tp * 0.36;
        this._traceSmoothPath(g, rio, tp);
        g.stroke();
        // Cauce principal
        g.strokeStyle = 'rgba(42, 174, 220, 0.82)';
        g.lineWidth = tp * 0.22;
        this._traceSmoothPath(g, rio, tp);
        g.stroke();
        // Reflejo central
        g.strokeStyle = 'rgba(182, 240, 255, 0.48)';
        g.lineWidth = tp * 0.07;
        this._traceSmoothPath(g, rio, tp);
        g.stroke();
        g.restore();
      }
    }

    // 4. Vegetación vectorial y picos montañosos facetados
    for (let y = 0; y < this.alto; y++) {
      for (let x = 0; x < this.ancho; x++) {
        const t = this.mapa[y][x];
        const bio = this.biomas?.[y]?.[x];
        const cx = (x + 0.5) * tp;
        const cy = (y + 0.5) * tp;

        if (t === BOSQUE) {
          const nArb = 2 + Math.floor(h2(x, y, 11) * 2);
          for (let i = 0; i < nArb; i++) {
            const ox = (h2(x, y, 20 + i) - 0.5) * tp * 0.62;
            const oy = (h2(x, y, 30 + i) - 0.5) * tp * 0.56;
            const sz = tp * (0.22 + h2(x, y, 40 + i) * 0.12);
            g.fillStyle = 'rgba(8, 20, 12, 0.26)';
            g.beginPath();
            g.ellipse(cx + ox + 1.5, cy + oy + sz * 0.5, sz * 0.7, sz * 0.34, 0, 0, Math.PI * 2);
            g.fill();
            g.fillStyle = bio === 'selva' ? '#175432' : '#24683b';
            g.beginPath();
            g.moveTo(cx + ox, cy + oy - sz * 0.9);
            g.lineTo(cx + ox - sz * 0.72, cy + oy + sz * 0.48);
            g.lineTo(cx + ox + sz * 0.72, cy + oy + sz * 0.48);
            g.closePath();
            g.fill();
            g.fillStyle = 'rgba(128, 232, 146, 0.28)';
            g.beginPath();
            g.moveTo(cx + ox, cy + oy - sz * 0.9);
            g.lineTo(cx + ox, cy + oy + sz * 0.48);
            g.lineTo(cx + ox + sz * 0.72, cy + oy + sz * 0.48);
            g.closePath();
            g.fill();
          }
        } else if (t === MONTANA) {
          const sz = tp * 0.54;
          const esVolcan = bio === 'volcan';
          g.fillStyle = 'rgba(10, 14, 24, 0.34)';
          g.beginPath();
          g.moveTo(cx + sz * 0.9, cy + sz * 0.6);
          g.lineTo(cx, cy - sz * 0.95);
          g.lineTo(cx + sz * 1.15, cy + sz * 0.42);
          g.closePath();
          g.fill();
          g.fillStyle = esVolcan ? '#3d3039' : '#4a5360';
          g.beginPath();
          g.moveTo(cx, cy - sz * 0.95);
          g.lineTo(cx - sz * 0.88, cy + sz * 0.58);
          g.lineTo(cx + 0.05, cy + sz * 0.58);
          g.closePath();
          g.fill();
          g.fillStyle = esVolcan ? '#5c444c' : '#737f91';
          g.beginPath();
          g.moveTo(cx, cy - sz * 0.95);
          g.lineTo(cx + 0.05, cy + sz * 0.58);
          g.lineTo(cx + sz * 0.88, cy + sz * 0.58);
          g.closePath();
          g.fill();
          if (esVolcan) {
            g.fillStyle = '#ff6a00';
            g.beginPath();
            g.ellipse(cx, cy - sz * 0.72, sz * 0.24, sz * 0.12, 0, 0, Math.PI * 2);
            g.fill();
          } else {
            g.fillStyle = '#e8f1fa';
            g.beginPath();
            g.moveTo(cx, cy - sz * 0.95);
            g.lineTo(cx - sz * 0.30, cy - sz * 0.38);
            g.lineTo(cx, cy - sz * 0.28);
            g.lineTo(cx + sz * 0.30, cy - sz * 0.40);
            g.closePath();
            g.fill();
          }
        }
      }
    }

    this.terrainDirty = false;
  }

  _traceSmoothPath(g, pts, scale) {
    if (!pts || pts.length < 2) return;
    const clean = [pts[0]];
    for (let i = 1; i < pts.length - 1; i++) {
      const prev = clean[clean.length - 1];
      if (Math.hypot(pts[i][0] - prev[0], pts[i][1] - prev[1]) >= 0.9) clean.push(pts[i]);
    }
    clean.push(pts[pts.length - 1]);
    g.beginPath();
    g.moveTo(clean[0][0] * scale, clean[0][1] * scale);
    for (let i = 1; i < clean.length - 1; i++) {
      const mx = ((clean[i][0] + clean[i + 1][0]) * 0.5) * scale;
      const my = ((clean[i][1] + clean[i + 1][1]) * 0.5) * scale;
      g.quadraticCurveTo(clean[i][0] * scale, clean[i][1] * scale, mx, my);
    }
    const last = clean[clean.length - 1];
    g.lineTo(last[0] * scale, last[1] * scale);
  }

  // ---------- Bucle de Render a 60 FPS ----------

  _loop(now) {
    if (!this.running) return;
    requestAnimationFrame((t) => this._loop(t));
    if (this.pausedRender) return;
    const dt = Math.min(0.05, (now - this.lastFrame) / 1000) || 0.016;
    this.lastFrame = now;
    this.time = now * 0.001;

    this._updateCamera(dt);
    this._updateEntities(dt);
    this._render(dt);
  }

  _updateCamera(dt) {
    const panSpd = (26 / Math.max(8, this.cam.zoom)) * 16 * dt;
    if (this.keys.w || this.keys.arrowup) { this.cam.gy -= panSpd; this.seguirModo = null; this.vel.y = 0; }
    if (this.keys.s || this.keys.arrowdown) { this.cam.gy += panSpd; this.seguirModo = null; this.vel.y = 0; }
    if (this.keys.a || this.keys.arrowleft) { this.cam.gx -= panSpd; this.seguirModo = null; this.vel.x = 0; }
    if (this.keys.d || this.keys.arrowright) { this.cam.gx += panSpd; this.seguirModo = null; this.vel.x = 0; }

    // Inercia suave al soltar arrastre
    if (!this.dragging && (Math.abs(this.vel.x) > 0.02 || Math.abs(this.vel.y) > 0.02)) {
      this.cam.gx += this.vel.x * dt;
      this.cam.gy += this.vel.y * dt;
      const damp = Math.exp(-dt * 7.5);
      this.vel.x *= damp;
      this.vel.y *= damp;
    }

    if (this.seguirModo === 'lider' && this.snap) {
      const lid = (this.snap.agentes || []).find(a => a.j);
      if (lid) { this.cam.gx = lid.x; this.cam.gy = lid.y; }
    }
    this.cam.gx = clamp(this.cam.gx, -5, this.ancho + 5);
    this.cam.gy = clamp(this.cam.gy, -5, this.alto + 5);

    const kPos = 1 - Math.exp(-dt * 14);
    const kZoom = 1 - Math.exp(-dt * 13);
    this.cam.x += (this.cam.gx - this.cam.x) * kPos;
    this.cam.y += (this.cam.gy - this.cam.y) * kPos;
    this.cam.zoom += (this.cam.gzoom - this.cam.zoom) * kZoom;
  }

  _updateEntities(dt) {
    const k = 1 - Math.exp(-dt * 4.5);
    for (const a of this.agentesVis.values()) {
      a.x += (a.tx - a.x) * k;
      a.y += (a.ty - a.y) * k;
      a.phase += dt * 4.5;
    }
    for (const c of this.criaturasVis.values()) {
      c.x += (c.tx - c.x) * (1 - Math.exp(-dt * 3.5));
      c.y += (c.ty - c.y) * (1 - Math.exp(-dt * 3.5));
      c.phase += dt * 5.2;
    }
    for (const car of this.caravanasVis.values()) {
      car.x += (car.tx - car.x) * (1 - Math.exp(-dt * 3.0));
      car.y += (car.ty - car.y) * (1 - Math.exp(-dt * 3.0));
    }
    for (let i = this.flashes.length - 1; i >= 0; i--) {
      this.flashes[i].t += dt;
      if (this.flashes[i].t >= this.flashes[i].max) this.flashes.splice(i, 1);
    }
    if (this._eraPulse > 0) this._eraPulse = Math.max(0, this._eraPulse - dt * 0.45);
    if (this._rayoAlpha > 0) this._rayoAlpha = Math.max(0, this._rayoAlpha - dt * 3.8);
    else if (this.snap?.clima === 'tormenta' && Math.random() < dt * 0.14) this._rayoAlpha = 0.24;
  }

  _render(dt) {
    const g = this.ctx;
    const W = this.cssW, H = this.cssH;

    g.fillStyle = '#061524';
    g.fillRect(0, 0, W, H);

    if (!this.mapa) return;
    if (this.terrainDirty) this._buildTerrainLayer();

    const z = this.cam.zoom;
    const hora = this.snap?.hora_dia ?? 12;
    const esNoche = hora >= 20 || hora < 5;

    g.save();
    g.translate(W * 0.5 - this.cam.x * z, H * 0.5 - this.cam.y * z);

    if (this.capaMapa === 'subsuelo' && this.subsuelo) {
      this._drawUnderground2D(g, z);
      g.restore();
      if (this.capas.brujula && W > 420) this._drawCompassAndScale(g, W, H, z);
      return;
    }

    // 1. Terreno pre-renderizado vectorial
    g.drawImage(this.terrainCanvas, 0, 0, this.ancho * z, this.alto * z);

    // 2. Olas sutiles en el mar + corriente animada en ríos
    this._drawOceanShimmer(g, z);
    if (this.capas.rios) this._drawRiverFlow(g, z);

    // 3. Territorios de ciudades, fronteras de facciones (opcional) y halo nocturno
    if (this.capas.facciones_territorio) this._drawFactionBorders(g, z);
    if (this.capas.territorios) this._drawTerritories(g, z, esNoche);

    // 4. Red persistente de Comercio y Diplomacia entre ciudades
    if (this.capas.rutas_comercio) this._drawTradeAndDiplomacyNetwork(g, z);

    // 5. Caminos y calles
    this._drawRoads(g, z);

    // 6. Edificios, Maravillas, humo y faros nocturnos
    this._drawBuildings(g, z, esNoche);

    // 7. Vectores vivos de simulación
    if (this.capas.vectores) this._drawVectors(g, z);

    // 8. Reliquias, Rutas marítimas y Marcadores de Arcos Narrativos
    dibujarRutasMaritimas2D(g, this.snap?.objetos_mundo, z, this.time);
    this._drawRelicsAndArcs(g, z);

    // Reaccionar a creaciones nuevas / upgrades / reverdecer / criaturas con partículas 2D
    for (const ch of (this.snap?.cambios || []).slice(-6)) {
      const k = `${ch.tick}_${ch.tipo}_${(ch.centro || ch.puntos?.[0] || []).join(',')}`;
      if (this._cambiosVistos2D.has(k)) continue;
      this._cambiosVistos2D.add(k);
      if (this._cambiosVistos2D.size > 200) this._cambiosVistos2D.clear();
      const pt = ch.centro || (Array.isArray(ch.puntos) && ch.puntos[0]);
      if (!pt || pt.length < 2) continue;
      const tipoP = (ch.tipo === 'upgrade' || ch.tipo === 'ciudad') ? 'moneda' : 'chispa';
      for (let i = 0; i < 4; i++) this._spawnParticulaCoC(Number(pt[0]) + 0.5, Number(pt[1]) + 0.5, tipoP);
    }

    // 9. Criaturas, Caravanas, Ciudadanos CoC, Objetos del Mundo, Visitantes e Interacciones
    this._drawCreatures(g, z);
    this._drawCaravans(g, z);
    dibujarObjetosMundo2D(g, this.snap?.objetos_mundo, z, this.time);
    this._drawCitizens(g, z);
    dibujarInteracciones2D(g, this.snap?.interacciones, z, this.time);
    this._drawPlanarVisitors(g, z);
    this._drawParticulasCoC(g, z, dt);
    if (this.capas.atmosfera) {
      this._drawBirdFlocks(g, z, dt);
      dibujarEstacionOverlay2D(g, this.ancho, this.alto, z, this.snap?.estacion_info || this.snap?.estacion || 'primavera', this.time, this.particulasEst);
    }
    // v7.0: Bocaminas / accesos al subsuelo en superficie
    for (const acc of (this.snap?.subsuelo_resumen?.accesos || [])) {
      g.save();
      g.fillStyle = 'rgba(12,16,28,0.85)';
      g.strokeStyle = '#7cf0ff';
      g.lineWidth = Math.max(1.2, z * 0.1);
      g.beginPath();
      g.arc((acc.x + 0.5) * z, (acc.y + 0.5) * z, Math.max(3, z * 0.36), 0, Math.PI * 2);
      g.fill(); g.stroke();
      g.restore();
    }

    // 9b. Efectos vivos de terreno: cenizas volcánicas y luciérnagas nocturnas
    if (this.capas.atmosfera) this._drawAmbientParticles(g, z, esNoche);

    // 10. Etiquetas heráldicas de ciudades (guardando cajas para evitar colisiones)
    const cityBoxes = this.capas.etiquetas ? this._drawCityLabels(g, z) : [];

    // 11. Flashes de eventos nuevos (ondas + máx 2 píldoras sin tapar ciudades)
    this._drawFlashes(g, z, cityBoxes);

    // 12. Nubes y streamlines de viento
    if (this.capas.atmosfera) {
      this._drawClouds(g, z, dt);
      this._drawWindStreamlines(g, z, dt);
    }

    g.restore();

    // 13. Atmósfera (día/noche, lluvia, nieve, aurora ondulante) en espacio pantalla
    if (this.capas.atmosfera) this._drawAtmosphereScreen(g, W, H, dt);

    // 14. Overlays vectoriales cartográficos (Rosa de los Vientos, Escala, Minimapa)
    if (this.capas.brujula) this._drawCompassAndScale(g, W, H, z);
    if (this.capas.minimapa && W >= 520) this._drawMinimap(g);
  }

  _drawOceanShimmer(g, z) {
    g.strokeStyle = 'rgba(135, 212, 245, 0.14)';
    g.lineWidth = Math.max(1, z * 0.05);
    g.beginPath();
    for (let y = 1; y < this.alto; y += 3) {
      for (let x = 1; x < this.ancho; x += 4) {
        if (this.mapa[y][x] !== AGUA) continue;
        const ox = Math.sin(this.time * 1.1 + x * 0.7 + y * 0.5) * 0.3;
        const px = (x + 0.5 + ox) * z;
        const py = (y + 0.5) * z;
        g.moveTo(px - z * 0.45, py);
        g.quadraticCurveTo(px, py - z * 0.14, px + z * 0.45, py);
      }
    }
    g.stroke();
  }

  _drawRiverFlow(g, z) {
    if (!this.rios?.length || z < 11) return;
    g.save();
    g.strokeStyle = 'rgba(210, 248, 255, 0.55)';
    g.lineWidth = Math.max(1.1, z * 0.06);
    g.setLineDash([z * 0.35, z * 0.85]);
    g.lineDashOffset = -this.time * z * 0.9;
    g.lineCap = 'round';
    for (const rio of this.rios) {
      if (rio.length < 2) continue;
      this._traceSmoothPath(g, rio, z);
      g.stroke();
    }
    g.restore();
  }

  _drawTerritories(g, z, esNoche) {
    const ciudades = (this.snap?.lugares || []).filter(l => l.ciudad && !l.caida);
    if (!ciudades.length) return;
    g.save();
    g.beginPath();
    g.rect(0, 0, this.ancho * z, this.alto * z);
    g.clip();
    for (const c of ciudades) {
      const r = (4.2 + Math.min(3, c.crecida || 0) * 1.6) * z;
      const cx = (c.x + 0.5) * z, cy = (c.y + 0.5) * z;
      const grad = g.createRadialGradient(cx, cy, r * 0.08, cx, cy, r);
      grad.addColorStop(0, esNoche ? 'rgba(255, 200, 105, 0.22)' : 'rgba(232, 184, 86, 0.11)');
      grad.addColorStop(1, 'rgba(232, 184, 86, 0.0)');
      g.fillStyle = grad;
      g.beginPath();
      g.arc(cx, cy, r, 0, Math.PI * 2);
      g.fill();

      g.save();
      g.setLineDash([z * 0.25, z * 0.22]);
      g.strokeStyle = 'rgba(232, 184, 86, 0.26)';
      g.lineWidth = 1.2;
      g.beginPath();
      g.arc(cx, cy, r * 0.88, 0, Math.PI * 2);
      g.stroke();
      g.restore();
    }
    g.restore();
  }

  _drawTradeAndDiplomacyNetwork(g, z) {
    const ciudades = (this.snap?.lugares || []).filter(l => l.ciudad && !l.caida);
    if (ciudades.length < 2) return;

    // Detectar estado diplomático global entre facciones
    const facs = this.snap?.facciones || [];
    let hayGuerra = false, hayAlianza = false;
    for (const f of facs) {
      for (const est of Object.values(f.tratados || {})) {
        if (est === 'guerra') hayGuerra = true;
        if (est === 'alianza') hayAlianza = true;
      }
    }

    // Conectar cada ciudad con sus 2 vecinas más cercanas (evita telaraña con 14+ ciudades)
    const enlacesVistos = new Set();
    g.save();
    for (let i = 0; i < ciudades.length; i++) {
      const a = ciudades[i];
      const vecinas = ciudades
        .map((b, j) => ({ b, j, d: Math.hypot(b.x - a.x, b.y - a.y) }))
        .filter(o => o.j !== i && o.d <= 28)
        .sort((u, v) => u.d - v.d)
        .slice(0, 2);
      for (const { b, j } of vecinas) {
        const key = i < j ? `${i}-${j}` : `${j}-${i}`;
        if (enlacesVistos.has(key)) continue;
        enlacesVistos.add(key);

        const x1 = (a.x + 0.5) * z, y1 = (a.y + 0.5) * z;
        const x2 = (b.x + 0.5) * z, y2 = (b.y + 0.5) * z;
        const dist = Math.hypot(x2 - x1, y2 - y1);
        const mx = (x1 + x2) * 0.5;
        const my = (y1 + y2) * 0.5 - Math.min(z * 3.0, dist * 0.15);
        const esRutaGuerra = hayGuerra && (i + j) % 3 === 1;
        g.strokeStyle = esRutaGuerra
          ? 'rgba(240, 94, 104, 0.28)'
          : hayAlianza
            ? 'rgba(61, 217, 168, 0.20)'
            : 'rgba(232, 184, 86, 0.18)';
        g.lineWidth = Math.max(1, z * 0.055);
        g.setLineDash([4, 6]);
        g.lineDashOffset = -this.time * (esRutaGuerra ? 22 : 14) * ((i % 2 === 0) ? 1 : -1);
        g.beginPath();
        g.moveTo(x1, y1);
        g.quadraticCurveTo(mx, my, x2, y2);
        g.stroke();

        const u = ((this.time * (esRutaGuerra ? 0.24 : 0.14) + i * 0.27 + j * 0.19) % 1);
        const px = (1 - u) * (1 - u) * x1 + 2 * (1 - u) * u * mx + u * u * x2;
        const py = (1 - u) * (1 - u) * y1 + 2 * (1 - u) * u * my + u * u * y2;
        g.fillStyle = esRutaGuerra ? 'rgba(255,110,118,0.82)' : 'rgba(245,211,114,0.62)';
        g.beginPath();
        g.arc(px, py, Math.max(1.7, z * (esRutaGuerra ? 0.10 : 0.08)), 0, Math.PI * 2);
        g.fill();
      }
    }
    g.restore();
  }

  _drawRoads(g, z) {
    const caminos = this.snap?.caminos || [];
    if (caminos.length) {
      g.fillStyle = 'rgba(218, 190, 132, 0.55)';
      for (const [x, y] of caminos) {
        g.beginPath();
        g.arc((x + 0.5) * z, (y + 0.5) * z, z * 0.22, 0, Math.PI * 2);
        g.fill();
      }
    }
    const calles = this.snap?.calles || [];
    if (calles.length) {
      g.fillStyle = 'rgba(186, 196, 210, 0.26)';
      for (const [x, y] of calles) {
        g.fillRect((x + 0.22) * z, (y + 0.22) * z, z * 0.56, z * 0.56);
      }
    }
  }

  _drawBuildings(g, z, esNoche) {
    const edis = this.snap?.edificios || [];
    const maravillas = new Set(this.snap?.maravillas || []);
    for (const e of edis) {
      const cx = (e.x + 0.5) * z;
      const cy = (e.y + 0.5) * z;
      const t = e.t || 'choza';
      const esMaravilla = maravillas.has(t);

      // Sombra de contacto
      g.fillStyle = 'rgba(0, 0, 0, 0.30)';
      g.beginPath();
      g.ellipse(cx + z * 0.06, cy + z * 0.22, z * 0.36, z * 0.20, 0, 0, Math.PI * 2);
      g.fill();

      if (t === 'ruina') {
        g.fillStyle = '#5c606a';
        g.fillRect(cx - z * 0.24, cy - z * 0.08, z * 0.16, z * 0.26);
        g.fillRect(cx + z * 0.06, cy - z * 0.02, z * 0.18, z * 0.20);
        continue;
      }

      if (esMaravilla) {
        const pulse = 0.65 + Math.sin(this.time * 3 + e.x) * 0.2;
        g.strokeStyle = `rgba(245, 211, 114, ${pulse})`;
        g.lineWidth = 1.6;
        g.beginPath();
        g.arc(cx, cy, z * 0.58, this.time, this.time + Math.PI * 1.4);
        g.stroke();
        g.fillStyle = '#f5d372';
        g.beginPath();
        g.moveTo(cx, cy - z * 0.55);
        g.lineTo(cx + z * 0.32, cy + z * 0.18);
        g.lineTo(cx - z * 0.32, cy + z * 0.18);
        g.closePath();
        g.fill();
        continue;
      }

      // Destello arquitectónico por nivel evolutivo (nv 2..4)
      const nv = e.nv || 1;
      if (nv >= 3 && z >= 14 && t !== 'ruina') {
        g.strokeStyle = nv >= 4 ? 'rgba(100, 224, 255, 0.72)' : 'rgba(245, 211, 114, 0.58)';
        g.lineWidth = 1.25;
        g.beginPath();
        g.roundRect(cx - z * 0.38, cy - z * 0.34, z * 0.76, z * 0.62, 4);
        g.stroke();
      }

      if (t === 'granja') {
        g.fillStyle = '#c9a648';
        g.fillRect(cx - z * 0.36, cy - z * 0.28, z * 0.72, z * 0.56);
        g.strokeStyle = '#997a2c';
        g.lineWidth = Math.max(1, z * 0.05);
        for (let i = -2; i <= 2; i++) {
          g.beginPath();
          g.moveTo(cx - z * 0.32, cy + i * z * 0.11);
          g.lineTo(cx + z * 0.32, cy + i * z * 0.11);
          g.stroke();
        }
        g.save();
        g.translate(cx + z * 0.22, cy - z * 0.14);
        g.rotate(this.time * 1.8 + e.x);
        g.strokeStyle = '#fff5dc';
        g.lineWidth = Math.max(1.2, z * 0.07);
        g.beginPath();
        g.moveTo(-z * 0.22, 0); g.lineTo(z * 0.22, 0);
        g.moveTo(0, -z * 0.22); g.lineTo(0, z * 0.22);
        g.stroke();
        g.restore();
      } else if (t === 'templo' || t === 'santuario') {
        g.fillStyle = '#efe8d5';
        g.fillRect(cx - z * 0.34, cy - z * 0.18, z * 0.68, z * 0.42);
        g.fillStyle = '#e8b856';
        g.beginPath();
        g.arc(cx, cy - z * 0.18, z * 0.27, Math.PI, 0);
        g.fill();
        g.fillStyle = '#fff5cc';
        g.beginPath();
        g.arc(cx, cy - z * 0.46, z * 0.06, 0, Math.PI * 2);
        g.fill();
      } else if (t === 'biblioteca') {
        g.fillStyle = '#5c4b80';
        g.fillRect(cx - z * 0.32, cy - z * 0.22, z * 0.64, z * 0.46);
        g.fillStyle = '#64c8f0';
        g.beginPath();
        g.arc(cx, cy - z * 0.22, z * 0.24, Math.PI, 0);
        g.fill();
      } else if (t === 'mercado') {
        g.fillStyle = '#d85040';
        g.fillRect(cx - z * 0.34, cy - z * 0.22, z * 0.34, z * 0.40);
        g.fillStyle = '#f0c451';
        g.fillRect(cx, cy - z * 0.22, z * 0.34, z * 0.40);
      } else if (t === 'torre' || t === 'muralla') {
        g.fillStyle = '#8b95a5';
        g.fillRect(cx - z * 0.22, cy - z * 0.44, z * 0.44, z * 0.68);
        g.fillStyle = '#c0cad8';
        g.fillRect(cx - z * 0.26, cy - z * 0.48, z * 0.52, z * 0.10);
        // Haz de faro rotatorio de noche
        if (esNoche && t === 'torre') {
          g.save();
          g.translate(cx, cy - z * 0.44);
          g.rotate(this.time * 1.1 + e.x);
          const beam = g.createLinearGradient(0, 0, z * 2.8, 0);
          beam.addColorStop(0, 'rgba(255, 232, 148, 0.42)');
          beam.addColorStop(1, 'rgba(255, 232, 148, 0)');
          g.fillStyle = beam;
          g.beginPath();
          g.moveTo(0, 0);
          g.lineTo(z * 2.8, -z * 0.65);
          g.lineTo(z * 2.8, z * 0.65);
          g.closePath();
          g.fill();
          g.restore();
        }
      } else if (t === 'puerto') {
        g.fillStyle = '#8a5d34';
        g.fillRect(cx - z * 0.36, cy - z * 0.10, z * 0.72, z * 0.26);
        const bob = Math.sin(this.time * 2.4 + e.x) * z * 0.04;
        g.fillStyle = '#ffffff';
        g.beginPath();
        g.moveTo(cx + z * 0.1, cy - z * 0.38 + bob);
        g.lineTo(cx + z * 0.34, cy - z * 0.06 + bob);
        g.lineTo(cx + z * 0.1, cy - z * 0.06 + bob);
        g.closePath();
        g.fill();
      } else if (t === 'taller') {
        g.fillStyle = '#6c727e';
        g.fillRect(cx - z * 0.30, cy - z * 0.18, z * 0.60, z * 0.40);
        g.fillStyle = '#ff6a2b';
        g.fillRect(cx - z * 0.10, cy + z * 0.02, z * 0.20, z * 0.16);
        // Humo animado de chimenea
        if (z >= 14) {
          for (let k = 0; k < 2; k++) {
            const p = (this.time * 0.45 + e.x * 0.3 + k * 0.5) % 1;
            g.fillStyle = `rgba(215, 224, 236, ${(1 - p) * 0.35})`;
            g.beginPath();
            g.arc(cx + z * 0.16 + Math.sin(p * 5) * z * 0.06, cy - z * 0.24 - p * z * 0.55, z * (0.07 + p * 0.11), 0, Math.PI * 2);
            g.fill();
          }
        }
      } else if (t === 'choza') {
        g.fillStyle = '#c89e6e';
        g.fillRect(cx - z * 0.25, cy - z * 0.08, z * 0.50, z * 0.32);
        g.fillStyle = '#c95638';
        g.beginPath();
        g.moveTo(cx, cy - z * 0.34);
        g.lineTo(cx + z * 0.32, cy - z * 0.06);
        g.lineTo(cx - z * 0.32, cy - z * 0.06);
        g.closePath();
        g.fill();
      } else {
        const hue = (h2(e.x, e.y, 77) * 360) | 0;
        g.fillStyle = `hsl(${hue}, 62%, 58%)`;
        g.beginPath();
        g.moveTo(cx, cy - z * 0.42);
        g.lineTo(cx + z * 0.28, cy);
        g.lineTo(cx, cy + z * 0.24);
        g.lineTo(cx - z * 0.28, cy);
        g.closePath();
        g.fill();
        g.strokeStyle = 'rgba(255,255,255,0.65)';
        g.lineWidth = 1;
        g.stroke();
      }

      // Ventanas encendidas cálidas de noche
      if (esNoche && z >= 13 && ['choza', 'templo', 'biblioteca', 'mercado', 'taller', 'santuario'].includes(t)) {
        g.fillStyle = 'rgba(255, 214, 102, 0.88)';
        g.fillRect(cx - z * 0.10, cy + z * 0.02, z * 0.09, z * 0.09);
        g.fillRect(cx + z * 0.04, cy + z * 0.02, z * 0.09, z * 0.09);
      }
    }
  }

  _drawVectors(g, z) {
    const vectores = this.snap?.vectores || [];
    for (const v of vectores) {
      const x1 = (v.x1 + 0.5) * z, y1 = (v.y1 + 0.5) * z;
      const x2 = (v.x2 + 0.5) * z, y2 = (v.y2 + 0.5) * z;
      const col = v.color || '#e8b856';
      const dist = Math.hypot(x2 - x1, y2 - y1);

      g.save();
      if (v.estilo === 'arco' && dist > z * 1.5) {
        const mx = (x1 + x2) * 0.5;
        const my = (y1 + y2) * 0.5 - Math.min(z * 5, dist * 0.25);
        g.strokeStyle = col;
        g.globalAlpha = 0.72;
        g.lineWidth = 2.1;
        g.setLineDash([6, 5]);
        g.lineDashOffset = -this.time * 28;
        g.beginPath();
        g.moveTo(x1, y1);
        g.quadraticCurveTo(mx, my, x2, y2);
        g.stroke();

        const u = (this.time * 0.45) % 1;
        const px = (1 - u) * (1 - u) * x1 + 2 * (1 - u) * u * mx + u * u * x2;
        const py = (1 - u) * (1 - u) * y1 + 2 * (1 - u) * u * my + u * u * y2;
        g.globalAlpha = 1;
        g.fillStyle = col;
        g.beginPath();
        g.arc(px, py, 3.8, 0, Math.PI * 2);
        g.fill();
      } else if (v.estilo === 'rayo' && dist > z * 1.5) {
        g.strokeStyle = col;
        g.lineWidth = 2.2;
        g.globalAlpha = 0.82;
        g.beginPath();
        g.moveTo(x1, y1);
        const pasos = 7;
        for (let i = 1; i < pasos; i++) {
          const u = i / pasos;
          const jit = Math.sin(this.time * 14 + i * 3) * z * 0.35;
          g.lineTo(x1 + (x2 - x1) * u + jit, y1 + (y2 - y1) * u - jit * 0.6);
        }
        g.lineTo(x2, y2);
        g.stroke();
      } else if (v.estilo === 'espiral') {
        g.translate(x1, y1);
        g.rotate(this.time * 1.6);
        g.strokeStyle = col;
        g.lineWidth = 1.9;
        g.globalAlpha = 0.85;
        g.beginPath();
        for (let a = 0; a < Math.PI * 4.5; a += 0.25) {
          const r = a * z * 0.11;
          const sx = Math.cos(a) * r, sy = Math.sin(a) * r;
          if (a === 0) g.moveTo(sx, sy); else g.lineTo(sx, sy);
        }
        g.stroke();
      } else if (v.estilo === 'grieta') {
        g.translate(x1, y1);
        g.rotate(this.time * 0.6);
        g.strokeStyle = col;
        g.lineWidth = 1.9;
        g.globalAlpha = 0.85;
        const r = z * (1.2 + Math.sin(this.time * 3.5) * 0.25);
        g.beginPath();
        for (let i = 0; i < 6; i++) {
          const a = (i / 6) * Math.PI * 2;
          g.moveTo(0, 0);
          g.lineTo(Math.cos(a) * r, Math.sin(a) * r);
        }
        g.stroke();
        g.beginPath();
        g.arc(0, 0, r * 0.5, 0, Math.PI * 2);
        g.stroke();
      } else {
        const fase = (this.time * 0.55) % 1;
        const r = z * (0.6 + fase * 3.2 * (v.intensidad || 1));
        g.strokeStyle = col;
        g.lineWidth = 2.0;
        g.globalAlpha = (1 - fase) * 0.78;
        g.beginPath();
        g.arc(x1, y1, r, 0, Math.PI * 2);
        g.stroke();
      }
      g.restore();
    }
  }

  _drawFactionBorders(g, z) {
    const cius = (this.snap?.lugares || []).filter(l => l.ciudad && !l.caida);
    const facs = this.snap?.facciones || [];
    if (!cius.length || !facs.length || !this.mapa) return;
    const colFac = Object.create(null);
    for (const f of facs) colFac[f.nombre] = f.color || '#64c8f0';
    // Facción dominante por ciudad según los ciudadanos más cercanos
    const facCiudad = cius.map(c => {
      const votos = Object.create(null);
      for (const a of (this.snap?.agentes || [])) {
        const d2 = (a.x - c.x) ** 2 + (a.y - c.y) ** 2;
        if (d2 < 120) votos[a.f] = (votos[a.f] || 0) + 1;
      }
      const gan = Object.entries(votos).sort((a, b) => b[1] - a[1])[0];
      return { x: c.x, y: c.y, color: (gan && colFac[gan[0]]) || facs[0].color || '#64c8f0' };
    });
    g.save();
    g.globalAlpha = 0.19;
    const paso = 2;
    for (let y = 0; y < this.alto; y += paso) {
      for (let x = 0; x < this.ancho; x += paso) {
        if (this.mapa[y]?.[x] === AGUA) continue;
        let mejor = facCiudad[0], bestD = 1e9;
        for (const fc of facCiudad) {
          const d = (fc.x - x) ** 2 + (fc.y - y) ** 2;
          if (d < bestD) { bestD = d; mejor = fc; }
        }
        g.fillStyle = mejor.color;
        g.fillRect(x * z, y * z, paso * z + 0.5, paso * z + 0.5);
      }
    }
    g.restore();
  }

  _drawRelicsAndArcs(g, z) {
    for (const r of (this.snap?.reliquias || [])) {
      const rx = (r.x + 0.5) * z, ry = (r.y + 0.5) * z - z * 0.45;
      g.save();
      g.translate(rx, ry + Math.sin(this.time * 2.5 + rx) * 2.5);
      g.fillStyle = (r.color || '#f5d372') + '33';
      g.beginPath();
      g.arc(0, 0, Math.max(6, z * 0.32), 0, Math.PI * 2);
      g.fill();
      g.fillStyle = r.color || '#f5d372';
      g.beginPath();
      g.moveTo(0, -5.5); g.lineTo(4.5, 0); g.lineTo(0, 5.5); g.lineTo(-4.5, 0);
      g.closePath();
      g.fill();
      g.restore();
    }

    // Agrupar arcos en la misma ciudad / zona para evitar colisión de etiquetas
    const grupos = [];
    for (const a of (this.snap?.arcos || [])) {
      const grp = grupos.find(gr => Math.hypot(gr.x - a.x, gr.y - a.y) < 2.4);
      if (grp) grp.items.push(a);
      else grupos.push({ x: a.x, y: a.y, items: [a] });
    }
    const maxW = this.ancho * z;
    for (const gr of grupos) {
      const a0 = gr.items[0];
      const ax = (gr.x + 0.5) * z, ay = (gr.y + 0.5) * z;
      const pct = (a0.etapa || 1) / Math.max(1, a0.max_etapas || 4);
      g.save();
      g.strokeStyle = 'rgba(255,255,255,0.16)';
      g.lineWidth = 2.6;
      g.beginPath();
      g.arc(ax, ay, z * 0.98, 0, Math.PI * 2);
      g.stroke();
      g.strokeStyle = a0.color || '#9b7dff';
      g.lineWidth = 2.8;
      g.beginPath();
      g.arc(ax, ay, z * 0.98, -Math.PI / 2, -Math.PI / 2 + pct * Math.PI * 2);
      g.stroke();
      if (z >= 14) {
        g.font = '700 10px "Space Grotesk", system-ui, sans-serif';
        const txt = gr.items.length > 1
          ? `📖 ${gr.items.length} arcos · ${a0.titulo.slice(0, 16)} (${a0.etapa}/${a0.max_etapas})`
          : `📖 ${a0.titulo.slice(0, 22)} (${a0.etapa}/${a0.max_etapas})`;
        const tw = g.measureText(txt).width + 12;
        const bx = clamp(ax - tw / 2, 8, Math.max(8, maxW - tw - 8));
        const by = ay + z * 1.12;
        g.fillStyle = 'rgba(9, 13, 22, 0.86)';
        g.strokeStyle = (a0.color || '#9b7dff') + '88';
        g.lineWidth = 1;
        g.beginPath();
        g.roundRect(bx, by, tw, 17, 6);
        g.fill();
        g.stroke();
        g.fillStyle = '#ffffff';
        g.textAlign = 'center';
        g.fillText(txt, bx + tw / 2, by + 12);
      }
      g.restore();
    }
  }

  _drawCreatures(g, z) {
    const especies = this.snap?.especies || {};
    for (const c of this.criaturasVis.values()) {
      const spec = especies[c.data.e] || {};
      const px = (c.x + 0.5) * z, py = (c.y + 0.5) * z;
      const col = `hsl(${spec.tono || 160}, 70%, 62%)`;

      if (spec.voladora) {
        g.fillStyle = 'rgba(0,0,0,0.22)';
        g.beginPath();
        g.ellipse(px + z * 0.25, py + z * 0.35, z * 0.16, z * 0.08, 0, 0, Math.PI * 2);
        g.fill();
        const flap = Math.sin(this.time * 10 + c.data.i) * z * 0.16;
        g.strokeStyle = col;
        g.lineWidth = Math.max(1.5, z * 0.09);
        g.beginPath();
        g.moveTo(px - z * 0.26, py - z * 0.2 + flap);
        g.quadraticCurveTo(px - z * 0.1, py - z * 0.34, px, py - z * 0.2);
        g.quadraticCurveTo(px + z * 0.1, py - z * 0.34, px + z * 0.26, py - z * 0.2 + flap);
        g.stroke();
      } else if (spec.acuatica) {
        g.strokeStyle = 'rgba(170, 238, 255, 0.35)';
        g.lineWidth = 1;
        g.beginPath();
        g.arc(px, py, z * (0.2 + ((this.time + c.data.i) % 1) * 0.35), 0, Math.PI * 2);
        g.stroke();
        g.fillStyle = col;
        g.beginPath();
        g.ellipse(px, py, z * 0.22, z * 0.11, Math.sin(c.phase) * 0.3, 0, Math.PI * 2);
        g.fill();
      } else {
        g.fillStyle = col;
        g.beginPath();
        g.arc(px, py, Math.max(2.5, z * 0.15), 0, Math.PI * 2);
        g.fill();
      }
    }
  }

  _drawCaravans(g, z) {
    for (const car of this.caravanasVis.values()) {
      const px = (car.x + 0.5) * z, py = (car.y + 0.5) * z;
      g.fillStyle = '#e8b856';
      g.strokeStyle = '#3b240c';
      g.lineWidth = 1.2;
      g.beginPath();
      g.roundRect(px - z * 0.22, py - z * 0.16, z * 0.44, z * 0.30, 3);
      g.fill();
      g.stroke();
    }
  }

  _spawnParticulaCoC(x, y, tipo) {
    if (this.particulasCoC.length > 80) return;
    const ang = Math.random() * Math.PI * 2;
    this.particulasCoC.push({
      x, y, tipo,
      vx: Math.cos(ang) * (tipo === 'moneda' ? 0.9 : 0.45),
      vy: tipo === 'moneda' ? -2.8 : tipo === 'chispa' ? -1.8 : -0.5,
      t: 0,
      max: tipo === 'moneda' ? 0.85 : 0.5,
    });
  }

  _drawParticulasCoC(g, z, dt) {
    if (this.caravanasVis.size && Math.random() < 0.08) {
      const first = this.caravanasVis.values().next().value;
      if (first) this._spawnParticulaCoC(first.x + 0.5, first.y + 0.3, 'moneda');
    }
    for (let i = this.particulasCoC.length - 1; i >= 0; i--) {
      const p = this.particulasCoC[i];
      p.t += dt;
      if (p.t >= p.max) { this.particulasCoC.splice(i, 1); continue; }
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      if (p.tipo === 'moneda') p.vy += 8.2 * dt;
      else if (p.tipo === 'chispa') p.vy += 4.5 * dt;
      const u = p.t / p.max;
      const px = p.x * z, py = p.y * z;
      g.save();
      g.globalAlpha = Math.max(0, 1 - u);
      if (p.tipo === 'moneda') {
        g.fillStyle = '#ffd740';
        g.strokeStyle = '#6e4500';
        g.lineWidth = 1;
        g.beginPath();
        g.ellipse(px, py, Math.max(2.2, z * 0.13), Math.max(1.8, z * 0.13 * Math.abs(Math.cos(this.time * 12 + i))), 0, 0, Math.PI * 2);
        g.fill();
        g.stroke();
      } else if (p.tipo === 'chispa') {
        g.fillStyle = '#fff08a';
        g.beginPath();
        g.arc(px, py, Math.max(1.5, z * 0.08 * (1 - u)), 0, Math.PI * 2);
        g.fill();
      } else {
        g.fillStyle = 'rgba(235, 224, 196, 0.7)';
        g.beginPath();
        g.arc(px, py, Math.max(1.4, z * 0.09 * (0.6 + u)), 0, Math.PI * 2);
        g.fill();
      }
      g.restore();
    }
  }

  _drawBirdFlocks(g, z, dt) {
    g.save();
    g.strokeStyle = 'rgba(240, 248, 255, 0.52)';
    g.lineWidth = Math.max(1.1, z * 0.055);
    g.lineCap = 'round';
    for (const b of this.bandadas) {
      b.x = (b.x + b.vx * dt + this.ancho + 8) % (this.ancho + 8);
      b.y = (b.y + b.vy * dt + this.alto + 6) % (this.alto + 6);
      const bx = (b.x - 4) * z, by = (b.y - 3) * z;
      for (let k = 0; k < b.n; k++) {
        const ox = bx - k * z * 0.42;
        const oy = by + (k % 2 === 0 ? -1 : 1) * k * z * 0.22;
        const wing = Math.sin(this.time * 9 + b.ph + k) * z * 0.14;
        g.beginPath();
        g.moveTo(ox - z * 0.16, oy + wing);
        g.quadraticCurveTo(ox - z * 0.06, oy - z * 0.08, ox, oy);
        g.quadraticCurveTo(ox + z * 0.06, oy - z * 0.08, ox + z * 0.16, oy + wing);
        g.stroke();
      }
    }
    g.restore();
  }

  _drawPlanarVisitors(g, z) {
    const lista = this.snap?.visitantes || [];
    for (const v of lista) {
      const px = (v.x + 0.5) * z;
      const py = (v.y + 0.5) * z - Math.sin(this.time * 3.2) * z * 0.22;
      const col = v.color || '#5ce1ff';
      const r = clamp(z * 0.42, 6, 16);

      g.save();
      // Sombra etérea en el suelo
      g.fillStyle = col + '44';
      g.beginPath();
      g.ellipse(px, (v.y + 0.5) * z + r * 0.65, r * 1.05, r * 0.42, 0, 0, Math.PI * 2);
      g.fill();

      // Doble órbita giratoria prismática
      g.translate(px, py);
      g.strokeStyle = col;
      g.lineWidth = 1.8;
      g.save();
      g.rotate(this.time * 1.8);
      g.beginPath();
      g.ellipse(0, 0, r * 1.45, r * 0.52, 0, 0, Math.PI * 2);
      g.stroke();
      g.restore();

      g.save();
      g.rotate(-this.time * 1.4 + 0.8);
      g.strokeStyle = '#ffffffcc';
      g.lineWidth = 1.2;
      g.beginPath();
      g.ellipse(0, 0, r * 1.25, r * 0.45, 0, 0, Math.PI * 2);
      g.stroke();
      g.restore();

      // Núcleo romboidal luminoso
      g.fillStyle = col;
      g.strokeStyle = '#ffffff';
      g.lineWidth = 1.3;
      g.beginPath();
      g.moveTo(0, -r * 0.95);
      g.lineTo(r * 0.68, 0);
      g.lineTo(0, r * 0.95);
      g.lineTo(-r * 0.68, 0);
      g.closePath();
      g.fill();
      g.stroke();

      // Etiqueta flotante del Visitante
      if (z >= 10) {
        g.font = '700 10px "Space Grotesk", system-ui, sans-serif';
        const txt = `🌀 ${v.nombre}`;
        const tw = g.measureText(txt).width + 12;
        g.fillStyle = 'rgba(7, 11, 20, 0.9)';
        g.strokeStyle = col;
        g.lineWidth = 1.1;
        g.beginPath();
        g.roundRect(-tw / 2, -r * 1.9 - 14, tw, 17, 7);
        g.fill();
        g.stroke();
        g.fillStyle = '#ffffff';
        g.textAlign = 'center';
        g.fillText(txt, 0, -r * 1.9 - 2);
      }
      g.restore();

      if (Math.random() < 0.25) this._spawnParticulaCoC(v.x + 0.5, v.y + 0.4, 'chispa');
    }
  }

  _drawCitizens(g, z) {
    for (const vis of this.agentesVis.values()) {
      const a = vis.data;
      const s = Math.sin(vis.phase * 1.45);
      const bob = Math.abs(s) * z * 0.10;
      const px = (vis.x + 0.5) * z;
      const py = (vis.y + 0.5) * z - bob;
      const r = clamp(z * 0.185, 2.8, 8.2);
      const stretch = (Math.abs(s) - 0.5) * 0.16;

      // Sombra de contacto CoC
      g.fillStyle = 'rgba(0,0,0,0.36)';
      g.beginPath();
      g.ellipse(px, (vis.y + 0.5) * z + r * 0.85, r * (0.95 - Math.abs(s) * 0.15), r * 0.42, 0, 0, Math.PI * 2);
      g.fill();

      if (this.capas.halos_ilustres && (a.j || a.l || a.rel)) {
        const colHalo = a.j ? '#ffd75e' : a.l ? '#b993ff' : '#3dd9a8';
        const pulso = 1.6 + Math.sin(this.time * 3.2 + a.i) * 0.28;
        g.save();
        g.strokeStyle = colHalo;
        g.globalAlpha = 0.85;
        g.lineWidth = a.j ? 2.0 : 1.5;
        g.beginPath();
        g.arc(px, py, r * pulso, 0, Math.PI * 2);
        g.stroke();
        g.globalAlpha = 0.18;
        g.fillStyle = colHalo;
        g.beginPath();
        g.arc(px, py, r * (pulso + 0.55), 0, Math.PI * 2);
        g.fill();
        g.restore();
      }

      // Personaje estilo Clash of Clans (squash & stretch + contorno oscuro + casco/herramienta)
      g.save();
      g.translate(px, py);
      g.scale(1 - stretch * 0.45, 1 + stretch);

      // Piernitas alternando paso
      g.fillStyle = '#3b2b1d';
      g.beginPath();
      g.arc(-r * 0.36, r * 0.78 + s * r * 0.18, r * 0.26, 0, Math.PI * 2);
      g.arc(r * 0.36, r * 0.78 - s * r * 0.18, r * 0.26, 0, Math.PI * 2);
      g.fill();

      // Torso + contorno CoC
      g.fillStyle = COLOR_OFICIO[a.o] || `hsl(${a.c || 200}, 58%, 58%)`;
      g.strokeStyle = '#151923';
      g.lineWidth = Math.max(0.9, r * 0.18);
      g.beginPath();
      g.roundRect(-r * 0.72, -r * 0.22, r * 1.44, r * 1.02, r * 0.42);
      g.fill();
      g.stroke();

      // Cabeza grande expresiva + ojitos
      g.fillStyle = '#f8d2ab';
      g.beginPath();
      g.arc(0, -r * 0.68, r * 0.72, 0, Math.PI * 2);
      g.fill();
      g.stroke();

      if (r >= 4.0) {
        g.fillStyle = '#1a1d26';
        g.beginPath();
        g.arc(-r * 0.24, -r * 0.70, r * 0.13, 0, Math.PI * 2);
        g.arc(r * 0.24, -r * 0.70, r * 0.13, 0, Math.PI * 2);
        g.fill();
      }

      // Casco / Sombrero / Corona CoC por oficio
      if (a.j) {
        g.fillStyle = '#ffd75e';
        g.beginPath();
        g.moveTo(-r * 0.60, -r * 1.24);
        g.lineTo(-r * 0.34, -r * 1.82);
        g.lineTo(0, -r * 1.42);
        g.lineTo(r * 0.34, -r * 1.82);
        g.lineTo(r * 0.60, -r * 1.24);
        g.closePath();
        g.fill();
        g.stroke();
      } else if (a.o === 'guardia') {
        g.fillStyle = '#9aa6b5';
        g.beginPath();
        g.arc(0, -r * 0.85, r * 0.72, Math.PI, 0);
        g.fill();
        g.fillStyle = '#e54853';
        g.fillRect(-r * 0.14, -r * 1.72, r * 0.28, r * 0.45);
      } else if (a.o === 'granjero' || a.o === 'recolector') {
        g.fillStyle = '#e8c456';
        g.beginPath();
        g.ellipse(0, -r * 1.18, r * 0.95, r * 0.28, 0, 0, Math.PI * 2);
        g.fill();
        g.stroke();
      } else if (a.o === 'erudito' || a.o === 'alquimista') {
        g.fillStyle = a.o === 'alquimista' ? '#9b6bff' : '#3e84e5';
        g.beginPath();
        g.moveTo(-r * 0.62, -r * 1.15);
        g.lineTo(0, -r * 1.95);
        g.lineTo(r * 0.62, -r * 1.15);
        g.closePath();
        g.fill();
        g.stroke();
      } else if (a.o === 'constructor') {
        g.fillStyle = '#e8953a';
        g.beginPath();
        g.arc(0, -r * 0.92, r * 0.70, Math.PI, 0);
        g.fill();
        g.stroke();
      }

      // Herramienta/arma pequeña en mano derecha
      if (r >= 4.2 && (a.o === 'guardia' || a.o === 'constructor' || a.o === 'erudito')) {
        g.strokeStyle = a.o === 'erudito' ? '#64e0ff' : '#dce4f0';
        g.lineWidth = Math.max(1.2, r * 0.22);
        g.beginPath();
        g.moveTo(r * 0.75, r * 0.35);
        g.lineTo(r * 1.12, -r * 0.45 + s * r * 0.2);
        g.stroke();
      }
      g.restore();

      if (Math.random() < 0.002) this._spawnParticulaCoC(vis.x + 0.5, vis.y + 0.6, 'polvo');

      if (this.capas.pensamientos && z >= 25 && a.p && (a.i % 3 === 0 || a.j || a.l)) {
        g.font = '600 9px Inter, system-ui, sans-serif';
        const txt = a.p.slice(0, 22);
        const tw = g.measureText(txt).width + 10;
        g.fillStyle = 'rgba(9, 13, 22, 0.84)';
        g.beginPath();
        g.roundRect(px - tw / 2, py - r * 2.9 - 10, tw, 15, 6);
        g.fill();
        g.fillStyle = '#e8ecf4';
        g.textAlign = 'center';
        g.fillText(txt, px, py - r * 2.9 + 1);
      }
    }
  }

  _drawAmbientParticles(g, z, esNoche) {
    // 1. Chispas y cenizas ascendentes sobre volcanes activos
    if (this.biomas && z >= 12) {
      for (let y = 0; y < this.alto; y++) {
        for (let x = 0; x < this.ancho; x++) {
          if (this.biomas[y]?.[x] !== 'volcan') continue;
          const cx = (x + 0.5) * z, cy = (y + 0.5) * z;
          for (let k = 0; k < 2; k++) {
            const p = (this.time * 0.55 + x * 0.21 + k * 0.5) % 1;
            const px = cx + Math.sin(p * 6 + y) * z * 0.18;
            const py = cy - z * 0.35 - p * z * 0.95;
            g.fillStyle = p < 0.4 ? `rgba(255, 132, 42, ${(1 - p) * 0.85})` : `rgba(210, 210, 220, ${(1 - p) * 0.35})`;
            g.beginPath();
            g.arc(px, py, z * (0.06 + p * 0.05), 0, Math.PI * 2);
            g.fill();
          }
        }
      }
    }
    // 2. Luciérnagas doradas flotando de noche sobre bosques y praderas
    if (esNoche && this.mapa) {
      g.save();
      for (const lf of this.luciernagas) {
        const ix = clamp(Math.floor(lf.x), 0, this.ancho - 1);
        const iy = clamp(Math.floor(lf.y), 0, this.alto - 1);
        const tile = this.mapa[iy]?.[ix];
        if (tile !== PASTO && tile !== BOSQUE) continue;
        const glow = 0.25 + 0.75 * Math.max(0, Math.sin(this.time * lf.sp * 2.2 + lf.ph));
        const px = (lf.x + Math.sin(this.time * 0.7 + lf.ph) * 0.35) * z;
        const py = (lf.y + Math.cos(this.time * 0.6 + lf.ph) * 0.35) * z;
        g.fillStyle = `rgba(255, 228, 128, ${(glow * 0.72).toFixed(2)})`;
        g.beginPath();
        g.arc(px, py, Math.max(1.3, z * 0.08), 0, Math.PI * 2);
        g.fill();
      }
      g.restore();
    }
  }

  _drawFlashes(g, z, cityBoxes = []) {
    // Ondas expansivas para todos los eventos recientes, pero MÁXIMO 2 píldoras de texto sin colisión
    const ocupadas = cityBoxes.map(b => ({ ...b }));
    const overlap = (a, b) => !(a.x + a.w < b.x - 4 || a.x > b.x + b.w + 4 || a.y + a.h < b.y - 4 || a.y > b.y + b.h + 4);
    let pillsDibujadas = 0;

    // Recorrer del más reciente al más antiguo
    for (let idx = this.flashes.length - 1; idx >= 0; idx--) {
      const f = this.flashes[idx];
      const u = f.t / f.max;
      const px = (f.x + 0.5) * z, py = (f.y + 0.5) * z;
      g.save();
      g.strokeStyle = f.color;
      g.lineWidth = 2.2;
      g.globalAlpha = Math.max(0, 1 - u);
      g.beginPath();
      g.arc(px, py, z * (0.6 + u * 4.0), 0, Math.PI * 2);
      g.stroke();

      if (u < 0.75 && pillsDibujadas < 2) {
        g.font = '700 10.5px "Space Grotesk", system-ui, sans-serif';
        const pref = f.logica === 'absurda' ? '🐐 ' : f.logica === 'cosmica' ? '☄️ ' : '✦ ';
        const txt = pref + truncarPalabra(f.titular || '', 34);
        const tw = g.measureText(txt).width + 16;
        const th = 20;
        let yBase = py - z * 2.4 - u * 20;
        let box = {
          x: clamp(px - tw / 2, 10, Math.max(10, this.ancho * z - tw - 10)),
          y: clamp(yBase - 12, 10, Math.max(10, this.alto * z - th - 10)),
          w: tw, h: th,
        };
        // Desplazar hacia arriba si choca con una ciudad o con la otra píldora
        for (let intento = 0; intento < 5; intento++) {
          if (!ocupadas.some(o => overlap(box, o))) break;
          box.y = Math.max(10, box.y - 24);
        }
        ocupadas.push(box);
        pillsDibujadas++;

        g.globalAlpha = Math.min(1, (0.75 - u) * 3.5);
        g.fillStyle = 'rgba(9, 13, 22, 0.92)';
        g.strokeStyle = f.color;
        g.lineWidth = 1.25;
        g.beginPath();
        g.roundRect(box.x, box.y, box.w, box.h, 8);
        g.fill();
        g.stroke();
        g.fillStyle = '#ffffff';
        g.textAlign = 'center';
        g.fillText(txt, box.x + box.w / 2, box.y + 13.5);
      }
      g.restore();
    }
  }

  _drawClouds(g, z, dt) {
    g.fillStyle = 'rgba(255, 255, 255, 0.05)';
    for (const nb of this.nubes) {
      nb.x = (nb.x + nb.spd * dt) % (this.ancho + 12);
      g.beginPath();
      g.ellipse((nb.x - 6) * z, nb.y * z, nb.rx * z, nb.ry * z, 0, 0, Math.PI * 2);
      g.fill();
    }
  }

  _drawWindStreamlines(g, z, dt) {
    const clima = this.snap?.clima || 'despejado';
    if (!['viento', 'tormenta', 'lluvia'].includes(clima)) return;
    const mult = clima === 'tormenta' ? 1.8 : clima === 'viento' ? 1.35 : 0.7;
    g.save();
    g.strokeStyle = clima === 'tormenta' ? 'rgba(180, 228, 255, 0.24)' : 'rgba(210, 240, 255, 0.16)';
    g.lineWidth = Math.max(1, z * 0.06);
    g.lineCap = 'round';
    for (const w of this.vientos) {
      w.x = (w.x + w.spd * mult * dt) % (this.ancho + 8);
      const sx = (w.x - 4) * z;
      const sy = w.y * z;
      const len = w.len * z;
      const wave = Math.sin(this.time * 2.5 + w.phase) * z * 0.45;
      g.beginPath();
      g.moveTo(sx, sy);
      g.quadraticCurveTo(sx + len * 0.5, sy + wave, sx + len, sy - wave * 0.4);
      g.stroke();
    }
    g.restore();
  }

  _drawCityLabels(g, z) {
    const ciudades = (this.snap?.lugares || []).filter(l => l.ciudad && !l.caida);
    const boxes = [];
    for (const c of ciudades) {
      const px = (c.x + 0.5) * z;
      const py = (c.y + 0.5) * z - z * 1.45;
      const obras = c.obras || 0;
      const esMet = obras >= 45;
      const esCiu = obras >= 20;
      const label = (esMet ? '👑 ' : '') + c.nombre;
      g.save();
      g.font = esMet
        ? '700 11.5px "Space Grotesk", system-ui, sans-serif'
        : esCiu
          ? '700 10.5px "Space Grotesk", system-ui, sans-serif'
          : '600 9.5px "Space Grotesk", system-ui, sans-serif';
      const pad = esMet ? 18 : 14;
      const h = esMet ? 21 : esCiu ? 19 : 17;
      const tw = g.measureText(label).width + pad;
      const bx = px - tw / 2, by = py - h + 6;
      boxes.push({ x: bx, y: by, w: tw, h });
      g.fillStyle = esMet ? 'rgba(11, 16, 28, 0.92)' : 'rgba(9, 13, 22, 0.84)';
      g.strokeStyle = esMet ? '#f5d372' : esCiu ? 'rgba(232, 184, 86, 0.52)' : 'rgba(148, 163, 184, 0.36)';
      g.lineWidth = esMet ? 1.5 : 1.0;
      g.beginPath();
      g.roundRect(bx, by, tw, h, 8);
      g.fill();
      g.stroke();
      g.fillStyle = esMet ? '#f5d372' : esCiu ? '#eef2f9' : '#cbd5e1';
      g.textAlign = 'center';
      g.fillText(label, px, by + h - 5.5);
      g.restore();
    }
    return boxes;
  }

  _drawAtmosphereScreen(g, W, H, dt) {
    const hora = this.snap?.hora_dia ?? 12;
    const clima = this.snap?.clima || 'despejado';

    if (hora >= 20 || hora < 5) {
      g.fillStyle = 'rgba(6, 12, 32, 0.26)';
      g.fillRect(0, 0, W, H);
    } else if (hora >= 17 && hora < 20) {
      const grad = g.createLinearGradient(0, 0, 0, H);
      grad.addColorStop(0, 'rgba(235, 118, 72, 0.15)');
      grad.addColorStop(1, 'rgba(30, 20, 48, 0.09)');
      g.fillStyle = grad;
      g.fillRect(0, 0, W, H);
    } else if (hora >= 5 && hora < 8) {
      g.fillStyle = 'rgba(255, 198, 124, 0.09)';
      g.fillRect(0, 0, W, H);
    }

    // Cortinas ondulantes de Aurora boreal / cósmica
    if (clima === 'aurora' || (this.snap?.caos || 0) > 0.75) {
      g.save();
      for (let b = 0; b < 3; b++) {
        g.beginPath();
        const baseY = H * (0.10 + b * 0.06);
        g.moveTo(0, baseY);
        for (let x = 0; x <= W; x += 48) {
          const y = baseY + Math.sin(x * 0.008 + this.time * (0.7 + b * 0.25) + b) * 22;
          g.lineTo(x, y);
        }
        g.lineTo(W, 0);
        g.lineTo(0, 0);
        g.closePath();
        const col = b === 0 ? 'rgba(61,217,168,0.09)' : b === 1 ? 'rgba(155,125,255,0.09)' : 'rgba(255,126,182,0.07)';
        g.fillStyle = col;
        g.fill();
      }
      g.restore();
    }

    if (clima === 'lluvia' || clima === 'tormenta') {
      g.strokeStyle = clima === 'tormenta' ? 'rgba(170, 215, 255, 0.40)' : 'rgba(150, 205, 245, 0.26)';
      g.lineWidth = 1.1;
      g.beginPath();
      for (const gt of this.gotas) {
        gt.y = (gt.y + gt.spd * dt * (clima === 'tormenta' ? 1.8 : 1.1)) % 1.1;
        gt.x = (gt.x + gt.spd * dt * 0.25) % 1.1;
        const sx = gt.x * W, sy = gt.y * H;
        g.moveTo(sx, sy);
        g.lineTo(sx - 4, sy + 12);
      }
      g.stroke();
    } else if (clima === 'helada') {
      g.fillStyle = 'rgba(235, 245, 255, 0.65)';
      for (const gt of this.gotas) {
        gt.y = (gt.y + gt.spd * dt * 0.22) % 1.1;
        gt.x = (gt.x + Math.sin(this.time + gt.y * 8) * dt * 0.04 + 1) % 1.0;
        g.beginPath();
        g.arc(gt.x * W, gt.y * H, 1.8, 0, Math.PI * 2);
        g.fill();
      }
    } else if (clima === 'niebla') {
      g.fillStyle = 'rgba(215, 224, 236, 0.13)';
      g.fillRect(0, 0, W, H);
    }

    // Relámpago breve en tormenta
    if (this._rayoAlpha > 0.01) {
      g.fillStyle = `rgba(220, 240, 255, ${this._rayoAlpha.toFixed(3)})`;
      g.fillRect(0, 0, W, H);
    }

    // Pulso dorado radial al cruzar a una Nueva Era
    if (this._eraPulse > 0.01) {
      const p = 1 - this._eraPulse;
      g.save();
      g.strokeStyle = `rgba(245, 211, 114, ${(this._eraPulse * 0.75).toFixed(2)})`;
      g.lineWidth = 4;
      g.beginPath();
      g.arc(W * 0.5, H * 0.5, Math.max(W, H) * 0.65 * p, 0, Math.PI * 2);
      g.stroke();
      g.restore();
    }
  }

  // ---------- Overlays Cartográficos: Rosa de los Vientos, Escala y Minimapa ----------

  _drawCompassAndScale(g, W, H, z) {
    // 1. Rosa de los Vientos (esquina superior izquierda bajo HUD)
    const cx = 46, cy = 104, R = 20;
    g.save();
    g.translate(cx, cy);
    // Halo cristal
    g.fillStyle = 'rgba(9, 14, 24, 0.68)';
    g.strokeStyle = 'rgba(232, 184, 86, 0.38)';
    g.lineWidth = 1.1;
    g.beginPath();
    g.arc(0, 0, R + 7, 0, Math.PI * 2);
    g.fill();
    g.stroke();

    // Puntas secundarias (NE, SE, SO, NO)
    g.fillStyle = 'rgba(139, 152, 178, 0.55)';
    for (let i = 0; i < 4; i++) {
      g.save();
      g.rotate(Math.PI / 4 + i * Math.PI / 2);
      g.beginPath();
      g.moveTo(0, -R * 0.72); g.lineTo(3, 0); g.lineTo(0, R * 0.72); g.lineTo(-3, 0);
      g.closePath();
      g.fill();
      g.restore();
    }
    // Puntas cardinales
    for (let i = 0; i < 4; i++) {
      g.save();
      g.rotate(i * Math.PI / 2);
      g.fillStyle = i === 0 ? '#e8b856' : '#cbd5e1';
      g.beginPath();
      g.moveTo(0, -R); g.lineTo(4.2, 0); g.lineTo(0, -2.5);
      g.closePath();
      g.fill();
      g.fillStyle = i === 0 ? '#9c7524' : '#64748b';
      g.beginPath();
      g.moveTo(0, -R); g.lineTo(-4.2, 0); g.lineTo(0, -2.5);
      g.closePath();
      g.fill();
      g.restore();
    }
    g.fillStyle = '#e8b856';
    g.font = '700 8.5px "Space Grotesk", sans-serif';
    g.textAlign = 'center';
    g.fillText('N', 0, -R - 10);
    g.restore();

    // 2. Barra de escala dinámica junto a la brújula
    const tilesBar = z > 32 ? 2 : z > 18 ? 5 : 10;
    const barPx = tilesBar * z;
    const bx = 20, by = 148;
    g.save();
    g.fillStyle = 'rgba(9, 14, 24, 0.66)';
    g.strokeStyle = 'rgba(148, 163, 184, 0.24)';
    g.lineWidth = 1;
    g.beginPath();
    g.roundRect(bx - 6, by - 14, Math.max(66, barPx + 14), 24, 7);
    g.fill();
    g.stroke();

    g.strokeStyle = '#e8b856';
    g.lineWidth = 2;
    g.beginPath();
    g.moveTo(bx, by); g.lineTo(bx + barPx, by);
    g.moveTo(bx, by - 4); g.lineTo(bx, by + 3);
    g.moveTo(bx + barPx, by - 4); g.lineTo(bx + barPx, by + 3);
    g.stroke();

    g.fillStyle = '#cbd5e1';
    g.font = '600 9px "JetBrains Mono", monospace';
    g.textAlign = 'left';
    g.fillText(`${tilesBar} leguas · ${Math.round((z / 18) * 100)}%`, bx, by - 5);
    g.restore();
  }

  _drawMinimap(g) {
    const r = this._minimapRect;
    g.save();
    // Marco cristal
    g.fillStyle = 'rgba(7, 12, 22, 0.88)';
    g.strokeStyle = 'rgba(232, 184, 86, 0.48)';
    g.lineWidth = 1.4;
    g.beginPath();
    g.roundRect(r.x - 4, r.y - 4, r.w + 8, r.h + 8, 11);
    g.fill();
    g.stroke();

    // Silueta del mapa
    g.save();
    g.beginPath();
    g.roundRect(r.x, r.y, r.w, r.h, 8);
    g.clip();
    g.drawImage(this.terrainCanvas, r.x, r.y, r.w, r.h);

    const sx = r.w / this.ancho;
    const sy = r.h / this.alto;

    // Puntos de ciudades
    for (const c of (this.snap?.lugares || [])) {
      if (!c.ciudad || c.caida) continue;
      g.fillStyle = '#f5d372';
      g.beginPath();
      g.arc(r.x + (c.x + 0.5) * sx, r.y + (c.y + 0.5) * sy, 2.8, 0, Math.PI * 2);
      g.fill();
    }

    // Anillos de arcos activos
    for (const a of (this.snap?.arcos || [])) {
      g.strokeStyle = a.color || '#9b7dff';
      g.lineWidth = 1.4;
      g.beginPath();
      g.arc(r.x + (a.x + 0.5) * sx, r.y + (a.y + 0.5) * sy, 4.2 + Math.sin(this.time * 4) * 1.1, 0, Math.PI * 2);
      g.stroke();
    }

    // Rectángulo del viewport actual de la cámara
    const halfW = (this.cssW * 0.5) / this.cam.zoom;
    const halfH = (this.cssH * 0.5) / this.cam.zoom;
    const vx = r.x + (this.cam.x - halfW) * sx;
    const vy = r.y + (this.cam.y - halfH) * sy;
    const vw = halfW * 2 * sx;
    const vh = halfH * 2 * sy;
    g.strokeStyle = '#ffffff';
    g.fillStyle = 'rgba(232, 184, 86, 0.14)';
    g.lineWidth = 1.3;
    g.fillRect(vx, vy, vw, vh);
    g.strokeRect(vx, vy, vw, vh);
    g.restore();

    // Etiqueta con píldora oscura de alto contraste (siempre legible sobre verde/arena)
    const lbl = 'ATLAS · clic/arrastrá';
    g.font = '700 8.5px "Space Grotesk", sans-serif';
    const ltw = g.measureText(lbl).width + 10;
    g.fillStyle = 'rgba(7, 12, 22, 0.88)';
    g.beginPath();
    g.roundRect(r.x + 3, r.y + r.h - 15, ltw, 13, 4);
    g.fill();
    g.fillStyle = '#f5d372';
    g.textAlign = 'left';
    g.fillText(lbl, r.x + 8, r.y + r.h - 5.5);
    g.restore();
  }

  // ---------- Hover & Click Inspector Ampliado ----------

  _hitTest(wx, wy) {
    if (!this.snap) return null;
    const radScale = clamp(18 / Math.max(8, this.cam.zoom), 0.55, 1.8);

    // 1. Ciudadano cercano
    let mejorA = null, dA = 0.85 * radScale;
    for (const v of this.agentesVis.values()) {
      const d = Math.hypot(v.x + 0.5 - wx, v.y + 0.5 - wy);
      if (d < dA) { dA = d; mejorA = v.data; }
    }
    if (mejorA) return { tipo: 'agente', data: mejorA };

    // 2. Visitante de otro plano cercano
    for (const v of (this.snap.visitantes || [])) {
      if (Math.hypot(Number(v.x) + 0.5 - wx, Number(v.y) + 0.5 - wy) < 1.3 * radScale) {
        return { tipo: 'visitante', data: v };
      }
    }

    // 2b. Objeto vivo del mundo (barco, globo, obelisco, campamento, géiser, cráter)
    for (const o of (this.snap.objetos_mundo || [])) {
      if (Math.hypot(Number(o.x) + 0.5 - wx, Number(o.y) + 0.5 - wy) < 1.2 * radScale) {
        return { tipo: 'objeto_mundo', data: o };
      }
    }

    // 3. Reliquia cercana
    for (const rel of (this.snap.reliquias || [])) {
      if (Math.hypot(rel.x + 0.5 - wx, rel.y + 0.5 - wy) < 0.9 * radScale) {
        return { tipo: 'reliquia', data: rel };
      }
    }

    // 3. Arco narrativo activo
    for (const arc of (this.snap.arcos || [])) {
      if (Math.hypot(arc.x + 0.5 - wx, arc.y + 0.5 - wy) < 1.35 * radScale) {
        return { tipo: 'arco', data: arc };
      }
    }

    // 4. Caravana
    for (const car of this.caravanasVis.values()) {
      if (Math.hypot(car.x + 0.5 - wx, car.y + 0.5 - wy) < 0.9 * radScale) {
        return { tipo: 'caravana', data: car.data };
      }
    }

    // 5. Criatura
    for (const cr of this.criaturasVis.values()) {
      if (Math.hypot(cr.x + 0.5 - wx, cr.y + 0.5 - wy) < 0.85 * radScale) {
        return { tipo: 'criatura', data: cr.data };
      }
    }

    // 6. Ciudad cercana
    for (const c of (this.snap.lugares || [])) {
      if (!c.ciudad || c.caida) continue;
      if (Math.hypot(c.x + 0.5 - wx, c.y + 0.5 - wy) < 2.1) {
        return { tipo: 'ciudad', data: c };
      }
    }

    // 7. Edificio cercano
    for (const e of (this.snap.edificios || [])) {
      if (Math.hypot(e.x + 0.5 - wx, e.y + 0.5 - wy) < 0.72 * radScale) {
        return { tipo: 'edificio', data: e };
      }
    }
    return null;
  }

  _actualizarTooltip() {
    if (!this.tooltipEl) return;
    const w = this.screenToWorld(this.mouseScreen.x, this.mouseScreen.y);
    const hit = this._hitTest(w.x, w.y);
    this.hoverHit = hit;
    this.canvas.style.cursor = hit ? 'pointer' : 'grab';
    if (!hit) {
      this.tooltipEl.style.opacity = '0';
      return;
    }
    let html = '';
    if (hit.tipo === 'agente') {
      const a = hit.data;
      html = `<div class="tt-titulo">${a.n} ${a.ln || ''} ${a.j ? '👑' : ''}${a.l ? '✨' : ''}</div>
        <div class="tt-dato">${a.o} · ${a.an || 'sereno'} · ${a.ed || 0} años</div>
        <div class="tt-dato">Facción: <b>${a.f}</b> · Energía ${a.e}%</div>
        <div class="tt-dato" style="color:#9b7dff;margin-top:3px">Click para ver biografía completa</div>`;
    } else if (hit.tipo === 'ciudad') {
      const c = hit.data;
      const bal = Number(c.balanza_comercial || 0);
      html = `<div style="display:flex;gap:8px;align-items:center">${escudoSVG(c.nombre, '', '', 28)}
        <div><div class="tt-titulo">${c.nombre}${c.en_reconstruccion ? ' 🏗️' : ''}</div>
        <div class="tt-dato">${c.especialidad || 'general'} · ${c.obras || 0} obras · est. ${Math.round(c.estabilidad || 70)}%</div>
        <div class="tt-dato">⚙️ ${c.nivel_tec || 'Artesanal'} (${Math.round(c.tecnologia ?? 28)}%) · Balanza ${bal >= 0 ? '+' : ''}${bal.toFixed(0)}</div>
        ${(c.minerales_locales && c.minerales_locales.length) ? `<div class="tt-dato">⛰ ${c.minerales_locales.join(', ')}</div>` : ''}</div></div>`;
    } else if (hit.tipo === 'edificio') {
      const e = hit.data;
      html = `<div class="tt-titulo">🏛 ${String(e.t).toUpperCase()}${e.pat === 'en_obra' ? ' 🏗️' : ''}</div>
        <div class="tt-dato">Integridad: <b>${e.int ?? 100}%</b> · ${e.cond || 'impecable'}${e.pat ? ' · <b>' + e.pat + '</b>' : ''}</div>
        <div class="tt-dato">Edad ${e.edad ?? 0} años · (${e.x}, ${e.y})${e.ci ? ' · ' + e.ci : ''}</div>
        ${e.cl ? `<div class="tt-dato">Clan: ${e.cl}</div>` : ''}`;
    } else if (hit.tipo === 'arco') {
      const a = hit.data;
      html = `<div class="tt-titulo">📖 ${a.titulo}</div>
        <div class="tt-dato">Etapa ${a.etapa}/${a.max_etapas} · dominio <b>${a.dominio}</b> · ${a.ciudad_foco || 'comarca'}</div>
        <div class="tt-dato" style="color:#9b7dff;margin-top:2px">Click para leer crónica del arco</div>`;
    } else if (hit.tipo === 'visitante') {
      const v = hit.data;
      html = `<div class="tt-titulo">🌀 ${v.nombre}</div>
        <div class="tt-dato">${v.titulo} · <b>${v.plano}</b></div>
        <div class="tt-dato" style="color:#5ce1ff;margin-top:2px">${v.marca || ''}</div>`;
    } else if (hit.tipo === 'objeto_mundo') {
      const o = hit.data;
      html = `<div class="tt-titulo">🧭 ${o.nombre}</div>
        <div class="tt-dato">Estado: <b>${o.estado || 'activo'}</b>${o.carga ? ' · ' + o.carga : ''}</div>`;
    } else if (hit.tipo === 'reliquia') {
      const r = hit.data;
      html = `<div class="tt-titulo">🏺 ${r.nombre}</div>
        <div class="tt-dato">Rareza: <b>${r.rareza}</b> · +${r.efecto_sobre} · ${r.ubicacion}</div>`;
    } else if (hit.tipo === 'caravana') {
      const car = hit.data;
      html = `<div class="tt-titulo">🐪 Caravana comercial</div>
        <div class="tt-dato">${car.origen} → ${car.destino} · carga: <b>${car.carga}</b></div>`;
    } else if (hit.tipo === 'criatura') {
      const cr = hit.data;
      const sp = (this.snap?.especies || {})[cr.e] || {};
      html = `<div class="tt-titulo">${cr.mar ? '🌊' : '🐾'} ${String(cr.e || 'criatura').toUpperCase()}</div>
        <div class="tt-dato">Conducta: <b>${sp.conducta || 'silvestre'}</b> · Gen. ${cr.gen || 1}${cr.mut ? ' · 🧬 ' + cr.mut : ''}</div>`;
    }
    this.tooltipEl.innerHTML = html;
    this.tooltipEl.style.left = Math.min(this.mouseScreen.x + 16, this.cssW - 255) + 'px';
    this.tooltipEl.style.top = Math.min(this.mouseScreen.y + 16, this.cssH - 115) + 'px';
    this.tooltipEl.style.opacity = '1';
  }

  _clickMundo(wx, wy) {
    const hit = this._hitTest(wx, wy);
    if (hit && this.onSelect) {
      this.onSelect(hit);
    }
  }
}
