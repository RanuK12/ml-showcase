"""Motor de Simulacion Cuantica Monte Carlo para Ranuk World.

Ejecuta cientos de forks profundos del mundo en paralelo para predecir futuros
alternativos: extincion, colapso, estancamiento, crecimiento y edades doradas.
Los resultados alimentan la intuicion preventiva del Demiurgo.

Por defecto usa ProcessPoolExecutor (verdadero paralelismo en Apple Silicon).
Se puede forzar ThreadPoolExecutor con la variable RANUK_QUANTUM_POOL=thread.
"""
from __future__ import annotations

import multiprocessing
import os
import random
import threading
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from typing import Any

from . import config as cfg
from .rng import EntropyEngine
from .world import Mundo

import sys
import warnings

# Silencia el aviso benigno de semaforos del resource_tracker cuando se cierra
# el pool por SIGTERM mientras los workers aun estan corriendo.
warnings.filterwarnings(
    "ignore",
    message="resource_tracker: There appear to be .* leaked semaphore objects",
    category=UserWarning,
)

# forkserver: mas rapido que spawn y seguro en procesos con hilos (macOS/Linux).
# En un modulo real (-m ranuk_world.server) el forkserver arranca limpio y evita
# el costo de volver a importar/importar el mundo en cada worker.
try:
    _MP_CTX = multiprocessing.get_context("forkserver")
except Exception:
    _MP_CTX = multiprocessing.get_context("spawn")


def _clasificar(m: Mundo, snap_inicial: dict[str, Any]) -> str:
    """Decide en que futuro cayo este fork (compatible tanto con snapshot() como con to_dict())."""
    pob = len(m.vivos)
    edificios = len(m.edificios)
    ruinas = sum(1 for e in m.edificios if e.tipo == "ruina")
    en_pie = edificios - ruinas
    fel = m.felicidad_media
    dev = m.devocion
    est = getattr(m, "estabilidad", 70.0)
    saber = m.saber_absoluto

    ag0 = snap_inicial.get("agentes") or []
    pob0 = snap_inicial.get("poblacion") or len(ag0) or 10
    saber0 = snap_inicial.get("saber_absoluto") or sum(float(a.get("conocimiento", 0)) for a in ag0) or 1.0
    edif0_list = snap_inicial.get("edificios") or []
    edif0 = sum(1 for e in edif0_list if (e.get("tipo") or e.get("t")) != "ruina") or 1

    if pob <= 0:
        return "extincion"
    if pob <= 3 or en_pie <= 1:
        return "colapso"
    if pob < pob0 * 0.78 or en_pie < max(2, edif0 * 0.65) or est < 30.0:
        return "colapso"
    if (fel >= 76 and dev >= 70 and est >= 58 and saber > saber0 * 1.012
            and en_pie > 10 and pob >= pob0 * 0.96 and ruinas <= max(6, en_pie * 0.08)):
        return "edad_dorada"
    if pob > pob0 * 1.04 or (en_pie > edif0 * 1.03 and fel >= 60):
        return "crecimiento"
    return "estancamiento"


def _causas(m: Mundo) -> dict[str, int]:
    """Cuenta eventos significativos que ocurrieron en el fork."""
    conteo: Counter[str] = Counter()
    for ev in m.eventos:
        tipo = ev.get("tipo", "")
        if tipo in ("extincion", "hambruna", "guerra", "peste", "batalla",
                    "destruccion", "colapso", "crisis"):
            conteo[tipo] += 1
        elif tipo.startswith("demiurgo:"):
            conteo[tipo.split(":", 1)[1]] += 1
        elif tipo in ("era", "comercio", "legado", "edad_dorada"):
            conteo[tipo] += 1
    return dict(conteo)


# --- Motor por hilos (simple, comparte GIL) ---

def _correr_fork_thread(base: Mundo, pasos: int, rng_seed: int,
                        snap_inicial: dict[str, Any]) -> tuple[str, dict[str, int]]:
    """Clona el mundo, corre N ticks y devuelve (categoria, causas)."""
    try:
        fork = base.deep_fork()
        fork.rng = EntropyEngine(semilla=rng_seed, determinista=True)
        fork._rutas.clear()
        for _ in range(pasos):
            fork.paso()
        return _clasificar(fork, snap_inicial), _causas(fork)
    except Exception as e:
        print(f"[quantum] fork (thread) fallo: {e}", flush=True)
        return "estancamiento", {}


# --- Motor por procesos (paralelo real en Apple Silicon) ---

_BASE: Mundo | None = None
_PASOS: int = 0
_SNAP0: dict[str, Any] | None = None


def _init_worker(estado_dict: dict[str, Any], pasos: int,
                 snap_inicial: dict[str, Any]) -> None:
    """Carga el mundo base una sola vez por worker."""
    global _BASE, _PASOS, _SNAP0
    try:
        _BASE = Mundo.from_dict(estado_dict)
        _PASOS = pasos
        _SNAP0 = snap_inicial
    except Exception as e:
        print(f"[quantum worker] init error: {e}", flush=True)
        raise


def _correr_fork_process(rng_seed: int) -> tuple[str, dict[str, int]]:
    """Version para worker de proceso: el mundo base ya esta en memoria."""
    if _BASE is None:
        print("[quantum worker] base is None", flush=True)
        return "estancamiento", {}
    try:
        fork = _BASE.deep_fork()
        fork.rng = EntropyEngine(semilla=rng_seed, determinista=True)
        fork._rutas.clear()
        for _ in range(_PASOS):
            fork.paso()
        return _clasificar(fork, _SNAP0 or {}), _causas(fork)
    except Exception as e:
        print(f"[quantum] fork (process) fallo: {e}", flush=True)
        return "estancamiento", {}


class QuantumOracle:
    """Oraculo cuantico: corre N micro-simulaciones en background."""

    def __init__(
        self,
        n_forks: int | None = None,
        pasos_por_fork: int | None = None,
        intervalo: float | None = None,
        workers: int | None = None,
        pool: str | None = None,
    ):
        self.n_forks = n_forks if n_forks is not None else cfg.QUANTUM_FORKS
        self.pasos_por_fork = pasos_por_fork if pasos_por_fork is not None else cfg.QUANTUM_HORIZONTE
        self.intervalo = intervalo if intervalo is not None else cfg.QUANTUM_INTERVALO
        self.workers = workers if workers is not None else cfg.QUANTUM_WORKERS
        self.pool = (pool or os.environ.get("RANUK_QUANTUM_POOL", "thread")).lower()

        self._lock = threading.Lock()
        self._predicciones: dict[str, float] = {
            "extincion": 0.0,
            "colapso": 0.0,
            "estancamiento": 0.0,
            "crecimiento": 0.0,
            "edad_dorada": 0.0,
        }
        self._causa_probable: str = ""
        self._causalidad: dict[str, int] = {}
        self._ultimo_calculo: float = 0.0
        self._ultimo_snap: dict[str, Any] | None = None
        self._corriendo = False
        self._hilo: threading.Thread | None = None
        self._parar = threading.Event()
        self._executor: ProcessPoolExecutor | ThreadPoolExecutor | None = None
        self._executor_lock = threading.Lock()

    def actualizar_snap(self, snap: dict[str, Any]) -> None:
        """Recibe el ultimo snapshot/estado del mundo para el siguiente calculo."""
        with self._lock:
            self._ultimo_snap = snap

    def predicciones(self) -> dict[str, float]:
        """Retorna las probabilidades actuales de cada futuro."""
        with self._lock:
            return dict(self._predicciones)

    def causalidad(self) -> dict[str, Any]:
        """Retorna la causa probable y la matriz de causalidad."""
        with self._lock:
            return {
                "causa_probable": self._causa_probable,
                "causalidad": dict(self._causalidad),
            }

    def _calcular_thread(self, base: Mundo, snap: dict[str, Any]) -> None:
        """Corre los forks en hilos (la opcion simple)."""
        conteo: Counter[str] = Counter({
            "extincion": 0, "colapso": 0, "estancamiento": 0,
            "crecimiento": 0, "edad_dorada": 0,
        })
        causas_totales: Counter[str] = Counter()
        rng_base = random.Random()
        completados = 0

        with ThreadPoolExecutor(max_workers=max(1, self.workers)) as pool:
            futuros = [
                pool.submit(_correr_fork_thread, base, self.pasos_por_fork,
                            rng_base.randrange(1 << 30), snap)
                for _ in range(self.n_forks)
            ]
            for fut in as_completed(futuros):
                try:
                    categoria, causas = fut.result()
                except Exception as e:
                    print(f"[quantum] error recogiendo fork: {e}", flush=True)
                    continue
                conteo[categoria] = conteo.get(categoria, 0) + 1
                causas_totales.update(causas)
                completados += 1

        print(f"[quantum] forks completados={completados}/{self.n_forks}", flush=True)
        self._guardar_resultados(conteo, causas_totales, completados)

    def _calcular_process(self, snap: dict[str, Any]) -> None:
        """Corre los forks en procesos worker (paralelismo real)."""
        conteo: Counter[str] = Counter({
            "extincion": 0, "colapso": 0, "estancamiento": 0,
            "crecimiento": 0, "edad_dorada": 0,
        })
        causas_totales: Counter[str] = Counter()
        rng_base = random.Random()
        completados = 0

        # chunksize: cada worker recibe varias semillas seguidas, reduciendo overhead
        chunksize = max(1, self.n_forks // (max(1, self.workers) * 8))
        semillas = [rng_base.randrange(1 << 30) for _ in range(self.n_forks)]

        pool = ProcessPoolExecutor(
            max_workers=max(1, self.workers),
            initializer=_init_worker,
            initargs=(snap, self.pasos_por_fork, snap),
            mp_context=_MP_CTX,
        )
        with self._executor_lock:
            self._executor = pool
        try:
            for categoria, causas in pool.map(
                _correr_fork_process, semillas, chunksize=chunksize
            ):
                conteo[categoria] = conteo.get(categoria, 0) + 1
                causas_totales.update(causas)
                completados += 1
        finally:
            with self._executor_lock:
                self._executor = None
            pool.shutdown(wait=False, cancel_futures=True)

        self._guardar_resultados(conteo, causas_totales, completados)

    def _guardar_resultados(self, conteo: Counter[str],
                            causas_totales: Counter[str], completados: int) -> None:
        total = max(1, completados)
        pred = {k: round(v / total, 3) for k, v in conteo.items()}
        causa_probable = ""
        if causas_totales:
            riesgo = pred.get("extincion", 0) + pred.get("colapso", 0)
            negativas = [t for t in causas_totales
                         if t in ("hambruna", "guerra", "peste", "batalla", "destruccion")]
            if negativas and riesgo > 0.25:
                causa_probable = max(negativas, key=lambda t: causas_totales[t])
            else:
                causa_probable = causas_totales.most_common(1)[0][0]

        with self._lock:
            self._predicciones = pred
            self._causa_probable = causa_probable
            self._causalidad = dict(causas_totales)
            self._ultimo_calculo = time.monotonic()

    def _calcular(self, base: Mundo, snap: dict[str, Any]) -> None:
        """Elige el motor segun configuracion."""
        if self.pool == "thread":
            self._calcular_thread(base, snap)
            return
        try:
            self._calcular_process(snap)
        except (BrokenProcessPool, RuntimeError, OSError) as e:
            print(f"[quantum] pool de procesos roto ({e}); usando fallback de hilos",
                  flush=True)
            self.pool = "thread"
            self._calcular_thread(base, snap)

    def _bucle(self) -> None:
        print(f"[quantum] bucle arrancado, intervalo={self.intervalo}, pool={self.pool}", flush=True)
        # Espera breve inicial para recibir el snapshot
        self._parar.wait(2.0)
        while not self._parar.is_set():
            with self._lock:
                snap = self._ultimo_snap
            if snap is not None:
                try:
                    base = Mundo.from_dict(snap)
                    print("[quantum] calculando futuros alternativos...", flush=True)
                    self._calcular(base, snap)
                    print("[quantum] calculo terminado con exito", flush=True)
                except Exception as e:
                    import traceback
                    print(f"[quantum] Error en calculo: {e}", flush=True)
                    traceback.print_exc()
            self._parar.wait(self.intervalo)

    def arrancar(self) -> None:
        """Inicia el hilo de fondo."""
        if self._corriendo:
            return
        self._corriendo = True
        self._hilo = threading.Thread(target=self._bucle, daemon=True, name="quantum_oracle")
        self._hilo.start()

    def parar(self) -> None:
        self._parar.set()
        with self._executor_lock:
            exc = self._executor
            if exc is not None:
                try:
                    exc.shutdown(wait=False, cancel_futures=True)
                except Exception as e:
                    print(f"[quantum] error al cerrar pool: {e}", flush=True)
                self._executor = None
        if self._hilo:
            self._hilo.join(timeout=15)

    def segundos_desde_calculo(self) -> float:
        with self._lock:
            if self._ultimo_calculo == 0:
                return float("inf")
            return time.monotonic() - self._ultimo_calculo

    def sesgos_para_demiurgo(self) -> dict[str, float]:
        """Convierte predicciones en multiplicadores de peso para sugerir_accion()."""
        p = self.predicciones()
        sesgos: dict[str, float] = {}

        riesgo = p.get("extincion", 0) + p.get("colapso", 0) * 0.5
        if riesgo > 0.35:
            sesgos["multiplicar"] = 3.5
            sesgos["restaurar"] = 3.0
            sesgos["iluminar"] = 2.5
            sesgos["catastrofe"] = 0.05
            sesgos["castigar"] = 0.1
            sesgos["promulgar_ley_avanzada"] = 1.8
        elif riesgo > 0.20:
            sesgos["multiplicar"] = 2.0
            sesgos["restaurar"] = 2.0
            sesgos["catastrofe"] = 0.3
            sesgos["promulgar_ley_avanzada"] = 1.4

        esperanza = p.get("edad_dorada", 0) + p.get("crecimiento", 0) * 0.5
        if esperanza > 0.45:
            sesgos["catastrofe"] = sesgos.get("catastrofe", 1.0) * 2.5
            sesgos["crear_criatura"] = 1.8
            sesgos["crear_estructura"] = 1.5
            sesgos["crear_maravilla"] = 2.2
            sesgos["promulgar_ley_avanzada"] = 1.6

        # Antes el oraculo en 100% "estancamiento" no empujaba NADA al Hacedor:
        # el mundo seguia en equilibrio blando (felicidad/fe altas, techo lleno).
        estanc = p.get("estancamiento", 0)
        if estanc > 0.55:
            sesgos["multiplicar"] = max(sesgos.get("multiplicar", 1.0), 2.8)
            sesgos["expandir_ciudad"] = max(sesgos.get("expandir_ciudad", 1.0), 2.6)
            sesgos["fundar_ciudad"] = max(sesgos.get("fundar_ciudad", 1.0), 2.2)
            sesgos["crear_estructura"] = max(sesgos.get("crear_estructura", 1.0), 2.0)
            sesgos["inventar"] = min(sesgos.get("inventar", 1.0), 0.45)
            sesgos["presagio"] = min(sesgos.get("presagio", 1.0), 0.5)
            sesgos["bautizar_lugar"] = min(sesgos.get("bautizar_lugar", 1.0), 0.5)
            if estanc > 0.8:
                sesgos["catastrofe"] = max(sesgos.get("catastrofe", 1.0), 1.8)

        return sesgos


# Instancia global unica compartida por el servidor
oracle = QuantumOracle()
