/**
 * Modelados Arquitectónicos 3D PBR Optimizados — Mundo Ranuk v6.5.
 * - Caché global de geometrías compartidas (~45 buffers GPU en vez de ~3,500)
 * - Sombras selectivas (solo muros, techos, torres y cúpulas)
 * - Zócalos profundos (-0.18 abajo) para que ninguna obra flote en laderas ni muestre agua
 * - Arquetipos futuristas, arcanos y compositor procedural DNA para inventos futuros de la IA
 */
import * as THREE from '../three.module.min.js';

const PALETA_MUROS = [0xf2e6d0, 0xe8d4b0, 0xd4c2a2, 0xc4b89a, 0xa89a84, 0x929aa8];
const PALETA_TECHOS = [0xd95432, 0xbe4226, 0x466282, 0x6f589e, 0x2a80b8, 0x3f7d46, 0xc9962c];

const _GEO_CACHE = new Map();
function _geo(key, fn) {
  let g = _GEO_CACHE.get(key);
  if (!g) { g = fn(); _GEO_CACHE.set(key, g); }
  return g;
}

function _box(w, h, d) {
  return _geo(`b:${w}:${h}:${d}`, () => new THREE.BoxGeometry(w, h, d));
}
function _cyl(rt, rb, h, s = 8) {
  return _geo(`c:${rt}:${rb}:${h}:${s}`, () => new THREE.CylinderGeometry(rt, rb, h, s));
}
function _cone(r, h, s = 8) {
  return _geo(`co:${r}:${h}:${s}`, () => new THREE.ConeGeometry(r, h, s));
}
function _torus(r, t, rs = 6, ts = 16) {
  return _geo(`to:${r}:${t}:${rs}:${ts}`, () => new THREE.TorusGeometry(r, t, rs, ts));
}
function _octa(r) {
  return _geo(`oc:${r}`, () => new THREE.OctahedronGeometry(r, 0));
}
function _ico(r) {
  return _geo(`ic:${r}`, () => new THREE.IcosahedronGeometry(r, 0));
}
function _dome(r, h, s = 12) {
  return _geo(`dm:${r}:${h}:${s}`, () => {
    const pts = [];
    for (let i = 0; i <= 7; i++) {
      const ang = (i / 7) * (Math.PI / 2);
      pts.push(new THREE.Vector2(Math.max(0.01, Math.cos(ang) * r), Math.sin(ang) * h));
    }
    return new THREE.LatheGeometry(pts, s);
  });
}

function _mesh(geo, mat, x = 0, y = 0, z = 0, cast = true, recv = true) {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = cast;
  m.receiveShadow = recv;
  return m;
}

function _ventana(matWin, w, h, x, y, z, ry = 0) {
  const m = new THREE.Mesh(_box(w, h, 0.03), matWin);
  m.position.set(x, y, z); m.rotation.y = ry;
  m.castShadow = false; m.receiveShadow = false;
  return m;
}

function _banner(grp, col, x, y, z, pbr) {
  grp.add(_mesh(_cyl(0.016, 0.02, 0.72, 5), pbr.materials.darkIron, x, y - 0.14, z, false, false));
  const tela = _mesh(
    _geo('pl:banner', () => new THREE.PlaneGeometry(0.24, 0.30, 2, 1)),
    pbr.obtenerMaterialTintado('timberPlaster', col, { roughness: 0.8, side: THREE.DoubleSide }),
    x + 0.12, y + 0.02, z, false, false
  );
  grp.add(tela);
  grp.userData.bandera = tela;
}

function _chimenea(grp, x, y, z, h, pbr) {
  grp.add(_mesh(_box(0.13, h, 0.13), pbr.materials.stoneBrick, x, y, z, false, false));
  grp.add(_mesh(_box(0.17, 0.05, 0.17), pbr.materials.darkIron, x, y + h * 0.5 + 0.02, z, false, false));
  grp.userData.chimeneaPos = new THREE.Vector3(x, y + h * 0.5 + 0.08, z);
}

/** Compositor procedural DNA para cualquier edificio futuro inventado por IA. */
function _componerEdificioEmergente(grp, clave, nivel, colHeral, colMuro, colTecho, r0, r1, pbr) {
  const matPiedra = pbr.obtenerMaterialTintado('stoneBrick', 0xcfd2dc);
  const matMuro = pbr.obtenerMaterialTintado('timberPlaster', colMuro);
  const matAccent = pbr.obtenerMaterialTintado('crystal', colHeral, { emissive: colHeral, emissiveIntensity: 0.5 });
  const matTecho = pbr.obtenerMaterialTintado('roofSlate', colTecho);
  const matOro = pbr.materials.roofGold;

  // Base profunda anti-flotación
  grp.add(_mesh(_box(0.96, 0.34, 0.96), matPiedra, 0, -0.02, 0, true, true));

  const forma = Math.floor(r0 * 3);
  if (forma === 0) {
    grp.add(_mesh(_cyl(0.32, 0.42, 0.72 + nivel * 0.12, 8), matMuro, 0, 0.46, 0, true, true));
    grp.add(_mesh(_dome(0.36, 0.34, 12), matTecho, 0, 0.80 + nivel * 0.06, 0, true, true));
  } else if (forma === 1) {
    grp.add(_mesh(_box(0.68, 0.64 + nivel * 0.10, 0.68), matPiedra, 0, 0.42, 0, true, true));
    const sp = _mesh(_cone(0.52, 0.48, 4), matTecho, 0, 0.96 + nivel * 0.06, 0, true, true);
    sp.rotation.y = Math.PI / 4;
    grp.add(sp);
  } else {
    grp.add(_mesh(_cyl(0.38, 0.44, 0.48, 6), matPiedra, 0, 0.36, 0, true, true));
    grp.add(_mesh(_cyl(0.24, 0.32, 0.56 + nivel * 0.10, 6), matMuro, 0, 0.78, 0, true, true));
  }

  // Elemento energético/distintivo animado según hash
  if (r1 > 0.45) {
    const cr = _mesh(_octa(0.18), matAccent, 0, 1.38 + nivel * 0.06, 0, false, false);
    grp.add(cr);
    grp.userData.cristal = cr;
  } else {
    const ring = _mesh(_torus(0.38, 0.032, 6, 16), matOro, 0, 0.95, 0, false, false);
    ring.rotation.x = Math.PI / 2;
    grp.add(ring);
    grp.userData.anillo = ring;
  }
  grp.add(_ventana(pbr.materials.glowWindow, 0.12, 0.18, 0, 0.48, 0.36));
}

export function crearEdificioPBR(e, saber, pbr, colorHeraldicoFn, hashFn, hashIntFn) {
  const grp = new THREE.Group();
  const nombre = (e.t || 'choza').toLowerCase();
  const estilo = (e.s || '').toLowerCase();
  const clave = `${estilo} ${nombre}`.trim();
  const nivel = Math.max(1, Math.min(4, Number(e.lv) || 1));

  grp.userData = { tipo: 'edificio', data: e, tipoEdificio: e.t, estiloEdificio: estilo, nivel };

  const r0 = hashFn(e.x, e.y, 0);
  const r1 = hashFn(e.x, e.y, 1);
  const colHeral = colorHeraldicoFn(nombre);
  const colMuro = PALETA_MUROS[hashIntFn(e.x, e.y, 10) % PALETA_MUROS.length];
  const colTecho = PALETA_TECHOS[hashIntFn(e.x, e.y, 11) % PALETA_TECHOS.length];

  const matPiedra = pbr.obtenerMaterialTintado('stoneBrick', 0xd8d2c6);
  const matMuro = pbr.obtenerMaterialTintado('timberPlaster', colMuro);
  const matTecho = pbr.obtenerMaterialTintado('roofTerracotta', colTecho);
  const matPizarra = pbr.obtenerMaterialTintado('roofSlate', colTecho === 0xd95432 ? 0x455870 : colTecho);
  const matMadera = pbr.materials.woodPlanks;
  const matOro = pbr.materials.roofGold;
  const matMarmol = pbr.materials.marble;
  const matHierro = pbr.materials.darkIron;
  const matWin = pbr.materials.glowWindow;

  // 0. RUINA
  if (nombre === 'ruina') {
    grp.add(_mesh(_box(0.84, 0.24, 0.84), pbr.obtenerMaterialTintado('mountainRock', 0x6f737a), 0, -0.02, 0, false, true));
    grp.add(_mesh(_cyl(0.11, 0.14, 0.42, 6), matPiedra, -0.22, 0.28, -0.18, true, true));
    grp.add(_mesh(_box(0.28, 0.22, 0.26), matPiedra, 0.20, 0.18, 0.16, true, true));
  }
  // 1. FUTURO: REACTOR / GENERADOR / RESONADOR / CONDENSADOR
  else if (/reactor|generador|resonador|condensador|energia|energía|planta/.test(clave)) {
    grp.add(_mesh(_cyl(0.46, 0.54, 0.34, 8), matHierro, 0, -0.02, 0, true, true));
    const core = _mesh(_octa(0.28), pbr.obtenerMaterialTintado('crystal', colHeral, { emissive: colHeral, emissiveIntensity: 0.9 }), 0, 0.82, 0, false, false);
    const ring = _mesh(_torus(0.44, 0.045, 6, 18), matOro, 0, 0.82, 0, false, false);
    ring.rotation.x = Math.PI / 3;
    grp.add(core, ring);
    for (const [px, pz] of [[-0.36, -0.36], [0.36, -0.36], [-0.36, 0.36], [0.36, 0.36]]) {
      grp.add(_mesh(_cyl(0.055, 0.075, 0.96, 6), matHierro, px, 0.58, pz, true, true));
    }
    grp.userData.cristal = core; grp.userData.anillo = ring;
  }
  // 2. FUTURO: BIODOMO / INVERNADERO / JARDÍN
  else if (/biodomo|invernadero|jardin|jardín|arboleda|vivero/.test(clave)) {
    grp.add(_mesh(_cyl(0.46, 0.52, 0.30, 10), matMarmol, 0, -0.02, 0, true, true));
    grp.add(_mesh(_ico(0.24), pbr.obtenerMaterialTintado('foliage', 0x48be5a), -0.08, 0.38, 0.04, false, true));
    grp.add(_mesh(_ico(0.18), pbr.obtenerMaterialTintado('foliage', 0x62d668), 0.14, 0.32, -0.06, false, true));
    const domo = _mesh(_dome(0.44, 0.56, 12), pbr.obtenerMaterialTintado('crystal', 0xb8f0ff, { transparent: true, opacity: 0.42 }), 0, 0.14, 0, false, false);
    grp.add(domo);
  }
  // 3. FUTURO: PUERTO AÉREO / DIRIGIBLE / HANGAR / AERÓDROMO
  else if (/puerto.?aereo|dirigible|aerodromo|aeródromo|hangar|plataforma/.test(clave)) {
    grp.add(_mesh(_box(0.98, 0.34, 0.92), matPiedra, 0, -0.02, 0, true, true));
    grp.add(_mesh(_cyl(0.10, 0.16, 1.18, 8), matHierro, -0.28, 0.68, -0.22, true, true));
    const blimp = _mesh(_dome(0.20, 0.48, 10), pbr.materials.balloon, 0.16, 1.18, 0.12, false, false);
    blimp.rotation.z = Math.PI / 2;
    grp.add(blimp);
    grp.userData.cristal = blimp;
  }
  // 4. FUTURO: NEXO CUÁNTICO / PORTAL ESTELAR / GRIETA
  else if (/nexo|cuantico|cuántico|portal|estelar|grieta|observatorio.?cosmos/.test(clave)) {
    grp.add(_mesh(_cyl(0.44, 0.52, 0.34, 8), matPiedra, 0, -0.02, 0, true, true));
    const r1m = _mesh(_torus(0.44, 0.04, 6, 20), matOro, 0, 0.88, 0, false, false);
    const r2m = _mesh(_torus(0.32, 0.032, 6, 18), pbr.obtenerMaterialTintado('crystal', colHeral, { emissive: colHeral, emissiveIntensity: 0.8 }), 0, 0.88, 0, false, false);
    r2m.rotation.y = Math.PI / 2;
    const core = _mesh(_octa(0.18), pbr.materials.glowWindow, 0, 0.88, 0, false, false);
    grp.add(r1m, r2m, core);
    grp.userData.anillo = r1m; grp.userData.cristal = core;
  }
  // 5. COLISEO / TEATRO / ANFITEATRO / CIRCO
  else if (/coliseo|teatro|anfiteatro|arena|circo|agora|ágora/.test(clave)) {
    grp.add(_mesh(_cyl(0.50, 0.54, 0.30, 12), matPiedra, 0, -0.02, 0, true, true));
    grp.add(_mesh(_torus(0.40, 0.12, 6, 12), /circo/.test(clave) ? matTecho : matPiedra, 0, 0.28, 0, true, true));
    if (/circo/.test(clave)) {
      grp.add(_mesh(_cone(0.52, 0.62, 10), matTecho, 0, 0.62, 0, true, true));
    }
  }
  // 6. CASTILLO / FORTALEZA / CIUDADELA / MURALLA
  else if (/castillo|fortaleza|ciudadela|fuerte|alcazar|alcázar|palacio|bastion|bastión/.test(clave)) {
    grp.add(_mesh(_box(1.06, 0.36, 1.06), matPiedra, 0, -0.02, 0, true, true));
    grp.add(_mesh(_box(0.76, 0.86, 0.76), matPiedra, 0, 0.56, 0, true, true));
    const cap = _mesh(_cone(0.56, 0.52, 4), matPizarra, 0, 1.24, 0, true, true);
    cap.rotation.y = Math.PI / 4; grp.add(cap);
    grp.add(_mesh(_box(0.24, 0.34, 0.06), matMadera, 0, 0.34, 0.39, false, false));
    grp.add(_ventana(matWin, 0.10, 0.14, -0.18, 0.68, 0.39));
    grp.add(_ventana(matWin, 0.10, 0.14, 0.18, 0.68, 0.39));
    for (const [tx, tz] of [[-0.42, -0.42], [0.42, -0.42], [-0.42, 0.42], [0.42, 0.42]]) {
      grp.add(_mesh(_cyl(0.16, 0.19, 1.06, 8), matPiedra, tx, 0.56, tz, true, true));
      grp.add(_mesh(_cone(0.22, 0.40, 8), matTecho, tx, 1.26, tz, true, true));
    }
    _banner(grp, colHeral, 0, 1.72, 0, pbr);
  }
  // 7. TEMPLO / SANTUARIO / CATEDRAL
  else if (/templo|santuario|catedral|basilica|basílica|capilla|ermita/.test(clave)) {
    grp.add(_mesh(_box(1.04, 0.34, 1.04), matMarmol, 0, -0.02, 0, true, true));
    grp.add(_mesh(_box(0.72, 0.58, 0.72), matMarmol, 0, 0.46, 0, true, true));
    grp.add(_mesh(_cyl(0.32, 0.35, 0.26, 10), matMarmol, 0, 0.86, 0, true, true));
    grp.add(_mesh(_dome(0.34, 0.42, 12), matOro, 0, 0.96, 0, true, true));
    grp.add(_mesh(_octa(0.09), matOro, 0, 1.48, 0, false, false));
    for (const [cx, cz] of [[-0.38, -0.38], [0.38, -0.38], [-0.38, 0.38], [0.38, 0.38]]) {
      grp.add(_mesh(_cyl(0.06, 0.075, 0.62, 8), matMarmol, cx, 0.48, cz, false, true));
    }
    grp.add(_ventana(matWin, 0.14, 0.26, 0, 0.44, 0.37));
  }
  // 8. TORRE / FARO / OBSERVATORIO / RELOJ
  else if (/torre|faro|observatorio|planetario|reloj|campanario|atalaya/.test(clave)) {
    const esObs = /observatorio|planetario/.test(clave);
    grp.add(_mesh(_cyl(0.42, 0.52, 0.36, 9), matPiedra, 0, -0.02, 0, true, true));
    grp.add(_mesh(_cyl(0.28, 0.36, 1.35, 9), esObs ? matMarmol : matPiedra, 0, 0.84, 0, true, true));
    grp.add(_mesh(_cyl(0.35, 0.31, 0.12, 9), matMadera, 0, 1.50, 0, false, true));
    if (esObs) {
      grp.add(_mesh(_dome(0.31, 0.30, 12), matPizarra, 0, 1.55, 0, true, true));
      const tubo = _mesh(_cyl(0.055, 0.065, 0.46, 6), matOro, 0.18, 1.82, 0.08, false, false);
      tubo.rotation.z = -0.68; grp.add(tubo);
    } else {
      grp.add(_mesh(_cone(0.38, 0.52, 9), matTecho, 0, 1.80, 0, true, true));
      grp.add(_mesh(_cyl(0.14, 0.14, 0.18, 8), matWin, 0, 1.54, 0, false, false));
    }
    grp.add(_ventana(matWin, 0.09, 0.16, 0, 0.72, 0.32));
    grp.add(_ventana(matWin, 0.09, 0.16, 0, 1.18, 0.29));
  }
  // 9. GRANJA / MOLINO
  else if (/granja|molino|huerto|granero/.test(clave)) {
    grp.add(_mesh(_box(0.98, 0.32, 0.92), matPiedra, 0, -0.02, 0, true, true));
    grp.add(_mesh(_box(0.64, 0.56, 0.52), matMuro, -0.16, 0.38, 0, true, true));
    const techo = _mesh(_cone(0.52, 0.40, 4), matTecho, -0.16, 0.85, 0, true, true);
    techo.rotation.y = Math.PI / 4; grp.add(techo);
    grp.add(_mesh(_cyl(0.17, 0.24, 1.12, 8), matMuro, 0.32, 0.62, 0, true, true));
    grp.add(_mesh(_dome(0.19, 0.18, 8), pbr.materials.thatch, 0.32, 1.16, 0, false, true));
    const aspas = new THREE.Group();
    aspas.position.set(0.32, 1.04, 0.24);
    for (let i = 0; i < 4; i++) {
      const pala = new THREE.Group(); pala.rotation.z = (i * Math.PI) / 2;
      pala.add(_mesh(_box(0.035, 0.48, 0.025), matMadera, 0, 0.24, 0, false, false));
      pala.add(_mesh(_box(0.11, 0.34, 0.012), pbr.obtenerMaterialTintado('timberPlaster', 0xfff4dc), 0.06, 0.28, 0.01, false, false));
      aspas.add(pala);
    }
    grp.add(aspas);
    grp.add(_ventana(matWin, 0.12, 0.12, -0.16, 0.42, 0.27));
    _chimenea(grp, -0.32, 0.78, -0.14, 0.34, pbr);
    grp.userData.aspasMolino = aspas;
  }
  // 10. TALLER / FORJA / HERRERÍA / MINA
  else if (/taller|forja|herrer|fundicion|fundición|fragua|mina/.test(clave)) {
    grp.add(_mesh(_box(0.94, 0.34, 0.90), matPiedra, 0, -0.02, 0, true, true));
    grp.add(_mesh(_box(0.76, 0.62, 0.68), matPiedra, 0, 0.42, 0, true, true));
    const techo = _mesh(_cone(0.62, 0.42, 4), matPizarra, 0, 0.92, 0, true, true);
    techo.rotation.y = Math.PI / 4; grp.add(techo);
    grp.add(_mesh(_box(0.30, 0.28, 0.12), pbr.materials.forgeGlow, 0, 0.28, 0.36, false, false));
    grp.add(_mesh(_box(0.18, 0.13, 0.11), matHierro, 0.36, 0.16, 0.30, false, false));
    const rueda = _mesh(_torus(0.24, 0.045, 6, 12), matMadera, 0.46, 0.30, -0.06, false, false);
    rueda.rotation.y = Math.PI / 2; grp.add(rueda);
    _chimenea(grp, -0.26, 0.92, -0.16, 0.48, pbr);
    _banner(grp, colHeral, 0.38, 0.96, 0.28, pbr);
    grp.userData.ruedaAgua = rueda;
  }
  // 11. PIRÁMIDE / ZIGURAT
  else if (/piramide|pirámide|zigurat|ziggurat|altar|pila/.test(clave)) {
    for (let i = 0; i < 4; i++) {
      const sz = 1.02 - i * 0.22;
      grp.add(_mesh(_box(sz, i === 0 ? 0.36 : 0.24, sz), matPiedra, 0, i === 0 ? -0.02 : (0.10 + i * 0.23), 0, true, true));
    }
    const apex = _mesh(_cone(0.24, 0.34, 4), matOro, 0, 1.12, 0, true, true);
    apex.rotation.y = Math.PI / 4; grp.add(apex);
  }
  // 12. CRISTAL / MONOLITO / ARCO / ORÁCULO
  else if (/cristal|gema|diamante|monolito|arco|oraculo|oráculo/.test(clave)) {
    grp.add(_mesh(_cyl(0.34, 0.48, 0.38, 8), matPiedra, 0, -0.01, 0, true, true));
    const matCris = pbr.obtenerMaterialTintado('crystal', colHeral, { emissive: colHeral, emissiveIntensity: 0.55 });
    const gema = _mesh(r0 > 0.5 ? _octa(0.34) : _ico(0.32), matCris, 0, 0.88, 0, false, false);
    const halo = _mesh(_torus(0.46, 0.032, 6, 18), matOro, 0, 0.88, 0, false, false);
    halo.rotation.x = Math.PI / 2;
    grp.add(gema, halo);
    grp.userData.cristal = gema; grp.userData.anillo = halo;
  }
  // 13. MERCADO / PUERTO / ASTILLERO / POSADA
  else if (/mercado|bazar|puerto|astillero|muelle|posada|taberna/.test(clave)) {
    grp.add(_mesh(_box(1.00, 0.32, 0.94), matMadera, 0, -0.02, 0, true, true));
    grp.add(_mesh(_box(0.66, 0.52, 0.56), matMuro, 0, 0.36, -0.08, true, true));
    const techo = _mesh(_cone(0.56, 0.38, 4), matTecho, 0, 0.80, -0.08, true, true);
    techo.rotation.y = Math.PI / 4; grp.add(techo);
    const toldo = _mesh(_box(0.76, 0.05, 0.34), pbr.obtenerMaterialTintado('roofTerracotta', colHeral), 0, 0.44, 0.34, false, false);
    toldo.rotation.x = 0.28; grp.add(toldo);
    grp.add(_ventana(matWin, 0.14, 0.14, -0.16, 0.36, 0.21));
    grp.add(_ventana(matWin, 0.14, 0.14, 0.16, 0.36, 0.21));
    _banner(grp, colHeral, 0.42, 0.85, 0.28, pbr);
  }
  // 14. BIBLIOTECA / ACADEMIA / UNIVERSIDAD
  else if (/biblioteca|academia|universidad|archivo|escuela/.test(clave)) {
    grp.add(_mesh(_box(1.0, 0.34, 0.94), matPiedra, 0, -0.02, 0, true, true));
    grp.add(_mesh(_box(0.80, 0.68, 0.72), matMarmol, 0, 0.48, 0, true, true));
    const fr = _mesh(_cone(0.64, 0.36, 4), matPizarra, 0, 1.00, 0, true, true);
    fr.rotation.y = Math.PI / 4; grp.add(fr);
    for (const cx of [-0.28, -0.09, 0.09, 0.28]) {
      grp.add(_mesh(_cyl(0.045, 0.055, 0.56, 6), matMarmol, cx, 0.44, 0.38, false, true));
    }
    grp.add(_ventana(matWin, 0.12, 0.22, -0.22, 0.54, 0.37));
    grp.add(_ventana(matWin, 0.12, 0.22, 0.22, 0.54, 0.37));
  }
  // 15. CHOZA / CASA / VIVIENDA
  else if (/choza|casa|vivienda|hogar|cabana|cabaña|aldea/.test(clave)) {
    grp.add(_mesh(_box(0.88, 0.32, 0.84), matPiedra, 0, -0.02, 0, true, true));
    const wallMat = nivel >= 3 ? matMuro : pbr.obtenerMaterialTintado('woodPlanks', colMuro);
    const roofMat = nivel >= 3 ? matTecho : (nombre === 'choza' ? pbr.materials.thatch : matTecho);
    const altMuro = 0.46 + (nivel - 1) * 0.10;
    grp.add(_mesh(_box(0.68, altMuro, 0.64), wallMat, 0, 0.12 + altMuro * 0.5, 0, true, true));
    const techo = _mesh(_cone(0.58, 0.44 + (nivel - 1) * 0.05, 4), roofMat, 0, 0.12 + altMuro + 0.20, 0, true, true);
    techo.rotation.y = Math.PI / 4; grp.add(techo);
    grp.add(_mesh(_box(0.16, 0.26, 0.04), matMadera, 0, 0.25, 0.33, false, false));
    grp.add(_ventana(matWin, 0.11, 0.11, -0.18, 0.36, 0.33));
    grp.add(_ventana(matWin, 0.11, 0.11, 0.18, 0.36, 0.33));
    _chimenea(grp, 0.22, 0.12 + altMuro + 0.18, -0.12, 0.34, pbr);
    if (nivel >= 4) grp.add(_mesh(_octa(0.08), matOro, 0, 0.12 + altMuro + 0.48, 0, false, false));
  }
  // 16. CUALQUIER INVENTO FUTURO DE LA IA → Compositor DNA 3D único
  else {
    _componerEdificioEmergente(grp, clave, nivel, colHeral, colMuro, colTecho, r0, r1, pbr);
  }

  const sc = 0.90 + (nivel - 1) * 0.11;
  grp.scale.set(sc, sc, sc);
  grp.userData.baseScale = { x: sc, y: sc, z: sc };

  // v7.0: envejecimiento, deterioro, pátinas y andamios de reconstrucción (usa materiales PBR cacheados)
  const cond = String(e.cond || 'impecable');
  const pat = String(e.pat || '');
  grp.userData.condicion = cond;
  grp.userData.patina = pat;
  if (cond === 'deteriorado') {
    grp.rotation.z = (r0 - 0.5) * 0.14;
    grp.rotation.x = (r1 - 0.5) * 0.08;
    const matDesg = pbr.obtenerMaterialTintado('mountainRock', 0x625d5a);
    grp.traverse((n) => {
      if (n.isMesh && !n.userData.esPatina && r0 > 0.25 && n.material !== matWin) n.material = matDesg;
    });
  } else if (cond === 'desgastado') {
    grp.rotation.z = (r0 - 0.5) * 0.06;
  }
  if (cond === 'en_obra' || pat === 'en_obra') {
    // Andamios de madera alrededor de ruinas en reconstrucción
    const matAnd = pbr.materials.woodPlanks;
    for (const [px, pz] of [[-0.44, -0.44], [0.44, -0.44], [-0.44, 0.44], [0.44, 0.44]]) {
      const poste = _mesh(_cyl(0.035, 0.035, 0.95, 5), matAnd, px, 0.46, pz, false, false);
      poste.userData.esPatina = true;
      grp.add(poste);
    }
    const barra = _mesh(_box(0.94, 0.06, 0.06), matAnd, 0, 0.68, 0.44, false, false);
    barra.userData.esPatina = true;
    grp.add(barra);
  }
  if (pat === 'musgoso' || pat === 'enredaderas') {
    const matMusgo = pbr.obtenerMaterialTintado('foliage', pat === 'musgoso' ? 0x3b8a42 : 0x2d6e35);
    const m1 = _mesh(_ico(0.18), matMusgo, 0.28, 0.18, 0.30, false, false);
    const m2 = _mesh(_ico(0.14), matMusgo, -0.26, 0.28, -0.26, false, false);
    m1.userData.esPatina = true; m2.userData.esPatina = true;
    grp.add(m1, m2);
  } else if (pat === 'cristalino' || pat === 'encantado') {
    const cHex = pat === 'cristalino' ? 0x7cf0ff : 0xc084ff;
    const matCr = pbr.obtenerMaterialTintado('crystal', cHex, { emissive: cHex, emissiveIntensity: 0.78 });
    const c1 = _mesh(_octa(0.14), matCr, 0.24, 0.72, 0.20, false, false);
    c1.userData.esPatina = true;
    grp.add(c1);
  } else if (pat === 'dorado' || pat === 'renacido') {
    const g1 = _mesh(_octa(0.11), pbr.materials.roofGold, 0, 0.95, 0, false, false);
    g1.userData.esPatina = true;
    grp.add(g1);
  } else if (pat === 'torcido') {
    grp.rotation.z += (r0 > 0.5 ? 0.16 : -0.16);
  } else if (pat === 'ceniciento') {
    const matCen = pbr.obtenerMaterialTintado('mountainRock', 0x554d4a);
    const cz = _mesh(_box(0.55, 0.08, 0.55), matCen, 0, 0.04, 0, false, false);
    cz.userData.esPatina = true;
    grp.add(cz);
  }

  grp.traverse((node) => {
    if (node !== grp) node.userData = Object.assign(node.userData || {}, { tipo: 'edificio', data: e });
  });
  return grp;
}

/**
 * Criaturas 3D PBR esculpidas y correctamente orientadas hacia +Z:
 * - Fénix: cuerpo aerodinámico, cresta dorada, alas articuladas de 2 segmentos y cola de 3 plumas ígneas
 * - Voladoras (pegaso, garza, dragón): alas de 2 segmentos + cola
 * - Acuáticas: aleta dorsal y cola articulada
 * - Terrestres: cuadrúpedo sólido + halo dorado si es bestia mítica
 */
export function crearCriaturaPBR(cr, spec, pbr, colorHeraldicoFn) {
  const grp = new THREE.Group();
  const s = spec || {};
  const nombre = (cr.e || '').toLowerCase();
  const esAcuatica = s.conducta === 'acuatica' || !!s.acuatica;
  const esFenix = /fénix|fenix|phoenix/.test(nombre);
  const esVolador = esFenix || s.conducta === 'voladora' || !!s.voladora
    || /dragón|dragon|águila|aguila|pájaro|pajaro|garza|silfo|pegaso|espíritu|espiritu/.test(nombre);
  const esMitica = cr.mut === 'mitica';

  let col = colorHeraldicoFn(cr.e || 'bestia');
  let colSec = 0xffd24d;
  if (esFenix) {
    if (/sombra|noche|ceniza/.test(nombre)) { col = 0xa855f7; colSec = 0xff9b42; }
    else if (/ra[ií]z|bosque|selva|verde/.test(nombre)) { col = 0xef6c2c; colSec = 0xffe066; }
    else { col = 0xff4518; colSec = 0xffd242; }
  }

  const matPri = pbr
    ? pbr.obtenerMaterialTintado(esFenix ? 'forgeGlow' : 'timberPlaster', col, {
        emissive: esFenix ? col : 0x000000,
        emissiveIntensity: esFenix ? 0.55 : 0,
        roughness: esFenix ? 0.42 : 0.72,
      })
    : new THREE.MeshLambertMaterial({ color: col });
  const matSec = pbr
    ? pbr.obtenerMaterialTintado('roofGold', colSec, {
        emissive: esFenix ? colSec : (esMitica ? 0xffaa00 : 0x000000),
        emissiveIntensity: esFenix ? 0.75 : (esMitica ? 0.45 : 0),
        roughness: 0.35,
      })
    : new THREE.MeshLambertMaterial({ color: colSec });

  grp.userData = { tipo: 'criatura', data: cr, esVolador, esAcuatica, esFenix, esMitica };

  if (esAcuatica) {
    const cuerpo = _mesh(_cone(0.18, 0.62, 7), matPri, 0, 0.14, 0.04, false, false);
    cuerpo.rotation.x = Math.PI / 2;
    const dorsal = _mesh(_cone(0.08, 0.24, 4), matSec, 0, 0.28, -0.02, false, false);
    const cola = new THREE.Group();
    cola.position.set(0, 0.14, -0.26);
    const aletaC = _mesh(_cone(0.16, 0.26, 3), matSec, 0, 0, -0.10, false, false);
    aletaC.rotation.x = -Math.PI / 2;
    aletaC.scale.set(0.32, 1, 1);
    cola.add(aletaC);
    grp.add(cuerpo, dorsal, cola);
    grp.userData.colaAcuatica = cola;
  } else if (esVolador) {
    const escalaAve = esFenix ? 1.32 : 1.0;
    // Cuerpo aerodinámico orientado hacia +Z (pecho adelante, se afina atrás)
    const torso = _mesh(_geo('cr:torso', () => new THREE.SphereGeometry(0.18, 8, 6)), matPri, 0, 0, 0, esFenix, false);
    torso.scale.set(0.88, 0.78, 1.65);

    const cuello = _mesh(_cyl(0.075, 0.105, 0.26, 6), matPri, 0, 0.10, 0.24, false, false);
    cuello.rotation.x = Math.PI / 3;
    const cabeza = _mesh(_geo('cr:head', () => new THREE.SphereGeometry(0.105, 7, 6)), matSec, 0, 0.17, 0.36, false, false);
    const pico = _mesh(_cone(0.04, 0.15, 4), pbr ? pbr.materials.roofGold : matSec, 0, 0.15, 0.49, false, false);
    pico.rotation.x = Math.PI / 2;
    grp.add(torso, cuello, cabeza, pico);

    if (esFenix) {
      // Cresta luminosa de fuego en la cabeza
      const cresta = _mesh(_cone(0.055, 0.24, 4), matSec, 0, 0.29, 0.31, false, false);
      cresta.rotation.x = -0.65;
      grp.add(cresta);
    }

    // Alas articuladas de 2 segmentos (hombro → ala interna → punta externa flexible)
    const mkAla = (lado) => {
      const piv = new THREE.Group();
      piv.position.set(lado * 0.14, 0.06, 0.04);
      const inner = _mesh(_box(0.42, 0.04, 0.28), matPri, lado * 0.21, 0, -0.02, false, false);
      const puntaPiv = new THREE.Group();
      puntaPiv.position.set(lado * 0.40, 0, -0.04);
      const outer = _mesh(_box(0.40, 0.03, 0.20), matSec, lado * 0.20, 0, -0.06, false, false);
      outer.rotation.y = -lado * 0.24;
      puntaPiv.add(outer);
      piv.add(inner, puntaPiv);
      return { piv, puntaPiv };
    };
    const alaI = mkAla(-1);
    const alaD = mkAla(1);
    grp.add(alaI.piv, alaD.piv);
    grp.userData.alaIzq = alaI.piv;
    grp.userData.alaDer = alaD.piv;
    grp.userData.puntaIzq = alaI.puntaPiv;
    grp.userData.puntaDer = alaD.puntaPiv;

    // Cola larga de 3 plumas ígneas para el Fénix (o cola estándar para otras aves)
    const colaGrp = new THREE.Group();
    colaGrp.position.set(0, 0.02, -0.26);
    const numPlumas = esFenix ? 3 : 1;
    for (let i = 0; i < numPlumas; i++) {
      const off = numPlumas === 1 ? 0 : (i - 1) * 0.11;
      const len = esFenix ? (i === 1 ? 0.72 : 0.54) : 0.34;
      const pluma = _mesh(_cone(esFenix ? 0.06 : 0.09, len, 4), i === 1 ? matSec : matPri, off, 0, -len * 0.5, false, false);
      pluma.rotation.x = -Math.PI / 2;
      pluma.rotation.z = off * 1.4;
      colaGrp.add(pluma);
    }
    grp.add(colaGrp);
    grp.userData.colaPlumas = colaGrp;
    grp.scale.setScalar(escalaAve);
  } else {
    // Cuadrúpedo terrestre sólido orientado hacia +Z
    const cuerpo = _mesh(_box(0.28, 0.24, 0.42), matPri, 0, 0.26, 0, false, false);
    const cabeza = _mesh(_box(0.20, 0.18, 0.22), matPri, 0, 0.38, 0.24, false, false);
    const cuerno = _mesh(_cone(0.055, 0.22, 4), matSec, 0, 0.54, 0.24, false, false);
    const matPata = pbr ? pbr.materials.darkIron : matPri;
    for (const [px, pz] of [[-0.10, -0.14], [0.10, -0.14], [-0.10, 0.14], [0.10, 0.14]]) {
      grp.add(_mesh(_box(0.07, 0.20, 0.07), matPata, px, 0.10, pz, false, false));
    }
    grp.add(cuerpo, cabeza, cuerno);
  }

  if (esMitica) {
    const aura = _mesh(_torus(0.48, 0.032, 6, 18), matSec, 0, 0.12, 0, false, false);
    aura.rotation.x = Math.PI / 2;
    grp.add(aura);
  }

  grp.traverse((n) => {
    if (n !== grp) n.userData = Object.assign(n.userData || {}, { tipo: 'criatura', data: cr });
  });
  return grp;
}
