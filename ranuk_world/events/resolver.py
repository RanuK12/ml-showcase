"""Resolutor mecánico de eventos de Mundo Ranuk v4.

Traduce los efectos de cualquier evento (semilla, combinatorio, mutado, inventado
o capítulo de arco) en cambios concretos sobre economía, agentes, ciudades,
diplomacia, reliquias, terreno y vectores visuales del mapa.
"""
from __future__ import annotations

from typing import Any

from .. import config as cfg, creador_procedural
from ..models import Reliquia, VectorVisual


_RELIQUIA_PREFIJOS = [
    "Astrolabio", "Brújula", "Diapasón", "Grimorio", "Espejo", "Lámpara",
    "Reloj", "Cáliz", "Semilla", "Lente", "Corona", "Flauta", "Monolito",
    "Tetera", "Llave", "Balanza", "Prisma", "Tambor",
]
_RELIQUIA_SUFIJOS = [
    "del Eco Breve", "de Ranukita", "del Horizonte Invertido", "de las Dos Lunas",
    "de Ámbar Vivo", "del Trueno Manso", "de Emilio", "de la Memoria",
    "del Norte Imposible", "de los Mil Caminos", "del Alba Blanca",
    "de la Marea Quieta", "del Viento Turquesa",
]


def crear_reliquia_procedural(mundo: Any, ciudad: dict[str, Any] | None, origen: str) -> Reliquia:
    rng = mundo.rng
    nombre = f"{rng.choice(_RELIQUIA_PREFIJOS)} {rng.choice(_RELIQUIA_SUFIJOS)}"
    tipo = rng.choice(["artefacto", "grimorio", "instrumento", "paradoja", "talisman", "semilla"])
    sobre = rng.choice(["conocimiento", "fe", "felicidad", "comida", "oro", "salud", "cristal"])
    rareza = rng.choices(["rara", "mitica", "absurda", "cosmica"], weights=[0.42, 0.28, 0.18, 0.12], k=1)[0]
    colores = {"rara": "#64c8f0", "mitica": "#e8b856", "absurda": "#ff7eb6", "cosmica": "#9b7dff"}
    cx = float(ciudad["x"]) if ciudad else float(cfg.MAP_W // 2)
    cy = float(ciudad["y"]) if ciudad else float(cfg.MAP_H // 2)
    ubic = ciudad["nombre"] if ciudad else "la aldea"
    rel = Reliquia(
        id=f"rel_{mundo.tick}_{rng.randrange(1000, 9999)}",
        nombre=nombre,
        tipo=tipo,
        efecto_sobre=sobre,
        signo=1,
        fuerza=rng.randint(1, 3),
        origen=origen[:80],
        ubicacion=ubic,
        x=cx,
        y=cy,
        creada_anio=mundo.anio,
        rareza=rareza,
        color=colores[rareza],
    )
    mundo.reliquias.append(rel)
    if len(mundo.reliquias) > 36:
        mundo.reliquias = mundo.reliquias[-36:]
    return rel


def aplicar_evento_al_mundo(
    mundo: Any,
    ev: dict[str, Any],
    ciudad: dict[str, Any] | None,
    faccion: str,
    otra_faccion: str,
    agente: Any | None,
) -> dict[str, Any]:
    """Ejecuta efectos mecánicos y emite un VectorVisual visible en el mapa."""
    vivos = mundo.vivos
    cx = float(ev.get("x", ciudad["x"] if ciudad else (agente.x if agente else cfg.MAP_W / 2)))
    cy = float(ev.get("y", ciudad["y"] if ciudad else (agente.y if agente else cfg.MAP_H / 2)))
    x2, y2 = cx, cy

    # Buscar segunda ciudad para vectores de arco/rayo (diplomacia, comercio, guerra)
    otras_ciudades = [
        l for l in mundo.lugares
        if l.get("ciudad") and not l.get("caida") and (not ciudad or l["nombre"] != ciudad["nombre"])
    ]
    ciudad2 = mundo.rng.choice(otras_ciudades) if otras_ciudades else None
    if ciudad2 and ev.get("vector_tipo") in ("arco", "rayo"):
        x2, y2 = float(ciudad2["x"]), float(ciudad2["y"])

    resumen_efectos: list[str] = []

    for ef in ev.get("efectos", []):
        sobre = str(ef.get("sobre", "")).lower()
        signo = int(ef.get("signo", 1))
        fuerza = max(1, min(3, int(ef.get("fuerza", 1))))
        delta = signo * fuerza

        if sobre in ("comida", "madera", "piedra", "metal", "cristal", "oro"):
            escala = 14.0 if sobre == "comida" else 10.0
            cambio = delta * escala
            if sobre == "comida":
                mundo.comida = max(0.0, min(600.0, mundo.comida + cambio))
            mundo.recursos[sobre] = max(0.0, round(mundo.recursos.get(sobre, 0.0) + cambio, 1))
            if ciudad and "almacen" in ciudad:
                ciudad["almacen"][sobre] = max(0.0, round(ciudad["almacen"].get(sobre, 0.0) + cambio * 0.5, 1))
            resumen_efectos.append(f"{sobre} {cambio:+.0f}")

        elif sobre == "felicidad":
            for a in vivos:
                a.felicidad = max(0.0, min(100.0, a.felicidad + delta * 3.8))
            resumen_efectos.append(f"ánimo {delta * 4:+d}")

        elif sobre == "fe":
            for a in vivos:
                a.fe = max(0.0, min(100.0, a.fe + delta * 4.2))
            resumen_efectos.append(f"fe {delta * 4:+d}")

        elif sobre == "energia":
            for a in vivos:
                a.energia = max(5.0, min(100.0, a.energia + delta * 5.0))

        elif sobre == "salud":
            for a in vivos:
                a.salud = max(10.0, min(100.0, a.salud + delta * 5.0))
            resumen_efectos.append(f"salud {delta * 5:+d}")

        elif sobre == "conocimiento":
            salto = delta * max(6.0, len(vivos) * 0.45)
            if vivos:
                por_u = salto / len(vivos)
                for a in vivos:
                    a.conocimiento = max(0.0, a.conocimiento + por_u)
            resumen_efectos.append(f"saber {salto:+.0f}")

        elif sobre == "cultura":
            mundo.cultura = max(0.0, round(mundo.cultura + delta * 8.0, 1))
            if ciudad:
                ciudad["cultura"] = max(0.0, round(ciudad.get("cultura", 10.0) + delta * 5.0, 1))
            resumen_efectos.append(f"cultura {delta * 8:+d}")

        elif sobre == "estabilidad":
            mundo.estabilidad = max(0.0, min(100.0, round(mundo.estabilidad + delta * 4.5, 1)))
            if ciudad:
                ciudad["estabilidad"] = max(0.0, min(100.0, round(ciudad.get("estabilidad", 70.0) + delta * 6.0, 1)))

        elif sobre == "caos":
            mundo.caos = max(0.08, min(0.98, round(mundo.caos + delta * 0.045, 3)))

        elif sobre == "fecundidad":
            mundo.fecundidad = max(0.3, min(2.8, round(mundo.fecundidad + delta * 0.08, 2)))

        elif sobre == "mortalidad" and signo > 0 and len(vivos) > 8:
            bajas = min(max(1, fuerza), len(vivos) // 10)
            for vict in mundo.rng.sample(vivos, bajas):
                vict.vivo = False
                mundo.muertes += 1
                mundo._morir(vict)
            resumen_efectos.append(f"-{bajas} vidas")

        elif sobre == "reliquia":
            rel = crear_reliquia_procedural(mundo, ciudad, ev.get("nombre", "suceso"))
            if agente and not agente.reliquia:
                agente.reliquia = rel.nombre
            resumen_efectos.append(f"reliquia «{rel.nombre}»")

        elif sobre == "criatura":
            spec = creador_procedural.generar_especie_random(mundo.rng)
            mundo.acc_crear_criatura(**spec)
            resumen_efectos.append(f"especie {spec['nombre']}")

        elif sobre == "diplomacia" and faccion and otra_faccion and faccion != otra_faccion:
            mundo.ajustar_diplomacia(faccion, otra_faccion, delta * 12)
            resumen_efectos.append(f"diplomacia {delta * 12:+d}")

        elif sobre == "alianza" and faccion and otra_faccion and faccion != otra_faccion:
            mundo.ajustar_diplomacia(faccion, otra_faccion, 28, tratado="alianza")
            resumen_efectos.append("alianza")

        elif sobre == "guerra" and faccion and otra_faccion and faccion != otra_faccion:
            mundo.ajustar_diplomacia(faccion, otra_faccion, -35, tratado="guerra")
            mundo.guerras += 1
            if len(vivos) > 10:
                mundo._batalla(f"guerra entre {faccion} y {otra_faccion}")
            resumen_efectos.append("guerra")

        elif sobre == "nueva_faccion":
            mundo.fundar_faccion_emergente(agente)
            resumen_efectos.append("nueva facción")

        elif sobre == "terreno_isla":
            # Levanta un pequeño islote costero en el mapa
            for _ in range(40):
                rx = mundo.rng.randrange(4, cfg.MAP_W - 4)
                ry = mundo.rng.randrange(4, cfg.MAP_H - 4)
                if mundo.mapa[ry][rx] == 0:  # AGUA
                    mundo._terraformar(rx, ry, 2, 1)  # ARENA
                    cx, cy = float(rx), float(ry)
                    break

        elif sobre == "clima_niebla":
            mundo.clima = "niebla"
            mundo.clima_hasta = mundo.tick + mundo.rng.randint(5, 11)
        elif sobre == "clima_helada":
            mundo.clima = "helada"
            mundo.clima_hasta = mundo.tick + mundo.rng.randint(4, 9)

    # Memoria personal del protagonista
    if agente and agente.vivo:
        agente.recordar(f"Año {mundo.anio}: {ev.get('titular', ev.get('nombre', 'suceso'))}")
        agente.pensamiento = ev.get("nombre", "")[:34]
        if ev.get("logica") == "absurda":
            agente.excentricidad = min(100.0, agente.excentricidad + 8.0)

    # Emitir VectorVisual vivo sobre el mapa
    vv = VectorVisual(
        id=f"vec_{mundo.tick}_{mundo.rng.randrange(1000, 9999)}",
        tipo=ev.get("dominio", "onda"),
        x1=round(cx, 2),
        y1=round(cy, 2),
        x2=round(x2, 2),
        y2=round(y2, 2),
        color=ev.get("color", "#e8b856"),
        etiqueta=ev.get("nombre", "")[:32],
        intensidad=round(min(1.5, 0.6 + ev.get("importancia", 60) / 100.0), 2),
        creado_tick=mundo.tick,
        expira_tick=mundo.tick + mundo.rng.randint(10, 22),
        estilo=ev.get("vector_tipo", "onda"),
    )
    mundo.vectores.append(vv)
    if len(mundo.vectores) > 45:
        mundo.vectores = mundo.vectores[-45:]

    return {
        "x": round(cx, 2),
        "y": round(cy, 2),
        "resumen_efectos": resumen_efectos,
        "vector_id": vv.id,
    }
