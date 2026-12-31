"""Supervivencia ante reinicios y migración de PC — Mundo Ranuk v5.0.

Empaqueta el estado completo de la civilización (mundo, capítulos históricos,
biografías, aprendizaje EMA, ajustes no-sensibles e historia.csv) en un bundle
portable `.ranukworld.json.gz` con checksum SHA-256 y rotación atómica.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

from . import config as cfg
from .world import Mundo

SCHEMA_BUNDLE = "ranuk_world_bundle_v5"
BACKUP_DIR = os.path.join(os.path.dirname(os.path.abspath(cfg.DB_PATH)), "backups")
LATEST_NAME = "latest.ranukworld.json.gz"
_CLAVES_SENSIBLES = ("token", "key", "secret", "password", "api_key", "bot_token")


def _es_sensible(clave: str) -> bool:
    c = (clave or "").lower()
    return any(p in c for p in _CLAVES_SENSIBLES)


def asegurar_dir_backups(directorio: str | None = None) -> str:
    d = directorio or BACKUP_DIR
    os.makedirs(d, exist_ok=True)
    return d


def _leer_csv_ultimas(ruta: str, max_lineas: int = 4000) -> str:
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            lineas = f.readlines()
    except OSError:
        return ""
    if not lineas:
        return ""
    if len(lineas) <= max_lineas + 1:
        return "".join(lineas)
    return lineas[0] + "".join(lineas[-max_lineas:])


def _leer_ajustes_publicos(store: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        with store._lock:
            rows = store._con.execute("SELECT clave, valor FROM ajustes").fetchall()
        for r in rows:
            k = str(r["clave"])
            if _es_sensible(k):
                continue
            try:
                out[k] = json.loads(r["valor"])
            except Exception:
                out[k] = r["valor"]
    except Exception:
        pass
    return out


def _leer_aprendizaje(store: Any) -> list[dict[str, Any]]:
    try:
        with store._lock:
            cols = {r[1] for r in store._con.execute("PRAGMA table_info(aprendizaje)").fetchall()}
            if not cols:
                return []
            if "ema" in cols:
                rows = store._con.execute("SELECT accion, veces, suma, ema FROM aprendizaje").fetchall()
                return [{"accion": r["accion"], "veces": int(r["veces"]), "suma": float(r["suma"]), "ema": float(r["ema"])} for r in rows]
            rows = store._con.execute("SELECT accion, veces, suma FROM aprendizaje").fetchall()
            return [{"accion": r["accion"], "veces": int(r["veces"]), "suma": float(r["suma"]), "ema": float(r["suma"]) / max(1, int(r["veces"]))} for r in rows]
    except Exception:
        return []


def exportar_bundle_bytes(mundo: Mundo, store: Any, historia: Any = None) -> tuple[bytes, dict[str, Any]]:
    """Construye un archivo `.ranukworld.json.gz` en memoria y devuelve (bytes, meta)."""
    payload = {
        "schema": SCHEMA_BUNDLE,
        "exportado_ts": time.time(),
        "anio": int(mundo.anio),
        "tick": int(mundo.tick),
        "era": str(mundo.era),
        "civilizacion": int(mundo.civilizacion),
        "mundo": mundo.to_dict(),
        "capitulos": store.listar_capitulos() if hasattr(store, "listar_capitulos") else [],
        "biografias": store.listar_biografias() if hasattr(store, "listar_biografias") else {},
        "aprendizaje": _leer_aprendizaje(store),
        "ajustes": _leer_ajustes_publicos(store),
        "historia_csv": _leer_csv_ultimas(historia.ruta, 4000) if historia is not None and getattr(historia, "ruta", None) else "",
    }
    raw_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    sha = hashlib.sha256(raw_json).hexdigest()
    gz_bytes = gzip.compress(raw_json, compresslevel=6)
    meta = {
        "schema": SCHEMA_BUNDLE,
        "anio": payload["anio"],
        "tick": payload["tick"],
        "era": payload["era"],
        "civilizacion": payload["civilizacion"],
        "capitulos": len(payload["capitulos"]),
        "biografias": len(payload["biografias"]),
        "bytes_gz": len(gz_bytes),
        "sha256": sha,
        "exportado_ts": payload["exportado_ts"],
    }
    return gz_bytes, meta


def _escribir_atomico(ruta: str, data: bytes) -> None:
    tmp = f"{ruta}.tmp.{os.getpid()}"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, ruta)


def guardar_backup_automatico(
    mundo: Mundo,
    store: Any,
    historia: Any = None,
    directorio: str | None = None,
    max_copias: int = 5,
    prefijo: str = "ranuk_anio",
) -> dict[str, Any]:
    """Escribe atómicamente latest.ranukworld.json.gz y una copia fechada rotada."""
    d = asegurar_dir_backups(directorio)
    gz_bytes, meta = exportar_bundle_bytes(mundo, store, historia)
    latest_path = os.path.join(d, LATEST_NAME)
    _escribir_atomico(latest_path, gz_bytes)

    if prefijo == "pre_import":
        copia_nombre = f"pre_import_{int(time.time())}.ranukworld.json.gz"
    else:
        copia_nombre = f"{prefijo}_{int(mundo.anio):06d}.ranukworld.json.gz"
    copia_path = os.path.join(d, copia_nombre)
    _escribir_atomico(copia_path, gz_bytes)

    # Rotar copias antiguas del mismo prefijo
    copias = sorted(
        (p for p in Path(d).glob(f"{prefijo}_*.ranukworld.json.gz")),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for vieja in copias[max_copias:]:
        try:
            vieja.unlink()
        except OSError:
            pass

    meta["archivo"] = copia_nombre
    meta["ruta_latest"] = latest_path
    return meta


def listar_backups(directorio: str | None = None) -> list[dict[str, Any]]:
    d = asegurar_dir_backups(directorio)
    items: list[dict[str, Any]] = []
    for p in sorted(Path(d).glob("*.ranukworld.json.gz"), key=lambda x: x.stat().st_mtime, reverse=True):
        st = p.stat()
        items.append({
            "nombre": p.name,
            "bytes": st.st_size,
            "modificado_ts": st.st_mtime,
            "es_latest": p.name == LATEST_NAME,
        })
    return items[:12]


def importar_bundle_bytes(
    raw_gzip: bytes,
    store: Any,
    historia: Any = None,
    directorio: str | None = None,
) -> tuple[Mundo, dict[str, Any]]:
    """Valida e importa un `.ranukworld.json.gz` restaurando mundo e historia."""
    try:
        raw_json = gzip.decompress(raw_gzip)
    except Exception:
        # Permitir también JSON sin comprimir para depuración/compatibilidad
        raw_json = raw_gzip

    bundle = json.loads(raw_json.decode("utf-8"))
    if not isinstance(bundle, dict) or "mundo" not in bundle or not isinstance(bundle["mundo"], dict):
        raise ValueError("Backup inválido: falta objeto 'mundo'.")
    schema = str(bundle.get("schema", ""))
    if schema and schema != SCHEMA_BUNDLE:
        raise ValueError(f"Esquema de backup no soportado: {schema}")

    # Resguardo previo si ya existe un mundo en la DB
    try:
        prev = store.cargar_mundo()
        if prev is not None:
            guardar_backup_automatico(prev, store, historia, directorio=directorio, max_copias=3, prefijo="pre_import")
    except Exception:
        pass

    mundo = Mundo.from_dict(bundle["mundo"])
    store.guardar_mundo(mundo)

    # Restaurar capítulos históricos
    caps = bundle.get("capitulos") or []
    for c in caps:
        try:
            store.guardar_capitulo(
                clave=str(c["clave"]),
                siglo=int(c["siglo"]),
                anio_ini=int(c["anio_ini"]),
                anio_fin=int(c["anio_fin"]),
                era=str(c["era"]),
                titulo=str(c["titulo"]),
                resumen=str(c["resumen"]),
                datos_json=str(c.get("datos_json") or "{}"),
                cerrado=bool(c.get("cerrado", True)),
                narrativa=str(c.get("narrativa") or ""),
                proveedor=str(c.get("proveedor") or "archivo"),
            )
        except Exception:
            continue

    # Restaurar biografías cacheadas
    bios = bundle.get("biografias") or {}
    if isinstance(bios, dict):
        for clave, b in bios.items():
            try:
                store.guardar_biografia(
                    clave=str(clave),
                    nombre=str(b.get("nombre") or clave),
                    texto=str(b.get("texto") or ""),
                    proveedor=str(b.get("proveedor") or "archivo"),
                    anio=int(b.get("anio") or mundo.anio),
                )
            except Exception:
                continue

    # Restaurar aprendizaje EMA
    aps = bundle.get("aprendizaje") or []
    if aps:
        try:
            with store._lock:
                cols = {r[1] for r in store._con.execute("PRAGMA table_info(aprendizaje)").fetchall()}
                if not cols:
                    store._con.execute(
                        "CREATE TABLE IF NOT EXISTS aprendizaje (accion TEXT PRIMARY KEY, veces INTEGER NOT NULL DEFAULT 0, suma REAL NOT NULL DEFAULT 0, ema REAL NOT NULL DEFAULT 0)"
                    )
                for a in aps:
                    store._con.execute(
                        "INSERT INTO aprendizaje (accion, veces, suma, ema) VALUES (?, ?, ?, ?) "
                        "ON CONFLICT(accion) DO UPDATE SET veces=excluded.veces, suma=excluded.suma, ema=excluded.ema",
                        (str(a["accion"]), int(a["veces"]), float(a["suma"]), float(a.get("ema", 0.0))),
                    )
                store._con.commit()
        except Exception:
            pass

    # Restaurar ajustes no-sensibles
    aj = bundle.get("ajustes") or {}
    if isinstance(aj, dict):
        for k, v in aj.items():
            if not _es_sensible(str(k)):
                try:
                    store.guardar_ajuste(str(k), v)
                except Exception:
                    pass

    # Restaurar historia.csv
    csv_txt = bundle.get("historia_csv") or ""
    if csv_txt and historia is not None and getattr(historia, "ruta", None):
        try:
            _escribir_atomico(historia.ruta, csv_txt.encode("utf-8"))
        except OSError:
            pass

    meta = {
        "ok": True,
        "schema": schema or SCHEMA_BUNDLE,
        "anio": int(mundo.anio),
        "tick": int(mundo.tick),
        "era": str(mundo.era),
        "capitulos_restaurados": len(caps),
        "biografias_restauradas": len(bios) if isinstance(bios, dict) else 0,
        "sha256": hashlib.sha256(raw_json).hexdigest(),
    }
    return mundo, meta


def intentar_auto_recuperar(store: Any, historia: Any = None, directorio: str | None = None) -> Mundo | None:
    """Si la DB está vacía o corrupta tras reinicio/migración, recupera desde latest backup."""
    d = asegurar_dir_backups(directorio)
    latest = os.path.join(d, LATEST_NAME)
    if not os.path.isfile(latest):
        return None
    try:
        with open(latest, "rb") as f:
            raw = f.read()
        mundo, meta = importar_bundle_bytes(raw, store, historia, directorio=d)
        print(f"[persistence] Mundo auto-recuperado desde {LATEST_NAME}: Año {meta['anio']} ({meta['era']})", flush=True)
        return mundo
    except Exception as e:
        print(f"[persistence] Auto-recuperación falló: {e}", flush=True)
        return None
