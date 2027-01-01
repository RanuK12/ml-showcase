/**
 * Librería de texturas procedurales PBR y entorno IBL (PMREM) — Mundo Ranuk v6.0.
 * Genera albedo, bump y roughness maps deterministas en CanvasTexture (sin assets externos),
 * con cacheo estricto para reutilizar programas GPU y evitar fugas de memoria.
 */
import * as THREE from '../three.module.min.js';

function _hash2(ix, iy, seed = 0) {
  let n = Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041);
  n = (n ^ (n >>> 13)) >>> 0;
  n = Math.imul(n, 1274126177) >>> 0;
  return ((n ^ (n >>> 16)) >>> 0) / 4294967295;
}

function _smooth(t) {
  return t * t * (3 - 2 * t);
}

/** Ruido periódico seamless en [0, 1] con periodo `period`. */
function _valueNoisePeriodic(x, y, period, seed = 0) {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  const xf = _smooth(x - xi);
  const yf = _smooth(y - yi);
  const p = Math.max(1, period | 0);
  const x0 = ((xi % p) + p) % p;
  const y0 = ((yi % p) + p) % p;
  const x1 = (x0 + 1) % p;
  const y1 = (y0 + 1) % p;
  const v00 = _hash2(x0, y0, seed);
  const v10 = _hash2(x1, y0, seed);
  const v01 = _hash2(x0, y1, seed);
  const v11 = _hash2(x1, y1, seed);
  const a = v00 + (v10 - v00) * xf;
  const b = v01 + (v11 - v01) * xf;
  return a + (b - a) * yf;
}

export function fbm2(x, y, octaves = 4, period = 16, seed = 0) {
  let sum = 0;
  let amp = 0.5;
  let norm = 0;
  let freq = 1;
  for (let i = 0; i < octaves; i++) {
    sum += _valueNoisePeriodic(x * freq, y * freq, period * freq, seed + i * 31) * amp;
    norm += amp;
    amp *= 0.5;
    freq *= 2;
  }
  return sum / (norm || 1);
}

export function worley2(x, y, period = 8, seed = 7) {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  const p = Math.max(1, period | 0);
  let minD = 999;
  for (let dy = -1; dy <= 1; dy++) {
    for (let dx = -1; dx <= 1; dx++) {
      const cx = xi + dx;
      const cy = yi + dy;
      const wx = ((cx % p) + p) % p;
      const wy = ((cy % p) + p) % p;
      const px = cx + _hash2(wx, wy, seed);
      const py = cy + _hash2(wx, wy, seed + 19);
      const d = Math.hypot(x - px, y - py);
      if (d < minD) minD = d;
    }
  }
  return Math.min(1, minD);
}

function _mkCanvas(size) {
  const cv = document.createElement('canvas');
  cv.width = size;
  cv.height = size;
  return cv;
}

function _cfgTex(cv, repeatX, repeatY, isColor, maxAniso) {
  const tex = new THREE.CanvasTexture(cv);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeatX, repeatY);
  if (isColor) {
    if ('colorSpace' in tex && THREE.SRGBColorSpace) {
      tex.colorSpace = THREE.SRGBColorSpace;
    } else if ('sRGBEncoding' in THREE) {
      tex.encoding = THREE.sRGBEncoding;
    }
  }
  tex.anisotropy = maxAniso;
  tex.needsUpdate = true;
  return tex;
}

function _clamp(v) {
  return v < 0 ? 0 : v > 255 ? 255 : v | 0;
}

function _genPixelTex(size, fn, repeatX, repeatY, isColor, maxAniso) {
  const cv = _mkCanvas(size);
  const ctx = cv.getContext('2d');
  const img = ctx.createImageData(size, size);
  const data = img.data;
  for (let y = 0; y < size; y++) {
    const v = y / size;
    for (let x = 0; x < size; x++) {
      const u = x / size;
      const [r, g, b] = fn(u, v, x, y, size);
      const idx = (y * size + x) * 4;
      data[idx] = _clamp(r);
      data[idx + 1] = _clamp(g);
      data[idx + 2] = _clamp(b);
      data[idx + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  return _cfgTex(cv, repeatX, repeatY, isColor, maxAniso);
}

/** Genera un mapa de normales tangente desde un campo de altura periódico [0,1]. */
function _genNormalFromHeight(size, heightFn, strength, repeatX, repeatY, maxAniso) {
  const h = new Float32Array(size * size);
  for (let y = 0; y < size; y++) {
    const v = y / size;
    for (let x = 0; x < size; x++) {
      h[y * size + x] = heightFn(x / size, v);
    }
  }
  const cv = _mkCanvas(size);
  const ctx = cv.getContext('2d');
  const img = ctx.createImageData(size, size);
  const data = img.data;
  for (let y = 0; y < size; y++) {
    const ym = (y - 1 + size) % size;
    const yp = (y + 1) % size;
    for (let x = 0; x < size; x++) {
      const xm = (x - 1 + size) % size;
      const xp = (x + 1) % size;
      const dx = (h[y * size + xp] - h[y * size + xm]) * strength;
      const dy = (h[yp * size + x] - h[ym * size + x]) * strength;
      const dz = 1.0;
      const inv = 1 / Math.hypot(dx, dy, dz);
      const idx = (y * size + x) * 4;
      data[idx] = _clamp((-dx * inv * 0.5 + 0.5) * 255);
      data[idx + 1] = _clamp((-dy * inv * 0.5 + 0.5) * 255);
      data[idx + 2] = _clamp((dz * inv * 0.5 + 0.5) * 255);
      data[idx + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  return _cfgTex(cv, repeatX, repeatY, false, maxAniso);
}

/** Construye un entorno de iluminación IBL procedural vía PMREMGenerator. */
export function construirEntornoIBL(renderer) {
  try {
    const pmrem = new THREE.PMREMGenerator(renderer);
    pmrem.compileEquirectangularShader();
    const envScene = new THREE.Scene();

    // Cúpula celeste gradiente (cénit azul profundo → horizonte cálido → rebote terreno verde/tierra)
    const cv = _mkCanvas(256);
    const ctx = cv.getContext('2d');
    const grad = ctx.createLinearGradient(0, 0, 0, 256);
    grad.addColorStop(0.0, '#1e58a8');
    grad.addColorStop(0.30, '#6db3e8');
    grad.addColorStop(0.49, '#fff1d2');
    grad.addColorStop(0.54, '#c4b898');
    grad.addColorStop(0.68, '#4e7c4c');
    grad.addColorStop(1.0, '#23362a');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 256, 256);

    // Disco solar cálido para reflejos especulares suaves sobre agua/cristales/oro
    const sg = ctx.createRadialGradient(178, 92, 4, 178, 92, 56);
    sg.addColorStop(0.0, 'rgba(255, 250, 224, 1.0)');
    sg.addColorStop(0.35, 'rgba(255, 225, 160, 0.55)');
    sg.addColorStop(1.0, 'rgba(255, 220, 150, 0.0)');
    ctx.fillStyle = sg;
    ctx.fillRect(0, 0, 256, 256);

    const eqTex = new THREE.CanvasTexture(cv);
    if ('colorSpace' in eqTex && THREE.SRGBColorSpace) {
      eqTex.colorSpace = THREE.SRGBColorSpace;
    }
    const dome = new THREE.Mesh(
      new THREE.SphereGeometry(20, 24, 16),
      new THREE.MeshBasicMaterial({ map: eqTex, side: THREE.BackSide })
    );
    envScene.add(dome);
    const rt = pmrem.fromScene(envScene, 0.035);
    eqTex.dispose();
    dome.geometry.dispose();
    dome.material.dispose();
    pmrem.dispose();
    return rt.texture;
  } catch (e) {
    return null;
  }
}

export function crearLibreriaPBR(renderer, opts = {}) {
  const isMobile = !!opts.mobile;
  const maxAniso = isMobile ? 1 : Math.min(8, renderer?.capabilities?.getMaxAnisotropy?.() || 4);
  const tS = isMobile ? 64 : 128;
  const tL = isMobile ? 128 : 256;
  const textures = {};
  const materials = {};
  const tintCache = new Map();

  // ---- 1. Texturas de Terreno & Naturaleza ----
  textures.terrainBump = _genPixelTex(tL, (u, v) => {
    const n = fbm2(u * 10, v * 10, 4, 10, 3);
    const micro = fbm2(u * 32, v * 32, 2, 32, 17);
    const val = (n * 0.68 + micro * 0.32) * 255;
    return [val, val, val];
  }, 18, 12, false, maxAniso);

  textures.terrainRough = _genPixelTex(tS, (u, v) => {
    const n = fbm2(u * 8, v * 8, 3, 8, 11);
    const val = (0.76 + n * 0.22) * 255;
    return [val, val, val];
  }, 14, 10, false, maxAniso);

  textures.grass = _genPixelTex(tS, (u, v) => {
    const n = fbm2(u * 8, v * 8, 4, 8, 5);
    const blades = _valueNoisePeriodic(u * 32, v * 32, 32, 91);
    const t = n * 0.6 + blades * 0.4;
    return [72 + t * 55, 148 + t * 62, 56 + t * 34];
  }, 2, 2, true, maxAniso);

  textures.sand = _genPixelTex(128, (u, v) => {
    const rip = Math.sin(v * Math.PI * 10 + fbm2(u * 4, v * 4, 2, 4, 12) * 2.5) * 0.5 + 0.5;
    const gr = _valueNoisePeriodic(u * 40, v * 40, 40, 41);
    const t = rip * 0.45 + gr * 0.55;
    return [212 + t * 32, 190 + t * 28, 134 + t * 26];
  }, 2, 2, true, maxAniso);

  textures.stone = _genPixelTex(128, (u, v) => {
    const n = fbm2(u * 8, v * 8, 4, 8, 29);
    const w = worley2(u * 6, v * 6, 6, 37);
    const val = 108 + n * 62 + w * 26;
    return [val, val * 1.02, val * 1.08];
  }, 2, 2, true, maxAniso);

  textures.mountainRock = _genPixelTex(tL, (u, v) => {
    const strata = Math.sin(v * Math.PI * 12 + fbm2(u * 5, v * 5, 3, 5, 61) * 4.2) * 0.5 + 0.5;
    const n = fbm2(u * 10, v * 10, 4, 10, 23);
    const crag = 1 - worley2(u * 7, v * 7, 7, 43);
    const k = strata * 0.25 + n * 0.48 + crag * 0.27;
    return [84 + k * 78, 88 + k * 78, 98 + k * 84];
  }, 2, 2, true, maxAniso);

  textures.mountainBump = _genNormalFromHeight(128, (u, v) => (
    fbm2(u * 8, v * 8, 4, 8, 23) * 0.65 + (1 - worley2(u * 6, v * 6, 6, 43)) * 0.35
  ), 3.2, 2, 2, maxAniso);

  textures.snow = _genPixelTex(128, (u, v) => {
    const n = fbm2(u * 8, v * 8, 3, 8, 71);
    const spark = _valueNoisePeriodic(u * 32, v * 32, 32, 79) > 0.96 ? 18 : 0;
    return [226 + n * 24 + spark, 236 + n * 18 + spark, 248 + n * 7];
  }, 1, 1, true, maxAniso);

  textures.bark = _genPixelTex(128, (u, v) => {
    const groove = Math.sin(u * Math.PI * 22 + fbm2(u * 4, v * 8, 3, 8, 13) * 3.0) * 0.5 + 0.5;
    const n = fbm2(u * 6, v * 12, 3, 12, 27);
    const k = groove * 0.62 + n * 0.38;
    return [72 + k * 48, 46 + k * 32, 26 + k * 20];
  }, 1, 2, true, maxAniso);

  textures.foliage = _genPixelTex(128, (u, v) => {
    const leaf = worley2(u * 10, v * 10, 10, 55);
    const n = fbm2(u * 10, v * 10, 3, 10, 66);
    const k = (1 - leaf * 0.6) * 0.55 + n * 0.45;
    return [185 + k * 70, 200 + k * 55, 178 + k * 65];
  }, 2, 2, true, maxAniso);

  textures.waterNormal = _genNormalFromHeight(tL, (u, v) => {
    const n1 = fbm2(u * 6, v * 6, 4, 6, 101) * 0.62;
    const n2 = fbm2(u * 14 + 0.37, v * 14 + 0.61, 3, 14, 151) * 0.38;
    return n1 + n2;
  }, 2.4, 10, 10, maxAniso);

  textures.riverNormal = textures.waterNormal.clone();
  textures.riverNormal.wrapS = THREE.RepeatWrapping;
  textures.riverNormal.wrapT = THREE.RepeatWrapping;
  textures.riverNormal.repeat.set(1, 6);
  textures.riverNormal.needsUpdate = true;

  textures.cobbleRoad = _genPixelTex(128, (u, v) => {
    const d = worley2(u * 5, v * 5, 5, 109);
    const edge = d < 0.08 ? 0.86 : 1.0;
    const n = fbm2(u * 8, v * 8, 3, 8, 113);
    const base = (196 + n * 32) * edge;
    return [base, base * 0.94, base * 0.82];
  }, 1, 1, true, maxAniso);

  textures.dirtRoad = _genPixelTex(128, (u, v) => {
    const n = fbm2(u * 8, v * 8, 4, 8, 127);
    const peb = _valueNoisePeriodic(u * 28, v * 28, 28, 131);
    const k = n * 0.72 + peb * 0.28;
    return [178 + k * 46, 146 + k * 42, 94 + k * 34];
  }, 1, 1, true, maxAniso);

  // ---- 2. Texturas Arquitectónicas ----
  textures.stoneBrick = _genPixelTex(128, (u, v) => {
    const rows = 6;
    const cols = 3;
    const ry = v * rows;
    const row = Math.floor(ry);
    const fy = ry - row;
    const rx = (u * cols + (row % 2) * 0.5);
    const fx = rx - Math.floor(rx);
    const mortar = (fy < 0.10 || fy > 0.94 || fx < 0.06 || fx > 0.95) ? 0.68 : 1.0;
    const brickTint = _hash2(Math.floor(rx) % cols, row % rows, 201) * 28 - 14;
    const n = fbm2(u * 12, v * 12, 3, 12, 203) * 28;
    const base = (182 + brickTint + n) * mortar;
    return [base, base * 0.98, base * 0.94];
  }, 1.5, 1.5, true, maxAniso);

  textures.stoneBrickBump = _genNormalFromHeight(128, (u, v) => {
    const rows = 6, cols = 3;
    const ry = v * rows;
    const row = Math.floor(ry);
    const fy = ry - row;
    const rx = u * cols + (row % 2) * 0.5;
    const fx = rx - Math.floor(rx);
    const mortar = (fy < 0.10 || fy > 0.94 || fx < 0.06 || fx > 0.95) ? 0.15 : 0.85;
    return mortar + fbm2(u * 10, v * 10, 2, 10, 205) * 0.15;
  }, 3.6, 1.5, 1.5, maxAniso);

  textures.timberPlaster = _genPixelTex(128, (u, v) => {
    const n = fbm2(u * 8, v * 8, 3, 8, 211);
    const isBeam = (u < 0.09 || u > 0.91 || v < 0.10 || v > 0.90 || Math.abs(v - 0.5) < 0.05);
    if (isBeam) return [88 + n * 34, 58 + n * 24, 34 + n * 16];
    return [226 + n * 22, 212 + n * 22, 184 + n * 20];
  }, 1, 1, true, maxAniso);

  textures.roofTiles = _genPixelTex(128, (u, v) => {
    const rows = 7, cols = 5;
    const ry = v * rows;
    const row = Math.floor(ry);
    const fy = ry - row;
    const rx = u * cols + (row % 2) * 0.5;
    const fx = rx - Math.floor(rx);
    const arch = Math.sin(fx * Math.PI);
    const shadow = fy < 0.14 ? 0.65 : (0.82 + fy * 0.22);
    const vTint = _hash2(Math.floor(rx) % cols, row % rows, 223) * 0.14 - 0.07;
    const lum = (0.78 + arch * 0.24 + vTint) * shadow;
    return [235 * lum, 225 * lum, 218 * lum];
  }, 2, 2, true, maxAniso);

  textures.roofBump = _genNormalFromHeight(128, (u, v) => {
    const rows = 7, cols = 5;
    const ry = v * rows;
    const row = Math.floor(ry);
    const fy = ry - row;
    const rx = u * cols + (row % 2) * 0.5;
    const fx = rx - Math.floor(rx);
    return Math.sin(fx * Math.PI) * 0.6 + fy * 0.4;
  }, 3.5, 2, 2, maxAniso);

  textures.woodPlanks = _genPixelTex(128, (u, v) => {
    const plank = Math.floor(v * 6);
    const fv = (v * 6) - plank;
    const seam = (fv < 0.08 || fv > 0.94) ? 0.52 : 1.0;
    const grain = Math.sin((u * 3 + fbm2(u * 4, v * 12, 3, 12, 239) * 1.4) * Math.PI * 8) * 0.5 + 0.5;
    const pOff = _hash2(plank, 1, 241) * 26 - 13;
    return [(118 + grain * 42 + pOff) * seam, (76 + grain * 30 + pOff * 0.7) * seam, (42 + grain * 18 + pOff * 0.4) * seam];
  }, 1, 1, true, maxAniso);

  textures.thatch = _genPixelTex(128, (u, v) => {
    const strand = _valueNoisePeriodic(u * 36, v * 10, 36, 251);
    const n = fbm2(u * 10, v * 6, 3, 10, 257);
    const k = strand * 0.6 + n * 0.4;
    return [148 + k * 76, 112 + k * 64, 52 + k * 34];
  }, 2, 2, true, maxAniso);

  textures.marble = _genPixelTex(128, (u, v) => {
    const warp = fbm2(u * 6, v * 6, 4, 6, 269) * 2.6;
    const vein = Math.pow(Math.abs(Math.sin((u * 2 + v * 1.5 + warp) * Math.PI)), 0.35);
    const base = 205 + vein * 46;
    return [base, base * 0.99, Math.min(255, base * 1.02)];
  }, 1, 1, true, maxAniso);

  textures.balloonStripe = _genPixelTex(128, (u, v) => {
    const stripe = Math.floor(u * 8) % 2 === 0;
    const band = Math.abs(v - 0.5) < 0.08;
    if (band) return [248, 214, 92];
    return stripe ? [240, 240, 236] : [208, 66, 74];
  }, 1, 1, true, maxAniso);

  // ---- 3. Materiales PBR Reutilizables ----
  materials.stoneBrick = new THREE.MeshStandardMaterial({
    color: 0xffffff, map: textures.stoneBrick, normalMap: textures.stoneBrickBump,
    normalScale: new THREE.Vector2(0.55, 0.55), roughness: 0.86, metalness: 0.04,
  });
  materials.timberPlaster = new THREE.MeshStandardMaterial({
    color: 0xffffff, map: textures.timberPlaster, roughness: 0.84, metalness: 0.02,
  });
  materials.roofTerracotta = new THREE.MeshStandardMaterial({
    color: 0xd95f3b, map: textures.roofTiles, normalMap: textures.roofBump,
    normalScale: new THREE.Vector2(0.65, 0.65), roughness: 0.72, metalness: 0.05,
  });
  materials.roofSlate = new THREE.MeshStandardMaterial({
    color: 0x4b5c72, map: textures.roofTiles, normalMap: textures.roofBump,
    normalScale: new THREE.Vector2(0.55, 0.55), roughness: 0.58, metalness: 0.22,
  });
  materials.roofGold = new THREE.MeshStandardMaterial({
    color: 0xf4c438, roughness: 0.26, metalness: 0.84, emissive: 0x3b2600, emissiveIntensity: 0.35,
  });
  materials.thatch = new THREE.MeshStandardMaterial({
    color: 0xc99f54, map: textures.thatch, bumpMap: textures.thatch, bumpScale: 0.05,
    roughness: 0.96, metalness: 0.0,
  });
  materials.marble = new THREE.MeshStandardMaterial({
    color: 0xf7f2e8, map: textures.marble, roughness: 0.32, metalness: 0.06,
  });
  materials.woodPlanks = new THREE.MeshStandardMaterial({
    color: 0x9b6b42, map: textures.woodPlanks, bumpMap: textures.woodPlanks, bumpScale: 0.04,
    roughness: 0.78, metalness: 0.03,
  });
  materials.darkIron = new THREE.MeshStandardMaterial({
    color: 0x3c434f, roughness: 0.40, metalness: 0.78,
  });
  materials.glowWindow = new THREE.MeshStandardMaterial({
    color: 0xffd27a, emissive: 0xffa630, emissiveIntensity: 0.85, roughness: 0.25, metalness: 0.05,
  });
  materials.forgeGlow = new THREE.MeshStandardMaterial({
    color: 0xff7020, emissive: 0xff3b00, emissiveIntensity: 1.5, roughness: 0.35, metalness: 0.05,
  });
  materials.crystal = isMobile
    ? new THREE.MeshStandardMaterial({
        color: 0x64e0ff, emissive: 0x2088cc, emissiveIntensity: 0.55,
        roughness: 0.20, metalness: 0.15, transparent: true, opacity: 0.90,
      })
    : new THREE.MeshPhysicalMaterial({
        color: 0x64e0ff, emissive: 0x2088cc, emissiveIntensity: 0.45,
        roughness: 0.14, metalness: 0.08, clearcoat: 1.0, clearcoatRoughness: 0.08,
        transparent: true, opacity: 0.92,
      });
  materials.bark = new THREE.MeshStandardMaterial({
    color: 0x805432, map: textures.bark, bumpMap: textures.bark, bumpScale: 0.04, roughness: 0.92,
  });
  materials.foliage = new THREE.MeshStandardMaterial({
    color: 0xffffff, map: textures.foliage, bumpMap: textures.foliage, bumpScale: 0.04,
    roughness: 0.82, metalness: 0.0,
  });
  materials.mountainRock = new THREE.MeshStandardMaterial({
    color: 0xffffff, map: textures.mountainRock, normalMap: textures.mountainBump,
    normalScale: new THREE.Vector2(0.85, 0.85), roughness: 0.92, metalness: 0.05,
  });
  materials.snow = new THREE.MeshStandardMaterial({
    color: 0xffffff, map: textures.snow, roughness: 0.46, metalness: 0.04,
  });
  materials.balloon = new THREE.MeshStandardMaterial({
    color: 0xffffff, map: textures.balloonStripe, roughness: 0.65, metalness: 0.02,
  });

  function obtenerMaterialTintado(baseKey, colorHex, opts = {}) {
    const colNum = typeof colorHex === 'number' ? colorHex : new THREE.Color(colorHex || 0xffffff).getHex();
    const em = opts.emissive ? (typeof opts.emissive === 'number' ? opts.emissive : new THREE.Color(opts.emissive).getHex()) : 0;
    const tr = opts.transparent ? `t${opts.opacity ?? 1}` : 'o';
    const key = `${baseKey}:${colNum.toString(16)}:${em.toString(16)}:${tr}:${opts.roughness ?? ''}:${opts.metalness ?? ''}`;
    let mat = tintCache.get(key);
    if (mat) return mat;

    const base = materials[baseKey] || materials.stoneBrick;
    mat = base.clone();
    mat.color.setHex(colNum);
    if (opts.emissive !== undefined) mat.emissive.setHex(em);
    if (opts.emissiveIntensity !== undefined) mat.emissiveIntensity = opts.emissiveIntensity;
    if (opts.roughness !== undefined) mat.roughness = opts.roughness;
    if (opts.metalness !== undefined) mat.metalness = opts.metalness;
    if (opts.transparent) {
      mat.transparent = true;
      mat.opacity = opts.opacity ?? 0.9;
    }
    if (opts.side) mat.side = opts.side;
    tintCache.set(key, mat);
    return mat;
  }

  function actualizarVentanasNocturnas(factorNoche) {
    const f = Math.max(0.08, Math.min(1.0, factorNoche));
    materials.glowWindow.emissiveIntensity = 0.25 + f * 1.95;
  }

  function dispose() {
    for (const k of Object.keys(textures)) textures[k]?.dispose?.();
    for (const k of Object.keys(materials)) materials[k]?.dispose?.();
    for (const m of tintCache.values()) m?.dispose?.();
    tintCache.clear();
  }

  return {
    textures,
    materials,
    obtenerMaterialTintado,
    actualizarVentanasNocturnas,
    dispose,
  };
}
