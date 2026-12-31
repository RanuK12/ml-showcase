/**
 * Capas modulares v5.0 para el Atlas Vectorial 2D:
 * - Tinte y partículas estacionales (primavera, verano, otoño, invierno)
 * - Espuma costera animada y rutas marítimas cian
 * - Objetos vivos del mundo (snap.objetos_mundo) clicables e inspeccionables
 * - Micro-vectores e íconos de interacciones sociales (snap.interacciones)
 */

function clamp(v, lo, hi) { return v < lo ? lo : v > hi ? hi : v; }

export const META_ESTACION = {
  primavera:         { icono: '🌸', nombre: 'Primavera',               tinte: 'rgba(118, 224, 136, 0.055)', part: 'rgba(255,192,216,0.68)' },
  verano:            { icono: '☀️', nombre: 'Verano',                  tinte: 'rgba(255, 220, 110, 0.05)',  part: 'rgba(255,235,140,0.45)' },
  otono:             { icono: '🍂', nombre: 'Otoño',                   tinte: 'rgba(232, 136, 56, 0.095)',  part: 'rgba(238,140,62,0.68)' },
  invierno:          { icono: '❄️', nombre: 'Invierno',                tinte: 'rgba(182, 222, 255, 0.13)',  part: 'rgba(240,248,255,0.75)' },
  floracion_esporas: { icono: '🍄', nombre: 'Esporas Luminosas',       tinte: 'rgba(100, 240, 180, 0.11)',  part: 'rgba(112,255,192,0.82)' },
  estio_ceniza:      { icono: '🌋', nombre: 'Estío de Ceniza',         tinte: 'rgba(217, 115, 72, 0.14)',   part: 'rgba(255,140,92,0.78)' },
  bruma_violeta:     { icono: '🌫️', nombre: 'Marea de Bruma Violeta',  tinte: 'rgba(184, 132, 255, 0.14)',  part: 'rgba(212,172,255,0.78)' },
  escarcha_cristal:  { icono: '💎', nombre: 'Escarcha de Cristal',     tinte: 'rgba(140, 230, 255, 0.14)',  part: 'rgba(188,245,255,0.85)' },
  espejo_invertido:  { icono: '🪞', nombre: 'Espejo Invertido',        tinte: 'rgba(255, 148, 214, 0.12)',  part: 'rgba(255,176,228,0.82)' },
  calma_aurea:       { icono: '✨', nombre: 'Calma Áurea',             tinte: 'rgba(255, 217, 102, 0.09)',  part: 'rgba(255,224,112,0.82)' },
};

export function dibujarEstacionOverlay2D(g, ancho, alto, z, estacion, time, particulasEst) {
  const key = (typeof estacion === 'object' && estacion) ? (estacion.id || estacion.base || 'primavera') : (estacion || 'primavera');
  const meta = META_ESTACION[key] || META_ESTACION.primavera;
  g.save();
  g.fillStyle = meta.tinte;
  g.fillRect(0, 0, ancho * z, alto * z);

  // Partículas atmosféricas de estaciones base y anómalas
  if (key !== 'verano' && particulasEst && particulasEst.length) {
    g.fillStyle = meta.part || 'rgba(255,255,255,0.7)';
    const radioBase = key === 'invierno' || key === 'escarcha_cristal' ? 0.095 : key === 'floracion_esporas' ? 0.11 : 0.08;
    for (const p of particulasEst) {
      const px = ((p.x + time * p.vx) % ancho + ancho) % ancho * z;
      const py = ((p.y + time * p.vy) % alto + alto) % alto * z;
      g.beginPath();
      g.arc(px, py, Math.max(1.3, z * radioBase), 0, Math.PI * 2);
      g.fill();
    }
  }
  g.restore();
}

export function dibujarRutasMaritimas2D(g, objetos, z, time) {
  if (!objetos || !objetos.length) return;
  g.save();
  g.setLineDash([z * 0.35, z * 0.28]);
  g.lineDashOffset = -time * 14;
  g.strokeStyle = 'rgba(120, 224, 255, 0.50)';
  g.lineWidth = Math.max(1.1, z * 0.08);
  for (const o of objetos) {
    if (o.tipo !== 'barco_mercante') continue;
    const x1 = (Number(o.x) + 0.5) * z;
    const y1 = (Number(o.y) + 0.5) * z;
    const x2 = (Number(o.tx) + 0.5) * z;
    const y2 = (Number(o.ty) + 0.5) * z;
    if (Math.hypot(x2 - x1, y2 - y1) < z * 1.5) continue;
    g.beginPath();
    g.moveTo(x1, y1);
    g.lineTo(x2, y2);
    g.stroke();
  }
  g.restore();
}

export function dibujarObjetosMundo2D(g, objetos, z, time) {
  if (!objetos || !objetos.length) return;
  for (const o of objetos) {
    const px = (Number(o.x) + 0.5) * z;
    const py = (Number(o.y) + 0.5) * z;
    const col = o.color || '#64e0ff';
    g.save();
    if (o.tipo === 'barco_mercante') {
      const bob = Math.sin(time * 2.5 + px * 0.02) * 1.5;
      // Estela blanca
      g.fillStyle = 'rgba(215, 244, 255, 0.35)';
      g.beginPath();
      g.ellipse(px - z * 0.3, py + bob + z * 0.14, z * 0.34, z * 0.12, 0, 0, Math.PI * 2);
      g.fill();
      // Casco
      g.fillStyle = '#7c4822';
      g.strokeStyle = '#2d180a';
      g.lineWidth = 1.2;
      g.beginPath();
      g.roundRect(px - z * 0.28, py + bob - z * 0.10, z * 0.56, z * 0.24, 5);
      g.fill(); g.stroke();
      // Vela
      g.fillStyle = '#fff4da';
      g.beginPath();
      g.moveTo(px - z * 0.04, py + bob - z * 0.10);
      g.lineTo(px - z * 0.04, py + bob - z * 0.52);
      g.lineTo(px + z * 0.22, py + bob - z * 0.22);
      g.closePath();
      g.fill(); g.stroke();
    } else if (o.tipo === 'globo_aerostatico') {
      const hover = Math.sin(time * 2.0 + o.x) * z * 0.18;
      // Sombra en el suelo
      g.fillStyle = 'rgba(0,0,0,0.28)';
      g.beginPath();
      g.ellipse(px + z * 0.22, py + z * 0.35, z * 0.32, z * 0.15, 0, 0, Math.PI * 2);
      g.fill();
      // Globo
      const gy = py - z * 0.72 + hover;
      g.fillStyle = col;
      g.strokeStyle = '#141923';
      g.lineWidth = 1.2;
      g.beginPath();
      g.arc(px, gy, clamp(z * 0.34, 5, 13), 0, Math.PI * 2);
      g.fill(); g.stroke();
      g.fillStyle = '#7a4d24';
      g.fillRect(px - z * 0.10, gy + z * 0.34, z * 0.20, z * 0.14);
    } else if (o.tipo === 'obelisco_runico') {
      const pulso = 0.4 + Math.sin(time * 3.0 + o.x) * 0.25;
      g.strokeStyle = col;
      g.globalAlpha = pulso;
      g.lineWidth = 1.6;
      g.beginPath();
      g.arc(px, py, z * (0.55 + pulso * 0.2), 0, Math.PI * 2);
      g.stroke();
      g.globalAlpha = 1;
      g.fillStyle = '#2d374a';
      g.strokeStyle = col;
      g.lineWidth = 1.2;
      g.beginPath();
      g.moveTo(px, py - z * 0.56);
      g.lineTo(px + z * 0.20, py + z * 0.18);
      g.lineTo(px - z * 0.20, py + z * 0.18);
      g.closePath();
      g.fill(); g.stroke();
    } else if (o.tipo === 'geiser_termal') {
      const r = z * (0.28 + Math.abs(Math.sin(time * 2.2 + o.y)) * 0.24);
      g.fillStyle = 'rgba(156, 236, 255, 0.55)';
      g.beginPath();
      g.arc(px, py, r, 0, Math.PI * 2);
      g.fill();
      g.fillStyle = '#e8fbff';
      g.beginPath();
      g.arc(px, py, z * 0.14, 0, Math.PI * 2);
      g.fill();
    } else if (o.tipo === 'campamento_nomada') {
      g.fillStyle = '#e6d2a2';
      g.strokeStyle = '#3b240e';
      g.lineWidth = 1.1;
      g.beginPath();
      g.moveTo(px, py - z * 0.34);
      g.lineTo(px + z * 0.28, py + z * 0.18);
      g.lineTo(px - z * 0.28, py + z * 0.18);
      g.closePath();
      g.fill(); g.stroke();
      g.fillStyle = '#ff7b24';
      g.beginPath();
      g.arc(px + z * 0.22, py + z * 0.08, Math.max(2, z * 0.11), 0, Math.PI * 2);
      g.fill();
    } else {
      // crater_explorable
      g.strokeStyle = col;
      g.lineWidth = 1.8;
      g.beginPath();
      g.arc(px, py, z * 0.44, 0, Math.PI * 2);
      g.stroke();
      g.fillStyle = 'rgba(200, 123, 255, 0.28)';
      g.fill();
    }
    g.restore();
  }
}

export function dibujarInteracciones2D(g, interacciones, z, time) {
  if (!interacciones || !interacciones.length || z < 14) return;
  for (const it of interacciones) {
    const x1 = (Number(it.x1) + 0.5) * z, y1 = (Number(it.y1) + 0.5) * z;
    const x2 = (Number(it.x2) + 0.5) * z, y2 = (Number(it.y2) + 0.5) * z;
    const mx = (x1 + x2) * 0.5;
    const my = (y1 + y2) * 0.5 - z * 0.45 - Math.sin(time * 3 + x1) * 2;
    const col = it.tipo === 'disputa' ? '#f05e68'
      : it.tipo === 'romance' ? '#ff7eb6'
      : it.tipo === 'trueque' ? '#ffd740'
      : it.tipo === 'asombro' ? '#c87bff'
      : '#64c8f0';

    g.save();
    g.strokeStyle = col;
    g.globalAlpha = 0.65;
    g.lineWidth = 1.4;
    g.beginPath();
    g.moveTo(x1, y1);
    g.quadraticCurveTo(mx, my - 6, x2, y2);
    g.stroke();
    g.globalAlpha = 0.95;
    g.font = '12px system-ui, "Apple Color Emoji", sans-serif';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText(it.icono || '💬', mx, my - 8);
    g.restore();
  }
}
