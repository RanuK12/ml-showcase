"""Clanes sociales, desigualdad tecnológica por ciudad, pesca, caza, minería y comercio — Mundo Ranuk v7.0."""
from __future__ import annotations

import math
import random
from collections import Counter
from typing import Any

from .. import config as cfg
from ..models import Clan, VectorVisual
from .ecology import AGUA, BOSQUE, MONTANA, PIEDRA, TIPOS_MINERAL_MONTANA, obtener_estacion_info, resumen_minerales_cercanos
from .genetics import FAUNA_MARINA_BASE

PLANTILLAS_CLANES: list[dict[str, str]] = [
    {"nombre": "Clan del Martillo Paciente", "tipo": "constructores", "color": "#f0a850", "emblema": "🔨", "caracter": "Obsesionados con reconstruir cada muro antes de que se enfríe el polvo."},
    {"nombre": "Linaje Red-de-Plata",        "tipo": "pescadores",    "color": "#4dc8ff", "emblema": "🎣", "caracter": "Veneran las mareas y miden la nobleza en redes llenas."},
    {"nombre": "Gremio de la Balanza",       "tipo": "mercaderes",    "color": "#ffd966", "emblema": "⚖️", "caracter": "Prefieren comprar la paz y negociar hasta con tormentas."},
    {"nombre": "Hermandad de la Roca Honda", "tipo": "mineros",       "color": "#b498ff", "emblema": "⛏️", "caracter": "Escuchan el eco de las vetas y cavan hacia las ruinas ocultas."},
    {"nombre": "Casa de los Rastreadores",   "tipo": "cazadores",     "color": "#76d680", "emblema": "🏹", "caracter": "Respetan el piso ecológico: nunca cazan la última pareja."},
    {"nombre": "Orden del Astrolabio",       "tipo": "sabios",        "color": "#78e8ff", "emblema": "🔭", "caracter": "Persiguen saltos tecnológicos y protegen a cada genio."},
    {"nombre": "Círculo del Espejo Roto",    "tipo": "culto_raro",    "color": "#ff8cd4", "emblema": "🪞", "caracter": "Interpretan anomalías, mutaciones y estaciones raras como presagios."},
]

MERCADO_BASE: dict[str, float] = {
    "comida": 10.0,
    "madera": 8.0,
    "piedra": 9.0,
    "pescado": 11.0,
    "caza": 12.0,
    "mineral": 16.0,
    "cristal": 28.0,
}


def etiqueta_nivel_tec(valor: float) -> str:
    if valor < 20.0:
        return "Primitiva"
    if valor < 40.0:
        return "Artesanal"
    if valor < 65.0:
        return "Ingeniería"
    if valor < 85.0:
        return "Arcano-Científica"
    return "Vanguardia"


def _es_costera(mundo: Any, x: float, y: float, radio: int = 5) -> bool:
    h = len(mundo.mapa)
    w = len(mundo.mapa[0]) if h else 0
    ix, iy = int(round(x)), int(round(y))
    for yy in range(max(0, iy - radio), min(h, iy + radio + 1)):
        for xx in range(max(0, ix - radio), min(w, ix + radio + 1)):
            if mundo.mapa[yy][xx] == AGUA:
                return True
    return False


def asegurar_mercado(mundo: Any) -> dict[str, Any]:
    merc = getattr(mundo, "mercado", None)
    if not isinstance(merc, dict) or "precios" not in merc:
        merc = {
            "precios": dict(MERCADO_BASE),
            "rutas_activas": [],
            "rutas_pesqueras": 0,
            "volumen_total": 0.0,
            "crisis_pesquera": False,
        }
        mundo.mercado = merc
    for k, v in MERCADO_BASE.items():
        merc["precios"].setdefault(k, v)
        mundo.recursos.setdefault(k, 12.0 if k in ("madera", "piedra") else 4.0)
    return merc


def asegurar_clanes(mundo: Any) -> dict[str, Clan]:
    """Crea clanes iniciales deterministas y asigna a cada ciudadano su clan (sin tocar mundo.rng)."""
    clanes = getattr(mundo, "clanes", None)
    if not isinstance(clanes, dict):
        clanes = {}
        mundo.clanes = clanes

    ciudades = [c for c in mundo.lugares if c.get("ciudad") and not c.get("caida")]
    rr = random.Random((mundo.semilla or 42) ^ 0xC1A110)

    if not clanes:
        for i, pl in enumerate(PLANTILLAS_CLANES):
            ciu_nom = ciudades[i % len(ciudades)]["nombre"] if ciudades else ""
            clanes[pl["nombre"]] = Clan(
                nombre=pl["nombre"],
                tipo=pl["tipo"],
                ciudad=ciu_nom,
                color=pl["color"],
                emblema=pl["emblema"],
                caracter=pl["caracter"],
                cohesion=round(rr.uniform(58.0, 82.0), 1),
                riqueza=round(rr.uniform(22.0, 48.0), 1),
                fundado_anio=max(0, int(mundo.anio) - rr.randint(0, 60)),
                rivales=[],
                aliados=[],
                hazanas=0,
            )
        # Establecer un par de rivalidades y alianzas iniciales
        noms = list(clanes.keys())
        if len(noms) >= 4:
            clanes[noms[0]].aliados.append(noms[2])
            clanes[noms[2]].aliados.append(noms[0])
            clanes[noms[1]].rivales.append(noms[4])
            clanes[noms[4]].rivales.append(noms[1])

    nombres_clanes = list(clanes.keys())
    por_tipo: dict[str, list[str]] = {}
    for c in clanes.values():
        por_tipo.setdefault(c.tipo, []).append(c.nombre)

    for a in mundo.agentes:
        if getattr(a, "clan", "") in clanes:
            continue
        of = (a.oficio or "").lower()
        if "constructor" in of or "albañil" in of:
            pool = por_tipo.get("constructores", nombres_clanes)
        elif "pescad" in of or "marin" in of:
            pool = por_tipo.get("pescadores", nombres_clanes)
        elif "mercader" in of or "comerci" in of:
            pool = por_tipo.get("mercaderes", nombres_clanes)
        elif "miner" in of or "explor" in of:
            pool = por_tipo.get("mineros", nombres_clanes)
        elif "cazad" in of:
            pool = por_tipo.get("cazadores", nombres_clanes)
        elif "sabi" in of or "erudit" in of or float(getattr(a, "intelecto", 48.0)) >= 72:
            pool = por_tipo.get("sabios", nombres_clanes)
        elif float(getattr(a, "excentricidad", 20.0)) >= 55:
            pool = por_tipo.get("culto_raro", nombres_clanes)
        else:
            pool = nombres_clanes
        a.clan = pool[int(a.id) % len(pool)]

    # Inicializar tecnología y balanza comercial por ciudad si faltan
    for i, c in enumerate(ciudades):
        if "tecnologia" not in c:
            base = 24.0 + rr.uniform(0.0, 42.0)
            c["tecnologia"] = round(max(8.0, min(92.0, base)), 1)
            c["nivel_tec"] = etiqueta_nivel_tec(c["tecnologia"])
        c.setdefault("balanza_comercial", 0.0)
        c.setdefault("es_costera", _es_costera(mundo, c["x"], c["y"], radio=5))
        c.setdefault("minerales_locales", resumen_minerales_cercanos(mundo, c["x"], c["y"], radio=9))

    asegurar_mercado(mundo)
    return clanes


def pulso_clanes(mundo: Any) -> None:
    """Actualiza cohesión, riqueza, rivalidades y fundación de nuevos clanes por genios."""
    if mundo.tick % 10 != 0:
        return
    clanes = asegurar_clanes(mundo)
    vivos = mundo.vivos
    if not vivos:
        return

    conteo = Counter(a.clan for a in vivos if a.clan)
    for nom, c in clanes.items():
        miembros = conteo.get(nom, 0)
        c.cohesion = round(max(15.0, min(100.0, c.cohesion + (0.6 if miembros >= 5 else -0.4) + mundo.rng.uniform(-1.5, 1.5))), 1)
        c.riqueza = round(max(0.0, c.riqueza + (miembros * 0.15) + mundo.rng.uniform(-0.8, 1.2)), 1)

    # Genio excepcional puede fundar un nuevo clan social/científico/excéntrico
    if len(clanes) < 12 and mundo.rng.random() < 0.08:
        genios = [a for a in vivos if float(getattr(a, "intelecto", 48.0)) >= 83.0]
        if genios:
            g = mundo.rng.choice(genios)
            epitetos = ["Prisma", "Brújula", "Marea Alta", "Carbón Vivo", "Cúpula", "Eco", "Quimera"]
            tipos = ["sabios", "constructores", "culto_raro", "mercaderes", "mineros"]
            nom_nuevo = f"Clan {mundo.rng.choice(epitetos)} de {g.nombre}"
            if nom_nuevo not in clanes:
                t_n = mundo.rng.choice(tipos)
                clanes[nom_nuevo] = Clan(
                    nombre=nom_nuevo,
                    tipo=t_n,
                    ciudad=g.ciudad or "",
                    color=mundo.rng.choice(["#ff8cd4", "#70e6ff", "#ffd466", "#8ef09a", "#c896ff"]),
                    emblema="⚡" if t_n == "sabios" else "🏴",
                    caracter=f"Fundado por el genio {g.nombre} ({g.nivel_cognitivo}) para cambiar el rumbo local.",
                    cohesion=72.0,
                    riqueza=32.0,
                    fundado_anio=int(mundo.anio),
                )
                g.clan = nom_nuevo
                mundo.registrar(
                    "clan",
                    f"🏴 {g.nombre} (IQ {round(g.intelecto)}) funda el «{nom_nuevo}» en {g.ciudad or 'la comarca'}.",
                    importancia=62, dominio="sociedad",
                    titular=f"Nace {nom_nuevo}",
                    x=float(g.x), y=float(g.y),
                )


def pulso_tecnologia_ciudades(mundo: Any) -> None:
    """Evolución desigual de la tecnología por ciudad: genios, bibliotecas, minerales y comercio."""
    if mundo.tick % 12 != 0:
        return
    ciudades = [c for c in mundo.lugares if c.get("ciudad") and not c.get("caida")]
    if not ciudades:
        return
    vivos = mundo.vivos
    ags_ciu: dict[str, list[Any]] = {}
    for a in vivos:
        if a.ciudad:
            ags_ciu.setdefault(a.ciudad, []).append(a)
    bib_ciu: Counter[str] = Counter()
    for e in mundo.edificios:
        if e.tipo in ("biblioteca", "taller", "torre", "observatorio") and e.ciudad:
            bib_ciu[e.ciudad] += 1
    zonas_rec = getattr(mundo, "zonas_reconstruccion", []) or []

    for c in ciudades:
        nom = c["nombre"]
        prev = float(c.get("tecnologia", 28.0))
        prev_et = etiqueta_nivel_tec(prev)
        ags = ags_ciu.get(nom, [])
        genios = sum(1 for a in ags if float(getattr(a, "intelecto", 48.0)) >= 80.0)
        mins = resumen_minerales_cercanos(mundo, c["x"], c["y"], radio=9)
        c["minerales_locales"] = mins
        bonus_min = sum(float(TIPOS_MINERAL_MONTANA.get(m, {}).get("tech_bonus", 0.0)) for m in mins)
        delta = 0.08 + bib_ciu[nom] * 0.22 + genios * 0.85 + bonus_min * 1.4
        # Retroceso o estancamiento si hay guerra o escombros
        if c.get("estado_ciudad") == "en_guerra":
            delta -= 0.75
        if any(z.get("ciudad") == nom and z.get("estado") == "en_escombros" for z in zonas_rec):
            delta -= 0.45
        if float(getattr(mundo, "caos", 0.48)) > 0.78:
            delta -= 0.35
        c["tecnologia"] = round(max(5.0, min(100.0, prev + delta)), 1)
        nueva_et = etiqueta_nivel_tec(c["tecnologia"])
        c["nivel_tec"] = nueva_et
        if nueva_et != prev_et and c["tecnologia"] > prev:
            mundo.registrar(
                "tecnologia",
                f"⚙️ {nom} avanza a nivel tecnológico «{nueva_et}» ({c['tecnologia']:.0f}%), marcando brecha frente a otras ciudades.",
                importancia=66, dominio="ciencia", logica="logica",
                titular=f"{nom} alcanza era {nueva_et}",
                x=float(c["x"]), y=float(c["y"]),
            )


def pulso_caza_pesca(mundo: Any) -> None:
    """Pesca real sobre especies marinas, amenazas de leviatanes/kraken, caza ecológica y minería de superficie."""
    if mundo.tick % 8 != 0:
        return
    merc = asegurar_mercado(mundo)
    vivos = mundo.vivos
    if not vivos:
        return
    clanes = getattr(mundo, "clanes", {}) or {}
    marinas = [c for c in mundo.criaturas if c.vivo and (getattr(c, "marina", False) or c.especie in FAUNA_MARINA_BASE)]
    bestias = [c for c in marinas if (mundo.especies.get(c.especie, {}) or {}).get("bestia")]

    # 1) Pesca
    pescadores = [a for a in vivos if clanes.get(a.clan, None) and clanes[a.clan].tipo == "pescadores"]
    costeros = [a for a in vivos if _es_costera(mundo, a.x, a.y, radio=4)]
    flota = (pescadores + costeros)[:4]
    crisis_pesca = False
    if flota and marinas:
        total_pescado = 0.0
        for p in flota:
            muts = (getattr(p, "genoma", None) or {}).get("muts") or []
            mult = 1.3 if "piel_salina" in muts else 1.0
            # Comprobar bestias marinas cercanas
            amenaza = next((b for b in bestias if math.hypot(b.x - p.x, b.y - p.y) < 9.5), None)
            if amenaza and mundo.rng.random() < 0.35:
                crisis_pesca = True
                merc["precios"]["pescado"] = round(min(48.0, merc["precios"]["pescado"] * 1.18), 1)
                mundo.registrar(
                    "bestia_marina",
                    f"🌊 Un(a) {amenaza.especie} ahuyenta la flota pesquera cerca de {p.ciudad or 'la costa'} y encarece el pescado.",
                    importancia=64, dominio="mito", logica="logica",
                    titular=f"Ataque marino: {amenaza.especie}",
                    x=float(amenaza.x), y=float(amenaza.y),
                )
                continue
            presa = mundo.rng.choice([m for m in marinas if not (mundo.especies.get(m.especie, {}) or {}).get("bestia")] or marinas)
            val = float(FAUNA_MARINA_BASE.get(presa.especie, {}).get("valor_pesca", 5.0)) * mult * mundo.rng.uniform(0.6, 1.3)
            total_pescado += val * 0.35
        if total_pescado > 0:
            mundo.recursos["pescado"] = round(mundo.recursos.get("pescado", 0.0) + total_pescado, 1)
            mundo.comida = min(220.0, mundo.comida + total_pescado * 0.5)
            # Asegurar barco pesquero visible en objetos_mundo
            objs = getattr(mundo, "objetos_mundo", None)
            if isinstance(objs, list) and not any(o.get("tipo") == "barco_pesquero" for o in objs):
                m0 = marinas[0]
                objs.append({
                    "id": f"pesq_{mundo.tick}", "tipo": "barco_pesquero",
                    "nombre": "Flota pesquera Red-de-Plata",
                    "x": float(m0.x), "y": float(m0.y),
                    "tx": float(m0.tx), "ty": float(m0.ty),
                    "color": "#4dc8ff", "desc": "Barco pesquero capturando fauna marina.",
                })
    merc["crisis_pesquera"] = crisis_pesca

    # 2) Caza ecológica (nunca baja de 2 ejemplares por especie)
    cazadores = [a for a in vivos if clanes.get(a.clan, None) and clanes[a.clan].tipo == "cazadores"][:3]
    terrestres = [c for c in mundo.criaturas if c.vivo and not getattr(c, "marina", False) and not (mundo.especies.get(c.especie, {}) or {}).get("voladora")]
    if cazadores and terrestres:
        por_esp = Counter(c.especie for c in terrestres)
        for cz in cazadores:
            if mundo.rng.random() < 0.45:
                presa = mundo.rng.choice(terrestres)
                if por_esp[presa.especie] <= 2:
                    continue
                muts = (getattr(cz, "genoma", None) or {}).get("muts") or []
                ganancia = 2.6 * (1.28 if "pies_ligeros" in muts else 1.0)
                mundo.recursos["caza"] = round(mundo.recursos.get("caza", 0.0) + ganancia, 1)
                mundo.comida = min(220.0, mundo.comida + ganancia * 0.6)
                cl = clanes.get(cz.clan)
                if cl:
                    cl.riqueza = round(cl.riqueza + 0.8, 1)

    # 3) Minería de superficie en montañas minerales
    ciudades = [c for c in mundo.lugares if c.get("ciudad") and not c.get("caida")]
    for c in ciudades[:6]:
        for m in (c.get("minerales_locales") or [])[:1]:
            meta = TIPOS_MINERAL_MONTANA.get(m)
            if meta:
                rec = meta["recurso"]
                mundo.recursos[rec] = round(mundo.recursos.get(rec, 0.0) + 0.65 * float(meta.get("valor", 1.0)), 1)


def pulso_comercio(mundo: Any) -> None:
    """Comercio dinámico terrestre y pesquero: precios, balanza comercial y difusión tecnológica."""
    if mundo.tick % 10 != 0:
        return
    merc = asegurar_mercado(mundo)
    est_info = obtener_estacion_info(mundo)
    ciudades = [c for c in mundo.lugares if c.get("ciudad") and not c.get("caida")]
    if len(ciudades) < 2:
        return

    # 1) Ajuste de precios por oferta/demanda y estación
    cm = float(est_info.get("comida_mult", 1.0))
    for bien, base in MERCADO_BASE.items():
        stock = float(mundo.recursos.get(bien, 8.0)) if bien != "comida" else float(mundo.comida)
        factor = max(0.55, min(2.8, 1.45 - stock / 90.0))
        if bien in ("comida", "pescado", "caza"):
            factor *= max(0.8, 1.35 - cm * 0.35)
        if bien == "pescado" and merc.get("crisis_pesquera"):
            factor *= 1.35
        merc["precios"][bien] = round(base * factor, 1)

    # 2) Intercambios entre ciudades no enfrentadas
    rutas: list[dict[str, Any]] = []
    rutas_pesq = 0
    en_guerra = {c["nombre"] for c in ciudades if c.get("estado_ciudad") == "en_guerra"}
    volumen = 0.0

    pares = min(5, len(ciudades) - 1)
    for _ in range(pares):
        a, b = mundo.rng.sample(ciudades, 2)
        if a["nombre"] in en_guerra or b["nombre"] in en_guerra:
            continue
        if a.get("es_costera") and not b.get("es_costera"):
            bien = "pescado"
            rutas_pesq += 1
        elif a.get("minerales_locales") and not b.get("minerales_locales"):
            bien = "cristal" if "cristal_aeter" in a["minerales_locales"] else "mineral"
        elif float(a.get("tecnologia", 30)) > float(b.get("tecnologia", 30)) + 14:
            bien = "manufacturas"
        else:
            bien = mundo.rng.choice(["madera", "piedra", "caza", "pescado"])

        precio = float(merc["precios"].get(bien, 12.0))
        monto = round(precio * mundo.rng.uniform(0.8, 1.9), 1)
        a["balanza_comercial"] = round(float(a.get("balanza_comercial", 0.0)) + monto, 1)
        b["balanza_comercial"] = round(float(b.get("balanza_comercial", 0.0)) - monto, 1)
        volumen += monto
        mundo.recursos["oro"] = round(mundo.recursos.get("oro", 0.0) + monto * 0.08, 1)

        # Difusión tecnológica por comercio
        ta, tb = float(a.get("tecnologia", 28.0)), float(b.get("tecnologia", 28.0))
        if ta > tb + 4.0:
            b["tecnologia"] = round(min(100.0, tb + (ta - tb) * 0.045), 1)
            b["nivel_tec"] = etiqueta_nivel_tec(b["tecnologia"])

        rutas.append({
            "de": a["nombre"], "a": b["nombre"], "bien": bien, "monto": monto,
            "tipo": "pesquera" if bien == "pescado" else "comercial",
        })
        if mundo.rng.random() < 0.35:
            mundo.vectores.append(VectorVisual(
                id=f"com_{mundo.tick}_{a['nombre'][:4]}_{b['nombre'][:4]}",
                tipo="comercio",
                x1=float(a["x"]), y1=float(a["y"]),
                x2=float(b["x"]), y2=float(b["y"]),
                color="#4dc8ff" if bien == "pescado" else "#ffd966",
                etiqueta=bien, intensidad=0.72,
                creado_tick=mundo.tick, expira_tick=mundo.tick + 12, estilo="arco",
            ))

    merc["rutas_activas"] = rutas
    merc["rutas_pesqueras"] = rutas_pesq
    merc["volumen_total"] = round(float(merc.get("volumen_total", 0.0)) + volumen, 1)
