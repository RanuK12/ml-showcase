"""El Hacedor aprende de sus propias intervenciones (v4 — puntuación acotada).

Corrige el bug de v3 donde pasar de 0 a 10 ruinas generaba -7.0 y envenenaba
las 20 acciones del Demiurgo a puntajes negativos perpetuos. Ahora cada métrica
se normaliza con `math.tanh` contra escalas estables y acotadas en [-1, +1].
"""
from __future__ import annotations

import math
from typing import Any

PESOS = {
    "poblacion": 0.90,
    "en_pie": 0.55,
    "felicidad": 0.45,
    "devocion": 0.25,
    "saber": 0.40,
    "cultura": 0.30,
    "estabilidad": 0.30,
    "ruinas": -0.45,
}

ESCALAS_MIN = {
    "poblacion": 12.0,
    "en_pie": 10.0,
    "felicidad": 25.0,
    "devocion": 25.0,
    "saber": 40.0,
    "cultura": 25.0,
    "estabilidad": 25.0,
    "ruinas": 12.0,   # piso estable: pasar de 0 a 4 ruinas no destruye el puntaje
}

ESPERA = 120


def salud(snap: dict[str, Any]) -> dict[str, float]:
    edis = snap.get("edificios", [])
    ruinas = sum(1 for e in edis if e.get("t") == "ruina")
    return {
        "poblacion": float(snap.get("poblacion", 0)),
        "en_pie": float(len(edis) - ruinas),
        "felicidad": float(snap.get("felicidad", 50)),
        "devocion": float(snap.get("devocion", 50)),
        "saber": float(snap.get("saber_absoluto", 0)),
        "cultura": float(snap.get("cultura", 0)),
        "estabilidad": float(snap.get("estabilidad", 70)),
        "ruinas": float(ruinas),
    }


def puntaje(antes: dict[str, float], despues: dict[str, float]) -> float:
    """Cambio acotado y equilibrado en [-1.0, +1.0]. Positivo = la acción ayudó."""
    total = 0.0
    peso_norm = sum(abs(p) for p in PESOS.values())
    for clave, peso in PESOS.items():
        a = antes.get(clave, 0.0)
        b = despues.get(clave, 0.0)
        base = max(ESCALAS_MIN.get(clave, 10.0), abs(a))
        rel = math.tanh((b - a) / base * 2.0)
        total += peso * rel
    return round(max(-1.0, min(1.0, total / max(1.0, peso_norm * 0.65))), 4)


class Libreta:
    """Memoria persistente en SQLite de qué acciones le sirven a ESTE mundo."""

    ESQUEMA = """
    CREATE TABLE IF NOT EXISTS aprendizaje (
        accion  TEXT PRIMARY KEY,
        veces   INTEGER NOT NULL DEFAULT 0,
        suma    REAL    NOT NULL DEFAULT 0,
        ema     REAL    NOT NULL DEFAULT 0
    );
    """

    def __init__(self, store):
        self.store = store
        with store._lock:
            store._con.executescript(self.ESQUEMA)
            cols = {r[1] for r in store._con.execute("PRAGMA table_info(aprendizaje)").fetchall()}
            if "ema" not in cols:
                store._con.execute("ALTER TABLE aprendizaje ADD COLUMN ema REAL NOT NULL DEFAULT 0")
                store._con.execute("UPDATE aprendizaje SET ema = CASE WHEN veces > 0 THEN suma / veces ELSE 0 END")
            store._con.commit()
        self._pendientes: list[dict[str, Any]] = []

    def anotar_intervencion(
        self, acciones: list[str], snap: dict[str, Any], tick: int
    ) -> None:
        if not acciones:
            return
        self._pendientes.append({
            "acciones": list(acciones),
            "antes": salud(snap),
            "juzgar_en": tick + ESPERA,
        })
        if len(self._pendientes) > 32:
            self._pendientes = self._pendientes[-32:]

    def cerrar_si_toca(self, snap: dict[str, Any], tick: int) -> list[tuple[str, float]]:
        if not self._pendientes:
            return []
        listos = [p for p in self._pendientes if tick >= p["juzgar_en"]]
        if not listos:
            return []
        self._pendientes = [p for p in self._pendientes if tick < p["juzgar_en"]]
        resultados: list[tuple[str, float]] = []
        actual = salud(snap)
        for p in listos:
            nota = puntaje(p["antes"], actual)
            for accion in p["acciones"]:
                self._sumar(accion, nota)
                resultados.append((accion, nota))
        return resultados

    def _sumar(self, accion: str, nota: float, alpha: float = 0.14) -> None:
        with self.store._lock:
            row = self.store._con.execute(
                "SELECT veces, suma, ema FROM aprendizaje WHERE accion = ?", (accion,)
            ).fetchone()
            if row is None:
                self.store._con.execute(
                    "INSERT INTO aprendizaje (accion, veces, suma, ema) VALUES (?, 1, ?, ?)",
                    (accion, nota, nota),
                )
            else:
                prev_ema = float(row["ema"]) if row["ema"] is not None else (float(row["suma"]) / max(1, int(row["veces"])))
                nuevo_ema = round((1.0 - alpha) * prev_ema + alpha * nota, 4)
                self.store._con.execute(
                    "UPDATE aprendizaje SET veces = veces + 1, suma = suma + ?, ema = ? WHERE accion = ?",
                    (nota, nuevo_ema, accion),
                )
            self.store._con.commit()

    def aprendido(self) -> dict[str, dict[str, float]]:
        with self.store._lock:
            filas = self.store._con.execute(
                "SELECT accion, veces, suma, ema FROM aprendizaje"
            ).fetchall()
        out = {}
        for f in filas:
            if not f["veces"]:
                continue
            media_hist = f["suma"] / f["veces"]
            ema = float(f["ema"]) if f["ema"] is not None else media_hist
            # Mezcla adaptativa: 65% EMA reciente + 35% histórico para que el aprendizaje evolucione con los siglos
            efectiva = round(0.65 * ema + 0.35 * media_hist, 4)
            out[f["accion"]] = {
                "veces": f["veces"],
                "media": efectiva,
                "ema": round(ema, 4),
                "historico": round(media_hist, 4),
            }
        return out

    def sesgos(self, minimo_veces: int = 3, rsi: float = 50.0) -> dict[str, float]:
        salida: dict[str, float] = {}
        restauradoras = {"bendecir", "restaurar", "iluminar", "multiplicar", "crear_estructura", "expandir_ciudad"}
        disruptivas = {"catastrofe", "castigar", "crear_fenomeno"}
        innovadoras = {"inventar", "crear_maravilla", "promulgar_ley_avanzada", "crear_criatura", "nuevo_oficio"}
        for accion, d in self.aprendido().items():
            if d["veces"] < minimo_veces:
                continue
            mult = 1.0 + d["media"] * 1.45
            if rsi < 32.0:
                if accion in restauradoras:
                    mult *= 1.35
                elif accion in disruptivas:
                    mult *= 0.45
            elif rsi > 72.0:
                if accion in innovadoras:
                    mult *= 1.25
            salida[accion] = round(max(0.35, min(2.2, mult)), 3)
        return salida

    def resumen(self, top: int = 6) -> str:
        d = self.aprendido()
        if not d:
            return "El Hacedor todavía está observando cómo reacciona este mundo."
        ordenado = sorted(d.items(), key=lambda kv: -kv[1]["media"])
        mejores = [x for x in ordenado[:3] if x[1]["media"] > 0.02]
        peores = [x for x in ordenado[::-1][:3] if x[1]["media"] < -0.02]
        partes = []
        if mejores:
            partes.append(
                "le funciona: "
                + ", ".join(f"{a} ({v['media']:+.2f} en {v['veces']})" for a, v in mejores)
            )
        if peores:
            partes.append(
                "le sale mal: "
                + ", ".join(f"{a} ({v['media']:+.2f})" for a, v in peores)
            )
        return " · ".join(partes) or "Resultados equilibrados hasta ahora."
