"""Ecología estacional y modulación de clima — Mundo Ranuk v5.0."""
from __future__ import annotations

from typing import Any

from .. import config as cfg

ESTACIONES: tuple[str, ...] = ("primavera", "verano", "otono", "invierno")

INFO_ESTACION: dict[str, dict[str, Any]] = {
    "primavera": {
        "nombre": "Primavera",
        "icono": "🌸",
        "comida_mult": 1.18,
        "climas_extra": {"lluvia": 8, "despejado": 6, "aurora": 2, "niebla": 3},
        "color_tinte": "#76e088",
    },
    "verano": {
        "nombre": "Verano",
        "icono": "☀️",
        "comida_mult": 1.12,
        "climas_extra": {"despejado": 10, "calor": 10, "tormenta": 4},
        "color_tinte": "#f5d76e",
    },
    "otono": {
        "nombre": "Otoño",
        "icono": "🍂",
        "comida_mult": 0.96,
        "climas_extra": {"viento": 12, "nublado": 8, "niebla": 5, "lluvia": 4},
        "color_tinte": "#e8984c",
    },
    "invierno": {
        "nombre": "Invierno",
        "icono": "❄️",
        "comida_mult": 0.72,
        "climas_extra": {"helada": 14, "niebla": 6, "viento": 5, "tormenta": 3},
        "color_tinte": "#a8d8ff",
    },
}


def estacion_actual(tick: int) -> str:
    """Devuelve la estación vigente (6 ticks/estación para DAYS_PER_YEAR=24)."""
    por_estacion = max(1, cfg.DAYS_PER_YEAR // 4)
    idx = (int(tick) // por_estacion) % 4
    return ESTACIONES[idx]


def modificadores_estacion(estacion: str) -> dict[str, Any]:
    return dict(INFO_ESTACION.get(estacion, INFO_ESTACION["primavera"]))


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
