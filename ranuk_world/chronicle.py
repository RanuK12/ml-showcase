"""El Noticiero y Cronista Dinámico de Mundo Ranuk v4.

Coste: 0.00 USD (Ollama local en 127.0.0.1). Si Ollama duerme, genera titulares
precisos y con carácter sin plantillas repetitivas ni monólogos en inglés.
"""
from __future__ import annotations

import html
import json
import urllib.error
import urllib.request
from collections import Counter
from typing import Any

from . import config as cfg

LLAMADAS_CLOUD = 0
LLAMADAS_LOCALES = 0

_SISTEMA = (
    f"Sos el cronista vivo de Mundo Ranuk, bajo la ley de {cfg.SOBERANA} y el dios {cfg.DIOS}. "
    "Escribís titulares de diario ágiles, concretos y memorables en español: secos e "
    "imperturbables si el hecho es absurdo, potentes si es histórico o trágico, evocadores "
    "si es cósmico. Nunca usás comillas, emojis, punto final ni explicaciones."
)

_PLANTILLAS = {
    "genesis": "Amanece una nueva historia bajo {soberana}",
    "invento": "Hallazgo decisivo: {texto}",
    "templo": "Nuevo templo consagrado a {soberana}",
    "monumento": "Monumento erigido al dios {dios}",
    "ley": "Nueva ley promulgada en el continente",
    "peste": "Brote de peste sacude las villas",
    "guerra": "Estalla conflicto armado entre facciones",
    "edad_dorada": "Florece una edad dorada",
    "milagro": "Prodigio atribuido a {dios}",
    "faccion": "Reacomodo de poder entre facciones",
    "nacimiento": "Nueva vida en la comarca",
    "muerte": "Duelo en la comunidad",
    "extincion": "Cae una civilización y renace la semilla",
    "era": "La civilización cruza el umbral de una era nueva",
    "obra": "Nueva obra levantada en el mapa",
    "genesis_evento": "El mundo inventa un fenómeno jamás visto",
}

EVENTOS_IMPORTANTES = {
    "genesis", "extincion", "legado", "olvido", "era", "guerra", "peste",
    "hambruna", "cisma", "edad_dorada", "milagro", "monumento", "templo",
    "lider", "leyenda", "ciudad_cae", "erupcion", "terremoto", "inundacion",
    "genesis_evento", "reliquia", "alianza", "rebelion", "asedio", "invasion",
}

ICONO_OBRA = {
    "choza": "🛖", "granja": "🌾", "taller": "🔨", "templo": "⛩", "torre": "🗼",
    "biblioteca": "📚", "monumento": "🗿", "muralla": "🧱", "ruina": "🪦",
    "mercado": "🏪", "santuario": "✨", "fuente": "⛲", "puerto": "⚓",
}

ICONO_EVENTO = {
    "genesis": "✨", "extincion": "💀", "legado": "📜", "olvido": "🌑", "era": "🕰",
    "guerra": "⚔️", "peste": "☠️", "hambruna": "🍽", "cisma": "⚡", "edad_dorada": "🌟",
    "milagro": "🙏", "monumento": "🗿", "templo": "⛩", "obra": "🔨",
    "erupcion": "🌋", "terremoto": "🌋", "inundacion": "🌊", "erosion": "🍃",
    "genesis_evento": "🧬", "reliquia": "🏺", "alianza": "🤝",
    "evento:geologia": "🌋", "evento:clima": "🌩", "evento:sociedad": "🏘",
    "evento:politica": "⚖️", "evento:economia": "🪙", "evento:ecologia": "🌿",
    "evento:cultura": "🎭", "evento:ciencia": "🔭", "evento:reliquia": "🏺",
    "evento:paradoja": "🌀", "evento:absurdo": "🐐", "evento:cosmos": "☄️",
    "arco:etapa": "📖", "arco:final": "🏁",
    "lider": "👑", "leyenda": "✨", "leyenda_nace": "🌟", "ciudad_cae": "🪦",
    "clima": "🌦", "comercio": "🐪",
}


def es_importante(tipo: str, importancia: int = 0) -> bool:
    if importancia >= 68:
        return True
    return (
        tipo in EVENTOS_IMPORTANTES
        or tipo.startswith("demiurgo:")
        or tipo.startswith("evento:")
        or tipo.startswith("arco:")
    )


def _fallback(ev: dict[str, Any]) -> str:
    if ev.get("titular"):
        return str(ev["titular"]).strip()[:120]
    tipo = ev.get("tipo", "")
    plantilla = _PLANTILLAS.get(tipo)
    if plantilla:
        res = plantilla.format(soberana=cfg.SOBERANA, dios=cfg.DIOS, texto=ev.get("texto", "")).strip()
        return res[:120]
    txt = str(ev.get("texto") or tipo).strip()
    primera = txt.split(".")[0].strip()
    return (primera if 8 <= len(primera) <= 115 else txt[:110]).strip()


_ESQUEMA_TITULAR = {
    "type": "object",
    "properties": {"titular": {"type": "string", "maxLength": 130}},
    "required": ["titular"],
}

_ESQUEMA_INFORME = {
    "type": "object",
    "properties": {"informe": {"type": "string", "maxLength": 900}},
    "required": ["informe"],
}

_RAZONANDO = (
    "okay,", "ok,", "okay ", "first,", "let me", "i need to", "i should",
    "i will", "we need", "the user", "the task", "alright,", "so,",
    "looking at", "based on", "primero,", "necesito ", "veamos",
    "bien,", "vamos a ", "tengo que ",
)
_META = (
    "news headline", "in spanish", "max 12 words", "no periods", "no quotes",
    "titular de", "el titular deberia", "scenario", "given the",
)


def es_razonamiento(texto: str) -> bool:
    t = (texto or "").strip().lower()
    if not t:
        return False
    if t.startswith(_RAZONANDO):
        return True
    return any(m in t[:130] for m in _META)


def titular(ev: dict[str, Any], resumen_mundo: str = "", timeout: int | None = None) -> str:
    """Pide un titular ágil a Ollama local. Si falla o delira, cae al titular propio."""
    global LLAMADAS_LOCALES

    tono = (
        "Tono absolutamente serio de diario para subrayar lo absurdo."
        if ev.get("logica") == "absurda"
        else "Tono evocador y breve."
        if ev.get("logica") == "cosmica"
        else "Tono de cable histórico concreto."
    )
    prompt = (
        f"Año {ev.get('anio', 0)}, Época {ev.get('era', '')}. {resumen_mundo}\n"
        f"Dominio: {ev.get('dominio', ev.get('tipo', ''))}. {tono}\n"
        f"Hecho: {ev.get('texto', '')}\n\n"
        "Escribí UN solo titular de noticiero, máximo 12 palabras, en español limpio, sin punto final."
    )
    cuerpo = json.dumps({
        "model": cfg.MODEL_NARRADOR,
        "prompt": prompt,
        "system": _SISTEMA,
        "stream": False,
        "think": False,
        "format": _ESQUEMA_TITULAR,
        "options": {"num_predict": cfg.NARRAR_MAX_TOKENS, "temperature": 0.92, "top_p": 0.95},
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{cfg.OLLAMA_URL}/api/generate", cuerpo, {"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout or cfg.NARRAR_TIMEOUT) as r:
            data = json.load(r)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return _fallback(ev)

    LLAMADAS_LOCALES += 1
    bruto = data.get("response") or ""
    try:
        texto = json.loads(bruto).get("titular", "")
    except json.JSONDecodeError:
        texto = bruto
    texto = texto.strip().split("\n")[0].strip().strip('"').strip("«»").rstrip(".")
    if (
        not texto
        or len(texto) > 130
        or es_razonamiento(texto)
        or any(c.isalpha() and ord(c) > 0x024F for c in texto)
    ):
        return _fallback(ev)
    return texto


def _barra(pct: float, ancho: int = 10) -> str:
    llenos = max(0, min(ancho, round(pct / 100.0 * ancho)))
    return "█" * llenos + "░" * (ancho - llenos)


def _cabecera(snap: dict[str, Any]) -> list[str]:
    caos = int(round(float(snap.get("caos", 0.5)) * 100))
    return [
        f"🌍 <b>Mundo Ranuk v4</b> · <i>{html.escape(str(snap.get('era', 'Primera Edad')))}</i>",
        f"<i>Año {snap.get('anio', 0)} · civilización {snap.get('civilizacion', 1)}ª · 🌪 caos {caos}% · clima {snap.get('clima', 'despejado')}</i>",
    ]


def parte_del_dia(
    snap: dict[str, Any],
    eventos: list[dict[str, Any]],
    seccion: str = "resumen",
    extra: dict[str, Any] | None = None,
) -> str:
    if seccion == "obras":
        return _parte_obras(snap)
    if seccion == "saber":
        return _parte_saber(snap)
    if seccion == "conflictos":
        return _parte_conflictos(snap, eventos)
    if seccion == "gente":
        return _parte_gente(snap)
    if seccion == "historia":
        return _parte_historia(snap)
    if seccion == "hacedor":
        return parte_hacedor(
            extra.get("aprendido", {}) if extra else {},
            (extra or {}).get("resumen", ""),
            snap,
        )
    if seccion in ("arcos", "eventos"):
        return _parte_arcos_eventos(snap, eventos)
    return _parte_resumen(snap, eventos)


def _parte_resumen(snap: dict[str, Any], eventos: list[dict[str, Any]]) -> str:
    saber = snap.get("indice_saber", 0)
    en_pie = len([e for e in snap.get("edificios", []) if e.get("t") != "ruina"])
    rec = snap.get("recursos") or {}
    lineas = _cabecera(snap) + [
        "",
        f"👥 <b>{snap.get('poblacion', 0)}</b>/{snap.get('techo_poblacion', '?')} hab · "
        f"🏛 <b>{en_pie}</b> obras · 🏙 <b>{sum(1 for l in snap.get('lugares', []) if l.get('ciudad') and not l.get('caida'))}</b> ciudades",
        f"🪙 Oro {int(rec.get('oro', 0))} · 🌾 Comida {int(snap.get('comida', 0))} · 💎 Cristal {int(rec.get('cristal', 0))} · 🏺 {len(snap.get('reliquias', []))} reliquias",
        "",
        f"🙏 Devoción   {_barra(snap.get('devocion', 0))} {snap.get('devocion', 0):.0f}%",
        f"😊 Ánimo      {_barra(snap.get('felicidad', 0))} {snap.get('felicidad', 0):.0f}%",
        f"📚 Saber      {_barra(saber)} {saber:.0f}% <i>({snap.get('nivel_saber', '—')})</i>",
        f"🧬 Eventos inventados por el mundo: <b>{snap.get('eventos_inventados', 0)}</b> · 📖 Arcos activos: <b>{len(snap.get('arcos', []))}</b>",
    ]

    lider = snap.get("lider")
    if lider:
        lineas.append(f"👑 Al mando: <b>{html.escape(lider['nombre'])}</b> <i>({lider['anios']} años)</i>")

    arcos = snap.get("arcos", [])
    if arcos:
        a0 = arcos[0]
        lineas.append(f"📖 Arco en curso: <b>{html.escape(a0['titulo'])}</b> ({a0['etapa']}/{a0['max_etapas']})")

    importantes = [e for e in eventos if es_importante(e.get("tipo", ""), int(e.get("importancia", 0)))][:6]
    if importantes:
        lineas += ["", "━━━━━━━━━━━━━━━━━━━━", "<b>ÚLTIMOS ACONTECIMIENTOS</b>"]
        for e in importantes:
            icono = ICONO_EVENTO.get(e.get("tipo", ""), "✦")
            tit = html.escape(str(e.get("titular") or e.get("texto", ""))[:110])
            lineas.append(f"{icono} <i>año {e.get('anio', 0)}</i> — {tit}")
    else:
        lineas += ["", "<i>El mundo acaba de encenderse; los primeros eventos están brotando.</i>"]
    return "\n".join(lineas)


def _parte_arcos_eventos(snap: dict[str, Any], eventos: list[dict[str, Any]]) -> str:
    lineas = _cabecera(snap) + ["", "📖 <b>ARCOS NARRATIVOS EN CURSO</b>"]
    arcos = snap.get("arcos", [])
    if arcos:
        for a in arcos[:5]:
            lineas.append(
                f"  • <b>{html.escape(a['titulo'])}</b> [{a['dominio']} · {a['etapa']}/{a['max_etapas']}] en {html.escape(a.get('ciudad_foco', '—'))}"
            )
    else:
        lineas.append("  <i>Sin arcos activos en este instante.</i>")

    bps = snap.get("blueprints_inventados", [])
    lineas += ["", f"🧬 <b>EVENTOS AUTO-INVENTADOS ({snap.get('eventos_inventados', len(bps))})</b>"]
    if bps:
        for b in bps[-6:][::-1]:
            lineas.append(
                f"  • <b>{html.escape(b['nombre'])}</b> <i>(gen {b.get('generacion', 1)}, {b.get('logica', '')}, {b.get('origen', '')})</i>"
            )
    else:
        lineas.append("  <i>Aún incubando la primera mutación de eventos.</i>")
    return "\n".join(lineas)


def _parte_obras(snap: dict[str, Any]) -> str:
    cuenta = Counter(e["t"] for e in snap.get("edificios", []))
    en_pie = sum(v for k, v in cuenta.items() if k != "ruina")
    lineas = _cabecera(snap) + ["", f"🏛 <b>{en_pie} obras en pie</b>"]
    for tipo, n in sorted(cuenta.items(), key=lambda kv: -kv[1])[:12]:
        if tipo == "ruina":
            continue
        lineas.append(f"  {ICONO_OBRA.get(tipo, '▫️')} {html.escape(tipo.capitalize()):<14} {n}")
    if cuenta.get("ruina"):
        lineas.append(f"\n🪦 <b>{cuenta['ruina']} en ruinas</b> (de {snap.get('destruidas', 0)} destruidas)")
    ciudades = [l for l in snap.get("lugares", []) if l.get("ciudad") and not l.get("caida")]
    if ciudades:
        lineas += ["", "🏙 <b>Ciudades</b>: " + ", ".join(html.escape(c["nombre"]) for c in ciudades[:8])]
    return "\n".join(lineas)


def _parte_saber(snap: dict[str, Any]) -> str:
    saber = snap.get("indice_saber", 0)
    lineas = _cabecera(snap) + [
        "",
        f"📚 <b>{saber:.0f}%</b> hacia la edad siguiente",
        f"{_barra(saber, 16)}",
        f"Nivel: <b>{snap.get('nivel_saber', '—')}</b> ({snap.get('saber_absoluto', 0):.0f} acumulado)",
    ]
    inventos = snap.get("inventos", [])
    if inventos:
        lineas += ["", f"💡 <b>{len(inventos)} saberes descubiertos</b>"]
        for i in inventos[-8:][::-1]:
            lineas.append(f"  • {html.escape(i)}")
    return "\n".join(lineas)


def _parte_conflictos(snap: dict[str, Any], eventos: list[dict[str, Any]]) -> str:
    lineas = _cabecera(snap) + [
        "",
        f"⚔️ <b>{snap.get('guerras', 0)}</b> guerras · 🌟 <b>{snap.get('edades_doradas', 0)}</b> edades doradas",
        f"🪦 <b>{snap.get('destruidas', 0)}</b> obras destruidas · ☠️ <b>{snap.get('muertes', 0)}</b> muertes · 👶 <b>{snap.get('nacimientos', 0)}</b> nacimientos",
    ]
    duros = [e for e in eventos if e.get("importancia", 0) >= 72][:7]
    if duros:
        lineas += ["", "━━━━━━━━━━━━━━━━━━━━", "<b>HECHOS DE ALTO IMPACTO</b>"]
        for e in duros:
            icono = ICONO_EVENTO.get(e.get("tipo", ""), "•")
            lineas.append(f"{icono} <i>año {e.get('anio', 0)}</i> — {html.escape(str(e.get('texto', ''))[:130])}")
    return "\n".join(lineas)


def parte_hacedor(aprendido: dict[str, Any], resumen: str, snap: dict[str, Any]) -> str:
    lineas = _cabecera(snap) + ["", "🜲 <b>EL HACEDOR</b>", ""]
    if not aprendido:
        lineas.append("<i>Todavía está midiendo el efecto de sus primeras acciones.</i>")
        return "\n".join(lineas)
    ordenado = sorted(aprendido.items(), key=lambda kv: -kv[1]["media"])
    for accion, d in ordenado[:12]:
        flecha = "📈" if d["media"] > 0.03 else "📉" if d["media"] < -0.03 else "➡️"
        lineas.append(f"{flecha} <b>{html.escape(accion)}</b> {d['media']:+.2f} <i>({d['veces']}×)</i>")
    return "\n".join(lineas)


def _parte_historia(snap: dict[str, Any]) -> str:
    from . import cronica
    lineas = _cabecera(snap) + [""]
    lider = snap.get("lider")
    if lider:
        lineas.append(f"👑 <b>Al mando</b>: {html.escape(lider['nombre'])} ({lider['oficio']}, {lider['anios']} años)")
    ciudades = cronica.ciudades_importantes(snap.get("lugares", []))
    if ciudades:
        lineas += ["", "🏙 <b>Ciudades destacadas</b>"]
        for c in ciudades:
            lineas.append(f"  · <b>{html.escape(c['nombre'])}</b> — {c.get('obras', 0)} obras (pico {c.get('pico_obras', 0)})")
    leyendas = snap.get("leyendas", [])
    if leyendas:
        lineas += ["", "✨ <b>Leyendas</b>"]
        for l in leyendas[-5:][::-1]:
            lineas.append(f"  {l['icono']} <b>{html.escape(l['nombre'])} {html.escape(l['titulo'])}</b> (año {l['anio']})")
    reliquias = snap.get("reliquias", [])
    if reliquias:
        lineas += ["", "🏺 <b>Reliquias</b>"]
        for r in reliquias[-5:][::-1]:
            lineas.append(f"  · <b>{html.escape(r['nombre'])}</b> ({r['rareza']}) en {html.escape(r['ubicacion'])}")
    return "\n".join(lineas)


def _parte_gente(snap: dict[str, Any]) -> str:
    oficios = Counter(a["o"] for a in snap.get("agentes", []))
    facciones = Counter(a["f"] for a in snap.get("agentes", []))
    lineas = _cabecera(snap) + ["", f"👥 <b>{snap.get('poblacion', 0)} habitantes</b>", "", "<b>Oficios</b>"]
    for o, n in oficios.most_common(10):
        lineas.append(f"  {n:>3}  {html.escape(o)}")
    lineas += ["", "<b>Facciones</b>"]
    for f, n in facciones.most_common(6):
        lineas.append(f"  {n:>3}  {html.escape(f)}")
    return "\n".join(lineas)


def resumen_ejecutivo(snap: dict[str, Any]) -> str:
    caos = int(round(float(snap.get("caos", 0.5)) * 100))
    return (
        f"Año {snap.get('anio', 0)} · {snap.get('era', 'Primera Edad')} · "
        f"{snap.get('poblacion', 0)} vivos · caos {caos}% · "
        f"devoción {snap.get('devocion', 0):.0f}% · ánimo {snap.get('felicidad', 0):.0f}% · "
        f"{snap.get('eventos_inventados', 0)} eventos inventados · {len(snap.get('arcos', []))} arcos"
    )


def contexto_mundo(snap: dict[str, Any]) -> str:
    inv = ", ".join(snap.get("inventos", [])[-3:]) or "ninguno"
    return (
        f"Población {snap.get('poblacion', 0)}, devoción {snap.get('devocion', 0)}%, "
        f"caos {int(round(float(snap.get('caos', 0.5)) * 100))}%, inventos: {inv}."
    )


_SISTEMA_ANALISTA = f"""Sos el analista de Mundo Ranuk, bajo {cfg.SOBERANA} y {cfg.DIOS}.
Te dan los números reales de la civilización y escribís un informe conciso para Emilio.
Devolvés SOLO este JSON: {{"informe": "..."}}
3 a 5 frases seguidas en español rioplatense, sin listas ni títulos, diciendo qué pasa y por qué."""


def informe_sociedad(contexto: str, timeout: int | None = None) -> str:
    global LLAMADAS_LOCALES
    cuerpo = json.dumps({
        "model": cfg.MODEL_NARRADOR,
        "prompt": contexto + "\n\nEscribí el informe.",
        "system": _SISTEMA_ANALISTA,
        "stream": False,
        "think": False,
        "format": _ESQUEMA_INFORME,
        "options": {"num_predict": 420, "temperature": 0.75},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{cfg.OLLAMA_URL}/api/generate", cuerpo, {"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout or 120) as r:
            data = json.load(r)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return ""
    LLAMADAS_LOCALES += 1
    try:
        texto = json.loads(data.get("response") or "{}").get("informe", "")
    except json.JSONDecodeError:
        texto = data.get("response") or ""
    texto = " ".join(texto.split()).strip()
    if not texto or len(texto) < 40 or es_razonamiento(texto):
        return ""
    return texto


def parte_estadistico(res: dict[str, Any], informe: str = "") -> str:
    if not res:
        return "📊 Todavía no hay historia registrada. Volvé en un rato."
    a = res["actual"]
    flecha = {"sube": "📈", "baja": "📉", "estable": "➡️", "sin datos": "·"}
    t = res["tendencias"]
    lineas = [
        f"📊 <b>Informe de la civilización {res['civilizacion']}ª</b>",
        f"<i>{res['anios']} años registrados · año {a['anio']}</i>",
        "",
        f"{flecha[t['poblacion']]} Población   <b>{a['poblacion']}</b> (pico {res['pico_poblacion']['poblacion']} en año {res['pico_poblacion']['anio']})",
        f"{flecha[t['devocion']]} Devoción    <b>{a['devocion']:.0f}%</b>",
        f"{flecha[t['felicidad']]} Ánimo       <b>{a['felicidad']:.0f}%</b>",
        f"{flecha[t['saber']]} Saber       <b>{a['saber']:.0f}/100</b>",
        f"{flecha[t['obras']]} Obras       <b>{a['obras']}</b> en pie, {a['ruinas']} en ruinas",
        "",
        f"⚔️ {a['guerras']} guerras · 🌟 {a['doradas']} edades doradas · 🏙 {a['ciudades']} ciudades · 💡 {a['inventos']} saberes",
    ]
    if informe:
        lineas += ["", "━━━━━━━━━━━━━━━━━━━━", "<b>CÓMO VA LA SOCIEDAD</b>", html.escape(informe)]
    lineas += ["", f"<i>Gráficos completos: http://localhost:{cfg.PORT}/stats</i>"]
    return "\n".join(lineas)
