/**
 * Mundo Ranuk v7.0 — Capa 3D del Mundo Bajo Tierra Descubrible (InstancedMesh).
 * Se alterna instantáneamente con la Superficie sin reconstruir geometrías ni consumir memoria extra.
 */
import * as THREE from '../three.module.min.js';

const COLORES_SUB = {
  0: 0x1e2330, // roca excavada
  1: 0x394158, // galería de caverna
  2: 0x1b89b8, // río subterráneo
  3: 0x7cf0ff, // gruta de cristal
  4: 0xd6a44a, // ruinas subterráneas
  5: 0xff521c, // magma
  6: 0x48f09c, // hongos bioluminiscentes
  7: 0xb896ff, // veta mineral profunda
};

export function crearSubsuelo3D(scene) {
  const root = new THREE.Group();
  root.visible = false;
  scene.add(root);

  const geoBloque = new THREE.BoxGeometry(0.98, 1.0, 0.98);
  const geoCristal = new THREE.OctahedronGeometry(0.32, 0);
  const geoHongo = new THREE.ConeGeometry(0.28, 0.42, 7);
  const geoAcceso = new THREE.TorusGeometry(0.55, 0.12, 8, 16);
  const geoCriatura = new THREE.SphereGeometry(0.22, 8, 6);

  const matNiebla = new THREE.MeshStandardMaterial({ color: 0x0b0e18, roughness: 0.95, metalness: 0.05 });
  const matSuelo = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.85, metalness: 0.1 });
  const matCristal = new THREE.MeshStandardMaterial({ color: 0x7cf0ff, emissive: 0x38d8ff, emissiveIntensity: 1.15, roughness: 0.25, metalness: 0.4 });
  const matHongo = new THREE.MeshStandardMaterial({ color: 0x48f09c, emissive: 0x18c474, emissiveIntensity: 0.95, roughness: 0.4 });
  const matMagma = new THREE.MeshStandardMaterial({ color: 0xff521c, emissive: 0xff3b00, emissiveIntensity: 1.4, roughness: 0.35 });
  const matAcceso = new THREE.MeshStandardMaterial({ color: 0xffd966, emissive: 0xd99b26, emissiveIntensity: 0.9, roughness: 0.3, metalness: 0.6 });
  const matCriatura = new THREE.MeshStandardMaterial({ color: 0x9cf0ff, emissive: 0x48c4f0, emissiveIntensity: 0.9 });

  let meshNiebla = null;
  let meshSuelo = null;
  let meshCristal = null;
  let meshHongo = null;
  let meshMagma = null;
  let meshAccesos = null;
  let meshCriaturas = null;
  let ultimaVersion = -1;
  let criaturasData = [];

  const dummy = new THREE.Object3D();
  const colorTmp = new THREE.Color();

  function _limpiarMeshes() {
    for (const m of [meshNiebla, meshSuelo, meshCristal, meshHongo, meshMagma, meshAccesos, meshCriaturas]) {
      if (m) root.remove(m);
    }
    meshNiebla = meshSuelo = meshCristal = meshHongo = meshMagma = meshAccesos = meshCriaturas = null;
  }

  function construir(subData) {
    if (!subData || !subData.tiles) return;
    if (ultimaVersion === subData.version_subsuelo && meshSuelo) return;
    ultimaVersion = subData.version_subsuelo ?? -1;
    _limpiarMeshes();

    const w = Number(subData.ancho) || 96;
    const h = Number(subData.alto) || 60;
    const tiles = subData.tiles;
    const nieblaPts = [];
    const sueloPts = [];
    const cristalPts = [];
    const hongoPts = [];
    const magmaPts = [];

    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const ch = tiles[y * w + x];
        if (!ch || ch === '.') {
          nieblaPts.push([x, y]);
          continue;
        }
        const t = Number(ch);
        sueloPts.push([x, y, t]);
        if (t === 3) cristalPts.push([x, y]);
        else if (t === 6) hongoPts.push([x, y]);
        else if (t === 5) magmaPts.push([x, y]);
      }
    }

    if (nieblaPts.length) {
      meshNiebla = new THREE.InstancedMesh(geoBloque, matNiebla, nieblaPts.length);
      for (let i = 0; i < nieblaPts.length; i++) {
        const [x, y] = nieblaPts[i];
        dummy.position.set(x, 0.35, y);
        dummy.scale.set(1.0, 1.35, 1.0);
        dummy.rotation.set(0, 0, 0);
        dummy.updateMatrix();
        meshNiebla.setMatrixAt(i, dummy.matrix);
      }
      meshNiebla.instanceMatrix.needsUpdate = true;
      root.add(meshNiebla);
    }

    if (sueloPts.length) {
      meshSuelo = new THREE.InstancedMesh(geoBloque, matSuelo, sueloPts.length);
      for (let i = 0; i < sueloPts.length; i++) {
        const [x, y, t] = sueloPts[i];
        const alto = t === 0 ? 0.55 : t === 2 ? -0.18 : t === 4 ? 0.25 : 0.08;
        dummy.position.set(x, alto * 0.5, y);
        dummy.scale.set(1.0, Math.max(0.18, t === 0 ? 0.85 : 0.28), 1.0);
        dummy.rotation.set(0, 0, 0);
        dummy.updateMatrix();
        meshSuelo.setMatrixAt(i, dummy.matrix);
        colorTmp.setHex(COLORES_SUB[t] ?? 0x394158);
        meshSuelo.setColorAt(i, colorTmp);
      }
      meshSuelo.instanceMatrix.needsUpdate = true;
      if (meshSuelo.instanceColor) meshSuelo.instanceColor.needsUpdate = true;
      root.add(meshSuelo);
    }

    if (cristalPts.length) {
      meshCristal = new THREE.InstancedMesh(geoCristal, matCristal, cristalPts.length);
      for (let i = 0; i < cristalPts.length; i++) {
        const [x, y] = cristalPts[i];
        dummy.position.set(x, 0.62, y);
        dummy.scale.set(0.85, 1.65, 0.85);
        dummy.rotation.set(0.12, (x * 0.7 + y * 0.5), -0.1);
        dummy.updateMatrix();
        meshCristal.setMatrixAt(i, dummy.matrix);
      }
      meshCristal.instanceMatrix.needsUpdate = true;
      root.add(meshCristal);
    }

    if (hongoPts.length) {
      meshHongo = new THREE.InstancedMesh(geoHongo, matHongo, hongoPts.length);
      for (let i = 0; i < hongoPts.length; i++) {
        const [x, y] = hongoPts[i];
        dummy.position.set(x, 0.42, y);
        dummy.scale.set(1.0, 1.0 + ((x + y) % 3) * 0.25, 1.0);
        dummy.rotation.set(0, 0, 0);
        dummy.updateMatrix();
        meshHongo.setMatrixAt(i, dummy.matrix);
      }
      meshHongo.instanceMatrix.needsUpdate = true;
      root.add(meshHongo);
    }

    if (magmaPts.length) {
      meshMagma = new THREE.InstancedMesh(geoBloque, matMagma, magmaPts.length);
      for (let i = 0; i < magmaPts.length; i++) {
        const [x, y] = magmaPts[i];
        dummy.position.set(x, 0.14, y);
        dummy.scale.set(0.92, 0.26, 0.92);
        dummy.rotation.set(0, 0, 0);
        dummy.updateMatrix();
        meshMagma.setMatrixAt(i, dummy.matrix);
      }
      meshMagma.instanceMatrix.needsUpdate = true;
      root.add(meshMagma);
    }

    const accesos = subData.accesos || [];
    if (accesos.length) {
      meshAccesos = new THREE.InstancedMesh(geoAcceso, matAcceso, accesos.length);
      for (let i = 0; i < accesos.length; i++) {
        const a = accesos[i];
        dummy.position.set(Number(a.x), 0.72, Number(a.y));
        dummy.rotation.set(Math.PI / 2, 0, 0);
        dummy.scale.set(1.2, 1.2, 1.2);
        dummy.updateMatrix();
        meshAccesos.setMatrixAt(i, dummy.matrix);
      }
      meshAccesos.instanceMatrix.needsUpdate = true;
      root.add(meshAccesos);
    }

    criaturasData = subData.criaturas_visibles || [];
    if (criaturasData.length) {
      meshCriaturas = new THREE.InstancedMesh(geoCriatura, matCriatura, criaturasData.length);
      actualizar(0);
      root.add(meshCriaturas);
    }
  }

  function actualizar(timeSec) {
    if (!root.visible) return;
    if (matCristal) matCristal.emissiveIntensity = 0.85 + Math.sin(timeSec * 2.6) * 0.35;
    if (matMagma) matMagma.emissiveIntensity = 1.2 + Math.sin(timeSec * 3.8) * 0.35;
    if (meshCriaturas && criaturasData.length) {
      for (let i = 0; i < criaturasData.length; i++) {
        const c = criaturasData[i];
        const bob = Math.sin(timeSec * 3.0 + i) * 0.14;
        dummy.position.set(Number(c.x), 0.48 + bob, Number(c.y));
        dummy.scale.set(1, 0.85, 1.2);
        dummy.rotation.set(0, timeSec + i, 0);
        dummy.updateMatrix();
        meshCriaturas.setMatrixAt(i, dummy.matrix);
      }
      meshCriaturas.instanceMatrix.needsUpdate = true;
    }
  }

  function setVisible(v) {
    root.visible = Boolean(v);
  }

  function dispose() {
    _limpiarMeshes();
    scene.remove(root);
  }

  return { construir, actualizar, setVisible, dispose, root };
}
