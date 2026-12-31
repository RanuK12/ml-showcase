"""Evolución cognitiva de ciudadanos y civilización — Mundo Ranuk v6.6.

Los habitantes no son todos iguales ni evolucionan siempre hacia arriba:
- Cada ciudadano tiene `intelecto` (0..100) heredado con variación genética.
- Cerca de bibliotecas, academias, observatorios y templos —y en tiempos estables—
  el intelecto sube y surgen inventos brillantes.
- Bajo caos alto, guerras, hambruna o crisis, la sociedad puede sufrir regresión
  cognitiva: supersticiones, errores cómicos y edades oscuras.
"""
from __future__ import annotations

import math
from typing import Any

_CENTROS_SABER = ("biblioteca", "academia", "universidad", "observatorio", "templo", "escuela", "archivo")

_OFICIO_BONUS = {
    "erudito": 16.0,
    "alquimista": 14.0,
    "sacerdote": 8.0,
    "mercader": 6.0,
    "constructor": 4.0,
    "granjero": -1.0,
    "recolector": -3.0,
    "talador": -3.0,
    "pescador": -2.0,
}

_INVENTOS_GENIALES = [
    ("diseña una polea compuesta que agiliza las obras", "piedra", 12.0),
    ("perfecciona la rotación de cultivos y evita heladas", "comida", 16.0),
    ("compone tablas astronómicas que guían caravanas", "oro", 18.0),
    ("inventa un lente pulido que multiplica el saber local", "cristal", 3.5),
    ("formula un sistema de contabilidad que reduce pérdidas", "oro", 14.0),
]

_METIDAS_DE_PATA = [
    ("intenta regar los cultivos con agua salada «para darles sabor»", "comida", -8.0),
    ("declara sagrada una piedra común y distrae a media plaza", "oro", -6.0),
    ("calcula mal un andamio y construye una pared gloriosamente torcida", "piedra", -5.0),
    ("olvida dónde enterró sus ahorros y culpa a los pájaros", "oro", -7.0),
    ("organiza una reunión para inventar una rueda cuadrada", "madera", -5.0),
]


def clasificar_intelecto(iq: float, excentricidad: float = 20.0) -> str:
    val = float(iq)
    if val < 26.0:
        return "instintivo"
    if val < 45.0:
        return "ingenuo"
    if val < 68.0:
        return "practico"
    if val < 86.0:
        return "erudito"
    return "genio_excentrico" if float(excentricidad) >= 62.0 else "visionario"


def inicializar_intelecto_agente(a: Any, rng: Any, padre_iq: float | None = None) -> float:
    if padre_iq is not None:
        base = float(padre_iq) + rng.uniform(-14.0, 14.0)
    else:
        bonus_of = _OFICIO_BONUS.get((a.oficio or "").lower(), 0.0)
        # Determinístico por atributos propios cuando no hay padre (evita alterar secuencias RNG de tests semilla)
        pseudo_var = ((int(getattr(a, "id", 1)) * 37 + int(float(getattr(a, "tono", 180)))) % 29) - 14
        base = 44.0 + bonus_of + (float(a.curiosidad) - 50.0) * 0.25 + min(18.0, float(a.conocimiento) * 0.06) + pseudo_var
    iq = max(8.0, min(99.0, round(base, 1)))
    a.intelecto = iq
    a.nivel_cognitivo = clasificar_intelecto(iq, a.excentricidad)
    return iq


def perfil_civilizacion(iq_medio: float, caos: float = 0.5) -> str:
    ef = float(iq_medio) - max(0.0, float(caos) - 0.65) * 20.0
    if ef >= 74.0:
        return "Visionaria"
    if ef >= 60.0:
        return "Ilustrada"
    if ef >= 44.0:
        return "Pragmática"
    if ef >= 30.0:
        return "Supersticiosa"
    return "Instintiva"


def pulso_cognicion(mundo: Any) -> None:
    """Actualiza evolución o regresión cognitiva cada 6 ticks y dispara sucesos coherentes."""
    if mundo.tick % 6 != 0:
        return
    vivos = mundo.vivos
    if not vivos:
        mundo.intelecto_medio = 0.0
        mundo.perfil_cognitivo = "Extinta"
        return

    # Localizar centros de saber activos
    centros = [
        (float(e.x), float(e.y))
        for e in mundo.edificios
        if e.tipo != "ruina" and any(k in (e.tipo or "").lower() for k in _CENTROS_SABER)
    ]

    caos = float(getattr(mundo, "caos", 0.5))
    en_hambruna = bool(getattr(mundo, "_en_hambruna", False))
    en_guerra = any(
        any(t == "guerra" for t in f.tratados.values())
        for f in (getattr(mundo, "facciones", {}) or {}).values()
    )

    suma_iq = 0.0
    for a in vivos:
        iq = float(getattr(a, "intelecto", 48.0))
        delta = 0.0

        # Progreso si estudia o está cerca de centros de saber
        if a.accion in ("estudiar", "investigar", "construir"):
            delta += 0.35
        if centros and any(math.hypot(a.x - cx, a.y - cy) <= 5.5 for cx, cy in centros):
            delta += 0.42
        if caos < 0.45 and float(getattr(mundo, "estabilidad", 70.0)) >= 68.0:
            delta += 0.16

        # Regresión real en épocas de caos, guerra o escasez
        if caos > 0.72:
            delta -= (caos - 0.65) * 1.35
        if en_guerra:
            delta -= 0.18
        if en_hambruna or a.energia < 30.0:
            delta -= 0.25
        if a.felicidad < 32.0:
            delta -= 0.15

        # Ruido evolutivo suave (nadie es plano)
        delta += mundo.rng.uniform(-0.22, 0.22)
        iq = max(8.0, min(99.0, round(iq + delta, 1)))
        a.intelecto = iq
        a.nivel_cognitivo = clasificar_intelecto(iq, a.excentricidad)
        suma_iq += iq

    iq_medio = round(suma_iq / len(vivos), 1)
    mundo.intelecto_medio = iq_medio
    mundo.perfil_cognitivo = perfil_civilizacion(iq_medio, caos)

    # Evento cognitivo emergente ocasional acorde a la inteligencia real de la población
    if mundo.tick % 54 == 0 and mundo.rng.random() < 0.42:
        brillantes = [a for a in vivos if a.intelecto >= 76.0]
        ingenuos = [a for a in vivos if a.intelecto <= 34.0]
        if brillantes and (not ingenuos or mundo.rng.random() < 0.58):
            genio = mundo.rng.choice(brillantes)
            desc, rec, val = mundo.rng.choice(_INVENTOS_GENIALES)
            mundo.recursos[rec] = round(mundo.recursos.get(rec, 0.0) + val, 1)
            mundo.saber_civilizacion = round(getattr(mundo, "saber_civilizacion", 0.0) + 18.0, 1)
            genio.conocimiento = round(genio.conocimiento + 10.0, 1)
            genio.recordar(f"Creó un avance notable en {genio.ciudad or 'la comarca'}: {desc}.")
            mundo.registrar(
                "ingenio",
                f"🧠 {genio.nombre} (IQ {int(genio.intelecto)}, {genio.nivel_cognitivo}) {desc} (+{val:.0f} {rec}, +18 saber).",
                importancia=66, dominio="ciencia", logica="logica",
                titular=f"Ingenio en {genio.ciudad or 'Ranuk'}: {genio.nombre}",
                x=float(genio.x), y=float(genio.y),
            )
        elif ingenuos:
            torpe = mundo.rng.choice(ingenuos)
            desc, rec, val = mundo.rng.choice(_METIDAS_DE_PATA)
            mundo.recursos[rec] = max(0.0, round(mundo.recursos.get(rec, 0.0) + val, 1))
            torpe.excentricidad = min(100.0, round(torpe.excentricidad + 4.0, 1))
            torpe.recordar(f"Protagonizó un episodio célebre: {desc}.")
            mundo.registrar(
                "torpeza",
                f"🤪 {torpe.nombre} (IQ {int(torpe.intelecto)}, {torpe.nivel_cognitivo}) {desc} ({val:+.0f} {rec}).",
                importancia=62, dominio="absurdo", logica="absurda",
                titular=f"Superstición en {torpe.ciudad or 'Ranuk'}: {torpe.nombre}",
                x=float(torpe.x), y=float(torpe.y),
            )
