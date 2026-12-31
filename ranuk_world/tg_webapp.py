"""Telegram Mini App: autenticación HMAC initData + gestor de túnel HTTPS."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from typing import Any

from . import config as cfg
from .telegram_hub import _cargar_credenciales_tg

_RE_TRYCF = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.I)


def validar_init_data(
    init_data: str,
    bot_token: str = "",
    max_age_sec: int = 86400,
) -> dict[str, Any] | None:
    """Valida Telegram WebApp `initData` con HMAC-SHA256 oficial."""
    if not init_data or not bot_token:
        return None
    try:
        parsed = urllib.parse.parse_qsl(init_data, keep_blank_values=True)
    except Exception:
        return None
    pares = dict(parsed)
    recibido = pares.pop("hash", "")
    if not recibido:
        return None
    check_str = "\n".join(f"{k}={v}" for k, v in sorted(pares.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    esperado = hmac.new(secret_key, check_str.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(esperado, recibido):
        return None
    auth_date = int(pares.get("auth_date") or 0)
    if max_age_sec > 0 and auth_date and (time.time() - auth_date) > max_age_sec:
        return None
    usuario: dict[str, Any] = {}
    if pares.get("user"):
        try:
            usuario = json.loads(pares["user"])
        except Exception:
            usuario = {}
    return {"ok": True, "auth_date": auth_date, "user": usuario, "modo": "telegram"}


def registrar_menu_button(url_https: str, texto: str = "🌍 Mapa") -> dict[str, Any]:
    """Configura el Menu Button nativo de Telegram como botón WebApp hacia /miniapp."""
    tok, chat_id, _ = _cargar_credenciales_tg()
    if not tok:
        return {"ok": False, "error": "sin token de Telegram"}
    if not url_https.startswith("https://"):
        return {"ok": False, "error": "Telegram exige URL HTTPS para WebApp"}
    webapp_url = url_https.rstrip("/") + "/miniapp"
    body: dict[str, Any] = {
        "menu_button": {
            "type": "web_app",
            "text": texto,
            "web_app": {"url": webapp_url},
        }
    }
    if chat_id:
        body["chat_id"] = int(chat_id) if str(chat_id).lstrip("-").isdigit() else chat_id
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{tok}/setChatMenuButton",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            res = json.loads(r.read())
        return {"ok": bool(res.get("ok")), "url": webapp_url}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _buscar_cloudflared() -> str | None:
    found = shutil.which("cloudflared")
    if found:
        return found
    for cand in ("/opt/homebrew/bin/cloudflared", "/usr/local/bin/cloudflared"):
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


class TunnelManager:
    """Supervisa opcionalmente un túnel HTTPS `cloudflared` para abrir /miniapp desde el celular."""

    def __init__(self, store: Any = None):
        self.store = store
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._deteniendo: bool = False
        self._url: str = os.environ.get("RANUK_WORLD_PUBLIC_URL", "").strip().rstrip("/")
        if not self._url and store is not None:
            saved = store.leer_ajuste("webapp_public_url", "")
            if isinstance(saved, str) and saved.startswith("https://"):
                self._url = saved.rstrip("/")
        self._ultimo_error: str = ""
        self._iniciado_ts: float = 0.0
        self._menu_actualizado: bool = False

    def cloudflared_disponible(self) -> bool:
        return bool(_buscar_cloudflared())

    def debe_autoarrancar(self) -> bool:
        if self.store is None:
            return False
        try:
            return bool(self.store.leer_ajuste("webapp_autostart", False))
        except Exception:
            return False

    def estado(self) -> dict[str, Any]:
        with self._lock:
            activo_proc = self._proc is not None and self._proc.poll() is None
            url = self._url
            return {
                "disponible": self.cloudflared_disponible(),
                "tunel_activo": activo_proc,
                "url": url,
                "miniapp_url": (url + "/miniapp") if url else "",
                "menu_actualizado": self._menu_actualizado,
                "ultimo_error": self._ultimo_error,
                "iniciado_ts": self._iniciado_ts,
            }

    def iniciar(self, registrar_en_tg: bool = True) -> dict[str, Any]:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None and self._url:
                return self.estado()
            bin_cf = _buscar_cloudflared()
            if not bin_cf:
                self._ultimo_error = "cloudflared no está instalado"
                return self.estado()
            self._deteniendo = False
            self._ultimo_error = ""
            self._menu_actualizado = False
            self._url = ""
            try:
                proc = subprocess.Popen(
                    [bin_cf, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{cfg.PORT}"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                )
            except Exception as e:
                self._ultimo_error = str(e)
                return self.estado()
            self._proc = proc
            self._iniciado_ts = time.time()
            if self.store is not None:
                try:
                    self.store.guardar_ajuste("webapp_autostart", True)
                except Exception:
                    pass

        # Leer stderr en hilo aparte sin bloquear jamás el servidor HTTP
        def _watch():
            found = False
            assert proc.stderr is not None
            for line in proc.stderr:
                m = _RE_TRYCF.search(line)
                if m and not found:
                    found = True
                    url_pub = m.group(0).rstrip("/")
                    with self._lock:
                        self._url = url_pub
                        if self.store is not None:
                            try:
                                self.store.guardar_ajuste("webapp_public_url", url_pub)
                            except Exception:
                                pass
                    if registrar_en_tg:
                        res_m = registrar_menu_button(url_pub)
                        with self._lock:
                            self._menu_actualizado = bool(res_m.get("ok"))
                            if not res_m.get("ok"):
                                self._ultimo_error = str(res_m.get("error", ""))
            with self._lock:
                if self._proc is proc:
                    self._proc = None
                reintentar = (not self._deteniendo) and self.debe_autoarrancar()
            if reintentar:
                time.sleep(6)
                if not self._deteniendo and self.debe_autoarrancar():
                    self.iniciar(registrar_en_tg=registrar_en_tg)

        threading.Thread(target=_watch, daemon=True).start()
        return self.estado()

    def detener(self, desactivar_autostart: bool = True) -> dict[str, Any]:
        with self._lock:
            self._deteniendo = True
            if self._proc is not None and self._proc.poll() is None:
                try:
                    self._proc.terminate()
                    self._proc.wait(timeout=3)
                except Exception:
                    try:
                        self._proc.kill()
                    except Exception:
                        pass
            self._proc = None
            self._url = ""
            self._menu_actualizado = False
            if desactivar_autostart and self.store is not None:
                try:
                    self.store.guardar_ajuste("webapp_public_url", "")
                    self.store.guardar_ajuste("webapp_autostart", False)
                except Exception:
                    pass
        return self.estado()
