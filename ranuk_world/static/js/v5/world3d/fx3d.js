/**
 * FX v5.0 para el motor 3D:
 * - Burbujas/iconos 3D de interacciones sociales (charla, trueque, romance, disputa, asombro)
 * - Meteoritos cayendo físicamente con estela ígnea y onda expansiva
 * - Rayos parpadeantes durante clima tormenta
 * - Tinte estacional en vivo (primavera, verano, otoño, invierno)
 */
import * as THREE from '../../three.module.min.js';

const COLOR_INTERACCION = {
  charla: 0x64c8f0,
  trueque: 0xffd740,
  romance: 0xff7eb6,
  disputa: 0xf05e68,
  asombro: 0xc87bff,
};

function _crearSpriteEmoji(icono, colorHex) {
  const cv = document.createElement('canvas');
  cv.width = 64;
  cv.height = 64;
  const g = cv.getContext('2d');
  g.fillStyle = 'rgba(10, 15, 28, 0.86)';
  g.strokeStyle = '#' + colorHex.toString(16).padStart(6, '0');
  g.lineWidth = 4;
  g.beginPath();
  g.arc(32, 32, 26, 0, Math.PI * 2);
  g.fill();
  g.stroke();
  g.font = '32px system-ui, "Apple Color Emoji", sans-serif';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillText(icono || '💬', 32, 34);
  const tex = new THREE.CanvasTexture(cv);
  const mat = new THREE.SpriteMaterial({ map: tex, transparent: true });
  const sp = new THREE.Sprite(mat);
  sp.scale.set(0.75, 0.75, 1);
  return sp;
}

export function crearGestorFX3D(group, alturaSueloFn) {
  const interaccionesVistas = new Set();
  const activosInt = []; // { sprite, arc, vida, max, baseY }
  const meteoritos = []; // { mesh, x, y, z, vx, vy, vz, impactoY, vida }
  let rayoMesh = null;
  let rayoTimer = 0;

  function sincronizarInteracciones(lista) {
    for (const it of (lista || []).slice(-10)) {
      if (interaccionesVistas.has(it.id)) continue;
      interaccionesVistas.add(it.id);
      if (interaccionesVistas.size > 200) interaccionesVistas.clear();

      const col = COLOR_INTERACCION[it.tipo] || 0x64c8f0;
      const mx = (Number(it.x1) + Number(it.x2)) * 0.5;
      const mz = (Number(it.y1) + Number(it.y2)) * 0.5;
      const baseH = alturaSueloFn(mx, mz) + 1.35;

      const sp = _crearSpriteEmoji(it.icono, col);
      sp.position.set(mx, baseH, mz);
      group.add(sp);

      let arc = null;
      const dist = Math.hypot(it.x2 - it.x1, it.y2 - it.y1);
      if (dist > 0.4) {
        const p0 = new THREE.Vector3(it.x1, alturaSueloFn(it.x1, it.y1) + 0.65, it.y1);
        const pm = new THREE.Vector3(mx, baseH - 0.15, mz);
        const p1 = new THREE.Vector3(it.x2, alturaSueloFn(it.x2, it.y2) + 0.65, it.y2);
        const curve = new THREE.QuadraticBezierCurve3(p0, pm, p1);
        arc = new THREE.Mesh(
          new THREE.TubeGeometry(curve, 10, 0.04, 4, false),
          new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.72 })
        );
        group.add(arc);
      }

      activosInt.push({ sprite: sp, arc, vida: 0, max: 3.4, baseY: baseH });
      while (activosInt.length > 12) {
        const old = activosInt.shift();
        group.remove(old.sprite);
        if (old.sprite.material?.map) old.sprite.material.map.dispose();
        if (old.arc) {
          group.remove(old.arc);
          old.arc.geometry.dispose();
        }
      }
    }
  }

  function lanzarMeteorito(tx, tz) {
    const grp = new THREE.Group();
    const bola = new THREE.Mesh(
      new THREE.DodecahedronGeometry(0.65, 0),
      new THREE.MeshBasicMaterial({ color: 0xff6a24 })
    );
    const halo = new THREE.Mesh(
      new THREE.SphereGeometry(0.92, 8, 8),
      new THREE.MeshBasicMaterial({ color: 0xffd058, transparent: true, opacity: 0.45 })
    );
    grp.add(bola, halo);
    const x0 = tx - 14, y0 = 22, z0 = tz - 10;
    grp.position.set(x0, y0, z0);
    group.add(grp);
    meteoritos.push({
      mesh: grp,
      x: x0, y: y0, z: z0,
      vx: (tx - x0) / 1.4, vy: (0.6 - y0) / 1.4, vz: (tz - z0) / 1.4,
      impactoY: alturaSueloFn(tx, tz) + 0.3,
      vida: 0,
    });
  }

  function actualizar(dt, clima, ancho, alto, spawnParticula) {
    // 1) Burbujas e interacciones sociales
    for (let i = activosInt.length - 1; i >= 0; i--) {
      const a = activosInt[i];
      a.vida += dt;
      if (a.vida >= a.max) {
        group.remove(a.sprite);
        if (a.sprite.material?.map) a.sprite.material.map.dispose();
        if (a.arc) { group.remove(a.arc); a.arc.geometry.dispose(); }
        activosInt.splice(i, 1);
        continue;
      }
      const u = a.vida / a.max;
      a.sprite.position.y = a.baseY + u * 0.95;
      const op = u < 0.2 ? u * 5 : Math.max(0, 1 - (u - 0.2) / 0.8);
      a.sprite.material.opacity = op;
      if (a.arc) a.arc.material.opacity = op * 0.65;
    }

    // 2) Meteoritos cayendo físicamente
    for (let i = meteoritos.length - 1; i >= 0; i--) {
      const m = meteoritos[i];
      m.vida += dt;
      m.x += m.vx * dt;
      m.y += m.vy * dt;
      m.z += m.vz * dt;
      m.mesh.position.set(m.x, m.y, m.z);
      m.mesh.rotation.x += dt * 5;
      m.mesh.rotation.y += dt * 4;
      if (spawnParticula && Math.random() < 0.65) spawnParticula(m.x, m.y, m.z, 'chispa');
      if (m.y <= m.impactoY || m.vida > 2.2) {
        if (spawnParticula) {
          for (let k = 0; k < 12; k++) spawnParticula(m.x, m.impactoY + 0.4, m.z, 'chispa');
        }
        group.remove(m.mesh);
        meteoritos.splice(i, 1);
      }
    }

    // 3) Rayos parpadeantes durante tormenta
    if (rayoTimer > 0) {
      rayoTimer -= dt;
      if (rayoTimer <= 0 && rayoMesh) {
        group.remove(rayoMesh);
        rayoMesh.geometry.dispose();
        rayoMesh = null;
      }
    } else if (clima === 'tormenta' && Math.random() < dt * 0.55) {
      const rx = 6 + Math.random() * Math.max(10, (ancho || 64) - 12);
      const rz = 6 + Math.random() * Math.max(10, (alto || 40) - 12);
      rayoMesh = new THREE.Mesh(
        new THREE.CylinderGeometry(0.08, 0.22, 16, 5),
        new THREE.MeshBasicMaterial({ color: 0xeaf6ff, transparent: true, opacity: 0.92 })
      );
      rayoMesh.position.set(rx, 8.2, rz);
      group.add(rayoMesh);
      rayoTimer = 0.14;
    }
  }

  return { sincronizarInteracciones, lanzarMeteorito, actualizar };
}

export function aplicarEstacion3D(estacion, meshArboles, meshArbolesTop, hemiLight) {
  if (!meshArboles && !hemiLight) return;
  const paletas = {
    primavera: { tree: 0xffffff, hemi: 0xfff8ec, ground: 0x56b058 },
    verano:    { tree: 0xf4ffe8, hemi: 0xfff2cc, ground: 0x4ca64a },
    otono:     { tree: 0xf0b26c, hemi: 0xffd7a8, ground: 0x9c7442 },
    invierno:  { tree: 0xcfe8ff, hemi: 0xdff0ff, ground: 0x9db4cc },
  };
  const p = paletas[estacion] || paletas.primavera;
  if (meshArboles?.material?.color) meshArboles.material.color.setHex(p.tree);
  if (meshArbolesTop?.material?.color) meshArbolesTop.material.color.setHex(p.tree);
  if (hemiLight) {
    hemiLight.color.setHex(p.hemi);
    hemiLight.groundColor.setHex(p.ground);
  }
}
