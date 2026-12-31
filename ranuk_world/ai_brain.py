"""Cerebro IA Híbrido para Mundo Ranuk v4.

Potencia la inteligencia narrativa y la auto-creación de eventos combinando:
  1. APIs gratuitas rápidas ya configuradas en la Mac (Gemini 2.5 Flash, Groq, OpenRouter)
     leídas dinámicamente desde ~/.ranukita/integrations/config/ y telegram_config.json.
  2. Respaldo local en Ollama (127.0.0.1:11434) si no hay red o cuota.
  3. Respaldo procedural combinatorio (>380k combinaciones) si todo duerme.

Seguridad y cuotas:
  - Jamás expone ni imprime llaves de API.
  - Cooldown anti-quema configurable + techo horario + backoff automático ante 429/401.
  - Modos conmutables en caliente desde la UI: 'hibrido' | 'local' | 'procedural'.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from pathlib import Path
from typing import Any

from . import config as cfg
from .events.blueprints import DOMINIOS
from .models import EventBlueprint

_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

_SOBRE_VALIDOS = (
    "comida", "madera", "piedra", "metal", "cristal", "oro",
    "felicidad", "fe", "energia", "conocimiento", "salud",
    "caos", "estabilidad", "cultura", "fecundidad",
)

_LOGICAS_VALIDAS = ("logica", "extranha", "absurda", "cosmica")

_MODOS_VALIDOS = ("hibrido", "local", "procedural")


def _leer_env(ruta: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not ruta.is_file():
        return out
    try:
        for linea in ruta.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = linea.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            k = k.strip().removeprefix("export ").strip()
            v = v.strip().strip("'\"")
            if k and v:
                out[k] = v
    except OSError:
        pass
    return out


def _extraer_json(texto: str) -> dict[str, Any] | None:
    if not texto:
        return None
    s = texto.strip()
    # Quitar bloques ```json ... ```
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", s, flags=re.S)
    if m:
        s = m.group(1).strip()
    elif not s.startswith("{"):
        ini = s.find("{")
        fin = s.rfind("}")
        if ini >= 0 and fin > ini:
            s = s[ini : fin + 1]
    try:
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def _tiene_caracteres_ajenos(texto: str) -> bool:
    return any(c.isalpha() and ord(c) > 0x024F for c in texto)


class AIBrain:
    """Router híbrido con rotación de llaves gratuitas, cooldown y fallback local."""

    def __init__(self, store: Any | None = None, dry_run: bool = False):
        self.store = store
        self.dry_run = dry_run
        self._lock = threading.Lock()
        self._keys: dict[str, list[str]] = {
            "gemini": [],
            "groq": [],
            "openrouter": [],
        }
        self._fuentes: list[str] = []
        self._backoff_hasta: dict[str, float] = {}
        self._rr: dict[str, int] = {"gemini": 0, "groq": 0, "openrouter": 0}
        self._prov_rr: int = 0
        self._llamadas_ts: deque[float] = deque()

        # Configuración persistida
        saved = store.leer_ajuste("ai_brain_config", {}) if store else {}
        if not isinstance(saved, dict):
            saved = {}
        modo = str(saved.get("modo", "hibrido")).lower()
        self.modo: str = modo if modo in _MODOS_VALIDOS else "hibrido"
        self.cooldown_sec: int = max(10, min(600, int(saved.get("cooldown_sec", 45))))
        self.max_por_hora: int = max(5, min(240, int(saved.get("max_por_hora", 60))))
        self.enriquecer_arcos: bool = bool(saved.get("enriquecer_arcos", True))
        self.enriquecer_titulares: bool = bool(saved.get("enriquecer_titulares", True))

        # Telemetría segura (sin llaves)
        self._ultimo_auto_ts: float = 0.0
        self.llamadas_por_proveedor: dict[str, int] = {
            "gemini": 0, "groq": 0, "openrouter": 0, "ollama": 0,
        }
        self.fallos_por_proveedor: dict[str, int] = {
            "gemini": 0, "groq": 0, "openrouter": 0, "ollama": 0,
        }
        self.ultimo_proveedor: str = "ninguno"
        self.ultimo_modelo: str = ""
        self.ultima_latencia_ms: int = 0
        self.ultimo_error: str = ""
        self.ultimas_creaciones: list[dict[str, Any]] = []

        self.recargar_credenciales()

    def recargar_credenciales(self) -> None:
        """Descubre llaves locales sin exponerlas jamás."""
        gemini: list[str] = []
        groq: list[str] = []
        openrouter: list[str] = []
        fuentes: list[str] = []

        def _add(dest: list[str], val: str | None) -> None:
            v = (val or "").strip()
            if v and len(v) >= 12 and not v.startswith(("your_", "sk-xxx", "CHANGEME")) and v not in dest:
                dest.append(v)

        # 1. Variables de entorno del proceso
        for k in ("GOOGLE_API_KEY", "GOOGLE_API_KEY_2", "GEMINI_API_KEY"):
            _add(gemini, os.environ.get(k))
        for k in ("GROQ_API_KEY", "GROQ_API_KEY_2", "GROQ_API_KEY_3"):
            _add(groq, os.environ.get(k))
        _add(openrouter, os.environ.get("OPENROUTER_API_KEY"))

        # 2. ~/.ranukita/integrations/config/ai_apis.env y openrouter.env
        cfg_dir = Path.home() / ".ranukita" / "integrations" / "config"
        ai_env = _leer_env(cfg_dir / "ai_apis.env")
        if ai_env:
            fuentes.append("ai_apis.env")
            for k in ("GOOGLE_API_KEY", "GOOGLE_API_KEY_2"):
                _add(gemini, ai_env.get(k))
            for k in ("GROQ_API_KEY", "GROQ_API_KEY_2", "GROQ_API_KEY_3"):
                _add(groq, ai_env.get(k))

        or_env = _leer_env(cfg_dir / "openrouter.env")
        if or_env:
            fuentes.append("openrouter.env")
            _add(openrouter, or_env.get("OPENROUTER_API_KEY"))

        # 3. ~/.ranukita/telegram_config.json (respaldo si faltó alguno)
        tg_cfg = Path.home() / ".ranukita" / "telegram_config.json"
        if tg_cfg.is_file():
            try:
                d = json.loads(tg_cfg.read_text(encoding="utf-8"))
                env_d = d.get("env") if isinstance(d.get("env"), dict) else {}
                before = len(gemini) + len(openrouter)
                _add(gemini, env_d.get("GOOGLE_API_KEY"))
                _add(openrouter, d.get("openrouter_api_key"))
                if len(gemini) + len(openrouter) > before:
                    fuentes.append("telegram_config.json")
            except (OSError, json.JSONDecodeError):
                pass

        with self._lock:
            self._keys = {"gemini": gemini, "groq": groq, "openrouter": openrouter}
            self._fuentes = fuentes

    def actualizar_config(self, body: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "modo" in body:
                m = str(body["modo"]).lower()
                if m in _MODOS_VALIDOS:
                    self.modo = m
            if "cooldown_sec" in body:
                try:
                    self.cooldown_sec = max(10, min(600, int(body["cooldown_sec"])))
                except (TypeError, ValueError):
                    pass
            if "max_por_hora" in body:
                try:
                    self.max_por_hora = max(5, min(240, int(body["max_por_hora"])))
                except (TypeError, ValueError):
                    pass
            if "enriquecer_arcos" in body:
                self.enriquecer_arcos = bool(body["enriquecer_arcos"])
            if "enriquecer_titulares" in body:
                self.enriquecer_titulares = bool(body["enriquecer_titulares"])
            if self.store:
                self.store.guardar_ajuste("ai_brain_config", {
                    "modo": self.modo,
                    "cooldown_sec": self.cooldown_sec,
                    "max_por_hora": self.max_por_hora,
                    "enriquecer_arcos": self.enriquecer_arcos,
                    "enriquecer_titulares": self.enriquecer_titulares,
                })
        return self.estado()

    def estado(self) -> dict[str, Any]:
        ahora = time.time()
        with self._lock:
            while self._llamadas_ts and ahora - self._llamadas_ts[0] > 3600:
                self._llamadas_ts.popleft()
            disponibles = []
            if self._keys["gemini"]:
                disponibles.append({"id": "gemini", "nombre": "Gemini 2.5 Flash (gratis)", "llaves": len(self._keys["gemini"])})
            if self._keys["groq"]:
                disponibles.append({"id": "groq", "nombre": "Groq Cloud (gratis)", "llaves": len(self._keys["groq"])})
            if self._keys["openrouter"]:
                disponibles.append({"id": "openrouter", "nombre": "OpenRouter (:free)", "llaves": len(self._keys["openrouter"])})
            disponibles.append({"id": "ollama", "nombre": f"Ollama Local ({cfg.MODEL_NARRADOR})", "llaves": 1})

            return {
                "modo": self.modo,
                "modos_disponibles": list(_MODOS_VALIDOS),
                "cooldown_sec": self.cooldown_sec,
                "max_por_hora": self.max_por_hora,
                "llamadas_ultima_hora": len(self._llamadas_ts),
                "enriquecer_arcos": self.enriquecer_arcos,
                "enriquecer_titulares": self.enriquecer_titulares,
                "proveedores": disponibles,
                "fuentes": list(self._fuentes),
                "api_disponible": bool(self._keys["gemini"] or self._keys["groq"] or self._keys["openrouter"]),
                "ultimo_proveedor": self.ultimo_proveedor,
                "ultimo_modelo": self.ultimo_modelo,
                "ultima_latencia_ms": self.ultima_latencia_ms,
                "ultimo_error": self.ultimo_error,
                "llamadas": dict(self.llamadas_por_proveedor),
                "fallos": dict(self.fallos_por_proveedor),
                "total_llamadas": sum(self.llamadas_por_proveedor.values()),
                "ultimas_creaciones": list(self.ultimas_creaciones[-8:]),
            }

    # ---------- Control de cuota y cooldown ----------

    def _puede_llamar(self, manual: bool) -> bool:
        if self.dry_run or self.modo == "procedural":
            return False
        ahora = time.time()
        with self._lock:
            while self._llamadas_ts and ahora - self._llamadas_ts[0] > 3600:
                self._llamadas_ts.popleft()
            if not manual:
                if len(self._llamadas_ts) >= self.max_por_hora:
                    return False
                if ahora - self._ultimo_auto_ts < self.cooldown_sec:
                    return False
        return True

    def _marcar_llamada(self, proveedor: str, modelo: str, ms: int, manual: bool) -> None:
        ahora = time.time()
        with self._lock:
            self._llamadas_ts.append(ahora)
            if not manual:
                self._ultimo_auto_ts = ahora
            self.llamadas_por_proveedor[proveedor] = self.llamadas_por_proveedor.get(proveedor, 0) + 1
            self.ultimo_proveedor = proveedor
            self.ultimo_modelo = modelo
            self.ultima_latencia_ms = ms
            self.ultimo_error = ""

    def _siguiente_llave(self, prov: str) -> tuple[str, str] | None:
        ahora = time.time()
        with self._lock:
            keys = self._keys.get(prov) or []
            if not keys:
                return None
            n = len(keys)
            for off in range(n):
                idx = (self._rr.get(prov, 0) + off) % n
                slot = f"{prov}:{idx}"
                if ahora < self._backoff_hasta.get(slot, 0.0):
                    continue
                self._rr[prov] = (idx + 1) % n
                return slot, keys[idx]
        return None

    def _penalizar_slot(self, slot: str, prov: str, segundos: float, err: str) -> None:
        with self._lock:
            self._backoff_hasta[slot] = time.time() + segundos
            self.fallos_por_proveedor[prov] = self.fallos_por_proveedor.get(prov, 0) + 1
            self.ultimo_error = f"{prov}: {err[:90]}"

    # ---------- Adaptadores de Proveedor ----------

    def _llamar_gemini(
        self, system: str, prompt: str, json_mode: bool = True, max_tokens: int = 320, timeout: int = 12
    ) -> tuple[str, str] | None:
        par = self._siguiente_llave("gemini")
        if not par:
            return None
        slot, key = par
        modelo = "gemini-2.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={key}"
        gen_cfg: dict[str, Any] = {
            "temperature": 1.0,
            "maxOutputTokens": max_tokens,
            "thinkingConfig": {"thinkingBudget": 0},
        }
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": _UA},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.loads(r.read().decode("utf-8"))
            parts = (((d.get("candidates") or [{}])[0]).get("content") or {}).get("parts") or []
            txt = "".join(str(p.get("text") or "") for p in parts).strip()
            return (txt, modelo) if txt else None
        except urllib.error.HTTPError as e:
            espera = 420 if e.code == 429 else 240 if e.code == 403 else 600 if e.code == 401 else 60
            self._penalizar_slot(slot, "gemini", espera, f"HTTP {e.code}")
            return None
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError) as e:
            self._penalizar_slot(slot, "gemini", 45, str(e))
            return None

    def _llamar_openai_compat(
        self, prov: str, url: str, modelo: str, system: str, prompt: str,
        json_mode: bool = True, max_tokens: int = 340, timeout: int = 12,
    ) -> tuple[str, str] | None:
        par = self._siguiente_llave(prov)
        if not par:
            return None
        slot, key = par
        payload: dict[str, Any] = {
            "model": modelo,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.95,
            "max_tokens": max_tokens,
        }
        if json_mode and prov != "openrouter":
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": _UA,
        }
        if prov == "openrouter":
            headers["HTTP-Referer"] = "http://127.0.0.1:9000"
            headers["X-Title"] = "Mundo Ranuk v4"
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.loads(r.read().decode("utf-8"))
            txt = (((d.get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
            txt = str(txt).strip()
            return (txt, modelo) if txt else None
        except urllib.error.HTTPError as e:
            espera = 180 if e.code in (429, 402) else 300 if e.code in (401, 404) else 60
            self._penalizar_slot(slot, prov, espera, f"HTTP {e.code}")
            return None
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError) as e:
            self._penalizar_slot(slot, prov, 45, str(e))
            return None

    def _llamar_ollama(
        self, system: str, prompt: str, schema: dict[str, Any] | None = None,
        max_tokens: int = 240, timeout: int = 22,
    ) -> tuple[str, str] | None:
        modelo = cfg.MODEL_NARRADOR
        body: dict[str, Any] = {
            "model": modelo,
            "prompt": prompt,
            "system": system,
            "stream": False,
            "think": False,
            "options": {"num_predict": max_tokens, "temperature": 1.0, "top_p": 0.95},
        }
        if schema:
            body["format"] = schema
        req = urllib.request.Request(
            f"{cfg.OLLAMA_URL}/api/generate",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.load(r)
            txt = str(d.get("response") or "").strip()
            return (txt, modelo) if txt else None
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError) as e:
            with self._lock:
                self.fallos_por_proveedor["ollama"] = self.fallos_por_proveedor.get("ollama", 0) + 1
                self.ultimo_error = f"ollama: {str(e)[:80]}"
            return None

    def completar(
        self,
        system: str,
        prompt: str,
        *,
        json_mode: bool = True,
        ollama_schema: dict[str, Any] | None = None,
        max_tokens: int = 340,
        manual: bool = False,
    ) -> tuple[str, str]:
        """Devuelve (texto, proveedor_usado). Vacío si está deshabilitado o en cooldown."""
        if not self._puede_llamar(manual=manual):
            return "", ""

        t0 = time.monotonic()
        if self.modo == "local":
            orden = ["ollama"]
        else:
            # Balancear Gemini y Groq en round-robin para evitar saturar la cuota RPM de Gemini
            with self._lock:
                empezar_groq = (self._prov_rr % 2 == 1) and bool(self._keys.get("groq"))
                self._prov_rr += 1
            orden = (["groq", "gemini", "openrouter", "ollama"] if empezar_groq
                     else ["gemini", "groq", "openrouter", "ollama"])
        for prov in orden:
            res: tuple[str, str] | None = None
            if prov == "gemini":
                # Probar hasta 2 llaves disponibles si la primera devuelve 429
                for _ in range(min(2, max(1, len(self._keys.get("gemini", []))))):
                    res = self._llamar_gemini(system, prompt, json_mode=json_mode, max_tokens=max_tokens)
                    if res and res[0]:
                        break
            elif prov == "groq":
                res = self._llamar_openai_compat(
                    "groq",
                    "https://api.groq.com/openai/v1/chat/completions",
                    "qwen/qwen3.8-27b",
                    system, prompt, json_mode=json_mode, max_tokens=max_tokens,
                )
            elif prov == "openrouter":
                res = self._llamar_openai_compat(
                    "openrouter",
                    "https://openrouter.ai/api/v1/chat/completions",
                    "openrouter/free",
                    system, prompt, json_mode=False, max_tokens=max_tokens,
                )
            elif prov == "ollama":
                res = self._llamar_ollama(system, prompt, schema=ollama_schema, max_tokens=max_tokens, timeout=12)

            if res and res[0]:
                ms = int((time.monotonic() - t0) * 1000)
                self._marcar_llamada(prov, res[1], ms, manual=manual)
                return res[0], prov
        return "", ""

    # ---------- 1. Invención Inteligente de EventBlueprints ----------

    def inventar_blueprint(
        self,
        snap: dict[str, Any],
        anio: int,
        *,
        forzar_absurdo: bool = False,
        zona: tuple[float, float] | None = None,
        manual: bool = False,
    ) -> tuple[EventBlueprint | None, str]:
        """Usa Gemini/Groq/Ollama para inventar un suceso inédito anclado al mundo real."""
        ciudades = [l["nombre"] for l in snap.get("lugares", []) if l.get("ciudad") and not l.get("caida")][:5]
        facciones = [f["nombre"] for f in snap.get("facciones", [])][:5] or [g["nombre"] for g in snap.get("gremios", [])][:5]
        reliquias = [r["nombre"] for r in snap.get("reliquias", [])][-3:]
        lider = (snap.get("lider") or {}).get("nombre", "")
        recientes = [e.get("titular", "") for e in snap.get("eventos_recientes", [])[-4:] if e.get("titular")]
        with self._lock:
            prev_ai = [c.get("nombre", "") for c in self.ultimas_creaciones[-8:] if c.get("nombre")]

        tono_extra = (
            "TIENE que ser deliciosamente ABSURDO, surrealista o paradójico (con humor seco y serio de crónica oficial)."
            if forzar_absurdo
            else "Puede ser lógico-histórico, ecológico, geopolítico, científico, cósmico o absurdamente surrealista: sorprendé."
        )
        system = (
            f"Sos el motor de invención emergente de Mundo Ranuk, bajo la ley de {cfg.SOBERANA} y el dios {cfg.DIOS}. "
            "Inventás eventos completamente inéditos, memorables, originales y concretos en español rioplatense/neutro limpio. "
            "Prohibido clichés genéricos y prohibido repetir fórmulas como 'Inversión de Mareas' o sustantivos ya usados abajo. "
            "Usá los placeholders literales {ciudad}, {faccion} y {agente} en la plantilla. "
            "Respondé EXCLUSIVAMENTE un objeto JSON válido con las claves exactas: "
            "nombre (string <=50 chars, SIN llaves como {ciudad}), dominio (uno de: " + ", ".join(sorted(DOMINIOS)) + "), "
            "logica (uno de: logica, extranha, absurda, cosmica), "
            "titular (string <=85 chars, estilo diario), "
            "plantilla (string <=230 chars con {ciudad}, {faccion}, {agente}), "
            "sobre (uno de: " + ", ".join(_SOBRE_VALIDOS) + "), "
            "signo ('sube' o 'baja'), fuerza (1, 2 o 3), importancia (entero 65..86)."
        )
        prompt = (
            f"Estado actual del mundo (Año {anio}, Era '{snap.get('era', 'Primera Edad')}'):\n"
            f"- Población: {snap.get('poblacion', 0)}, Clima: {snap.get('clima', 'despejado')}, Caos: {int(snap.get('caos', 0.5)*100)}%\n"
            f"- Ciudades vivas: {', '.join(ciudades) or 'aldea inicial'}\n"
            f"- Facciones: {', '.join(facciones) or 'Fieles de Ranukita'}\n"
            f"- Líder: {lider or 'ninguno'} · Reliquias: {', '.join(reliquias) or 'ninguna'}\n"
            f"- Últimos hechos (NO repetir temática): {' | '.join(recientes) or 'recién inicia'}\n"
            + (f"- Eventos IA previos (PROHIBIDO repetir estructura o palabras clave): {' | '.join(prev_ai)}\n" if prev_ai else "")
            + (f"- Foco geográfico señalado en el mapa: ({zona[0]:.0f}, {zona[1]:.0f})\n" if zona else "")
            + f"{tono_extra}\nDevolvé solo el JSON."
        )
        txt, prov = self.completar(system, prompt, json_mode=True, max_tokens=360, manual=manual)
        if not txt:
            return None, ""
        item = _extraer_json(txt)
        if not item:
            return None, ""

        nombre = re.sub(r"\{[a-z_]+\}", "", str(item.get("nombre") or ""), flags=re.I)
        nombre = " ".join(nombre.split()).strip(" ,;:-")[:54]
        plantilla = str(item.get("plantilla") or "").strip()[:240]
        titular = str(item.get("titular") or nombre).strip().strip('"«»').rstrip(".")[:92]
        dom = str(item.get("dominio") or ("absurdo" if forzar_absurdo else "cultura")).strip().lower()
        logica = str(item.get("logica") or ("absurda" if forzar_absurdo else "extranha")).strip().lower()
        sobre = str(item.get("sobre") or "cultura").strip().lower()
        signo = -1 if str(item.get("signo") or "sube").strip().lower() in ("baja", "-1", "negativo") else 1
        try:
            fuerza = max(1, min(3, int(item.get("fuerza") or 2)))
        except (TypeError, ValueError):
            fuerza = 2
        try:
            imp = max(62, min(86, int(item.get("importancia") or 78)))
        except (TypeError, ValueError):
            imp = 78

        if len(nombre) < 4 or len(plantilla) < 18 or _tiene_caracteres_ajenos(nombre + plantilla + titular):
            return None, ""
        if dom not in DOMINIOS:
            dom = "absurdo" if forzar_absurdo else "cultura"
        if logica not in _LOGICAS_VALIDAS:
            logica = "absurda" if forzar_absurdo else "extranha"
        if sobre not in _SOBRE_VALIDOS:
            sobre = "cultura"

        dom_meta = DOMINIOS[dom]
        bp = EventBlueprint(
            id=f"gen_ai_{prov}_{anio}_{abs(hash(nombre + plantilla)) % 100000}",
            nombre=nombre,
            dominio=dom,
            logica=logica,
            peso=1.65,
            importancia=imp,
            color=dom_meta["color"],
            icono=dom_meta["icono"],
            vector_tipo=dom_meta["vector"],
            plantillas=[plantilla],
            titulares=[titular],
            efectos=[{"sobre": sobre, "signo": signo, "fuerza": fuerza}],
            puede_iniciar_arco=True,
            generacion=1,
            padres=[f"ai:{prov}"],
            creado_en_anio=anio,
            origen=f"ia:{prov}",
        )
        with self._lock:
            self.ultimas_creaciones.append({
                "nombre": bp.nombre,
                "dominio": bp.dominio,
                "logica": bp.logica,
                "proveedor": prov,
                "anio": anio,
                "ts": int(time.time()),
            })
            del self.ultimas_creaciones[:-16]
        return bp, prov

    # ---------- 2. Capítulos Dinámicos para Arcos Narrativos ----------

    def narrar_capitulo_arco(
        self,
        arco: Any,
        rama: str,
        snap: dict[str, Any],
        *,
        manual: bool = False,
    ) -> tuple[dict[str, str] | None, str]:
        """Crea un giro narrativo original para la siguiente etapa de un Arco."""
        if not self.enriquecer_arcos:
            return None, ""
        historial = " -> ".join((arco.historial or [])[-3:])
        system = (
            f"Sos el dramaturgo emergente de Mundo Ranuk ({cfg.SOBERANA}). "
            "Continuás un arco narrativo en español limpio, concreto y sorprendente. "
            "Respondé SOLO JSON con: etiqueta (2-3 palabras), titular (<=85 chars), texto (1-2 frases <=210 chars)."
        )
        prompt = (
            f"Arco: «{arco.titulo}» (dominio {arco.dominio}, etapa {arco.etapa}/{arco.max_etapas}, "
            f"ciudad {arco.ciudad_foco or 'la aldea'}, facción {arco.faccion_foco or 'los ciudadanos'}, "
            f"protagonista {arco.protagonista or 'un cronista'}).\n"
            f"Dirección del azar para este capítulo: {rama}.\n"
            f"Qué pasó antes: {historial}\n"
            f"Clima actual: {snap.get('clima', 'despejado')}, caos {int(snap.get('caos', 0.5)*100)}%.\n"
            "Escribí el siguiente giro/desenlace coherente (o brillantemente absurdo si la rama es absurdo). Solo JSON."
        )
        txt, prov = self.completar(system, prompt, json_mode=True, max_tokens=260, manual=manual)
        if not txt:
            return None, ""
        item = _extraer_json(txt)
        if not item:
            return None, ""
        titular = str(item.get("titular") or "").strip().strip('"«»').rstrip(".")[:90]
        texto = str(item.get("texto") or "").strip()[:220]
        etiqueta = str(item.get("etiqueta") or rama.replace("_", " ").title()).strip()[:28]
        if len(texto) < 20 or len(titular) < 6 or _tiene_caracteres_ajenos(titular + texto):
            return None, ""
        return {"titular": titular, "texto": texto, "etiqueta": etiqueta}, prov

    # ---------- 3. Titulares Inteligentes de Alto Impacto ----------

    def titular_inteligente(
        self, ev: dict[str, Any], contexto: str = "", *, manual: bool = False
    ) -> tuple[str, str]:
        if not self.enriquecer_titulares:
            return "", ""
        tono = (
            "Tono absolutamente serio e imperturbable de diario para realzar lo absurdo."
            if ev.get("logica") == "absurda"
            else "Tono evocador y breve."
            if ev.get("logica") == "cosmica"
            else "Tono de cable histórico incisivo."
        )
        system = (
            f"Sos el jefe de redacción del diario de Mundo Ranuk ({cfg.SOBERANA} y {cfg.DIOS}). "
            "Respondé SOLO JSON: {\"titular\": \"...\"}. Máximo 12 palabras, español limpio, sin comillas ni punto final."
        )
        prompt = (
            f"Año {ev.get('anio', 0)}, {contexto}\n"
            f"Dominio: {ev.get('dominio', ev.get('tipo', ''))}. {tono}\n"
            f"Hecho: {ev.get('texto', '')}\nSolo JSON."
        )
        txt, prov = self.completar(system, prompt, json_mode=True, max_tokens=90, manual=manual)
        if not txt:
            return "", ""
        item = _extraer_json(txt)
        tit = str((item or {}).get("titular") or "").strip().strip('"«»').rstrip(".")
        if not tit or len(tit) > 125 or _tiene_caracteres_ajenos(tit):
            return "", ""
        return tit, prov

    # ---------- 4. Informe Analítico Rápido para /stats ----------

    def informe_inteligente(self, contexto: str, *, manual: bool = True) -> tuple[str, str]:
        """Genera un análisis de 3-4 frases en español impecable (<1.2s con Gemini)."""
        system = (
            f"Sos el analista histórico de Mundo Ranuk ({cfg.SOBERANA} y {cfg.DIOS}). "
            "Recibís estadísticas reales y redactás un diagnóstico conciso de 3 a 4 frases "
            "en español impecable (con tildes correctas: ánimo, población, civilización), "
            "sin listas ni encabezados. Devolvé SOLO JSON: {\"informe\": \"...\"}."
        )
        txt, prov = self.completar(
            system, contexto + "\n\nRedactá el informe analítico breve.", json_mode=True, max_tokens=280, manual=manual
        )
        if not txt:
            return "", ""
        item = _extraer_json(txt)
        inf = " ".join(str((item or {}).get("informe") or "").split()).strip()
        if len(inf) < 40 or _tiene_caracteres_ajenos(inf):
            return "", ""
        return inf, prov

    # ---------- 5. Biografía Histórica de Personaje ----------

    def biografia_personaje(self, ficha: dict[str, Any], *, manual: bool = True) -> tuple[str, str]:
        """Redacta una biografía vívida de 3-4 frases en español a partir de los hechos reales."""
        system = (
            f"Sos el biógrafo oficial del Archivo de Mundo Ranuk (bajo {cfg.SOBERANA} y {cfg.DIOS}). "
            "Recibís una ficha factual de un ciudadano o leyenda histórica y redactás una biografía breve, "
            "evocadora y precisa de 3 a 4 frases en español impecable (con tildes correctas). "
            "Usá SOLO los hechos provistos (oficio, ciudad, rasgos, reliquia, memorias, gesta o mandato) "
            "sin inventar fechas ni hazañas que contradigan la ficha. "
            "Devolvé SOLO JSON: {\"biografia\": \"...\"}."
        )
        lineas = [
            f"Nombre: {ficha.get('nombre', 'Desconocido')}",
            f"Categoría: {ficha.get('categoria', 'Ciudadano')}",
            f"Era y año de referencia: {ficha.get('era', '')} · Año {ficha.get('anio', 0)}",
        ]
        if ficha.get("oficio"):
            lineas.append(f"Oficio: {ficha['oficio']}")
        if ficha.get("ciudad"):
            lineas.append(f"Ciudad: {ficha['ciudad']}")
        if ficha.get("faccion"):
            lineas.append(f"Facción: {ficha['faccion']}")
        if ficha.get("edad") is not None:
            lineas.append(f"Edad: {ficha['edad']} años")
        if ficha.get("rasgos"):
            lineas.append(f"Rasgos: {', '.join(ficha['rasgos'])}")
        if ficha.get("reliquia"):
            lineas.append(f"Reliquia que porta: {ficha['reliquia']}")
        if ficha.get("conocimiento"):
            lineas.append(f"Saber acumulado: {ficha['conocimiento']}")
        if ficha.get("riqueza"):
            lineas.append(f"Fortuna personal: {ficha['riqueza']}")
        if ficha.get("mandato"):
            lineas.append(f"Mandato: {ficha['mandato']}")
        if ficha.get("gesta"):
            lineas.append(f"Gesta legendaria: {ficha['gesta']}")
        if ficha.get("memorias"):
            lineas.append("Memorias vividas:\n- " + "\n- ".join(str(m) for m in ficha["memorias"][-6:]))

        txt, prov = self.completar(
            system,
            "\n".join(lineas) + "\n\nRedactá la biografía en 3-4 frases. Solo JSON.",
            json_mode=True, max_tokens=260, manual=manual,
        )
        if not txt:
            return "", ""
        item = _extraer_json(txt)
        bio = " ".join(str((item or {}).get("biografia") or "").split()).strip()
        if len(bio) < 40 or _tiene_caracteres_ajenos(bio):
            return "", ""
        return bio, prov

    # ---------- 6. Crónica de Capítulo Histórico y Síntesis "Hasta Hoy" ----------

    def narrar_capitulo_historia(self, cap: dict[str, Any], *, manual: bool = True) -> tuple[str, str]:
        """Redacta un párrafo histórico claro y preciso para un siglo/época de la sociedad."""
        system = (
            f"Sos el historiador jefe del Archivo de Mundo Ranuk ({cfg.SOBERANA} y {cfg.DIOS}). "
            "Recibís datos reales de un siglo o época y redactás una síntesis clara de 3 a 4 frases "
            "en español impecable (con tildes correctas): qué cambió en la sociedad, qué hitos la "
            "marcaron y cómo terminó ese período. Sin listas ni markdown. "
            "Devolvé SOLO JSON: {\"relato\": \"...\"}."
        )
        datos = cap.get("datos") or {}
        hitos = [h.get("titular") or h.get("texto", "") for h in (datos.get("hitos") or [])[:5]]
        leys = [f"{l.get('nombre','')} {l.get('titulo','')} (año {l.get('anio',0)})" for l in (datos.get("leyendas") or [])[:4]]
        prompt = (
            f"Período: {cap.get('titulo', '')} (Años {cap.get('anio_ini', 0)}–{cap.get('anio_fin', 0)})\n"
            f"Era: {cap.get('era', '')}\n"
            f"Resumen numérico: {cap.get('resumen', '')}\n"
            + (f"Leyendas: {', '.join(leys)}\n" if leys else "")
            + (f"Hitos destacados:\n- " + "\n- ".join(hitos) + "\n" if hitos else "")
            + "\nRedactá la síntesis histórica en 3-4 frases. Solo JSON."
        )
        txt, prov = self.completar(system, prompt, json_mode=True, max_tokens=280, manual=manual)
        if not txt:
            return "", ""
        item = _extraer_json(txt)
        rel = " ".join(str((item or {}).get("relato") or "").split()).strip()
        if len(rel) < 45 or _tiene_caracteres_ajenos(rel):
            return "", ""
        return rel, prov

    def resumen_global_historia(self, contexto: str, *, manual: bool = True) -> tuple[str, str]:
        """Redacta el resumen ejecutivo «Hasta el Año Actual» de toda la civilización (4-5 frases)."""
        system = (
            f"Sos el cronista oficial de Mundo Ranuk ({cfg.SOBERANA} y {cfg.DIOS}). "
            "Le contás a Emilio de manera simple, certera y sin relleno qué pasó en toda la historia "
            "de esta sociedad desde el Año 0 hasta hoy: cómo evolucionó, qué transformaciones recientes "
            "importan de verdad y cuál es la situación actual. 4 a 5 frases en español impecable, "
            "sin listas ni encabezados. Devolvé SOLO JSON: {\"resumen\": \"...\"}."
        )
        txt, prov = self.completar(
            system,
            contexto + "\n\nRedactá el resumen ejecutivo hasta el año actual. Solo JSON.",
            json_mode=True, max_tokens=340, manual=manual,
        )
        if not txt:
            return "", ""
        item = _extraer_json(txt)
        res = " ".join(str((item or {}).get("resumen") or "").split()).strip()
        if len(res) < 55 or _tiene_caracteres_ajenos(res):
            return "", ""
        return res, prov

    def resumen_milenio(self, contexto: str, *, manual: bool = True) -> tuple[str, str]:
        """Redacta una crónica concisa (3-4 frases) de los últimos 1,000 años."""
        system = (
            f"Sos el cronista mayor de Mundo Ranuk ({cfg.SOBERANA} y {cfg.DIOS}). "
            "Resumís los últimos 1,000 años de historia de la sociedad en 3 a 4 frases claras "
            "en español impecable (con tildes correctas): qué grandes cambios ocurrieron, "
            "quiénes dejaron huella y en qué momento está la civilización hoy. "
            "Sin listas ni markdown. Devolvé SOLO JSON: {\"resumen\": \"...\"}."
        )
        txt, prov = self.completar(
            system,
            contexto + "\n\nRedactá la síntesis de los últimos 1,000 años. Solo JSON.",
            json_mode=True, max_tokens=280, manual=manual,
        )
        if not txt:
            return "", ""
        item = _extraer_json(txt)
        res = " ".join(str((item or {}).get("resumen") or "").split()).strip()
        if len(res) < 45 or _tiene_caracteres_ajenos(res):
            return "", ""
        return res, prov
