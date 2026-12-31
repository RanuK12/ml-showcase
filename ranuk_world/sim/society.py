"""Interacciones sociales cara a cara entre ciudadanos — Mundo Ranuk v5.0."""
from __future__ import annotations

import math
from typing import Any

ICONOS_INTERACCION = {
    "charla": "💬",
    "trueque": "🪙",
    "romance": "❤️",
    "disputa": "⚔️",
    "asombro": "✨",
}


def _registrar_vinculo(a: Any, b: Any, tipo: str, delta: int) -> None:
    for p, q in ((a, b), (b, a)):
        k = str(q.id)
        prev = p.relaciones.get(k)
        peso = max(-100, min(100, int((prev or {}).get("peso", 0)) + delta))
        p.relaciones[k] = {"tipo": tipo, "peso": peso, "nombre": q.nombre}
        if len(p.relaciones) > 12:
            # Mantener los vínculos más fuertes por magnitud
            ordenados = sorted(p.relaciones.items(), key=lambda kv: -abs(kv[1].get("peso", 0)))
            p.relaciones = dict(ordenados[:12])


def _emitir_interaccion(
    mundo: Any,
    tipo: str,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    a1: str,
    a2: str,
    texto: str,
) -> None:
    if not hasattr(mundo, "interacciones") or mundo.interacciones is None:
        mundo.interacciones = []
    mundo.interacciones.append({
        "id": f"int_{mundo.tick}_{len(mundo.interacciones)}",
        "tipo": tipo,
        "icono": ICONOS_INTERACCION.get(tipo, "💬"),
        "x1": round(float(x1), 2),
        "y1": round(float(y1), 2),
        "x2": round(float(x2), 2),
        "y2": round(float(y2), 2),
        "a1": a1,
        "a2": a2,
        "texto": texto[:140],
        "tick": mundo.tick,
        "expira_tick": mundo.tick + 12,
    })
    if len(mundo.interacciones) > 18:
        mundo.interacciones = mundo.interacciones[-18:]


def pulso_interacciones(mundo: Any) -> None:
    """Cada 2 ticks, ciudadanos cercanos interactúan cara a cara (charla, trueque,
    romance, disputa) o sienten asombro ante visitantes planares u objetos místicos."""
    if hasattr(mundo, "interacciones") and mundo.interacciones:
        mundo.interacciones = [i for i in mundo.interacciones if mundo.tick < i.get("expira_tick", 0)]
    if mundo.tick % 2 != 0:
        return
    vivos = mundo.vivos
    if len(vivos) < 2:
        return

    # 1) Asombro ante Visitantes Planares u objetos místicos
    focos_misticos: list[tuple[float, float, str, str]] = []
    for v in getattr(mundo, "visitantes", []) or []:
        focos_misticos.append((float(v["x"]), float(v["y"]), v.get("nombre", "el visitante"), "visitante"))
    for o in getattr(mundo, "objetos_mundo", []) or []:
        if o.get("tipo") in ("obelisco_runico", "crater_explorable"):
            focos_misticos.append((float(o["x"]), float(o["y"]), o.get("nombre", o["tipo"]), "objeto"))

    if focos_misticos:
        muestra_asombro = mundo.rng.sample(vivos, min(14, len(vivos)))
        emitidos_asombro = 0
        for a in muestra_asombro:
            if emitidos_asombro >= 2:
                break
            for fx, fy, fnom, fkind in focos_misticos:
                if math.hypot(a.x - fx, a.y - fy) <= 5.0:
                    a.curiosidad = min(100.0, a.curiosidad + 2.5)
                    a.fe = min(100.0, a.fe + 1.8)
                    a.conocimiento = round(a.conocimiento + 1.5, 1)
                    if mundo.rng.random() < 0.28:
                        a.recordar(f"Observó con asombro a {fnom} en el año {mundo.anio}.")
                    _emitir_interaccion(
                        mundo, "asombro", a.x, a.y, fx, fy,
                        a.nombre, fnom, f"{a.nombre} contempla con asombro a {fnom}.",
                    )
                    emitidos_asombro += 1
                    break

    # 2) Interacciones entre pares de ciudadanos cercanos (máx 6 pares por pulso)
    muestra = mundo.rng.sample(vivos, min(36, len(vivos)))
    usados: set[int] = set()
    pares = 0
    for i in range(len(muestra)):
        if pares >= 6:
            break
        a = muestra[i]
        if a.id in usados:
            continue
        for j in range(i + 1, len(muestra)):
            b = muestra[j]
            if b.id in usados:
                continue
            if math.hypot(a.x - b.x, a.y - b.y) > 3.2:
                continue
            usados.add(a.id)
            usados.add(b.id)
            pares += 1

            # Evaluar relación entre facciones
            rel_fac = 0
            if a.faccion != b.faccion and a.faccion in mundo.facciones:
                rel_fac = int(mundo.facciones[a.faccion].relaciones.get(b.faccion, 0))

            if rel_fac < -25 and mundo.rng.random() < 0.65:
                a.energia = max(5.0, a.energia - 3.0)
                b.energia = max(5.0, b.energia - 3.0)
                a.felicidad = max(0.0, a.felicidad - 2.5)
                b.felicidad = max(0.0, b.felicidad - 2.5)
                mundo.estabilidad = max(15.0, round(mundo.estabilidad - 0.12, 1))
                _registrar_vinculo(a, b, "rival", -12)
                _emitir_interaccion(
                    mundo, "disputa", a.x, a.y, b.x, b.y, a.nombre, b.nombre,
                    f"{a.nombre} y {b.nombre} discuten por rivalidades de facción.",
                )
            elif (
                18 <= a.edad <= 50 and 18 <= b.edad <= 50
                and a.linaje != b.linaje and mundo.rng.random() < 0.12
            ):
                a.felicidad = min(100.0, a.felicidad + 5.0)
                b.felicidad = min(100.0, b.felicidad + 5.0)
                _registrar_vinculo(a, b, "pareja", 30)
                if mundo.rng.random() < 0.35:
                    a.recordar(f"Forjó un lazo afectivo con {b.nombre} {b.linaje}.")
                    b.recordar(f"Forjó un lazo afectivo con {a.nombre} {a.linaje}.")
                _emitir_interaccion(
                    mundo, "romance", a.x, a.y, b.x, b.y, a.nombre, b.nombre,
                    f"{a.nombre} y {b.nombre} inician un vínculo de pareja.",
                )
            elif (a.oficio in ("mercader", "recolector", "granjero") or b.oficio in ("mercader", "recolector", "granjero")) and mundo.rng.random() < 0.48:
                delta = round(mundo.rng.uniform(3.0, 8.0), 1)
                a.riqueza = round(a.riqueza + delta * 0.5, 1)
                b.riqueza = round(b.riqueza + delta * 0.5, 1)
                mundo.recursos["oro"] = round(mundo.recursos.get("oro", 0.0) + 1.5, 1)
                _registrar_vinculo(a, b, "amigo", 4)
                _emitir_interaccion(
                    mundo, "trueque", a.x, a.y, b.x, b.y, a.nombre, b.nombre,
                    f"{a.nombre} y {b.nombre} realizan un trueque (+1.5 oro).",
                )
            else:
                a.felicidad = min(100.0, a.felicidad + 2.5)
                b.felicidad = min(100.0, b.felicidad + 2.5)
                # Intercambio de saber + mentoría o contagio de supersticiones
                saber_comp = 0.04 * abs(a.conocimiento - b.conocimiento)
                if a.conocimiento > b.conocimiento:
                    b.conocimiento = round(b.conocimiento + min(8.0, saber_comp), 1)
                else:
                    a.conocimiento = round(a.conocimiento + min(8.0, saber_comp), 1)
                iqa = float(getattr(a, "intelecto", 48.0))
                iqb = float(getattr(b, "intelecto", 48.0))
                if iqa - iqb >= 18.0:
                    b.intelecto = min(99.0, round(iqb + 1.2, 1))
                elif iqb - iqa >= 18.0:
                    a.intelecto = min(99.0, round(iqa + 1.2, 1))
                elif iqa < 34.0 and iqb < 34.0:
                    a.excentricidad = min(100.0, round(a.excentricidad + 2.0, 1))
                    b.excentricidad = min(100.0, round(b.excentricidad + 2.0, 1))
                    a.intelecto = max(8.0, round(iqa - 0.4, 1))
                    b.intelecto = max(8.0, round(iqb - 0.4, 1))
                _registrar_vinculo(a, b, "amigo", 6)
                _emitir_interaccion(
                    mundo, "charla", a.x, a.y, b.x, b.y, a.nombre, b.nombre,
                    f"{a.nombre} y {b.nombre} conversan e intercambian historias.",
                )
            break
