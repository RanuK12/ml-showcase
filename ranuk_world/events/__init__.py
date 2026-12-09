"""Motor de eventos combinatorios, arcos narrativos y auto-generación de Mundo Ranuk v4."""
from .blueprints import (
    DOMINIOS,
    blueprints_semilla,
    combinaciones_teoricas,
    sintetizar_evento_combinatorio,
)
from .genesis import EventGenesisEngine
from .resolver import aplicar_evento_al_mundo

__all__ = [
    "DOMINIOS",
    "EventGenesisEngine",
    "aplicar_evento_al_mundo",
    "blueprints_semilla",
    "combinaciones_teoricas",
    "sintetizar_evento_combinatorio",
]
