"""Mundo bajo tierra descubrible progresivamente — Mundo Ranuk v7.0."""
from __future__ import annotations

import math
import random
from typing import Any

from .. import config as cfg
from ..models import VectorVisual
from .ecology import MONTANA, PIEDRA

SUB_ROCA = 0
SUB_CAVERNA = 1
SUB_RIO = 2
SUB_CRISTAL = 3
SUB_RUINA = 4
SUB_MAGMA = 5
SUB_HONGOS = 6
SUB_MINERAL = 7

TRANSITABLE_SUB = {SUB_CAVERNA, SUB_RIO, SUB_CRISTAL, SUB_RUINA, SUB_HONGOS, SUB_MINERAL}

INFO_SUB: dict[int, dict[str, str]] = {
    -1: {"nombre": "Sin explorar",         "color": "#090b12"},
    0:  {"nombre": "Roca excavada",        "color": "#1e2330"},
    1:  {"nombre": "Galería de caverna",   "color": "#394158"},
    2:  {"nombre": "Río subterráneo",      "color": "#1b89b8"},
    3:  {"nombre": "Gruta de cristal",     "color": "#7cf0ff"},
    4:  {"nombre": "Ruinas subterráneas",  "color": "#d6a44a"},
    5:  {"nombre": "Bolsa de magma",       "color": "#ff521c"},
    6:  {"nombre": "Hongos bioluminiscentes", "color": "#48f09c"},
    7:  {"nombre": "Veta mineral profunda", "color": "#b896ff"},
}

ESPECIES_SUB = ("murcielago_cristal", "topo_ciego", "gusano_luminoso", "cangrejo_abismal")


def _revelar_radio(descubierto: list[list[int]], cx: int, cy: int, radio: int) -> int:
    h = len(descubierto)
    w = len(descubierto[0]) if h else 0
    nuevas = 0
    for y in range(max(0, cy - radio), min(h, cy + radio + 1)):
        for x in range(max(0, cx - radio), min(w, cx + radio + 1)):
            if (x - cx) ** 2 + (y - cy) ** 2 <= radio * radio:
                if descubierto[y][x] == 0:
                    descubierto[y][x] = 1
                    nuevas += 1
    return nuevas


def inicializar_subsuelo(mundo: Any, forzar: bool = False) -> None:
    """Genera de forma determinista el mapa subterráneo (sin tocar mundo.rng)."""
    w, h = cfg.MAP_W, cfg.MAP_H
    if not forzar and getattr(mundo, "subsuelo", None) and len(mundo.subsuelo) == h and len(mundo.subsuelo[0]) == w:
        return
    rr = random.Random((mundo.semilla or 42) ^ 0x5B50E10)
    grid = [[SUB_ROCA for _ in range(w)] for _ in range(h)]

    # 1) Redes orgánicas de cavernas mediante random walkers conectados
    num_tunnels = max(14, (w * h) // 360)
    for _ in range(num_tunnels):
        x = rr.randrange(4, w - 4)
        y = rr.randrange(4, h - 4)
        pasos = rr.randint(45, 95)
        for _ in range(pasos):
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if 1 <= nx < w - 1 and 1 <= ny < h - 1:
                        if abs(dx) + abs(dy) <= 1 or rr.random() < 0.38:
                            grid[ny][nx] = SUB_CAVERNA
            dx, dy = rr.choice([(1, 0), (-1, 0), (0, 1), (0, -1), (1, 0), (-1, 0)])
            x = max(2, min(w - 3, x + dx))
            y = max(2, min(h - 3, y + dy))

    # 2) Ríos subterráneos
    for _ in range(max(2, w // 32)):
        rx = rr.randrange(6, w - 6)
        ry = 2
        while ry < h - 2:
            grid[ry][rx] = SUB_RIO
            if rx + 1 < w - 1 and rr.random() < 0.35:
                grid[ry][rx + 1] = SUB_RIO
            rx = max(2, min(w - 3, rx + rr.choice([-1, 0, 1])))
            ry += 1

    # 3) Características especiales dentro de cavernas
    cavernas = [(x, y) for y in range(2, h - 2) for x in range(2, w - 2) if grid[y][x] == SUB_CAVERNA]
    rr.shuffle(cavernas)
    if cavernas:
        for i, (cx, cy) in enumerate(cavernas[:max(18, len(cavernas) // 18)]):
            mod = i % 5
            if mod == 0:
                tipo = SUB_CRISTAL
            elif mod == 1:
                tipo = SUB_HONGOS
            elif mod == 2:
                tipo = SUB_MINERAL
            elif mod == 3:
                tipo = SUB_MAGMA
            else:
                tipo = SUB_RUINA
            grid[cy][cx] = tipo
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if 1 <= cx + dx < w - 1 and 1 <= cy + dy < h - 1 and grid[cy + dy][cx + dx] == SUB_CAVERNA:
                    if rr.random() < 0.55:
                        grid[cy + dy][cx + dx] = tipo

    descubierto = [[0 for _ in range(w)] for _ in range(h)]
    accesos: list[dict[str, Any]] = []
    asentamientos: list[dict[str, Any]] = []

    # Si es un mundo maduro (tick > 200), abrir 2 accesos iniciales y revelar un radio pequeño
    if int(getattr(mundo, "tick", 0)) > 200:
        candidatos_mont = [(x, y) for y in range(2, h - 2) for x in range(2, w - 2) if mundo.mapa[y][x] in (MONTANA, PIEDRA)]
        if not candidatos_mont:
            candidatos_mont = cavernas[:6]
        rr.shuffle(candidatos_mont)
        for idx, (ax, ay) in enumerate(candidatos_mont[:2]):
            # Asegurar caverna conectada bajo el acceso
            grid[ay][ax] = SUB_CAVERNA
            _revelar_radio(descubierto, ax, ay, 4)
            ciu = mundo._ciudad_de_punto(ax, ay) if hasattr(mundo, "_ciudad_de_punto") else ""
            accesos.append({
                "id": f"sub_{idx + 1}",
                "x": ax, "y": ay,
                "nombre": f"Bocamina {'Profunda' if idx == 0 else 'del Eco'}",
                "ciudad": ciu,
                "tipo": "bocamina" if idx == 0 else "sima",
                "descubierto_anio": max(0, int(mundo.anio) - 20),
            })

    # Criaturas subterráneas
    criaturas_sub: list[dict[str, Any]] = []
    for i in range(min(18, len(cavernas))):
        sx, sy = cavernas[-(i + 1)]
        criaturas_sub.append({
            "id": i + 1,
            "especie": ESPECIES_SUB[i % len(ESPECIES_SUB)],
            "x": float(sx), "y": float(sy),
            "tx": float(sx), "ty": float(sy),
        })

    mundo.subsuelo = grid
    mundo.subsuelo_descubierto = descubierto
    mundo.accesos_subsuelo = accesos
    mundo.asentamientos_sub = asentamientos
    mundo.criaturas_sub = criaturas_sub
    mundo.version_subsuelo = int(getattr(mundo, "version_subsuelo", 0)) + 1


def asegurar_subsuelo(mundo: Any) -> None:
    if not getattr(mundo, "subsuelo", None) or len(mundo.subsuelo) != cfg.MAP_H or len(mundo.subsuelo[0]) != cfg.MAP_W:
        inicializar_subsuelo(mundo, forzar=True)
    if not getattr(mundo, "subsuelo_descubierto", None) or len(mundo.subsuelo_descubierto) != cfg.MAP_H:
        inicializar_subsuelo(mundo, forzar=True)


def porcentaje_subsuelo_descubierto(mundo: Any) -> float:
    desc = getattr(mundo, "subsuelo_descubierto", None)
    if not desc:
        return 0.0
    total = len(desc) * (len(desc[0]) if desc else 0)
    if not total:
        return 0.0
    vis = sum(sum(row) for row in desc)
    return round((vis / total) * 100.0, 2)


def abrir_acceso_subsuelo(mundo: Any, x: int, y: int, tipo: str = "grieta", causa: str = "") -> dict[str, Any]:
    asegurar_subsuelo(mundo)
    ix = max(2, min(cfg.MAP_W - 3, int(x)))
    iy = max(2, min(cfg.MAP_H - 3, int(y)))
    for acc in mundo.accesos_subsuelo:
        if math.hypot(acc["x"] - ix, acc["y"] - iy) < 5:
            _revelar_radio(mundo.subsuelo_descubierto, acc["x"], acc["y"], 3)
            mundo.version_subsuelo += 1
            return acc
    mundo.subsuelo[iy][ix] = SUB_CAVERNA
    _revelar_radio(mundo.subsuelo_descubierto, ix, iy, 3)
    ciu = mundo._ciudad_de_punto(ix, iy) if hasattr(mundo, "_ciudad_de_punto") else ""
    acc = {
        "id": f"sub_{mundo.tick}_{ix}_{iy}",
        "x": ix, "y": iy,
        "nombre": f"{tipo.capitalize()} de {ciu or 'las Profundidades'}",
        "ciudad": ciu,
        "tipo": tipo,
        "descubierto_anio": int(mundo.anio),
    }
    mundo.accesos_subsuelo.append(acc)
    mundo.version_subsuelo += 1
    mundo.vectores.append(VectorVisual(
        id=f"vsub_{mundo.tick}_{ix}_{iy}",
        tipo="anomalia", x1=float(ix), y1=float(iy), x2=float(ix), y2=float(iy),
        color="#7cf0ff", etiqueta="Acceso al subsuelo", intensidad=1.0,
        creado_tick=mundo.tick, expira_tick=mundo.tick + 16, estilo="espiral",
    ))
    mundo.registrar(
        "subsuelo",
        f"🕳️ Se descubre una nueva {tipo} al mundo bajo tierra cerca de {ciu or 'las montañas'}{f' ({causa})' if causa else ''}.",
        importancia=72, dominio="ciencia", logica="logica",
        titular=f"Nuevo acceso al subsuelo en {ciu or 'la sierra'}",
        x=float(ix), y=float(iy),
    )
    return acc


def pulso_subsuelo(mundo: Any) -> None:
    """Expande gradualmente la exploración subterránea, extrae hallazgos y mueve criaturas cavernarias."""
    if mundo.tick % 6 != 0:
        return
    asegurar_subsuelo(mundo)
    w, h = cfg.MAP_W, cfg.MAP_H
    desc = mundo.subsuelo_descubierto
    grid = mundo.subsuelo

    # 1) Posibilidad de abrir un nuevo acceso (mineros, genios o casualidad geológica)
    if len(mundo.accesos_subsuelo) < 10 and (not mundo.accesos_subsuelo or mundo.rng.random() < 0.035):
        monts = [(x, y) for y in range(2, h - 2) for x in range(2, w - 2) if mundo.mapa[y][x] in (MONTANA, PIEDRA)]
        if monts:
            ax, ay = mundo.rng.choice(monts)
            abrir_acceso_subsuelo(mundo, ax, ay, tipo=mundo.rng.choice(["bocamina", "sima", "grieta"]), causa="expedición minera")

    # 2) Expansión de frontera descubierta
    frontera: list[tuple[int, int]] = []
    if mundo.accesos_subsuelo:
        for y in range(1, h - 1):
            row_d = desc[y]
            for x in range(1, w - 1):
                if row_d[x] == 0:
                    if desc[y - 1][x] or desc[y + 1][x] or desc[y][x - 1] or desc[y][x + 1]:
                        if grid[y][x] in TRANSITABLE_SUB or mundo.rng.random() < 0.35:
                            frontera.append((x, y))
    if frontera:
        mundo.rng.shuffle(frontera)
        n_rev = min(len(frontera), mundo.rng.randint(2, 5))
        hallazgos = 0
        for x, y in frontera[:n_rev]:
            desc[y][x] = 1
            tile = grid[y][x]
            if tile == SUB_MINERAL:
                mundo.recursos["mineral"] = round(mundo.recursos.get("mineral", 0.0) + 4.5, 1)
                hallazgos += 1
            elif tile == SUB_CRISTAL:
                mundo.recursos["cristal"] = round(mundo.recursos.get("cristal", 0.0) + 3.0, 1)
                hallazgos += 1
                ciu = mundo._ciudad_de_punto(x, y) if hasattr(mundo, "_ciudad_de_punto") else ""
                for l in mundo.lugares:
                    if l.get("ciudad") and l["nombre"] == ciu:
                        l["tecnologia"] = round(min(100.0, float(l.get("tecnologia", 30.0)) + 2.2), 1)
                if mundo.rng.random() < 0.28:
                    mundo.registrar(
                        "subsuelo_cristal",
                        f"💎 Mineros hallan una gruta de cristal resonante bajo {ciu or 'el continente'}.",
                        importancia=58, dominio="ciencia",
                        x=float(x), y=float(y),
                    )
            elif tile == SUB_RUINA:
                mundo.saber_civilizacion = round(float(getattr(mundo, "saber_civilizacion", 0.0)) + 18.0, 1)
                hallazgos += 1
                if mundo.rng.random() < 0.45:
                    mundo.registrar(
                        "subsuelo_ruina",
                        "🏛️ Una expedición descubre ruinas subterráneas anteriores a la civilización actual.",
                        importancia=74, dominio="historia", logica="extranha",
                        titular="Hallazgo de ruinas bajo tierra",
                        x=float(x), y=float(y),
                    )
            elif tile == SUB_HONGOS:
                mundo.comida = min(220.0, mundo.comida + 3.5)
                hallazgos += 1
            elif tile == SUB_MAGMA and mundo.rng.random() < 0.12:
                mundo.caos = min(1.0, round(float(getattr(mundo, "caos", 0.48)) + 0.015, 3))
        mundo.version_subsuelo += 1

        # Fundar puesto minero subterráneo si hay bastantes descubrimientos
        if len(mundo.asentamientos_sub) < 6 and porcentaje_subsuelo_descubierto(mundo) >= (len(mundo.asentamientos_sub) + 1) * 5.0:
            x0, y0 = frontera[0]
            if grid[y0][x0] in TRANSITABLE_SUB:
                mundo.asentamientos_sub.append({
                    "id": f"asub_{mundo.tick}_{x0}_{y0}",
                    "nombre": f"Puesto Hondo #{len(mundo.asentamientos_sub) + 1}",
                    "x": x0, "y": y0,
                    "fundado_anio": int(mundo.anio),
                })

    # 3) Movimiento de criaturas subterráneas
    for c in mundo.criaturas_sub:
        if math.hypot(c["tx"] - c["x"], c["ty"] - c["y"]) < 1.2:
            nx = max(1, min(w - 2, int(c["x"]) + mundo.rng.randint(-4, 4)))
            ny = max(1, min(h - 2, int(c["y"]) + mundo.rng.randint(-4, 4)))
            if grid[ny][nx] in TRANSITABLE_SUB:
                c["tx"], c["ty"] = float(nx), float(ny)
        dx, dy = c["tx"] - c["x"], c["ty"] - c["y"]
        d = math.hypot(dx, dy)
        if d > 0.05:
            paso = min(0.8, d)
            c["x"] = round(c["x"] + dx / d * paso, 2)
            c["y"] = round(c["y"] + dy / d * paso, 2)


def resumen_subsuelo(mundo: Any) -> dict[str, Any]:
    asegurar_subsuelo(mundo)
    desc = mundo.subsuelo_descubierto
    criaturas_vis = [
        c for c in mundo.criaturas_sub
        if 0 <= int(c["y"]) < len(desc) and 0 <= int(c["x"]) < len(desc[0]) and desc[int(c["y"])][int(c["x"])] == 1
    ]
    return {
        "porcentaje_descubierto": porcentaje_subsuelo_descubierto(mundo),
        "accesos": list(mundo.accesos_subsuelo[-12:]),
        "asentamientos": list(mundo.asentamientos_sub[-8:]),
        "criaturas_visibles": criaturas_vis[:18],
        "version_subsuelo": int(getattr(mundo, "version_subsuelo", 0)),
    }


def mapa_visible_para_cliente(mundo: Any) -> dict[str, Any]:
    """Devuelve el mapa del subsuelo con niebla de guerra codificado de forma compacta."""
    asegurar_subsuelo(mundo)
    grid = mundo.subsuelo
    desc = mundo.subsuelo_descubierto
    # Codificar en string plano: '.' = no descubierto (-1), '0'..'7' = tipo
    chars = []
    for y in range(len(grid)):
        gd, dd = grid[y], desc[y]
        for x in range(len(gd)):
            chars.append(str(gd[x]) if dd[x] else ".")
    res = resumen_subsuelo(mundo)
    return {
        "ancho": cfg.MAP_W,
        "alto": cfg.MAP_H,
        "tiles": "".join(chars),
        "porcentaje_descubierto": res["porcentaje_descubierto"],
        "accesos": res["accesos"],
        "asentamientos": res["asentamientos"],
        "criaturas_visibles": res["criaturas_visibles"],
        "version_subsuelo": res["version_subsuelo"],
    }
