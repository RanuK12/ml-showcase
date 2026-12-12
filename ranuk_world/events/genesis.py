"""EventGenesisEngine: motor evolutivo que INVENTA nuevos tipos de eventos y dirige Arcos Narrativos.

El mundo no se limita a un catálogo cerrado:
1. Cruza (crossover) arquetipos existentes para engendrar eventos híbridos permanentes.
2. Muta eventos disparados cambiando su lógica (lógica -> extraña -> absurda -> cósmica).
3. Ancla sucesos reales a ciudades, facciones, reliquias y ciudadanos para crear folclore propio.
4. Opcionalmente consulta a Ollama local (coste $0) para crear blueprints totalmente inéditos.
5. Dirige Arcos Narrativos multi-etapa con ramificación no-determinista.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any

from .. import config as cfg
from ..models import ArcoNarrativo, EventBlueprint, desde_dict
from .blueprints import (
    DOMINIOS,
    _GIROS_EXTRA,
    _REACCIONES_CONTEXTUALES,
    blueprints_semilla,
    sintetizar_evento_combinatorio,
)

_ADJETIVOS_MUTACION = [
    "Invertido", "Luminoso", "Absurdo", "Subterráneo", "Silencioso",
    "Doble", "Cantante", "Errante", "Estelar", "Improbable",
    "Tardío", "Espejado", "Fértil", "Indomable", "Súbito",
    "Fantasma", "Mecánico", "Dorado", "Turquesa", "Irónico",
]

_SUFIJOS_CONTEXTO = [
    "del Mercado", "de las Campanas", "de los Espejos", "del Horizonte",
    "de la Marea Alta", "de las Dos Lunas", "del Reloj Detenido",
    "de la Tarde Larga", "de los Tejados", "de la Semilla Rota",
    "del Eco Breve", "de los Cartógrafos", "de las Brújulas Locas",
]

# --- Concordancia de género y número (español) ---------------------------
_MASC_EN_A = {
    "día", "mapa", "problema", "planeta", "cometa", "clima", "tema", "sistema",
    "idioma", "poema", "drama", "enigma", "dogma", "prisma", "fantasma", "aroma",
    "programa", "dilema", "esquema", "carisma", "cisma", "panorama", "trauma",
    "magma", "plasma", "teorema", "emblema", "síntoma", "diagrama", "tranvía",
}
_FEM_SIN_A = {
    "mano", "flor", "miel", "sal", "luz", "voz", "paz", "cruz", "nube", "fiebre",
    "noche", "tarde", "fuente", "torre", "muerte", "suerte", "llave", "nave", "sangre",
    "piel", "red", "sed", "ley", "grey", "imagen", "calle", "gente", "mente", "lumbre",
    "costumbre", "plebe", "peste", "hambre", "raíz", "raiz", "miel", "carne", "serpiente",
    "tribu", "clave", "base", "fase", "frase", "cumbre", "urbe", "leche", "col", "cal",
}
_FEM_SUFIJOS = ("ción", "sión", "xión", "dad", "tad", "tud", "umbre", "ez", "sis", "itis", "ie")
_MASC_SIN_O = {"sobre", "horizonte", "eclipse", "valle", "puente", "monte", "pacto"}


def _genero_numero(sustantivo: str) -> tuple[str, bool]:
    s = (sustantivo or "").strip().lower()
    plural = len(s) > 3 and s.endswith("s") and not s.endswith(("sis", "itis", "és", "us"))
    base = s[:-1] if plural else s
    if plural and base.endswith("e") and base[:-1].endswith(("ion", "dad", "tad", "tud")):
        base = base[:-2]
    if plural and base.endswith("ione"):
        base = base[:-1]
    if base in _MASC_EN_A or base in _MASC_SIN_O:
        return "m", plural
    if base in _FEM_SIN_A:
        return "f", plural
    if base.endswith("a") or base.endswith("ía"):
        return "f", plural
    if base.endswith(_FEM_SUFIJOS) or base.endswith(("cion", "sion", "ione")):
        return "f", plural
    return "m", plural


def concordar_adjetivo(adjetivo: str, sustantivo: str) -> str:
    """Flexiona un adjetivo (en su forma masculina singular) según el sustantivo."""
    if not adjetivo:
        return adjetivo
    genero, plural = _genero_numero(sustantivo)
    a = adjetivo
    # Llevar a forma base masculina singular
    low = a.lower()
    if low.endswith("os") and len(a) > 3:
        a = a[:-1]
    elif low.endswith("as") and len(a) > 3 and low not in ("turquesas", "fantasmas"):
        a = a[:-2] + "o"
    elif low.endswith("a") and low not in ("turquesa", "fantasma", "cosmopolita") and len(a) > 3 and a[:-1].lower() + "o" in _ADJ_MASC_LOWER:
        a = a[:-1] + "o"
    if genero == "f" and a.lower().endswith("o"):
        a = a[:-1] + "a"
    if plural:
        if a[-1].lower() in "aeiouáéó":
            a = a + "s"
        elif a.lower().endswith("z"):
            a = a[:-1] + "ces"
        else:
            a = a + "es"
    return a


_ADJ_MASC_LOWER = {a.lower() for a in _ADJETIVOS_MUTACION}
_ADJ_FORMAS: dict[str, str] = {}
for _adj in _ADJETIVOS_MUTACION:
    _l = _adj.lower()
    _ADJ_FORMAS[_l] = _adj
    if _l.endswith("o"):
        _ADJ_FORMAS[_l[:-1] + "a"] = _adj
        _ADJ_FORMAS[_l + "s"] = _adj
        _ADJ_FORMAS[_l[:-1] + "as"] = _adj


def corregir_concordancia(nombre: str) -> str:
    """Corrige «Sinfonía Mecánico» → «Sinfonía Mecánica» y «(Espejado)» tras un
    sustantivo femenino. Se basa en el primer sustantivo del nombre."""
    if not nombre:
        return nombre
    palabras = re.findall(r"[A-Za-zÁÉÍÓÚáéíóúÑñüÜ]+", nombre)
    if not palabras:
        return nombre
    nucleo = palabras[0]

    def _rep(m: re.Match) -> str:
        palabra = m.group(0)
        base = _ADJ_FORMAS.get(palabra.lower())
        if not base or palabra == nucleo:
            return palabra
        return concordar_adjetivo(base, nucleo)

    patron = r"\b(" + "|".join(sorted((re.escape(k) for k in _ADJ_FORMAS), key=len, reverse=True)) + r")\b"
    # Sólo corrige adjetivos que siguen inmediatamente al núcleo o van entre paréntesis
    out = re.sub(r"^(\W*" + re.escape(nucleo) + r"\s+)(\w+)",
                 lambda m: m.group(1) + re.sub(patron, _rep, m.group(2), flags=re.I), nombre, count=1)
    out = re.sub(r"\(([^)]*)\)", lambda m: "(" + re.sub(patron, _rep, m.group(1), flags=re.I) + ")", out)
    return out


def _corregir_blueprint(bp: EventBlueprint) -> None:
    nuevo = corregir_concordancia(bp.nombre)
    if nuevo != bp.nombre:
        viejo = bp.nombre
        bp.nombre = nuevo
        bp.plantillas = [p.replace(viejo, nuevo) for p in (bp.plantillas or [])]
        bp.titulares = [t.replace(viejo, nuevo) for t in (bp.titulares or [])]


_SOBRE_TODOS = [
    "comida", "madera", "piedra", "metal", "cristal", "oro",
    "felicidad", "fe", "energia", "conocimiento", "salud",
    "caos", "estabilidad", "cultura", "fecundidad",
]


def _limpiar_nombre_evento(nombre: str, max_len: int = 44) -> str:
    """Quita placeholders literales, paréntesis repetidos y recorta en borde de palabra."""
    s = re.sub(r"\{[a-z_]+\}", "", str(nombre or ""), flags=re.I)
    s = re.sub(r"\s*\([^)]*\)", "", s)
    s = " ".join(s.split()).strip(" ,;:-")
    if len(s) > max_len:
        partes = s[:max_len].split(" ")[:-1] or [s[:max_len]]
    else:
        partes = s.split(" ")
    while len(partes) > 1 and partes[-1].lower() in ("de", "del", "en", "la", "el", "los", "las", "un", "una", "y", "con", "por"):
        partes.pop()
    return " ".join(partes).strip(" ,;:-")

_ESQUEMA_BLUEPRINT_LLM = {
    "type": "object",
    "properties": {
        "nombre": {"type": "string", "maxLength": 64},
        "dominio": {"type": "string", "enum": sorted(DOMINIOS.keys())},
        "logica": {"type": "string", "enum": ["logica", "extranha", "absurda", "cosmica"]},
        "plantilla": {"type": "string", "maxLength": 240},
        "titular": {"type": "string", "maxLength": 90},
        "sobre": {"type": "string", "enum": _SOBRE_TODOS},
        "signo": {"type": "string", "enum": ["sube", "baja"]},
        "fuerza": {"type": "integer", "minimum": 1, "maximum": 3},
        "importancia": {"type": "integer", "minimum": 55, "maximum": 95},
    },
    "required": ["nombre", "dominio", "logica", "plantilla", "titular", "sobre", "signo"],
}

_PROMPT_GENESIS_LLM = (
    "Sos el generador evolutivo de acontecimientos de Mundo Ranuk, bajo Emilio y Ranukita. "
    "Inventá UN tipo de evento totalmente inédito (puede ser histórico, ecológico, económico, "
    "científico, paradójico, cósmico o deliciosamente absurdo con humor seco) inspirado en "
    "el estado actual del mundo. Usá {ciudad}, {faccion} y {agente} en la plantilla. "
    "Respondé SOLO con el JSON pedido, en español limpio."
)

# Etapas ramificadas posibles para cualquier ArcoNarrativo
_RAMAS_ARCO: dict[str, list[tuple[str, str, list[dict[str, Any]]]]] = {
    "escalada": [
        ("La tensión alrededor de «{titulo}» se propaga desde {ciudad}; {faccion} moviliza recursos y promete respuestas antes del próximo cambio de luna.", "Escalada", [{"sobre": "caos", "signo": 1, "fuerza": 1}, {"sobre": "oro", "signo": -1, "fuerza": 1}]),
        ("Nuevos testimonios en {ciudad} amplifican «{titulo}»: {agente} lidera una expedición para ir hasta la raíz del fenómeno.", "Expedición", [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "energia", "signo": -1, "fuerza": 1}]),
    ],
    "giro": [
        ("Giro inesperado en «{titulo}»: lo que parecía una amenaza en {ciudad} resulta abrir una oportunidad comercial insospechada para {faccion}.", "Giro inesperado", [{"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
        ("Un hallazgo fortuito de {agente} da vuelta todo lo que se creía sobre «{titulo}» en {ciudad}, uniendo a antiguos rivales.", "Revelación", [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "diplomacia", "signo": 1, "fuerza": 2}]),
    ],
    "absurdo": [
        ("Desvío delirante en «{titulo}»: en {ciudad} el debate deriva en una competencia oficial de sombreros y cánticos que nadie sabe cómo comenzó pero calma los ánimos.", "Desvío absurdo", [{"sobre": "felicidad", "signo": 1, "fuerza": 3}, {"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}]),
        ("En un giro sin lógica aparente de «{titulo}», un animal callejero de {ciudad} resuelve la disputa mejor que el consejo y es premiado con ración vitalicia.", "Resolución insólita", [{"sobre": "estabilidad", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
    ],
    "climax_triunfo": [
        ("Desenlace luminoso de «{titulo}»: {ciudad} transforma la experiencia en sabiduría duradera y celebra un pacto recordado por generaciones.", "Triunfo", [{"sobre": "conocimiento", "signo": 1, "fuerza": 3}, {"sobre": "felicidad", "signo": 1, "fuerza": 3}, {"sobre": "cultura", "signo": 1, "fuerza": 2}]),
        ("«{titulo}» culmina con gloria en {ciudad}: nace una reliquia conmemorativa y {faccion} fortalece su prestigio en todo el continente.", "Legado", [{"sobre": "reliquia", "signo": 1, "fuerza": 1}, {"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "fe", "signo": 1, "fuerza": 2}]),
    ],
    "climax_mutacion": [
        ("«{titulo}» no termina sino que MUTA en {ciudad}: su energía residual engendra un fenómeno nuevo que pasa a formar parte permanente de las leyes de este mundo.", "Mutación del mundo", [{"sobre": "caos", "signo": 1, "fuerza": 2}, {"sobre": "cristal", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
    ],
    "climax_tragedia": [
        ("«{titulo}» se cierra con sabor amargo en {ciudad}: el agotamiento obliga a reconstruir y a jurar prudencia ante el azar.", "Cicatriz histórica", [{"sobre": "estabilidad", "signo": -1, "fuerza": 1}, {"sobre": "comida", "signo": -1, "fuerza": 1}, {"sobre": "fe", "signo": 1, "fuerza": 2}]),
    ],
}


class EventGenesisEngine:
    """Gestiona el catálogo evolutivo de blueprints, la auto-creación y los arcos narrativos."""

    def __init__(self, blueprints: list[EventBlueprint] | None = None):
        self.blueprints: dict[str, EventBlueprint] = {}
        for bp in (blueprints if blueprints is not None else blueprints_semilla()):
            self.blueprints[bp.id] = bp
        self.arcos: list[ArcoNarrativo] = []
        self.arcos_resueltos: list[dict[str, Any]] = []
        self._capitulos_ia: dict[str, dict[str, str]] = {}
        self.eventos_inventados_total: int = sum(
            1 for bp in self.blueprints.values() if bp.generacion > 0
        )
        self._seq_id = 1

    def siguiente_id(self, prefijo: str) -> str:
        self._seq_id += 1
        return f"{prefijo}_{self._seq_id}"

    # ---------- Selección y realización de eventos ----------

    def generar_evento(
        self,
        rng: Any,
        ctx: dict[str, Any],
        caos: float = 0.5,
        dominio: str | None = None,
        forzar_absurdo: bool = False,
    ) -> dict[str, Any]:
        """Genera un evento vivo: mezcla catálogo evolutivo (incluidos inventados) y matriz combinatoria."""
        # 78% matriz combinatoria (>150k combos), 22% blueprints evolutivos (incluyendo auto-inventados)
        usar_comb = (rng.random() < 0.78) if not dominio else (rng.random() < 0.65)
        if usar_comb:
            return sintetizar_evento_combinatorio(
                rng, ctx, dominio=dominio, forzar_absurdo=forzar_absurdo
            )

        candidatos = list(self.blueprints.values())
        if forzar_absurdo:
            sub = [b for b in candidatos if b.logica in ("absurda", "cosmica") or b.dominio in ("absurdo", "paradoja")]
            if sub:
                candidatos = sub
        elif dominio:
            sub = [b for b in candidatos if b.dominio == dominio]
            if sub:
                candidatos = sub

        pesos: list[float] = []
        for bp in candidatos:
            w = max(0.15, float(bp.peso))
            # Premiar eventos nuevos / poco disparados para evitar repetición
            w /= (1.0 + bp.veces_disparado * 0.45)
            if bp.generacion > 0:
                w *= 1.55  # que los eventos auto-creados realmente cobren vida
            if bp.logica in ("absurda", "cosmica"):
                w *= (0.45 + caos * 1.45)
            elif bp.logica == "extranha":
                w *= (0.7 + caos * 0.8)
            pesos.append(w)

        elegido: EventBlueprint = rng.choices(candidatos, weights=pesos, k=1)[0]
        elegido.veces_disparado += 1
        return self.realizar_blueprint(elegido, rng, ctx)

    def realizar_blueprint(
        self, bp: EventBlueprint, rng: Any, ctx: dict[str, Any]
    ) -> dict[str, Any]:
        fmt = {
            "ciudad": ctx.get("ciudad", "la aldea"),
            "faccion": ctx.get("faccion", "Fieles de Ranukita"),
            "otra_faccion": ctx.get("otra_faccion", "los viajeros"),
            "agente": ctx.get("agente", "un aldeano"),
            "reliquia": ctx.get("reliquia", "una reliquia antigua"),
        }
        plantilla = rng.choice(bp.plantillas) if bp.plantillas else f"Sucede {bp.nombre} en {{ciudad}}."
        titular_tpl = rng.choice(bp.titulares) if bp.titulares else bp.nombre
        try:
            texto = plantilla.format(**fmt)
        except Exception:
            texto = f"{bp.nombre} sacude a {fmt['ciudad']}."
        if bp.veces_disparado > 1:
            reac = rng.choice(_REACCIONES_CONTEXTUALES).format(**fmt)
            giro = rng.choice(_GIROS_EXTRA)
            texto = f"{texto} {reac}" + (f" {giro}" if giro else "")
        try:
            titular = titular_tpl.format(**fmt)
        except Exception:
            titular = bp.nombre

        return {
            "id": bp.id,
            "blueprint_id": bp.id,
            "nombre": bp.nombre,
            "dominio": bp.dominio,
            "logica": bp.logica,
            "importancia": bp.importancia,
            "color": bp.color,
            "icono": bp.icono,
            "vector_tipo": bp.vector_tipo,
            "titular": titular,
            "texto": texto,
            "efectos": [dict(e) for e in bp.efectos],
            "cadena_posible": list(bp.cadena_posible),
            "puede_iniciar_arco": bp.puede_iniciar_arco,
            "generacion": bp.generacion,
            "origen": bp.origen,
        }

    # ---------- Auto-Creación y Evolución de Nuevos Eventos ----------

    def forjar_nuevo_blueprint(
        self,
        rng: Any,
        ctx: dict[str, Any],
        anio: int,
        modo: str = "auto",
    ) -> EventBlueprint:
        """El mundo INVENTA un nuevo arquetipo de evento y lo añade permanentemente al catálogo."""
        if modo == "auto":
            modo = rng.choices(["cruce", "mutacion", "contexto"], weights=[0.45, 0.30, 0.25], k=1)[0]

        lista = list(self.blueprints.values())
        if modo == "cruce" and len(lista) >= 2:
            bp = self._forjar_cruce(rng, lista, ctx, anio)
        elif modo == "mutacion" and lista:
            bp = self._forjar_mutacion(rng, lista, ctx, anio)
        else:
            bp = self._forjar_contexto(rng, ctx, anio)

        self.blueprints[bp.id] = bp
        self.eventos_inventados_total += 1
        # Evitar crecimiento infinito sin control: podar los muy viejos/poco usados si superan 260
        if len(self.blueprints) > 260:
            inventados = [b for b in self.blueprints.values() if b.generacion > 0]
            inventados.sort(key=lambda b: (b.creado_en_anio, b.veces_disparado))
            for viejo in inventados[:20]:
                self.blueprints.pop(viejo.id, None)
        return bp

    def _forjar_cruce(
        self, rng: Any, lista: list[EventBlueprint], ctx: dict[str, Any], anio: int
    ) -> EventBlueprint:
        a = rng.choice(lista)
        otros = [b for b in lista if b.dominio != a.dominio] or lista
        b = rng.choice(otros)

        base_a = _limpiar_nombre_evento(a.nombre, 34)
        base_b = _limpiar_nombre_evento(b.nombre, 34)
        pal_a = [p for p in re.findall(r"[A-Za-zÁÉÍÓÚáéíóúÑñüÜ]+", base_a) if len(p) > 2] or ["Prodigio"]
        pal_b = [p for p in re.findall(r"[A-Za-zÁÉÍÓÚáéíóúÑñüÜ]+", base_b) if len(p) > 2] or ["Horizonte"]
        nombre = _limpiar_nombre_evento(f"{pal_a[0]} {concordar_adjetivo(rng.choice(_ADJETIVOS_MUTACION), pal_a[0])} de {pal_b[-1]}", 52)
        dominio = rng.choice([a.dominio, b.dominio])
        # Mezclar lógicas: si uno es absurdo o cósmico, el hijo hereda rareza
        logicas = [a.logica, b.logica]
        logica = (
            "absurda" if "absurda" in logicas
            else "cosmica" if "cosmica" in logicas
            else "extranha" if rng.random() < 0.5
            else "logica"
        )
        efectos = (a.efectos[:1] + b.efectos[:1]) or [{"sobre": rng.choice(_SOBRE_TODOS), "signo": 1, "fuerza": 2}]
        # Mutación aleatoria de un tercer efecto
        if rng.random() < 0.55:
            efectos.append({
                "sobre": rng.choice(_SOBRE_TODOS),
                "signo": rng.choice([1, -1]),
                "fuerza": rng.randint(1, 2),
            })
        dom_meta = DOMINIOS[dominio]
        bp_id = f"gen_cruce_{anio}_{rng.randrange(1000, 9999)}"
        plantillas = [
            f"Un fenómeno híbrido inédito —{nombre}— brota en {{ciudad}}, combinando rastros de {base_a.lower()} con {base_b.lower()}; {{faccion}} intenta comprender sus efectos.",
            f"Contra todo pronóstico, {{ciudad}} presencia el primer caso registrado de «{nombre}»; {{agente}} documenta cómo altera la vida cotidiana.",
        ]
        titulares = [
            f"Fenómeno inédito: {nombre} en {{ciudad}}",
            f"{nombre} sorprende a {{ciudad}}",
        ]
        return EventBlueprint(
            id=bp_id,
            nombre=nombre,
            dominio=dominio,
            logica=logica,
            peso=1.25,
            importancia=min(84, max(68, int((a.importancia + b.importancia) * 0.5) + rng.randint(-2, 4))),
            color=dom_meta["color"],
            icono=dom_meta["icono"],
            vector_tipo=dom_meta["vector"],
            plantillas=plantillas,
            titulares=titulares,
            efectos=efectos,
            puede_iniciar_arco=rng.random() < 0.45,
            generacion=max(a.generacion, b.generacion) + 1,
            padres=[a.id, b.id],
            creado_en_anio=anio,
            origen="cruce",
        )

    def _forjar_mutacion(
        self, rng: Any, lista: list[EventBlueprint], ctx: dict[str, Any], anio: int
    ) -> EventBlueprint:
        padre = rng.choice(lista)
        adj = rng.choice(_ADJETIVOS_MUTACION)
        base_padre = _limpiar_nombre_evento(padre.nombre, 34) or "Fenómeno"
        nucleo = (re.findall(r"[A-Za-zÁÉÍÓÚáéíóúÑñüÜ]+", base_padre) or ["Fenómeno"])[0]
        adj = concordar_adjetivo(adj, nucleo)
        nombre = f"{base_padre} ({adj})"
        escala_logica = ["logica", "extranha", "absurda", "cosmica"]
        idx = escala_logica.index(padre.logica) if padre.logica in escala_logica else 0
        nueva_logica = escala_logica[(idx + rng.choice([1, 1, 2])) % len(escala_logica)]
        dom = padre.dominio if rng.random() < 0.6 else rng.choice(["paradoja", "absurdo", "cosmos", padre.dominio])
        dom_meta = DOMINIOS[dom]

        efectos = []
        for ef in padre.efectos[:2]:
            ef_m = dict(ef)
            if rng.random() < 0.45:
                ef_m["signo"] = -int(ef_m.get("signo", 1))
            ef_m["fuerza"] = max(1, min(3, int(ef_m.get("fuerza", 1)) + rng.choice([0, 1])))
            efectos.append(ef_m)
        if not efectos:
            efectos.append({"sobre": rng.choice(_SOBRE_TODOS), "signo": 1, "fuerza": 2})

        bp_id = f"gen_mut_{anio}_{rng.randrange(1000, 9999)}"
        plantillas = [
            f"Una variante mutada de {base_padre.lower()} —bautizada «{nombre}»— irrumpe en {{ciudad}} con consecuencias que nadie había previsto.",
            f"El mundo reescribe sus propias reglas en {{ciudad}}: aparece «{nombre}», obligando a {{faccion}} a improvisar sobre la marcha.",
        ]
        return EventBlueprint(
            id=bp_id,
            nombre=nombre,
            dominio=dom,
            logica=nueva_logica,
            peso=1.2,
            importancia=min(85, max(68, padre.importancia + rng.randint(-2, 5))),
            color=dom_meta["color"],
            icono=dom_meta["icono"],
            vector_tipo=dom_meta["vector"],
            plantillas=plantillas,
            titulares=[f"Mutación del mundo: {nombre} en {{ciudad}}"],
            efectos=efectos,
            puede_iniciar_arco=rng.random() < 0.5,
            generacion=padre.generacion + 1,
            padres=[padre.id],
            creado_en_anio=anio,
            origen="mutacion",
        )

    def _forjar_contexto(
        self, rng: Any, ctx: dict[str, Any], anio: int
    ) -> EventBlueprint:
        ciudad = ctx.get("ciudad", "Ranuk")
        faccion = ctx.get("faccion", "Fieles de Ranukita")
        agente = ctx.get("agente", "un cronista")
        dom = rng.choice(list(DOMINIOS.keys()))
        logica = "absurda" if dom == "absurdo" else "cosmica" if dom == "cosmos" else rng.choice(["logica", "extranha", "absurda"])
        dom_meta = DOMINIOS[dom]

        raices = ["Síndrome", "Prodigio", "Revuelta", "Misterio", "Pacto", "Fiebre", "Paradoja", "Carnaval", "Eclipse", "Invención"]
        nombre = f"{rng.choice(raices)} {rng.choice(_SUFIJOS_CONTEXTO)}"
        sobre1 = rng.choice(_SOBRE_TODOS)
        sobre2 = rng.choice(_SOBRE_TODOS)
        signo1 = rng.choice([1, 1, -1])
        efectos = [
            {"sobre": sobre1, "signo": signo1, "fuerza": rng.randint(1, 3)},
            {"sobre": sobre2, "signo": rng.choice([1, -1]), "fuerza": rng.randint(1, 2)},
        ]
        bp_id = f"gen_ctx_{anio}_{rng.randrange(1000, 9999)}"
        plantillas = [
            f"Nacido de la historia propia de {ciudad}, estalla «{nombre}»: {agente} y {faccion} descubren que altera {sobre1} y {sobre2} en toda la comarca.",
            f"«{nombre}» se vuelve fenómeno recurrente en {{ciudad}}, originado por la memoria acumulada de {ciudad} y el temperamento de {{faccion}}.",
        ]
        return EventBlueprint(
            id=bp_id,
            nombre=nombre,
            dominio=dom,
            logica=logica,
            peso=1.3,
            importancia=rng.randint(70, 84),
            color=dom_meta["color"],
            icono=dom_meta["icono"],
            vector_tipo=dom_meta["vector"],
            plantillas=plantillas,
            titulares=[f"Nuevo fenómeno propio del mundo: {nombre}"],
            efectos=efectos,
            puede_iniciar_arco=rng.random() < 0.5,
            generacion=1,
            padres=[f"ciudad:{ciudad}"],
            creado_en_anio=anio,
            origen="contexto",
        )

    def forjar_con_llm(self, snap: dict[str, Any], anio: int, timeout: int = 35) -> EventBlueprint | None:
        """Invoca Ollama local (coste $0) para inventar un EventBlueprint completamente original."""
        ciudades = [l["nombre"] for l in snap.get("lugares", []) if l.get("ciudad")][:5]
        facciones = [g["nombre"] for g in snap.get("gremios", [])][:5]
        prompt = (
            f"Año {anio}, Época {snap.get('era', 'Primera Edad')}, población {snap.get('poblacion', 0)}, "
            f"caos {int(snap.get('caos', 0.5) * 100)}%, clima {snap.get('clima', 'despejado')}.\n"
            f"Ciudades: {', '.join(ciudades) or 'aldea inicial'}.\n"
            f"Facciones: {', '.join(facciones) or 'Fieles de Ranukita'}.\n"
            "Inventá UN tipo de evento totalmente nuevo (lógico, extraño, absurdo o cósmico). Solo JSON."
        )
        cuerpo = json.dumps({
            "model": cfg.MODEL_NARRADOR,
            "prompt": prompt,
            "system": _PROMPT_GENESIS_LLM,
            "stream": False,
            "think": False,
            "format": _ESQUEMA_BLUEPRINT_LLM,
            "options": {"num_predict": 220, "temperature": 1.05, "top_p": 0.95},
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{cfg.OLLAMA_URL}/api/generate", cuerpo, {"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.load(r)
            item = json.loads(data.get("response") or "{}")
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
            return None

        nombre = str(item.get("nombre") or "").strip()[:60]
        plantilla = str(item.get("plantilla") or "").strip()[:240]
        titular = str(item.get("titular") or nombre).strip()[:90]
        dom = str(item.get("dominio") or "absurdo").strip().lower()
        logica = str(item.get("logica") or "extranha").strip().lower()
        sobre = str(item.get("sobre") or "cultura").strip().lower()
        signo = 1 if str(item.get("signo") or "sube").lower() != "baja" else -1
        fuerza = max(1, min(3, int(item.get("fuerza") or 2)))
        imp = max(55, min(95, int(item.get("importancia") or 76)))

        if len(nombre) < 4 or len(plantilla) < 16 or dom not in DOMINIOS:
            return None
        # Rechazar fugas de caracteres no latinos
        if any(c.isalpha() and ord(c) > 0x024F for c in nombre + plantilla):
            return None
        if sobre not in _SOBRE_TODOS:
            sobre = "cultura"
        dom_meta = DOMINIOS[dom]
        bp = EventBlueprint(
            id=f"gen_llm_{anio}_{abs(hash(nombre)) % 100000}",
            nombre=nombre,
            dominio=dom,
            logica=logica if logica in ("logica", "extranha", "absurda", "cosmica") else "extranha",
            peso=1.45,
            importancia=imp,
            color=dom_meta["color"],
            icono=dom_meta["icono"],
            vector_tipo=dom_meta["vector"],
            plantillas=[plantilla],
            titulares=[titular],
            efectos=[{"sobre": sobre, "signo": signo, "fuerza": fuerza}],
            puede_iniciar_arco=True,
            generacion=1,
            padres=["ollama_local"],
            creado_en_anio=anio,
            origen="llm",
        )
        self.blueprints[bp.id] = bp
        self.eventos_inventados_total += 1
        return bp

    # ---------- Arcos Narrativos Multi-Etapa ----------

    def iniciar_arco(
        self,
        evento: dict[str, Any],
        rng: Any,
        ctx: dict[str, Any],
        tick: int,
    ) -> ArcoNarrativo | None:
        activos = [a for a in self.arcos if a.estado == "activo"]
        if len(activos) >= cfg.MAX_ARCOS_ACTIVOS:
            return None
        arco = ArcoNarrativo(
            id=self.siguiente_id("arco"),
            titulo=evento.get("nombre", "Crónica Sin Nombre"),
            dominio=evento.get("dominio", "sociedad"),
            logica=evento.get("logica", "logica"),
            etapa=1,
            max_etapas=rng.randint(3, 5),
            estado="activo",
            ciudad_foco=ctx.get("ciudad", ""),
            faccion_foco=ctx.get("faccion", ""),
            protagonista=ctx.get("agente", ""),
            x=float(ctx.get("x", 32.0)),
            y=float(ctx.get("y", 20.0)),
            color=evento.get("color", "#9b7dff"),
            proximo_tick=tick + rng.randint(7, 16),
            tension=round(rng.uniform(0.35, 0.75), 2),
            historial=[evento.get("texto", "")[:160]],
            blueprint_origen=evento.get("id", ""),
        )
        self.arcos.append(arco)
        return arco

    def avanzar_arcos(
        self, rng: Any, ctx: dict[str, Any], tick: int, anio: int, caos: float
    ) -> list[dict[str, Any]]:
        """Avanza arcos activos cuando llega su tick; produce eventos de etapa y mutaciones."""
        generados: list[dict[str, Any]] = []
        for arco in list(self.arcos):
            if arco.estado != "activo" or tick < arco.proximo_tick:
                continue
            arco.etapa += 1
            fmt = {
                "titulo": arco.titulo,
                "ciudad": arco.ciudad_foco or ctx.get("ciudad", "la aldea"),
                "faccion": arco.faccion_foco or ctx.get("faccion", "Fieles de Ranukita"),
                "agente": arco.protagonista or ctx.get("agente", "un habitante"),
            }
            es_final = arco.etapa >= arco.max_etapas
            if es_final:
                rama = rng.choices(
                    ["climax_triunfo", "climax_mutacion", "climax_tragedia"],
                    weights=[0.45, 0.30 + caos * 0.4, 0.25],
                    k=1,
                )[0]
                arco.estado = "mutado" if rama == "climax_mutacion" else "resuelto"
            else:
                rama = rng.choices(
                    ["escalada", "giro", "absurdo"],
                    weights=[0.42, 0.33, 0.25 + caos * 0.45],
                    k=1,
                )[0]
                arco.proximo_tick = tick + rng.randint(8, 18)

            plantilla, etiqueta_rama, efectos = rng.choice(_RAMAS_ARCO[rama])
            cap_ia = self._capitulos_ia.pop(arco.id, None)
            if cap_ia and cap_ia.get("texto"):
                texto = cap_ia["texto"]
                etiqueta_rama = cap_ia.get("etiqueta") or etiqueta_rama
                titular_ev = cap_ia.get("titular") or f"[{etiqueta_rama}] {arco.titulo} ({arco.etapa}/{arco.max_etapas})"
            else:
                texto = plantilla.format(**fmt)
                titular_ev = f"[{etiqueta_rama}] {arco.titulo} ({arco.etapa}/{arco.max_etapas})"
            arco.historial.append(texto[:160])

            # Si el clímax muta el mundo, forjar un nuevo blueprint permanente como legado
            nuevo_bp = None
            if rama == "climax_mutacion":
                nuevo_bp = self.forjar_nuevo_blueprint(rng, {**ctx, "ciudad": fmt["ciudad"]}, anio, modo="mutacion")
                texto += f" El mundo incorpora un nuevo fenómeno: «{nuevo_bp.nombre}»."

            ev = {
                "id": f"{arco.id}_e{arco.etapa}",
                "arco_id": arco.id,
                "nombre": f"{arco.titulo} · {etiqueta_rama}",
                "dominio": arco.dominio,
                "logica": "absurda" if rama == "absurdo" else arco.logica,
                "importancia": 84 if es_final else 72,
                "color": arco.color,
                "icono": DOMINIOS.get(arco.dominio, {}).get("icono", "spark"),
                "vector_tipo": "arco",
                "titular": titular_ev,
                "texto": texto,
                "efectos": [dict(e) for e in efectos],
                "x": arco.x,
                "y": arco.y,
                "es_arco": True,
                "arco_final": es_final,
                "nuevo_blueprint": nuevo_bp.to_dict() if nuevo_bp else None,
            }
            generados.append(ev)

            if es_final:
                self.arcos_resueltos.append({
                    "id": arco.id,
                    "titulo": arco.titulo,
                    "dominio": arco.dominio,
                    "etapas": arco.etapa,
                    "estado": arco.estado,
                    "anio_fin": anio,
                    "ciudad": fmt["ciudad"],
                    "resumen": texto[:140],
                })
                del self.arcos_resueltos[:-20]

        self.arcos = [a for a in self.arcos if a.estado == "activo"]
        return generados

    # ---------- Serialización ----------

    def to_dict(self) -> dict[str, Any]:
        # Persistir blueprints inventados + contadores de disparos de los base
        inventados = [bp.to_dict() for bp in self.blueprints.values() if bp.generacion > 0]
        conteos = {bid: bp.veces_disparado for bid, bp in self.blueprints.items() if bp.veces_disparado > 0}
        return {
            "inventados": inventados,
            "conteos": conteos,
            "arcos": [a.__dict__ for a in self.arcos],
            "arcos_resueltos": self.arcos_resueltos[-20:],
            "eventos_inventados_total": self.eventos_inventados_total,
            "seq_id": self._seq_id,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any] | None) -> "EventGenesisEngine":
        eng = cls()
        if not d:
            return eng
        for item in d.get("inventados", []):
            try:
                bp = desde_dict(EventBlueprint, item)
                _corregir_blueprint(bp)
                eng.blueprints[bp.id] = bp
            except Exception:
                continue
        for bid, n in (d.get("conteos") or {}).items():
            if bid in eng.blueprints:
                eng.blueprints[bid].veces_disparado = int(n)
        for a in d.get("arcos", []):
            try:
                arco = desde_dict(ArcoNarrativo, a)
                arco.titulo = corregir_concordancia(arco.titulo)
                eng.arcos.append(arco)
            except Exception:
                continue
        eng.arcos_resueltos = list(d.get("arcos_resueltos", []))[-20:]
        eng.eventos_inventados_total = int(
            d.get("eventos_inventados_total", sum(1 for b in eng.blueprints.values() if b.generacion > 0))
        )
        eng._seq_id = int(d.get("seq_id", 1))
        return eng
