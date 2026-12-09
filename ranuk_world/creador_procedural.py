"""Generador Procedural de Seres Vivos, Estructuras y Maravillas para Ranuk World.

Provee millones de combinaciones de seres miticos, maravillas cosmicas,
estructuras arquitectonicas y fenomenos para enriquecer la simulacion y alimentar al Hacedor.
"""
from __future__ import annotations

import random
from typing import Any

# ============================================================
# Banco de Nombres y Componentes para Seres Vivos (Especies)
# ============================================================
PREFIJOS_SERES = [
    "Fénix", "Dragón", "Leviatán", "Gólem", "Ciervo", "Basilisco",
    "Quimera", "Kraken", "Sirena", "Espíritu", "Titán", "Gorgona",
    "Hipogrifo", "Mantícora", "Pegaso", "Serpiente", "Hidra", "Lobo",
    "Oso", "Águila", "Salamandra", "Guardián", "Centinela", "Orbe",
    "Pez", "Ballena", "Manta", "Tortuga", "Silfo", "Náyade", "Dríade",
    "Grifo", "Wyvern", "Unicornio", "Esfinge", "Ícaro", "Halcón",
    "Búho", "Zorro", "Lince", "Jaguar", "Cóndor", "Alce", "Carpa",
    "Medusa", "Coral", "Musgo", "Liquen", "Hongo", "Raíz", "Liana",
    "Escarabajo", "Luciérnaga", "Polilla", "Cisne", "Garza", "Delfín",
    "Cangrejo", "Estrella", "Nube", "Sombra", "Eco", "Vapor", "Brisa",
    "Cristalino", "Ámbar", "Obsidiana", "Jade", "Cobre", "Sal",
]

ELEMENTOS_SERES = [
    "del Fuego Solar", "de Cristal Celeste", "del Abismo Marino", "de Obsidiana",
    "de los Bosques Antiguos", "de la Niebla Eterna", "de las Mareas", "de los Vientos",
    "de la Aurora", "de las Profundidades", "de la Roca Viva", "de las Estrellas",
    "del Éter Puro", "de la Cumbre Helada", "de las Brumas", "del Coral Luminoso",
    "de la Semilla Primera", "del Polvo de Luna", "de la Marea Invertida",
    "del Trueno Dormido", "de las Raíces del Cielo", "del Eco Solar",
    "de la Sombra Gemela", "del Río que Recuerda", "de la Sal Cantora",
    "del Musgo Áureo", "de la Ceniza Dulce", "del Hielo Negro",
    "de las Ocho Estaciones", "del Aliento de Piedra", "de la Niebla Roja",
    "del Coral Andante", "de la Espuma Primera", "del Lino Salvaje",
    "de la Grava Luminosa", "del Silencio Verde", "de las Espigas Negras",
    "del Ojo de Sal", "de la Ley Primera", "de los Nombres Perdidos",
    "del Reloj Sin Horas", "de la Fuente que Sueña", "del Puente Hueco",
]

CONDUCTAS_DISPONIBLES = [
    "manada", "rebano", "solitaria", "acechante", "caza",
    "arraigada", "hibernacion", "simbiosis", "acuatica", "voladora"
]

EFECTOS_SOBRE = [
    "fe", "felicidad", "energia", "conocimiento", "comida",
    "fecundidad", "mortalidad"
]

def generar_especie_random(rng: random.Random | None = None) -> dict[str, Any]:
    r = rng or random.Random()
    prefijo = r.choice(PREFIJOS_SERES)
    elem = r.choice(ELEMENTOS_SERES)
    nombre = f"{prefijo} {elem}".lower()[:30]

    es_marino = any(k in elem for k in ["Marino", "Mareas", "Profundidades", "Coral", "Espuma", "Sal"]) or prefijo in [
        "Leviatán", "Kraken", "Sirena", "Pez", "Ballena", "Manta", "Náyade",
        "Carpa", "Medusa", "Coral", "Delfín", "Cangrejo",
    ]
    if es_marino:
        conducta = "acuatica"
    else:
        conducta = r.choice([c for c in CONDUCTAS_DISPONIBLES if c != "acuatica"])

    sobre = r.choice(EFECTOS_SOBRE)
    signo = "sube" if sobre != "mortalidad" or r.random() < 0.3 else "baja"
    fuerza = r.randint(1, 3)

    descripciones = [
        f"Criatura mítica que emana destellos de {sobre}.",
        f"Ser ancestral que habita en armonía con la civilización.",
        f"Bestia elemental cuyas pisadas transforman el ecosistema.",
        f"Entidad legendaria avistada por los exploradores del reino.",
        f"Presencia silenciosa que altera {sobre} a su paso.",
        f"Forma viva del paisaje: nace donde el mundo se quiebra.",
        f"Compañero extraño de los pueblos, raro y concreto.",
    ]

    return {
        "nombre": nombre,
        "conducta": conducta,
        "sobre": sobre,
        "signo": signo,
        "fuerza": fuerza,
        "descripcion": r.choice(descripciones)
    }

# ============================================================
# Banco de Nombres y Componentes para Estructuras y Maravillas
# ============================================================
TIPOS_ESTRUCTURA = [
    "Arco", "Pilar", "Torre", "Cristal", "Pirámide", "Coliseo",
    "Puente", "Cascada", "Sombra", "Canto", "Cimiento", "Faro",
    "Monolito", "Santuario", "Observatorio", "Acueducto", "Altar",
    "Portal", "Baluarte", "Diapasón", "Geoda", "Zigurat", "Ágora",
    "Molino", "Hospital", "Escuela", "Cuartel", "Invernadero",
    "Astillero", "Termas", "Circo", "Biblioteca", "Oráculo",
    "Reloj", "Mina", "Silo", "Forja", "Jardín", "Laberinto",
    "Templo", "Taller", "Fuente", "Muralla", "Atalaya", "Claustro",
    "Capilla", "Fortín", "Granero", "Pozo", "Cisterna", "Canal",
    "Esclusa", "Muelle", "Dársena", "Horno", "Fragua", "Yunque",
    "Telar", "Noria", "Acequia", "Semillero", "Vivero", "Apiario",
    "Palomar", "Caballeriza", "Armería", "Aljibe", "Campanario",
    "Gnomon", "Planetario", "Linterna", "Brasero", "Crisol",
    "Cripta", "Mausoleo", "Menhir", "Dolmen", "Carillón",
    "Pérgola", "Glorieta", "Pabellón", "Alcázar", "Ciudadela",
    "Bastión", "Umbráculo", "Scriptórium", "Archivo", "Oratorio",
    "Relicario", "Lonja", "Posada", "Mesón", "Aula", "Academia",
    "Hangar", "Criadero", "Galería", "Catacumba", "Espejo",
]

CALIFICATIVOS_ESTRUCTURA = [
    "de la Resonancia Eterna", "de los Diamantes Celestiales", "de los Susurros del Tiempo",
    "de las Tres Lunas", "de la Llama Sagrada", "de los Cantos de la Tierra",
    "del Resplandor Arcano", "de las Mareas Infinitas", "de la Sabiduría Divina",
    "de las Estrellas Guía", "de los Vientos Primordiales", "de los Cimientos del Mundo",
    "de la Aurora Boreal", "de la Paz Perpetua", "de la Conexión Mística",
    "de la Niebla Viva", "del Coral Luminoso", "de la Roca que Canta",
    "del Río Invertido", "de la Cumbre Helada", "del Abismo Blanco",
    "de las Brumas", "del Éter Puro", "de la Semilla Primera",
    "del Eco Solar", "de las Raíces del Cielo", "del Polvo de Estrellas",
    "de la Marea Baja", "del Trueno Dormido", "de la Sombra Gemela",
    "de los Ocho Caminos", "de la Lengua de Fuego", "del Silencio Áureo",
    "de las Espigas Negras", "del Ojo Interior", "del Aliento de Piedra",
    "de la Ley Primera", "de los Nombres Perdidos", "de la Edad que Viene",
    "del Reloj Sin Horas", "de la Fuente que Recuerda", "del Puente que Sueña",
    "de la Torre Hueca", "del Jardín que Camina", "de la Forja Azul",
    "de la Mina de Luz", "del Silo de Vientos", "del Faro Interior",
    "del Molino de Nubes", "del Hospital de Almas", "de la Escuela de Piedra",
    "del Cuartel de Bruma", "del Astillero Secreto", "de las Termas Rojas",
    "del Circo de Ceniza", "de la Biblioteca Viva", "del Oráculo Ciego",
    "del Laberinto Humilde", "del Observatorio Caído", "de la Geoda Madre",
    "del Portal Menor", "del Ágora Flotante", "del Zigurat Verde",
    "de la Colmena de Cristal", "del Invernadero Lunar", "de la Atalaya Serena",
    "del Campanario Mudo", "de la Cripta Dulce", "del Mausoleo Andante",
    "de la Noria del Tiempo", "de la Acequia Cantora", "del Palomar de Hierro",
    "de la Armería de Plumas", "del Aljibe Profundo", "de la Dársena Oculta",
    "del Crisol Blanco", "del Scriptórium", "de la Glorieta de Sal",
    "del Pabellón Ámbar", "del Alcázar Humilde", "de la Ciudadela Suave",
    "del Bastión de Musgo", "del Arco que Escucha", "del Pilar Invertido",
    "de la Pirámide Hueca", "del Coliseo Íntimo", "del Puente de Espuma",
    "de la Muralla Interior", "de la Resonancia Baja", "de la Torre de Semillas",
    "del Templo Sin Techo", "del Taller de Rocío", "de la Niebla Roja",
]

ESTILOS_VISUALES = [
    "arco", "pilar", "cristal", "piramide", "coliseo", "puente", "fuente",
    "muralla", "resonancia", "torre", "templo", "taller", "faro", "molino",
    "geoda", "portal", "agora", "ziggurat",
    "hospital", "escuela", "forja", "mina", "jardin", "laberinto",
    "reloj", "termas", "astillero", "observatorio", "circo", "silo",
    "oraculo", "invernadero",
]

PREFIJOS_OFICIO = [
    "tejedor", "canalero", "sembrador", "tallador", "escucha", "cuidavientos",
    "guardamarea", "semillero", "cristalero", "hornero", "noriario", "aljibero",
    "farero", "puentero", "cantor", "rastreoríces", "nieblero", "salinero",
    "coralero", "brumero", "relójero", "oraculista", "laberintario", "forjador",
    "mineroéter", "siloero", "astillero", "invernantista", "termista", "cirquero",
]

SUFIJOS_OFICIO = [
    "de bruma", "de marea", "de sal", "de rocío", "de piedra viva",
    "de la siembra", "del eco", "de las lunas", "del umbral", "de la noria",
    "del coral", "de la niebla", "del aljibe", "de la forja", "del faro",
]

RASGOS_PERSONAJE = [
    "valiente", "melancólico", "visionario", "humilde", "fiero", "sereno",
    "astuto", "devoto", "inquieto", "leal", "soñador", "obstinado", "tierno",
    "sombrío", "radiante", "prudente", "audaz", "paciente", "impetuoso",
    "callado", "generoso", "receloso", "jovial", "estoico", "curioso",
    "piadoso", "nómada", "arraigado", "temperamental", "lúcido",
]


def _nombre_plano(nombre: str) -> str:
    n = (nombre or "").lower()
    return (n.replace("á", "a").replace("é", "e").replace("í", "i")
            .replace("ó", "o").replace("ú", "u").replace("ü", "u"))


_ALIAS_ESTILO = (
    ("piramide", "piramide"), ("zigurat", "ziggurat"), ("agora", "agora"),
    ("jardin", "jardin"), ("oraculo", "oraculo"), ("biblioteca", "templo"),
    ("santuario", "templo"), ("cuartel", "muralla"), ("capilla", "templo"),
    ("atalaya", "torre"), ("campanario", "reloj"), ("fragua", "forja"),
    ("horno", "forja"), ("pozo", "mina"), ("cisterna", "fuente"),
    ("acueducto", "puente"), ("monolito", "pilar"), ("altar", "piramide"),
    ("teatro", "coliseo"), ("anfiteatro", "coliseo"),
    ("cascada", "fuente"), ("cimiento", "muralla"), ("muro", "muralla"),
    ("canto", "resonancia"), ("cantico", "resonancia"), ("sombra", "muralla"),
    ("pila", "piramide"), ("ceniza", "cristal"), ("cresta", "torre"),
    ("sistema", "resonancia"), ("puerta", "portal"),
)


def estilo_desde_nombre(nombre: str) -> str | None:
    """Estilo 3D si el nombre trae una pista; None si hay que sortear."""
    n_plain = _nombre_plano(nombre)
    for e in sorted(ESTILOS_VISUALES, key=len, reverse=True):
        if e in n_plain:
            return e
    for a, b in _ALIAS_ESTILO:
        if a in n_plain:
            return b
    return None


def inferir_estilo(nombre: str, rng: random.Random | None = None) -> str:
    """Elige un estilo 3D a partir del nombre, o uno al azar si no hay pista."""
    e = estilo_desde_nombre(nombre)
    if e:
        return e
    r = rng or random.Random()
    return r.choice(ESTILOS_VISUALES)


def generar_estructura_random(es_maravilla: bool = False, rng: random.Random | None = None) -> dict[str, Any]:
    r = rng or random.Random()
    estilo = r.choice(ESTILOS_VISUALES)
    tipo = r.choice(TIPOS_ESTRUCTURA)
    calif = r.choice(CALIFICATIVOS_ESTRUCTURA)
    tope = 32
    # A menudo el nombre lleva el estilo para que el 3D matchee aun sin el campo.
    if r.random() < 0.6:
        nombre = f"{estilo} {calif}".lower()[:tope]
    else:
        nombre = f"{tipo} {calif}".lower()[:tope]

    sobre = r.choice(EFECTOS_SOBRE)
    if sobre == "mortalidad":
        signo = "baja" if r.random() < 0.65 else "sube"
    else:
        signo = "sube" if r.random() < 0.82 else "baja"
    fuerza = r.randint(2, 3) if es_maravilla else r.randint(1, 2)

    descripciones = [
        f"Gran obra arquitectónica erigida para canalizar {sobre} hacia los pueblos cercanos.",
        f"Estructura de estilo {estilo} que altera {sobre} de quien viva a su sombra.",
        f"Obra viva: sus muros recuerdan y su {estilo} cambia con las lunas.",
        f"Un {tipo.lower()} extraño, propio de este mundo, no de ningún otro.",
        f"Marca el paisaje y {'alza' if signo == 'sube' else 'quema'} {sobre} a su alrededor.",
        f"Los constructores no sabían qué levantaban hasta que el {estilo} quedó en pie.",
    ]

    return {
        "nombre": nombre,
        "sobre": sobre,
        "signo": signo,
        "fuerza": fuerza,
        "descripcion": r.choice(descripciones),
        "es_maravilla": es_maravilla,
        "estilo": estilo,
        "familia": estilo,
    }


def generar_oficio_random(rng: random.Random | None = None) -> str:
    r = rng or random.Random()
    return f"{r.choice(PREFIJOS_OFICIO)} {r.choice(SUFIJOS_OFICIO)}"[:28]


def generar_rasgo_personaje(rng: random.Random | None = None) -> str:
    r = rng or random.Random()
    return r.choice(RASGOS_PERSONAJE)
