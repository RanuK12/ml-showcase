"""Mitos y leyendas vivas + Efecto Mariposa (interconexión total entre sistemas) — Mundo Ranuk v7.0."""
from __future__ import annotations

from typing import Any

from .ecology import iniciar_transformacion_mapa, obtener_estacion_info
from .underground import abrir_acceso_subsuelo

PLANTILLAS_MITOS: list[dict[str, Any]] = [
    {"categoria": "marino",     "titulo": "El Canto del Leviatán",       "efecto": "tabu_pesquero",      "desc": "Los pescadores evitan las fosas profundas por respeto al coloso."},
    {"categoria": "subsuelo",   "titulo": "Los Forjadores Bajo la Roca", "efecto": "fiebre_minera",      "desc": "Creen que antiguos gigantes dejaron vetas de cristal para los valientes."},
    {"categoria": "estacion",   "titulo": "El Voto de la Bruma",         "efecto": "mutacion_mistica",   "desc": "Cada estación rara se celebra como un portal de transformación."},
    {"categoria": "guerra",     "titulo": "La Juramenta del Fénix",      "efecto": "fervor_reconstructor", "desc": "Cada ciudad caída debe renacer más fuerte que antes."},
    {"categoria": "comercio",   "titulo": "La Balanza Dorada",           "efecto": "peregrinacion_comercial", "desc": "Caravanas y flotas traen buena fortuna a los puertos abiertos."},
    {"categoria": "absurdo",    "titulo": "La Sombra que Mira al Revés", "efecto": "casas_torcidas",     "desc": "Construir ligeramente inclinado ahuyenta a los malos presagios."},
]


def asegurar_mitos(mundo: Any) -> list[dict[str, Any]]:
    mitos = getattr(mundo, "mitos", None)
    if not isinstance(mitos, list):
        mundo.mitos = []
        mitos = mundo.mitos
    return mitos


def registrar_mito(mundo: Any, plantilla: dict[str, Any], ciudad: str = "") -> dict[str, Any]:
    mitos = asegurar_mitos(mundo)
    for m in mitos:
        if m["titulo"] == plantilla["titulo"]:
            m["creyentes"] = min(100, int(m.get("creyentes", 10)) + 12)
            return m
    mito = {
        "id": f"mito_{mundo.tick}_{len(mitos)}",
        "titulo": plantilla["titulo"],
        "categoria": plantilla["categoria"],
        "efecto": plantilla["efecto"],
        "desc": plantilla["desc"],
        "ciudad": ciudad or "todo el continente",
        "nacido_anio": int(mundo.anio),
        "creyentes": mundo.rng.randint(15, 40),
    }
    mitos.append(mito)
    if len(mitos) > 12:
        mundo.mitos = mitos[-12:]
    mundo.registrar(
        "mito",
        f"📜 Nace el mito «{mito['titulo']}» en {mito['ciudad']}: {mito['desc']}",
        importancia=65, dominio="mito", logica="absurda" if mito["categoria"] == "absurdo" else "extranha",
        titular=f"Nuevo mito: {mito['titulo']}",
    )
    return mito


def pulso_efectos_cruzados(mundo: Any) -> None:
    """Efecto mariposa: conecta economía, pesca, bestias, subsuelo, estaciones, clanes, edificios y mitos."""
    if mundo.tick % 12 != 0:
        return
    mitos = asegurar_mitos(mundo)
    est_info = obtener_estacion_info(mundo)
    merc = getattr(mundo, "mercado", {}) or {}
    ciudades = [c for c in mundo.lugares if c.get("ciudad") and not c.get("caida")]
    c0 = mundo.rng.choice(ciudades) if ciudades else None

    # 1) Crisis pesquera → nace mito marino y alianza comercial
    if merc.get("crisis_pesquera") and mundo.rng.random() < 0.35:
        registrar_mito(mundo, PLANTILLAS_MITOS[0], c0["nombre"] if c0 else "")
        for ag in mundo.vivos[:12]:
            ag.fe = min(100.0, ag.fe + 1.5)

    # 2) Estación anómala → mito estacional o absurdo + pátinas/mutación
    if est_info.get("es_anomala") and mundo.rng.random() < 0.25:
        pl = PLANTILLAS_MITOS[5] if est_info["id"] == "espejo_invertido" else PLANTILLAS_MITOS[2]
        registrar_mito(mundo, pl, c0["nombre"] if c0 else "")

    # 3) Reconstrucción activa → mito reconstructor + impulso cultural
    zonas = getattr(mundo, "zonas_reconstruccion", []) or []
    if any(z.get("estado") == "reconstruyendo" for z in zonas) and mundo.rng.random() < 0.22:
        registrar_mito(mundo, PLANTILLAS_MITOS[3], c0["nombre"] if c0 else "")
        mundo.cultura = min(100.0, mundo.cultura + 1.2)

    # 4) Fiebre de cristal subterráneo → salto tecnológico o nuevo acceso
    if float(mundo.recursos.get("cristal", 0.0)) >= 12.0 and mundo.rng.random() < 0.20:
        registrar_mito(mundo, PLANTILLAS_MITOS[1], c0["nombre"] if c0 else "")
        if c0:
            c0["tecnologia"] = round(min(100.0, float(c0.get("tecnologia", 30.0)) + 2.5), 1)

    # 5) Comercio alto → mito de balanza dorada y crecimiento de ciudad
    if float(merc.get("volumen_total", 0.0)) >= 120.0 and mundo.rng.random() < 0.14:
        registrar_mito(mundo, PLANTILLAS_MITOS[4], c0["nombre"] if c0 else "")

    # 6) Evento mariposa totalmente aleatorio (lógico o surrealista) que cruza sistemas
    if mundo.rng.random() < 0.075:
        roll = mundo.rng.random()
        if roll < 0.25 and c0:
            iniciar_transformacion_mapa(mundo, mundo.rng.choice(["avance_bosque", "reverdecimiento", "desertificacion"]), c0["x"], c0["y"], radio_max=6, causa="efecto mariposa")
        elif roll < 0.50 and c0:
            abrir_acceso_subsuelo(mundo, int(c0["x"]), int(c0["y"]), tipo="grieta", causa="resonancia fortuita")
        elif roll < 0.75 and mundo.edificios:
            e = mundo.rng.choice(mundo.edificios)
            if e.tipo != "ruina":
                e.patina = mundo.rng.choice(["cristalino", "dorado", "encantado", "torcido", "musgoso"])
                mundo.registrar(
                    "mariposa",
                    f"✨ Un fenómeno fortuito tiñe de pátina «{e.patina}» un(a) {e.tipo} en {e.ciudad or 'la comarca'}.",
                    importancia=48, dominio="absurdo", logica="absurda",
                    x=float(e.x), y=float(e.y),
                )
        else:
            mundo.caos = max(0.15, min(1.0, round(float(getattr(mundo, "caos", 0.48)) + mundo.rng.uniform(-0.04, 0.05), 3)))

    # 7) Aplicar efectos pasivos reales de los mitos vivos
    efectos = {m["efecto"] for m in mitos}
    if "fiebre_minera" in efectos:
        mundo.recursos["mineral"] = round(mundo.recursos.get("mineral", 0.0) + 0.4, 1)
    if "fervor_reconstructor" in efectos:
        for e in mundo.edificios[:20]:
            if e.tipo != "ruina" and e.integridad < 80:
                e.integridad = round(min(100.0, e.integridad + 0.4), 1)
    if "peregrinacion_comercial" in efectos:
        mundo.recursos["oro"] = round(mundo.recursos.get("oro", 0.0) + 0.3, 1)
