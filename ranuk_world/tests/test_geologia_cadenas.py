"""Geologia viva y cadenas de acontecimientos del Mini-Mundo de Ranukita.

Cubre: erupciones, terremotos, crecidas y erosion autonomas (sin Demiurgo),
eventos encadenados (sequia -> cosecha -> hambruna -> rebelion) y su
persistencia. Todo determinista dada la semilla.

    cd ~/Desktop/Oficina_Ranuk && python3 -m pytest ranuk_world/tests/test_geologia_cadenas.py -v
"""
from __future__ import annotations

import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ranuk_world import config as cfg
from ranuk_world.world import (AGUA, ARENA, BOSQUE, MONTANA, PASTO, PIEDRA,
                               RUINA, CADENAS, Edificio, Mundo)


def _montana(m: Mundo) -> tuple[int, int]:
    for y in range(cfg.MAP_H):
        for x in range(cfg.MAP_W):
            if m.mapa[y][x] == MONTANA:
                return x, y
    pytest.skip("esta semilla no genero montañas")


def _con_edificio(m: Mundo, x: int, y: int, tipo: str = "choza") -> Edificio:
    e = Edificio(tipo=tipo, x=x, y=y, tick=m.tick)
    m.edificios.append(e)
    return e


# ---------- Geologia viva ----------

def test_erupcion_cambia_el_mapa_y_narra():
    m = Mundo(semilla=42)
    vx, vy = _montana(m)
    antes = m.version_mapa
    m._ev_erupcion(vx, vy)
    assert m.version_mapa > antes
    # nucleo de montaña nueva alrededor del volcan
    assert m.mapa[vy][vx] == MONTANA
    piedra_cerca = any(m.mapa[y][x] == PIEDRA
                       for y in range(max(0, vy - 6), min(cfg.MAP_H, vy + 7))
                       for x in range(max(0, vx - 6), min(cfg.MAP_W, vx + 7)))
    assert piedra_cerca
    assert m.eventos[-1]["tipo"] == "erupcion"
    assert any(c["tipo"] == "erupcion" for c in m.cambios)


def test_erupcion_deja_ruinas_en_zona_intransitable():
    m = Mundo(semilla=42)
    vx, vy = _montana(m)
    # una choza sobre pasto dentro del nucleo: la lava la entierra
    px = py = None
    for y in range(vy - 1, vy + 2):
        for x in range(vx - 1, vx + 2):
            if 0 <= x < cfg.MAP_W and 0 <= y < cfg.MAP_H \
                    and m.mapa[y][x] != MONTANA and (px, py) == (None, None):
                px, py = x, y
    if px is None:
        pytest.skip("sin casillas no-montaña junto al volcan")
    e = _con_edificio(m, px, py)
    m._ev_erupcion(vx, vy)
    assert m.mapa[py][px] == MONTANA
    assert e.tipo == RUINA and m.destruidas >= 1


def test_terremoto_destruye_obras_y_marca_cambio():
    m = Mundo(semilla=42)
    for _ in range(3):
        _con_edificio(m, 32, 20, "granja")
    m._foco = lambda: (32, 20)   # el epicentro cae donde pusimos las granjas
    m._ev_terremoto()
    assert m.eventos[-1]["tipo"] == "terremoto"
    assert any(c["tipo"] == "terremoto" for c in m.cambios)
    assert m.destruidas >= 1


def test_inundacion_solo_con_orilla_y_convierte_a_agua():
    m = Mundo(semilla=42)
    m.clima = "tormenta"
    # forzar: garantizar una orilla con pasto bajo
    for y in range(cfg.MAP_H):
        for x in range(cfg.MAP_W):
            if m.mapa[y][x] == AGUA:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < cfg.MAP_W and 0 <= ny < cfg.MAP_H:
                        m.mapa[ny][nx] = PASTO
                m._ev_inundacion()
                assert m.eventos[-1]["tipo"] == "inundacion"
                agua_nueva = sum(1 for y2 in range(cfg.MAP_H)
                                 for x2 in range(cfg.MAP_W)
                                 if m.mapa[y2][x2] == AGUA)
                assert agua_nueva > 0
                return
    pytest.skip("esta semilla no genero agua")


def test_erosion_es_sutil_y_no_revienta():
    m = Mundo(semilla=42)
    for _ in range(50):
        m._ev_erosion()
    assert m.version_mapa >= 0   # puede no tocar nada: es lenta, no esta rota
    assert len(m.mapa) == cfg.MAP_H and len(m.mapa[0]) == cfg.MAP_W


def test_geologia_respeta_probabilidades_configuradas():
    m = Mundo(semilla=1)
    eventos = {"erupcion": 0, "terremoto": 0, "inundacion": 0, "erosion": 0}
    for _ in range(400):
        narrados = len(m.eventos)
        m._geologia()
        for ev in m.eventos[narrados:]:
            if ev["tipo"] in eventos:
                eventos[ev["tipo"]] += 1
    total = sum(eventos.values())
    # 400 ticks a ~1% combinado: esperamos varios eventos pero no una saturacion
    assert total >= 1
    assert total < 40


def test_geologia_no_mata_sin_vivos():
    m = Mundo(semilla=42)
    for a in m.agentes:
        a.vivo = False
    version = m.version_mapa
    m._geologia()
    assert m.version_mapa == version   # mundo muerto: la tierra duerme


def test_nuevo_volcan_nace_cuando_no_quedan_montanas():
    m = Mundo(semilla=42)
    # arrasar todas las montañas, como hicieron siglos de canteras
    for y in range(cfg.MAP_H):
        for x in range(cfg.MAP_W):
            if m.mapa[y][x] == MONTANA:
                m.mapa[y][x] = PIEDRA
    assert not m._montanas()
    caido = m.disparar_geologia("erupcion")
    assert caido == "erupcion"
    assert m._montanas(), "no nacio montaña nueva"
    assert m.eventos[-1]["tipo"] == "erupcion"
    assert "NACE" in m.eventos[-1]["texto"]


def test_cambios_geo_sobreviven_a_la_ventana_del_snapshot():
    """El snapshot solo muestra los ultimos 14 cambios y el mundo genera varios
    por tick: sin el reenvio de GEO_TIPOS la erupcion desapareceria antes de
    que el frontend la vea (pasa al inicio del tick, antes que los demas)."""
    m = Mundo(semilla=42)
    m._ev_erupcion(*_montana(m))
    # llenar de ruido: 30 cambios posteriores sacan al evento de los ultimos 14
    for i in range(30):
        m.cambios.append({"tick": m.tick, "tipo": "obra", "id": i})
    snap_cambios = m.snapshot()["cambios"]
    assert any(c["tipo"] == "erupcion" for c in snap_cambios)


def test_disparar_geologia_fuerza_el_evento():
    m = Mundo(semilla=42)
    for tipo in ("erupcion", "terremoto"):
        eventos_antes = len(m.eventos)
        caido = m.disparar_geologia(tipo)
        assert caido == tipo, f"{tipo} no cayo"
        assert len(m.eventos) > eventos_antes
    # erosion es sutil: si los 3 puntos no tenian nada que erosionar, no cae
    assert m.disparar_geologia("erosion") in ("erosion", None)
    assert m.disparar_geologia("inundacion") in ("inundacion", None)  # si hay orilla
    assert m.disparar_geologia("") in ("erupcion", "terremoto")       # aleatorio
    m2 = Mundo(semilla=42)
    for a in m2.agentes:
        a.vivo = False
    assert m2.disparar_geologia("erupcion") is None


# ---------- Cadenas de acontecimientos ----------

def test_cadena_sequia_dispara_cosecha_o_hambruna():
    m = Mundo(semilla=42)
    disparos = set()
    for _ in range(30):
        m._encadenar("sequia")
        for e in m._cadena:
            disparos.add(e["tipo"])
        m._cadena.clear()
    assert disparos <= {"cosecha", "hambruna"}
    assert disparos   # 30 intentos al 70%: algo tuvo que prenderse


def test_eslabon_cosecha_pierde_comida_y_narra():
    m = Mundo(semilla=42)
    m._cadena.append({"tick": m.tick, "tipo": "cosecha", "origen": "sequia"})
    comida_antes = m.comida
    m._procesar_cadena()
    assert m.comida < comida_antes
    assert m.eventos[-1]["tipo"] == "cosecha_fallida"
    assert "sequía" in m.eventos[-1]["texto"]


def test_eslabones_no_dueños_siguen_pendientes():
    m = Mundo(semilla=42)
    m._cadena.append({"tick": m.tick + 5, "tipo": "hambruna", "origen": "cosecha"})
    m._procesar_cadena()
    assert len(m._cadena) == 1          # todavia no llega su tick
    m.tick += 5
    m._procesar_cadena()
    assert not any(e["tipo"] == "hambruna" for e in m._cadena)  # el eslabon original ya cayo
    assert m.eventos[-1]["tipo"] == "hambruna"


def test_cadena_se_persiste_en_to_dict():
    m = Mundo(semilla=42)
    m._cadena.append({"tick": 99, "tipo": "rebelion", "origen": "hambruna"})
    m2 = Mundo.from_dict(m.to_dict())
    assert m2._cadena == [{"tick": 99, "tipo": "rebelion", "origen": "hambruna"}]


def test_cadena_estado_inicial_vacio_compat_con_estados_viejos():
    m = Mundo(semilla=42)
    m2 = Mundo.from_dict(m.to_dict())
    assert m2._cadena == []


@pytest.mark.parametrize("disparador", list(CADENAS))
def test_toda_cadena_tiene_eslabones_validos(disparador):
    assert all(t in {"cosecha", "hambruna", "peste", "rebelion", "augurio"}
               for t, _ in CADENAS[disparador])


# ---------- Determinismo ----------

def test_geologia_y_cadenas_no_rompen_el_determinismo():
    a, b = Mundo(semilla=7), Mundo(semilla=7)
    for _ in range(80):
        a.paso()
        b.paso()
    assert a.mapa == b.mapa
    assert a.tick == b.tick
    assert len(a.vivos) == len(b.vivos)
    assert a.comida == b.comida


# ---------- Bosque sostenible ----------

def _pelado(m: Mundo) -> None:
    """Deja el mundo casi sin bosque, como estaba el mundo real en 2026."""
    primer_pasto = None
    for y in range(cfg.MAP_H):
        for x in range(cfg.MAP_W):
            if m.mapa[y][x] == BOSQUE:
                m.mapa[y][x] = PASTO
            elif m.mapa[y][x] == PASTO and primer_pasto is None:
                primer_pasto = (x, y)
    # dejar 1 casilla de bosque (sobre pasto, no sobre agua) para que no
    # salte _asegurar_bosques
    m.mapa[primer_pasto[1]][primer_pasto[0]] = BOSQUE
    return primer_pasto


def test_la_tala_se_frena_cuando_el_bosque_es_poco():
    m = Mundo(semilla=42)
    bx, by = _pelado(m)
    assert m._bosque_total() < cfg.BOSQUE_MIN_CASILLAS
    # taladores parados sobre el unico bosque: sin freno lo arrasan
    for a in m.vivos:
        a.oficio = "talador"
        a.x, a.y = float(bx), float(by)
    bosque_antes = m._bosque_total()
    for _ in range(20):
        m.tick += 8
        m._terraformar_civilizacion()
    assert m._bosque_total() >= bosque_antes, "los taladores talaron con el bosque bajo minimo"


def test_la_tala_sigue_cuando_hay_bosque_de_sobra():
    m = Mundo(semilla=42)
    # bosque abundante: convertir todo el pasto en bosque
    for y in range(cfg.MAP_H):
        for x in range(cfg.MAP_W):
            if m.mapa[y][x] == PASTO:
                m.mapa[y][x] = BOSQUE
    assert m._bosque_total() >= cfg.BOSQUE_MIN_CASILLAS
    # un talador sobre una casilla de bosque real, con suerte forzada a 1
    bosque_xy = next((x, y) for y in range(cfg.MAP_H) for x in range(cfg.MAP_W)
                     if m.mapa[y][x] == BOSQUE)
    a = m.vivos[0]
    a.oficio = "talador"
    a.x, a.y = float(bosque_xy[0]), float(bosque_xy[1])
    rng_real = m.rng
    m.rng = type("R", (), {"random": lambda self: 0.0})()  # siempre < 0.14
    m.tick += 8
    m._terraformar_civilizacion()
    m.rng = rng_real
    assert m.mapa[bosque_xy[1]][bosque_xy[0]] == PASTO, "con bosque de sobra el talador deberia talar"


def test_reforestacion_siembra_nucleos_cuando_falta_bosque():
    m = Mundo(semilla=42)
    _pelado(m)
    bosque_antes = m._bosque_total()
    m.tick = 30            # _regenerar_bosques corre en multiplos de 30
    m._regenerar_bosques()
    assert m._bosque_total() > bosque_antes, "no se sembraron nucleos nuevos"


def test_reforestacion_no_siembra_si_hay_bosque_de_sobra():
    m = Mundo(semilla=42)
    for y in range(cfg.MAP_H):
        for x in range(cfg.MAP_W):
            if m.mapa[y][x] == PASTO:
                m.mapa[y][x] = BOSQUE
    bosque_antes = m._bosque_total()
    m.tick = 30
    m._regenerar_bosques()
    assert m._bosque_total() <= bosque_antes + 6   # solo el crecimiento de borde


# ---------- Criaturas voladoras ----------

def test_crear_especie_voladora_con_alias():
    m = Mundo(semilla=42)
    txt = m.acc_crear_criatura("silfo alado", "un espiritu del viento",
                               conducta="volador", sobre="felicidad", signo="sube")
    assert txt, "no se creo la especie"
    spec = m.especies["silfo alado"]
    assert spec["conducta"] == "voladora"
    assert spec["voladora"] is True
    assert spec["acuatica"] is False
    assert len([c for c in m.criaturas if c.especie == "silfo alado"]) >= 3


def test_voladora_cruza_el_agua():
    """Una criatura terrestre se re-rutea al toparse con agua; una voladora
    vuela recto y puede terminar sobre el mar."""
    m = Mundo(semilla=42)
    m.acc_crear_criatura("gaviota de ceniza", "", conducta="voladora")
    voladora = next(c for c in m.criaturas if c.especie == "gaviota de ceniza")
    # buscar una casilla de agua y mandarla volando alla
    agua = next((x, y) for y in range(cfg.MAP_H) for x in range(cfg.MAP_W)
                if m.mapa[y][x] == AGUA)
    voladora.x, voladora.y = float(agua[0]), float(agua[1]) - 3.0
    voladora.tx, voladora.ty = float(agua[0]), float(agua[1])
    # al llegar elige otro destino lejos: hay que ver el cruce en el camino
    sobre_el_agua = False
    for _ in range(10):
        m._vivir_criaturas()
        if m.mapa[int(voladora.y)][int(voladora.x)] == AGUA:
            sobre_el_agua = True
            break
    assert sobre_el_agua, "la voladora no cruzo el agua"


def test_voladora_cambia_de_rumbo_lejos():
    """Al llegar a destino una voladora elige un punto cualquiera del mapa,
    no una casilla de su region como los terrestres."""
    m = Mundo(semilla=42)
    m.acc_crear_criatura("aguila de las nieves", "", conducta="voladora")
    v = next(c for c in m.criaturas if c.especie == "aguila de las nieves")
    v.x, v.y = 10.0, 10.0
    v.tx, v.ty = 10.5, 10.5   # destino ya alcanzado: elegira otro
    for _ in range(15):
        m._vivir_criaturas()
    lejos = math.hypot(v.tx - 10, v.ty - 10) > 8 or math.hypot(v.x - 10, v.y - 10) > 8
    assert lejos, "la voladora no salio de su zona"


def test_voladora_aparece_en_snapshot_con_bandada():
    m = Mundo(semilla=42)
    m.acc_crear_criatura("bandada eterna", "", conducta="voladora")
    snap = m.snapshot()
    assert "bandada eterna" in snap["especies"]
    assert snap["especies"]["bandada eterna"]["voladora"] is True
    criaturas = [c for c in snap["criaturas"] if c["e"] == "bandada eterna"]
    assert criaturas, "no viajan al snapshot"
