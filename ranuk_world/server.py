"""Servidor 24/7 de Mundo Ranuk v4 — Simulación Emergente No-Determinista.

Corre la simulación en un hilo dueño del estado, persiste en SQLite WAL,
emite frames en vivo por SSE, coordina Ollama local (coste $0.00) en carril
único y despacha acontecimientos relevantes a Telegram con panel de control web.
"""
from __future__ import annotations

import base64
import json
import os
import queue
import signal
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from . import aprendizaje, chronicle, config as cfg, demiurge, history_book, persistence, stats, tg_menu, tg_webapp
from .ai_brain import AIBrain
from .events import DOMINIOS, combinaciones_teoricas
from .quantum_sim import oracle as quantum_oracle
from .sim import underground as _underground
from .store import Store
from .telegram_hub import TelegramHub, _cargar_credenciales_tg
from .world import Mundo

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


class Simulacion:
    """Dueño único del mundo: solo su hilo de sim muta `self.mundo`."""

    def __init__(
        self,
        store: Store,
        tick_seconds: float | None = None,
        tg_dry_run: bool = False,
    ):
        self.store = store
        self.backup_dir = os.path.join(os.path.dirname(os.path.abspath(self.store.path)), "backups")
        try:
            comp = self.store.compactar()
            if comp["antes"] > comp["despues"]:
                print(
                    f"[store] Crónica compactada: {comp['antes']} -> {comp['despues']} filas",
                    flush=True,
                )
        except Exception as e_cmp:
            print(f"[store] Compactación omitida: {e_cmp}", flush=True)
        self.historia = stats.Historia()
        self.libreta = aprendizaje.Libreta(store)
        self.telegram = TelegramHub(store, dry_run=tg_dry_run)
        self.ai = AIBrain(store, dry_run=tg_dry_run)
        self.tick_seconds = (
            float(store.leer_ajuste("tick_seconds", cfg.TICK_SECONDS))
            if tick_seconds is None else float(tick_seconds)
        )
        self._despertar = threading.Event()
        guardado = store.cargar_mundo()
        if guardado is None:
            try:
                guardado = persistence.intentar_auto_recuperar(store, self.historia, directorio=self.backup_dir)
            except Exception as e_rec:
                print(f"[persistence] Auto-recuperación omitida: {e_rec}", flush=True)
        self.arrancado_de_cero = guardado is None
        self.mundo = guardado or Mundo()
        self.tunel = tg_webapp.TunnelManager(store)
        self._ultimo_anio_backup = int(self.mundo.anio) - 1
        self._lock = threading.Lock()
        self._parar = threading.Event()
        self._snapshot = self.mundo.snapshot()
        self._suscriptores: list[queue.Queue] = []
        self._sub_lock = threading.Lock()
        self._cola_narrar: queue.Queue = queue.Queue(maxsize=12)
        self._cola_acciones: queue.Queue = queue.Queue(maxsize=32)
        self._ultimo_narrado = -10**9
        self._ultimo_demiurgo = -10**9
        self._ultimo_llm_blueprint = -10**9
        self._arcos_enriquecidos: set[str] = set()
        self._previo_hacedor = None
        self._era_previa = self.mundo.era
        self._siglo_previo = self.mundo.anio // 100
        try:
            history_book.sincronizar_capitulos(self.mundo, self.store, self.historia)
        except Exception as e_hb:
            print(f"[history_book] Sync inicial omitido: {e_hb}", flush=True)
        self.hilos: list[threading.Thread] = []

    # ---- SSE ----

    def suscribir(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=4)
        with self._sub_lock:
            self._suscriptores.append(q)
        return q

    def desuscribir(self, q: queue.Queue) -> None:
        with self._sub_lock:
            if q in self._suscriptores:
                self._suscriptores.remove(q)

    def _emitir(self, snap: dict[str, Any]) -> None:
        payload = dict(snap)
        payload.update(quantum_oracle.causalidad())
        payload["predicciones"] = quantum_oracle.predicciones()
        payload["ai_modo"] = self.ai.modo
        payload["ai_proveedor"] = self.ai.ultimo_proveedor
        payload["ai_modelo"] = self.ai.ultimo_modelo
        payload["ai_disponible"] = bool(self.ai.estado().get("api_disponible"))
        with self._sub_lock:
            subs = list(self._suscriptores)
        for q in subs:
            try:
                q.put_nowait(payload)
            except queue.Full:
                pass

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            payload = dict(self._snapshot)
            payload.update(quantum_oracle.causalidad())
            payload["predicciones"] = quantum_oracle.predicciones()
            payload["ai_modo"] = self.ai.modo
            payload["ai_proveedor"] = self.ai.ultimo_proveedor
            payload["ai_modelo"] = self.ai.ultimo_modelo
            return payload

    # ---- Drenaje de eventos -> SQLite + Narrador + Telegram ----

    def _drenar_eventos(self, snap: dict[str, Any]) -> None:
        eventos = self.mundo.eventos
        self.mundo.eventos = []
        for ev in eventos:
            imp = int(ev.get("importancia", 45))
            narrar = (
                ev["tipo"] not in ("nacimiento", "muerte", "obra", "comercio")
                and imp >= 65
                and (self.mundo.tick - self._ultimo_narrado >= cfg.NARRAR_CADA)
            )
            titular_inicial = ev.get("titular") or chronicle._fallback(ev)
            fila_id = self.store.registrar_evento(ev, None if narrar else titular_inicial)
            if narrar:
                self._ultimo_narrado = self.mundo.tick
                try:
                    self._cola_narrar.put_nowait((fila_id, ev, chronicle.contexto_mundo(snap)))
                except queue.Full:
                    self.store.poner_titular(fila_id, titular_inicial)
            # Evaluar despacho proactivo a Telegram (sin bloquear el hilo de sim)
            if imp >= 65:
                self.telegram.evaluar_y_despachar(ev, snap, asincrono=True)

    # ---- Comandos encolados desde HTTP / Demiurgo ----

    def _aplicar_pendientes(self) -> None:
        while True:
            try:
                accion, args = self._cola_acciones.get_nowait()
            except queue.Empty:
                return
            args = args or {}
            if accion == "__geologia__":
                self.mundo.disparar_geologia(
                    args.get("tipo", ""),
                    x=args.get("x"),
                    y=args.get("y"),
                )
            elif accion == "__evento__":
                self.mundo.disparar_evento_dinamico(
                    dominio=args.get("dominio") or None,
                    forzar_absurdo=bool(args.get("absurdo")),
                    forzar_arco=bool(args.get("arco")),
                    x=args.get("x"),
                    y=args.get("y"),
                )
            elif accion == "__mutar__":
                self.mundo.mutar_o_crear_evento(modo=args.get("modo", "auto"))
            elif accion == "__visitante__":
                self.mundo.invocar_visitante_planar(arquetipo=str(args.get("arquetipo") or ""))
            elif accion == "__desastre__":
                self.mundo.disparar_desastre_mayor(tipo=str(args.get("tipo") or ""))
            elif accion == "__caos__":
                try:
                    val = float(args.get("valor", 0.5))
                    self.mundo.caos = max(0.05, min(0.98, round(val, 3)))
                except (TypeError, ValueError):
                    pass
            elif accion == "__inyectar_bp__":
                bp = args.get("bp")
                prov = args.get("proveedor") or "ia"
                if bp is not None:
                    self.mundo.event_engine.blueprints[bp.id] = bp
                    self.mundo.event_engine.eventos_inventados_total += 1
                    self.mundo.registrar(
                        "genesis_evento",
                        f"El cerebro IA ({prov}) concibe un nuevo evento permanente: «{bp.nombre}» ({bp.dominio}, {bp.logica}).",
                        importancia=82, dominio="genesis_evento", logica=bp.logica,
                        titular=f"IA ({prov}) inventa un nuevo evento: {bp.nombre}",
                        x=args.get("x"), y=args.get("y"),
                    )
                    if args.get("disparar", True):
                        self.mundo.disparar_evento_dinamico(
                            blueprint=bp,
                            x=args.get("x"),
                            y=args.get("y"),
                            forzar_arco=bool(args.get("arco")),
                        )
            elif accion == "__capitulo_arco__":
                aid = args.get("arco_id")
                cap = args.get("capitulo")
                if aid and isinstance(cap, dict):
                    self.mundo.event_engine._capitulos_ia[aid] = cap
            elif accion == "__reset__":
                self.store.limpiar_estado_y_cronica()
                self.mundo = Mundo()
                self._era_previa = self.mundo.era
                self._previo_hacedor = None
                self.store.guardar_mundo(self.mundo)
            else:
                self.mundo.aplicar(accion, args)

    def encolar(self, accion: str, args: dict[str, Any] | None = None) -> bool:
        try:
            self._cola_acciones.put_nowait((accion, args or {}))
            self._despertar.set()
            return True
        except queue.Full:
            return False

    # ---- Bucle principal ----

    def bucle_sim(self) -> None:
        # Drenar eventos iniciales de génesis al arrancar
        try:
            snap0 = self.mundo.snapshot()
            with self._lock:
                self._snapshot = snap0
            self._drenar_eventos(snap0)
            self.store.guardar_mundo(self.mundo)
        except Exception as e0:
            print(f"[bucle_sim] Init warn: {e0}", flush=True)

        while not self._parar.is_set():
            try:
                if self.tick_seconds <= 0:
                    # Incluso congelado, procesar acciones manuales del usuario (disparar evento, caos, reset)
                    if not self._cola_acciones.empty():
                        self._aplicar_pendientes()
                        snap = self.mundo.snapshot()
                        with self._lock:
                            self._snapshot = snap
                        self._drenar_eventos(snap)
                        self._emitir(snap)
                    self._despertar.wait(0.8)
                    self._despertar.clear()
                    continue

                inicio = time.monotonic()
                self._aplicar_pendientes()
                self.mundo.paso()

                if self.mundo.era != self._era_previa:
                    self.mundo.registrar(
                        "era",
                        f"La civilización cruza un umbral histórico y entra en «{self.mundo.era}».",
                        importancia=90, dominio="era",
                        titular=f"Nueva Era: {self.mundo.era}",
                    )
                    self._era_previa = self.mundo.era

                snap = self.mundo.snapshot()
                with self._lock:
                    self._snapshot = snap
                for accion, nota in self.libreta.cerrar_si_toca(snap, self.mundo.tick):
                    self.mundo.registrar(
                        "leccion",
                        f"El Hacedor anota: «{accion}» dejó un balance de {nota:+.2f}.",
                        importancia=32, dominio="dios",
                    )
                self._drenar_eventos(snap)
                self._emitir(snap)
                quantum_oracle.actualizar_snap(self.mundo.to_dict())

                if self.mundo.tick % cfg.DAYS_PER_YEAR == 0:
                    self.historia.registrar(snap)
                    siglo_actual = self.mundo.anio // 100
                    if siglo_actual > self._siglo_previo:
                        self._siglo_previo = siglo_actual
                        try:
                            res_h = history_book.construir_resumen_hasta_hoy(
                                self.mundo, self.store, self.historia, quantum_oracle.causalidad()
                            )
                            if self.telegram.enabled:
                                msg_b = history_book.formatear_boletin_telegram_html(res_h)
                                self.telegram.enviar_manual(
                                    f"Boletín de Siglo · Año {self.mundo.anio}",
                                    msg_b, categoria="historia",
                                    tick=self.mundo.tick, anio=self.mundo.anio, importancia=92,
                                )
                        except Exception as e_sig:
                            print(f"[history_book] Cierre de siglo warn: {e_sig}", flush=True)
                if self.mundo.tick % cfg.AUTOSAVE_CADA == 0:
                    try:
                        self.store.guardar_mundo(self.mundo)
                    except Exception as e_save:
                        print(f"[bucle_sim] Advertencia al guardar: {e_save}", flush=True)
                    anio_cur = int(self.mundo.anio)
                    if anio_cur > 0 and anio_cur % 25 == 0 and anio_cur != self._ultimo_anio_backup:
                        self._ultimo_anio_backup = anio_cur
                        try:
                            persistence.guardar_backup_automatico(
                                self.mundo, self.store, self.historia, directorio=self.backup_dir
                            )
                        except Exception as e_bk:
                            print(f"[persistence] Backup automático omitido: {e_bk}", flush=True)

                resto = self.tick_seconds - (time.monotonic() - inicio)
                if resto > 0:
                    self._despertar.wait(resto)
                    self._despertar.clear()
            except Exception as e:
                import traceback
                print(f"[bucle_sim] Error en tick: {e}", flush=True)
                traceback.print_exc()
                time.sleep(0.25)
        try:
            self.store.guardar_mundo(self.mundo)
            persistence.guardar_backup_automatico(
                self.mundo, self.store, self.historia, directorio=self.backup_dir
            )
        except Exception:
            pass

    def _turno_demiurgo(self) -> int:
        snap = self.snapshot()
        sesgos_cuanticos = quantum_oracle.sesgos_para_demiurgo()
        sesgos_aprendidos = self.libreta.sesgos(rsi=float(snap.get("rsi", 50.0)))
        sesgos_combinados = dict(sesgos_aprendidos)
        for accion, factor in sesgos_cuanticos.items():
            sesgos_combinados[accion] = sesgos_combinados.get(accion, 1.0) * factor

        extra = {
            "gremios": self.mundo.gremios,
            "lugares": self.mundo.lugares,
            "oficios": self.mundo.oficios_extra,
            "previo": self._previo_hacedor,
            "sesgos": sesgos_combinados,
            "leccion": self.libreta.resumen(),
        }
        predicciones = quantum_oracle.predicciones()
        if any(v > 0 for v in predicciones.values()):
            extra["quantum_resumen"] = (
                f"Oráculo: extinción={predicciones.get('extincion', 0):.0%} "
                f"colapso={predicciones.get('colapso', 0):.0%} "
                f"crecimiento={predicciones.get('crecimiento', 0):.0%} "
                f"edad_dorada={predicciones.get('edad_dorada', 0):.0%}"
            )
        acciones = demiurge.deliberar(snap, extra)
        self._previo_hacedor = demiurge.instantanea(snap)
        self.libreta.anotar_intervencion([a for a, _ in acciones], snap, self.mundo.tick)
        encoladas = 0
        for accion, args in acciones:
            if self.encolar(accion, args):
                encoladas += 1
        return encoladas

    def bucle_llm(self) -> None:
        """Carril de inteligencia híbrida (APIs gratuitas Gemini/Groq/OpenRouter + Ollama local)."""
        while not self._parar.is_set():
            try:
                fila_id, ev, contexto = self._cola_narrar.get(timeout=1.0)
                tit = ""
                if self.ai.modo == "hibrido" and int(ev.get("importancia", 0)) >= 76:
                    tit, _ = self.ai.titular_inteligente(ev, contexto, manual=False)
                if not tit:
                    tit = chronicle.titular(ev, contexto)
                self.store.poner_titular(fila_id, tit)
                continue
            except queue.Empty:
                pass
            if self.tick_seconds <= 0:
                continue

            # Enriquecer próximo capítulo de arcos narrativos activos con IA híbrida
            if self.ai.modo != "procedural" and self.ai.enriquecer_arcos:
                snap_arc = self.snapshot()
                for arco in list(self.mundo.event_engine.arcos):
                    clave = f"{arco.id}:{arco.etapa}"
                    if (
                        arco.estado == "activo"
                        and clave not in self._arcos_enriquecidos
                        and arco.proximo_tick - self.mundo.tick <= 4
                    ):
                        self._arcos_enriquecidos.add(clave)
                        rama = "climax" if arco.etapa + 1 >= arco.max_etapas else ("absurdo" if self.mundo.caos > 0.65 else "giro inesperado")
                        cap, _ = self.ai.narrar_capitulo_arco(arco, rama, snap_arc, manual=False)
                        if cap:
                            self.encolar("__capitulo_arco__", {"arco_id": arco.id, "capitulo": cap})
                        if len(self._arcos_enriquecidos) > 120:
                            self._arcos_enriquecidos.clear()
                        break

            if self.mundo.tick - self._ultimo_demiurgo >= cfg.DEMIURGO_CADA:
                self._ultimo_demiurgo = self.mundo.tick
                self._turno_demiurgo()
            elif self.mundo.tick - self._ultimo_llm_blueprint >= max(16, cfg.DEMIURGO_CADA):
                self._ultimo_llm_blueprint = self.mundo.tick
                snap_cur = self.snapshot()
                bp, prov = self.ai.inventar_blueprint(snap_cur, self.mundo.anio, manual=False)
                if bp:
                    self.encolar("__inyectar_bp__", {"bp": bp, "proveedor": prov, "disparar": True})
                elif self.ai.modo == "local":
                    bp_loc = self.mundo.event_engine.forjar_con_llm(snap_cur, self.mundo.anio)
                    if bp_loc:
                        self.encolar("__inyectar_bp__", {"bp": bp_loc, "proveedor": "ollama", "disparar": True})

    def arrancar(self) -> None:
        for objetivo in (self.bucle_sim, self.bucle_llm):
            t = threading.Thread(target=objetivo, daemon=True, name=objetivo.__name__)
            t.start()
            self.hilos.append(t)
        quantum_oracle.actualizar_snap(self.mundo.to_dict())
        quantum_oracle.arrancar()
        if not self.telegram.dry_run and self.tunel.debe_autoarrancar():
            threading.Thread(
                target=lambda: self.tunel.iniciar(registrar_en_tg=True),
                daemon=True,
                name="webapp-autostart",
            ).start()

    def cambiar_ritmo(self, segundos: float) -> float:
        segundos = max(cfg.RITMO_MIN, min(cfg.RITMO_MAX, float(segundos)))
        self.tick_seconds = segundos
        self.store.guardar_ajuste("tick_seconds", segundos)
        self._despertar.set()
        return segundos

    def parar(self) -> None:
        self._parar.set()
        self._despertar.set()
        for t in self.hilos:
            t.join(timeout=5)
        try:
            self.tunel.detener(desactivar_autostart=False)
        except Exception:
            pass


def _biografia_procedural(ficha: dict[str, Any]) -> str:
    """Fallback literario en español cuando no hay API externa disponible."""
    nom = ficha.get("nombre", "Un ciudadano")
    cat = ficha.get("categoria", "Ciudadano")
    oficio = ficha.get("oficio") or ""
    ciudad = ficha.get("ciudad") or "el continente"
    faccion = ficha.get("faccion") or ""
    rasgos = ficha.get("rasgos") or []
    reliquia = ficha.get("reliquia") or ""
    gesta = ficha.get("gesta") or ""
    mandato = ficha.get("mandato") or ""
    memorias = ficha.get("memorias") or []

    partes: list[str] = []
    if gesta:
        partes.append(f"{nom} ({cat}) dejó su marca en el año {ficha.get('anio', 0)}: {gesta}")
    elif mandato:
        partes.append(f"{nom} ejerció como {oficio or 'gobernante'} y {mandato}.")
    else:
        desc_rasgos = f", de temple {' y '.join(rasgos[:2])}," if rasgos else ""
        desc_fac = f" bajo las filas de {faccion}" if faccion else ""
        partes.append(
            f"{nom} es {oficio or 'habitante'} de {ciudad}{desc_rasgos}{desc_fac} ({ficha.get('edad', 0)} años)."
        )
    if reliquia:
        partes.append(f"Custodia la reliquia «{reliquia}», símbolo de su prestigio entre los suyos.")
    if ficha.get("conocimiento") and float(ficha["conocimiento"]) >= 500:
        partes.append(f"Acumula {round(float(ficha['conocimiento']), 1)} puntos de saber en la {ficha.get('era', 'era actual')}.")
    elif ficha.get("riqueza") and float(ficha["riqueza"]) >= 250:
        partes.append(f"Su fortuna personal ({round(float(ficha['riqueza']), 1)}) lo sitúa entre los pilares comerciales de su tiempo.")
    if memorias:
        partes.append(f"En su memoria perdura: «{memorias[-1]}».")
    return " ".join(partes)


def _construir_salon_personajes(mundo: Mundo, store: Store) -> dict[str, Any]:
    """Arma el Salón de Personajes con protagonistas vivos, leyendas, dinastías y linajes."""
    bios = store.listar_biografias()
    vivos = mundo.vivos

    def _pack_vivo(a: Any, categoria: str, insignia: str) -> dict[str, Any]:
        clave = f"vivo:{a.id}"
        b = bios.get(clave)
        return {
            "clave": clave,
            "tipo": "vivo",
            "id": a.id,
            "nombre": f"{a.nombre} {a.linaje}".strip(),
            "linaje": a.linaje,
            "oficio": a.oficio,
            "ciudad": a.ciudad,
            "faccion": a.faccion,
            "edad": a.edad,
            "conocimiento": round(a.conocimiento, 1),
            "riqueza": round(a.riqueza, 1),
            "rasgos": list(a.rasgos[:3]),
            "leyenda": a.leyenda,
            "reliquia": a.reliquia,
            "memorias": list(a.memorias[-5:]),
            "categoria": categoria,
            "insignia": insignia,
            "es_lider": a.id == mundo.lider_id,
            "x": round(a.x, 2),
            "y": round(a.y, 2),
            "bio": b["texto"] if b else "",
            "bio_prov": b["proveedor"] if b else "",
        }

    notables: list[dict[str, Any]] = []
    vistos: set[int] = set()

    def _add(a: Any, cat: str, ins: str) -> None:
        if a and a.id not in vistos:
            vistos.add(a.id)
            notables.append(_pack_vivo(a, cat, ins))

    lider = mundo.lider
    if lider:
        _add(lider, "Gobernante actual", "👑")
    for a in sorted([x for x in vivos if x.leyenda], key=lambda x: -x.edad)[:4]:
        _add(a, f"Leyenda ({a.leyenda})", "⭐")
    for a in sorted([x for x in vivos if x.reliquia], key=lambda x: -x.edad)[:4]:
        _add(a, "Portador de reliquia", "🏺")
    for a in sorted(vivos, key=lambda x: -x.conocimiento)[:3]:
        _add(a, "Gran Sabio", "📚")
    for a in sorted(vivos, key=lambda x: -x.riqueza)[:2]:
        _add(a, "Magnate", "🪙")
    for a in sorted(vivos, key=lambda x: -x.edad)[:2]:
        _add(a, "Decano", "🕰")

    leyendas_out = []
    for idx, l in enumerate(reversed(mundo.leyendas[-40:])):
        clave = f"leyenda:{l.get('anio', 0)}:{l.get('nombre', idx)}"
        b = bios.get(clave)
        leyendas_out.append({
            "clave": clave,
            "tipo": "leyenda",
            "nombre": l.get("nombre", ""),
            "titulo": l.get("titulo", ""),
            "clase": l.get("clase", ""),
            "icono": l.get("icono", "⭐"),
            "anio": l.get("anio", 0),
            "gesta": l.get("gesta", ""),
            "bio": b["texto"] if b else "",
            "bio_prov": b["proveedor"] if b else "",
        })

    mandatos_out = []
    record_anios = max((int(m.get("anios", 0)) for m in mundo.lideres), default=0)
    for idx, m in enumerate(reversed(mundo.lideres[-30:])):
        clave = f"lider:{m.get('desde', 0)}:{m.get('nombre', idx)}"
        b = bios.get(clave)
        mandatos_out.append({
            "clave": clave,
            "tipo": "lider",
            "nombre": m.get("nombre", ""),
            "oficio": m.get("oficio", ""),
            "leyenda": m.get("leyenda", ""),
            "desde": m.get("desde", 0),
            "anios": int(m.get("anios", 0)),
            "fin": m.get("fin", ""),
            "es_record": record_anios > 0 and int(m.get("anios", 0)) == record_anios,
            "bio": b["texto"] if b else "",
            "bio_prov": b["proveedor"] if b else "",
        })

    linajes_c: dict[str, int] = {}
    ciudades_c: dict[str, int] = {}
    for a in vivos:
        linajes_c[a.linaje or "Sin linaje"] = linajes_c.get(a.linaje or "Sin linaje", 0) + 1
        ciudades_c[a.ciudad or "Nómada"] = ciudades_c.get(a.ciudad or "Nómada", 0) + 1

    return {
        "anio": mundo.anio,
        "era": mundo.era,
        "total_vivos": len(vivos),
        "vivos_notables": notables[:16],
        "leyendas": leyendas_out,
        "mandatos": mandatos_out,
        "linajes": sorted(
            [{"nombre": k, "miembros": v} for k, v in linajes_c.items()],
            key=lambda x: -x["miembros"],
        )[:12],
        "ciudades_pob": sorted(
            [{"nombre": k, "habitantes": v} for k, v in ciudades_c.items()],
            key=lambda x: -x["habitantes"],
        ),
    }


def _construir_ficha_personaje(mundo: Mundo, tipo: str, body: dict[str, Any]) -> dict[str, Any] | None:
    if tipo == "vivo":
        aid = int(body.get("id") or 0)
        a = next((x for x in mundo.agentes if x.id == aid), None)
        if not a:
            return None
        mandato = ""
        if a.id == mundo.lider_id:
            anios_m = max(0, (mundo.tick - a.lidero_desde) // cfg.DAYS_PER_YEAR)
            mandato = f"gobernante actual desde hace {anios_m} años"
        return {
            "nombre": f"{a.nombre} {a.linaje}".strip(),
            "categoria": "Gobernante actual" if a.id == mundo.lider_id else (f"Leyenda ({a.leyenda})" if a.leyenda else "Ciudadano notable"),
            "era": mundo.era,
            "anio": mundo.anio,
            "oficio": a.oficio,
            "ciudad": a.ciudad,
            "faccion": a.faccion,
            "edad": a.edad,
            "rasgos": list(a.rasgos),
            "reliquia": a.reliquia,
            "conocimiento": round(a.conocimiento, 1),
            "riqueza": round(a.riqueza, 1),
            "mandato": mandato,
            "memorias": list(a.memorias[-6:]),
        }
    if tipo == "leyenda":
        nombre = str(body.get("nombre") or "")
        anio = int(body.get("anio") or 0)
        ley = next((l for l in mundo.leyendas if l.get("nombre") == nombre and int(l.get("anio", 0)) == anio), None)
        if not ley:
            ley = next((l for l in mundo.leyendas if l.get("nombre") == nombre), None)
        if not ley:
            return None
        return {
            "nombre": f"{ley.get('nombre', '')} {ley.get('titulo', '')}".strip(),
            "categoria": f"Leyenda histórica ({ley.get('clase', '')})",
            "era": mundo.era,
            "anio": ley.get("anio", 0),
            "gesta": ley.get("gesta", ""),
        }
    if tipo == "lider":
        nombre = str(body.get("nombre") or "")
        desde = int(body.get("desde") or 0)
        m = next((x for x in mundo.lideres if x.get("nombre") == nombre and int(x.get("desde", 0)) == desde), None)
        if not m:
            m = next((x for x in mundo.lideres if x.get("nombre") == nombre), None)
        if not m:
            return None
        return {
            "nombre": m.get("nombre", ""),
            "categoria": "Gobernante histórico",
            "era": mundo.era,
            "anio": m.get("desde", 0),
            "oficio": m.get("oficio", ""),
            "mandato": f"gobernó {m.get('anios', 0)} años desde el año {m.get('desde', 0)} hasta que {m.get('fin', 'dejó el cargo')}",
        }
    return None


SIM: Simulacion | None = None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def handle(self) -> None:
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            pass

    def log_message(self, *_args):
        pass

    def _responder(self, code: int, cuerpo: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, obj: Any, code: int = 200) -> None:
        self._responder(
            code,
            json.dumps(obj, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def _leer_raw_body(self, max_bytes: int = 20 * 1024 * 1024) -> bytes:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > max_bytes:
            return b""
        return self.rfile.read(length)

    def _leer_json_body(self) -> dict[str, Any]:
        raw = self._leer_raw_body(65536)
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _parse_params(self) -> tuple[str, dict[str, str]]:
        ruta, _, query = self.path.partition("?")
        qs = urllib.parse.parse_qs(query, keep_blank_values=True)
        return ruta, {k: v[0] for k, v in qs.items()}

    def do_POST(self) -> None:  # noqa: N802
        ruta, params = self._parse_params()

        if ruta == "/api/backup/import":
            raw = self._leer_raw_body(25 * 1024 * 1024)
            if not raw:
                self._json({"ok": False, "error": "archivo vacío o demasiado grande"}, 400)
                return
            ctype = (self.headers.get("Content-Type") or "").lower()
            if "application/json" in ctype:
                try:
                    j = json.loads(raw.decode("utf-8"))
                    b64 = str(j.get("bundle_b64") or "")
                    if not b64:
                        raise ValueError("falta bundle_b64")
                    raw = base64.b64decode(b64)
                except Exception as e:
                    self._json({"ok": False, "error": f"JSON inválido: {e}"}, 400)
                    return
            try:
                with SIM._lock:
                    nuevo_mundo, meta = persistence.importar_bundle_bytes(
                        raw, SIM.store, SIM.historia, directorio=SIM.backup_dir
                    )
                    SIM.mundo = nuevo_mundo
                    SIM._era_previa = nuevo_mundo.era
                    SIM._siglo_previo = nuevo_mundo.anio // 100
                    SIM._ultimo_anio_backup = int(nuevo_mundo.anio)
                    snap_new = nuevo_mundo.snapshot()
                    SIM._snapshot = snap_new
                SIM._emitir(snap_new)
                quantum_oracle.actualizar_snap(nuevo_mundo.to_dict())
                self._json(meta)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 400)
            return

        body = self._leer_json_body()

        if ruta == "/api/backup/now":
            try:
                with SIM._lock:
                    meta = persistence.guardar_backup_automatico(
                        SIM.mundo, SIM.store, SIM.historia, directorio=SIM.backup_dir
                    )
                self._json({"ok": True, **meta})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
            return

        if ruta == "/api/telegram/menu":
            dry = bool(SIM.telegram.dry_run or body.get("dry_run"))
            accion = str(body.get("accion") or "").strip()
            cid = body.get("chat_id") or None
            mid = body.get("message_id") or None
            try:
                if accion:
                    res = tg_menu.ejecutar_accion(accion, chat_id=cid, message_id=mid, send=True, dry_run=dry)
                else:
                    vista = str(body.get("vista") or "home")
                    enviar_dock = bool(body.get("enviar_dock", True))
                    res = tg_menu.enviar_menu_completo(chat_id=cid, vista=vista, enviar_dock=enviar_dock, dry_run=dry)
                self._json(res, 200 if res.get("ok") else 500)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
            return

        if ruta == "/api/tg/auth":
            init_data = str(body.get("initData") or body.get("init_data") or "").strip()
            client_ip = (self.client_address[0] if self.client_address else "")
            if not init_data and client_ip in ("127.0.0.1", "::1"):
                self._json({"ok": True, "modo": "local_preview"})
                return
            tok, _, _ = _cargar_credenciales_tg()
            res_auth = tg_webapp.validar_init_data(init_data, tok)
            if not res_auth:
                self._json({"ok": False, "error": "initData inválido o expirado"}, 403)
                return
            self._json(res_auth)
            return

        if ruta == "/api/tg/webapp/tunnel":
            accion = str(body.get("accion") or params.get("accion") or "").lower()
            if accion == "start":
                self._json(SIM.tunel.iniciar(registrar_en_tg=bool(body.get("registrar_menu", True))))
            elif accion == "stop":
                self._json(SIM.tunel.detener())
            else:
                self._json(SIM.tunel.estado())
            return

        if ruta == "/api/events/trigger":
            dom = body.get("dominio") or params.get("dominio") or None
            absurdo = bool(body.get("absurdo") or params.get("absurdo") == "1")
            arco = bool(body.get("arco") or params.get("arco") == "1")
            bx = body.get("x")
            by = body.get("y")
            x = float(bx) if bx is not None else None
            y = float(by) if by is not None else None
            ok = SIM.encolar("__evento__", {"dominio": dom, "absurdo": absurdo, "arco": arco, "x": x, "y": y})
            self._json({"ok": ok, "dominio": dom, "absurdo": absurdo, "arco": arco, "x": x, "y": y})
            return

        if ruta == "/api/ai/config":
            est = SIM.ai.actualizar_config(body)
            self._json(est)
            return

        if ruta == "/api/ai/invent":
            absurdo = bool(body.get("absurdo") or params.get("absurdo") == "1")
            arco = bool(body.get("arco") or params.get("arco") == "1")
            bx = body.get("x")
            by = body.get("y")
            x = float(bx) if bx is not None else None
            y = float(by) if by is not None else None
            zona = (x, y) if (x is not None and y is not None) else None
            snap = SIM.snapshot()
            bp, prov = SIM.ai.inventar_blueprint(
                snap, int(snap.get("anio", 0)), forzar_absurdo=absurdo, zona=zona, manual=True
            )
            if bp is not None:
                SIM.encolar("__inyectar_bp__", {"bp": bp, "proveedor": prov, "disparar": True, "x": x, "y": y, "arco": arco})
                self._json({
                    "ok": True, "proveedor": prov, "modo": SIM.ai.modo,
                    "blueprint": bp.to_dict(), "latencia_ms": SIM.ai.ultima_latencia_ms,
                })
            else:
                # Fallback inmediato al motor evolutivo procedural para nunca fallar al usuario
                SIM.encolar("__mutar__", {"modo": "auto"})
                self._json({
                    "ok": True, "proveedor": "procedural", "modo": SIM.ai.modo,
                    "mensaje": "API en pausa/modo procedural: el mundo mutó un evento localmente.",
                })
            return

        if ruta == "/api/events/mutate":
            modo = str(body.get("modo") or params.get("modo") or "auto")
            ok = SIM.encolar("__mutar__", {"modo": modo})
            self._json({"ok": ok, "modo": modo})
            return

        if ruta == "/api/world/chaos":
            val = body.get("valor", params.get("valor", 0.5))
            ok = SIM.encolar("__caos__", {"valor": val})
            self._json({"ok": ok, "valor": float(val)})
            return

        if ruta == "/api/world/visitor":
            arq = str(body.get("arquetipo") or params.get("arquetipo") or "")
            ok = SIM.encolar("__visitante__", {"arquetipo": arq})
            self._json({"ok": ok, "arquetipo": arq or "aleatorio"})
            return

        if ruta == "/api/world/disaster":
            tipo = str(body.get("tipo") or params.get("tipo") or "")
            ok = SIM.encolar("__desastre__", {"tipo": tipo})
            self._json({"ok": ok, "tipo": tipo or "aleatorio"})
            return

        if ruta == "/api/world/reset":
            ok = SIM.encolar("__reset__", {})
            self._json({"ok": ok, "mensaje": "Nuevo génesis no-determinista iniciado."})
            return

        if ruta == "/api/characters/bio":
            clave = str(body.get("clave") or "").strip()
            tipo = str(body.get("tipo") or "vivo").strip()
            regenerar = bool(body.get("regenerar"))
            if not clave:
                self._json({"error": "falta clave"}, 400)
                return
            if not regenerar:
                prev = SIM.store.leer_biografia(clave)
                if prev:
                    self._json({
                        "ok": True, "clave": clave, "biografia": prev["texto"],
                        "proveedor": prev["proveedor"], "cacheado": True,
                    })
                    return
            ficha = _construir_ficha_personaje(SIM.mundo, tipo, body)
            if not ficha:
                self._json({"error": "personaje no encontrado"}, 404)
                return
            bio, prov = SIM.ai.biografia_personaje(ficha, manual=True)
            if not bio:
                bio = _biografia_procedural(ficha)
                prov = "archivo"
            SIM.store.guardar_biografia(clave, ficha.get("nombre", clave), bio, prov, SIM.mundo.anio)
            self._json({
                "ok": True, "clave": clave, "biografia": bio,
                "proveedor": prov, "cacheado": False,
            })
            return

        if ruta == "/api/telegram/config":
            est = SIM.telegram.actualizar_config(body)
            self._json(est)
            return

        if ruta == "/api/history/narrate":
            clave = str(body.get("clave") or "global").strip()
            regenerar = bool(body.get("regenerar"))
            if clave == "global":
                prev = SIM.store.leer_ajuste("historia_sintesis_global", None)
                if not regenerar and isinstance(prev, dict) and prev.get("texto") and abs(SIM.mundo.anio - int(prev.get("anio", 0))) < 50:
                    self._json({"ok": True, "clave": "global", "texto": prev["texto"], "proveedor": prev.get("proveedor", "archivo"), "cacheado": True})
                    return
                res_h = history_book.construir_resumen_hasta_hoy(SIM.mundo, SIM.store, SIM.historia, quantum_oracle.causalidad())
                ctx = history_book.contexto_sintesis_global(res_h)
                txt, prov = SIM.ai.resumen_global_historia(ctx, manual=True)
                if not txt:
                    txt = chronicle.resumen_ejecutivo(SIM.snapshot())
                    prov = "archivo"
                SIM.store.guardar_ajuste("historia_sintesis_global", {"texto": txt, "proveedor": prov, "anio": SIM.mundo.anio})
                self._json({"ok": True, "clave": "global", "texto": txt, "proveedor": prov, "cacheado": False})
                return
            cap = SIM.store.leer_capitulo(clave)
            if not cap:
                history_book.sincronizar_capitulos(SIM.mundo, SIM.store, SIM.historia)
                cap = SIM.store.leer_capitulo(clave)
            if not cap:
                self._json({"error": "capítulo no encontrado"}, 404)
                return
            if not regenerar and cap.get("narrativa"):
                self._json({"ok": True, "clave": clave, "texto": cap["narrativa"], "proveedor": cap.get("proveedor", "archivo"), "cacheado": True})
                return
            cap_obj = dict(cap)
            try:
                cap_obj["datos"] = json.loads(cap.get("datos_json") or "{}")
            except Exception:
                cap_obj["datos"] = {}
            rel, prov = SIM.ai.narrar_capitulo_historia(cap_obj, manual=True)
            if not rel:
                rel = history_book.narrativa_procedural_capitulo(cap_obj)
                prov = "archivo"
            SIM.store.guardar_capitulo(
                clave=cap["clave"], siglo=cap["siglo"], anio_ini=cap["anio_ini"], anio_fin=cap["anio_fin"],
                era=cap["era"], titulo=cap["titulo"], resumen=cap["resumen"], datos_json=cap["datos_json"],
                cerrado=bool(cap["cerrado"]), narrativa=rel, proveedor=prov,
            )
            self._json({"ok": True, "clave": clave, "texto": rel, "proveedor": prov, "cacheado": False})
            return

        if ruta == "/api/telegram/send":
            tipo = str(body.get("tipo") or "parte")
            snap = SIM.snapshot()
            if tipo in ("parte", "boletin"):
                res_h = history_book.construir_resumen_hasta_hoy(SIM.mundo, SIM.store, SIM.historia, quantum_oracle.causalidad())
                txt = history_book.formatear_boletin_telegram_html(res_h)
                res = SIM.telegram.enviar_manual(
                    f"Boletín de Mundo Ranuk · Año {snap['anio']}", txt,
                    categoria="historia", tick=snap["tick"], anio=snap["anio"], importancia=92,
                )
            elif tipo == "linea_tiempo":
                txt = history_book.construir_reporte_linea_tiempo(SIM.mundo, SIM.store, SIM.historia)
                res = SIM.telegram.enviar_manual(
                    f"Línea de Tiempo · Año {snap['anio']}", txt,
                    categoria="historia", tick=snap["tick"], anio=snap["anio"], importancia=94,
                )
            elif tipo == "milenio":
                txt = history_book.construir_reporte_milenio(SIM.mundo, SIM.store, SIM.historia, ai=SIM.ai)
                res = SIM.telegram.enviar_manual(
                    f"Últimos 1,000 años · Año {snap['anio']}", txt,
                    categoria="historia", tick=snap["tick"], anio=snap["anio"], importancia=94,
                )
            elif tipo == "autoridad":
                txt = history_book.construir_reporte_autoridad(SIM.mundo, SIM.store)
                res = SIM.telegram.enviar_manual(
                    f"Máxima Autoridad · Año {snap['anio']}", txt,
                    categoria="politica", tick=snap["tick"], anio=snap["anio"], importancia=92,
                )
            elif tipo == "lugares":
                txt = history_book.construir_reporte_lugares(SIM.mundo)
                res = SIM.telegram.enviar_manual(
                    f"Estado por Lugar · Año {snap['anio']}", txt,
                    categoria="historia", tick=snap["tick"], anio=snap["anio"], importancia=92,
                )
            elif tipo == "dossier":
                msgs = history_book.construir_dossier_completo(SIM.mundo, SIM.store, SIM.historia, ai=SIM.ai)
                oks = []
                for idx_m, m_html in enumerate(msgs, 1):
                    r_m = SIM.telegram.enviar_manual(
                        f"Dossier Milenario ({idx_m}/{len(msgs)}) · Año {snap['anio']}", m_html,
                        categoria="historia", tick=snap["tick"], anio=snap["anio"], importancia=95,
                    )
                    oks.append(bool(r_m.get("ok")))
                    if idx_m < len(msgs):
                        time.sleep(0.35)
                res = {"ok": all(oks), "enviados": sum(oks), "total": len(msgs)}
            elif tipo == "test":
                txt = (
                    f"🔔 <b>Prueba de enlace — Mundo Ranuk v4</b>\n"
                    f"<i>{snap['era']} · Año {snap['anio']} · {snap['poblacion']} habitantes · Caos {int(snap['caos']*100)}%</i>\n"
                    f"El apartado de Telegram está conectado correctamente."
                )
                res = SIM.telegram.enviar_manual(
                    "Prueba de conexión Telegram", txt,
                    categoria="historia", tick=snap["tick"], anio=snap["anio"], importancia=80,
                )
            else:
                ev = {
                    "titular": body.get("titular") or "Despacho desde Mundo Ranuk",
                    "texto": body.get("texto") or chronicle.resumen_ejecutivo(snap),
                    "dominio": body.get("categoria") or "historia",
                    "anio": snap["anio"],
                    "importancia": int(body.get("importancia", 85)),
                    "logica": body.get("logica") or "",
                }
                msg_html = SIM.telegram.formatear_evento_html(ev, snap)
                res = SIM.telegram.enviar_manual(
                    ev["titular"], msg_html,
                    categoria=ev["dominio"], tick=snap["tick"], anio=snap["anio"], importancia=ev["importancia"],
                )
            self._json(res)
            return

        self._json({"error": "endpoint POST desconocido"}, 404)

    def do_GET(self) -> None:  # noqa: N802
        ruta, params = self._parse_params()

        if ruta in ("/", "/index.html"):
            try:
                with open(os.path.join(STATIC, "index.html"), "rb") as f:
                    contenido = f.read()
                self._responder(200, contenido, "text/html; charset=utf-8")
            except OSError:
                self._responder(500, b"falta static/index.html", "text/plain")
            return

        if ruta in ("/historia", "/historia.html"):
            try:
                with open(os.path.join(STATIC, "historia.html"), "rb") as f:
                    contenido = f.read()
                self._responder(200, contenido, "text/html; charset=utf-8")
            except OSError:
                self._responder(500, b"falta static/historia.html", "text/plain")
            return

        if ruta in ("/miniapp", "/miniapp.html"):
            try:
                with open(os.path.join(STATIC, "miniapp.html"), "rb") as f:
                    contenido = f.read()
                self._responder(200, contenido, "text/html; charset=utf-8")
            except OSError:
                self._responder(500, b"falta static/miniapp.html", "text/plain")
            return

        if ruta == "/api/backup/status":
            self._json({
                "backups": persistence.listar_backups(SIM.backup_dir),
                "dir": SIM.backup_dir,
            })
            return

        if ruta == "/api/backup/export":
            with SIM._lock:
                gz_bytes, meta = persistence.exportar_bundle_bytes(SIM.mundo, SIM.store, SIM.historia)
            fname = f"Mundo_Ranuk_Anio_{meta['anio']}.ranukworld.json.gz"
            self.send_response(200)
            self.send_header("Content-Type", "application/gzip")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("X-Ranuk-SHA256", str(meta.get("sha256", "")))
            self.send_header("Content-Length", str(len(gz_bytes)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(gz_bytes)
            return

        if ruta == "/api/tg/webapp/status":
            self._json(SIM.tunel.estado())
            return

        if ruta == "/api/history/book":
            q = quantum_oracle.causalidad()
            q["predicciones"] = quantum_oracle.predicciones()
            self._json(history_book.construir_resumen_hasta_hoy(SIM.mundo, SIM.store, SIM.historia, q))
            return

        if ruta == "/api/history/export.md":
            res_h = history_book.construir_resumen_hasta_hoy(SIM.mundo, SIM.store, SIM.historia, quantum_oracle.causalidad())
            md = history_book.exportar_markdown(res_h).encode("utf-8")
            fname = f"Archivo_Historia_Mundo_Ranuk_Anio_{res_h['anio']}.md"
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("Content-Length", str(len(md)))
            self.end_headers()
            self.wfile.write(md)
            return

        if ruta == "/healthz":
            snap = SIM.snapshot() if SIM else {"tick": 0}
            self._json({"ok": True, "version": 4, "tick": snap.get("tick", 0), "determinista": snap.get("determinista", False)})
            return

        if ruta == "/api/underground":
            self._json(_underground.mapa_visible_para_cliente(SIM.mundo))
            return

        if ruta == "/api/state":
            snap = SIM.snapshot()
            quantum = quantum_oracle.causalidad()
            quantum["predicciones"] = quantum_oracle.predicciones()
            self._json({
                "snapshot": snap,
                "quantum": quantum,
                "resumen": chronicle.resumen_ejecutivo(snap),
                "mapa": SIM.mundo.mapa,
                "elevacion": SIM.mundo.elevacion,
                "biomas": SIM.mundo.biomas,
                "rios": SIM.mundo.rios,
                "fertilidad": SIM.mundo.fertilidad,
                "minerales_mapa": getattr(SIM.mundo, "minerales_mapa", {}),
                "subsuelo": _underground.mapa_visible_para_cliente(SIM.mundo),
                "dominios": DOMINIOS,
                "ancho": cfg.MAP_W,
                "alto": cfg.MAP_H,
                "tick_segundos": SIM.tick_seconds,
                "anios_por_dia": round(cfg.anios_por_dia(SIM.tick_seconds)),
                "dios": cfg.DIOS,
                "soberana": cfg.SOBERANA,
                "coste_usd": 0.0,
                "llamadas_cloud": chronicle.LLAMADAS_CLOUD,
                "modelo_narrador": cfg.MODEL_NARRADOR,
                "modelo_demiurgo": cfg.MODEL_DEMIURGO,
                "telegram": SIM.telegram.estado(),
                "ai": SIM.ai.estado(),
            })
            return

        if ruta == "/api/ai/status":
            self._json(SIM.ai.estado())
            return

        if ruta == "/api/events/catalog":
            bps = [bp.to_dict() for bp in SIM.mundo.event_engine.blueprints.values()]
            inventados = [b for b in bps if b.get("generacion", 0) > 0]
            self._json({
                "dominios": DOMINIOS,
                "combinaciones_teoricas": combinaciones_teoricas(),
                "total_blueprints": len(bps),
                "total_inventados": SIM.mundo.event_engine.eventos_inventados_total,
                "inventados": sorted(inventados, key=lambda b: -b.get("creado_en_anio", 0)),
                "semilla_count": len(bps) - len(inventados),
            })
            return

        if ruta == "/api/events/trigger":
            dom = params.get("dominio") or None
            absurdo = params.get("absurdo") == "1"
            arco = params.get("arco") == "1"
            ok = SIM.encolar("__evento__", {"dominio": dom, "absurdo": absurdo, "arco": arco})
            self._json({"ok": ok, "dominio": dom, "absurdo": absurdo, "arco": arco})
            return

        if ruta == "/api/events/mutate":
            modo = params.get("modo", "auto")
            ok = SIM.encolar("__mutar__", {"modo": modo})
            self._json({"ok": ok, "modo": modo})
            return

        if ruta == "/api/arcs":
            snap = SIM.snapshot()
            self._json({
                "activos": snap.get("arcos", []),
                "resueltos": snap.get("arcos_resueltos", []),
            })
            return

        if ruta == "/api/world/chaos":
            if "valor" in params:
                SIM.encolar("__caos__", {"valor": params["valor"]})
            self._json({"caos": SIM.snapshot().get("caos", 0.5)})
            return

        if ruta == "/api/agent":
            aid = int(params.get("id", "0"))
            ag = next((a for a in SIM.mundo.agentes if a.id == aid), None)
            if not ag:
                self._json({"error": "agente no encontrado"}, 404)
                return
            self._json({
                "id": ag.id, "nombre": ag.nombre, "linaje": ag.linaje, "ciudad": ag.ciudad,
                "edad": ag.edad, "oficio": ag.oficio, "faccion": ag.faccion,
                "energia": round(ag.energia, 1), "salud": round(ag.salud, 1),
                "felicidad": round(ag.felicidad, 1), "fe": round(ag.fe, 1),
                "ambicion": ag.ambicion, "curiosidad": ag.curiosidad,
                "excentricidad": round(ag.excentricidad, 1), "carisma": ag.carisma,
                "riqueza": ag.riqueza, "conocimiento": round(ag.conocimiento, 1),
                "intelecto": round(float(getattr(ag, "intelecto", 48.0)), 1),
                "nivel_cognitivo": getattr(ag, "nivel_cognitivo", "practico"),
                "accion": ag.accion, "estado_animo": ag.estado_animo,
                "pensamiento": ag.pensamiento, "rasgos": ag.rasgos,
                "leyenda": ag.leyenda, "reliquia": ag.reliquia,
                "relaciones": ag.relaciones, "memorias": ag.memorias,
            })
            return

        if ruta == "/api/characters":
            self._json(_construir_salon_personajes(SIM.mundo, SIM.store))
            return

        if ruta == "/api/telegram/status":
            self._json(SIM.telegram.estado())
            return

        if ruta == "/api/telegram/feed":
            limite = int(params.get("limite", "40"))
            self._json({
                "estado": SIM.telegram.estado(),
                "mensajes": SIM.telegram.historial(limite),
            })
            return

        if ruta == "/api/aprendizaje":
            self._json({
                "aprendido": SIM.libreta.aprendido(),
                "sesgos": SIM.libreta.sesgos(rsi=float(SIM.snapshot().get("rsi", 50.0))),
                "rsi": round(float(SIM.snapshot().get("rsi", 50.0)), 1),
                "estado_rsi": SIM.snapshot().get("estado_rsi", "equilibrado"),
                "resumen": SIM.libreta.resumen(),
            })
            return

        if ruta == "/api/hacedor":
            encoladas = SIM._turno_demiurgo()
            self._json({
                "acciones_encoladas": encoladas,
                "proximo_turno_en_ticks": max(0, cfg.DEMIURGO_CADA - (SIM.mundo.tick - SIM._ultimo_demiurgo)),
            })
            return

        if ruta == "/api/geo":
            tipo = params.get("tipo", "aleatorio")
            gx = float(params["x"]) if "x" in params else None
            gy = float(params["y"]) if "y" in params else None
            ok = SIM.encolar("__geologia__", {"tipo": tipo, "x": gx, "y": gy})
            self._json({"encolado": ok, "tipo": tipo, "x": gx, "y": gy, "se_aplica_en": "el próximo tick"})
            return

        if ruta == "/api/ley_cuantica":
            causal = quantum_oracle.causalidad()
            causa = (causal.get("causa_probable") or "equilibrio").lower()
            texto = f"Ranukita decreta equilibrio ante el pronóstico de {causa}"
            ok = SIM.encolar("promulgar_ley_avanzada", {"texto": texto, "sobre": "felicidad", "signo": "sube", "fuerza": 2})
            self._json({"encolada": ok, "causa": causa, "ley": texto})
            return

        if ruta == "/api/quantum":
            pred = quantum_oracle.predicciones()
            causal = quantum_oracle.causalidad()
            segs = quantum_oracle.segundos_desde_calculo()
            self._json({
                "predicciones": pred,
                "causa_probable": causal.get("causa_probable"),
                "causalidad": causal.get("causalidad"),
                "sesgos": quantum_oracle.sesgos_para_demiurgo(),
                "segundos_desde_calculo": round(segs, 1) if segs != float("inf") else None,
                "n_forks": quantum_oracle.n_forks,
                "pasos_por_fork": quantum_oracle.pasos_por_fork,
                "intervalo_segundos": quantum_oracle.intervalo,
            })
            return

        if ruta == "/api/ritmo":
            nombre = params.get("preset", "").lower()
            crudo = params.get("segundos")
            if nombre or crudo:
                if nombre in cfg.RITMOS:
                    segundos = cfg.RITMOS[nombre]
                else:
                    try:
                        segundos = float(crudo)
                    except (TypeError, ValueError):
                        self._json({"error": f"ritmo desconocido: {nombre or crudo}", "presets": cfg.RITMOS}, 400)
                        return
                segundos = SIM.cambiar_ritmo(segundos)
            else:
                segundos = SIM.tick_seconds
            self._json({
                "tick_segundos": segundos,
                "anios_por_dia": round(cfg.anios_por_dia(segundos)),
                "preset": next((k for k, v in cfg.RITMOS.items() if v == segundos), None),
                "presets": {k: round(cfg.anios_por_dia(v)) for k, v in cfg.RITMOS.items()},
            })
            return

        if ruta == "/api/informe":
            filas = SIM.historia.leer()
            res = stats.resumen_numerico(filas)
            texto_ia = ""
            proveedor_ia = ""
            if params.get("ia", "1") != "0" and res:
                ctx_txt = stats.contexto_para_modelo(res)
                if SIM.ai.modo == "hibrido":
                    texto_ia, proveedor_ia = SIM.ai.informe_inteligente(ctx_txt, manual=True)
                if not texto_ia:
                    texto_ia = chronicle.informe_sociedad(ctx_txt, timeout=14)
                    proveedor_ia = "ollama" if texto_ia else ""
            self._json({
                "resumen": res, "informe": texto_ia, "proveedor": proveedor_ia,
                "texto": chronicle.parte_estadistico(res, texto_ia),
            })
            return

        if ruta == "/api/historia":
            filas = SIM.historia.leer(int(params.get("limite", "2000")))
            self._json({"columnas": stats.COLUMNAS, "filas": stats.con_deltas(filas)})
            return

        if ruta == "/stats":
            try:
                with open(os.path.join(STATIC, "stats.html"), "rb") as f:
                    self._responder(200, f.read(), "text/html; charset=utf-8")
            except OSError:
                self._responder(500, b"falta static/stats.html", "text/plain")
            return

        if ruta == "/api/resumen":
            seccion = params.get("seccion", "resumen")
            snap = SIM.snapshot()
            eventos = [
                n for n in SIM.store.noticias(150)
                if chronicle.es_importante(n["tipo"], int(n.get("importancia", 0)))
            ]
            mensajes_dossier: list[str] = []
            if seccion == "linea_tiempo":
                texto_out = history_book.construir_reporte_linea_tiempo(SIM.mundo, SIM.store, SIM.historia)
            elif seccion == "milenio":
                texto_out = history_book.construir_reporte_milenio(SIM.mundo, SIM.store, SIM.historia, ai=SIM.ai)
            elif seccion == "autoridad":
                texto_out = history_book.construir_reporte_autoridad(SIM.mundo, SIM.store)
            elif seccion == "lugares":
                texto_out = history_book.construir_reporte_lugares(SIM.mundo)
            elif seccion == "dossier":
                mensajes_dossier = history_book.construir_dossier_completo(SIM.mundo, SIM.store, SIM.historia, ai=SIM.ai)
                texto_out = "\n\n────────────\n\n".join(mensajes_dossier)
            else:
                texto_out = chronicle.parte_del_dia(
                    snap, eventos, seccion,
                    {"aprendido": SIM.libreta.aprendido(), "resumen": SIM.libreta.resumen()},
                )
            resp_res: dict[str, Any] = {
                "seccion": seccion,
                "texto": texto_out,
                "resumen": chronicle.resumen_ejecutivo(snap),
                "importantes": eventos[:12],
                "ritmo": {
                    "tick_segundos": SIM.tick_seconds,
                    "anios_por_dia": round(cfg.anios_por_dia(SIM.tick_seconds)),
                },
                "snapshot": snap,
            }
            if mensajes_dossier:
                resp_res["mensajes"] = mensajes_dossier
            self._json(resp_res)
            return

        if ruta == "/api/news":
            desde = int(params.get("desde", "0"))
            limite = min(150, int(params.get("limite", "50")))
            min_imp = int(params.get("min_importancia", "0"))
            dom = params.get("dominio", "")
            self._json({
                "noticias": SIM.store.noticias(limite, desde, min_importancia=min_imp, dominio=dom),
                "resumen": chronicle.resumen_ejecutivo(SIM.snapshot()),
            })
            return

        if ruta == "/stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-transform")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            q = SIM.suscribir()
            try:
                self.wfile.write(b": conectado\n\n")
                self.wfile.flush()
                # Mandar snapshot actual de inmediato al conectar
                first = json.dumps(SIM.snapshot(), ensure_ascii=False)
                self.wfile.write(f"data: {first}\n\n".encode("utf-8"))
                self.wfile.flush()
                while not SIM._parar.is_set():
                    try:
                        snap = q.get(timeout=4.0)
                        payload = json.dumps(snap, ensure_ascii=False)
                        self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    except queue.Empty:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                SIM.desuscribir(q)
            return

        if ruta.startswith("/js/") or ruta.startswith("/static/") or ruta == "/index_2d.html":
            ruta_local = ruta[len("/static"):] if ruta.startswith("/static/") else ruta
            archivo = os.path.normpath(os.path.join(STATIC, ruta_local.lstrip("/")))
            if archivo.startswith(STATIC) and os.path.isfile(archivo):
                ext = os.path.splitext(archivo)[1]
                ctype = {
                    ".js": "application/javascript; charset=utf-8",
                    ".html": "text/html; charset=utf-8",
                    ".css": "text/css; charset=utf-8",
                    ".svg": "image/svg+xml",
                }.get(ext, "application/octet-stream")
                try:
                    with open(archivo, "rb") as f:
                        contenido = f.read()
                    self._responder(200, contenido, ctype)
                except OSError:
                    self._responder(500, b"error leyendo archivo", "text/plain")
                return

        self._responder(404, b"no existe", "text/plain")


class _QuietHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def handle_error(self, request, client_address) -> None:
        import sys
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


def crear_servidor(
    port: int | None = None,
    tick_seconds: float | None = None,
    db_path: str | None = None,
    tg_dry_run: bool = False,
) -> tuple[ThreadingHTTPServer, Simulacion]:
    global SIM
    SIM = Simulacion(Store(db_path), tick_seconds=tick_seconds, tg_dry_run=tg_dry_run)
    SIM.arrancar()
    httpd = _QuietHTTPServer((cfg.HOST, cfg.PORT if port is None else port), Handler)
    httpd.daemon_threads = True
    return httpd, SIM


def _instancia_unica() -> None:
    lock = os.path.expanduser("~/.ranukita/ranuk_world.pid")
    os.makedirs(os.path.dirname(lock), exist_ok=True)
    try:
        with open(lock) as f:
            viejo = int(f.read().strip())
        if viejo != os.getpid():
            os.kill(viejo, 15)
            for _ in range(30):
                time.sleep(0.2)
                try:
                    os.kill(viejo, 0)
                except OSError:
                    break
            else:
                os.kill(viejo, 9)
                time.sleep(0.3)
            print(f"[mundo] cerré instancia previa (pid {viejo}).", flush=True)
    except (OSError, ValueError):
        pass
    with open(lock, "w") as f:
        f.write(str(os.getpid()))


def main() -> None:
    _instancia_unica()
    httpd, sim = crear_servidor()
    host, port = httpd.server_address[0], httpd.server_address[1]
    origen = "génesis v4" if sim.arrancado_de_cero else f"retomado en tick {sim.mundo.tick}"
    print(f"[mundo] {cfg.SOBERANA} v4 despierta en http://{host}:{port} ({origen})")
    print(f"[mundo] entropía: {'NO-DETERMINISTA (CSPRNG)' if not sim.mundo.determinista else 'determinista'}")
    print(f"[mundo] narrador local: {cfg.MODEL_NARRADOR} · coste 0.00 USD")
    print(f"[mundo] {chronicle.resumen_ejecutivo(sim.snapshot())}", flush=True)

    def _apagar(*_):
        raise KeyboardInterrupt

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, _apagar)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        sim.parar()
        httpd.server_close()
        print("[mundo] estado guardado, hasta la próxima era", flush=True)


if __name__ == "__main__":
    main()
