"""Telegram Hub Proactivo y Bitácora para Mundo Ranuk v4.

Responsabilidades:
- Lee credenciales locales (~/.ranukita/telegram.env o ~/.ranukita/telegram_config.json)
  sin exponer jamás el botToken en respuestas HTTP ni logs.
- Evalúa cada acontecimiento del mundo por puntaje de importancia (0..100),
  categoría habilitada y cooldown anti-spam.
- Despacha alertas HTML ricas en un hilo no-bloqueante y guarda toda la
  trazabilidad en la tabla SQLite `telegram_log` para el apartado Telegram
  de la interfaz web.
- Permite envío manual de partes y alertas de prueba desde la UI web.
"""
from __future__ import annotations

import html
import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from . import config as cfg

ICONO_DOMINIO_TG = {
    "geologia": "🌋", "clima": "🌩", "sociedad": "🏘", "politica": "⚖️",
    "economia": "🪙", "ecologia": "🌿", "cultura": "🎭", "ciencia": "🔭",
    "reliquia": "🏺", "paradoja": "🌀", "absurdo": "🐐", "cosmos": "☄️",
    "guerra": "⚔️", "era": "🕰", "catastrofe": "💥", "historia": "📜",
    "mito": "✨", "arco": "📖", "dios": "👑", "genesis_evento": "🧬",
}


def _cargar_credenciales_tg() -> tuple[str, str, str]:
    """Devuelve (bot_token, chat_id, fuente). Nunca imprime el token.

    Prioriza el token vivo de ~/.ranukita/telegram_config.json (el mismo que usa
    bridge_v2.py / @Ranuk_Asistente_bot) y combina con TG_CHAT_ID de telegram.env.
    """
    tok = os.environ.get("TG_BOT_TOKEN", "").strip()
    cid = os.environ.get("TG_CHAT_ID", "").strip()
    fuentes: list[str] = []
    if tok and cid:
        return tok, cid, "env"

    cfg_path = Path.home() / ".ranukita" / "telegram_config.json"
    if not tok and cfg_path.exists():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            ch = data.get("channels", {}).get("telegram", {})
            t_cfg = str(ch.get("botToken") or "").strip()
            if t_cfg:
                tok = t_cfg
                fuentes.append("telegram_config.json")
        except Exception:
            pass

    env_path = Path.home() / ".ranukita" / "telegram.env"
    if env_path.exists():
        try:
            for linea in env_path.read_text(encoding="utf-8").splitlines():
                linea = linea.strip()
                if not linea or linea.startswith("#") or "=" not in linea:
                    continue
                k, v = linea.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k == "TG_CHAT_ID" and not cid:
                    cid = v
                    fuentes.append("telegram.env")
                elif k == "TG_BOT_TOKEN" and not tok:
                    tok = v
                    fuentes.append("telegram.env")
        except OSError:
            pass

    if tok and cid:
        return tok, cid, " + ".join(dict.fromkeys(fuentes)) or "local"
    return tok, cid, "incompleto"


class TelegramHub:
    """Gestor de alertas a Telegram + registro persistente para el apartado web."""

    ESQUEMA = """
    CREATE TABLE IF NOT EXISTS telegram_log (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        creado       REAL NOT NULL,
        tick         INTEGER NOT NULL DEFAULT 0,
        anio         INTEGER NOT NULL DEFAULT 0,
        categoria    TEXT NOT NULL,
        importancia  INTEGER NOT NULL DEFAULT 50,
        titular      TEXT NOT NULL,
        cuerpo       TEXT NOT NULL,
        estado       TEXT NOT NULL,  -- enviado | omitido_cooldown | omitido_filtro | pausado | error | simulado
        detalle      TEXT DEFAULT ''
    );
    CREATE INDEX IF NOT EXISTS idx_tg_creado ON telegram_log(creado DESC);
    """

    def __init__(self, store: Any, dry_run: bool = False):
        self.store = store
        self.dry_run = dry_run
        self._lock = threading.Lock()
        with store._lock:
            store._con.executescript(self.ESQUEMA)
            store._con.commit()

        # Cargar configuración persistida en SQLite
        self.enabled: bool = bool(
            store.leer_ajuste("tg_enabled", cfg.TELEGRAM_ENABLED_DEFAULT)
        )
        self.min_importancia: int = int(
            store.leer_ajuste("tg_min_importancia", cfg.TELEGRAM_MIN_IMPORTANCIA)
        )
        self.cooldown_sec: int = int(
            store.leer_ajuste("tg_cooldown_sec", cfg.TELEGRAM_COOLDOWN_SECONDS)
        )
        self.categorias: list[str] = list(
            store.leer_ajuste("tg_categorias", cfg.TELEGRAM_CATEGORIAS_DEFAULT)
        )
        self._ultimo_envio_ts: float = 0.0

    # ---------- Configuración pública (sin secretos) ----------

    def estado(self) -> dict[str, Any]:
        tok, cid, fuente = _cargar_credenciales_tg()
        configurado = bool(tok and cid)
        ahora = time.time()
        restante = max(0, int(self.cooldown_sec - (ahora - self._ultimo_envio_ts))) if self._ultimo_envio_ts else 0
        with self.store._lock:
            tot = int(self.store._con.execute("SELECT COUNT(*) c FROM telegram_log").fetchone()["c"])
            env = int(self.store._con.execute(
                "SELECT COUNT(*) c FROM telegram_log WHERE estado IN ('enviado', 'simulado')"
            ).fetchone()["c"])
        return {
            "configurado": configurado,
            "fuente": fuente,
            "chat_id_masked": (cid[:3] + "•••" + cid[-3:]) if len(cid) >= 6 else ("***" if cid else ""),
            "enabled": self.enabled,
            "min_importancia": self.min_importancia,
            "cooldown_sec": self.cooldown_sec,
            "cooldown_restante": restante,
            "categorias": list(self.categorias),
            "categorias_disponibles": sorted(ICONO_DOMINIO_TG.keys()),
            "total_registrados": tot,
            "total_enviados": env,
            "dry_run": self.dry_run,
        }

    def actualizar_config(self, cambios: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "enabled" in cambios:
                self.enabled = bool(cambios["enabled"])
                self.store.guardar_ajuste("tg_enabled", self.enabled)
            if "min_importancia" in cambios:
                self.min_importancia = max(40, min(98, int(cambios["min_importancia"])))
                self.store.guardar_ajuste("tg_min_importancia", self.min_importancia)
            if "cooldown_sec" in cambios:
                self.cooldown_sec = max(15, min(3600, int(cambios["cooldown_sec"])))
                self.store.guardar_ajuste("tg_cooldown_sec", self.cooldown_sec)
            if "categorias" in cambios and isinstance(cambios["categorias"], list):
                validas = [str(c) for c in cambios["categorias"] if str(c) in ICONO_DOMINIO_TG]
                self.categorias = validas
                self.store.guardar_ajuste("tg_categorias", self.categorias)
        return self.estado()

    # ---------- Registro y Feed ----------

    def _registrar_log(
        self,
        tick: int,
        anio: int,
        categoria: str,
        importancia: int,
        titular: str,
        cuerpo: str,
        estado: str,
        detalle: str = "",
    ) -> int:
        with self.store._lock:
            cur = self.store._con.execute(
                "INSERT INTO telegram_log (creado, tick, anio, categoria, importancia, titular, cuerpo, estado, detalle) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (time.time(), tick, anio, categoria, importancia, titular[:180], cuerpo[:1400], estado, detalle[:200]),
            )
            # Podar automáticamente log antiguo para evitar crecimiento innecesario
            self.store._con.execute(
                "DELETE FROM telegram_log WHERE id NOT IN "
                "(SELECT id FROM telegram_log ORDER BY id DESC LIMIT 300)"
            )
            self.store._con.commit()
            return int(cur.lastrowid)

    def historial(self, limite: int = 40) -> list[dict[str, Any]]:
        with self.store._lock:
            filas = self.store._con.execute(
                "SELECT id, creado, tick, anio, categoria, importancia, titular, cuerpo, estado, detalle "
                "FROM telegram_log ORDER BY id DESC LIMIT ?",
                (min(120, max(1, limite)),),
            ).fetchall()
        return [dict(f) for f in filas]

    # ---------- Formateo y Envío ----------

    def formatear_evento_html(self, ev: dict[str, Any], snap: dict[str, Any]) -> str:
        dom = ev.get("dominio") or ev.get("tipo", "historia").split(":")[0]
        icono = ICONO_DOMINIO_TG.get(dom, "🌍")
        titular = html.escape(str(ev.get("titular") or ev.get("nombre") or "Acontecimiento en Mundo Ranuk"))
        texto = html.escape(str(ev.get("texto") or ""))
        logica = ev.get("logica", "")
        etiqueta_log = f" · <i>{html.escape(logica)}</i>" if logica else ""
        era = html.escape(str(snap.get("era", ev.get("era", "Primera Edad"))))
        anio = ev.get("anio", snap.get("anio", 0))
        pob = snap.get("poblacion", 0)
        caos = int(round(float(snap.get("caos", 0.5)) * 100))
        imp = int(ev.get("importancia", 70))

        return (
            f"{icono} <b>MUNDO RANUK · Año {anio}</b> ({era})\n"
            f"<b>{titular}</b>{etiqueta_log}\n\n"
            f"{texto}\n\n"
            f"<i>👥 {pob} hab · 🌪 Caos {caos}% · ⭐ Impacto {imp}/100</i>\n"
            f"<i>🗺 Mapa vivo: http://localhost:{cfg.PORT}</i>"
        )

    def _post_telegram(
        self,
        html_msg: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> tuple[bool, str]:
        if self.dry_run:
            return True, "dry_run"
        tok, cid, _ = _cargar_credenciales_tg()
        if not tok or not cid:
            return False, "sin credenciales TG_BOT_TOKEN/TG_CHAT_ID"
        body: dict[str, Any] = {
            "chat_id": int(cid) if cid.lstrip("-").isdigit() else cid,
            "text": html_msg[:3900],
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            body["reply_markup"] = reply_markup
        payload = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.load(resp)
            if data.get("ok"):
                mid = data.get("result", {}).get("message_id", "")
                return True, f"msg_id={mid}"
            return False, str(data)[:160]
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as e:
            return False, str(e)[:160]

    def evaluar_y_despachar(
        self,
        ev: dict[str, Any],
        snap: dict[str, Any],
        asincrono: bool = True,
    ) -> dict[str, Any] | None:
        """Evalúa si un evento merece ir a Telegram; lo registra y despacha si pasa filtros."""
        imp = int(ev.get("importancia", 50))
        dom = str(ev.get("dominio") or self._categoria_desde_tipo(ev.get("tipo", "")))
        # Solo loguear candidatos cercanos al umbral para mantener limpia la bitácora
        piso_log = max(65, self.min_importancia - 10)
        if imp < piso_log:
            return None

        titular = str(ev.get("titular") or ev.get("nombre") or ev.get("tipo", "Suceso"))
        cuerpo = str(ev.get("texto") or "")
        tick = int(ev.get("tick", snap.get("tick", 0)))
        anio = int(ev.get("anio", snap.get("anio", 0)))

        if not self.enabled:
            lid = self._registrar_log(tick, anio, dom, imp, titular, cuerpo, "pausado", "auto-envío desactivado")
            return {"id": lid, "estado": "pausado"}

        if imp < self.min_importancia or (self.categorias and dom not in self.categorias):
            lid = self._registrar_log(tick, anio, dom, imp, titular, cuerpo, "omitido_filtro", f"imp={imp} cat={dom}")
            return {"id": lid, "estado": "omitido_filtro"}

        ahora = time.time()
        with self._lock:
            en_cooldown = self._ultimo_envio_ts and (ahora - self._ultimo_envio_ts) < self.cooldown_sec
            if en_cooldown and imp < 95:  # solo extinción/cataclismo supremo (>=95) saltea cooldown
                lid = self._registrar_log(tick, anio, dom, imp, titular, cuerpo, "omitido_cooldown", "anti-spam activo")
                return {"id": lid, "estado": "omitido_cooldown"}
            self._ultimo_envio_ts = ahora

        msg_html = self.formatear_evento_html(ev, snap)

        def _enviar():
            kb = None
            try:
                from . import tg_menu
                kb = tg_menu.build_quick_alert_keyboard(tg_menu.obtener_miniapp_url())
            except Exception:
                kb = None
            ok, det = self._post_telegram(msg_html, reply_markup=kb)
            est = ("simulado" if self.dry_run else "enviado") if ok else "error"
            if not ok:
                with self._lock:
                    self._ultimo_envio_ts = 0.0
            self._registrar_log(tick, anio, dom, imp, titular, cuerpo, est, det)

        if asincrono:
            threading.Thread(target=_enviar, daemon=True, name="tg-dispatch").start()
            return {"estado": "encolado"}
        _enviar()
        return {"estado": "enviado" if not self.dry_run else "simulado"}

    def enviar_manual(
        self,
        titular: str,
        cuerpo_html: str,
        categoria: str = "historia",
        tick: int = 0,
        anio: int = 0,
        importancia: int = 90,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Envío directo a pedido del usuario desde el apartado Telegram de la UI."""
        ok, det = self._post_telegram(cuerpo_html, reply_markup=reply_markup)
        est = ("simulado" if self.dry_run else "enviado") if ok else "error"
        if ok:
            with self._lock:
                self._ultimo_envio_ts = time.time()
        lid = self._registrar_log(tick, anio, categoria, importancia, titular, cuerpo_html, est, det)
        return {"ok": ok, "id": lid, "estado": est, "detalle": det}

    @staticmethod
    def _categoria_desde_tipo(tipo: str) -> str:
        t = (tipo or "").lower()
        if t.startswith("demiurgo:"):
            return "dios"
        if t.startswith("evento:"):
            return t.split(":", 1)[1]
        if t.startswith("arco:"):
            return "arco"
        if t in ("era", "extincion", "genesis", "legado", "leyenda", "ciudad_cae"):
            return "era" if t == "era" else "historia"
        if t in ("guerra", "rebelion", "asedio", "cisma"):
            return "guerra"
        if t in ("erupcion", "terremoto", "inundacion", "peste", "hambruna"):
            return "catastrofe"
        if t == "genesis_evento":
            return "genesis_evento"
        return "historia"
