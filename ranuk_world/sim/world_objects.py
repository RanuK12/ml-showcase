"""Objetos vivos persistentes del mundo — Mundo Ranuk v5.0.

Barcos mercantes, globos aerostáticos, obeliscos rúnicos, campamentos nómadas,
géiseres termales y cráteres explorables sincronizados entre backend, 2D y 3D.
"""
from __future__ import annotations

import math
from typing import Any

from .. import config as cfg
from .. import mapgen
from ..models import Reliquia

AGUA, ARENA, PASTO, BOSQUE, PIEDRA, MONTANA = (
    mapgen.AGUA, mapgen.ARENA, mapgen.PASTO, mapgen.BOSQUE, mapgen.PIEDRA, mapgen.MONTANA,
)

COLORES_OBJ = {
    "barco_mercante": "#ffd88a",
    "globo_aerostatico": "#ff6b81",
    "obelisco_runico": "#64e0ff",
    "campamento_nomada": "#ff9f43",
    "geiser_termal": "#9cecff",
    "crater_explorable": "#c87bff",
}

NOMBRES_BARCO = ["Albatros", "Brisa de Oro", "Estrella del Sur", "Marea Alta", "Aurora", "Coral II"]
NOMBRES_GLOBO = ["Viento Libre", "Ojo del Alba", "Nube Turquesa", "Horizonte", "Ícaro"]


def _seq_id(mundo: Any, pref: str) -> str:
    n = getattr(mundo, "_obj_seq", 1)
    mundo._obj_seq = n + 1
    return f"{pref}_{mundo.tick}_{n}"


def _agua_valida(mundo: Any, x: int, y: int) -> bool:
    return 0 <= x < cfg.MAP_W and 0 <= y < cfg.MAP_H and mundo.mapa[y][x] == AGUA


def _tierra_valida(mundo: Any, x: int, y: int) -> bool:
    return 0 <= x < cfg.MAP_W and 0 <= y < cfg.MAP_H and mundo.mapa[y][x] in (ARENA, PASTO, BOSQUE, PIEDRA)


def _elegir_agua(mundo: Any) -> tuple[float, float] | None:
    aguas = [(x, y) for y in range(1, cfg.MAP_H - 1) for x in range(1, cfg.MAP_W - 1) if mundo.mapa[y][x] == AGUA]
    if not aguas:
        return None
    x, y = mundo.rng.choice(aguas)
    return float(x), float(y)


def _elegir_tierra(mundo: Any, preferir: tuple[int, ...] = (PASTO, ARENA, PIEDRA)) -> tuple[float, float]:
    pts = [(x, y) for y in range(2, cfg.MAP_H - 2) for x in range(2, cfg.MAP_W - 2) if mundo.mapa[y][x] in preferir]
    if not pts:
        x, y = mundo._casilla_libre(solo_continente=True)
        return float(x), float(y)
    x, y = mundo.rng.choice(pts)
    return float(x), float(y)


def crear_crater_explorable(mundo: Any, x: float, y: float, nombre: str = "") -> dict[str, Any]:
    obj = {
        "id": _seq_id(mundo, "cra"),
        "tipo": "crater_explorable",
        "nombre": nombre or f"Cráter del Año {mundo.anio}",
        "x": round(float(x), 2),
        "y": round(float(y), 2),
        "tx": round(float(x), 2),
        "ty": round(float(y), 2),
        "color": COLORES_OBJ["crater_explorable"],
        "estado": "sin_explorar",
        "progreso": 0,
        "carga": "cristales estelares",
        "creado_tick": mundo.tick,
        "expira_tick": mundo.tick + 480,
    }
    if not hasattr(mundo, "objetos_mundo") or mundo.objetos_mundo is None:
        mundo.objetos_mundo = []
    mundo.objetos_mundo.append(obj)
    return obj


def _spawn_objeto(mundo: Any, tipo: str) -> dict[str, Any] | None:
    if tipo == "barco_mercante":
        pos = _elegir_agua(mundo)
        dest = _elegir_agua(mundo)
        if not pos or not dest:
            return None
        return {
            "id": _seq_id(mundo, "bar"),
            "tipo": tipo,
            "nombre": f"Mercante {mundo.rng.choice(NOMBRES_BARCO)}",
            "x": pos[0], "y": pos[1], "tx": dest[0], "ty": dest[1],
            "color": COLORES_OBJ[tipo],
            "estado": "navegando",
            "carga": mundo.rng.choice(["especias", "cristal", "oro", "libros", "madera"]),
            "creado_tick": mundo.tick,
            "expira_tick": 0,
        }
    if tipo == "globo_aerostatico":
        x, y = _elegir_tierra(mundo)
        tx, ty = float(mundo.rng.randrange(4, cfg.MAP_W - 4)), float(mundo.rng.randrange(4, cfg.MAP_H - 4))
        return {
            "id": _seq_id(mundo, "glo"),
            "tipo": tipo,
            "nombre": f"Globo {mundo.rng.choice(NOMBRES_GLOBO)}",
            "x": x, "y": y, "tx": tx, "ty": ty,
            "color": mundo.rng.choice(["#ff6b81", "#5ce1ff", "#ffd740", "#3dd9a8", "#b87aff"]),
            "estado": "explorando",
            "carga": "cartografía aérea",
            "creado_tick": mundo.tick,
            "expira_tick": 0,
        }
    if tipo == "obelisco_runico":
        x, y = _elegir_tierra(mundo, (PIEDRA, PASTO))
        return {
            "id": _seq_id(mundo, "obe"),
            "tipo": tipo,
            "nombre": f"Obelisco Rúnico ({int(x)},{int(y)})",
            "x": x, "y": y, "tx": x, "ty": y,
            "color": COLORES_OBJ[tipo],
            "estado": "irradiando",
            "carga": "saber antiguo",
            "creado_tick": mundo.tick,
            "expira_tick": 0,
        }
    if tipo == "geiser_termal":
        x, y = _elegir_tierra(mundo, (PASTO, PIEDRA))
        return {
            "id": _seq_id(mundo, "gei"),
            "tipo": tipo,
            "nombre": f"Géiser Termal ({int(x)},{int(y)})",
            "x": x, "y": y, "tx": x, "ty": y,
            "color": COLORES_OBJ[tipo],
            "estado": "activo",
            "carga": "aguas termales",
            "creado_tick": mundo.tick,
            "expira_tick": 0,
        }
    if tipo == "campamento_nomada":
        x, y = _elegir_tierra(mundo, (PASTO, ARENA))
        return {
            "id": _seq_id(mundo, "cam"),
            "tipo": tipo,
            "nombre": "Campamento Nómada",
            "x": x, "y": y, "tx": x, "ty": y,
            "color": COLORES_OBJ[tipo],
            "estado": "comerciando",
            "carga": "relatos y trueque",
            "creado_tick": mundo.tick,
            "expira_tick": mundo.tick + 190,
        }
    return None


def asegurar_y_mover_objetos(mundo: Any) -> None:
    """Mantiene viva la flota de objetos reales del mundo y aplica sus efectos."""
    if not hasattr(mundo, "objetos_mundo") or mundo.objetos_mundo is None:
        mundo.objetos_mundo = []

    conteos: dict[str, int] = {}
    activos: list[dict[str, Any]] = []
    for o in mundo.objetos_mundo:
        exp = int(o.get("expira_tick") or 0)
        if exp > 0 and mundo.tick >= exp:
            continue
        t = o.get("tipo", "")
        conteos[t] = conteos.get(t, 0) + 1
        activos.append(o)
    mundo.objetos_mundo = activos

    # Garantizar presencia balanceada de objetos interactivos
    objetivos = [
        ("barco_mercante", 3),
        ("globo_aerostatico", 2),
        ("obelisco_runico", 2),
        ("geiser_termal", 2),
        ("campamento_nomada", 1),
    ]
    if len(mundo.objetos_mundo) < 14:
        for tipo, minimo in objetivos:
            while conteos.get(tipo, 0) < minimo and len(mundo.objetos_mundo) < 14:
                nuevo = _spawn_objeto(mundo, tipo)
                if not nuevo:
                    break
                mundo.objetos_mundo.append(nuevo)
                conteos[tipo] = conteos.get(tipo, 0) + 1

    # Descubrimientos y renovación eterna de objetos (campamentos, globos, cráteres)
    if mundo.tick > 0 and mundo.tick % 96 == 0 and mundo.rng.random() < 0.65:
        if len(mundo.objetos_mundo) >= 14:
            # Retirar el objeto no-cráter más antiguo para hacer lugar a novedades
            renovable = next((o for o in mundo.objetos_mundo if o.get("tipo") == "campamento_nomada"), None)
            if renovable:
                mundo.objetos_mundo.remove(renovable)
        if len(mundo.objetos_mundo) < 14:
            roll = mundo.rng.random()
            if roll < 0.40:
                tx, ty = _elegir_tierra(mundo)
                nuevo = crear_crater_explorable(mundo, tx, ty, f"Anomalía del Año {mundo.anio}")
            elif roll < 0.72:
                nuevo = _spawn_objeto(mundo, "campamento_nomada")
            else:
                nuevo = _spawn_objeto(mundo, "globo_aerostatico")
            if nuevo:
                if nuevo not in mundo.objetos_mundo:
                    mundo.objetos_mundo.append(nuevo)
                mundo.registrar(
                    "objeto_nuevo",
                    f"Aparece un nuevo hallazgo en el mapa: «{nuevo['nombre']}» ({nuevo['carga']}).",
                    importancia=60, dominio="historia", logica="logica",
                    titular=f"Hallazgo: {nuevo['nombre']}",
                    x=float(nuevo["x"]), y=float(nuevo["y"]),
                )

    # Mover y aplicar efectos
    vivos = mundo.vivos
    for o in list(mundo.objetos_mundo):
        tipo = o["tipo"]
        x, y = float(o["x"]), float(o["y"])
        tx, ty = float(o.get("tx", x)), float(o.get("ty", y))

        if tipo == "barco_mercante":
            dx, dy = tx - x, ty - y
            d = math.hypot(dx, dy)
            if d < 1.2:
                mundo.recursos["oro"] = round(mundo.recursos.get("oro", 0.0) + 6.0, 1)
                nd = _elegir_agua(mundo)
                if nd:
                    o["tx"], o["ty"] = nd
            else:
                paso = min(d, 0.95)
                nx, ny = x + dx / d * paso, y + dy / d * paso
                if _agua_valida(mundo, int(round(nx)), int(round(ny))):
                    o["x"], o["y"] = round(nx, 2), round(ny, 2)
                else:
                    nd = _elegir_agua(mundo)
                    if nd:
                        o["tx"], o["ty"] = nd

        elif tipo == "globo_aerostatico":
            dx, dy = tx - x, ty - y
            d = math.hypot(dx, dy)
            if d < 1.4:
                o["tx"] = float(mundo.rng.randrange(4, cfg.MAP_W - 4))
                o["ty"] = float(mundo.rng.randrange(4, cfg.MAP_H - 4))
                mundo.saber_civilizacion = round(getattr(mundo, "saber_civilizacion", 0.0) + 2.5, 1)
            else:
                paso = min(d, 0.65)
                o["x"] = round(max(1.0, min(cfg.MAP_W - 1.5, x + dx / d * paso)), 2)
                o["y"] = round(max(1.0, min(cfg.MAP_H - 1.5, y + dy / d * paso)), 2)

        elif tipo == "obelisco_runico" and mundo.tick % 6 == 0:
            cerca = [a for a in vivos if math.hypot(a.x - x, a.y - y) <= 4.0]
            for a in cerca:
                a.conocimiento = round(a.conocimiento + 0.8, 1)
            if cerca:
                mundo.cultura = min(100.0, round(mundo.cultura + 0.08, 1))

        elif tipo == "geiser_termal" and mundo.tick % 8 == 0:
            ix, iy = max(0, min(cfg.MAP_W - 1, int(x))), max(0, min(cfg.MAP_H - 1, int(y)))
            mundo.fertilidad[iy][ix] = min(2.0, round(mundo.fertilidad[iy][ix] + 0.03, 2))
            for a in vivos:
                if math.hypot(a.x - x, a.y - y) <= 4.0:
                    a.salud = min(100.0, a.salud + 1.5)

        elif tipo == "campamento_nomada" and mundo.tick % 16 == 0:
            for a in vivos:
                if math.hypot(a.x - x, a.y - y) <= 4.5:
                    a.felicidad = min(100.0, a.felicidad + 0.9)
                    a.riqueza = round(a.riqueza + 0.6, 1)

        elif tipo == "crater_explorable" and mundo.tick % 6 == 0:
            exploradores = [a for a in vivos if math.hypot(a.x - x, a.y - y) <= 5.0]
            if exploradores:
                o["progreso"] = int(o.get("progreso", 0)) + len(exploradores) * 4
                o["estado"] = "en_expedicion"
                if o["progreso"] >= 100:
                    lider_exp = exploradores[0]
                    mundo.saber_civilizacion = round(getattr(mundo, "saber_civilizacion", 0.0) + 180.0, 1)
                    rel_nom = f"Fragmento de {o['nombre']}"
                    mundo.reliquias.append(Reliquia(
                        id=f"rel_cra_{mundo.tick}",
                        nombre=rel_nom, tipo="artefacto",
                        efecto_sobre="conocimiento", signo=1, fuerza=2,
                        origen=f"Expedición de {lider_exp.nombre}",
                        ubicacion=lider_exp.ciudad or "el continente",
                        x=float(x), y=float(y), creada_anio=mundo.anio,
                        rareza="cosmica", color="#c87bff",
                    ))
                    lider_exp.recordar(f"Descubrió «{rel_nom}» explorando {o['nombre']}.")
                    mundo.registrar(
                        "expedicion",
                        f"{lider_exp.nombre} completa la expedición en {o['nombre']} y recupera la reliquia «{rel_nom}» (+180 saber).",
                        importancia=82, dominio="historia", logica="logica",
                        titular=f"Hallazgo en {o['nombre']}: {rel_nom}",
                        x=float(x), y=float(y),
                    )
                    mundo.objetos_mundo.remove(o)
