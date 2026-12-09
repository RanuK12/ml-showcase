/**
 * Biblioteca de Vectores SVG Procedurales — Mundo Ranuk v4
 * Genera escudos heráldicos únicos para ciudades/facciones, íconos vectoriales
 * de dominios, emblemas de reliquias y medidores de entropía.
 */

const PALETA_ESCUDO = [
  ['#1d3557', '#e8b856'], ['#2a4d3e', '#f2d078'], ['#5c1f2e', '#f5c26b'],
  ['#2b2d5c', '#64c8f0'], ['#4a2545', '#ff7eb6'], ['#1f4e5f', '#7bed9f'],
  ['#4e342e', '#ff9f43'], ['#22333b', '#c6ac8f'], ['#283618', '#dda15e'],
  ['#3c096c', '#c77dff'],
];

const EMBLEMA_PATHS = {
  sol: '<circle cx="16" cy="15" r="4.2" fill="currentColor"/><g stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><line x1="16" y1="7" x2="16" y2="9.2"/><line x1="16" y1="20.8" x2="16" y2="23"/><line x1="8" y1="15" x2="10.2" y2="15"/><line x1="21.8" y1="15" x2="24" y2="15"/><line x1="10.4" y1="9.4" x2="12" y2="11"/><line x1="20" y1="19" x2="21.6" y2="20.6"/><line x1="21.6" y1="9.4" x2="20" y2="11"/><line x1="12" y1="19" x2="10.4" y2="20.6"/></g>',
  luna: '<path d="M18.5 9.5A6.2 6.2 0 1 0 21 20.2a5.2 5.2 0 0 1-2.5-10.7Z" fill="currentColor"/>',
  corona: '<path d="M8.5 20.5h15l1.2-8.5-4.3 3.2L16 9.5l-4.4 5.7-4.3-3.2 1.2 8.5Z" fill="currentColor"/>',
  torre: '<path d="M11 22V12h-1.5V9h3v1.8h2V9h3v1.8h2V9h3v3H21v10H11Zm3.5-5v5h3v-5h-3Z" fill="currentColor"/>',
  hoja: '<path d="M22.5 9.5C15 9.5 10 13.5 10 21.5c6.8 0 12.5-4.5 12.5-12Zm-9.8 9.2c1.8-2.2 4.3-4.2 7.2-5.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
  ola: '<path d="M7.5 17c2-2.8 4.2-2.8 6.2 0s4.2 2.8 6.2 0 2.8-2 4.6 0M8.5 21c1.8-2.2 3.8-2.2 5.6 0s3.8 2.2 5.6 0 2.5-1.5 3.8 0" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>',
  estrella: '<path d="M16 7.8l2.2 5.2 5.6.5-4.3 3.6 1.3 5.5L16 19.6l-4.8 3 1.3-5.5-4.3-3.6 5.6-.5L16 7.8Z" fill="currentColor"/>',
  espiral: '<path d="M16 15.5a1.5 1.5 0 1 1 1.5 1.5 3.2 3.2 0 0 1-3.2-3.2 5 5 0 0 1 5-5 6.8 6.8 0 0 1 6.8 6.8 8.2 8.2 0 0 1-8.2 8.2" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
  espada: '<path d="M16 7.5l2 3v8.5h3v2h-3.5v3h-3v-3H11v-2h3v-8.5l2-3Z" fill="currentColor"/>',
  balanza: '<path d="M16 8.5v13m-6.5-9.5h13M11 21.5h10M9.5 12l-2 4.5h4l-2-4.5Zm13 0l-2 4.5h4l-2-4.5Z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>',
};

function hashStr(s) {
  let h = 2166136261;
  const str = String(s || 'ranuk');
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  return h >>> 0;
}

export function escudoSVG(nombre, colorOverride = '', emblemaOverride = '', size = 34) {
  const h = hashStr(nombre);
  const [bg1, fgBase] = PALETA_ESCUDO[h % PALETA_ESCUDO.length];
  const fg = colorOverride || fgBase;
  const div = h % 4;
  const keys = Object.keys(EMBLEMA_PATHS);
  const embKey = EMBLEMA_PATHS[emblemaOverride] ? emblemaOverride : keys[(h >>> 4) % keys.length];
  const cid = `sh_${h}_${size}`;

  let campo = '';
  if (div === 1) {
    campo = `<rect x="16" y="0" width="16" height="36" fill="${fg}" opacity="0.20"/>`;
  } else if (div === 2) {
    campo = `<polygon points="0,36 32,0 32,36" fill="${fg}" opacity="0.18"/>`;
  } else if (div === 3) {
    campo = `<path d="M0 19 L16 11 L32 19 L32 25 L16 17 L0 25 Z" fill="${fg}" opacity="0.22"/>`;
  }

  return `<svg width="${size}" height="${size}" viewBox="0 0 32 36" fill="none" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0">
    <defs><clipPath id="${cid}"><path d="M4 3.5 L16 1.5 L28 3.5 L28 18 C28 26.5 22 31.8 16 34.5 C10 31.8 4 26.5 4 18 Z"/></clipPath></defs>
    <g clip-path="url(#${cid})">
      <rect width="32" height="36" fill="${bg1}"/>
      ${campo}
    </g>
    <path d="M4 3.5 L16 1.5 L28 3.5 L28 18 C28 26.5 22 31.8 16 34.5 C10 31.8 4 26.5 4 18 Z" stroke="${fg}" stroke-width="1.6"/>
    <g style="color:${fg}">${EMBLEMA_PATHS[embKey]}</g>
  </svg>`;
}

const ICONOS_DOMINIO = {
  geologia: '<path d="M4 19l5.5-11h5L20 19H4Zm5-11c0-1.8 1.5-3 3-3s3 1.2 3 3" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linejoin="round"/>',
  clima: '<path d="M6.5 16.5A4 4 0 0 1 7 8.6a5.2 5.2 0 0 1 10 1.4 3.4 3.4 0 0 1-.5 6.5H6.5Zm4 2.5 2-3.5" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linecap="round"/>',
  sociedad: '<circle cx="9" cy="9" r="2.6" stroke="currentColor" stroke-width="1.6" fill="none"/><circle cx="15.5" cy="9.5" r="2.2" stroke="currentColor" stroke-width="1.6" fill="none"/><path d="M4.5 18.5c.6-3 2.5-4.5 4.5-4.5s3.9 1.5 4.5 4.5m1-4c2 0 3.5 1.2 4 4" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linecap="round"/>',
  politica: '<path d="M5 17.5h14l1-8-4 3-4-5-4 5-4-3 1 8Z" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linejoin="round"/>',
  economia: '<circle cx="12" cy="12" r="7.5" stroke="currentColor" stroke-width="1.7" fill="none"/><path d="M12 7.8v8.4m2.4-6.4c0-1-1.1-1.6-2.4-1.6s-2.4.6-2.4 1.6 1 1.5 2.4 1.8 2.4.8 2.4 1.9-1.1 1.7-2.4 1.7-2.4-.7-2.4-1.7" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round"/>',
  ecologia: '<path d="M18.5 5.5C11 5.5 6 9.8 6 18.5c7.8 0 12.5-4.5 12.5-13Zm-9.5 9.8c2-2.2 4.3-4.2 7-5.5" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linecap="round"/>',
  cultura: '<path d="M9 17.5V6.5l9-1.8v10.5M9 17.5a2 2 0 1 1-4 0 2 2 0 0 1 4 0Zm9-2.3a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linecap="round"/>',
  ciencia: '<circle cx="12" cy="12" r="2.2" fill="currentColor"/><ellipse cx="12" cy="12" rx="8.5" ry="3.6" transform="rotate(30 12 12)" stroke="currentColor" stroke-width="1.4" fill="none"/><ellipse cx="12" cy="12" rx="8.5" ry="3.6" transform="rotate(-30 12 12)" stroke="currentColor" stroke-width="1.4" fill="none"/>',
  reliquia: '<polygon points="12,3.5 19,11.5 12,20.5 5,11.5" stroke="currentColor" stroke-width="1.7" fill="none"/><circle cx="12" cy="11.5" r="2.2" fill="currentColor"/>',
  paradoja: '<path d="M12 12a1.8 1.8 0 1 1 1.8 1.8 3.6 3.6 0 0 1-3.6-3.6 5.6 5.6 0 0 1 5.6-5.6 7.5 7.5 0 0 1 7.5 7.5 8.5 8.5 0 0 1-8.5 8.5" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linecap="round"/>',
  absurdo: '<path d="M5 16.5c2-4 5-6 7-6s5 2 7 6M7.5 8.5l2 2.5m7-2.5-2 2.5M12 5v3" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linecap="round"/><circle cx="9.5" cy="15.5" r="1.2" fill="currentColor"/><circle cx="14.5" cy="15.5" r="1.2" fill="currentColor"/>',
  cosmos: '<path d="M12 4l1.9 5.5L19.5 11l-5.6 1.5L12 18l-1.9-5.5L4.5 11l5.6-1.5L12 4Z" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linejoin="round"/>',
  genesis_evento: '<path d="M7 5c3 3 7 3 10 0M7 19c3-3 7-3 10 0M8.5 7.5h7M8.5 16.5h7M10 12h4" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linecap="round"/>',
  dios: '<circle cx="12" cy="12" r="4.2" stroke="currentColor" stroke-width="1.6" fill="none"/><path d="M12 3.5v2.5m0 12v2.5M3.5 12H6m12 0h2.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
  historia: '<path d="M6 5.5h10a2 2 0 0 1 2 2v11.5l-3-1.8-3 1.8-3-1.8-3 1.8V5.5Z" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linejoin="round"/>',
};

export function iconoDominioSVG(dominio, color = '#e8b856', size = 18) {
  const path = ICONOS_DOMINIO[dominio] || ICONOS_DOMINIO.historia;
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" style="color:${color};flex-shrink:0" xmlns="http://www.w3.org/2000/svg">${path}</svg>`;
}

export function medidorCaosSVG(caos) {
  const pct = Math.max(0, Math.min(1, Number(caos) || 0.5));
  const ang = -90 + pct * 180;
  const col = pct > 0.72 ? '#ff7eb6' : pct > 0.45 ? '#9b7dff' : '#3dd9a8';
  const len = 82;
  const dash = (pct * len).toFixed(1);
  return `<svg width="72" height="40" viewBox="0 0 72 40" xmlns="http://www.w3.org/2000/svg">
    <path d="M10 34 A26 26 0 0 1 62 34" fill="none" stroke="rgba(255,255,255,0.10)" stroke-width="5" stroke-linecap="round"/>
    <path d="M10 34 A26 26 0 0 1 62 34" fill="none" stroke="${col}" stroke-width="5" stroke-linecap="round" stroke-dasharray="${dash} 100"/>
    <g transform="translate(36,34) rotate(${ang.toFixed(1)})">
      <line x1="0" y1="0" x2="0" y2="-20" stroke="#fff" stroke-width="1.8" stroke-linecap="round"/>
    </g>
    <circle cx="36" cy="34" r="3" fill="${col}"/>
  </svg>`;
}
