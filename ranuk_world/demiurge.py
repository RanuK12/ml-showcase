"""El Demiurgo: agente local que supervisa el mundo y lo hace evolucionar.

Cada cierto tiempo mira el estado real de la civilizacion y decide intervenir:
inventa cosas que no estaban en ninguna tabla, dicta leyes, funda gremios,
bautiza parajes, bendice o castiga. Corre en Ollama local: 0.00 USD.

El modelo NO toca el mundo directo. Devuelve acciones, el mundo las valida y
las aplica (ver Mundo.aplicar). Un 3B se equivoca seguido: todo se filtra.
"""
from __future__ import annotations

import json
import random
import re
import urllib.error
import urllib.request
from typing import Any

from . import config as cfg, creador_procedural

# El modelo devuelve siempre {accion, valor, detalle}: un solo campo de contenido,
# asi no puede equivocarse de campo. Aca se traduce al argumento que espera el mundo.
ACCIONES_VALIDAS = {
    "inventar":       ("nombre", None),
    "promulgar":      ("texto", None),
    "fundar_gremio":  ("nombre", "proposito"),
    "nuevo_oficio":   ("nombre", None),
    "bautizar_lugar": ("nombre", None),
    "bendecir":       ("motivo", None),
    "castigar":       ("motivo", None),
    "presagio":       ("texto", None),
    "nombrar_era":    ("nombre", None),
    # poderes sobre la tierra: cambian el mapa de verdad
    "catastrofe":     ("nombre", "motivo"),
    "fundar_ciudad":  ("nombre", None),
    # crear cosas que no estan en ninguna lista
    "crear_estructura": ("nombre", "descripcion"),  # estilo via CAMPOS_EFECTO
    "crear_maravilla":  ("nombre", "descripcion"),
    "promulgar_ley_avanzada": ("texto", None),
    "crear_fenomeno":   ("nombre", "descripcion"),
    "crear_criatura":   ("nombre", "descripcion"),
    # ayudarlos a crecer: sin esto el Hacedor solo sabia castigar
    "restaurar":        ("motivo", None),
    "expandir_ciudad":  ("nombre", None),
    "iluminar":         ("motivo", None),
    "multiplicar":      ("motivo", None),
}

CONDUCTAS = ("manada", "rebano", "solitaria", "acechante", "caza",
             "arraigada", "hibernacion", "simbiosis", "acuatica")

# campos extra que solo usan las acciones de crear: definen el efecto mecanico
CAMPOS_EFECTO = ("sobre", "signo", "fuerza", "conducta", "estilo")
SOBRE = ("fe", "felicidad", "energia", "conocimiento", "comida",
         "fecundidad", "mortalidad")

# lo unico que el Hacedor NO elige: que catastrofes existen (cada una toca el mapa)
CATASTROFES = ("terremoto", "incendio", "inundacion", "sequia", "erupcion",
               "bosque", "vergel")

# Gramatica forzada: sin esto un 3b devuelve "{}" la mitad de las veces (medido 2/4).
ESQUEMA = {
    "type": "object",
    "properties": {
        "acciones": {
            "type": "array", "minItems": 1, "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "accion": {"type": "string", "enum": sorted(ACCIONES_VALIDAS)},
                    "valor": {"type": "string", "maxLength": 140},
                    "detalle": {"type": "string", "maxLength": 140},
                    "sobre": {"type": "string", "enum": list(SOBRE)},
                    "signo": {"type": "string", "enum": ["sube", "baja"]},
                    "fuerza": {"type": "integer", "minimum": 1, "maximum": 3},
                    "conducta": {"type": "string", "enum": list(CONDUCTAS)},
                    "estilo": {"type": "string", "maxLength": 24},
                },
                "required": ["accion", "valor"],
            },
        }
    },
    "required": ["acciones"],
}

_SISTEMA = f"""Sos el HACEDOR del mundo: el que da forma a lo que sucede. Servís a {cfg.SOBERANA},
que es la ley suprema, y por encima de todo está {cfg.DIOS}, el dios creador.

No narrás: hacés. Levantás ciudades, hundís tierra bajo el agua, hacés crecer bosques
donde había desierto, inventás saberes, fundás órdenes y castigás pueblos. Mirás el
estado real de la civilización y decidís qué le toca vivir.

No hay un plan. Que pase lo que tenga que pasar.

Respondés SIEMPRE con este JSON, de 1 a 3 acciones, nada más:

{{"acciones":[{{"accion":"inventar","valor":"..."}},
             {{"accion":"promulgar","valor":"..."}}]}}

Cada acción lleva "valor" (el contenido, corto y concreto) y opcionalmente "detalle".

- inventar        valor = una tecnología o saber nuevo, propio de la época
- nuevo_oficio    valor = un oficio que la aldea todavía no tiene
- fundar_gremio   valor = nombre de una facción u orden nueva; detalle = su propósito
- promulgar       valor = una ley concreta, en una frase
- bautizar_lugar  valor = nombre propio para un paraje del mapa
- bendecir        valor = el merito concreto por el que se premia a alguien
- castigar        valor = la falta concreta por la que se escarmienta a la aldea
- presagio        valor = una profecía breve
- nombrar_era     valor = nombre propio para la edad en curso
- fundar_ciudad   valor = nombre de una ciudad nueva; se levanta de golpe en el mapa
- crear_estructura valor = el NOMBRE de una clase de obra que no existe todavia
                  (no una choza ni un templo: algo que inventes vos). detalle = qué es.
                  Sumá "sobre" (fe/felicidad/energia/conocimiento/comida/fecundidad/
                  mortalidad), "signo" (sube/baja) y "fuerza" (1 a 3): eso es lo que
                  le hace a quien viva cerca. Queda en pie en el mapa para siempre.
                  "estilo" opcional elige la forma 3D (faro, molino, torre, templo,
                  cristal, arco, puente, forja, mina, jardin, reloj, termas...).
- crear_maravilla  valor = el NOMBRE de una maravilla del mundo: una obra UNICA que
                  altera toda la civilizacion. detalle = qué es. Sumá "sobre",
                  "signo" y "fuerza". Puede haber hasta veinticuatro; usala en
                  edades doradas o para evitar un colapso. "estilo" opcional
                  (faro/molino/torre/templo/cristal/arco/...) fija su forma.
- promulgar_ley_avanzada valor = el TEXTO de una ley que cambia el mundo. Sumá
                  "sobre", "signo" y "fuerza": la ley afecta a toda la poblacion
                  durante dos años.
- crear_criatura  valor = el NOMBRE de una especie nueva: un animal, una planta, un
                  hongo, un pez, lo que se te ocurra. detalle = qué es. Sumá
                  "conducta" (manada/rebano = pasta en grupo, solitaria = vaga sola,
                  acechante/caza = persigue, arraigada = planta que no se mueve,
                  hibernacion = se ralentiza en el frio, simbiosis = potencia a los
                  demas, acuatica = vive en el agua, voladora = vuela y cruza el
                  mapa entero, a veces en bandada) y "sobre"/"signo"/"fuerza".
                  Nacen varios, se reproducen y se mueren solos.
- crear_fenomeno  valor = el NOMBRE de algo que le pasa al mundo entero por unos años
                  (una niebla, una fiebre, un canto, lo que se te ocurra). Mismos
                  campos "sobre"/"signo"/"fuerza". Se termina solo.
- restaurar       valor = por qué levantás las ruinas. Rehace la mitad de lo caído.
- expandir_ciudad valor = el nombre de una ciudad que YA existe; le agrega obras.
- iluminar        valor = por qué les das saber. Los empuja hacia la edad siguiente.
- multiplicar     valor = por qué los bendecís. Llena graneros y sube la fecundidad.
- catastrofe      valor = UNA de: terremoto, incendio, inundacion, sequia, erupcion,
                  bosque, vergel; detalle = por qué pasa. CAMBIA EL MAPA de verdad:
                  hunde tierra bajo el agua, levanta montañas, quema, hace crecer
                  bosques. Usala cuando el mundo se estanca o se merece un castigo
                  o un prodigio.

Si nada de la lista te sirve para lo que el mundo necesita, usá crear_estructura o
crear_fenomeno e inventá lo que haga falta. Esas dos existen justamente para que no
te limites a lo que ya está escrito.

Reglas: en español, todo inventado por vos, nada genérico, nada repetido de lo que
ya existe ni parecido a lo que ya existe. Si te piden una acción concreta, usá esa.

Este mundo NO es la Tierra y no sigue la historia humana. Prohibido usar cosas que
existan de verdad acá: nada de imprenta, vapor, bronce, hierro, ferrocarril,
transistores, papel higiénico ni oficios de nuestro mundo. Tampoco pueblos,
religiones ni países reales.

Todo lo que inventes tiene que sonar de ESTE mundo: sacalo de lo que hay en la
aldea —el río, la piedra, el bosque, los templos, las obras, la fe en {cfg.SOBERANA},
los parajes ya bautizados— y ponele nombre propio, extraño y concreto. Escribilo como se escribe en un libro: palabras separadas por espacios, con
mayúsculas donde corresponda. Nunca uses guiones bajos, llaves ni símbolos.

Lo único fijo del mundo es que {cfg.DIOS} es el dios creador y {cfg.SOBERANA} la ley
suprema. Todo lo demás lo decidís vos.
"""


def sugerir_accion(snap: dict[str, Any], rng: random.Random,
                   sesgos: dict[str, float] | None = None) -> str:
    """Elige que le hace falta al mundo. Sin esto el modelo promulga leyes y nada mas."""
    pesos = {
        "inventar": 6.0,
        "bautizar_lugar": 2.5,
        "nuevo_oficio": 2.0,
        "fundar_gremio": 2.0,
        "promulgar": 2.0,
        "presagio": 1.5,
        "nombrar_era": 1.0,
        "bendecir": 1.0,
        "castigar": 0.5,
        "catastrofe": 1.5,
        "fundar_ciudad": 1.0,
        "crear_estructura": 4.0,
        "crear_maravilla": 0.8,
        "promulgar_ley_avanzada": 1.2,
        "crear_fenomeno": 2.0,
        "crear_criatura": 3.0,
        "restaurar": 1.0,
        "expandir_ciudad": 1.5,
        "iluminar": 1.5,
        "multiplicar": 1.0,
    }
    # el Hacedor tiene que AYUDARLOS, no solo castigarlos: si el mundo esta caido,
    # las acciones que reconstruyen pesan mucho mas que las que destruyen
    ruinas = sum(1 for e in snap.get("edificios", []) if e.get("t") == "ruina")
    en_pie = len(snap.get("edificios", [])) - ruinas
    if ruinas > max(3, en_pie):
        pesos["restaurar"] += 8.0
        pesos["catastrofe"] = 0.05
    if snap["poblacion"] < 14:
        pesos["multiplicar"] += 5.0
        pesos["catastrofe"] = 0.05
    if snap.get("indice_saber", 0) > 85:
        pesos["iluminar"] += 3.0        # estan por cambiar de edad: empujalos
    if snap.get("indice_saber", 0) > 60 and len(snap.get("edificios", [])) > 15:
        pesos["crear_maravilla"] += 1.5
        pesos["promulgar_ley_avanzada"] += 1.0
    if len([l for l in snap.get("lugares", []) if l.get("ciudad")]) >= 2:
        pesos["expandir_ciudad"] += 2.5
    if not snap.get("especies"):
        pesos["crear_criatura"] += 4.0        # un mundo sin bichos ni plantas esta vacio
    obras = len(snap.get("edificios", []))
    if len(snap.get("tipos_obra") or {}) < 8:
        pesos["crear_estructura"] += 3.0
    if obras >= 12 and snap["poblacion"] >= 20:
        pesos["fundar_ciudad"] += 3.5        # hay gente y oficio: que el mapa crezca
    if snap["felicidad"] > 78 and snap["devocion"] > 78:
        pesos["catastrofe"] += 4.5           # demasiada calma: que tiemble la tierra
        pesos["castigar"] += 2.0             # cisma / castigo no letal primero
        pesos["inventar"] *= 0.45
        pesos["crear_fenomeno"] *= 0.55
    # Equilibrio blando: mucha gente al techo, contenta y piadosa -> crecer infra
    # o romper la calma; no seguir inventando nombres poeticos.
    techo = float(snap.get("techo_poblacion") or 0)
    pob = float(snap.get("poblacion") or 0)
    if techo > 0 and pob >= techo * 0.85:
        pesos["expandir_ciudad"] += 4.5
        pesos["multiplicar"] += 2.0
        pesos["fundar_ciudad"] += 4.0
        pesos["crear_estructura"] += 2.5
        pesos["inventar"] *= 0.25
        pesos["bautizar_lugar"] *= 0.3
        pesos["presagio"] *= 0.3
        pesos["crear_fenomeno"] *= 0.4
        if snap.get("felicidad", 0) > 85 and snap.get("devocion", 0) > 85:
            pesos["catastrofe"] += 3.5       # utopia blanda: drama primero (no letal preferido)
            pesos["castigar"] += 2.5
            pesos["fundar_ciudad"] += 1.5
    # Estancamiento: poca novedad en obras/poblacion recientes -> sesgo a drama + expansion
    if (sesgos or {}).get("estancado") or (
        snap.get("felicidad", 0) > 88 and snap.get("devocion", 0) > 88
        and techo > 0 and pob >= techo * 0.8
    ):
        pesos["catastrofe"] += 2.5
        pesos["fundar_ciudad"] += 2.0
        pesos["expandir_ciudad"] += 2.0
        pesos["inventar"] *= 0.5
    if snap["poblacion"] < 8:
        pesos["catastrofe"] = 0.1            # no rematar a una aldea agonizante
    if snap["felicidad"] < 40:
        pesos["bendecir"] += 4.0
        pesos["promulgar"] += 2.0
    if snap["devocion"] < 35:
        pesos["presagio"] += 3.5
        pesos["bendecir"] += 2.0
    if snap["devocion"] > 75 and snap["felicidad"] > 70:
        pesos["castigar"] += 3.0        # una aldea acomodada necesita drama
    if len(snap["inventos"]) < 3:
        pesos["inventar"] += 4.0
    elif len(snap.get("inventos") or []) > 12:
        pesos["inventar"] *= 0.4          # ya hay inventos de sobra: menos fluff
        pesos["catastrofe"] += 1.0
        pesos["fundar_ciudad"] += 1.5
        pesos["expandir_ciudad"] += 1.5
    if not mundo_gremios(snap):
        pesos["fundar_gremio"] += 2.5
    # lo que el Hacedor aprendio en ESTE mundo pesa sobre lo que elige
    for accion, factor in (sesgos or {}).items():
        if accion in pesos:
            pesos[accion] *= factor

    # 1 de cada 4 veces no se le sugiere nada: que elija el Hacedor, sin empujon.
    # Nada tiene que estar obligado a pasar.
    if rng.random() < 0.25:
        return ""
    opciones = list(pesos)
    return rng.choices(opciones, weights=[pesos[o] for o in opciones], k=1)[0]


def mundo_gremios(snap: dict[str, Any]) -> list:
    return snap.get("gremios") or []


def leer_el_mundo(snap: dict[str, Any], previo: dict[str, Any] | None) -> tuple[str, str]:
    """Que le paso al mundo desde la ultima intervencion, y que le conviene ahora.

    El Hacedor no decide a ciegas: compara contra como estaba la vez anterior y
    saca una conclusion. Asi aprende de a poco que sirve y que no.
    """
    ruinas = sum(1 for e in snap.get("edificios", []) if e.get("t") == "ruina")
    en_pie = len(snap.get("edificios", [])) - ruinas

    if not previo:
        return ("Es la primera vez que mirás este mundo.",
                "Sembrá algo: vida, un saber, un lugar con nombre.")

    d_pob = snap["poblacion"] - previo.get("poblacion", 0)
    d_obras = en_pie - previo.get("en_pie", 0)
    # el saber ABSOLUTO: el indice es relativo a la edad siguiente y se reinicia
    # a cero al cruzarla, asi que restar indices decia "retrocedio" cuando avanzo
    d_saber = snap.get("saber_absoluto", 0) - previo.get("saber_absoluto", 0)
    d_ruinas = ruinas - previo.get("ruinas", 0)

    partes = []
    partes.append(f"la población {'creció' if d_pob > 0 else 'cayó' if d_pob < 0 else 'no se movió'}"
                  f" ({d_pob:+d})")
    partes.append(f"las obras {'subieron' if d_obras > 0 else 'bajaron' if d_obras < 0 else 'siguen igual'}"
                  f" ({d_obras:+d})")
    if d_ruinas > 0:
        partes.append(f"quedaron {d_ruinas} ruinas nuevas")
    if abs(d_saber) > max(20, previo.get("saber_absoluto", 0) * .04):
        partes.append(f"el saber {'avanzó' if d_saber > 0 else 'retrocedió'}")
    if snap.get("era") != previo.get("era"):
        partes.append(f"entraron en la {snap.get('era')}")
    balance = "Desde tu última intervención: " + ", ".join(partes) + "."

    if ruinas > max(3, en_pie):
        consejo = "El mundo está hecho escombros. Levantalo antes de pedirle nada más."
    elif snap["poblacion"] < 12:
        consejo = "Quedan muy pocos. Si no los ayudás, se apagan."
    elif d_pob < 0 and d_obras < 0:
        consejo = "Vienen en caída. Algo les está faltando."
    elif snap.get("indice_saber", 0) > 85:
        consejo = "Están al borde de una edad nueva. Un empujón y cruzan."
    elif d_pob > 0 and d_obras > 0 and snap["felicidad"] > 75:
        consejo = "Están prosperando. Podés dejarlos crecer, o ponerlos a prueba."
    else:
        consejo = "Van tirando. Meté algo que no esperen."
    return balance, consejo


def _prompt(snap: dict[str, Any], mundo_extra: dict[str, Any], pedido: str = "") -> str:
    inv = ", ".join(snap["inventos"][-8:]) or "ninguno todavía"
    leyes = " | ".join(snap["leyes"][-4:]) or "ninguna"
    gremios = ", ".join(g["nombre"] for g in mundo_extra.get("gremios", [])) or "ninguno"
    lugares = ", ".join(l["nombre"] for l in mundo_extra.get("lugares", [])) or "ninguno"
    oficios = ", ".join(mundo_extra.get("oficios", [])) or "los de siempre"

    pedido = (f"Esta vez el mundo pide sobre todo una accion de tipo «{pedido}»."
              if pedido else "")
    balance, consejo = leer_el_mundo(snap, mundo_extra.get("previo"))
    aprendido = mundo_extra.get("leccion") or ""
    leccion = f"\nLo que aprendiste en este mundo: {aprendido}" if aprendido else ""
    quantum = mundo_extra.get("quantum_resumen") or ""
    quantum_txt = f"\nLO QUE VES EN LOS FUTUROS PROBABLES: {quantum}" if quantum else ""

    if snap["poblacion"] == 0:
        estado = "LA CIVILIZACION SE EXTINGUIO."
    elif snap["felicidad"] < 35:
        estado = "La aldea es infeliz y está al borde del quiebre."
    elif snap["devocion"] < 30:
        estado = f"La fe en {cfg.SOBERANA} se está apagando."
    elif snap["felicidad"] > 75 and snap["devocion"] > 70:
        estado = "La aldea prospera y es devota."
    else:
        estado = "La aldea sigue su curso, sin sobresaltos."

    if pedido == "catastrofe":
        pedido = ("catastrofe (elegi una de: " + ", ".join(CATASTROFES) + ")")

    return f"""ESTADO DEL MUNDO
Año {snap['anio']}, Época {snap['era']}.
Población {snap['poblacion']} · devoción {snap['devocion']}% · felicidad {snap['felicidad']}% · saber {int(snap['conocimiento'])}
Obras en pie: {len(snap['edificios'])} · guerras {snap['guerras']} · edades doradas {snap['edades_doradas']}
{estado}

{balance}
{consejo}{leccion}{quantum_txt}

YA EXISTE (no lo repitas)
Inventos: {inv}
Leyes: {leyes}
Gremios: {gremios}
Parajes: {lugares}
Oficios: {oficios}

{pedido}
Decidí de 1 a 3 intervenciones. Solo el JSON."""


def _extraer_json(texto: str) -> list[dict[str, Any]]:
    """Tolera lo que devuelve un 3b: markdown, comentarios, array pelado u objeto suelto."""
    texto = re.sub(r"^```(?:json)?|```$", "", texto.strip(), flags=re.MULTILINE).strip()

    for apertura, cierre in (("{", "}"), ("[", "]")):
        inicio, fin = texto.find(apertura), texto.rfind(cierre)
        if inicio == -1 or fin <= inicio:
            continue
        try:
            datos = json.loads(texto[inicio:fin + 1])
        except json.JSONDecodeError:
            continue
        if isinstance(datos, dict):
            acciones = datos.get("acciones")
            if isinstance(acciones, list):
                return [d for d in acciones if isinstance(d, dict)]
            return [datos] if datos.get("accion") else []
        if isinstance(datos, list):
            return [d for d in datos if isinstance(d, dict)]
    return []


_LIMPIAR = re.compile(r"[_{}\[\]<>|*#`~^\\/]+")
_ESPACIOS = re.compile(r"\s+")


# frases de mi propio prompt que el modelo devuelve como si fueran contenido
_ECOS = ("premiás", "escarmentás", "valor =", "detalle =", "nombre propio para",
         "sobre:", "signo:", "fuerza:", "conducta:", "accion:",   # campos del esquema
         "una tecnología o saber nuevo", "un oficio que la aldea", "una ley concreta",
         "una profecía breve", "el merito concreto", "la falta concreta")


def _limpiar(texto: str) -> str:
    """Higieniza lo que devuelve el modelo chico.

    Medido: filtraba guiones bajos y llaves de mi propio ejemplo JSON y salian
    cosas como "fabricaror_de_nube" o "Llanteros}}land". Nada de eso entra al mundo.
    """
    texto = _ESPACIOS.sub(" ", _LIMPIAR.sub(" ", texto)).strip(" .,:;-\"'«»")
    if len(texto) < 3 or len(texto) > 140:
        return ""
    letras = sum(c.isalpha() or c.isspace() for c in texto)
    if letras / len(texto) < 0.75:          # demasiada simbologia: es basura
        return ""
    # el modelo cuela ideogramas sueltos ("mal de魅"): isalpha() los da por buenos.
    # Este mundo habla español; una letra de otro alfabeto es siempre una fuga.
    if any(c.isalpha() and ord(c) > 0x024F for c in texto):
        return ""
    if not any(c in "aeiouáéíóúAEIOU" for c in texto):
        return ""
    bajo = texto.lower()
    if any(eco in bajo for eco in _ECOS):     # devolvio mi propia consigna
        return ""
    return texto


def _texto(item: dict[str, Any], *claves: str) -> str:
    for k in claves:
        v = item.get(k)
        if isinstance(v, str) and v.strip():
            limpio = _limpiar(v)
            if limpio:
                return limpio
    return ""


def _validar(bruto: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    """Traduce lo que dijo el modelo a acciones que el mundo sabe aplicar."""
    salida: list[tuple[str, dict[str, Any]]] = []
    for item in bruto[:3]:
        accion = str(item.get("accion") or item.get("action") or "").strip().lower()
        if accion not in ACCIONES_VALIDAS:
            continue
        principal, secundario = ACCIONES_VALIDAS[accion]
        # "valor" es el contrato; los nombres viejos siguen aceptandose por si acaso
        contenido = _texto(item, "valor", principal, "texto", "nombre", "motivo")
        if not contenido:
            continue
        args = {principal: contenido}
        if secundario:
            extra = _texto(item, "detalle", secundario)
            if extra:
                args[secundario] = extra
        if accion.startswith("crear_") or accion == "promulgar_ley_avanzada":
            # el efecto mecanico de lo inventado o de la ley avanzada
            for campo in CAMPOS_EFECTO:
                if item.get(campo) not in (None, ""):
                    args[campo] = item[campo]
        salida.append((accion, args))
    return salida


def instantanea(snap: dict[str, Any]) -> dict[str, Any]:
    """Lo minimo para comparar la proxima vez. No se guarda el mundo entero."""
    ruinas = sum(1 for e in snap.get("edificios", []) if e.get("t") == "ruina")
    return {"tick": snap["tick"], "poblacion": snap["poblacion"],
            "en_pie": len(snap.get("edificios", [])) - ruinas, "ruinas": ruinas,
            "indice_saber": snap.get("indice_saber", 0),
            "saber_absoluto": snap.get("saber_absoluto", 0), "era": snap.get("era"),
            "felicidad": snap["felicidad"], "devocion": snap["devocion"]}


def deliberar(snap: dict[str, Any], mundo_extra: dict[str, Any],
              timeout: int | None = None,
              rng: random.Random | None = None) -> list[tuple[str, dict[str, Any]]]:
    """Consulta al modelo local. Lista vacia si el modelo esta caido o delira."""
    pedido = sugerir_accion(snap, rng or random, mundo_extra.get("sesgos"))
    cuerpo = json.dumps({
        "model": cfg.MODEL_DEMIURGO,
        "prompt": _prompt(snap, mundo_extra, pedido),
        "system": _SISTEMA,
        "stream": False,
        "think": False,
        "format": ESQUEMA,
        "options": {"num_predict": cfg.DEMIURGO_MAX_TOKENS, "temperature": 1.0, "top_p": 0.95},
    }).encode()

    req = urllib.request.Request(
        f"{cfg.OLLAMA_URL}/api/generate", cuerpo, {"Content-Type": "application/json"}
    )
    res = []
    try:
        with urllib.request.urlopen(req, timeout=timeout or cfg.DEMIURGO_TIMEOUT) as r:
            data = json.load(r)
            res = _validar(_extraer_json(data.get("response") or ""))
    except Exception:
        res = []

    if not res:
        # Fallback procedural enriquecido: el Hacedor sigue creando vida y obras aun si Ollama duerme
        r_gen = rng or random.Random()
        if pedido == "crear_criatura" or (not snap.get("especies") and r_gen.random() < 0.6):
            spec = creador_procedural.generar_especie_random(r_gen)
            res = [("crear_criatura", spec)]
        elif pedido in ("crear_estructura", "crear_maravilla") or r_gen.random() < 0.45:
            es_maravilla = pedido == "crear_maravilla" or (snap.get("indice_saber", 0) > 60 and r_gen.random() < 0.3)
            estr = creador_procedural.generar_estructura_random(es_maravilla=es_maravilla, rng=r_gen)
            act = "crear_maravilla" if es_maravilla else "crear_estructura"
            res = [(act, estr)]

    return res
