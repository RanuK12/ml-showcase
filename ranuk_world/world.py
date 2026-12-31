"""Motor de Simulación Emergente No-Determinista — Mundo Ranuk v4.

Civilización autónoma 24/7 con entropía real (SystemRandom + deriva caótica),
economía multi-recurso, psicología y vínculos de agentes, ciudades con heráldica,
facciones con diplomacia viva, geología, biomas, arcos narrativos ramificados y
un EventGenesisEngine capaz de generar cientos de miles de eventos e inventar
nuevos arquetipos de eventos en caliente.
"""
from __future__ import annotations

import copy
import heapq
import math
import random
import re
from dataclasses import asdict
from typing import Any

from . import config as cfg
from . import cronica
from . import mapgen
from .sim import architecture as _architecture
from .sim import beings as _beings
from .sim import clans_economy as _clans_economy
from .sim import cognition as _cognition
from .sim import ecology as _ecology
from .sim import genetics as _genetics
from .sim import myths_crosstalk as _myths
from .sim import politics as _politics
from .sim import society as _society
from .sim import underground as _underground
from .sim import world_objects as _wobj
from .events import (
    DOMINIOS,
    EventGenesisEngine,
    aplicar_evento_al_mundo,
    combinaciones_teoricas,
)
from .models import (
    Agente,
    Clan,
    Criatura,
    Edificio,
    Faccion,
    Reliquia,
    VectorVisual,
    desde_dict,
)
from .rng import EntropyEngine

try:
    from . import creador_procedural as _proc
except Exception:  # pragma: no cover
    _proc = None

# --- Terreno (compatibilidad v3 y motor 3D) ---
AGUA, ARENA, PASTO, BOSQUE, PIEDRA, MONTANA = mapgen.AGUA, mapgen.ARENA, mapgen.PASTO, mapgen.BOSQUE, mapgen.PIEDRA, mapgen.MONTANA
TRANSITABLE = mapgen.TRANSITABLE

# --- Construcciones ---
(
    CHOZA, TEMPLO, TALLER, GRANJA, MONUMENTO, MURALLA, BIBLIOTECA,
    RUINA, TORRE, MERCADO, SANTUARIO, FUENTE, PUERTO,
) = (
    "choza", "templo", "taller", "granja", "monumento", "muralla", "biblioteca",
    "ruina", "torre", "mercado", "santuario", "fuente", "puerto",
)

FRAGILIDAD = {
    CHOZA: 1.0, GRANJA: 0.9, MERCADO: 0.8, TALLER: 0.7, PUERTO: 0.6,
    BIBLIOTECA: 0.5, FUENTE: 0.45, TORRE: 0.4, TEMPLO: 0.35,
    SANTUARIO: 0.30, MURALLA: 0.25, MONUMENTO: 0.15, RUINA: 0.0,
}

SABER_MAXIMO = 38000.0
NIVELES_SABER = [
    (0,   "en tinieblas"),
    (8,   "primitivo"),
    (20,  "incipiente"),
    (38,  "instruido"),
    (58,  "avanzado"),
    (78,  "luminoso"),
    (95,  "omnisciente"),
]

EDADES_BASE = [
    ("Primera Edad · Despertar", 0),
    ("Segunda Edad · Los Cimientos", 220),
    ("Tercera Edad · Las Rutas", 700),
    ("Cuarta Edad · Los Cronistas", 1800),
    ("Quinta Edad · La Alquimia", 4200),
    ("Sexta Edad · Las Torres de Cristal", 9000),
    ("Séptima Edad · El Equilibrio Astral", 18000),
    ("Octava Edad · El Horizonte Abierto", 38000),
]
ORDINALES = [
    "Novena", "Décima", "Undécima", "Duodécima",
    "Decimotercera", "Decimocuarta", "Decimoquinta", "Decimosexta",
]
EDADES = EDADES_BASE


def umbral_edad(i: int) -> float:
    if i < len(EDADES_BASE):
        return float(EDADES_BASE[i][1])
    k = i - len(EDADES_BASE) + 1
    # Crecimiento suave (cuadrático en vez de exponencial) para que la civilización
    # nunca quede congelada en la misma era durante milenios.
    return float(EDADES_BASE[-1][1] + k * 24000 + k * k * 4200)


def nombre_edad(i: int) -> str:
    if i < len(EDADES_BASE):
        return EDADES_BASE[i][0]
    j = i - len(EDADES_BASE)
    if j < len(ORDINALES):
        return f"{ORDINALES[j]} Edad"
    return f"Edad {i + 1}"


OFICIOS = [
    "recolector", "talador", "constructor", "sacerdote", "erudito",
    "guardia", "granjero", "pescador", "mercader", "alquimista",
]

SILABAS_A = [
    "Ra", "Mel", "Tor", "Ki", "Ael", "Nu", "Ser", "Val", "Dro", "Lem",
    "Isa", "Gor", "Yen", "Ash", "Cor", "Sol", "Vex", "Or", "Cal", "Lyr",
]
SILABAS_B = [
    "nuk", "vio", "dar", "sae", "lin", "tok", "mir", "qual", "ven", "ris",
    "tal", "mon", "cel", "or", "ith", "an", "eos", "mar", "del", "vorn",
]
LIN_PREF = ["de", "del", "van", "al"]
LIN_RAIZ = [
    "Alba", "Roca", "Bruma", "Faro", "Marea", "Espiga", "Cristal", "Eco",
    "Viento", "Ceniza", "Puente", "Lago", "Estrella", "Noria", "Senda",
    "Musgo", "Ámbar", "Cobre", "Junco", "Hiedra", "Salitre", "Trueno", "Olmo",
    "Grulla", "Brasa", "Arcilla", "Coral", "Escarcha", "Lince", "Médano", "Vado",
]
# Biomas válidos para cada tipo de terreno (para re-sincronizar el bioma visual
# cuando la geología/ecología cambian el terreno real).
BIOMAS_DE = {
    0: {"oceano", "costa"},
    1: {"playa", "duna", "estepa"},
    2: {"pradera", "pantano", "tundra"},
    3: {"bosque", "selva", "bosque_alto"},
    4: {"colina", "roca_viva", "ceniza"},
    5: {"montana", "volcan"},
}
CIUDAD_PREF = [
    "Puerto", "Villa", "Val", "Monte", "Faro", "Alba", "Nueva", "Torre",
    "Piedra", "Puente", "Mirador", "Cala", "Sol", "Bruma",
]
CIUDAD_SUF = [
    "Ranuk", "Nukal", "Serena", "Calma", "Aurel", "Viento", "Coral", "Lumen",
    "Senda", "Maris", "Onda", "Brisa", "Ámbar", "Norte", "Ecos", "Estel",
]
IDEOLOGIAS = [
    "teocratica", "gremial", "erudita", "mercantil", "ecologista",
    "caos_creativo", "militarista", "nomada",
]
EMBLEMAS = ["sol", "luna", "espada", "torre", "hoja", "ola", "estrella", "espiral", "balanza", "corona"]
COLORES_FACCION = [
    "#e8b856", "#3dd9a8", "#f05e68", "#64c8f0", "#9b7dff",
    "#ff9f43", "#ff7eb6", "#7bed9f", "#70a1ff", "#eccc68",
]
ESPECIALIDADES_CIUDAD = [
    "agricola", "maritima", "comercial", "erudita", "arcana",
    "artesanal", "fortaleza", "excentrica",
]
FACCION_INICIAL = f"Fieles de {cfg.SOBERANA}"

CLIMAS = {
    "despejado": {"comida": 1.12, "energia": 0.045, "animo": 0.055, "peso": 28},
    "nublado":   {"comida": 1.00, "energia": 0.010, "animo": 0.000, "peso": 19},
    "lluvia":    {"comida": 1.32, "energia": 0.000, "animo": -0.015, "peso": 16},
    "tormenta":  {"comida": 0.72, "energia": -0.095, "animo": -0.100, "peso": 7},
    "niebla":    {"comida": 0.94, "energia": 0.000, "animo": -0.040, "peso": 7},
    "calor":     {"comida": 0.86, "energia": -0.075, "animo": -0.055, "peso": 8},
    "helada":    {"comida": 0.58, "energia": -0.110, "animo": -0.070, "peso": 5},
    "viento":    {"comida": 0.98, "energia": -0.010, "animo": 0.025, "peso": 8},
    "aurora":    {"comida": 1.15, "energia": 0.050, "animo": 0.110, "peso": 2},
}

CADENAS = {
    "sequia":          [("cosecha", 0.7), ("hambruna", 0.35)],
    "inundacion":      [("cosecha", 0.6)],
    "terremoto":       [("peste", 0.35), ("augurio", 0.3)],
    "erupcion":        [("augurio", 0.5), ("peste", 0.25)],
    "cosecha_fallida": [("hambruna", 0.45)],
    "hambruna":        [("rebelion", 0.4)],
    "peste":           [("augurio", 0.3)],
}

GEO_TIPOS = ("erupcion", "terremoto", "inundacion", "erosion")

CONDUCTAS = {
    "manada":      "se mueve en grupo y pasta",
    "rebano":      "se mueve en manada compacta",
    "solitaria":   "vaga sola",
    "acechante":   "persigue a la gente",
    "caza":        "caza en grupo a presas cercanas",
    "arraigada":   "no se mueve: planta u hongo",
    "hibernacion": "ralentiza su metabolismo en el frío",
    "simbiosis":   "potencia a quienes viven cerca",
    "acuatica":    "vive en el agua",
    "voladora":    "vuela: cruza agua y tierra, a veces en bandada",
}

_COLGANTES = {
    "de", "del", "la", "las", "el", "los", "un", "una", "y", "o",
    "en", "con", "por", "para", "al", "a", "que", "se", "su", "es", "le",
}
_RUIDO = {
    "el", "la", "los", "las", "un", "una", "de", "del", "a", "al",
    "y", "o", "que", "se", "por", "en", "con", "su", "lo", "no",
}


def _recortar(texto: str, tope: int) -> str:
    texto = " ".join(texto.split())
    if len(texto) <= tope:
        return texto
    palabras = texto[:tope].split(" ")[:-1] or [texto[:tope]]
    while len(palabras) > 1 and palabras[-1].lower().strip(",;:.-") in _COLGANTES:
        palabras.pop()
    return " ".join(palabras).strip(" ,;:-")


def _cerrar_frase(texto: str, corte_probable: int = 84) -> str:
    """Repara frases cortadas por límite de tokens/longitud («resuene en el Val»):
    si no termina en puntuación y es larga, quita el fragmento final y conectores."""
    t = " ".join((texto or "").split()).strip()
    if not t or t[-1] in ".!?»\"…)":
        return t
    palabras = t.split(" ")
    if len(t) >= corte_probable and len(palabras) > 4:
        palabras.pop()
    while len(palabras) > 3 and palabras[-1].lower().strip(",;:.-") in _COLGANTES:
        palabras.pop()
    return " ".join(palabras).rstrip(" ,;:-") + "."


def _en_mapa(v: float, tope: int) -> float:
    return max(0.0, min(tope - 0.001, v))


def _nombre(rng: Any) -> str:
    return rng.choice(SILABAS_A) + rng.choice(SILABAS_B)


def _linaje(rng: Any) -> str:
    return f"{rng.choice(LIN_PREF)} {rng.choice(LIN_RAIZ)}"


def _nombre_ciudad(rng: Any, existentes: set[str]) -> str:
    for _ in range(30):
        cand = f"{rng.choice(CIUDAD_PREF)} {rng.choice(CIUDAD_SUF)}"
        if cand not in existentes:
            return cand
    return f"Villa {_nombre(rng)}"


def _clave(texto: str) -> frozenset:
    palabras = re.findall(r"[a-záéíóúñü]+", texto.lower())
    return frozenset(p for p in palabras if p not in _RUIDO and len(p) > 2)


def _muy_parecido(texto: str, existentes: list[str]) -> bool:
    nueva = _clave(texto)
    if not nueva:
        return True
    for viejo in existentes:
        previa = _clave(viejo)
        if not previa:
            continue
        solapamiento = len(nueva & previa) / min(len(nueva), len(previa))
        if solapamiento >= 0.6:
            return True
    return False


class Mundo:
    """Núcleo vivo de Mundo Ranuk v4. No-determinista por defecto."""

    SOBRE_VALIDOS = (
        "fe", "felicidad", "energia", "conocimiento",
        "comida", "fecundidad", "mortalidad",
    )
    OFICIOS_COMIDA = ("granjero", "recolector", "pescador")
    OFICIOS_OBRA = ("constructor", "talador", "guardia")

    TERRENO_UTIL = {
        "granjero": (PASTO, ARENA),
        "recolector": (PASTO, BOSQUE, ARENA),
        "talador": (BOSQUE,),
        "constructor": (PIEDRA, PASTO),
        "pescador": (ARENA, PASTO),
        "mercader": (PASTO, ARENA, PIEDRA),
        "alquimista": (PIEDRA, BOSQUE, PASTO),
    }
    OBRA_UTIL = {
        "sacerdote": (TEMPLO, MONUMENTO, SANTUARIO),
        "erudito": (BIBLIOTECA, TALLER),
        "alquimista": (BIBLIOTECA, TALLER, TORRE),
        "guardia": (MURALLA, TORRE),
        "granjero": (GRANJA,),
        "constructor": (RUINA, TALLER, CHOZA),
        "recolector": (MERCADO, GRANJA),
        "mercader": (MERCADO, PUERTO),
    }
    FRACCION_ERUDITO_MAX = 0.14
    FRACCION_EXTRA_MAX = 0.18
    FRACCION_COMIDA_MIN = 0.28

    CATASTROFES = {
        "terremoto":  (PIEDRA, 4, 0.30, "La tierra se parte"),
        "incendio":   (ARENA,  5, 0.28, "El fuego se lleva todo"),
        "inundacion": (AGUA,   3, 0.35, "El agua tapa la aldea"),
        "sequia":     (ARENA,  6, 0.15, "La tierra se vuelve polvo"),
        "erupcion":   (MONTANA, 3, 0.40, "Se levanta una montaña donde no había nada"),
        "bosque":     (BOSQUE, 5, 0.0,  "Un bosque crece de la nada"),
        "vergel":     (PASTO,  6, 0.0,  "El desierto se vuelve pastura"),
    }

    ACCIONES = {
        "inventar": "acc_inventar",
        "promulgar": "acc_promulgar",
        "fundar_gremio": "acc_fundar_gremio",
        "nuevo_oficio": "acc_nuevo_oficio",
        "bautizar_lugar": "acc_bautizar_lugar",
        "bendecir": "acc_bendecir",
        "castigar": "acc_castigar",
        "presagio": "acc_presagio",
        "nombrar_era": "acc_nombrar_era",
        "catastrofe": "acc_catastrofe",
        "fundar_ciudad": "acc_fundar_ciudad",
        "crear_estructura": "acc_crear_estructura",
        "crear_maravilla": "acc_crear_maravilla",
        "promulgar_ley_avanzada": "acc_promulgar_ley_avanzada",
        "crear_fenomeno": "acc_crear_fenomeno",
        "crear_criatura": "acc_crear_criatura",
        "restaurar": "acc_restaurar",
        "expandir_ciudad": "acc_expandir_ciudad",
        "iluminar": "acc_iluminar",
        "multiplicar": "acc_multiplicar",
    }

    def __init__(
        self,
        semilla: int | None = None,
        determinista: bool | None = None,
    ):
        # Si no se fija semilla: entropía pura del sistema operativo (no-determinista).
        if determinista is None:
            self.determinista = semilla is not None and not cfg.NO_DETERMINISTA
            # Mantener compatibilidad con tests legacy que pasan semilla explícita
            if semilla is not None:
                self.determinista = True
        else:
            self.determinista = bool(determinista)

        if semilla is None:
            self.semilla = random.SystemRandom().randrange(1 << 30)
        else:
            self.semilla = int(semilla)

        self.rng = EntropyEngine(semilla=self.semilla, determinista=self.determinista)

        # --- Tiempo y contadores ---
        self.tick = 0
        self.civilizacion = 1
        self.anio_inicio_civ = 0
        self.next_id = 1
        self.next_criatura = 1
        self._next_caravana = 1
        self.nacimientos = 0
        self.muertes = 0
        self.guerras = 0
        self.edades_doradas = 0
        self.intervenciones = 0
        self.ruinas = 0
        self.destruidas = 0
        self.reconstruidas = 0
        self.pico_poblacion = 0
        self.pico_obras = 0
        self.sanacion = 0.0
        # Edad (era) alcanzada: monotónica con histéresis (evita ping-pong de eras)
        self.edad_alcanzada = 0
        self._ticks_bajo_umbral = 0
        self._biomas_version = -1
        # Saber civilizatorio acumulado (bibliotecas, inventos, leyendas, generaciones)
        self.saber_civilizacion = 0.0
        # Historial de pulso vital (para calcular el RSI civilizatorio 0..100)
        self._pulso_rsi: list[float] = []
        self.rsi = 50.0
        self.intelecto_medio = 48.0
        self.perfil_cognitivo = "Pragmática"

        # --- Economía, Cultura, Caos y Entropía ---
        self.comida = 48.0
        self.recursos: dict[str, float] = {
            "comida": 48.0, "madera": 36.0, "piedra": 26.0,
            "metal": 12.0, "cristal": 6.0, "oro": 24.0,
        }
        self.cultura = 15.0
        self.estabilidad = 74.0
        self.caos = cfg.CAOS_INICIAL
        self.fecundidad = 1.0
        self._ultima_racion = 1.0
        self._en_hambruna = False
        self._dias_con_hambre = 0
        self._ticks_calma = 0
        self._ultimo_festival_tick = -999
        self._proximo_mutacion_tick = cfg.EVENTO_MUTAR_CADA

        # --- Geografía rica ---
        geo = mapgen.generar_geografia(self.semilla)
        self.arquetipo_mapa: str = geo["arquetipo"]
        self.mapa: list[list[int]] = geo["mapa"]
        self.elevacion: list[list[float]] = geo["elevacion"]
        self.humedad: list[list[float]] = geo["humedad"]
        self.biomas: list[list[str]] = geo["biomas"]
        self.fertilidad: list[list[float]] = geo["fertilidad"]
        self.rios: list[list[list[float]]] = geo["rios"]
        self.version_mapa = 0

        self.region: list[list[int]] = []
        self.regiones: dict[int, dict[str, Any]] = {}
        self._region_de_mapa: int | None = None
        self._rutas: dict = {}
        self.caminos: set[tuple[int, int]] = set()
        self._red_vial_cache: set[tuple[int, int]] = set()
        self._red_vial_version = -1

        # --- Entidades y memoria histórica ---
        self.agentes: list[Agente] = []
        self.edificios: list[Edificio] = []
        self.criaturas: list[Criatura] = []
        self.caravanas: list[dict[str, Any]] = []
        self.lugares: list[dict[str, Any]] = []
        self.gremios: list[dict[str, str]] = []
        self.facciones: dict[str, Faccion] = {}
        self.reliquias: list[Reliquia] = []
        self.vectores: list[VectorVisual] = []
        self.inventos: list[str] = []
        self.leyes: list[str] = []
        self.leyes_activas: list[dict[str, Any]] = []
        self.oficios_extra: list[str] = []
        self.nombres_edad: dict[int, str] = {}
        self.presagios: list[str] = []
        self.tipos_obra: dict[str, dict[str, Any]] = {}
        self.maravillas: set[str] = set()
        self.fenomenos: list[dict[str, Any]] = []
        self.especies: dict[str, dict[str, Any]] = {}
        self.edades_al_morir: list[int] = []
        self.lider_id = -1
        self.lideres: list[dict[str, Any]] = []
        self.leyendas: list[dict[str, Any]] = []
        self.civilizaciones: list[dict[str, Any]] = []
        self.visitantes: list[dict[str, Any]] = []
        self.marcas_planares: list[dict[str, Any]] = []
        self.objetos_mundo: list[dict[str, Any]] = []
        self.interacciones: list[dict[str, Any]] = []
        self._obj_seq = 1
        self._ultimo_desastre_tick = -999
        self._ultimo_visitante_tick = -999
        self.clima = "despejado"
        self.clima_hasta = 4
        self._cadena: list[dict[str, Any]] = []
        self.cambios: list[dict[str, Any]] = []
        self.eventos: list[dict[str, Any]] = []

        # --- Motor Evolutivo de Eventos y Arcos Narrativos ---
        self.event_engine = EventGenesisEngine()

        # --- Subsistemas v7.0 (NO consumen self.rng en init!) ---
        self.estacion_anomala: str = ""
        self.estacion_anomala_hasta: int = 0
        self.transformaciones_mapa: list[dict[str, Any]] = []
        self.minerales_mapa: dict[str, str] = {}
        self.zonas_reconstruccion: list[dict[str, Any]] = []
        self.clanes: dict[str, Clan] = {}
        self.mercado: dict[str, Any] = {
            "precios": {"comida": 10.0, "madera": 8.0, "piedra": 9.0, "pescado": 11.0, "caza": 12.0, "mineral": 16.0, "cristal": 28.0},
            "rutas_activas": [], "rutas_pesqueras": 0, "volumen_total": 0.0, "crisis_pesquera": False,
        }
        self.mitos: list[dict[str, Any]] = []
        self.subsuelo: list[list[int]] = []
        self.subsuelo_descubierto: list[list[int]] = []
        self.accesos_subsuelo: list[dict[str, Any]] = []
        self.asentamientos_sub: list[dict[str, Any]] = []
        self.criaturas_sub: list[dict[str, Any]] = []
        self.version_subsuelo: int = 0

        self._poblar()
        _ecology.asignar_minerales_montanas(self)
        _clans_economy.asegurar_clanes(self)
        _genetics.hidratar_genomas_existentes(self)
        _genetics.asegurar_fauna_marina(self)
        _underground.inicializar_subsuelo(self)

    # ---------- Regiones y Pathfinding ----------

    def _calcular_regiones(self) -> None:
        self.region = [[-1] * cfg.MAP_W for _ in range(cfg.MAP_H)]
        self.regiones = {}
        siguiente = 0
        for y0 in range(cfg.MAP_H):
            for x0 in range(cfg.MAP_W):
                if self.region[y0][x0] != -1:
                    continue
                agua = self.mapa[y0][x0] == AGUA
                if not agua and self.mapa[y0][x0] not in TRANSITABLE:
                    continue
                pila = [(x0, y0)]
                self.region[y0][x0] = siguiente
                casillas = []
                while pila:
                    x, y = pila.pop()
                    casillas.append((x, y))
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = x + dx, y + dy
                        if not (0 <= nx < cfg.MAP_W and 0 <= ny < cfg.MAP_H):
                            continue
                        if self.region[ny][nx] != -1:
                            continue
                        t = self.mapa[ny][nx]
                        if (t == AGUA) != agua or (not agua and t not in TRANSITABLE):
                            continue
                        self.region[ny][nx] = siguiente
                        pila.append((nx, ny))
                self.regiones[siguiente] = {"agua": agua, "casillas": casillas}
                siguiente += 1
        self._region_de_mapa = self.version_mapa
        self._rutas.clear()

    def _asegurar_regiones(self) -> None:
        if self._region_de_mapa != self.version_mapa:
            self._calcular_regiones()

    def region_en(self, x: int, y: int) -> int:
        self._asegurar_regiones()
        if 0 <= x < cfg.MAP_W and 0 <= y < cfg.MAP_H:
            return self.region[y][x]
        return -1

    def _region_principal(self) -> int:
        self._asegurar_regiones()
        tierra = {r: info for r, info in self.regiones.items() if not info.get("agua")}
        if not tierra:
            return -1
        return max(tierra.keys(), key=lambda r: len(tierra[r].get("casillas") or []))

    def calles_ciudad(self, lugar: dict[str, Any]) -> set[tuple[int, int]]:
        if not lugar.get("ciudad") or lugar.get("caida"):
            return set()
        cx, cy = int(lugar["x"]), int(lugar["y"])
        radio = 5 + min(3, int(lugar.get("crecida", 0))) * 2
        calles = set()
        for y in range(max(0, cy - radio), min(cfg.MAP_H, cy + radio + 1)):
            for x in range(max(0, cx - radio), min(cfg.MAP_W, cx + radio + 1)):
                if self.mapa[y][x] not in TRANSITABLE:
                    continue
                if (x - cx) % 4 == 0 or (y - cy) % 4 == 0:
                    calles.add((x, y))
        return calles

    def todas_las_calles(self) -> set[tuple[int, int]]:
        calles = set()
        for l in self.lugares:
            if l.get("ciudad") and not l.get("caida"):
                calles.update(self.calles_ciudad(l))
        return calles

    def red_vial(self) -> set[tuple[int, int]]:
        if self._red_vial_version != self.version_mapa:
            self._actualizar_red_vial()
        return self._red_vial_cache

    def _actualizar_red_vial(self) -> None:
        self.caminos = {
            (x, y) for x, y in self.caminos
            if 0 <= x < cfg.MAP_W and 0 <= y < cfg.MAP_H and self.mapa[y][x] in TRANSITABLE
        }
        self._red_vial_cache = set(self.caminos) | self.todas_las_calles()
        self._red_vial_version = self.version_mapa

    def _conectar_ciudad(self, nueva: dict[str, Any]) -> None:
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida") and l is not nueva]
        if not ciudades:
            return
        r_nueva = self.region_en(int(nueva["x"]), int(nueva["y"]))
        if r_nueva == -1:
            return
        vecinas = [c for c in ciudades if self.region_en(int(c["x"]), int(c["y"])) == r_nueva]
        if not vecinas:
            return
        vecinas.sort(key=lambda c: (c["x"] - nueva["x"]) ** 2 + (c["y"] - nueva["y"]) ** 2)
        for c in vecinas[:2]:
            ruta = self._camino(int(nueva["x"]), int(nueva["y"]), int(c["x"]), int(c["y"]))
            for pt in ruta:
                if self.mapa[pt[1]][pt[0]] in TRANSITABLE:
                    self.caminos.add(pt)
        self.version_mapa += 1
        self._actualizar_red_vial()
        self._rutas.clear()

    def _lotes_disponibles_ciudad(self, l: dict[str, Any], tipo: str) -> list[tuple[int, int]]:
        cx, cy = int(l["x"]), int(l["y"])
        radio = 5 + min(3, int(l.get("crecida", 0))) * 2
        ocupadas = {(e.x, e.y) for e in self.edificios}
        candidatos = []
        for y in range(max(0, cy - radio), min(cfg.MAP_H, cy + radio + 1)):
            for x in range(max(0, cx - radio), min(cfg.MAP_W, cx + radio + 1)):
                if (x, y) in ocupadas or self.mapa[y][x] not in TRANSITABLE:
                    continue
                dx, dy = x - cx, y - cy
                if dx % 4 == 0 or dy % 4 == 0:
                    continue
                candidatos.append((x, y, max(abs(dx), abs(dy))))
        if not candidatos:
            return []
        if tipo in (TEMPLO, MONUMENTO, BIBLIOTECA, FUENTE, SANTUARIO):
            candidatos.sort(key=lambda p: (p[2], self.rng.random()))
        elif tipo in (GRANJA, MURALLA):
            candidatos.sort(key=lambda p: (-p[2], self.rng.random()))
        else:
            candidatos.sort(key=lambda p: (abs(p[2] - 3.0), self.rng.random()))
        return [(x, y) for x, y, _ in candidatos]

    def _camino(self, ox: int, oy: int, dx: int, dy: int) -> list[tuple[int, int]]:
        self._asegurar_regiones()
        origen, destino = (ox, oy), (dx, dy)
        r = self.region[oy][ox]
        if r == -1 or r != self.region[dy][dx]:
            return []
        clave = (origen, destino)
        if clave in self._rutas:
            return self._rutas[clave]

        red = self.red_vial()
        h = lambda a, b: abs(a[0] - b[0]) + abs(a[1] - b[1])
        cola = [(h(origen, destino), 0.0, origen)]
        de_donde: dict[tuple[int, int], tuple[int, int]] = {}
        costo = {origen: 0.0}
        visitados = 0
        while cola:
            _, g, actual = heapq.heappop(cola)
            visitados += 1
            if actual == destino or visitados > 2200:
                break
            for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                nx, ny = actual[0] + ddx, actual[1] + ddy
                if not (0 <= nx < cfg.MAP_W and 0 <= ny < cfg.MAP_H):
                    continue
                if self.region[ny][nx] != r:
                    continue
                if ddx and ddy and (self.region[actual[1]][nx] != r or self.region[ny][actual[0]] != r):
                    continue
                paso = 1.4 if ddx and ddy else 1.0
                if (nx, ny) in red:
                    paso *= 0.55
                ng = g + paso
                if ng < costo.get((nx, ny), 1e9):
                    costo[(nx, ny)] = ng
                    de_donde[(nx, ny)] = actual
                    heapq.heappush(cola, (ng + h((nx, ny), destino), ng, (nx, ny)))

        if destino not in de_donde and destino != origen:
            self._rutas[clave] = []
            return []
        ruta = [destino]
        while ruta[-1] != origen:
            ruta.append(de_donde[ruta[-1]])
        ruta.reverse()
        if len(self._rutas) > 900:
            self._rutas.clear()
        self._rutas[clave] = ruta
        return ruta

    def _casilla_libre(self, solo_continente: bool = False) -> tuple[int, int]:
        if solo_continente:
            main = self._region_principal()
            if main >= 0:
                cas = self.regiones[main].get("casillas") or []
                if cas:
                    return self.rng.choice(cas)
        for _ in range(500):
            x = self.rng.randrange(cfg.MAP_W)
            y = self.rng.randrange(cfg.MAP_H)
            if self.mapa[y][x] in TRANSITABLE:
                return x, y
        return cfg.MAP_W // 2, cfg.MAP_H // 2

    def _casilla_para_ciudad(self) -> tuple[int, int] | None:
        """Busca un punto libre en el continente respetando distancia mínima a otras ciudades."""
        main = self._region_principal()
        casillas = (self.regiones.get(main, {}).get("casillas") or []) if main >= 0 else []
        if not casillas:
            return self._casilla_libre()
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        min_d2 = cfg.MIN_DIST_CIUDADES ** 2
        muestra = self.rng.sample(casillas, min(140, len(casillas)))
        for x, y in muestra:
            if not (4 <= x < cfg.MAP_W - 4 and 4 <= y < cfg.MAP_H - 4):
                continue
            if self.mapa[y][x] not in (PASTO, ARENA, BOSQUE):
                continue
            if all((x - c["x"]) ** 2 + (y - c["y"]) ** 2 >= min_d2 for c in ciudades):
                return x, y
        return None

    # ---------- Génesis ----------

    def _crear_faccion(self, nombre: str, ideologia: str = "", proposito: str = "") -> Faccion:
        if nombre in self.facciones:
            return self.facciones[nombre]
        idx = len(self.facciones)
        fac = Faccion(
            nombre=nombre,
            ideologia=ideologia or self.rng.choice(IDEOLOGIAS),
            proposito=proposito or "moldear el destino del continente",
            color=COLORES_FACCION[idx % len(COLORES_FACCION)],
            emblema=EMBLEMAS[idx % len(EMBLEMAS)],
            fundada_anio=self.anio,
            lema=self.rng.choice([
                "Bajo el cielo incierto", "Fuego, grano y memoria",
                "Ningún mapa es definitivo", "Curiosidad sin fronteras",
                "La ley que respira", "Entre el orden y el asombro",
            ]),
        )
        for otra in self.facciones.values():
            rel = self.rng.randint(-15, 30)
            fac.relaciones[otra.nombre] = rel
            otra.relaciones[nombre] = rel
        self.facciones[nombre] = fac
        if not any(g["nombre"] == nombre for g in self.gremios):
            self.gremios.append({"nombre": nombre, "proposito": fac.proposito})
        return fac

    def _poblar(self) -> None:
        """Funda la civilización inicial con 2 ciudades base, 2 facciones, fauna y 14 habitantes."""
        self._asegurar_regiones()
        # Facciones iniciales con ideología y heráldica
        f1 = self._crear_faccion(FACCION_INICIAL, "teocratica", f"custodiar la ley viva de {cfg.SOBERANA}")
        nombre_f2 = self.rng.choice([
            "Gremio del Horizonte", "Cofradía de los Cartógrafos",
            "Orden del Reloj Libre", "Liga de los Mercaderes del Alba",
        ])
        f2 = self._crear_faccion(nombre_f2, self.rng.choice(["gremial", "erudita", "mercantil", "caos_creativo"]),
                                 "explorar, comerciar y desafiar lo previsible")

        # Primera capital
        pos1 = self._casilla_para_ciudad() or self._casilla_libre(solo_continente=True)
        cx, cy = pos1
        cap_nombre = _nombre_ciudad(self.rng, set())
        self._fundar_ciudad_en(cap_nombre, cx, cy, inicial=True)

        # Segunda villa a distancia para que desde el inicio haya rutas, comercio y diplomacia
        pos2 = self._casilla_para_ciudad()
        ciudades_act = [cap_nombre]
        if pos2:
            c2_nombre = _nombre_ciudad(self.rng, {cap_nombre})
            self._fundar_ciudad_en(c2_nombre, pos2[0], pos2[1], inicial=True)
            ciudades_act.append(c2_nombre)

        # Poblar habitantes iniciales con diversidad de oficios, rasgos y vínculos
        for idx in range(cfg.POP_INICIAL):
            ciudad_nom = ciudades_act[idx % len(ciudades_act)]
            c_obj = next((l for l in self.lugares if l["nombre"] == ciudad_nom), None)
            bx, by = (int(c_obj["x"]), int(c_obj["y"])) if c_obj else (cx, cy)
            px, py = bx, by
            for _ in range(30):
                tx = max(0, min(cfg.MAP_W - 1, bx + self.rng.randint(-3, 3)))
                ty = max(0, min(cfg.MAP_H - 1, by + self.rng.randint(-3, 3)))
                if self.mapa[ty][tx] in TRANSITABLE:
                    px, py = tx, ty
                    break
            oficio = OFICIOS[idx % len(OFICIOS)]
            fac = f1.nombre if idx % 3 != 0 else f2.nombre
            a = self._nacer(px, py, edad=self.rng.randint(15, 38), oficio=oficio, faccion=fac, ciudad=ciudad_nom)
            a.recordar(f"Fundador de {ciudad_nom} en el amanecer del mundo.")

        # Sembrar vínculos iniciales (amistades, parejas, rivalidades)
        vivos = self.vivos
        for i in range(min(6, len(vivos) // 2)):
            a, b = vivos[i], vivos[-(i + 1)]
            if a.id != b.id:
                tipo_rel = self.rng.choice(["amistad", "pareja", "rival", "mentor"])
                peso = self.rng.randint(40, 80) if tipo_rel != "rival" else self.rng.randint(-60, -20)
                a.relaciones[str(b.id)] = {"tipo": tipo_rel, "peso": peso, "nombre": b.nombre}
                b.relaciones[str(a.id)] = {"tipo": tipo_rel, "peso": peso, "nombre": a.nombre}

        # Sembrar 2 especies iniciales en mundos vivos (no-deterministas)
        if _proc and not self.determinista:
            spec1 = _proc.generar_especie_random(self.rng)
            spec1["conducta"] = self.rng.choice(["voladora", "manada", "simbiosis"])
            self.acc_crear_criatura(**spec1)
            spec2 = _proc.generar_especie_random(self.rng)
            spec2["conducta"] = "acuatica"
            self.acc_crear_criatura(**spec2)

        self.registrar(
            "genesis",
            f"{cfg.DIOS} enciende Mundo Ranuk ({self.arquetipo_mapa}). "
            f"{cfg.POP_INICIAL} almas fundan {cap_nombre} bajo la mirada de {cfg.SOBERANA}.",
            importancia=90,
            dominio="cosmos",
            logica="cosmica",
            titular=f"Génesis: despierta {cap_nombre} en un mundo sin guion",
            x=float(cx), y=float(cy),
        )

    def _fundar_ciudad_en(self, nombre: str, cx: int, cy: int, inicial: bool = False) -> dict[str, Any]:
        nueva = {
            "nombre": nombre,
            "x": cx,
            "y": cy,
            "tick": self.tick,
            "ciudad": True,
            "especialidad": self.rng.choice(ESPECIALIDADES_CIUDAD),
            "estabilidad": round(self.rng.uniform(68, 86), 1),
            "cultura": round(self.rng.uniform(10, 24), 1),
            "escudo_seed": self.rng.randrange(1, 999999),
            "lema": self.rng.choice([
                "Raíces en la tormenta", "Donde el mapa cobra vida",
                "Puerto de mil asombros", "Voz de la piedra viva",
                "Semilla y horizonte", "Entre la razón y el vértigo",
            ]),
            "almacen": {"comida": 18.0, "madera": 14.0, "piedra": 10.0, "metal": 4.0, "cristal": 2.0, "oro": 10.0},
            "crecida": 0,
            "obras": 0,
            "pico_obras": 0,
        }
        tipos = [TEMPLO, CHOZA, GRANJA, TALLER, MERCADO] if inicial else [TEMPLO, CHOZA, CHOZA, GRANJA, TALLER, TORRE]
        puestas = []
        for tipo in tipos:
            lotes = self._lotes_disponibles_ciudad(nueva, tipo)
            if not lotes:
                continue
            x, y = lotes[0]
            self.edificios.append(Edificio(tipo, x, y, self.tick, ciudad=nombre))
            puestas.append([x, y])
        nueva["obras"] = len(puestas)
        nueva["pico_obras"] = len(puestas)
        self.lugares.append(nueva)
        self._conectar_ciudad(nueva)
        self.cambios.append({"tick": self.tick, "tipo": "ciudad", "nombre": nombre, "puntos": puestas})
        return nueva

    def _nacer(
        self,
        x: int,
        y: int,
        edad: int = 0,
        oficio: str | None = None,
        faccion: str | None = None,
        linaje: str | None = None,
        ciudad: str = "",
        padre_iq: float | None = None,
    ) -> Agente:
        rasgos = []
        for _ in range(2):
            r = _proc.generar_rasgo_personaje(self.rng) if _proc else self.rng.choice(("curioso", "audaz", "sereno", "lúcido"))
            if r not in rasgos:
                rasgos.append(r)
        a = Agente(
            id=self.next_id,
            nombre=_nombre(self.rng),
            linaje=linaje or _linaje(self.rng),
            ciudad=ciudad or self._ciudad_mas_cercana(x, y),
            x=float(x), y=float(y), tx=float(x), ty=float(y),
            oficio=oficio or self.rng.choice(OFICIOS),
            faccion=faccion or FACCION_INICIAL,
            edad=edad,
            esperanza_propia=self.rng.randint(52, 78),
            ambicion=round(self.rng.uniform(12, 92), 1),
            curiosidad=round(self.rng.uniform(15, 95), 1),
            excentricidad=round(self.rng.uniform(5, 75), 1),
            carisma=round(self.rng.uniform(15, 90), 1),
            riqueza=round(self.rng.uniform(5, 25), 1),
            tono=self.rng.randint(0, 359),
            rasgo=rasgos[0] if rasgos else "curioso",
            rasgos=rasgos,
        )
        a.leyenda = cronica.sortear_leyenda(self.rng) or ""
        _cognition.inicializar_intelecto_agente(a, self.rng, padre_iq=padre_iq)
        self.next_id += 1
        self.agentes.append(a)
        if a.leyenda:
            a.recordar("Nació marcado por una estrella singular.")
            self.registrar(
                "leyenda_nace",
                f"Nace {a.nombre} {a.linaje} en {a.ciudad or 'la comarca'}. Un presagio sutil rodea su cuna.",
                importancia=74, dominio="mito", logica="extranha",
                titular=f"Presagio en {a.ciudad or 'la aldea'}: nace {a.nombre}",
                x=float(x), y=float(y),
            )
        return a

    def _ciudad_mas_cercana(self, x: float, y: float) -> str:
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        if not ciudades:
            return ""
        c = min(ciudades, key=lambda l: (l["x"] - x) ** 2 + (l["y"] - y) ** 2)
        return c["nombre"]

    # ---------- Propiedades derivadas ----------

    @property
    def vivos(self) -> list[Agente]:
        return [a for a in self.agentes if a.vivo]

    @property
    def anio(self) -> int:
        return self.tick // cfg.DAYS_PER_YEAR

    @property
    def estacion(self) -> str:
        return _ecology.estacion_actual(self.tick)

    @property
    def conocimiento_total(self) -> float:
        return sum(a.conocimiento for a in self.vivos) + float(getattr(self, "saber_civilizacion", 0.0))

    @property
    def tier_era(self) -> int:
        """Nivel arquitectónico visual (1: Madera, 2: Piedra, 3: Mármol/Oro, 4: Cristal/Astral)."""
        e = self.indice_edad
        if e <= 1:
            return 1
        if e <= 4:
            return 2
        if e <= 8:
            return 3
        return 4

    @property
    def estado_rsi(self) -> str:
        r = float(getattr(self, "rsi", 50.0))
        if r >= 70.0:
            return "euforia"
        if r <= 30.0:
            return "agotado"
        return "equilibrado"

    def _actualizar_rsi_y_evolucion(self) -> None:
        """Actualiza cada año el RSI civilizatorio (14 períodos), el saber acumulado
        de bibliotecas/maravillas y la mejora visual de edificios maduros (niveles 1→4)."""
        if self.tick % cfg.DAYS_PER_YEAR != 0 or not self.vivos:
            return
        # 1) Legado institucional de saber (permite cruzar eras a lo largo de los siglos)
        bibs = sum(1 for e in self.edificios if e.tipo == BIBLIOTECA)
        marav = len(self.maravillas)
        ganancia = 14.0 + bibs * 6.5 + marav * 4.0 + len(self.inventos) * 1.2
        self.saber_civilizacion = round(float(getattr(self, "saber_civilizacion", 0.0)) + ganancia, 1)

        # 2) Índice de Impulso / RSI Civilizatorio (0..100, ventana de 14 años)
        pob_norm = 100.0 * len(self.vivos) / max(1, self.techo_poblacion)
        oro_norm = min(100.0, float(self.recursos.get("oro", 0.0)) / 180.0)
        pulso = 0.30 * self.felicidad_media + 0.25 * pob_norm + 0.20 * self.estabilidad + 0.15 * oro_norm + 0.10 * self.devocion
        hist = getattr(self, "_pulso_rsi", [])
        hist.append(round(pulso, 2))
        if len(hist) > 16:
            hist = hist[-16:]
        self._pulso_rsi = hist
        if len(hist) >= 4:
            ganas, perdidas = 0.0, 0.0
            for i in range(1, len(hist)):
                d = hist[i] - hist[i - 1]
                if d >= 0:
                    ganas += d
                else:
                    perdidas -= d
            n = len(hist) - 1
            ag, al = ganas / n, perdidas / n
            if al < 1e-6:
                self.rsi = 85.0 if ag > 0.05 else 50.0
            else:
                rs = ag / al
                self.rsi = round(100.0 - (100.0 / (1.0 + rs)), 1)

        # 3) Evolución arquitectónica: edificios maduros suben de nivel (1 -> tier_era, máx 4)
        techo_nv = self.tier_era
        mejorables = [
            e for e in self.edificios
            if e.tipo != RUINA and getattr(e, "nivel", 1) < techo_nv and (self.tick - e.tick) >= cfg.DAYS_PER_YEAR * 18
        ]
        if mejorables and self.recursos.get("oro", 0.0) >= 60.0:
            elegido = self.rng.choice(mejorables)
            elegido.nivel = min(4, getattr(elegido, "nivel", 1) + 1)
            self.recursos["oro"] = max(0.0, round(self.recursos.get("oro", 0.0) - 25.0, 1))
            self.cambios.append({
                "tick": self.tick, "tipo": "upgrade", "centro": [elegido.x, elegido.y],
                "edificio": elegido.tipo, "nivel": elegido.nivel,
            })

    def _indice_edad_crudo(self) -> int:
        total = self.conocimiento_total
        i = 0
        while total >= umbral_edad(i + 1):
            i += 1
            if i > 60:
                break
        return i

    @property
    def indice_edad(self) -> int:
        return max(0, int(getattr(self, "edad_alcanzada", 0)))

    def _actualizar_edad(self) -> None:
        """Avanza la era cuando se cruza el umbral; sólo retrocede (Edad Oscura)
        si el saber cae por debajo del 50% del umbral durante 2 años seguidos.
        La muerte de un único sabio ya no provoca ping-pong de eras."""
        crudo = self._indice_edad_crudo()
        actual = self.indice_edad
        if crudo > actual:
            self.edad_alcanzada = crudo
            self._ticks_bajo_umbral = 0
            return
        if actual > 0 and self.conocimiento_total < 0.5 * umbral_edad(actual):
            self._ticks_bajo_umbral += 1
            if self._ticks_bajo_umbral >= cfg.DAYS_PER_YEAR * 2:
                self.edad_alcanzada = max(crudo, actual - 1)
                self._ticks_bajo_umbral = 0
                self.registrar(
                    "edad_oscura",
                    "El saber se ha dispersado tanto que la civilización retrocede: comienza una Edad Oscura.",
                    importancia=89, dominio="historia",
                    titular="Edad Oscura: la civilización retrocede",
                )
        else:
            self._ticks_bajo_umbral = 0

    @property
    def era(self) -> str:
        return self.nombres_edad.get(self.indice_edad, nombre_edad(self.indice_edad))

    @property
    def edad_media(self) -> float:
        v = self.vivos
        return sum(a.edad for a in v) / len(v) if v else 0.0

    @property
    def esperanza_vida(self) -> float:
        return sum(self.edades_al_morir) / len(self.edades_al_morir) if self.edades_al_morir else 0.0

    @property
    def racion(self) -> float:
        return round(self._ultima_racion * 100.0, 1)

    @property
    def cohesion(self) -> float:
        v = self.vivos
        if not v:
            return 0.0
        cuenta: dict[str, int] = {}
        for a in v:
            cuenta[a.faccion] = cuenta.get(a.faccion, 0) + 1
        return round(100.0 * max(cuenta.values()) / len(v), 1)

    @property
    def especializacion(self) -> int:
        return len({a.oficio for a in self.vivos})

    @property
    def indice_saber(self) -> float:
        i = self.indice_edad
        piso, techo = umbral_edad(i), umbral_edad(i + 1)
        if techo <= piso:
            return 100.0
        return max(0.0, min(100.0, 100.0 * (self.conocimiento_total - piso) / (techo - piso)))

    @property
    def saber_absoluto(self) -> float:
        return round(self.conocimiento_total, 1)

    @property
    def nivel_saber(self) -> str:
        escala = min(100.0, 100.0 * self.conocimiento_total / SABER_MAXIMO)
        etiqueta = NIVELES_SABER[0][1]
        for umbral, nombre in NIVELES_SABER:
            if escala >= umbral:
                etiqueta = nombre
        if self.indice_edad >= len(EDADES_BASE):
            etiqueta = "más allá del saber"
        return etiqueta

    @property
    def devocion(self) -> float:
        v = self.vivos
        return sum(a.fe for a in v) / len(v) if v else 0.0

    @property
    def felicidad_media(self) -> float:
        v = self.vivos
        return sum(a.felicidad for a in v) / len(v) if v else 0.0

    @property
    def lider(self) -> Agente | None:
        return next((a for a in self.vivos if a.id == self.lider_id), None)

    @property
    def techo_poblacion(self) -> int:
        granjas = sum(1 for e in self.edificios if e.tipo == GRANJA)
        techos = sum(1 for e in self.edificios if e.tipo in (CHOZA, TORRE))
        soporte = sum(1 for e in self.edificios if e.tipo in (MERCADO, TALLER, PUERTO))
        extra = sum(
            1.2 for e in self.edificios
            if (self.tipos_obra.get(e.tipo, {}).get("efecto") or {}).get("sobre") in ("comida", "fecundidad")
        )
        return int(min(cfg.POP_TECHO_DURO, 22 + granjas * 3.8 + techos * 2.4 + soporte * 1.9 + extra))

    @property
    def techo_obras(self) -> int:
        vivos = max(1, len(self.vivos))
        por_gente = int((4.2 + min(1.8, self.conocimiento_total / 7000)) * vivos + 16)
        caminable = sum(1 for fila in self.mapa for t in fila if t in TRANSITABLE)
        return max(10, min(por_gente, int(caminable * 0.22)))

    @property
    def rendimiento(self) -> float:
        saber = 1.0 + min(1.8, self.conocimiento_total / 5500.0)
        riego = 1.0 + min(0.35, sum(1 for e in self.edificios if e.tipo == GRANJA) * 0.008)
        return saber * riego

    @property
    def resistencia(self) -> float:
        murallas = sum(1 for e in self.edificios if e.tipo == MURALLA)
        torres = sum(1 for e in self.edificios if e.tipo == TORRE)
        saber = min(0.30, self.conocimiento_total / 9000.0)
        obra = min(0.30, murallas * 0.035 + torres * 0.025)
        granero = 0.12 if self.comida > 8 * len(self.vivos) else 0.0
        return min(0.75, saber + obra + granero)

    def registrar(
        self,
        tipo: str,
        texto: str,
        importancia: int | None = None,
        dominio: str | None = None,
        logica: str = "logica",
        titular: str | None = None,
        x: float | None = None,
        y: float | None = None,
    ) -> dict[str, Any]:
        if importancia is None:
            imp_map = {
                "extincion": 96, "era": 88, "genesis": 90, "guerra": 84,
                "erupcion": 83, "terremoto": 82, "peste": 80, "leyenda": 82,
                "ciudad_cae": 81, "genesis_evento": 80, "milagro": 78,
                "edad_dorada": 79, "inundacion": 76, "rebelion": 78,
                "hambruna": 75, "cisma": 74, "lider": 70, "templo": 60,
                "monumento": 68, "comercio": 36, "obra": 32, "nacimiento": 20, "muerte": 24,
            }
            importancia = imp_map.get(tipo, 68 if tipo.startswith("demiurgo:") else 50)
        if dominio is None:
            if tipo.startswith("evento:"):
                dominio = tipo.split(":", 1)[1]
            elif tipo.startswith("demiurgo:"):
                dominio = "dios"
            elif tipo in ("erupcion", "terremoto", "inundacion", "erosion"):
                dominio = "geologia"
            elif tipo in ("guerra", "rebelion", "asedio"):
                dominio = "politica"
            elif tipo in ("clima",):
                dominio = "clima"
            elif tipo in ("comercio",):
                dominio = "economia"
            else:
                dominio = "historia"
        ev = {
            "tick": self.tick,
            "anio": self.anio,
            "era": self.era,
            "tipo": tipo,
            "texto": texto,
            "titular": titular,
            "importancia": int(importancia),
            "dominio": dominio,
            "logica": logica,
            "x": x,
            "y": y,
            "narrado": None,
        }
        self.eventos.append(ev)
        if len(self.eventos) > 400:
            self.eventos = self.eventos[-400:]
        return ev

    # ---------- Diplomacia y Facciones ----------

    def ajustar_diplomacia(
        self, f1: str, f2: str, delta: int, tratado: str | None = None
    ) -> None:
        if not f1 or not f2 or f1 == f2:
            return
        o1 = self.facciones.get(f1) or self._crear_faccion(f1)
        o2 = self.facciones.get(f2) or self._crear_faccion(f2)
        nuevo = max(-100, min(100, o1.relaciones.get(f2, 0) + delta))
        o1.relaciones[f2] = nuevo
        o2.relaciones[f1] = nuevo
        if tratado:
            o1.tratados[f2] = tratado
            o2.tratados[f1] = tratado
        elif nuevo >= 55 and o1.tratados.get(f2) != "alianza":
            o1.tratados[f2] = o2.tratados[f1] = "alianza"
        elif nuevo <= -55 and o1.tratados.get(f2) != "guerra":
            o1.tratados[f2] = o2.tratados[f1] = "guerra"

    def _podar_facciones_vacias(self) -> None:
        """Elimina facciones sin habitantes vivos. La facción fundacional nunca se
        borra (es la facción por defecto), pero si queda vacía se archiva: pierde
        sus guerras y alianzas para no seguir actuando como facción fantasma."""
        activas = {a.faccion for a in self.vivos}
        muertas = [k for k in list(self.facciones) if k != FACCION_INICIAL and k not in activas]
        if FACCION_INICIAL in self.facciones and FACCION_INICIAL not in activas:
            ini = self.facciones[FACCION_INICIAL]
            if ini.relaciones or ini.tratados:
                ini.relaciones.clear()
                ini.tratados.clear()
                for f in self.facciones.values():
                    f.relaciones.pop(FACCION_INICIAL, None)
                    f.tratados.pop(FACCION_INICIAL, None)
        for m in muertas:
            self.facciones.pop(m, None)
            for f in self.facciones.values():
                f.relaciones.pop(m, None)
                f.tratados.pop(m, None)
        if muertas:
            vivas_set = set(self.facciones)
            self.gremios = [g for g in self.gremios if g["nombre"] in vivas_set]

    def fundar_faccion_emergente(self, lider_agente: Agente | None = None) -> Faccion:
        self._podar_facciones_vacias()
        if len(self.facciones) >= cfg.MAX_FACCIONES:
            return self.rng.choice(list(self.facciones.values()))
        pref = self.rng.choice(["Orden", "Liga", "Círculo", "Hermandad", "Pacto", "Vanguardia", "Sindicato"])
        suf = self.rng.choice([
            "del Cristal", "de la Bruma", "del Alba", "de los Espejos",
            "del Reloj", "de la Semilla", "del Horizonte", "de los Ecos",
            "de la Cabra Sabia", "del Cometa", "de la Marea",
        ])
        nombre = f"{pref} {suf}"
        if nombre in self.facciones:
            nombre = f"{pref} {_nombre(self.rng)}"
        fac = self._crear_faccion(nombre)
        if lider_agente and lider_agente.vivo:
            lider_agente.faccion = nombre
            lider_agente.recordar(f"Fundó la facción «{nombre}».")
        for a in self.rng.sample(self.vivos, min(3, len(self.vivos))) if self.vivos else []:
            a.faccion = nombre
        return fac

    def _pulso_diplomatico(self) -> None:
        """Evolución orgánica de relaciones, pactos, escaramuzas de guerra y paces."""
        if self.tick % 18 != 0 or len(self.facciones) < 2:
            return
        if self.tick % 90 == 0:
            self._podar_facciones_vacias()
        activas = {a.faccion for a in self.vivos}
        nombres = [k for k in self.facciones if k in activas]
        if len(nombres) < 2:
            return
        f1, f2 = self.rng.sample(nombres, 2)
        o1, o2 = self.facciones[f1], self.facciones[f2]
        # Afinidad ideológica + ruido no-determinista
        compat = 5 if o1.ideologia == o2.ideologia else self.rng.randint(-14, 12)
        pulso = int(self.rng.chaos_pulse(self.caos) * 20)
        tratado_prev = o1.tratados.get(f2)
        self.ajustar_diplomacia(f1, f2, compat + pulso)
        rel = o1.relaciones.get(f2, 0)
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]

        # Si hay guerra vigente: posibilidad real de escaramuza o tratado de paz
        if o1.tratados.get(f2) == "guerra":
            if rel > -18 and self.rng.random() < 0.45:
                o1.tratados.pop(f2, None)
                o2.tratados.pop(f1, None)
                self.registrar(
                    "alianza",
                    f"{f1} y {f2} firman un armisticio tras años de hostilidades.",
                    importancia=78, dominio="politica",
                    titular=f"Armisticio entre {f1} y {f2}",
                )
            elif len(self.vivos) > 20 and self.rng.random() < 0.22:
                self.guerras += 1
                caidos = self._batalla(f"conflicto entre {f1} y {f2}", radio=9)
                self.recursos["oro"] = max(0.0, round(self.recursos.get("oro", 0.0) * 0.90, 1))
                self.estabilidad = max(20.0, round(self.estabilidad - 7.5, 1))
                for a in self.vivos:
                    a.felicidad = max(15.0, a.felicidad - 5.5)
                self.registrar(
                    "guerra",
                    f"Choque armado entre {f1} y {f2}: {caidos} bajas y desgaste en las arcas.",
                    importancia=86, dominio="guerra",
                    titular=f"Escaramuza entre {f1} y {f2}",
                )
        elif tratado_prev != "guerra" and o1.tratados.get(f2) == "guerra":
            self.registrar(
                "guerra",
                f"Se rompe la diplomacia: {f1} declara hostilidades contra {f2}.",
                importancia=88, dominio="guerra",
                titular=f"Estalla la guerra: {f1} contra {f2}",
            )

        if len(ciudades) >= 2:
            c1, c2 = self.rng.sample(ciudades, 2)
            if rel >= 55 and self.rng.random() < 0.35:
                self.vectores.append(VectorVisual(
                    id=f"dip_{self.tick}_{self.rng.randrange(100, 999)}",
                    tipo="alianza", x1=c1["x"], y1=c1["y"], x2=c2["x"], y2=c2["y"],
                    color="#3dd9a8", etiqueta=f"Pacto {f1[:12]}",
                    intensidad=1.0, creado_tick=self.tick, expira_tick=self.tick + 16, estilo="arco",
                ))
            elif rel <= -55 and self.rng.random() < 0.45:
                self.vectores.append(VectorVisual(
                    id=f"dip_{self.tick}_{self.rng.randrange(100, 999)}",
                    tipo="guerra", x1=c1["x"], y1=c1["y"], x2=c2["x"], y2=c2["y"],
                    color="#f05e68", etiqueta=f"Tensión {f1[:10]}",
                    intensidad=1.2, creado_tick=self.tick, expira_tick=self.tick + 16, estilo="rayo",
                ))

    # ---------- Motor No-Determinista de Eventos & Auto-Generación ----------

    def _contexto_evento(
        self, x: float | None = None, y: float | None = None
    ) -> tuple[dict[str, Any], dict[str, Any] | None, str, str, Agente | None]:
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        if x is not None and y is not None and ciudades:
            ciudad = min(ciudades, key=lambda c: (c["x"] - x) ** 2 + (c["y"] - y) ** 2)
        else:
            ciudad = self.rng.choice(ciudades) if ciudades else None
        f_names = list(self.facciones.keys()) or [FACCION_INICIAL]
        fac = self.rng.choice(f_names)
        otras = [n for n in f_names if n != fac]
        otra_fac = self.rng.choice(otras) if otras else "los errantes del borde"
        if x is not None and y is not None and self.vivos:
            agente = min(self.vivos, key=lambda a: (a.x - x) ** 2 + (a.y - y) ** 2)
        else:
            agente = self.rng.choice(self.vivos) if self.vivos else None
        rel = self.rng.choice(self.reliquias).nombre if self.reliquias else "un relicario olvidado"
        cx = float(x) if x is not None else (float(ciudad["x"]) if ciudad else (agente.x if agente else cfg.MAP_W / 2))
        cy = float(y) if y is not None else (float(ciudad["y"]) if ciudad else (agente.y if agente else cfg.MAP_H / 2))
        cx = max(1.0, min(cfg.MAP_W - 2.0, cx))
        cy = max(1.0, min(cfg.MAP_H - 2.0, cy))
        ctx = {
            "ciudad": ciudad["nombre"] if ciudad else "la aldea central",
            "faccion": fac,
            "otra_faccion": otra_fac,
            "agente": f"{agente.nombre} {agente.linaje}".strip() if agente else "un cronista",
            "reliquia": rel,
            "x": cx,
            "y": cy,
        }
        return ctx, ciudad, fac, otra_fac, agente

    def disparar_evento_dinamico(
        self,
        dominio: str | None = None,
        forzar_absurdo: bool = False,
        forzar_arco: bool = False,
        x: float | None = None,
        y: float | None = None,
        blueprint: Any | None = None,
    ) -> dict[str, Any] | None:
        """Dispara un evento combinatorio, evolutivo o recién inventado por IA."""
        if not self.vivos:
            return None
        ctx, ciudad, fac, otra_fac, agente = self._contexto_evento(x=x, y=y)
        if blueprint is not None:
            blueprint.veces_disparado += 1
            ev = self.event_engine.realizar_blueprint(blueprint, self.rng, ctx)
        else:
            ev = self.event_engine.generar_evento(
                self.rng, ctx, caos=self.caos, dominio=dominio, forzar_absurdo=forzar_absurdo
            )
        if x is not None and y is not None:
            ev["x"] = ctx["x"]
            ev["y"] = ctx["y"]
        res = aplicar_evento_al_mundo(self, ev, ciudad, fac, otra_fac, agente)
        reg = self.registrar(
            f"evento:{ev['dominio']}",
            ev["texto"],
            importancia=ev["importancia"],
            dominio=ev["dominio"],
            logica=ev["logica"],
            titular=ev["titular"],
            x=res["x"],
            y=res["y"],
        )
        reg["efectos_resumen"] = res["resumen_efectos"]
        reg["color"] = ev["color"]
        reg["generacion"] = ev.get("generacion", 0)
        reg["origen"] = ev.get("origen", "combinatorio" if ev.get("es_combinatorio") else "nucleo")

        # ¿Nace un Arco Narrativo multi-etapa?
        activos_arcos = len(self.event_engine.arcos)
        mult_vacio = 2.6 if activos_arcos == 0 else (1.3 if activos_arcos == 1 else 0.7)
        prob_arco = cfg.ARCO_PROB_BASE * mult_vacio * (1.7 if ev.get("puede_iniciar_arco") else 0.8) * (0.7 + self.caos)
        if forzar_arco or self.rng.random() < prob_arco:
            arco = self.event_engine.iniciar_arco(ev, self.rng, {**ctx, "x": res["x"], "y": res["y"]}, self.tick)
            if arco:
                reg["arco_iniciado"] = arco.id

        self.cambios.append({
            "tick": self.tick,
            "tipo": f"evento:{ev['dominio']}",
            "centro": [res["x"], res["y"]],
            "color": ev["color"],
            "titular": ev["titular"],
            "logica": ev["logica"],
        })
        return reg

    def mutar_o_crear_evento(self, modo: str = "auto") -> dict[str, Any]:
        """El mundo inventa un nuevo arquetipo de evento y lo registra permanentemente."""
        ctx, ciudad, _, _, _ = self._contexto_evento()
        bp = self.event_engine.forjar_nuevo_blueprint(self.rng, ctx, self.anio, modo=modo)
        cx = float(ciudad["x"]) if ciudad else cfg.MAP_W / 2
        cy = float(ciudad["y"]) if ciudad else cfg.MAP_H / 2
        self.vectores.append(VectorVisual(
            id=f"gen_{self.tick}_{self.rng.randrange(100, 999)}",
            tipo="genesis_evento",
            x1=cx, y1=cy, x2=cx, y2=cy,
            color=bp.color, etiqueta=f"Nuevo: {bp.nombre[:24]}",
            intensidad=1.35, creado_tick=self.tick, expira_tick=self.tick + 18, estilo="espiral",
        ))
        self.registrar(
            "genesis_evento",
            f"El mundo inventa un nuevo arquetipo de suceso ({bp.origen}, gen {bp.generacion}, lógica {bp.logica}): "
            f"«{bp.nombre}» en el dominio {bp.dominio}.",
            importancia=80,
            dominio="genesis_evento",
            logica=bp.logica,
            titular=f"El mundo crea un nuevo evento: {bp.nombre}",
            x=cx, y=cy,
        )
        return bp.to_dict()

    def _pulso_eventos(self) -> None:
        """Corazón no-determinista: deriva caótica, eventos aleatorios, arcos y auto-creación."""
        # 1. Deriva caótica natural (oscila orgánicamente, nunca plano)
        pulso = self.rng.chaos_pulse(self.caos)
        self.caos = max(0.12, min(0.96, round(self.caos + pulso * 0.018 + (0.48 - self.caos) * 0.025, 3)))

        # 2. Avanzar arcos narrativos activos
        ctx, ciudad, fac, otra_fac, agente = self._contexto_evento()
        for ev_arco in self.event_engine.avanzar_arcos(self.rng, ctx, self.tick, self.anio, self.caos):
            c_arco = next((l for l in self.lugares if l.get("nombre") == ctx["ciudad"]), ciudad)
            res = aplicar_evento_al_mundo(self, ev_arco, c_arco, fac, otra_fac, agente)
            self.registrar(
                "arco:final" if ev_arco.get("arco_final") else "arco:etapa",
                ev_arco["texto"],
                importancia=ev_arco["importancia"],
                dominio=ev_arco["dominio"],
                logica=ev_arco["logica"],
                titular=ev_arco["titular"],
                x=res["x"], y=res["y"],
            )

        # 3. Auto-generación periódica (intervalo variable no-determinista!)
        if self.tick >= self._proximo_mutacion_tick:
            self.mutar_o_crear_evento(modo="auto")
            self._proximo_mutacion_tick = self.tick + self.rng.randint(
                max(10, cfg.EVENTO_MUTAR_CADA - 8), cfg.EVENTO_MUTAR_CADA + 14
            )

        # 4. Disparo probabilístico de eventos aleatorios (lógicos, extraños, absurdos o cósmicos)
        prob = cfg.EVENTO_PROB_BASE * (0.65 + self.caos * 0.95)
        if self.rng.random() < prob:
            forzar_abs = self.rng.random() < (0.14 + self.caos * 0.22)
            self.disparar_evento_dinamico(forzar_absurdo=forzar_abs)

        # 5. Limpiar vectores visuales expirados
        self.vectores = [v for v in self.vectores if self.tick <= v.expira_tick]

    # ---------- Movimiento, Producción y Ciclo de Vida ----------

    def _oficio_efectivo(self, oficio: str) -> str:
        if oficio in OFICIOS:
            return oficio
        o = (oficio or "").lower()
        if any(k in o for k in ("arquitect", "constructor", "albañ", "forj", "tejed")):
            return "constructor"
        if any(k in o for k in ("sacer", "monje", "devot")):
            return "sacerdote"
        if any(k in o for k in ("erudit", "escriba", "sabio", "alquim")):
            return "erudito"
        if any(k in o for k in ("guard", "soldad", "vigia")):
            return "guardia"
        if any(k in o for k in ("pesca", "marin")):
            return "pescador"
        if any(k in o for k in ("granj", "agro", "cultiv")):
            return "granjero"
        if any(k in o for k in ("talad", "leñ", "bosque")):
            return "talador"
        if any(k in o for k in ("merca", "comerc")):
            return "mercader"
        pool = ("granjero", "constructor", "recolector", "talador")
        return pool[sum(ord(c) for c in o) % len(pool)]

    def _buscar_terreno(self, ax: int, ay: int, util: tuple, mi_region: int, min_dist: float = 0.0) -> tuple[int, int] | None:
        for radio in (10, 18, 28):
            cerca = [
                (x, y)
                for y in range(max(0, ay - radio), min(cfg.MAP_H, ay + radio + 1))
                for x in range(max(0, ax - radio), min(cfg.MAP_W, ax + radio + 1))
                if self.mapa[y][x] in util and self.region_en(x, y) == mi_region
                and ((x - ax) ** 2 + (y - ay) ** 2) ** 0.5 >= min_dist
            ]
            if cerca:
                return self.rng.choice(cerca)
        return None

    def _paseo_util(self, ax: int, ay: int, mi_region: int) -> tuple[int, int]:
        casillas = self.regiones.get(mi_region, {}).get("casillas") or []
        if casillas:
            muestra = self.rng.sample(casillas, min(32, len(casillas)))
            otros = [p for p in muestra if (p[0] - ax) ** 2 + (p[1] - ay) ** 2 >= 9]
            if otros:
                return self.rng.choice(otros)
            return self.rng.choice(muestra)
        return self._casilla_libre()

    def _destino_para(self, a: Agente) -> tuple[int, int]:
        ax, ay = int(a.x), int(a.y)
        mi_region = self.region_en(ax, ay)
        oficio = self._oficio_efectivo(a.oficio)

        if a.energia < 32:
            chozas = [e for e in self.edificios if e.tipo == CHOZA and self.region_en(e.x, e.y) == mi_region]
            if chozas:
                e = min(chozas, key=lambda e: (e.x - ax) ** 2 + (e.y - ay) ** 2)
                a.accion = "descansar"
                return e.x, e.y

        if oficio == "pescador":
            orillas = [
                (x, y)
                for y in range(max(0, ay - 16), min(cfg.MAP_H, ay + 17))
                for x in range(max(0, ax - 16), min(cfg.MAP_W, ax + 17))
                if self.mapa[y][x] in TRANSITABLE and self.region_en(x, y) == mi_region
                and self._hay_agua(x, y, 1) and ((x - ax) ** 2 + (y - ay) ** 2) >= 4
            ]
            if orillas:
                a.accion = "pescar"
                return self.rng.choice(orillas)

        tipos = self.OBRA_UTIL.get(oficio, ())
        if tipos and self.rng.random() < 0.45:
            candidatas = [e for e in self.edificios if e.tipo in tipos and self.region_en(e.x, e.y) == mi_region]
            if candidatas:
                e = self.rng.choice(candidatas[:12])
                return e.x, e.y

        util = self.TERRENO_UTIL.get(oficio)
        if util:
            t = self._buscar_terreno(ax, ay, util, mi_region, min_dist=2.5)
            if t:
                return t
        return self._paseo_util(ax, ay, mi_region)

    def _mover(self, a: Agente) -> None:
        if self.mapa[int(a.y)][int(a.x)] not in TRANSITABLE:
            x, y = self._casilla_libre(solo_continente=True)
            a.x, a.y = float(x) + 0.5, float(y) + 0.5
            a.ruta, a.paso_ruta, a.idle_ticks = [], 0, 0
            return

        en_destino = (not a.ruta) or a.paso_ruta >= len(a.ruta)
        a.idle_ticks = (a.idle_ticks + 1) if en_destino else 0

        if (en_destino and (a.idle_ticks >= 2 or self.rng.random() < 0.45)) or not a.ruta:
            dx, dy = self._destino_para(a)
            if (dx, dy) == (int(a.x), int(a.y)):
                dx, dy = self._paseo_util(int(a.x), int(a.y), self.region_en(int(a.x), int(a.y)))
            a.tx, a.ty = float(dx), float(dy)
            camino = self._camino(int(a.x), int(a.y), dx, dy)
            a.ruta = [[x, y] for x, y in camino[1:]] if len(camino) > 1 else []
            a.paso_ruta = 0
            a.idle_ticks = 0
            if not a.ruta:
                return

        vel = 2.0 + 1.3 * (a.energia / 100.0)
        while vel > 0 and a.paso_ruta < len(a.ruta):
            nx, ny = a.ruta[a.paso_ruta]
            ddx, ddy = nx - a.x, ny - a.y
            d = math.hypot(ddx, ddy)
            if d < 0.05:
                a.paso_ruta += 1
                continue
            paso = min(d, vel)
            a.x = _en_mapa(a.x + ddx / d * paso, cfg.MAP_W)
            a.y = _en_mapa(a.y + ddy / d * paso, cfg.MAP_H)
            vel -= paso
            if paso >= d - 1e-6:
                a.paso_ruta += 1
        if a.paso_ruta >= len(a.ruta):
            a.ruta = []

    def _hay_agua(self, x: int, y: int, radio: int = 2) -> bool:
        for yy in range(max(0, y - radio), min(cfg.MAP_H, y + radio + 1)):
            for xx in range(max(0, x - radio), min(cfg.MAP_W, x + radio + 1)):
                if self.mapa[yy][xx] == AGUA:
                    return True
        return False

    def _producir(self, a: Agente) -> float:
        ix, iy = int(a.x), int(a.y)
        tile = self.mapa[iy][ix]
        fert = self.fertilidad[iy][ix] if iy < len(self.fertilidad) and ix < len(self.fertilidad[iy]) else 1.0
        junto_al_agua = self._hay_agua(ix, iy)
        comida = 0.0
        oficio = self._oficio_efectivo(a.oficio)

        if oficio == "pescador":
            comida = (3.1 if junto_al_agua else 0.3) * (0.85 + fert * 0.2)
            a.accion = "pescar" if junto_al_agua else "buscar agua"
        elif oficio == "granjero":
            comida = (2.5 if tile in (PASTO, ARENA) else 0.9) * max(0.5, fert)
            if junto_al_agua:
                comida *= 1.25
            a.accion = "cosechar" if comida > 1.5 else "regar"
        elif oficio == "recolector":
            comida = (2.0 if tile in (PASTO, BOSQUE, ARENA) else 0.7) * max(0.6, fert)
            a.accion = "recolectar"
        elif oficio == "talador":
            comida = 0.45
            if tile == BOSQUE:
                self.recursos["madera"] = round(self.recursos.get("madera", 0.0) + 0.8, 1)
                a.accion = "talar"
            else:
                a.accion = "buscar bosque"
        elif oficio == "sacerdote":
            a.accion = "rezar"
            a.fe = min(100.0, a.fe + 0.85)
            for otro in self.vivos:
                if abs(otro.x - a.x) < 8 and abs(otro.y - a.y) < 8:
                    otro.fe = min(100.0, otro.fe + 0.09)
        elif oficio in ("erudito", "alquimista"):
            a.accion = "investigar" if oficio == "alquimista" else "estudiar"
            a.conocimiento += 0.24 + 0.004 * len(self.edificios)
            if oficio == "alquimista" and self.rng.random() < 0.06:
                self.recursos["cristal"] = round(self.recursos.get("cristal", 0.0) + 0.4, 1)
        elif oficio == "constructor":
            a.accion = "construir"
            self.recursos["piedra"] = round(self.recursos.get("piedra", 0.0) + 0.45, 1)
            if tile == PIEDRA:
                self.recursos["metal"] = round(self.recursos.get("metal", 0.0) + 0.25, 1)
            a.conocimiento += 0.05
        elif oficio == "mercader":
            a.accion = "comerciar"
            self.recursos["oro"] = round(self.recursos.get("oro", 0.0) + 0.65, 1)
            a.riqueza = round(a.riqueza + 0.35, 1)
            comida = 0.5
        elif oficio == "guardia":
            a.accion = "vigilar"
            a.felicidad = min(100.0, a.felicidad + 0.05)
        else:
            a.accion = "trabajar"
            a.conocimiento += 0.08

        a.conocimiento += 0.008
        mult_iq = 0.78 + (float(getattr(a, "intelecto", 48.0)) / 100.0) * 0.48
        comida *= mult_iq
        # Actualizar estado de ánimo para vectores/inspector
        if a.excentricidad > 68 and self.rng.random() < 0.2:
            a.estado_animo = "delirante"
        elif a.felicidad > 80:
            a.estado_animo = "euforico"
        elif a.felicidad < 35:
            a.estado_animo = "inquieto"
        elif a.curiosidad > 70 and a.accion in ("estudiar", "investigar"):
            a.estado_animo = "inspirado"
        else:
            a.estado_animo = "sereno"
        return comida

    def _irradiar_fe(self) -> None:
        sagradas = [e for e in self.edificios if e.tipo in (TEMPLO, MONUMENTO, SANTUARIO)]
        if not sagradas:
            return
        for a in self.vivos:
            for e in sagradas:
                radio = 10 if e.tipo == MONUMENTO else 6
                if abs(a.x - e.x) < radio and abs(a.y - e.y) < radio:
                    # Rendimiento decreciente cuando la fe ya es muy alta
                    ganancia = (0.12 if e.tipo == MONUMENTO else 0.07) * max(0.15, (100.0 - a.fe) / 60.0)
                    a.fe = min(100.0, a.fe + ganancia)
                    break

    def _saber_acumulado(self) -> None:
        libros = sum(1 for e in self.edificios if e.tipo == BIBLIOTECA)
        if not libros or not self.vivos:
            return
        reparto = min(1.0, 0.04 * libros) / len(self.vivos)
        for a in self.vivos:
            a.conocimiento += reparto

    def _repartir(self, produccion: float) -> None:
        vivos = self.vivos
        if not vivos:
            return
        efecto = CLIMAS.get(self.clima, CLIMAS["despejado"])
        rinde = self.rendimiento
        produccion *= efecto["comida"] * rinde
        self.comida += produccion + 0.65 * efecto["comida"] * rinde * sum(1 for e in self.edificios if e.tipo == GRANJA)
        demanda = 1.32 * len(vivos)
        racion = min(1.0, self.comida / demanda) if demanda else 0.0
        self._ultima_racion = racion
        self.comida = max(0.0, min(self.comida - demanda * racion, 55.0 + 6.5 * len(vivos)))
        self.recursos["comida"] = round(self.comida, 1)

        # Presiones reales: hacinamiento, guerras activas, arcas vacías e inestabilidad
        guerras_activas = sum(
            1 for f in self.facciones.values() for est in (f.tratados or {}).values() if est == "guerra"
        ) // 2
        en_guerra = guerras_activas > 0
        densidad = len(vivos) / max(1.0, float(self.techo_poblacion))
        presion_hacin = max(0.0, (densidad - 0.62) * 0.45)
        desgaste_guerra = min(0.65, guerras_activas * 0.16)
        presion_caos = max(0.0, (self.caos - 0.52) * 0.34)
        presion_fiscal = 0.18 if self.recursos.get("oro", 0.0) < 15.0 else 0.0
        presion_inest = max(0.0, (62.0 - self.estabilidad) * 0.014)

        for a in vivos:
            a.energia = max(0.0, min(100.0, a.energia - 0.85 + 2.55 * racion + efecto["energia"] * 3.0))
            # Homeostasis realista hacia ~66% para evitar utopía plana perpetua en 100%
            homeo_fel = (66.0 - a.felicidad) * 0.022
            homeo_fe = (64.0 - a.fe) * 0.018
            a.felicidad += (
                (0.03 if racion > 0.8 else -0.42)
                + efecto["animo"] * 2.6
                + homeo_fel
                - presion_hacin
                - desgaste_guerra
                - presion_caos
                - presion_fiscal
                - presion_inest
            )
            a.felicidad = max(0.0, min(100.0, a.felicidad))
            a.fe = max(0.0, min(100.0, a.fe - 0.06 + homeo_fe - (0.08 if self.caos > 0.68 else 0.0)))
            if racion > 0.7:
                a.salud = min(100.0, a.salud + 0.12)
            else:
                a.salud = max(5.0, a.salud - 0.35)
            if a.energia <= 0:
                a.vivo = False
                self.muertes += 1
                self._morir(a)
                causa = "de hambre" if racion < 0.6 else "de agotamiento"
                self.registrar("muerte", f"{a.nombre} {a.linaje}, {a.oficio}, muere {causa}.", importancia=24)

        # Balance fiscal anual: recaudación comercial + mantenimiento real + consolidación de facciones
        if self.tick % cfg.DAYS_PER_YEAR == 0:
            self._podar_facciones_vacias()
            en_pie = sum(1 for e in self.edificios if e.tipo != RUINA)
            mercados = sum(1 for e in self.edificios if e.tipo == MERCADO)
            puertos = sum(1 for e in self.edificios if e.tipo == PUERTO)
            ciudades_vivas = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]

            # Recaudación comercial anual (modulada por estabilidad y paz)
            factor_com = max(0.35, (self.estabilidad / 80.0) * (0.78 if en_guerra else 1.12))
            recaudacion_oro = (mercados * 15.0 + puertos * 11.0 + len(ciudades_vivas) * 9.0) * factor_com
            coste_oro = en_pie * 0.45 + len(ciudades_vivas) * 4.5 + (24.0 * min(3, guerras_activas))
            coste_mad = en_pie * 0.45
            coste_pie = en_pie * 0.35

            oro_nuevo = (self.recursos.get("oro", 0.0) + recaudacion_oro - coste_oro) * 0.95
            self.recursos["oro"] = max(0.0, round(oro_nuevo, 1))
            self.recursos["madera"] = max(0.0, round(self.recursos.get("madera", 0.0) * 0.92 - coste_mad, 1))
            self.recursos["piedra"] = max(0.0, round(self.recursos.get("piedra", 0.0) * 0.93 - coste_pie, 1))
            self.recursos["metal"] = max(0.0, round(self.recursos.get("metal", 0.0) * 0.94 - (6.0 if en_guerra else 1.5), 1))
            self.recursos["cristal"] = max(0.0, round(self.recursos.get("cristal", 0.0) * 0.95, 1))

            # Estabilidad social con homeostasis realista
            obj_est = 76.0 - min(22.0, guerras_activas * 7.0) - max(0.0, (self.caos - 0.5) * 24.0) - (8.0 if self.recursos["oro"] <= 10 else 0.0)
            self.estabilidad = max(18.0, min(96.0, round(self.estabilidad + (obj_est - self.estabilidad) * 0.18, 1)))
            for c in ciudades_vivas:
                ce = float(c.get("estabilidad", 75.0))
                pen_tam = max(0.0, (c.get("obras", 0) - 40) * 0.22)
                c["estabilidad"] = max(22.0, min(96.0, round(ce + ((obj_est - pen_tam) - ce) * 0.15, 1)))

        self._reasignar_oficios(racion)

        hambre = racion < 0.5 and len(vivos) > 4
        self._dias_con_hambre = self._dias_con_hambre + 1 if hambre else 0
        if self._dias_con_hambre >= 8 and not self._en_hambruna:
            self._en_hambruna = True
            self.registrar("hambruna", f"Estalla una hambruna: {len(vivos)} bocas y graneros exhaustos.", importancia=78, dominio="economia")
        elif self._en_hambruna and racion > 0.8:
            self._en_hambruna = False
            self.registrar("hambruna", "Termina la hambruna: las raciones vuelven a alcanzar.", importancia=62, dominio="economia")

    def _reasignar_oficios(self, racion: float) -> None:
        vivos = self.vivos
        n = len(vivos)
        if n < 3:
            return
        n_comida = sum(1 for a in vivos if a.oficio in self.OFICIOS_COMIDA)
        min_comida = max(2, int(n * self.FRACCION_COMIDA_MIN))
        if racion < 0.75 and self.rng.random() < 0.35:
            cand = [a for a in vivos if a.oficio not in self.OFICIOS_COMIDA]
            if cand:
                a = self.rng.choice(cand)
                a.oficio = self.rng.choice(("granjero", "recolector", "pescador"))
                a.ruta = []
            return
        if n_comida < min_comida and self.rng.random() < 0.35:
            cand = [a for a in vivos if a.oficio not in self.OFICIOS_COMIDA]
            if cand:
                a = self.rng.choice(cand)
                a.oficio = self.rng.choice(("granjero", "recolector", "pescador"))
                a.ruta = []
        elif racion > 0.85 and self.rng.random() < 0.08 and n_comida > min_comida + 1:
            campo = [a for a in vivos if a.oficio in self.OFICIOS_COMIDA]
            if campo:
                a = self.rng.choice(campo)
                a.oficio = self.rng.choice(("constructor", "talador", "guardia", "sacerdote", "erudito", "mercader", "alquimista"))
                a.ruta = []

    def _morir(self, a: Agente) -> None:
        self.edades_al_morir.append(a.edad)
        del self.edades_al_morir[:-60]

    def _mandar(self) -> None:
        v = self.vivos
        if not v:
            if self.lider_id != -1:
                self._cerrar_mandato("la extinción")
            return
        actual = next((a for a in v if a.id == self.lider_id), None)
        if actual is None and self.lider_id != -1:
            self._cerrar_mandato("murió en el cargo")
        if actual and self.tick - actual.lidero_desde < cfg.DAYS_PER_YEAR * 6:
            return

        def merito(a: Agente) -> float:
            extra = 40 if a.leyenda in ("tirano", "profeta") else 0
            return a.ambicion + a.carisma * 0.5 + a.conocimiento * 0.5 + a.edad * 0.6 + extra

        candidato = max(v, key=merito)
        if actual and merito(candidato) <= merito(actual) * 1.15:
            return
        if actual:
            self._cerrar_mandato("fue relevado")
        candidato.lidero_desde = self.tick
        self.lider_id = candidato.id
        titulo = "profeta" if candidato.leyenda == "profeta" else "caudillo" if candidato.leyenda == "tirano" else "guía"
        candidato.recordar(f"Asumió el liderazgo como {titulo} en el año {self.anio}.")
        self.registrar(
            "lider",
            f"{candidato.nombre} {candidato.linaje} asume el mando como {titulo} ({candidato.oficio}, {candidato.faccion}).",
            importancia=72, dominio="politica",
            titular=f"{candidato.nombre} toma el mando como {titulo}",
            x=candidato.x, y=candidato.y,
        )

    def _cerrar_mandato(self, causa: str) -> None:
        a = next((x for x in self.agentes if x.id == self.lider_id), None)
        if a is None:
            self.lider_id = -1
            return
        anios = max(0, (self.tick - a.lidero_desde) // cfg.DAYS_PER_YEAR)
        self.lideres.append({
            "nombre": f"{a.nombre} {a.linaje}".strip(), "oficio": a.oficio,
            "leyenda": a.leyenda, "desde": a.lidero_desde // cfg.DAYS_PER_YEAR,
            "anios": anios, "fin": causa,
        })
        del self.lideres[:-40]
        self.lider_id = -1

    def _obrar_leyendas(self) -> None:
        for a in self.vivos:
            if not a.leyenda or a.obro or a.edad < 20:
                continue
            a.obro = True
            spec = cronica.LEYENDAS[a.leyenda]
            texto = self._gesta(a)
            a.recordar(f"Gesta legendaria: {texto}")
            self.leyendas.append({
                "nombre": f"{a.nombre} {a.linaje}".strip(), "clase": a.leyenda,
                "titulo": spec["titulo"], "icono": spec["icono"],
                "anio": self.anio, "gesta": texto, "civilizacion": self.civilizacion,
            })
            del self.leyendas[:-60]
            self.vectores.append(VectorVisual(
                id=f"ley_{self.tick}_{a.id}", tipo="milagro",
                x1=a.x, y1=a.y, x2=a.x, y2=a.y, color="#f5d372",
                etiqueta=f"{a.nombre} {spec['titulo']}", intensidad=1.4,
                creado_tick=self.tick, expira_tick=self.tick + 20, estilo="espiral",
            ))
            self.registrar(
                "leyenda", f"{spec['icono']} {a.nombre} {spec['titulo']}: {texto}",
                importancia=84, dominio="mito",
                titular=f"Leyenda: {a.nombre} {spec['titulo']}",
                x=a.x, y=a.y,
            )

    def _gesta(self, a: Agente) -> str:
        v = self.vivos
        if a.leyenda == "profeta":
            for o in v:
                o.fe = min(100.0, o.fe + 30)
            return f"{a.nombre} predica en la plaza y renueva la devoción de {len(v)} habitantes."
        if a.leyenda == "genio":
            salto = max(65.0, self.conocimiento_total * 0.22)
            for o in v:
                o.conocimiento += salto / max(1, len(v))
            return f"{a.nombre} desbloquea en una noche un salto de saber sin precedentes."
        if a.leyenda == "tirano":
            self.guerras += 1
            caidos = self._batalla("el ascenso de " + a.nombre)
            for o in self.vivos:
                o.felicidad = max(0.0, o.felicidad - 16)
            return f"{a.nombre} impone su dominio por la fuerza dejando {caidos} caídos."
        if a.leyenda == "arquitecto":
            posibles = self._tipos_posibles()
            puestas = []
            for e in [x for x in self.edificios if x.tipo == RUINA][:6]:
                e.tipo = self.rng.choice(posibles)
                e.tick = self.tick
                self.reconstruidas += 1
                puestas.append([e.x, e.y])
            n_ob = max(1, len(puestas))
            return f"{a.nombre} levanta {n_ob} {'obra monumental' if n_ob == 1 else 'obras monumentales'} en una sola generación."
        if a.leyenda == "sanador":
            self.sanacion = min(0.6, self.sanacion + 0.25)
            for o in v:
                o.salud = 100.0
                o.energia = min(100.0, o.energia + 25)
            return f"{a.nombre} descubre remedios que blindan al continente contra pestes."
        if a.leyenda == "explorador":
            x, y = self._casilla_libre(solo_continente=True)
            nombre = f"Confín de {a.nombre}"
            self.lugares.append({"nombre": nombre, "x": x, "y": y, "tick": self.tick})
            return f"{a.nombre} cartografía tierras inexploradas y bautiza {nombre}."
        if a.leyenda == "hereje":
            for o in v:
                o.fe = max(0.0, o.fe - 22)
                o.conocimiento += 5
            self.registrar("cisma", f"Las preguntas de {a.nombre} dividen a los templos.", importancia=76)
            return f"{a.nombre} cuestiona el orden establecido y enciende la filosofía libre."
        return "ejecuta una obra inclasificable."

    def _envejecer(self) -> None:
        if self.tick % cfg.DAYS_PER_YEAR:
            return
        for a in self.vivos:
            a.edad += 1
            if a.edad > a.esperanza_propia and self.rng.random() < (a.edad - a.esperanza_propia + 5) / 45.0:
                a.vivo = False
                self.muertes += 1
                self._morir(a)
                self.registrar("muerte", f"{a.nombre} {a.linaje} fallece en paz a los {a.edad} años.", importancia=22)

    def _reproducir(self) -> None:
        v = self.vivos
        if len(v) >= self.techo_poblacion or len(v) < 2:
            return
        aptos = [a for a in v if 16 <= a.edad <= 46 and a.energia > 50 and a.felicidad > 40]
        if len(aptos) < 2:
            return
        holgura = max(0.0, (self.techo_poblacion - len(v)) / max(1, self.techo_poblacion))
        racion = min(1.0, self.comida / max(1.0, 1.32 * len(v)))
        prob = 0.11 * self.fecundidad * (0.38 + 1.6 * holgura) * (0.45 + 0.55 * racion)
        if self.rng.random() < prob:
            madre = self.rng.choice(aptos)
            linaje = madre.linaje
            casas = {a.linaje for a in v}
            # Diversidad de linajes: ramas cadetes y casas nuevas surgen con más
            # frecuencia cuando quedan pocas familias (evita el cuello de botella).
            p_casa = 0.035 if len(casas) > 6 else 0.12
            fundo_casa = False
            if self.rng.random() < p_casa:
                nuevo = self._linaje_nuevo(casas, madre)
                if nuevo:
                    linaje, fundo_casa = nuevo, True
            hijo = self._nacer(
                int(madre.x), int(madre.y),
                faccion=madre.faccion, linaje=linaje, ciudad=madre.ciudad,
                padre_iq=float(getattr(madre, "intelecto", 48.0)),
            )
            hijo.clan = getattr(madre, "clan", "")
            padre2 = self.rng.choice([a for a in aptos if a.id != madre.id]) if len(aptos) > 1 else None
            hijo.genoma = _genetics.heredar_genoma_agente(
                madre, padre2, self.rng, self.caos, _ecology.obtener_estacion_info(self)
            )
            if "longevo" in (hijo.genoma.get("muts") or []):
                hijo.esperanza_propia = min(115, hijo.esperanza_propia + 10)
            if "mente_brillante" in (hijo.genoma.get("muts") or []):
                hijo.intelecto = min(99.0, round(float(hijo.intelecto) + 7.0, 1))
            if fundo_casa:
                hijo.recordar(f"Funda la casa {linaje}, rama nacida de {madre.linaje}.")
                self.registrar(
                    "linaje",
                    f"En {hijo.ciudad or 'la comarca'} nace {hijo.nombre}, primer vástago de la nueva casa {linaje} (rama de {madre.linaje}).",
                    importancia=58, dominio="historia", x=float(madre.x), y=float(madre.y),
                )
            hijo.fe = 0.5 * madre.fe + 0.5 * self.devocion
            madre.relaciones[str(hijo.id)] = {"tipo": "familia", "peso": 90, "nombre": hijo.nombre}
            hijo.relaciones[str(madre.id)] = {"tipo": "familia", "peso": 90, "nombre": madre.nombre}
            self.nacimientos += 1
            self.registrar("nacimiento", f"Nace {hijo.nombre} {hijo.linaje} en {hijo.ciudad or 'la aldea'}.", importancia=18)

    def _linaje_nuevo(self, casas: set[str], madre: Agente | None = None) -> str | None:
        for _ in range(12):
            if madre is not None and madre.ciudad and self.rng.random() < 0.3:
                raiz = madre.ciudad.split()[-1]
                cand = f"{self.rng.choice(LIN_PREF)} {raiz}"
            else:
                cand = _linaje(self.rng)
            if cand not in casas:
                return cand
        return None

    # ---------- Migración, residencia y forasteros ----------

    def _ciudades_vivas(self) -> list[dict[str, Any]]:
        return [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]

    def _actualizar_residencias(self) -> None:
        """La ciudad de cada aldeano refleja dónde vive realmente."""
        if self.tick % 48 != 0:
            return
        ciudades = self._ciudades_vivas()
        if not ciudades:
            return
        for a in self.vivos:
            if a.ruta and a.paso_ruta < len(a.ruta) and a.accion == "migrar":
                continue
            c = min(ciudades, key=lambda l: (l["x"] - a.x) ** 2 + (l["y"] - a.y) ** 2)
            if (c["x"] - a.x) ** 2 + (c["y"] - a.y) ** 2 <= 144:
                a.ciudad = c["nombre"]

    def _migrar(self) -> None:
        """Flujos migratorios: familias dejan la ciudad más poblada hacia otras
        con espacio, alimentando la diversidad urbana y geográfica."""
        if self.tick % 30 != 0:
            return
        ciudades = self._ciudades_vivas()
        v = self.vivos
        if len(ciudades) < 2 or len(v) < 20:
            return
        conteo = {c["nombre"]: 0 for c in ciudades}
        for a in v:
            if a.ciudad in conteo:
                conteo[a.ciudad] += 1
        origen = max(conteo, key=conteo.get)
        media = len(v) / len(ciudades)
        if conteo[origen] < media * 1.4 and self.rng.random() > 0.25:
            return
        self._asegurar_regiones()
        por_nombre = {c["nombre"]: c for c in ciudades}
        co = por_nombre[origen]
        reg_o = self.region_en(int(co["x"]), int(co["y"]))
        destinos = [
            c for c in ciudades
            if c["nombre"] != origen and self.region_en(int(c["x"]), int(c["y"])) == reg_o
        ]
        if not destinos:
            return
        destinos.sort(key=lambda c: conteo.get(c["nombre"], 0))
        destino = self.rng.choice(destinos[:3])
        candidatos = [a for a in v if a.ciudad == origen and a.id != self.lider_id and 14 <= a.edad <= 60]
        if not candidatos:
            return
        grupo = self.rng.sample(candidatos, min(len(candidatos), self.rng.randint(1, 4)))
        dx, dy = int(destino["x"]), int(destino["y"])
        movidos = 0
        for a in grupo:
            camino = self._camino(int(a.x), int(a.y), dx, dy)
            if len(camino) < 2:
                continue
            a.ruta = [[x, y] for x, y in camino[1:]]
            a.paso_ruta = 0
            a.tx, a.ty = float(dx), float(dy)
            a.accion = "migrar"
            a.ciudad = destino["nombre"]
            a.recordar(f"Emigró de {origen} a {destino['nombre']} en el año {self.anio}.")
            movidos += 1
        if not movidos:
            return
        self.vectores.append(VectorVisual(
            id=f"mig_{self.tick}", tipo="migracion",
            x1=float(co["x"]), y1=float(co["y"]), x2=float(dx), y2=float(dy),
            color="#b9a7ff", etiqueta=f"Migración → {destino['nombre']}",
            intensidad=0.8, creado_tick=self.tick, expira_tick=self.tick + 20, estilo="arco",
        ))
        self.registrar(
            "migracion",
            f"{movidos} {'aldeano parte' if movidos == 1 else 'aldeanos parten'} de {origen} rumbo a {destino['nombre']} en busca de espacio y fortuna.",
            importancia=44, dominio="economia", x=float(dx), y=float(dy),
        )

    def _llegan_forasteros(self) -> None:
        """Ocasionalmente desembarcan forasteros con apellidos nuevos."""
        if self.tick % 120 != 0 or self.rng.random() > 0.35:
            return
        v = self.vivos
        if not v or len(v) >= self.techo_poblacion - 2:
            return
        ciudades = [c for c in self._ciudades_vivas() if self._hay_agua(int(c["x"]), int(c["y"]), 4)] or self._ciudades_vivas()
        if not ciudades:
            return
        c = self.rng.choice(ciudades)
        casas = {a.linaje for a in v}
        linaje = self._linaje_nuevo(casas) or _linaje(self.rng)
        faccion = self.rng.choice([a.faccion for a in v])
        n = self.rng.randint(2, 4)
        nombres = []
        for _ in range(n):
            x, y = int(c["x"]), int(c["y"])
            if self.mapa[y][x] not in TRANSITABLE:
                x, y = self._casilla_libre(solo_continente=True)
            a = self._nacer(x, y, edad=self.rng.randint(17, 38), faccion=faccion, linaje=linaje, ciudad=c["nombre"])
            a.recordar(f"Llegó como forastero a {c['nombre']} en el año {self.anio}.")
            a.conocimiento = round(self.rng.uniform(10, 60), 1)
            nombres.append(a.nombre)
        self.registrar(
            "forasteros",
            f"Desembarca en {c['nombre']} la familia {linaje} ({', '.join(nombres)}), forasteros de tierras lejanas.",
            importancia=62, dominio="historia",
            titular=f"Forasteros en {c['nombre']}: llega la casa {linaje}",
            x=float(c["x"]), y=float(c["y"]),
        )

    def _emerger_ciudad(self) -> None:
        """Cuando la civilización crece, surgen nuevas ciudades con separación orgánica."""
        if self.tick % 40 != 0:
            return
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        if len(ciudades) >= cfg.MAX_CIUDADES:
            return
        if len(self.vivos) < 16 + len(ciudades) * 9:
            return
        if self.rng.random() > 0.35:
            return
        pos = self._casilla_para_ciudad()
        if not pos:
            return
        existentes = {l["nombre"] for l in self.lugares}
        nombre = _nombre_ciudad(self.rng, existentes)
        c = self._fundar_ciudad_en(nombre, pos[0], pos[1], inicial=False)
        self.registrar(
            "fundacion",
            f"Colonos fundan la ciudad de {nombre} (especialidad {c['especialidad']}) en ({pos[0]}, {pos[1]}).",
            importancia=80, dominio="politica",
            titular=f"Nueva ciudad en el mapa: se funda {nombre}",
            x=float(pos[0]), y=float(pos[1]),
        )

    def _construir(self) -> None:
        v = self.vivos
        if not v:
            return
        constructores = [a for a in v if self._oficio_efectivo(a.oficio) == "constructor" and a.energia > 32]
        if not constructores:
            return
        prob = min(0.16, 0.03 * len(constructores) * (1 + self.conocimiento_total / 3000))
        if self.rng.random() > prob:
            return
        en_pie = sum(1 for e in self.edificios if e.tipo != RUINA)
        if en_pie >= self.techo_obras:
            return
        a = self.rng.choice(constructores)

        ruinas = [e for e in self.edificios if e.tipo == RUINA and abs(e.x - a.x) < 14 and abs(e.y - a.y) < 14]
        if ruinas and self.rng.random() < 0.65:
            e = self.rng.choice(ruinas)
            e.tipo = self.rng.choice(self._tipos_posibles())
            e.tick = self.tick
            a.energia -= 7
            self.reconstruidas += 1
            self.cambios.append({"tick": self.tick, "tipo": "obra", "obra": e.tipo, "puntos": [[e.x, e.y]], "rehecha": True})
            self.registrar("obra", f"{a.nombre} reconstruye un(a) {e.tipo} sobre viejas ruinas.", importancia=30)
            return

        tipo = self.rng.choice(self._tipos_posibles())
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        ciudad_nom = ""
        x, y = int(a.x), int(a.y)
        if ciudades:
            c = min(ciudades, key=lambda l: (l["x"] - x) ** 2 + (l["y"] - y) ** 2)
            lotes = self._lotes_disponibles_ciudad(c, tipo)
            if lotes:
                x, y = lotes[0]
                ciudad_nom = c["nombre"]
            else:
                c["crecida"] = min(3, int(c.get("crecida", 0)) + 1)
                lotes = self._lotes_disponibles_ciudad(c, tipo)
                if not lotes:
                    return
                x, y = lotes[0]
                ciudad_nom = c["nombre"]
        else:
            x, y = self._casilla_libre(solo_continente=True)

        if self.mapa[y][x] not in TRANSITABLE or any(e.x == x and e.y == y for e in self.edificios):
            return
        estilo = self.tipos_obra.get(tipo, {}).get("estilo", "")
        self.edificios.append(Edificio(
            tipo, x, y, self.tick, ciudad=ciudad_nom, estilo=estilo,
            integridad=100.0, condicion="impecable", patina="",
            anio_creacion=int(self.anio), clan_constructor=getattr(a, "clan", ""),
        ))
        # Consumir materiales reales al construir
        self.recursos["madera"] = max(0.0, round(self.recursos.get("madera", 0.0) - 4.0, 1))
        self.recursos["piedra"] = max(0.0, round(self.recursos.get("piedra", 0.0) - 2.5, 1))
        if tipo in (TEMPLO, BIBLIOTECA, MONUMENTO, MERCADO, PUERTO, TORRE):
            self.recursos["oro"] = max(0.0, round(self.recursos.get("oro", 0.0) - 8.0, 1))
        self.cambios.append({"tick": self.tick, "tipo": "obra", "obra": tipo, "puntos": [[x, y]]})
        a.energia -= 10
        if tipo == TEMPLO:
            self.registrar("templo", f"{a.nombre} consagra un templo a {cfg.SOBERANA} en {ciudad_nom or 'la villa'}.", importancia=58, x=float(x), y=float(y))
        elif tipo == MONUMENTO:
            self.registrar("monumento", f"Se alza un monumento a {cfg.DIOS} en {ciudad_nom or 'la plaza'}.", importancia=68, x=float(x), y=float(y))
        elif tipo == BIBLIOTECA:
            self.registrar("obra", f"{a.nombre} inaugura una biblioteca en {ciudad_nom or 'la ciudad'}.", importancia=55, x=float(x), y=float(y))
        else:
            self.registrar("obra", f"{a.nombre} construye {tipo} en {ciudad_nom or 'la comarca'}.", importancia=28, x=float(x), y=float(y))

    def _tipos_posibles(self) -> list[str]:
        vivos = len(self.vivos)
        tipos = [CHOZA, CHOZA, GRANJA, GRANJA, TALLER]
        if vivos > self.techo_poblacion * 0.7:
            tipos += [CHOZA, GRANJA, GRANJA, GRANJA]
        if vivos > 14:
            tipos += [MERCADO]
        if self.devocion > 40:
            tipos += [SANTUARIO]
        if self.devocion > 55:
            tipos += [TEMPLO]
        if self.conocimiento_total > 120:
            tipos += [BIBLIOTECA]
        if self.conocimiento_total > 350:
            tipos += [FUENTE, PUERTO]
        if self.conocimiento_total > 700:
            tipos += [TORRE, MONUMENTO]
        if self.guerras:
            tipos += [MURALLA]
        extra = list(self.tipos_obra)
        if extra:
            k = min(2, len(extra))
            tipos += self.rng.sample(extra, k) if len(extra) > k else extra
        return tipos

    def _medir_ciudades(self) -> None:
        if self.tick % cfg.DAYS_PER_YEAR:
            return
        for l in self.lugares:
            if not l.get("ciudad"):
                continue
            cerca = sum(
                1 for e in self.edificios if e.tipo != RUINA
                and abs(e.x - l["x"]) < 8 and abs(e.y - l["y"]) < 8
            )
            l["obras"] = cerca
            l["pico_obras"] = max(l.get("pico_obras", 0), cerca)
            if cerca == 0 and l.get("pico_obras", 0) > 4 and not l.get("caida"):
                l["caida"] = self.anio
                self.registrar(
                    "ciudad_cae",
                    f"{l['nombre']} queda abandonada tras alcanzar un pico de {l['pico_obras']} obras.",
                    importancia=82, dominio="historia",
                    titular=f"Cae la ciudad de {l['nombre']}",
                    x=float(l["x"]), y=float(l["y"]),
                )
        self.pico_poblacion = max(self.pico_poblacion, len(self.vivos))
        self.pico_obras = max(self.pico_obras, sum(1 for e in self.edificios if e.tipo != RUINA))

    def _ruinas_se_deshacen(self) -> None:
        if self.tick % cfg.DAYS_PER_YEAR:
            return
        viejas = [e for e in self.edificios if e.tipo == RUINA and self.tick - e.tick > cfg.DAYS_PER_YEAR * 20]
        for e in viejas:
            if self.rng.random() < 0.25:
                self.edificios.remove(e)

    # ---------- Clima, Crisis y Geología Viva ----------

    def _clima(self) -> None:
        if self.tick < self.clima_hasta:
            return
        est_info = _ecology.modificadores_estacion(self.estacion)
        extras = est_info.get("climas_extra", {})
        nombres = list(CLIMAS)
        pesos = [float(CLIMAS[n]["peso"] + extras.get(n, 0)) for n in nombres]
        if self.caos > 0.65:
            # Con caos alto crecen auroras, tormentas y nieblas
            for idx, nm in enumerate(nombres):
                if nm in ("aurora", "tormenta", "niebla"):
                    pesos[idx] *= 1.8
        previo = self.clima
        self.clima = self.rng.choices(nombres, weights=pesos, k=1)[0]
        self.clima_hasta = self.tick + self.rng.randint(3, 10)
        if self.clima != previo and self.clima in ("tormenta", "helada", "aurora"):
            self.registrar(
                "clima",
                f"Cambio brusco del cielo ({est_info['nombre']}): comienza un episodio de {self.clima}.",
                importancia=64 if self.clima == "aurora" else 52,
                dominio="clima",
            )

    def _foco(self) -> tuple[int, int]:
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        if ciudades and self.rng.random() < 0.65:
            c = self.rng.choice(ciudades)
            return int(c["x"]), int(c["y"])
        if self.edificios:
            e = self.rng.choice(self.edificios)
            return e.x, e.y
        if self.vivos:
            a = self.rng.choice(self.vivos)
            return int(a.x), int(a.y)
        return self._casilla_libre()

    def _cerca_de(self, cx: int, cy: int, radio: int) -> list[Agente]:
        return [a for a in self.vivos if (a.x - cx) ** 2 + (a.y - cy) ** 2 <= radio * radio]

    def _batalla(self, causa: str, radio: int = 12) -> int:
        cx, cy = self._foco()
        aguante = self.resistencia
        cerca = self._cerca_de(cx, cy, radio)
        if len(cerca) < 2:
            cerca = self.vivos
        golpe = max(1, int(len(cerca) // 4 * (1 - aguante)))
        caidos = self.rng.sample(cerca, min(max(1, len(cerca) - 1), golpe)) if cerca else []
        for a in caidos:
            a.vivo = False
            self.muertes += 1
            self._morir(a)
        arrasadas = self._destruir_en(cx, cy, radio, max(1, len(caidos) // 2), causa)
        self.cambios.append({
            "tick": self.tick, "tipo": "batalla", "causa": causa,
            "centro": [cx, cy], "radio": radio, "muertos": len(caidos), "obras": len(arrasadas),
        })
        self.vectores.append(VectorVisual(
            id=f"bat_{self.tick}_{self.rng.randrange(100, 999)}", tipo="guerra",
            x1=float(cx), y1=float(cy), x2=float(cx), y2=float(cy),
            color="#f05e68", etiqueta=causa[:26], intensidad=1.3,
            creado_tick=self.tick, expira_tick=self.tick + 16, estilo="onda",
        ))
        return len(caidos)

    def _destruir_en(self, cx: int, cy: int, radio: int, cuantas: int, causa: str) -> list[str]:
        cerca = [e for e in self.edificios if e.tipo != RUINA and (e.x - cx) ** 2 + (e.y - cy) ** 2 <= radio * radio]
        if not cerca:
            return self._destruir(cuantas, causa)
        pesos = [FRAGILIDAD.get(e.tipo, 0.6) for e in cerca]
        caidas, nombres = [], []
        for _ in range(min(cuantas, len(cerca))):
            vivos_e = [(e, w) for e, w in zip(cerca, pesos) if e not in caidas and w > 0]
            if not vivos_e:
                break
            caidas.append(self.rng.choices([e for e, _ in vivos_e], weights=[w for _, w in vivos_e], k=1)[0])
        for e in caidas:
            nombres.append(e.tipo)
            e.tipo = RUINA
            e.tick = self.tick
            self.destruidas += 1
        if caidas:
            self.cambios.append({
                "tick": self.tick, "tipo": "destruccion", "causa": causa,
                "obras": nombres, "puntos": [[e.x, e.y] for e in caidas],
            })
            _architecture.registrar_zona_destruida(self, cx, cy, max(4, radio), causa)
        return nombres

    def _destruir(self, cantidad: int, causa: str) -> list[str]:
        candidatos = [e for e in self.edificios if e.tipo != RUINA]
        if not candidatos or cantidad <= 0:
            return []
        pesos = [FRAGILIDAD.get(e.tipo, 0.6) for e in candidatos]
        caidas: list[Edificio] = []
        for _ in range(min(cantidad, len(candidatos))):
            vivos_e = [(e, w) for e, w in zip(candidatos, pesos) if e not in caidas and w > 0]
            if not vivos_e:
                break
            caidas.append(self.rng.choices([e for e, _ in vivos_e], weights=[w for _, w in vivos_e], k=1)[0])
        nombres = []
        for e in caidas:
            nombres.append(e.tipo)
            e.tipo = RUINA
            e.tick = self.tick
            self.destruidas += 1
        if nombres:
            self.cambios.append({
                "tick": self.tick, "tipo": "destruccion", "causa": causa,
                "obras": nombres, "puntos": [[e.x, e.y] for e in caidas],
            })
            _architecture.registrar_zona_destruida(self, caidas[0].x, caidas[0].y, 5, causa)
        return nombres

    def _crisis(self) -> None:
        v = self.vivos
        if not v:
            return
        aguante = self.resistencia
        r = self.rng.random()
        mod = 0.8 + self.caos * 0.9

        if r < 0.004 * mod and len(v) > 8:
            aguante = min(0.9, aguante + self.sanacion)
            cx, cy = self._foco()
            cerca = self._cerca_de(cx, cy, 12) or v
            golpe = max(2, int(len(cerca) // 5 * (1 - aguante)))
            victimas = self.rng.sample(cerca, min(max(1, len(cerca) - 1), golpe))
            for a in victimas:
                a.vivo = False
                self.muertes += 1
                self._morir(a)
            self.cambios.append({"tick": self.tick, "tipo": "peste", "centro": [cx, cy], "radio": 12, "muertos": len(victimas)})
            self.registrar("peste", f"Una peste recorre las cercanías de ({cx},{cy}): {len(victimas)} bajas.", importancia=82, dominio="catastrofe", x=float(cx), y=float(cy))
            self._encadenar("peste")
        elif r < 0.008 * mod and len(v) > 12:
            self.edades_doradas += 1
            for a in v:
                a.felicidad = min(100.0, a.felicidad + 12)
                a.conocimiento += 4
            self.registrar("edad_dorada", f"Edad dorada: la bonanza de {cfg.SOBERANA} impulsa las artes y cosechas.", importancia=82, dominio="historia")

    def _terraformar(self, cx: int, cy: int, radio: int, terreno: int) -> int:
        tocadas = []
        for y in range(max(0, cy - radio), min(cfg.MAP_H, cy + radio + 1)):
            for x in range(max(0, cx - radio), min(cfg.MAP_W, cx + radio + 1)):
                if (x - cx) ** 2 + (y - cy) ** 2 > radio * radio:
                    continue
                if self.mapa[y][x] != terreno:
                    self.mapa[y][x] = terreno
                    tocadas.append((x, y))
        if tocadas:
            self.version_mapa += 1
            self._region_de_mapa = -1
            self.cambios.append({"tick": self.tick, "tipo": "terreno", "centro": [cx, cy], "radio": radio, "terreno": terreno, "casillas": len(tocadas)})
            if terreno not in TRANSITABLE:
                tocadas_set = set(tocadas)
                for e in self.edificios:
                    if (e.x, e.y) in tocadas_set and e.tipo != RUINA:
                        e.tipo = RUINA
                        self.destruidas += 1
                self.caminos = {p for p in self.caminos if p not in tocadas_set}
            self._actualizar_red_vial()
            self._rutas.clear()
        return len(tocadas)

    def _aplicar_geo(self, cambios: list[tuple[int, int, int]]) -> int:
        tocadas = [(x, y, t) for x, y, t in cambios if self.mapa[y][x] != t]
        if not tocadas:
            return 0
        for x, y, t in tocadas:
            self.mapa[y][x] = t
        self.version_mapa += 1
        self._region_de_mapa = -1
        hundidas = {(x, y) for x, y, t in tocadas if t not in TRANSITABLE}
        if hundidas:
            for e in self.edificios:
                if (e.x, e.y) in hundidas and e.tipo != RUINA:
                    e.tipo = RUINA
                    self.destruidas += 1
            self.caminos = {p for p in self.caminos if p not in hundidas}
        self._actualizar_red_vial()
        self._rutas.clear()
        return len(tocadas)

    def _montanas(self) -> list[tuple[int, int]]:
        return [(x, y) for y in range(cfg.MAP_H) for x in range(cfg.MAP_W) if self.mapa[y][x] == MONTANA]

    def _geologia(self) -> None:
        if not self.vivos:
            return
        r = self.rng.random()
        if r < cfg.GEOLOGIA_PROB:
            montanas = self._montanas()
            if montanas and self.rng.random() < 0.45:
                self._ev_erupcion(*self.rng.choice(montanas))
            elif not montanas and self.rng.random() < 0.5:
                self._nuevo_volcan()
            else:
                self._ev_terremoto()
        elif r < cfg.GEOLOGIA_PROB + cfg.EROSION_PROB:
            self._ev_erosion()
        elif self.clima in ("tormenta", "lluvia") and r < cfg.GEOLOGIA_PROB + cfg.EROSION_PROB + cfg.INUNDACION_PROB:
            self._ev_inundacion()
        self._pulso_desastre_mayor()
        self._pulso_visitante_planar()
        self._mover_visitantes()

    # ---------- Megadesastres, Involución y Transformaciones del Mapa ----------

    def _pulso_desastre_mayor(self) -> None:
        """Sorpresas naturales y crisis reales: el mundo NO siempre progresa;
        puede sufrir megadesastres, incendios, tsunamis, meteoritos, inviernos
        volcánicos, involuciones o emergencia de nuevas islas."""
        if self.tick % 36 != 0 or self.tick - self._ultimo_desastre_tick < 96:
            return
        prob = 0.045 + self.caos * 0.09
        if self.rng.random() > prob:
            return
        self.disparar_desastre_mayor()

    def disparar_desastre_mayor(self, tipo: str = "") -> dict[str, Any]:
        tipos = [
            "meteorito", "incendio_forestal", "tsunami",
            "invierno_volcanico", "emergencia_isla", "floracion_salvaje",
        ]
        if tipo not in tipos:
            tipo = self.rng.choice(tipos)
        self._ultimo_desastre_tick = self.tick
        cx, cy = self._foco()
        resumen = ""
        titulo = ""
        color = "#ff5a36"
        imp = 88

        if tipo == "meteorito":
            radio = self.rng.randint(3, 5)
            cambios = []
            for y in range(max(1, cy - radio), min(cfg.MAP_H - 1, cy + radio + 1)):
                for x in range(max(1, cx - radio), min(cfg.MAP_W - 1, cx + radio + 1)):
                    d = math.hypot(x - cx, y - cy)
                    if d <= 1.8:
                        cambios.append((x, y, AGUA if self.rng.random() < 0.55 else PIEDRA))
                    elif d <= radio:
                        cambios.append((x, y, PIEDRA if d < radio - 1 else ARENA))
            n = self._aplicar_geo(cambios)
            caidas = self._destruir_en(cx, cy, radio + 2, self.rng.randint(3, 7), "meteorito")
            cercanos = self._cerca_de(cx, cy, radio + 1)
            bajas = 0
            for a in self.rng.sample(cercanos, min(len(cercanos), max(1, len(cercanos) // 2))) if cercanos else []:
                a.vivo = False
                self.muertes += 1
                self._morir(a)
                bajas += 1
            self.recursos["cristal"] = round(self.recursos.get("cristal", 0.0) + 45.0, 1)
            self.saber_civilizacion = max(0.0, round(self.saber_civilizacion * 0.90, 1))
            self.estabilidad = max(15.0, round(self.estabilidad - 14.0, 1))
            self.caos = min(0.98, round(self.caos + 0.08, 3))
            nombre_crater = f"Cráter del Año {self.anio}"
            self.lugares.append({"nombre": nombre_crater, "x": cx, "y": cy, "tick": self.tick})
            _wobj.crear_crater_explorable(self, cx, cy, nombre_crater)
            titulo = f"☄️ Impacto de meteorito: nace {nombre_crater}"
            resumen = f"Un meteorito golpea cerca de ({cx},{cy}): remodela {n} casillas, derriba {len(caidas)} obras, deja {bajas} bajas y siembra cristal estelar."
            color = "#ff6a2b"
            imp = 92

        elif tipo == "incendio_forestal":
            bosques = [(x, y) for y in range(1, cfg.MAP_H - 1) for x in range(1, cfg.MAP_W - 1) if self.mapa[y][x] == BOSQUE]
            if bosques:
                cx, cy = self.rng.choice(bosques)
            radio = self.rng.randint(5, 8)
            cambios = []
            for y in range(max(1, cy - radio), min(cfg.MAP_H - 1, cy + radio + 1)):
                for x in range(max(1, cx - radio), min(cfg.MAP_W - 1, cx + radio + 1)):
                    if (x - cx) ** 2 + (y - cy) ** 2 <= radio * radio and self.mapa[y][x] in (BOSQUE, PASTO) and self.rng.random() < 0.62:
                        cambios.append((x, y, ARENA))
            n = self._aplicar_geo(cambios)
            caidas = self._destruir_en(cx, cy, radio, self.rng.randint(2, 5), "incendio")
            self.comida = max(15.0, round(self.comida * 0.65, 1))
            self.clima = "calor"
            self.clima_hasta = self.tick + 28
            titulo = f"🔥 Gran incendio forestal arrasa {n} casillas"
            resumen = f"Un incendio descontrolado calcina bosques y praderas en ({cx},{cy}), convierte {n} casillas en ceniza árida y daña {len(caidas)} estructuras."
            color = "#ff7b29"

        elif tipo == "tsunami":
            costas = [
                (x, y) for y in range(2, cfg.MAP_H - 2) for x in range(2, cfg.MAP_W - 2)
                if self.mapa[y][x] == ARENA and self._hay_agua(x, y, 1)
            ]
            if costas:
                cx, cy = self.rng.choice(costas)
            radio = self.rng.randint(4, 6)
            cambios = []
            for y in range(max(1, cy - radio), min(cfg.MAP_H - 1, cy + radio + 1)):
                for x in range(max(1, cx - radio), min(cfg.MAP_W - 1, cx + radio + 1)):
                    if (x - cx) ** 2 + (y - cy) ** 2 <= radio * radio and self.mapa[y][x] in (ARENA, PASTO) and self.rng.random() < 0.55:
                        cambios.append((x, y, AGUA))
                        self.fertilidad[y][x] = min(2.0, round(self.fertilidad[y][x] + 0.35, 2))
            n = self._aplicar_geo(cambios)
            caidas = self._destruir_en(cx, cy, radio + 1, self.rng.randint(2, 6), "tsunami")
            self.clima = "tormenta"
            self.clima_hasta = self.tick + 24
            titulo = f"🌊 Tsunami devora la costa ({n} casillas sumergidas)"
            resumen = f"Una ola colosal barre el litoral en ({cx},{cy}), hunde {n} casillas bajo el mar y derriba {len(caidas)} construcciones."
            color = "#28b4ff"
            imp = 90

        elif tipo == "invierno_volcanico":
            self.clima = "helada"
            self.clima_hasta = self.tick + 48
            self.comida = max(12.0, round(self.comida * 0.52, 1))
            self.estabilidad = max(18.0, round(self.estabilidad - 16.0, 1))
            self.saber_civilizacion = max(0.0, round(self.saber_civilizacion * 0.82, 1))
            degradados = 0
            for e in self.rng.sample(self.edificios, min(14, len(self.edificios))) if self.edificios else []:
                if getattr(e, "nivel", 1) > 1:
                    e.nivel -= 1
                    degradados += 1
            for a in self.vivos:
                a.felicidad = max(10.0, a.felicidad - 14.0)
                a.energia = max(15.0, a.energia - 18.0)
            # Posible involución real si la sociedad ya estaba frágil
            invol = ""
            if self.edad_alcanzada > 1 and self.estabilidad < 42.0 and self.rng.random() < 0.45:
                self.edad_alcanzada -= 1
                invol = " La civilización retrocede una era hacia tiempos más duros."
            titulo = "❄️ Invierno volcánico y retroceso civilizatorio"
            resumen = f"Ceniza alta oscurece el cielo durante años: caen las cosechas, {degradados} obras se deterioran y se pierde parte del saber acumulado.{invol}"
            color = "#9ad0ff"
            imp = 91

        elif tipo == "emergencia_isla":
            aguas = [
                (x, y) for y in range(4, cfg.MAP_H - 4) for x in range(4, cfg.MAP_W - 4)
                if self.mapa[y][x] == AGUA
            ]
            if aguas:
                cx, cy = self.rng.choice(aguas)
            radio = self.rng.randint(3, 5)
            cambios = []
            for y in range(max(2, cy - radio), min(cfg.MAP_H - 2, cy + radio + 1)):
                for x in range(max(2, cx - radio), min(cfg.MAP_W - 2, cx + radio + 1)):
                    d = math.hypot(x - cx, y - cy)
                    if d <= radio:
                        t_new = MONTANA if d < 1.3 else (PASTO if d < radio * 0.68 else ARENA)
                        cambios.append((x, y, t_new))
            n = self._aplicar_geo(cambios)
            nombre_isla = f"Isla {_nombre(self.rng)}"
            self.lugares.append({"nombre": nombre_isla, "x": cx, "y": cy, "tick": self.tick})
            titulo = f"🌋 Emerge tierra nueva del océano: {nombre_isla}"
            resumen = f"Una fractura tectónica eleva el lecho marino en ({cx},{cy}) creando {n} casillas nuevas de tierra firme y cambiando la geografía del mundo."
            color = "#e8b856"
            imp = 89

        else:  # floracion_salvaje
            radio = self.rng.randint(6, 9)
            cambios = []
            for y in range(max(1, cy - radio), min(cfg.MAP_H - 1, cy + radio + 1)):
                for x in range(max(1, cx - radio), min(cfg.MAP_W - 1, cx + radio + 1)):
                    if (x - cx) ** 2 + (y - cy) ** 2 <= radio * radio and self.mapa[y][x] in (PIEDRA, ARENA, PASTO) and self.rng.random() < 0.65:
                        cambios.append((x, y, BOSQUE if self.rng.random() < 0.55 else PASTO))
                        self.fertilidad[y][x] = 2.0
            n = self._aplicar_geo(cambios)
            self.comida = min(900.0, round(self.comida + 85.0, 1))
            titulo = f"🌿 Floración salvaje transforma {n} casillas"
            resumen = f"Una oleada botánica impredecible cubre rocas y caminos en ({cx},{cy}), multiplicando bosques y praderas de la noche a la mañana."
            color = "#3dd9a8"
            imp = 86

        self._sincronizar_biomas(forzar=True)
        self.vectores.append(VectorVisual(
            id=f"des_{self.tick}", tipo="catastrofe", x1=float(cx), y1=float(cy), x2=float(cx), y2=float(cy),
            color=color, etiqueta=titulo[:28], intensidad=1.6,
            creado_tick=self.tick, expira_tick=self.tick + 24, estilo="onda",
        ))
        self.registrar(
            "desastre_mayor", resumen, importancia=imp, dominio="geologia",
            logica="logica" if tipo != "floracion_salvaje" else "extranha",
            titular=titulo, x=float(cx), y=float(cy),
        )
        return {"tipo": tipo, "titulo": titulo, "resumen": resumen, "x": cx, "y": cy}

    # ---------- Visitantes de Otro Plano (Entidades Únicas & Marcas Históricas) ----------

    _ARQUETIPOS_PLANARES = [
        ("cartografo_cristal", "El Cartógrafo de Cristal", "Plano de los Prismas", "#5ce1ff", "octaedro"),
        ("sembradora_eter", "La Sembradora de Éter", "Jardín del Velo", "#4cffb3", "loto"),
        ("devorador_relojes", "El Devorador de Relojes", "Grieta del Tiempo", "#d47aff", "reloj"),
        ("arquitecto_vacio", "El Arquitecto del Vacío", "Ciudadela Sin Sombra", "#ffd95e", "monolito"),
        ("heraldo_ceniza", "El Heraldo de la Ceniza", "Horizonte de Brasa", "#ff6854", "corona"),
        ("bufon_astral", "El Bufón Interdimensional", "Feria del Azar Puro", "#ff74d4", "estrella"),
    ]

    def _pulso_visitante_planar(self) -> None:
        if len(self.visitantes) >= 2 or self.tick % 48 != 0:
            return
        if self.tick - self._ultimo_visitante_tick < 140:
            return
        prob = 0.035 + self.caos * 0.07
        if self.rng.random() > prob:
            return
        self.invocar_visitante_planar()

    def invocar_visitante_planar(self, arquetipo: str = "") -> dict[str, Any]:
        """Abre una grieta planar: llega un visitante distinto a todos los habitantes,
        recorre el continente flotando y deja una marca permanente en la civilización."""
        self._ultimo_visitante_tick = self.tick
        elegido = next((a for a in self._ARQUETIPOS_PLANARES if a[0] == arquetipo), None)
        if not elegido:
            elegido = self.rng.choice(self._ARQUETIPOS_PLANARES)
        arq_id, titulo_arq, plano, color, forma = elegido
        nombre_v = f"{_nombre(self.rng)}-{self.rng.choice(['IX', 'Ω', 'V', 'Prime', 'Zero', 'Kael'])}"
        cx, cy = self._casilla_libre(solo_continente=True)
        ciudades = self._ciudades_vivas()
        ciudad_obj = self.rng.choice(ciudades) if ciudades else {"nombre": "el continente", "x": cx, "y": cy}
        tx, ty = float(ciudad_obj["x"]), float(ciudad_obj["y"])

        # Aplicar su marca única e irrepetible en la sociedad / mapa
        marca = ""
        if arq_id == "cartografo_cristal":
            cambios = []
            for y in range(max(1, cy - 3), min(cfg.MAP_H - 1, cy + 4)):
                for x in range(max(1, cx - 3), min(cfg.MAP_W - 1, cx + 4)):
                    d = math.hypot(x - cx, y - cy)
                    if d <= 1.7:
                        cambios.append((x, y, AGUA))
                    elif d <= 3.1 and self.mapa[y][x] != AGUA:
                        cambios.append((x, y, PASTO))
            n = self._aplicar_geo(cambios)
            self.recursos["cristal"] = round(self.recursos.get("cristal", 0.0) + 60.0, 1)
            rel_nom = f"Brújula de {nombre_v}"
            self.reliquias.append(Reliquia(
                id=f"rel_pl_{self.tick}", nombre=rel_nom, tipo="artefacto",
                efecto_sobre="conocimiento", signo=1, fuerza=3,
                origen=f"Visitante {nombre_v} ({plano})",
                ubicacion=ciudad_obj["nombre"],
                x=float(tx), y=float(ty), creada_anio=self.anio,
                rareza="cosmica", color=color,
            ))
            marca = f"Talla un lago cristalino ({n} casillas) y entrega la reliquia «{rel_nom}» a {ciudad_obj['nombre']}."

        elif arq_id == "sembradora_eter":
            cambios = []
            for y in range(max(1, cy - 5), min(cfg.MAP_H - 1, cy + 6)):
                for x in range(max(1, cx - 5), min(cfg.MAP_W - 1, cx + 6)):
                    if (x - cx) ** 2 + (y - cy) ** 2 <= 25 and self.mapa[y][x] in (PIEDRA, ARENA, PASTO):
                        cambios.append((x, y, BOSQUE if self.rng.random() < 0.65 else PASTO))
                        self.fertilidad[y][x] = 2.0
            n = self._aplicar_geo(cambios)
            esp_nom = f"lumen-{_nombre(self.rng).lower()}"
            self.acc_crear_criatura(esp_nom, f"Especie traída desde {plano}", "voladora", "felicidad", "sube", 2)
            marca = f"Hace brotar un bosque etéreo ({n} casillas) e introduce la especie voladora «{esp_nom}»."

        elif arq_id == "devorador_relojes":
            salto_pos = self.rng.random() < 0.55
            if salto_pos:
                self.saber_civilizacion = round(self.saber_civilizacion + 4500.0, 1)
                self.caos = min(0.95, round(self.caos + 0.14, 3))
                marca = f"Acelera los relojes de {ciudad_obj['nombre']}: regala +4,500 de saber ancestral a cambio de disparar el caos."
            else:
                self.saber_civilizacion = max(0.0, round(self.saber_civilizacion - 3500.0, 1))
                self.caos = max(0.18, round(self.caos - 0.18, 3))
                for a in self.vivos:
                    a.edad = max(1, a.edad - self.rng.randint(2, 6))
                marca = f"Rebobina el tiempo sobre {ciudad_obj['nombre']}: rejuvenece a toda la población pero borra siglos de archivos."

        elif arq_id == "arquitecto_vacio":
            ex, ey = int(tx), int(ty)
            if 0 <= ex < cfg.MAP_W and 0 <= ey < cfg.MAP_H:
                self.edificios.append(Edificio(MONUMENTO, ex, ey, self.tick, estilo="cristal", ciudad=ciudad_obj["nombre"], nivel=4))
            for e in [x for x in self.edificios if x.ciudad == ciudad_obj["nombre"] and x.tipo != RUINA][:6]:
                e.nivel = min(4, getattr(e, "nivel", 1) + 1)
            self.cultura = min(100.0, round(self.cultura + 18.0, 1))
            marca = f"Erige un Monolito Astral de nivel 4 en {ciudad_obj['nombre']} y eleva la arquitectura de la ciudad."

        elif arq_id == "heraldo_ceniza":
            caidas = self._destruir_en(int(tx), int(ty), 6, self.rng.randint(4, 8), "prueba planar")
            self.estabilidad = max(20.0, round(self.estabilidad - 12.0, 1))
            for a in self.vivos:
                a.fe = min(100.0, a.fe + 18.0)
            marca = f"Pone a prueba a {ciudad_obj['nombre']} reduciendo {len(caidas)} obras a ceniza y templando la fe del continente."

        else:  # bufon_astral
            self.recursos["oro"] = round(self.recursos.get("oro", 0.0) + 1200.0, 1)
            for a in self.rng.sample(self.vivos, min(18, len(self.vivos))) if self.vivos else []:
                a.oficio = self.rng.choice(OFICIOS)
                a.felicidad = min(100.0, a.felicidad + 20.0)
                a.recordar(f"Conoció al visitante {nombre_v} llegado de {plano}.")
            self.mutar_o_crear_evento("mutacion")
            marca = f"Desata una fiesta interdimensional en {ciudad_obj['nombre']}: intercambia oficios, llueve oro (+1,200) y muta las leyes del azar."

        self._sincronizar_biomas(forzar=True)
        vis = {
            "id": f"vis_{self.tick}_{self.rng.randrange(100, 999)}",
            "nombre": nombre_v,
            "arquetipo": arq_id,
            "titulo": titulo_arq,
            "plano": plano,
            "color": color,
            "forma": forma,
            "x": float(cx), "y": float(cy),
            "tx": tx, "ty": ty,
            "creado_tick": self.tick,
            "expira_tick": self.tick + 72,
            "marca": marca,
        }
        self.visitantes.append(vis)
        self.marcas_planares.append({
            "anio": self.anio, "nombre": nombre_v, "titulo": titulo_arq,
            "arquetipo": arq_id, "plano": plano, "color": color,
            "marca": marca, "x": cx, "y": cy,
        })
        del self.marcas_planares[:-40]

        self.vectores.append(VectorVisual(
            id=f"pl_{self.tick}", tipo="planar", x1=float(cx), y1=float(cy), x2=tx, y2=ty,
            color=color, etiqueta=f"🌀 {nombre_v}", intensidad=1.7,
            creado_tick=self.tick, expira_tick=self.tick + 28, estilo="espiral",
        ))
        self.registrar(
            "visitante_planar",
            f"🌀 Se abre una grieta desde {plano}: llega {nombre_v} ({titulo_arq}). {marca}",
            importancia=93, dominio="cosmos", logica="cosmica",
            titular=f"Visitante de otro plano: {nombre_v} ({titulo_arq})",
            x=float(cx), y=float(cy),
        )
        return vis

    def _mover_visitantes(self) -> None:
        if not self.visitantes:
            return
        activos = []
        for v in self.visitantes:
            if self.tick >= v.get("expira_tick", 0):
                self.registrar(
                    "visitante_parte",
                    f"La grieta se cierra: {v['nombre']} ({v['titulo']}) regresa a {v['plano']}, dejando su huella en la historia.",
                    importancia=74, dominio="cosmos", logica="cosmica",
                    x=float(v["x"]), y=float(v["y"]),
                )
                continue
            dx, dy = float(v["tx"]) - float(v["x"]), float(v["ty"]) - float(v["y"])
            d = math.hypot(dx, dy)
            if d < 1.2:
                ciudades = self._ciudades_vivas()
                if ciudades:
                    c = self.rng.choice(ciudades)
                    v["tx"], v["ty"] = float(c["x"]), float(c["y"])
                else:
                    v["tx"] = float(self.rng.randrange(4, cfg.MAP_W - 4))
                    v["ty"] = float(self.rng.randrange(4, cfg.MAP_H - 4))
            else:
                paso = min(d, 1.45)
                v["x"] = round(_en_mapa(float(v["x"]) + dx / d * paso, cfg.MAP_W), 2)
                v["y"] = round(_en_mapa(float(v["y"]) + dy / d * paso, cfg.MAP_H), 2)
            activos.append(v)
        self.visitantes = activos

    def disparar_geologia(
        self, tipo: str = "", x: float | None = None, y: float | None = None
    ) -> str | None:
        if not self.vivos:
            return None
        n_ev = len(self.eventos)
        tx = int(max(2, min(cfg.MAP_W - 3, round(x)))) if x is not None else None
        ty = int(max(2, min(cfg.MAP_H - 3, round(y)))) if y is not None else None
        if tipo == "erupcion":
            if tx is not None and ty is not None:
                self._ev_erupcion(tx, ty)
            else:
                montanas = self._montanas()
                if montanas:
                    self._ev_erupcion(*self.rng.choice(montanas))
                else:
                    self._nuevo_volcan()
        elif tipo == "terremoto":
            self._ev_terremoto(tx, ty)
        elif tipo == "inundacion":
            self._ev_inundacion()
        elif tipo == "erosion":
            self._ev_erosion()
        else:
            if tx is not None and ty is not None:
                if self.rng.random() < 0.5:
                    self._ev_erupcion(tx, ty)
                else:
                    self._ev_terremoto(tx, ty)
            else:
                montanas = self._montanas()
                if montanas and self.rng.random() < 0.45:
                    self._ev_erupcion(*self.rng.choice(montanas))
                elif not montanas and self.rng.random() < 0.5:
                    self._nuevo_volcan()
                else:
                    self._ev_terremoto()
        return self.eventos[-1]["tipo"] if len(self.eventos) > n_ev else None

    def _cambios_visibles(self) -> list[dict[str, Any]]:
        recientes = self.cambios[-14:]
        geo = [c for c in self.cambios if c.get("tipo") in GEO_TIPOS][-4:]
        return recientes + [c for c in geo if c not in recientes]

    def _ev_erupcion(self, vx: int, vy: int) -> None:
        self._erupcion_en(vx, vy, self.rng.randint(3, 5), "La montaña despierta: lava, ceniza y piedra nueva cubren el valle.")
        self._encadenar("erupcion")

    def _nuevo_volcan(self) -> None:
        opciones = [
            (sum(1 for e in self.edificios if (e.x - x) ** 2 + (e.y - y) ** 2 <= 49), x, y)
            for y in range(2, cfg.MAP_H - 2) for x in range(2, cfg.MAP_W - 2)
            if self.mapa[y][x] in (PIEDRA, PASTO)
        ]
        if not opciones:
            self._ev_terremoto()
            return
        opciones.sort(key=lambda t: t[0])
        _, vx, vy = self.rng.choice(opciones[:15])
        self._erupcion_en(vx, vy, self.rng.randint(3, 5), "El suelo ruge y del subsuelo NACE un volcán nuevo.")
        self._encadenar("erupcion")

    def _erupcion_en(self, vx: int, vy: int, radio: int, relato: str) -> None:
        nucleo = max(2, radio // 2) if radio >= 3 else 1
        cambios = []
        for y in range(max(0, vy - radio), min(cfg.MAP_H, vy + radio + 1)):
            for x in range(max(0, vx - radio), min(cfg.MAP_W, vx + radio + 1)):
                d2 = (x - vx) ** 2 + (y - vy) ** 2
                if d2 > radio * radio:
                    continue
                if d2 <= nucleo * nucleo:
                    cambios.append((x, y, MONTANA))
                elif self.mapa[y][x] in (PASTO, BOSQUE, ARENA):
                    cambios.append((x, y, PIEDRA))
        n = self._aplicar_geo(cambios)
        cercanos = self._cerca_de(vx, vy, radio)
        muertos = 0
        if cercanos:
            caidos = self.rng.sample(cercanos, min(len(cercanos), max(1, len(cercanos) // 3)))
            for a in caidos:
                a.vivo = False
                self.muertes += 1
                self._morir(a)
            muertos = len(caidos)
        self.cambios.append({"tick": self.tick, "tipo": "erupcion", "centro": [vx, vy], "radio": radio, "casillas": n, "muertos": muertos})
        self.vectores.append(VectorVisual(
            id=f"erup_{self.tick}", tipo="catastrofe", x1=float(vx), y1=float(vy), x2=float(vx), y2=float(vy),
            color="#ff6a00", etiqueta="Erupción volcánica", intensidad=1.5,
            creado_tick=self.tick, expira_tick=self.tick + 20, estilo="onda",
        ))
        self.registrar("erupcion", f"{relato} {muertos} aldeanos no alcanzan a huir.", importancia=85, dominio="geologia", x=float(vx), y=float(vy))

    def _ev_terremoto(self, cx: int | None = None, cy: int | None = None) -> None:
        if cx is None or cy is None:
            cx, cy = self._foco()
        radio = self.rng.randint(4, 7)
        cambios = []
        for y in range(max(0, cy - radio), min(cfg.MAP_H, cy + radio + 1)):
            for x in range(max(0, cx - radio), min(cfg.MAP_W, cx + radio + 1)):
                if (x - cx) ** 2 + (y - cy) ** 2 > radio * radio:
                    continue
                if self.mapa[y][x] in (PASTO, BOSQUE) and self.rng.random() < 0.25:
                    cambios.append((x, y, PIEDRA))
        n = self._aplicar_geo(cambios)
        caidas = self._destruir_en(cx, cy, radio, self.rng.randint(1, 3), "terremoto")
        cercanos = self._cerca_de(cx, cy, radio)
        muertos = 0
        if cercanos:
            vict = self.rng.sample(cercanos, min(len(cercanos), max(1, len(cercanos) // 4)))
            for a in vict:
                a.vivo = False
                self.muertes += 1
                self._morir(a)
            muertos = len(vict)
        self.cambios.append({"tick": self.tick, "tipo": "terremoto", "centro": [cx, cy], "radio": radio, "casillas": n, "muertos": muertos, "obras": len(caidas)})
        self.vectores.append(VectorVisual(
            id=f"terr_{self.tick}", tipo="catastrofe", x1=float(cx), y1=float(cy), x2=float(cx), y2=float(cy),
            color="#e07a38", etiqueta="Terremoto", intensidad=1.4,
            creado_tick=self.tick, expira_tick=self.tick + 18, estilo="grieta",
        ))
        self.registrar("terremoto", f"Terremoto en ({cx},{cy}): {len(caidas)} obras dañadas y {muertos} bajas.", importancia=83, dominio="geologia", x=float(cx), y=float(cy))
        self._encadenar("terremoto")

    def _ev_inundacion(self) -> None:
        orillas = [
            (x, y) for y in range(cfg.MAP_H) for x in range(cfg.MAP_W)
            if self.mapa[y][x] == AGUA and any(
                0 <= x + dx < cfg.MAP_W and 0 <= y + dy < cfg.MAP_H and self.mapa[y + dy][x + dx] in TRANSITABLE
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
            )
        ]
        if not orillas:
            return
        ax, ay = self.rng.choice(orillas)
        cambios = [
            (x, y, AGUA)
            for y in range(max(0, ay - 2), min(cfg.MAP_H, ay + 3))
            for x in range(max(0, ax - 2), min(cfg.MAP_W, ax + 3))
            if self.mapa[y][x] in (ARENA, PASTO) and self.rng.random() < 0.5
        ]
        n = self._aplicar_geo(cambios)
        if not n:
            return
        self.cambios.append({"tick": self.tick, "tipo": "inundacion", "centro": [ax, ay], "radio": 2, "casillas": n})
        self.registrar("inundacion", f"La crecida devora {n} casillas costeras en ({ax},{ay}).", importancia=75, dominio="geologia", x=float(ax), y=float(ay))
        self._encadenar("inundacion")

    def _ev_erosion(self) -> None:
        cambios = []
        for _ in range(3):
            x = self.rng.randrange(1, cfg.MAP_W - 1)
            y = self.rng.randrange(1, cfg.MAP_H - 1)
            t = self.mapa[y][x]
            if t == MONTANA and any(self.mapa[y + dy][x + dx] in TRANSITABLE for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                cambios.append((x, y, PIEDRA))
            elif t == ARENA and self._hay_agua(x, y, radio=1):
                cambios.append((x, y, AGUA))
            elif t == AGUA and sum(1 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if self.mapa[y + dy][x + dx] in TRANSITABLE) >= 3:
                cambios.append((x, y, ARENA))
        n = self._aplicar_geo(cambios)
        if n:
            self.cambios.append({"tick": self.tick, "tipo": "erosion", "casillas": n})
            self.registrar("erosion", "La erosión modifica lentamente la línea costera.", importancia=35, dominio="geologia")

    def _encadenar(self, tipo: str) -> None:
        for sig, prob in CADENAS.get(tipo, []):
            if self.rng.random() < prob:
                self._cadena.append({
                    "tick": self.tick + self.rng.randint(cfg.CADENA_MIN_TICKS, cfg.CADENA_MAX_TICKS),
                    "tipo": sig, "origen": tipo,
                })
                return

    def _procesar_cadena(self) -> None:
        if not self._cadena:
            return
        pendientes, self._cadena = self._cadena, []
        for eslabon in pendientes:
            if self.tick >= eslabon["tick"]:
                self._caer_eslabon(eslabon["tipo"], eslabon.get("origen", ""))
            else:
                self._cadena.append(eslabon)

    def _caer_eslabon(self, tipo: str, origen: str) -> None:
        v = self.vivos
        causa = f" tras {origen}" if origen else ""
        if tipo == "cosecha" and v:
            perdido = max(5.0, self.comida * 0.25)
            self.comida = max(0.0, self.comida - perdido)
            self.registrar("cosecha_fallida", f"La sequía arrasa la siembra{causa}: {int(perdido)} raciones perdidas.", importancia=72, dominio="economia")
        elif tipo == "hambruna" and v:
            self.comida = max(0.0, self.comida - max(6.0, len(v) * 0.6))
            self.registrar("hambruna", f"Hambruna{causa}: los graneros acusan el golpe.", importancia=78, dominio="economia")
        elif tipo == "peste" and len(v) > 4:
            golpe = max(1, len(v) // 10)
            vict = self.rng.sample(v, min(len(v) - 1, golpe))
            for a in vict:
                a.vivo = False
                self.muertes += 1
                self._morir(a)
            self.registrar("peste", f"Rebrote de peste{causa}: {len(vict)} fallecidos.", importancia=80, dominio="catastrofe")
        elif tipo == "rebelion" and len(v) > 12:
            caidos = max(1, self._batalla("rebelión popular"))
            self.registrar("rebelion", f"Estalla una rebelión{causa}: {caidos} caídos.", importancia=82, dominio="politica")
        elif tipo == "augurio" and v:
            for a in v:
                a.fe = max(0.0, a.fe - 6)
            self.registrar("mal_augurio", f"Mal augurio{causa}: los observadores leen señales inquietantes.", importancia=62, dominio="cultura")
        else:
            return
        self._encadenar(tipo)

    # ---------- Intervenciones del Demiurgo ----------

    def _efecto(self, sobre: str, signo: str = "", fuerza=None, alcance: str = "") -> dict[str, Any]:
        sobre = (sobre or "").strip().lower()
        if sobre not in self.SOBRE_VALIDOS:
            sobre = self.rng.choice(self.SOBRE_VALIDOS)
        s = str(signo).strip().lower()
        signo_n = -1 if s in ("-", "-1", "baja", "resta", "quita", "menos", "mal") else 1
        try:
            fuerza_n = max(1, min(3, int(float(fuerza))))
        except (TypeError, ValueError):
            fuerza_n = self.rng.randint(1, 3)
        alc = alcance.strip().lower() if alcance in ("mundo", "zona") else "zona"
        return {"sobre": sobre, "signo": signo_n, "fuerza": fuerza_n, "alcance": alc}

    def _estilo_familia(self, nombre: str, estilo: str = "", familia: str = "") -> tuple[str, str]:
        estilo = (estilo or "").strip().lower()
        familia = (familia or "").strip().lower()
        if not estilo:
            estilo = _proc.inferir_estilo(nombre, self.rng) if _proc else "torre"
        return estilo, (familia or estilo)

    def acc_inventar(self, nombre: str, **_) -> str | None:
        nombre = _recortar(nombre or "", 60)
        if not nombre or _muy_parecido(nombre, self.inventos):
            return None
        self.inventos.append(nombre)
        for a in self.rng.sample(self.vivos, min(3, len(self.vivos))) if self.vivos else []:
            a.conocimiento += 9
            a.felicidad = min(100.0, a.felicidad + 8)
        self.fecundidad = min(3.0, self.fecundidad + 0.04)
        return f"El ingenio colectivo alumbra «{nombre}»."

    def acc_promulgar(self, texto: str, **_) -> str | None:
        texto = _cerrar_frase(_recortar(texto or "", 140))
        if not texto or _muy_parecido(texto, self.leyes):
            return None
        self.leyes.append(texto)
        del self.leyes[:-24]
        return f"Ley promulgada bajo {cfg.SOBERANA}: «{texto}»"

    def acc_fundar_gremio(self, nombre: str, proposito: str = "", **_) -> str | None:
        self._podar_facciones_vacias()
        if len(self.facciones) >= cfg.MAX_FACCIONES:
            return None
        nombre = _recortar(nombre or "", 50)
        if not nombre or _muy_parecido(nombre, [g["nombre"] for g in self.gremios]):
            return None
        self._crear_faccion(nombre, proposito=(proposito or "").strip()[:90])
        for a in self.rng.sample(self.vivos, min(4, len(self.vivos))) if self.vivos else []:
            a.faccion = nombre
        return f"Se funda la facción «{nombre}». {proposito}".strip()

    def acc_nuevo_oficio(self, nombre: str, **_) -> str | None:
        nombre = _recortar((nombre or "").strip().lower(), 30)
        if not nombre or nombre in OFICIOS or nombre in self.oficios_extra:
            return None
        self.oficios_extra.append(nombre)
        if self.vivos:
            a = self.rng.choice(self.vivos)
            a.oficio = nombre
            a.conocimiento += 5
            return f"{a.nombre} inaugura el oficio de {nombre}."
        return f"Nace el oficio de {nombre}."

    def acc_bautizar_lugar(self, nombre: str, **_) -> str | None:
        nombre = _recortar(nombre or "", 50)
        if not nombre or _muy_parecido(nombre, [l["nombre"] for l in self.lugares]):
            return None
        x, y = self._casilla_libre(solo_continente=True)
        self.lugares.append({"nombre": nombre, "x": x, "y": y, "tick": self.tick})
        return f"El paraje ({x},{y}) pasa a llamarse {nombre}."

    def acc_bendecir(self, motivo: str = "", **_) -> str | None:
        if not self.vivos:
            return None
        elegido = self.rng.choice(self.vivos)
        elegido.fe = 100.0
        elegido.energia = 100.0
        elegido.salud = 100.0
        elegido.felicidad = min(100.0, elegido.felicidad + 25)
        elegido.conocimiento += 12
        elegido.recordar(f"Recibió la bendición directa de {cfg.DIOS}.")
        return f"{cfg.DIOS} bendice a {elegido.nombre} {elegido.linaje}. {motivo}".strip()

    def acc_castigar(self, motivo: str = "", **_) -> str | None:
        if len(self.vivos) < 3:
            return None
        castigados = self.rng.sample(self.vivos, max(1, len(self.vivos) // 5))
        for a in castigados:
            a.energia = max(5.0, a.energia - 30)
            a.felicidad = max(0.0, a.felicidad - 18)
            a.fe = min(100.0, a.fe + 10)
        return f"{cfg.SOBERANA} escarmienta a {len(castigados)} habitantes. {motivo}".strip()

    def acc_nombrar_era(self, nombre: str, **_) -> str | None:
        nombre = _recortar(nombre or "", 44)
        low = nombre.lower()
        if not nombre or self.nombres_edad.get(self.indice_edad):
            return None
        if ("época" in low or "epoca" in low) and "edad" in low:
            return None
        if _muy_parecido(nombre, list(self.nombres_edad.values())):
            return None
        previo = self.era
        self.nombres_edad[self.indice_edad] = nombre
        return f"La edad {previo} es bautizada oficialmente como {nombre}."

    def acc_crear_estructura(
        self, nombre: str, descripcion: str = "", sobre: str = "",
        signo: str = "", fuerza=None, estilo: str = "", familia: str = "", **_,
    ) -> str | None:
        nombre = _recortar((nombre or "").lower(), 28)
        if not nombre or nombre in self.tipos_obra or nombre in FRAGILIDAD:
            return None
        if _muy_parecido(nombre, list(self.tipos_obra)):
            return None
        efecto = self._efecto(sobre, signo, fuerza, "zona")
        estilo, familia = self._estilo_familia(nombre, estilo, familia)
        self.tipos_obra[nombre] = {
            "efecto": efecto, "descripcion": (descripcion or "").strip()[:120],
            "radio": self.rng.randint(5, 10), "estilo": estilo, "familia": familia,
        }
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        ciudad_nom = ""
        if ciudades:
            c = self.rng.choice(ciudades)
            lotes = self._lotes_disponibles_ciudad(c, nombre)
            x, y = lotes[0] if lotes else self._casilla_libre(solo_continente=True)
            ciudad_nom = c["nombre"]
        else:
            x, y = self._casilla_libre(solo_continente=True)
        self.edificios.append(Edificio(nombre, x, y, self.tick, ciudad=ciudad_nom, estilo=estilo))
        self.cambios.append({"tick": self.tick, "tipo": "obra", "obra": nombre, "puntos": [[x, y]]})
        signo_txt = "eleva" if efecto["signo"] > 0 else "drena"
        return f"Se alza «{nombre}» en {ciudad_nom or f'({x},{y})'}: {signo_txt} {efecto['sobre']}. {descripcion}".strip()

    def acc_crear_maravilla(
        self, nombre: str, descripcion: str = "", sobre: str = "",
        signo: str = "", fuerza=None, estilo: str = "", familia: str = "", **_,
    ) -> str | None:
        nombre = _recortar((nombre or "").lower(), 32)
        if not nombre or nombre in self.maravillas or nombre in self.tipos_obra or len(self.maravillas) >= 24:
            return None
        efecto = self._efecto(sobre, signo, fuerza, "mundo")
        efecto["fuerza"] = max(efecto["fuerza"], 2)
        efecto["alcance"] = "mundo"
        estilo, familia = self._estilo_familia(nombre, estilo, familia)
        self.tipos_obra[nombre] = {
            "efecto": efecto, "descripcion": (descripcion or "").strip()[:140],
            "radio": self.rng.randint(14, 22), "maravilla": True,
            "estilo": estilo, "familia": familia,
        }
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        ciudad_nom = ""
        if ciudades:
            c = self.rng.choice(ciudades)
            lotes = self._lotes_disponibles_ciudad(c, nombre)
            x, y = lotes[0] if lotes else self._casilla_libre(solo_continente=True)
            ciudad_nom = c["nombre"]
        else:
            x, y = self._casilla_libre(solo_continente=True)
        self.edificios.append(Edificio(nombre, x, y, self.tick, ciudad=ciudad_nom, estilo=estilo, nivel=3))
        self.maravillas.add(nombre)
        self.cambios.append({"tick": self.tick, "tipo": "obra", "obra": nombre, "puntos": [[x, y]], "maravilla": True})
        self.vectores.append(VectorVisual(
            id=f"mar_{self.tick}", tipo="milagro", x1=float(x), y1=float(y), x2=float(x), y2=float(y),
            color="#f5d372", etiqueta=f"Maravilla: {nombre[:22]}", intensidad=1.5,
            creado_tick=self.tick, expira_tick=self.tick + 25, estilo="espiral",
        ))
        return f"Se corona la maravilla «{nombre}» en {ciudad_nom or f'({x},{y})'}. {descripcion}".strip()

    def acc_promulgar_ley_avanzada(self, texto: str, sobre: str = "", signo: str = "", fuerza=None, **_) -> str | None:
        texto = _cerrar_frase(_recortar((texto or "").strip(), 120))
        if not texto or _muy_parecido(texto, self.leyes):
            return None
        efecto = self._efecto(sobre, signo, fuerza, "mundo")
        duracion = cfg.DAYS_PER_YEAR * 2
        self.leyes.append(texto)
        del self.leyes[:-24]
        self.leyes_activas.append({"texto": texto, "efecto": efecto, "hasta": self.tick + duracion})
        return f"Ley activa: «{texto}» ({efecto['sobre']})."

    def acc_crear_criatura(
        self, nombre: str, descripcion: str = "", conducta: str = "",
        sobre: str = "", signo: str = "", fuerza=None, **_,
    ) -> str | None:
        nombre = (nombre or "").strip().lower()[:30]
        if not nombre or nombre in self.especies or _muy_parecido(nombre, list(self.especies)):
            return None
        conducta = (conducta or "").strip().lower()
        if conducta in ("rebano", "rebaño"):
            conducta = "manada"
        if conducta in ("volador", "voladora", "ave", "alas", "vuela", "aerea", "aérea"):
            conducta = "voladora"
        if conducta not in CONDUCTAS:
            conducta = self.rng.choice(list(CONDUCTAS))
        efecto = self._efecto(sobre, signo, fuerza, "zona")
        acuatica = conducta == "acuatica"
        voladora = conducta == "voladora"
        self.especies[nombre] = {
            "conducta": conducta, "efecto": efecto, "acuatica": acuatica, "voladora": voladora,
            "descripcion": (descripcion or "").strip()[:120],
            "radio": self.rng.randint(3, 7), "tono": self.rng.randint(0, 359),
        }
        cuantas = self.rng.randint(3, 7)
        puestas = []
        for _ in range(cuantas):
            x, y = (self.rng.randrange(cfg.MAP_W), self.rng.randrange(cfg.MAP_H)) if voladora else self._casilla_de(agua=acuatica)
            self.criaturas.append(Criatura(self.next_criatura, nombre, float(x), float(y), float(x), float(y), edad=self.rng.randint(0, 6)))
            self.next_criatura += 1
            puestas.append([x, y])
        self.cambios.append({"tick": self.tick, "tipo": "criatura", "especie": nombre, "puntos": puestas})
        return f"Aparece la especie «{nombre}» ({CONDUCTAS[conducta]}): {cuantas} ejemplares."

    def acc_crear_fenomeno(self, nombre: str, descripcion: str = "", sobre: str = "", signo: str = "", fuerza=None, **_) -> str | None:
        nombre = _recortar(nombre or "", 40)
        if not nombre or _muy_parecido(nombre, [f["nombre"] for f in self.fenomenos]):
            return None
        efecto = self._efecto(sobre, signo, fuerza, "mundo")
        duracion = self.rng.randint(1, 5) * cfg.DAYS_PER_YEAR
        self.fenomenos.append({
            "nombre": nombre, "descripcion": (descripcion or "").strip()[:120],
            "efecto": efecto, "hasta": self.tick + duracion, "desde": self.tick,
        })
        return f"Comienza el fenómeno global «{nombre}» ({duracion // cfg.DAYS_PER_YEAR} años)."

    def acc_catastrofe(self, nombre: str, motivo: str = "", **_) -> str | None:
        clave = next((k for k in self.CATASTROFES if k in (nombre or "").lower()), None)
        if not clave:
            return None
        terreno, radio, letalidad, frase = self.CATASTROFES[clave]
        cx, cy = self._foco() if (self.edificios and self.rng.random() < 0.7) else self._casilla_libre(solo_continente=True)
        casillas = self._terraformar(cx, cy, radio, terreno)
        if not casillas:
            return None
        muertos = 0
        if letalidad:
            letalidad *= (1 - self.resistencia)
            for a in self._cerca_de(cx, cy, radio + 2):
                if self.rng.random() < letalidad:
                    a.vivo = False
                    muertos += 1
                    self.muertes += 1
            self._destruir_en(cx, cy, radio + 1, max(1, int(len(self.edificios) * letalidad / 4)), clave)
        return f"{frase} en ({cx},{cy}): {casillas} casillas alteradas ({muertos} bajas). {motivo}".strip()

    def acc_fundar_ciudad(self, nombre: str, **_) -> str | None:
        nombre = _recortar(nombre or "", 40)
        ciudades_act = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        if len(ciudades_act) >= cfg.MAX_CIUDADES:
            return None
        if not nombre or _muy_parecido(nombre, [l["nombre"] for l in self.lugares]):
            return None
        pos = self._casilla_para_ciudad()
        if not pos:
            return None
        c = self._fundar_ciudad_en(nombre, pos[0], pos[1], inicial=False)
        return f"Se funda la ciudad de {nombre} en ({pos[0]},{pos[1]}) con {c['obras']} obras."

    def acc_restaurar(self, motivo: str = "", **_) -> str | None:
        ruinas = [e for e in self.edificios if e.tipo == RUINA]
        if not ruinas:
            return None
        cuantas = max(1, len(ruinas) // 2)
        rehechas = self.rng.sample(ruinas, cuantas)
        posibles = self._tipos_posibles()
        for e in rehechas:
            e.tipo = self.rng.choice(posibles)
            e.tick = self.tick
            self.reconstruidas += 1
        self.cambios.append({"tick": self.tick, "tipo": "obra", "obra": "restauracion", "puntos": [[e.x, e.y] for e in rehechas], "rehecha": True})
        return f"{cfg.SOBERANA} reconstruye {cuantas} ruinas. {motivo}".strip()

    def acc_expandir_ciudad(self, nombre: str = "", **_) -> str | None:
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        if not ciudades:
            return None
        obj = next((l for l in ciudades if nombre and nombre.lower() in l["nombre"].lower()), self.rng.choice(ciudades))
        obj["crecida"] = min(3, int(obj.get("crecida", 0)) + 1)
        posibles = self._tipos_posibles()
        puestas = []
        for _ in range(self.rng.randint(3, 6)):
            tipo = self.rng.choice(posibles)
            lotes = self._lotes_disponibles_ciudad(obj, tipo)
            if not lotes:
                break
            x, y = lotes[0]
            self.edificios.append(Edificio(tipo, x, y, self.tick, ciudad=obj["nombre"]))
            puestas.append([x, y])
        if not puestas:
            return None
        self.version_mapa += 1
        self._actualizar_red_vial()
        self.cambios.append({"tick": self.tick, "tipo": "ciudad", "nombre": obj["nombre"], "puntos": puestas})
        return f"{obj['nombre']} se expande con {len(puestas)} nuevas obras."

    def acc_iluminar(self, motivo: str = "", **_) -> str | None:
        if not self.vivos:
            return None
        salto = max(25.0, self.conocimiento_total * 0.16)
        for a in self.vivos:
            a.conocimiento += salto / len(self.vivos)
        return f"{cfg.DIOS} derrama claridad sobre el continente. {motivo}".strip()

    def acc_multiplicar(self, motivo: str = "", **_) -> str | None:
        if not self.vivos:
            return None
        self.comida += 45 + 5 * len(self.vivos)
        self.recursos["comida"] = round(self.comida, 1)
        self.fecundidad = min(2.8, self.fecundidad + 0.2)
        return f"Los graneros rebalsan inesperadamente. {motivo}".strip()

    def acc_presagio(self, texto: str, **_) -> str | None:
        texto = (texto or "").strip()[:160]
        if not texto or _muy_parecido(texto, self.presagios):
            return None
        self.presagios.append(texto)
        del self.presagios[:-12]
        return texto

    def aplicar(self, accion: str, args: dict[str, Any]) -> dict[str, Any] | None:
        metodo = self.ACCIONES.get(accion)
        if not metodo:
            return None
        args = {k: v for k, v in (args or {}).items() if isinstance(k, str)}
        try:
            texto = getattr(self, metodo)(**args)
        except TypeError:
            return None
        if not texto:
            return None
        self.intervenciones += 1
        imp = 82 if accion in ("crear_maravilla", "catastrofe", "fundar_ciudad", "nombrar_era") else 68
        return self.registrar(f"demiurgo:{accion}", texto, importancia=imp, dominio="dios")

    # ---------- Criaturas, Creaciones, Ecosistema y Caravanas ----------

    def _casilla_de(self, agua: bool = False, region: int = -1) -> tuple[int, int]:
        self._asegurar_regiones()
        if region >= 0 and region in self.regiones:
            casillas = self.regiones[region]["casillas"]
            if casillas:
                return self.rng.choice(casillas)
        candidatas = [r for r, d in self.regiones.items() if d["agua"] == agua]
        if candidatas:
            return self.rng.choice(self.regiones[self.rng.choice(candidatas)]["casillas"])
        return self._casilla_libre()

    def _vivir_criaturas(self) -> None:
        if not self.criaturas:
            return
        vivas = [c for c in self.criaturas if c.vivo]
        for c in vivas:
            spec = self.especies.get(c.especie)
            if not spec:
                c.vivo = False
                continue
            conducta = spec["conducta"]
            hibernando = conducta == "hibernacion" and self.clima == "helada"
            if conducta != "arraigada" and not hibernando:
                if conducta in ("acechante", "caza") and self.vivos:
                    presa = min(self.vivos, key=lambda a: (a.x - c.x) ** 2 + (a.y - c.y) ** 2)
                    c.tx, c.ty = presa.x, presa.y
                elif math.hypot(c.tx - c.x, c.ty - c.y) < 1.5:
                    if spec.get("voladora"):
                        c.tx = float(self.rng.randrange(cfg.MAP_W))
                        c.ty = float(self.rng.randrange(cfg.MAP_H))
                    else:
                        nx, ny = self._casilla_de(agua=spec["acuatica"], region=self.region_en(int(c.x), int(c.y)))
                        c.tx, c.ty = float(nx), float(ny)
                dx, dy = c.tx - c.x, c.ty - c.y
                d = math.hypot(dx, dy)
                if d > 0.1:
                    vel = min(d, 3.2 if spec.get("voladora") else 1.8)
                    nx, ny = _en_mapa(c.x + dx / d * vel, cfg.MAP_W), _en_mapa(c.y + dy / d * vel, cfg.MAP_H)
                    if spec.get("voladora") or ((self.mapa[int(ny)][int(nx)] == AGUA) == spec["acuatica"]):
                        c.x, c.y = nx, ny
                    else:
                        rx, ry = self._casilla_de(agua=spec["acuatica"], region=self.region_en(int(c.x), int(c.y)))
                        c.tx, c.ty = float(rx), float(ry)
            radio = spec["radio"]
            cerca = [a for a in self.vivos if abs(a.x - c.x) < radio and abs(a.y - c.y) < radio]
            if cerca:
                ef = dict(spec["efecto"])
                if conducta == "simbiosis":
                    ef["signo"] = abs(ef["signo"])
                self._efecto_sobre(cerca, ef)
            c.edad += 1
            if c.edad > 95 and self.rng.random() < 0.02:
                c.vivo = False
        self.criaturas = [c for c in self.criaturas if c.vivo][-160:]

    def _aplicar_creaciones(self) -> None:
        for f in [f for f in self.fenomenos if self.tick >= f["hasta"]]:
            self.fenomenos.remove(f)
            self.registrar("fenomeno_fin", f"Concluye el fenómeno «{f['nombre']}».", importancia=48)
        for f in self.fenomenos:
            self._efecto_sobre(self.vivos, f["efecto"])
        for l in [l for l in self.leyes_activas if self.tick >= l["hasta"]]:
            self.leyes_activas.remove(l)
        for l in self.leyes_activas:
            self._efecto_sobre(self.vivos, l["efecto"])
        if self.tipos_obra:
            for e in self.edificios:
                spec = self.tipos_obra.get(e.tipo)
                if not spec:
                    continue
                cerca = [a for a in self.vivos if abs(a.x - e.x) < spec["radio"] and abs(a.y - e.y) < spec["radio"]]
                if cerca:
                    self._efecto_sobre(cerca, spec["efecto"])

    def _efecto_sobre(self, agentes: list[Agente], efecto: dict[str, Any]) -> None:
        sobre, signo, fuerza = efecto["sobre"], efecto["signo"], efecto["fuerza"]
        delta = signo * fuerza * 0.055
        for a in agentes:
            if sobre == "fe":
                escala = max(0.06, (100.0 - a.fe) / 50.0) if delta > 0 else 1.0
                a.fe = max(0.0, min(100.0, a.fe + delta * 2.2 * escala))
            elif sobre == "felicidad":
                escala = max(0.06, (100.0 - a.felicidad) / 50.0) if delta > 0 else 1.0
                a.felicidad = max(0.0, min(100.0, a.felicidad + delta * 2.2 * escala))
            elif sobre == "energia":
                a.energia = max(0.0, min(100.0, a.energia + delta * 2))
            elif sobre == "conocimiento":
                a.conocimiento = max(0.0, a.conocimiento + delta * 0.65)
            elif sobre == "mortalidad" and signo > 0 and self.rng.random() < 0.0003 * fuerza:
                a.vivo = False
                self.muertes += 1
        if sobre == "comida":
            self.comida = max(0.0, self.comida + signo * fuerza * 0.8)
        elif sobre == "fecundidad":
            self.fecundidad = max(0.3, min(2.8, self.fecundidad + signo * fuerza * 0.003))

    def _bosque_total(self) -> int:
        return sum(1 for fila in self.mapa for t in fila if t == BOSQUE)

    def _actualizar_fertilidad(self) -> None:
        if self.tick % 4 != 0:
            return
        delta = {"lluvia": 0.04, "tormenta": 0.02, "aurora": 0.03, "calor": -0.03, "helada": -0.05}.get(self.clima, 0.0)
        if abs(delta) < 0.001:
            return
        for y in range(cfg.MAP_H):
            for x in range(cfg.MAP_W):
                if self.mapa[y][x] in (PASTO, BOSQUE, ARENA):
                    self.fertilidad[y][x] = max(0.25, min(2.0, round(self.fertilidad[y][x] + delta, 2)))

    def _regenerar_bosques(self) -> None:
        if self.tick % 30 != 0:
            return
        nuevos = []
        for y in range(1, cfg.MAP_H - 1):
            for x in range(1, cfg.MAP_W - 1):
                if self.mapa[y][x] != PASTO:
                    continue
                vecinos = sum(1 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if self.mapa[y + dy][x + dx] == BOSQUE)
                if vecinos and self.rng.random() < 0.012 * vecinos * (0.5 + self.humedad[y][x]):
                    nuevos.append((x, y))
        ocupadas = {(e.x, e.y) for e in self.edificios if e.tipo != RUINA}
        nuevos = [p for p in nuevos if p not in ocupadas]
        self.rng.shuffle(nuevos)
        for x, y in nuevos[:10]:
            self.mapa[y][x] = BOSQUE
        if nuevos:
            self.version_mapa += 1
        if self._bosque_total() < cfg.BOSQUE_MIN_CASILLAS:
            pastos = [
                (x, y) for y in range(1, cfg.MAP_H - 1) for x in range(1, cfg.MAP_W - 1)
                if self.mapa[y][x] == PASTO and (x, y) not in ocupadas
            ]
            if pastos:
                pastos.sort(key=lambda p: -self.humedad[p[1]][p[0]])
                top = pastos[: max(8, len(pastos) // 3)]
                for _ in range(min(cfg.BOSQUE_NUCLEOS_POR_CICLO, len(top))):
                    x, y = self.rng.choice(top)
                    self.mapa[y][x] = BOSQUE
                self.version_mapa += 1

    def _roca_nativa(self, x: int, y: int) -> bool:
        """Colinas rocosas originales (altas y secas): se revegetan muy lento."""
        return self.elevacion[y][x] >= 0.58 and self.humedad[y][x] <= 0.58

    def _sucesion_ecologica(self) -> None:
        """Meteorización y sucesión: la piedra se agrieta, el musgo la cubre y
        vuelve a ser pradera. Lluvia, ríos, humedad y vecinos verdes aceleran el
        proceso; heladas y calor lo frenan. Equilibra la petrificación geológica."""
        if self.tick % 5 != 0:
            return
        clima_k = {"lluvia": 2.4, "tormenta": 1.6, "aurora": 1.5, "niebla": 1.3, "nublado": 1.1,
                   "despejado": 1.0, "viento": 0.9, "calor": 0.45, "helada": 0.25}.get(self.clima, 1.0)
        cambios: list[tuple[int, int]] = []
        verdes = (PASTO, BOSQUE)
        for y in range(1, cfg.MAP_H - 1):
            fila = self.mapa[y]
            for x in range(1, cfg.MAP_W - 1):
                if fila[x] != PIEDRA:
                    continue
                vec = 0
                agua = False
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    t = self.mapa[y + dy][x + dx]
                    if t in verdes:
                        vec += 1
                    elif t == AGUA:
                        agua = True
                fert = max(0.25, min(2.0, self.fertilidad[y][x]))
                p = 0.0016 * fert * (0.6 + self.humedad[y][x]) * (1.0 + 0.9 * vec) * clima_k
                if agua:
                    p *= 1.5
                if self._roca_nativa(x, y):
                    p *= 0.12
                if self.rng.random() < p:
                    cambios.append((x, y))
        if not cambios:
            return
        for x, y in cambios:
            self.mapa[y][x] = PASTO
            self.fertilidad[y][x] = max(self.fertilidad[y][x], 0.85)
        self.version_mapa += 1
        self._region_de_mapa = -1
        self._eco_brotes = getattr(self, "_eco_brotes", 0) + len(cambios)
        if self._eco_brotes >= 60:
            self._eco_brotes = 0
            x, y = self.rng.choice(cambios)
            self.cambios.append({"tick": self.tick, "tipo": "reverdecer", "centro": [x, y], "radio": 3, "casillas": len(cambios)})
            self.registrar(
                "reverdecer",
                "El musgo y la hierba reconquistan la piedra: nuevas praderas brotan sobre las cicatrices de antiguos terremotos.",
                importancia=46, dominio="ecologia", x=float(x), y=float(y),
            )

    def _bioma_para(self, x: int, y: int, t: int) -> str:
        hm = self.humedad[y][x]
        el = self.elevacion[y][x]
        lat = abs((y / max(1, cfg.MAP_H - 1)) * 2.0 - 1.0)
        if t == AGUA:
            return "oceano" if el < 0.17 else "costa"
        if t == ARENA:
            return "estepa" if el >= 0.32 else ("playa" if hm > 0.32 else "duna")
        if t == PASTO:
            if hm > 0.68 and el < 0.40:
                return "pantano"
            return "tundra" if lat > 0.82 else "pradera"
        if t == BOSQUE:
            if el >= 0.58:
                return "bosque_alto"
            return "selva" if (lat < 0.35 and hm > 0.68) else "bosque"
        if t == PIEDRA:
            return "colina" if self._roca_nativa(x, y) else "roca_viva"
        return "volcan" if self.biomas[y][x] == "volcan" else "montana"

    def _sincronizar_biomas(self, forzar: bool = False) -> int:
        """Mantiene el bioma visual coherente con el terreno real."""
        if not forzar and self._biomas_version == self.version_mapa:
            return 0
        self._biomas_version = self.version_mapa
        n = 0
        for y in range(cfg.MAP_H):
            fila_t, fila_b = self.mapa[y], self.biomas[y]
            for x in range(cfg.MAP_W):
                t = fila_t[x]
                if fila_b[x] not in BIOMAS_DE.get(t, ()):
                    fila_b[x] = self._bioma_para(x, y, t)
                    n += 1
        return n

    def _vida_salvaje(self) -> None:
        """Reproducción y repoblación de fauna: las especies registradas vuelven
        a habitar el mundo en proporción a la vegetación disponible."""
        if not self.especies or self.tick % 12 != 0:
            return
        vivas = [c for c in self.criaturas if c.vivo]
        verdes = sum(1 for fila in self.mapa for t in fila if t in (PASTO, BOSQUE))
        capacidad = int(min(120, 10 + verdes / 12))
        if len(vivas) >= capacidad:
            return
        por_especie: dict[str, list[Criatura]] = {}
        for c in vivas:
            por_especie.setdefault(c.especie, []).append(c)
        nacidas = 0
        # 1) Reproducción de las especies presentes
        for esp, grupo in por_especie.items():
            spec = self.especies.get(esp)
            if not spec or len(grupo) >= 9:
                continue
            adultos = [c for c in grupo if c.edad >= 20]
            if adultos and self.rng.random() < 0.18 * min(3, len(adultos)):
                p = self.rng.choice(adultos)
                ox = _en_mapa(p.x + self.rng.uniform(-1.5, 1.5), cfg.MAP_W)
                oy = _en_mapa(p.y + self.rng.uniform(-1.5, 1.5), cfg.MAP_H)
                if spec.get("voladora") or ((self.mapa[int(oy)][int(ox)] == AGUA) == spec.get("acuatica", False)):
                    self.criaturas.append(Criatura(self.next_criatura, esp, ox, oy, ox, oy, edad=0))
                    self.next_criatura += 1
                    nacidas += 1
        # 2) Recolonización: especies ausentes regresan desde los confines
        ausentes = [e for e in self.especies if e not in por_especie]
        if ausentes and self.rng.random() < 0.35:
            esp = self.rng.choice(ausentes)
            spec = self.especies[esp]
            acuatica = bool(spec.get("acuatica"))
            puestas = []
            for _ in range(self.rng.randint(2, 4)):
                if spec.get("voladora"):
                    x, y = self.rng.randrange(cfg.MAP_W), self.rng.randrange(cfg.MAP_H)
                elif acuatica:
                    x, y = self._casilla_de(agua=True)
                else:
                    opciones = [(x, y) for y in range(cfg.MAP_H) for x in range(cfg.MAP_W) if self.mapa[y][x] in (PASTO, BOSQUE)]
                    x, y = self.rng.choice(opciones) if opciones else self._casilla_de(agua=False)
                self.criaturas.append(Criatura(self.next_criatura, esp, float(x), float(y), float(x), float(y), edad=self.rng.randint(5, 30)))
                self.next_criatura += 1
                puestas.append([x, y])
            nacidas += len(puestas)
            self.cambios.append({"tick": self.tick, "tipo": "criatura", "especie": esp, "puntos": puestas})
            if len(vivas) < 5:
                self.registrar(
                    "fauna",
                    f"Tras siglos de silencio, la especie «{esp}» vuelve a verse en el continente ({len(puestas)} ejemplares).",
                    importancia=55, dominio="ecologia", x=float(puestas[0][0]), y=float(puestas[0][1]),
                )

    def _terraformar_civilizacion(self) -> None:
        if self.tick % 8 != 0:
            return
        if self._bosque_total() < cfg.BOSQUE_MIN_CASILLAS:
            return
        cambio = False
        for a in self.vivos:
            if a.oficio == "talador":
                ax, ay = int(a.x), int(a.y)
                if 0 <= ax < cfg.MAP_W and 0 <= ay < cfg.MAP_H and self.mapa[ay][ax] == BOSQUE and self.rng.random() < 0.14:
                    self.mapa[ay][ax] = PASTO
                    self.recursos["madera"] = round(self.recursos.get("madera", 0.0) + 2.5, 1)
                    cambio = True
        if cambio:
            self.version_mapa += 1
            self._region_de_mapa = -1

    def _mover_caravanas(self) -> None:
        ciudades = [l for l in self.lugares if l.get("ciudad") and not l.get("caida")]
        if len(ciudades) >= 2 and self.tick % 18 == 0 and len(self.caravanas) < 6:
            origen, destino = self.rng.sample(ciudades, 2)
            ruta = self._camino(int(origen["x"]), int(origen["y"]), int(destino["x"]), int(destino["y"]))
            if ruta:
                carga = self.rng.choice(["grano", "madera", "cristal", "especias", "libros", "acero", "reliquias", "cerámica"])
                self.caravanas.append({
                    "id": self._next_caravana, "origen": origen["nombre"], "destino": destino["nombre"],
                    "carga": carga, "x": float(origen["x"]), "y": float(origen["y"]),
                    "tx": float(destino["x"]), "ty": float(destino["y"]),
                    "ruta": [[float(p[0]), float(p[1])] for p in ruta], "paso": 0, "ticks_viaje": 0,
                })
                self._next_caravana += 1
                self.vectores.append(VectorVisual(
                    id=f"com_{self.tick}_{self._next_caravana}", tipo="comercio",
                    x1=float(origen["x"]), y1=float(origen["y"]), x2=float(destino["x"]), y2=float(destino["y"]),
                    color="#e8b856", etiqueta=f"Caravana ({carga})",
                    intensidad=0.85, creado_tick=self.tick, expira_tick=self.tick + min(22, len(ruta) + 2), estilo="arco",
                ))
        terminadas = []
        for car in self.caravanas:
            car["ticks_viaje"] += 1
            ruta = car.get("ruta", [])
            if car["paso"] < len(ruta) - 1:
                car["paso"] += 1
            if ruta:
                pt = ruta[min(car["paso"], len(ruta) - 1)]
                car["x"], car["y"] = pt[0], pt[1]
            if car["paso"] >= len(ruta) - 1 or car["ticks_viaje"] > 70:
                terminadas.append(car)
                if car["paso"] >= len(ruta) - 1:
                    self.recursos["oro"] = round(self.recursos.get("oro", 0.0) + 5.0, 1)
                    self.comida = min(self.comida + 3.0, 500.0)
                    self.registrar(
                        "comercio",
                        f"Caravana de {car['origen']} arriba con {car['carga']} a {car['destino']} (+5 oro).",
                        importancia=34, dominio="economia", x=float(car["tx"]), y=float(car["ty"]),
                    )
        self.caravanas = [c for c in self.caravanas if c not in terminadas]

    def _extincion(self) -> None:
        if self.vivos or self.tick == 0:
            return
        caida = self.civilizacion
        self._cerrar_mandato("la extinción")
        bibliotecas = sum(1 for e in self.edificios if e.tipo == BIBLIOTECA)
        causa = "el hambre" if self.racion < 40 else "la guerra" if self.guerras > 4 else "el destino"
        self.civilizaciones.append({
            "numero": caida, "anios": max(1, self.anio - self.anio_inicio_civ),
            "era": self.era, "pico_poblacion": self.pico_poblacion,
            "pico_obras": self.pico_obras, "obras_al_caer": len(self.edificios),
            "saberes": list(self.inventos),
            "ciudades": [{"nombre": l["nombre"], "pico": l.get("pico_obras", 0)} for l in cronica.ciudades_importantes(self.lugares)],
            "lideres": list(self.lideres[-6:]),
            "leyendas": [l for l in self.leyendas if l["civilizacion"] == caida],
            "guerras": self.guerras, "doradas": self.edades_doradas, "causa": causa,
        })
        del self.civilizaciones[:-12]
        self.civilizacion += 1
        self.ruinas = len(self.edificios)
        self.anio_inicio_civ = self.anio
        self.pico_poblacion = self.pico_obras = 0
        self.lideres.clear()
        self.registrar("extincion", f"Cae la {caida}ª civilización por {causa}; el mundo vuelve a germinar.", importancia=96, dominio="historia")
        self._poblar()
        self.edad_alcanzada = self._indice_edad_crudo()
        self._ticks_bajo_umbral = 0
        if bibliotecas:
            for a in self.vivos:
                a.conocimiento += min(45.0, 7.0 * bibliotecas)
            self.registrar("legado", f"Los sobrevivientes descifran {bibliotecas} biblioteca(s) antiguas.", importancia=82, dominio="historia")

    # ---------- Bucle Principal ----------

    def paso(self) -> None:
        """Un tick = un día vivo del mundo."""
        self.tick += 1
        if len(self.cambios) > 40:
            self.cambios = self.cambios[-20:]
        self._clima()
        produccion = 0.0
        for a in self.vivos:
            self._mover(a)
            produccion += self._producir(a)
        self._repartir(produccion)
        self._irradiar_fe()
        self._saber_acumulado()
        self._aplicar_creaciones()
        self._vivir_criaturas()
        self._envejecer()
        self._reproducir()
        self._construir()
        self._emerger_ciudad()
        self._medir_ciudades()
        self._ruinas_se_deshacen()
        self._mandar()
        self._obrar_leyendas()
        self._pulso_diplomatico()
        self._pulso_eventos()
        self._crisis()
        self._extincion()
        self._actualizar_fertilidad()
        self._regenerar_bosques()
        self._sucesion_ecologica()
        self._terraformar_civilizacion()
        self._vida_salvaje()
        self._mover_caravanas()
        self._migrar()
        self._actualizar_residencias()
        self._llegan_forasteros()
        self._geologia()
        self._procesar_cadena()
        self._actualizar_edad()
        self._actualizar_rsi_y_evolucion()
        self._sincronizar_biomas()
        _wobj.asegurar_y_mover_objetos(self)
        _society.pulso_interacciones(self)
        _cognition.pulso_cognicion(self)
        _beings.pulso_ecosistema_seres(self)
        # v7.0: estaciones anómalas, frentes de mapa, deterioro/reconstrucción, genética, clanes, pesca/comercio, subsuelo, mitos
        _ecology.pulso_estaciones_y_mapa(self)
        _architecture.pulso_arquitectura(self)
        _genetics.pulso_apareamiento_criaturas(self)
        if self.tick % 48 == 0:
            _genetics.asegurar_fauna_marina(self)
        _clans_economy.pulso_clanes(self)
        _clans_economy.pulso_caza_pesca(self)
        _clans_economy.pulso_comercio(self)
        _clans_economy.pulso_tecnologia_ciudades(self)
        _underground.pulso_subsuelo(self)
        _myths.pulso_efectos_cruzados(self)
        if self.tick % 12 == 0:
            _politics.enriquecer_ciudades(self)
        if len(self.agentes) > cfg.POP_TECHO_DURO * 3:
            self.agentes = [a for a in self.agentes if a.vivo][-cfg.POP_TECHO_DURO:]

    # ---------- Fork Cuántico ----------

    def deep_fork(self) -> "Mundo":
        m = object.__new__(Mundo)
        m.__dict__.update({
            k: (copy.copy(v) if isinstance(v, (list, dict, set)) else v)
            for k, v in self.__dict__.items()
        })
        m.agentes = [copy.deepcopy(a) for a in self.agentes]
        m.edificios = list(self.edificios)
        m.criaturas = [copy.deepcopy(c) for c in self.criaturas]
        m.lugares = [copy.deepcopy(l) for l in self.lugares]
        m.facciones = {k: copy.deepcopy(v) for k, v in self.facciones.items()}
        m.reliquias = [copy.deepcopy(r) for r in self.reliquias]
        m.vectores = []
        m.caravanas = []
        m.interacciones = []
        m.objetos_mundo = [dict(o) for o in getattr(self, "objetos_mundo", [])]
        m.leyes_activas = [dict(l) for l in self.leyes_activas]
        m.maravillas = set(self.maravillas)
        m.recursos = dict(self.recursos)
        m.cambios = []
        m.eventos = []
        m._rutas = {}
        m.event_engine = copy.deepcopy(self.event_engine)
        m.rng = self.rng.fork_child()
        m.mapa = [fila[:] for fila in self.mapa]
        m.elevacion = self.elevacion
        m.biomas = [fila[:] for fila in self.biomas]
        m.fertilidad = [fila[:] for fila in self.fertilidad]
        m.rios = self.rios
        m.clanes = {k: copy.deepcopy(v) for k, v in getattr(self, "clanes", {}).items()}
        m.zonas_reconstruccion = [dict(z) for z in getattr(self, "zonas_reconstruccion", [])]
        m.transformaciones_mapa = [dict(f) for f in getattr(self, "transformaciones_mapa", [])]
        m.minerales_mapa = dict(getattr(self, "minerales_mapa", {}))
        m.mercado = copy.deepcopy(getattr(self, "mercado", {}))
        m.mitos = [dict(x) for x in getattr(self, "mitos", [])]
        m.subsuelo = getattr(self, "subsuelo", [])
        m.subsuelo_descubierto = [fila[:] for fila in getattr(self, "subsuelo_descubierto", [])]
        m.accesos_subsuelo = [dict(x) for x in getattr(self, "accesos_subsuelo", [])]
        m.asentamientos_sub = [dict(x) for x in getattr(self, "asentamientos_sub", [])]
        m.criaturas_sub = [dict(x) for x in getattr(self, "criaturas_sub", [])]
        return m

    # ---------- Snapshot & Serialización Completa ----------

    def snapshot(self) -> dict[str, Any]:
        inventados_bp = [
            {
                "id": bp.id, "nombre": bp.nombre, "dominio": bp.dominio,
                "logica": bp.logica, "generacion": bp.generacion,
                "origen": bp.origen, "veces": bp.veces_disparado,
                "anio": bp.creado_en_anio, "color": bp.color,
            }
            for bp in self.event_engine.blueprints.values() if bp.generacion > 0
        ]
        return {
            "version": 7,
            "tick": self.tick,
            "anio": self.anio,
            "estacion": self.estacion,
            "estacion_info": _ecology.obtener_estacion_info(self),
            "transformaciones_mapa": [dict(f) for f in getattr(self, "transformaciones_mapa", [])[-6:]],
            "zonas_reconstruccion": [dict(z) for z in getattr(self, "zonas_reconstruccion", [])[-8:]],
            "clanes": [asdict(c) for c in getattr(self, "clanes", {}).values()],
            "mercado": getattr(self, "mercado", {}),
            "mitos": list(getattr(self, "mitos", [])[-10:]),
            "minerales_resumen": _ecology.resumen_minerales_mapa(self),
            "subsuelo_resumen": _underground.resumen_subsuelo(self),
            "era": self.era,
            "indice_edad": self.indice_edad,
            "tier_era": self.tier_era,
            "rsi": round(float(getattr(self, "rsi", 50.0)), 1),
            "estado_rsi": self.estado_rsi,
            "intelecto_medio": round(float(getattr(self, "intelecto_medio", 48.0)), 1),
            "perfil_cognitivo": str(getattr(self, "perfil_cognitivo", "Pragmática")),
            "determinista": self.determinista,
            "arquetipo_mapa": self.arquetipo_mapa,
            "poblacion": len(self.vivos),
            "devocion": round(self.devocion, 1),
            "felicidad": round(self.felicidad_media, 1),
            "conocimiento": round(self.conocimiento_total, 1),
            "caos": round(self.caos, 3),
            "estabilidad": round(self.estabilidad, 1),
            "cultura": round(self.cultura, 1),
            "recursos": dict(self.recursos),
            "inventos": self.inventos,
            "leyes": self.leyes[-8:],
            "leyes_activas": self.leyes_activas,
            "nacimientos": self.nacimientos,
            "muertes": self.muertes,
            "guerras": self.guerras,
            "edades_doradas": self.edades_doradas,
            "gremios": self.gremios,
            "facciones": [asdict(f) for f in self.facciones.values()],
            "reliquias": [asdict(r) for r in self.reliquias],
            "arcos": [asdict(a) for a in self.event_engine.arcos],
            "arcos_resueltos": self.event_engine.arcos_resueltos[-10:],
            "vectores": [asdict(v) for v in self.vectores],
            "eventos_inventados": self.event_engine.eventos_inventados_total,
            "total_blueprints": len(self.event_engine.blueprints),
            "combinaciones_posibles": combinaciones_teoricas(),
            "blueprints_inventados": inventados_bp[-20:],
            "lugares": self.lugares,
            "oficios_extra": self.oficios_extra,
            "intervenciones": self.intervenciones,
            "comida": round(self.comida, 1),
            "semilla": self.semilla,
            "civilizacion": self.civilizacion,
            "ruinas": self.ruinas,
            "destruidas": self.destruidas,
            "reconstruidas": self.reconstruidas,
            "techo_poblacion": self.techo_poblacion,
            "techo_obras": self.techo_obras,
            "resistencia": round(self.resistencia * 100),
            "rendimiento": round(self.rendimiento, 2),
            "clima": self.clima,
            "clima_hasta": self.clima_hasta,
            "saber_absoluto": self.saber_absoluto,
            "indice_saber": round(self.indice_saber, 1),
            "edad_media": round(self.edad_media, 1),
            "esperanza_vida": round(self.esperanza_vida, 1),
            "racion": self.racion,
            "cohesion": self.cohesion,
            "especializacion": self.especializacion,
            "nivel_saber": self.nivel_saber,
            "version_mapa": self.version_mapa,
            "cambios": self._cambios_visibles(),
            "lider": (
                {
                    "nombre": f"{self.lider.nombre} {self.lider.linaje}".strip(),
                    "oficio": self.lider.oficio,
                    "leyenda": self.lider.leyenda,
                    "anios": max(0, (self.tick - self.lider.lidero_desde) // cfg.DAYS_PER_YEAR),
                }
                if self.lider else None
            ),
            "leyendas": self.leyendas[-8:],
            "civilizaciones": self.civilizaciones[-4:],
            "lideres": self.lideres[-6:],
            "visitantes": list(self.visitantes),
            "marcas_planares": self.marcas_planares[-12:],
            "objetos_mundo": [dict(o) for o in getattr(self, "objetos_mundo", [])],
            "interacciones": [dict(i) for i in getattr(self, "interacciones", [])[-14:]],
            "pico_poblacion": self.pico_poblacion,
            "pico_obras": self.pico_obras,
            "tipos_obra": self.tipos_obra,
            "maravillas": list(self.maravillas),
            "fenomenos": self.fenomenos,
            "especies": self.especies,
            "criaturas": [
                {
                    "i": c.id, "e": c.especie, "x": round(c.x, 2), "y": round(c.y, 2),
                    "tx": round(c.tx, 2), "ty": round(c.ty, 2),
                    "mut": getattr(c, "mutacion", ""),
                    "mar": bool(getattr(c, "marina", False)),
                    "gen": int(getattr(c, "generacion", 1)),
                    "sx": getattr(c, "sexo", "M"),
                }
                for c in self.criaturas if c.vivo
            ],
            "agentes": [
                {
                    "i": a.id, "n": a.nombre, "ln": a.linaje, "ci": a.ciudad,
                    "x": round(a.x, 2), "y": round(a.y, 2),
                    "tx": round(a.tx, 2), "ty": round(a.ty, 2),
                    "o": a.oficio, "f": a.faccion, "e": round(a.energia),
                    "sa": round(a.salud), "fe": round(a.fe), "fl": round(a.felicidad),
                    "ed": a.edad, "ex": round(a.excentricidad), "rq": round(a.riqueza, 1),
                    "iq": round(float(getattr(a, "intelecto", 48.0)), 1),
                    "cog": getattr(a, "nivel_cognitivo", "practico"),
                    "cl": getattr(a, "clan", ""),
                    "muts": list((getattr(a, "genoma", None) or {}).get("muts") or []),
                    "a": a.accion, "an": a.estado_animo, "p": a.pensamiento,
                    "l": a.leyenda, "j": a.id == self.lider_id,
                    "c": a.tono, "g": a.rasgo, "gs": a.rasgos,
                    "rel": a.reliquia, "mem": a.memorias[-4:],
                    "r": [[round(x, 1), round(y, 1)] for x, y in a.ruta[a.paso_ruta:a.paso_ruta + 4]],
                }
                for a in self.vivos
            ],
            "edificios": [
                {
                    "t": e.tipo, "x": e.x, "y": e.y, "k": e.tick,
                    "s": e.estilo or self.tipos_obra.get(e.tipo, {}).get("estilo", ""),
                    "ci": e.ciudad, "nv": e.nivel,
                    "int": round(float(getattr(e, "integridad", 100.0))),
                    "cond": getattr(e, "condicion", "impecable"),
                    "pat": getattr(e, "patina", ""),
                    "edad": max(0, int(self.anio) - int(getattr(e, "anio_creacion", e.tick // cfg.DAYS_PER_YEAR))),
                    "cl": getattr(e, "clan_constructor", ""),
                }
                for e in self.edificios
            ],
            "caminos": [list(p) for p in self.caminos],
            "calles": [list(p) for p in self.todas_las_calles()],
            "caravanas": [
                {"id": c["id"], "x": round(c["x"], 1), "y": round(c["y"], 1),
                 "tx": round(c["tx"], 1), "ty": round(c["ty"], 1),
                 "origen": c["origen"], "destino": c["destino"], "carga": c["carga"]}
                for c in self.caravanas
            ],
            "hora_dia": (self.tick % cfg.DAYS_PER_YEAR) * 24 // cfg.DAYS_PER_YEAR,
            "eventos_recientes": [
                {
                    "tipo": ev.get("tipo", ""), "texto": ev.get("texto", ""),
                    "titular": ev.get("titular") or ev.get("texto", "")[:90],
                    "tick": ev.get("tick", 0), "anio": ev.get("anio", self.anio),
                    "importancia": ev.get("importancia", 45),
                    "dominio": ev.get("dominio", "historia"),
                    "logica": ev.get("logica", "logica"),
                    "x": ev.get("x"), "y": ev.get("y"),
                }
                for ev in self.eventos[-16:]
            ],
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialización completa y sin pérdidas (corrige todas las omisiones de v3)."""
        return {
            "version": 4,
            "semilla": self.semilla,
            "determinista": self.determinista,
            "arquetipo_mapa": self.arquetipo_mapa,
            "tick": self.tick,
            "next_id": self.next_id,
            "next_criatura": self.next_criatura,
            "next_caravana": self._next_caravana,
            "nacimientos": self.nacimientos,
            "muertes": self.muertes,
            "guerras": self.guerras,
            "edades_doradas": self.edades_doradas,
            "inventos": self.inventos,
            "leyes": self.leyes,
            "leyes_activas": self.leyes_activas,
            "maravillas": list(self.maravillas),
            "oficios_extra": self.oficios_extra,
            "gremios": self.gremios,
            "facciones": {k: asdict(v) for k, v in self.facciones.items()},
            "reliquias": [asdict(r) for r in self.reliquias],
            "vectores": [asdict(v) for v in self.vectores],
            "lugares": self.lugares,
            "intervenciones": self.intervenciones,
            "civilizacion": self.civilizacion,
            "anio_inicio_civ": self.anio_inicio_civ,
            "ruinas": self.ruinas,
            "destruidas": self.destruidas,
            "reconstruidas": self.reconstruidas,
            "sanacion": self.sanacion,
            "fecundidad": self.fecundidad,
            "caos": self.caos,
            "estabilidad": self.estabilidad,
            "cultura": self.cultura,
            "recursos": self.recursos,
            "clima": self.clima,
            "clima_hasta": self.clima_hasta,
            "lider_id": self.lider_id,
            "lideres": self.lideres,
            "leyendas": self.leyendas,
            "civilizaciones": self.civilizaciones,
            "visitantes": self.visitantes,
            "marcas_planares": self.marcas_planares,
            "objetos_mundo": self.objetos_mundo,
            "obj_seq": getattr(self, "_obj_seq", 1),
            "ultimo_desastre_tick": self._ultimo_desastre_tick,
            "ultimo_visitante_tick": self._ultimo_visitante_tick,
            "pico_poblacion": self.pico_poblacion,
            "pico_obras": self.pico_obras,
            "presagios": self.presagios,
            "edades_al_morir": self.edades_al_morir,
            "tipos_obra": self.tipos_obra,
            "fenomenos": self.fenomenos,
            "especies": self.especies,
            "criaturas": [asdict(c) for c in self.criaturas if c.vivo],
            "nombres_edad": {str(k): v for k, v in self.nombres_edad.items()},
            "edad_alcanzada": self.edad_alcanzada,
            "ticks_bajo_umbral": self._ticks_bajo_umbral,
            "saber_civilizacion": round(float(getattr(self, "saber_civilizacion", 0.0)), 1),
            "rsi": round(float(getattr(self, "rsi", 50.0)), 1),
            "pulso_rsi": list(getattr(self, "_pulso_rsi", [])[-16:]),
            "version_mapa": self.version_mapa,
            "mapa": "".join(str(t) for fila in self.mapa for t in fila),
            "elevacion": self.elevacion,
            "biomas": self.biomas,
            "rios": self.rios,
            "comida": self.comida,
            "en_hambruna": self._en_hambruna,
            "caminos": [list(p) for p in self.caminos],
            "caravanas": self.caravanas,
            "fertilidad": self.fertilidad,
            "agentes": [asdict(a) for a in self.agentes if a.vivo],
            "edificios": [asdict(e) for e in self.edificios],
            "cadena": self._cadena,
            "proximo_mutacion_tick": self._proximo_mutacion_tick,
            "event_engine": self.event_engine.to_dict(),
            "estacion_anomala": getattr(self, "estacion_anomala", ""),
            "estacion_anomala_hasta": int(getattr(self, "estacion_anomala_hasta", 0)),
            "transformaciones_mapa": getattr(self, "transformaciones_mapa", []),
            "minerales_mapa": getattr(self, "minerales_mapa", {}),
            "zonas_reconstruccion": getattr(self, "zonas_reconstruccion", []),
            "clanes": {k: asdict(v) for k, v in getattr(self, "clanes", {}).items()},
            "mercado": getattr(self, "mercado", {}),
            "mitos": getattr(self, "mitos", []),
            "subsuelo": getattr(self, "subsuelo", []),
            "subsuelo_descubierto": getattr(self, "subsuelo_descubierto", []),
            "accesos_subsuelo": getattr(self, "accesos_subsuelo", []),
            "asentamientos_sub": getattr(self, "asentamientos_sub", []),
            "criaturas_sub": getattr(self, "criaturas_sub", []),
            "version_subsuelo": int(getattr(self, "version_subsuelo", 0)),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Mundo":
        det = bool(d.get("determinista", False))
        m = cls(semilla=d.get("semilla"), determinista=det)
        m.arquetipo_mapa = d.get("arquetipo_mapa", m.arquetipo_mapa)
        m.tick = int(d.get("tick", 0))
        m.next_id = int(d.get("next_id", 1))
        m.next_criatura = int(d.get("next_criatura", 1))
        m._next_caravana = int(d.get("next_caravana", 1))
        m.nacimientos = int(d.get("nacimientos", 0))
        m.muertes = int(d.get("muertes", 0))
        m.guerras = int(d.get("guerras", 0))
        m.edades_doradas = int(d.get("edades_doradas", 0))
        m.inventos = list(d.get("inventos", []))
        m.leyes = [_cerrar_frase(l) for l in d.get("leyes", [])]
        m.leyes_activas = list(d.get("leyes_activas", []))
        for l in m.leyes_activas:
            l["texto"] = _cerrar_frase(l.get("texto", ""))
        m.maravillas = set(d.get("maravillas", []))
        m.oficios_extra = list(d.get("oficios_extra", []))
        m.gremios = list(d.get("gremios", []))
        m.lugares = list(d.get("lugares", []))
        m.intervenciones = int(d.get("intervenciones", 0))
        m.civilizacion = int(d.get("civilizacion", 1))
        m.anio_inicio_civ = int(d.get("anio_inicio_civ", 0))
        m.ruinas = int(d.get("ruinas", 0))
        m.destruidas = int(d.get("destruidas", 0))
        m.reconstruidas = int(d.get("reconstruidas", 0))
        m.sanacion = float(d.get("sanacion", 0.0))
        m.fecundidad = float(d.get("fecundidad", 1.0))
        m.caos = float(d.get("caos", cfg.CAOS_INICIAL))
        m.estabilidad = float(d.get("estabilidad", 74.0))
        m.cultura = float(d.get("cultura", 15.0))
        if isinstance(d.get("recursos"), dict):
            m.recursos.update(d["recursos"])
        m.clima = d.get("clima", "despejado")
        m.clima_hasta = int(d.get("clima_hasta", 0))
        m.lider_id = int(d.get("lider_id", -1))
        m.lideres = list(d.get("lideres", []))
        m.leyendas = list(d.get("leyendas", []))
        m.civilizaciones = list(d.get("civilizaciones", []))
        m.visitantes = list(d.get("visitantes", []))
        m.marcas_planares = list(d.get("marcas_planares", []))
        m.objetos_mundo = [dict(o) for o in (d.get("objetos_mundo") or [])]
        m.interacciones = []
        m._obj_seq = int(d.get("obj_seq", 1))
        m._ultimo_desastre_tick = int(d.get("ultimo_desastre_tick", -999))
        m._ultimo_visitante_tick = int(d.get("ultimo_visitante_tick", -999))
        m.pico_poblacion = int(d.get("pico_poblacion", 0))
        m.pico_obras = int(d.get("pico_obras", 0))
        m.presagios = list(d.get("presagios", []))
        m.edades_al_morir = list(d.get("edades_al_morir", []))
        m.tipos_obra = dict(d.get("tipos_obra", {}))
        m.fenomenos = list(d.get("fenomenos", []))
        m.especies = dict(d.get("especies", {}))
        m.nombres_edad = {int(k): v for k, v in d.get("nombres_edad", {}).items()}
        m.version_mapa = int(d.get("version_mapa", 0))

        plano = d.get("mapa")
        migro_expandido = False
        ox, oy = 0, 0
        if plano and len(plano) == cfg.MAP_W * cfg.MAP_H:
            m.mapa = [[int(plano[y * cfg.MAP_W + x]) for x in range(cfg.MAP_W)] for y in range(cfg.MAP_H)]
            if d.get("elevacion") and len(d["elevacion"]) == cfg.MAP_H:
                m.elevacion = d["elevacion"]
            if d.get("biomas") and len(d["biomas"]) == cfg.MAP_H:
                m.biomas = d["biomas"]
            if d.get("rios"):
                m.rios = d["rios"]
            if d.get("fertilidad") and len(d["fertilidad"]) == cfg.MAP_H:
                m.fertilidad = d["fertilidad"]
        elif plano and len(plano) == 64 * 40 and (cfg.MAP_W, cfg.MAP_H) == (96, 60):
            # Migración sin pérdidas de mapa histórico 64x40 -> 96x60 centrado con océanos e islas nuevas
            migro_expandido = True
            ox, oy = 16, 10
            old_w, old_h = 64, 40
            rr_mig = random.Random((m.semilla or 42) ^ 0x966000)
            nuevo_mapa = [[AGUA for _ in range(cfg.MAP_W)] for _ in range(cfg.MAP_H)]
            nueva_elev = [[0.08 for _ in range(cfg.MAP_W)] for _ in range(cfg.MAP_H)]
            nuevo_bioma = [["oceano" for _ in range(cfg.MAP_W)] for _ in range(cfg.MAP_H)]
            nueva_fert = [[0.5 for _ in range(cfg.MAP_W)] for _ in range(cfg.MAP_H)]
            old_el = d.get("elevacion")
            old_bi = d.get("biomas")
            old_fe = d.get("fertilidad")
            for y in range(old_h):
                for x in range(old_w):
                    nuevo_mapa[y + oy][x + ox] = int(plano[y * old_w + x])
                    if old_el and len(old_el) == old_h and len(old_el[y]) == old_w:
                        nueva_elev[y + oy][x + ox] = old_el[y][x]
                    if old_bi and len(old_bi) == old_h and len(old_bi[y]) == old_w:
                        nuevo_bioma[y + oy][x + ox] = old_bi[y][x]
                    if old_fe and len(old_fe) == old_h and len(old_fe[y]) == old_w:
                        nueva_fert[y + oy][x + ox] = old_fe[y][x]
            # Sembrar archipiélagos exteriores y cordilleras minerales en el mar expandido
            islas = [(8, 12), (87, 14), (10, 48), (85, 46), (48, 4), (48, 55)]
            for ix, iy in islas:
                rad = rr_mig.randint(3, 5)
                for yy in range(max(1, iy - rad), min(cfg.MAP_H - 1, iy + rad + 1)):
                    for xx in range(max(1, ix - rad), min(cfg.MAP_W - 1, ix + rad + 1)):
                        dist = math.hypot(xx - ix, yy - iy)
                        if dist <= rad - 0.6:
                            if dist < 1.5 and rr_mig.random() < 0.7:
                                nuevo_mapa[yy][xx] = MONTANA
                                nueva_elev[yy][xx] = 0.86
                            elif rr_mig.random() < 0.45:
                                nuevo_mapa[yy][xx] = BOSQUE
                                nueva_elev[yy][xx] = 0.52
                            else:
                                nuevo_mapa[yy][xx] = PASTO
                                nueva_elev[yy][xx] = 0.42
                            nueva_fert[yy][xx] = 1.0
                        elif dist <= rad + 0.15 and nuevo_mapa[yy][xx] == AGUA:
                            nuevo_mapa[yy][xx] = ARENA
                            nueva_elev[yy][xx] = 0.24
            m.mapa = nuevo_mapa
            m.elevacion = nueva_elev
            m.biomas = nuevo_bioma
            m.fertilidad = nueva_fert
            if d.get("rios"):
                m.rios = [[[round(float(px) + ox, 2), round(float(py) + oy, 2)] for px, py in rio] for rio in d["rios"]]
            for l in m.lugares:
                if "x" in l and "y" in l:
                    l["x"] = int(l["x"]) + ox
                    l["y"] = int(l["y"]) + oy
            for v in m.visitantes:
                for kx, ky in (("x", "y"), ("tx", "ty")):
                    if kx in v and ky in v:
                        v[kx] = float(v[kx]) + ox
                        v[ky] = float(v[ky]) + oy
            for mp in m.marcas_planares:
                if "x" in mp and "y" in mp:
                    mp["x"] = float(mp["x"]) + ox
                    mp["y"] = float(mp["y"]) + oy
            for ob in m.objetos_mundo:
                for kx, ky in (("x", "y"), ("tx", "ty")):
                    if kx in ob and ky in ob:
                        ob[kx] = float(ob[kx]) + ox
                        ob[ky] = float(ob[ky]) + oy
            m.version_mapa += 1

        m.comida = float(d.get("comida", 24.0))
        m._en_hambruna = bool(d.get("en_hambruna", False))
        m.caminos = {(int(p[0]) + ox, int(p[1]) + oy) for p in d.get("caminos", [])}
        m._region_de_mapa = -1
        m._actualizar_red_vial()
        m.caravanas = list(d.get("caravanas", []))
        if migro_expandido:
            for c in m.caravanas:
                for kx, ky in (("x", "y"), ("tx", "ty")):
                    if kx in c and ky in c:
                        c[kx] = float(c[kx]) + ox
                        c[ky] = float(c[ky]) + oy
        m.facciones = {}
        for k, fv in (d.get("facciones") or {}).items():
            m.facciones[k] = desde_dict(Faccion, fv)
        if not m.facciones:
            m._crear_faccion(FACCION_INICIAL)
        m.reliquias = [desde_dict(Reliquia, r) for r in d.get("reliquias", [])]
        m.vectores = [desde_dict(VectorVisual, v) for v in d.get("vectores", [])]
        m.criaturas = [desde_dict(Criatura, c) for c in d.get("criaturas", [])]
        m.agentes = [desde_dict(Agente, a) for a in d.get("agentes", [])]
        if migro_expandido:
            for r in m.reliquias:
                r.x += ox; r.y += oy
            for vec in m.vectores:
                vec.x1 += ox; vec.y1 += oy; vec.x2 += ox; vec.y2 += oy
            for c in m.criaturas:
                c.x += ox; c.y += oy; c.tx += ox; c.ty += oy
            for ag in m.agentes:
                ag.x += ox; ag.y += oy; ag.tx += ox; ag.ty += oy
                if ag.ruta:
                    ag.ruta = [[float(px) + ox, float(py) + oy] for px, py in ag.ruta]
        for ag in m.agentes:
            if ag.intelecto == 48.0 and ag.edad > 5 and ag.nivel_cognitivo == "practico":
                _cognition.inicializar_intelecto_agente(ag, m.rng)
        m.intelecto_medio = round(
            sum(a.intelecto for a in m.vivos) / max(1, len(m.vivos)), 1
        ) if m.vivos else 48.0
        m.perfil_cognitivo = _cognition.perfil_civilizacion(m.intelecto_medio, m.caos)
        m.edificios = [desde_dict(Edificio, e) for e in d.get("edificios", [])]
        if migro_expandido:
            for ed in m.edificios:
                ed.x += ox; ed.y += oy
        m._cadena = list(d.get("cadena", []))
        m._proximo_mutacion_tick = int(d.get("proximo_mutacion_tick", m.tick + cfg.EVENTO_MUTAR_CADA))
        m.event_engine = EventGenesisEngine.from_dict(d.get("event_engine"))
        if migro_expandido:
            for arco in m.event_engine.arcos:
                arco.x += ox; arco.y += oy
        m.eventos = []
        if not m.agentes:
            m._poblar()
        m.saber_civilizacion = float(d.get("saber_civilizacion", 0.0))
        m.rsi = float(d.get("rsi", 50.0))
        m._pulso_rsi = [float(x) for x in (d.get("pulso_rsi") or [])][-16:]
        if "edad_alcanzada" in d:
            m.edad_alcanzada = int(d["edad_alcanzada"])
            m._ticks_bajo_umbral = int(d.get("ticks_bajo_umbral", 0))
        else:
            m.edad_alcanzada = m._indice_edad_crudo()
        # --- Restaurar / hidratar subsistemas v7.0 ---
        m.estacion_anomala = str(d.get("estacion_anomala", "") or "")
        m.estacion_anomala_hasta = int(d.get("estacion_anomala_hasta", 0) or 0)
        m.transformaciones_mapa = list(d.get("transformaciones_mapa") or [])
        m.minerales_mapa = dict(d.get("minerales_mapa") or {})
        m.zonas_reconstruccion = list(d.get("zonas_reconstruccion") or [])
        m.clanes = {k: desde_dict(Clan, v) for k, v in (d.get("clanes") or {}).items()}
        m.mercado = dict(d.get("mercado") or {})
        m.mitos = list(d.get("mitos") or [])
        if d.get("subsuelo") and len(d["subsuelo"]) == cfg.MAP_H:
            m.subsuelo = d["subsuelo"]
            m.subsuelo_descubierto = d.get("subsuelo_descubierto") or [[0] * cfg.MAP_W for _ in range(cfg.MAP_H)]
            m.accesos_subsuelo = list(d.get("accesos_subsuelo") or [])
            m.asentamientos_sub = list(d.get("asentamientos_sub") or [])
            m.criaturas_sub = list(d.get("criaturas_sub") or [])
            m.version_subsuelo = int(d.get("version_subsuelo", 0))
        else:
            _underground.inicializar_subsuelo(m, forzar=True)
        _ecology.asignar_minerales_montanas(m, forzar=not bool(m.minerales_mapa))
        _architecture.hidratar_edificios_existentes(m)
        _clans_economy.asegurar_clanes(m)
        _genetics.hidratar_genomas_existentes(m)
        _genetics.asegurar_fauna_marina(m)
        m._sincronizar_biomas(forzar=True)
        if not m.objetos_mundo:
            _wobj.asegurar_y_mover_objetos(m)
        _politics.enriquecer_ciudades(m)
        return m
