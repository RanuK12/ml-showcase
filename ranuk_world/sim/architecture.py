"""Envejecimiento arquitectónico, deterioro, pátinas y reconstrucción post-guerra — Mundo Ranuk v7.0."""
from __future__ import annotations

import math
import random
from typing import Any

from .. import config as cfg
from ..models import VectorVisual
from .ecology import (
    BOSQUE,
    MONTANA,
    PIEDRA,
    TIPOS_MINERAL_MONTANA,
    iniciar_transformacion_mapa,
    obtener_estacion_info,
    resumen_minerales_cercanos,
)

RUINA = "ruina"

PATINAS_CATALOGO: tuple[str, ...] = (
    "musgoso",
    "enredaderas",
    "ceniciento",
    "cristalino",
    "dorado",
    "encantado",
    "torcido",
    "renacido",
)


def condicion_desde_integridad(integridad: float, en_obra: bool = False) -> str:
    if en_obra:
        return "en_obra"
    if integridad >= 80.0:
        return "impecable"
    if integridad >= 55.0:
        return "envejecido"
    if integridad >= 30.0:
        return "desgastado"
    return "deteriorado"


def hidratar_edificios_existentes(mundo: Any) -> int:
    """Asigna de forma determinista edad, integridad histórica y pátinas a edificios cargados de saves viejos.
    No consume mundo.rng."""
    actualizados = 0
    h = len(mundo.mapa)
    w = len(mundo.mapa[0]) if h else 0
    for e in mundo.edificios:
        if getattr(e, "anio_creacion", 0) == 0 and e.tick > 0:
            e.anio_creacion = max(0, e.tick // cfg.DAYS_PER_YEAR)
        if getattr(e, "integridad", 100.0) == 100.0 and getattr(e, "patina", "") == "" and e.tipo != RUINA:
            seed = ((mundo.semilla or 42) * 313) ^ (e.x * 919) ^ (e.y * 571) ^ (e.tick * 7)
            rr = random.Random(seed)
            edad = max(0, mundo.anio - e.anio_creacion)
            nivel = max(1, int(getattr(e, "nivel", 1)))
            desgaste_base = min(56.0, edad * 0.08 + rr.uniform(0.0, 26.0))
            desgaste_base /= (0.85 + 0.25 * nivel)
            e.integridad = round(max(24.0, min(100.0, 100.0 - desgaste_base)), 1)
            e.condicion = condicion_desde_integridad(e.integridad)
            # Pátinas históricas coherentes con entorno y edad
            if edad >= 8 and rr.random() < 0.28:
                cerca_bosque = False
                cerca_piedra = False
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (0, 2)):
                    nx, ny = e.x + dx, e.y + dy
                    if 0 <= nx < w and 0 <= ny < h:
                        if mundo.mapa[ny][nx] == BOSQUE:
                            cerca_bosque = True
                        elif mundo.mapa[ny][nx] in (MONTANA, PIEDRA):
                            cerca_piedra = True
                if nivel >= 3 and rr.random() < 0.38:
                    e.patina = "dorado"
                elif cerca_bosque and rr.random() < 0.65:
                    e.patina = rr.choice(["musgoso", "enredaderas"])
                elif cerca_piedra and rr.random() < 0.6:
                    e.patina = rr.choice(["ceniciento", "cristalino"])
                else:
                    e.patina = rr.choice(["musgoso", "enredaderas", "ceniciento", "torcido", "encantado"])
            actualizados += 1
        elif e.tipo == RUINA:
            e.integridad = min(e.integridad, 12.0)
            if e.condicion != "en_obra":
                e.condicion = "deteriorado"
    return actualizados


def registrar_zona_destruida(
    mundo: Any,
    cx: float | int,
    cy: float | int,
    radio: int = 5,
    causa: str = "guerra",
    ciudad: str = "",
) -> dict[str, Any]:
    """Registra una zona golpeada por guerra/desastre para activar brigadas de reconstrucción."""
    zonas: list[dict[str, Any]] = getattr(mundo, "zonas_reconstruccion", None)
    if zonas is None:
        mundo.zonas_reconstruccion = []
        zonas = mundo.zonas_reconstruccion
    ix, iy = int(round(cx)), int(round(cy))
    if not ciudad:
        ciudad = mundo._ciudad_de_punto(ix, iy) if hasattr(mundo, "_ciudad_de_punto") else ""

    # Si ya existe una zona cercana sin terminar, actualizarla
    for z in zonas:
        if z.get("estado") != "renacida" and math.hypot(z["x"] - ix, z["y"] - iy) <= max(6, radio + 2):
            ruinas_cerca = sum(
                1 for e in mundo.edificios if e.tipo == RUINA and (e.x - z["x"]) ** 2 + (e.y - z["y"]) ** 2 <= (z["radio"] + 2) ** 2
            )
            z["ruinas_iniciales"] = max(int(z.get("ruinas_iniciales", 1)), ruinas_cerca)
            z["causa"] = causa[:48]
            if z.get("estado") == "renacida":
                z["estado"] = "en_escombros"
            return z

    ruinas_cerca = sum(
        1 for e in mundo.edificios if e.tipo == RUINA and (e.x - ix) ** 2 + (e.y - iy) ** 2 <= (radio + 2) ** 2
    )
    clan_enc = ""
    clanes = getattr(mundo, "clanes", {}) or {}
    for c_nom, c in clanes.items():
        if getattr(c, "tipo", "") == "constructores":
            clan_enc = c_nom
            break

    zona = {
        "id": f"zr_{mundo.tick}_{ix}_{iy}",
        "ciudad": ciudad or "la comarca",
        "x": ix,
        "y": iy,
        "radio": max(4, min(10, int(radio))),
        "causa": causa[:48],
        "creada_anio": int(mundo.anio),
        "ruinas_iniciales": max(1, ruinas_cerca),
        "reconstruidas": 0,
        "progreso": 0.0,
        "estado": "en_escombros",
        "clan_encargado": clan_enc,
    }
    zonas.append(zona)
    if len(zonas) > 10:
        # Conservar preferentemente las activas
        activas = [z for z in zonas if z.get("estado") != "renacida"]
        hechas = [z for z in zonas if z.get("estado") == "renacida"][-3:]
        mundo.zonas_reconstruccion = (hechas + activas)[-10:]

    if any(k in causa.lower() for k in ("guerra", "terremoto", "volc", "meteoro", "fuego", "bomba", "batalla")):
        iniciar_transformacion_mapa(mundo, "cicatriz_guerra", ix, iy, radio_max=5, causa=causa)
    return zona


def _ciudades_en_guerra(mundo: Any) -> set[str]:
    res: set[str] = set()
    for c in mundo.lugares:
        if c.get("ciudad") and c.get("estado_ciudad") == "en_guerra":
            res.add(c["nombre"])
    return res


def _mapa_ciudades(mundo: Any) -> dict[str, dict[str, Any]]:
    return {c["nombre"]: c for c in mundo.lugares if c.get("ciudad")}


def _avanzar_envejecimiento(mundo: Any, est_info: dict[str, Any]) -> None:
    edificios_sanos = [e for e in mundo.edificios if e.tipo != RUINA]
    if not edificios_sanos:
        return
    ciudades_map = _mapa_ciudades(mundo)
    en_guerra = _ciudades_en_guerra(mundo)
    clima_mult = {"tormenta": 1.65, "helada": 1.5, "calor": 1.25, "viento": 1.15, "aurora": 0.85}.get(mundo.clima, 1.0)
    est_mult = float(est_info.get("desgaste_mult", 1.0))
    pat_bias = est_info.get("patina_bias", "")
    caos_mult = 0.85 + float(getattr(mundo, "caos", 0.48)) * 0.6

    # Muestrear hasta 45 edificios por ciclo para rendimiento constante
    muestra = edificios_sanos if len(edificios_sanos) <= 45 else mundo.rng.sample(edificios_sanos, 45)
    colapsados = 0
    for e in muestra:
        if e.condicion == "en_obra":
            continue
        ciudad = ciudades_map.get(e.ciudad) if e.ciudad else None
        tech = float(ciudad.get("tecnologia", 30.0)) if ciudad else 25.0
        nivel = max(1, int(getattr(e, "nivel", 1)))
        # Minerales de montaña locales reducen desgaste (ej. mármol blanco y granito)
        mins = resumen_minerales_cercanos(mundo, e.x, e.y, radio=8)
        mat_mult = 1.0
        for m in mins:
            mat_mult = min(mat_mult, float(TIPOS_MINERAL_MONTANA.get(m, {}).get("desgaste_mult", 1.0)))

        base_d = mundo.rng.uniform(0.35, 1.45) * est_mult * clima_mult * caos_mult * mat_mult
        if e.ciudad in en_guerra:
            base_d *= 1.55
        if ciudad and ciudad.get("caida"):
            base_d *= 1.9
        # Mayor nivel o tecnología resiste mejor los siglos
        base_d /= (0.85 + 0.25 * nivel + tech / 220.0)

        e.integridad = round(max(0.0, e.integridad - base_d), 1)
        e.condicion = condicion_desde_integridad(e.integridad)

        # Pátina emergente por edad o estación anómala
        edad = max(0, mundo.anio - int(getattr(e, "anio_creacion", e.tick // cfg.DAYS_PER_YEAR)))
        if not e.patina and (edad >= 10 or pat_bias):
            prob_pat = 0.08 if pat_bias else 0.03
            if mundo.rng.random() < prob_pat:
                if pat_bias and mundo.rng.random() < 0.72:
                    e.patina = pat_bias
                else:
                    e.patina = mundo.rng.choice(["musgoso", "enredaderas", "ceniciento", "cristalino", "dorado", "encantado", "torcido"])
                if e.patina in ("cristalino", "encantado", "dorado", "torcido") and mundo.rng.random() < 0.14:
                    mundo.registrar(
                        "patina",
                        f"En {e.ciudad or 'la comarca'}, un(a) {e.tipo} de {edad} años adquiere pátina «{e.patina}».",
                        importancia=42, dominio="cultura",
                        logica="extranha" if e.patina != "torcido" else "absurda",
                        x=float(e.x), y=float(e.y),
                    )
        elif pat_bias and e.patina != pat_bias and mundo.rng.random() < 0.035:
            e.patina = pat_bias

        # Colapso por deterioro severo y abandono
        if e.integridad <= 4.0:
            prev_tipo = e.tipo
            e.tipo = RUINA
            e.tick = mundo.tick
            e.integridad = 10.0
            e.condicion = "deteriorado"
            mundo.destruidas += 1
            colapsados += 1
            registrar_zona_destruida(mundo, e.x, e.y, radio=4, causa=f"deterioro de {prev_tipo}", ciudad=e.ciudad)
            if colapsados <= 2:
                mundo.registrar(
                    "deterioro",
                    f"El paso de los siglos derrumba un(a) viejo(a) {prev_tipo} en {e.ciudad or 'la comarca'}.",
                    importancia=44, dominio="historia",
                    x=float(e.x), y=float(e.y),
                )


def _mantenimiento_y_reparacion(mundo: Any) -> None:
    ciudades_map = _mapa_ciudades(mundo)
    en_guerra = _ciudades_en_guerra(mundo)
    danados = [e for e in mundo.edificios if e.tipo != RUINA and e.integridad < 62.0 and e.ciudad not in en_guerra]
    if not danados:
        return
    danados.sort(key=lambda e: e.integridad)
    reparados = 0
    for e in danados[:4]:
        c = ciudades_map.get(e.ciudad) if e.ciudad else None
        tech = float(c.get("tecnologia", 30.0)) if c else 25.0
        estab = float(c.get("estabilidad", 65.0)) if c else 65.0
        prob = min(0.85, 0.22 + tech / 140.0 + (0.15 if estab >= 65 else 0.0))
        if mundo.rng.random() < prob:
            ganancia = mundo.rng.uniform(9.0, 20.0) * (0.9 + tech / 180.0)
            e.integridad = round(min(100.0, e.integridad + ganancia), 1)
            e.condicion = condicion_desde_integridad(e.integridad)
            if e.integridad >= 88.0 and e.patina in ("ceniciento", "musgoso") and mundo.rng.random() < 0.35:
                e.patina = ""
            mundo.recursos["madera"] = max(0.0, round(mundo.recursos.get("madera", 0.0) - 0.8, 1))
            mundo.recursos["piedra"] = max(0.0, round(mundo.recursos.get("piedra", 0.0) - 0.6, 1))
            reparados += 1
    if reparados and mundo.rng.random() < 0.12:
        e0 = danados[0]
        mundo.registrar(
            "mantenimiento",
            f"Cuadrillas de {e0.ciudad or 'la comarca'} restauran {reparados} obra(s) dañada(s) por los años.",
            importancia=34, dominio="sociedad",
            x=float(e0.x), y=float(e0.y),
        )


def _pulso_zonas_reconstruccion(mundo: Any) -> None:
    zonas: list[dict[str, Any]] = getattr(mundo, "zonas_reconstruccion", None) or []
    if not zonas:
        return
    en_guerra = _ciudades_en_guerra(mundo)
    ciudades_map = _mapa_ciudades(mundo)
    constructores = [
        a for a in mundo.vivos
        if ("constructor" in a.oficio or "albañil" in a.oficio or "ingenier" in a.oficio or a.energia > 40)
    ]

    for z in zonas:
        if z.get("estado") == "renacida":
            continue
        zx, zy, zr = float(z["x"]), float(z["y"]), float(z.get("radio", 5))
        if z.get("ciudad") in en_guerra:
            z["estado"] = "en_escombros"
            continue

        ruinas_zona = [
            e for e in mundo.edificios
            if e.tipo == RUINA and (e.x - zx) ** 2 + (e.y - zy) ** 2 <= (zr + 2.0) ** 2
        ]
        if not ruinas_zona:
            z["estado"] = "renacida"
            z["progreso"] = 100.0
            iniciar_transformacion_mapa(mundo, "reverdecimiento", zx, zy, radio_max=6, causa=f"renacimiento de {z['ciudad']}")
            mundo.registrar(
                "reconstruccion",
                f"🏗️ Los clanes completan la reconstrucción de {z['ciudad']} tras {z['causa']}.",
                importancia=68, dominio="historia", logica="logica",
                titular=f"Renace {z['ciudad']}",
                x=zx, y=zy,
            )
            continue

        z["estado"] = "reconstruyendo"
        # Dirigir un par de constructores hacia las ruinas
        if constructores:
            cercanos = sorted(constructores, key=lambda a: (a.x - zx) ** 2 + (a.y - zy) ** 2)[:2]
            objetivo = ruinas_zona[0]
            for a in cercanos:
                if math.hypot(a.x - objetivo.x, a.y - objetivo.y) > 2.5:
                    a.tx = float(objetivo.x)
                    a.ty = float(objetivo.y)
                    a.accion = f"reconstruir {z['ciudad']}"

        # Paso 1: ruinas en obra (andamios visibles en 2D y 3D)
        en_obra = [e for e in ruinas_zona if e.condicion == "en_obra"]
        if not en_obra:
            objetivo = ruinas_zona[0]
            objetivo.condicion = "en_obra"
            objetivo.patina = "en_obra"
            continue

        # Paso 2: completar la reconstrucción
        objetivo = en_obra[0]
        c_info = ciudades_map.get(z.get("ciudad", ""))
        tech = float(c_info.get("tecnologia", 30.0)) if c_info else 25.0
        tipos = mundo._tipos_posibles() if hasattr(mundo, "_tipos_posibles") else ["choza", "granja", "taller"]
        objetivo.tipo = mundo.rng.choice(tipos)
        objetivo.tick = mundo.tick
        objetivo.anio_creacion = int(mundo.anio)
        objetivo.integridad = 100.0
        objetivo.condicion = "impecable"
        objetivo.patina = "renacido"
        objetivo.nivel = min(4, max(int(getattr(objetivo, "nivel", 1)), 2 if tech >= 55 else 1))
        objetivo.clan_constructor = z.get("clan_encargado", "")
        mundo.reconstruidas += 1
        z["reconstruidas"] = int(z.get("reconstruidas", 0)) + 1
        ini = max(1, int(z.get("ruinas_iniciales", 1)))
        z["progreso"] = round(min(99.0, (z["reconstruidas"] / ini) * 100.0), 1)
        cl = getattr(mundo, "clanes", {}).get(z.get("clan_encargado", ""))
        if cl:
            cl.hazanas = int(getattr(cl, "hazanas", 0)) + 1
            cl.riqueza = round(float(getattr(cl, "riqueza", 25.0)) + 4.0, 1)
        mundo.cambios.append({
            "tick": mundo.tick, "tipo": "obra", "obra": objetivo.tipo,
            "puntos": [[objetivo.x, objetivo.y]], "rehecha": True,
        })
        mundo.vectores.append(VectorVisual(
            id=f"rec_{mundo.tick}_{objetivo.x}_{objetivo.y}",
            tipo="milagro", x1=float(objetivo.x), y1=float(objetivo.y),
            x2=float(objetivo.x), y2=float(objetivo.y),
            color="#ffd966", etiqueta="Reconstruida", intensidad=1.0,
            creado_tick=mundo.tick, expira_tick=mundo.tick + 12, estilo="onda",
        ))
        mundo.registrar(
            "reconstruccion",
            f"Sobre las ruinas de {z['ciudad']} renace un(a) {objetivo.tipo} ({z.get('causa', 'guerra')}).",
            importancia=48, dominio="sociedad",
            x=float(objetivo.x), y=float(objetivo.y),
        )


def pulso_arquitectura(mundo: Any) -> None:
    """Ciclo principal de envejecimiento, mantenimiento y reconstrucción post-guerra."""
    if mundo.tick % 6 != 0:
        return
    est_info = obtener_estacion_info(mundo)
    _avanzar_envejecimiento(mundo, est_info)
    _mantenimiento_y_reparacion(mundo)
    _pulso_zonas_reconstruccion(mundo)
