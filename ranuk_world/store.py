"""Persistencia SQLite WAL de Mundo Ranuk v4.

Guarda estado completo del mundo, crónica enriquecida (con importancia, dominio,
lógica y coordenadas), ajustes en caliente, aprendizaje del Hacedor y bitácora
de Telegram. Migra automáticamente esquemas v3 si existiera una DB anterior.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from typing import Any

from . import config as cfg
from .world import Mundo

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS estado (
    id      INTEGER PRIMARY KEY CHECK (id = 1),
    guardado REAL NOT NULL,
    datos   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cronica (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tick        INTEGER NOT NULL,
    anio        INTEGER NOT NULL,
    era         TEXT    NOT NULL,
    tipo        TEXT    NOT NULL,
    texto       TEXT    NOT NULL,
    titular     TEXT,
    creado      REAL    NOT NULL,
    importancia INTEGER NOT NULL DEFAULT 40,
    dominio     TEXT    NOT NULL DEFAULT 'historia',
    logica      TEXT    NOT NULL DEFAULT 'logica',
    x           REAL,
    y           REAL
);
CREATE INDEX IF NOT EXISTS idx_cronica_tick ON cronica(tick);
CREATE INDEX IF NOT EXISTS idx_cronica_imp ON cronica(importancia DESC, id DESC);
CREATE TABLE IF NOT EXISTS ajustes (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS biografias (
    clave     TEXT PRIMARY KEY,
    nombre    TEXT NOT NULL,
    texto     TEXT NOT NULL,
    proveedor TEXT NOT NULL DEFAULT 'archivo',
    anio      INTEGER NOT NULL DEFAULT 0,
    creado    REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS historia_capitulos (
    clave      TEXT PRIMARY KEY,
    siglo      INTEGER NOT NULL,
    anio_ini   INTEGER NOT NULL,
    anio_fin   INTEGER NOT NULL,
    era        TEXT NOT NULL,
    titulo     TEXT NOT NULL,
    resumen    TEXT NOT NULL,
    narrativa  TEXT NOT NULL DEFAULT '',
    proveedor  TEXT NOT NULL DEFAULT 'archivo',
    datos_json TEXT NOT NULL DEFAULT '{}',
    cerrado    INTEGER NOT NULL DEFAULT 0,
    creado     REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_hist_cap_anio ON historia_capitulos(anio_ini ASC);
"""


class Store:
    """Acceso serializado a SQLite WAL compartido por sim, LLM y servidor HTTP."""

    def __init__(self, path: str | None = None):
        self.path = path or cfg.DB_PATH
        directorio = os.path.dirname(self.path)
        if directorio:
            os.makedirs(directorio, exist_ok=True)
        self._lock = threading.Lock()
        self._con = sqlite3.connect(self.path, timeout=30.0, check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        with self._lock:
            self._con.execute("PRAGMA journal_mode=WAL;")
            self._con.execute("PRAGMA synchronous=NORMAL;")
            self._con.executescript(_ESQUEMA)
            self._migrar_cronica_v4()
            self._con.commit()
        self._inserts_cronica = 0

    def _migrar_cronica_v4(self) -> None:
        cols = {
            r["name"]
            for r in self._con.execute("PRAGMA table_info(cronica)").fetchall()
        }
        agregados = [
            ("importancia", "INTEGER NOT NULL DEFAULT 40"),
            ("dominio", "TEXT NOT NULL DEFAULT 'historia'"),
            ("logica", "TEXT NOT NULL DEFAULT 'logica'"),
            ("x", "REAL"),
            ("y", "REAL"),
        ]
        for col, ddl in agregados:
            if col not in cols:
                self._con.execute(f"ALTER TABLE cronica ADD COLUMN {col} {ddl}")

    def guardar_mundo(self, mundo: Mundo) -> None:
        datos = json.dumps(mundo.to_dict(), ensure_ascii=False)
        with self._lock:
            self._con.execute(
                "INSERT INTO estado (id, guardado, datos) VALUES (1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET guardado=excluded.guardado, datos=excluded.datos",
                (time.time(), datos),
            )
            self._con.commit()

    def cargar_mundo(self) -> Mundo | None:
        with self._lock:
            fila = self._con.execute("SELECT datos FROM estado WHERE id = 1").fetchone()
        if not fila:
            return None
        try:
            return Mundo.from_dict(json.loads(fila["datos"]))
        except Exception as e:
            respaldo = f"{self.path}.nocargo.{int(time.time())}.json"
            try:
                with open(respaldo, "w", encoding="utf-8") as f:
                    f.write(fila["datos"])
            except OSError:
                respaldo = "(no se pudo guardar)"
            print(
                f"[mundo] EL ESTADO GUARDADO NO CARGO ({e}). "
                f"Respaldado en {respaldo}; se arranca uno nuevo.",
                flush=True,
            )
            return None

    def guardar_ajuste(self, clave: str, valor: Any) -> None:
        with self._lock:
            self._con.execute(
                "INSERT INTO ajustes (clave, valor) VALUES (?, ?) "
                "ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor",
                (clave, json.dumps(valor, ensure_ascii=False)),
            )
            self._con.commit()

    def leer_ajuste(self, clave: str, defecto: Any = None) -> Any:
        with self._lock:
            fila = self._con.execute(
                "SELECT valor FROM ajustes WHERE clave = ?", (clave,)
            ).fetchone()
        if not fila:
            return defecto
        try:
            return json.loads(fila["valor"])
        except json.JSONDecodeError:
            return defecto

    def registrar_evento(self, ev: dict[str, Any], titular: str | None = None) -> int:
        with self._lock:
            cur = self._con.execute(
                "INSERT INTO cronica (tick, anio, era, tipo, texto, titular, creado, importancia, dominio, logica, x, y) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    int(ev.get("tick", 0)),
                    int(ev.get("anio", 0)),
                    str(ev.get("era", "")),
                    str(ev.get("tipo", "suceso")),
                    str(ev.get("texto", "")),
                    titular or ev.get("titular"),
                    time.time(),
                    int(ev.get("importancia", 45)),
                    str(ev.get("dominio", "historia")),
                    str(ev.get("logica", "logica")),
                    ev.get("x"),
                    ev.get("y"),
                ),
            )
            self._inserts_cronica += 1
            if self._inserts_cronica % 200 == 0:
                self._podar_cronica_unlocked()
            self._con.commit()
            return int(cur.lastrowid)

    def _podar_cronica_unlocked(
        self, max_rutina: int = 4000, max_hitos: int = 5000, max_iconicos: int = 600
    ) -> None:
        """Poda en tres niveles para que la crónica no crezca sin techo:
        - rutina (<70): últimas `max_rutina` filas;
        - hitos (70..87): últimos `max_hitos`;
        - icónicos (>=88): los `max_iconicos` más importantes/recientes, siempre.
        """
        self._con.execute(
            "DELETE FROM cronica WHERE importancia < 70 AND id NOT IN "
            "(SELECT id FROM cronica WHERE importancia < 70 ORDER BY id DESC LIMIT ?)",
            (max_rutina,),
        )
        self._con.execute(
            "DELETE FROM cronica WHERE importancia >= 70 AND importancia < 88 AND id NOT IN "
            "(SELECT id FROM cronica WHERE importancia >= 70 AND importancia < 88 ORDER BY id DESC LIMIT ?)",
            (max_hitos,),
        )
        self._con.execute(
            "DELETE FROM cronica WHERE importancia >= 88 AND id NOT IN "
            "(SELECT id FROM cronica WHERE importancia >= 88 ORDER BY importancia DESC, id DESC LIMIT ?)",
            (max_iconicos,),
        )

    def compactar(self) -> dict[str, int]:
        """Poda inmediata + VACUUM (se usa una vez al arrancar)."""
        with self._lock:
            antes = int(self._con.execute("SELECT COUNT(*) FROM cronica").fetchone()[0])
            self._podar_cronica_unlocked()
            self._con.commit()
            despues = int(self._con.execute("SELECT COUNT(*) FROM cronica").fetchone()[0])
        if antes - despues > 1000:
            try:
                with self._lock:
                    self._con.execute("VACUUM")
            except Exception as e:  # pragma: no cover
                print(f"[store] VACUUM omitido: {e}", flush=True)
        return {"antes": antes, "despues": despues}

    def poner_titular(self, evento_id: int, titular: str) -> None:
        with self._lock:
            self._con.execute(
                "UPDATE cronica SET titular = ? WHERE id = ?", (titular, evento_id)
            )
            self._con.commit()

    def noticias(
        self,
        limite: int = 50,
        desde_id: int = 0,
        min_importancia: int = 0,
        dominio: str = "",
    ) -> list[dict[str, Any]]:
        clausulas = ["id > ?"]
        params: list[Any] = [desde_id]
        if min_importancia > 0:
            clausulas.append("importancia >= ?")
            params.append(min_importancia)
        if dominio:
            clausulas.append("dominio = ?")
            params.append(dominio)
        params.append(min(200, max(1, limite)))
        sql = (
            "SELECT id, tick, anio, era, tipo, texto, titular, importancia, dominio, logica, x, y "
            f"FROM cronica WHERE {' AND '.join(clausulas)} ORDER BY id DESC LIMIT ?"
        )
        with self._lock:
            filas = self._con.execute(sql, params).fetchall()
        out = []
        for f in filas:
            d = dict(f)
            d["cuerpo"] = d["texto"]  # compatibilidad con clientes legacy
            out.append(d)
        return out

    def total_eventos(self) -> int:
        with self._lock:
            return int(self._con.execute("SELECT COUNT(*) c FROM cronica").fetchone()["c"])

    def leer_biografia(self, clave: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._con.execute(
                "SELECT clave, nombre, texto, proveedor, anio, creado FROM biografias WHERE clave = ?",
                (clave,),
            ).fetchone()
        return dict(row) if row else None

    def guardar_biografia(
        self, clave: str, nombre: str, texto: str, proveedor: str, anio: int
    ) -> None:
        with self._lock:
            self._con.execute(
                "INSERT INTO biografias (clave, nombre, texto, proveedor, anio, creado) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(clave) DO UPDATE SET nombre=excluded.nombre, texto=excluded.texto, "
                "proveedor=excluded.proveedor, anio=excluded.anio, creado=excluded.creado",
                (clave, nombre, texto, proveedor, int(anio), time.time()),
            )
            self._con.commit()

    def listar_biografias(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            rows = self._con.execute(
                "SELECT clave, texto, proveedor, anio FROM biografias"
            ).fetchall()
        return {r["clave"]: dict(r) for r in rows}

    # ---------- Archivo Permanente de Capítulos Históricos ----------

    def noticias_rango(
        self, anio_ini: int, anio_fin: int, min_importancia: int = 60, limite: int = 8
    ) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._con.execute(
                "SELECT id, tick, anio, era, tipo, texto, titular, importancia, dominio, logica "
                "FROM cronica WHERE anio >= ? AND anio <= ? AND importancia >= ? "
                "AND tipo NOT IN ('nacimiento', 'muerte', 'obra', 'comercio', 'leccion') "
                "ORDER BY importancia DESC, id DESC LIMIT ?",
                (int(anio_ini), int(anio_fin), int(min_importancia), int(limite)),
            ).fetchall()
        return [dict(r) for r in rows]

    def guardar_capitulo(
        self,
        clave: str,
        siglo: int,
        anio_ini: int,
        anio_fin: int,
        era: str,
        titulo: str,
        resumen: str,
        datos_json: str,
        cerrado: bool = True,
        narrativa: str | None = None,
        proveedor: str | None = None,
    ) -> None:
        with self._lock:
            prev = self._con.execute(
                "SELECT narrativa, proveedor FROM historia_capitulos WHERE clave = ?",
                (clave,),
            ).fetchone()
            nar = narrativa if narrativa is not None else (prev["narrativa"] if prev else "")
            prov = proveedor if proveedor is not None else (prev["proveedor"] if prev else "archivo")
            self._con.execute(
                "INSERT INTO historia_capitulos "
                "(clave, siglo, anio_ini, anio_fin, era, titulo, resumen, narrativa, proveedor, datos_json, cerrado, creado) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(clave) DO UPDATE SET "
                "anio_fin=excluded.anio_fin, era=excluded.era, titulo=excluded.titulo, "
                "resumen=excluded.resumen, narrativa=excluded.narrativa, proveedor=excluded.proveedor, "
                "datos_json=excluded.datos_json, cerrado=excluded.cerrado, creado=excluded.creado",
                (
                    clave, int(siglo), int(anio_ini), int(anio_fin), era, titulo,
                    resumen, nar, prov, datos_json, 1 if cerrado else 0, time.time(),
                ),
            )
            self._con.commit()

    def listar_capitulos(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._con.execute(
                "SELECT clave, siglo, anio_ini, anio_fin, era, titulo, resumen, narrativa, proveedor, datos_json, cerrado, creado "
                "FROM historia_capitulos ORDER BY anio_ini ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def leer_capitulo(self, clave: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._con.execute(
                "SELECT clave, siglo, anio_ini, anio_fin, era, titulo, resumen, narrativa, proveedor, datos_json, cerrado, creado "
                "FROM historia_capitulos WHERE clave = ?",
                (clave,),
            ).fetchone()
        return dict(row) if row else None

    def limpiar_estado_y_cronica(self) -> None:
        with self._lock:
            self._con.execute("DELETE FROM estado")
            self._con.execute("DELETE FROM cronica")
            self._con.execute("DELETE FROM aprendizaje")
            self._con.execute("DELETE FROM biografias")
            self._con.execute("DELETE FROM historia_capitulos")
            self._con.commit()

    def cerrar(self) -> None:
        with self._lock:
            self._con.close()
