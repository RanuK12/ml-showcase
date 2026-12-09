"""La memoria larga del mundo: quien mando, que ciudades importaron, quien fue
alguien, y que quedo escrito de cada civilizacion que cayo.

El noticiero cuenta el dia a dia. Esto guarda lo que se recuerda cien años despues.
"""
from __future__ import annotations

import random
from typing import Any

# Lo que puede tocarle a alguien nacido con estrella. Cada uno cambia el mundo
# de una manera distinta cuando llega a la edad de obrar.
LEYENDAS = {
    "profeta": {
        "titulo": "el Profeta", "icono": "🔮",
        "gesta": "encendio la fe de todo un pueblo",
    },
    "genio": {
        "titulo": "el Lucido", "icono": "💡",
        "gesta": "vio de golpe lo que nadie habia visto",
    },
    "tirano": {
        "titulo": "el Implacable", "icono": "⚔️",
        "gesta": "puso a la aldea bajo su puño",
    },
    "arquitecto": {
        "titulo": "el Constructor", "icono": "🏛",
        "gesta": "levanto en un año lo que otros en veinte",
    },
    "sanador": {
        "titulo": "el que Cura", "icono": "🌿",
        "gesta": "aprendio a detener la peste",
    },
    "explorador": {
        "titulo": "el que Camina Lejos", "icono": "🧭",
        "gesta": "puso nombre a lo que nadie habia pisado",
    },
    "hereje": {
        "titulo": "el que Dudo", "icono": "🕯",
        "gesta": "se atrevio a preguntar quien es Ranukita",
    },
}

# Uno cada tantos nacimientos. Con ~550 nacimientos por civilizacion de 250 años
# esto da dos o tres figuras por civilizacion: raras, no imposibles.
RAREZA = 190


def sortear_leyenda(rng: random.Random) -> str | None:
    if rng.randrange(RAREZA):
        return None
    return rng.choice(list(LEYENDAS))


def peso_de_ciudad(ciudad: dict[str, Any]) -> int:
    return ciudad.get("pico_obras", 0) + 4 * ciudad.get("crecida", 0)


def ciudades_importantes(lugares: list[dict[str, Any]], top: int = 5) -> list[dict]:
    ciudades = [l for l in lugares if l.get("ciudad")]
    return sorted(ciudades, key=peso_de_ciudad, reverse=True)[:top]


def resumen_civilizacion(c: dict[str, Any]) -> str:
    """Una civilizacion caida, contada en pocas lineas."""
    lineas = [
        f"<b>Civilizacion {c['numero']}ª</b> · {c['anios']} años · "
        f"llego a la {c['era']}",
        f"Pico de {c['pico_poblacion']} habitantes y {c['pico_obras']} obras.",
    ]
    if c.get("lideres"):
        ultimo = c["lideres"][-1]
        lineas.append(f"La condujo por ultima vez {ultimo['nombre']} "
                      f"({ultimo['anios']} años de mando).")
    if c.get("ciudades"):
        lineas.append("Sus ciudades: " + ", ".join(x["nombre"] for x in c["ciudades"][:4]) + ".")
    if c.get("leyendas"):
        nombres = ", ".join(f"{l['nombre']} {l['titulo']}" for l in c["leyendas"][:3])
        lineas.append(f"Se recuerda a {nombres}.")
    if c.get("saberes"):
        lineas.append(f"Dejo {len(c['saberes'])} saberes, entre ellos "
                      + ", ".join(c["saberes"][-3:]) + ".")
    lineas.append(f"Cayo por {c['causa']}.")
    return "\n".join(lineas)
