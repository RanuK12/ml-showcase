"""Historia numerica de la civilizacion, para graficos y resumenes.

Una fila por año del mundo en un CSV plano: ~80 bytes por año. A 100 años por
dia real eso son ~3 MB al año. No se guarda por tick porque no aporta nada y
multiplicaria el archivo por 24.
"""
from __future__ import annotations

import csv
import os
from typing import Any

from . import config as cfg

RUTA = os.path.expanduser(
    os.environ.get("RANUK_WORLD_STATS",
                   "~/Desktop/Oficina_Ranuk/ranuk_world/historia.csv"))

COLUMNAS = [
    "semilla", "corrida", "tick", "anio", "civilizacion", "poblacion", "devocion", "felicidad",
    "saber", "obras", "ruinas", "inventos", "guerras", "doradas",
    "nacimientos", "muertes", "destruidas", "gremios", "ciudades",
    "fenomenos", "version_mapa",
    "edad_media", "esperanza_vida", "racion", "cohesion", "especializacion",
    "reconstruidas", "techo_obras", "techo_poblacion", "saber_absoluto",
    "resistencia", "rendimiento", "lider", "leyendas", "ciudades_pico",
    "caos", "oro", "arcos", "eventos_inventados", "reliquias", "rsi",
]


_DECIMALES = {"devocion", "felicidad", "saber", "edad_media",
              "esperanza_vida", "racion", "cohesion", "rendimiento", "caos", "rsi"}
_TEXTO = {"lider"}


def _fila(snap: dict[str, Any]) -> dict[str, Any]:
    edificios = snap.get("edificios", [])
    lugares = snap.get("lugares", [])
    return {
        "semilla": snap.get("semilla", 0),   # identidad real del mundo
        "corrida": 0,          # lo pone Historia.registrar
        "tick": snap["tick"],
        "anio": snap["anio"],
        "civilizacion": snap.get("civilizacion", 1),
        "poblacion": snap["poblacion"],
        "devocion": round(snap["devocion"], 1),
        "felicidad": round(snap["felicidad"], 1),
        "saber": round(snap.get("indice_saber", 0), 1),
        "obras": sum(1 for e in edificios if e.get("t") != "ruina"),
        "ruinas": sum(1 for e in edificios if e.get("t") == "ruina"),
        "inventos": len(snap.get("inventos", [])),
        "guerras": snap.get("guerras", 0),
        "doradas": snap.get("edades_doradas", 0),
        "nacimientos": snap.get("nacimientos", 0),
        "muertes": snap.get("muertes", 0),
        "destruidas": snap.get("destruidas", 0),
        "gremios": len(snap.get("gremios", [])),
        "ciudades": sum(1 for l in lugares if l.get("ciudad")),
        "fenomenos": len(snap.get("fenomenos", [])),
        "version_mapa": snap.get("version_mapa", 0),
        "edad_media": snap.get("edad_media", 0),
        "esperanza_vida": snap.get("esperanza_vida", 0),
        "racion": snap.get("racion", 0),
        "cohesion": snap.get("cohesion", 0),
        "especializacion": snap.get("especializacion", 0),
        "reconstruidas": snap.get("reconstruidas", 0),
        "techo_obras": snap.get("techo_obras", 0),
        "techo_poblacion": snap.get("techo_poblacion", 0),
        "saber_absoluto": int(snap.get("saber_absoluto", 0)),
        "resistencia": snap.get("resistencia", 0),
        "rendimiento": snap.get("rendimiento", 1),
        "lider": (snap.get("lider") or {}).get("nombre", ""),
        "leyendas": len(snap.get("leyendas", [])),
        "ciudades_pico": max([l.get("pico_obras", 0)
                              for l in snap.get("lugares", [])
                              if l.get("ciudad")] or [0]),
        "caos": round(float(snap.get("caos", 0.5)) * 100.0, 1),
        "oro": int((snap.get("recursos") or {}).get("oro", 0)),
        "arcos": len(snap.get("arcos", [])),
        "eventos_inventados": int(snap.get("eventos_inventados", 0)),
        "reliquias": len(snap.get("reliquias", [])),
        "rsi": round(float(snap.get("rsi", 50.0)), 1),
    }


class Historia:
    """Escribe una fila por año. Idempotente: no repite el mismo año."""

    def __init__(self, ruta: str | None = None):
        self.ruta = ruta or RUTA
        directorio = os.path.dirname(self.ruta)
        if directorio:
            os.makedirs(directorio, exist_ok=True)
        self._migrar_si_cambiaron_las_columnas()
        self._ultimo = self._ultimo_registrado()

    def _migrar_si_cambiaron_las_columnas(self) -> None:
        """Si el archivo tiene otra cabecera, se reescribe con la de ahora.

        Paso de verdad: se agregaron 14 columnas y el archivo siguio con la
        cabecera vieja de 20. Las filas nuevas traian 34 valores bajo 20 nombres,
        DictReader las mapeaba mal y `leer()` descartaba 4728 de 4807 en silencio.
        El grafico mostraba el año 23 con el mundo en el 715.
        """
        if not os.path.exists(self.ruta) or os.path.getsize(self.ruta) == 0:
            return
        with open(self.ruta, newline="", encoding="utf-8") as f:
            filas = list(csv.reader(f))
        if not filas:
            return
        cabecera = filas[0]
        if cabecera == COLUMNAS:
            return

        recuperadas = []
        for fila in filas[1:]:
            if len(fila) == len(COLUMNAS):
                d = dict(zip(COLUMNAS, fila))              # ya venia en formato nuevo
            elif len(fila) == len(cabecera):
                d = dict(zip(cabecera, fila))              # formato viejo: se completa
            else:
                continue
            recuperadas.append({c: d.get(c, "" if c in _TEXTO else 0) for c in COLUMNAS})

        # la corrida se recalcula: los años que retroceden marcan una corrida nueva
        corrida, previo = 1, -1
        for d in recuperadas:
            try:
                anio = int(d["anio"])
            except (ValueError, TypeError):
                continue
            if anio < previo:
                corrida += 1
            previo = anio
            d["corrida"] = corrida

        os.replace(self.ruta, self.ruta + ".previo")
        with open(self.ruta, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNAS)
            w.writeheader()
            w.writerows(recuperadas)
        print(f"[historia] columnas cambiadas: {len(recuperadas)} filas migradas "
              f"({len(cabecera)} -> {len(COLUMNAS)} columnas)", flush=True)

    def _ultimo_registrado(self) -> tuple[int, int, int]:
        """(corrida, civilizacion, anio) de la ultima fila del archivo.

        Se relee en cada escritura, no solo al arrancar: si dos procesos del mundo
        se solapan durante un reinicio, los dos escriben el mismo archivo y el
        estado en memoria de uno no sabe nada del otro. Paso de verdad: el año
        salto de 50 a 17 y los graficos quedaron yendo para atras.
        """
        try:
            with open(self.ruta, newline="", encoding="utf-8") as f:
                ultima = None
                for ultima in csv.DictReader(f):
                    pass
            if ultima:
                return (int(ultima.get("corrida", 1)),
                        int(ultima["civilizacion"]), int(ultima["anio"]))
        except (OSError, KeyError, ValueError):
            pass
        return (1, 0, -1)

    def registrar(self, snap: dict[str, Any]) -> bool:
        self._ultimo = self._ultimo_registrado()
        corrida, civ_prev, anio_prev = self._ultimo
        civ, anio = snap.get("civilizacion", 1), snap["anio"]

        if (civ, anio) == (civ_prev, anio_prev):
            return False                       # ya esta esa fila
        if (civ, anio) < (civ_prev, anio_prev):
            corrida += 1                       # el mundo retrocedio: es otra corrida
        elif corrida == 1 and anio_prev < 0:
            corrida = 1                        # archivo nuevo

        fila = _fila(snap)
        fila["corrida"] = corrida
        existe = os.path.exists(self.ruta) and os.path.getsize(self.ruta) > 0
        with open(self.ruta, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNAS)
            if not existe:
                w.writeheader()
            w.writerow(fila)
        self._ultimo = (corrida, civ, anio)
        return True

    def leer(self, limite: int = 4000, solo_ultima: bool = True) -> list[dict[str, Any]]:
        """Ultimas N filas, ya con los numeros convertidos.

        Por defecto devuelve solo la corrida en curso: mezclar corridas hace que
        los graficos vayan para atras en el eje del tiempo.
        """
        try:
            with open(self.ruta, newline="", encoding="utf-8") as f:
                filas = list(csv.DictReader(f))
        except OSError:
            return []
        salida = []
        for fila in filas[-limite * 3:]:
            try:
                salida.append({k: (v if k in _TEXTO else
                                   float(v) if k in _DECIMALES else int(v))
                               for k, v in fila.items()})
            except (ValueError, TypeError):
                continue
        if solo_ultima and salida:
            # Se agrupa por CIVILIZACION, no por corrida: la corrida cambia cada vez
            # que el servidor reinicia desde un guardado viejo, y eso partia la
            # historia en pedazos de 5 y 11 años mientras el mundo iba por el 715.
            # La identidad de una historia es (semilla, civilizacion): agrupar solo
            # por civilizacion mezclaba mundos distintos que todos eran la "1a" y
            # daba 1657 años con el mundo real en el 715.
            ultima = salida[-1]
            clave = (ultima.get("semilla", 0), ultima.get("civilizacion", 1))
            salida = [f for f in salida
                      if (f.get("semilla", 0), f.get("civilizacion", 1)) == clave]
            # un mismo año puede estar repetido por reinicios: queda el ultimo
            por_anio = {}
            for f in salida:
                por_anio[f["anio"]] = f
            salida = [por_anio[a] for a in sorted(por_anio)]
        return salida[-limite:]


def tendencia(filas: list[dict[str, Any]], campo: str, ventana: int = 20) -> str:
    """'sube', 'baja' o 'estable' comparando el tramo final con el anterior."""
    if len(filas) < ventana * 2:
        return "sin datos"
    reciente = [f[campo] for f in filas[-ventana:]]
    previo = [f[campo] for f in filas[-ventana * 2:-ventana]]
    a, b = sum(previo) / len(previo), sum(reciente) / len(reciente)
    if b > a * 1.08:
        return "sube"
    if b < a * 0.92:
        return "baja"
    return "estable"


def con_deltas(filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Agrega el ritmo anual. 'muertes' acumuladas no dice si hoy se muere mucho."""
    salida = []
    previo = None
    for f in filas:
        g = dict(f)
        if previo:
            g["nacimientos_anio"] = max(0, f["nacimientos"] - previo["nacimientos"])
            g["rehechas_anio"] = max(0, f.get("reconstruidas", 0) - previo.get("reconstruidas", 0))
            g["muertes_anio"] = max(0, f["muertes"] - previo["muertes"])
            g["destruidas_anio"] = max(0, f["destruidas"] - previo["destruidas"])
        else:
            g["nacimientos_anio"] = g["muertes_anio"] = g["destruidas_anio"] = 0
            g["rehechas_anio"] = 0
        g["crecimiento"] = g["nacimientos_anio"] - g["muertes_anio"]
        salida.append(g)
        previo = f
    return salida


def resumen_numerico(filas: list[dict[str, Any]]) -> dict[str, Any]:
    """Lo que hay que saber de la sociedad, en numeros, sin pedirle nada a un LLM."""
    if not filas:
        return {}
    ult = filas[-1]
    poblaciones = [f["poblacion"] for f in filas]
    pico = max(filas, key=lambda f: f["poblacion"])
    return {
        "anios": len(filas),
        "civilizacion": ult["civilizacion"],
        "actual": ult,
        "pico_poblacion": {"anio": pico["anio"], "poblacion": pico["poblacion"]},
        "poblacion_media": round(sum(poblaciones) / len(poblaciones), 1),
        "tendencias": {c: tendencia(filas, c)
                       for c in ("poblacion", "devocion", "felicidad", "saber", "obras",
                                 "esperanza_vida", "cohesion")
                       if c in ult},
        "muertes_por_anio": round(
            (ult["muertes"] - filas[0]["muertes"]) / max(1, len(filas) - 1), 2),
        "ritmo_obras": round(
            (ult["obras"] - filas[0]["obras"]) / max(1, len(filas) - 1), 2),
    }


def contexto_para_modelo(res: dict[str, Any]) -> str:
    """Lo que se le pasa al modelo local para que escriba el informe."""
    if not res:
        return "Todavia no hay historia registrada."
    a = res["actual"]
    t = res["tendencias"]
    return (
        f"Civilizacion {res['civilizacion']}a, año {a['anio']}, {res['anios']} años registrados.\n"
        f"Ahora: {a['poblacion']} habitantes, devocion {a['devocion']}%, animo {a['felicidad']}%, "
        f"saber {a['saber']}/100, {a['obras']} obras en pie y {a['ruinas']} en ruinas, "
        f"{a['inventos']} saberes, {a['ciudades']} ciudades, {a['guerras']} guerras, "
        f"{a['doradas']} edades doradas.\n"
        f"Tendencias: poblacion {t['poblacion']}, devocion {t['devocion']}, "
        f"animo {t['felicidad']}, saber {t['saber']}, obras {t['obras']}.\n"
        f"Pico de poblacion: {res['pico_poblacion']['poblacion']} en el año "
        f"{res['pico_poblacion']['anio']}. Media historica {res['poblacion_media']}.\n"
        f"Mueren {res['muertes_por_anio']} por año y se levantan "
        f"{res['ritmo_obras']} obras por año."
    )
