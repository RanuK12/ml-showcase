"""CLI portátil para exportar, importar y reinstalar Mundo Ranuk en otro equipo.

Uso:
  python3 -m ranuk_world.migrate_pc --export [ruta_salida.ranukworld.json.gz]
  python3 -m ranuk_world.migrate_pc --import archivo.ranukworld.json.gz
  python3 -m ranuk_world.migrate_pc --install-launchd
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import config as cfg, persistence, stats
from .store import Store
from .world import Mundo


def _exportar(salida: str | None) -> int:
    store = Store()
    historia = stats.Historia()
    mundo = store.cargar_mundo()
    if mundo is None:
        print("Error: no hay mundo guardado en", cfg.DB_PATH, file=sys.stderr)
        return 1
    gz_bytes, meta = persistence.exportar_bundle_bytes(mundo, store, historia)
    destino = salida or f"Mundo_Ranuk_Anio_{meta['anio']}.ranukworld.json.gz"
    Path(destino).write_bytes(gz_bytes)
    print(f"OK exportado: {destino} ({meta['bytes_gz']} bytes, Año {meta['anio']}, {meta['capitulos']} capítulos, sha256={meta['sha256'][:12]}...)")
    store.cerrar()
    return 0


def _importar(archivo: str) -> int:
    ruta = Path(archivo)
    if not ruta.is_file():
        print("Error: no existe el archivo:", archivo, file=sys.stderr)
        return 1
    store = Store()
    historia = stats.Historia()
    mundo, meta = persistence.importar_bundle_bytes(ruta.read_bytes(), store, historia)
    print(f"OK importado: Año {meta['anio']} ({meta['era']}), {meta['capitulos_restaurados']} capítulos, {meta['biografias_restauradas']} biografías.")
    store.cerrar()
    return 0


def _instalar_launchd() -> int:
    home = Path.home()
    repo_root = str(Path(__file__).resolve().parent.parent)
    py_exec = sys.executable
    plist_path = home / "Library" / "LaunchAgents" / "dev.ranuk.world.plist"
    plist_path.parent.mkdir(parents=True, exist_ok=True)
    log_dir = home / ".ranukita" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    contenido = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>dev.ranuk.world</string>
    <key>ProgramArguments</key>
    <array>
        <string>{py_exec}</string>
        <string>-m</string>
        <string>ranuk_world.server</string>
    </array>
    <key>WorkingDirectory</key>
    <string>{repo_root}</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
        <key>PYTHONUNBUFFERED</key>
        <string>1</string>
        <key>PYTHONPATH</key>
        <string>{repo_root}</string>
        <key>RANUK_QUANTUM_POOL</key>
        <string>thread</string>
    </dict>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>{log_dir}/ranuk-world.out.log</string>
    <key>StandardErrorPath</key>
    <string>{log_dir}/ranuk-world.err.log</string>
</dict>
</plist>
"""
    plist_path.write_text(contenido, encoding="utf-8")
    print(f"OK plist generado: {plist_path}")
    print(f"Activá con: launchctl bootstrap gui/$(id -u) {plist_path}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Migración portable de Mundo Ranuk v5")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--export", nargs="?", const="", help="Exporta un bundle .ranukworld.json.gz")
    g.add_argument("--import", dest="imp", help="Importa un bundle .ranukworld.json.gz")
    g.add_argument("--install-launchd", action="store_true", help="Genera el LaunchAgent dev.ranuk.world.plist")
    args = ap.parse_args()
    if args.export is not None:
        return _exportar(args.export or None)
    if args.imp:
        return _importar(args.imp)
    return _instalar_launchd()


if __name__ == "__main__":
    raise SystemExit(main())
