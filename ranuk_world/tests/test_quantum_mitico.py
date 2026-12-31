"""Tests de la expansion cuantica, maravillas, leyes avanzadas y criaturas miticas."""
import random

from ranuk_world import config as cfg
from ranuk_world.quantum_sim import QuantumOracle
from ranuk_world.world import Mundo


def test_deep_fork_no_comparte_estado():
    m = Mundo(semilla=42)
    for _ in range(10):
        m.paso()
    f = m.deep_fork()
    # el fork debe tener sus propias listas mutables
    assert f.agentes is not m.agentes
    assert f.criaturas is not m.criaturas
    assert f.lugares is not m.lugares
    # mutar la ruta de un agente en el fork no afecta al padre
    if f.agentes:
        f.agentes[0].ruta.append((99, 99))
        assert (99, 99) not in m.agentes[0].ruta
    # avanzar el fork no avanza al padre
    tick_padre = m.tick
    f.paso()
    assert m.tick == tick_padre


def test_crear_maravilla():
    m = Mundo(semilla=7)
    # crear una ciudad para que haya donde levantarla
    m.aplicar("fundar_ciudad", {"nombre": "Nukal"})
    ev = m.aplicar("crear_maravilla", {
        "nombre": "Puente de Luz Eterna",
        "descripcion": "Une dos costas con luz solida",
        "sobre": "conocimiento",
        "signo": "sube",
        "fuerza": 3,
    })
    assert ev is not None
    assert "puente de luz eterna" in m.maravillas
    assert any(e.tipo == "puente de luz eterna" for e in m.edificios)


def test_promulgar_ley_avanzada():
    m = Mundo(semilla=9)
    ev = m.aplicar("promulgar_ley_avanzada", {
        "texto": "Todo granjero debe ofrecer la primera espiga al sol",
        "sobre": "comida",
        "signo": "sube",
        "fuerza": 2,
    })
    assert ev is not None
    assert len(m.leyes_activas) == 1
    assert m.leyes_activas[0]["efecto"]["sobre"] == "comida"
    assert any("primera espiga" in ley for ley in m.leyes)


def test_conductas_miticas():
    m = Mundo(semilla=11)
    # simbiosis: el efecto se vuelve positivo aunque venga negativo
    m.aplicar("crear_criatura", {
        "nombre": "musgo de paz",
        "conducta": "simbiosis",
        "sobre": "felicidad",
        "signo": "baja",
        "fuerza": 2,
    })
    # hibernacion: en helada no se mueve
    m.aplicar("crear_criatura", {
        "nombre": "oso de escarcha",
        "conducta": "hibernacion",
        "sobre": "energia",
        "signo": "sube",
        "fuerza": 1,
    })
    # caza: persigue en grupo
    m.aplicar("crear_criatura", {
        "nombre": "jauria sombria",
        "conducta": "caza",
        "sobre": "mortalidad",
        "signo": "sube",
        "fuerza": 1,
    })
    # forzar helada para probar hibernacion
    m.clima = "helada"
    for _ in range(5):
        m.paso()
    # al menos las criaturas existen y tienen conductas validas
    for c in m.criaturas:
        assert c.especie in m.especies
        assert m.especies[c.especie]["conducta"] in ("simbiosis", "hibernacion", "caza", "acuatica", "voladora", "manada", "rebano")


def test_quantum_oracle_suma_probabilidades():
    m = Mundo(semilla=13)
    for _ in range(20):
        m.paso()
    full = m.to_dict()
    qo = QuantumOracle(n_forks=12, pasos_por_fork=15, intervalo=1,
                       workers=2, pool="thread")
    qo.actualizar_snap(full)
    base = Mundo.from_dict(full)
    qo._calcular(base, full)
    pred = qo.predicciones()
    assert abs(sum(pred.values()) - 1.0) < 0.01
    assert all(0 <= v <= 1 for v in pred.values())


def test_carga_estado_con_campos_nuevos():
    # Simula un estado viejo sin los nuevos campos: debe cargar con defaults
    m = Mundo(semilla=3)
    d = m.to_dict()
    d.pop("caravanas", None)
    d.pop("fertilidad", None)
    d.pop("leyes_activas", None)
    d.pop("maravillas", None)
    m2 = Mundo.from_dict(d)
    assert isinstance(m2.caravanas, list)
    assert isinstance(m2.fertilidad, list)
    assert isinstance(m2.leyes_activas, list)
    assert isinstance(m2.maravillas, set)
