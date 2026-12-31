/**
 * Terreno Esculpido Continuo PBR v6.0 — Mundo Ranuk.
 * Reemplaza los cubos voxel por un heightfield continuo suavizado con Gaussian 3x3,
 * splat-map bilinear de biomas, océano físico animado con olas Gerstner,
 * montañas esculpidas con mapas normales, bosques multi-especie sensibles al viento,
 * y ríos/caminos/plazas perfectamente adheridos a la pendiente del terreno.
 */
import * as THREE from '../three.module.min.js';
import { fbm2 } from './pbr_textures.js?v=61';
import { getWaveHeight, getWind } from './physics3d.js?v=61';

const AGUA = 0, ARENA = 1, PASTO = 2, BOSQUE = 3, PIEDRA = 4, MONTANA = 5;

const BASE_ALT = {
  [AGUA]: -0.62,
  [ARENA]: 0.30,
  [PASTO]: 0.56,
  [BOSQUE]: 0.72,
  [PIEDRA]: 1.05,
  [MONTANA]: 1.95,
};

const COLOR_BIOMA = {
  oceano: [14, 58, 96],
  costa: [24, 118, 152],
  playa: [228, 204, 146],
  duna: [218, 182, 112],
  estepa: [152, 174, 86],
  pradera: [88, 178, 76],
  pantano: [62, 122, 82],
  bosque: [48, 128, 62],
  selva: [36, 110, 56],
  bosque_alto: [52, 116, 70],
  tundra: [142, 168, 172],
  colina: [128, 134, 142],
  roca_viva: [122, 128, 138],
  ceniza: [98, 90, 98],
  montana: [108, 116, 128],
  volcan: [86, 62, 66],
};

const COLOR_TILE = {
  [AGUA]: [18, 92, 136],
  [ARENA]: [228, 204, 146],
  [PASTO]: [94, 186, 78],
  [BOSQUE]: [52, 132, 64],
  [PIEDRA]: [128, 134, 144],
  [MONTANA]: [104, 112, 124],
};

function _hash(x, y, s = 0) {
  let h = (x * 73856093) ^ (y * 19349663) ^ (s * 83492791);
  h = (h ^ (h >>> 13)) >>> 0;
  return (h % 10000) / 10000;
}

/** Deforma una geometría radial para crear roca craggy esculpida (sin aspecto de cono liso). */
function _esculpirRoca(geo, seed = 1, amp = 0.22, sharpenTop = false) {
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    let x = pos.getX(i);
    let y = pos.getY(i);
    let z = pos.getZ(i);
    const r = Math.hypot(x, z);
    const n1 = Math.sin(x * 3.7 + z * 2.9 + seed) * Math.cos(y * 3.1 - seed * 0.7);
    const n2 = Math.sin((x - z) * 5.3 + y * 4.2 + seed * 1.9);
    const disp = 1 + (n1 * 0.65 + n2 * 0.35) * amp;
    if (r > 0.02) {
      x *= disp;
      z *= disp;
    }
    if (sharpenTop && y > 0) {
      y += Math.max(0, n1) * 0.14;
    } else {
      y *= (1 + n2 * amp * 0.35);
    }
    pos.setXYZ(i, x, y, z);
  }
  geo.computeVertexNormals();
  return geo;
}

function _crearCintaConformada(pts, halfWidth, heightFn, offsetY = 0.035) {
  const positions = [];
  const uvs = [];
  const indices = [];
  let lenAcc = 0;
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i];
    const pPrev = pts[Math.max(0, i - 1)];
    const pNext = pts[Math.min(pts.length - 1, i + 1)];
    if (i > 0) lenAcc += Math.hypot(p.x - pPrev.x, p.z - pPrev.z);
    let tx = pNext.x - pPrev.x;
    let tz = pNext.z - pPrev.z;
    const mag = Math.hypot(tx, tz) || 1;
    tx /= mag;
    tz /= mag;
    const nx = -tz;
    const nz = tx;

    const lx = p.x + nx * halfWidth;
    const lz = p.z + nz * halfWidth;
    const rx = p.x - nx * halfWidth;
    const rz = p.z - nz * halfWidth;
    const ly = Math.max(0.24, heightFn(lx, lz) + offsetY);
    const ry = Math.max(0.24, heightFn(rx, rz) + offsetY);

    positions.push(lx, ly, lz, rx, ry, rz);
    uvs.push(0, lenAcc * 0.5, 1, lenAcc * 0.5);
    if (i < pts.length - 1) {
      const b = i * 2;
      indices.push(b, b + 2, b + 1, b + 1, b + 2, b + 3);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}

export function crearTerrenoEsculpido3D(scene, pbr) {
  const root = new THREE.Group();
  scene.add(root);

  let ancho = 64;
  let alto = 40;
  let H = null; // Float32Array (alto * ancho)
  let meshTerreno = null;
  let texSplat = null;
  let meshOceano = null;
  let oceanoInnerIdx = [];
  let oceanoBaseXZ = [];
  let meshTroncos = null;
  let meshPinos = null;
  let meshPinosTop = null;
  let meshRobles = null;
  let meshMontanasBase = null;
  let meshMontanasPicos = null;
  let meshMontanasNieve = null;
  let meshRocasCosta = null;
  let riosGroup = new THREE.Group();
  let caminosGroup = new THREE.Group();
  let plazasGroup = new THREE.Group();
  root.add(riosGroup, caminosGroup, plazasGroup);

  let calidadActual = 'alto';
  let matAguaOceano = null;
  let matRio = null;
  let windSwayX = 0, windSwayZ = 0;

  function _sampleGrid(x, z) {
    if (!H) return 0.52;
    const cx = Math.max(0, Math.min(ancho - 1.001, x));
    const cz = Math.max(0, Math.min(alto - 1.001, z));
    const x0 = Math.floor(cx);
    const z0 = Math.floor(cz);
    const fx = cx - x0;
    const fz = cz - z0;
    const i00 = z0 * ancho + x0;
    const h00 = H[i00];
    const h10 = H[i00 + 1];
    const h01 = H[i00 + ancho];
    const h11 = H[i00 + ancho + 1];
    const a = h00 + (h10 - h00) * fx;
    const b = h01 + (h11 - h01) * fx;
    return a + (b - a) * fz;
  }

  function getHeight(wx, wz) {
    if (!H) return 0.52;
    // Suavemente desciende al fondo marino fuera del borde del mapa
    if (wx < -1 || wz < -1 || wx > ancho || wz > alto) return -0.62;
    return _sampleGrid(wx, wz);
  }

  function getNormal(wx, wz) {
    const eps = 0.45;
    const hx = getHeight(wx + eps, wz) - getHeight(wx - eps, wz);
    const hz = getHeight(wx, wz + eps) - getHeight(wx, wz - eps);
    return new THREE.Vector3(-hx, 2 * eps, -hz).normalize();
  }

  function _construirHeightfield(mapa, elevacion) {
    const raw = new Float32Array(ancho * alto);
    for (let y = 0; y < alto; y++) {
      for (let x = 0; x < ancho; x++) {
        const t = mapa[y]?.[x] ?? AGUA;
        const el = elevacion?.[y]?.[x];
        let h = BASE_ALT[t] ?? 0.5;
        if (typeof el === 'number' && !Number.isNaN(el)) {
          if (t === AGUA) {
            h = -0.68 + Math.min(0.28, el * 0.25);
          } else {
            h += (el - 0.5) * (t === MONTANA ? 0.95 : 0.36);
          }
        }
        // Micro-ondulación orgánica
        if (t !== AGUA) {
          h += (fbm2(x / ancho * 6, y / alto * 4, 3, 6, 42) - 0.5) * 0.14;
        }
        raw[y * ancho + x] = h;
      }
    }
    // 2 pasadas de suavizado Gaussiano 3x3 (conservando las montañas firmes)
    let src = raw;
    for (let pass = 0; pass < 2; pass++) {
      const dst = new Float32Array(ancho * alto);
      for (let y = 0; y < alto; y++) {
        for (let x = 0; x < ancho; x++) {
          let sum = 0, wt = 0;
          for (let dy = -1; dy <= 1; dy++) {
            const yy = Math.max(0, Math.min(alto - 1, y + dy));
            for (let dx = -1; dx <= 1; dx++) {
              const xx = Math.max(0, Math.min(ancho - 1, x + dx));
              const w = (dx === 0 && dy === 0) ? 4 : (dx === 0 || dy === 0) ? 2 : 1;
              sum += src[yy * ancho + xx] * w;
              wt += w;
            }
          }
          const t = mapa[y]?.[x] ?? AGUA;
          const blend = t === MONTANA ? 0.45 : t === AGUA ? 0.85 : 0.72;
          dst[y * ancho + x] = src[y * ancho + x] * (1 - blend) + (sum / wt) * blend;
        }
      }
      src = dst;
    }
    // 3ª pasada suave en bordes del continente para costas orgánicas sin acantilado recto
    for (let y = 0; y < alto; y++) {
      for (let x = 0; x < ancho; x++) {
        const distBorde = Math.min(x, y, ancho - 1 - x, alto - 1 - y);
        if (distBorde <= 1 && mapa[y]?.[x] !== MONTANA) {
          const factor = distBorde === 0 ? 0.35 : 0.78;
          const idx = y * ancho + x;
          src[idx] = src[idx] * factor + (-0.52) * (1 - factor);
        }
      }
    }
    H = src;
  }

  function _construirSplatTexture(mapa, biomas) {
    const texW = 1024;
    const texH = Math.round(texW * (alto / ancho));
    const cv = document.createElement('canvas');
    cv.width = texW;
    cv.height = texH;
    const ctx = cv.getContext('2d');
    const img = ctx.createImageData(texW, texH);
    const data = img.data;

    for (let py = 0; py < texH; py++) {
      const gz = (py / (texH - 1)) * (alto - 1);
      const z0 = Math.floor(gz);
      const z1 = Math.min(alto - 1, z0 + 1);
      const fz = gz - z0;
      for (let px = 0; px < texW; px++) {
        const gx = (px / (texW - 1)) * (ancho - 1);
        const x0 = Math.floor(gx);
        const x1 = Math.min(ancho - 1, x0 + 1);
        const fx = gx - x0;

        const cAt = (ix, iz) => {
          const b = biomas?.[iz]?.[ix];
          if (b && COLOR_BIOMA[b]) return COLOR_BIOMA[b];
          return COLOR_TILE[mapa[iz]?.[ix] ?? AGUA] || COLOR_TILE[PASTO];
        };

        const c00 = cAt(x0, z0);
        const c10 = cAt(x1, z0);
        const c01 = cAt(x0, z1);
        const c11 = cAt(x1, z1);

        let r = (c00[0] + (c10[0] - c00[0]) * fx) * (1 - fz) + (c01[0] + (c11[0] - c01[0]) * fx) * fz;
        let g = (c00[1] + (c10[1] - c00[1]) * fx) * (1 - fz) + (c01[1] + (c11[1] - c01[1]) * fx) * fz;
        let b = (c00[2] + (c10[2] - c00[2]) * fx) * (1 - fz) + (c01[2] + (c11[2] - c01[2]) * fx) * fz;

        // Tinte de espuma costera suave cerca del nivel del agua (y=0.22)
        const alt = _sampleGrid(gx, gz);
        if (alt > 0.14 && alt < 0.28) {
          const foam = 1 - Math.abs(alt - 0.21) / 0.07;
          r = r * (1 - foam * 0.35) + 236 * foam * 0.35;
          g = g * (1 - foam * 0.35) + 238 * foam * 0.35;
          b = b * (1 - foam * 0.35) + 220 * foam * 0.35;
        }
        // Micro-variación FBM para quitar apariencia plástica
        const detail = (fbm2(px / 48, py / 48, 3, 32, 77) - 0.5) * 28;
        const idx = (py * texW + px) * 4;
        data[idx] = Math.max(0, Math.min(255, r + detail));
        data[idx + 1] = Math.max(0, Math.min(255, g + detail));
        data[idx + 2] = Math.max(0, Math.min(255, b + detail));
        data[idx + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    const tex = new THREE.CanvasTexture(cv);
    if ('colorSpace' in tex && THREE.SRGBColorSpace) {
      tex.colorSpace = THREE.SRGBColorSpace;
    } else if ('sRGBEncoding' in THREE) {
      tex.encoding = THREE.sRGBEncoding;
    }
    tex.anisotropy = 4;
    tex.needsUpdate = true;
    return tex;
  }

  function _limpiar() {
    const remover = (m) => {
      if (!m) return;
      root.remove(m);
      if (m.geometry) m.geometry.dispose();
      if (m.material && !m.material.userData?.compartidoPBR) {
        m.material.dispose();
      }
    };
    remover(meshTerreno); meshTerreno = null;
    if (texSplat) { texSplat.dispose(); texSplat = null; }
    remover(meshOceano); meshOceano = null;
    remover(meshTroncos); meshTroncos = null;
    remover(meshPinos); meshPinos = null;
    remover(meshPinosTop); meshPinosTop = null;
    remover(meshRobles); meshRobles = null;
    remover(meshMontanasBase); meshMontanasBase = null;
    remover(meshMontanasPicos); meshMontanasPicos = null;
    remover(meshMontanasNieve); meshMontanasNieve = null;
    remover(meshRocasCosta); meshRocasCosta = null;
    for (const grp of [riosGroup, caminosGroup, plazasGroup]) {
      while (grp.children.length) {
        const ch = grp.children.pop();
        ch.geometry?.dispose?.();
        if (ch.material && !ch.material.userData?.compartidoPBR) ch.material.dispose();
      }
    }
    oceanoInnerIdx = [];
    oceanoBaseXZ = [];
  }

  function _construirOceano() {
    const segs = calidadActual === 'fluido' ? 40 : calidadActual === 'ultra' ? 96 : 72;
    const geo = new THREE.PlaneGeometry(420, 420, segs, segs);
    geo.rotateX(-Math.PI / 2);

    matAguaOceano = new THREE.MeshPhysicalMaterial({
      color: 0x1678a8,
      emissive: 0x062036,
      emissiveIntensity: 0.25,
      roughness: 0.14,
      metalness: 0.08,
      clearcoat: 0.92,
      clearcoatRoughness: 0.08,
      normalMap: pbr.textures.waterNormal,
      normalScale: new THREE.Vector2(0.22, 0.22),
      transparent: true,
      opacity: 0.88,
    });

    meshOceano = new THREE.Mesh(geo, matAguaOceano);
    meshOceano.position.set((ancho - 1) * 0.5, 0.22, (alto - 1) * 0.5);
    meshOceano.receiveShadow = true;
    root.add(meshOceano);

    // Cachear vértices cercanos al continente para animar olas reales sin tocar todo el plano
    const pos = geo.attributes.position;
    const cx = meshOceano.position.x;
    const cz = meshOceano.position.z;
    for (let i = 0; i < pos.count; i++) {
      const wx = pos.getX(i) + cx;
      const wz = pos.getZ(i) + cz;
      if (wx >= -22 && wx <= ancho + 22 && wz >= -22 && wz <= alto + 22) {
        oceanoInnerIdx.push(i);
        oceanoBaseXZ.push(wx, wz);
      }
    }
  }

  function _construirBosquesYMontanas(mapa, biomas) {
    const dummy = new THREE.Object3D();
    const pines = [];
    const oaks = [];
    const mountains = [];
    const shoreRocks = [];

    for (let y = 0; y < alto; y++) {
      for (let x = 0; x < ancho; x++) {
        const t = mapa[y]?.[x];
        if (t === BOSQUE) {
          const r = _hash(x, y, 13);
          const b = biomas?.[y]?.[x] || '';
          if (b === 'selva' || b === 'bosque' || r > 0.52) oaks.push([x, y]);
          else pines.push([x, y]);
        } else if (t === MONTANA) {
          mountains.push([x, y]);
        } else if (t === ARENA) {
          const adjAgua = [[1,0],[-1,0],[0,1],[0,-1]].some(([dx, dy]) => mapa[y + dy]?.[x + dx] === AGUA);
          if (adjAgua && _hash(x, y, 91) < 0.28) shoreRocks.push([x, y]);
        }
      }
    }

    const totalTrees = pines.length + oaks.length;
    if (totalTrees > 0) {
      const geoTronco = new THREE.CylinderGeometry(0.065, 0.11, 0.48, 7);
      const matTronco = pbr.materials.bark;
      matTronco.userData.compartidoPBR = true;
      meshTroncos = new THREE.InstancedMesh(geoTronco, matTronco, totalTrees);
      meshTroncos.castShadow = calidadActual !== 'fluido';
      meshTroncos.receiveShadow = true;

      const matFoliage = pbr.materials.foliage;
      matFoliage.userData.compartidoPBR = true;

      let tIdx = 0;
      if (pines.length > 0) {
        const geoP1 = _esculpirRoca(new THREE.ConeGeometry(0.45, 0.78, 8), 2, 0.12, false);
        const geoP2 = _esculpirRoca(new THREE.ConeGeometry(0.32, 0.65, 8), 5, 0.12, false);
        meshPinos = new THREE.InstancedMesh(geoP1, matFoliage, pines.length);
        meshPinosTop = new THREE.InstancedMesh(geoP2, matFoliage, pines.length);
        meshPinos.castShadow = calidadActual !== 'fluido';
        meshPinos.receiveShadow = true;
        meshPinosTop.castShadow = calidadActual !== 'fluido';
        meshPinosTop.receiveShadow = true;
        const tonosPino = [0x2a7c42, 0x348f4c, 0x246b3a, 0x3f9852];
        for (let i = 0; i < pines.length; i++) {
          const [x, y] = pines[i];
          const r = _hash(x, y, 9), r2 = _hash(x, y, 17);
          const ox = x + (r2 - 0.5) * 0.28, oz = y + (r - 0.5) * 0.28;
          const sc = 0.85 + r * 0.38;
          const by = getHeight(ox, oz);

          dummy.position.set(ox, by + 0.20 * sc, oz);
          dummy.rotation.set(0, r * 6.28, 0);
          dummy.scale.set(sc, sc, sc);
          dummy.updateMatrix();
          meshTroncos.setMatrixAt(tIdx++, dummy.matrix);

          dummy.position.set(ox, by + 0.60 * sc, oz);
          dummy.scale.set(sc, sc * 1.08, sc);
          dummy.updateMatrix();
          meshPinos.setMatrixAt(i, dummy.matrix);

          dummy.position.set(ox, by + 1.02 * sc, oz);
          dummy.scale.set(sc * 0.92, sc, sc * 0.92);
          dummy.updateMatrix();
          meshPinosTop.setMatrixAt(i, dummy.matrix);

          const c1 = new THREE.Color(tonosPino[Math.floor(r2 * tonosPino.length) % tonosPino.length]);
          meshPinos.setColorAt(i, c1);
          meshPinosTop.setColorAt(i, c1.clone().offsetHSL(0.015, 0.04, 0.07));
        }
        meshPinos.instanceMatrix.needsUpdate = true;
        meshPinos.instanceColor.needsUpdate = true;
        meshPinosTop.instanceMatrix.needsUpdate = true;
        meshPinosTop.instanceColor.needsUpdate = true;
        root.add(meshPinos, meshPinosTop);
      }

      if (oaks.length > 0) {
        const geoRoble = _esculpirRoca(new THREE.IcosahedronGeometry(0.46, 1), 8, 0.19, false);
        meshRobles = new THREE.InstancedMesh(geoRoble, matFoliage, oaks.length);
        meshRobles.castShadow = calidadActual !== 'fluido';
        meshRobles.receiveShadow = true;
        const tonosRoble = [0x3ca646, 0x56be4a, 0x2f8e42, 0x76b848, 0x48ae58];
        for (let i = 0; i < oaks.length; i++) {
          const [x, y] = oaks[i];
          const r = _hash(x, y, 21), r2 = _hash(x, y, 33);
          const ox = x + (r2 - 0.5) * 0.28, oz = y + (r - 0.5) * 0.28;
          const sc = 0.88 + r * 0.42;
          const by = getHeight(ox, oz);

          dummy.position.set(ox, by + 0.22 * sc, oz);
          dummy.rotation.set(0, r2 * 6.28, 0);
          dummy.scale.set(sc * 1.15, sc * 1.05, sc * 1.15);
          dummy.updateMatrix();
          meshTroncos.setMatrixAt(tIdx++, dummy.matrix);

          dummy.position.set(ox, by + 0.68 * sc, oz);
          dummy.scale.set(sc * 1.12, sc * 0.86, sc * 1.06);
          dummy.updateMatrix();
          meshRobles.setMatrixAt(i, dummy.matrix);

          meshRobles.setColorAt(i, new THREE.Color(tonosRoble[Math.floor(r * tonosRoble.length) % tonosRoble.length]));
        }
        meshRobles.instanceMatrix.needsUpdate = true;
        meshRobles.instanceColor.needsUpdate = true;
        root.add(meshRobles);
      }
      meshTroncos.instanceMatrix.needsUpdate = true;
      root.add(meshTroncos);
    }

    if (mountains.length > 0) {
      const geoBase = _esculpirRoca(new THREE.DodecahedronGeometry(0.76, 1), 11, 0.22, false);
      const geoPico = _esculpirRoca(new THREE.ConeGeometry(0.95, 1.05, 10, 2), 19, 0.22, true);
      const geoNieve = _esculpirRoca(new THREE.ConeGeometry(0.42, 0.46, 9), 27, 0.16, true);
      const matRoca = pbr.materials.mountainRock;
      const matNieve = pbr.materials.snow;
      matRoca.userData.compartidoPBR = true;
      matNieve.userData.compartidoPBR = true;

      meshMontanasBase = new THREE.InstancedMesh(geoBase, matRoca, mountains.length * 2);
      meshMontanasPicos = new THREE.InstancedMesh(geoPico, matRoca, mountains.length);
      meshMontanasNieve = new THREE.InstancedMesh(geoNieve, matNieve, mountains.length);
      meshMontanasBase.castShadow = calidadActual !== 'fluido';
      meshMontanasBase.receiveShadow = true;
      meshMontanasPicos.castShadow = calidadActual !== 'fluido';
      meshMontanasPicos.receiveShadow = true;
      meshMontanasNieve.castShadow = calidadActual !== 'fluido';
      meshMontanasNieve.receiveShadow = true;

      let pIdx = 0, bIdx = 0, nIdx = 0;
      for (const [x, y] of mountains) {
        let vecM = 0;
        for (const [dx, dy] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[-1,-1],[1,-1],[-1,1]]) {
          if (mapa[y + dy]?.[x + dx] === MONTANA) vecM++;
        }
        const r = _hash(x, y, 23), r2 = _hash(x, y, 31), r3 = _hash(x, y, 47);
        const esVolcan = biomas?.[y]?.[x] === 'volcan';
        const altPico = 1.25 + vecM * 0.28 + r * 1.35;
        const baseY = getHeight(x, y) - 0.35;
        const ox = x + (r2 - 0.5) * 0.26, oz = y + (r3 - 0.5) * 0.26;

        for (let k = 0; k < 2; k++) {
          const ang = r * 6.28 + k * 2.8;
          dummy.position.set(x + Math.cos(ang) * 0.36, baseY + 0.38 + k * 0.16, y + Math.sin(ang) * 0.36);
          dummy.rotation.set(r2 * 0.35, ang, r3 * 0.35);
          dummy.scale.set(0.88 + r * 0.42, 0.58 + altPico * 0.30, 0.88 + r2 * 0.42);
          dummy.updateMatrix();
          meshMontanasBase.setMatrixAt(bIdx, dummy.matrix);
          meshMontanasBase.setColorAt(bIdx, new THREE.Color(esVolcan ? 0x524248 : (k === 0 ? 0x767f8e : 0x868f9e)));
          bIdx++;
        }

        dummy.position.set(ox, baseY + altPico * 0.50, oz);
        dummy.rotation.set(0, r2 * 6.28, 0);
        dummy.scale.set(1.0 + r * 0.42, altPico, 0.96 + r3 * 0.42);
        dummy.updateMatrix();
        meshMontanasPicos.setMatrixAt(pIdx, dummy.matrix);
        meshMontanasPicos.setColorAt(pIdx, new THREE.Color(esVolcan ? 0x5c484e : (vecM >= 5 ? 0x8e98a8 : 0x7b8594)));
        pIdx++;

        if (altPico > 1.95 || esVolcan) {
          dummy.position.set(ox, baseY + altPico * 0.86, oz);
          dummy.rotation.set(0, r2 * 6.28, 0);
          dummy.scale.set(0.95 + r * 0.30, altPico * 0.42, 0.92 + r3 * 0.30);
          dummy.updateMatrix();
          meshMontanasNieve.setMatrixAt(nIdx, dummy.matrix);
          meshMontanasNieve.setColorAt(nIdx, new THREE.Color(esVolcan ? 0xff5a22 : 0xf4f8ff));
          nIdx++;
        }
      }
      meshMontanasBase.count = bIdx;
      meshMontanasPicos.count = pIdx;
      meshMontanasNieve.count = nIdx;
      meshMontanasBase.instanceMatrix.needsUpdate = true;
      meshMontanasBase.instanceColor.needsUpdate = true;
      meshMontanasPicos.instanceMatrix.needsUpdate = true;
      meshMontanasPicos.instanceColor.needsUpdate = true;
      meshMontanasNieve.instanceMatrix.needsUpdate = true;
      meshMontanasNieve.instanceColor.needsUpdate = true;
      root.add(meshMontanasBase, meshMontanasPicos, meshMontanasNieve);
    }

    if (shoreRocks.length > 0) {
      const geoRoca = _esculpirRoca(new THREE.DodecahedronGeometry(0.28, 0), 37, 0.25, false);
      const matR = pbr.materials.mountainRock;
      matR.userData.compartidoPBR = true;
      meshRocasCosta = new THREE.InstancedMesh(geoRoca, matR, shoreRocks.length);
      meshRocasCosta.castShadow = calidadActual !== 'fluido';
      meshRocasCosta.receiveShadow = true;
      for (let i = 0; i < shoreRocks.length; i++) {
        const [x, y] = shoreRocks[i];
        const r = _hash(x, y, 63);
        const ox = x + (r - 0.5) * 0.55;
        const oz = y + (_hash(x, y, 71) - 0.5) * 0.55;
        dummy.position.set(ox, getHeight(ox, oz) + 0.05, oz);
        dummy.rotation.set(r * 2, r * 5, 0);
        dummy.scale.set(0.75 + r * 0.9, 0.45 + r * 0.45, 0.75 + r * 0.8);
        dummy.updateMatrix();
        meshRocasCosta.setMatrixAt(i, dummy.matrix);
        meshRocasCosta.setColorAt(i, new THREE.Color(0x8b929c));
      }
      meshRocasCosta.instanceMatrix.needsUpdate = true;
      meshRocasCosta.instanceColor.needsUpdate = true;
      root.add(meshRocasCosta);
    }
  }

  function _construirRios(rios, mapa) {
    if (!rios || !rios.length) return;
    matRio = new THREE.MeshPhysicalMaterial({
      color: 0x38c2ee,
      emissive: 0x0b4868,
      emissiveIntensity: 0.25,
      roughness: 0.14,
      metalness: 0.05,
      clearcoat: 0.88,
      normalMap: pbr.textures.riverNormal,
      normalScale: new THREE.Vector2(0.35, 0.35),
      transparent: true,
      opacity: 0.86,
      side: THREE.DoubleSide,
    });
    for (const rio of rios) {
      if (!rio || rio.length < 2) continue;
      const limpios = [rio[0]];
      for (let i = 1; i < rio.length; i++) {
        const prev = limpios[limpios.length - 1];
        if (Math.hypot(rio[i][0] - prev[0], rio[i][1] - prev[1]) >= 0.85) limpios.push(rio[i]);
      }
      if (limpios.length < 2) continue;
      const rawPts = limpios.map(([rx, ry]) => new THREE.Vector3(rx, getHeight(rx, ry) + 0.04, ry));
      const curve = new THREE.CatmullRomCurve3(rawPts, false, 'centripetal', 0.4);
      const pts = curve.getPoints(Math.max(24, rawPts.length * 4));
      const geo = _crearCintaConformada(pts, 0.24, getHeight, 0.045);
      const mesh = new THREE.Mesh(geo, matRio);
      mesh.receiveShadow = true;
      riosGroup.add(mesh);
    }
  }

  function _construirCaminosYPlazas(snap, mapa) {
    const addTiles = (coords, mat, targetGroup, size, offY) => {
      if (!coords || !coords.length) return;
      const validos = coords.filter(([x, y]) => mapa[y] && mapa[y][x] !== AGUA);
      if (!validos.length) return;
      const geoTile = new THREE.PlaneGeometry(size, size, 1, 1);
      geoTile.rotateX(-Math.PI / 2);
      const mesh = new THREE.InstancedMesh(geoTile, mat, validos.length);
      mesh.receiveShadow = true;
      const dummy = new THREE.Object3D();
      const up = new THREE.Vector3(0, 1, 0);
      const q = new THREE.Quaternion();
      for (let i = 0; i < validos.length; i++) {
        const [x, y] = validos[i];
        const n = getNormal(x, y);
        q.setFromUnitVectors(up, n);
        dummy.position.set(x, getHeight(x, y) + offY, y);
        dummy.quaternion.copy(q);
        dummy.scale.set(1, 1, 1);
        dummy.updateMatrix();
        mesh.setMatrixAt(i, dummy.matrix);
      }
      mesh.instanceMatrix.needsUpdate = true;
      targetGroup.add(mesh);
    };

    const matDirt = new THREE.MeshStandardMaterial({
      color: 0xe6cfa0, map: pbr.textures.dirtRoad, roughness: 0.95,
      transparent: true, opacity: 0.48, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -1,
    });
    const matCobble = new THREE.MeshStandardMaterial({
      color: 0xdfd4bc, map: pbr.textures.cobbleRoad, roughness: 0.88,
      transparent: true, opacity: 0.40, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -2,
    });
    const matPlaza = new THREE.MeshStandardMaterial({
      color: 0xf2e4be, map: pbr.textures.stoneBrick, roughness: 0.80,
      transparent: true, opacity: 0.72, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -3,
    });

    addTiles(snap?.caminos || [], matDirt, caminosGroup, 0.56, 0.025);
    addTiles(snap?.calles || [], matCobble, caminosGroup, 0.62, 0.032);
    const ciudades = ((snap?.lugares) || []).filter(l => l.ciudad && !l.caida).map(l => [l.x, l.y]);
    addTiles(ciudades, matPlaza, plazasGroup, 1.75, 0.042);
  }

  function construir(mapa, elevacion, biomas, rios, snap, calidad = 'alto') {
    if (!mapa || !mapa.length) return;
    calidadActual = calidad || 'alto';
    alto = mapa.length;
    ancho = mapa[0].length;
    _limpiar();
    _construirHeightfield(mapa, elevacion);

    // Malla continua de alta resolución
    const mult = calidadActual === 'fluido' ? 2 : 3;
    const geo = new THREE.PlaneGeometry(ancho - 1, alto - 1, (ancho - 1) * mult, (alto - 1) * mult);
    geo.rotateX(-Math.PI / 2);
    const pos = geo.attributes.position;
    const halfW = (ancho - 1) * 0.5;
    const halfH = (alto - 1) * 0.5;
    for (let i = 0; i < pos.count; i++) {
      const wx = pos.getX(i) + halfW;
      const wz = pos.getZ(i) + halfH;
      pos.setY(i, getHeight(wx, wz));
    }
    geo.computeVertexNormals();

    texSplat = _construirSplatTexture(mapa, biomas);
    const matTerreno = new THREE.MeshStandardMaterial({
      map: texSplat,
      bumpMap: pbr.textures.terrainBump,
      bumpScale: 0.055,
      roughnessMap: pbr.textures.terrainRough,
      roughness: 0.90,
      metalness: 0.02,
    });
    meshTerreno = new THREE.Mesh(geo, matTerreno);
    meshTerreno.position.set(halfW, 0, halfH);
    meshTerreno.receiveShadow = true;
    root.add(meshTerreno);

    _construirOceano();
    _construirBosquesYMontanas(mapa, biomas);
    _construirRios(rios, mapa);
    _construirCaminosYPlazas(snap, mapa);
  }

  function actualizar(dt, t, clima = 'despejado') {
    // 1) Scroll de olas normales y corriente de ríos
    if (pbr.textures.waterNormal) {
      pbr.textures.waterNormal.offset.x = (t * 0.028) % 1;
      pbr.textures.waterNormal.offset.y = (t * 0.019) % 1;
    }
    if (pbr.textures.riverNormal) {
      pbr.textures.riverNormal.offset.y = (-t * 0.34) % 1;
    }
    // 2) Olas físicas Gerstner reales sobre el océano alrededor del continente
    if (meshOceano && oceanoInnerIdx.length > 0 && calidadActual !== 'fluido') {
      const pos = meshOceano.geometry.attributes.position;
      for (let k = 0; k < oceanoInnerIdx.length; k++) {
        const idx = oceanoInnerIdx[k];
        const wx = oceanoBaseXZ[k * 2];
        const wz = oceanoBaseXZ[k * 2 + 1];
        pos.setY(idx, getWaveHeight(wx, wz, t, clima));
      }
      pos.needsUpdate = true;
      meshOceano.geometry.computeVertexNormals();
    }
    // 3) Balanceo dinámico de bosques por viento global
    const w = getWind(ancho * 0.5, alto * 0.5, t, clima);
    const targetX = w.wx * 0.028;
    const targetZ = w.wz * 0.028;
    windSwayX += (targetX - windSwayX) * Math.min(1, dt * 3.5);
    windSwayZ += (targetZ - windSwayZ) * Math.min(1, dt * 3.5);
    if (meshPinos) { meshPinos.position.set(windSwayX * 0.65, 0, windSwayZ * 0.65); }
    if (meshPinosTop) { meshPinosTop.position.set(windSwayX * 1.2, 0, windSwayZ * 1.2); }
    if (meshRobles) { meshRobles.position.set(windSwayX * 0.9, 0, windSwayZ * 0.9); }
  }

  function aplicarEstacion(estacion, hemiLight) {
    const pal = {
      primavera: { tree: 0xffffff, hemi: 0xfff8ec, ground: 0x56b058, terrain: 0xffffff },
      verano:    { tree: 0xf6ffea, hemi: 0xfff2cc, ground: 0x4aa648, terrain: 0xfffbe8 },
      otono:     { tree: 0xf2ae64, hemi: 0xffd5a2, ground: 0x9c7242, terrain: 0xf5e2cc },
      invierno:  { tree: 0xcbe6ff, hemi: 0xdcf0ff, ground: 0x9ab4cf, terrain: 0xddeeff },
    }[estacion] || { tree: 0xffffff, hemi: 0xfff8ec, ground: 0x56b058, terrain: 0xffffff };

    if (pbr.materials.foliage) pbr.materials.foliage.color.setHex(pal.tree);
    if (meshTerreno?.material) meshTerreno.material.color.setHex(pal.terrain);
    if (hemiLight) {
      hemiLight.color.setHex(pal.hemi);
      hemiLight.groundColor.setHex(pal.ground);
    }
  }

  function getArbolesMeshes() {
    return [meshPinos, meshPinosTop, meshRobles].filter(Boolean);
  }

  function dispose() {
    _limpiar();
    scene.remove(root);
  }

  return {
    construir,
    getHeight,
    getNormal,
    actualizar,
    aplicarEstacion,
    getArbolesMeshes,
    dispose,
  };
}
