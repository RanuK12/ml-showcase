"""Modelos de datos de Mundo Ranuk v4.

Todos los dataclasses toleran evolución de esquema mediante `desde_dict()` para
que ningún cambio de atributos rompa jamás un guardado en SQLite.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any


def desde_dict(cls, datos: dict[str, Any]):
    """Construye un dataclass ignorando claves sobrantes y aceptando defaults."""
    validos = {f.name for f in fields(cls)}
    filtrado = {k: v for k, v in (datos or {}).items() if k in validos}
    return cls(**filtrado)


@dataclass
class Agente:
    id: int
    nombre: str
    x: float
    y: float
    tx: float
    ty: float
    oficio: str
    faccion: str
    linaje: str = ""
    ciudad: str = ""
    edad: int = 0
    esperanza_propia: int = 62
    energia: float = 82.0
    salud: float = 95.0
    felicidad: float = 65.0
    fe: float = 52.0
    ambicion: float = 50.0
    curiosidad: float = 50.0
    excentricidad: float = 20.0   # propensión a gestas extrañas/absurdas
    carisma: float = 45.0
    riqueza: float = 10.0
    conocimiento: float = 6.0
    vivo: bool = True
    accion: str = ""
    estado_animo: str = "sereno"  # sereno, euforico, inquieto, inspirado, delirante, furioso
    pensamiento: str = ""         # micro-narrativa viva en inspector/globo
    ruta: list = field(default_factory=list)
    paso_ruta: int = 0
    idle_ticks: int = 0
    leyenda: str = ""
    obro: bool = False
    lidero_desde: int = -1
    tono: int = 180
    rasgo: str = ""
    rasgos: list[str] = field(default_factory=list)
    relaciones: dict[str, dict[str, Any]] = field(default_factory=dict)  # str(id) -> {tipo, peso, nombre}
    memorias: list[str] = field(default_factory=list)
    reliquia: str = ""
    intelecto: float = 48.0
    nivel_cognitivo: str = "practico"
    clan: str = ""
    genoma: dict[str, Any] = field(default_factory=dict)

    def recordar(self, hecho: str) -> None:
        if not hecho:
            return
        self.memorias.append(hecho[:120])
        if len(self.memorias) > 10:
            self.memorias = self.memorias[-10:]


@dataclass
class Edificio:
    tipo: str
    x: int
    y: int
    tick: int
    ciudad: str = ""
    nivel: int = 1
    estilo: str = ""
    integridad: float = 100.0
    condicion: str = "impecable"  # impecable | envejecido | desgastado | deteriorado | en_obra
    patina: str = ""              # "" | musgoso | enredaderas | ceniciento | cristalino | dorado | encantado | torcido | renacido | en_obra
    anio_creacion: int = 0
    clan_constructor: str = ""


@dataclass
class Criatura:
    id: int
    especie: str
    x: float
    y: float
    tx: float
    ty: float
    edad: int = 0
    vivo: bool = True
    mutacion: str = ""
    sexo: str = "M"
    genoma: dict[str, Any] = field(default_factory=dict)
    generacion: int = 1
    marina: bool = False


@dataclass
class Clan:
    nombre: str
    tipo: str = "linaje"  # linaje | constructores | mercaderes | pescadores | cazadores | mineros | culto_raro | sabios
    ciudad: str = ""
    color: str = "#64c8f0"
    emblema: str = "🛡️"
    caracter: str = ""
    cohesion: float = 65.0
    riqueza: float = 25.0
    fundado_anio: int = 0
    rivales: list[str] = field(default_factory=list)
    aliados: list[str] = field(default_factory=list)
    hazanas: int = 0


@dataclass
class Faccion:
    nombre: str
    ideologia: str = "teocratica"
    proposito: str = ""
    color: str = "#e8b856"
    emblema: str = "sol"
    fundada_anio: int = 0
    relaciones: dict[str, int] = field(default_factory=dict)   # nombre -> -100..+100
    tratados: dict[str, str] = field(default_factory=dict)     # nombre -> alianza|guerra|comercio|tregua
    influencia: float = 20.0
    lema: str = ""


@dataclass
class Reliquia:
    id: str
    nombre: str
    tipo: str               # artefacto, grimorio, semilla, instrumento, paradoja, talisman
    efecto_sobre: str
    signo: int              # +1 / -1
    fuerza: int
    origen: str
    ubicacion: str          # ciudad o portador
    x: float = 0.0
    y: float = 0.0
    creada_anio: int = 0
    rareza: str = "rara"    # rara, mitica, absurda, cosmica
    color: str = "#e8b856"


@dataclass
class ArcoNarrativo:
    id: str
    titulo: str
    dominio: str
    logica: str             # logica | extranha | absurda | cosmica
    etapa: int = 1
    max_etapas: int = 4
    estado: str = "activo"  # activo | resuelto | mutado
    ciudad_foco: str = ""
    faccion_foco: str = ""
    protagonista: str = ""
    x: float = 32.0
    y: float = 20.0
    color: str = "#9b7dff"
    proximo_tick: int = 0
    tension: float = 0.5
    historial: list[str] = field(default_factory=list)
    blueprint_origen: str = ""


@dataclass
class VectorVisual:
    """Vector vivo renderizado sobre el mapa (flujos, arcos, ondas, grietas)."""
    id: str
    tipo: str               # comercio | guerra | alianza | migracion | anomalia | milagro | absurdo | onda | catastrofe | arco
    x1: float
    y1: float
    x2: float
    y2: float
    color: str = "#e8b856"
    etiqueta: str = ""
    intensidad: float = 1.0
    creado_tick: int = 0
    expira_tick: int = 0
    estilo: str = "arco"    # arco | rayo | onda | grieta | espiral | estela


@dataclass
class EventBlueprint:
    """Genoma de un arquetipo de evento: puede ejecutarse, cruzarse y mutar."""
    id: str
    nombre: str
    dominio: str            # geologia, clima, sociedad, politica, economia, ecologia, cultura, ciencia, paradoja, absurdo, cosmos, mito
    logica: str             # logica | extranha | absurda | cosmica
    peso: float = 1.0
    importancia: int = 55   # 0..100 (determina prominencia y envío a Telegram)
    color: str = "#e8b856"
    icono: str = "spark"
    vector_tipo: str = "onda"
    plantillas: list[str] = field(default_factory=list)
    titulares: list[str] = field(default_factory=list)
    efectos: list[dict[str, Any]] = field(default_factory=list)
    cadena_posible: list[str] = field(default_factory=list)
    puede_iniciar_arco: bool = False
    generacion: int = 0     # 0 = semilla base, >=1 = inventado/mutado por el propio mundo
    padres: list[str] = field(default_factory=list)
    creado_en_anio: int = 0
    veces_disparado: int = 0
    origen: str = "nucleo"  # nucleo | mutacion | cruce | contexto | llm

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
