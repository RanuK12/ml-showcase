"""Menú interactivo moderno de Telegram para Mundo Ranuk v5.0.

Provee:
- Persistent Quick-Dock (`ReplyKeyboardMarkup` con botón `web_app` cuando hay túnel HTTPS).
- Hub inline con 5 sub-vistas (`home`, `historia`, `mundo`, `poderes`, `control`) editables in-place.
- Despachador unificado de acciones (`mundo:*` y textos del dock) usado por:
  - `/api/telegram/menu` en `server.py`
  - `bridge_v2.py`
  - Skill de OpenClaw (`~/.openclaw/workspace/skills/mundo-ranuk/SKILL.md`)
  - CLI (`python3 -m ranuk_world.tg_menu`)
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from . import config as cfg
from .telegram_hub import _cargar_credenciales_tg

API_BASE = os.environ.get("RANUK_WORLD_URL", f"http://127.0.0.1:{cfg.PORT}").rstrip("/")

_ICONO_ESTACION = {
    "primavera": "🌸",
    "verano": "☀️",
    "otono": "🍂",
    "invierno": "❄️",
}
_NOMBRE_ESTACION = {
    "primavera": "Primavera",
    "verano": "Verano",
    "otono": "Otoño",
    "invierno": "Invierno",
}

# Normalización de etiquetas del ReplyKeyboard (Quick-Dock) hacia callbacks `mundo:*`
_ALIAS_DOCK = {
    "🌍 menú mundo": "mundo:menu:home",
    "🌍 menu mundo": "mundo:menu:home",
    "menú mundo": "mundo:menu:home",
    "menu mundo": "mundo:menu:home",
    "mundo": "mundo:menu:home",
    "/mundo": "mundo:menu:home",
    "/mundo_ranuk": "mundo:menu:home",
    "📱 activar mapa": "mundo:activar_miniapp",
    "activar mapa": "mundo:activar_miniapp",
    "📱 mapa vivo": "mundo:activar_miniapp",
    "🔥 últ. 1000 años": "mundo:milenio",
    "🔥 ult. 1000 años": "mundo:milenio",
    "🔥 últ. 1000 anios": "mundo:milenio",
    "últ. 1000 años": "mundo:milenio",
    "ult. 1000 años": "mundo:milenio",
    "👑 autoridad": "mundo:autoridad",
    "autoridad": "mundo:autoridad",
    "🗺 por lugar": "mundo:lugares",
    "por lugar": "mundo:lugares",
    "⚡ poderes": "mundo:menu:poderes",
    "poderes": "mundo:menu:poderes",
    "🕰 línea de tiempo": "mundo:linea_tiempo",
    "📖 dossier": "mundo:dossier",
}


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val))


def _fmt_num(n: Any) -> str:
    try:
        v = float(n)
    except (TypeError, ValueError):
        return "0"
    if abs(v) >= 1_000_000:
        return f"{v / 1_000_000:.1f}M"
    if abs(v) >= 10_000:
        return f"{v / 1_000:.1f}k"
    return f"{int(round(v)):,}".replace(",", ".")


def _api_get(path: str, timeout: int = 20) -> dict[str, Any]:
    with urllib.request.urlopen(f"{API_BASE}{path}", timeout=timeout) as r:
        data = json.load(r)
    return data if isinstance(data, dict) else {"data": data}


def _api_post(path: str, payload: dict[str, Any] | None = None, timeout: int = 20) -> dict[str, Any]:
    body = json.dumps(payload or {}).encode("utf-8")
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.load(r)
    return data if isinstance(data, dict) else {"data": data}


def _tg_call(method: str, body: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    if dry_run:
        return {"ok": True, "dry_run": True, "method": method, "result": {"message_id": 0}}
    tok, cid_default, _ = _cargar_credenciales_tg()
    if not tok:
        return {"ok": False, "error": "sin token de Telegram"}
    payload = dict(body)
    if "chat_id" not in payload or not payload["chat_id"]:
        if not cid_default:
            return {"ok": False, "error": "sin TG_CHAT_ID"}
        payload["chat_id"] = int(cid_default) if str(cid_default).lstrip("-").isdigit() else cid_default
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{tok}/{method}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            res = json.load(r)
        return res if isinstance(res, dict) else {"ok": False, "error": "respuesta inválida"}
    except urllib.error.HTTPError as e:
        err_txt = ""
        try:
            err_txt = e.read().decode("utf-8", errors="replace")[:220]
        except Exception:
            err_txt = str(e)
        return {"ok": False, "error": f"HTTP {e.code}: {err_txt}"}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}


def obtener_miniapp_url() -> str:
    """Devuelve la URL HTTPS activa de `/miniapp` si el túnel está levantado."""
    try:
        d = _api_get("/api/tg/webapp/status", timeout=2)
        u = str(d.get("miniapp_url") or "").strip()
        return u if u.startswith("https://") else ""
    except Exception:
        return ""


def _cta_mapa(miniapp_url: str = "", label_https: str = "📱 Abrir Mapa 3D/2D en Vivo") -> dict[str, Any]:
    if miniapp_url and miniapp_url.startswith("https://"):
        return {"text": label_https, "web_app": {"url": miniapp_url}}
    return {"text": "🌐 Activar Mapa Mini App (HTTPS)", "callback_data": "mundo:activar_miniapp"}


def build_reply_keyboard(miniapp_url: str = "") -> dict[str, Any]:
    """Quick-Dock persistente en la base del chat de Telegram."""
    url = miniapp_url or ""
    mapa_btn: dict[str, Any] = (
        {"text": "📱 Mapa Vivo", "web_app": {"url": url}}
        if url.startswith("https://")
        else {"text": "📱 Activar Mapa"}
    )
    return {
        "keyboard": [
            [{"text": "🌍 Menú Mundo"}, mapa_btn, {"text": "🔥 Últ. 1000 Años"}],
            [{"text": "👑 Autoridad"}, {"text": "🗺 Por Lugar"}, {"text": "⚡ Poderes"}],
        ],
        "resize_keyboard": True,
        "is_persistent": True,
        "input_field_placeholder": "Tocá un botón de Mundo Ranuk…",
    }


def build_quick_alert_keyboard(miniapp_url: str = "") -> dict[str, Any]:
    """Barra compacta de 1 fila que se adjunta a las alertas automáticas."""
    url = miniapp_url
    row: list[dict[str, Any]] = []
    if url and url.startswith("https://"):
        row.append({"text": "📱 Mapa", "web_app": {"url": url}})
    row.append({"text": "🌍 Menú", "callback_data": "mundo:menu:home"})
    row.append({"text": "🔥 1000 años", "callback_data": "mundo:milenio"})
    return {"inline_keyboard": [row]}


def _resumen_estado_vivo(state_data: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
    """Genera el encabezado en vivo y devuelve el snapshot."""
    if state_data is None:
        try:
            state_data = _api_get("/api/state", timeout=8)
        except Exception:
            state_data = {}
    snap = state_data.get("snapshot") if isinstance(state_data.get("snapshot"), dict) else (state_data or {})
    era = _esc(snap.get("era") or "Edad actual")
    anio = int(snap.get("anio") or 0)
    est = str(snap.get("estacion") or "primavera")
    est_ico = _ICONO_ESTACION.get(est, "🌍")
    est_nom = _NOMBRE_ESTACION.get(est, est.capitalize())
    pob = int(snap.get("poblacion") or 0)
    rsi = int(round(float(snap.get("rsi") or 50)))
    recursos = snap.get("recursos") if isinstance(snap.get("recursos"), dict) else {}
    oro = _fmt_num(recursos.get("oro", 0))
    visitantes = len(snap.get("visitantes") or [])
    objetos = len(snap.get("objetos_mundo") or [])
    lider_obj = snap.get("lider")
    if isinstance(lider_obj, dict):
        lider = _esc(lider_obj.get("nombre") or "Consejo")
    elif isinstance(lider_obj, str) and lider_obj.strip():
        lider = _esc(lider_obj)
    else:
        lider = "Consejo"
    tick_seg = float(state_data.get("tick_segundos", snap.get("tick_segundos", 0)) or 0)
    ritmo_txt = "⏸ Pausa" if tick_seg <= 0 else f"⏩ {int(round(state_data.get('anios_por_dia', 0) or 0)):,} años/día".replace(",", ".")

    est_info = snap.get("estacion_info") if isinstance(snap.get("estacion_info"), dict) else {}
    est_ico = str(est_info.get("icono") or _ICONO_ESTACION.get(est, "🌍"))
    est_nom = _esc(est_info.get("nombre") or _NOMBRE_ESTACION.get(est, est.capitalize()))
    sub_res = snap.get("subsuelo_resumen") if isinstance(snap.get("subsuelo_resumen"), dict) else {}
    sub_pct = float(sub_res.get("porcentaje_descubierto") or 0.0)
    header = (
        f"🌍 <b>MUNDO RANUK v7.0</b> · <i>{era}</i>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📅 <b>Año {anio:,}</b> · {est_ico} {est_nom} · {ritmo_txt}\n"
        f"👥 <b>{pob}</b> hab · 📊 RSI <b>{rsi}</b> · 🪙 <b>{oro}</b>\n"
        f"👑 <b>Autoridad:</b> {lider}\n"
        f"🌀 Visitantes: <b>{visitantes}</b> · 🧭 Objetos: <b>{objetos}</b> · 🕳️ Subsuelo: <b>{sub_pct:.1f}%</b>\n"
    ).replace(f"{anio:,}", f"{anio:,}".replace(",", "."))
    return header, snap


def build_panel(
    vista: str = "home",
    miniapp_url: str | None = None,
    state_data: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Devuelve (texto_html, reply_markup_inline) para las 5 vistas del hub."""
    v = (vista or "home").strip().lower()
    if v not in ("home", "historia", "mundo", "poderes", "control"):
        v = "home"
    url = obtener_miniapp_url() if miniapp_url is None else miniapp_url
    header, _ = _resumen_estado_vivo(state_data)

    if v == "historia":
        texto = (
            f"{header}\n"
            f"📜 <b>Crónica &amp; Historia</b>\n"
            f"Elegí qué archivo milenario consultar:"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "🕰 Línea de Tiempo", "callback_data": "mundo:linea_tiempo"},
                    {"text": "🔥 Últ. 1,000 Años", "callback_data": "mundo:milenio"},
                ],
                [
                    {"text": "📖 Dossier Completo", "callback_data": "mundo:dossier"},
                    {"text": "📚 Saber & Obras", "callback_data": "mundo:saber"},
                ],
                [{"text": "◀️ Menú Principal", "callback_data": "mundo:menu:home"}],
            ]
        }
        return texto, kb

    if v == "mundo":
        texto = (
            f"{header}\n"
            f"🧭 <b>Mundo Vivo &amp; Sociedad</b>\n"
            f"Inspeccioná quién gobierna, qué pasa en cada ciudad y las tensiones actuales:"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "👑 Máxima Autoridad", "callback_data": "mundo:autoridad"},
                    {"text": "🗺 Por Lugar", "callback_data": "mundo:lugares"},
                ],
                [
                    {"text": "👥 Personajes", "callback_data": "mundo:gente"},
                    {"text": "⚔️ Conflictos", "callback_data": "mundo:conflictos"},
                ],
                [
                    {"text": "📊 Estadísticas", "callback_data": "mundo:stats"},
                    {"text": "◀️ Menú Principal", "callback_data": "mundo:menu:home"},
                ],
            ]
        }
        return texto, kb

    if v == "poderes":
        texto = (
            f"{header}\n"
            f"⚡ <b>Poderes del Hacedor</b>\n"
            f"Intervení ahora mismo en la simulación:"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "🎲 Evento Random", "callback_data": "mundo:poder:evento"},
                    {"text": "🐐 Evento Absurdo", "callback_data": "mundo:poder:absurdo"},
                ],
                [
                    {"text": "✨ Inventar con IA", "callback_data": "mundo:poder:ia"},
                    {"text": "🌀 Visitante Planar", "callback_data": "mundo:poder:visitante"},
                ],
                [
                    {"text": "☄️ Megadesastre", "callback_data": "mundo:poder:desastre"},
                    {"text": "🜲 Turno del Hacedor", "callback_data": "mundo:poder:hacedor"},
                ],
                [{"text": "◀️ Menú Principal", "callback_data": "mundo:menu:home"}],
            ]
        }
        return texto, kb

    if v == "control":
        estado_wa = f"✅ HTTPS activo" if url else "🔌 Túnel apagado"
        texto = (
            f"{header}\n"
            f"🕰 <b>Ritmo &amp; Control</b> · Mini App: <i>{estado_wa}</i>\n"
            f"Ajustá la velocidad del tiempo, creá un backup portable o gestioná la Mini App:"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "⏸ Pausar", "callback_data": "mundo:ritmo:congelado"},
                    {"text": "🐢 Lento", "callback_data": "mundo:ritmo:lento"},
                    {"text": "▶️ Normal", "callback_data": "mundo:ritmo:normal"},
                ],
                [
                    {"text": "⏩ Rápido", "callback_data": "mundo:ritmo:rapido"},
                    {"text": "⚡️ Turbo", "callback_data": "mundo:ritmo:turbo"},
                ],
                [
                    {"text": "💾 Crear Backup", "callback_data": "mundo:backup"},
                    {"text": "🌐 Activar/Ver Mini App", "callback_data": "mundo:activar_miniapp"},
                ],
                [{"text": "◀️ Menú Principal", "callback_data": "mundo:menu:home"}],
            ]
        }
        return texto, kb

    # home
    linea_wa = (
        f"📱 <i>Mini App HTTPS activa — tocá el botón de abajo para abrir el mapa táctil.</i>"
        if url
        else f"📱 <i>Tocá «Activar Mapa Mini App» para abrir el mapa 3D/2D desde el celular.</i>"
    )
    texto = f"{header}\n{linea_wa}"
    kb = {
        "inline_keyboard": [
            [_cta_mapa(url)],
            [
                {"text": "📜 Crónica & Historia", "callback_data": "mundo:menu:historia"},
                {"text": "🌍 Mundo Vivo", "callback_data": "mundo:menu:mundo"},
            ],
            [
                {"text": "⚡ Poderes del Hacedor", "callback_data": "mundo:menu:poderes"},
                {"text": "🕰 Ritmo & Control", "callback_data": "mundo:menu:control"},
            ],
            [
                {"text": "📖 Dossier Total (3x)", "callback_data": "mundo:dossier"},
                {"text": "🔄 Actualizar", "callback_data": "mundo:menu:home"},
            ],
        ]
    }
    return texto, kb


def _nav_reporte_kb(seccion: str, miniapp_url: str = "") -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [_cta_mapa(miniapp_url, "📱 Abrir Mapa")],
            [
                {"text": "🔄 Actualizar", "callback_data": f"mundo:{seccion}"},
                {"text": "◀️ Menú Principal", "callback_data": "mundo:menu:home"},
            ],
        ]
    }


def _normalizar_accion(accion: str) -> str:
    raw = (accion or "").strip()
    low = raw.lower()
    if low in _ALIAS_DOCK:
        return _ALIAS_DOCK[low]
    if raw.startswith("mundo:"):
        return raw
    if low.startswith("/mundo "):
        sub = low.split(" ", 1)[1].strip()
        return _ALIAS_DOCK.get(sub, f"mundo:{sub}")
    return raw


def enviar_menu_completo(
    chat_id: int | str | None = None,
    vista: str = "home",
    enviar_dock: bool = True,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Envía el Quick-Dock persistente (opcional) y la tarjeta inline principal."""
    url = obtener_miniapp_url()
    res_dock: dict[str, Any] = {}
    if enviar_dock:
        dock_txt = (
            "🎛 <b>Controles rápidos de Mundo Ranuk v5.0 activados</b>\n"
            "Usá los botones de abajo cuando quieras abrir el menú, el mapa o la crónica."
        )
        res_dock = _tg_call("sendMessage", {
            "chat_id": chat_id,
            "text": dock_txt,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
            "reply_markup": build_reply_keyboard(url),
        }, dry_run=dry_run)

    panel_txt, panel_kb = build_panel(vista, miniapp_url=url)
    res_hub = _tg_call("sendMessage", {
        "chat_id": chat_id,
        "text": panel_txt,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
        "reply_markup": panel_kb,
    }, dry_run=dry_run)

    return {
        "ok": bool(res_hub.get("ok")) and (not enviar_dock or bool(res_dock.get("ok"))),
        "vista": vista,
        "miniapp_url": url,
        "dock_ok": bool(res_dock.get("ok")) if enviar_dock else None,
        "hub_ok": bool(res_hub.get("ok")),
        "message_id": (res_hub.get("result") or {}).get("message_id"),
        "error": res_hub.get("error") or res_dock.get("error") or "",
    }


def _enviar_o_editar(
    texto: str,
    reply_markup: dict[str, Any],
    chat_id: int | str | None = None,
    message_id: int | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if message_id:
        r = _tg_call("editMessageText", {
            "chat_id": chat_id,
            "message_id": int(message_id),
            "text": texto[:3950],
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
            "reply_markup": reply_markup,
        }, dry_run=dry_run)
        if r.get("ok") or "message is not modified" in str(r.get("error", "")).lower():
            return r
    return _tg_call("sendMessage", {
        "chat_id": chat_id,
        "text": texto[:3950],
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
        "reply_markup": reply_markup,
    }, dry_run=dry_run)


def ejecutar_accion(
    accion: str,
    chat_id: int | str | None = None,
    message_id: int | None = None,
    send: bool = True,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Ejecuta un callback `mundo:*` o pulsación del Quick-Dock contra la API local."""
    act = _normalizar_accion(accion)
    url = obtener_miniapp_url()

    # 1) Sub-vistas del menú interactivo
    if act.startswith("mundo:menu:"):
        vista = act.split(":", 2)[2] or "home"
        texto, kb = build_panel(vista, miniapp_url=url)
        tg_res = _enviar_o_editar(texto, kb, chat_id, message_id, dry_run=dry_run) if send else {"ok": True}
        return {"ok": bool(tg_res.get("ok")), "accion": act, "vista": vista, "texto": texto, "reply_markup": kb}

    # 2) Activar / consultar Mini App HTTPS
    if act in ("mundo:activar_miniapp", "mundo:miniapp"):
        try:
            st = _api_post("/api/tg/webapp/tunnel", {"accion": "start", "registrar_menu": True}, timeout=12)
        except Exception as e:
            st = {"ultimo_error": str(e)}
        wa_url = str(st.get("miniapp_url") or "")
        for _ in range(16):
            if wa_url.startswith("https://"):
                break
            time.sleep(0.5)
            try:
                st = _api_get("/api/tg/webapp/status", timeout=4)
                wa_url = str(st.get("miniapp_url") or "")
            except Exception:
                pass
        if wa_url.startswith("https://"):
            txt = (
                f"📱 <b>Mini App de Mundo Ranuk ¡ACTIVA!</b>\n"
                f"URL segura HTTPS: <code>{_esc(wa_url)}</code>\n"
                f"{'✅ Botón del menú lateral de Telegram actualizado.' if st.get('menu_actualizado') else 'ℹ️ Túnel listo; usá el botón de abajo.'}"
            )
            kb = {
                "inline_keyboard": [
                    [{"text": "📱 Abrir Mapa 3D/2D en Vivo", "web_app": {"url": wa_url}}],
                    [{"text": "◀️ Menú Principal", "callback_data": "mundo:menu:home"}],
                ]
            }
            if send:
                _tg_call("sendMessage", {
                    "chat_id": chat_id,
                    "text": "🔄 Quick-Dock actualizado con acceso directo al mapa:",
                    "parse_mode": "HTML",
                    "reply_markup": build_reply_keyboard(wa_url),
                }, dry_run=dry_run)
        else:
            err = _esc(st.get("ultimo_error") or "aún negociando certificado con cloudflared")
            txt = (
                f"⏳ <b>Túnel HTTPS de la Mini App</b>\n"
                f"Estado: {err}\n"
                f"Local: <code>http://127.0.0.1:{cfg.PORT}/miniapp</code>"
            )
            kb = _nav_reporte_kb("activar_miniapp", "")
        tg_res = _tg_call("sendMessage", {
            "chat_id": chat_id, "text": txt, "parse_mode": "HTML",
            "disable_web_page_preview": True, "reply_markup": kb,
        }, dry_run=dry_run) if send else {"ok": True}
        return {"ok": bool(tg_res.get("ok")), "accion": act, "miniapp_url": wa_url, "texto": txt}

    # 3) Dossier completo (3 mensajes HTML)
    if act == "mundo:dossier":
        d = _api_get("/api/resumen?seccion=dossier", timeout=45)
        msgs = d.get("mensajes") or [d.get("texto", "Sin datos.")]
        ok_all = True
        if send:
            for i, m_txt in enumerate(msgs):
                extra = {"reply_markup": _nav_reporte_kb("dossier", url)} if i == len(msgs) - 1 else {}
                r = _tg_call("sendMessage", {
                    "chat_id": chat_id, "text": str(m_txt)[:3950],
                    "parse_mode": "HTML", "disable_web_page_preview": True, **extra,
                }, dry_run=dry_run)
                ok_all = ok_all and bool(r.get("ok"))
                if i < len(msgs) - 1 and not dry_run:
                    time.sleep(0.35)
        return {"ok": ok_all, "accion": act, "total": len(msgs)}

    # 4) Estadísticas con LLM
    if act == "mundo:stats":
        d = _api_get("/api/informe", timeout=180)
        txt = str(d.get("texto") or "Sin informe.")
        kb = _nav_reporte_kb("stats", url)
        tg_res = _tg_call("sendMessage", {
            "chat_id": chat_id, "text": txt[:3950], "parse_mode": "HTML",
            "disable_web_page_preview": True, "reply_markup": kb,
        }, dry_run=dry_run) if send else {"ok": True}
        return {"ok": bool(tg_res.get("ok")), "accion": act, "texto": txt}

    # 5) Poderes del Hacedor
    if act.startswith("mundo:poder:"):
        sub = act.split(":", 2)[2]
        if sub == "evento":
            _api_post("/api/events/trigger", {})
            msg = "🎲 <b>Evento aleatorio encolado</b> en el mundo vivo."
        elif sub == "absurdo":
            _api_post("/api/events/trigger", {"absurdo": True})
            msg = "🐐 <b>Evento absurdo desatado</b> — preparate para el caos."
        elif sub == "ia":
            r = _api_post("/api/ai/invent", {}, timeout=35)
            prov = _esc(r.get("proveedor") or "ia")
            bp_nom = _esc(((r.get("blueprint") or {}).get("nombre")) or "nuevo suceso")
            msg = f"✨ <b>Nuevo evento inventado ({prov}):</b> «{bp_nom}»"
        elif sub == "visitante":
            _api_post("/api/world/visitor", {})
            msg = "🌀 <b>Grieta planar abierta:</b> un visitante de otro plano ha llegado."
        elif sub == "desastre":
            _api_post("/api/world/disaster", {})
            msg = "☄️ <b>Megadesastre natural desatado</b> sobre el continente."
        elif sub == "hacedor":
            _api_get("/api/hacedor", timeout=35)
            msg = "🜲 <b>El Hacedor deliberó</b> y dejó su intervención en el mundo."
        else:
            msg = f"Poder desconocido: {_esc(sub)}"
        _, kb = build_panel("poderes", miniapp_url=url)
        tg_res = _tg_call("sendMessage", {
            "chat_id": chat_id, "text": msg, "parse_mode": "HTML",
            "disable_web_page_preview": True, "reply_markup": kb,
        }, dry_run=dry_run) if send else {"ok": True}
        return {"ok": bool(tg_res.get("ok")), "accion": act, "texto": msg}

    # 6) Control de ritmo
    if act.startswith("mundo:ritmo:"):
        preset = act.split(":", 2)[2]
        d = _api_get(f"/api/ritmo?preset={urllib.parse.quote(preset)}", timeout=10)
        if float(d.get("tick_segundos", 0) or 0) <= 0:
            msg = "⏸ <b>Mundo en pausa.</b> Tocá ▶️ Normal cuando quieras reanudar."
        else:
            msg = (
                f"⏩ Ritmo actualizado a <b>{_esc(d.get('preset') or preset)}</b>\n"
                f"Velocidad: <b>{d.get('anios_por_dia', 0)}</b> años del mundo por día real."
            )
        _, kb = build_panel("control", miniapp_url=url)
        tg_res = _enviar_o_editar(msg, kb, chat_id, message_id, dry_run=dry_run) if send else {"ok": True}
        return {"ok": bool(tg_res.get("ok")), "accion": act, "texto": msg}

    # 7) Backup portable inmediato
    if act == "mundo:backup":
        r = _api_post("/api/backup/now", {}, timeout=30)
        if r.get("ok"):
            kb_size = round(int(r.get("bytes_gz") or 0) / 1024)
            msg = (
                f"💾 <b>Backup portable creado</b>\n"
                f"Archivo: <code>{_esc(r.get('archivo') or 'latest.ranukworld.json.gz')}</code>\n"
                f"Año <b>{r.get('anio')}</b> · <b>{kb_size} KB</b> · {r.get('capitulos', 0)} capítulos"
            )
        else:
            msg = f"⚠️ No pude crear el backup: {_esc(r.get('error') or 'error')}"
        _, kb = build_panel("control", miniapp_url=url)
        tg_res = _tg_call("sendMessage", {
            "chat_id": chat_id, "text": msg, "parse_mode": "HTML",
            "disable_web_page_preview": True, "reply_markup": kb,
        }, dry_run=dry_run) if send else {"ok": True}
        return {"ok": bool(tg_res.get("ok")), "accion": act, "texto": msg}

    # 8) Secciones de reporte (/api/resumen?seccion=...)
    seccion = act.split(":", 1)[1] if act.startswith("mundo:") else "resumen"
    if seccion in (
        "linea_tiempo", "milenio", "autoridad", "lugares",
        "obras", "saber", "conflictos", "gente", "hacedor", "historia", "resumen",
    ):
        tout = 35 if seccion in ("linea_tiempo", "milenio") else 15
        d = _api_get(f"/api/resumen?seccion={urllib.parse.quote(seccion)}", timeout=tout)
        ritmo = d.get("ritmo") or {}
        pie = (
            "\n\n<i>⏸ El mundo está en pausa.</i>"
            if float(ritmo.get("tick_segundos", 0) or 0) <= 0
            else f"\n\n<i>⏩ {ritmo.get('anios_por_dia', 0)} años por día real</i>"
        )
        txt = str(d.get("texto") or "Sin datos.") + pie
        kb = _nav_reporte_kb(seccion, url)
        tg_res = _tg_call("sendMessage", {
            "chat_id": chat_id, "text": txt[:3950], "parse_mode": "HTML",
            "disable_web_page_preview": True, "reply_markup": kb,
        }, dry_run=dry_run) if send else {"ok": True}
        return {"ok": bool(tg_res.get("ok")), "accion": act, "seccion": seccion, "texto": txt}

    # Fallback: abrir menú principal
    return enviar_menu_completo(chat_id=chat_id, vista="home", enviar_dock=False, dry_run=dry_run) if send else {
        "ok": True, "accion": "mundo:menu:home"
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Menú interactivo Telegram de Mundo Ranuk v5.0")
    ap.add_argument("--send-hub", action="store_true", help="Envía la tarjeta inline principal")
    ap.add_argument("--send-dock", action="store_true", help="Envía también el Quick-Dock persistente")
    ap.add_argument("--vista", default="home", help="Vista inicial (home|historia|mundo|poderes|control)")
    ap.add_argument("--action", default="", help="Callback mundo:* o texto de botón del dock")
    ap.add_argument("--chat-id", default="", help="Chat ID destino opcional")
    ap.add_argument("--message-id", type=int, default=0, help="Message ID para editar in-place")
    args = ap.parse_args(argv)

    cid = args.chat_id or None
    mid = args.message_id or None
    if args.action:
        res = ejecutar_accion(args.action, chat_id=cid, message_id=mid, send=True)
    else:
        res = enviar_menu_completo(chat_id=cid, vista=args.vista, enviar_dock=bool(args.send_dock))
    print(json.dumps({"ok": res.get("ok"), "accion": res.get("accion") or res.get("vista"), "miniapp_url": res.get("miniapp_url", ""), "error": res.get("error", "")}, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
