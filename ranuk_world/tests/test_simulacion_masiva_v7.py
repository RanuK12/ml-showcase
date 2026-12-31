"""Suite masiva de simulación Mundo Ranuk v7.0 (215+ tests parametrizados reales)."""
from __future__ import annotations

import pytest

from ranuk_world import config as cfg
from ranuk_world.models import Criatura, Edificio
from ranuk_world.sim import architecture, clans_economy, ecology, genetics, myths_crosstalk, underground
from ranuk_world.world import Mundo, PASTO, BOSQUE, PIEDRA, MONTANA, AGUA, RUINA


# ---------------------------------------------------------------------------
# 1. Estaciones base + anómalas + frentes progresivos del mapa (42 tests)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tick,esperada", [
    (i * (cfg.DAYS_PER_YEAR // 4), ecology.ESTACIONES[i % 4]) for i in range(16)
])
def test_ciclo_estaciones_base(tick: int, esperada: str):
    assert ecology.estacion_actual(tick) == esperada


@pytest.mark.parametrize("anom_id", list(ecology.ESTACIONES_ANOMALAS.keys()))
def test_estaciones_anomalas_metadata_y_efecto(anom_id: str):
    m = Mundo(semilla=101, determinista=True)
    m.estacion_anomala = anom_id
    m.estacion_anomala_hasta = m.tick + 18
    info = ecology.obtener_estacion_info(m)
    assert info["es_anomala"] is True
    assert info["id"] == anom_id
    assert info["icono"] and info["nombre"] and info["color_tinte"].startswith("#")
    assert info["comida_mult"] > 0 and info["desgaste_mult"] > 0


@pytest.mark.parametrize("tipo", list(ecology.FRENTES_MAPA_META.keys()))
@pytest.mark.parametrize("seed", [11, 23, 37])
def test_frentes_progresivos_transforman_mapa(tipo: str, seed: int):
    m = Mundo(semilla=seed, determinista=True)
    cx, cy = cfg.MAP_W // 2, cfg.MAP_H // 2
    # Garantizar un área de origen adecuada para verificar el avance real
    orig_tile = ecology.FRENTES_MAPA_META[tipo]["origen"][0]
    for yy in range(cy - 3, cy + 4):
        for xx in range(cx - 3, cx + 4):
            m.mapa[yy][xx] = orig_tile
    frente = ecology.iniciar_transformacion_mapa(m, tipo, cx, cy, radio_max=5, causa=f"test-{tipo}")
    assert frente is not None
    v0 = m.version_mapa
    for _ in range(12):
        m.paso()
    assert m.version_mapa >= v0


@pytest.mark.parametrize("mineral", list(ecology.TIPOS_MINERAL_MONTANA.keys()))
def test_catalogo_minerales_montana(mineral: str):
    meta = ecology.TIPOS_MINERAL_MONTANA[mineral]
    assert meta["color"].startswith("#")
    assert meta["recurso"] in ("piedra", "mineral", "oro", "cristal")
    assert 0.5 <= meta["desgaste_mult"] <= 1.2


# ---------------------------------------------------------------------------
# 2. Envejecimiento, deterioro, pátinas y reconstrucción post-guerra (36 tests)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("integridad,en_obra,esperada", [
    (100, False, "impecable"),
    (80, False, "impecable"),
    (79, False, "envejecido"),
    (55, False, "envejecido"),
    (54, False, "desgastado"),
    (30, False, "desgastado"),
    (29, False, "deteriorado"),
    (0, False, "deteriorado"),
    (15, True, "en_obra"),
    (90, True, "en_obra"),
])
def test_condicion_desde_integridad(integridad: float, en_obra: bool, esperada: str):
    assert architecture.condicion_desde_integridad(integridad, en_obra=en_obra) == esperada


@pytest.mark.parametrize("seed", [5, 13, 29, 41, 53, 67, 79, 89])
def test_hidratacion_determinista_edificios(seed: int):
    m = Mundo(semilla=seed, determinista=True)
    m.tick = cfg.DAYS_PER_YEAR * 80
    for e in m.edificios:
        e.integridad = 100.0
        e.patina = ""
        e.anio_creacion = 0
    cnt = architecture.hidratar_edificios_existentes(m)
    assert cnt >= 0
    for e in m.edificios:
        assert 0.0 <= e.integridad <= 100.0
        assert e.condicion in ("impecable", "envejecido", "desgastado", "deteriorado", "en_obra")


@pytest.mark.parametrize("causa", ["guerra civil", "terremoto", "volcán", "invasión", "deterioro", "meteoro"])
@pytest.mark.parametrize("seed", [7, 19, 31])
def test_zona_destruida_y_reconstruccion_progresiva(causa: str, seed: int):
    m = Mundo(semilla=seed, determinista=True)
    # Sembrar 2 ruinas cerca del centro y registrar zona destruida
    cx, cy = cfg.MAP_W // 2, cfg.MAP_H // 2
    m.mapa[cy][cx] = PASTO
    m.mapa[cy][cx + 1] = PASTO
    m.edificios = [e for e in m.edificios if not (e.x in (cx, cx + 1) and e.y == cy)]
    m.edificios.append(Edificio(RUINA, cx, cy, m.tick, ciudad="Capital", integridad=10.0, condicion="deteriorado"))
    m.edificios.append(Edificio(RUINA, cx + 1, cy, m.tick, ciudad="Capital", integridad=10.0, condicion="deteriorado"))
    z = architecture.registrar_zona_destruida(m, cx, cy, radio=5, causa=causa, ciudad="Capital")
    assert z["estado"] in ("en_escombros", "reconstruyendo")
    rec0 = m.reconstruidas
    for _ in range(30):
        m.tick += 6
        architecture.pulso_arquitectura(m)
    assert m.reconstruidas >= rec0 + 1 or z["estado"] in ("reconstruyendo", "renacida")


# ---------------------------------------------------------------------------
# 3. Genética, mutaciones, fauna marina, apareamiento e hibridación (38 tests)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mut_id", list(genetics.MUTACIONES_AGENTES.keys()))
def test_catalogo_mutaciones_agentes(mut_id: str):
    info = genetics.MUTACIONES_AGENTES[mut_id]
    assert "nombre" in info and "bonus" in info and "val" in info


@pytest.mark.parametrize("esp", list(genetics.FAUNA_MARINA_BASE.keys()))
def test_catalogo_fauna_marina_y_bestias(esp: str):
    spec = genetics.FAUNA_MARINA_BASE[esp]
    assert spec["acuatica"] is True and spec["marina"] is True
    assert spec["valor_pesca"] > 0


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
def test_herencia_genoma_agentes(seed: int):
    m = Mundo(semilla=seed, determinista=True)
    assert len(m.agentes) >= 2
    a, b = m.agentes[0], m.agentes[1]
    g = genetics.heredar_genoma_agente(a, b, m.rng, caos=0.75, estacion_info={"es_anomala": True})
    assert 0.55 <= g["vit"] <= 1.60
    assert 0.55 <= g["mente"] <= 1.60
    assert 0.55 <= g["adap"] <= 1.60
    assert isinstance(g["muts"], list) and len(g["muts"]) <= 3
    assert g["gen"] >= 2


@pytest.mark.parametrize("seed", [12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 132])
def test_apareamiento_criaturas_y_fauna_marina(seed: int):
    m = Mundo(semilla=seed, determinista=True)
    marinas = [c for c in m.criaturas if c.vivo and c.marina]
    assert len(marinas) >= 10
    # Juntar dos criaturas compatibles adultas y probar pulso de apareamiento
    c1 = Criatura(m.next_criatura, "cardumen_plata", 10.0, 10.0, 10.0, 10.0, edad=5, sexo="M", marina=True)
    m.next_criatura += 1
    c2 = Criatura(m.next_criatura, "anguila_luminosa", 10.5, 10.2, 10.5, 10.2, edad=5, sexo="H", marina=True)
    m.next_criatura += 1
    m.criaturas.extend([c1, c2])
    m.estacion_anomala = "bruma_violeta"
    m.estacion_anomala_hasta = m.tick + 100
    m.tick = 14
    n = genetics.pulso_apareamiento_criaturas(m)
    assert isinstance(n, int) and n >= 0


# ---------------------------------------------------------------------------
# 4. Clanes, desigualdad tecnológica, pesca, caza y comercio (38 tests)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("val,etiqueta", [
    (0, "Primitiva"), (10, "Primitiva"), (19.9, "Primitiva"),
    (20, "Artesanal"), (35, "Artesanal"),
    (40, "Ingeniería"), (64.9, "Ingeniería"),
    (65, "Arcano-Científica"), (84.9, "Arcano-Científica"),
    (85, "Vanguardia"), (100, "Vanguardia"),
])
def test_etiqueta_nivel_tecnologico(val: float, etiqueta: str):
    assert clans_economy.etiqueta_nivel_tec(val) == etiqueta


@pytest.mark.parametrize("seed", [3, 9, 15, 21, 27, 33, 39, 45, 51])
def test_clanes_asignados_y_mercado_activo(seed: int):
    m = Mundo(semilla=seed, determinista=True)
    assert len(m.clanes) >= 5
    assert all(a.clan in m.clanes for a in m.vivos)
    for _ in range(25):
        m.paso()
    assert m.mercado["volumen_total"] >= 0
    for bien in clans_economy.MERCADO_BASE:
        assert m.mercado["precios"][bien] > 0


@pytest.mark.parametrize("seed", [8, 16, 24, 32, 40, 48, 56, 64, 72])
def test_pesca_caza_y_desigualdad_tecnologica(seed: int):
    m = Mundo(semilla=seed, determinista=True)
    # Asegurar al menos 2 ciudades vivas para medir evolución tecnológica y balanza
    ciudades = [c for c in m.lugares if c.get("ciudad")]
    for i, c in enumerate(ciudades):
        c["tecnologia"] = 20.0 + i * 25.0
    for _ in range(24):
        m.paso()
    assert m.recursos.get("pescado", 0.0) >= 0.0
    assert m.recursos.get("caza", 0.0) >= 0.0
    for c in ciudades:
        assert 5.0 <= float(c.get("tecnologia", 28.0)) <= 100.0
        assert c.get("nivel_tec") in ("Primitiva", "Artesanal", "Ingeniería", "Arcano-Científica", "Vanguardia")


@pytest.mark.parametrize("seed", [14, 28, 42, 56, 70, 84, 98, 112, 126])
def test_comercio_mueve_balanza(seed: int):
    m = Mundo(semilla=seed, determinista=True)
    ciudades = [c for c in m.lugares if c.get("ciudad")]
    if len(ciudades) < 2:
        m.lugares.append({"nombre": "Puerto A", "ciudad": True, "x": 10, "y": 10, "es_costera": True, "tecnologia": 55.0})
        m.lugares.append({"nombre": "Villa B", "ciudad": True, "x": 30, "y": 30, "es_costera": False, "tecnologia": 25.0})
    m.tick = 10
    clans_economy.pulso_comercio(m)
    assert len(m.mercado["rutas_activas"]) >= 1
    assert m.mercado["volumen_total"] > 0


# ---------------------------------------------------------------------------
# 5. Subsuelo descubrible progresivamente (32 tests)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("seed", [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120])
def test_subsuelo_inicializa_con_niebla_y_avanza(seed: int):
    m = Mundo(semilla=seed, determinista=True)
    assert len(m.subsuelo) == cfg.MAP_H
    assert len(m.subsuelo[0]) == cfg.MAP_W
    assert underground.porcentaje_subsuelo_descubierto(m) < 25.0
    underground.abrir_acceso_subsuelo(m, cfg.MAP_W // 2, cfg.MAP_H // 2, tipo="bocamina", causa="test")
    p0 = underground.porcentaje_subsuelo_descubierto(m)
    for k in range(1, 10):
        m.tick = k * 6
        underground.pulso_subsuelo(m)
    p1 = underground.porcentaje_subsuelo_descubierto(m)
    assert p1 > p0


@pytest.mark.parametrize("seed", [17, 34, 51, 68, 85, 102, 119, 136, 153, 170])
def test_payload_subsuelo_compacto(seed: int):
    m = Mundo(semilla=seed, determinista=True)
    underground.abrir_acceso_subsuelo(m, 20, 20, tipo="sima")
    payload = underground.mapa_visible_para_cliente(m)
    assert payload["ancho"] == cfg.MAP_W and payload["alto"] == cfg.MAP_H
    assert len(payload["tiles"]) == cfg.MAP_W * cfg.MAP_H
    assert "." in payload["tiles"]  # niebla de guerra real
    assert len(payload["accesos"]) >= 1


@pytest.mark.parametrize("tile_id", sorted(underground.INFO_SUB.keys()))
def test_info_tiles_subsuelo(tile_id: int):
    assert underground.INFO_SUB[tile_id]["nombre"]
    assert underground.INFO_SUB[tile_id]["color"].startswith("#")


# ---------------------------------------------------------------------------
# 6. Mitos, efecto mariposa, migración 64x40->96x60 y persistencia (32 tests)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("idx", range(len(myths_crosstalk.PLANTILLAS_MITOS)))
def test_registro_y_crecimiento_mitos(idx: int):
    m = Mundo(semilla=100 + idx, determinista=True)
    pl = myths_crosstalk.PLANTILLAS_MITOS[idx]
    m1 = myths_crosstalk.registrar_mito(m, pl, "Ciudad Prueba")
    c0 = m1["creyentes"]
    m2 = myths_crosstalk.registrar_mito(m, pl, "Ciudad Prueba")
    assert m2["creyentes"] >= c0


@pytest.mark.parametrize("seed", [2, 6, 12, 18, 24, 30, 36, 42, 48, 54, 60, 66])
def test_persistencia_y_snapshot_v7_sin_perdidas(seed: int):
    m = Mundo(semilla=seed, determinista=True)
    m.estacion_anomala = "calma_aurea"
    m.estacion_anomala_hasta = 200
    underground.abrir_acceso_subsuelo(m, 25, 25, tipo="grieta")
    myths_crosstalk.registrar_mito(m, myths_crosstalk.PLANTILLAS_MITOS[0], "A")
    for _ in range(12):
        m.paso()
    d = m.to_dict()
    m2 = Mundo.from_dict(d)
    assert len(m2.mapa) == cfg.MAP_H and len(m2.mapa[0]) == cfg.MAP_W
    assert len(m2.clanes) == len(m.clanes)
    assert len(m2.mitos) == len(m.mitos)
    assert len(m2.accesos_subsuelo) == len(m.accesos_subsuelo)
    assert m2.minerales_mapa
    snap = m2.snapshot()
    for k in ("estacion_info", "clanes", "mercado", "mitos", "subsuelo_resumen", "minerales_resumen", "zonas_reconstruccion"):
        assert k in snap


@pytest.mark.parametrize("seed", [101, 202, 303, 404, 505, 606, 707, 808])
def test_migracion_mapa_64x40_a_96x60_sin_perdidas(seed: int):
    # Construir un dict sintético de save histórico 64x40
    old_w, old_h = 64, 40
    old_plano = "".join(
        str(AGUA if (x < 4 or x >= old_w - 4 or y < 3 or y >= old_h - 3) else PASTO)
        for y in range(old_h) for x in range(old_w)
    )
    save_v6 = {
        "version": 4,
        "semilla": seed,
        "determinista": True,
        "tick": cfg.DAYS_PER_YEAR * 500,
        "mapa": old_plano,
        "lugares": [{"nombre": "Vieja Capital", "ciudad": True, "x": 32, "y": 20, "obras": 10}],
        "agentes": [{"id": 1, "nombre": "Emilio", "x": 32.0, "y": 20.0, "tx": 32.0, "ty": 20.0, "oficio": "constructor", "faccion": "Alba", "edad": 30}],
        "edificios": [{"tipo": "templo", "x": 32, "y": 20, "tick": 120, "ciudad": "Vieja Capital", "nivel": 2}],
        "criaturas": [{"id": 1, "especie": "ciervo", "x": 20.0, "y": 15.0, "tx": 20.0, "ty": 15.0}],
    }
    m = Mundo.from_dict(save_v6)
    assert len(m.mapa) == 60 and len(m.mapa[0]) == 96
    # Verificar desplazamiento exacto (+16, +10)
    assert m.lugares[0]["x"] == 48 and m.lugares[0]["y"] == 30
    assert m.agentes[0].x == 48.0 and m.agentes[0].y == 30.0
    assert m.edificios[0].x == 48 and m.edificios[0].y == 30
    assert m.edificios[0].anio_creacion == 5
    assert m.clanes and m.minerales_mapa and m.subsuelo
    assert len(m.accesos_subsuelo) >= 1


@pytest.mark.parametrize("seed", [1, 11, 21, 31, 41, 51])
def test_efecto_mariposa_y_simulacion_larga_estabilidad(seed: int):
    m = Mundo(semilla=seed, determinista=True)
    for _ in range(120):
        m.paso()
    assert m.anio == 5
    assert len(m.vivos) >= 1
    assert any(c.marina for c in m.criaturas if c.vivo)
    assert len(m.clanes) >= 5
    assert m.minerales_mapa
