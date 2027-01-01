import * as THREE from './three.module.min.js';
import { crearGestorObjetos3D } from './v5/world3d/objects3d.js?v=66';
import { crearGestorFX3D, aplicarEstacion3D } from './v5/world3d/fx3d.js?v=66';
import { crearLibreriaPBR, construirEntornoIBL } from './v6/pbr_textures.js?v=72';
import { crearTerrenoEsculpido3D } from './v6/terrain3d.js?v=72';
import { crearEdificioPBR, crearCriaturaPBR } from './v6/models3d.js?v=72';
import { crearGestorEventosFuturos3D } from './v6/future_models3d.js?v=72';
import { getWind, getWaveHeight, aplicarFlotabilidadBarco, crearMotorParticulasFisicas, crearSistemaResortes, lerpAngle, actualizarLocomocionEntidad, actualizarVueloFisico } from './v6/physics3d.js?v=72';
import { crearSubsuelo3D } from './v6/underground3d.js?v=72';

// ============================================================
// Mini-Mundo de Ranukita — Motor 3D PBR + Físicas v6.5 Optimizado
// ============================================================

const TILE = 1;
const AGUA = 0, ARENA = 1, PASTO = 2, BOSQUE = 3, PIEDRA = 4, MONTANA = 5;

const SUELO = {
  [ARENA]:   [0xe8d49a, 0xf0dfa8, 0xdcc889],
  [PASTO]:   [0x5ecf5a, 0x72e068, 0x4bb84f],   // CoC-ish saturated greens
  [BOSQUE]:  [0x2f8a3a, 0x3a9e46, 0x267832],
  [PIEDRA]:  [0x8a909a, 0x9aa0aa, 0x7a8088],
  [MONTANA]: [0x6a6e78, 0x787c86, 0x5a5e68],
};

const ALTURA_SUELO = {
  [AGUA]: 0.12, [ARENA]: 0.32, [PASTO]: 0.52,
  [BOSQUE]: 0.65, [PIEDRA]: 0.85, [MONTANA]: 1.85,
};

const COLOR_EFECTO = {
  fe: 0xe8b64c, felicidad: 0x4ec9a7, energia: 0xe0a458, conocimiento: 0x7fb4e8,
  comida: 0xc7d67a, fecundidad: 0xd98fc0, mortalidad: 0xe05c5c,
};

const OFICIO = {
  recolector: 0x8fd67a, talador: 0x2f9e5e, constructor: 0xe0a458,
  sacerdote: 0xf8f2e4, erudito: 0x7fb4e8, guardia: 0xd94444,
  granjero: 0xc7d67a, pescador: 0x3baec7,
};

const COLORES_HERALDICOS = [
  0xb82626, 0x2264b8, 0x1e824c, 0xd4a017,
  0x7d3c98, 0xd35400, 0x16a085, 0x5d6d7e,
  0xc0392b, 0x2c3e50, 0xf39c12, 0x27ae60
];

function colorHeraldico(nombre) {
  let h = 0;
  for (let i = 0; i < (nombre || '').length; i++) h = (h * 31 + nombre.charCodeAt(i)) >>> 0;
  return COLORES_HERALDICOS[h % COLORES_HERALDICOS.length];
}

const PALETA_MUROS = [
  0xf2e6d0, 0xe8d4b0, 0xa06a3c, 0x8a5530, 0xc4b89a,
  0x6a6e78, 0x8b5a2b, 0x9a8868, 0x5a4a68, 0xc49a6c,
  0x4a5a6a, 0x6e4a38, 0xd2c4a8, 0x857868, 0x3a4a5a
];

const PALETA_TECHOS = [
  0xe85a32, 0xc44828, 0x6b4428, 0x456078, 0xf04030,
  0x8a6ab0, 0x3a90d0, 0x7a5030, 0x788090, 0xd86840,
  0xf0c030, 0x4a8040, 0x8a5828, 0x606878, 0x20b098
];

function hash(x, y, s = 0) {
  let h = (x * 73856093) ^ (y * 19349663) ^ (s * 83492791);
  h = (h ^ (h >>> 13)) >>> 0;
  return (h % 10000) / 10000;
}

function hashInt(x, y, s = 0) {
  let h = (x * 73856093) ^ (y * 19349663) ^ (s * 83492791);
  return ((h ^ (h >>> 13)) >>> 0);
}

function colorParaTile(t, x, y) {
  const tonos = SUELO[t] || SUELO[PASTO];
  const r = hash(x, y);
  return tonos[r < .34 ? 0 : r < .72 ? 1 : 2];
}

// ============================================================
// Estado global del motor 3D
// ============================================================
let scene, camera, renderer, raycaster, mouse;
let contenedorEl, tooltipEl, etiquetasCiudadesEl;
let mapa = null, elevacion3D = null, ancho = 0, alto = 0, rios3D = [], biomas3D = null;
let snap = null, tSnap = 0, msPorTick = 2000, versionMapaActual = -1;
let ultimoSnapRecibido = 0;

// Subsistemas v6.5 (PBR, Terreno Esculpido, Físicas Instanced, Eventos Futuros y Calidad)
let pbrLib = null;
let terreno3D = null;
let particulasFisicas = null;
let resortes = null;
let gestorEventosFuturos3D = null;
let terrenoListoV6 = false;
let primeraCargaEdificios = true;
let shadowDirty = true;
let lastShadowX = -999, lastShadowZ = -999;
let fpsSmooth = 60;
const esMovil3D = (typeof window !== 'undefined' && window.innerWidth < 768) ||
  (typeof navigator !== 'undefined' && /iPhone|iPad|iPod|Android|Mobile/i.test(navigator.userAgent));
let calidad3D = (() => {
  if (esMovil3D) return 'fluido';
  try {
    const g = localStorage.getItem('ranuk_calidad_3d');
    if (g === 'ultra' || g === 'alto' || g === 'fluido') return g;
  } catch (_) {}
  return 'alto';
})();
const chimeneasActivas = [];
const _sunBaseOffset = new THREE.Vector3(24, 40, 18);

// Grupos de la escena
let meshesTerreno = {};
let meshAgua = null, meshOceanoInf = null, aguaCount = 0;
let meshArboles = null, meshArbolesTop = null, meshTroncos = null;
let meshMontanasPicos = null, meshMontanasBase = null, meshMontanasNieve = null;
let meshCaminos = null, meshCalles = null, meshPlazas = null;
let edificiosGroup, agentesGroup, criaturasGroup, caravanasGroup, ciudadesDetallesGroup, lucesNocheGroup, combateGroup, riosGroup, eventos3DGroup, particulasCoCGroup, ambienteVivoGroup, objetosAleatoriosGroup, fxV5Group;
let gestorObjetos3D = null;
let gestorFX3D = null;
let subsuelo3D = null;
let capaActual3D = 'superficie';
let subsueloData3D = null;
const cambiosAnimados3D = new Set();
const nubes3D = [];
const bandadas3D = [];
const barcosMar3D = [];
const objetosAleatorios3D = [];
let ultimoTickObjetos3D = -999;
const particulasCoC = [];
const geoPartPolvo = new THREE.SphereGeometry(0.06, 5, 4);
const geoPartMoneda = new THREE.CylinderGeometry(0.08, 0.08, 0.025, 8);
const geoPartChispa = new THREE.OctahedronGeometry(0.065, 0);
const matPartPolvo = new THREE.MeshBasicMaterial({ color: 0xe8dec2, transparent: true, opacity: 0.65 });
const matPartMoneda = new THREE.MeshBasicMaterial({ color: 0xffd740 });
const matPartChispa = new THREE.MeshBasicMaterial({ color: 0xffe878 });
let particulasClima = null;
let solMesh, solCoronaMesh, solRayosMesh, lunaMesh, lunaHaloMesh, estrellasMesh;
let sunLight, moonLight, hemiLight, ambientLight;

// Listas de animación continua
const aspasMolinos = [];
const ruedasAgua = [];
const barcosPuerto = [];
const halosDivinos = [];
const banderasOndeantes = [];
const cristalesFlotantes = [];
const anillosResonancia = [];
const criaturasVoladoras = [];

// Estado de la cámara orbital interactiva
let camTarget = new THREE.Vector3(32, 0, 20);
let camTargetGoal = new THREE.Vector3(32, 0, 20);
let camTheta = Math.PI * 0.25;      // 45°
let camPhi = Math.PI * 0.32;        // Vista cómoda
let camDist = 38;
let camThetaGoal = Math.PI * 0.25;
let camPhiGoal = Math.PI * 0.32;
let camDistGoal = 38;

let isDragging = false, isRightDrag = false;
let ultimoMouse = { x: 0, y: 0 };
let mostrarCiudades = true;
let seguirModo = null;          // null | 'lider' | 'ciudad'
let teclasPan = { n:false, s:false, e:false, o:false, ql:false, qr:false };
let dragMoved = false;
let ultimoRaycast = 0;
let pausado3D = false;
let iniciado3D = false;
let modoExterno3D = false;
let animFrameId3D = 0;
const groundPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
const groundHit = new THREE.Vector3();

// Simulación de entidades a 60 FPS
const cuerpos = new Map();
const cuerposCriatura = new Map();
const cuerposCaravana = new Map();
let lastFrameTime = performance.now();
let animTime = 0;
let firmaTerrenoActual = '';

// Geometrías base
const geoBox = new THREE.BoxGeometry(1, 1, 1);
const geoAgua = new THREE.BoxGeometry(0.98, 1, 0.98);
const geoPlanoTile = new THREE.PlaneGeometry(0.96, 0.96);
geoPlanoTile.rotateX(-Math.PI / 2);

// ============================================================
// Inicialización
// ============================================================
export function pausarMundo3D() {
  pausado3D = true;
  if (tooltipEl) tooltipEl.style.opacity = '0';
}

export function reanudarMundo3D(wx, wy) {
  if (!iniciado3D) return;
  pausado3D = false;
  if (typeof wx === 'number' && typeof wy === 'number') {
    camTargetGoal.set(wx, 0, wy);
    camTarget.set(wx, 0, wy);
    seguirModo = null;
  }
  onResize();
  lastFrameTime = performance.now();
  cancelAnimationFrame(animFrameId3D);
  animFrameId3D = requestAnimationFrame(animate);
}

export function obtenerCentro3D() {
  return { x: camTarget.x, y: camTarget.z };
}

export function enfocar3D(wx, wy, dist = 24) {
  if (typeof wx !== 'number' || typeof wy !== 'number') return;
  seguirModo = null;
  camTargetGoal.set(wx, 0, wy);
  camDistGoal = Math.max(10, Math.min(camDistGoal, dist));
}

export function orbitarRelativo(dTheta, dPhi = 0) {
  camThetaGoal += dTheta;
  camPhiGoal = Math.max(0.14, Math.min(Math.PI / 2 - 0.03, camPhiGoal + dPhi));
}

function _altura(wx, wz) {
  if (terreno3D && terrenoListoV6) return terreno3D.getHeight(wx, wz);
  const ix = Math.max(0, Math.min((ancho || 64) - 1, Math.floor(wx)));
  const iy = Math.max(0, Math.min((alto || 40) - 1, Math.floor(wz)));
  return ALTURA_SUELO[mapa?.[iy]?.[ix] ?? PASTO] ?? 0.5;
}

export function establecerCalidad3D(nivel) {
  const n = (nivel === 'ultra' || nivel === 'alto' || nivel === 'fluido') ? nivel : 'alto';
  calidad3D = n;
  try { localStorage.setItem('ranuk_calidad_3d', n); } catch (_) {}
  if (renderer) {
    const pr = n === 'ultra' ? Math.min(2, window.devicePixelRatio || 1) : (n === 'alto' ? Math.min(1.5, window.devicePixelRatio || 1) : 1);
    renderer.setPixelRatio(pr);
    const conSombras = n !== 'fluido';
    renderer.shadowMap.enabled = conSombras;
    if (sunLight) {
      sunLight.castShadow = conSombras;
      const sz = n === 'ultra' ? 2048 : 1024;
      if (sunLight.shadow.mapSize.x !== sz) {
        sunLight.shadow.mapSize.set(sz, sz);
        if (sunLight.shadow.map) { sunLight.shadow.map.dispose(); sunLight.shadow.map = null; }
      }
    }
  }
  if (particulasFisicas) particulasFisicas.setCalidad(n);
  if (mapa && terreno3D) {
    buildTerrain();
    actualizarEdificios();
  }
  return n;
}

export function establecerSubsuelo3D(subData) {
  if (!subData) return;
  subsueloData3D = subData;
  if (subsuelo3D) subsuelo3D.construir(subData);
}

export function establecerCapa3D(capa) {
  capaActual3D = capa === 'subsuelo' ? 'subsuelo' : 'superficie';
  const esSub = capaActual3D === 'subsuelo';
  if (terreno3D?.root) terreno3D.root.visible = !esSub;
  for (const g of [edificiosGroup, agentesGroup, criaturasGroup, caravanasGroup, ciudadesDetallesGroup, lucesNocheGroup, combateGroup, riosGroup, eventos3DGroup, particulasCoCGroup, ambienteVivoGroup, objetosAleatoriosGroup, fxV5Group]) {
    if (g) g.visible = !esSub;
  }
  if (subsuelo3D) {
    if (esSub && subsueloData3D) subsuelo3D.construir(subsueloData3D);
    subsuelo3D.setVisible(esSub);
  }
  if (etiquetasCiudadesEl) etiquetasCiudadesEl.style.display = esSub ? 'none' : '';
  if (scene) {
    if (esSub) {
      scene.background = new THREE.Color(0x070a14);
      scene.fog = new THREE.FogExp2(0x090d1b, 0.0085);
      if (ambientLight) { ambientLight.color.setHex(0x8aa8dc); ambientLight.intensity = 1.05; }
      if (hemiLight) { hemiLight.color.setHex(0x9bc4ff); hemiLight.groundColor.setHex(0x283254); hemiLight.intensity = 1.1; }
    } else {
      scene.background = new THREE.Color(0x7ec8f0);
      scene.fog = new THREE.FogExp2(0x8ec8ea, 0.0052);
      if (ambientLight) { ambientLight.color.setHex(0xfff4e0); ambientLight.intensity = 0.36; }
      if (hemiLight) { hemiLight.color.setHex(0xfff8e8); hemiLight.groundColor.setHex(0x4a8a48); hemiLight.intensity = 0.72; }
    }
  }
}

export function recibirSnapshot3D(nuevoSnap, mapaData = null) {
  if (!iniciado3D) return;
  if (mapaData && mapaData.mapa) {
    mapa = mapaData.mapa;
    ancho = mapaData.ancho || ancho || 96;
    alto = mapaData.alto || alto || 60;
    if (mapaData.rios) rios3D = mapaData.rios;
    if (mapaData.biomas) biomas3D = mapaData.biomas;
    if (mapaData.elevacion) elevacion3D = mapaData.elevacion;
    if (mapaData.minerales_mapa) window.__ranukMinerales = mapaData.minerales_mapa;
    if (mapaData.subsuelo) establecerSubsuelo3D(mapaData.subsuelo);
  }
  if (nuevoSnap) procesarSnapshot(nuevoSnap);
}

export function iniciarMundo3D(contenedor, tooltipElement, etiquetasContainer, opts = {}) {
  if (iniciado3D) {
    reanudarMundo3D(opts.x, opts.y);
    return;
  }
  contenedorEl = contenedor;
  tooltipEl = tooltipElement;
  etiquetasCiudadesEl = etiquetasContainer;
  modoExterno3D = !!opts.externo;

  const rect = contenedor.getBoundingClientRect();
  if (rect.width < 10 || rect.height < 10) {
    setTimeout(() => iniciarMundo3D(contenedor, tooltipElement, etiquetasContainer, opts), 120);
    return;
  }
  iniciado3D = true;

  // 1. Escena
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x7ec8f0);  // warm cartoon day sky
  scene.fog = new THREE.FogExp2(0x8ec8ea, 0.0082);

  // 2. Cámara de Perspectiva Orbital
  const aspect = rect.width / rect.height || 1.6;
  camera = new THREE.PerspectiveCamera(48, aspect, 0.5, 600);
  if (typeof opts.x === 'number' && typeof opts.y === 'number') {
    camTarget.set(opts.x, 0, opts.y);
    camTargetGoal.set(opts.x, 0, opts.y);
  }
  actualizarPosCamara();

  // 3. Renderer WebGL seguro para desktop y WebView móvil (Telegram iOS/Android)
  renderer = new THREE.WebGLRenderer({
    antialias: !esMovil3D,
    alpha: false,
    powerPreference: esMovil3D ? 'default' : 'high-performance',
    preserveDrawingBuffer: false,
  });
  renderer.setSize(rect.width, rect.height, false);
  const prInit = esMovil3D
    ? Math.min(1.5, window.devicePixelRatio || 1)
    : (calidad3D === 'ultra' ? Math.min(2, window.devicePixelRatio || 1) : (calidad3D === 'alto' ? Math.min(1.5, window.devicePixelRatio || 1) : 1));
  renderer.setPixelRatio(prInit);
  renderer.shadowMap.enabled = !esMovil3D && calidad3D !== 'fluido';
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;
  renderer.toneMapping = esMovil3D ? THREE.NoToneMapping : THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  if ('outputColorSpace' in renderer && THREE.SRGBColorSpace) {
    renderer.outputColorSpace = THREE.SRGBColorSpace;
  }
  renderer.domElement.addEventListener('webglcontextlost', (ev) => {
    ev.preventDefault();
    pausado3D = true;
  });
  renderer.domElement.addEventListener('webglcontextrestored', () => {
    pausado3D = false;
    if (mapa) buildTerrain();
  });

  if (!modoExterno3D) {
    const lienzoViejo = document.getElementById('lienzo');
    if (lienzoViejo) lienzoViejo.remove();
    renderer.domElement.id = 'lienzo';
  } else {
    renderer.domElement.id = 'lienzo-3d';
  }
  renderer.domElement.style.position = 'absolute';
  renderer.domElement.style.inset = '0';
  renderer.domElement.style.zIndex = '1';
  renderer.domElement.style.display = 'block';
  renderer.domElement.style.width = '100%';
  renderer.domElement.style.height = '100%';
  renderer.domElement.style.cursor = 'grab';
  contenedor.insertBefore(renderer.domElement, contenedor.firstChild);

  raycaster = new THREE.Raycaster();
  mouse = new THREE.Vector2();

  // 4. Luces + entorno IBL (PMREM procedural solo desktop; evita pantalla negra en WKWebView)
  ambientLight = new THREE.AmbientLight(0xfff4e0, esMovil3D ? 0.72 : 0.36);
  scene.add(ambientLight);

  hemiLight = new THREE.HemisphereLight(0xfff8e8, 0x4a8a48, esMovil3D ? 0.98 : 0.72);
  scene.add(hemiLight);

  sunLight = new THREE.DirectionalLight(0xfff0cc, 1.55);
  sunLight.position.set(28, 48, 18);
  sunLight.castShadow = calidad3D !== 'fluido';
  const smSize = calidad3D === 'ultra' ? 2048 : 1024;
  sunLight.shadow.mapSize.set(smSize, smSize);
  sunLight.shadow.camera.near = 2;
  sunLight.shadow.camera.far = 140;
  sunLight.shadow.camera.left = -28;
  sunLight.shadow.camera.right = 28;
  sunLight.shadow.camera.top = 28;
  sunLight.shadow.camera.bottom = -28;
  sunLight.shadow.bias = -0.0005;
  sunLight.shadow.normalBias = 0.035;
  scene.add(sunLight);
  scene.add(sunLight.target);

  moonLight = new THREE.DirectionalLight(0x7090c0, 0.0);
  moonLight.position.set(-30, 45, -20);
  scene.add(moonLight);

  pbrLib = crearLibreriaPBR(renderer, { mobile: esMovil3D });
  if (!esMovil3D) {
    const envTex = construirEntornoIBL(renderer);
    if (envTex) scene.environment = envTex;
  }
  terreno3D = crearTerrenoEsculpido3D(scene, pbrLib);
  subsuelo3D = crearSubsuelo3D(scene);
  if (subsueloData3D) subsuelo3D.construir(subsueloData3D);

  // 5. Grupos
  edificiosGroup = new THREE.Group();
  agentesGroup = new THREE.Group();
  criaturasGroup = new THREE.Group();
  caravanasGroup = new THREE.Group();
  ciudadesDetallesGroup = new THREE.Group();
  lucesNocheGroup = new THREE.Group();
  combateGroup = new THREE.Group();
  riosGroup = new THREE.Group();
  eventos3DGroup = new THREE.Group();
  particulasCoCGroup = new THREE.Group();
  ambienteVivoGroup = new THREE.Group();
  objetosAleatoriosGroup = new THREE.Group();
  fxV5Group = new THREE.Group();
  scene.add(edificiosGroup, agentesGroup, criaturasGroup, caravanasGroup, ciudadesDetallesGroup, lucesNocheGroup, combateGroup, riosGroup, eventos3DGroup, particulasCoCGroup, ambienteVivoGroup, objetosAleatoriosGroup, fxV5Group);

  particulasFisicas = crearMotorParticulasFisicas(particulasCoCGroup, _altura, getWind);
  particulasFisicas.setCalidad(calidad3D);
  resortes = crearSistemaResortes();
  gestorEventosFuturos3D = crearGestorEventosFuturos3D(eventos3DGroup, _altura, pbrLib);

  gestorObjetos3D = crearGestorObjetos3D(objetosAleatoriosGroup, _altura, pbrLib, { getWaveHeight, aplicarFlotabilidadBarco });
  gestorFX3D = crearGestorFX3D(fxV5Group, _altura);

  window._stats3D = () => ({
    fps: Math.round(fpsSmooth * 10) / 10,
    calls: renderer?.info?.render?.calls || 0,
    triangles: renderer?.info?.render?.triangles || 0,
    geometries: renderer?.info?.memory?.geometries || 0,
    textures: renderer?.info?.memory?.textures || 0,
    calidad: calidad3D,
  });

  crearAstros();
  crearAmbienteVivo3D();

  // 6. Listeners
  const canvas = renderer.domElement;
  canvas.addEventListener('wheel', onWheel, { passive: false });
  canvas.addEventListener('mousedown', onMouseDown);
  canvas.addEventListener('mousemove', onMouseMove);
  canvas.addEventListener('dblclick', onDoubleClick);
  canvas.addEventListener('contextmenu', e => e.preventDefault());
  // Controles táctiles para celular (1 dedo: pan, 2 dedos: pinch-zoom + rotación, tap: enfocar)
  let touchState = null;
  canvas.addEventListener('touchstart', (e) => {
    if (pausado3D) return;
    if (e.touches.length === 1) {
      touchState = { modo: 'pan', x: e.touches[0].clientX, y: e.touches[0].clientY, mov: false };
    } else if (e.touches.length >= 2) {
      const dx = e.touches[1].clientX - e.touches[0].clientX;
      const dy = e.touches[1].clientY - e.touches[0].clientY;
      touchState = { modo: 'pinch', dist: Math.hypot(dx, dy), ang: Math.atan2(dy, dx), mov: true };
    }
  }, { passive: true });
  canvas.addEventListener('touchmove', (e) => {
    if (pausado3D || !touchState) return;
    e.preventDefault();
    if (e.touches.length === 1 && touchState.modo === 'pan') {
      const nx = e.touches[0].clientX, ny = e.touches[0].clientY;
      const dx = nx - touchState.x, dy = ny - touchState.y;
      if (Math.hypot(dx, dy) > 3) touchState.mov = true;
      panCamara(dx, dy);
      touchState.x = nx; touchState.y = ny;
    } else if (e.touches.length >= 2) {
      const dx = e.touches[1].clientX - e.touches[0].clientX;
      const dy = e.touches[1].clientY - e.touches[0].clientY;
      const nd = Math.hypot(dx, dy);
      const na = Math.atan2(dy, dx);
      if (touchState.modo === 'pinch' && touchState.dist > 5 && nd > 5) {
        camDistGoal = Math.max(8, Math.min(95, camDistGoal * (touchState.dist / nd)));
        camThetaGoal -= (na - touchState.ang) * 0.85;
      }
      touchState = { modo: 'pinch', dist: nd, ang: na, mov: true };
    }
  }, { passive: false });
  canvas.addEventListener('touchend', () => {
    touchState = null;
  }, { passive: true });
  window.addEventListener('mouseup', onMouseUp);
  window.addEventListener('resize', onResize);
  window.addEventListener('keydown', (e) => {
    if (pausado3D) return;
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) return;
    const k = e.key.toLowerCase();
    if (k === 'w' || k === 'arrowup') teclasPan.n = true;
    if (k === 's' || k === 'arrowdown') teclasPan.s = true;
    if (k === 'd' || k === 'arrowright') teclasPan.e = true;
    if (k === 'a' || k === 'arrowleft') teclasPan.o = true;
    if (k === 'q') teclasPan.ql = true;
    if (k === 'e') teclasPan.qr = true;
    if (k === '+' || k === '=') zoomRelativo(0.84);
    if (k === '-' || k === '_') zoomRelativo(1.18);
    if (k === '0' || k === 'r') recentrarMapa();
    if (['w','a','s','d','arrowup','arrowdown','arrowleft','arrowright'].includes(k)) e.preventDefault();
  });
  window.addEventListener('keyup', (e) => {
    const k = e.key.toLowerCase();
    if (k === 'w' || k === 'arrowup') teclasPan.n = false;
    if (k === 's' || k === 'arrowdown') teclasPan.s = false;
    if (k === 'd' || k === 'arrowright') teclasPan.e = false;
    if (k === 'a' || k === 'arrowleft') teclasPan.o = false;
    if (k === 'q') teclasPan.ql = false;
    if (k === 'e') teclasPan.qr = false;
  });

  window._setMostrarCiudades = (v) => { mostrarCiudades = v; };
  window._toggleVistaHorizontal = () => {
    camPhiGoal = camPhiGoal > 1.1 ? 0.35 : 1.38;
  };
  window._zoomIn = () => zoomRelativo(0.84);
  window._zoomOut = () => zoomRelativo(1.18);
  window._recentrar = () => recentrarMapa();
  window._seguirLider = () => seguirLider();
  window._seguirCiudad = () => seguirCiudad();
  window._orbitarIzq = () => orbitarRelativo(-0.35, 0);
  window._orbitarDer = () => orbitarRelativo(0.35, 0);

  // 7. Carga de estado
  if (opts.mapaData && opts.mapaData.mapa) {
    mapa = opts.mapaData.mapa;
    ancho = opts.mapaData.ancho || 96;
    alto = opts.mapaData.alto || 60;
    if (opts.mapaData.rios) rios3D = opts.mapaData.rios;
    if (opts.mapaData.biomas) biomas3D = opts.mapaData.biomas;
    if (opts.mapaData.elevacion) elevacion3D = opts.mapaData.elevacion;
    if (opts.mapaData.minerales_mapa) window.__ranukMinerales = opts.mapaData.minerales_mapa;
    if (opts.mapaData.subsuelo) establecerSubsuelo3D(opts.mapaData.subsuelo);
    if (opts.snapshotInicial) procesarSnapshot(opts.snapshotInicial);
  } else {
    cargarEstadoInicial();
  }
  if (!modoExterno3D) {
    conectarStream();
    setInterval(verificarActualizaciones, 5000);
  }

  lastFrameTime = performance.now();
  animFrameId3D = requestAnimationFrame(animate);
}

// ============================================================
// Cámara Orbital
// ============================================================
function actualizarPosCamara() {
  const x = camTarget.x + camDist * Math.sin(camPhi) * Math.cos(camTheta);
  const y = camTarget.y + camDist * Math.cos(camPhi);
  const z = camTarget.z + camDist * Math.sin(camPhi) * Math.sin(camTheta);
  camera.position.set(x, y, z);
  camera.lookAt(camTarget);
}

function onResize() {
  if (!renderer || !contenedorEl || !camera) return;
  const r = contenedorEl.getBoundingClientRect();
  const w = Math.max(10, Math.min(window.innerWidth || r.width, r.width));
  const h = Math.max(10, r.height);
  camera.aspect = w / h || 1;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h, false);
}

function onWheel(e) {
  if (pausado3D) return;
  e.preventDefault();
  const scale = e.deltaMode === 1 ? 26 : 1;
  const dx = e.deltaX * scale;
  const dy = e.deltaY * scale;

  // En trackpad: gesto horizontal con 2 dedos orbita o desplaza; pinch o rueda vertical hace zoom suave
  if (!e.ctrlKey && !e.altKey && Math.abs(dx) > 2 && Math.abs(dx) >= Math.abs(dy) * 0.5) {
    if (e.shiftKey) {
      camThetaGoal -= dx * 0.005;
    } else {
      panCamara(-dx * 0.9, -dy * 0.9);
    }
    return;
  }
  const cdy = Math.max(-110, Math.min(110, dy));
  const sens = e.ctrlKey ? 0.009 : 0.0024;
  camDistGoal *= Math.exp(cdy * sens);
  camDistGoal = Math.max(7, Math.min(95, camDistGoal));
}

function onDoubleClick(e) {
  if (pausado3D) return;
  const rect = renderer.domElement.getBoundingClientRect();
  mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
  mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
  const obj = entidadBajoCursor();
  if (obj) {
    enfocarBajoCursor();
    return;
  }
  raycaster.setFromCamera(mouse, camera);
  if (raycaster.ray.intersectPlane(groundPlane, groundHit)) {
    camTargetGoal.set(
      Math.max(0, Math.min(ancho || 64, groundHit.x)),
      0,
      Math.max(0, Math.min(alto || 40, groundHit.z))
    );
    camDistGoal = Math.max(12, Math.min(camDistGoal * 0.72, 26));
    seguirModo = null;
  }
}

function panCamara(dxPx, dyPx) {
  const panSpeed = camDist * 0.00125;
  const right = new THREE.Vector3();
  const forward = new THREE.Vector3();
  camera.getWorldDirection(forward);
  forward.y = 0;
  forward.normalize();
  right.crossVectors(forward, camera.up).normalize();
  camTargetGoal.addScaledVector(right, -dxPx * panSpeed);
  camTargetGoal.addScaledVector(forward, dyPx * panSpeed);
  camTargetGoal.x = Math.max(-5, Math.min((ancho || 64) + 5, camTargetGoal.x));
  camTargetGoal.z = Math.max(-5, Math.min((alto || 40) + 5, camTargetGoal.z));
  camTargetGoal.y = 0;
  seguirModo = null;
}

function onMouseDown(e) {
  if (pausado3D) return;
  dragMoved = false;
  if (e.button === 2 || e.button === 1 || (e.button === 0 && (e.shiftKey || e.altKey))) {
    // rotar / orbitar (también con Shift o Alt + arrastre en trackpad Mac)
    isRightDrag = true;
    isDragging = false;
    renderer.domElement.style.cursor = 'move';
  } else if (e.button === 0) {
    // pan fluido
    isDragging = true;
    isRightDrag = false;
    renderer.domElement.style.cursor = 'grabbing';
  }
  ultimoMouse.x = e.clientX;
  ultimoMouse.y = e.clientY;
}

function onMouseUp(e) {
  if (pausado3D) return;
  const wasDrag = dragMoved;
  const wasLeft = isDragging;
  isDragging = false;
  isRightDrag = false;
  if (renderer && renderer.domElement) renderer.domElement.style.cursor = 'grab';
  if (wasLeft && !wasDrag && e && e.button === 0) {
    enfocarBajoCursor();
  }
}

function onMouseMove(e) {
  const rect = renderer.domElement.getBoundingClientRect();
  mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
  mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

  if (isDragging) {
    const dx = e.clientX - ultimoMouse.x;
    const dy = e.clientY - ultimoMouse.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) dragMoved = true;
    panCamara(dx, dy);
    ultimoMouse.x = e.clientX;
    ultimoMouse.y = e.clientY;
    return;
  }

  if (isRightDrag) {
    const dx = e.clientX - ultimoMouse.x;
    const dy = e.clientY - ultimoMouse.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) dragMoved = true;
    camThetaGoal -= dx * 0.006;
    camPhiGoal = Math.max(0.12, Math.min(Math.PI / 2 - 0.02, camPhiGoal - dy * 0.006));
    ultimoMouse.x = e.clientX;
    ultimoMouse.y = e.clientY;
    return;
  }

  actualizarTooltip(e);
}

function entidadBajoCursor() {
  raycaster.setFromCamera(mouse, camera);
  const intersects = raycaster.intersectObjects(scene.children, true);
  for (const hit of intersects) {
    let obj = hit.object;
    while (obj && !obj.userData?.tipo) obj = obj.parent;
    if (obj && obj.userData?.tipo) return obj;
  }
  return null;
}

function enfocarBajoCursor() {
  const obj = entidadBajoCursor();
  if (!obj) return;
  const ud = obj.userData;
  const d = ud.data || {};
  const x = (d.x !== undefined ? d.x : obj.position.x);
  const z = (d.y !== undefined ? d.y : obj.position.z);
  camTargetGoal.set(x, 0, z);
  camDistGoal = Math.max(12, Math.min(camDistGoal, 28));
  seguirModo = null;
  // tooltip rico
  if (tooltipEl) {
    let html = '';
    if (ud.tipo === 'edificio') {
      const edad = d.edad ?? Math.floor(Math.max(0, (snap.tick - (d.k || 0)) / 24));
      html = '<div class="tt-titulo">🏛️ ' + String(d.t || '').toUpperCase() + (d.pat === 'en_obra' ? ' 🏗️' : '') + '</div>' +
        '<div class="tt-dato">Integridad: <b>' + (d.int ?? 100) + '%</b> · ' + (d.cond || 'impecable') + '</div>' +
        (d.pat ? '<div class="tt-dato">Carácter/Pátina: <b>' + d.pat + '</b></div>' : '') +
        (d.cl ? '<div class="tt-dato">Clan: ' + d.cl + '</div>' : '') +
        '<div class="tt-dato">Pos (' + d.x + ', ' + d.y + ') · Edad ' + edad + ' años</div>';
    } else if (ud.tipo === 'agente') {
      html = '<div class="tt-titulo">👤 ' + (d.n || 'Habitante') + (d.j ? ' 👑' : '') + (d.l ? ' ✨' : '') + '</div>' +
        '<div class="tt-dato">Oficio: <b>' + (d.o || '—') + '</b> · Acción: ' + (d.a || 'idle') + '</div>' +
        '<div class="tt-dato">🧠 IQ: <b>' + (d.iq ?? 48) + '</b> (' + (d.cog || 'practico') + ')' + (d.cl ? ' · ' + d.cl : '') + '</div>' +
        (d.muts && d.muts.length ? '<div class="tt-dato">🧬 ' + d.muts.join(', ') + '</div>' : '') +
        '<div class="tt-dato">Rasgo: ' + (d.g || '—') + ' · Energía ' + (d.e || 100) + '%</div>';
    } else if (ud.tipo === 'criatura') {
      html = '<div class="tt-titulo">' + (d.mar ? '🌊 ' : '🐾 ') + String(d.e || 'criatura').toUpperCase() + '</div>' +
        '<div class="tt-dato">Gen. ' + (d.gen || 1) + (d.mut ? ' · 🧬 ' + d.mut : '') + '</div>';
    } else if (ud.tipo === 'objeto_mundo') {
      html = '<div class="tt-titulo">🧭 ' + (d.nombre || d.tipo) + '</div>' +
        '<div class="tt-dato">Estado: <b>' + (d.estado || 'activo') + '</b></div>' +
        (d.carga ? '<div class="tt-dato">Carga: ' + d.carga + '</div>' : '');
    } else if (ud.tipo === 'visitante') {
      html = '<div class="tt-titulo">🌀 ' + (d.nombre || 'Visitante') + '</div>' +
        '<div class="tt-dato">' + (d.titulo || '') + ' · ' + (d.plano || '') + '</div>';
    }
    if (html) {
      tooltipEl.innerHTML = html;
      tooltipEl.style.opacity = 1;
    }
  }
}

function zoomRelativo(factor) {
  camDistGoal *= factor;
  camDistGoal = Math.max(8, Math.min(95, camDistGoal));
}

function recentrarMapa() {
  seguirModo = null;
  camTargetGoal.set((ancho || 64) / 2, 0, (alto || 40) / 2);
  camDistGoal = 38;
  camPhiGoal = Math.PI * 0.32;
  camThetaGoal = Math.PI * 0.25;
}

function seguirLider() {
  seguirModo = 'lider';
  const lider = (snap && snap.agentes || []).find(a => a.j);
  if (lider) {
    camTargetGoal.set(lider.x, 0, lider.y);
    camDistGoal = Math.min(camDistGoal, 24);
  }
}

function seguirCiudad() {
  seguirModo = 'ciudad';
  const ciudades = (snap && snap.lugares || []).filter(l => l.ciudad);
  if (!ciudades.length) return;
  // mayor obras o primera
  ciudades.sort((a, b) => (b.obras || 0) - (a.obras || 0));
  const c = ciudades[0];
  camTargetGoal.set(c.x || 0, 0, c.y || 0);
  camDistGoal = Math.min(camDistGoal, 32);
}

// ============================================================
// Red y SSE
// ============================================================
function actualizarEstadoConexion(vivo, texto) {
  const el = document.getElementById('estado');
  if (el) {
    el.className = vivo ? 'vivo' : 'muerto';
    el.textContent = texto || (vivo ? 'el mundo late' : 'reconectando');
  }
}

async function cargarEstadoInicial() {
  try {
    const res = await fetch('/api/state');
    const d = await res.json();
    if (d) {
      if (d.mapa) {
        mapa = d.mapa; ancho = d.ancho; alto = d.alto;
        camTargetGoal.set(ancho / 2, 0, alto / 2);
        camTarget.copy(camTargetGoal);
      }
      if (d.tick_segundos !== undefined) {
        msPorTick = d.tick_segundos > 0 ? d.tick_segundos * 1000 : 99999999;
        const preset = d.tick_segundos === 0 ? 'congelado' : d.tick_segundos <= 2 ? 'turbo' : d.tick_segundos <= 9 ? 'rapido' : 'normal';
        if (window.actualizarBotonesRitmo) window.actualizarBotonesRitmo(preset);
      }
      const lemaEl = document.getElementById('lema');
      if (lemaEl && d.dios) {
        lemaEl.textContent = 'bajo el dios ' + d.dios + ' y la ley de ' + (d.soberana || 'la naturaleza');
      }
      if (d.snapshot) {
        procesarSnapshot(d.snapshot);
      }
      actualizarEstadoConexion(true, 'el mundo late');
    }
  } catch (e) {
    console.error('Error cargando estado inicial:', e);
    actualizarEstadoConexion(false, 'reconectando');
  }
}

let es = null;
function conectarStream() {
  try {
    if (es) { try { es.close(); } catch(e){} }
    es = new EventSource('/stream');
    es.onopen = () => {
      actualizarEstadoConexion(true, 'el mundo late');
    };
    es.onmessage = (ev) => {
      try {
        const nuevo = JSON.parse(ev.data);
        procesarSnapshot(nuevo);
      } catch (e) {
        console.error('Error parseando SSE:', e);
      }
    };
    es.onerror = () => {
      actualizarEstadoConexion(false, 'reconectando');
      try { es.close(); } catch(e){}
      setTimeout(conectarStream, 2000);
    };
  } catch (e) {
    setTimeout(conectarStream, 2000);
  }
}

async function verificarActualizaciones() {
  const tiempoSinDatos = performance.now() - ultimoSnapRecibido;
  if (tiempoSinDatos > 12000) {
    try {
      const d = await (await fetch('/api/state')).json();
      if (d && d.snapshot) {
        if (!snap || d.snapshot.tick !== snap.tick) {
          if (d.mapa) { mapa = d.mapa; ancho = d.ancho; alto = d.alto; }
          procesarSnapshot(d.snapshot);
        }
        actualizarEstadoConexion(true, 'el mundo late');
      }
    } catch (e) {
      actualizarEstadoConexion(false, 'reconectando');
    }
  }
}

function procesarSnapshot(nuevo) {
  if (!nuevo) return;
  ultimoSnapRecibido = performance.now();
  snap = nuevo;
  tSnap = performance.now();

  const fTerreno = (snap.version_mapa || 0) + '|' + ((snap.caminos || []).length) + '|' + ((snap.calles || []).length) + '|' + ((snap.lugares || []).length) + '|' + Math.floor((snap.indice_saber || 0)/15);
  if (!terrenoListoV6 || fTerreno !== firmaTerrenoActual || (snap.version_mapa || 0) !== versionMapaActual) {
    firmaTerrenoActual = fTerreno;
    versionMapaActual = snap.version_mapa || 0;
    if (mapa) buildTerrain();
    else {
      fetch('/api/state').then(r => r.json()).then(d => {
        if (d.mapa) {
          mapa = d.mapa; ancho = d.ancho; alto = d.alto;
          if (d.elevacion) elevacion3D = d.elevacion;
          if (d.rios) rios3D = d.rios;
          if (d.biomas) biomas3D = d.biomas;
          buildTerrain();
        }
      }).catch(() => {});
    }
  }

  actualizarEdificios();
  actualizarCiudadesDetalles();
  actualizarAgentesSnapshot();
  actualizarCriaturasSnapshot();
  actualizarCaravanasSnapshot();
  actualizarEfectosCombate();
  actualizarLucesNocturnas();
  actualizarCielo();
  actualizarClima();

  // Geologia viva: si un evento nuevo llego en los cambios del snapshot,
  // pilar de luz + anillo + sacudida + aviso en pantalla.
  // Ojo: los eventos forzados por cola caen ANTES de que el tick avance,
  // asi que su tick puede repetir el del snapshot anterior: se deduplica
  // por clave (como hace la pagina 2D), no por comparar ticks.
  for (const c of (snap.cambios || [])) {
    const clave = (c.tick || 0) + ':' + c.tipo + ':' + JSON.stringify(c.puntos || c.centro || '');
    if (cambiosGeoVistos.has(clave)) continue;
    cambiosGeoVistos.add(clave);
    if (cambiosGeoVistos.size > 400) cambiosGeoVistos = new Set([...cambiosGeoVistos].slice(-200));
    disparaEfectoGeo(c);
    if (gestorFX3D && (c.tipo === 'meteorito' || c.tipo === 'desastre_mayor' || c.tipo === 'erupcion') && c.centro) {
      gestorFX3D.lanzarMeteorito(Number(c.centro[0]) || 32, Number(c.centro[1]) || 20);
    }
  }

  if (gestorObjetos3D) gestorObjetos3D.sincronizar(snap.objetos_mundo || []);
  if (gestorFX3D) gestorFX3D.sincronizarInteracciones(snap.interacciones || []);
  if (terreno3D && terrenoListoV6) {
    terreno3D.aplicarEstacion(snap.estacion_info || snap.estacion || 'primavera', hemiLight);
  } else {
    aplicarEstacion3D(snap.estacion || 'primavera', meshArboles, meshArbolesTop, hemiLight);
  }
  if (pbrLib) {
    const horaN = snap.hora_dia !== undefined ? snap.hora_dia : 12;
    const fNoche = (horaN >= 19 || horaN < 6) ? 1.0 : (horaN >= 17 || horaN < 8) ? 0.55 : 0.1;
    pbrLib.actualizarVentanasNocturnas(fNoche);
  }

  if (window.pintarHud) window.pintarHud(snap);

  const relojEl = document.getElementById('reloj');
  if (relojEl) {
    const hora = snap.hora_dia !== undefined ? snap.hora_dia : 12;
    const clima = snap.clima || 'despejado';
    const est = snap.estacion || 'primavera';
    const ICONO_EST = { primavera:'🌸 Primavera', verano:'☀️ Verano', otono:'🍂 Otoño', invierno:'❄️ Invierno' };
    const ICONO_CLIMA = { despejado:'☀️', nublado:'☁️', lluvia:'🌧', tormenta:'⛈', niebla:'🌫', calor:'🔥', helada:'❄️', viento:'🍃', aurora:'🌌' };
    const iconoHora = (hora >= 20 || hora < 6) ? '🌙' : (hora < 8 ? '🌅' : (hora >= 18 ? '🌇' : ''));
    const estInfo = snap.estacion_info;
    const estTxt = estInfo ? (estInfo.icono + ' ' + estInfo.nombre) : ((ICONO_EST[est] || '🌸'));
    relojEl.textContent = estTxt + ' · ' + (ICONO_CLIMA[clima] || '☀️') + ' ' + clima + ' ' + iconoHora + ' · Año ' + snap.anio;
  }
  actualizarHacesEventos3D();
}

function buildRivers3D() {
  if (!riosGroup) return;
  while (riosGroup.children.length) {
    const ch = riosGroup.children.pop();
    if (ch.geometry) ch.geometry.dispose();
    if (ch.material) ch.material.dispose();
  }
  if (!rios3D || !rios3D.length || !mapa) return;
  const matRio = new THREE.MeshBasicMaterial({ color: 0x4ad4ff, transparent: true, opacity: 0.84 });
  for (const rio of rios3D) {
    if (!rio || rio.length < 2) continue;
    // Filtrar rulos muy cerrados / zig-zags bruscos
    const limpios = [rio[0]];
    for (let i = 1; i < rio.length; i++) {
      const prev = limpios[limpios.length - 1];
      if (Math.hypot(rio[i][0] - prev[0], rio[i][1] - prev[1]) >= 0.9) limpios.push(rio[i]);
    }
    if (limpios.length < 2) continue;
    const pts = limpios.map(([rx, ry]) => {
      const ix = Math.max(0, Math.min(ancho - 1, Math.round(rx)));
      const iy = Math.max(0, Math.min(alto - 1, Math.round(ry)));
      const t = mapa[iy]?.[ix] ?? PASTO;
      return new THREE.Vector3(rx, (ALTURA_SUELO[t] || 0.4) + 0.055, ry);
    });
    const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal', 0.4);
    const segs = Math.max(20, pts.length * 4);
    // Re-proyectar puntos muestreados contra la altura real del terreno para que el río no flote
    const sampled = curve.getPoints(segs).map(p => {
      const ix = Math.max(0, Math.min(ancho - 1, Math.round(p.x)));
      const iy = Math.max(0, Math.min(alto - 1, Math.round(p.z)));
      const t = mapa[iy]?.[ix] ?? PASTO;
      p.y = (ALTURA_SUELO[t] || 0.4) + 0.05;
      return p;
    });
    const smooth = new THREE.CatmullRomCurve3(sampled);
    const tube = new THREE.TubeGeometry(smooth, segs, 0.13, 5, false);
    riosGroup.add(new THREE.Mesh(tube, matRio));
  }
}

function actualizarHacesEventos3D() {
  if (!eventos3DGroup || !snap) return;
  if (gestorEventosFuturos3D) {
    gestorEventosFuturos3D.sincronizar(snap, ancho, alto);
    for (const ch of (snap.cambios || []).slice(-6)) {
      const keyC = `${ch.tick}_${ch.tipo}_${(ch.centro || ch.puntos?.[0] || []).join(',')}`;
      if (cambiosAnimados3D.has(keyC)) continue;
      cambiosAnimados3D.add(keyC);
      if (cambiosAnimados3D.size > 200) cambiosAnimados3D.clear();
      const pt = ch.centro || (Array.isArray(ch.puntos) && ch.puntos[0]);
      if (!pt || pt.length < 2) continue;
      const cx = Number(pt[0]), cz = Number(pt[1]);
      const tipoP = (ch.tipo === 'upgrade' || ch.tipo === 'ciudad') ? 'moneda' : 'chispa';
      for (let k = 0; k < 5; k++) spawnParticulaCoC(cx + (Math.random() - 0.5) * 0.8, Math.max(0.6, _altura(cx, cz) + 0.5), cz + (Math.random() - 0.5) * 0.8, tipoP);
    }
    return;
  }
  while (eventos3DGroup.children.length) {
    const ch = eventos3DGroup.children.pop();
    if (ch.geometry) ch.geometry.dispose();
    if (ch.material) ch.material.dispose();
  }
  // 1) Haces verticales suaves para arcos narrativos activos
  for (const arc of (snap.arcos || []).slice(0, 6)) {
    const col = new THREE.Color(arc.color || '#9b7dff');
    const beam = new THREE.Mesh(
      new THREE.CylinderGeometry(0.06, 0.42, 6.2, 10, 1, true),
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.22, side: THREE.DoubleSide })
    );
    beam.position.set(arc.x, 3.5, arc.y);
    eventos3DGroup.add(beam);
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(0.6, 0.88, 20),
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.58, side: THREE.DoubleSide })
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(arc.x, 0.55, arc.y);
    eventos3DGroup.add(ring);
  }
  // 2) Arcos parabólicos 3D para vectores de comercio, migración, alianza y guerra
  const vecs = (snap.vectores || []).filter(v => v.x1 !== v.x2 || v.y1 !== v.y2).slice(-10);
  for (const v of vecs) {
    const dist = Math.hypot(v.x2 - v.x1, v.y2 - v.y1);
    if (dist < 2.0) continue;
    const hArc = Math.min(7.5, 1.4 + dist * 0.18);
    const p0 = new THREE.Vector3(v.x1, 0.7, v.y1);
    const pm = new THREE.Vector3((v.x1 + v.x2) / 2, hArc, (v.y1 + v.y2) / 2);
    const p1 = new THREE.Vector3(v.x2, 0.7, v.y2);
    const curve = new THREE.QuadraticBezierCurve3(p0, pm, p1);
    const tube = new THREE.TubeGeometry(curve, 18, v.tipo === 'guerra' ? 0.08 : 0.055, 5, false);
    const mat = new THREE.MeshBasicMaterial({
      color: new THREE.Color(v.color || '#e8b856'),
      transparent: true,
      opacity: v.tipo === 'guerra' ? 0.72 : 0.52,
    });
    eventos3DGroup.add(new THREE.Mesh(tube, mat));
  }
  // 3) Halos luminosos 3D sobre Gobernante actual y Leyendas vivas
  for (const a of (snap.agentes || [])) {
    if (!a.j && !a.l) continue;
    const col = a.j ? 0xffd75e : 0xb993ff;
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(0.42, 0.62, 18),
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.85, side: THREE.DoubleSide })
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(a.x, 0.58, a.y);
    eventos3DGroup.add(ring);
  }
  // 4) Visitantes de Otro Plano (entidad flotante etérea con doble anillo orbital + haz)
  for (const v of (snap.visitantes || [])) {
    const col = new THREE.Color(v.color || '#5ce1ff');
    const grpV = new THREE.Group();
    grpV.position.set(v.x, 1.55, v.y);
    grpV.userData.esVisitante = true;

    const nucleo = new THREE.Mesh(
      new THREE.OctahedronGeometry(0.42, 0),
      new THREE.MeshBasicMaterial({ color: col })
    );
    const aro1 = new THREE.Mesh(
      new THREE.TorusGeometry(0.75, 0.045, 6, 24),
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.9 })
    );
    aro1.rotation.x = Math.PI / 3;
    const aro2 = new THREE.Mesh(
      new THREE.TorusGeometry(0.95, 0.032, 6, 24),
      new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.65 })
    );
    aro2.rotation.y = Math.PI / 3;
    const haz = new THREE.Mesh(
      new THREE.CylinderGeometry(0.10, 0.55, 8.5, 10, 1, true),
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.22, side: THREE.DoubleSide })
    );
    haz.position.y = 3.2;
    grpV.add(nucleo, aro1, aro2, haz);
    grpV.traverse((node) => {
      node.userData = Object.assign(node.userData || {}, { tipo: 'visitante', data: v });
    });
    grpV.userData.esVisitante = true;
    eventos3DGroup.add(grpV);
  }
  // 5) Fenómenos globales activos: anillos atmosféricos celestes sobre el continente
  for (let i = 0; i < (snap.fenomenos || []).slice(0, 3).length; i++) {
    const f = snap.fenomenos[i];
    const colF = new THREE.Color(f.color || (i % 2 === 0 ? '#a87bff' : '#5ce1ff'));
    const haloF = new THREE.Mesh(
      new THREE.TorusGeometry(6.5 + i * 3.2, 0.08, 6, 36),
      new THREE.MeshBasicMaterial({ color: colF, transparent: true, opacity: 0.36 })
    );
    haloF.rotation.x = Math.PI / 2;
    haloF.position.set((ancho || 64) * 0.5, 7.8 + i * 1.1, (alto || 40) * 0.5);
    haloF.userData.esFenomeno = true;
    eventos3DGroup.add(haloF);
  }
  // 6) Cambios recientes (upgrades, obras nuevas, reverdecer, criaturas): chispas/monedas en vivo
  for (const ch of (snap.cambios || []).slice(-6)) {
    const keyC = `${ch.tick}_${ch.tipo}_${(ch.centro || ch.puntos?.[0] || []).join(',')}`;
    if (cambiosAnimados3D.has(keyC)) continue;
    cambiosAnimados3D.add(keyC);
    if (cambiosAnimados3D.size > 200) cambiosAnimados3D.clear();
    const pt = ch.centro || (Array.isArray(ch.puntos) && ch.puntos[0]);
    if (!pt || pt.length < 2) continue;
    const cx = Number(pt[0]), cz = Number(pt[1]);
    const tipoP = (ch.tipo === 'upgrade' || ch.tipo === 'ciudad') ? 'moneda' : 'chispa';
    for (let k = 0; k < 5; k++) spawnParticulaCoC(cx + (Math.random() - 0.5) * 0.8, 1.1, cz + (Math.random() - 0.5) * 0.8, tipoP);
  }
}

// ============================================================
// Terreno y Obras
// ============================================================
function buildTerrain() {
  if (!mapa || !ancho || !alto) return;
  if (terreno3D) {
    terreno3D.construir(mapa, elevacion3D, biomas3D, rios3D, snap, calidad3D);
    terrenoListoV6 = true;
    return;
  }

  for (const k of Object.keys(meshesTerreno)) {
    scene.remove(meshesTerreno[k]);
    meshesTerreno[k].dispose();
  }
  meshesTerreno = {};
  if (meshAgua) { scene.remove(meshAgua); meshAgua.dispose(); meshAgua = null; }
  if (meshOceanoInf) { scene.remove(meshOceanoInf); meshOceanoInf.geometry.dispose(); meshOceanoInf.material.dispose(); meshOceanoInf = null; }
  if (meshArboles) { scene.remove(meshArboles); meshArboles.dispose(); meshArboles = null; }
  if (meshArbolesTop) { scene.remove(meshArbolesTop); meshArbolesTop.dispose(); meshArbolesTop = null; }
  if (meshTroncos) { scene.remove(meshTroncos); meshTroncos.dispose(); meshTroncos = null; }
  if (meshMontanasPicos) { scene.remove(meshMontanasPicos); meshMontanasPicos.dispose(); meshMontanasPicos = null; }
  if (meshMontanasBase) { scene.remove(meshMontanasBase); meshMontanasBase.dispose(); meshMontanasBase = null; }
  if (meshMontanasNieve) { scene.remove(meshMontanasNieve); meshMontanasNieve.dispose(); meshMontanasNieve = null; }
  if (meshCaminos) { scene.remove(meshCaminos); meshCaminos.dispose(); meshCaminos = null; }
  if (meshCalles) { scene.remove(meshCalles); meshCalles.dispose(); meshCalles = null; }
  if (meshPlazas) { scene.remove(meshPlazas); meshPlazas.dispose(); meshPlazas = null; }

  const conteos = {};
  let totalBosques = 0, totalMontanas = 0;
  for (let y = 0; y < alto; y++) {
    for (let x = 0; x < ancho; x++) {
      const t = mapa[y][x];
      conteos[t] = (conteos[t] || 0) + 1;
      if (t === BOSQUE) totalBosques++;
      if (t === MONTANA) totalMontanas++;
    }
  }

  const matTerreno = {};
  for (const t of [ARENA, PASTO, BOSQUE, PIEDRA, MONTANA]) {
    matTerreno[t] = new THREE.MeshLambertMaterial({ color: 0xffffff });
  }

  const dummy = new THREE.Object3D();
  for (const t of [ARENA, PASTO, BOSQUE, PIEDRA, MONTANA]) {
    const count = conteos[t] || 0;
    if (count === 0) continue;
    const mesh = new THREE.InstancedMesh(geoBox, matTerreno[t], count);
    let idx = 0;
    for (let y = 0; y < alto; y++) {
      for (let x = 0; x < ancho; x++) {
        if (mapa[y][x] !== t) continue;
        const h = ALTURA_SUELO[t];
        dummy.position.set(x, h / 2, y);
        dummy.scale.set(1, h, 1);
        dummy.updateMatrix();
        mesh.setMatrixAt(idx, dummy.matrix);
        mesh.setColorAt(idx, new THREE.Color(colorParaTile(t, x, y)));
        idx++;
      }
    }
    mesh.instanceMatrix.needsUpdate = true;
    mesh.instanceColor.needsUpdate = true;
    scene.add(mesh);
    meshesTerreno[t] = mesh;
  }

  aguaCount = conteos[AGUA] || 0;
  if (aguaCount > 0) {
    const matAgua = new THREE.MeshLambertMaterial({ color: 0x1f7ca8, transparent: true, opacity: 0.82 });
    meshAgua = new THREE.InstancedMesh(geoAgua, matAgua, aguaCount);
    let idx = 0;
    for (let y = 0; y < alto; y++) {
      for (let x = 0; x < ancho; x++) {
        if (mapa[y][x] !== AGUA) continue;
        dummy.position.set(x, 0.12, y);
        dummy.scale.set(1, 0.24, 1);
        dummy.updateMatrix();
        meshAgua.setMatrixAt(idx, dummy.matrix);
        idx++;
      }
    }
    meshAgua.instanceMatrix.needsUpdate = true;
    scene.add(meshAgua);
  }
  // Plano oceánico extendido para fundir el continente en el horizonte con niebla
  const geoMarInf = new THREE.PlaneGeometry(520, 520);
  const matMarInf = new THREE.MeshLambertMaterial({ color: 0x165e88 });
  meshOceanoInf = new THREE.Mesh(geoMarInf, matMarInf);
  meshOceanoInf.rotation.x = -Math.PI / 2;
  meshOceanoInf.position.set(ancho / 2, 0.20, alto / 2);
  scene.add(meshOceanoInf);

  if (totalBosques > 0) {
    // Bosques estilo CoC: tronco de madera + doble copa frondosa en capas
    const geoTronco = new THREE.CylinderGeometry(0.08, 0.11, 0.42, 6);
    const matTronco = new THREE.MeshLambertMaterial({ color: 0x6b4423 });
    const geoCopa1 = new THREE.ConeGeometry(0.46, 0.72, 7);
    const geoCopa2 = new THREE.ConeGeometry(0.34, 0.62, 7);
    const matCopa = new THREE.MeshLambertMaterial({ color: 0xffffff });
    meshTroncos = new THREE.InstancedMesh(geoTronco, matTronco, totalBosques);
    meshArboles = new THREE.InstancedMesh(geoCopa1, matCopa, totalBosques);
    meshArbolesTop = new THREE.InstancedMesh(geoCopa2, matCopa, totalBosques);
    let idx = 0;
    const tonosBosque = [0x359e48, 0x48be5a, 0x2b8540, 0x65bc4a, 0x3ea852];
    for (let y = 0; y < alto; y++) {
      for (let x = 0; x < ancho; x++) {
        if (mapa[y][x] !== BOSQUE) continue;
        const r = hash(x, y, 9);
        const r2 = hash(x, y, 17);
        const ox = x + (r2 - 0.5) * 0.22;
        const oz = y + (r - 0.5) * 0.22;
        const sc = 0.84 + r * 0.36;
        const baseY = ALTURA_SUELO[BOSQUE];

        dummy.position.set(ox, baseY + 0.18 * sc, oz);
        dummy.rotation.set(0, r * Math.PI, 0);
        dummy.scale.set(sc, sc, sc);
        dummy.updateMatrix();
        meshTroncos.setMatrixAt(idx, dummy.matrix);

        dummy.position.set(ox, baseY + 0.56 * sc, oz);
        dummy.rotation.set(0, r2 * Math.PI * 2, 0);
        dummy.scale.set(sc, sc * 1.05, sc);
        dummy.updateMatrix();
        meshArboles.setMatrixAt(idx, dummy.matrix);

        dummy.position.set(ox, baseY + 0.96 * sc, oz);
        dummy.rotation.set(0, r * Math.PI * 2, 0);
        dummy.scale.set(sc * 0.92, sc, sc * 0.92);
        dummy.updateMatrix();
        meshArbolesTop.setMatrixAt(idx, dummy.matrix);

        const c1 = new THREE.Color(tonosBosque[Math.floor(r2 * tonosBosque.length) % tonosBosque.length]);
        const c2 = c1.clone().offsetHSL(0.01, 0.05, 0.08);
        meshArboles.setColorAt(idx, c1);
        meshArbolesTop.setColorAt(idx, c2);
        idx++;
      }
    }
    dummy.rotation.set(0, 0, 0);
    meshTroncos.instanceMatrix.needsUpdate = true;
    meshArboles.instanceMatrix.needsUpdate = true;
    meshArboles.instanceColor.needsUpdate = true;
    meshArbolesTop.instanceMatrix.needsUpdate = true;
    meshArbolesTop.instanceColor.needsUpdate = true;
    scene.add(meshTroncos, meshArboles, meshArbolesTop);
  }

  if (totalMontanas > 0) {
    // Cordilleras orgánicas multi-pico: contrafuertes rocosos + pico escarpado + casquete de nieve separado
    const geoBase = new THREE.DodecahedronGeometry(0.68, 0);
    const geoPico = new THREE.ConeGeometry(0.84, 1.0, 7);
    const geoNieve = new THREE.ConeGeometry(0.36, 0.42, 7);
    const matRoca = new THREE.MeshLambertMaterial({ color: 0xffffff });
    const matNieve = new THREE.MeshLambertMaterial({ color: 0xffffff });
    meshMontanasBase = new THREE.InstancedMesh(geoBase, matRoca, totalMontanas * 2);
    meshMontanasPicos = new THREE.InstancedMesh(geoPico, matRoca, totalMontanas);
    meshMontanasNieve = new THREE.InstancedMesh(geoNieve, matNieve, totalMontanas);

    let idx = 0, bIdx = 0, nIdx = 0;
    for (let y = 0; y < alto; y++) {
      for (let x = 0; x < ancho; x++) {
        if (mapa[y][x] !== MONTANA) continue;
        // Contar vecinos montaña: las cumbres centrales de la cordillera se elevan mucho más
        let vecM = 0;
        for (const [dx, dy] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[-1,-1],[1,-1],[-1,1]]) {
          if (mapa[y + dy]?.[x + dx] === MONTANA) vecM++;
        }
        const r = hash(x, y, 23);
        const r2 = hash(x, y, 31);
        const r3 = hash(x, y, 47);
        const esVolcan = biomas3D?.[y]?.[x] === 'volcan';
        const altPico = 1.15 + vecM * 0.24 + r * 1.15;
        const baseY = ALTURA_SUELO[MONTANA] - 0.15;
        const ox = x + (r2 - 0.5) * 0.24;
        const oz = y + (r3 - 0.5) * 0.24;

        // 2 contrafuertes rocosos irregulares que funden la cordillera
        for (let k = 0; k < 2; k++) {
          const ang = r * Math.PI * 2 + k * 2.7;
          dummy.position.set(x + Math.cos(ang) * 0.34, baseY + 0.32 + k * 0.18, y + Math.sin(ang) * 0.34);
          dummy.rotation.set(r2 * 0.4, ang, r3 * 0.4);
          dummy.scale.set(0.85 + r * 0.45, 0.55 + altPico * 0.28, 0.85 + r2 * 0.45);
          dummy.updateMatrix();
          meshMontanasBase.setMatrixAt(bIdx, dummy.matrix);
          meshMontanasBase.setColorAt(bIdx, new THREE.Color(esVolcan ? 0x453b42 : (k === 0 ? 0x5c6472 : 0x6c7584)));
          bIdx++;
        }

        // Pico principal facetado
        dummy.position.set(ox, baseY + altPico * 0.48, oz);
        dummy.rotation.set(0, r2 * Math.PI * 2, 0);
        dummy.scale.set(0.95 + r * 0.42, altPico, 0.92 + r3 * 0.42);
        dummy.updateMatrix();
        meshMontanasPicos.setMatrixAt(idx, dummy.matrix);
        const colLadera = esVolcan ? 0x50424a : (vecM >= 5 ? 0x707a8a : 0x636c7a);
        meshMontanasPicos.setColorAt(idx, new THREE.Color(colLadera));
        idx++;

        // Casquete de nieve SOLO en la cima de picos altos (o lava brillante en volcanes)
        if (altPico > 1.85 || esVolcan) {
          dummy.position.set(ox, baseY + altPico * 0.84, oz);
          dummy.rotation.set(0, r2 * Math.PI * 2, 0);
          dummy.scale.set(0.92 + r * 0.32, altPico * 0.42, 0.90 + r3 * 0.32);
          dummy.updateMatrix();
          meshMontanasNieve.setMatrixAt(nIdx, dummy.matrix);
          meshMontanasNieve.setColorAt(nIdx, new THREE.Color(esVolcan ? 0xff5a20 : 0xf2f7ff));
          nIdx++;
        }
      }
    }
    dummy.rotation.set(0, 0, 0);
    meshMontanasBase.count = bIdx;
    meshMontanasPicos.count = idx;
    meshMontanasNieve.count = nIdx;
    meshMontanasBase.instanceMatrix.needsUpdate = true;
    meshMontanasBase.instanceColor.needsUpdate = true;
    meshMontanasPicos.instanceMatrix.needsUpdate = true;
    meshMontanasPicos.instanceColor.needsUpdate = true;
    meshMontanasNieve.instanceMatrix.needsUpdate = true;
    meshMontanasNieve.instanceColor.needsUpdate = true;
    scene.add(meshMontanasBase, meshMontanasPicos, meshMontanasNieve);
  }

  const caminos = (snap && snap.caminos) || [];
  if (caminos.length > 0) {
    const matCamino = new THREE.MeshLambertMaterial({ color: 0xd4b878 });
    meshCaminos = new THREE.InstancedMesh(geoPlanoTile, matCamino, caminos.length);
    let idx = 0;
    for (const [x, y] of caminos) {
      if (!mapa[y] || mapa[y][x] === AGUA) continue;
      dummy.position.set(x, ALTURA_SUELO[mapa[y][x]] + 0.015, y);
      dummy.scale.set(0.92, 1, 0.92);
      dummy.updateMatrix();
      meshCaminos.setMatrixAt(idx, dummy.matrix);
      idx++;
    }
    meshCaminos.count = idx;
    meshCaminos.instanceMatrix.needsUpdate = true;
    scene.add(meshCaminos);
  }

  const calles = (snap && snap.calles) || [];
  if (calles.length > 0) {
    const matCalle = new THREE.MeshLambertMaterial({ color: 0x9aa0aa });
    meshCalles = new THREE.InstancedMesh(geoPlanoTile, matCalle, calles.length);
    let idx = 0;
    for (const [x, y] of calles) {
      if (!mapa[y] || mapa[y][x] === AGUA) continue;
      dummy.position.set(x, ALTURA_SUELO[mapa[y][x]] + 0.024, y);
      dummy.scale.set(0.95, 1, 0.95);
      dummy.updateMatrix();
      meshCalles.setMatrixAt(idx, dummy.matrix);
      idx++;
    }
    meshCalles.count = idx;
    meshCalles.instanceMatrix.needsUpdate = true;
    scene.add(meshCalles);
  }
  buildRivers3D();

  const ciudades = ((snap && snap.lugares) || []).filter(l => l.ciudad && !l.caida);
  if (ciudades.length > 0) {
    const matPlaza = new THREE.MeshLambertMaterial({ color: 0xe8d9a8 });
    meshPlazas = new THREE.InstancedMesh(geoPlanoTile, matPlaza, ciudades.length);
    let idx = 0;
    for (const l of ciudades) {
      if (!mapa[l.y] || mapa[l.y][l.x] === AGUA) continue;
      dummy.position.set(l.x, ALTURA_SUELO[mapa[l.y][l.x]] + 0.032, l.y);
      dummy.scale.set(1.5, 1, 1.5);
      dummy.updateMatrix();
      meshPlazas.setMatrixAt(idx, dummy.matrix);
      idx++;
    }
    meshPlazas.count = idx;
    meshPlazas.instanceMatrix.needsUpdate = true;
    scene.add(meshPlazas);
  }
}

// ============================================================
// Detalles Urbanos, Bastiones y Estandartes por Ciudad
// ============================================================
function actualizarCiudadesDetalles() {
  while (ciudadesDetallesGroup.children.length > 0) {
    const obj = ciudadesDetallesGroup.children[0];
    ciudadesDetallesGroup.remove(obj);
    if (obj.geometry) obj.geometry.dispose();
  }
  // no vaciar banderasOndeantes aquí: actualizarEdificios ya lo hizo y añadió estandartes de obras

  if (!snap || !snap.lugares) return;
  const ciudades = snap.lugares.filter(l => l.ciudad && !l.caida);

  for (const l of ciudades) {
    const sH = ALTURA_SUELO[mapa?.[l.y]?.[l.x] ?? PASTO];
    const col = colorHeraldico(l.nombre);
    const obras = l.obras || 0;
    const esMetropoli = obras > 35;
    const esCiudadMedia = obras > 15 && !esMetropoli;

    // Mástil y estandarte heráldico
    const mastil = new THREE.Mesh(
      new THREE.CylinderGeometry(0.03, 0.04, 2.2, 6),
      new THREE.MeshLambertMaterial({ color: 0x4a3420 })
    );
    mastil.position.set(l.x, sH + 1.1, l.y);
    ciudadesDetallesGroup.add(mastil);

    const bandera = new THREE.Mesh(
      new THREE.PlaneGeometry(0.48, 0.32),
      new THREE.MeshLambertMaterial({ color: col, side: THREE.DoubleSide, emissive: col, emissiveIntensity: 0.15 })
    );
    bandera.position.set(l.x + 0.24, sH + 1.9, l.y);
    ciudadesDetallesGroup.add(bandera);
    banderasOndeantes.push(bandera);

    if (esMetropoli) {
      const bastionMat = new THREE.MeshLambertMaterial({ color: 0x606570 });
      const copaMat = new THREE.MeshLambertMaterial({ color: col });
      for (const [bx, bz] of [[-0.85, -0.85], [0.85, -0.85], [-0.85, 0.85], [0.85, 0.85]]) {
        const b = new THREE.Mesh(new THREE.CylinderGeometry(0.20, 0.24, 0.90, 8), bastionMat);
        b.position.set(l.x + bx, sH + 0.45, l.y + bz);
        ciudadesDetallesGroup.add(b);

        const alm = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.20, 0.18, 8), copaMat);
        alm.position.set(l.x + bx, sH + 0.95, l.y + bz);
        ciudadesDetallesGroup.add(alm);
      }
    } else if (esCiudadMedia) {
      const estela = new THREE.Mesh(new THREE.BoxGeometry(0.30, 0.75, 0.30), new THREE.MeshLambertMaterial({ color: 0x9fa4ae }));
      estela.position.set(l.x - 0.5, sH + 0.375, l.y - 0.5);
      ciudadesDetallesGroup.add(estela);
    }
  }
}

// ============================================================
// Generador Procedural Universal de Obras y Estructuras 3D
// ============================================================
const edificiosMap = new Map();

function actualizarEdificios() {
  const edis = (snap && snap.edificios) || [];
  const activos = new Set();
  const saber = (snap && (snap.indice_saber || 0)) || 0;

  aspasMolinos.length = 0;
  ruedasAgua.length = 0;
  barcosPuerto.length = 0;
  halosDivinos.length = 0;
  banderasOndeantes.length = 0;
  cristalesFlotantes.length = 0;
  anillosResonancia.length = 0;
  chimeneasActivas.length = 0;

  for (const e of edis) {
    const key = e.x + ',' + e.y;
    activos.add(key);
    let grp = edificiosMap.get(key);
    const esNuevo = !grp;
    const cambio = grp && (
      grp.userData.tipoEdificio !== e.t ||
      grp.userData.estiloEdificio !== (e.s || '') ||
      (grp.userData.nivel && Number(e.lv || 1) !== grp.userData.nivel) ||
      grp.userData.condicion !== (e.cond || 'impecable') ||
      grp.userData.patina !== (e.pat || '')
    );
    if (esNuevo || cambio) {
      if (grp) edificiosGroup.remove(grp);
      grp = pbrLib ? crearEdificioPBR(e, saber, pbrLib, colorHeraldico, hash, hashInt) : crearEdificioProceduralUniversal(e, saber);
      edificiosGroup.add(grp);
      edificiosMap.set(key, grp);
      if (!primeraCargaEdificios && resortes) {
        resortes.activarPopConstruccion(grp);
      }
    }
    const sueloH = Math.max(0.48, _altura(e.x, e.y));
    grp.position.set(e.x, sueloH, e.y);
    shadowDirty = true;

    if (grp.userData.aspasMolino) aspasMolinos.push(grp.userData.aspasMolino);
    if (grp.userData.ruedaAgua) ruedasAgua.push(grp.userData.ruedaAgua);
    if (grp.userData.barco) barcosPuerto.push(grp.userData.barco);
    if (grp.userData.haloDivino) halosDivinos.push(grp.userData.haloDivino);
    if (grp.userData.bandera) banderasOndeantes.push(grp.userData.bandera);
    if (grp.userData.cristal) cristalesFlotantes.push(grp.userData.cristal);
    if (grp.userData.anillo) anillosResonancia.push(grp.userData.anillo);
    if (grp.userData.chimeneaPos) {
      chimeneasActivas.push({
        x: e.x + grp.userData.chimeneaPos.x * (grp.scale.x || 1),
        y: sueloH + grp.userData.chimeneaPos.y * (grp.scale.y || 1),
        z: e.y + grp.userData.chimeneaPos.z * (grp.scale.z || 1),
      });
    }
  }
  primeraCargaEdificios = false;

  for (const [key, grp] of edificiosMap) {
    if (!activos.has(key)) {
      edificiosGroup.remove(grp);
      edificiosMap.delete(key);
    }
  }
}


function sombraSuelo(grp, radio = 0.55, opacidad = 0.28) {
  const disc = new THREE.Mesh(
    new THREE.CircleGeometry(radio, 16),
    new THREE.MeshBasicMaterial({ color: 0x1a2018, transparent: true, opacity: opacidad, depthWrite: false })
  );
  disc.rotation.x = -Math.PI / 2;
  disc.position.y = 0.02;
  grp.add(disc);
  return disc;
}

function techoThatch(w, h, col) {
  const techo = new THREE.Mesh(new THREE.ConeGeometry(w, h, 4), new THREE.MeshLambertMaterial({ color: col }));
  techo.rotation.y = Math.PI / 4;
  return techo;
}

function chimenea(grp, x, y, z, h = 0.35) {
  const ch = new THREE.Mesh(new THREE.BoxGeometry(0.12, h, 0.12), new THREE.MeshLambertMaterial({ color: 0x6a6e78 }));
  ch.position.set(x, y, z);
  const humo = new THREE.Mesh(new THREE.SphereGeometry(0.06, 6, 6), new THREE.MeshBasicMaterial({ color: 0xcccccc, transparent: true, opacity: 0.35 }));
  humo.position.set(x, y + h * 0.55, z);
  grp.add(ch, humo);
}

function bannerHeral(grp, col, x = 0.42, y = 0.85) {
  const asta = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.7, 5), new THREE.MeshLambertMaterial({ color: 0x5a3e28 }));
  asta.position.set(x, y - 0.15, 0.35);
  const tela = new THREE.Mesh(new THREE.PlaneGeometry(0.22, 0.28), new THREE.MeshLambertMaterial({ color: col, side: THREE.DoubleSide }));
  tela.position.set(x + 0.12, y, 0.35);
  grp.add(asta, tela);
  grp.userData.bandera = tela;
}

function crearEdificioProceduralUniversal(e, saber) {
  const grp = new THREE.Group();
  const nombre = (e.t || 'choza').toLowerCase();
  const estilo = (e.s || '').toLowerCase();
  const clave = estilo || nombre;
  grp.userData = { tipo: 'edificio', data: e, tipoEdificio: e.t, estiloEdificio: estilo };

  const r0 = hash(e.x, e.y, 0);
  const r1 = hash(e.x, e.y, 1);
  const r2 = hash(e.x, e.y, 2);
  const r3 = hash(e.x, e.y, 3);
  const r4 = hash(e.x, e.y, 4);
  const r5 = hash(e.x, e.y, 5);

  const colHeral = colorHeraldico(nombre);
  const colMuro = PALETA_MUROS[hashInt(e.x, e.y, 10) % PALETA_MUROS.length];
  const colTecho = PALETA_TECHOS[hashInt(e.x, e.y, 11) % PALETA_TECHOS.length];

  // 1. ARCOS, PUERTAS Y SISTEMAS DE ARISTAS
  if (/arco|puerta|portal|arista/.test(clave)) {
    const matCol = new THREE.MeshLambertMaterial({ color: colMuro });
    const col1 = new THREE.Mesh(new THREE.BoxGeometry(0.18, 1.2, 0.18), matCol);
    col1.position.set(-0.30, 0.60, 0);
    const col2 = new THREE.Mesh(new THREE.BoxGeometry(0.18, 1.2, 0.18), matCol);
    col2.position.set(0.30, 0.60, 0);
    const arcoSup = new THREE.Mesh(new THREE.BoxGeometry(0.78, 0.20, 0.22), new THREE.MeshLambertMaterial({ color: colTecho }));
    arcoSup.position.set(0, 1.25, 0);
    grp.add(col1, col2, arcoSup);

    // Orbe o Vórtice místico central
    const vortice = new THREE.Mesh(
      new THREE.TorusGeometry(0.20, 0.04, 6, 12),
      new THREE.MeshBasicMaterial({ color: colHeral, transparent: true, opacity: 0.85 })
    );
    vortice.position.set(0, 0.70, 0);
    grp.add(vortice);
    grp.userData.anillo = vortice;
  }
  // 2. PILARES, COLUMNAS, PALOS Y TÓTEMS
  else if (/pilar|palo|columna|monolito|estela|vara|totem|tótem/.test(clave)) {
    const altPilar = 1.3 + r0 * 0.9;
    const baseP = new THREE.Mesh(new THREE.BoxGeometry(0.40, 0.25, 0.40), new THREE.MeshLambertMaterial({ color: colMuro }));
    baseP.position.set(0, 0.125, 0);
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.18, altPilar, 6), new THREE.MeshLambertMaterial({ color: colMuro }));
    shaft.position.set(0, 0.25 + altPilar / 2, 0);
    const cap = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.15, 0.36), new THREE.MeshLambertMaterial({ color: colTecho }));
    cap.position.set(0, 0.25 + altPilar + 0.075, 0);
    grp.add(baseP, shaft, cap);

    // Cristal flotante en la cúspide
    const gema = new THREE.Mesh(
      new THREE.OctahedronGeometry(0.16),
      new THREE.MeshBasicMaterial({ color: colHeral })
    );
    gema.position.set(0, 0.25 + altPilar + 0.32, 0);
    grp.add(gema);
    grp.userData.cristal = gema;
  }
  // 3. CRISTALES, DIAMANTES, GEMAS, LUMINARIAS Y RESPLANDOR
  else if (/cristal|diamante|gema|luminaria|luminosa|ceniza|resplandor|estrella|luz|geoda/.test(clave)) {
    const pedestal = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.42, 0.35, 6), new THREE.MeshLambertMaterial({ color: 0x2d3748 }));
    pedestal.position.set(0, 0.175, 0);
    grp.add(pedestal);

    const geoGema = r0 > 0.5 ? new THREE.OctahedronGeometry(0.38) : new THREE.IcosahedronGeometry(0.35);
    const cristal = new THREE.Mesh(
      geoGema,
      new THREE.MeshBasicMaterial({ color: colHeral, transparent: true, opacity: 0.90 })
    );
    cristal.position.set(0, 0.85, 0);
    grp.add(cristal);
    grp.userData.cristal = cristal;

    // Halo místico
    const halo = new THREE.Mesh(new THREE.TorusGeometry(0.48, 0.03, 6, 16), new THREE.MeshBasicMaterial({ color: colHeral, transparent: true, opacity: 0.5 }));
    halo.position.set(0, 0.85, 0);
    halo.rotation.x = Math.PI / 2;
    grp.add(halo);
    grp.userData.anillo = halo;
  }
  // 4. PIRÁMIDES, ZIGURATS Y PILAS SAGRADAS
  else if (/pirámide|piramide|zigurat|ziggurat|pila|altar/.test(clave)) {
    const niv1 = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.30, 0.92), new THREE.MeshLambertMaterial({ color: colMuro }));
    niv1.position.set(0, 0.15, 0);
    const niv2 = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.28, 0.68), new THREE.MeshLambertMaterial({ color: colMuro }));
    niv2.position.set(0, 0.44, 0);
    const niv3 = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.25, 0.44), new THREE.MeshLambertMaterial({ color: colMuro }));
    niv3.position.set(0, 0.70, 0);
    const apex = new THREE.Mesh(new THREE.ConeGeometry(0.24, 0.35, 4), new THREE.MeshLambertMaterial({ color: colTecho, emissive: 0x332200 }));
    apex.position.set(0, 0.98, 0);
    apex.rotation.y = Math.PI / 4;
    grp.add(niv1, niv2, niv3, apex);
  }
  // 5. COLISEOS, TEATROS Y ARENAS
  else if (/coliseo|teatro|arena|círculo|circulo|anfiteatro|agora|ágora/.test(clave)) {
    const paredCirc = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.48, 0.65, 8, 1, true), new THREE.MeshLambertMaterial({ color: colMuro, side: THREE.DoubleSide }));
    paredCirc.position.set(0, 0.325, 0);
    const arenaArena = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.38, 0.08, 8), new THREE.MeshLambertMaterial({ color: 0xd2ba80 }));
    arenaArena.position.set(0, 0.04, 0);
    grp.add(paredCirc, arenaArena);
  }
  // 6. PUENTES, ACUEDUCTOS Y CONEXIONES
  else if (/puente|acueducto|conexion|conexión/.test(clave)) {
    const p1 = new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.8, 0.45), new THREE.MeshLambertMaterial({ color: colMuro }));
    p1.position.set(-0.35, 0.40, 0);
    const p2 = new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.8, 0.45), new THREE.MeshLambertMaterial({ color: colMuro }));
    p2.position.set(0.35, 0.40, 0);
    const tabla = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.12, 0.50), new THREE.MeshLambertMaterial({ color: colTecho }));
    tabla.position.set(0, 0.80, 0);
    grp.add(p1, p2, tabla);
  }
  // 7. CASCADAS, FUENTES Y ESTANQUES
  else if (/cascada|fuente|manantial|piscina|estanque|río|rio|marea/.test(clave)) {
    const pilon = new THREE.Mesh(new THREE.CylinderGeometry(0.44, 0.48, 0.30, 8), new THREE.MeshLambertMaterial({ color: 0x767c88 }));
    pilon.position.set(0, 0.15, 0);
    const agua = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.38, 0.06, 8), new THREE.MeshLambertMaterial({ color: 0x2fa8d6, transparent: true, opacity: 0.9 }));
    agua.position.set(0, 0.28, 0);
    const surt = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.07, 0.45, 6), new THREE.MeshLambertMaterial({ color: 0xa0a8b4 }));
    surt.position.set(0, 0.38, 0);
    grp.add(pilon, agua, surt);
  }
  // 8. SOMBRAS, CIMIENTOS, MURALLAS Y MUROS
  else if (/sombra|cimiento|cimentación|cimentacion|muro|pared|valla|baluarte|muralla/.test(clave)) {
    const m1 = new THREE.Mesh(new THREE.BoxGeometry(0.88, 0.65, 0.32), new THREE.MeshLambertMaterial({ color: 0x484c56 }));
    m1.position.set(0, 0.325, 0);
    const almena1 = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.16, 0.36), new THREE.MeshLambertMaterial({ color: colHeral }));
    almena1.position.set(0, 0.70, 0);
    grp.add(m1, almena1);
  }
  // 9. CANTO, RESONANCIA, ONDA Y ECUACIONES
  else if (/canto|cántico|cantico|resonancia|sonido|onda|ecuacion|ecuación|melodía|melodia|ritmo/.test(clave)) {
    const baseR = new THREE.Mesh(new THREE.BoxGeometry(0.60, 0.22, 0.60), new THREE.MeshLambertMaterial({ color: 0x3d374a }));
    baseR.position.set(0, 0.11, 0);
    const an1 = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.04, 6, 16), new THREE.MeshLambertMaterial({ color: colHeral }));
    an1.position.set(0, 0.65, 0);
    an1.rotation.x = Math.PI / 3;
    grp.add(baseR, an1);
    grp.userData.anillo = an1;
  }

  // 9b. FARO
  else if (/faro|linterna|farol/.test(clave)) {
    const fuste = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.22, 1.55, 8), new THREE.MeshLambertMaterial({ color: colMuro }));
    fuste.position.set(0, 0.78, 0);
    const linterna = new THREE.Mesh(new THREE.CylinderGeometry(0.20, 0.18, 0.28, 8), new THREE.MeshBasicMaterial({ color: colHeral }));
    linterna.position.set(0, 1.68, 0);
    const cap = new THREE.Mesh(new THREE.ConeGeometry(0.24, 0.22, 8), new THREE.MeshLambertMaterial({ color: colTecho }));
    cap.position.set(0, 1.92, 0);
    grp.add(fuste, linterna, cap);
    grp.userData.cristal = linterna;
  }
  // 9c. MOLINO
  else if (/molino|noria/.test(clave)) {
    const torreM = new THREE.Mesh(new THREE.CylinderGeometry(0.20, 0.26, 1.15, 8), new THREE.MeshLambertMaterial({ color: colMuro }));
    torreM.position.set(0, 0.58, 0);
    const aspasGrp = new THREE.Group();
    aspasGrp.position.set(0, 1.05, 0.26);
    const aspaMat = new THREE.MeshLambertMaterial({ color: 0xf5f0e6 });
    aspasGrp.add(new THREE.Mesh(new THREE.BoxGeometry(0.82, 0.08, 0.02), aspaMat));
    aspasGrp.add(new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.82, 0.02), aspaMat));
    grp.add(torreM, aspasGrp);
    grp.userData.aspasMolino = aspasGrp;
  }
  // 9d. HOSPITAL / ESCUELA
  else if (/hospital|escuela|academia|aula/.test(clave)) {
    const cuerpoH = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.58, 0.62), new THREE.MeshLambertMaterial({ color: colMuro }));
    cuerpoH.position.set(0, 0.29, 0);
    const techoH = new THREE.Mesh(new THREE.BoxGeometry(1.00, 0.10, 0.70), new THREE.MeshLambertMaterial({ color: colTecho }));
    techoH.position.set(0, 0.63, 0);
    const cruz = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.32, 0.04), new THREE.MeshLambertMaterial({ color: colHeral }));
    cruz.position.set(0, 0.86, 0);
    const cruz2 = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.08, 0.04), new THREE.MeshLambertMaterial({ color: colHeral }));
    cruz2.position.set(0, 0.92, 0);
    grp.add(cuerpoH, techoH, cruz, cruz2);
  }
  // 9e. FORJA
  else if (/forja|fragua|horno|yunque|crisol/.test(clave)) {
    const nave = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.48, 0.72), new THREE.MeshLambertMaterial({ color: 0x4a4e56 }));
    nave.position.set(0, 0.24, 0);
    const chim = new THREE.Mesh(new THREE.CylinderGeometry(0.10, 0.14, 0.55, 6), new THREE.MeshLambertMaterial({ color: 0x363a42 }));
    chim.position.set(0.22, 0.72, -0.10);
    const boca = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.22, 0.10), new THREE.MeshLambertMaterial({ color: 0xff5500, emissive: 0xff3300 }));
    boca.position.set(0, 0.22, 0.38);
    grp.add(nave, chim, boca);
  }
  // 9f. MINA
  else if (/mina|galería|galeria|catacumba|cripta/.test(clave)) {
    const mont = new THREE.Mesh(new THREE.ConeGeometry(0.48, 0.55, 5), new THREE.MeshLambertMaterial({ color: 0x5a5e66 }));
    mont.position.set(0, 0.28, 0);
    const bocaM = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.26, 0.16), new THREE.MeshLambertMaterial({ color: 0x1a1c20 }));
    bocaM.position.set(0, 0.16, 0.28);
    const vagon = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.10, 0.16), new THREE.MeshLambertMaterial({ color: colHeral }));
    vagon.position.set(0.28, 0.08, 0.18);
    grp.add(mont, bocaM, vagon);
  }
  // 9g. JARDÍN / LABERINTO / INVERNADERO
  else if (/jardin|jardín|laberinto|invernadero|umbráculo|umbraculo|pérgola|pergola/.test(clave)) {
    const seto1 = new THREE.Mesh(new THREE.BoxGeometry(0.90, 0.28, 0.12), new THREE.MeshLambertMaterial({ color: 0x2f7a3a }));
    seto1.position.set(0, 0.14, 0.36);
    const seto2 = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.28, 0.90), new THREE.MeshLambertMaterial({ color: 0x3d8b45 }));
    seto2.position.set(0.36, 0.14, 0);
    const seto3 = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.28, 0.90), new THREE.MeshLambertMaterial({ color: 0x2f7a3a }));
    seto3.position.set(-0.36, 0.14, 0);
    const flor = new THREE.Mesh(new THREE.SphereGeometry(0.10, 6, 6), new THREE.MeshLambertMaterial({ color: colHeral }));
    flor.position.set(0, 0.28, 0);
    grp.add(seto1, seto2, seto3, flor);
  }
  // 9h. RELOJ
  else if (/reloj|gnomon|carillón|carillon|campanario/.test(clave)) {
    const fusteR = new THREE.Mesh(new THREE.BoxGeometry(0.36, 1.20, 0.36), new THREE.MeshLambertMaterial({ color: colMuro }));
    fusteR.position.set(0, 0.60, 0);
    const disco = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 0.06, 12), new THREE.MeshLambertMaterial({ color: 0xf2ead8 }));
    disco.position.set(0, 1.05, 0.20);
    disco.rotation.x = Math.PI / 2;
    const aguja = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.14, 0.02), new THREE.MeshLambertMaterial({ color: colHeral }));
    aguja.position.set(0, 1.08, 0.24);
    grp.add(fusteR, disco, aguja);
  }
  // 9i. TERMAS
  else if (/termas|baños|banos|termal/.test(clave)) {
    const pileta = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.46, 0.22, 8), new THREE.MeshLambertMaterial({ color: 0x767c88 }));
    pileta.position.set(-0.18, 0.11, 0);
    const aguaT = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.06, 8), new THREE.MeshLambertMaterial({ color: 0x3ec4d6, transparent: true, opacity: 0.85 }));
    aguaT.position.set(-0.18, 0.22, 0);
    const pileta2 = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.30, 0.16, 8), new THREE.MeshLambertMaterial({ color: 0x6a7080 }));
    pileta2.position.set(0.32, 0.08, 0.10);
    grp.add(pileta, aguaT, pileta2);
  }
  // 9j. ASTILLERO
  else if (/astillero|dársena|darsena|muelle|hangar/.test(clave)) {
    const grada = new THREE.Mesh(new THREE.BoxGeometry(0.90, 0.14, 0.70), new THREE.MeshLambertMaterial({ color: 0x5a3a20 }));
    grada.position.set(0, 0.07, 0);
    const casco = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.16, 0.62), new THREE.MeshLambertMaterial({ color: 0x7a4e28 }));
    casco.position.set(0.10, 0.22, 0);
    const grua = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.70, 0.08), new THREE.MeshLambertMaterial({ color: colHeral }));
    grua.position.set(-0.32, 0.42, 0);
    const brazo = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.06, 0.06), new THREE.MeshLambertMaterial({ color: colTecho }));
    brazo.position.set(-0.08, 0.74, 0);
    grp.add(grada, casco, grua, brazo);
  }
  // 9k. OBSERVATORIO
  else if (/observatorio|planetario/.test(clave)) {
    const baseO = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.42, 0.45, 10), new THREE.MeshLambertMaterial({ color: colMuro }));
    baseO.position.set(0, 0.23, 0);
    const cupulaO = new THREE.Mesh(new THREE.SphereGeometry(0.32, 10, 8, 0, Math.PI * 2, 0, Math.PI / 2), new THREE.MeshLambertMaterial({ color: colTecho }));
    cupulaO.position.set(0, 0.45, 0);
    const tubo = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.06, 0.42, 6), new THREE.MeshLambertMaterial({ color: colHeral }));
    tubo.position.set(0.18, 0.72, 0.10);
    tubo.rotation.z = -Math.PI / 5;
    grp.add(baseO, cupulaO, tubo);
  }
  // 9l. CIRCO
  else if (/circo/.test(clave)) {
    const lona = new THREE.Mesh(new THREE.ConeGeometry(0.52, 0.70, 8), new THREE.MeshLambertMaterial({ color: colHeral }));
    lona.position.set(0, 0.55, 0);
    const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.50, 0.12, 8), new THREE.MeshLambertMaterial({ color: colMuro }));
    ring.position.set(0, 0.06, 0);
    grp.add(ring, lona);
  }
  // 9m. SILO
  else if (/silo|granero|aljibe|cisterna/.test(clave)) {
    const tanque = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.34, 1.05, 10), new THREE.MeshLambertMaterial({ color: colMuro }));
    tanque.position.set(0, 0.53, 0);
    const tapa = new THREE.Mesh(new THREE.ConeGeometry(0.34, 0.22, 10), new THREE.MeshLambertMaterial({ color: colTecho }));
    tapa.position.set(0, 1.16, 0);
    grp.add(tanque, tapa);
  }
  // 9n. ORÁCULO
  else if (/oraculo|oráculo/.test(clave)) {
    const pedestal = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.28, 0.40, 6), new THREE.MeshLambertMaterial({ color: colMuro }));
    pedestal.position.set(0, 0.20, 0);
    const orbeO = new THREE.Mesh(new THREE.SphereGeometry(0.22, 10, 8), new THREE.MeshBasicMaterial({ color: colHeral, transparent: true, opacity: 0.85 }));
    orbeO.position.set(0, 0.62, 0);
    grp.add(pedestal, orbeO);
    grp.userData.cristal = orbeO;
  }

  // 10. TIPOS CLÁSICOS — siluetas CoC-ish (original procedural, no assets)
  else if (nombre === 'choza') {
    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.52, 0.14, 8), new THREE.MeshLambertMaterial({ color: 0x8a9098 }));
    base.position.set(0, 0.07, 0);
    const muro = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.55, 0.68), new THREE.MeshLambertMaterial({ color: 0xc49a6c }));
    muro.position.set(0, 0.40, 0);
    const techo = techoThatch(0.62, 0.48, 0x6b4428);
    techo.position.set(0, 0.92, 0);
    const puerta = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.28, 0.04), new THREE.MeshLambertMaterial({ color: 0x5a3e28 }));
    puerta.position.set(0, 0.28, 0.36);
    const cerca1 = new THREE.Mesh(new THREE.BoxGeometry(0.90, 0.12, 0.04), new THREE.MeshLambertMaterial({ color: 0x8b5a2b }));
    cerca1.position.set(0, 0.10, 0.55);
    grp.add(base, muro, techo, puerta, cerca1);
    chimenea(grp, 0.22, 0.85, -0.10, 0.32);
    sombraSuelo(grp, 0.58);
  } else if (nombre === 'granja') {
    const base = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.12, 0.90), new THREE.MeshLambertMaterial({ color: 0x8a9098 }));
    base.position.set(0, 0.06, 0);
    const granero = new THREE.Mesh(new THREE.BoxGeometry(0.70, 0.62, 0.55), new THREE.MeshLambertMaterial({ color: 0xd8b888 }));
    granero.position.set(-0.12, 0.40, 0);
    const techo = techoThatch(0.55, 0.38, 0xe85a32);
    techo.position.set(-0.12, 0.92, 0);
    const torreMolino = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.22, 1.05, 8), new THREE.MeshLambertMaterial({ color: 0xf2e6d0 }));
    torreMolino.position.set(0.34, 0.55, 0);
    const aspasGrp = new THREE.Group();
    aspasGrp.position.set(0.34, 1.05, 0.24);
    const aspaMat = new THREE.MeshLambertMaterial({ color: 0xfff8e8 });
    aspasGrp.add(new THREE.Mesh(new THREE.BoxGeometry(0.78, 0.08, 0.025), aspaMat));
    aspasGrp.add(new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.78, 0.025), aspaMat));
    const valla = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.14, 0.05), new THREE.MeshLambertMaterial({ color: 0x8b5a2b }));
    valla.position.set(0, 0.12, 0.52);
    grp.add(base, granero, techo, torreMolino, aspasGrp, valla);
    chimenea(grp, -0.28, 0.85, -0.12);
    grp.userData.aspasMolino = aspasGrp;
    sombraSuelo(grp, 0.62);
  } else if (nombre === 'taller') {
    const base = new THREE.Mesh(new THREE.BoxGeometry(0.90, 0.12, 0.90), new THREE.MeshLambertMaterial({ color: 0x707680 }));
    base.position.set(0, 0.06, 0);
    const taller = new THREE.Mesh(new THREE.BoxGeometry(0.78, 0.68, 0.72), new THREE.MeshLambertMaterial({ color: 0x6a6e78 }));
    taller.position.set(0, 0.40, 0);
    const tejado = techoThatch(0.62, 0.40, 0xc44828);
    tejado.position.set(0, 0.95, 0);
    const boca = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.26, 0.16), new THREE.MeshLambertMaterial({ color: 0xff5500, emissive: 0xff3300 }));
    boca.position.set(0, 0.24, 0.40);
    const yunque = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.12, 0.12), new THREE.MeshLambertMaterial({ color: 0x3a3e46 }));
    yunque.position.set(0.38, 0.14, 0.28);
    const ruedaAgua = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.06, 8), new THREE.MeshLambertMaterial({ color: 0x5a3e28 }));
    ruedaAgua.position.set(0.48, 0.26, -0.10);
    ruedaAgua.rotation.z = Math.PI / 2;
    grp.add(base, taller, tejado, boca, yunque, ruedaAgua);
    chimenea(grp, -0.28, 0.95, -0.15, 0.40);
    bannerHeral(grp, colHeral, 0.40, 0.95);
    grp.userData.ruedaAgua = ruedaAgua;
    sombraSuelo(grp, 0.60);
  } else if (nombre === 'templo' || nombre === 'santuario') {
    const podio = new THREE.Mesh(new THREE.BoxGeometry(0.98, 0.18, 0.98), new THREE.MeshLambertMaterial({ color: 0xe8e0cc }));
    podio.position.set(0, 0.09, 0);
    const nave = new THREE.Mesh(new THREE.BoxGeometry(0.70, 0.55, 0.70), new THREE.MeshLambertMaterial({ color: 0xf8f2e4 }));
    nave.position.set(0, 0.48, 0);
    const colMat = new THREE.MeshLambertMaterial({ color: 0xfff8e8 });
    for (const [cx, cz] of [[-0.38, -0.38], [0.38, -0.38], [-0.38, 0.38], [0.38, 0.38]]) {
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.08, 0.85, 8), colMat);
      col.position.set(cx, 0.55, cz);
      grp.add(col);
    }
    const cupula = new THREE.Mesh(new THREE.SphereGeometry(0.36, 10, 8, 0, Math.PI * 2, 0, Math.PI / 2), new THREE.MeshLambertMaterial({ color: 0xf5c427, emissive: 0x554400 }));
    cupula.position.set(0, 0.95, 0);
    const spire = new THREE.Mesh(new THREE.ConeGeometry(0.10, 0.35, 6), new THREE.MeshLambertMaterial({ color: 0xffd700 }));
    spire.position.set(0, 1.40, 0);
    const halo = new THREE.Mesh(new THREE.TorusGeometry(0.30, 0.035, 8, 16), new THREE.MeshBasicMaterial({ color: 0xffea60, transparent: true, opacity: 0.75 }));
    halo.position.set(0, 1.75, 0);
    halo.rotation.x = Math.PI / 2;
    grp.add(podio, nave, cupula, spire, halo);
    bannerHeral(grp, 0xffd700, -0.45, 1.05);
    grp.userData.haloDivino = halo;
    sombraSuelo(grp, 0.65, 0.22);
  } else if (nombre === 'biblioteca') {
    const base = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.14, 0.92), new THREE.MeshLambertMaterial({ color: 0x6a6080 }));
    base.position.set(0, 0.07, 0);
    const sala = new THREE.Mesh(new THREE.BoxGeometry(0.82, 0.95, 0.78), new THREE.MeshLambertMaterial({ color: 0x5a4a70 }));
    sala.position.set(0, 0.55, 0);
    const techo = techoThatch(0.64, 0.55, 0x8a6ab0);
    techo.position.set(0, 1.30, 0);
    const vitral = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.48, 0.04), new THREE.MeshLambertMaterial({ color: 0x00d4ff, emissive: 0x0088cc }));
    vitral.position.set(0, 0.58, 0.42);
    const escalera = new THREE.Mesh(new THREE.BoxGeometry(0.35, 0.10, 0.20), new THREE.MeshLambertMaterial({ color: 0xc4b89a }));
    escalera.position.set(0, 0.12, 0.52);
    grp.add(base, sala, techo, vitral, escalera);
    bannerHeral(grp, 0x7fb4e8, 0.42, 1.15);
    sombraSuelo(grp, 0.60);
  } else if (nombre === 'puerto') {
    const muelle = new THREE.Mesh(new THREE.BoxGeometry(0.98, 0.16, 0.98), new THREE.MeshLambertMaterial({ color: 0x6a4a28 }));
    muelle.position.set(0, 0.08, 0);
    const caseta = new THREE.Mesh(new THREE.BoxGeometry(0.40, 0.42, 0.36), new THREE.MeshLambertMaterial({ color: 0xc49a6c }));
    caseta.position.set(-0.28, 0.35, -0.15);
    const techoC = techoThatch(0.34, 0.28, 0x3a90d0);
    techoC.position.set(-0.28, 0.70, -0.15);
    const barcoGrp = new THREE.Group();
    barcoGrp.position.set(0.32, 0.16, 0.10);
    barcoGrp.add(new THREE.Mesh(new THREE.BoxGeometry(0.30, 0.18, 0.62), new THREE.MeshLambertMaterial({ color: 0x8a5828 })));
    const mastil = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.65, 6), new THREE.MeshLambertMaterial({ color: 0x3e2815 }));
    mastil.position.set(0, 0.38, 0);
    barcoGrp.add(mastil);
    const vela = new THREE.Mesh(new THREE.PlaneGeometry(0.28, 0.40), new THREE.MeshLambertMaterial({ color: 0xfff8f0, side: THREE.DoubleSide }));
    vela.position.set(0, 0.40, 0.12);
    barcoGrp.add(vela);
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 0.55, 6), new THREE.MeshLambertMaterial({ color: 0x5a3e28 }));
    post.position.set(0.10, 0.30, -0.40);
    grp.add(muelle, caseta, techoC, barcoGrp, post);
    grp.userData.barco = barcoGrp;
    sombraSuelo(grp, 0.62);
  } else if (nombre === 'mercado') {
    const basePab = new THREE.Mesh(new THREE.BoxGeometry(0.90, 0.28, 0.90), new THREE.MeshLambertMaterial({ color: 0x8b5a2b }));
    basePab.position.set(0, 0.14, 0);
    const toldo1 = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.36, 4), new THREE.MeshLambertMaterial({ color: 0xf04030 }));
    toldo1.position.set(-0.22, 0.58, 0);
    toldo1.rotation.y = Math.PI / 4;
    const toldo2 = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.36, 4), new THREE.MeshLambertMaterial({ color: 0x3a90d0 }));
    toldo2.position.set(0.22, 0.58, 0);
    toldo2.rotation.y = Math.PI / 4;
    const caja = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.16, 0.18), new THREE.MeshLambertMaterial({ color: 0xd2c4a8 }));
    caja.position.set(0, 0.22, 0.40);
    const fruta = new THREE.Mesh(new THREE.SphereGeometry(0.06, 6, 6), new THREE.MeshLambertMaterial({ color: 0xe85a32 }));
    fruta.position.set(0.08, 0.34, 0.40);
    grp.add(basePab, toldo1, toldo2, caja, fruta);
    bannerHeral(grp, colHeral, 0.0, 0.95);
    sombraSuelo(grp, 0.58);
  } else if (nombre === 'torre' || nombre === 'muralla') {
    const altTorre = nombre === 'torre' ? 1.95 : 1.05;
    const base = new THREE.Mesh(new THREE.BoxGeometry(0.85, 0.18, 0.85), new THREE.MeshLambertMaterial({ color: 0x707680 }));
    base.position.set(0, 0.09, 0);
    const torre = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.44, altTorre, 8), new THREE.MeshLambertMaterial({ color: 0x8a909a }));
    torre.position.set(0, 0.18 + altTorre / 2, 0);
    const almena = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.38, 0.28, 8), new THREE.MeshLambertMaterial({ color: 0x9aa0aa }));
    almena.position.set(0, 0.18 + altTorre + 0.12, 0);
    for (let i = 0; i < 4; i++) {
      const ang = (i / 4) * Math.PI * 2;
      const merlon = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.18, 0.14), new THREE.MeshLambertMaterial({ color: 0xaab0b8 }));
      merlon.position.set(Math.cos(ang) * 0.32, 0.18 + altTorre + 0.32, Math.sin(ang) * 0.32);
      grp.add(merlon);
    }
    grp.add(base, torre, almena);
    if (nombre === 'torre') bannerHeral(grp, colHeral, 0.0, altTorre + 0.55);
    sombraSuelo(grp, 0.55);
  }

  // 11. SÍNTESIS PROCEDURAL TOTAL PARA CUALQUIER OTRO NOMBRE
  else {
    const t1h = 0.36 + r0 * 0.22;
    const t2h = 0.30 + r1 * 0.26;
    const t3h = 0.20 + r2 * 0.20;
    const w1 = 0.58 + r3 * 0.22;
    const w2 = 0.44 + r4 * 0.16;
    const w3 = 0.28 + r5 * 0.12;
    const b1 = new THREE.Mesh(new THREE.BoxGeometry(w1, t1h, w1 * 0.90), new THREE.MeshLambertMaterial({ color: colMuro }));
    b1.position.set(0, t1h / 2, 0);
    const b2 = new THREE.Mesh(new THREE.BoxGeometry(w2, t2h, w2 * 0.90), new THREE.MeshLambertMaterial({ color: colTecho }));
    b2.position.set(0, t1h + t2h / 2, 0);
    const b3 = new THREE.Mesh(new THREE.BoxGeometry(w3, t3h, w3), new THREE.MeshLambertMaterial({ color: colHeral }));
    b3.position.set(0, t1h + t2h + t3h / 2, 0);
    const gema = new THREE.Mesh(
      new THREE.OctahedronGeometry(0.10 + r0 * 0.07),
      new THREE.MeshBasicMaterial({ color: colHeral, transparent: true, opacity: 0.88 })
    );
    gema.position.set(0, t1h + t2h + t3h + 0.20, 0);
    grp.add(b1, b2, b3, gema);
    grp.userData.cristal = gema;
    sombraSuelo(grp, 0.50, 0.22);
  }

  return grp;
}

// ============================================================
// Iluminación Nocturna
// ============================================================
function actualizarLucesNocturnas() {
  const hora = (snap && snap.hora_dia !== undefined) ? snap.hora_dia : 12;
  const esNoche = hora >= 19 || hora < 6;

  while (lucesNocheGroup.children.length > 0) {
    const obj = lucesNocheGroup.children[0];
    lucesNocheGroup.remove(obj);
    if (obj.geometry) obj.geometry.dispose();
  }

  if (!esNoche || !snap || !snap.lugares) return;

  const antorchaGeo = new THREE.SphereGeometry(0.14, 6, 6);
  const antorchaMat = new THREE.MeshBasicMaterial({ color: 0xffaa22 });

  for (const l of snap.lugares) {
    if (!l.ciudad || l.caida) continue;
    const sH = _altura(l.x, l.y) + 0.6;
    const f1 = new THREE.Mesh(antorchaGeo, antorchaMat);
    f1.position.set(l.x + 0.6, sH, l.y + 0.6);
    lucesNocheGroup.add(f1);

    const f2 = new THREE.Mesh(antorchaGeo, antorchaMat);
    f2.position.set(l.x - 0.6, sH, l.y - 0.6);
    lucesNocheGroup.add(f2);
  }
}

// ============================================================
// Efectos de Combate / Luchas
// ============================================================
function actualizarEfectosCombate() {
  while (combateGroup.children.length > 0) {
    const obj = combateGroup.children[0];
    combateGroup.remove(obj);
    if (obj.geometry) obj.geometry.dispose();
  }
  if (!snap || !snap.guerras || snap.guerras <= 0) return;

  const chispaMat = new THREE.MeshBasicMaterial({ color: 0xff4400 });
  const agentesLuchando = (snap.agentes || []).filter(a => a.a === 'luchar' || a.a === 'vigilar');
  for (const a of agentesLuchando.slice(0, 10)) {
    const sH = ALTURA_SUELO[mapa?.[a.y]?.[a.x] ?? PASTO] + 0.8;
    const spk = new THREE.Mesh(new THREE.SphereGeometry(0.10, 4, 4), chispaMat);
    spk.position.set(a.x + (Math.random() - 0.5) * 0.4, sH + Math.random() * 0.3, a.y + (Math.random() - 0.5) * 0.4);
    combateGroup.add(spk);
  }
}

// ============================================================
// Partículas Físicas estilo Clash of Clans (Polvo, Chispas, Monedas)
// ============================================================
function spawnParticulaCoC(x, y, z, tipo) {
  if (particulasFisicas) {
    particulasFisicas.spawn(x, y, z, tipo);
    return;
  }
  if (!particulasCoCGroup || particulasCoC.length > 90) return;
  const geo = tipo === 'moneda' ? geoPartMoneda : tipo === 'chispa' ? geoPartChispa : geoPartPolvo;
  const mat = tipo === 'moneda' ? matPartMoneda : tipo === 'chispa' ? matPartChispa : matPartPolvo;
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  particulasCoCGroup.add(m);
  const ang = Math.random() * Math.PI * 2;
  const spd = tipo === 'moneda' ? 1.1 : tipo === 'chispa' ? 1.6 : 0.45;
  particulasCoC.push({
    mesh: m,
    tipo,
    vx: Math.cos(ang) * spd,
    vy: tipo === 'moneda' ? 3.8 : tipo === 'chispa' ? 2.4 : 0.9,
    vz: Math.sin(ang) * spd,
    vida: 0,
    max: tipo === 'moneda' ? 0.85 : tipo === 'chispa' ? 0.55 : 0.45,
  });
}

function actualizarParticulasCoC(dt) {
  for (let i = particulasCoC.length - 1; i >= 0; i--) {
    const p = particulasCoC[i];
    p.vida += dt;
    if (p.vida >= p.max) {
      particulasCoCGroup.remove(p.mesh);
      particulasCoC.splice(i, 1);
      continue;
    }
    const u = p.vida / p.max;
    p.mesh.position.x += p.vx * dt;
    p.mesh.position.y += p.vy * dt;
    p.mesh.position.z += p.vz * dt;
    if (p.tipo === 'moneda') {
      p.vy -= 11.5 * dt;
      p.mesh.rotation.y += dt * 10;
      p.mesh.rotation.x = Math.PI / 2;
    } else if (p.tipo === 'chispa') {
      p.vy -= 6.5 * dt;
      p.mesh.rotation.y += dt * 8;
    } else {
      p.vy *= 0.92;
    }
    const sc = p.tipo === 'polvo' ? (0.7 + u * 1.1) * (1 - u) : (1 - u * 0.7);
    p.mesh.scale.setScalar(Math.max(0.05, sc));
  }
}

// ---------- Efectos visibles de la geologia viva ----------
// Erupciones, terremotos y crecidas cambian pocas casillas: sin un marcador
// luminoso, un anillo expansivo y una sacudida de camara pasan desapercibidas.
const marcadoresGeo = [];
let shakeIntensidad = 0;
let cambiosGeoVistos = new Set();

function disparaEfectoGeo(c) {
  if (!['erupcion', 'terremoto', 'inundacion', 'erosion'].includes(c.tipo)) return;
  const colores = { erupcion: 0xff6a00, terremoto: 0xd8c9a0,
                    inundacion: 0x3aa0ff, erosion: 0x9aa87a };
  const sacudidas = { erupcion: 1.0, terremoto: 1.6, inundacion: 0.3, erosion: 0 };
  if (sacudidas[c.tipo]) {
    shakeIntensidad = Math.max(shakeIntensidad, sacudidas[c.tipo]);
  }
  if (colores[c.tipo] && c.centro) {
    const [cx, cy] = c.centro;
    const base = _altura(cx, cy);
    if (resortes && (c.tipo === 'terremoto' || c.tipo === 'erupcion')) {
      resortes.dispararOndaSismica(cx, cy, c.tipo === 'terremoto' ? 16 : 11, c.tipo === 'terremoto' ? 1.4 : 0.9, edificiosGroup);
    }
    if (particulasFisicas && (c.tipo === 'terremoto' || c.tipo === 'erupcion' || c.tipo === 'inundacion')) {
      particulasFisicas.explosion(cx, cy, c.tipo === 'erupcion' ? 1.6 : 1.1, c.tipo === 'inundacion' ? 'agua' : 'escombro');
    }
    const color = colores[c.tipo];
    const pilar = new THREE.Mesh(
      new THREE.CylinderGeometry(0.5, 0.9, 7, 8, 1, true),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.55,
                                    blending: THREE.AdditiveBlending, depthWrite: false,
                                    side: THREE.DoubleSide }));
    pilar.position.set(cx, base + 3.5, cy);
    scene.add(pilar);
    const anillo = new THREE.Mesh(
      new THREE.RingGeometry(0.85, 1.0, 40),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.85,
                                    side: THREE.DoubleSide, depthWrite: false }));
    anillo.rotation.x = -Math.PI / 2;
    anillo.position.set(cx, base + 0.06, cy);
    scene.add(anillo);
    marcadoresGeo.push({ pilar, anillo, vida: 0, max: 22 });
  }
  mostrarAvisoGeo(c.tipo);
}

function actualizarEfectosGeo(dt) {
  if (shakeIntensidad > 0.002) {
    const s = shakeIntensidad;
    camera.position.x += (Math.random() - 0.5) * 0.55 * s;
    camera.position.y += (Math.random() - 0.5) * 0.4 * s;
    camera.position.z += (Math.random() - 0.5) * 0.55 * s;
    camera.lookAt(camTarget);
    shakeIntensidad *= Math.exp(-dt * 2.2);
  }
  for (let i = marcadoresGeo.length - 1; i >= 0; i--) {
    const m = marcadoresGeo[i];
    m.vida += dt;
    const k = m.vida / m.max;
    if (k >= 1) {
      scene.remove(m.pilar); m.pilar.geometry.dispose(); m.pilar.material.dispose();
      scene.remove(m.anillo); m.anillo.geometry.dispose(); m.anillo.material.dispose();
      marcadoresGeo.splice(i, 1);
      continue;
    }
    m.anillo.scale.setScalar(1 + k * 8);
    m.anillo.material.opacity = 0.85 * (1 - k);
    m.pilar.material.opacity = 0.55 * (1 - k);
    m.pilar.rotation.y += dt * 1.5;
  }
}

function mostrarAvisoGeo(tipo) {
  const textos = {
    erupcion: '🌋 ¡Erupción! La montaña despierta y cubre el valle de ceniza',
    terremoto: '🌋 ¡Terremoto! El suelo se abre y las obras caen',
    inundacion: '🌊 ¡Crecida! El agua se lleva la orilla',
    erosion: '🍃 La erosión reescribe la orilla',
  };
  const texto = textos[tipo];
  if (!texto) return;
  let cont = document.getElementById('avisos-geo');
  if (!cont) {
    cont = document.createElement('div');
    cont.id = 'avisos-geo';
    cont.style.cssText = 'position:fixed;top:108px;left:50%;transform:translateX(-50%);' +
      'z-index:9999;display:flex;flex-direction:column;gap:6px;pointer-events:none;';
    document.body.appendChild(cont);
  }
  const av = document.createElement('div');
  av.textContent = texto;
  av.style.cssText = 'background:rgba(8,12,20,.92);border:1px solid #e8b64c;' +
    'color:#f0d078;padding:7px 16px;border-radius:10px;' +
    'font-family:Nunito,system-ui,sans-serif;font-weight:800;font-size:13px;' +
    'box-shadow:0 0 18px rgba(232,182,76,.35);transition:opacity 1.2s;white-space:nowrap;';
  cont.appendChild(av);
  while (cont.children.length > 2) cont.firstChild.remove();
  setTimeout(() => { av.style.opacity = '0'; }, 5200);
  setTimeout(() => { av.remove(); }, 6600);
}

// ============================================================
// Agentes con Trajes, Sombreros y Herramientas
// ============================================================
function actualizarAgentesSnapshot() {
  const activos = new Set();
  for (const a of (snap && snap.agentes) || []) {
    const key = 'a' + a.i;
    activos.add(key);
    let c = cuerpos.get(key);
    if (!c || c.oficioActual !== a.o || c.accionActual !== a.a || c.esLider !== a.j
        || c.tono !== a.c || c.rasgo !== a.g || c.leyenda !== a.l) {
      if (c && c.mesh) agentesGroup.remove(c.mesh);
      const grp = crearAgenteDetallado(a);
      agentesGroup.add(grp);
      c = {
        x: a.x, y: a.y, z: a.y, dir: 1, paso: Math.random() * 10,
        targetX: a.tx !== undefined ? a.tx : a.x,
        targetY: a.ty !== undefined ? a.ty : a.y,
        wp: 0, mesh: grp, data: a,
        oficioActual: a.o, accionActual: a.a, esLider: a.j,
        tono: a.c, rasgo: a.g, leyenda: a.l
      };
      cuerpos.set(key, c);
    }
    c.data = a;
    c.targetX = a.tx !== undefined ? a.tx : a.x;
    c.targetY = a.ty !== undefined ? a.ty : a.y;
    // soft-correct toward server pos so visual motion tracks the sim
    if (typeof a.x === 'number' && typeof a.y === 'number') {
      const drift = Math.hypot((c.x ?? a.x) - a.x, (c.y ?? a.y) - a.y);
      if (drift > 6) { c.x = a.x; c.y = a.y; c.wp = 0; }
      else if (drift > 0.85) {
        c.x += (a.x - c.x) * 0.35;
        c.y += (a.y - c.y) * 0.35;
      }
    }
    if (a.r && a.r.length && (c._rutaSig !== a.r.length || c._txSig !== c.targetX || c._tySig !== c.targetY)) {
      c.wp = 0;
      c._rutaSig = a.r.length;
      c._txSig = c.targetX;
      c._tySig = c.targetY;
    }
  }

  for (const [key, c] of cuerpos) {
    if (!activos.has(key)) {
      agentesGroup.remove(c.mesh);
      cuerpos.delete(key);
    }
  }
}

function crearAgenteDetallado(a) {
  const grp = new THREE.Group();
  let color = OFICIO[a.o] || 0xc9ced8;
  if (typeof a.c === 'number' && a.c >= 0) {
    color = new THREE.Color().setHSL(((a.c % 360) + 360) % 360 / 360, 0.55, 0.52).getHex();
  }

  // sombra de contacto CoC
  sombraSuelo(grp, 0.25, 0.34);

  // piernitas articuladas CoC
  const matPie = new THREE.MeshLambertMaterial({ color: 0x3b2c20 });
  const pieL = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.13, 0.10), matPie);
  pieL.position.set(-0.07, 0.07, 0);
  const pieR = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.13, 0.10), matPie);
  pieR.position.set(0.07, 0.07, 0);
  grp.add(pieL, pieR);

  // torso estilizado CoC + cinturón
  const cuerpoMesh = new THREE.Mesh(
    new THREE.CylinderGeometry(0.145, 0.17, 0.28, 8),
    new THREE.MeshLambertMaterial({ color })
  );
  cuerpoMesh.position.set(0, 0.27, 0);
  const cinturon = new THREE.Mesh(
    new THREE.CylinderGeometry(0.165, 0.165, 0.055, 8),
    new THREE.MeshLambertMaterial({ color: 0x4b3320 })
  );
  cinturon.position.set(0, 0.19, 0);
  grp.add(cuerpoMesh, cinturon);

  // brazos articulados CoC
  const matBrazo = new THREE.MeshLambertMaterial({ color: 0xf0c298 });
  const brazoL = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.20, 0.07), matBrazo);
  brazoL.position.set(-0.19, 0.29, 0);
  const brazoR = new THREE.Group();
  brazoR.position.set(0.19, 0.35, 0);
  const brazoRMesh = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.20, 0.07), matBrazo);
  brazoRMesh.position.set(0, -0.07, 0);
  brazoR.add(brazoRMesh);
  grp.add(brazoL, brazoR);

  // cabeza grande expresiva estilo Clash of Clans
  const cabezaMesh = new THREE.Mesh(
    new THREE.SphereGeometry(0.155, 10, 8),
    new THREE.MeshLambertMaterial({ color: 0xf6cba0 })
  );
  cabezaMesh.position.set(0, 0.54, 0);
  grp.add(cabezaMesh);

  // ojitos + cejas sutiles
  const ojoMat = new THREE.MeshBasicMaterial({ color: 0x1e1e24 });
  const ojoL = new THREE.Mesh(new THREE.SphereGeometry(0.028, 5, 5), ojoMat);
  ojoL.position.set(-0.05, 0.56, 0.138);
  const ojoR = new THREE.Mesh(new THREE.SphereGeometry(0.028, 5, 5), ojoMat);
  ojoR.position.set(0.05, 0.56, 0.138);
  grp.add(ojoL, ojoR);

  // casco / gorro característico CoC según oficio
  const of0 = a.o || '';
  if (!a.j) {
    if (of0 === 'guardia') {
      const casco = new THREE.Mesh(new THREE.SphereGeometry(0.165, 8, 6, 0, Math.PI * 2, 0, Math.PI * 0.55), new THREE.MeshLambertMaterial({ color: 0x9aa4b2 }));
      casco.position.set(0, 0.56, 0);
      const cresta = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.11, 0.20), new THREE.MeshLambertMaterial({ color: 0xe03b3b }));
      cresta.position.set(0, 0.72, 0);
      grp.add(casco, cresta);
    } else if (of0 === 'granjero' || of0 === 'recolector') {
      const sombrero = new THREE.Mesh(new THREE.ConeGeometry(0.22, 0.10, 8), new THREE.MeshLambertMaterial({ color: 0xe6c35c }));
      sombrero.position.set(0, 0.67, 0);
      grp.add(sombrero);
    } else if (of0 === 'erudito' || of0 === 'alquimista') {
      const gorro = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.22, 7), new THREE.MeshLambertMaterial({ color: of0 === 'alquimista' ? 0x8e5ce6 : 0x3b7dd8 }));
      gorro.position.set(0, 0.73, 0);
      grp.add(gorro);
    } else if (of0 === 'constructor') {
      const yelmo = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.17, 0.08, 8), new THREE.MeshLambertMaterial({ color: 0xd98632 }));
      yelmo.position.set(0, 0.67, 0);
      grp.add(yelmo);
    }
  }

  grp.userData.pieL = pieL;
  grp.userData.pieR = pieR;
  grp.userData.brazoL = brazoL;
  grp.userData.brazoR = brazoR;
  grp.userData.baseScale = 1.0;

  const o = a.o || '';
  const act = a.a || '';

  if (a.l && !a.j) {
    // leyenda: halo
    const haloL = new THREE.Mesh(
      new THREE.TorusGeometry(0.16, 0.025, 6, 14),
      new THREE.MeshBasicMaterial({ color: 0xffe08a, transparent: true, opacity: 0.8 })
    );
    haloL.position.set(0, 0.72, 0);
    haloL.rotation.x = Math.PI / 2;
    const capaL = new THREE.Mesh(
      new THREE.SphereGeometry(0.16, 8, 6, 0, Math.PI * 2, 0, Math.PI / 2),
      new THREE.MeshLambertMaterial({ color: 0x5a4a90, side: THREE.DoubleSide })
    );
    capaL.position.set(0, 0.22, -0.06);
    capaL.rotation.x = Math.PI;
    grp.add(haloL, capaL);
  }

  if (a.g) {
    const g = String(a.g).toLowerCase();
    let sc = 1;
    if (/valiente|fiero|audaz|impetuoso/.test(g)) sc = 1.10;
    else if (/melancólico|melancolico|humilde|callado/.test(g)) sc = 0.88;
    else if (/visionario|lúcido|lucido|curioso/.test(g)) sc = 1.05;
    grp.scale.set(sc, sc, sc);
    grp.userData.baseScale = sc;
    if (/visionario|devoto|piadoso|radiante/.test(g)) {
      const gemaA = new THREE.Mesh(new THREE.OctahedronGeometry(0.04), new THREE.MeshBasicMaterial({ color: 0x88ddff }));
      gemaA.position.set(0.12, 0.48, 0.06);
      grp.add(gemaA);
    }
  }

  if (a.j) {
    // líder: corona + capa
    const corona = new THREE.Mesh(
      new THREE.CylinderGeometry(0.12, 0.10, 0.08, 6),
      new THREE.MeshLambertMaterial({ color: 0xffd700, emissive: 0x886600 })
    );
    corona.position.set(0, 0.66, 0);
    const joya = new THREE.Mesh(new THREE.SphereGeometry(0.03, 5, 5), new THREE.MeshBasicMaterial({ color: 0xff4466 }));
    joya.position.set(0, 0.72, 0.08);
    const capa = new THREE.Mesh(
      new THREE.SphereGeometry(0.20, 8, 6, 0, Math.PI * 2, 0, Math.PI / 2),
      new THREE.MeshLambertMaterial({ color: 0xb01b1b, side: THREE.DoubleSide })
    );
    capa.position.set(0, 0.18, -0.05);
    capa.rotation.x = Math.PI;
    grp.add(corona, joya, capa);
  } else if (o === 'talador' || act === 'talar') {
    const hachaMango = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.38, 4), new THREE.MeshLambertMaterial({ color: 0x5a3e28 }));
    hachaMango.position.set(0.18, 0.32, 0.10);
    hachaMango.rotation.x = Math.PI / 4;
    const hachaHoja = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.09, 0.025), new THREE.MeshLambertMaterial({ color: 0x9098a4 }));
    hachaHoja.position.set(0.18, 0.44, 0.22);
    grp.add(hachaMango, hachaHoja);
  } else if (o === 'constructor' || act === 'construir') {
    const martilloMango = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.28, 4), new THREE.MeshLambertMaterial({ color: 0x5a3e28 }));
    martilloMango.position.set(0.18, 0.30, 0.08);
    const martilloCabeza = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.07, 0.07), new THREE.MeshLambertMaterial({ color: 0x363a42 }));
    martilloCabeza.position.set(0.18, 0.42, 0.08);
    grp.add(martilloMango, martilloCabeza);
  } else if (o === 'granjero' || act === 'cosechar' || act === 'regar') {
    const sombrero = new THREE.Mesh(new THREE.ConeGeometry(0.22, 0.10, 8), new THREE.MeshLambertMaterial({ color: 0xe0c050 }));
    sombrero.position.set(0, 0.64, 0);
    const ala = new THREE.Mesh(new THREE.CylinderGeometry(0.20, 0.20, 0.02, 10), new THREE.MeshLambertMaterial({ color: 0xd4b040 }));
    ala.position.set(0, 0.60, 0);
    const azadon = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.40, 4), new THREE.MeshLambertMaterial({ color: 0x6e4e2a }));
    azadon.position.set(0.18, 0.30, 0.05);
    grp.add(sombrero, ala, azadon);
  } else if (o === 'pescador' || act === 'pescar') {
    const cania = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.02, 0.58, 4), new THREE.MeshLambertMaterial({ color: 0xbfa87a }));
    cania.position.set(0.18, 0.40, 0.12);
    cania.rotation.x = Math.PI / 6;
    grp.add(cania);
  } else if (o === 'sacerdote' || act === 'rezar') {
    const baculo = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.02, 0.62, 6), new THREE.MeshLambertMaterial({ color: 0xd4af37 }));
    baculo.position.set(0.18, 0.38, 0.06);
    const orbe = new THREE.Mesh(new THREE.SphereGeometry(0.055, 6, 6), new THREE.MeshBasicMaterial({ color: 0xffea60 }));
    orbe.position.set(0.18, 0.72, 0.06);
    const tunica = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.20, 0.28, 8), new THREE.MeshLambertMaterial({ color: 0xf8f2e4 }));
    tunica.position.set(0, 0.22, 0);
    grp.add(baculo, orbe, tunica);
  } else if (o === 'erudito' || act === 'estudiar') {
    const libro = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.16, 0.05), new THREE.MeshLambertMaterial({ color: 0x2b588a }));
    libro.position.set(0.16, 0.30, 0.10);
    const gorra = new THREE.Mesh(new THREE.ConeGeometry(0.12, 0.16, 6), new THREE.MeshLambertMaterial({ color: 0x3a5080 }));
    gorra.position.set(0, 0.66, 0);
    grp.add(libro, gorra);
  } else if (o === 'guardia' || act === 'vigilar' || act === 'luchar') {
    const yelmo = new THREE.Mesh(new THREE.SphereGeometry(0.14, 8, 6, 0, Math.PI * 2, 0, Math.PI / 1.6), new THREE.MeshLambertMaterial({ color: 0x788090 }));
    yelmo.position.set(0, 0.56, 0);
    const lanza = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.02, 0.72, 4), new THREE.MeshLambertMaterial({ color: 0x5a3e28 }));
    lanza.position.set(0.18, 0.40, 0.06);
    const punta = new THREE.Mesh(new THREE.ConeGeometry(0.04, 0.12, 4), new THREE.MeshLambertMaterial({ color: 0xd0d5de }));
    punta.position.set(0.18, 0.78, 0.06);
    const escudo = new THREE.Mesh(new THREE.CylinderGeometry(0.10, 0.10, 0.04, 8), new THREE.MeshLambertMaterial({ color: 0xc44828 }));
    escudo.rotation.x = Math.PI / 2;
    escudo.position.set(-0.18, 0.30, 0.08);
    grp.add(yelmo, lanza, punta, escudo);
  } else if (o === 'recolector') {
    const cesta = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.06, 0.10, 8), new THREE.MeshLambertMaterial({ color: 0xc49a6c }));
    cesta.position.set(0.18, 0.22, 0.08);
    grp.add(cesta);
  }

  Object.assign(grp.userData, { tipo: 'agente', data: a });
  if (act) {
    const anillo = new THREE.Mesh(
      new THREE.TorusGeometry(0.16, 0.018, 5, 12),
      new THREE.MeshBasicMaterial({ color: 0xffe08a, transparent: true, opacity: 0.55 })
    );
    anillo.position.set(0, 0.08, 0);
    anillo.rotation.x = Math.PI / 2;
    anillo.userData.esAccion = true;
    grp.add(anillo);
  }

  return grp;
}

// ============================================================
// Criaturas Míticas y Especies en 3D
// ============================================================
function actualizarCriaturasSnapshot() {
  const activos = new Set();
  criaturasVoladoras.length = 0;

  for (const cr of (snap && snap.criaturas) || []) {
    const key = 'c' + cr.i;
    activos.add(key);
    let c = cuerposCriatura.get(key);
    if (!c) {
      const grp = crearCriaturaDetallada(cr);
      criaturasGroup.add(grp);
      c = {
        x: cr.x, y: cr.y, z: cr.y, dir: 1, paso: Math.random() * 10,
        targetX: cr.tx !== undefined ? cr.tx : cr.x,
        targetY: cr.ty !== undefined ? cr.ty : cr.y,
        mesh: grp, data: cr
      };
      cuerposCriatura.set(key, c);
    }
    c.data = cr;
    c.targetX = cr.tx !== undefined ? cr.tx : cr.x;
    c.targetY = cr.ty !== undefined ? cr.ty : cr.y;

    if (c.mesh.userData.esVolador) criaturasVoladoras.push(c);
  }

  for (const [key, c] of cuerposCriatura) {
    if (!activos.has(key)) {
      criaturasGroup.remove(c.mesh);
      cuerposCriatura.delete(key);
    }
  }
}

function crearCriaturaDetallada(cr) {
  const spec = (snap && snap.especies && snap.especies[cr.e]) || {};
  return crearCriaturaPBR(cr, spec, pbrLib, colorHeraldico);
}

function _crearCriaturaLegacyUnused(cr) {
  const grp = new THREE.Group();
  const spec = (snap && snap.especies && snap.especies[cr.e]) || {};
  const col = COLOR_EFECTO[(spec.efecto || {}).sobre] || colorHeraldico(cr.e);
  const esAcuatica = spec.conducta === 'acuatica';
  const nombre = (cr.e || '').toLowerCase();
  // una especie es voladora por conducta del motor (voladora) o por nombre mítico
  const esVolador = spec.conducta === 'voladora' || !!spec.voladora
    || /fénix|fenix|dragón|dragon|águila|aguila|pájaro|pajaro|silfo|pegaso|espíritu|espiritu/.test(nombre);

  grp.userData = { tipo: 'criatura', data: cr, esVolador, esAcuatica };

  if (esAcuatica) {
    // 1. Criatura Acuática (Pez místico, Leviatán)
    const cuerpoPez = new THREE.Mesh(new THREE.ConeGeometry(0.18, 0.60, 6), new THREE.MeshLambertMaterial({ color: col }));
    cuerpoPez.position.set(0, 0.16, 0);
    cuerpoPez.rotation.x = Math.PI / 2;
    const aleta1 = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.03, 0.16), new THREE.MeshLambertMaterial({ color: col }));
    aleta1.position.set(0, 0.16, 0.10);
    grp.add(cuerpoPez, aleta1);
  } else if (esVolador) {
    // 2. Criatura Voladora con alas pivotadas en el hombro
    const cuerpoV = new THREE.Mesh(new THREE.ConeGeometry(0.11, 0.44, 6), new THREE.MeshLambertMaterial({ color: col }));
    cuerpoV.position.set(0, 0.55, 0);
    cuerpoV.rotation.x = Math.PI / 2;
    const cabezaV = new THREE.Mesh(new THREE.SphereGeometry(0.09, 6, 6), new THREE.MeshLambertMaterial({ color: col }));
    cabezaV.position.set(0, 0.58, 0.24);
    const picoV = new THREE.Mesh(new THREE.ConeGeometry(0.035, 0.12, 4), new THREE.MeshLambertMaterial({ color: 0xf5b942 }));
    picoV.position.set(0, 0.57, 0.34);
    picoV.rotation.x = Math.PI / 2;

    const alaMat = new THREE.MeshLambertMaterial({ color: col, side: THREE.DoubleSide });
    const pivI = new THREE.Group();
    pivI.position.set(-0.08, 0.58, 0);
    const alaI = new THREE.Mesh(new THREE.PlaneGeometry(0.52, 0.24), alaMat);
    alaI.position.set(-0.26, 0, 0);
    alaI.rotation.x = Math.PI / 2;
    pivI.add(alaI);

    const pivD = new THREE.Group();
    pivD.position.set(0.08, 0.58, 0);
    const alaD = new THREE.Mesh(new THREE.PlaneGeometry(0.52, 0.24), alaMat);
    alaD.position.set(0.26, 0, 0);
    alaD.rotation.x = Math.PI / 2;
    pivD.add(alaD);

    grp.add(cuerpoV, cabezaV, picoV, pivI, pivD);
    grp.userData.alaIzq = pivI;
    grp.userData.alaDer = pivD;
  } else {
    // 3. Criatura Terrestre Cuadrúpeda / Bestia Mítica
    const cuerpoB = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.24, 0.26), new THREE.MeshLambertMaterial({ color: col }));
    cuerpoB.position.set(0, 0.26, 0);
    const cabezaB = new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.18, 0.20), new THREE.MeshLambertMaterial({ color: col }));
    cabezaB.position.set(0, 0.36, 0.20);

    // Cornamenta / Cresta
    const cuerno = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.20, 4), new THREE.MeshLambertMaterial({ color: 0xd4af37 }));
    cuerno.position.set(0, 0.52, 0.20);

    const pataMat = new THREE.MeshLambertMaterial({ color: 0x363840 });
    const pataGeo = new THREE.BoxGeometry(0.08, 0.18, 0.08);
    for (const [px, pz] of [[-0.12, -0.10], [0.12, -0.10], [-0.12, 0.10], [0.12, 0.10]]) {
      const pata = new THREE.Mesh(pataGeo, pataMat);
      pata.position.set(px, 0.09, pz);
      grp.add(pata);
    }
    grp.add(cuerpoB, cabezaB, cuerno);
  }

  return grp;
}

// ============================================================
// Caravanas Comerciales
// ============================================================
function actualizarCaravanasSnapshot() {
  const activos = new Set();
  for (const car of (snap && snap.caravanas) || []) {
    const key = 'car' + car.id;
    activos.add(key);
    let c = cuerposCaravana.get(key);
    if (!c) {
      const grp = crearCaravanaDetallada();
      caravanasGroup.add(grp);
      c = {
        x: car.x, y: car.y, targetX: car.tx, targetY: car.ty,
        mesh: grp, data: car
      };
      cuerposCaravana.set(key, c);
    }
    c.targetX = car.tx;
    c.targetY = car.ty;
  }

  for (const [key, c] of cuerposCaravana) {
    if (!activos.has(key)) {
      caravanasGroup.remove(c.mesh);
      cuerposCaravana.delete(key);
    }
  }
}

function crearCaravanaDetallada() {
  const grp = new THREE.Group();

  const carro = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.26, 0.58), new THREE.MeshLambertMaterial({ color: 0x764e2c }));
  carro.position.set(0, 0.24, 0);

  const toldo = new THREE.Mesh(
    new THREE.CylinderGeometry(0.24, 0.24, 0.54, 8, 1, false, 0, Math.PI),
    new THREE.MeshLambertMaterial({ color: 0xd9b764, side: THREE.DoubleSide })
  );
  toldo.position.set(0, 0.37, 0);
  toldo.rotation.z = Math.PI / 2;

  const ruedaGeo = new THREE.CylinderGeometry(0.10, 0.10, 0.04, 8);
  const ruedaMat = new THREE.MeshLambertMaterial({ color: 0x3d2817 });
  for (const [rx, rz] of [[-0.23, -0.18], [0.23, -0.18], [-0.23, 0.18], [0.23, 0.18]]) {
    const rueda = new THREE.Mesh(ruedaGeo, ruedaMat);
    rueda.position.set(rx, 0.10, rz);
    rueda.rotation.z = Math.PI / 2;
    grp.add(rueda);
  }

  const tiro = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.22, 0.32), new THREE.MeshLambertMaterial({ color: 0x54361e }));
  tiro.position.set(0, 0.18, 0.46);

  grp.add(carro, toldo, tiro);
  return grp;
}

// ============================================================
// Ambiente Vivo 3D (Nubes volumétricas, Bandadas 3D, Barcos) & Objetos Aleatorios
// ============================================================
function crearAmbienteVivo3D() {
  if (!ambienteVivoGroup) return;
  nubes3D.length = 0;
  bandadas3D.length = 0;
  barcosMar3D.length = 0;

  // 1) Nubes 3D translúcidas suaves
  const matNube = new THREE.MeshLambertMaterial({ color: 0xffffff, transparent: true, opacity: 0.56 });
  const geoPuff = new THREE.SphereGeometry(1.0, 8, 6);
  for (let i = 0; i < 8; i++) {
    const grp = new THREE.Group();
    for (let k = 0; k < 4; k++) {
      const m = new THREE.Mesh(geoPuff, matNube);
      m.position.set((k - 1.5) * 1.15, (k % 2) * 0.35, (k % 2 ? 0.4 : -0.35));
      m.scale.set(1.25 + (k % 2) * 0.4, 0.65, 1.05);
      grp.add(m);
    }
    grp.position.set((i * 11) % 72 - 4, 11.5 + (i % 3) * 1.8, 4 + (i * 5) % 34);
    ambienteVivoGroup.add(grp);
    nubes3D.push({ mesh: grp, spd: 0.45 + (i % 3) * 0.22 });
  }

  // 2) Bandadas de pájaros 3D vivas con alas pivotadas
  const matAve = new THREE.MeshBasicMaterial({ color: 0xf4f8ff, side: THREE.DoubleSide });
  const geoAla = new THREE.PlaneGeometry(0.36, 0.14);
  for (let i = 0; i < 12; i++) {
    const ave = new THREE.Group();
    const pivL = new THREE.Group();
    const aL = new THREE.Mesh(geoAla, matAve);
    aL.position.set(-0.18, 0, 0);
    aL.rotation.x = Math.PI / 2;
    pivL.add(aL);
    const pivR = new THREE.Group();
    const aR = new THREE.Mesh(geoAla, matAve);
    aR.position.set(0.18, 0, 0);
    aR.rotation.x = Math.PI / 2;
    pivR.add(aR);
    ave.add(pivL, pivR);
    ambienteVivoGroup.add(ave);
    bandadas3D.push({
      mesh: ave, pivL, pivR,
      cx: 18 + (i % 3) * 16, cz: 12 + Math.floor(i / 4) * 9,
      rx: 10 + (i % 3) * 4, rz: 7 + (i % 2) * 4,
      alt: 5.2 + (i % 4) * 0.9,
      spd: 0.38 + (i % 3) * 0.08,
      ph: i * 0.65,
    });
  }

  // 3) Barcos veleros navegando alrededor del continente
  const matCasco = new THREE.MeshLambertMaterial({ color: 0x7c4a26 });
  const matVela = new THREE.MeshLambertMaterial({ color: 0xfff4dd, side: THREE.DoubleSide });
  for (let i = 0; i < 4; i++) {
    const b = new THREE.Group();
    const casco = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.22, 0.95), matCasco);
    const mastil = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.95, 5), matCasco);
    mastil.position.y = 0.5;
    const vela = new THREE.Mesh(new THREE.PlaneGeometry(0.55, 0.62), matVela);
    vela.position.set(0, 0.62, 0.08);
    b.add(casco, mastil, vela);
    ambienteVivoGroup.add(b);
    barcosMar3D.push({ mesh: b, ang: i * Math.PI * 0.5, rx: 38 + (i % 2) * 5, rz: 25 + (i % 2) * 4, spd: 0.055 + i * 0.01 });
  }
}

function actualizarAmbienteVivo3D(dt) {
  for (const n of nubes3D) {
    n.mesh.position.x += n.spd * dt;
    if (n.mesh.position.x > (ancho || 64) + 12) n.mesh.position.x = -12;
  }
  for (const av of bandadas3D) {
    const t = animTime * av.spd + av.ph;
    const x = av.cx + Math.cos(t) * av.rx;
    const z = av.cz + Math.sin(t * 2) * av.rz * 0.65;
    const vx = -Math.sin(t) * av.rx;
    const vz = Math.cos(t * 2) * av.rz * 1.3;
    av.mesh.position.set(x, av.alt + Math.sin(t * 3) * 0.35, z);
    av.mesh.rotation.y = Math.atan2(vx, vz);
    av.mesh.rotation.z = Math.sin(t) * 0.25;
    const flap = Math.sin(animTime * 11 + av.ph * 4) * 0.72;
    av.pivL.rotation.z = flap;
    av.pivR.rotation.z = -flap;
  }
  const cxM = (ancho || 64) * 0.5, czM = (alto || 40) * 0.5;
  for (const b of barcosMar3D) {
    b.ang += b.spd * dt;
    const x = cxM + Math.cos(b.ang) * b.rx;
    const z = czM + Math.sin(b.ang) * b.rz;
    const hdg = Math.atan2(-Math.sin(b.ang) * b.rx, Math.cos(b.ang) * b.rz);
    b.mesh.rotation.y = hdg;
    aplicarFlotabilidadBarco(b.mesh, x, z, animTime, dt, 0.24, snap?.clima || 'despejado', hdg);
  }
}

function crearObjetoAleatorio3D(tipo, x, z, baseH, colorHex) {
  const grp = new THREE.Group();
  grp.position.set(x, baseH, z);
  grp.userData = { tipoObj: tipo, baseY: baseH, ph: Math.random() * 6.28, vx: (Math.random() - 0.5) * 0.6, vz: (Math.random() - 0.5) * 0.6 };

  if (tipo === 'globo') {
    const cesta = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.20, 0.26), new THREE.MeshLambertMaterial({ color: 0x7c4d25 }));
    cesta.position.y = 0;
    const globo = new THREE.Mesh(new THREE.SphereGeometry(0.58, 12, 10), new THREE.MeshLambertMaterial({ color: colorHex }));
    globo.position.y = 1.05;
    globo.scale.set(1, 1.18, 1);
    const banda = new THREE.Mesh(new THREE.TorusGeometry(0.57, 0.05, 6, 16), new THREE.MeshBasicMaterial({ color: 0xffe478 }));
    banda.position.y = 1.05;
    banda.rotation.x = Math.PI / 2;
    grp.add(cesta, globo, banda);
    grp.position.y = baseH + 4.2;
    grp.userData.baseY = baseH + 4.2;
  } else if (tipo === 'obelisco') {
    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.42, 0.22, 6), new THREE.MeshLambertMaterial({ color: 0x4b5362 }));
    base.position.y = 0.11;
    const torre = new THREE.Mesh(new THREE.ConeGeometry(0.24, 1.45, 4), new THREE.MeshLambertMaterial({ color: 0x2d384c }));
    torre.position.y = 0.92;
    const cristal = new THREE.Mesh(new THREE.OctahedronGeometry(0.22, 0), new THREE.MeshBasicMaterial({ color: colorHex }));
    cristal.position.y = 1.95;
    grp.userData.cristal = cristal;
    grp.add(base, torre, cristal);
  } else if (tipo === 'fogata') {
    const piedras = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.07, 5, 8), new THREE.MeshLambertMaterial({ color: 0x6b7280 }));
    piedras.rotation.x = Math.PI / 2;
    piedras.position.y = 0.06;
    const llama = new THREE.Mesh(new THREE.ConeGeometry(0.18, 0.45, 5), new THREE.MeshBasicMaterial({ color: 0xff7a22 }));
    llama.position.y = 0.26;
    const tienda = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.55, 4), new THREE.MeshLambertMaterial({ color: 0xe6d2a2 }));
    tienda.position.set(0.65, 0.28, 0.2);
    grp.userData.llama = llama;
    grp.add(piedras, llama, tienda);
  } else { // geiser
    const boca = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.38, 0.18, 8), new THREE.MeshLambertMaterial({ color: 0x7a8594 }));
    boca.position.y = 0.09;
    const chorro = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.08, 1.6, 8, 1, true), new THREE.MeshBasicMaterial({ color: 0x9cecff, transparent: true, opacity: 0.55, side: THREE.DoubleSide }));
    chorro.position.y = 0.95;
    grp.userData.chorro = chorro;
    grp.add(boca, chorro);
  }
  return grp;
}

function actualizarObjetosAleatorios3D(dt) {
  if (!objetosAleatoriosGroup || !mapa || !snap) return;
  const tickNow = snap.tick || 0;
  if (objetosAleatorios3D.length < 7 || Math.abs(tickNow - ultimoTickObjetos3D) >= 40) {
    ultimoTickObjetos3D = tickNow;
    while (objetosAleatorios3D.length > 9) {
      const viejo = objetosAleatorios3D.shift();
      objetosAleatoriosGroup.remove(viejo);
    }
    const tipos = ['globo', 'obelisco', 'fogata', 'geiser'];
    const colores = [0xff5a6e, 0x5ce1ff, 0xffd740, 0xb87aff, 0x3dd9a8];
    const faltan = Math.max(1, 8 - objetosAleatorios3D.length);
    for (let k = 0; k < faltan; k++) {
      const rx = 4 + Math.floor(Math.random() * Math.max(1, (ancho || 64) - 8));
      const rz = 4 + Math.floor(Math.random() * Math.max(1, (alto || 40) - 8));
      const t = mapa[rz]?.[rx];
      if (t === undefined || t === AGUA || t === MONTANA) continue;
      const tipo = tipos[Math.floor(Math.random() * tipos.length)];
      const col = colores[Math.floor(Math.random() * colores.length)];
      const obj = crearObjetoAleatorio3D(tipo, rx, rz, ALTURA_SUELO[t] || 0.5, col);
      objetosAleatoriosGroup.add(obj);
      objetosAleatorios3D.push(obj);
    }
  }
  for (const obj of objetosAleatorios3D) {
    const u = obj.userData;
    if (u.tipoObj === 'globo') {
      obj.position.x = ((obj.position.x + u.vx * dt + (ancho || 64)) % (ancho || 64));
      obj.position.z = ((obj.position.z + u.vz * dt + (alto || 40)) % (alto || 40));
      obj.position.y = u.baseY + Math.sin(animTime * 1.4 + u.ph) * 0.45;
      obj.rotation.y += dt * 0.35;
    } else if (u.tipoObj === 'obelisco' && u.cristal) {
      u.cristal.rotation.y += dt * 2.2;
      u.cristal.position.y = 1.95 + Math.sin(animTime * 2.8 + u.ph) * 0.16;
    } else if (u.tipoObj === 'fogata' && u.llama) {
      const sc = 0.85 + Math.sin(animTime * 14 + u.ph) * 0.22;
      u.llama.scale.set(1, sc, 1);
      if (Math.random() < 0.025) spawnParticulaCoC(obj.position.x, obj.position.y + 0.4, obj.position.z, 'chispa');
    } else if (u.tipoObj === 'geiser' && u.chorro) {
      const pulso = Math.max(0.05, Math.sin(animTime * 1.8 + u.ph));
      u.chorro.scale.set(1, pulso, 1);
      u.chorro.position.y = 0.15 + pulso * 0.8;
      u.chorro.material.opacity = pulso * 0.62;
    }
  }
}

// ============================================================
// Astros Celestes y Atmósfera
// ============================================================
function crearAstros() {
  const solGeo = new THREE.SphereGeometry(1.4, 16, 16);
  const solMat = new THREE.MeshBasicMaterial({ color: 0xffeb60 });
  solMesh = new THREE.Mesh(solGeo, solMat);
  scene.add(solMesh);

  const coronaGeo = new THREE.SphereGeometry(2.1, 12, 12);
  const coronaMat = new THREE.MeshBasicMaterial({ color: 0xffa020, transparent: true, opacity: 0.35, side: THREE.BackSide });
  solCoronaMesh = new THREE.Mesh(coronaGeo, coronaMat);
  scene.add(solCoronaMesh);

  const rayosGeo = new THREE.CylinderGeometry(0.1, 2.8, 4.2, 8, 1, true);
  const rayosMat = new THREE.MeshBasicMaterial({ color: 0xffd040, transparent: true, opacity: 0.22, side: THREE.DoubleSide });
  solRayosMesh = new THREE.Mesh(rayosGeo, rayosMat);
  scene.add(solRayosMesh);

  const lunaGeo = new THREE.SphereGeometry(1.0, 14, 14);
  const lunaMat = new THREE.MeshBasicMaterial({ color: 0xd6e0f0 });
  lunaMesh = new THREE.Mesh(lunaGeo, lunaMat);
  scene.add(lunaMesh);

  const lunaHaloGeo = new THREE.SphereGeometry(1.5, 10, 10);
  const lunaHaloMat = new THREE.MeshBasicMaterial({ color: 0x6080b0, transparent: true, opacity: 0.28, side: THREE.BackSide });
  lunaHaloMesh = new THREE.Mesh(lunaHaloGeo, lunaHaloMat);
  scene.add(lunaHaloMesh);

  const estGeo = new THREE.BufferGeometry();
  const pos = [];
  for (let i = 0; i < 220; i++) {
    pos.push(
      (Math.random() - 0.5) * 140,
      20 + Math.random() * 40,
      (Math.random() - 0.5) * 140
    );
  }
  estGeo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  const estMat = new THREE.PointsMaterial({ color: 0xffffff, size: 0.18, transparent: true, opacity: 0.88 });
  estrellasMesh = new THREE.Points(estGeo, estMat);
  scene.add(estrellasMesh);
}

function actualizarCielo() {
  const hora = (snap && snap.hora_dia !== undefined) ? snap.hora_dia : 12;
  const cx = (ancho || 64) / 2, cz = (alto || 40) / 2;
  const radioOrbita = 50;

  const angulo = ((hora - 6) / 24) * Math.PI * 2;
  const sunX = cx + Math.cos(angulo) * radioOrbita;
  const sunY = Math.sin(angulo) * radioOrbita;
  const sunZ = cz + Math.sin(angulo * 0.5) * 16;

  solMesh.position.set(sunX, Math.max(-12, sunY), sunZ);
  solCoronaMesh.position.copy(solMesh.position);
  solRayosMesh.position.copy(solMesh.position);
  sunLight.position.set(sunX, Math.max(6, sunY), sunZ);

  const moonX = cx - Math.cos(angulo) * radioOrbita;
  const moonY = -Math.sin(angulo) * radioOrbita;
  const moonZ = cz - Math.sin(angulo * 0.5) * 16;
  lunaMesh.position.set(moonX, Math.max(-12, moonY), moonZ);
  lunaHaloMesh.position.copy(lunaMesh.position);
  moonLight.position.set(moonX, Math.max(6, moonY), moonZ);

  const esNoche = hora >= 20 || hora < 5;
  const esAmanecer = hora >= 5 && hora < 8;
  const esAtardecer = hora >= 17 && hora < 20;

  if (esNoche) {
    scene.background.setHex(esMovil3D ? 0x0b1428 : 0x03050c);
    scene.fog.color.setHex(esMovil3D ? 0x0e1930 : 0x03050c);
    ambientLight.color.setHex(esMovil3D ? 0x7090c8 : 0x38486e);
    ambientLight.intensity = esMovil3D ? 0.65 : 0.40;
    sunLight.intensity = 0.0;
    moonLight.intensity = esMovil3D ? 0.82 : 0.55;
    solMesh.visible = false;
    solCoronaMesh.visible = false;
    solRayosMesh.visible = false;
    lunaMesh.visible = true;
    lunaHaloMesh.visible = true;
    estrellasMesh.visible = true;
  } else if (esAmanecer) {
    scene.background.setHex(0xf0a878);
    scene.fog.color.setHex(0xe89868);
    ambientLight.color.setHex(0xeb9460);
    ambientLight.intensity = 0.80;
    sunLight.intensity = 0.90;
    moonLight.intensity = 0.0;
    solMesh.visible = true;
    solCoronaMesh.visible = true;
    solRayosMesh.visible = true;
    lunaMesh.visible = false;
    lunaHaloMesh.visible = false;
    estrellasMesh.visible = false;
  } else if (esAtardecer) {
    scene.background.setHex(0xe07850);
    scene.fog.color.setHex(0xd06848);
    ambientLight.color.setHex(0xe06644);
    ambientLight.intensity = 0.75;
    sunLight.intensity = 0.85;
    moonLight.intensity = 0.0;
    solMesh.visible = true;
    solCoronaMesh.visible = true;
    solRayosMesh.visible = true;
    lunaMesh.visible = false;
    lunaHaloMesh.visible = false;
    estrellasMesh.visible = false;
  } else {
    scene.background.setHex(0x7ec8f0);
    scene.fog.color.setHex(0xa8d8f0);
    ambientLight.color.setHex(0xfff4e0);
    ambientLight.intensity = 0.85;
    sunLight.intensity = 1.15;
    moonLight.intensity = 0.0;
    solMesh.visible = true;
    solCoronaMesh.visible = true;
    solRayosMesh.visible = true;
    lunaMesh.visible = false;
    lunaHaloMesh.visible = false;
    estrellasMesh.visible = false;
  }
}

// ============================================================
// Partículas Climáticas
// ============================================================
function actualizarClima() {
  const clima = (snap && snap.clima) || 'despejado';
  if (clima === 'despejado' || clima === 'nublado' || clima === 'calor') {
    if (particulasClima) { scene.remove(particulasClima); particulasClima = null; }
    return;
  }

  const count = clima === 'tormenta' ? 650 : clima === 'lluvia' ? 420 : clima === 'helada' ? 320 : 220;
  const esNieve = clima === 'helada';

  if (!particulasClima || particulasClima.userData.clima !== clima) {
    if (particulasClima) scene.remove(particulasClima);
    const geo = new THREE.BufferGeometry();
    const pos = [], vel = [];
    const cx = (ancho || 64) / 2, cz = (alto || 40) / 2;
    for (let i = 0; i < count; i++) {
      pos.push(
        (Math.random() - 0.5) * (ancho || 64) * 1.4 + cx,
        2 + Math.random() * 20,
        (Math.random() - 0.5) * (alto || 40) * 1.4 + cz
      );
      vel.push(
        (Math.random() - 0.5) * 0.04,
        esNieve ? -0.04 - Math.random() * 0.03 : -0.24 - Math.random() * 0.12,
        (Math.random() - 0.5) * 0.04
      );
    }
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    const mat = new THREE.PointsMaterial({
      color: esNieve ? 0xffffff : 0x90c0f0,
      size: esNieve ? 0.18 : 0.12,
      transparent: true,
      opacity: clima === 'tormenta' ? 0.88 : 0.68
    });
    particulasClima = new THREE.Points(geo, mat);
    particulasClima.userData = { clima, vel, count };
    scene.add(particulasClima);
  }
}

// ============================================================
// Tooltip con Raycasting
// ============================================================
function actualizarTooltip(e) {
  if (!tooltipEl || !snap) return;
  const ahora = performance.now();
  if (ahora - ultimoRaycast < 100) return;
  ultimoRaycast = ahora;

  raycaster.setFromCamera(mouse, camera);
  const intersects = raycaster.intersectObjects(scene.children, true);
  let entidad = null;
  for (const hit of intersects) {
    let obj = hit.object;
    while (obj && !obj.userData?.tipo) obj = obj.parent;
    if (obj && obj.userData?.tipo) { entidad = obj.userData; break; }
  }

  if (!entidad) {
    tooltipEl.style.opacity = 0;
    return;
  }

  let html = '';
  if (entidad.tipo === 'edificio') {
    const ed = entidad.data;
    const edad = ed.edad ?? Math.floor(Math.max(0, (snap.tick - (ed.k || 0)) / 24));
    html = '<div class="tt-titulo">🏛️ ' + ed.t.toUpperCase() + (ed.pat === 'en_obra' ? ' 🏗️' : '') + '</div>' +
      '<div class="tt-dato">Integridad: <b>' + (ed.int ?? 100) + '%</b> · ' + (ed.cond || 'impecable') + '</div>' +
      (ed.pat ? '<div class="tt-dato">Pátina: <b>' + ed.pat + '</b></div>' : '') +
      (ed.cl ? '<div class="tt-dato">Clan: ' + ed.cl + '</div>' : '') +
      '<div class="tt-dato">Pos (' + ed.x + ', ' + ed.y + ') · Edad ' + edad + ' años</div>';
  } else if (entidad.tipo === 'agente') {
    const a = entidad.data;
    html = '<div class="tt-titulo">👤 ' + (a.n || 'Habitante') + (a.j ? ' 👑' : '') + (a.l ? ' ✨' : '') + '</div>' +
      '<div class="tt-dato">Oficio: <b>' + (a.o || 'ninguno') + '</b> · ' + (a.a || 'idle') + '</div>' +
      '<div class="tt-dato">🧠 IQ: <b>' + (a.iq ?? 48) + '</b> (' + (a.cog || 'practico') + ')' + (a.cl ? ' · ' + a.cl : '') + '</div>' +
      (a.muts && a.muts.length ? '<div class="tt-dato">🧬 ' + a.muts.join(', ') + '</div>' : '') +
      '<div class="tt-dato">Rasgo: ' + (a.g || '—') + ' · Energía: ' + (a.e || 100) + '%</div>';
  } else if (entidad.tipo === 'criatura') {
    const cr = entidad.data;
    html = '<div class="tt-titulo">' + (cr.mar ? '🌊 ' : '🐾 ') + cr.e.toUpperCase() + '</div><div class="tt-dato">ID: #' + cr.i + ' · Gen. ' + (cr.gen || 1) + (cr.mut ? ' · 🧬 ' + cr.mut : '') + '</div>';
  } else if (entidad.tipo === 'objeto_mundo') {
    const o = entidad.data || {};
    html = '<div class="tt-titulo">🧭 ' + (o.nombre || o.tipo) + '</div><div class="tt-dato">Estado: <b>' + (o.estado || 'activo') + '</b></div>' + (o.carga ? '<div class="tt-dato">Carga: ' + o.carga + '</div>' : '');
  } else if (entidad.tipo === 'visitante') {
    const v = entidad.data || {};
    html = '<div class="tt-titulo">🌀 ' + (v.nombre || 'Visitante') + '</div><div class="tt-dato">' + (v.titulo || '') + ' · ' + (v.plano || '') + '</div>';
  }

  tooltipEl.innerHTML = html;
  tooltipEl.style.left = Math.min(e.clientX + 14, window.innerWidth - 240) + 'px';
  tooltipEl.style.top = Math.min(e.clientY + 14, window.innerHeight - 90) + 'px';
  tooltipEl.style.opacity = 1;
}

// ============================================================
// Bucle de Animación a 60 FPS
// ============================================================
let frameIndex = 0;
const projVector = new THREE.Vector3();

function animate(time) {
  if (pausado3D) return;
  animFrameId3D = requestAnimationFrame(animate);
  frameIndex++;
  const deltaMs = time - lastFrameTime;
  lastFrameTime = time;
  const dt = Math.min(deltaMs / 1000, 0.05) || 0.016;
  animTime = time * 0.001;

  // 1. Suavizado de Cámara Orbital + WASD + Q/E rotar + seguir
  if (teclasPan.ql) camThetaGoal -= 1.45 * dt;
  if (teclasPan.qr) camThetaGoal += 1.45 * dt;
  if (teclasPan.n || teclasPan.s || teclasPan.e || teclasPan.o) {
    const spd = camDist * 18 * dt;
    const right = new THREE.Vector3();
    const forward = new THREE.Vector3();
    camera.getWorldDirection(forward);
    forward.y = 0; forward.normalize();
    right.crossVectors(forward, camera.up).normalize();
    if (teclasPan.n) camTargetGoal.addScaledVector(forward, spd);
    if (teclasPan.s) camTargetGoal.addScaledVector(forward, -spd);
    if (teclasPan.e) camTargetGoal.addScaledVector(right, spd);
    if (teclasPan.o) camTargetGoal.addScaledVector(right, -spd);
    camTargetGoal.x = Math.max(-5, Math.min((ancho || 96) + 5, camTargetGoal.x));
    camTargetGoal.z = Math.max(-5, Math.min((alto || 60) + 5, camTargetGoal.z));
    camTargetGoal.y = 0;
    seguirModo = null;
  }
  if (seguirModo === 'lider' && snap) {
    const lider = (snap.agentes || []).find(a => a.j);
    if (lider) camTargetGoal.set(lider.x, 0, lider.y);
  } else if (seguirModo === 'ciudad' && snap) {
    const ciudades = (snap.lugares || []).filter(l => l.ciudad);
    if (ciudades.length) {
      ciudades.sort((a, b) => (b.obras || 0) - (a.obras || 0));
      camTargetGoal.set(ciudades[0].x || 0, 0, ciudades[0].y || 0);
    }
  }
  const lerp = 1 - Math.exp(-dt * 8);
  camTheta += (camThetaGoal - camTheta) * lerp;
  camPhi += (camPhiGoal - camPhi) * lerp;
  camDist += (camDistGoal - camDist) * lerp;
  camTarget.lerp(camTargetGoal, lerp);
  actualizarPosCamara();
  if (subsuelo3D) subsuelo3D.actualizar(animTime);
  if (capaActual3D !== 'subsuelo') actualizarEfectosGeo(dt);

  // Centrar frustum de sombras solares en camTarget y actualizar shadow map de forma throttled (75% menos costo)
  if (sunLight && sunLight.castShadow) {
    const movedCam = Math.hypot(camTarget.x - lastShadowX, camTarget.z - lastShadowZ) > 1.25;
    if (movedCam) {
      lastShadowX = camTarget.x; lastShadowZ = camTarget.z;
      sunLight.target.position.set(camTarget.x, 0, camTarget.z);
      sunLight.position.set(camTarget.x + _sunBaseOffset.x, _sunBaseOffset.y, camTarget.z + _sunBaseOffset.z);
      const half = Math.max(16, Math.min(42, camDist * 0.90));
      if (Math.abs(sunLight.shadow.camera.right - half) > 2.5) {
        sunLight.shadow.camera.left = -half;
        sunLight.shadow.camera.right = half;
        sunLight.shadow.camera.top = half;
        sunLight.shadow.camera.bottom = -half;
        sunLight.shadow.camera.updateProjectionMatrix();
      }
      shadowDirty = true;
    }
    if (shadowDirty || frameIndex % 5 === 0) {
      renderer.shadowMap.needsUpdate = true;
      shadowDirty = false;
    }
  }

  const climaCur = snap?.clima || 'despejado';
  const windNow = getWind(camTarget.x, camTarget.z, animTime, climaCur);

  // 2. Animaciones continuas de Edificios (impulsadas por viento global)
  for (const aspas of aspasMolinos) {
    aspas.rotation.z -= dt * (1.8 + windNow.speed * 1.4);
  }
  for (const rueda of ruedasAgua) {
    rueda.rotation.x += dt * 3.0;
  }
  for (const barco of barcosPuerto) {
    barco.rotation.z = Math.sin(animTime * 2.0) * 0.08;
    barco.position.y = 0.18 + Math.sin(animTime * 2.5) * 0.02;
  }
  for (const halo of halosDivinos) {
    halo.position.y = 1.85 + Math.sin(animTime * 2.2) * 0.08;
    halo.rotation.z += dt * 1.2;
  }
  for (const bandera of banderasOndeantes) {
    bandera.rotation.y = windNow.angle * 0.22 + Math.sin(animTime * (3.5 + windNow.speed * 2.2)) * (0.2 + windNow.speed * 0.08);
  }
  for (const cr of cristalesFlotantes) {
    cr.rotation.y += dt * 1.5;
    cr.rotation.x = Math.sin(animTime * 2) * 0.2;
    cr.position.y = 0.85 + Math.sin(animTime * 2.5) * 0.08;
  }
  for (const an of anillosResonancia) {
    an.rotation.z += dt * 2.0;
  }

  // 3. Pulsación del Sol
  if (solCoronaMesh && solCoronaMesh.visible) {
    const escala = 1.0 + Math.sin(animTime * 3) * 0.08;
    solCoronaMesh.scale.set(escala, escala, escala);
    if (solRayosMesh) solRayosMesh.rotation.z += dt * 0.4;
  }

  // Rolling FPS para telemetría
  if (deltaMs > 0 && deltaMs < 250) {
    fpsSmooth = fpsSmooth * 0.90 + (1000 / deltaMs) * 0.10;
  }

  // 4. Movimiento Fluido de Aldeanos (steering + inercia + banking + LOD por distancia)
  const lodDistSq = Math.pow(camDist * 1.48, 2);
  for (const [key, c] of cuerpos) {
    const a = c.data;
    let destX = c.x, destY = c.y;

    if (a.r && a.r.length > 0) {
      if (c.wp === undefined || c.wp >= a.r.length) c.wp = 0;
      const w0 = a.r[Math.min(c.wp, a.r.length - 1)];
      if (w0 && Math.hypot(w0[0] - c.x, w0[1] - c.y) < 0.45 && c.wp < a.r.length - 1) c.wp++;
      const target = a.r[Math.min(c.wp, a.r.length - 1)];
      destX = target[0]; destY = target[1];
    } else if (c.targetX !== undefined && c.targetY !== undefined) {
      destX = c.targetX; destY = c.targetY;
    } else if (typeof a.x === 'number') {
      destX = a.x; destY = a.y;
    }

    const maxVel = Math.max(2.0, Math.min(4.2, (a.e || 100) / 26));
    const st = actualizarLocomocionEntidad(c, destX, destY, maxVel, dt, 0.25);
    c.paso += st.moving ? st.paso * 6.2 : dt * 1.5;
    c.mesh.rotation.y = c.yaw;

    const baseH = Math.max(0.32, _altura(c.x, c.y));
    const dxCam = c.x - camTarget.x, dzCam = c.y - camTarget.z;
    const cerca = (dxCam * dxCam + dzCam * dzCam) < lodDistSq;

    if (!cerca) {
      c.mesh.position.set(c.x, baseH, c.y);
      continue;
    }

    const s = Math.sin(c.paso);
    const bob = st.moving ? Math.abs(s) * 0.13 : Math.sin(animTime * 2.4 + (c.x || 0)) * 0.026;
    c.mesh.position.set(c.x, baseH + bob, c.y);

    const bs = c.mesh.userData.baseScale || 1.0;
    const stretch = st.moving ? (Math.abs(s) - 0.5) * 0.12 : Math.sin(animTime * 2.4 + (c.x || 0)) * 0.022;
    c.mesh.scale.set(bs * (1 - stretch * 0.42), bs * (1 + stretch), bs * (1 - stretch * 0.42));
    c.mesh.rotation.z = (st.moving ? s * 0.09 : 0) + (c.bank || 0);

    if (c.mesh.userData.pieL && c.mesh.userData.pieR) {
      c.mesh.userData.pieL.rotation.x = st.moving ? s * 0.85 : 0;
      c.mesh.userData.pieR.rotation.x = st.moving ? -s * 0.85 : 0;
    }
    if (c.mesh.userData.brazoL && c.mesh.userData.brazoR) {
      c.mesh.userData.brazoL.rotation.x = st.moving ? -s * 0.72 : Math.sin(animTime * 2.0 + c.x) * 0.08;
      const trabajando = !st.moving && ['construir', 'talar', 'cosechar', 'cultivar', 'minar', 'investigar'].includes(a.a || '');
      c.mesh.userData.brazoR.rotation.x = trabajando
        ? -0.9 + Math.abs(Math.sin(animTime * 7.5 + c.x)) * 1.15
        : (st.moving ? s * 0.72 : -Math.sin(animTime * 2.0 + c.x) * 0.08);
      if (trabajando && Math.random() < 0.02) spawnParticulaCoC(c.x, baseH + 0.35, c.y, 'chispa');
    }
    if (st.moving && Math.random() < 0.012) {
      spawnParticulaCoC(c.x, baseH + 0.05, c.y, 'polvo');
    }
  }

  // 4b. Humo de chimeneas + hojas de otoño + monedas CoC + física balística real
  if (particulasFisicas) {
    if (chimeneasActivas.length > 0 && frameIndex % 18 === 0) {
      const ch = chimeneasActivas[frameIndex % chimeneasActivas.length];
      particulasFisicas.spawn(ch.x, ch.y, ch.z, 'humo');
    }
    if (snap?.estacion === 'otono' && frameIndex % 24 === 0) {
      particulasFisicas.spawn(camTarget.x + (Math.random() - 0.5) * 26, 7.5 + Math.random() * 3, camTarget.z + (Math.random() - 0.5) * 20, 'hoja');
    }
    if (frameIndex % 22 === 0 && snap && snap.caravanas && snap.caravanas.length) {
      const car = snap.caravanas[frameIndex % snap.caravanas.length];
      particulasFisicas.spawn(car.x, _altura(car.x, car.y) + 0.5, car.y, 'moneda');
    }
    particulasFisicas.actualizar(dt, animTime, climaCur);
  } else {
    if (frameIndex % 22 === 0 && snap && snap.caravanas && snap.caravanas.length) {
      const car = snap.caravanas[frameIndex % snap.caravanas.length];
      spawnParticulaCoC(car.x, 0.8, car.y, 'moneda');
    }
    actualizarParticulasCoC(dt);
  }
  if (resortes) resortes.actualizar(dt);
  if (terreno3D && terrenoListoV6) {
    terreno3D.actualizar(dt, animTime, climaCur);
  } else if (meshArboles) {
    const sway = Math.sin(animTime * 1.45) * 0.032;
    meshArboles.position.x = sway;
    if (meshArbolesTop) meshArbolesTop.position.x = sway * 1.65;
  }
  if (meshAgua) {
    meshAgua.position.y = Math.sin(animTime * 1.6) * 0.025;
  }
  if (gestorEventosFuturos3D) {
    gestorEventosFuturos3D.actualizar(dt, animTime);
  } else if (eventos3DGroup) {
    for (const ch of eventos3DGroup.children) {
      if (ch.userData && ch.userData.esVisitante) {
        ch.position.y = 1.55 + Math.sin(animTime * 3.0) * 0.22;
        ch.rotation.y += dt * 1.8;
      } else if (ch.userData && ch.userData.esFenomeno) {
        ch.rotation.z += dt * 0.35;
        ch.position.y += Math.sin(animTime * 1.2) * 0.004;
      }
    }
  }
  actualizarAmbienteVivo3D(dt);
  if (gestorObjetos3D) {
    gestorObjetos3D.actualizar(dt, animTime, spawnParticulaCoC, climaCur);
  } else {
    actualizarObjetosAleatorios3D(dt);
  }
  if (gestorFX3D) {
    gestorFX3D.actualizar(dt, snap?.clima, ancho, alto, spawnParticulaCoC);
  }

  // 5. Movimiento de Criaturas (vuelo aerodinámico real, nado y marcha fluida)
  for (const [key, c] of cuerposCriatura) {
    const cr = c.data;
    if (c.mesh.userData.esVolador) {
      actualizarVueloFisico(c, dt, animTime, _altura, getWind, climaCur, spawnParticulaCoC);
    } else if (c.mesh.userData.esAcuatica) {
      const st = actualizarLocomocionEntidad(c, c.targetX, c.targetY, 1.9, dt, 0.25);
      c.mesh.rotation.y = c.yaw;
      const wh = getWaveHeight(c.x, c.y, animTime, climaCur);
      c.mesh.position.set(c.x, 0.14 + wh * 0.65, c.y);
      c.mesh.rotation.z = c.bank + Math.sin(animTime * 4.2 + cr.i) * 0.08;
      if (c.mesh.userData.colaAcuatica) {
        c.mesh.userData.colaAcuatica.rotation.y = Math.sin(animTime * (st.moving ? 9.5 : 4.2) + cr.i) * 0.42;
      }
    } else {
      const st = actualizarLocomocionEntidad(c, c.targetX, c.targetY, 2.2, dt, 0.20);
      c.mesh.rotation.y = c.yaw;
      c.paso = (c.paso || 0) + (st.moving ? st.paso * 6.0 : dt * 1.2);
      const baseH = Math.max(0.32, _altura(c.x, c.y));
      const s = st.moving ? Math.abs(Math.sin(c.paso)) : 0;
      c.mesh.position.set(c.x, baseH + s * 0.09, c.y);
      c.mesh.scale.set(1 - s * 0.05, 1 + s * 0.09, 1 - s * 0.05);
      c.mesh.rotation.z = c.bank;
    }
  }

  // 6. Caravanas de Comercio
  for (const [key, c] of cuerposCaravana) {
    const dx = c.targetX - c.x, dy = c.targetY - c.y;
    const dist = Math.hypot(dx, dy);
    if (dist > 0.04) {
      const paso = Math.min(dist, 1.6 * dt);
      c.x += (dx / dist) * paso;
      c.y += (dy / dist) * paso;
      c.mesh.rotation.y = Math.atan2(dx, dy);
    }
    const baseH = _altura(c.x, c.y);
    c.mesh.position.set(c.x, baseH + 0.02, c.y);
  }

  // 7. Oleaje Oceánico
  if (meshAgua && frameIndex % 2 === 0) {
    const dummy = new THREE.Object3D();
    let idx = 0;
    const t = animTime;
    for (let y = 0; y < alto; y++) {
      for (let x = 0; x < ancho; x++) {
        if (mapa[y][x] !== AGUA) continue;
        const onda = Math.sin(t * 2.2 + x * 0.6 + y * 0.4) * 0.035;
        dummy.position.set(x, 0.12 + onda, y);
        dummy.scale.set(1, 0.24, 1);
        dummy.updateMatrix();
        meshAgua.setMatrixAt(idx, dummy.matrix);
        idx++;
      }
    }
    meshAgua.instanceMatrix.needsUpdate = true;
  }

  // 8. Partículas Climáticas
  if (particulasClima) {
    const pos = particulasClima.geometry.attributes.position.array;
    const vel = particulasClima.userData.vel;
    const count = particulasClima.userData.count;
    const cx = (ancho || 64) / 2, cz = (alto || 40) / 2;
    for (let i = 0; i < count; i++) {
      pos[i * 3] += vel[i * 3];
      pos[i * 3 + 1] += vel[i * 3 + 1];
      pos[i * 3 + 2] += vel[i * 3 + 2];
      if (pos[i * 3 + 1] < 0.2) {
        pos[i * 3] = (Math.random() - 0.5) * (ancho || 64) * 1.4 + cx;
        pos[i * 3 + 1] = 16 + Math.random() * 6;
        pos[i * 3 + 2] = (Math.random() - 0.5) * (alto || 40) * 1.4 + cz;
      }
    }
    particulasClima.geometry.attributes.position.needsUpdate = true;
  }

  // 9. Proyección de Etiquetas 3D de Ciudades (throttled a 1 de cada 2 frames para cero DOM thrash)
  if (etiquetasCiudadesEl && snap && snap.lugares && frameIndex % 2 === 0) {
    if (!mostrarCiudades || capaActual3D === 'subsuelo') {
      etiquetasCiudadesEl.style.display = 'none';
    } else {
      etiquetasCiudadesEl.style.display = 'block';
      const ciudades = snap.lugares
        .filter(l => l.ciudad && !l.caida)
        .sort((a, b) => (b.obras || 0) - (a.obras || 0));
      const rect = renderer.domElement.getBoundingClientRect();

      while (etiquetasCiudadesEl.children.length < ciudades.length) {
        const div = document.createElement('div');
        div.className = 'etiqueta-ciudad';
        etiquetasCiudadesEl.appendChild(div);
      }
      while (etiquetasCiudadesEl.children.length > ciudades.length) {
        etiquetasCiudadesEl.removeChild(etiquetasCiudadesEl.lastChild);
      }

      // Anti-colisión 2D en pantalla y tamaño compacto en ángulo bajo
      const colocadas = [];
      const choca = (b) => colocadas.some(o => !(b.x + b.w < o.x - 4 || b.x > o.x + o.w + 4 || b.y + b.h < o.y - 4 || b.y > o.y + o.h + 4));

      for (let i = 0; i < ciudades.length; i++) {
        const l = ciudades[i];
        const el = etiquetasCiudadesEl.children[i];
        const sueloH = _altura(l.x, l.y) + 2.3;
        projVector.set(l.x, sueloH, l.y);
        projVector.project(camera);

        if (projVector.z <= 0 || projVector.z >= 1) {
          el.style.display = 'none';
          continue;
        }
        const sx = ((projVector.x + 1) / 2) * rect.width;
        const sy = ((-projVector.y + 1) / 2) * rect.height;
        if (sx < 36 || sx > rect.width - 36 || sy < 52 || sy > rect.height - 62) {
          el.style.display = 'none';
          continue;
        }

        const bw = 112, bh = 32;
        let box = { x: sx - bw / 2, y: sy - bh / 2, w: bw, h: bh };
        if (choca(box)) {
          box.y -= 34;
          if (choca(box) || box.y < 52) {
            el.style.display = 'none';
            continue;
          }
        }
        colocadas.push(box);

        const obras = l.obras || 0;
        const colHeralHex = '#' + colorHeraldico(l.nombre).toString(16).padStart(6, '0');
        const esMetropoli = obras > 35;

        el.className = 'etiqueta-ciudad ' + (esMetropoli ? 'metropoli' : (obras > 15 ? 'ciudad' : 'villa'));
        el.style.borderColor = colHeralHex;
        el.style.padding = '3px 8px';
        el.style.transform = 'translate(-50%, -50%) scale(0.88)';
        el.innerHTML = '<div class="nombre-ciu" style="font-size:11px;color:' + (esMetropoli ? '#e8b64c' : '#d7dde8') + '">' + (esMetropoli ? '👑 ' : '') + l.nombre + '</div><div class="sub-ciu" style="font-size:9px">' + obras + ' obras</div>';
        el.style.left = (box.x + bw / 2) + 'px';
        el.style.top = (box.y + bh / 2) + 'px';
        el.style.display = 'block';
      }
    }
  }

  // 10. Render
  renderer.render(scene, camera);
}
