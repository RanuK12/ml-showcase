"""Generación geográfica orgánica para Mundo Ranuk v4.

Produce:
- `mapa`: matriz 64x40 de enteros 0..5 (compatible con v3 y motor 3D).
- `elevacion`: alturas suaves 0.0..1.0 (para curvas de nivel topográficas vectoriales).
- `humedad`: mapa de humedad 0.0..1.0 (para biomas y fertilidad real).
- `biomas`: bioma detallado por casilla (oceano, costa, playa, pradera, bosque,
  selva, pantano, estepa, colina, montana, volcan, tundra).
- `rios`: polilíneas vectoriales desde nacientes montañosas hasta el mar.
"""
from __future__ import annotations

import math
import random
from typing import Any

from . import config as cfg

AGUA, ARENA, PASTO, BOSQUE, PIEDRA, MONTANA = range(6)
TRANSITABLE = {ARENA, PASTO, BOSQUE, PIEDRA}


def _ruido_2d(rng: random.Random, w: int, h: int, escala: float) -> list[list[float]]:
    gw = int(w / escala) + 3
    gh = int(h / escala) + 3
    grid = [[rng.random() for _ in range(gw)] for _ in range(gh)]
    out: list[list[float]] = []
    for y in range(h):
        fila: list[float] = []
        gy = y / escala
        y0 = int(gy)
        fy = gy - y0
        fy = fy * fy * (3.0 - 2.0 * fy)
        for x in range(w):
            gx = x / escala
            x0 = int(gx)
            fx = gx - x0
            fx = fx * fx * (3.0 - 2.0 * fx)
            a = grid[y0][x0] * (1.0 - fx) + grid[y0][x0 + 1] * fx
            b = grid[y0 + 1][x0] * (1.0 - fx) + grid[y0 + 1][x0 + 1] * fx
            fila.append(a * (1.0 - fy) + b * fy)
        out.append(fila)
    return out


def _trazar_rios(
    elevacion: list[list[float]],
    mapa: list[list[int]],
    rng: random.Random,
    cantidad: int = 4,
) -> list[list[list[float]]]:
    """Talla ríos serpenteantes cuesta abajo desde colinas/montañas hasta el mar."""
    w, h = cfg.MAP_W, cfg.MAP_H
    nacientes = [
        (x, y)
        for y in range(3, h - 3)
        for x in range(3, w - 3)
        if elevacion[y][x] >= 0.62 and mapa[y][x] in (PIEDRA, MONTANA, BOSQUE)
    ]
    if not nacientes:
        return []
    rng.shuffle(nacientes)
    rios: list[list[list[float]]] = []
    usados: set[tuple[int, int]] = set()

    for sx, sy in nacientes:
        if len(rios) >= cantidad:
            break
        if any((sx - ux) ** 2 + (sy - uy) ** 2 < 64 for ux, uy in usados):
            continue
        cx, cy = sx, sy
        camino: list[list[float]] = [[cx + 0.5, cy + 0.5]]
        visitados = {(cx, cy)}
        llego_mar = False
        for _ in range(90):
            mejor = None
            mejor_h = elevacion[cy][cx] + 0.03
            vecinos = [
                (cx + dx, cy + dy)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1))
                if 0 <= cx + dx < w and 0 <= cy + dy < h and (cx + dx, cy + dy) not in visitados
            ]
            rng.shuffle(vecinos)
            for nx, ny in vecinos:
                if mapa[ny][nx] == AGUA:
                    camino.append([nx + 0.5, ny + 0.5])
                    llego_mar = True
                    mejor = None
                    break
                eh = elevacion[ny][nx]
                if eh < mejor_h:
                    mejor_h = eh
                    mejor = (nx, ny)
            if llego_mar or mejor is None:
                break
            cx, cy = mejor
            visitados.add((cx, cy))
            camino.append([round(cx + 0.5 + rng.uniform(-0.15, 0.15), 2),
                           round(cy + 0.5 + rng.uniform(-0.15, 0.15), 2)])
        if len(camino) >= 6 and llego_mar:
            rios.append(camino)
            usados.add((sx, sy))
    return rios


def generar_geografia(semilla: int) -> dict[str, Any]:
    """Genera un archipiélago/continente rico en biomas, alturas y ríos."""
    rng = random.Random(semilla)
    w, h = cfg.MAP_W, cfg.MAP_H

    # Tres octavas para costas orgánicas y cordilleras
    n1 = _ruido_2d(rng, w, h, 11.0)
    n2 = _ruido_2d(rng, w, h, 5.2)
    n3 = _ruido_2d(rng, w, h, 2.6)
    hum1 = _ruido_2d(rng, w, h, 9.0)
    hum2 = _ruido_2d(rng, w, h, 3.8)

    # Forma del mundo aleatoria: continente único, archipiélago doble o medialuna
    arquetipo = rng.choice(("continente", "archipielago", "doble_isla", "atolon"))
    cx1, cy1 = w * rng.uniform(0.32, 0.45), h * rng.uniform(0.38, 0.62)
    cx2, cy2 = w * rng.uniform(0.58, 0.72), h * rng.uniform(0.35, 0.65)

    elevacion: list[list[float]] = []
    humedad: list[list[float]] = []
    mapa: list[list[int]] = []
    biomas: list[list[str]] = []
    fertilidad: list[list[float]] = []

    for y in range(h):
        f_elev: list[float] = []
        f_hum: list[float] = []
        f_mapa: list[int] = []
        f_bio: list[str] = []
        f_fert: list[float] = []
        lat = abs((y / max(1, h - 1)) * 2.0 - 1.0)  # 0 ecuador .. 1 polos
        for x in range(w):
            base = 0.56 * n1[y][x] + 0.30 * n2[y][x] + 0.14 * n3[y][x]
            bx = min(x, w - 1 - x) / (w * 0.24)
            by = min(y, h - 1 - y) / (h * 0.24)
            borde = min(1.0, bx) * min(1.0, by)

            if arquetipo == "doble_isla":
                d1 = math.hypot((x - cx1) / (w * 0.36), (y - cy1) / (h * 0.42))
                d2 = math.hypot((x - cx2) / (w * 0.34), (y - cy2) / (h * 0.42))
                forma = max(0.0, 1.0 - min(d1, d2) * 0.85)
                el = base * 0.55 + forma * 0.52
            elif arquetipo == "archipielago":
                el = base * (0.35 + 0.75 * borde)
            elif arquetipo == "atolon":
                dc = math.hypot((x - w * 0.5) / (w * 0.42), (y - h * 0.5) / (h * 0.44))
                anillo = math.exp(-((dc - 0.52) ** 2) / 0.11) * 0.48
                el = (base * 0.58 + anillo) * (0.35 + 0.65 * borde)
            else:
                dc = math.hypot((x - w * 0.5) / (w * 0.54), (y - h * 0.5) / (h * 0.54))
                el = (base * 0.72 + max(0.0, 1.0 - dc * 0.92) * 0.42) * (0.45 + 0.55 * borde)

            # Garantizar borde oceánico orgánico alrededor de los márgenes exteriores
            if x < 2 or x >= w - 2 or y < 2 or y >= h - 2:
                el *= 0.35

            el = max(0.0, min(1.0, el))
            hm = max(0.0, min(1.0, 0.65 * hum1[y][x] + 0.35 * hum2[y][x]))

            if el < 0.26:
                t = AGUA
                bio = "oceano" if el < 0.17 else "costa"
                fert = 0.4
            elif el < 0.32:
                t = ARENA
                bio = "playa" if hm > 0.32 else "duna"
                fert = 0.55
            elif el < 0.58:
                if hm > 0.68 and el < 0.40:
                    t = PASTO
                    bio = "pantano"
                    fert = 1.35
                elif hm > 0.52:
                    t = BOSQUE
                    bio = "selva" if (lat < 0.35 and hm > 0.68) else "bosque"
                    fert = 1.25
                elif hm < 0.27:
                    t = ARENA
                    bio = "estepa"
                    fert = 0.70
                else:
                    t = PASTO
                    bio = "tundra" if lat > 0.82 else "pradera"
                    fert = 1.15
            elif el < 0.72:
                if hm > 0.58:
                    t = BOSQUE
                    bio = "bosque_alto"
                    fert = 1.0
                else:
                    t = PIEDRA
                    bio = "colina"
                    fert = 0.65
            else:
                t = MONTANA
                bio = "volcan" if (el > 0.86 and rng.random() < 0.28) else "montana"
                fert = 0.25

            f_elev.append(round(el, 3))
            f_hum.append(round(hm, 3))
            f_mapa.append(t)
            f_bio.append(bio)
            f_fert.append(round(fert, 2))
        elevacion.append(f_elev)
        humedad.append(f_hum)
        mapa.append(f_mapa)
        biomas.append(f_bio)
        fertilidad.append(f_fert)

    rios = _trazar_rios(elevacion, mapa, rng, cantidad=rng.randint(3, 5))
    # Los ríos fertilizan sus riberas
    for rio in rios:
        for rx, ry in rio:
            ix, iy = int(rx), int(ry)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    nx, ny = ix + dx, iy + dy
                    if 0 <= nx < w and 0 <= ny < h and mapa[ny][nx] in TRANSITABLE:
                        fertilidad[ny][nx] = min(2.0, round(fertilidad[ny][nx] + 0.35, 2))

    return {
        "arquetipo": arquetipo,
        "mapa": mapa,
        "elevacion": elevacion,
        "humedad": humedad,
        "biomas": biomas,
        "fertilidad": fertilidad,
        "rios": rios,
    }
