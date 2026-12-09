"""Motor de Entropía Real para Mundo Ranuk v4.

En ejecución viva usa entropía criptográfica del sistema operativo (SystemRandom
+ mezcla temporal de alta resolución), rompiendo cualquier determinismo entre
corridas o reinicios. Solo si un test solicita explícitamente `determinista=True`
con una semilla fija se usa `random.Random(semilla)`.
"""
from __future__ import annotations

import hashlib
import os
import random
import time
from typing import Any, Sequence


class EntropyEngine:
    """Interfaz compatible con `random.Random`, no-determinista por defecto."""

    def __init__(self, semilla: int | None = None, determinista: bool = False):
        self.determinista = bool(determinista and semilla is not None)
        self.semilla = semilla
        if self.determinista:
            self._rng: random.Random = random.Random(semilla)
        else:
            self._rng = random.SystemRandom()
        self.entropy_draws = 0

    def _draw_mark(self) -> None:
        self.entropy_draws += 1

    def random(self) -> float:
        self._draw_mark()
        return self._rng.random()

    def uniform(self, a: float, b: float) -> float:
        self._draw_mark()
        return self._rng.uniform(a, b)

    def gauss(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        self._draw_mark()
        # SystemRandom también hereda gauss de Random
        return self._rng.gauss(mu, sigma)

    def randint(self, a: int, b: int) -> int:
        self._draw_mark()
        return self._rng.randint(a, b)

    def randrange(self, start: int, stop: int | None = None, step: int = 1) -> int:
        self._draw_mark()
        if stop is None:
            return self._rng.randrange(start)
        return self._rng.randrange(start, stop, step)

    def choice(self, seq: Sequence[Any]) -> Any:
        self._draw_mark()
        return self._rng.choice(seq)

    def choices(
        self,
        population: Sequence[Any],
        weights: Sequence[float] | None = None,
        *,
        cum_weights: Sequence[float] | None = None,
        k: int = 1,
    ) -> list[Any]:
        self._draw_mark()
        return self._rng.choices(population, weights=weights, cum_weights=cum_weights, k=k)

    def sample(self, population: Sequence[Any], k: int) -> list[Any]:
        self._draw_mark()
        return self._rng.sample(population, k)

    def shuffle(self, x: list[Any]) -> None:
        self._draw_mark()
        self._rng.shuffle(x)

    def chance(self, p: float, chaos_boost: float = 0.0) -> bool:
        """Lanza un dado con probabilidad modulada por el caos del mundo."""
        eff = max(0.0, min(1.0, p * (1.0 + chaos_boost)))
        return self.random() < eff

    def chaos_pulse(self, nivel_caos: float = 0.5) -> float:
        """Devuelve un pulso no-determinista [-1.0, +1.0] con colas pesadas (cisnes negros)."""
        if self.determinista:
            u = self.random()
        else:
            # Mezcla entropía real de /dev/urandom + reloj en nanosegundos
            raw = os.urandom(16) + time.time_ns().to_bytes(16, "little", signed=False)
            h = hashlib.blake2b(raw, digest_size=8).digest()
            u = int.from_bytes(h, "big") / float(1 << 64)
            self._draw_mark()
        # Distribución de cola pesada para que ocurran sorpresas genuinas
        centrado = (u * 2.0) - 1.0
        signo = -1.0 if centrado < 0 else 1.0
        mag = abs(centrado) ** max(0.35, 1.4 - nivel_caos * 0.85)
        return round(signo * mag, 4)

    def fork_child(self) -> "EntropyEngine":
        """Crea un motor independiente para forks cuánticos."""
        if self.determinista:
            return EntropyEngine(semilla=self.randrange(1 << 30), determinista=True)
        return EntropyEngine(semilla=None, determinista=False)
