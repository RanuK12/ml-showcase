/**
 * Motor de Físicas 3D Optimizado — Mundo Ranuk v6.5.
 * - Pools InstancedMesh pre-alocados (7 draw calls totales para TODAS las partículas)
 * - Campo global de viento dinámico + ondas Gerstner (sincronizadas con shader GPU del océano)
 * - Flotabilidad hidrodinámica amortiguada (heave/pitch/roll)
 * - Locomoción fluida con steering (lerpAngle, inercia, banking en curvas)
 * - Resortes amortiguados de 2º orden (pop-in y ondas sísmicas)
 */
import * as THREE from '../three.module.min.js';

export function lerpAngle(current, target, t) {
  let diff = ((target - current + Math.PI) % (Math.PI * 2)) - Math.PI;
  if (diff < -Math.PI) diff += Math.PI * 2;
  return current + diff * t;
}

/**
 * Actualiza velocidad suavizada, orientación (shortest-arc yaw), inclinación en curvas (roll)
 * y posición de una entidad sobre el terreno con inercia orgánica.
 */
export function actualizarLocomocionEntidad(c, destX, destY, maxVel, dt, bankFactor = 0.22) {
  const dx = destX - c.x;
  const dy = destY - c.y;
  const dist = Math.hypot(dx, dy);

  if (c.vx === undefined) { c.vx = 0; c.vz = 0; c.yaw = 0; c.bank = 0; }

  // Llegada suave (frena al acercarse al destino)
  const slowR = 0.85;
  const spdTarget = dist > 0.03 ? (dist < slowR ? maxVel * (dist / slowR) : maxVel) : 0;
  const tvx = dist > 0.03 ? (dx / dist) * spdTarget : 0;
  const tvz = dist > 0.03 ? (dy / dist) * spdTarget : 0;

  const accelK = Math.min(1, dt * 7.5);
  c.vx += (tvx - c.vx) * accelK;
  c.vz += (tvz - c.vz) * accelK;

  const pasoX = c.vx * dt;
  const pasoZ = c.vz * dt;
  const paso = Math.hypot(pasoX, pasoZ);

  c.x += pasoX;
  c.y += pasoZ;

  const velAct = Math.hypot(c.vx, c.vz);
  let turnRate = 0;
  if (velAct > 0.08) {
    const yawTarget = Math.atan2(c.vx, c.vz);
    const prevYaw = c.yaw;
    c.yaw = lerpAngle(c.yaw, yawTarget, Math.min(1, dt * 9.5));
    let dyaw = c.yaw - prevYaw;
    if (dyaw > Math.PI) dyaw -= Math.PI * 2;
    if (dyaw < -Math.PI) dyaw += Math.PI * 2;
    turnRate = dt > 0.001 ? dyaw / dt : 0;
  }
  const targetBank = Math.max(-0.32, Math.min(0.32, -turnRate * bankFactor * 0.14));
  c.bank += (targetBank - c.bank) * Math.min(1, dt * 8.0);

  return { dist, paso, vel: velAct, moving: velAct > 0.12 };
}

/**
 * Física aerodinámica realista para Fénix, pegasos, garzas y demás criaturas voladoras.
 * Elimina el bug de histéresis/volteos: el ave siempre vuela en arcos continuos con:
 * - Velocidad 3D con inercia y viento
 * - Órbita suave alrededor de (targetX, targetY)
 * - Pitch de morro según ascenso/descenso + banking real en curvas
 * - Ciclo realista aleteo→planeo en alas de 2 segmentos y estela de brasas para el Fénix
 */
export function actualizarVueloFisico(c, dt, animTime, alturaFn, windFn = getWind, clima = 'despejado', spawnParticula = null) {
  const cr = c.data || { i: 0 };
  const idx = Number(cr.i) || 0;
  if (c.alt === undefined) {
    c.alt = Math.max(alturaFn(c.x, c.y) + 2.8, 3.8);
    c.vx = 0; c.vy = 0; c.vz = 0;
    c.yaw = 0; c.pitch = 0; c.bank = 0;
    c.orbitPh = (idx * 1.73) % (Math.PI * 2);
    c.flapPh = (idx * 2.11) % (Math.PI * 2);
    c.emberAcc = 0;
  }

  // Punto objetivo orbitando suavemente sobre (targetX, targetY) — nunca se detiene ni tirita
  const rad = 2.6 + (idx % 3) * 0.85;
  const omega = 0.52 + (idx % 4) * 0.08;
  c.orbitPh += omega * dt;
  const tx = (c.targetX ?? c.x) + Math.cos(c.orbitPh) * rad;
  const tz = (c.targetY ?? c.y) + Math.sin(c.orbitPh * 0.88) * (rad * 0.82);

  const w = windFn(c.x, c.y, animTime, clima);
  const dx = tx - c.x;
  const dz = tz - c.y;
  const dH = Math.hypot(dx, dz) || 1;
  const cruiseSpd = c.mesh?.userData?.esFenix ? 3.55 : 2.95;
  const desSpd = Math.min(cruiseSpd * 1.35, Math.max(1.85, dH * 0.85));

  const tvx = (dx / dH) * desSpd + w.wx * 0.22;
  const tvz = (dz / dH) * desSpd + w.wz * 0.22;
  const steerK = Math.min(1, dt * 2.4);
  c.vx += (tvx - c.vx) * steerK;
  c.vz += (tvz - c.vz) * steerK;

  c.x += c.vx * dt;
  c.y += c.vz * dt;

  // Ciclo natural: ráfaga de aleteo → planeo suave
  const ciclo = Math.sin(animTime * 0.65 + idx * 1.3);
  const planeando = ciclo > 0.35;
  const flapFreq = planeando ? 2.1 : 8.2;
  c.flapPh += flapFreq * dt;
  const flapRaw = Math.sin(c.flapPh);
  const flapAmp = planeando ? 0.14 : 0.62;
  const flapAngle = planeando ? 0.12 + flapRaw * 0.08 : flapRaw * flapAmp + 0.08;

  // Altitud con inercia + térmica + leve empuje al bajar las alas
  const groundH = alturaFn(c.x, c.y);
  const baseCruise = c.mesh?.userData?.esFenix ? 4.4 : 3.4;
  const termica = Math.sin(animTime * 0.9 + idx * 1.9) * 0.55;
  const targetAlt = Math.max(groundH + 2.5, baseCruise + termica + (idx % 3) * 0.45);
  const tvy = (targetAlt - c.alt) * 1.6 + (planeando ? -0.04 : -flapRaw * 0.16);
  c.vy += (tvy - c.vy) * Math.min(1, dt * 3.0);
  c.alt += c.vy * dt;
  c.alt = Math.max(groundH + 1.9, c.alt);

  // Orientación 3D fluida: yaw hacia adelante (+Z), pitch aerodinámico y banking en giros
  const horizSpd = Math.hypot(c.vx, c.vz);
  if (horizSpd > 0.1) {
    const yawTarget = Math.atan2(c.vx, c.vz);
    const prevYaw = c.yaw;
    c.yaw = lerpAngle(c.yaw, yawTarget, Math.min(1, dt * 5.2));
    let dyaw = c.yaw - prevYaw;
    if (dyaw > Math.PI) dyaw -= Math.PI * 2;
    if (dyaw < -Math.PI) dyaw += Math.PI * 2;
    const turnRate = dt > 0.001 ? dyaw / dt : 0;
    const targetBank = Math.max(-0.58, Math.min(0.58, -turnRate * 0.34));
    c.bank += (targetBank - c.bank) * Math.min(1, dt * 5.5);
  }
  const targetPitch = Math.max(-0.38, Math.min(0.38, -Math.atan2(c.vy, Math.max(0.8, horizSpd)) * 0.85));
  c.pitch += (targetPitch - c.pitch) * Math.min(1, dt * 4.5);

  const m = c.mesh;
  m.position.set(c.x, c.alt, c.y);
  m.rotation.order = 'YXZ';
  m.rotation.y = c.yaw;
  m.rotation.x = c.pitch;
  m.rotation.z = c.bank;

  // Alas articuladas de 2 segmentos con desfase elástico en las puntas
  const tipLag = Math.sin(c.flapPh - 0.75) * (planeando ? 0.06 : 0.42);
  if (m.userData.alaIzq && m.userData.alaDer) {
    m.userData.alaIzq.rotation.z = flapAngle;
    m.userData.alaDer.rotation.z = -flapAngle;
  }
  if (m.userData.puntaIzq && m.userData.puntaDer) {
    m.userData.puntaIzq.rotation.z = tipLag;
    m.userData.puntaDer.rotation.z = -tipLag;
  }
  if (m.userData.colaPlumas) {
    m.userData.colaPlumas.rotation.x = Math.sin(animTime * 4.5 + idx) * 0.14 - c.pitch * 0.5;
    m.userData.colaPlumas.rotation.y = -c.bank * 0.35;
  }

  // Estela de brasas y humo suave exclusiva del Fénix
  if (m.userData.esFenix && spawnParticula) {
    c.emberAcc += dt;
    if (c.emberAcc >= 0.11) {
      c.emberAcc = 0;
      const bx = c.x - Math.sin(c.yaw) * 0.58;
      const bz = c.y - Math.cos(c.yaw) * 0.58;
      spawnParticula(bx, c.alt - 0.06, bz, 'chispa');
      if (Math.random() < 0.38) {
        spawnParticula(bx, c.alt, bz, 'humo');
      }
    }
  }
}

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

/** Suma de 3 ondas tipo Gerstner (exactamente igual al vertex shader GPU de terrain3d.js). */
export function getWaveHeight(x, z, t, clima = 'despejado') {
  const amp = clima === 'tormenta' ? 1.55 : clima === 'viento' ? 1.25 : 0.85;
  const w1 = Math.sin(x * 0.34 + t * 1.45) * 0.042;
  const w2 = Math.cos(z * 0.41 - t * 1.18 + x * 0.16) * 0.032;
  const w3 = Math.sin((x - z) * 0.62 + t * 2.05) * 0.018;
  return (w1 + w2 + w3) * amp;
}

export function getWaveNormal(x, z, t, clima = 'despejado') {
  const eps = 0.35;
  const hx = getWaveHeight(x + eps, z, t, clima) - getWaveHeight(x - eps, z, t, clima);
  const hz = getWaveHeight(x, z + eps, t, clima) - getWaveHeight(x, z - eps, t, clima);
  return new THREE.Vector3(-hx, 2 * eps, -hz).normalize();
}

export function aplicarFlotabilidadBarco(mesh, x, z, t, dt, aguaBaseY = 0.20, clima = 'despejado', heading = 0) {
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
  const targetPitch = Math.atan2(hStern - hBow, len * 2) * 0.9;
  const targetRoll = Math.atan2(hPort - hStar, wid * 2) * 0.9;
  const k = Math.min(1, dt * 6.5);

  mesh.position.set(x, aguaBaseY + heave + 0.03, z);
  mesh.rotation.x += (targetPitch - mesh.rotation.x) * k;
  mesh.rotation.z += (targetRoll - mesh.rotation.z) * k;
}

const GRAVEDAD = -14.5;
const CAPS_BASE = {
  polvo: 72,
  moneda: 42,
  chispa: 80,
  escombro: 64,
  humo: 64,
  agua: 64,
  hoja: 48,
};
const MULT_CALIDAD = { fluido: 0.45, alto: 0.78, ultra: 1.0 };

/**
 * Motor de partículas balísticas 100% InstancedMesh:
 * 7 draw calls totales, 0 group.add/remove por frame, 0 GC churn.
 */
export function crearMotorParticulasFisicas(group, alturaFn, windFn = getWind) {
  const tipos = Object.keys(CAPS_BASE);
  const dummy = new THREE.Object3D();
  const pools = {};
  let multActual = MULT_CALIDAD.alto;

  const defs = {
    polvo:    { geo: new THREE.SphereGeometry(0.065, 5, 4), mat: new THREE.MeshBasicMaterial({ color: 0xe8dec2, transparent: true, opacity: 0.56 }) },
    moneda:   { geo: new THREE.CylinderGeometry(0.085, 0.085, 0.028, 7), mat: new THREE.MeshStandardMaterial({ color: 0xffd740, metalness: 0.85, roughness: 0.22, emissive: 0x553800, emissiveIntensity: 0.4 }) },
    chispa:   { geo: new THREE.OctahedronGeometry(0.068, 0), mat: new THREE.MeshBasicMaterial({ color: 0xffe46b, transparent: true, opacity: 0.92 }) },
    escombro: { geo: new THREE.DodecahedronGeometry(0.082, 0), mat: new THREE.MeshStandardMaterial({ color: 0x7b756f, roughness: 0.92 }) },
    humo:     { geo: new THREE.SphereGeometry(0.115, 6, 5), mat: new THREE.MeshBasicMaterial({ color: 0xdce4ee, transparent: true, opacity: 0.34 }) },
    agua:     { geo: new THREE.SphereGeometry(0.055, 5, 4), mat: new THREE.MeshBasicMaterial({ color: 0x9cecff, transparent: true, opacity: 0.72 }) },
    hoja:     { geo: new THREE.PlaneGeometry(0.11, 0.07), mat: new THREE.MeshBasicMaterial({ color: 0xe89448, side: THREE.DoubleSide, transparent: true, opacity: 0.88 }) },
  };

  for (const tKey of tipos) {
    const cap = CAPS_BASE[tKey];
    const im = new THREE.InstancedMesh(defs[tKey].geo, defs[tKey].mat, cap);
    im.frustumCulled = false;
    im.count = 0;
    im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    group.add(im);
    pools[tKey] = {
      mesh: im,
      cap,
      items: [], // { x,y,z,vx,vy,vz,ax,ay,rx,ry,gravMult,drag,rest,vida,max,sc0 }
      dirty: false,
    };
  }

  function setCalidad(calidad) {
    multActual = MULT_CALIDAD[calidad] || MULT_CALIDAD.alto;
    for (const tKey of tipos) {
      const p = pools[tKey];
      const maxC = Math.max(8, Math.round(p.cap * multActual));
      if (p.items.length > maxC) {
        p.items.length = maxC;
        p.dirty = true;
      }
    }
  }

  function spawn(x, y, z, tipo = 'polvo', velOverride = null) {
    const tKey = pools[tipo] ? tipo : 'polvo';
    const pool = pools[tKey];
    const maxC = Math.max(8, Math.round(pool.cap * multActual));

    let vx = (Math.random() - 0.5) * 1.4;
    let vy = 1.6 + Math.random() * 1.4;
    let vz = (Math.random() - 0.5) * 1.4;
    let gravMult = 1.0, drag = 1.1, rest = 0.0, max = 1.1, sc0 = 1.0;

    if (tKey === 'moneda') {
      vx = (Math.random() - 0.5) * 1.6; vy = 4.2 + Math.random() * 1.8; vz = (Math.random() - 0.5) * 1.6;
      rest = 0.44; max = 1.65;
    } else if (tKey === 'chispa') {
      vx = (Math.random() - 0.5) * 3.8; vy = 2.8 + Math.random() * 2.5; vz = (Math.random() - 0.5) * 3.8;
      gravMult = 0.55; drag = 1.6; rest = 0.30; max = 0.92;
    } else if (tKey === 'escombro') {
      vx = (Math.random() - 0.5) * 4.5; vy = 3.5 + Math.random() * 3.1; vz = (Math.random() - 0.5) * 4.5;
      gravMult = 1.15; rest = 0.42; max = 1.75;
    } else if (tKey === 'humo') {
      vx = (Math.random() - 0.5) * 0.24; vy = 0.85 + Math.random() * 0.42; vz = (Math.random() - 0.5) * 0.24;
      gravMult = -0.05; drag = 0.6; max = 2.7; sc0 = 0.55;
    } else if (tKey === 'agua') {
      vx = (Math.random() - 0.5) * 1.1; vy = 3.6 + Math.random() * 1.9; vz = (Math.random() - 0.5) * 1.1;
      gravMult = 0.85; max = 1.2;
    } else if (tKey === 'hoja') {
      vx = (Math.random() - 0.5) * 1.1; vy = -0.4 - Math.random() * 0.5; vz = (Math.random() - 0.5) * 1.1;
      gravMult = 0.08; drag = 1.4; max = 3.0;
    } else {
      vx = (Math.random() - 0.5) * 0.9; vy = 0.55 + Math.random() * 0.45; vz = (Math.random() - 0.5) * 0.9;
      gravMult = 0.15; drag = 1.8; max = 0.82;
    }

    if (velOverride) {
      if (typeof velOverride.vx === 'number') vx = velOverride.vx;
      if (typeof velOverride.vy === 'number') vy = velOverride.vy;
      if (typeof velOverride.vz === 'number') vz = velOverride.vz;
    }

    const item = {
      x, y, z, vx, vy, vz,
      ax: 0, ay: 0,
      rx: (Math.random() - 0.5) * 8,
      ry: (Math.random() - 0.5) * 8,
      gravMult, drag, rest, vida: 0, max, sc0,
    };
    if (pool.items.length >= maxC) {
      pool.items.shift();
    }
    pool.items.push(item);
    pool.dirty = true;
  }

  function explosion(x, z, intensidad = 1.0, tipo = 'escombro') {
    const baseY = alturaFn(x, z) + 0.35;
    const n = Math.min(26, Math.round(10 * intensidad));
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * Math.PI * 2 + Math.random() * 0.4;
      const spd = (1.6 + Math.random() * 2.8) * Math.sqrt(intensidad);
      spawn(x, baseY, z, i % 3 === 0 ? 'chispa' : tipo, {
        vx: Math.cos(ang) * spd,
        vy: 3.0 + Math.random() * 3.4 * Math.sqrt(intensidad),
        vz: Math.sin(ang) * spd,
      });
    }
    for (let k = 0; k < Math.min(6, Math.round(3 * intensidad)); k++) {
      spawn(x + (Math.random() - 0.5) * 0.5, baseY + 0.3, z + (Math.random() - 0.5) * 0.5, 'humo');
    }
  }

  function actualizar(dt, t, clima = 'despejado') {
    const w = windFn(32, 20, t, clima);
    for (const tKey of tipos) {
      const pool = pools[tKey];
      const items = pool.items;
      if (items.length === 0) {
        if (pool.mesh.count !== 0) pool.mesh.count = 0;
        continue;
      }

      const inflViento = (tKey === 'humo' || tKey === 'hoja') ? 1.25 : tKey === 'polvo' ? 0.55 : 0.14;
      for (let i = items.length - 1; i >= 0; i--) {
        const p = items[i];
        p.vida += dt;
        if (p.vida >= p.max) {
          items[i] = items[items.length - 1];
          items.pop();
          continue;
        }
        p.vx += (w.wx * inflViento - p.vx * p.drag) * dt;
        p.vz += (w.wz * inflViento - p.vz * p.drag) * dt;
        p.vy += GRAVEDAD * p.gravMult * dt;
        if (tKey === 'hoja') p.vx += Math.sin(t * 4.5 + i) * 0.8 * dt;

        p.x += p.vx * dt;
        p.y += p.vy * dt;
        p.z += p.vz * dt;

        const sueloY = alturaFn(p.x, p.z) + 0.04;
        if (p.y < sueloY) {
          p.y = sueloY;
          if (p.rest > 0.05 && Math.abs(p.vy) > 0.6) {
            p.vy = -p.vy * p.rest;
            p.vx *= 0.68;
            p.vz *= 0.68;
          } else {
            p.vy = 0;
            p.vx *= 0.72;
            p.vz *= 0.72;
          }
        }
        p.ax += p.rx * dt;
        p.ay += p.ry * dt;

        const u = p.vida / p.max;
        const sc = tKey === 'humo' ? (p.sc0 + u * 2.0) : Math.max(0.08, 1 - u * 0.82);
        dummy.position.set(p.x, p.y, p.z);
        dummy.rotation.set(p.ax, p.ay, 0);
        dummy.scale.set(sc, sc, sc);
        dummy.updateMatrix();
        pool.mesh.setMatrixAt(i, dummy.matrix);
      }

      pool.mesh.count = items.length;
      pool.mesh.instanceMatrix.needsUpdate = true;
    }
  }

  function dispose() {
    for (const tKey of tipos) {
      group.remove(pools[tKey].mesh);
      defs[tKey].geo.dispose();
      defs[tKey].mat.dispose();
      pools[tKey].items.length = 0;
    }
  }

  return { spawn, explosion, actualizar, setCalidad, dispose };
}

/** Sistema de resortes amortiguados (2º orden) para pop-in de obras y ondas sísmicas. */
export function crearSistemaResortes() {
  const activos = new Map();

  function activarPopConstruccion(mesh) {
    if (!mesh) return;
    const bs = mesh.userData?.baseScale || { x: mesh.scale.x || 1, y: mesh.scale.y || 1, z: mesh.scale.z || 1 };
    mesh.userData.baseScale = bs;
    activos.set(mesh.uuid, {
      mesh, baseScale: bs, val: -0.68, vel: 4.8,
      stiffness: 180, damping: 12, modo: 'pop', ampTilt: 0, phase: Math.random() * 6.28,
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
        mesh, baseScale: bs, val: att * 0.28, vel: att * 3.5,
        stiffness: 140, damping: 7.5, modo: 'quake', ampTilt: att * 0.22, phase: d * 0.8,
      });
    }
  }

  function actualizar(dt) {
    if (activos.size === 0) return false;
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
    return true;
  }

  return { activarPopConstruccion, dispararOndaSismica, actualizar };
}
