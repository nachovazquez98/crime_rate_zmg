"""Genera los límites de estados y municipios que usa la sección Mapa (incidencia/catalogos/mapas/).

Fuente: INEGI, Marco Geoestadístico (servicio web de Áreas Geoestadísticas Municipales). Se ejecuta solo para
actualizar los límites, no al usar la aplicación. Requiere Node.js (usa mapshaper con npx).

    python herramientas/generar_mapas.py                 # descarga de INEGI en una carpeta temporal
    python herramientas/generar_mapas.py --entrada DIR   # guarda las descargas en DIR y reutiliza las que ya estén

Pasos: descarga los municipios de cada estado, simplifica la geometría conservando los límites compartidos
(mapshaper, 3 % de los vértices), calcula un punto interior de cada municipio (para ubicar las metrópolis),
obtiene los estados uniendo sus municipios y orienta los anillos como los espera d3 (exterior en sentido de
las manecillas del reloj).
"""
from __future__ import annotations

import argparse
import gzip
import json
import shutil
import subprocess
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

URL = "https://gaia.inegi.org.mx/wscatgeo/v2/geo/mgem/{cve:02d}"
SALIDA = Path(__file__).resolve().parents[1] / "incidencia" / "catalogos" / "mapas"
MAPSHAPER = ["npx", "--yes", "mapshaper@0.6"]
SIMPLIFICACION = "3%"


def _descargar_estado(carpeta: Path, cve: int) -> None:
    destino = carpeta / f"mgem_{cve:02d}.json"
    if destino.exists():
        return
    for intento in range(3):
        try:
            with urllib.request.urlopen(URL.format(cve=cve), timeout=900) as r:
                datos = r.read()
            json.loads(datos)  # verifica que la respuesta esté completa
            temporal = destino.with_suffix(".tmp")
            temporal.write_bytes(datos)
            temporal.replace(destino)
            print(f"estado {cve:02d}: {len(datos) / 1e6:.1f} MB", flush=True)
            return
        except (OSError, ValueError):
            if intento == 2:
                raise
            time.sleep(10)


def descargar(carpeta: Path) -> None:
    """Municipios de los 32 estados (unos 100 MB en total), cuatro descargas a la vez."""
    with ThreadPoolExecutor(max_workers=4) as grupo:
        list(grupo.map(lambda cve: _descargar_estado(carpeta, cve), range(1, 33)))


def mapshaper(*argumentos: str) -> None:
    subprocess.run([*MAPSHAPER, *argumentos], check=True)


def _area(anillo: list) -> float:
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(anillo, anillo[1:], strict=False)) / 2


def orientar(geometria: dict) -> dict:
    """Exterior en sentido horario y huecos en sentido contrario (convención de d3, que usa Vega)."""
    poligonos = [geometria["coordinates"]] if geometria["type"] == "Polygon" else geometria["coordinates"]
    for poligono in poligonos:
        for i, anillo in enumerate(poligono):
            if (_area(anillo) > 0) == (i == 0):
                anillo.reverse()
    return geometria


def guardar(origen: Path, destino: Path, propiedades) -> int:
    entidades = json.loads(origen.read_text())["features"]
    salida = [{"type": "Feature", "properties": propiedades(e["properties"]), "geometry": orientar(e["geometry"])}
              for e in entidades if e["geometry"]]
    texto = json.dumps({"type": "FeatureCollection", "features": salida}, separators=(",", ":"))
    with gzip.open(destino, "wt", encoding="utf-8", compresslevel=9) as f:
        f.write(texto)
    return len(salida)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--entrada", type=Path, help="carpeta para las descargas de INEGI (mgem_01.json …)")
    args = parser.parse_args()
    if shutil.which("npx") is None:
        raise SystemExit("Se requiere Node.js (npx) para ejecutar mapshaper.")
    with tempfile.TemporaryDirectory() as temporal:
        trabajo = Path(temporal)
        entrada = args.entrada or trabajo / "inegi"
        entrada.mkdir(parents=True, exist_ok=True)
        descargar(entrada)
        archivos = sorted(str(a) for a in entrada.glob("mgem_*.json"))
        if len(archivos) != 32:
            raise SystemExit(f"Se esperaban 32 archivos mgem_*.json y hay {len(archivos)}.")
        municipios, estados = trabajo / "municipios.json", trabajo / "estados.json"
        mapshaper("-i", *archivos, "combine-files", "-merge-layers", "force",
                  "-simplify", SIMPLIFICACION, "keep-shapes",
                  "-each", "cve_mun=+cvegeo, cve_ent=+cve_ent, x=+this.innerX.toFixed(4), y=+this.innerY.toFixed(4)",
                  "-filter-fields", "cve_mun,cve_ent,x,y", "-o", "format=geojson", "precision=0.001", str(municipios))
        mapshaper(str(municipios), "-dissolve", "cve_ent", "-simplify", "40%", "keep-shapes",
                  "-o", "format=geojson", "precision=0.001", str(estados))
        SALIDA.mkdir(parents=True, exist_ok=True)
        n_mun = guardar(municipios, SALIDA / "municipios.json.gz", lambda p: {
            "cve_mun": int(p["cve_mun"]), "cve_ent": int(p["cve_ent"]), "x": p["x"], "y": p["y"]})
        n_est = guardar(estados, SALIDA / "estados.json.gz", lambda p: {"cve_ent": int(p["cve_ent"])})
    print(f"{n_est} estados y {n_mun} municipios guardados en {SALIDA}")


if __name__ == "__main__":
    main()
