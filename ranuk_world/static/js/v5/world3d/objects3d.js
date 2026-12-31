/**
 * Objetos vivos reales del mundo en 3D (sincronizados con snap.objetos_mundo).
 * Permite hacer hover/clic (raycasting) sobre barcos, globos, obeliscos,
 * campamentos nómadas, géiseres y cráteres explorables.
 */
import * as THREE from '../../three.module.min.js';

export function crearGestorObjetos3D(group, alturaSueloFn) {
  const mapaMeshes = new Map(); // id -> { mesh, x, y, tx, ty, tipo, ph, data }

  function _crearMesh(o) {
    const grp = new THREE.Group();
    const tipo = o.tipo || 'obelisco_runico';
    const colHex = new THREE.Color(o.color || '#64e0ff');

    if (tipo === 'barco_mercante') {
      const casco = new THREE.Mesh(
        new THREE.BoxGeometry(0.46, 0.22, 1.0),
        new THREE.MeshLambertMaterial({ color: 0x7a4822 })
      );
      casco.position.y = 0.08;
      const proa = new THREE.Mesh(
        new THREE.ConeGeometry(0.32, 0.42, 4),
        new THREE.MeshLambertMaterial({ color: 0x5c3416 })
      );
      proa.rotation.x = Math.PI / 2;
      proa.rotation.y = Math.PI / 4;
      proa.position.set(0, 0.08, 0.62);
      const mastil = new THREE.Mesh(
        new THREE.CylinderGeometry(0.03, 0.035, 1.0, 5),
        new THREE.MeshLambertMaterial({ color: 0x4b2a12 })
      );
      mastil.position.y = 0.55;
      const vela = new THREE.Mesh(
        new THREE.PlaneGeometry(0.58, 0.66),
        new THREE.MeshLambertMaterial({ color: 0xfff5de, side: THREE.DoubleSide })
      );
      vela.position.set(0, 0.66, 0.12);
      const estela = new THREE.Mesh(
        new THREE.PlaneGeometry(0.38, 1.0),
        new THREE.MeshBasicMaterial({ color: 0xdff6ff, transparent: true, opacity: 0.48, side: THREE.DoubleSide })
      );
      estela.rotation.x = -Math.PI / 2;
      estela.position.set(0, -0.02, -0.82);
      grp.add(casco, proa, mastil, vela, estela);
    } else if (tipo === 'globo_aerostatico') {
      const cesta = new THREE.Mesh(
        new THREE.BoxGeometry(0.28, 0.22, 0.28),
        new THREE.MeshLambertMaterial({ color: 0x7c4d25 })
      );
      const globo = new THREE.Mesh(
        new THREE.SphereGeometry(0.62, 12, 10),
        new THREE.MeshLambertMaterial({ color: colHex })
      );
      globo.position.y = 1.15;
      globo.scale.set(1, 1.18, 1);
      const banda = new THREE.Mesh(
        new THREE.TorusGeometry(0.61, 0.055, 6, 16),
        new THREE.MeshBasicMaterial({ color: 0xffe478 })
      );
      banda.position.y = 1.15;
      banda.rotation.x = Math.PI / 2;
      const cuerda1 = new THREE.Mesh(
        new THREE.CylinderGeometry(0.015, 0.015, 0.72, 4),
        new THREE.MeshBasicMaterial({ color: 0xd6c096 })
      );
      cuerda1.position.set(0.11, 0.4, 0.11);
      const cuerda2 = cuerda1.clone();
      cuerda2.position.set(-0.11, 0.4, -0.11);
      grp.add(cesta, globo, banda, cuerda1, cuerda2);
    } else if (tipo === 'obelisco_runico') {
      const base = new THREE.Mesh(
        new THREE.CylinderGeometry(0.34, 0.45, 0.24, 6),
        new THREE.MeshLambertMaterial({ color: 0x4b5362 })
      );
      base.position.y = 0.12;
      const torre = new THREE.Mesh(
        new THREE.ConeGeometry(0.25, 1.55, 4),
        new THREE.MeshLambertMaterial({ color: 0x2a3548 })
      );
      torre.position.y = 0.96;
      const cristal = new THREE.Mesh(
        new THREE.OctahedronGeometry(0.24, 0),
        new THREE.MeshBasicMaterial({ color: colHex })
      );
      cristal.position.y = 2.08;
      const aro = new THREE.Mesh(
        new THREE.TorusGeometry(0.46, 0.03, 5, 18),
        new THREE.MeshBasicMaterial({ color: colHex, transparent: true, opacity: 0.7 })
      );
      aro.rotation.x = Math.PI / 2;
      aro.position.y = 0.15;
      grp.userData.cristal = cristal;
      grp.add(base, torre, cristal, aro);
    } else if (tipo === 'campamento_nomada') {
      const piedras = new THREE.Mesh(
        new THREE.TorusGeometry(0.26, 0.07, 5, 8),
        new THREE.MeshLambertMaterial({ color: 0x6b7280 })
      );
      piedras.rotation.x = Math.PI / 2;
      piedras.position.y = 0.06;
      const llama = new THREE.Mesh(
        new THREE.ConeGeometry(0.18, 0.48, 5),
        new THREE.MeshBasicMaterial({ color: 0xff7a22 })
      );
      llama.position.y = 0.28;
      const tienda1 = new THREE.Mesh(
        new THREE.ConeGeometry(0.44, 0.58, 4),
        new THREE.MeshLambertMaterial({ color: 0xe6d2a2 })
      );
      tienda1.position.set(0.68, 0.29, 0.18);
      const tienda2 = new THREE.Mesh(
        new THREE.ConeGeometry(0.32, 0.45, 4),
        new THREE.MeshLambertMaterial({ color: 0xd96848 })
      );
      tienda2.position.set(-0.56, 0.23, -0.25);
      grp.userData.llama = llama;
      grp.add(piedras, llama, tienda1, tienda2);
    } else if (tipo === 'geiser_termal') {
      const boca = new THREE.Mesh(
        new THREE.CylinderGeometry(0.25, 0.40, 0.18, 8),
        new THREE.MeshLambertMaterial({ color: 0x7a8594 })
      );
      boca.position.y = 0.09;
      const chorro = new THREE.Mesh(
        new THREE.CylinderGeometry(0.18, 0.08, 1.75, 8, 1, true),
        new THREE.MeshBasicMaterial({ color: 0x9cecff, transparent: true, opacity: 0.6, side: THREE.DoubleSide })
      );
      chorro.position.y = 0.95;
      grp.userData.chorro = chorro;
      grp.add(boca, chorro);
    } else {
      // crater_explorable
      const borde = new THREE.Mesh(
        new THREE.TorusGeometry(0.68, 0.14, 6, 16),
        new THREE.MeshLambertMaterial({ color: 0x5c5368 })
      );
      borde.rotation.x = Math.PI / 2;
      borde.position.y = 0.08;
      const nucleo = new THREE.Mesh(
        new THREE.OctahedronGeometry(0.28, 0),
        new THREE.MeshBasicMaterial({ color: colHex })
      );
      nucleo.position.y = 0.72;
      grp.userData.cristal = nucleo;
      grp.add(borde, nucleo);
    }

    // Marcar todos los hijos para raycasting limpio hacia el objeto real
    grp.traverse((node) => {
      node.userData = Object.assign(node.userData || {}, { tipo: 'objeto_mundo', data: o });
    });
    return grp;
  }

  function sincronizar(listaObjetos) {
    const vivos = new Set();
    for (const o of (listaObjetos || [])) {
      vivos.add(o.id);
      let entry = mapaMeshes.get(o.id);
      if (!entry) {
        const mesh = _crearMesh(o);
        group.add(mesh);
        entry = { mesh, x: Number(o.x) || 0, y: Number(o.y) || 0, tx: Number(o.x) || 0, ty: Number(o.y) || 0, tipo: o.tipo, ph: Math.random() * 6.28, data: o };
        mapaMeshes.set(o.id, entry);
      } else {
        entry.tx = Number(o.x) || entry.x;
        entry.ty = Number(o.y) || entry.y;
        entry.data = o;
        entry.mesh.traverse((node) => {
          if (node.userData) node.userData.data = o;
        });
      }
    }
    for (const [id, entry] of mapaMeshes.entries()) {
      if (!vivos.has(id)) {
        group.remove(entry.mesh);
        mapaMeshes.delete(id);
      }
    }
  }

  function actualizar(dt, animTime, spawnParticula) {
    for (const entry of mapaMeshes.values()) {
      const m = entry.mesh;
      const k = Math.min(1, dt * 1.4);
      const dx = entry.tx - entry.x;
      const dy = entry.ty - entry.y;
      entry.x += dx * k;
      entry.y += dy * k;
      const baseH = alturaSueloFn(entry.x, entry.y);

      if (entry.tipo === 'barco_mercante') {
        m.position.set(entry.x, 0.28 + Math.sin(animTime * 2.4 + entry.ph) * 0.045, entry.y);
        if (Math.hypot(dx, dy) > 0.03) m.rotation.y = Math.atan2(dx, dy);
        m.rotation.z = Math.sin(animTime * 2.1 + entry.ph) * 0.085;
      } else if (entry.tipo === 'globo_aerostatico') {
        m.position.set(entry.x, baseH + 4.4 + Math.sin(animTime * 1.4 + entry.ph) * 0.45, entry.y);
        m.rotation.y += dt * 0.35;
      } else if (entry.tipo === 'obelisco_runico' || entry.tipo === 'crater_explorable') {
        m.position.set(entry.x, baseH, entry.y);
        const c = m.userData.cristal;
        if (c) {
          c.rotation.y += dt * 2.1;
          c.position.y = (entry.tipo === 'obelisco_runico' ? 2.08 : 0.72) + Math.sin(animTime * 2.8 + entry.ph) * 0.16;
        }
      } else if (entry.tipo === 'campamento_nomada') {
        m.position.set(entry.x, baseH, entry.y);
        const ll = m.userData.llama;
        if (ll) ll.scale.set(1, 0.85 + Math.sin(animTime * 14 + entry.ph) * 0.22, 1);
        if (spawnParticula && Math.random() < 0.025) spawnParticula(entry.x, baseH + 0.4, entry.y, 'chispa');
      } else if (entry.tipo === 'geiser_termal') {
        m.position.set(entry.x, baseH, entry.y);
        const ch = m.userData.chorro;
        if (ch) {
          const pulso = Math.max(0.06, Math.sin(animTime * 1.8 + entry.ph));
          ch.scale.set(1, pulso, 1);
          ch.position.y = 0.14 + pulso * 0.82;
          ch.material.opacity = pulso * 0.62;
        }
      }
    }
  }

  return { sincronizar, actualizar };
}
