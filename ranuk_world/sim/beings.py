"""Ecosistema de seres: manadas, migración estacional y bestias míticas — v5.0."""
from __future__ import annotations

import math
from typing import Any

from .. import config as cfg
from ..models import Criatura
from .ecology import estacion_actual


def pulso_ecosistema_seres(mundo: Any) -> None:
    """Cohesión de manadas, migración estacional de aves y bestia mítica rara."""
    if mundo.tick % 8 != 0:
        return
    vivas = [c for c in mundo.criaturas if c.vivo]
    if not vivas:
        return

    est = estacion_actual(mundo.tick)
    por_especie: dict[str, list[Criatura]] = {}
    for c in vivas:
        por_especie.setdefault(c.especie, []).append(c)

    for esp, grupo in por_especie.items():
        spec = mundo.especies.get(esp) or {}
        if spec.get("voladora"):
            # Migración estacional: hacia el sur en invierno, norte en primavera/verano
            if est == "invierno":
                for c in grupo:
                    if c.ty < cfg.MAP_H * 0.55:
                        c.ty = float(mundo.rng.uniform(cfg.MAP_H * 0.62, cfg.MAP_H - 3))
            elif est in ("primavera", "verano"):
                for c in grupo:
                    if c.ty > cfg.MAP_H * 0.55:
                        c.ty = float(mundo.rng.uniform(3, cfg.MAP_H * 0.48))
        elif len(grupo) >= 2 and spec.get("conducta") in ("manada", "rebano"):
            # Cohesión suave hacia el centroide local de la manada
            cx = sum(c.x for c in grupo) / len(grupo)
            cy = sum(c.y for c in grupo) / len(grupo)
            for c in grupo:
                if math.hypot(c.x - cx, c.y - cy) > 5.0:
                    c.tx = max(1.0, min(cfg.MAP_W - 2.0, cx + mundo.rng.uniform(-2.2, 2.2)))
                    c.ty = max(1.0, min(cfg.MAP_H - 2.0, cy + mundo.rng.uniform(-2.2, 2.2)))

    # Bestia mítica rara (máx 1 viva a la vez)
    ya_hay = any(getattr(c, "mutacion", "") == "mitica" for c in vivas)
    if not ya_hay and mundo.tick % 240 == 0 and mundo.rng.random() < 0.25:
        elegida = mundo.rng.choice(vivas)
        elegida.mutacion = "mitica"
        elegida.edad = 0
        mundo.registrar(
            "bestia_mitica",
            f"Un ejemplar mítico de «{elegida.especie}» despierta con aura dorada y custodia los valles.",
            importancia=80, dominio="mito", logica="cosmica",
            titular=f"Despierta bestia mítica: {elegida.especie}",
            x=float(elegida.x), y=float(elegida.y),
        )
