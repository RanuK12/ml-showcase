"""Configuración de Mundo Ranuk v4 — Simulación Emergente No-Determinista.

Coste de inferencia LLM: 0.00 USD (Ollama local en 127.0.0.1).
"""
from __future__ import annotations

import os

# --- Servidor ---
HOST = os.environ.get("RANUK_WORLD_HOST", "127.0.0.1")
PORT = int(os.environ.get("RANUK_WORLD_PORT", "9000"))

# --- Persistencia ---
DB_PATH = os.path.expanduser(
    os.environ.get(
        "RANUK_WORLD_DB",
        "~/Desktop/Oficina_Ranuk/ranuk_world/ranuk_world_state.db",
    )
)

# --- Simulación ---
MAP_W, MAP_H = 96, 60
TICK_SECONDS = float(os.environ.get("RANUK_WORLD_TICK", "4.5"))
DAYS_PER_YEAR = 24
POP_INICIAL = 14
POP_TECHO_DURO = 300
POP_MAX = POP_TECHO_DURO
AUTOSAVE_CADA = 10  # ticks

# --- Entropía y No-Determinismo ---
# Por defecto el mundo usa entropía real del sistema (SystemRandom + deriva caótica).
NO_DETERMINISTA = os.environ.get("RANUK_WORLD_DETERMINISTA", "0") != "1"
CAOS_INICIAL = float(os.environ.get("RANUK_WORLD_CAOS", "0.48"))  # 0.0 calma .. 1.0 delirio
EVENTO_PROB_BASE = float(os.environ.get("RANUK_WORLD_EVENTO_PROB", "0.28"))  # por tick
EVENTO_MUTAR_CADA = int(os.environ.get("RANUK_WORLD_MUTAR_CADA", "22"))  # crea nuevos eventos solo
ARCO_PROB_BASE = float(os.environ.get("RANUK_WORLD_ARCO_PROB", "0.075"))
MAX_ARCOS_ACTIVOS = 5
MAX_CIUDADES = 20
MAX_FACCIONES = 8
MIN_DIST_CIUDADES = 10

# --- Narrativa local (coste $0.00) ---
OLLAMA_URL = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
MODEL_NARRADOR = os.environ.get("RANUK_WORLD_MODEL", "qwen3:4b")
NARRAR_CADA = int(os.environ.get("RANUK_WORLD_NARRAR_CADA", "6"))
NARRAR_TIMEOUT = 60
NARRAR_MAX_TOKENS = 130

# --- Mitología ---
DIOS = "Emilio"
SOBERANA = "Ranukita"

# --- El Demiurgo / Hacedor (coste $0.00) ---
MODEL_DEMIURGO = os.environ.get("RANUK_WORLD_DEMIURGO", MODEL_NARRADOR)
DEMIURGO_CADA = int(os.environ.get("RANUK_WORLD_DEMIURGO_CADA", "32"))
DEMIURGO_TIMEOUT = 90
DEMIURGO_MAX_TOKENS = 280

# --- Oráculo cuántico (Monte Carlo) ---
QUANTUM_FORKS = int(os.environ.get("RANUK_QUANTUM_FORKS", "24"))
QUANTUM_HORIZONTE = int(os.environ.get("RANUK_QUANTUM_HORIZONTE", "20"))
QUANTUM_INTERVALO = float(os.environ.get("RANUK_QUANTUM_INTERVALO", "90.0"))
QUANTUM_WORKERS = int(os.environ.get("RANUK_QUANTUM_WORKERS", "2"))

# --- Geología viva ---
GEOLOGIA_PROB = float(os.environ.get("RANUK_WORLD_GEOLOGIA_PROB", "0.007"))
EROSION_PROB = float(os.environ.get("RANUK_WORLD_EROSION_PROB", "0.010"))
INUNDACION_PROB = float(os.environ.get("RANUK_WORLD_INUNDACION_PROB", "0.008"))
CADENA_MIN_TICKS = 2
CADENA_MAX_TICKS = 8

# --- Bosque sostenible ---
BOSQUE_MIN_CASILLAS = int(
    os.environ.get("RANUK_WORLD_BOSQUE_MIN", str(int(0.05 * MAP_W * MAP_H)))
)
BOSQUE_NUCLEOS_POR_CICLO = 5

# --- Telegram Hub Proactivo ---
TELEGRAM_ENABLED_DEFAULT = os.environ.get("RANUK_WORLD_TG_AUTO", "1") == "1"
TELEGRAM_MIN_IMPORTANCIA = int(os.environ.get("RANUK_WORLD_TG_MIN_IMP", "84"))
TELEGRAM_COOLDOWN_SECONDS = int(os.environ.get("RANUK_WORLD_TG_COOLDOWN", "600"))
TELEGRAM_CATEGORIAS_DEFAULT = [
    "cosmos", "guerra", "historia", "catastrofe", "paradoja",
    "absurdo", "politica", "mito", "arco", "era", "dios",
    "genesis_evento", "reliquia",
]

# --- Ritmos del mundo (compatibles con bridge_v2.py / Telegram) ---
RITMOS = {
    "congelado": 0.0,   # en pausa
    "lento":    20.0,   # ~180 años/día
    "normal":    4.5,   # ~800 años/día (vivo en pantalla)
    "rapido":    1.5,   # ~2400 años/día
    "turbo":     0.45,  # ~8000 años/día (timelapse)
}
RITMO_MIN, RITMO_MAX = 0.0, 600.0


def anios_por_dia(tick_seconds: float) -> float:
    if tick_seconds <= 0:
        return 0.0
    return 86400.0 / tick_seconds / DAYS_PER_YEAR
