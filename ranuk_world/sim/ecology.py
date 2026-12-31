"""Ecología estacional, estaciones anómalas, minerales de montaña y cambios progresivos del mapa — Mundo Ranuk v7.0."""
from __future__ import annotations

import math
import random
from typing import Any

from .. import config as cfg
from ..models import VectorVisual

# Tiles (espejo de world.py para evitar import circular)
AGUA, ARENA, PASTO, BOSQUE, MONTANA, PIEDRA = 0, 1, 2, 3, 4, 5

ESTACIONES: tuple[str, ...] = ("primavera", "verano", "otono", "invierno")

INFO_ESTACION: dict[str, dict[str, Any]] = {
    "primavera": {
        "nombre": "Primavera",
        "icono": "🌸",
        "comida_mult": 1.18,
        "desgaste_mult": 0.9,
        "climas_extra": {"lluvia": 8, "despejado": 6, "aurora": 2, "niebla": 3},
        "color_tinte": "#76e088",
        "particula": "petalo",
        "descripcion": "Floración y deshielo; la vegetación avanza sobre llanuras.",
        "efecto_mapa": "avance_bosque",
    },
    "verano": {
        "nombre": "Verano",
        "icono": "☀️",
        "comida_mult": 1.12,
        "desgaste_mult": 1.0,
        "climas_extra": {"despejado": 10, "calor": 10, "tormenta": 4},
        "color_tinte": "#f5d76e",
        "particula": "polen",
        "descripcion": "Cielos largos y cosechas plenas; calor en los bordes áridos.",
        "efecto_mapa": "desertificacion",
    },
    "otono": {
        "nombre": "Otoño",
        "icono": "🍂",
        "comida_mult": 0.96,
        "desgaste_mult": 1.12,
        "climas_extra": {"viento": 12, "nublado": 8, "niebla": 5, "lluvia": 4},
        "color_tinte": "#e8984c",
        "particula": "hoja",
        "descripcion": "Vientos ámbar y hojas errantes; los techos acumulan humedad.",
        "efecto_mapa": "reverdecimiento",
    },
    "invierno": {
        "nombre": "Invierno",
        "icono": "❄️",
        "comida_mult": 0.72,
        "desgaste_mult": 1.38,
        "climas_extra": {"helada": 14, "niebla": 6, "viento": 5, "tormenta": 3},
        "color_tinte": "#a8d8ff",
        "particula": "nieve",
        "descripcion": "Heladas duras; las obras sufren desgaste y el comercio encarece víveres.",
        "efecto_mapa": "petrificacion",
    },
}

ESTACIONES_ANOMALAS: dict[str, dict[str, Any]] = {
    "floracion_esporas": {
        "nombre": "Estación de Esporas Luminosas",
        "icono": "🍄",
        "comida_mult": 1.28,
        "desgaste_mult": 0.85,
        "color_tinte": "#64f0b4",
        "particula": "espora",
        "descripcion": "Esporas fosforescentes expanden bosques y cubren muros antiguos de musgo.",
        "efecto_mapa": "avance_bosque",
        "patina_bias": "musgoso",
        "logica": "extranha",
    },
    "estio_ceniza": {
        "nombre": "Estío de Ceniza",
        "icono": "🌋",
        "comida_mult": 0.68,
        "desgaste_mult": 1.75,
        "color_tinte": "#d97348",
        "particula": "ceniza",
        "descripcion": "Lluvia tibia de ceniza: seca praderas, tiñe fachadas y dispara comercio de grano.",
        "efecto_mapa": "desertificacion",
        "patina_bias": "ceniciento",
        "logica": "logica",
    },
    "bruma_violeta": {
        "nombre": "Marea de Bruma Violeta",
        "icono": "🌫️",
        "comida_mult": 0.94,
        "desgaste_mult": 1.05,
        "color_tinte": "#b884ff",
        "particula": "bruma",
        "descripcion": "Niebla onírica que encanta edificios, favorece mutaciones y despierta mitos.",
        "efecto_mapa": "reverdecimiento",
        "patina_bias": "encantado",
        "logica": "absurda",
    },
    "escarcha_cristal": {
        "nombre": "Escarcha de Cristal",
        "icono": "💎",
        "comida_mult": 0.78,
        "desgaste_mult": 1.5,
        "color_tinte": "#8ce6ff",
        "particula": "cristal",
        "descripcion": "Hielo resonante que frena obras pero hace aflorar vetas de cristal y piedra.",
        "efecto_mapa": "petrificacion",
        "patina_bias": "cristalino",
        "logica": "extranha",
    },
    "espejo_invertido": {
        "nombre": "Estación del Espejo Invertido",
        "icono": "🪞",
        "comida_mult": 1.02,
        "desgaste_mult": 1.15,
        "color_tinte": "#ff94d6",
        "particula": "espejo",
        "descripcion": "Las sombras se alargan al revés: casas se tuercen o doran y nacen ideas excéntricas.",
        "efecto_mapa": "crecida_oasis",
        "patina_bias": "torcido",
        "logica": "absurda",
    },
    "calma_aurea": {
        "nombre": "Calma Áurea",
        "icono": "✨",
        "comida_mult": 1.24,
        "desgaste_mult": 0.55,
        "color_tinte": "#ffd966",
        "particula": "oro",
        "descripcion": "Temporada serena que acelera la reconstrucción post-guerra y el comercio.",
        "efecto_mapa": "reverdecimiento",
        "patina_bias": "dorado",
        "logica": "logica",
    },
}

TIPOS_MINERAL_MONTANA: dict[str, dict[str, Any]] = {
    "granito": {
        "nombre": "Granito gris",
        "color": "#8d939e",
        "recurso": "piedra",
        "tech_bonus": 0.0,
        "desgaste_mult": 0.90,
        "valor": 1.0,
    },
    "basalto_volcanico": {
        "nombre": "Basalto volcánico",
        "color": "#3d3a45",
        "recurso": "piedra",
        "tech_bonus": 0.08,
        "desgaste_mult": 0.85,
        "valor": 1.3,
    },
    "hierro_ocre": {
        "nombre": "Veta de hierro ocre",
        "color": "#a65b3c",
        "recurso": "mineral",
        "tech_bonus": 0.16,
        "desgaste_mult": 0.95,
        "valor": 1.7,
    },
    "cobre_jade": {
        "nombre": "Cobre y jade",
        "color": "#4b997a",
        "recurso": "mineral",
        "tech_bonus": 0.18,
        "desgaste_mult": 0.92,
        "valor": 1.9,
    },
    "oro_cuarzo": {
        "nombre": "Oro en cuarzo",
        "color": "#d8b24c",
        "recurso": "oro",
        "tech_bonus": 0.12,
        "desgaste_mult": 0.95,
        "valor": 2.6,
    },
    "cristal_aeter": {
        "nombre": "Cristal de éter",
        "color": "#6ac8f5",
        "recurso": "cristal",
        "tech_bonus": 0.32,
        "desgaste_mult": 0.90,
        "valor": 3.2,
    },
    "marmol_blanco": {
        "nombre": "Mármol blanco",
        "color": "#e6e4dc",
        "recurso": "piedra",
        "tech_bonus": 0.08,
        "desgaste_mult": 0.72,
        "valor": 2.1,
    },
}

_NOMBRES_MINERAL = list(TIPOS_MINERAL_MONTANA.keys())
_PESOS_MINERAL = [24, 15, 20, 14, 10, 8, 9]

FRENTES_MAPA_META: dict[str, dict[str, Any]] = {
    "avance_bosque":   {"nombre": "Avance de arboleda",   "origen": (PASTO, ARENA), "destino": BOSQUE, "color": "#58cf7a"},
    "desertificacion": {"nombre": "Sequía y arenales",    "origen": (PASTO, BOSQUE), "destino": ARENA,  "color": "#e0a958"},
    "petrificacion":   {"nombre": "Afloramiento pétreo",  "origen": (PASTO, ARENA), "destino": PIEDRA, "color": "#8e98aa"},
    "reverdecimiento": {"nombre": "Reverdecimiento",      "origen": (PIEDRA, ARENA), "destino": PASTO,  "color": "#7be382"},
    "crecida_oasis":   {"nombre": "Crecida de oasis",     "origen": (ARENA, PIEDRA), "destino": PASTO,  "color": "#4dc8ff"},
    "cicatriz_guerra": {"nombre": "Cicatriz de guerra",   "origen": (BOSQUE, PASTO), "destino": PIEDRA, "color": "#a86b5e"},
}


def estacion_actual(tick: int) -> str:
    """Devuelve la estación vigente (6 ticks/estación para DAYS_PER_YEAR=24)."""
    por_estacion = max(1, cfg.DAYS_PER_YEAR // 4)
    idx = (int(tick) // por_estacion) % 4
    return ESTACIONES[idx]


def modificadores_estacion(estacion: str) -> dict[str, Any]:
    return dict(INFO_ESTACION.get(estacion, INFO_ESTACION["primavera"]))


def obtener_estacion_info(mundo: Any) -> dict[str, Any]:
    """Combina la estación base con cualquier estación anómala/propia de Ranuk activa."""
    base = estacion_actual(mundo.tick)
    binfo = INFO_ESTACION[base]
    anom = str(getattr(mundo, "estacion_anomala", "") or "")
    hasta = int(getattr(mundo, "estacion_anomala_hasta", 0) or 0)
    if anom and anom in ESTACIONES_ANOMALAS and mundo.tick < hasta:
        ai = ESTACIONES_ANOMALAS[anom]
        return {
            "base": base,
            "id": anom,
            "nombre": ai["nombre"],
            "icono": ai["icono"],
            "es_anomala": True,
            "color_tinte": ai["color_tinte"],
            "particula": ai["particula"],
            "descripcion": ai["descripcion"],
            "comida_mult": ai["comida_mult"],
            "desgaste_mult": ai["desgaste_mult"],
            "efecto_mapa": ai["efecto_mapa"],
            "patina_bias": ai.get("patina_bias", ""),
            "hasta_tick": hasta,
        }
    return {
        "base": base,
        "id": base,
        "nombre": binfo["nombre"],
        "icono": binfo["icono"],
        "es_anomala": False,
        "color_tinte": binfo["color_tinte"],
        "particula": binfo["particula"],
        "descripcion": binfo["descripcion"],
        "comida_mult": binfo["comida_mult"],
        "desgaste_mult": binfo["desgaste_mult"],
        "efecto_mapa": binfo["efecto_mapa"],
        "patina_bias": "",
        "hasta_tick": 0,
    }


def pulso_clima_estacional(mundo: Any) -> None:
    """Ajusta suavemente el clima cuando caduca el clima actual según la estación."""
    if mundo.tick < mundo.clima_hasta:
        return
    est = estacion_actual(mundo.tick)
    mods = INFO_ESTACION[est]
    extras = mods.get("climas_extra", {})
    pesos_map = {
        "despejado": 18, "nublado": 14, "lluvia": 12, "tormenta": 5,
        "niebla": 5, "calor": 6, "helada": 4, "viento": 6, "aurora": 2,
    }
    for k, v in extras.items():
        pesos_map[k] = pesos_map.get(k, 2) + v
    nombres = list(pesos_map.keys())
    pesos = [pesos_map[k] for k in nombres]
    nuevo = mundo.rng.choices(nombres, weights=pesos, k=1)[0]
    mundo.clima = nuevo
    mundo.clima_hasta = mundo.tick + mundo.rng.randint(8, 22)


def asignar_minerales_montanas(mundo: Any, forzar: bool = False) -> dict[str, str]:
    """Asigna vetas minerales/rocosas coherentes a montañas y afloramientos pétreos.
    Usa RNG local determinista para NO alterar la secuencia de mundo.rng."""
    actual: dict[str, str] = getattr(mundo, "minerales_mapa", None) or {}
    if actual and not forzar:
        # Solo completar casillas de montaña/piedra nuevas sin mineral
        rng = random.Random((mundo.semilla or 42) ^ 0x4D1E9A ^ mundo.tick)
        for y in range(len(mundo.mapa)):
            fila = mundo.mapa[y]
            for x in range(len(fila)):
                if fila[x] in (MONTANA, PIEDRA):
                    k = f"{x},{y}"
                    if k not in actual:
                        actual[k] = _elegir_mineral_vecino(actual, x, y, rng)
        mundo.minerales_mapa = actual
        return actual

    rng = random.Random((mundo.semilla or 42) ^ 0x4D1E9A)
    nuevo: dict[str, str] = {}
    h = len(mundo.mapa)
    w = len(mundo.mapa[0]) if h else 0
    # Sembrar centros de vetas minerales para formar cordilleras distintas
    centros: list[tuple[int, int, str]] = []
    n_centros = max(7, (w * h) // 480)
    for _ in range(n_centros):
        cx = rng.randrange(0, max(1, w))
        cy = rng.randrange(0, max(1, h))
        tipo = rng.choices(_NOMBRES_MINERAL, weights=_PESOS_MINERAL, k=1)[0]
        centros.append((cx, cy, tipo))
    # Asegurar que existan todos los 7 tipos cuando hay bastantes centros
    for idx, t in enumerate(_NOMBRES_MINERAL):
        if idx < len(centros):
            cx, cy, _ = centros[idx]
            centros[idx] = (cx, cy, t)

    for y in range(h):
        fila = mundo.mapa[y]
        for x in range(w):
            if fila[x] in (MONTANA, PIEDRA):
                mejor = min(centros, key=lambda c: (c[0] - x) ** 2 + (c[1] - y) ** 2 + rng.uniform(-6, 6))
                nuevo[f"{x},{y}"] = mejor[2]
    mundo.minerales_mapa = nuevo
    return nuevo


def _elegir_mineral_vecino(mapa_min: dict[str, str], x: int, y: int, rng: random.Random) -> str:
    vecinos = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)):
        v = mapa_min.get(f"{x + dx},{y + dy}")
        if v:
            vecinos.append(v)
    if vecinos and rng.random() < 0.78:
        return rng.choice(vecinos)
    return rng.choices(_NOMBRES_MINERAL, weights=_PESOS_MINERAL, k=1)[0]


def resumen_minerales_mapa(mundo: Any) -> dict[str, int]:
    conteo: dict[str, int] = {k: 0 for k in _NOMBRES_MINERAL}
    for v in (getattr(mundo, "minerales_mapa", None) or {}).values():
        conteo[v] = conteo.get(v, 0) + 1
    return {k: c for k, c in conteo.items() if c > 0}


def resumen_minerales_cercanos(mundo: Any, cx: float, cy: float, radio: int = 9) -> list[str]:
    mmin = getattr(mundo, "minerales_mapa", None) or {}
    h = len(mundo.mapa)
    w = len(mundo.mapa[0]) if h else 0
    vistos: dict[str, int] = {}
    ix, iy = int(round(cx)), int(round(cy))
    for y in range(max(0, iy - radio), min(h, iy + radio + 1)):
        for x in range(max(0, ix - radio), min(w, ix + radio + 1)):
            if (x - ix) ** 2 + (y - iy) ** 2 <= radio * radio:
                t = mmin.get(f"{x},{y}")
                if t:
                    vistos[t] = vistos.get(t, 0) + 1
    orden = sorted(vistos.items(), key=lambda kv: -kv[1])
    return [k for k, _ in orden[:3]]


def iniciar_transformacion_mapa(
    mundo: Any,
    tipo: str,
    cx: float | int,
    cy: float | int,
    radio_max: int = 8,
    causa: str = "",
) -> dict[str, Any] | None:
    """Inicia un frente de transformación progresiva del terreno."""
    meta = FRENTES_MAPA_META.get(tipo)
    if not meta:
        return None
    frentes: list[dict[str, Any]] = getattr(mundo, "transformaciones_mapa", None)
    if frentes is None:
        mundo.transformaciones_mapa = []
        frentes = mundo.transformaciones_mapa
    if len(frentes) >= 6:
        frentes.pop(0)
    frente = {
        "id": f"tr_{mundo.tick}_{int(cx)}_{int(cy)}_{len(frentes)}",
        "tipo": tipo,
        "nombre": meta["nombre"],
        "cx": int(max(1, min(cfg.MAP_W - 2, round(cx)))),
        "cy": int(max(1, min(cfg.MAP_H - 2, round(cy)))),
        "radio_actual": 1,
        "radio_max": max(3, min(14, int(radio_max))),
        "origen_tiles": list(meta["origen"]),
        "destino_tile": int(meta["destino"]),
        "color": meta["color"],
        "causa": (causa or meta["nombre"])[:70],
        "creado_tick": int(mundo.tick),
        "proximo_tick": int(mundo.tick) + 3,
        "convertidas": 0,
    }
    frentes.append(frente)
    return frente


def _avanzar_frente(mundo: Any, f: dict[str, Any]) -> int:
    cx, cy = int(f["cx"]), int(f["cy"])
    r = int(f["radio_actual"])
    origen = set(f["origen_tiles"])
    destino = int(f["destino_tile"])
    h = len(mundo.mapa)
    w = len(mundo.mapa[0]) if h else 0
    ocupadas = {(e.x, e.y) for e in mundo.edificios if e.tipo != "ruina"}

    candidatos: list[tuple[int, int]] = []
    for y in range(max(1, cy - r), min(h - 1, cy + r + 1)):
        for x in range(max(1, cx - r), min(w - 1, cx + r + 1)):
            d = math.hypot(x - cx, y - cy)
            if r - 1.1 <= d <= r + 0.35 and (x, y) not in ocupadas:
                if mundo.mapa[y][x] in origen:
                    candidatos.append((x, y))

    if not candidatos:
        f["radio_actual"] = r + 1
        f["proximo_tick"] = mundo.tick + 3
        return 0

    mundo.rng.shuffle(candidatos)
    limite = min(len(candidatos), 5 if destino != BOSQUE else 6)
    convertidas = 0
    bosques_actuales = None
    mmin = getattr(mundo, "minerales_mapa", None)
    if mmin is None:
        mundo.minerales_mapa = {}
        mmin = mundo.minerales_mapa

    for x, y in candidatos[:limite]:
        actual = mundo.mapa[y][x]
        if actual == BOSQUE and destino != BOSQUE:
            if bosques_actuales is None:
                bosques_actuales = sum(1 for row in mundo.mapa for t in row if t == BOSQUE)
            if bosques_actuales <= cfg.BOSQUE_MIN_CASILLAS:
                continue
            bosques_actuales -= 1
        mundo.mapa[y][x] = destino
        if destino in (PIEDRA, MONTANA):
            mmin[f"{x},{y}"] = _elegir_mineral_vecino(mmin, x, y, random.Random(mundo.tick + x * 31 + y * 17))
        elif f"{x},{y}" in mmin and destino in (PASTO, BOSQUE, ARENA):
            mmin.pop(f"{x},{y}", None)
        convertidas += 1

    f["convertidas"] = int(f.get("convertidas", 0)) + convertidas
    f["radio_actual"] = r + 1
    f["proximo_tick"] = mundo.tick + 3
    if convertidas:
        mundo.version_mapa += 1
        mundo.vectores.append(VectorVisual(
            id=f"vf_{mundo.tick}_{f['cx']}_{f['cy']}",
            tipo="onda",
            x1=float(cx), y1=float(cy),
            x2=float(cx), y2=float(cy),
            color=f.get("color", "#64f0b4"),
            etiqueta=f["nombre"][:24],
            intensidad=0.75,
            creado_tick=mundo.tick,
            expira_tick=mundo.tick + 10,
            estilo="onda",
        ))
    return convertidas


def pulso_estaciones_y_mapa(mundo: Any) -> None:
    """Gestiona estaciones anómalas propias de Ranuk y hace avanzar las transformaciones progresivas del mapa."""
    if not getattr(mundo, "minerales_mapa", None):
        asignar_minerales_montanas(mundo)

    # Limpiar estación anómala vencida
    if getattr(mundo, "estacion_anomala", "") and mundo.tick >= int(getattr(mundo, "estacion_anomala_hasta", 0)):
        prev = ESTACIONES_ANOMALAS.get(mundo.estacion_anomala, {}).get("nombre", mundo.estacion_anomala)
        mundo.estacion_anomala = ""
        mundo.estacion_anomala_hasta = 0
        mundo.registrar(
            "estacion",
            f"Concluye la «{prev}». El cielo recupera el pulso de {INFO_ESTACION[estacion_actual(mundo.tick)]['nombre']}.",
            importancia=52, dominio="clima",
            titular=f"Cierra {prev}",
        )

    # Al cambiar de estación base, probabilidad de estación propia/anómala y frente en el mapa
    por_est = max(1, cfg.DAYS_PER_YEAR // 4)
    if mundo.tick > 0 and mundo.tick % por_est == 0:
        est = estacion_actual(mundo.tick)
        info_b = INFO_ESTACION[est]
        if not getattr(mundo, "estacion_anomala", ""):
            prob_anom = min(0.62, 0.24 + float(getattr(mundo, "caos", 0.48)) * 0.34)
            if mundo.rng.random() < prob_anom:
                anom_id = mundo.rng.choice(list(ESTACIONES_ANOMALAS.keys()))
                ai = ESTACIONES_ANOMALAS[anom_id]
                duracion = mundo.rng.randint(por_est * 2, por_est * 3)
                mundo.estacion_anomala = anom_id
                mundo.estacion_anomala_hasta = mundo.tick + duracion
                cx = mundo.rng.randrange(6, max(7, cfg.MAP_W - 6))
                cy = mundo.rng.randrange(6, max(7, cfg.MAP_H - 6))
                iniciar_transformacion_mapa(mundo, ai["efecto_mapa"], cx, cy, radio_max=mundo.rng.randint(6, 10), causa=ai["nombre"])
                mundo.registrar(
                    "estacion_anomala",
                    f"{ai['icono']} Comienza la «{ai['nombre']}»: {ai['descripcion']}",
                    importancia=74, dominio="clima", logica=ai.get("logica", "extranha"),
                    titular=f"{ai['icono']} {ai['nombre']}",
                    x=float(cx), y=float(cy),
                )
        elif mundo.rng.random() < 0.35:
            # Frente estacional suave de la estación normal
            cx = mundo.rng.randrange(5, max(6, cfg.MAP_W - 5))
            cy = mundo.rng.randrange(5, max(6, cfg.MAP_H - 5))
            iniciar_transformacion_mapa(mundo, info_b["efecto_mapa"], cx, cy, radio_max=6, causa=info_b["nombre"])

    # Avanzar frentes activos cada 3 ticks
    frentes: list[dict[str, Any]] = getattr(mundo, "transformaciones_mapa", None) or []
    if frentes and mundo.tick % 3 == 0:
        vivos: list[dict[str, Any]] = []
        for f in frentes:
            if mundo.tick >= int(f.get("proximo_tick", 0)):
                _avanzar_frente(mundo, f)
            if int(f.get("radio_actual", 1)) <= int(f.get("radio_max", 6)):
                vivos.append(f)
        mundo.transformaciones_mapa = vivos
