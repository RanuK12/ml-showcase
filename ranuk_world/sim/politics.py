"""Política y estado local por ciudad — Mundo Ranuk v5.0."""
from __future__ import annotations

import math
from collections import Counter
from typing import Any


def enriquecer_ciudades(mundo: Any) -> None:
    """Calcula población local, facción dominante, nivel arquitectónico medio y
    estado vivo de cada ciudad (para el mapa y el reporte 'Qué pasa en cada lugar')."""
    ciudades = [l for l in mundo.lugares if l.get("ciudad") and not l.get("caida")]
    if not ciudades:
        return
    vivos = mundo.vivos
    arcos = getattr(mundo.event_engine, "arcos", []) or []
    visitantes = getattr(mundo, "visitantes", []) or []
    objetos = getattr(mundo, "objetos_mundo", []) or []

    # Pre-agrupar edificios y ciudadanos por ciudad
    ed_por_ciu: dict[str, list[Any]] = {}
    for e in mundo.edificios:
        if e.tipo != "ruina" and e.ciudad:
            ed_por_ciu.setdefault(e.ciudad, []).append(e)

    ag_por_ciu: dict[str, list[Any]] = {}
    for a in vivos:
        if a.ciudad:
            ag_por_ciu.setdefault(a.ciudad, []).append(a)

    for c in ciudades:
        nom = c["nombre"]
        cx, cy = float(c["x"]), float(c["y"])
        eds = ed_por_ciu.get(nom, [])
        ags = ag_por_ciu.get(nom, [])

        c["poblacion_local"] = len(ags)
        c["obras"] = len(eds) if eds else int(c.get("obras", 0))
        c["nivel_medio"] = round(sum(getattr(e, "nivel", 1) for e in eds) / len(eds), 1) if eds else 1.0

        if ags:
            fac_top = Counter(a.faccion for a in ags if a.faccion).most_common(1)
            fac_dom = fac_top[0][0] if fac_top else ""
        else:
            fac_dom = ""
        c["faccion_dominante"] = fac_dom

        # Detectar si hay guerra, visitante planar, arco o tensión
        en_guerra = False
        if fac_dom and fac_dom in mundo.facciones:
            en_guerra = any(t == "guerra" for t in mundo.facciones[fac_dom].tratados.values())

        tiene_visitante = any(math.hypot(float(v["x"]) - cx, float(v["y"]) - cy) <= 7.0 for v in visitantes)
        arcos_aqui = [a.titulo for a in arcos if math.hypot(float(a.x) - cx, float(a.y) - cy) <= 7.0]
        obj_aqui = [o["nombre"] for o in objetos if math.hypot(float(o["x"]) - cx, float(o["y"]) - cy) <= 7.0]

        if tiene_visitante:
            estado = "visitada"
        elif arcos_aqui:
            estado = "bajo_anomalia"
        elif en_guerra:
            estado = "en_guerra"
        elif float(c.get("estabilidad", 70)) >= 70 and c["obras"] >= 18:
            estado = "prospera"
        else:
            estado = "en_tension"

        c["estado_ciudad"] = estado
        c["arcos_locales"] = arcos_aqui[:2]
        c["objetos_locales"] = obj_aqui[:2]

        # v7.0: clan dominante, reconstrucción activa, tecnología y balanza comercial
        if ags:
            cl_top = Counter(getattr(a, "clan", "") for a in ags if getattr(a, "clan", "")).most_common(1)
            c["clan_dominante"] = cl_top[0][0] if cl_top else ""
        else:
            c["clan_dominante"] = ""
        zonas_rec = getattr(mundo, "zonas_reconstruccion", []) or []
        c["en_reconstruccion"] = any(
            z.get("ciudad") == nom and z.get("estado") in ("en_escombros", "reconstruyendo") for z in zonas_rec
        )
        c.setdefault("tecnologia", 28.0)
        c.setdefault("nivel_tec", "Artesanal")
        c.setdefault("balanza_comercial", 0.0)
        c.setdefault("minerales_locales", [])
