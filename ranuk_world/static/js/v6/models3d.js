/**
 * Modelados Arquitectónicos 3D PBR — Mundo Ranuk v6.0.
 * Construye edificios esculpidos con cimientos de piedra, techos de tejas/paja/pizarra,
 * cúpulas LatheGeometry, almenas, ventanas cálidas emisivas, chimeneas con emisor de humo
 * y proyección real de sombras (castShadow/receiveShadow).
 */
import * as THREE from '../three.module.min.js';

const PALETA_MUROS = [
  0xf2e6d0, 0xe8d4b0, 0xd4c2a2, 0xc4b89a, 0xa89a84, 0x929aa8,
];
const PALETA_TECHOS = [
  0xd95432, 0xbe4226, 0x466282, 0x6f589e, 0x2a80b8, 0x3f7d46, 0xc9962c,
];

function _sombras(grp, cast = true, recv = true) {
  grp.traverse((n) => {
    if (n.isMesh && !n.material?.isMeshBasicMaterial) {
      n.castShadow = cast;
      n.receiveShadow = recv;
    }
  });
}

function _ventana(matWin, w, h, x, y, z, ry = 0) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.03), matWin);
  m.position.set(x, y, z);
  m.rotation.y = ry;
  return m;
}

function _cupulaLathe(radio, altura, segs = 14) {
  const pts = [];
  for (let i = 0; i <= 8; i++) {
    const t = i / 8;
    const ang = t * (Math.PI / 2);
    pts.push(new THREE.Vector2(Math.max(0.01, Math.cos(ang) * radio), Math.sin(ang) * altura));
  }
  return new THREE.LatheGeometry(pts, segs);
}

function _banner(grp, col, x, y, z = 0.34, pbr) {
  const asta = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.02, 0.72, 6), pbr.materials.darkIron);
  asta.position.set(x, y - 0.14, z);
  const tela = new THREE.Mesh(
    new THREE.PlaneGeometry(0.24, 0.30, 3, 1),
    pbr.obtenerMaterialTintado('timberPlaster', col, { roughness: 0.8, side: THREE.DoubleSide })
  );
  tela.position.set(x + 0.12, y + 0.02, z);
  grp.add(asta, tela);
  grp.userData.bandera = tela;
}

function _chimenea(grp, x, y, z, h, pbr) {
  const ch = new THREE.Mesh(new THREE.BoxGeometry(0.13, h, 0.13), pbr.materials.stoneBrick);
  ch.position.set(x, y, z);
  const remate = new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.05, 0.17), pbr.materials.darkIron);
  remate.position.set(x, y + h * 0.5 + 0.02, z);
  grp.add(ch, remate);
  grp.userData.chimeneaPos = new THREE.Vector3(x, y + h * 0.5 + 0.08, z);
}

export function crearEdificioPBR(e, saber, pbr, colorHeraldicoFn, hashFn, hashIntFn) {
  const grp = new THREE.Group();
  const nombre = (e.t || 'choza').toLowerCase();
  const estilo = (e.s || '').toLowerCase();
  const clave = `${estilo} ${nombre}`.trim();
  const nivel = Math.max(1, Math.min(4, Number(e.lv) || 1));

  grp.userData = { tipo: 'edificio', data: e, tipoEdificio: e.t, estiloEdificio: estilo, nivel };

  const r0 = hashFn(e.x, e.y, 0);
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

  // 1. CASTILLO / FORTALEZA / CIUDADELA / MURALLA
  if (/castillo|fortaleza|ciudadela|fuerte|alcazar|alcázar|palacio|baston|bastion/.test(clave)) {
    const base = new THREE.Mesh(new THREE.BoxGeometry(1.06, 0.22, 1.06), matPiedra);
    base.position.y = 0.08;
    const cuerpo = new THREE.Mesh(new THREE.BoxGeometry(0.76, 0.88, 0.76), matPiedra);
    cuerpo.position.y = 0.56;
    const cap = new THREE.Mesh(new THREE.ConeGeometry(0.56, 0.52, 4), matPizarra);
    cap.rotation.y = Math.PI / 4;
    cap.position.y = 1.24;
    const portada = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.34, 0.06), matMadera);
    portada.position.set(0, 0.34, 0.39);
    grp.add(base, cuerpo, cap, portada);
    grp.add(_ventana(matWin, 0.10, 0.14, -0.18, 0.68, 0.39));
    grp.add(_ventana(matWin, 0.10, 0.14, 0.18, 0.68, 0.39));

    for (const [tx, tz] of [[-0.42, -0.42], [0.42, -0.42], [-0.42, 0.42], [0.42, 0.42]]) {
      const tMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.19, 1.06, 8), matPiedra);
      tMesh.position.set(tx, 0.56, tz);
      const tRoof = new THREE.Mesh(new THREE.ConeGeometry(0.22, 0.40, 8), matTecho);
      tRoof.position.set(tx, 1.26, tz);
      grp.add(tMesh, tRoof);
    }
    _banner(grp, colHeral, 0, 1.72, 0, pbr);
  }
  // 2. TEMPLO / SANTUARIO / CATEDRAL / ALTAR
  else if (/templo|santuario|catedral|basilica|basílica|capilla|ermita/.test(clave)) {
    const podio = new THREE.Mesh(new THREE.BoxGeometry(1.04, 0.20, 1.04), matMarmol);
    podio.position.y = 0.08;
    const nave = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.58, 0.72), matMarmol);
    nave.position.y = 0.46;
    const tambor = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.35, 0.26, 12), matMarmol);
    tambor.position.y = 0.86;
    const cupula = new THREE.Mesh(_cupulaLathe(0.34, 0.42, 14), matOro);
    cupula.position.y = 0.96;
    const pinaculo = new THREE.Mesh(new THREE.OctahedronGeometry(0.09, 0), matOro);
    pinaculo.position.y = 1.48;
    grp.add(podio, nave, tambor, cupula, pinaculo);

    for (const [cx, cz] of [[-0.38, -0.38], [0.38, -0.38], [-0.38, 0.38], [0.38, 0.38]]) {
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.075, 0.62, 10), matMarmol);
      col.position.set(cx, 0.48, cz);
      grp.add(col);
    }
    grp.add(_ventana(matWin, 0.14, 0.26, 0, 0.44, 0.37));
  }
  // 3. TORRE / FARO / OBSERVATORIO / CAMPANARIO
  else if (/torre|faro|observatorio|planetario|reloj|campanario|atalaya/.test(clave)) {
    const esObs = /observatorio|planetario/.test(clave);
    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.50, 0.22, 10), matPiedra);
    base.position.y = 0.08;
    const fuste = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.36, 1.35, 10), esObs ? matMarmol : matPiedra);
    fuste.position.y = 0.84;
    const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.35, 0.31, 0.12, 10), matMadera);
    collar.position.y = 1.50;
    grp.add(base, fuste, collar);
    if (esObs) {
      const cup = new THREE.Mesh(_cupulaLathe(0.31, 0.30, 12), matPizarra);
      cup.position.y = 1.55;
      const tubo = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.065, 0.46, 8), matOro);
      tubo.position.set(0.18, 1.82, 0.08);
      tubo.rotation.z = -0.68;
      grp.add(cup, tubo);
    } else {
      const techo = new THREE.Mesh(new THREE.ConeGeometry(0.38, 0.52, 10), matTecho);
      techo.position.y = 1.80;
      const linterna = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, 0.18, 8), matWin);
      linterna.position.y = 1.54;
      grp.add(techo, linterna);
    }
    grp.add(_ventana(matWin, 0.09, 0.16, 0, 0.72, 0.32));
    grp.add(_ventana(matWin, 0.09, 0.16, 0, 1.18, 0.29));
  }
  // 4. GRANJA / MOLINO
  else if (/granja|molino|huerto|granero/.test(clave)) {
    const base = new THREE.Mesh(new THREE.BoxGeometry(0.98, 0.14, 0.92), matPiedra);
    base.position.y = 0.05;
    const granero = new THREE.Mesh(new THREE.BoxGeometry(0.64, 0.56, 0.52), matMuro);
    granero.position.set(-0.16, 0.38, 0);
    const techo = new THREE.Mesh(new THREE.ConeGeometry(0.52, 0.40, 4), matTecho);
    techo.rotation.y = Math.PI / 4;
    techo.position.set(-0.16, 0.85, 0);
    const molino = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.24, 1.12, 10), matMuro);
    molino.position.set(0.32, 0.62, 0);
    const capM = new THREE.Mesh(_cupulaLathe(0.19, 0.18, 10), pbr.materials.thatch);
    capM.position.set(0.32, 1.16, 0);
    const aspas = new THREE.Group();
    aspas.position.set(0.32, 1.04, 0.24);
    for (let i = 0; i < 4; i++) {
      const pala = new THREE.Group();
      pala.rotation.z = (i * Math.PI) / 2;
      const spar = new THREE.Mesh(new THREE.BoxGeometry(0.035, 0.48, 0.025), matMadera);
      spar.position.y = 0.24;
      const lona = new THREE.Mesh(
        new THREE.BoxGeometry(0.11, 0.34, 0.012),
        pbr.obtenerMaterialTintado('timberPlaster', 0xfff4dc)
      );
      lona.position.set(0.06, 0.28, 0.01);
      pala.add(spar, lona);
      aspas.add(pala);
    }
    grp.add(base, granero, techo, molino, capM, aspas);
    grp.add(_ventana(matWin, 0.12, 0.12, -0.16, 0.42, 0.27));
    _chimenea(grp, -0.32, 0.78, -0.14, 0.34, pbr);
    grp.userData.aspasMolino = aspas;
  }
  // 5. TALLER / FORJA / HERRERIA / MINA
  else if (/taller|forja|herrer|fundicion|fundición|fragua|mina/.test(clave)) {
    const base = new THREE.Mesh(new THREE.BoxGeometry(0.94, 0.16, 0.90), matPiedra);
    base.position.y = 0.06;
    const nave = new THREE.Mesh(new THREE.BoxGeometry(0.76, 0.62, 0.68), matPiedra);
    nave.position.y = 0.42;
    const techo = new THREE.Mesh(new THREE.ConeGeometry(0.62, 0.42, 4), matPizarra);
    techo.rotation.y = Math.PI / 4;
    techo.position.y = 0.92;
    const boca = new THREE.Mesh(new THREE.BoxGeometry(0.30, 0.28, 0.12), pbr.materials.forgeGlow);
    boca.position.set(0, 0.28, 0.36);
    const yunque = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.13, 0.11), matHierro);
    yunque.position.set(0.36, 0.16, 0.30);
    const rueda = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.045, 6, 12), matMadera);
    rueda.position.set(0.46, 0.30, -0.06);
    rueda.rotation.y = Math.PI / 2;
    grp.add(base, nave, techo, boca, yunque, rueda);
    _chimenea(grp, -0.26, 0.92, -0.16, 0.48, pbr);
    _banner(grp, colHeral, 0.38, 0.96, 0.28, pbr);
    grp.userData.ruedaAgua = rueda;
  }
  // 6. PIRÁMIDE / ZIGURAT / ALTAR
  else if (/piramide|pirámide|zigurat|ziggurat|altar|pila/.test(clave)) {
    for (let i = 0; i < 4; i++) {
      const sz = 1.02 - i * 0.22;
      const niv = new THREE.Mesh(new THREE.BoxGeometry(sz, 0.24, sz), matPiedra);
      niv.position.y = 0.10 + i * 0.23;
      grp.add(niv);
    }
    const apex = new THREE.Mesh(new THREE.ConeGeometry(0.24, 0.34, 4), matOro);
    apex.rotation.y = Math.PI / 4;
    apex.position.y = 1.12;
    grp.add(apex);
  }
  // 7. CRISTAL / MONOLITO / ARCO / PORTAL / OBELISCO
  else if (/cristal|gema|diamante|monolito|arco|portal|oraculo|oráculo/.test(clave)) {
    const ped = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.46, 0.32, 8), matPiedra);
    ped.position.y = 0.14;
    const matCris = pbr.obtenerMaterialTintado('crystal', colHeral, { emissive: colHeral, emissiveIntensity: 0.55 });
    const gema = new THREE.Mesh(r0 > 0.5 ? new THREE.OctahedronGeometry(0.34, 0) : new THREE.IcosahedronGeometry(0.32, 0), matCris);
    gema.position.y = 0.88;
    const halo = new THREE.Mesh(new THREE.TorusGeometry(0.46, 0.032, 8, 24), matOro);
    halo.rotation.x = Math.PI / 2;
    halo.position.y = 0.88;
    grp.add(ped, gema, halo);
    grp.userData.cristal = gema;
    grp.userData.anillo = halo;
  }
  // 8. MERCADO / PUERTO / ASTILLERO / PLAZA
  else if (/mercado|bazar|puerto|astillero|muelle|posada|taberna/.test(clave)) {
    const deck = new THREE.Mesh(new THREE.BoxGeometry(1.00, 0.14, 0.94), matMadera);
    deck.position.y = 0.05;
    const sala = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.52, 0.56), matMuro);
    sala.position.set(0, 0.36, -0.08);
    const techo = new THREE.Mesh(new THREE.ConeGeometry(0.56, 0.38, 4), matTecho);
    techo.rotation.y = Math.PI / 4;
    techo.position.set(0, 0.80, -0.08);
    const toldo = new THREE.Mesh(
      new THREE.BoxGeometry(0.76, 0.05, 0.34),
      pbr.obtenerMaterialTintado('roofTerracotta', colHeral)
    );
    toldo.position.set(0, 0.44, 0.34);
    toldo.rotation.x = 0.28;
    grp.add(deck, sala, techo, toldo);
    grp.add(_ventana(matWin, 0.14, 0.14, -0.16, 0.36, 0.21));
    grp.add(_ventana(matWin, 0.14, 0.14, 0.16, 0.36, 0.21));
    _banner(grp, colHeral, 0.42, 0.85, 0.28, pbr);
  }
  // 9. BIBLIOTECA / ACADEMIA / UNIVERSIDAD
  else if (/biblioteca|academia|universidad|archivo|escuela/.test(clave)) {
    const base = new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.18, 0.94), matPiedra);
    base.position.y = 0.07;
    const cuerpo = new THREE.Mesh(new THREE.BoxGeometry(0.80, 0.68, 0.72), matMarmol);
    cuerpo.position.y = 0.48;
    const fronton = new THREE.Mesh(new THREE.ConeGeometry(0.64, 0.36, 4), matPizarra);
    fronton.rotation.y = Math.PI / 4;
    fronton.position.y = 1.00;
    grp.add(base, cuerpo, fronton);
    for (const cx of [-0.28, -0.09, 0.09, 0.28]) {
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.055, 0.56, 8), matMarmol);
      col.position.set(cx, 0.44, 0.38);
      grp.add(col);
    }
    grp.add(_ventana(matWin, 0.12, 0.22, -0.22, 0.54, 0.37));
    grp.add(_ventana(matWin, 0.12, 0.22, 0.22, 0.54, 0.37));
  }
  // 10. CHOZA / CASA / VIVIENDA / FALLBACK PROCEDURAL RICO
  else {
    const base = new THREE.Mesh(new THREE.BoxGeometry(0.88, 0.15, 0.84), matPiedra);
    base.position.y = 0.05;
    const wallMat = nivel >= 3 ? matMuro : pbr.obtenerMaterialTintado('woodPlanks', colMuro);
    const roofMat = nivel >= 3 ? matTecho : (nombre === 'choza' ? pbr.materials.thatch : matTecho);
    const altMuro = 0.46 + (nivel - 1) * 0.10;
    const muro = new THREE.Mesh(new THREE.BoxGeometry(0.68, altMuro, 0.64), wallMat);
    muro.position.y = 0.12 + altMuro * 0.5;
    const techo = new THREE.Mesh(new THREE.ConeGeometry(0.58, 0.44 + (nivel - 1) * 0.05, 4), roofMat);
    techo.rotation.y = Math.PI / 4;
    techo.position.y = 0.12 + altMuro + 0.20;
    const puerta = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.26, 0.04), matMadera);
    puerta.position.set(0, 0.25, 0.33);
    grp.add(base, muro, techo, puerta);
    grp.add(_ventana(matWin, 0.11, 0.11, -0.18, 0.36, 0.33));
    grp.add(_ventana(matWin, 0.11, 0.11, 0.18, 0.36, 0.33));
    _chimenea(grp, 0.22, 0.12 + altMuro + 0.18, -0.12, 0.34, pbr);
    if (nivel >= 4) {
      const rem = new THREE.Mesh(new THREE.OctahedronGeometry(0.08, 0), matOro);
      rem.position.y = 0.12 + altMuro + 0.48;
      grp.add(rem);
    }
  }

  // Escala arquitectónica según nivel (1 → 4)
  const sc = 0.90 + (nivel - 1) * 0.12;
  grp.scale.set(sc, sc, sc);
  grp.userData.baseScale = { x: sc, y: sc, z: sc };

  // Propagar userData y sombras a toda la jerarquía
  grp.traverse((node) => {
    if (node !== grp) {
      node.userData = Object.assign(node.userData || {}, { tipo: 'edificio', data: e });
    }
  });
  _sombras(grp, true, true);
  return grp;
}
