/**
 * Motor de Físicas 3D — Mundo Ranuk v6.0.
 * Incluye:
 * - Campo global de viento dinámico (espacial + temporal + clima)
 * - Ondas hidrodinámicas (compartidas con el océano) y flotabilidad de barcos
 * - Partículas balísticas con gravedad, drag, rebote contra heightfield real y empuje de viento
 * - Sistema de resortes amortiguados (pop de construcción y ondas sísmicas)
 */
import * as THREE from '../three.module.min.js';

export function getWind(x, z, t, clima = 'despejado') {
  const baseAmp = clima === 'tormenta' ? 2.6 : clima === 'viento' ? 1.9 : clima === 'lluvia' ? 1.15 : 0.65;
  const phase = t * 0.28 + x * 0.045 + z * 0.035;
  const angle = Math.sin(t * 0.11) * 0.55 + Math.cos(phase * 0.4) * 0.35 + 0.4;
  const gust = 0.72 + 0.28 * Math.sin(t * 1.3 + x * 0.12 - z * 0.08);
  const speed = baseAmp * gust;
  return {
    wx: Math.cos(angle) * speed,
    wz: Math.sin(angle) * speed,
    speed,
    angle,
  };
}

/** Suma de 3 ondas tipo Gerstner (misma fórmula usada por el océano en terrain3d.js). */
export function getWaveHeight(x, z, t, clima = 'despejado') {
  const amp = clima === 'tormenta' ? 1.75 : clima === 'viento' ? 1.35 : 1.0;
  const w1 = Math.sin(x * 0.34 + t * 1.45) * 0.055;
  const w2 = Math.cos(z * 0.41 - t * 1.18 + x * 0.16) * 0.042;
  const w3 = Math.sin((x - z) * 0.62 + t * 2.05) * 0.022;
  return (w1 + w2 + w3) * amp;
}

export function getWaveNormal(x, z, t, clima = 'despejado') {
  const eps = 0.35;
  const hx = getWaveHeight(x + eps, z, t, clima) - getWaveHeight(x - eps, z, t, clima);
  const hz = getWaveHeight(x, z + eps, t, clima) - getWaveHeight(x, z - eps, t, clima);
  return new THREE.Vector3(-hx, 2 * eps, -hz).normalize();
}

/** Calcula heave, pitch y roll físicamente coherentes para un barco a partir de 4 puntos del casco. */
export function aplicarFlotabilidadBarco(mesh, x, z, t, dt, aguaBaseY = 0.22, clima = 'despejado', heading = 0) {
  const len = 0.55;
  const wid = 0.28;
  const fx = Math.sin(heading);
  const fz = Math.cos(heading);
  const rx = Math.cos(heading);
  const rz = -Math.sin(heading);

  const hBow = getWaveHeight(x + fx * len, z + fz * len, t, clima);
  const hStern = getWaveHeight(x - fx * len, z - fz * len, t, clima);
  const hPort = getWaveHeight(x - rx * wid, z - rz * wid, t, clima);
  const hStar = getWaveHeight(x + rx * wid, z + rz * wid, t, clima);

  const heave = (hBow + hStern + hPort + hStar) * 0.25;
  const targetPitch = Math.atan2(hStern - hBow, len * 2) * 0.95;
  const targetRoll = Math.atan2(hPort - hStar, wid * 2) * 0.95;
  const k = Math.min(1, dt * 6.5);

  mesh.position.set(x, aguaBaseY + heave + 0.02, z);
  mesh.rotation.x += (targetPitch - mesh.rotation.x) * k;
  mesh.rotation.z += (targetRoll - mesh.rotation.z) * k;
}

const GRAVEDAD = -14.5;
const LIMITE_CALIDAD = { fluido: 110, alto: 240, ultra: 400 };

export function crearMotorParticulasFisicas(group, alturaFn, windFn = getWind) {
  const particulas = [];
  let maxParticulas = LIMITE_CALIDAD.alto;

  const geos = {
    polvo: new THREE.SphereGeometry(0.065, 5, 4),
    moneda: new THREE.CylinderGeometry(0.085, 0.085, 0.028, 8),
    chispa: new THREE.OctahedronGeometry(0.068, 0),
    escombro: new THREE.DodecahedronGeometry(0.08, 0),
    humo: new THREE.SphereGeometry(0.11, 6, 5),
    agua: new THREE.SphereGeometry(0.055, 5, 4),
    hoja: new THREE.PlaneGeometry(0.11, 0.07),
  };

  const mats = {
    polvo: new THREE.MeshBasicMaterial({ color: 0xe8dec2, transparent: true, opacity: 0.58 }),
    moneda: new THREE.MeshStandardMaterial({ color: 0xffd740, metalness: 0.85, roughness: 0.22, emissive: 0x553800, emissiveIntensity: 0.4 }),
    chispa: new THREE.MeshBasicMaterial({ color: 0xffe46b, transparent: true, opacity: 0.95 }),
    escombro: new THREE.MeshStandardMaterial({ color: 0x7b756f, roughness: 0.92 }),
    humo: new THREE.MeshBasicMaterial({ color: 0xdce4ee, transparent: true, opacity: 0.36 }),
    agua: new THREE.MeshBasicMaterial({ color: 0x9cecff, transparent: true, opacity: 0.72 }),
    hoja: new THREE.MeshBasicMaterial({ color: 0xe89448, side: THREE.DoubleSide, transparent: true, opacity: 0.88 }),
  };

  function setCalidad(calidad) {
    maxParticulas = LIMITE_CALIDAD[calidad] || LIMITE_CALIDAD.alto;
    while (particulas.length > maxParticulas) {
      const old = particulas.shift();
      group.remove(old.mesh);
    }
  }

  function spawn(x, y, z, tipo = 'polvo', velOverride = null) {
    if (particulas.length >= maxParticulas) {
      // Reutilizar hueco eliminando la más vieja sin alocar en exceso
      const old = particulas.shift();
      group.remove(old.mesh);
    }
    const tKey = geos[tipo] ? tipo : 'polvo';
    const mesh = new THREE.Mesh(geos[tKey], mats[tKey]);
    mesh.position.set(x, y, z);
    group.add(mesh);

    let vx = (Math.random() - 0.5) * 1.4;
    let vy = 1.6 + Math.random() * 1.4;
    let vz = (Math.random() - 0.5) * 1.4;
    let gravMult = 1.0;
    let drag = 1.1;
    let restitucion = 0.0;
    let maxVida = 1.1;

    if (tKey === 'moneda') {
      vx = (Math.random() - 0.5) * 1.6;
      vy = 4.2 + Math.random() * 1.8;
      vz = (Math.random() - 0.5) * 1.6;
      restitucion = 0.44;
      maxVida = 1.65;
    } else if (tKey === 'chispa') {
      vx = (Math.random() - 0.5) * 3.8;
      vy = 2.8 + Math.random() * 2.6;
      vz = (Math.random() - 0.5) * 3.8;
      gravMult = 0.55;
      drag = 1.6;
      restitucion = 0.3;
      maxVida = 0.95;
    } else if (tKey === 'escombro') {
      vx = (Math.random() - 0.5) * 4.5;
      vy = 3.5 + Math.random() * 3.2;
      vz = (Math.random() - 0.5) * 4.5;
      gravMult = 1.15;
      restitucion = 0.42;
      maxVida = 1.8;
    } else if (tKey === 'humo') {
      vx = (Math.random() - 0.5) * 0.25;
      vy = 0.85 + Math.random() * 0.45;
      vz = (Math.random() - 0.5) * 0.25;
      gravMult = -0.05; // flotabilidad positiva
      drag = 0.6;
      maxVida = 2.8;
    } else if (tKey === 'agua') {
      vx = (Math.random() - 0.5) * 1.1;
      vy = 3.6 + Math.random() * 1.9;
      vz = (Math.random() - 0.5) * 1.1;
      gravMult = 0.85;
      maxVida = 1.25;
    } else if (tKey === 'hoja') {
      vx = (Math.random() - 0.5) * 1.2;
      vy = -0.4 - Math.random() * 0.5;
      vz = (Math.random() - 0.5) * 1.2;
      gravMult = 0.08;
      drag = 1.4;
      maxVida = 3.2;
    } else {
      // polvo
      vx = (Math.random() - 0.5) * 0.9;
      vy = 0.55 + Math.random() * 0.5;
      vz = (Math.random() - 0.5) * 0.9;
      gravMult = 0.15;
      drag = 1.8;
      maxVida = 0.85;
    }

    if (velOverride) {
      if (typeof velOverride.vx === 'number') vx = velOverride.vx;
      if (typeof velOverride.vy === 'number') vy = velOverride.vy;
      if (typeof velOverride.vz === 'number') vz = velOverride.vz;
    }

    particulas.push({
      mesh, tipo: tKey,
      vx, vy, vz,
      rx: (Math.random() - 0.5) * 8,
      ry: (Math.random() - 0.5) * 8,
      gravMult, drag, restitucion,
      vida: 0, maxVida,
      escalaIni: tKey === 'humo' ? 0.55 : 1.0,
    });
  }

  function explosion(x, z, intensidad = 1.0, tipo = 'escombro') {
    const baseY = alturaFn(x, z) + 0.35;
    const n = Math.min(28, Math.round(10 * intensidad));
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * Math.PI * 2 + Math.random() * 0.4;
      const spd = (1.6 + Math.random() * 2.8) * Math.sqrt(intensidad);
      spawn(x, baseY, z, i % 3 === 0 ? 'chispa' : tipo, {
        vx: Math.cos(ang) * spd,
        vy: 3.0 + Math.random() * 3.5 * Math.sqrt(intensidad),
        vz: Math.sin(ang) * spd,
      });
    }
    for (let k = 0; k < Math.min(6, Math.round(3 * intensidad)); k++) {
      spawn(x + (Math.random() - 0.5) * 0.5, baseY + 0.3, z + (Math.random() - 0.5) * 0.5, 'humo');
    }
  }

  function actualizar(dt, t, clima = 'despejado') {
    for (let i = particulas.length - 1; i >= 0; i--) {
      const p = particulas[i];
      p.vida += dt;
      if (p.vida >= p.maxVida) {
        group.remove(p.mesh);
        particulas.splice(i, 1);
        continue;
      }

      const w = windFn(p.mesh.position.x, p.mesh.position.z, t, clima);
      const inflViento = (p.tipo === 'humo' || p.tipo === 'hoja') ? 1.25 : p.tipo === 'polvo' ? 0.55 : 0.14;
      p.vx += (w.wx * inflViento - p.vx * p.drag) * dt;
      p.vz += (w.wz * inflViento - p.vz * p.drag) * dt;
      p.vy += GRAVEDAD * p.gravMult * dt;

      if (p.tipo === 'hoja') {
        p.vx += Math.sin(t * 4.5 + i) * 0.8 * dt;
      }

      p.mesh.position.x += p.vx * dt;
      p.mesh.position.y += p.vy * dt;
      p.mesh.position.z += p.vz * dt;

      // Colisión real con el heightfield suave del terreno
      const sueloY = alturaFn(p.mesh.position.x, p.mesh.position.z) + 0.04;
      if (p.mesh.position.y < sueloY) {
        p.mesh.position.y = sueloY;
        if (p.restitucion > 0.05 && Math.abs(p.vy) > 0.6) {
          p.vy = -p.vy * p.restitucion;
          p.vx *= 0.68;
          p.vz *= 0.68;
        } else {
          p.vy = 0;
          p.vx *= 0.72;
          p.vz *= 0.72;
        }
      }

      p.mesh.rotation.x += p.rx * dt;
      p.mesh.rotation.y += p.ry * dt;

      const u = p.vida / p.maxVida;
      if (p.tipo === 'humo') {
        const sc = p.escalaIni + u * 2.1;
        p.mesh.scale.set(sc, sc, sc);
      } else {
        const sc = Math.max(0.08, 1 - u * 0.82);
        p.mesh.scale.set(sc, sc, sc);
      }
    }
  }

  function dispose() {
    for (const p of particulas) group.remove(p.mesh);
    particulas.length = 0;
    for (const k of Object.keys(geos)) geos[k].dispose();
    for (const k of Object.keys(mats)) mats[k].dispose();
  }

  return { spawn, explosion, actualizar, setCalidad, dispose };
}

/** Sistema de resortes amortiguados (2º orden) para pop-in de obras y ondas sísmicas. */
export function crearSistemaResortes() {
  const activos = new Map(); // uuid -> { mesh, baseScale, val, vel, stiffness, damping, modo, phase }

  function activarPopConstruccion(mesh) {
    if (!mesh) return;
    const bs = mesh.userData?.baseScale || { x: mesh.scale.x || 1, y: mesh.scale.y || 1, z: mesh.scale.z || 1 };
    mesh.userData.baseScale = bs;
    activos.set(mesh.uuid, {
      mesh,
      baseScale: bs,
      val: -0.68, // empieza aplastado/pequeño y rebota elásticamente
      vel: 4.8,
      stiffness: 180,
      damping: 12,
      modo: 'pop',
      ampTilt: 0,
      phase: Math.random() * 6.28,
    });
  }

  function dispararOndaSismica(cx, cz, radio, fuerza, edificiosGroup) {
    if (!edificiosGroup) return;
    const rMax = Math.max(4, radio || 12);
    for (const mesh of edificiosGroup.children) {
      const d = Math.hypot(mesh.position.x - cx, mesh.position.z - cz);
      if (d > rMax) continue;
      const att = (1 - d / rMax) * (fuerza || 1.0);
      if (att < 0.06) continue;
      const bs = mesh.userData?.baseScale || { x: mesh.scale.x || 1, y: mesh.scale.y || 1, z: mesh.scale.z || 1 };
      mesh.userData.baseScale = bs;
      activos.set(mesh.uuid, {
        mesh,
        baseScale: bs,
        val: att * 0.28,
        vel: att * 3.5,
        stiffness: 140,
        damping: 7.5,
        modo: 'quake',
        ampTilt: att * 0.22,
        phase: d * 0.8,
      });
    }
  }

  function actualizar(dt) {
    for (const [uuid, s] of activos.entries()) {
      if (!s.mesh || !s.mesh.parent) {
        activos.delete(uuid);
        continue;
      }
      const acc = -s.stiffness * s.val - s.damping * s.vel;
      s.vel += acc * dt;
      s.val += s.vel * dt;
      s.phase += dt * 18;

      if (Math.abs(s.val) < 0.004 && Math.abs(s.vel) < 0.02) {
        s.mesh.scale.set(s.baseScale.x, s.baseScale.y, s.baseScale.z);
        if (s.modo === 'quake') {
          s.mesh.rotation.x = 0;
          s.mesh.rotation.z = 0;
        }
        activos.delete(uuid);
        continue;
      }

      if (s.modo === 'pop') {
        const sy = Math.max(0.15, 1 + s.val);
        const sxz = Math.max(0.35, 1 - s.val * 0.45);
        s.mesh.scale.set(s.baseScale.x * sxz, s.baseScale.y * sy, s.baseScale.z * sxz);
      } else {
        const sy = Math.max(0.75, 1 + Math.sin(s.phase) * s.val * 0.35);
        const tilt = Math.sin(s.phase) * s.val * s.ampTilt * 3.2;
        s.mesh.scale.set(s.baseScale.x, s.baseScale.y * sy, s.baseScale.z);
        s.mesh.rotation.z = tilt;
        s.mesh.rotation.x = Math.cos(s.phase * 0.85) * s.val * s.ampTilt * 2.2;
      }
    }
  }

  return { activarPopConstruccion, dispararOndaSismica, actualizar };
}
