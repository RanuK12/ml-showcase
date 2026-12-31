"""Libro de la Historia & Archivo Permanente de la Sociedad — Mundo Ranuk v4.6.

Consolida la historia real de la civilización por siglos (0-99, 100-199, ...)
en la tabla permanente `historia_capitulos` de SQLite (nunca afectada por la
poda de eventos rutinarios), construye el Resumen Ejecutivo «Hasta Hoy» y
exporta el Archivo Histórico completo en Markdown.
"""
from __future__ import annotations

import json
from collections import Counter
from typing import Any

from . import config as cfg


def _romano(n: int) -> str:
    if n <= 0:
        return "I"
    vals = [
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    ]
    out = []
    for v, s in vals:
        while n >= v:
            out.append(s)
            n -= v
    return "".join(out)


def _clave_siglo(siglo: int, civilizacion: int = 1) -> str:
    return f"civ{civilizacion}:siglo{siglo:03d}"


def _etiqueta_tendencia(delta: float, umbral: float = 1.0) -> str:
    if delta > umbral:
        return f"+{round(delta, 1)}" if abs(delta) < 100 else f"+{int(round(delta))}"
    if delta < -umbral:
        return f"{round(delta, 1)}" if abs(delta) < 100 else f"{int(round(delta))}"
    return "estable"


def _resumen_numerico_capitulo(
    siglo: int,
    anio_ini: int,
    anio_fin: int,
    filas: list[dict[str, Any]],
    leyendas: list[dict[str, Any]],
    lideres: list[dict[str, Any]],
    hitos: list[dict[str, Any]],
) -> tuple[str, str, dict[str, Any]]:
    """Devuelve (era_dominante, resumen_corto, datos_dict) para un siglo."""
    if filas:
        f0, f1 = filas[0], filas[-1]
        eras = Counter(str(f.get("era") or "Primera Edad") for f in filas)
        era_dom = eras.most_common(1)[0][0]
        pob_ini, pob_fin = int(f0.get("poblacion", 0)), int(f1.get("poblacion", 0))
        pob_max = max(int(f.get("poblacion", 0)) for f in filas)
        oro_ini, oro_fin = round(float(f0.get("oro", 0)), 1), round(float(f1.get("oro", 0)), 1)
        fel_med = round(sum(float(f.get("felicidad", 0)) for f in filas) / len(filas), 1)
        fe_med = round(sum(float(f.get("devocion", 0)) for f in filas) / len(filas), 1)
        obras_fin = int(f1.get("obras", 0))
        guerras_siglo = max(0, int(f1.get("guerras", 0)) - int(f0.get("guerras", 0)))
        doradas_siglo = max(0, int(f1.get("doradas", 0)) - int(f0.get("doradas", 0)))
        nac_siglo = max(0, int(f1.get("nacimientos", 0)) - int(f0.get("nacimientos", 0)))
        mue_siglo = max(0, int(f1.get("muertes", 0)) - int(f0.get("muertes", 0)))
    else:
        era_dom = hitos[0]["era"] if hitos else "Primera Edad"
        pob_ini = pob_fin = pob_max = obras_fin = 0
        oro_ini = oro_fin = fel_med = fe_med = 0.0
        guerras_siglo = doradas_siglo = nac_siglo = mue_siglo = 0

    partes = []
    if filas:
        partes.append(f"Población {pob_ini}→{pob_fin} hab (pico {pob_max}), ánimo medio {fel_med}% y {obras_fin} obras.")
        if oro_fin > 0 or oro_ini > 0:
            partes.append(f"Tesorería {int(oro_ini)}→{int(oro_fin)} oro.")
        extras = []
        if guerras_siglo:
            extras.append(f"{guerras_siglo} guerra(s)")
        if doradas_siglo:
            extras.append(f"{doradas_siglo} edad(es) dorada(s)")
        if nac_siglo or mue_siglo:
            extras.append(f"{nac_siglo} nacimientos / {mue_siglo} muertes")
        if extras:
            partes.append("Balance: " + ", ".join(extras) + ".")
    else:
        partes.append(f"Período histórico de los años {anio_ini}–{anio_fin} ({len(hitos)} hitos archivados).")

    if leyendas:
        nombres_l = ", ".join(f"{l.get('nombre', '')} {l.get('titulo', '')}".strip() for l in leyendas[:3])
        partes.append(f"Leyendas: {nombres_l}.")

    datos = {
        "siglo": siglo,
        "pob_ini": pob_ini, "pob_fin": pob_fin, "pob_max": pob_max,
        "oro_ini": oro_ini, "oro_fin": oro_fin,
        "fel_med": fel_med, "fe_med": fe_med,
        "obras_fin": obras_fin,
        "guerras": guerras_siglo, "doradas": doradas_siglo,
        "nacimientos": nac_siglo, "muertes": mue_siglo,
        "leyendas": [
            {"nombre": l.get("nombre", ""), "titulo": l.get("titulo", ""), "icono": l.get("icono", "⭐"), "anio": l.get("anio", 0), "gesta": l.get("gesta", "")}
            for l in leyendas[:6]
        ],
        "lideres": [
            {"nombre": m.get("nombre", ""), "oficio": m.get("oficio", ""), "desde": m.get("desde", 0), "anios": m.get("anios", 0), "fin": m.get("fin", "")}
            for m in lideres[:6]
        ],
        "hitos": [
            {
                "anio": h.get("anio", 0),
                "tipo": h.get("tipo", ""),
                "dominio": h.get("dominio", "historia"),
                "importancia": h.get("importancia", 60),
                "titular": h.get("titular") or h.get("texto", "")[:110],
                "texto": h.get("texto", "")[:220],
            }
            for h in hitos[:6]
        ],
    }
    return era_dom, " ".join(partes), datos


def sincronizar_capitulos(mundo: Any, store: Any, historia: Any) -> list[dict[str, Any]]:
    """Reconstruye y mantiene al día los capítulos por siglo (0..año actual) en SQLite."""
    filas_all = historia.leer(limite=6000, solo_ultima=True) if historia else []
    anio_actual = int(mundo.anio)
    civ = int(mundo.civilizacion)
    max_siglo = max(1, (anio_actual // 100) + 1)

    por_siglo: dict[int, list[dict[str, Any]]] = {}
    for f in filas_all:
        s = (int(f.get("anio", 0)) // 100) + 1
        por_siglo.setdefault(s, []).append(f)

    existentes = {c["clave"]: c for c in store.listar_capitulos()}

    for s in range(1, max_siglo + 1):
        clave = _clave_siglo(s, civ)
        anio_ini = (s - 1) * 100
        es_actual = s == max_siglo
        anio_fin = anio_actual if es_actual else (s * 100 - 1)
        prev = existentes.get(clave)

        # Los siglos ya cerrados no se recalculan salvo que les falten datos
        if prev and prev.get("cerrado") and not es_actual:
            continue

        filas_s = por_siglo.get(s, [])
        leys_s = [l for l in mundo.leyendas if anio_ini <= int(l.get("anio", -1)) <= anio_fin]
        lids_s = [m for m in mundo.lideres if anio_ini <= int(m.get("desde", -1)) <= anio_fin]
        hitos_s = store.noticias_rango(anio_ini, anio_fin, min_importancia=62, limite=6)

        era_dom, resumen, datos = _resumen_numerico_capitulo(
            s, anio_ini, anio_fin, filas_s, leys_s, lids_s, hitos_s
        )
        titulo = f"Siglo {_romano(s)} · Años {anio_ini}–{anio_fin}"
        store.guardar_capitulo(
            clave=clave,
            siglo=s,
            anio_ini=anio_ini,
            anio_fin=anio_fin,
            era=era_dom,
            titulo=titulo,
            resumen=resumen,
            datos_json=json.dumps(datos, ensure_ascii=False),
            cerrado=not es_actual,
        )

    caps_raw = store.listar_capitulos()
    out = []
    for c in caps_raw:
        item = dict(c)
        try:
            item["datos"] = json.loads(c.get("datos_json") or "{}")
        except Exception:
            item["datos"] = {}
        item.pop("datos_json", None)
        out.append(item)
    return out


def construir_resumen_hasta_hoy(
    mundo: Any,
    store: Any,
    historia: Any,
    quantum: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construye la vista ejecutiva «Hasta el Año Actual» clara y sin ruido."""
    caps = sincronizar_capitulos(mundo, store, historia)
    snap = mundo.snapshot()
    filas = historia.leer(limite=6000, solo_ultima=True) if historia else []

    anio_actual = int(snap.get("anio", 0))
    anio_ref = max(0, anio_actual - 100)
    fila_ref = None
    for f in filas:
        if int(f.get("anio", 0)) >= anio_ref:
            fila_ref = f
            break

    rec = snap.get("recursos") or {}
    oro_hoy = round(float(rec.get("oro", 0.0)), 1)
    obras_hoy = sum(1 for e in (snap.get("edificios") or []) if e.get("t") != "ruina")
    pob_hoy = int(snap.get("poblacion", 0))
    fel_hoy = round(float(snap.get("felicidad", 0.0)), 1)
    fe_hoy = round(float(snap.get("devocion", 0.0)), 1)

    mapa = mundo.mapa
    pasto = sum(1 for row in mapa for t in row if t == 2)
    bosque = sum(1 for row in mapa for t in row if t == 3)
    piedra = sum(1 for row in mapa for t in row if t == 4)
    criaturas = len(snap.get("criaturas") or [])
    linajes_vivos = len({a.get("ln") for a in (snap.get("agentes") or []) if a.get("ln")})
    ciudades_vivas = len([l for l in (snap.get("lugares") or []) if l.get("ciudad") and not l.get("caida")])

    deltas = {}
    if fila_ref:
        deltas = {
            "desde_anio": int(fila_ref.get("anio", anio_ref)),
            "poblacion": _etiqueta_tendencia(pob_hoy - int(fila_ref.get("poblacion", pob_hoy))),
            "oro": _etiqueta_tendencia(oro_hoy - float(fila_ref.get("oro", oro_hoy)), 50.0),
            "felicidad": _etiqueta_tendencia(fel_hoy - float(fila_ref.get("felicidad", fel_hoy)), 2.0),
            "obras": _etiqueta_tendencia(obras_hoy - int(fila_ref.get("obras", obras_hoy)), 3.0),
            "guerras_recientes": max(0, int(snap.get("guerras", 0)) - int(fila_ref.get("guerras", 0))),
            "doradas_recientes": max(0, int(snap.get("edades_doradas", 0)) - int(fila_ref.get("doradas", 0))),
        }

    hitos_recientes = store.noticias_rango(max(0, anio_actual - 100), anio_actual, min_importancia=70, limite=8)
    hitos_iconicos = store.noticias_rango(0, anio_actual, min_importancia=86, limite=10)

    record_mandato = max(mundo.lideres, key=lambda m: int(m.get("anios", 0)), default=None)

    # Síntesis global cacheada (en tabla ajustes)
    sintesis_cache = store.leer_ajuste("historia_sintesis_global", None)
    if not isinstance(sintesis_cache, dict):
        sintesis_cache = None

    return {
        "anio": anio_actual,
        "era": snap.get("era", "Primera Edad"),
        "civilizacion": snap.get("civilizacion", 1),
        "total_siglos": len(caps),
        "estado_hoy": {
            "poblacion": pob_hoy,
            "techo_poblacion": snap.get("techo_poblacion", 240),
            "oro": oro_hoy,
            "comida": round(float(snap.get("comida", 0)), 1),
            "felicidad": fel_hoy,
            "devocion": fe_hoy,
            "estabilidad": round(float(snap.get("estabilidad", 70)), 1),
            "caos_pct": round(float(snap.get("caos", 0.5)) * 100),
            "obras": obras_hoy,
            "ciudades": ciudades_vivas,
            "linajes": linajes_vivos,
            "guerras_total": int(snap.get("guerras", 0)),
            "edades_doradas_total": int(snap.get("edades_doradas", 0)),
            "leyendas_total": len(mundo.leyendas),
            "reliquias_total": len(mundo.reliquias),
            "ecologia": {"praderas": pasto, "bosques": bosque, "piedra": piedra, "criaturas": criaturas},
            "lider": snap.get("lider"),
            "record_mandato": record_mandato,
        },
        "deltas_ultimo_siglo": deltas,
        "hitos_ultimo_siglo": hitos_recientes,
        "hitos_iconicos": hitos_iconicos,
        "quantum": quantum or {},
        "sintesis_global": sintesis_cache,
        "capitulos": list(reversed(caps)),  # más reciente primero para lectura cómoda
    }


def contexto_sintesis_global(resumen: dict[str, Any]) -> str:
    eh = resumen["estado_hoy"]
    dl = resumen.get("deltas_ultimo_siglo") or {}
    caps = list(reversed(resumen.get("capitulos") or []))
    lineas = [
        f"Civilización {resumen['civilizacion']}ª · Año {resumen['anio']} · {resumen['era']} ({resumen['total_siglos']} siglos vividos).",
        f"Hoy: {eh['poblacion']}/{eh['techo_poblacion']} hab en {eh['ciudades']} ciudades ({eh['linajes']} linajes), "
        f"{eh['obras']} obras, {eh['oro']} oro, ánimo {eh['felicidad']}%, devoción {eh['devocion']}%, caos {eh['caos_pct']}%.",
        f"Ecología: {eh['ecologia']['praderas']} praderas, {eh['ecologia']['bosques']} bosques, {eh['ecologia']['criaturas']} criaturas vivas.",
        f"Historia acumulada: {eh['guerras_total']} guerras, {eh['edades_doradas_total']} Edades Doradas, {eh['leyendas_total']} leyendas, {eh['reliquias_total']} reliquias.",
    ]
    if eh.get("lider"):
        lineas.append(f"Gobernante actual: {eh['lider']['nombre']} ({eh['lider']['oficio']}, {eh['lider']['anios']} años en el mando).")
    if dl:
        lineas.append(
            f"Último siglo (desde año {dl.get('desde_anio', 0)}): población {dl.get('poblacion')}, oro {dl.get('oro')}, "
            f"ánimo {dl.get('felicidad')}, {dl.get('guerras_recientes', 0)} guerras, {dl.get('doradas_recientes', 0)} edades doradas."
        )
    if caps:
        muestra = [caps[0], caps[len(caps) // 2], caps[-1]] if len(caps) >= 3 else caps
        lineas.append("Hitos por etapas:")
        for c in muestra:
            lineas.append(f"- {c['titulo']} ({c['era']}): {c['resumen']}")
    hitos = resumen.get("hitos_ultimo_siglo") or []
    if hitos:
        lineas.append("Últimos grandes acontecimientos:")
        for h in hitos[:5]:
            lineas.append(f"- Año {h['anio']}: {h.get('titular') or h.get('texto', '')[:110]}")
    return "\n".join(lineas)


def narrativa_procedural_capitulo(cap: dict[str, Any]) -> str:
    datos = cap.get("datos") or {}
    hitos = datos.get("hitos") or []
    txt = f"Durante el {cap['titulo']} ({cap['era']}), {cap['resumen']}"
    if hitos:
        tit = hitos[0].get("titular") or hitos[0].get("texto", "")[:90]
        txt += f" El suceso más resonante del período ocurrió en el año {hitos[0].get('anio', cap['anio_ini'])}: «{tit}»."
    return txt


def exportar_markdown(resumen: dict[str, Any]) -> str:
    """Genera un documento Markdown limpio y descargable con toda la historia de la sociedad."""
    eh = resumen["estado_hoy"]
    eco = eh["ecologia"]
    lineas = [
        f"# Archivo Histórico de Mundo Ranuk — Año {resumen['anio']}",
        "",
        f"**Civilización:** {resumen['civilizacion']}ª · **Era actual:** {resumen['era']} · **Siglos documentados:** {resumen['total_siglos']}",
        "",
        "## 1. Situación Actual de la Sociedad",
        f"- **Población:** {eh['poblacion']} / {eh['techo_poblacion']} habitantes repartidos en {eh['ciudades']} ciudades y {eh['linajes']} linajes.",
        f"- **Economía y Obras:** {eh['oro']} oro · {eh['comida']} comida · {eh['obras']} obras en pie.",
        f"- **Clima social:** Ánimo {eh['felicidad']}% · Devoción {eh['devocion']}% · Estabilidad {eh['estabilidad']}% · Caos {eh['caos_pct']}%.",
        f"- **Ecosistema:** {eco['praderas']} praderas · {eco['bosques']} bosques · {eco['piedra']} piedra · {eco['criaturas']} criaturas vivas.",
        f"- **Balance histórico total:** {eh['guerras_total']} guerras · {eh['edades_doradas_total']} Edades Doradas · {eh['leyendas_total']} leyendas · {eh['reliquias_total']} reliquias.",
    ]
    if eh.get("lider"):
        lineas.append(f"- **Gobernante actual:** {eh['lider']['nombre']} ({eh['lider']['oficio']}, {eh['lider']['anios']} años en el mando).")
    if eh.get("record_mandato"):
        rm = eh["record_mandato"]
        lineas.append(f"- **Mandato más largo registrado:** {rm.get('nombre')} ({rm.get('anios')} años desde el año {rm.get('desde')}).")

    sg = resumen.get("sintesis_global")
    if sg and sg.get("texto"):
        lineas += ["", "## 2. Síntesis «Hasta Hoy»", "", sg["texto"]]

    hitos = resumen.get("hitos_ultimo_siglo") or []
    if hitos:
        lineas += ["", "## 3. Acontecimientos Clave del Último Siglo", ""]
        for h in hitos:
            lineas.append(f"- **Año {h['anio']}** *({h.get('dominio', 'historia')})*: {h.get('titular') or h.get('texto', '')}")

    lineas += ["", "## 4. Libro de Siglos y Épocas (Año 0 → Hoy)", ""]
    for c in reversed(resumen.get("capitulos") or []):
        lineas.append(f"### {c['titulo']} — *{c['era']}*")
        lineas.append(c["resumen"])
        if c.get("narrativa"):
            lineas.append("")
            lineas.append(f"> {c['narrativa']}")
        datos = c.get("datos") or {}
        for h in (datos.get("hitos") or [])[:3]:
            lineas.append(f"- **Año {h['anio']}:** {h.get('titular') or h.get('texto', '')}")
        lineas.append("")

    return "\n".join(lineas)


def formatear_boletin_telegram_html(resumen: dict[str, Any]) -> str:
    """Genera un Boletín de Sociedad claro, certero y estructurado para Telegram."""
    eh = resumen["estado_hoy"]
    dl = resumen.get("deltas_ultimo_siglo") or {}
    eco = eh["ecologia"]
    lider = eh.get("lider")
    lineas = [
        f"📖 <b>Boletín de Mundo Ranuk · Año {resumen['anio']}</b>",
        f"<i>{resumen['era']} · Civ {resumen['civilizacion']}ª</i>",
        "",
        f"👥 <b>{eh['poblacion']}</b>/{eh['techo_poblacion']} hab ({dl.get('poblacion', '—')}) · "
        f"🪙 <b>{int(eh['oro'])}</b> oro ({dl.get('oro', '—')})",
        f"😊 Ánimo <b>{eh['felicidad']}%</b> · ✨ Fe <b>{eh['devocion']}%</b> · 🌪 Caos <b>{eh['caos_pct']}%</b>",
        f"🌿 {eco['praderas']} praderas · {eco['bosques']} bosques · 🐾 {eco['criaturas']} criaturas · 🧬 {eh['linajes']} linajes",
    ]
    if lider:
        lineas.append(f"👑 Al mando: <b>{lider['nombre']}</b> ({lider['oficio']}, {lider['anios']} años)")
    hitos = resumen.get("hitos_ultimo_siglo") or []
    if hitos:
        lineas.append("")
        lineas.append("<b>Lo más importante del último siglo:</b>")
        for h in hitos[:4]:
            tit = str(h.get("titular") or h.get("texto", ""))[:100]
            lineas.append(f"• <b>Año {h['anio']}:</b> {tit}")
    sg = resumen.get("sintesis_global")
    if sg and sg.get("texto"):
        lineas += ["", f"<i>{sg['texto'][:380]}</i>"]
    return "\n".join(lineas)


# =====================================================================
# Telegram Crónica Milenaria v5.0 (mensajes HTML estrictamente < 3800 chars)
# =====================================================================

import html as _html


def _esc(s: Any) -> str:
    return _html.escape("" if s is None else str(s))


def _recortar_tg(texto: str, max_len: int = 3700) -> str:
    if len(texto) <= max_len:
        return texto
    corte = texto.rfind("\n", 0, max_len - 40)
    if corte < max_len // 2:
        corte = max_len - 40
    return texto[:corte].rstrip() + "\n\n<i>…(resumen recortado para Telegram; versión completa en /historia)</i>"


def _icono_estacion(est: str) -> str:
    return {"primavera": "🌸", "verano": "☀️", "otono": "🍂", "invierno": "❄️"}.get(est, "🌿")


def construir_reporte_linea_tiempo(mundo: Any, store: Any, historia: Any) -> str:
    """Resumen total y línea de tiempo desde el Año 0 hasta hoy agrupada por milenios."""
    caps = sincronizar_capitulos(mundo, store, historia)
    anio_actual = int(mundo.anio)
    civ = int(mundo.civilizacion)
    lineas = [
        f"🕰 <b>Línea de Tiempo Total · Mundo Ranuk (Año 0 → {anio_actual:,})</b>",
        f"<i>{_esc(mundo.era)} · Civ {civ}ª · {len(caps)} siglos archivados</i>",
    ]
    sg = store.leer_ajuste("historia_sintesis_global", None)
    if isinstance(sg, dict) and sg.get("texto"):
        lineas += ["", f"<i>{_esc(sg['texto'][:420])}</i>"]

    # Agrupar capítulos por milenio (0-999, 1000-1999, ...)
    por_mil: dict[int, list[dict[str, Any]]] = {}
    for c in caps:
        m = int(c.get("anio_ini", 0)) // 1000
        por_mil.setdefault(m, []).append(c)

    lineas += ["", "<b>Grandes Milenios de la Sociedad:</b>"]
    milenios_ord = sorted(por_mil.keys())
    # Si hay más de 12 milenios, compactar manteniendo primero + últimos 10
    if len(milenios_ord) > 12:
        seleccion = [milenios_ord[0]] + milenios_ord[-10:]
    else:
        seleccion = milenios_ord

    for idx_m, m in enumerate(seleccion):
        if idx_m == 1 and len(milenios_ord) > 12 and m > milenios_ord[0] + 1:
            lineas.append(f"• <i>…({m - milenios_ord[0] - 1} milenio(s) intermedios en /historia)</i>")
        grupo = por_mil[m]
        a_ini = m * 1000
        a_fin = min(anio_actual, (m + 1) * 1000 - 1)
        eras = Counter(str(c.get("era") or "") for c in grupo if c.get("era"))
        era_top = eras.most_common(1)[0][0] if eras else "—"
        pico_pob = max(int((c.get("datos") or {}).get("pob_max", 0)) for c in grupo)
        guerras = sum(int((c.get("datos") or {}).get("guerras", 0)) for c in grupo)
        doradas = sum(int((c.get("datos") or {}).get("doradas", 0)) for c in grupo)
        hitos_m = []
        for c in grupo:
            for h in (c.get("datos") or {}).get("hitos", []):
                hitos_m.append(h)
        hitos_m.sort(key=lambda h: -int(h.get("importancia", 0)))
        hito_txt = ""
        if hitos_m:
            h0 = hitos_m[0]
            hito_txt = f" — «{_esc(str(h0.get('titular') or h0.get('texto', ''))[:72])}» (año {h0.get('anio', a_ini)})"
        lineas.append(
            f"• <b>{a_ini:,}–{a_fin:,}</b> · <i>{_esc(era_top[:30])}</i> "
            f"(pico {pico_pob} hab, {guerras}⚔️, {doradas}✨){hito_txt}"
        )

    marcas = list(getattr(mundo, "marcas_planares", []) or [])[-4:]
    if marcas:
        lineas += ["", "<b>Huellas de Visitantes de Otro Plano:</b>"]
        for mp in reversed(marcas):
            lineas.append(
                f"• <b>Año {mp.get('anio', 0)}:</b> 🌀 {_esc(mp.get('nombre', ''))} "
                f"({_esc(mp.get('titulo', ''))})"
            )

    return _recortar_tg("\n".join(lineas))


def construir_reporte_milenio(
    mundo: Any,
    store: Any,
    historia: Any,
    ai: Any = None,
) -> str:
    """Crónica de los últimos 1,000 años: qué pasó, cambios reales y síntesis."""
    anio = int(mundo.anio)
    desde = max(0, anio - 1000)
    filas = historia.leer(limite=6000, solo_ultima=True) if historia else []
    filas_mil = [f for f in filas if int(f.get("anio", 0)) >= desde]

    snap = mundo.snapshot()
    pob_fin = int(snap.get("poblacion", 0))
    oro_fin = int((snap.get("recursos") or {}).get("oro", 0))
    obras_fin = sum(1 for e in (snap.get("edificios") or []) if e.get("t") != "ruina")

    if filas_mil:
        f0, f1 = filas_mil[0], filas_mil[-1]
        pob_ini = int(f0.get("poblacion", pob_fin))
        oro_ini = int(f0.get("oro", oro_fin))
        obras_ini = int(f0.get("obras", obras_fin))
        guerras_m = max(0, int(f1.get("guerras", 0)) - int(f0.get("guerras", 0)))
        doradas_m = max(0, int(f1.get("doradas", 0)) - int(f0.get("doradas", 0)))
        nac_m = max(0, int(f1.get("nacimientos", 0)) - int(f0.get("nacimientos", 0)))
        mue_m = max(0, int(f1.get("muertes", 0)) - int(f0.get("muertes", 0)))
        pico_pob = max(int(f.get("poblacion", 0)) for f in filas_mil)
    else:
        pob_ini, oro_ini, obras_ini = pob_fin, oro_fin, obras_fin
        guerras_m = doradas_m = nac_m = mue_m = 0
        pico_pob = pob_fin

    hitos = store.noticias_rango(desde, anio, min_importancia=74, limite=8)
    marcas_m = [mp for mp in (getattr(mundo, "marcas_planares", []) or []) if int(mp.get("anio", 0)) >= desde]
    leys_m = [l for l in (mundo.leyendas or []) if int(l.get("anio", 0)) >= desde]

    # Síntesis IA cacheada (solo llama a IA si está vencida por >= 100 años)
    sint_txt = ""
    sint_cache = store.leer_ajuste("historia_sintesis_milenio", None)
    if isinstance(sint_cache, dict) and sint_cache.get("texto") and abs(anio - int(sint_cache.get("anio", 0))) < 100:
        sint_txt = str(sint_cache["texto"])
    elif ai is not None:
        ctx_lineas = [
            f"Período: años {desde}–{anio} (últimos {anio - desde} años), era actual: {mundo.era}.",
            f"Balance: población {pob_ini}→{pob_fin} (pico {pico_pob}), oro {oro_ini}→{oro_fin}, obras {obras_ini}→{obras_fin}, "
            f"{guerras_m} guerras, {doradas_m} edades doradas, {nac_m} nacimientos, {mue_m} muertes.",
            f"Visitantes planares del milenio: {len(marcas_m)}.",
        ]
        if hitos:
            ctx_lineas.append("Hitos top:")
            for h in hitos[:6]:
                ctx_lineas.append(f"- Año {h['anio']}: {h.get('titular') or h.get('texto', '')[:100]}")
        try:
            gen, prov = ai.resumen_milenio("\n".join(ctx_lineas), manual=True)
            if gen:
                sint_txt = gen
                store.guardar_ajuste("historia_sintesis_milenio", {"texto": gen, "proveedor": prov, "anio": anio})
        except Exception:
            pass
    if not sint_txt:
        sint_txt = (
            f"Entre los años {desde:,} y {anio:,}, la civilización pasó de {pob_ini} a {pob_fin} habitantes "
            f"(pico {pico_pob}) atravesando {guerras_m} guerras y {doradas_m} edades doradas "
            f"hasta asentarse en «{mundo.era}»."
        )

    lider = snap.get("lider")
    lineas = [
        f"🔥 <b>Últimos 1,000 Años · Años {desde:,} → {anio:,}</b>",
        f"<i>{_esc(mundo.era)} · {_icono_estacion(snap.get('estacion', 'primavera'))} {_esc(str(snap.get('estacion', 'primavera')).title())}</i>",
        "",
        f"<i>{_esc(sint_txt)}</i>",
        "",
        f"📊 <b>Balance del milenio:</b>",
        f"• 👥 Pob: {pob_ini} → <b>{pob_fin}</b> (pico {pico_pob}) · 🏛 Obras: {obras_ini} → <b>{obras_fin}</b>",
        f"• 🪙 Oro: {oro_ini:,} → <b>{oro_fin:,}</b> · ⚔️ {guerras_m} guerras · ✨ {doradas_m} doradas",
        f"• 🍼 {nac_m:,} nacimientos / ⚰️ {mue_m:,} muertes · 🌀 {len(marcas_m)} visitantes planares",
    ]
    if lider:
        lineas.append(f"• 👑 Autoridad actual: <b>{_esc(lider['nombre'])}</b> ({_esc(lider['oficio'])}, {lider['anios']} años)")

    if hitos:
        lineas += ["", "<b>Acontecimientos más importantes:</b>"]
        for h in hitos[:8]:
            tit = str(h.get("titular") or h.get("texto", ""))[:95]
            lineas.append(f"• <b>Año {h['anio']:,}:</b> {_esc(tit)}")

    if leys_m:
        lineas += ["", "<b>Leyendas surgidas en el milenio:</b>"]
        for l in leys_m[-4:]:
            lineas.append(f"• {_esc(l.get('icono', '⭐'))} <b>{_esc(l.get('nombre', ''))} {_esc(l.get('titulo', ''))}</b> (año {l.get('anio', 0)})")

    if marcas_m:
        lineas += ["", "<b>Visitantes de otro plano recientes:</b>"]
        for mp in marcas_m[-3:]:
            lineas.append(f"• 🌀 <b>{_esc(mp.get('nombre', ''))}</b> — {_esc(mp.get('titulo', ''))} (año {mp.get('anio', 0)})")

    return _recortar_tg("\n".join(lineas))


def construir_reporte_autoridad(mundo: Any, store: Any) -> str:
    """Quién es la máxima autoridad ahora, mapa de poder de facciones y récord."""
    snap = mundo.snapshot()
    lider = mundo.lider
    est = snap.get("estacion", "primavera")
    lineas = [
        f"👑 <b>Máxima Autoridad & Poder · Año {mundo.anio:,}</b>",
        f"<i>{_esc(mundo.era)} · {_icono_estacion(est)} {_esc(est.title())} · Clima: {_esc(mundo.clima)} · RSI {round(float(snap.get('rsi', 50)), 1)}</i>",
        "",
    ]
    if lider:
        anios_m = max(0, (mundo.tick - lider.lidero_desde) // cfg.DAYS_PER_YEAR)
        lineas += [
            f"<b>{_esc(lider.nombre)} {_esc(lider.linaje)}</b>",
            f"• Oficio: <b>{_esc(lider.oficio)}</b> · Edad: <b>{lider.edad} años</b> · Mandato: <b>{anios_m} años</b>",
            f"• Ciudad: {_esc(lider.ciudad or 'Sin sede')} · Facción: <b>{_esc(lider.faccion)}</b>",
            f"• Saber: <b>{round(lider.conocimiento, 1):,}</b> · Fortuna: <b>{round(lider.riqueza, 1)}</b> oro",
        ]
        if lider.rasgos:
            lineas.append(f"• Rasgos: {_esc(', '.join(lider.rasgos[:3]))}")
        if lider.reliquia:
            lineas.append(f"• Reliquia: 🏺 <b>{_esc(lider.reliquia)}</b>")
        if lider.memorias:
            lineas.append(f"• Último recuerdo: <i>«{_esc(lider.memorias[-1][:110])}»</i>")
        b = store.leer_biografia(f"vivo:{lider.id}")
        if b and b.get("texto"):
            lineas += ["", f"<i>{_esc(b['texto'][:360])}</i>"]
    else:
        lineas.append("<i>Trono vacante en este momento; el consejo busca sucesor.</i>")

    if mundo.lideres:
        rec = max(mundo.lideres, key=lambda m: int(m.get("anios", 0)))
        lineas += [
            "",
            f"🏆 <b>Récord histórico de mandato:</b> {_esc(rec.get('nombre', ''))} "
            f"({rec.get('anios', 0)} años, desde año {rec.get('desde', 0)}, {rec.get('fin', '')})",
        ]

    # Mapa de poder de facciones activas
    vivos = mundo.vivos
    conteo = Counter(a.faccion for a in vivos if a.faccion)
    if conteo:
        lineas += ["", "<b>Mapa de Poder (Facciones Activas):</b>"]
        for fn, n_m in conteo.most_common(6):
            fac = mundo.facciones.get(fn)
            guerras_f = [o for o, t in (fac.tratados.items() if fac else []) if t == "guerra" and conteo.get(o, 0) > 0]
            alianzas_f = [o for o, t in (fac.tratados.items() if fac else []) if t == "alianza" and conteo.get(o, 0) > 0]
            extras = []
            if guerras_f:
                extras.append(f"⚔️ {len(guerras_f)} guerra(s)")
            if alianzas_f:
                extras.append(f"🤝 {len(alianzas_f)} alianza(s)")
            suf = f" · {', '.join(extras)}" if extras else ""
            ideol = f" ({fac.ideologia})" if fac else ""
            lineas.append(f"• <b>{_esc(fn)}</b>{ideol}: {n_m} hab{suf}")

    return _recortar_tg("\n".join(lineas))


def construir_reporte_lugares(mundo: Any) -> str:
    """Radiografía viva de qué pasa en cada ciudad y paraje especial ahora mismo."""
    from .sim import politics as _politics
    _politics.enriquecer_ciudades(mundo)

    ciudades = [l for l in mundo.lugares if l.get("ciudad") and not l.get("caida")]
    ciudades.sort(key=lambda c: (-(int(c.get("poblacion_local", 0))), -(int(c.get("obras", 0)))))

    ico_est = {
        "visitada": "🌀",
        "bajo_anomalia": "📖",
        "en_guerra": "⚔️",
        "prospera": "✨",
        "en_tension": "⚠️",
    }
    lbl_est = {
        "visitada": "visitada",
        "bajo_anomalia": "anomalía",
        "en_guerra": "en guerra",
        "prospera": "próspera",
        "en_tension": "tensión",
    }

    lineas = [
        f"🗺 <b>Qué Pasa en Cada Lugar · Año {mundo.anio:,}</b>",
        f"<i>{len(ciudades)} ciudades activas · {_icono_estacion(mundo.estacion)} {_esc(mundo.estacion.title())}</i>",
        "",
    ]
    for c in ciudades:
        st = c.get("estado_ciudad", "prospera")
        nom = c["nombre"]
        pob = int(c.get("poblacion_local", 0))
        obras = int(c.get("obras", 0))
        nv = c.get("nivel_medio", 1.0)
        esp = c.get("especialidad", "villa")
        fac = str(c.get("faccion_dominante") or "")
        fac_corta = fac.replace("Gremio de los ", "").replace("Gremio de las ", "")[:20]
        extra = ""
        if c.get("arcos_locales"):
            extra = f" · 📖 {_esc(str(c['arcos_locales'][0])[:32])}"
        elif c.get("objetos_locales"):
            extra = f" · ✦ {_esc(str(c['objetos_locales'][0])[:28])}"
        lineas.append(
            f"{ico_est.get(st, '•')} <b>{_esc(nom)}</b> ({lbl_est.get(st, st)}) — "
            f"{pob} hab, {obras} obras nv.{nv}, {_esc(esp)}"
            + (f" · <i>{_esc(fac_corta)}</i>" if fac_corta else "")
            + extra
        )

    objs = getattr(mundo, "objetos_mundo", []) or []
    vis = getattr(mundo, "visitantes", []) or []
    if vis or objs:
        lineas += ["", "<b>Presencias y Objetos Activos en el Mapa:</b>"]
        for v in vis[:3]:
            lineas.append(f"• 🌀 <b>{_esc(v.get('nombre', ''))}</b> ({_esc(v.get('titulo', ''))}) desde {_esc(v.get('plano', ''))}")
        for o in objs[:5]:
            lineas.append(f"• 🧭 {_esc(o.get('nombre', ''))} ({_esc(o.get('estado', 'activo'))})")

    return _recortar_tg("\n".join(lineas))


def construir_dossier_completo(
    mundo: Any, store: Any, historia: Any, ai: Any = None
) -> list[str]:
    """Paquete completo en 3 mensajes HTML listos para Telegram (<3800 chars c/u)."""
    m1 = construir_reporte_autoridad(mundo, store) + "\n\n────────────\n\n" + construir_reporte_milenio(mundo, store, historia, ai=ai)
    m2 = construir_reporte_linea_tiempo(mundo, store, historia)
    m3 = construir_reporte_lugares(mundo)
    return [_recortar_tg(m1), _recortar_tg(m2), _recortar_tg(m3)]
