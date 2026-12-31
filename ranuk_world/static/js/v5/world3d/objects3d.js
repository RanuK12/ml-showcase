/**
 * Objetos vivos reales del mundo en 3D v6.0 (sincronizados con snap.objetos_mundo).
 * Soporta materiales PBR y flotabilidad hidrodinámica opcionales (totalmente retrocompatible).
 */
import * as THREE from '../../three.module.min.js';

export function crearGestorObjetos3D(group, alturaSueloFn, pbr = null, physics = null) {
  const mapaMeshes = new Map();

  function _mat(key, fallbackHex, extra = {}) {
    if (pbr) return pbr.obtenerMaterialTintado(key, fallbackHex, extra);
    return new THREE.MeshLambertMaterial({ color: fallbackHex, ...extra });
  }

  function _crearMesh(o) {
    const grp = new THREE.Group();
    const tipo = o.tipo || 'obelisco_runico';
    const colHex = new THREE.Color(o.color || '#64e0ff');

    if (tipo === 'barco_mercante') {
      const matMadera = _mat('woodPlanks', 0x8b562e);
      const matOsc = _mat('woodPlanks', 0x5d3618);
      const matVela = pbr
        ? pbr.obtenerMaterialTintado('timberPlaster', 0xfff5de, { roughness: 0.85, side: THREE.DoubleSide })
        : new THREE.MeshLambertMaterial({ color: 0xfff5de, side: THREE.DoubleSide });

      const casco = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.24, 1.05), matMadera);
      casco.position.y = 0.08;
      const popa = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.20, 0.34), matOsc);
      popa.position.set(0, 0.24, -0.34);
      const proa = new THREE.Mesh(new THREE.ConeGeometry(0.34, 0.50, 4), matOsc);
      proa.rotation.x = Math.PI / 2;
      proa.rotation.y = Math.PI / 4;
      proa.position.set(0, 0.09, 0.68);
      const baupres = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.03, 0.52, 6), matOsc);
      baupres.rotation.x = Math.PI / 2 - 0.35;
      baupres.position.set(0, 0.24, 0.88);
      const mastil = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.04, 1.12, 7), matOsc);
      mastil.position.y = 0.60;
      const vela = new THREE.Mesh(new THREE.PlaneGeometry(0.66, 0.72, 4, 2), matVela);
      const vp = vela.geometry.attributes.position;
      for (let i = 0; i < vp.count; i++) {
        vp.setZ(i, Math.cos(vp.getX(i) * 2.4) * 0.09);
      }
      vela.geometry.computeVertexNormals();
      vela.position.set(0, 0.72, 0.14);
      const estela = new THREE.Mesh(
        new THREE.PlaneGeometry(0.42, 1.25),
        new THREE.MeshBasicMaterial({ color: 0xe6f8ff, transparent: true, opacity: 0.44, side: THREE.DoubleSide })
      );
      estela.rotation.x = -Math.PI / 2;
      estela.position.set(0, -0.02, -0.95);
      grp.add(casco, popa, proa, baupres, mastil, vela, estela);
    } else if (tipo === 'globo_aerostatico') {
      const cesta = new THREE.Mesh(new THREE.BoxGeometry(0.30, 0.24, 0.30), _mat('woodPlanks', 0x865328));
      const pts = [];
      for (let i = 0; i <= 10; i++) {
        const t = i / 10;
        const r = t < 0.25 ? 0.18 + t * 1.45 : Math.sin(((t - 0.05) / 0.95) * Math.PI) * 0.66;
        pts.push(new THREE.Vector2(Math.max(0.02, r), t * 1.42));
      }
      const envGeo = new THREE.LatheGeometry(pts, 18);
      const envMat = pbr ? pbr.materials.balloon : new THREE.MeshLambertMaterial({ color: colHex });
      const globo = new THREE.Mesh(envGeo, envMat);
      globo.position.y = 0.56;
      const quemador = new THREE.Mesh(
        new THREE.ConeGeometry(0.08, 0.22, 6),
        new THREE.MeshBasicMaterial({ color: 0xffaa33 })
      );
      quemador.position.y = 0.42;
      grp.add(cesta, globo, quemador);
      for (const [rx, rz] of [[-0.12, -0.12], [0.12, -0.12], [-0.12, 0.12], [0.12, 0.12]]) {
        const cuerda = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.56, 4), _mat('darkIron', 0x443a32));
        cuerda.position.set(rx, 0.36, rz);
        grp.add(cuerda);
      }
    } else if (tipo === 'obelisco_runico') {
      const base = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.50, 0.26, 8), _mat('stoneBrick', 0x5c6474));
      base.position.y = 0.13;
      const torre = new THREE.Mesh(new THREE.ConeGeometry(0.26, 1.62, 4), _mat('mountainRock', 0x2f3b50));
      torre.position.y = 0.98;
      const matCris = pbr
        ? pbr.obtenerMaterialTintado('crystal', colHex.getHex(), { emissive: colHex.getHex(), emissiveIntensity: 0.7 })
        : new THREE.MeshBasicMaterial({ color: colHex });
      const cristal = new THREE.Mesh(new THREE.OctahedronGeometry(0.24, 0), matCris);
      cristal.position.y = 2.12;
      const aro = new THREE.Mesh(
        new THREE.TorusGeometry(0.48, 0.032, 8, 22),
        new THREE.MeshBasicMaterial({ color: colHex, transparent: true, opacity: 0.72 })
      );
      aro.rotation.x = Math.PI / 2;
      aro.position.y = 0.16;
      grp.userData.cristal = cristal;
      grp.add(base, torre, cristal, aro);
    } else if (tipo === 'campamento_nomada') {
      const piedras = new THREE.Mesh(new THREE.TorusGeometry(0.26, 0.07, 6, 10), _mat('mountainRock', 0x6b7280));
      piedras.rotation.x = Math.PI / 2;
      piedras.position.y = 0.06;
      const llama = new THREE.Mesh(
        new THREE.ConeGeometry(0.18, 0.48, 6),
        new THREE.MeshBasicMaterial({ color: 0xff7a22 })
      );
      llama.position.y = 0.28;
      const tienda1 = new THREE.Mesh(new THREE.ConeGeometry(0.46, 0.60, 6), _mat('timberPlaster', 0xe6d2a2));
      tienda1.position.set(0.70, 0.30, 0.18);
      const tienda2 = new THREE.Mesh(new THREE.ConeGeometry(0.34, 0.46, 6), _mat('roofTerracotta', 0xd96848));
      tienda2.position.set(-0.56, 0.23, -0.25);
      grp.userData.llama = llama;
      grp.add(piedras, llama, tienda1, tienda2);
    } else if (tipo === 'geiser_termal') {
      const boca = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.44, 0.20, 10), _mat('mountainRock', 0x7c8796));
      boca.position.y = 0.08;
      const chorro = new THREE.Mesh(
        new THREE.CylinderGeometry(0.20, 0.08, 1.85, 10, 1, true),
        new THREE.MeshBasicMaterial({ color: 0xa4f0ff, transparent: true, opacity: 0.52, side: THREE.DoubleSide })
      );
      chorro.position.y = 0.95;
      grp.userData.chorro = chorro;
      grp.add(boca, chorro);
    } else {
      const borde = new THREE.Mesh(new THREE.TorusGeometry(0.70, 0.16, 8, 18), _mat('mountainRock', 0x52485e));
      borde.rotation.x = Math.PI / 2;
      borde.position.y = 0.08;
      const matNuc = pbr
        ? pbr.obtenerMaterialTintado('crystal', colHex.getHex(), { emissive: colHex.getHex(), emissiveIntensity: 0.8 })
        : new THREE.MeshBasicMaterial({ color: colHex });
      const nucleo = new THREE.Mesh(new THREE.OctahedronGeometry(0.30, 0), matNuc);
      nucleo.position.y = 0.78;
      grp.userData.cristal = nucleo;
      grp.add(borde, nucleo);
    }

    grp.traverse((node) => {
      node.userData = Object.assign(node.userData || {}, { tipo: 'objeto_mundo', data: o });
      if (node.isMesh && !node.material?.isMeshBasicMaterial) {
        node.castShadow = true;
        node.receiveShadow = true;
      }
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
        entry = {
          mesh, x: Number(o.x) || 0, y: Number(o.y) || 0,
          tx: Number(o.x) || 0, ty: Number(o.y) || 0,
          tipo: o.tipo, ph: Math.random() * 6.28, heading: 0, data: o,
        };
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

  function actualizar(dt, animTime, spawnParticula, clima = 'despejado') {
    for (const entry of mapaMeshes.values()) {
      const m = entry.mesh;
      const k = Math.min(1, dt * 1.4);
      const dx = entry.tx - entry.x;
      const dy = entry.ty - entry.y;
      entry.x += dx * k;
      entry.y += dy * k;
      const baseH = alturaSueloFn(entry.x, entry.y);

      if (entry.tipo === 'barco_mercante') {
        if (Math.hypot(dx, dy) > 0.03) entry.heading = Math.atan2(dx, dy);
        m.rotation.y = entry.heading;
        if (physics && physics.aplicarFlotabilidadBarco) {
          physics.aplicarFlotabilidadBarco(m, entry.x, entry.y, animTime, dt, 0.24, clima, entry.heading);
        } else {
          m.position.set(entry.x, 0.26 + Math.sin(animTime * 2.4 + entry.ph) * 0.045, entry.y);
          m.rotation.z = Math.sin(animTime * 2.1 + entry.ph) * 0.085;
        }
      } else if (entry.tipo === 'globo_aerostatico') {
        m.position.set(entry.x, baseH + 4.5 + Math.sin(animTime * 1.4 + entry.ph) * 0.45, entry.y);
        m.rotation.y += dt * 0.28;
      } else if (entry.tipo === 'obelisco_runico' || entry.tipo === 'crater_explorable') {
        m.position.set(entry.x, baseH, entry.y);
        const c = m.userData.cristal;
        if (c) {
          c.rotation.y += dt * 2.1;
          c.position.y = (entry.tipo === 'obelisco_runico' ? 2.12 : 0.78) + Math.sin(animTime * 2.8 + entry.ph) * 0.16;
        }
      } else if (entry.tipo === 'campamento_nomada') {
        m.position.set(entry.x, baseH, entry.y);
        const ll = m.userData.llama;
        if (ll) ll.scale.set(1, 0.85 + Math.sin(animTime * 14 + entry.ph) * 0.22, 1);
        if (spawnParticula && Math.random() < 0.03) spawnParticula(entry.x, baseH + 0.42, entry.y, 'chispa');
        if (spawnParticula && Math.random() < 0.025) spawnParticula(entry.x, baseH + 0.55, entry.y, 'humo');
      } else if (entry.tipo === 'geiser_termal') {
        m.position.set(entry.x, baseH, entry.y);
        const ch = m.userData.chorro;
        if (ch) {
          const pulso = Math.max(0.06, Math.sin(animTime * 1.8 + entry.ph));
          ch.scale.set(1, pulso, 1);
          ch.position.y = 0.14 + pulso * 0.85;
          ch.material.opacity = pulso * 0.58;
          if (spawnParticula && pulso > 0.65 && Math.random() < 0.18) {
            spawnParticula(entry.x, baseH + 0.45, entry.y, 'agua');
          }
        }
      }
    }
  }

  return { sincronizar, actualizar };
}
