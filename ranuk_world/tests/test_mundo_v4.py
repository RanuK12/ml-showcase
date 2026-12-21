"""Suite de pruebas integral para Mundo Ranuk v4.

Verifica:
- No-determinismo real (entropía CSPRNG + deriva caótica)
- Generación de >1.000 eventos únicos en 12 dominios (lógicos, extraños, absurdos y cósmicos)
- Auto-creación y mutación evolutiva de nuevos arquetipos de eventos + persistencia
- Arcos narrativos multi-etapa con ramificación
- Serialización sin pérdidas (to_dict / from_dict)
- Separación espacial de ciudades y economía multi-recurso
- Fórmula corregida de aprendizaje del Hacedor
- Telegram Hub (en dry_run: filtros, cooldown, log SQLite, cero fuga de tokens)
- Endpoints HTTP + activos vectoriales
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ranuk_world import aprendizaje, config as cfg
from ranuk_world.events import DOMINIOS, combinaciones_teoricas
from ranuk_world.server import crear_servidor
from ranuk_world.store import Store
from ranuk_world.telegram_hub import TelegramHub
from ranuk_world.world import Mundo


def test_no_determinismo_real_diverge():
    """Dos mundos con la misma semilla de mapa pero determinista=False deben divergir."""
    a = Mundo(semilla=1234, determinista=False)
    b = Mundo(semilla=1234, determinista=False)
    for _ in range(35):
        a.paso()
        b.paso()
    firma_a = (round(a.caos, 3), round(a.comida, 2), len(a.eventos), [e["texto"] for e in a.eventos[-5:]])
    firma_b = (round(b.caos, 3), round(b.comida, 2), len(b.eventos), [e["texto"] for e in b.eventos[-5:]])
    assert firma_a != firma_b, "Dos mundos no-deterministas no deberían producir el mismo historial"


def test_miles_de_eventos_unicos_y_todos_los_dominios():
    """El motor debe superar 100.000 combinaciones teóricas y producir >1.000 textos únicos."""
    assert combinaciones_teoricas() >= 100_000
    m = Mundo(semilla=99, determinista=False)
    textos = set()
    dominios_vistos = set()
    logicas_vistas = set()
    for _ in range(1250):
        ev = m.disparar_evento_dinamico()
        assert ev is not None
        textos.add(ev["texto"])
        dominios_vistos.add(ev["dominio"])
        logicas_vistas.add(ev["logica"])
    assert len(textos) >= 1000, f"Esperábamos >=1000 eventos únicos, salieron {len(textos)}"
    assert len(dominios_vistos) >= 10
    assert {"logica", "absurda", "cosmica"} <= logicas_vistas


def test_auto_creacion_y_mutacion_de_nuevos_eventos():
    """El mundo crea nuevos blueprints (cruce, mutación, contexto) y persisten en SQLite."""
    m = Mundo(semilla=55, determinista=False)
    n0 = len(m.event_engine.blueprints)
    bp1 = m.mutar_o_crear_evento(modo="cruce")
    bp2 = m.mutar_o_crear_evento(modo="mutacion")
    bp3 = m.mutar_o_crear_evento(modo="contexto")
    assert len(m.event_engine.blueprints) == n0 + 3
    assert bp1["generacion"] >= 1 and bp1["origen"] == "cruce"
    assert bp2["generacion"] >= 1 and bp2["origen"] == "mutacion"
    assert bp3["generacion"] >= 1 and bp3["origen"] == "contexto"

    # Deben sobrevivir íntegros al ciclo to_dict -> from_dict
    m2 = Mundo.from_dict(m.to_dict())
    assert bp1["id"] in m2.event_engine.blueprints
    assert bp2["id"] in m2.event_engine.blueprints
    assert bp3["id"] in m2.event_engine.blueprints
    assert m2.determinista is False


def test_arcos_narrativos_ramifican_y_resuelven():
    m = Mundo(semilla=77, determinista=False)
    m.disparar_evento_dinamico(forzar_arco=True)
    assert len(m.event_engine.arcos) >= 1
    arco_id = m.event_engine.arcos[0].id
    for _ in range(120):
        m.paso()
    # El arco debió avanzar o resolverse completamente
    resuelto = any(a["id"] == arco_id for a in m.event_engine.arcos_resueltos)
    activo = next((a for a in m.event_engine.arcos if a.id == arco_id), None)
    assert resuelto or (activo is not None and activo.etapa > 1)


def test_serializacion_sin_perdidas_v4():
    m = Mundo(semilla=88, determinista=False)
    m.aplicar("crear_maravilla", {"nombre": "Faro del Eco", "sobre": "conocimiento", "signo": "sube", "fuerza": 3})
    m.aplicar("promulgar_ley_avanzada", {"texto": "Cada luna llena se abren las bibliotecas", "sobre": "felicidad", "signo": "sube", "fuerza": 2})
    m.disparar_evento_dinamico(dominio="reliquia")
    m.paso()
    d = m.to_dict()
    m2 = Mundo.from_dict(d)
    assert "faro del eco" in m2.maravillas
    assert len(m2.leyes_activas) == 1
    assert m2.lider_id == m.lider_id
    assert len(m2.facciones) == len(m.facciones)
    assert len(m2.elevacion) == cfg.MAP_H
    assert len(m2.biomas) == cfg.MAP_H
    assert m2.recursos["oro"] == m.recursos["oro"]


def test_ciudades_respetan_distancia_minima():
    m = Mundo(semilla=19, determinista=False)
    for i in range(12):
        m.acc_fundar_ciudad(f"Ciudad Prueba {i}")
    ciudades = [l for l in m.lugares if l.get("ciudad") and not l.get("caida")]
    assert len(ciudades) <= cfg.MAX_CIUDADES
    for i, c1 in enumerate(ciudades):
        for c2 in ciudades[i + 1:]:
            dist = ((c1["x"] - c2["x"]) ** 2 + (c1["y"] - c2["y"]) ** 2) ** 0.5
            assert dist >= cfg.MIN_DIST_CIUDADES - 0.1


def test_aprendizaje_acotado_no_envenena_con_ruinas():
    antes = {"poblacion": 30.0, "en_pie": 20.0, "felicidad": 60.0, "devocion": 55.0, "saber": 100.0, "cultura": 20.0, "estabilidad": 70.0, "ruinas": 0.0}
    despues = {"poblacion": 42.0, "en_pie": 28.0, "felicidad": 75.0, "devocion": 70.0, "saber": 180.0, "cultura": 40.0, "estabilidad": 80.0, "ruinas": 3.0}
    score = aprendizaje.puntaje(antes, despues)
    assert score > 0.2, f"Un mundo que mejoró en todo no puede dar puntaje negativo ({score})"
    assert -1.0 <= score <= 1.0


def test_telegram_hub_filtros_cooldown_y_seguridad():
    with tempfile.TemporaryDirectory() as td:
        st = Store(os.path.join(td, "tg.db"))
        tg = TelegramHub(st, dry_run=True)
        est = tg.estado()
        # Jamás expone el token en el estado público
        assert "botToken" not in json.dumps(est)
        assert "TG_BOT_TOKEN" not in json.dumps(est)

        tg.actualizar_config({"enabled": True, "min_importancia": 75, "cooldown_sec": 300, "categorias": ["cosmos", "absurdo"]})
        snap = {"era": "Primera Edad", "anio": 3, "poblacion": 22, "caos": 0.65, "tick": 72}

        # Evento bajo umbral -> omitido_filtro
        tg.evaluar_y_despachar({"titular": "Algo menor", "texto": "detalle", "dominio": "cosmos", "importancia": 68, "tick": 72, "anio": 3}, snap, asincrono=False)
        # Evento alto impacto -> simulado (enviado en dry_run)
        tg.evaluar_y_despachar({"titular": "Cabra alcaldesa", "texto": "gran éxito", "dominio": "absurdo", "importancia": 86, "tick": 73, "anio": 3}, snap, asincrono=False)
        # Segundo evento seguido (<92) -> omitido_cooldown
        tg.evaluar_y_despachar({"titular": "Otro absurdo", "texto": "seguido", "dominio": "absurdo", "importancia": 82, "tick": 74, "anio": 3}, snap, asincrono=False)

        hist = tg.historial(10)
        estados = [h["estado"] for h in hist]
        assert "omitido_filtro" in estados
        assert "simulado" in estados
        assert "omitido_cooldown" in estados
        st.cerrar()


def test_servidor_http_y_endpoints_v4():
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "srv.db")
        httpd, sim = crear_servidor(port=0, tick_seconds=0.3, db_path=db, tg_dry_run=True)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        try:
            time.sleep(0.7)
            with urllib.request.urlopen(f"{base}/healthz", timeout=5) as r:
                hz = json.load(r)
                assert hz["ok"] is True and hz["version"] == 4

            with urllib.request.urlopen(f"{base}/api/state", timeout=5) as r:
                st = json.load(r)
                assert "elevacion" in st and "biomas" in st and "rios" in st
                assert "telegram" in st and "dominios" in st

            # Disparar evento absurdo y mutación vía POST
            req1 = urllib.request.Request(
                f"{base}/api/events/trigger",
                data=json.dumps({"absurdo": True, "arco": True}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req1, timeout=5) as r:
                assert json.load(r)["ok"] is True

            req2 = urllib.request.Request(
                f"{base}/api/events/mutate",
                data=json.dumps({"modo": "cruce"}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req2, timeout=5) as r:
                assert json.load(r)["ok"] is True

            time.sleep(0.8)
            with urllib.request.urlopen(f"{base}/api/events/catalog", timeout=5) as r:
                cat = json.load(r)
                assert cat["combinaciones_teoricas"] >= 100_000
                assert cat["total_inventados"] >= 1

            # Telegram manual send (dry_run)
            req3 = urllib.request.Request(
                f"{base}/api/telegram/send",
                data=json.dumps({"tipo": "parte"}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req3, timeout=5) as r:
                res_tg = json.load(r)
                assert res_tg["ok"] is True and res_tg["estado"] == "simulado"

            with urllib.request.urlopen(f"{base}/api/telegram/feed", timeout=5) as r:
                feed = json.load(r)
                assert len(feed["mensajes"]) >= 1

            # Activos vectoriales servidos correctamente
            for asset in ("/", "/js/mundo_vector.js", "/js/vectores_svg.js", "/js/mundo3d.js", "/stats"):
                with urllib.request.urlopen(f"{base}{asset}", timeout=5) as r:
                    assert r.status == 200

            # Endpoints de Cerebro IA Híbrido y eventos por coordenada (x, y)
            with urllib.request.urlopen(f"{base}/api/ai/status", timeout=5) as r:
                ai_st = json.load(r)
                assert ai_st["modo"] in ("hibrido", "local", "procedural")
                # Jamás deben filtrarse claves secretas en la respuesta JSON
                raw_ai = json.dumps(ai_st)
                assert "AIza" not in raw_ai and "sk-or-" not in raw_ai and "gsk_" not in raw_ai and "AQ.A" not in raw_ai

            req_ai_cfg = urllib.request.Request(
                f"{base}/api/ai/config",
                data=json.dumps({"modo": "local", "cooldown_sec": 60}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_ai_cfg, timeout=5) as r:
                ai_cfg = json.load(r)
                assert ai_cfg["modo"] == "local" and ai_cfg["cooldown_sec"] == 60

            req_ai_inv = urllib.request.Request(
                f"{base}/api/ai/invent",
                data=json.dumps({"x": 28, "y": 18, "absurdo": True}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_ai_inv, timeout=5) as r:
                ai_inv = json.load(r)
                assert ai_inv["ok"] is True

            req_xy = urllib.request.Request(
                f"{base}/api/events/trigger",
                data=json.dumps({"absurdo": True, "x": 30, "y": 20}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_xy, timeout=5) as r:
                rxy = json.load(r)
                assert rxy["ok"] is True and rxy["x"] == 30.0 and rxy["y"] == 20.0
        finally:
            httpd.shutdown()
            sim.parar()
            sim.store.cerrar()
            httpd.server_close()


def test_ai_brain_seguridad_y_fallback():
    from ranuk_world import chronicle
    from ranuk_world.ai_brain import AIBrain, _extraer_json

    with tempfile.TemporaryDirectory() as tmp:
        st = Store(os.path.join(tmp, "ai.db"))
        try:
            brain = AIBrain(st, dry_run=True)
            est = brain.estado()
            assert est["modo"] == "hibrido"
            raw = json.dumps(est)
            for pref in ("AIza", "sk-or-", "sk-ant-", "gsk_", "AQ.A"):
                assert pref not in raw

            # En dry_run nunca hace llamadas de red
            txt, prov = brain.completar("sys", "usr", manual=True)
            assert txt == "" and prov == ""

            # Extracción robusta de JSON con markdown fence
            assert _extraer_json('```json\n{"nombre": "Test"}\n```') == {"nombre": "Test"}
            assert _extraer_json('prefijo {"a": 1} sufijo') == {"a": 1}

            # Compatibilidad con suite legacy de coste 0.00
            assert chronicle.LLAMADAS_CLOUD == 0
        finally:
            st.cerrar()


def test_evento_y_geologia_en_coordenada_mapa():
    m = Mundo(semilla=555, determinista=True)
    ev = m.disparar_evento_dinamico(forzar_absurdo=True, x=24.0, y=16.0)
    assert ev is not None
    assert abs(ev["x"] - 24.0) < 0.01 and abs(ev["y"] - 16.0) < 0.01

    geo = m.disparar_geologia("terremoto", x=30.0, y=18.0)
    assert geo == "terremoto"
    ultimo_geo = [c for c in m.cambios if c.get("tipo") == "terremoto"][-1]
    assert ultimo_geo["centro"] == [30, 18]


def test_nombres_mutados_limpios_sin_inflacion_ni_placeholders():
    from ranuk_world.events.genesis import EventGenesisEngine, _limpiar_nombre_evento
    from ranuk_world.rng import EntropyEngine

    assert _limpiar_nombre_evento("El gran bostezo de {ciudad}") == "El gran bostezo"
    assert _limpiar_nombre_evento("Misterio Indomable (Doble) (Irónico)") == "Misterio Indomable"

    eng = EventGenesisEngine()
    rng = EntropyEngine(semilla=42, determinista=True)
    ctx = {"ciudad": "Val Coral", "faccion": "Fieles", "agente": "Lira"}
    for _ in range(40):
        bp = eng.forjar_nuevo_blueprint(rng, ctx, anio=10, modo="auto")
        assert "{" not in bp.nombre and "}" not in bp.nombre
        assert bp.nombre.count("(") <= 1
        assert bp.importancia <= 86, f"importancia inflada: {bp.importancia}"


def test_historia_v4_columnas_y_migracion():
    from ranuk_world.stats import Historia

    with tempfile.TemporaryDirectory() as tmp:
        ruta = os.path.join(tmp, "hist.csv")
        h = Historia(ruta)
        m = Mundo(semilla=77, determinista=True)
        m.paso()
        snap = m.snapshot()
        assert h.registrar(snap) is True
        filas = h.leer()
        assert len(filas) == 1
        f0 = filas[0]
        for col in ("caos", "oro", "arcos", "eventos_inventados", "reliquias"):
            assert col in f0


def test_quantum_clasificar_no_usa_saber0_uno_con_to_dict():
    from ranuk_world.quantum_sim import _clasificar

    m = Mundo(semilla=123, determinista=True)
    for a in m.vivos:
        a.conocimiento = 500.0
        a.felicidad = 65.0
        a.fe = 65.0
    m.estabilidad = 48.0
    d0 = m.to_dict()
    # Sin crecer saber ni superar estabilidad/felicidad de edad dorada, NO debe clasificar como edad_dorada
    cat = _clasificar(m, d0)
    assert cat != "edad_dorada", f"Clasificó erróneamente como {cat} con to_dict()"


def test_tope_facciones_y_poda_vacias():
    from ranuk_world import config as cfg

    m = Mundo(semilla=321, determinista=True)
    for i in range(15):
        m.acc_fundar_gremio(f"Orden de Prueba {i}", "propósito")
    assert len(m.facciones) <= cfg.MAX_FACCIONES

    # Rechazar nombres redundantes tipo 'Época Décima Edad'
    assert m.acc_nombrar_era("Época Décima Edad") is None


def test_sucesion_ecologica_y_fauna():
    from ranuk_world.world import PIEDRA, PASTO, BOSQUE

    m = Mundo(semilla=777, determinista=True)
    # Petrificar todo el pasto en piedra (simular escenario Año 2542)
    for y in range(1, len(m.mapa) - 1):
        for x in range(1, len(m.mapa[0]) - 1):
            if m.mapa[y][x] == PASTO:
                m.mapa[y][x] = PIEDRA
    m.clima = "lluvia"
    for t in range(1, 120):
        m.tick = t * 5
        m._sucesion_ecologica()
    pasto_nuevo = sum(1 for fila in m.mapa for c in fila if c == PASTO)
    assert pasto_nuevo > 0, "La sucesión ecológica debe reconquistar piedra a pasto"
    m._sincronizar_biomas(forzar=True)
    # Fauna: vaciar criaturas vivas pero mantener especies registradas -> debe repoblar
    m.acc_crear_criatura("ciervo solar", "pasta en praderas", "manada", "felicidad", "sube", 1)
    m.criaturas.clear()
    for t in range(1, 20):
        m.tick = t * 12
        m._vida_salvaje()
    assert len([c for c in m.criaturas if c.vivo]) > 0, "La fauna debe recolonizar el continente"


def test_era_monotonica_sin_ping_pong():
    from ranuk_world.world import umbral_edad

    m = Mundo(semilla=888, determinista=True)
    # Subir a Era 2
    m.vivos[0].conocimiento = umbral_edad(2) + 50
    m._actualizar_edad()
    assert m.indice_edad == 2
    # Si el sabio pierde conocimiento justo por debajo del umbral (pero > 50%), NO debe retroceder
    m.vivos[0].conocimiento = umbral_edad(2) * 0.85
    m._actualizar_edad()
    assert m.indice_edad == 2


def test_concordancia_genero_y_cierre_frases():
    from ranuk_world.events.genesis import corregir_concordancia
    from ranuk_world.world import _cerrar_frase

    assert corregir_concordancia("Sinfonía Mecánico de Vertidas (Espejado)") == "Sinfonía Mecánica de Vertidas (Espejada)"
    assert corregir_concordancia("Herejía Silencioso") == "Herejía Silenciosa"
    assert corregir_concordancia("Pacto Luminoso") == "Pacto Luminoso"
    limpia = _cerrar_frase("Cada aldea debe unir sus cantos ancestrales en una melodía colectiva que resuene en el Val")
    assert limpia.endswith(".")
    assert not limpia.endswith("Val.")
    assert not limpia.endswith("el.")


def test_poda_tres_niveles_y_salon_personajes(tmp_path):
    from ranuk_world.store import Store
    from ranuk_world.server import _construir_salon_personajes, _construir_ficha_personaje, _biografia_procedural

    st = Store(str(tmp_path / "test_v45.db"))
    m = Mundo(semilla=909, determinista=True)
    # Insertar 15 eventos rutina + 15 hitos + 10 icónicos y probar poda con límites chicos
    for i in range(15):
        st.registrar_evento({"tick": i, "anio": 1, "era": m.era, "tipo": "obra", "texto": f"r{i}", "importancia": 30})
        st.registrar_evento({"tick": i, "anio": 1, "era": m.era, "tipo": "guerra", "texto": f"h{i}", "importancia": 78})
    for i in range(10):
        st.registrar_evento({"tick": i, "anio": 1, "era": m.era, "tipo": "era", "texto": f"ic{i}", "importancia": 92})
    with st._lock:
        st._podar_cronica_unlocked(max_rutina=5, max_hitos=6, max_iconicos=4)
        st._con.commit()
    assert st.total_eventos() == 15

    # Salón de personajes + caché de biografía
    salon = _construir_salon_personajes(m, st)
    assert len(salon["vivos_notables"]) > 0
    primero = salon["vivos_notables"][0]
    ficha = _construir_ficha_personaje(m, "vivo", {"id": primero["id"]})
    assert ficha is not None
    bio = _biografia_procedural(ficha)
    assert len(bio) > 30
    st.guardar_biografia(primero["clave"], primero["nombre"], bio, "archivo", m.anio)
    assert st.leer_biografia(primero["clave"])["texto"] == bio
    st.cerrar()


def test_archivo_historico_capitulos_y_export(tmp_path):
    from ranuk_world import history_book, stats
    from ranuk_world.store import Store

    st = Store(str(tmp_path / "test_hist.db"))
    hist = stats.Historia(str(tmp_path / "hist.csv"))
    m = Mundo(semilla=404, determinista=True)
    # Simular 2 siglos de registros en historia.csv
    for anio in (0, 50, 120, 210):
        m.tick = anio * 24
        hist.registrar(m.snapshot())
    st.registrar_evento({"tick": 120 * 24, "anio": 120, "era": m.era, "tipo": "guerra", "texto": "Gran batalla", "importancia": 88})

    res = history_book.construir_resumen_hasta_hoy(m, st, hist)
    assert res["total_siglos"] >= 3
    assert len(res["capitulos"]) >= 3
    md = history_book.exportar_markdown(res)
    assert "# Archivo Histórico de Mundo Ranuk" in md
    assert "Siglo I" in md
    bol = history_book.formatear_boletin_telegram_html(res)
    assert "Boletín de Mundo Ranuk" in bol
    st.cerrar()


def test_rsi_civilizatorio_y_aprendizaje_ema(tmp_path):
    from ranuk_world import aprendizaje
    from ranuk_world.store import Store

    st = Store(str(tmp_path / "test_rsi.db"))
    lib = aprendizaje.Libreta(st)
    for _ in range(10):
        lib._sumar("bendecir", -0.4)
    # Con EMA, varias experiencias positivas recientes deben remontar el puntaje más rápido que la media pura
    for _ in range(5):
        lib._sumar("bendecir", 0.9)
    ap = lib.aprendido()["bendecir"]
    assert ap["ema"] > ap["historico"]
    # Sesgos sensibles al RSI
    s_bajo = lib.sesgos(minimo_veces=3, rsi=22.0)
    s_alto = lib.sesgos(minimo_veces=3, rsi=80.0)
    assert s_bajo["bendecir"] > s_alto["bendecir"]

    # Evolución anual: RSI y saber civilizatorio
    m = Mundo(semilla=505, determinista=True)
    for anio in range(1, 8):
        m.tick = anio * 24
        m._actualizar_rsi_y_evolucion()
    assert 0.0 <= m.rsi <= 100.0
    assert m.saber_civilizacion > 0
    snap = m.snapshot()
    assert "rsi" in snap and "tier_era" in snap
    st.cerrar()


def test_megadesastres_involucion_y_visitante_planar():
    m = Mundo(semilla=606, determinista=True)
    m.saber_civilizacion = 5000.0
    m.edad_alcanzada = 3
    m.estabilidad = 30.0
    # 1) Meteorito e invierno volcánico alteran el mapa / saber
    res_met = m.disparar_desastre_mayor("meteorito")
    assert res_met["tipo"] == "meteorito"
    assert m.saber_civilizacion < 5000.0
    res_inv = m.disparar_desastre_mayor("invierno_volcanico")
    assert res_inv["tipo"] == "invierno_volcanico"
    assert m.clima == "helada"
    res_isla = m.disparar_desastre_mayor("emergencia_isla")
    assert res_isla["tipo"] == "emergencia_isla"

    # 2) Visitante de otro plano llega, deja marca y se desplaza
    vis = m.invocar_visitante_planar("cartografo_cristal")
    assert len(m.visitantes) == 1
    assert len(m.marcas_planares) == 1
    assert vis["arquetipo"] == "cartografo_cristal"
    snap = m.snapshot()
    assert len(snap["visitantes"]) == 1
    assert len(snap["marcas_planares"]) == 1
    # Avanzar ticks: debe moverse y expirar limpio
    x0, y0 = m.visitantes[0]["x"], m.visitantes[0]["y"]
    for _ in range(4):
        m.tick += 1
        m._mover_visitantes()
    assert (m.visitantes[0]["x"], m.visitantes[0]["y"]) != (x0, y0)
    m.tick = vis["expira_tick"] + 1
    m._mover_visitantes()
    assert len(m.visitantes) == 0
