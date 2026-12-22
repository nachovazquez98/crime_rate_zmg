"""
Descarga y prepara los datos que usa la app, para todos los estados y municipios de México.

No hace falta descargar ningún zip a mano. Las fuentes son:

* SESNSP: cifras de incidencia delictiva municipal del fuero común (delitos).
  https://www.gob.mx/sesnsp/acciones-y-programas/datos-abiertos-de-incidencia-delictiva
  El SESNSP cambia los enlaces cada mes, así que se leen de esa página en cada revisión.
  Desde 2026 publica los datos con una metodología nueva (RNID) en un archivo aparte;
  aquí se unen ambas series y se guarda la fecha del cambio.
* CONAPO: reconstrucción y proyecciones de la población de los municipios de México
  1990-2040 (población a mitad de año), para calcular tasas por cada 100 mil habitantes.

El resultado queda en la carpeta data/ de la raíz del proyecto (o en la que indique la variable de
entorno INCIDENCIA_DATOS):

    delitos.parquet           fecha, cve_mun, id_delito, delitos (solo celdas con delitos > 0)
    catalogo_delitos.parquet  id_delito, bien_juridico, tipo, subtipo, modalidad y en qué
                              metodología aparece cada combinación
    municipios.parquet        cve_mun, cve_ent, entidad, municipio
    poblacion.parquet         cve_mun, anio, poblacion
    metadata.json             archivos usados, último mes con datos, fecha de descarga, etc.

Si la carpeta no tiene datos, primero se obtiene la copia de respaldo (URL_RESPALDO) y después se
consulta al SESNSP; solo se descarga y procesa lo que sea más reciente que esa copia.

Uso desde la terminal (en la raíz del proyecto):

    python -m incidencia              descarga solo si el SESNSP publicó algo nuevo
    python -m incidencia --forzar     vuelve a descargar todo
    python -m incidencia --revisar    solo indica si hay una versión nueva
    python -m incidencia --local Municipal-Delitos-2015-2025.zip RNID-Delitos_Municipal-2026.zip
                                      usa archivos del SESNSP ya descargados
    python -m incidencia --metropolis vuelve a generar el catálogo de metrópolis
    python -m incidencia --registrar docs/actualizaciones.md
                                      agrega la publicación de los datos actuales al registro
"""
from __future__ import annotations

import argparse
import codecs
import csv
import json
import os
import re
import struct
import sys
import tempfile
import unicodedata
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
from io import BufferedReader, BytesIO, RawIOBase, TextIOWrapper
from itertools import chain
from pathlib import Path
from typing import Callable, Iterator, Optional
from urllib.parse import parse_qsl, unquote, urlencode, urljoin, urlsplit, urlunsplit

import numpy as np
import pandas as pd
import requests

RAIZ = Path(__file__).resolve().parent.parent
DIR_DATOS = Path(os.environ.get("INCIDENCIA_DATOS") or RAIZ / "data").resolve()
ARCHIVO_DELITOS = DIR_DATOS / "delitos.parquet"
ARCHIVO_CATALOGO = DIR_DATOS / "catalogo_delitos.parquet"
ARCHIVO_MUNICIPIOS = DIR_DATOS / "municipios.parquet"
ARCHIVO_POBLACION = DIR_DATOS / "poblacion.parquet"
ARCHIVO_META = DIR_DATOS / "metadata.json"
VERSION_ESQUEMA = 1

# Copia de los datos ya procesados que publica cada día el flujo .github/workflows/datos.yml en el release
# «datos» del repositorio. Una instalación sin datos (por ejemplo, la aplicación recién reiniciada en
# Streamlit Community Cloud) parte de esa copia y después consulta al SESNSP; así sigue funcionando aunque
# el SESNSP cambie sus enlaces. La variable de entorno INCIDENCIA_RESPALDO cambia la dirección; vacía,
# desactiva la copia.
URL_RESPALDO = os.environ.get("INCIDENCIA_RESPALDO",
                              "https://github.com/nachovazquez98/crime_rate_zmg/releases/download/datos")

URL_SESNSP = "https://www.gob.mx/sesnsp/acciones-y-programas/datos-abiertos-de-incidencia-delictiva"
URL_CONAPO = "https://conapo.segob.gob.mx/work/models/CONAPO/pry23/DBMun/00_Republica_mexicana.zip"

# Delimitación oficial de las metrópolis de México 2020 (SEDATU, CONAPO, INEGI). No cambia hasta la
# siguiente delimitación, así que va incluida en el repositorio; se regenera con --metropolis.
ARCHIVO_METROPOLIS = Path(__file__).resolve().parent / "catalogos" / "metropolis_2020.csv"
# Equivalencias entre categorías de la metodología anterior y la RNID 2026 (ver docs/metodologia.md).
ARCHIVO_HOMOLOGACION = Path(__file__).resolve().parent / "catalogos" / "homologacion_delitos.csv"
URL_METROPOLIS = "https://www.datos.gob.mx/dataset/metropolis_mexico_2020"
_API_METROPOLIS = ("https://www.datos.gob.mx/api/3/action/datastore_search"
                   "?resource_id=e7284215-f596-4025-9b5d-67c12eb84a4f&limit=5000")

# La serie municipal con la clasificación actual empieza en 2015; los archivos
# anteriores (1997-2017, 2011-2017) usan otra clasificación y no se mezclan.
ANIO_INICIO = 2015

MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
         "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
_COL_MESES = [f"m{i:02d}" for i in range(1, 13)]
_CATEGORIAS = ["bien_juridico", "tipo", "subtipo", "modalidad"]
_COLUMNAS_SESNSP = ["anio", "cve_ent", "entidad", "cve_mun", "municipio", *_CATEGORIAS, *_COL_MESES]

_CABECERAS_HTTP = {"User-Agent": "Mozilla/5.0 (compatible; incidencia-delictiva-mx/2.0)"}

Progreso = Callable[[str, Optional[float]], None]


class ErrorDatos(RuntimeError):
    """Problema al descargar o leer los datos; el mensaje está pensado para mostrarse al usuario."""


@dataclass
class ArchivoSesnsp:
    titulo: str
    url: str
    anio_inicio: int = 0
    anio_fin: int = 0
    nombre: str = ""
    ruta_local: Optional[Path] = None


@dataclass
class _Lectura:
    archivo: ArchivoSesnsp
    largo: pd.DataFrame          # anio, mes, cve_mun, id_delito, delitos
    municipios: pd.DataFrame     # cve_mun, cve_ent, entidad, municipio
    combinaciones: set = field(default_factory=set)
    anios: list = field(default_factory=list)
    ultimo_mes: tuple = (0, 0)
    metodologia: str = ""


# ----------------------------------------------------------------------------- utilidades

def _normalizar(texto: str) -> str:
    """Minúsculas, sin acentos y con espacios simples, para comparar textos."""
    texto = unicodedata.normalize("NFKD", str(texto))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.lower().split())


def _sin_progreso(mensaje: str, fraccion: Optional[float] = None) -> None:
    pass


def _sesion() -> requests.Session:
    sesion = requests.Session()
    sesion.headers.update(_CABECERAS_HTTP)
    return sesion


def _guardar_atomico(escribir: Callable[[Path], None], destino: Path) -> Path:
    """Escribe a un archivo temporal junto al destino; el reemplazo se hace después."""
    temporal = destino.with_name(destino.name + ".tmp")
    escribir(temporal)
    return temporal


# ----------------------------------------------------------------------------- SESNSP: enlaces

class _LectorEnlaces(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.enlaces: list[tuple[str, str]] = []
        self._href: Optional[str] = None
        self._texto: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._texto = []

    def handle_data(self, data):
        if self._href is not None:
            self._texto.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.enlaces.append((self._href, " ".join("".join(self._texto).split())))
            self._href = None


def buscar_archivos_sesnsp(sesion: requests.Session) -> list[ArchivoSesnsp]:
    """Lee la página de datos abiertos del SESNSP y regresa los archivos municipales vigentes."""
    respuesta = sesion.get(URL_SESNSP, timeout=60)
    respuesta.raise_for_status()
    lector = _LectorEnlaces()
    lector.feed(respuesta.text)

    archivos: dict[str, ArchivoSesnsp] = {}
    for href, texto in lector.enlaces:
        t = _normalizar(texto)
        if not ("incidencia delictiva municipal" in t and "fuero comun" in t and "delitos" in t):
            continue
        if any(palabra in t for palabra in ("victima", "tablero", "diccionario")):
            continue
        anios = [int(a) for a in re.findall(r"\b(?:19|20)\d{2}\b", t)]
        if not anios or min(anios) < ANIO_INICIO:
            continue
        url = urljoin(URL_SESNSP, href)
        archivos.setdefault(url, ArchivoSesnsp(texto, url, min(anios), max(anios)))

    if not archivos:
        raise ErrorDatos(
            "No se encontraron los enlaces de incidencia delictiva municipal en la página del SESNSP "
            f"({URL_SESNSP}). Es posible que la página haya cambiado. Los archivos pueden descargarse "
            "manualmente y procesarse con:  python -m incidencia --local archivo1.zip archivo2.zip"
        )
    return sorted(archivos.values(), key=lambda a: (a.anio_inicio, a.anio_fin))


def _urls_descarga(url: str) -> list[str]:
    """Enlaces de descarga directa para un enlace para compartir, en orden de preferencia.

    El SESNSP no publica siempre el mismo tipo de enlace de SharePoint/OneDrive: enlaces para compartir
    (``/:u:/g/personal/<usuario>/<token>?e=…``) o enlaces copiados del explorador de OneDrive
    (``…/_layouts/15/onedrive.aspx?id=…&share=<token>``). Para cada uno hay dos formas de descarga como
    invitado; si una devuelve una página web, ``descargar`` prueba la siguiente.
    """
    partes = urlsplit(url)
    if "sharepoint.com" in partes.netloc or "1drv.ms" in partes.netloc:
        consulta = [(k, v) for k, v in parse_qsl(partes.query, keep_blank_values=True) if k != "download"]
        con_download = urlunsplit(partes._replace(query=urlencode([*consulta, ("download", "1")])))
        # /:u:/g/personal/<usuario>/<token>  o  [/:u:/r]/personal/<usuario>/_layouts/15/onedrive.aspx
        ruta = re.match(r"(/:\w+:/\w)?/((?:personal|sites|teams)/[^/]+)(/.*)?$", partes.path)
        token = dict(consulta).get("share")
        if token is None and ruta and ruta.group(1) and (ruta.group(3) or "").count("/") == 1:
            token = ruta.group(3)[1:]
        if not (ruta and token):
            return [con_download]
        sitio = "/" + ruta.group(2)
        invitado = urlunsplit((partes.scheme, partes.netloc, f"{sitio}/_layouts/15/download.aspx",
                               urlencode({"share": token}), ""))
        if "share" in dict(consulta):  # enlace del explorador de OneDrive
            return [invitado, urlunsplit((partes.scheme, partes.netloc, f"/:u:/g{sitio}/{token}", "download=1", ""))]
        return [con_download, invitado]
    if "drive.google.com" in partes.netloc:
        coincidencia = re.search(r"/d/([\w-]+)", partes.path) or re.search(r"[?&]id=([\w-]+)", url)
        if coincidencia:
            return [f"https://drive.usercontent.google.com/download?id={coincidencia.group(1)}"
                    "&export=download&confirm=t"]
    return [url]


def _es_pagina_web(respuesta: requests.Response, inicio: bytes = b"") -> bool:
    """True si el servidor devolvió una página (inicio de sesión, vista previa) en lugar del archivo."""
    if "text/html" in respuesta.headers.get("Content-Type", ""):
        return True
    return inicio.lstrip()[:1] == b"<"  # un zip empieza con «PK» y un csv con texto; «<» es HTML o XML


def _nombre_de_respuesta(respuesta: requests.Response) -> str:
    disposicion = respuesta.headers.get("Content-Disposition", "")
    coincidencia = re.search(r"filename\*\s*=\s*[\w-]+''([^;]+)", disposicion, re.I)
    if coincidencia:
        return unquote(coincidencia.group(1).strip().strip('"'))
    coincidencia = re.search(r'filename\s*=\s*"?([^";]+)"?', disposicion, re.I)
    if coincidencia:
        return coincidencia.group(1).strip()
    return unquote(urlsplit(respuesta.url).path.rsplit("/", 1)[-1])


def nombre_remoto(sesion: requests.Session, url: str) -> str:
    """Nombre del archivo detrás de un enlace, sin descargarlo (sirve para saber si hay versión nueva)."""
    for candidata in _urls_descarga(url):
        try:
            with sesion.get(candidata, allow_redirects=False, stream=True, timeout=60) as r:
                if r.is_redirect and r.headers.get("Location"):
                    nombre = unquote(urlsplit(r.headers["Location"]).path.rsplit("/", 1)[-1])
                    if "." in nombre:
                        return nombre
                elif r.ok and "Content-Disposition" in r.headers:
                    return _nombre_de_respuesta(r)
        except requests.RequestException:
            pass
    return ""


def revisar_actualizacion(sesion: Optional[requests.Session] = None) -> tuple[bool, list[ArchivoSesnsp]]:
    """Indica si los archivos publicados por el SESNSP son distintos de los ya descargados."""
    propia = sesion is None
    sesion = sesion or _sesion()
    try:
        archivos = buscar_archivos_sesnsp(sesion)
        for archivo in archivos:
            archivo.nombre = nombre_remoto(sesion, archivo.url) or archivo.url
    finally:
        if propia:
            sesion.close()
    meta = leer_metadata()
    actuales = {a.get("nombre") for a in meta.get("archivos", [])} if meta else set()
    return {a.nombre for a in archivos} != actuales, archivos


# ----------------------------------------------------------------------------- descargas

def descargar(sesion: requests.Session, url: str, carpeta: Path, etiqueta: str,
              progreso: Progreso = _sin_progreso) -> Path:
    """Descarga un archivo grande por partes, mostrando el avance. Regresa la ruta local.

    Prueba cada forma de descarga directa del enlace (``_urls_descarga``) hasta obtener el archivo; una
    respuesta que es una página web (inicio de sesión, vista previa) se descarta.
    """
    fallas = []
    for candidata in _urls_descarga(url):
        try:
            with sesion.get(candidata, stream=True, timeout=(30, 600)) as r:
                r.raise_for_status()
                bloques = r.iter_content(chunk_size=1 << 20)
                primero = next(bloques, b"")
                if _es_pagina_web(r, primero) or not primero:
                    fallas.append(f"{candidata}: página web en lugar del archivo")
                    continue
                return _guardar_descarga(r, primero, bloques, carpeta, etiqueta, progreso)
        except requests.HTTPError as error:
            fallas.append(f"{candidata}: {error}")
    raise ErrorDatos(
        f"No fue posible descargar el archivo de {etiqueta} ({url}); el servidor devolvió una página web "
        f"o un error en lugar del archivo. Formas de descarga probadas: {'; '.join(fallas)}. Es posible que "
        "el servidor solicite iniciar sesión o que haya cambiado el formato de sus enlaces; el archivo puede "
        "descargarse manualmente y procesarse con  python -m incidencia --local <archivo>."
    )


def _guardar_descarga(r: requests.Response, primero: bytes, bloques: Iterator[bytes], carpeta: Path,
                      etiqueta: str, progreso: Progreso) -> Path:
    nombre = re.sub(r"[^\w.\-]", "_", Path(_nombre_de_respuesta(r) or "descarga.zip").name)
    destino = carpeta / nombre
    total = int(r.headers.get("Content-Length") or 0)
    hecho = 0
    with open(destino, "wb") as salida:
        for bloque in chain([primero], bloques):
            salida.write(bloque)
            hecho += len(bloque)
            texto = f"Descargando {etiqueta}: {hecho / 1e6:,.0f} MB"
            if total:
                texto += f" de {total / 1e6:,.0f} MB"
            progreso(texto, hecho / total if total else None)
    return destino


# ----------------------------------------------------------------------------- SESNSP: lectura

def _detectar_codificacion(muestra: bytes) -> str:
    if muestra.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    try:
        codecs.getincrementaldecoder("utf-8")().decode(muestra, final=False)
        return "utf-8"
    except UnicodeDecodeError:
        return "cp1252"


_DEFLATE64 = 9  # método de compresión "enhanced deflate" que usa el compresor de Windows


class _LectorDeflate64(RawIOBase):
    """Lee un archivo comprimido con Deflate64 dentro de un zip (zipfile no soporta ese método)."""

    def __init__(self, ruta: Path, info: zipfile.ZipInfo) -> None:
        try:
            import inflate64
        except ImportError as error:
            raise ErrorDatos("El zip del SESNSP usa compresión Deflate64; se requiere el paquete "
                             "'inflate64' (pip install inflate64).") from error
        self._archivo = open(ruta, "rb")
        self._archivo.seek(info.header_offset)
        cabecera = self._archivo.read(30)
        if cabecera[:4] != b"PK\x03\x04":
            raise ErrorDatos(f"El zip {ruta.name} está dañado.")
        largo_nombre, largo_extra = struct.unpack("<HH", cabecera[26:30])
        self._archivo.seek(largo_nombre + largo_extra, 1)
        self._restante = info.compress_size
        self._descompresor = inflate64.Inflater()
        self._bufer = b""
        self._pos = 0

    def readable(self) -> bool:
        return True

    def readinto(self, destino) -> int:
        while self._pos >= len(self._bufer):
            if self._restante <= 0:
                return 0
            bloque = self._archivo.read(min(1 << 20, self._restante))
            if not bloque:
                return 0
            self._restante -= len(bloque)
            self._bufer, self._pos = self._descompresor.inflate(bloque), 0
        n = min(len(destino), len(self._bufer) - self._pos)
        destino[:n] = self._bufer[self._pos:self._pos + n]
        self._pos += n
        return n

    def close(self) -> None:
        self._archivo.close()
        super().close()


def _abrir_miembro(ruta: Path, zf: zipfile.ZipFile, info: zipfile.ZipInfo):
    if info.compress_type == _DEFLATE64:
        return BufferedReader(_LectorDeflate64(ruta, info), buffer_size=1 << 20)
    return zf.open(info)


@contextmanager
def _abrir_csv(ruta: Path) -> Iterator[tuple[TextIOWrapper, str]]:
    """Abre el CSV (directo o dentro de un zip) como texto, detectando la codificación."""
    if zipfile.is_zipfile(ruta):
        with zipfile.ZipFile(ruta) as zf:
            csvs = [i for i in zf.infolist() if i.filename.lower().endswith(".csv")]
            if not csvs:
                raise ErrorDatos(f"El archivo {ruta.name} no contiene ningún CSV.")
            info = max(csvs, key=lambda i: i.file_size)
            with _abrir_miembro(ruta, zf, info) as f:
                codificacion = _detectar_codificacion(f.read(1 << 20))
            with _abrir_miembro(ruta, zf, info) as f:
                yield TextIOWrapper(f, encoding=codificacion, errors="replace", newline=""), info.filename
    else:
        with open(ruta, "rb") as f:
            codificacion = _detectar_codificacion(f.read(1 << 20))
        with open(ruta, encoding=codificacion, errors="replace", newline="") as f:
            yield f, ruta.name


def _validar_cabecera(cabecera: list[str], nombre: str) -> None:
    normal = [_normalizar(c) for c in cabecera]
    if (len(normal) != len(_COLUMNAS_SESNSP)
            or normal[9:] != [_normalizar(m) for m in MESES]
            or "municipio" not in normal[3]
            or normal[6] != "tipo de delito"):
        raise ErrorDatos(
            f"El archivo {nombre} no tiene las columnas esperadas del SESNSP (Año, Clave_Ent, Entidad, "
            f"Cve. Municipio, Municipio, Bien jurídico afectado, Tipo de delito, Subtipo de delito, "
            f"Modalidad, Enero…Diciembre). Columnas encontradas: {cabecera}"
        )


def leer_csv_sesnsp(ruta: Path, archivo: ArchivoSesnsp, catalogo: dict,
                    progreso: Progreso = _sin_progreso) -> _Lectura:
    """Lee el CSV municipal del SESNSP por partes y lo pasa a formato largo (una fila por mes)."""
    partes, municipios, totales, combinaciones = [], [], [], set()
    filas = 0
    with _abrir_csv(ruta) as (texto, nombre):
        cabecera = next(csv.reader([texto.readline()]))
        _validar_cabecera(cabecera, nombre)
        tipos = {"anio": "int32", "cve_ent": "int32", "cve_mun": "int32",
                 **{c: "float64" for c in _COL_MESES},
                 **{c: "str" for c in ["entidad", "municipio", *_CATEGORIAS]}}
        lector = pd.read_csv(texto, header=None, names=_COLUMNAS_SESNSP, dtype=tipos, thousands=",",
                             keep_default_na=False, na_values={c: [""] for c in _COL_MESES},
                             chunksize=100_000)
        for trozo in lector:
            for columna in ["entidad", "municipio", *_CATEGORIAS]:
                trozo[columna] = trozo[columna].str.strip()

            combos = trozo[_CATEGORIAS].drop_duplicates()
            tuplas = list(combos.itertuples(index=False, name=None))
            combinaciones.update(tuplas)
            combos = combos.assign(id_delito=[catalogo.setdefault(t, len(catalogo)) for t in tuplas])
            trozo = trozo.merge(combos, on=_CATEGORIAS, how="left")

            municipios.append(trozo[["cve_mun", "cve_ent", "entidad", "municipio", "anio"]].drop_duplicates())
            totales.append(trozo.groupby("anio")[_COL_MESES].sum())

            # Formato largo solo con las celdas que tienen delitos (la mayoría son cero).
            valores = trozo[_COL_MESES].to_numpy()
            fila, columna = np.nonzero(np.nan_to_num(valores) > 0)
            partes.append(pd.DataFrame({
                "anio": trozo["anio"].to_numpy()[fila].astype("int16"),
                "mes": (columna + 1).astype("int8"),
                "cve_mun": trozo["cve_mun"].to_numpy()[fila],
                "id_delito": trozo["id_delito"].to_numpy()[fila].astype("int16"),
                "delitos": valores[fila, columna].astype("int32"),
            }))

            filas += len(trozo)
            progreso(f"Procesando {nombre}: {filas:,} filas", None)

    if not partes:
        raise ErrorDatos(f"El archivo {nombre} no tiene filas de datos.")

    # Los meses aún no publicados vienen vacíos o en cero: el último mes con datos es el
    # último cuyo total nacional es mayor que cero.
    totales = pd.concat(totales).groupby(level=0).sum()
    con_datos = [(int(a), int(m[1:])) for (a, m), v in totales.stack().items() if v > 0]
    if not con_datos:
        raise ErrorDatos(f"El archivo {nombre} no tiene delitos registrados.")
    ultimo = max(con_datos)

    largo = pd.concat(partes, ignore_index=True)
    largo = largo[largo["anio"] * 100 + largo["mes"] <= ultimo[0] * 100 + ultimo[1]]
    municipios = (pd.concat(municipios).sort_values("anio")
                  .drop_duplicates("cve_mun", keep="last").drop(columns="anio"))
    anios = sorted(int(a) for a in totales.index)
    metodologia = "RNID" if "rnid" in (archivo.nombre or nombre).lower() or anios[0] >= 2026 else "anterior"
    return _Lectura(archivo, largo, municipios, combinaciones, anios, ultimo, metodologia)


def _combinar(lecturas: list[_Lectura], catalogo: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Une los archivos; si dos traen el mismo año, gana el que llega a un año más reciente."""
    lecturas = sorted(lecturas, key=lambda l: (l.anios[-1], l.anios[0]))
    partes, cubiertos = [], set()
    for lectura in reversed(lecturas):
        nuevos = [a for a in lectura.anios if a not in cubiertos]
        partes.append(lectura.largo[lectura.largo["anio"].isin(nuevos)])
        cubiertos.update(nuevos)
    largo = pd.concat(partes, ignore_index=True)
    meses_desde_1970 = (largo["anio"].to_numpy() - 1970) * 12 + largo["mes"].to_numpy() - 1
    largo["fecha"] = meses_desde_1970.astype("datetime64[M]").astype("datetime64[ns]")
    delitos = (largo.groupby(["cve_mun", "fecha", "id_delito"], as_index=False)["delitos"].sum()
               .astype({"cve_mun": "int32", "id_delito": "int16", "delitos": "int32"}))

    municipios = (pd.concat([l.municipios for l in lecturas])  # la versión más reciente del nombre
                  .drop_duplicates("cve_mun", keep="last").sort_values("cve_mun")
                  .astype({"cve_mun": "int32", "cve_ent": "int16"}).reset_index(drop=True))

    metodologias = {t: set() for t in catalogo}
    for lectura in lecturas:
        for t in lectura.combinaciones:
            metodologias[t].add(lectura.metodologia)
    filas = [{"id_delito": i, "bien_juridico": t[0], "tipo": t[1], "subtipo": t[2], "modalidad": t[3],
              "en_anterior": "anterior" in metodologias[t], "en_rnid": "RNID" in metodologias[t]}
             for t, i in catalogo.items()]
    catalogo_df = pd.DataFrame(filas).astype({"id_delito": "int16"}).sort_values("id_delito")
    return delitos, catalogo_df, municipios


# ----------------------------------------------------------------------------- CONAPO

def leer_poblacion_conapo(ruta: Path) -> pd.DataFrame:
    """Población total a mitad de año por municipio y año (suma de hombres y mujeres)."""
    with zipfile.ZipFile(ruta) as zf:
        miembros = [i for i in zf.infolist()
                    if "gran_gedad" in i.filename.lower() and i.filename.lower().endswith(".xlsx")]
        if not miembros:
            raise ErrorDatos(f"No se encontró la tabla de población (Gran_Gedad) dentro de {ruta.name}.")
        with _abrir_miembro(ruta, zf, miembros[0]) as f:
            contenido = BytesIO(f.read())
    pob = pd.read_excel(contenido)
    columnas = {_normalizar(c): c for c in pob.columns}
    clave, anio, total = columnas.get("clave"), columnas.get("ano") or columnas.get("anio"), columnas.get("pob_total")
    if not (clave and anio and total):
        raise ErrorDatos(f"La tabla de población de CONAPO cambió de formato. Columnas: {list(pob.columns)}")
    pob = pob.groupby([clave, anio], as_index=False)[total].sum()
    pob.columns = ["cve_mun", "anio", "poblacion"]
    pob = pob[pob["anio"] >= ANIO_INICIO - 1]
    return pob.astype({"cve_mun": "int32", "anio": "int16", "poblacion": "int64"}).reset_index(drop=True)


# ----------------------------------------------------------------------------- metrópolis

def descargar_metropolis(destino: Path = ARCHIVO_METROPOLIS) -> pd.DataFrame:
    """Descarga de datos.gob.mx qué municipios forman cada una de las 92 metrópolis de 2020."""
    with _sesion() as sesion:
        respuesta = sesion.get(_API_METROPOLIS, timeout=60)
        respuesta.raise_for_status()
        registros = respuesta.json()["result"]["records"]
    tabla = pd.DataFrame(registros)
    tabla = pd.DataFrame({
        "metropoli": tabla["nombre"].str.strip(),
        "tipo": tabla["tipo"].str.strip(),
        "cve_mun": tabla["clave_compuesta_municipio"].astype(int),
        "municipio": tabla["municipio"].str.strip(),
        "entidad": tabla["entidad"].str.strip(),
    }).sort_values(["metropoli", "cve_mun"])
    if tabla["metropoli"].nunique() < 50:
        raise ErrorDatos("La tabla de metrópolis de datos.gob.mx llegó incompleta.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(destino, index=False, encoding="utf-8")
    return tabla


# ----------------------------------------------------------------------------- estado de los datos

def leer_metadata() -> dict:
    try:
        meta = json.loads(ARCHIVO_META.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return meta if meta.get("version_esquema") == VERSION_ESQUEMA else {}


def datos_disponibles() -> bool:
    archivos = (ARCHIVO_DELITOS, ARCHIVO_CATALOGO, ARCHIVO_MUNICIPIOS, ARCHIVO_POBLACION)
    return bool(leer_metadata()) and all(a.exists() for a in archivos)


def marca_datos() -> str:
    """Identificador de la versión descargada (cambia con cada actualización)."""
    return leer_metadata().get("descargado", "")


# ----------------------------------------------------------------------------- registro de actualizaciones

ENCABEZADO_REGISTRO = (
    "# Actualizaciones de los datos\n\n"
    "Publicaciones del SESNSP incorporadas a la copia de los datos que utiliza la aplicación (release `datos` "
    "del repositorio). El flujo `.github/workflows/datos.yml` agrega una fila cada vez que procesa archivos "
    "nuevos; la más reciente aparece primero. Este archivo se genera automáticamente.\n\n"
    "| Fecha de procesamiento | Periodo con datos | Archivos del SESNSP |\n"
)
_SEPARADOR_REGISTRO = "|---|---|---|\n"


def _mes_registro(fecha: str) -> str:
    return f"{MESES[int(fecha[5:7]) - 1].lower()} {fecha[:4]}"


def registrar_actualizacion(ruta: Path, meta: Optional[dict] = None) -> bool:
    """Agrega al registro `ruta` (Markdown) la publicación que contienen los datos, si aún no aparece.

    Cada publicación se identifica por los nombres de sus archivos; la fila nueva queda al principio de la
    tabla. Regresa True si el registro cambió.
    """
    meta = leer_metadata() if meta is None else meta
    ruta = Path(ruta)
    texto = ruta.read_text(encoding="utf-8") if ruta.exists() else ENCABEZADO_REGISTRO + _SEPARADOR_REGISTRO
    if _SEPARADOR_REGISTRO not in texto:
        raise ErrorDatos(f"{ruta} no contiene la tabla del registro de actualizaciones.")
    archivos = ", ".join(a["nombre"] for a in meta["archivos"])
    if f"| {archivos} |" in texto:
        return False
    fila = (f"| {meta['descargado'][:10]} | {_mes_registro(meta['primer_mes'])} a "
            f"{_mes_registro(meta['ultimo_mes'])} | {archivos} |\n")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto.replace(_SEPARADOR_REGISTRO, _SEPARADOR_REGISTRO + fila, 1), encoding="utf-8")
    return True


def restaurar_respaldo(sesion: requests.Session, progreso: Progreso = _sin_progreso,
                       url_base: str = URL_RESPALDO) -> bool:
    """Copia los datos procesados de la copia de respaldo. Regresa True si quedaron completos.

    Cualquier falla (sin copia publicada, archivo incompleto, sin internet) deja la carpeta como estaba.
    """
    if not url_base:
        return False
    progreso("Obteniendo la copia de los datos procesados…", None)
    DIR_DATOS.mkdir(parents=True, exist_ok=True)
    tablas = (ARCHIVO_DELITOS, ARCHIVO_CATALOGO, ARCHIVO_MUNICIPIOS, ARCHIVO_POBLACION)
    try:
        with tempfile.TemporaryDirectory(prefix="respaldo_", dir=DIR_DATOS) as tmp:
            locales = {}
            for destino in (*tablas, ARCHIVO_META):
                r = sesion.get(f"{url_base.rstrip('/')}/{destino.name}", timeout=(30, 300))
                r.raise_for_status()
                locales[destino] = Path(tmp) / destino.name
                locales[destino].write_bytes(r.content)
            meta = json.loads(locales[ARCHIVO_META].read_text(encoding="utf-8"))
            delitos = pd.read_parquet(locales[ARCHIVO_DELITOS], columns=["id_delito"])
            catalogo = pd.read_parquet(locales[ARCHIVO_CATALOGO], columns=["id_delito"])
            pd.read_parquet(locales[ARCHIVO_MUNICIPIOS])
            pd.read_parquet(locales[ARCHIVO_POBLACION])
            if (meta.get("version_esquema") != VERSION_ESQUEMA or meta.get("filas") != len(delitos)
                    or not delitos["id_delito"].isin(catalogo["id_delito"]).all()):
                return False  # copia de otra versión o publicada a medias
            for destino in (*tablas, ARCHIVO_META):  # metadata.json al final: marca los datos como completos
                os.replace(locales[destino], destino)
    except Exception:  # noqa: BLE001 - sin copia utilizable: se continúa con la descarga del SESNSP
        return False
    progreso(f"Copia de los datos obtenida (datos hasta {meta['ultimo_mes'][:7]}).", None)
    return True


def _validar_cobertura(previa: dict, primer_mes: str, ultimo_mes: str) -> None:
    """Impide reemplazar los datos por otros que cubren menos meses (por ejemplo, si el SESNSP retira o
    renombra uno de sus archivos y solo se encuentra el otro)."""
    if not previa:
        return
    if primer_mes > previa["primer_mes"] or ultimo_mes < previa["ultimo_mes"]:
        raise ErrorDatos(
            f"Los archivos encontrados en la página del SESNSP cubren de {primer_mes[:7]} a {ultimo_mes[:7]}, "
            f"un periodo menor que el de los datos actuales ({previa['primer_mes'][:7]} a "
            f"{previa['ultimo_mes'][:7]}). Es posible que el SESNSP haya retirado o renombrado alguno de sus "
            "archivos; se conservan los datos actuales."
        )


# ----------------------------------------------------------------------------- proceso completo

def actualizar_datos(forzar: bool = False, progreso: Progreso = _sin_progreso,
                     archivos_locales: Optional[list] = None,
                     poblacion_local: Optional[Path] = None) -> dict:
    """Descarga (si hace falta) y procesa todos los datos. Regresa la metadata resultante."""
    DIR_DATOS.mkdir(parents=True, exist_ok=True)
    try:
        with _sesion() as sesion:
            if archivos_locales:
                archivos = [ArchivoSesnsp(Path(p).name, str(Path(p).resolve()), nombre=Path(p).name,
                                          ruta_local=Path(p)) for p in archivos_locales]
            else:
                if not forzar and not datos_disponibles():
                    restaurar_respaldo(sesion, progreso)
                progreso("Buscando los archivos vigentes en la página del SESNSP…", None)
                hay_nuevo, archivos = revisar_actualizacion(sesion)
                if not forzar and not hay_nuevo and datos_disponibles():
                    progreso("Los datos están actualizados; no hay archivos nuevos.", 1.0)
                    return leer_metadata()
            return _procesar(sesion, archivos, forzar, progreso, poblacion_local,
                             validar_cobertura=not archivos_locales)
    except requests.RequestException as error:
        raise ErrorDatos(f"Falló la conexión al descargar los datos: {error}") from error


def _procesar(sesion, archivos, forzar, progreso, poblacion_local, validar_cobertura=True) -> dict:
    meta_previa = leer_metadata()
    catalogo: dict = {}
    lecturas: list[_Lectura] = []
    with tempfile.TemporaryDirectory(prefix="descarga_", dir=DIR_DATOS) as tmp:
        tmp = Path(tmp)
        for archivo in archivos:
            if archivo.ruta_local:
                ruta = archivo.ruta_local
            else:
                anios = (str(archivo.anio_fin) if archivo.anio_inicio == archivo.anio_fin
                         else f"{archivo.anio_inicio}-{archivo.anio_fin}")
                ruta = descargar(sesion, archivo.url, tmp, f"incidencia delictiva {anios}", progreso)
                archivo.nombre = ruta.name if not archivo.nombre or archivo.nombre == archivo.url else archivo.nombre
            lecturas.append(leer_csv_sesnsp(ruta, archivo, catalogo, progreso))
            if not archivo.ruta_local:
                ruta.unlink()  # libera espacio: el zip histórico pesa >100 MB

        poblacion = None
        if poblacion_local or forzar or not ARCHIVO_POBLACION.exists():
            ruta = Path(poblacion_local) if poblacion_local else descargar(
                sesion, URL_CONAPO, tmp, "población municipal (CONAPO)", progreso)
            progreso("Leyendo la población municipal de CONAPO…", None)
            poblacion = leer_poblacion_conapo(ruta)

        progreso("Uniendo las series y guardando…", None)
        delitos, catalogo_df, municipios = _combinar(lecturas, catalogo)
        ultimo = max(l.ultimo_mes for l in lecturas)
        primer_mes = str(delitos["fecha"].min().date())
        ultimo_mes = f"{ultimo[0]}-{ultimo[1]:02d}-01"
        if validar_cobertura:
            _validar_cobertura(meta_previa, primer_mes, ultimo_mes)

        temporales = [
            (_guardar_atomico(lambda p: delitos.to_parquet(p, index=False), ARCHIVO_DELITOS), ARCHIVO_DELITOS),
            (_guardar_atomico(lambda p: catalogo_df.to_parquet(p, index=False), ARCHIVO_CATALOGO), ARCHIVO_CATALOGO),
            (_guardar_atomico(lambda p: municipios.to_parquet(p, index=False), ARCHIVO_MUNICIPIOS), ARCHIVO_MUNICIPIOS),
        ]
        if poblacion is not None:
            temporales.append((_guardar_atomico(lambda p: poblacion.to_parquet(p, index=False), ARCHIVO_POBLACION),
                               ARCHIVO_POBLACION))

    anteriores = [l for l in lecturas if l.metodologia == "anterior"]
    nuevas = [l for l in lecturas if l.metodologia == "RNID"]
    meta = {
        "version_esquema": VERSION_ESQUEMA,
        "descargado": datetime.now().isoformat(timespec="seconds"),
        "primer_mes": primer_mes,
        "ultimo_mes": ultimo_mes,
        "cambio_metodologia": f"{min(l.anios[0] for l in nuevas)}-01-01" if anteriores and nuevas else None,
        "fuente_delitos": URL_SESNSP,
        "archivos": [{"titulo": l.archivo.titulo, "url": l.archivo.url, "nombre": l.archivo.nombre,
                      "anios": [l.anios[0], l.anios[-1]], "metodologia": l.metodologia,
                      "ultimo_mes": f"{l.ultimo_mes[0]}-{l.ultimo_mes[1]:02d}"} for l in lecturas],
        "fuente_poblacion": URL_CONAPO,
        "poblacion_descargada": (datetime.now().isoformat(timespec="seconds") if poblacion is not None
                                 else meta_previa.get("poblacion_descargada")),
        "filas": int(len(delitos)),
    }
    for temporal, destino in temporales:
        os.replace(temporal, destino)
    meta_tmp = ARCHIVO_META.with_name(ARCHIVO_META.name + ".tmp")
    meta_tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(meta_tmp, ARCHIVO_META)  # se escribe al final: marca los datos como completos
    progreso("Datos actualizados.", 1.0)
    return meta


# ----------------------------------------------------------------------------- terminal

def _progreso_consola():
    estado = {"en_linea": False}

    def mostrar(mensaje: str, fraccion: Optional[float] = None) -> None:
        en_linea = mensaje.startswith(("Descargando", "Procesando"))
        if en_linea:
            print("\r" + mensaje.ljust(90), end="", flush=True)
        else:
            print(("\n" if estado["en_linea"] else "") + mensaje, flush=True)
        estado["en_linea"] = en_linea

    return mostrar


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="Descarga los datos de incidencia delictiva municipal "
                                                 "(SESNSP) y población (CONAPO) para todo México.")
    parser.add_argument("--forzar", action="store_true", help="vuelve a descargar aunque no haya cambios")
    parser.add_argument("--revisar", action="store_true", help="solo indica si hay una versión nueva")
    parser.add_argument("--local", nargs="+", metavar="ARCHIVO",
                        help="zip o csv del SESNSP ya descargados (en lugar de descargarlos)")
    parser.add_argument("--poblacion", metavar="ZIP", help="zip de CONAPO ya descargado (00_Republica_mexicana.zip)")
    parser.add_argument("--metropolis", action="store_true",
                        help=f"vuelve a generar {ARCHIVO_METROPOLIS.name} desde datos.gob.mx")
    parser.add_argument("--registrar", metavar="ARCHIVO",
                        help="agrega la publicación de los datos actuales al registro de actualizaciones (Markdown)")
    args = parser.parse_args(argv)
    if args.registrar:
        if not datos_disponibles():
            print(f"Error: no hay datos procesados en {DIR_DATOS}.", file=sys.stderr)
            return 1
        try:
            agregada = registrar_actualizacion(Path(args.registrar))
        except ErrorDatos as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        print("Publicación agregada al registro." if agregada else "El registro ya incluye esta publicación.")
        return 0
    try:
        if args.metropolis:
            tabla = descargar_metropolis()
            print(f"{tabla['metropoli'].nunique()} metrópolis y {len(tabla)} municipios guardados en "
                  f"{ARCHIVO_METROPOLIS}")
            return 0
        if args.revisar:
            hay_nuevo, archivos = revisar_actualizacion()
            for archivo in archivos:
                print(f"- {archivo.titulo}\n  {archivo.nombre}")
            print("Hay una versión nueva." if hay_nuevo else "Los datos descargados ya son los más recientes.")
            return 0
        meta = actualizar_datos(forzar=args.forzar, progreso=_progreso_consola(),
                                archivos_locales=args.local, poblacion_local=args.poblacion)
    except ErrorDatos as error:
        print(f"\nError: {error}", file=sys.stderr)
        if datos_disponibles():
            meta = leer_metadata()
            print(f"Se conservan los datos de {meta['primer_mes'][:7]} a {meta['ultimo_mes'][:7]} en {DIR_DATOS}",
                  file=sys.stderr)
        return 1
    print(f"Datos de {meta['primer_mes'][:7]} a {meta['ultimo_mes'][:7]} guardados en {DIR_DATOS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
