"""Genética, mutaciones, fauna marina, apareamientos e hibridación — Mundo Ranuk v7.0."""
from __future__ import annotations

import math
import random
from typing import Any

from .. import config as cfg
from ..models import Criatura, VectorVisual
from .ecology import obtener_estacion_info

MUTACIONES_AGENTES: dict[str, dict[str, Any]] = {
    "vista_nocturna":          {"nombre": "Vista nocturna",          "bonus": "mineria",   "val": 1.25},
    "piel_salina":             {"nombre": "Piel salina",             "bonus": "pesca",     "val": 1.30},
    "mente_brillante":         {"nombre": "Mente brillante",         "bonus": "intelecto", "val": 8.0},
    "longevo":                 {"nombre": "Longevo",                 "bonus": "vida",      "val": 14},
    "huesos_piedra":           {"nombre": "Huesos de piedra",        "bonus": "salud",     "val": 1.20},
    "resonancia_subterranea":  {"nombre": "Resonancia subterránea",  "bonus": "subsuelo",  "val": 1.35},
    "albinismo_lunar":         {"nombre": "Albinismo lunar",         "bonus": "carisma",   "val": 12.0},
    "fuerza_titanica":         {"nombre": "Fuerza titánica",         "bonus": "obra",      "val": 1.28},
    "pulso_aeter":             {"nombre": "Pulso de éter",           "bonus": "excentr",   "val": 15.0},
    "pies_ligeros":            {"nombre": "Pies ligeros",            "bonus": "caza",      "val": 1.28},
}

MUTACIONES_CRIATURAS: tuple[str, ...] = (
    "bioluminiscente",
    "albino",
    "gigante",
    "acorazado",
    "cristalino",
    "veloz",
    "abismal",
)

FAUNA_MARINA_BASE: dict[str, dict[str, Any]] = {
    "cardumen_plata": {
        "conducta": "acuatica", "acuatica": True, "voladora": False, "marina": True,
        "peligro": 0.0, "valor_pesca": 4.5, "radio": 5, "tono": 195,
        "efecto": {"sobre": "comida", "signo": 1, "fuerza": 2, "alcance": "zona"},
        "descripcion": "Bancos plateados esenciales para la economía pesquera costera.",
    },
    "anguila_luminosa": {
        "conducta": "acuatica", "acuatica": True, "voladora": False, "marina": True,
        "peligro": 0.1, "valor_pesca": 7.0, "radio": 4, "tono": 168,
        "efecto": {"sobre": "conocimiento", "signo": 1, "fuerza": 1, "alcance": "zona"},
        "descripcion": "Anguilas bioluminiscentes apreciadas por sabios y boticarios.",
    },
    "cangrejo_coral": {
        "conducta": "acuatica", "acuatica": True, "voladora": False, "marina": True,
        "peligro": 0.05, "valor_pesca": 5.5, "radio": 3, "tono": 16,
        "efecto": {"sobre": "comida", "signo": 1, "fuerza": 1, "alcance": "zona"},
        "descripcion": "Crustáceos de caparazón duro que rondan arrecifes y costas.",
    },
    "ballena_bruma": {
        "conducta": "acuatica", "acuatica": True, "voladora": False, "marina": True,
        "peligro": 0.15, "valor_pesca": 14.0, "radio": 6, "tono": 215,
        "efecto": {"sobre": "felicidad", "signo": 1, "fuerza": 2, "alcance": "zona"},
        "descripcion": "Gigantes pacíficos cuyo canto calma las rutas marítimas.",
    },
    "leviatan_abismal": {
        "conducta": "acuatica", "acuatica": True, "voladora": False, "marina": True, "bestia": True,
        "peligro": 0.78, "valor_pesca": 30.0, "radio": 7, "tono": 272,
        "efecto": {"sobre": "fe", "signo": 1, "fuerza": 2, "alcance": "zona"},
        "descripcion": "Coloso ancestral del océano; hunde flotas y origina mitos.",
    },
    "kraken_coral": {
        "conducta": "acuatica", "acuatica": True, "voladora": False, "marina": True, "bestia": True,
        "peligro": 0.68, "valor_pesca": 26.0, "radio": 6, "tono": 330,
        "efecto": {"sobre": "comida", "signo": -1, "fuerza": 1, "alcance": "zona"},
        "descripcion": "Cefalópodo gigante capaz de cortar rutas pesqueras enteras.",
    },
    "serpiente_marina": {
        "conducta": "acuatica", "acuatica": True, "voladora": False, "marina": True, "bestia": True,
        "peligro": 0.62, "valor_pesca": 22.0, "radio": 6, "tono": 150,
        "efecto": {"sobre": "felicidad", "signo": -1, "fuerza": 1, "alcance": "zona"},
        "descripcion": "Bestia serpenteante avistada en tormentas y brumas violetas.",
    },
}


def inicializar_genoma_agente(agente: Any, seed_int: int) -> dict[str, Any]:
    """Asigna genoma inicial de forma 100% determinista (NO toca mundo.rng)."""
    actual = getattr(agente, "genoma", None)
    if isinstance(actual, dict) and actual.get("vit") is not None:
        return actual
    rr = random.Random(seed_int ^ (int(agente.id) * 7919))
    muts: list[str] = []
    if rr.random() < 0.22:
        muts.append(rr.choice(list(MUTACIONES_AGENTES.keys())))
    g = {
        "vit": round(rr.uniform(0.72, 1.28), 2),
        "mente": round(rr.uniform(0.75, 1.30), 2),
        "adap": round(rr.uniform(0.70, 1.32), 2),
        "muts": muts,
        "gen": 1,
    }
    agente.genoma = g
    if "longevo" in muts:
        agente.esperanza_propia = min(115, agente.esperanza_propia + 10)
    if "mente_brillante" in muts:
        agente.intelecto = min(99.0, round(float(getattr(agente, "intelecto", 48.0)) + 8.0, 1))
    return g


def heredar_genoma_agente(
    padre1: Any,
    padre2: Any | None,
    rng: Any,
    caos: float = 0.48,
    estacion_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combina el genoma de dos padres y puede producir una mutación nueva."""
    g1 = getattr(padre1, "genoma", None) or {"vit": 1.0, "mente": 1.0, "adap": 1.0, "muts": [], "gen": 1}
    g2 = (getattr(padre2, "genoma", None) if padre2 else None) or g1
    est_anom = bool((estacion_info or {}).get("es_anomala"))
    vit = max(0.55, min(1.55, (float(g1.get("vit", 1.0)) + float(g2.get("vit", 1.0))) * 0.5 + rng.uniform(-0.08, 0.09)))
    mente = max(0.55, min(1.60, (float(g1.get("mente", 1.0)) + float(g2.get("mente", 1.0))) * 0.5 + rng.uniform(-0.08, 0.10)))
    adap = max(0.55, min(1.60, (float(g1.get("adap", 1.0)) + float(g2.get("adap", 1.0))) * 0.5 + rng.uniform(-0.08, 0.10)))
    candidatas = set(g1.get("muts") or []) | set(g2.get("muts") or [])
    muts = [m for m in sorted(candidatas) if rng.random() < 0.55][:3]
    prob_nueva = min(0.45, 0.08 + caos * 0.12 + (0.14 if est_anom else 0.0))
    if len(muts) < 3 and rng.random() < prob_nueva:
        posibles = [k for k in MUTACIONES_AGENTES if k not in muts]
        if posibles:
            muts.append(rng.choice(posibles))
    return {
        "vit": round(vit, 2),
        "mente": round(mente, 2),
        "adap": round(adap, 2),
        "muts": muts,
        "gen": max(int(g1.get("gen", 1)), int(g2.get("gen", 1))) + 1,
    }


def hidratar_genomas_existentes(mundo: Any) -> None:
    """Hidrata genomas de agentes y criaturas existentes de forma determinista (sin tocar mundo.rng)."""
    seed_base = (mundo.semilla or 42) ^ 0x6E3A01
    for a in mundo.agentes:
        inicializar_genoma_agente(a, seed_base)
    for c in mundo.criaturas:
        if not getattr(c, "genoma", None):
            rr = random.Random(seed_base ^ (int(c.id) * 4099))
            c.sexo = "M" if rr.random() < 0.5 else "H"
            c.genoma = {
                "tam": round(rr.uniform(0.75, 1.30), 2),
                "vel": round(rr.uniform(0.78, 1.25), 2),
                "res": round(rr.uniform(0.75, 1.30), 2),
            }
            c.generacion = max(1, int(getattr(c, "generacion", 1)))
        spec = (mundo.especies or {}).get(c.especie, {})
        if spec.get("acuatica") or spec.get("marina") or c.especie in FAUNA_MARINA_BASE:
            c.marina = True


def _casillas_agua(mundo: Any) -> list[tuple[int, int]]:
    h = len(mundo.mapa)
    w = len(mundo.mapa[0]) if h else 0
    return [(x, y) for y in range(h) for x in range(w) if mundo.mapa[y][x] == 0]


def asegurar_fauna_marina(mundo: Any) -> int:
    """Siembra peces y bestias marinas en el océano sin tocar mundo.rng."""
    if mundo.especies is None:
        mundo.especies = {}
    for esp, spec in FAUNA_MARINA_BASE.items():
        if esp not in mundo.especies:
            mundo.especies[esp] = dict(spec)
    aguas = _casillas_agua(mundo)
    if not aguas:
        return 0
    rr = random.Random((mundo.semilla or 42) ^ 0x0CEA123 ^ (mundo.tick // 24))
    creadas = 0
    vivas = [c for c in mundo.criaturas if c.vivo]
    marinas_vivas = [c for c in vivas if getattr(c, "marina", False) or c.especie in FAUNA_MARINA_BASE]
    por_esp: dict[str, int] = {}
    for c in marinas_vivas:
        por_esp[c.especie] = por_esp.get(c.especie, 0) + 1

    objetivos = {
        "cardumen_plata": 10,
        "anguila_luminosa": 5,
        "cangrejo_coral": 5,
        "ballena_bruma": 3,
        "leviatan_abismal": 1,
        "kraken_coral": 1,
        "serpiente_marina": 1,
    }
    for esp, meta in objetivos.items():
        faltan = meta - por_esp.get(esp, 0)
        if faltan <= 0:
            continue
        for _ in range(faltan):
            x, y = rr.choice(aguas)
            c = Criatura(
                id=mundo.next_criatura,
                especie=esp,
                x=float(x), y=float(y),
                tx=float(x), ty=float(y),
                edad=0, vivo=True,
                mutacion="abismal" if FAUNA_MARINA_BASE[esp].get("bestia") and rr.random() < 0.35 else "",
                sexo="M" if rr.random() < 0.5 else "H",
                genoma={
                    "tam": round(rr.uniform(0.9, 1.5 if FAUNA_MARINA_BASE[esp].get("bestia") else 1.2), 2),
                    "vel": round(rr.uniform(0.8, 1.3), 2),
                    "res": round(rr.uniform(0.8, 1.4), 2),
                },
                generacion=1,
                marina=True,
            )
            mundo.criaturas.append(c)
            mundo.next_criatura += 1
            creadas += 1
    return creadas


def pulso_apareamiento_criaturas(mundo: Any) -> int:
    """Apareamiento real de criaturas del mismo género/especie e hibridación rara entre especies compatibles."""
    if mundo.tick % 14 != 0:
        return 0
    vivas = [c for c in mundo.criaturas if c.vivo]
    if len(vivas) >= 195:
        return 0
    est_info = obtener_estacion_info(mundo)
    est_anom = bool(est_info.get("es_anomala"))
    caos = float(getattr(mundo, "caos", 0.48))
    nacidas = 0
    usadas: set[int] = set()

    for i, a in enumerate(vivas):
        if a.id in usadas or a.edad < 1:
            continue
        sa = (mundo.especies or {}).get(a.especie, {})
        for b in vivas[i + 1:]:
            if b.id in usadas or b.edad < 1:
                continue
            if math.hypot(a.x - b.x, a.y - b.y) > 5.2:
                continue
            sb = (mundo.especies or {}).get(b.especie, {})
            misma_esp = a.especie == b.especie
            mismo_medio = bool(sa.get("acuatica") == sb.get("acuatica")) and bool(sa.get("voladora") == sb.get("voladora"))
            if not misma_esp and not mismo_medio:
                continue
            if getattr(a, "sexo", "M") == getattr(b, "sexo", "H") and not est_anom:
                continue

            prob = 0.24 if misma_esp else (0.10 + (0.08 if est_anom else 0.0))
            if mundo.rng.random() > prob:
                continue

            ga = getattr(a, "genoma", None) or {"tam": 1.0, "vel": 1.0, "res": 1.0}
            gb = getattr(b, "genoma", None) or {"tam": 1.0, "vel": 1.0, "res": 1.0}
            gen_hijo = {
                "tam": round(max(0.6, min(1.9, (ga.get("tam", 1.0) + gb.get("tam", 1.0)) * 0.5 + mundo.rng.uniform(-0.12, 0.14))), 2),
                "vel": round(max(0.6, min(1.8, (ga.get("vel", 1.0) + gb.get("vel", 1.0)) * 0.5 + mundo.rng.uniform(-0.10, 0.12))), 2),
                "res": round(max(0.6, min(1.9, (ga.get("res", 1.0) + gb.get("res", 1.0)) * 0.5 + mundo.rng.uniform(-0.10, 0.14))), 2),
            }
            mut = a.mutacion if a.mutacion and mundo.rng.random() < 0.45 else (b.mutacion if b.mutacion and mundo.rng.random() < 0.45 else "")
            if not mut and mundo.rng.random() < min(0.55, 0.14 + caos * 0.18 + (0.16 if est_anom else 0.0)):
                mut = mundo.rng.choice(MUTACIONES_CRIATURAS)

            if misma_esp:
                esp_hija = a.especie
            else:
                p1 = a.especie.split()[0].split("-")[0]
                p2 = b.especie.split()[0].split("-")[0]
                esp_hija = f"{p1}-{p2}"
                if esp_hija not in mundo.especies:
                    mundo.especies[esp_hija] = {
                        "conducta": sa.get("conducta", "manada"),
                        "efecto": sa.get("efecto", {"sobre": "felicidad", "signo": 1, "fuerza": 1, "alcance": "zona"}),
                        "acuatica": bool(sa.get("acuatica")),
                        "voladora": bool(sa.get("voladora")),
                        "marina": bool(sa.get("marina") or a.marina),
                        "descripcion": f"Híbrido nacido del cruce entre {a.especie} y {b.especie}.",
                        "radio": 4,
                        "tono": int(((sa.get("tono", 120) + sb.get("tono", 220)) / 2) % 360),
                        "hibrida": True,
                    }
                    mundo.registrar(
                        "hibridacion",
                        f"🧬 Nace una nueva especie híbrida: «{esp_hija}» ({mut or 'forma pura'}), cruce de {a.especie} y {b.especie}.",
                        importancia=68, dominio="ecologia", logica="extranha",
                        titular=f"Especie híbrida: {esp_hija}",
                        x=float(a.x), y=float(a.y),
                    )
                    mundo.vectores.append(VectorVisual(
                        id=f"hib_{mundo.tick}_{mundo.next_criatura}",
                        tipo="anomalia", x1=float(a.x), y1=float(a.y), x2=float(b.x), y2=float(b.y),
                        color="#8cf0d2", etiqueta=esp_hija[:22], intensidad=0.95,
                        creado_tick=mundo.tick, expira_tick=mundo.tick + 12, estilo="espiral",
                    ))

            cria = Criatura(
                id=mundo.next_criatura,
                especie=esp_hija,
                x=float((a.x + b.x) * 0.5),
                y=float((a.y + b.y) * 0.5),
                tx=float(a.tx), ty=float(a.ty),
                edad=0, vivo=True,
                mutacion=mut,
                sexo="M" if mundo.rng.random() < 0.5 else "H",
                genoma=gen_hijo,
                generacion=max(int(getattr(a, "generacion", 1)), int(getattr(b, "generacion", 1))) + 1,
                marina=bool(getattr(a, "marina", False) or getattr(b, "marina", False)),
            )
            mundo.criaturas.append(cria)
            mundo.next_criatura += 1
            usadas.add(a.id)
            usadas.add(b.id)
            nacidas += 1
            if mut and misma_esp and mundo.rng.random() < 0.25:
                mundo.registrar(
                    "mutacion",
                    f"Una cría de «{esp_hija}» nace con mutación «{mut}» (gen. {cria.generacion}).",
                    importancia=46, dominio="ecologia", logica="extranha",
                    x=float(cria.x), y=float(cria.y),
                )
            if nacidas >= 3:
                return nacidas
            break
    return nacidas
