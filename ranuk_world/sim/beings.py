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
    if vivas:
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

    # Especiación y rotación eterna: el ecosistema sigue creando especies nuevas siempre
    if mundo.tick % 120 == 0 and mundo.rng.random() < 0.55:
        prefijos = ["fénix", "ciervo", "garza", "dragón", "zorro", "manta", "búho", "grifo"]
        epitetos = ["del alba", "de ámbar", "errante", "de cristal", "de bruma", "solar", "austral", "de éter"]
        base_nom = mundo.rng.choice(prefijos)
        esp_nom = f"{base_nom} {mundo.rng.choice(epitetos)}"
        voladora = base_nom in ("fénix", "garza", "dragón", "búho", "grifo")
        acuatica = base_nom == "manta"
        if esp_nom not in mundo.especies:
            mundo.especies[esp_nom] = {
                "conducta": "voladora" if voladora else ("acuatica" if acuatica else "manada"),
                "efecto": {"sobre": mundo.rng.choice(["felicidad", "conocimiento", "comida", "fe", "energia"]), "signo": 1, "fuerza": 1, "alcance": "zona"},
                "acuatica": acuatica,
                "voladora": voladora,
                "descripcion": "Especie emergente nacida de la evolución del ecosistema.",
                "radio": mundo.rng.randint(3, 6),
                "tono": mundo.rng.randint(0, 359),
            }
        # Respetar techo blando de 155 criaturas retirando los ejemplares más viejos no-míticos
        if len(vivas) >= 152:
            retirables = sorted([c for c in vivas if getattr(c, "mutacion", "") != "mitica"], key=lambda c: -c.edad)
            for old in retirables[:3]:
                old.vivo = False
        puntos = []
        for _ in range(mundo.rng.randint(2, 3)):
            if voladora:
                px, py = float(mundo.rng.randrange(2, cfg.MAP_W - 2)), float(mundo.rng.randrange(2, cfg.MAP_H - 2))
            else:
                ix, iy = mundo._casilla_de(agua=acuatica)
                px, py = float(ix), float(iy)
            mundo.criaturas.append(Criatura(mundo.next_criatura, esp_nom, px, py, px, py, edad=0))
            mundo.next_criatura += 1
            puntos.append([round(px, 1), round(py, 1)])
        mundo.cambios.append({"tick": mundo.tick, "tipo": "criatura", "especie": esp_nom, "puntos": puntos})
        mundo.registrar(
            "fauna_nueva",
            f"Una nueva especie emerge en el continente: «{esp_nom}» ({len(puntos)} ejemplares avistados).",
            importancia=64, dominio="ecologia", logica="logica",
            titular=f"Nueva especie: {esp_nom}",
            x=puntos[0][0], y=puntos[0][1],
        )
