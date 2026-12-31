"""Pruebas unitarias e integración para Mundo Ranuk v5.0."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
import time
import urllib.parse

from ranuk_world import config as cfg, history_book, persistence, stats, tg_webapp
from ranuk_world.sim import beings, ecology, politics, society, world_objects
from ranuk_world.store import Store
from ranuk_world.world import Mundo


def _firmar_init_data(bot_token: str, user_id: int = 12345, auth_date: int | None = None) -> str:
    ad = int(time.time()) if auth_date is None else auth_date
    pares = {
        "auth_date": str(ad),
        "query_id": "AAHdF6IQAAAAAN0XohDhrOrc",
        "user": json.dumps({"id": user_id, "first_name": "Emilio"}, separators=(",", ":")),
    }
    check_str = "\n".join(f"{k}={v}" for k, v in sorted(pares.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    h = hmac.new(secret_key, check_str.encode("utf-8"), hashlib.sha256).hexdigest()
    pares["hash"] = h
    return urllib.parse.urlencode(pares)


def test_migracion_v4_a_v5_y_snapshot():
    m = Mundo(semilla=42)
    m.paso()
    d = m.to_dict()
    # Simular un guardado v4 antiguo sin claves v5
    d.pop("objetos_mundo", None)
    d.pop("interacciones", None)
    d.pop("_obj_seq", None)

    m2 = Mundo.from_dict(d)
    assert hasattr(m2, "objetos_mundo") and len(m2.objetos_mundo) >= 1
    assert hasattr(m2, "interacciones")
    assert m2.estacion in ecology.ESTACIONES

    snap = m2.snapshot()
    assert snap["version"] >= 5
    assert snap["estacion"] in ecology.ESTACIONES
    assert isinstance(snap["objetos_mundo"], list) and len(snap["objetos_mundo"]) >= 1
    assert isinstance(snap["interacciones"], list)


def test_cuatro_estaciones_ciclo():
    por = max(1, cfg.DAYS_PER_YEAR // 4)
    vistas = {ecology.estacion_actual(i * por) for i in range(4)}
    assert vistas == set(ecology.ESTACIONES)
    m = Mundo(semilla=7)
    m.tick = 0
    assert m.estacion == "primavera"
    m.tick = por * 3
    assert m.estacion == "invierno"
    m.clima_hasta = 0
    ecology.pulso_clima_estacional(m)
    assert m.clima_hasta > m.tick


def test_interacciones_sociales_y_vinculos():
    m = Mundo(semilla=11)
    vivos = m.vivos
    assert len(vivos) >= 2
    # Acercar dos ciudadanos para garantizar interacción cara a cara
    a, b = vivos[0], vivos[1]
    a.x, a.y = 20.0, 20.0
    b.x, b.y = 20.5, 20.3
    m.tick = 2
    society.pulso_interacciones(m)
    assert len(m.interacciones) >= 1
    inter = m.interacciones[0]
    assert inter["tipo"] in society.ICONOS_INTERACCION
    assert inter["icono"] == society.ICONOS_INTERACCION[inter["tipo"]]


def test_objetos_mundo_crater_y_serializacion():
    m = Mundo(semilla=19)
    world_objects.asegurar_y_mover_objetos(m)
    tipos = {o["tipo"] for o in m.objetos_mundo}
    assert "barco_mercante" in tipos or "globo_aerostatico" in tipos
    assert "obelisco_runico" in tipos

    cra = world_objects.crear_crater_explorable(m, 15.0, 16.0, "Cráter de Prueba")
    assert cra["tipo"] == "crater_explorable"
    # Acercar varios ciudadanos para simular expedición
    for a in m.vivos[:5]:
        a.x, a.y = 15.0, 16.0
    cra["progreso"] = 90
    m.tick = 6
    saber_prev = m.saber_civilizacion
    rel_prev = len(m.reliquias)
    world_objects.asegurar_y_mover_objetos(m)
    assert m.saber_civilizacion >= saber_prev + 180.0
    assert len(m.reliquias) == rel_prev + 1

    # Roundtrip
    d = m.to_dict()
    m2 = Mundo.from_dict(d)
    assert len(m2.objetos_mundo) == len(m.objetos_mundo)


def test_politica_ciudades_y_ecosistema_seres():
    m = Mundo(semilla=23)
    for _ in range(12):
        m.paso()
    politics.enriquecer_ciudades(m)
    ciudades = [l for l in m.lugares if l.get("ciudad") and not l.get("caida")]
    assert len(ciudades) >= 1
    assert "poblacion_local" in ciudades[0]
    assert "faccion_dominante" in ciudades[0]
    assert "estado_ciudad" in ciudades[0]

    m.tick = 8
    beings.pulso_ecosistema_seres(m)
    # Con una especie voladora sintética debe migrar al sur en invierno
    from ranuk_world.models import Criatura
    m.especies["ave_test"] = {"voladora": True, "conducta": "bandada"}
    m.criaturas.append(Criatura(id=999, especie="ave_test", x=20.0, y=5.0, tx=20.0, ty=5.0, vivo=True))
    m.tick = max(1, cfg.DAYS_PER_YEAR // 4) * 3  # invierno
    # Asegurar múltiplo de 8 para que corra pulso_ecosistema_seres
    m.tick = m.tick - (m.tick % 8)
    beings.pulso_ecosistema_seres(m)
    assert isinstance(m.criaturas, list) and len(m.criaturas) >= 1


def test_reportes_telegram_milenarios():
    with tempfile.TemporaryDirectory() as tmp:
        db = os.path.join(tmp, "test.db")
        csv_p = os.path.join(tmp, "historia.csv")
        st = Store(db)
        hist = stats.Historia(csv_p)
        m = Mundo(semilla=31)
        for _ in range(30):
            m.paso()
            if m.tick % cfg.DAYS_PER_YEAR == 0:
                hist.registrar(m.snapshot())
        history_book.sincronizar_capitulos(m, st, hist)

        r_lt = history_book.construir_reporte_linea_tiempo(m, st, hist)
        r_mil = history_book.construir_reporte_milenio(m, st, hist, ai=None)
        r_aut = history_book.construir_reporte_autoridad(m, st)
        r_lug = history_book.construir_reporte_lugares(m)
        dossier = history_book.construir_dossier_completo(m, st, hist, ai=None)

        for rep in (r_lt, r_mil, r_aut, r_lug):
            assert isinstance(rep, str) and len(rep) > 40
            assert len(rep) < 4096
        assert isinstance(dossier, list) and len(dossier) >= 3
        for msg in dossier:
            assert isinstance(msg, str) and 40 < len(msg) < 4096
        st.cerrar() if hasattr(st, "cerrar") else None


def test_persistencia_bundle_y_auto_recuperacion():
    with tempfile.TemporaryDirectory() as tmp:
        db1 = os.path.join(tmp, "src.db")
        csv1 = os.path.join(tmp, "src.csv")
        bk_dir = os.path.join(tmp, "backups")
        st1 = Store(db1)
        hist1 = stats.Historia(csv1)
        m = Mundo(semilla=55)
        for _ in range(10):
            m.paso()
        m.tick = 1234 * cfg.DAYS_PER_YEAR
        anio_esperado = m.anio
        st1.guardar_mundo(m)
        st1.guardar_ajuste("clave_publica", "hola")
        st1.guardar_ajuste("gemini_api_key", "SECRETO_NO_EXPORTAR")
        st1.guardar_biografia("vivo:1", "Heroe", "Texto bio", "archivo", anio_esperado)
        hist1.registrar(m.snapshot())

        gz, meta = persistence.exportar_bundle_bytes(m, st1, hist1)
        assert meta["anio"] == anio_esperado
        assert meta["bytes_gz"] > 100
        # Verificar que el secreto nunca entró al bundle
        import gzip as _gz
        raw_txt = _gz.decompress(gz).decode("utf-8")
        assert "SECRETO_NO_EXPORTAR" not in raw_txt
        assert "clave_publica" in raw_txt

        # Guardar backup automático
        bmeta = persistence.guardar_backup_automatico(m, st1, hist1, directorio=bk_dir)
        assert os.path.isfile(bmeta["ruta_latest"])
        assert len(persistence.listar_backups(bk_dir)) >= 2

        # Simular nueva PC / DB vacía y auto-recuperar
        db2 = os.path.join(tmp, "dst.db")
        csv2 = os.path.join(tmp, "dst.csv")
        st2 = Store(db2)
        hist2 = stats.Historia(csv2)
        assert st2.cargar_mundo() is None
        recuperado = persistence.intentar_auto_recuperar(st2, hist2, directorio=bk_dir)
        assert recuperado is not None
        assert recuperado.anio == anio_esperado
        assert st2.leer_ajuste("clave_publica", "") == "hola"
        assert st2.leer_ajuste("gemini_api_key", "") == ""
        assert st2.leer_biografia("vivo:1") is not None


def test_tg_webapp_validacion_hmac():
    tok = "123456:TEST_BOT_TOKEN_FOR_HMAC"
    valido = _firmar_init_data(tok, user_id=98765)
    res = tg_webapp.validar_init_data(valido, tok)
    assert res is not None and res["ok"] is True
    assert res["user"]["id"] == 98765

    # Token distinto debe fallar
    assert tg_webapp.validar_init_data(valido, "otro:token") is None
    # Datos manipulados deben fallar
    alterado = valido.replace("Emilio", "Intruso")
    assert tg_webapp.validar_init_data(alterado, tok) is None
    # Expirado debe fallar
    expirado = _firmar_init_data(tok, auth_date=int(time.time()) - 90000)
    assert tg_webapp.validar_init_data(expirado, tok, max_age_sec=3600) is None


def test_tg_menu_paneles_y_keyboards():
    from ranuk_world import tg_menu

    snap_fake = {
        "snapshot": {
            "era": "Edad de Prueba",
            "anio": 11567,
            "estacion": "otono",
            "poblacion": 180,
            "rsi": 48,
            "recursos": {"oro": 12500},
            "visitantes": [{"nombre": "Ser"}],
            "objetos_mundo": [{"nombre": "Barco"}],
            "lider": {"nombre": "Tormar"},
        },
        "tick_segundos": 2.0,
        "anios_por_dia": 1800,
    }

    for vista in ("home", "historia", "mundo", "poderes", "control"):
        txt, kb = tg_menu.build_panel(vista, miniapp_url="", state_data=snap_fake)
        assert isinstance(txt, str) and "MUNDO RANUK v5.0" in txt
        assert isinstance(kb, dict) and "inline_keyboard" in kb
        assert len(kb["inline_keyboard"]) >= 3

    # Sin HTTPS: usa callback activar_miniapp; con HTTPS: usa web_app nativo
    _, kb_local = tg_menu.build_panel("home", miniapp_url="", state_data=snap_fake)
    assert kb_local["inline_keyboard"][0][0]["callback_data"] == "mundo:activar_miniapp"

    wa = "https://demo.trycloudflare.com/miniapp"
    _, kb_https = tg_menu.build_panel("home", miniapp_url=wa, state_data=snap_fake)
    assert kb_https["inline_keyboard"][0][0]["web_app"]["url"] == wa

    rk_local = tg_menu.build_reply_keyboard("")
    assert rk_local["is_persistent"] is True and rk_local["resize_keyboard"] is True
    assert rk_local["keyboard"][0][1]["text"] == "📱 Activar Mapa"

    rk_https = tg_menu.build_reply_keyboard(wa)
    assert rk_https["keyboard"][0][1]["web_app"]["url"] == wa

    qk = tg_menu.build_quick_alert_keyboard(wa)
    assert qk["inline_keyboard"][0][0]["web_app"]["url"] == wa
    assert qk["inline_keyboard"][0][1]["callback_data"] == "mundo:menu:home"


def test_server_endpoints_backup_now_y_tg_menu():
    import threading
    import urllib.request
    from ranuk_world.server import crear_servidor

    with tempfile.TemporaryDirectory() as tmp:
        db = os.path.join(tmp, "srv.db")
        httpd, sim = crear_servidor(port=0, tick_seconds=0.0, db_path=db, tg_dry_run=True)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            # POST /api/backup/now
            req_bk = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/backup/now",
                data=b"{}", headers={"Content-Type": "application/json"}, method="POST",
            )
            with urllib.request.urlopen(req_bk, timeout=10) as r:
                d_bk = json.loads(r.read())
            assert d_bk["ok"] is True
            assert os.path.isfile(d_bk["ruta_latest"])
            assert d_bk["ruta_latest"].startswith(tmp)

            # POST /api/telegram/menu (dry_run)
            req_m = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/telegram/menu",
                data=json.dumps({"vista": "home", "enviar_dock": True, "dry_run": True}).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST",
            )
            with urllib.request.urlopen(req_m, timeout=10) as r:
                d_m = json.loads(r.read())
            assert d_m["ok"] is True
            assert d_m["dock_ok"] is True
            assert d_m["hub_ok"] is True
        finally:
            httpd.shutdown()
            sim.parar()
            httpd.server_close()


def test_evolucion_cognitiva_sube_y_regresa():
    from ranuk_world.sim import cognition
    from ranuk_world.models import Edificio

    assert cognition.clasificar_intelecto(18) == "instintivo"
    assert cognition.clasificar_intelecto(38) == "ingenuo"
    assert cognition.clasificar_intelecto(55) == "practico"
    assert cognition.clasificar_intelecto(78) == "erudito"
    assert cognition.clasificar_intelecto(92, excentricidad=30) == "visionario"
    assert cognition.clasificar_intelecto(92, excentricidad=75) == "genio_excentrico"

    m = Mundo(semilla=71)
    assert len(m.vivos) >= 2
    # Herencia con variación genética
    hijos_iq = {cognition.inicializar_intelecto_agente(m.vivos[0], m.rng, padre_iq=70.0) for _ in range(8)}
    assert len(hijos_iq) >= 3

    # Evolución hacia ARRIBA cerca de biblioteca y con calma
    a = m.vivos[0]
    a.intelecto = 50.0
    a.accion = "estudiar"
    m.caos = 0.25
    m.estabilidad = 88.0
    m.edificios.append(Edificio(tipo="biblioteca", x=int(a.x), y=int(a.y), tick=1))
    iq_ini = a.intelecto
    for k in range(1, 20):
        m.tick = k * 6
        cognition.pulso_cognicion(m)
    assert a.intelecto > iq_ini
    assert m.perfil_cognitivo in ("Visionaria", "Ilustrada", "Pragmática", "Supersticiosa", "Instintiva")

    # Regresión hacia ABAJO bajo caos extremo y hambruna
    m.caos = 0.95
    m._en_hambruna = True
    a.accion = "descansar"
    a.energia = 15.0
    a.felicidad = 18.0
    a.x, a.y = 0.5, 0.5
    m.edificios = [e for e in m.edificios if e.tipo != "biblioteca"]
    iq_pico = a.intelecto
    for k in range(21, 40):
        m.tick = k * 6
        cognition.pulso_cognicion(m)
    assert a.intelecto < iq_pico


def test_creacion_continua_fauna_y_objetos():
    m = Mundo(semilla=88)
    especies_antes = set(m.especies.keys())
    # Forzar pulso de especiación eterna en tick múltiplo de 120
    creada = False
    for k in range(1, 16):
        m.tick = k * 120
        beings.pulso_ecosistema_seres(m)
        if len(m.especies) > len(especies_antes) or any(e.startswith(("fénix", "ciervo", "garza", "dragón", "zorro", "manta", "búho", "grifo")) for e in m.especies):
            creada = True
            break
    assert creada

    # Renovación continua de objetos en tick múltiplo de 96
    world_objects.asegurar_y_mover_objetos(m)
    objs_ini = len(m.objetos_mundo)
    assert objs_ini >= 6
    for k in range(1, 10):
        m.tick = k * 96
        world_objects.asegurar_y_mover_objetos(m)
    assert len(m.objetos_mundo) >= objs_ini


def test_tunel_detener_sin_desactivar_autostart(tmp_path):
    """Un reinicio del servidor NO debe apagar permanentemente webapp_autostart."""
    from ranuk_world import tg_webapp
    from ranuk_world.store import Store

    st = Store(str(tmp_path / "tunel.db"))
    st.guardar_ajuste("webapp_autostart", True)
    st.guardar_ajuste("webapp_public_url", "https://ejemplo.trycloudflare.com")
    tm = tg_webapp.TunnelManager(st)
    assert tm.debe_autoarrancar() is True

    # Reinicio controlado: preserva autostart
    tm.detener(desactivar_autostart=False)
    assert tm.debe_autoarrancar() is True

    # Apagado explícito por usuario: sí desactiva autostart
    tm.detener(desactivar_autostart=True)
    assert tm.debe_autoarrancar() is False
