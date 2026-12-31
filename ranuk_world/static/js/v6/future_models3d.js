/**
 * Gestor 3D de Eventos Futuros, Visitantes Planares y Fenómenos Globales — v6.5.
 * Mantiene objetos cacheados por ID/firma (cero recreate/dispose churn por segundo)
 * y provee 6 arquetipos esculpidos de Visitantes + modelos para cualquier fenómeno futuro.
 */
import * as THREE from '../three.module.min.js';

function _crearVisitante3D(v, pbr) {
  const grp = new THREE.Group();
  const arq = ((v.arquetipo || v.tipo || v.nombre || '') + '').toLowerCase();
  const col = new THREE.Color(v.color || '#5ce1ff');
  const colHex = col.getHex();
  const matGlow = pbr
    ? pbr.obtenerMaterialTintado('crystal', colHex, { emissive: colHex, emissiveIntensity: 0.9 })
    : new THREE.MeshBasicMaterial({ color: col });
  const matOro = pbr ? pbr.materials.roofGold : new THREE.MeshBasicMaterial({ color: 0xffd75e });
  const matHaz = new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.18, side: THREE.DoubleSide, depthWrite: false });

  grp.userData.anillos = [];
  grp.userData.partes = [];

  if (/monolit|geom|obelis|cubo/.test(arq)) {
    const mono = new THREE.Mesh(new THREE.BoxGeometry(0.42, 1.45, 0.42), pbr ? pbr.materials.darkIron : matGlow);
    grp.add(mono);
    for (let i = 0; i < 4; i++) {
      const sh = new THREE.Mesh(new THREE.OctahedronGeometry(0.14, 0), matGlow);
      sh.position.set(Math.cos(i * 1.57) * 0.85, (i % 2) * 0.35 - 0.15, Math.sin(i * 1.57) * 0.85);
      grp.add(sh); grp.userData.partes.push(sh);
    }
  } else if (/reloj|crono|tiempo|astro/.test(arq)) {
    const nuc = new THREE.Mesh(new THREE.SphereGeometry(0.28, 10, 8), matGlow);
    grp.add(nuc);
    for (let i = 0; i < 3; i++) {
      const r = new THREE.Mesh(new THREE.TorusGeometry(0.55 + i * 0.22, 0.032, 6, 22), matOro);
      r.rotation.set(i * 0.9, i * 1.1, 0);
      grp.add(r); grp.userData.anillos.push(r);
    }
  } else if (/medusa|cosm|nebula|oceano|agua/.test(arq)) {
    const camp = new THREE.Mesh(new THREE.SphereGeometry(0.55, 12, 8, 0, Math.PI * 2, 0, Math.PI * 0.55), matGlow);
    grp.add(camp);
    for (let i = 0; i < 5; i++) {
      const ang = (i / 5) * Math.PI * 2;
      const t = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.01, 0.85, 5), matGlow);
      t.position.set(Math.cos(ang) * 0.28, -0.45, Math.sin(ang) * 0.28);
      grp.add(t); grp.userData.partes.push(t);
    }
  } else if (/titan|titán|sombra|llama|fuego|demon/.test(arq)) {
    const torso = new THREE.Mesh(new THREE.OctahedronGeometry(0.52, 0), pbr ? pbr.materials.forgeGlow : matGlow);
    const corona = new THREE.Mesh(new THREE.TorusGeometry(0.75, 0.055, 6, 16), pbr ? pbr.materials.darkIron : matOro);
    corona.rotation.x = Math.PI / 2;
    grp.add(torso, corona); grp.userData.anillos.push(corona);
  } else {
    // Serafín / Etéreo / Cristalino por defecto
    const nuc = new THREE.Mesh(new THREE.IcosahedronGeometry(0.38, 0), matGlow);
    grp.add(nuc);
    for (let i = 0; i < 2; i++) {
      const a = new THREE.Mesh(new THREE.TorusGeometry(0.68 + i * 0.22, 0.038, 6, 22), i === 0 ? matGlow : matOro);
      a.rotation.set(i === 0 ? Math.PI / 3 : 0, i === 1 ? Math.PI / 3 : 0, 0);
      grp.add(a); grp.userData.anillos.push(a);
    }
  }

  const haz = new THREE.Mesh(new THREE.CylinderGeometry(0.10, 0.56, 8.2, 8, 1, true), matHaz);
  haz.position.y = 3.2;
  grp.add(haz);

  grp.traverse((n) => {
    n.userData = Object.assign(n.userData || {}, { tipo: 'visitante', data: v });
  });
  return grp;
}

function _crearFenomeno3D(f, idx, ancho, alto) {
  const grp = new THREE.Group();
  const txt = `${f.nombre || ''} ${f.tipo || ''} ${f.descripcion || ''}`.toLowerCase();
  const col = new THREE.Color(f.color || (idx % 2 === 0 ? '#a87bff' : '#5ce1ff'));
  const cx = (ancho || 64) * 0.5;
  const cz = (alto || 40) * 0.5;
  grp.position.set(cx, 8.2 + idx * 1.2, cz);

  if (/aurora|solar|eclipse|luz/.test(txt)) {
    const ribbon = new THREE.Mesh(
      new THREE.TorusGeometry(9 + idx * 3, 0.16, 6, 36, Math.PI * 1.4),
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.42 })
    );
    ribbon.rotation.x = Math.PI / 2.2;
    grp.add(ribbon);
    grp.userData.spinZ = 0.22;
  } else if (/grieta|portal|singular|anomalia|anomalía/.test(txt)) {
    const vortex = new THREE.Mesh(
      new THREE.TorusGeometry(3.8 + idx * 1.4, 0.14, 6, 28),
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.65 })
    );
    vortex.rotation.x = 0.55;
    grp.add(vortex);
    grp.userData.spinZ = 0.75;
  } else if (/dorada|festival|milagro|prosper/.test(txt)) {
    // Linternas doradas ascendiendo
    const matL = new THREE.MeshBasicMaterial({ color: 0xffd75e, transparent: true, opacity: 0.85 });
    const geoL = new THREE.OctahedronGeometry(0.18, 0);
    for (let k = 0; k < 10; k++) {
      const m = new THREE.Mesh(geoL, matL);
      m.position.set((Math.cos(k * 0.62) * 10), -2 + (k % 4) * 1.1, Math.sin(k * 0.62) * 7);
      grp.add(m);
    }
    grp.userData.spinY = 0.18;
  } else {
    const halo = new THREE.Mesh(
      new THREE.TorusGeometry(6.8 + idx * 3.0, 0.08, 6, 32),
      new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.36 })
    );
    halo.rotation.x = Math.PI / 2;
    grp.add(halo);
    grp.userData.spinY = 0.12;
  }
  return grp;
}

export function crearGestorEventosFuturos3D(group, alturaFn, pbr = null) {
  const visitantesMap = new Map();
  const arcosGroup = new THREE.Group();
  const vectoresGroup = new THREE.Group();
  const halosGroup = new THREE.Group();
  const fenomenosGroup = new THREE.Group();
  group.add(arcosGroup, vectoresGroup, halosGroup, fenomenosGroup);

  let sigVectores = '', sigArcos = '', sigFenom = '', sigHalos = '';

  function _clearGroup(g) {
    while (g.children.length) {
      const ch = g.children.pop();
      ch.traverse((n) => {
        if (n.geometry) n.geometry.dispose();
        if (n.material && !n.material.userData?.compartidoPBR) {
          if (Array.isArray(n.material)) n.material.forEach(m => m.dispose());
          else n.material.dispose();
        }
      });
    }
  }

  function sincronizar(snap, ancho, alto) {
    if (!snap) return;

    // 1) Visitantes de Otro Plano (cacheados por ID)
    const visList = snap.visitantes || [];
    const visIds = new Set();
    for (const v of visList) {
      const id = String(v.id || v.nombre || `${v.x},${v.y}`);
      visIds.add(id);
      let entry = visitantesMap.get(id);
      if (!entry) {
        const mesh = _crearVisitante3D(v, pbr);
        group.add(mesh);
        entry = { mesh, x: Number(v.x) || 0, z: Number(v.y) || 0, ph: Math.random() * 6.28 };
        visitantesMap.set(id, entry);
      } else {
        entry.x = Number(v.x) || entry.x;
        entry.z = Number(v.y) || entry.z;
        entry.mesh.traverse((n) => { if (n.userData) n.userData.data = v; });
      }
    }
    for (const [id, entry] of visitantesMap.entries()) {
      if (!visIds.has(id)) {
        group.remove(entry.mesh);
        visitantesMap.delete(id);
      }
    }

    // 2) Arcos narrativos (solo reconstruir si cambió la firma)
    const arcos = (snap.arcos || []).slice(0, 6);
    const nSigArc = arcos.map(a => `${a.id || a.titulo}:${a.x},${a.y}`).join('|');
    if (nSigArc !== sigArcos) {
      sigArcos = nSigArc;
      _clearGroup(arcosGroup);
      for (const arc of arcos) {
        const col = new THREE.Color(arc.color || '#9b7dff');
        const y0 = Math.max(0.45, alturaFn(arc.x, arc.y));
        const beam = new THREE.Mesh(
          new THREE.CylinderGeometry(0.06, 0.42, 6.2, 8, 1, true),
          new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.22, side: THREE.DoubleSide, depthWrite: false })
        );
        beam.position.set(arc.x, y0 + 3.1, arc.y);
        const ring = new THREE.Mesh(
          new THREE.RingGeometry(0.6, 0.88, 18),
          new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.56, side: THREE.DoubleSide, depthWrite: false })
        );
        ring.rotation.x = -Math.PI / 2;
        ring.position.set(arc.x, y0 + 0.08, arc.y);
        arcosGroup.add(beam, ring);
      }
    }

    // 3) Vectores parabólicos (comercio / guerra / migración / alianza)
    const vecs = (snap.vectores || []).filter(v => v.x1 !== v.x2 || v.y1 !== v.y2).slice(-10);
    const nSigVec = vecs.map(v => `${v.tipo}:${v.x1},${v.y1}->${v.x2},${v.y2}`).join('|');
    if (nSigVec !== sigVectores) {
      sigVectores = nSigVec;
      _clearGroup(vectoresGroup);
      for (const v of vecs) {
        const dist = Math.hypot(v.x2 - v.x1, v.y2 - v.y1);
        if (dist < 2.0) continue;
        const hArc = Math.min(7.5, 1.5 + dist * 0.17);
        const p0 = new THREE.Vector3(v.x1, Math.max(0.55, alturaFn(v.x1, v.y1)) + 0.25, v.y1);
        const pm = new THREE.Vector3((v.x1 + v.x2) / 2, hArc, (v.y1 + v.y2) / 2);
        const p1 = new THREE.Vector3(v.x2, Math.max(0.55, alturaFn(v.x2, v.y2)) + 0.25, v.y2);
        const curve = new THREE.QuadraticBezierCurve3(p0, pm, p1);
        const tube = new THREE.TubeGeometry(curve, 16, v.tipo === 'guerra' ? 0.075 : 0.052, 4, false);
        const mat = new THREE.MeshBasicMaterial({
          color: new THREE.Color(v.color || '#e8b856'),
          transparent: true, opacity: v.tipo === 'guerra' ? 0.70 : 0.50,
        });
        vectoresGroup.add(new THREE.Mesh(tube, mat));
      }
    }

    // 4) Fenómenos globales
    const fens = (snap.fenomenos || []).slice(0, 3);
    const nSigFen = fens.map(f => `${f.nombre || f.tipo}`).join('|');
    if (nSigFen !== sigFenom) {
      sigFenom = nSigFen;
      _clearGroup(fenomenosGroup);
      fens.forEach((f, idx) => fenomenosGroup.add(_crearFenomeno3D(f, idx, ancho, alto)));
    }

    // 5) Halos de Gobernante y Leyendas vivas (actualizados con su posición)
    const notables = (snap.agentes || []).filter(a => a.j || a.l);
    const nSigH = notables.map(a => `${a.i}:${Math.round(a.x * 2)},${Math.round(a.y * 2)}`).join('|');
    if (nSigH !== sigHalos) {
      sigHalos = nSigH;
      _clearGroup(halosGroup);
      for (const a of notables) {
        const col = a.j ? 0xffd75e : 0xb993ff;
        const ring = new THREE.Mesh(
          new THREE.RingGeometry(0.42, 0.62, 16),
          new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.82, side: THREE.DoubleSide, depthWrite: false })
        );
        ring.rotation.x = -Math.PI / 2;
        ring.position.set(a.x, Math.max(0.50, alturaFn(a.x, a.y)) + 0.08, a.y);
        halosGroup.add(ring);
      }
    }
  }

  function actualizar(dt, animTime) {
    for (const entry of visitantesMap.values()) {
      const m = entry.mesh;
      const baseH = Math.max(0.55, alturaFn(entry.x, entry.z));
      m.position.set(entry.x, baseH + 1.55 + Math.sin(animTime * 2.6 + entry.ph) * 0.25, entry.z);
      m.rotation.y += dt * 0.85;
      for (let i = 0; i < (m.userData.anillos || []).length; i++) {
        m.userData.anillos[i].rotation.z += dt * (1.2 + i * 0.6);
        m.userData.anillos[i].rotation.x += dt * (0.5 + i * 0.25);
      }
      for (let i = 0; i < (m.userData.partes || []).length; i++) {
        m.userData.partes[i].position.y += Math.sin(animTime * 3.0 + i) * 0.0025;
      }
    }
    for (const f of fenomenosGroup.children) {
      if (f.userData.spinZ) f.rotation.z += dt * f.userData.spinZ;
      if (f.userData.spinY) f.rotation.y += dt * f.userData.spinY;
    }
  }

  return { sincronizar, actualizar };
}
