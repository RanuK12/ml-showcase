"""Catálogo semilla y matriz combinatoria (>500.000 eventos distinguibles) para Mundo Ranuk v4.

Cubre 12 dominios que mezclan lógica sistémica, historia emergente, anomalías
lógicas, sucesos absurdos/surrealistas y eventos cósmicos.
"""
from __future__ import annotations

from typing import Any

from ..models import EventBlueprint

DOMINIOS: dict[str, dict[str, Any]] = {
    "geologia":  {"nombre": "Geología",   "color": "#e07a38", "icono": "volcano",   "vector": "onda"},
    "clima":     {"nombre": "Clima",      "color": "#5ab2e6", "icono": "storm",     "vector": "onda"},
    "sociedad":  {"nombre": "Sociedad",   "color": "#54c99e", "icono": "people",    "vector": "estela"},
    "politica":  {"nombre": "Política",   "color": "#e05c68", "icono": "crown",     "vector": "rayo"},
    "economia":  {"nombre": "Economía",   "color": "#e8b856", "icono": "coin",      "vector": "arco"},
    "ecologia":  {"nombre": "Ecología",   "color": "#6bd16b", "icono": "leaf",      "vector": "estela"},
    "cultura":   {"nombre": "Cultura",    "color": "#e58fd1", "icono": "harp",      "vector": "onda"},
    "ciencia":   {"nombre": "Ciencia",    "color": "#64c8f0", "icono": "compass",   "vector": "arco"},
    "reliquia":  {"nombre": "Reliquia",   "color": "#f5d372", "icono": "relic",     "vector": "espiral"},
    "paradoja":  {"nombre": "Paradoja",   "color": "#9b7dff", "icono": "rift",      "vector": "grieta"},
    "absurdo":   {"nombre": "Absurdo",    "color": "#ff7eb6", "icono": "jester",    "vector": "espiral"},
    "cosmos":    {"nombre": "Cosmos",     "color": "#7b9eff", "icono": "star",      "vector": "grieta"},
}


def blueprints_semilla() -> list[EventBlueprint]:
    """60 arquetipos semilla ricos y variados que arrancan el ecosistema evolutivo."""
    crudos: list[dict[str, Any]] = [
        # --- GEOLOGÍA ---
        {
            "id": "geo_veta_cristal", "nombre": "Veta de Cristal Cantante",
            "dominio": "geologia", "logica": "logica", "importancia": 68, "peso": 1.2,
            "plantillas": [
                "Bajo las colinas de {ciudad} aflora una veta de cristal que vibra al anochecer; los mineros extraen fragmentos puros.",
                "{agente} golpea una roca cerca de {ciudad} y descubre una caverna tapizada de cristal luminoso.",
            ],
            "titulares": ["Hallan veta de cristal cantante junto a {ciudad}", "Fiebre cristalina despierta en {ciudad}"],
            "efectos": [{"sobre": "cristal", "signo": 1, "fuerza": 3}, {"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}],
            "cadena_posible": ["eco_fiebre_comercial", "par_ecos_adelantados"], "puede_iniciar_arco": True,
        },
        {
            "id": "geo_geiser_termal", "nombre": "Despertar de Géiseres Termales",
            "dominio": "geologia", "logica": "logica", "importancia": 62, "peso": 1.1,
            "plantillas": [
                "Columnas de vapor tibio brotan en la periferia de {ciudad}; las aguas minerales curan viejas dolencias.",
            ],
            "titulares": ["Brotan géiseres curativos en las afueras de {ciudad}"],
            "efectos": [{"sobre": "salud", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "energia", "signo": 1, "fuerza": 1}],
            "cadena_posible": ["cul_peregrinacion_inesperada"],
        },
        {
            "id": "geo_isla_emergente", "nombre": "Emergencia de Islote Volcánico",
            "dominio": "geologia", "logica": "extranha", "importancia": 82, "peso": 0.6,
            "plantillas": [
                "Entre columnas de humo negro emerge tierra nueva frente a las costas de {ciudad}; los pescadores juran oír campanas bajo la espuma.",
            ],
            "titulares": ["Emerge una isla nueva frente a {ciudad}"],
            "efectos": [{"sobre": "terreno_isla", "signo": 1, "fuerza": 2}, {"sobre": "fe", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "geo_socavon_antiguo", "nombre": "Socavón de Cámaras Olvidadas",
            "dominio": "geologia", "logica": "extranha", "importancia": 74, "peso": 0.9,
            "plantillas": [
                "El suelo cede en la plaza de {ciudad} dejando al descubierto bóvedas labradas por manos que no figuran en ninguna crónica.",
            ],
            "titulares": ["Un socavón revela cámaras prehistóricas bajo {ciudad}"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 3}, {"sobre": "piedra", "signo": 1, "fuerza": 2}, {"sobre": "reliquia", "signo": 1, "fuerza": 1}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "geo_lluvia_obsidiana", "nombre": "Granizo de Obsidiana Tibia",
            "dominio": "geologia", "logica": "extranha", "importancia": 76, "peso": 0.7,
            "plantillas": [
                "Un resoplido volcánico siembra astillas de obsidiana pulida sobre {ciudad}; los herreros de {faccion} las recogen como oro negro.",
            ],
            "titulares": ["Llueve obsidiana volcánica sobre {ciudad}"],
            "efectos": [{"sobre": "metal", "signo": 1, "fuerza": 2}, {"sobre": "salud", "signo": -1, "fuerza": 1}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
        },

        # --- CLIMA ---
        {
            "id": "cli_aurora_baja", "nombre": "Aurora al Ras de los Techos",
            "dominio": "clima", "logica": "cosmica", "importancia": 79, "peso": 0.85,
            "plantillas": [
                "Cortinas verdes y violetas descienden hasta rozar los tejados de {ciudad}; nadie duerme y los eruditos escriben sin parar.",
            ],
            "titulares": ["Una aurora desciende sobre los techos de {ciudad}"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "fe", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}],
            "cadena_posible": ["cie_salto_optico", "cul_fiebre_poetica"],
        },
        {
            "id": "cli_niebla_ambar", "nombre": "Niebla Ámbar de los Recuerdos",
            "dominio": "clima", "logica": "extranha", "importancia": 70, "peso": 0.9,
            "plantillas": [
                "Una bruma dorada envuelve {ciudad} durante tres jornadas; quienes la respiran recuerdan con nitidez conversaciones de hace diez años.",
            ],
            "titulares": ["Una niebla ámbar envuelve {ciudad} y aviva la memoria"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "estabilidad", "signo": 1, "fuerza": 1}, {"sobre": "clima_niebla", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "cli_monzon_fertil", "nombre": "Monzón de Brotes Rápidos",
            "dominio": "clima", "logica": "logica", "importancia": 60, "peso": 1.3,
            "plantillas": [
                "Lluvias cálidas empapan las llanuras de {ciudad}; en una semana los campos duplican su altura y los graneros rebalsan.",
            ],
            "titulares": ["Monzón cálido multiplica las cosechas de {ciudad}"],
            "efectos": [{"sobre": "comida", "signo": 1, "fuerza": 3}, {"sobre": "madera", "signo": 1, "fuerza": 2}, {"sobre": "fecundidad", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "cli_helada_repentina", "nombre": "Helada Blanca de Verano",
            "dominio": "clima", "logica": "extranha", "importancia": 75, "peso": 0.85,
            "plantillas": [
                "En pleno sol estival la temperatura se desploma sobre {ciudad}; las fuentes se cristalizan y los granjeros encienden hogueras en los surcos.",
            ],
            "titulares": ["Helada insólita congela los campos de {ciudad}"],
            "efectos": [{"sobre": "comida", "signo": -1, "fuerza": 2}, {"sobre": "energia", "signo": -1, "fuerza": 2}, {"sobre": "clima_helada", "signo": 1, "fuerza": 1}],
            "cadena_posible": ["eco_especulacion_grano", "soc_solidaridad_invierno"],
        },
        {
            "id": "cli_viento_cantor", "nombre": "Viento de las Mil Flautas",
            "dominio": "clima", "logica": "extranha", "importancia": 63, "peso": 1.0,
            "plantillas": [
                "Ráfagas constantes atraviesan las arcadas de {ciudad} afinando un acorde melancólico que calma disputas y despierta vocaciones musicales.",
            ],
            "titulares": ["Un viento musical serena las calles de {ciudad}"],
            "efectos": [{"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "cultura", "signo": 1, "fuerza": 2}],
        },

        # --- SOCIEDAD ---
        {
            "id": "soc_escandalo_amoroso", "nombre": "Escándalo de Dos Linajes",
            "dominio": "sociedad", "logica": "logica", "importancia": 58, "peso": 1.3,
            "plantillas": [
                "El romance secreto de {agente} con un miembro de {otra_faccion} estalla en el mercado de {ciudad}; media aldea toma partido.",
            ],
            "titulares": ["Romance prohibido de {agente} sacude a {ciudad}"],
            "efectos": [{"sobre": "felicidad", "signo": 1, "fuerza": 1}, {"sobre": "diplomacia", "signo": 1, "fuerza": 1}, {"sobre": "caos", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "soc_huelga_artesanos", "nombre": "Paro de los Talleres",
            "dominio": "sociedad", "logica": "logica", "importancia": 67, "peso": 1.1,
            "plantillas": [
                "Los constructores y artesanos de {ciudad} bajan sus martillos exigiendo raciones dobles y voz en el consejo de {faccion}.",
            ],
            "titulares": ["Huelga de artesanos paraliza las obras en {ciudad}"],
            "efectos": [{"sobre": "estabilidad", "signo": -1, "fuerza": 2}, {"sobre": "oro", "signo": -1, "fuerza": 1}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "soc_insomnio_colectivo", "nombre": "Semana del Insomnio Lúcido",
            "dominio": "sociedad", "logica": "extranha", "importancia": 71, "peso": 0.9,
            "plantillas": [
                "Nadie logra pegar un ojo en {ciudad} durante siete noches; en lugar de desesperar, montan mercados nocturnos, inventan juegos y terminan tres obras.",
            ],
            "titulares": ["Insomnio colectivo dispara la creatividad nocturna en {ciudad}"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "energia", "signo": -1, "fuerza": 2}],
        },
        {
            "id": "soc_nino_prodigio", "nombre": "Despertar de un Prodigio",
            "dominio": "sociedad", "logica": "logica", "importancia": 77, "peso": 0.85,
            "plantillas": [
                "{agente}, aún joven en {ciudad}, resuelve en la arena con una rama problemas de arquitectura que desconcertaban a los maestros de {faccion}.",
            ],
            "titulares": ["Un prodigio sorprende a los sabios de {ciudad}"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 3}, {"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "soc_mania_danza", "nombre": "Coreomanía de la Plaza",
            "dominio": "sociedad", "logica": "extranha", "importancia": 69, "peso": 0.85,
            "plantillas": [
                "Una danza contagiosa atrapa a decenas de vecinos de {ciudad}; bailan entre risas y agotamiento hasta que el consejo declara feriado oficial.",
            ],
            "titulares": ["Epidemia de baile toma la plaza central de {ciudad}"],
            "efectos": [{"sobre": "felicidad", "signo": 1, "fuerza": 3}, {"sobre": "energia", "signo": -1, "fuerza": 2}, {"sobre": "cultura", "signo": 1, "fuerza": 2}],
        },
        {
            "id": "soc_solidaridad_invierno", "nombre": "Pacto de las Ollas Abiertas",
            "dominio": "sociedad", "logica": "logica", "importancia": 61, "peso": 1.1,
            "plantillas": [
                "Ante los días duros, los barrios de {ciudad} instalan fogones comunitarios y comparten despensas sin preguntar facción.",
            ],
            "titulares": ["Fogones comunitarios unen a los barrios de {ciudad}"],
            "efectos": [{"sobre": "estabilidad", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "salud", "signo": 1, "fuerza": 1}],
        },

        # --- POLÍTICA Y DIPLOMACIA ---
        {
            "id": "pol_tratado_dorado", "nombre": "Pacto de los Dos Estandartes",
            "dominio": "politica", "logica": "logica", "importancia": 80, "peso": 0.95,
            "plantillas": [
                "{faccion} y {otra_faccion} firman en {ciudad} una alianza solemne; sus caravanas compartirán escolta y mapas secretos.",
            ],
            "titulares": ["Alianza histórica entre {faccion} y {otra_faccion}"],
            "efectos": [{"sobre": "alianza", "signo": 1, "fuerza": 3}, {"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "estabilidad", "signo": 1, "fuerza": 2}],
        },
        {
            "id": "pol_conspiracion_palacio", "nombre": "Conspiración del Sello Roto",
            "dominio": "politica", "logica": "logica", "importancia": 83, "peso": 0.85,
            "plantillas": [
                "Cartas cifradas descubiertas en {ciudad} revelan un complot de {otra_faccion} para desplazar al liderazgo de {faccion}.",
            ],
            "titulares": ["Desbaratan conspiración política en {ciudad}"],
            "efectos": [{"sobre": "diplomacia", "signo": -1, "fuerza": 3}, {"sobre": "estabilidad", "signo": -1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
            "cadena_posible": ["pol_escaramuza_frontera"], "puede_iniciar_arco": True,
        },
        {
            "id": "pol_escaramuza_frontera", "nombre": "Choque de Banderas",
            "dominio": "politica", "logica": "logica", "importancia": 85, "peso": 0.75,
            "plantillas": [
                "Guardias de {faccion} y patrullas de {otra_faccion} chocan en el camino hacia {ciudad}; la disputa por tributos se tiñe de pólvora y acero.",
            ],
            "titulares": ["Estalla choque armado entre {faccion} y {otra_faccion}"],
            "efectos": [{"sobre": "guerra", "signo": 1, "fuerza": 2}, {"sobre": "estabilidad", "signo": -1, "fuerza": 2}, {"sobre": "metal", "signo": -1, "fuerza": 1}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "pol_carta_libertades", "nombre": "Carta de las Plazas Libres",
            "dominio": "politica", "logica": "logica", "importancia": 78, "peso": 0.85,
            "plantillas": [
                "Tras días de debate apasionado, {ciudad} talla en piedra una carta de derechos ciudadanos que limita los abusos de cualquier caudillo.",
            ],
            "titulares": ["{ciudad} promulga su Carta de Plazas Libres"],
            "efectos": [{"sobre": "estabilidad", "signo": 1, "fuerza": 3}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "pol_exilio_creativo", "nombre": "Colonia de los Disidentes",
            "dominio": "politica", "logica": "logica", "importancia": 81, "peso": 0.65,
            "plantillas": [
                "Un grupo encabezado por {agente} rompe con {faccion}, toma carretas cargadas de planos y funda una facción nueva bajo sus propias reglas.",
            ],
            "titulares": ["Disidentes de {faccion} fundan nueva orden política"],
            "efectos": [{"sobre": "nueva_faccion", "signo": 1, "fuerza": 1}, {"sobre": "caos", "signo": 1, "fuerza": 1}, {"sobre": "cultura", "signo": 1, "fuerza": 2}],
        },

        # --- ECONOMÍA ---
        {
            "id": "eco_fiebre_comercial", "nombre": "Feria de las Mil Caravanas",
            "dominio": "economia", "logica": "logica", "importancia": 72, "peso": 1.2,
            "plantillas": [
                "Mercaderes de todos los rincones confluyen en {ciudad}; especias, planos, minerales y relatos cambian de manos hasta el alba.",
            ],
            "titulares": ["Gran feria comercial multiplica la riqueza de {ciudad}"],
            "efectos": [{"sobre": "oro", "signo": 1, "fuerza": 3}, {"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}],
        },
        {
            "id": "eco_especulacion_grano", "nombre": "Burbuja del Grano Dorado",
            "dominio": "economia", "logica": "logica", "importancia": 68, "peso": 1.0,
            "plantillas": [
                "Un rumor sobre sequías futuras dispara los precios en el mercado de {ciudad}; unos pocos se enriquecen mientras las mesas protestan.",
            ],
            "titulares": ["Especulación del grano sacude el mercado de {ciudad}"],
            "efectos": [{"sobre": "oro", "signo": 1, "fuerza": 1}, {"sobre": "felicidad", "signo": -1, "fuerza": 2}, {"sobre": "estabilidad", "signo": -1, "fuerza": 1}],
        },
        {
            "id": "eco_moneda_falsa", "nombre": "Red de Acuñadores Clandestinos",
            "dominio": "economia", "logica": "logica", "importancia": 66, "peso": 0.95,
            "plantillas": [
                "Aparecen en {ciudad} monedas de cobre bañado con una efigie irónica de {faccion}; el tesoro audita cada balanza del puerto.",
            ],
            "titulares": ["Descubren taller clandestino de monedas falsas en {ciudad}"],
            "efectos": [{"sobre": "oro", "signo": -1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "eco_naufragio_tesoro", "nombre": "Rescate de la Nao Sumergida",
            "dominio": "economia", "logica": "logica", "importancia": 76, "peso": 0.85,
            "plantillas": [
                "Buzos de {ciudad} reflotan cofres sellados con lingotes, instrumentos náuticos y cartas de una costa que no aparece en ningún mapa.",
            ],
            "titulares": ["Reflotan tesoro y mapas desconocidos cerca de {ciudad}"],
            "efectos": [{"sobre": "oro", "signo": 1, "fuerza": 3}, {"sobre": "metal", "signo": 1, "fuerza": 2}, {"sobre": "reliquia", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "eco_boom_madera", "nombre": "Aserradero Maestro",
            "dominio": "economia", "logica": "logica", "importancia": 56, "peso": 1.2,
            "plantillas": [
                "Los carpinteros de {ciudad} perfeccionan ensambles sin clavos; la producción de madera y piedra trabajada se dispara.",
            ],
            "titulares": ["Innovación carpintera impulsa la construcción en {ciudad}"],
            "efectos": [{"sobre": "madera", "signo": 1, "fuerza": 3}, {"sobre": "piedra", "signo": 1, "fuerza": 2}],
        },

        # --- ECOLOGÍA ---
        {
            "id": "ecol_floracion_luminosa", "nombre": "Floración Bioluminiscente",
            "dominio": "ecologia", "logica": "extranha", "importancia": 73, "peso": 1.0,
            "plantillas": [
                "Los bosques junto a {ciudad} despiertan cubiertos de esporas azuladas que alumbran los caminos de noche y atraen fauna mansa.",
            ],
            "titulares": ["Bosques bioluminiscentes iluminan las noches de {ciudad}"],
            "efectos": [{"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "cristal", "signo": 1, "fuerza": 1}, {"sobre": "criatura", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "ecol_migracion_gigante", "nombre": "Gran Migración de las Bestias",
            "dominio": "ecologia", "logica": "logica", "importancia": 74, "peso": 0.95,
            "plantillas": [
                "Una manada monumental atraviesa las praderas de {ciudad} dejando la tierra abonada y llenando de asombro a los vigías.",
            ],
            "titulares": ["Manada colosal cruza las praderas frente a {ciudad}"],
            "efectos": [{"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "criatura", "signo": 1, "fuerza": 1}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "ecol_plaga_langostas", "nombre": "Nube de Langostas Ámbar",
            "dominio": "ecologia", "logica": "logica", "importancia": 75, "peso": 0.85,
            "plantillas": [
                "Un enjambre dorado devora los sembradíos del oeste de {ciudad}; los cocineros improvisan asados de langosta para salvar el mes.",
            ],
            "titulares": ["Plaga de langostas azota los campos de {ciudad}"],
            "efectos": [{"sobre": "comida", "signo": -1, "fuerza": 3}, {"sobre": "felicidad", "signo": -1, "fuerza": 1}],
            "cadena_posible": ["eco_especulacion_grano"],
        },
        {
            "id": "ecol_bosque_subito", "nombre": "Brote Nocturno de Hongos Gigantes",
            "dominio": "ecologia", "logica": "extranha", "importancia": 72, "peso": 0.85,
            "plantillas": [
                "De la noche a la mañana brotan setas del tamaño de carretas alrededor de {ciudad}; resultan comestibles, esponjosas y extrañamente nutritivas.",
            ],
            "titulares": ["Setas gigantes brotan en una noche junto a {ciudad}"],
            "efectos": [{"sobre": "comida", "signo": 1, "fuerza": 3}, {"sobre": "madera", "signo": 1, "fuerza": 1}, {"sobre": "caos", "signo": 1, "fuerza": 1}],
        },

        # --- CULTURA Y RELIGIÓN ---
        {
            "id": "cul_peregrinacion_inesperada", "nombre": "Peregrinación de los Faroles",
            "dominio": "cultura", "logica": "logica", "importancia": 70, "peso": 1.1,
            "plantillas": [
                "Cientos de linternas cruzan los caminos hacia {ciudad} en honor a Ranukita; los cantos se escuchan desde el mar.",
            ],
            "titulares": ["Procesión de faroles converge sobre {ciudad}"],
            "efectos": [{"sobre": "fe", "signo": 1, "fuerza": 3}, {"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}],
        },
        {
            "id": "cul_herejia_amable", "nombre": "Herejía de la Risa Sagrada",
            "dominio": "cultura", "logica": "extranha", "importancia": 76, "peso": 0.9,
            "plantillas": [
                "{agente} predica en {ciudad} que a Emilio le divierte más una broma inteligente que un sermón solemne; los templos se dividen en debates feroces.",
            ],
            "titulares": ["Nueva corriente predica que el humor es el verdadero culto"],
            "efectos": [{"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "fe", "signo": -1, "fuerza": 1}, {"sobre": "cultura", "signo": 1, "fuerza": 3}, {"sobre": "caos", "signo": 1, "fuerza": 1}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "cul_carnaval_mascaras", "nombre": "Carnaval de las Identidades Prestadas",
            "dominio": "cultura", "logica": "logica", "importancia": 66, "peso": 1.1,
            "plantillas": [
                "Durante tres días en {ciudad} guardias, eruditos y granjeros intercambian máscaras y oficios; nacen amistades improbables.",
            ],
            "titulares": ["Carnaval de máscaras invierte los roles en {ciudad}"],
            "efectos": [{"sobre": "felicidad", "signo": 1, "fuerza": 3}, {"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "estabilidad", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "cul_fiebre_poetica", "nombre": "Renacimiento de los Murales",
            "dominio": "cultura", "logica": "logica", "importancia": 68, "peso": 1.0,
            "plantillas": [
                "Artistas anónimos cubren los muros de {ciudad} con frescos vectoriales geométricos que narran las eras pasadas.",
            ],
            "titulares": ["Ola de murales geométricos transforma las fachadas de {ciudad}"],
            "efectos": [{"sobre": "cultura", "signo": 1, "fuerza": 3}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}],
        },

        # --- CIENCIA ---
        {
            "id": "cie_salto_optico", "nombre": "Invención de la Lente Astral",
            "dominio": "ciencia", "logica": "logica", "importancia": 82, "peso": 0.9,
            "plantillas": [
                "{agente} pule cristal volcánico en {ciudad} y logra observar por primera vez las grietas de la luna; el saber da un salto colosal.",
            ],
            "titulares": ["{agente} fabrica la primera lente astral en {ciudad}"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 3}, {"sobre": "cristal", "signo": -1, "fuerza": 1}, {"sobre": "cultura", "signo": 1, "fuerza": 2}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "cie_reloj_hidraulico", "nombre": "Reloj Hidráulico de Precisión",
            "dominio": "ciencia", "logica": "logica", "importancia": 74, "peso": 1.0,
            "plantillas": [
                "Un engranaje movido por agua marca las horas exactas en la plaza de {ciudad}; las caravanas sincronizan salidas y crece el rendimiento.",
            ],
            "titulares": ["Inauguran reloj hidráulico maestro en {ciudad}"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "estabilidad", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "cie_alquimia_accidental", "nombre": "Explosión Fértil en el Laboratorio",
            "dominio": "ciencia", "logica": "extranha", "importancia": 71, "peso": 0.95,
            "plantillas": [
                "Un experimento fallido de {agente} vuela el tejado de un taller en {ciudad}, pero las cenizas resultan ser el mejor abono jamás visto.",
            ],
            "titulares": ["Accidente alquímico inventa superabono por error en {ciudad}"],
            "efectos": [{"sobre": "comida", "signo": 1, "fuerza": 3}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "cie_musica_curativa", "nombre": "Acústica de los Resonadores",
            "dominio": "ciencia", "logica": "extranha", "importancia": 73, "peso": 0.9,
            "plantillas": [
                "Eruditos de {faccion} descubren frecuencias de bronce que aceleran la cicatrización y calman a las criaturas salvajes.",
            ],
            "titulares": ["Descubren frecuencias acústicas curativas en {ciudad}"],
            "efectos": [{"sobre": "salud", "signo": 1, "fuerza": 3}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}],
        },

        # --- RELIQUIAS ---
        {
            "id": "rel_astrolabio_vivo", "nombre": "Hallazgo de Reliquia Resonante",
            "dominio": "reliquia", "logica": "cosmica", "importancia": 84, "peso": 0.75,
            "plantillas": [
                "En las raíces de un árbol milenario junto a {ciudad}, {agente} desentierra una reliquia intacta que zumba al señalar futuras tormentas.",
            ],
            "titulares": ["Desentierran una reliquia resonante cerca de {ciudad}"],
            "efectos": [{"sobre": "reliquia", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "fe", "signo": 1, "fuerza": 2}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "rel_robo_legendario", "nombre": "El Gran Robo de la Reliquia",
            "dominio": "reliquia", "logica": "logica", "importancia": 81, "peso": 0.7,
            "plantillas": [
                "Un ladrón elegante deja solo una pluma plateada en la vitrina de {ciudad}, desatando una persecución frenética entre facciones.",
            ],
            "titulares": ["Audaz robo de reliquia enciende las alarmas en {ciudad}"],
            "efectos": [{"sobre": "caos", "signo": 1, "fuerza": 2}, {"sobre": "diplomacia", "signo": -1, "fuerza": 2}],
            "puede_iniciar_arco": True,
        },

        # --- PARADOJAS LÓGICAS ---
        {
            "id": "par_ecos_adelantados", "nombre": "Ecos que Contestan Antes",
            "dominio": "paradoja", "logica": "extranha", "importancia": 80, "peso": 0.8,
            "plantillas": [
                "En la plaza de {ciudad} el eco responde tres segundos ANTES de que alguien hable; los mercaderes lo aprovechan para regatear con ventaja.",
            ],
            "titulares": ["Anomalía temporal: el eco se adelanta tres segundos en {ciudad}"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "par_rio_arriba", "nombre": "El Río que Fluye Cuesta Arriba",
            "dominio": "paradoja", "logica": "extranha", "importancia": 82, "peso": 0.75,
            "plantillas": [
                "Durante cuatro días las aguas junto a {ciudad} invierten su corriente hacia la montaña, devolviendo barcos y objetos perdidos hace décadas.",
            ],
            "titulares": ["Un río invierte su curso y remonta la montaña en {ciudad}"],
            "efectos": [{"sobre": "reliquia", "signo": 1, "fuerza": 1}, {"sobre": "fe", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
        },
        {
            "id": "par_martes_duplicado", "nombre": "El Día que Ocurrió Dos Veces",
            "dominio": "paradoja", "logica": "cosmica", "importancia": 84, "peso": 0.65,
            "plantillas": [
                "El barrio norte de {ciudad} amanece viviendo exactamente la misma jornada dos veces seguidas; los panaderos hornean el doble y nadie discute.",
            ],
            "titulares": ["Un barrio entero de {ciudad} repite el mismo día dos veces"],
            "efectos": [{"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 3}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "par_sombras_independientes", "nombre": "Emancipación Breve de las Sombras",
            "dominio": "paradoja", "logica": "extranha", "importancia": 78, "peso": 0.75,
            "plantillas": [
                "Durante una tarde entera las sombras de {ciudad} se niegan a imitar a sus dueños y se sientan a conversar en las paredes del templo.",
            ],
            "titulares": ["Las sombras de {ciudad} actúan por cuenta propia toda la tarde"],
            "efectos": [{"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "fe", "signo": 1, "fuerza": 1}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
        },
        {
            "id": "par_brujulas_panaderia", "nombre": "Norte Magnético en la Panadería",
            "dominio": "paradoja", "logica": "absurda", "importancia": 76, "peso": 0.85,
            "plantillas": [
                "Todas las brújulas del continente dejan de apuntar al norte y señalan sin excepción el horno de pan de {agente} en {ciudad}; sus ventas se multiplican por diez.",
            ],
            "titulares": ["Todas las brújulas del mundo apuntan a una panadería en {ciudad}"],
            "efectos": [{"sobre": "oro", "signo": 1, "fuerza": 3}, {"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}],
        },

        # --- ABSURDO Y SURREALISTA ("LÓGICAS O NO") ---
        {
            "id": "abs_cabra_alcaldesa", "nombre": "Elección de la Cabra Alcaldesa",
            "dominio": "absurdo", "logica": "absurda", "importancia": 86, "peso": 0.85,
            "plantillas": [
                "Por una laguna en los estatutos de {ciudad}, una cabra particularmente serena resulta electa alcaldesa honoraria; su política de no aprobar ningún impuesto innecesario dispara la prosperidad.",
            ],
            "titulares": ["Eligen a una cabra como alcaldesa de {ciudad} y mejora la economía"],
            "efectos": [{"sobre": "oro", "signo": 1, "fuerza": 3}, {"sobre": "felicidad", "signo": 1, "fuerza": 3}, {"sobre": "estabilidad", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "abs_sombreros_turquesa", "nombre": "Mutación Turquesa de Sombreros",
            "dominio": "absurdo", "logica": "absurda", "importancia": 72, "peso": 0.95,
            "plantillas": [
                "Sin explicación atmosférica ni alquímica, cada sombrero, yelmo y capucha de {ciudad} amanece teñido de un turquesa eléctrico impecable.",
            ],
            "titulares": ["Todos los sombreros de {ciudad} amanecen color turquesa"],
            "efectos": [{"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "abs_lluvia_llaves", "nombre": "Chubasco de Llaves de Latón",
            "dominio": "absurdo", "logica": "absurda", "importancia": 81, "peso": 0.8,
            "plantillas": [
                "Durante diez minutos llueven miles de llaves diminutas de latón sobre {ciudad}. Ninguna abre las puertas conocidas, pero todos sospechan que sus cerraduras aún no fueron construidas.",
            ],
            "titulares": ["Llueven miles de llaves de latón sin cerradura sobre {ciudad}"],
            "efectos": [{"sobre": "metal", "signo": 1, "fuerza": 3}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "abs_nube_obstinada", "nombre": "La Nube que Persigue a un Vecino",
            "dominio": "absurdo", "logica": "absurda", "importancia": 75, "peso": 0.9,
            "plantillas": [
                "Una única nube gris de dos metros decide seguir a {agente} a todas partes en {ciudad} con llovizna privada; los agricultores le pagan por pasear por sus huertas.",
            ],
            "titulares": ["Una nube solitaria adopta a {agente} y riega huertas a pedido"],
            "efectos": [{"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "abs_peces_trueque", "nombre": "Sindicato Fluvial de Peces",
            "dominio": "absurdo", "logica": "absurda", "importancia": 80, "peso": 0.8,
            "plantillas": [
                "Los peces del muelle de {ciudad} comienzan a dejar guijarros brillantes y monedas viejas en la orilla a cambio de migas de pan; el puerto formaliza la tarifa.",
            ],
            "titulares": ["Peces de {ciudad} inician trueque formal de monedas por migas"],
            "efectos": [{"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
        },
        {
            "id": "abs_tetera_monolitica", "nombre": "Aparición de la Gran Tetera de Porcelana",
            "dominio": "absurdo", "logica": "absurda", "importancia": 85, "peso": 0.7,
            "plantillas": [
                "Una tetera de porcelana de seis metros aparece intacta en una colina frente a {ciudad}, desprendiendo aroma a té de bergamota; dos órdenes teológicas discuten su significado.",
            ],
            "titulares": ["Aparece una tetera colosal en las colinas de {ciudad}"],
            "efectos": [{"sobre": "fe", "signo": 1, "fuerza": 2}, {"sobre": "cultura", "signo": 1, "fuerza": 3}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "abs_jueves_abolido", "nombre": "Demostración de que el Jueves No Existe",
            "dominio": "absurdo", "logica": "absurda", "importancia": 79, "peso": 0.85,
            "plantillas": [
                "{agente} publica en {ciudad} una prueba lógica impecable demostrando que el jueves es una ilusión colectiva; el consejo lo elimina del calendario y extrañamente sube la productividad.",
            ],
            "titulares": ["Abolen el jueves en {ciudad} y se dispara el rendimiento"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "energia", "signo": 1, "fuerza": 2}],
        },
        {
            "id": "abs_estatuas_rotantes", "nombre": "Giro Silencioso de las Estatuas",
            "dominio": "absurdo", "logica": "absurda", "importancia": 77, "peso": 0.85,
            "plantillas": [
                "Cada anochecer todas las estatuas y monumentos de {ciudad} rotan exactamente 15 grados hacia el horizonte marino cuando nadie mira.",
            ],
            "titulares": ["Las estatuas de {ciudad} giran solas 15 grados cada noche"],
            "efectos": [{"sobre": "fe", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
        },
        {
            "id": "abs_tribunal_cuervos", "nombre": "Juicio Solemne de los Cuervos",
            "dominio": "absurdo", "logica": "absurda", "importancia": 74, "peso": 0.85,
            "plantillas": [
                "Doscientos cuervos se sientan en semicírculo frente al granero de {ciudad}, graznan por turnos durante una hora y luego escoltan a un ladrón de grano hasta los guardias.",
            ],
            "titulares": ["Un tribunal de cuervos entrega a un ladrón en {ciudad}"],
            "efectos": [{"sobre": "estabilidad", "signo": 1, "fuerza": 2}, {"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "abs_perro_contador", "nombre": "El Perro Auditor del Puerto",
            "dominio": "absurdo", "logica": "absurda", "importancia": 78, "peso": 0.8,
            "plantillas": [
                "Un sabueso callejero de {ciudad} ladra exactamente cuando falta una caja en los manifiestos del puerto; el gremio lo nombra contador adjunto con pensión en huesos.",
            ],
            "titulares": ["Nombran auditor portuario a un sabueso infalible en {ciudad}"],
            "efectos": [{"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "estabilidad", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}],
        },

        # --- COSMOS ---
        {
            "id": "cos_cometa_esmeralda", "nombre": "Paso del Cometa Esmeralda",
            "dominio": "cosmos", "logica": "cosmica", "importancia": 88, "peso": 0.65,
            "plantillas": [
                "Una estela verde cruza el cielo entero durante diez noches; en {ciudad} nacen profetas, telescopios improvisados y tratados de paz imprevistos.",
            ],
            "titulares": ["El Cometa Esmeralda cruza los cielos del Mundo Ranuk"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 3}, {"sobre": "fe", "signo": 1, "fuerza": 3}, {"sobre": "cristal", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 2}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "cos_eclipse_dorado", "nombre": "Eclipse del Anillo Dorado",
            "dominio": "cosmos", "logica": "cosmica", "importancia": 86, "peso": 0.7,
            "plantillas": [
                "El mediodía se vuelve penumbra aureolada de oro sobre {ciudad}; las bestias callan y los cronistas graban la fecha como presagio de cambio de era.",
            ],
            "titulares": ["Un eclipse de anillo dorado detiene al mundo entero"],
            "efectos": [{"sobre": "fe", "signo": 1, "fuerza": 3}, {"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}],
        },
        {
            "id": "cos_meteorito_aleacion", "nombre": "Impacto de Meteorito Estelar",
            "dominio": "cosmos", "logica": "cosmica", "importancia": 89, "peso": 0.55,
            "plantillas": [
                "Un bólido cae a las afueras de {ciudad} abriendo un cráter tibio repleto de metal estelar irrompible y cristales desconocidos.",
            ],
            "titulares": ["Cae meteorito de metal estelar a las puertas de {ciudad}"],
            "efectos": [{"sobre": "metal", "signo": 1, "fuerza": 3}, {"sobre": "cristal", "signo": 1, "fuerza": 3}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "reliquia", "signo": 1, "fuerza": 1}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "cos_grieta_otra_linea", "nombre": "Susurro de una Línea Temporal Vecina",
            "dominio": "cosmos", "logica": "cosmica", "importancia": 87, "peso": 0.6,
            "plantillas": [
                "Una fisura violácea parpadea sobre el ágora de {ciudad} mostrando durante un minuto una versión alternativa de la misma ciudad con torres flotantes.",
            ],
            "titulares": ["Una fisura muestra una línea temporal paralela sobre {ciudad}"],
            "efectos": [{"sobre": "conocimiento", "signo": 1, "fuerza": 3}, {"sobre": "caos", "signo": 1, "fuerza": 3}, {"sobre": "cristal", "signo": 1, "fuerza": 2}],
            "puede_iniciar_arco": True,
        },
        {
            "id": "cos_lluvia_polvo_estelar", "nombre": "Lluvia de Polvo de Nebulosa",
            "dominio": "cosmos", "logica": "cosmica", "importancia": 82, "peso": 0.75,
            "plantillas": [
                "Un velo plateado cae suavemente del cielo nocturno sobre {ciudad}; las semillas germinan en horas y las heridas sanan el doble de rápido.",
            ],
            "titulares": ["Polvo estelar revitaliza cosechas y habitantes en {ciudad}"],
            "efectos": [{"sobre": "salud", "signo": 1, "fuerza": 3}, {"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "fecundidad", "signo": 1, "fuerza": 2}],
        },
    ]

    salida: list[EventBlueprint] = []
    for item in crudos:
        dom = DOMINIOS[item["dominio"]]
        salida.append(
            EventBlueprint(
                id=item["id"],
                nombre=item["nombre"],
                dominio=item["dominio"],
                logica=item["logica"],
                peso=item.get("peso", 1.0),
                importancia=item.get("importancia", 60),
                color=dom["color"],
                icono=dom["icono"],
                vector_tipo=dom["vector"],
                plantillas=item["plantillas"],
                titulares=item.get("titulares", [item["nombre"]]),
                efectos=item.get("efectos", []),
                cadena_posible=item.get("cadena_posible", []),
                puede_iniciar_arco=item.get("puede_iniciar_arco", False),
                generacion=0,
                origen="nucleo",
            )
        )
    return salida


# ==============================================================================
# MATRIZ COMBINATORIA PROCEDURAL (>500.000 eventos únicos gramaticalmente vivos)
# ==============================================================================

_CATALIZADORES = [
    ("Al alba", "logica"),
    ("Tras tres noches sin luna", "extranha"),
    ("En plena hora del mercado", "logica"),
    ("Justo cuando sonaban las campanas del mediodía", "logica"),
    ("Sin previo aviso ni explicación meteorológica", "absurda"),
    ("Mientras los eruditos debatían sobre el porvenir", "logica"),
    ("Durante una pausa súbita del viento", "extranha"),
    ("Bajo un cielo teñido de cobre", "cosmica"),
    ("Luego de un sueño compartido por varios vecinos", "extranha"),
    ("En mitad de una inspección rutinaria del consejo", "absurda"),
    ("Cuando la marea retrocedió más de lo debido", "logica"),
    ("Tras un estruendo suave bajo los adoquines", "logica"),
    ("Mientras cruzaba una bandada silenciosa", "extranha"),
    ("En el aniversario de la primera cosecha", "logica"),
    ("Justo después de que se detuviera el reloj central", "paradoja"),
    ("Bajo una lluvia fina que caía en diagonal", "logica"),
    ("Al alinearse dos estrellas sobre la torre mayor", "cosmica"),
    ("En el instante en que nadie miraba la plaza", "absurda"),
    ("Cuando una caravana llegó antes de haber partido", "paradoja"),
    ("Tras abrir un baúl olvidado durante décadas", "logica"),
    ("Mientras hervían las calderas de la taberna", "absurda"),
    ("En la calma sospechosa previa a la tormenta", "logica"),
    ("Al rozarse dos corrientes cálidas sobre el valle", "logica"),
    ("Cuando las sombras se estiraron hacia el sur", "extranha"),
    ("Después de una apuesta improvisada en el muelle", "absurda"),
    ("Durante un concilio extraordinario de {faccion}", "logica"),
    ("Al apagarse de golpe todas las antorchas de la muralla", "extranha"),
    ("Cuando un cometa menor rozó el horizonte", "cosmica"),
    ("En medio de un festival improvisado", "logica"),
    ("Al encontrarse una moneda con fecha futura", "paradoja"),
]

_FENOMENOS_POR_DOMINIO: dict[str, list[tuple[str, str, list[dict[str, Any]]]]] = {
    "geologia": [
        ("se abre una grieta tibia que exuda vapor mineral", "Grieta mineral", [{"sobre": "piedra", "signo": 1, "fuerza": 2}, {"sobre": "salud", "signo": 1, "fuerza": 1}]),
        ("un derrumbe controlado expone vetas de cobre brillante", "Veta expuesta", [{"sobre": "metal", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": 1, "fuerza": 1}]),
        ("las piedras de la cantera comienzan a resonar como campanas", "Cantera resonante", [{"sobre": "piedra", "signo": 1, "fuerza": 2}, {"sobre": "cultura", "signo": 1, "fuerza": 2}]),
        ("una fuente subterránea brota con agua cristalina en un lote baldío", "Manantial súbito", [{"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "salud", "signo": 1, "fuerza": 2}]),
        ("un temblor breve reacomoda los cimientos sin derrumbar techos", "Temblor amable", [{"sobre": "caos", "signo": 1, "fuerza": 1}, {"sobre": "estabilidad", "signo": -1, "fuerza": 1}]),
        ("cristales hexagonales afloran entre los muros húmedos", "Afloramiento cristalino", [{"sobre": "cristal", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}]),
        ("la arena costera se vuelve negra y magnética por varios días", "Playa magnética", [{"sobre": "metal", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}]),
        ("una colina cercana revela fósiles de criaturas descomunales", "Yacimiento fósil", [{"sobre": "conocimiento", "signo": 1, "fuerza": 3}, {"sobre": "cultura", "signo": 1, "fuerza": 1}]),
    ],
    "clima": [
        ("cae una lluvia tibia con olor a tierra recién horneada", "Lluvia aromática", [{"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "comida", "signo": 1, "fuerza": 2}]),
        ("dos arcoíris invertidos permanecen inmóviles sobre el puerto", "Arcoíris invertido", [{"sobre": "fe", "signo": 1, "fuerza": 2}, {"sobre": "cultura", "signo": 1, "fuerza": 2}]),
        ("una brisa helada obliga a encender braseros en todas las esquinas", "Ráfaga polar", [{"sobre": "energia", "signo": -1, "fuerza": 1}, {"sobre": "madera", "signo": -1, "fuerza": 1}]),
        ("nubes con forma exacta de navíos desfilan lentamente hacia el este", "Flota de nubes", [{"sobre": "felicidad", "signo": 1, "fuerza": 1}, {"sobre": "fe", "signo": 1, "fuerza": 2}]),
        ("relámpagos silenciosos iluminan el cielo sin tronar jamás", "Tormenta muda", [{"sobre": "caos", "signo": 1, "fuerza": 1}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}]),
        ("el rocío matinal brilla como plata líquida sobre los cultivos", "Rocío plateado", [{"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "salud", "signo": 1, "fuerza": 1}]),
        ("una calima dorada suaviza la luz y vuelve las tardes interminables", "Calima dorada", [{"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "energia", "signo": 1, "fuerza": 1}]),
        ("un remolino inofensivo levanta cientos de hojas en espiral perfecta", "Espiral de hojas", [{"sobre": "cultura", "signo": 1, "fuerza": 1}, {"sobre": "caos", "signo": 1, "fuerza": 1}]),
    ],
    "sociedad": [
        ("estalla un debate público que reúne a tres generaciones en la plaza", "Ágora encendida", [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "cultura", "signo": 1, "fuerza": 2}]),
        ("un banquete espontáneo reconcilia a dos familias enfrentadas", "Mesa de tregua", [{"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "estabilidad", "signo": 1, "fuerza": 2}]),
        ("se corre el rumor de un pasadizo secreto bajo el taller viejo", "Rumor del pasadizo", [{"sobre": "caos", "signo": 1, "fuerza": 1}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}]),
        ("los jóvenes inventan un juego de estrategia con semillas y piedras", "Juego estratégico", [{"sobre": "conocimiento", "signo": 1, "fuerza": 1}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
        ("surge una hermandad nocturna dedicada a reparar techos sin cobrar", "Brigada anónima", [{"sobre": "estabilidad", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
        ("una competencia de cocina vacía los graneros pero llena de risas las calles", "Torneo culinario", [{"sobre": "felicidad", "signo": 1, "fuerza": 3}, {"sobre": "comida", "signo": -1, "fuerza": 1}]),
        ("un viajero solitario relata historias de tierras más allá del océano", "Relatos de ultramar", [{"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
        ("se organiza una escuela al aire libre bajo los árboles más altos", "Aula bajo los árboles", [{"sobre": "conocimiento", "signo": 1, "fuerza": 3}, {"sobre": "felicidad", "signo": 1, "fuerza": 1}]),
    ],
    "politica": [
        ("emisarios de {faccion} y {otra_faccion} intercambian regalos diplomáticos", "Intercambio diplomático", [{"sobre": "diplomacia", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": 1, "fuerza": 1}]),
        ("un discurso encendido cuestiona las prioridades del consejo", "Discurso crítico", [{"sobre": "estabilidad", "signo": -1, "fuerza": 1}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}]),
        ("se aprueba una amnistía general que desactiva viejos rencores", "Amnistía cívica", [{"sobre": "estabilidad", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
        ("una disputa por límites de pastoreo tensa la relación entre facciones", "Litigio de lindes", [{"sobre": "diplomacia", "signo": -1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}]),
        ("se crea una guardia cívica rotativa para custodiar las caravanas", "Guardia de caminos", [{"sobre": "estabilidad", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": 1, "fuerza": 1}]),
        ("un panfleto satírico circula de mano en mano ridiculizando a los caudillos", "Panfleto satírico", [{"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}]),
        ("se celebra una cumbre secreta en una posada fronteriza", "Cumbre secreta", [{"sobre": "diplomacia", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}]),
    ],
    "economia": [
        ("un descubrimiento en técnicas de salazón duplica la duración del pescado", "Avance en conservas", [{"sobre": "comida", "signo": 1, "fuerza": 3}, {"sobre": "oro", "signo": 1, "fuerza": 1}]),
        ("mercaderes ambulantes subastan mapas, tintes y herramientas finas", "Subasta ambulante", [{"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "metal", "signo": 1, "fuerza": 1}]),
        ("una cooperativa de granjeros optimiza el riego por acequias", "Cooperativa de riego", [{"sobre": "comida", "signo": 1, "fuerza": 3}, {"sobre": "estabilidad", "signo": 1, "fuerza": 1}]),
        ("escasea brevemente la piedra labrada y los constructores reciclan ruinas", "Reciclaje de cantera", [{"sobre": "piedra", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": -1, "fuerza": 1}]),
        ("un excedente inesperado de lino y tintes inaugura un taller textil", "Auge textil", [{"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "cultura", "signo": 1, "fuerza": 2}]),
        ("se estrena un sistema de vales de grano que acelera el comercio", "Vales de grano", [{"sobre": "oro", "signo": 1, "fuerza": 3}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}]),
        ("una veta de arcilla blanca revoluciona la cerámica local", "Auge cerámico", [{"sobre": "oro", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 1}]),
    ],
    "ecologia": [
        ("abejas de alas doradas colonizan los huertos triplicando la polinización", "Colmena dorada", [{"sobre": "comida", "signo": 1, "fuerza": 3}, {"sobre": "salud", "signo": 1, "fuerza": 1}]),
        ("árboles jóvenes crecen con una rapidez inusual junto a los caminos", "Brote acelerado", [{"sobre": "madera", "signo": 1, "fuerza": 3}, {"sobre": "felicidad", "signo": 1, "fuerza": 1}]),
        ("una especie de ave canora aprende a imitar las campanas del templo", "Aves campaneras", [{"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
        ("algas luminosas tiñen la bahía de esmeralda atrayendo cardúmenes", "Bahía esmeralda", [{"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "cristal", "signo": 1, "fuerza": 1}]),
        ("musgo aromático cubre los tejados protegiéndolos del calor y la lluvia", "Techos de musgo", [{"sobre": "salud", "signo": 1, "fuerza": 2}, {"sobre": "energia", "signo": 1, "fuerza": 1}]),
        ("una manada de ciervos plateados cruza la plaza sin miedo alguno", "Visita de ciervos", [{"sobre": "fe", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
    ],
    "cultura": [
        ("nace un estilo de canto polifónico que se vuelve himno de la región", "Canto polifónico", [{"sobre": "cultura", "signo": 1, "fuerza": 3}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
        ("se inaugura un teatro de sombras que parodia las guerras pasadas", "Teatro de sombras", [{"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "estabilidad", "signo": 1, "fuerza": 1}]),
        ("los cronistas adoptan un alfabeto geométrico más veloz para copiar libros", "Escritura geométrica", [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "cultura", "signo": 1, "fuerza": 2}]),
        ("se declara la noche de las historias inventadas alrededor del fuego", "Noche de fábulas", [{"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "fe", "signo": 1, "fuerza": 1}]),
        ("aparece una moda de capas bordadas con constelaciones", "Moda estelar", [{"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": 1, "fuerza": 1}]),
        ("dos órdenes religiosas componen juntas un tratado sobre la curiosidad", "Tratado ecuménico", [{"sobre": "fe", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
    ],
    "ciencia": [
        ("un taller perfecciona poleas compuestas que aligeran toda construcción", "Polea compuesta", [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "piedra", "signo": 1, "fuerza": 2}]),
        ("se traza el primer mapa topográfico con curvas de altura reales", "Cartografía de nivel", [{"sobre": "conocimiento", "signo": 1, "fuerza": 3}, {"sobre": "oro", "signo": 1, "fuerza": 1}]),
        ("experimentos con tinturas herbales reducen drásticamente las fiebres", "Farmacopea viva", [{"sobre": "salud", "signo": 1, "fuerza": 3}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
        ("se construye un molino de eje vertical que aprovecha cualquier brisa", "Turbina de viento", [{"sobre": "comida", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
        ("un herrero descubre un temple de acero azulado resistente al óxido", "Temple azulado", [{"sobre": "metal", "signo": 1, "fuerza": 3}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
        ("espejos cóncavos concentran luz solar para fundir vidrio limpio", "Horno solar", [{"sobre": "cristal", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
    ],
    "reliquia": [
        ("un pescador saca en su red una caja hermética llena de planos dorados", "Cofre de planos", [{"sobre": "reliquia", "signo": 1, "fuerza": 1}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
        ("se redescubre un diapasón antiguo cuya nota hace florecer los almendros", "Diapasón botánico", [{"sobre": "reliquia", "signo": 1, "fuerza": 1}, {"sobre": "comida", "signo": 1, "fuerza": 2}]),
        ("aparece un espejo de obsidiana que muestra la ciudad hace cien años", "Espejo de memoria", [{"sobre": "reliquia", "signo": 1, "fuerza": 1}, {"sobre": "cultura", "signo": 1, "fuerza": 2}]),
        ("un reloj de arena invertido cae de una caravana sin dueño", "Reloj invertido", [{"sobre": "reliquia", "signo": 1, "fuerza": 1}, {"sobre": "caos", "signo": 1, "fuerza": 1}]),
    ],
    "paradoja": [
        ("las monedas lanzadas al aire tardan siete segundos exactos en caer", "Gravedad perezosa", [{"sobre": "caos", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
        ("una puerta recién pintada da por unas horas a una playa distinta", "Puerta deslizante", [{"sobre": "caos", "signo": 1, "fuerza": 2}, {"sobre": "oro", "signo": 1, "fuerza": 1}]),
        ("los libros de la biblioteca intercambian capítulos entre sí durante la noche", "Biblioteca mezclada", [{"sobre": "conocimiento", "signo": 1, "fuerza": 3}, {"sobre": "caos", "signo": 1, "fuerza": 2}]),
        ("cada campana tocada suena con el timbre de una voz humana que saluda", "Campanas parlantes", [{"sobre": "fe", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}]),
        ("un charco refleja un cielo estrellado incluso bajo el sol del mediodía", "Charco nocturno", [{"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
        ("el humo de todas las chimeneas dibuja mapas exactos de islas lejanas", "Humo cartográfico", [{"sobre": "conocimiento", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}]),
    ],
    "absurdo": [
        ("una bandada de patos marcha en formación militar por la avenida principal exigiendo respeto", "Desfile de patos", [{"sobre": "felicidad", "signo": 1, "fuerza": 2}, {"sobre": "caos", "signo": 1, "fuerza": 1}]),
        ("toda la sopa servida ese día sabe inexplicablemente a nostalgia de verano y mejora el humor", "Sopa nostálgica", [{"sobre": "felicidad", "signo": 1, "fuerza": 3}, {"sobre": "energia", "signo": 1, "fuerza": 2}]),
        ("una piedra perfectamente redonda rueda sola hasta el centro de la plaza y es declarada monumento", "La Piedra Redonda", [{"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "fe", "signo": 1, "fuerza": 1}]),
        ("los gatos del barrio se reúnen en silencio sobre los tejados mirando todos exactamente el mismo punto del mar", "Cónclave felino", [{"sobre": "caos", "signo": 1, "fuerza": 2}, {"sobre": "fe", "signo": 1, "fuerza": 1}]),
        ("un decreto redactado por error obliga a saludar primero a los árboles y sorpresivamente baja la conflictividad", "Cortesía arbórea", [{"sobre": "estabilidad", "signo": 1, "fuerza": 2}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
        ("un mercader vende frascos vacíos etiquetados como «silencio embotellado» y agota existencias", "Silencio embotellado", [{"sobre": "oro", "signo": 1, "fuerza": 3}, {"sobre": "cultura", "signo": 1, "fuerza": 1}]),
        ("dos gallos deciden un empate comercial picoteando mapas sobre el mostrador del consejo", "Arbitraje aviar", [{"sobre": "estabilidad", "signo": 1, "fuerza": 1}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
        ("una nube pequeña entra por la ventana del taller, moja únicamente los pagarés y se retira educadamente", "Nube condonadora", [{"sobre": "felicidad", "signo": 1, "fuerza": 3}, {"sobre": "caos", "signo": 1, "fuerza": 2}]),
        ("un burro terco se niega a moverse de un cruce y el municipio termina construyendo una rotonda alrededor", "Rotonda del burro", [{"sobre": "estabilidad", "signo": 1, "fuerza": 1}, {"sobre": "cultura", "signo": 1, "fuerza": 2}]),
        ("las ranas del estanque cantan en compás exacto de 7/8 desconcertando a todos los músicos", "Coro en siete octavos", [{"sobre": "cultura", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 1}]),
    ],
    "cosmos": [
        ("dos estrellas fugaces cruzan en ángulo recto formando una brújula luminosa en el cenit", "Brújula celeste", [{"sobre": "fe", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
        ("una luna fantasma casi translúcida acompaña a la luna real por dos noches", "Luna gemela", [{"sobre": "caos", "signo": 1, "fuerza": 2}, {"sobre": "fe", "signo": 1, "fuerza": 2}]),
        ("un zumbido armónico desciende de la estratosfera afinando cada instrumento de cuerda", "Acorde orbital", [{"sobre": "cultura", "signo": 1, "fuerza": 3}, {"sobre": "felicidad", "signo": 1, "fuerza": 2}]),
        ("fragmentos de hielo celeste caen sin herir a nadie y al derretirse dejan escamas de cristal", "Hielo de cometa", [{"sobre": "cristal", "signo": 1, "fuerza": 3}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
        ("el horizonte nocturno parpadea en tonos cian como si otro mundo respirara cerca", "Respiración astral", [{"sobre": "caos", "signo": 1, "fuerza": 2}, {"sobre": "conocimiento", "signo": 1, "fuerza": 2}]),
    ],
}

_REACCIONES_CONTEXTUALES = [
    "En {ciudad}, {agente} anota el suceso en tablillas antes de que nadie lo olvide.",
    "Los líderes de {faccion} lo interpretan como señal de una etapa nueva.",
    "En las tabernas de {ciudad} ya se componen coplas exagerando cada detalle.",
    "Los eruditos debaten si fue azar puro, ciencia oculta o un guiño de Emilio.",
    "Los mercaderes aprovechan el revuelo para abrir puestos temporales en la plaza.",
    "Los sacerdotes de Ranukita convocan vigilia mientras los niños celebran el espectáculo.",
    "El consejo de {ciudad} abre un registro especial para medir si vuelve a ocurrir.",
    "{otra_faccion} envía observadores discretos para averiguar cómo sacar partido.",
    "Durante días nadie habla de otra cosa en los caminos que rodean {ciudad}.",
    "Quienes dudaban del rumbo de la época miran el cielo con renovada curiosidad.",
    "Los artesanos graban el motivo en vasijas, monedas y estandartes locales.",
    "Nadie se pone de acuerdo sobre la causa, pero todos coinciden en que cambió el ánimo.",
    "Un cronista escéptico insiste en que tiene explicación racional, sin convencer a nadie.",
    "La noticia viaja en caravana y llega deformada pero fascinante a las villas vecinas.",
    "Los vigías de la torre juran que el horizonte quedó ligeramente distinto después.",
    "El hecho despierta la excentricidad de varios vecinos, que ensayan teorías insólitas.",
]

_GIROS_EXTRA = [
    "",
    "Como secuela inesperada, sube el trueque en los muelles.",
    "De paso, reaparece un objeto que se daba por perdido hace años.",
    "El episodio deja una pequeña superstición nueva en la comarca.",
    "Un grupo de aprendices convierte lo ocurrido en tema de estudio formal.",
    "Dos rivales históricos terminan riendo juntos ante lo insólito del momento.",
    "Las aves de la zona cambian su ruta de vuelo durante toda la estación.",
    "El precio del pan se mantiene misteriosamente estable pese al alboroto.",
    "El suceso inspira un lema nuevo en las puertas de la ciudad.",
    "Varios viajeros deciden quedarse a vivir allí solo para ver qué pasa después.",
]


def combinaciones_teoricas() -> int:
    """Devuelve el número aproximado de combinaciones narrativas distintas posibles."""
    total_fen = sum(len(v) for v in _FENOMENOS_POR_DOMINIO.values())
    return len(_CATALIZADORES) * total_fen * len(_REACCIONES_CONTEXTUALES) * len(_GIROS_EXTRA)


def sintetizar_evento_combinatorio(
    rng: Any,
    ctx: dict[str, str],
    dominio: str | None = None,
    forzar_absurdo: bool = False,
) -> dict[str, Any]:
    """Genera al vuelo una realización única de evento (sin repetir plantillas fijas)."""
    if forzar_absurdo:
        dom = rng.choice(["absurdo", "paradoja", "cosmos"])
    elif dominio and dominio in _FENOMENOS_POR_DOMINIO:
        dom = dominio
    else:
        dom = rng.choice(list(_FENOMENOS_POR_DOMINIO.keys()))

    cat_txt, logica_cat = rng.choice(_CATALIZADORES)
    fen_txt, fen_titulo, efectos_base = rng.choice(_FENOMENOS_POR_DOMINIO[dom])
    reac_txt = rng.choice(_REACCIONES_CONTEXTUALES)
    giro_txt = rng.choice(_GIROS_EXTRA)

    # Determinar lógica resultante
    if dom == "absurdo":
        logica = "absurda"
    elif dom == "paradoja":
        logica = "extranha"
    elif dom == "cosmos":
        logica = "cosmica"
    else:
        logica = logica_cat

    ciudad = ctx.get("ciudad", "la aldea central")
    faccion = ctx.get("faccion", "Fieles de Ranukita")
    otra_faccion = ctx.get("otra_faccion", "los errantes")
    agente = ctx.get("agente", "un vecino")
    reliquia = ctx.get("reliquia", "una reliquia antigua")

    fmt_ctx = {
        "ciudad": ciudad,
        "faccion": faccion,
        "otra_faccion": otra_faccion,
        "agente": agente,
        "reliquia": reliquia,
    }

    cat_f = cat_txt.format(**fmt_ctx)
    fen_f = fen_txt.format(**fmt_ctx)
    reac_f = reac_txt.format(**fmt_ctx)
    cuerpo = f"{cat_f}, en {ciudad} {fen_f}. {reac_f}"
    if giro_txt:
        cuerpo += f" {giro_txt}"

    titular = f"{fen_titulo} en {ciudad}"
    dom_meta = DOMINIOS[dom]

    # Pequeña variación aleatoria en intensidad para romper determinismo mecánico
    efectos = []
    for ef in efectos_base:
        ef_c = dict(ef)
        if rng.random() < 0.25:
            ef_c["fuerza"] = max(1, min(3, int(ef_c.get("fuerza", 1)) + rng.choice([-1, 1])))
        efectos.append(ef_c)

    imp_base = 52
    if dom in ("cosmos", "paradoja", "absurdo", "reliquia"):
        imp_base += rng.randint(14, 28)
    elif dom in ("politica", "geologia"):
        imp_base += rng.randint(10, 24)
    else:
        imp_base += rng.randint(4, 18)

    return {
        "id": f"comb_{dom}_{rng.randrange(100000, 999999)}",
        "nombre": fen_titulo,
        "dominio": dom,
        "logica": logica,
        "importancia": min(96, imp_base),
        "color": dom_meta["color"],
        "icono": dom_meta["icono"],
        "vector_tipo": dom_meta["vector"],
        "titular": titular,
        "texto": cuerpo,
        "efectos": efectos,
        "es_combinatorio": True,
    }
