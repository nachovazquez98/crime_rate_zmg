"""Lectura de los archivos del SESNSP y CONAPO, y búsqueda de enlaces."""
from types import SimpleNamespace

import pandas as pd
import pytest
import sinteticos

from incidencia import descarga as dx


def _leer(ruta, catalogo=None):
    archivo = dx.ArchivoSesnsp(ruta.name, str(ruta), nombre=ruta.name, ruta_local=ruta)
    return dx.leer_csv_sesnsp(ruta, archivo, {} if catalogo is None else catalogo)


def test_lee_historico_cp1252(archivos):
    lectura = _leer(archivos["anterior"])
    assert lectura.metodologia == "anterior"
    assert lectura.anios == list(range(2015, 2026))
    assert lectura.ultimo_mes == (2025, 12)
    assert (lectura.largo["delitos"] > 0).all(), "solo se guardan las celdas con delitos"
    assert "Tlajomulco de Zúñiga" in set(lectura.municipios["municipio"]), "acentos mal decodificados"
    primera = lectura.largo[(lectura.largo["anio"] == 2015) & (lectura.largo["mes"] == 1)
                            & (lectura.largo["cve_mun"] == 1001) & (lectura.largo["id_delito"] == 0)]
    assert primera["delitos"].tolist() == [1234], "no se leyó la cifra con separador de miles"


def test_rnid_detecta_ultimo_mes_publicado(archivos):
    lectura = _leer(archivos["rnid"])
    assert lectura.metodologia == "RNID"
    assert lectura.ultimo_mes == (2026, sinteticos.ULTIMO_MES_RNID)
    assert lectura.largo["mes"].max() <= sinteticos.ULTIMO_MES_RNID


def test_cabecera_distinta_da_error_claro(tmp_path):
    ruta = tmp_path / "otro.csv"
    ruta.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
    with pytest.raises(dx.ErrorDatos, match="columnas esperadas"):
        _leer(ruta)


@pytest.mark.parametrize("muestra, esperado", [
    ("Año".encode("utf-8-sig"), "utf-8-sig"),
    ("Año".encode("utf-8"), "utf-8"),
    ("Año".encode("cp1252"), "cp1252"),
])
def test_detecta_codificacion(muestra, esperado):
    assert dx._detectar_codificacion(muestra) == esperado


def test_si_dos_archivos_traen_el_mismo_anio_gana_el_mas_reciente(tmp_path):
    catalogo = {}
    viejo = _leer(sinteticos.escribir_sesnsp_anterior(tmp_path, range(2024, 2026)), catalogo)
    (tmp_path / "nuevo").mkdir()
    nuevo = _leer(sinteticos.escribir_sesnsp_anterior(tmp_path / "nuevo", range(2025, 2027)), catalogo)
    nuevo.largo["delitos"] *= 1000  # para distinguir de dónde viene cada año
    delitos, _, _ = dx._combinar([viejo, nuevo], catalogo)
    por_anio = delitos.groupby(delitos["fecha"].dt.year)["delitos"].sum()
    assert por_anio[2025] == nuevo.largo.loc[nuevo.largo["anio"] == 2025, "delitos"].sum()
    assert por_anio[2024] == viejo.largo.loc[viejo.largo["anio"] == 2024, "delitos"].sum()


def test_catalogo_marca_en_que_metodologia_existe_cada_delito(archivos):
    catalogo = {}
    lecturas = [_leer(archivos["anterior"], catalogo), _leer(archivos["rnid"], catalogo)]
    _, cat, _ = dx._combinar(lecturas, catalogo)
    violacion_antes = cat[cat["tipo"] == "Violación simple"].iloc[0]
    violacion_rnid = cat[cat["tipo"] == "Violación"].iloc[0]
    homicidio = cat[cat["tipo"] == "Homicidio"].iloc[0]
    assert (violacion_antes["en_anterior"], violacion_antes["en_rnid"]) == (True, False)
    assert (violacion_rnid["en_anterior"], violacion_rnid["en_rnid"]) == (False, True)
    assert (homicidio["en_anterior"], homicidio["en_rnid"]) == (True, True)


def test_poblacion_conapo_suma_hombres_y_mujeres(archivos):
    pob = dx.leer_poblacion_conapo(archivos["conapo"])
    gdl_2020 = pob[(pob["cve_mun"] == 14039) & (pob["anio"] == 2020)]["poblacion"].item()
    assert gdl_2020 == 1_385_629
    assert pob["anio"].min() == dx.ANIO_INICIO - 1


PAGINA = """
<a href="https://ejemplo.sharepoint.com/:u:/g/abc">Cifras de Incidencia Delictiva Municipal, 2015 - 2025
 (Fuero Común) – Delitos</a>
<a href="https://ejemplo.sharepoint.com/:u:/g/def">Incidencia delictiva municipal del fuero común 2026 delitos
 (metodología RNID)</a>
<a href="/x">Incidencia delictiva municipal del fuero común 2015-2025, víctimas</a>
<a href="/y">Incidencia delictiva municipal fuero común 2011-2017 delitos</a>
<a href="/z">Diccionario de datos incidencia delictiva municipal fuero común delitos 2026</a>
<a href="/w">Incidencia delictiva estatal del fuero común 2015-2025 delitos</a>
"""


def test_busca_solo_los_archivos_municipales_de_delitos():
    respuesta = SimpleNamespace(text=PAGINA, raise_for_status=lambda: None)
    sesion = SimpleNamespace(get=lambda url, timeout: respuesta)
    archivos = dx.buscar_archivos_sesnsp(sesion)
    assert [(a.anio_inicio, a.anio_fin) for a in archivos] == [(2015, 2025), (2026, 2026)]


def test_sin_enlaces_explica_como_seguir():
    respuesta = SimpleNamespace(text="<a href='/'>Inicio</a>", raise_for_status=lambda: None)
    with pytest.raises(dx.ErrorDatos, match="--local"):
        dx.buscar_archivos_sesnsp(SimpleNamespace(get=lambda url, timeout: respuesta))


SP = "https://a-my.sharepoint.com"


@pytest.mark.parametrize("url, esperado", [
    # enlace para compartir: descarga con download=1 y, como alternativa, con el token de invitado
    (f"{SP}/:u:/g/personal/usr_x/TOK_0?e=1",
     [f"{SP}/:u:/g/personal/usr_x/TOK_0?e=1&download=1", f"{SP}/personal/usr_x/_layouts/15/download.aspx?share=TOK_0"]),
    ("https://a.sharepoint.com/:u:/g/abc?download=0", ["https://a.sharepoint.com/:u:/g/abc?download=1"]),
    # enlace copiado del explorador de OneDrive (formato de noviembre 2026)
    (f"{SP}/:u:/r/personal/usr_x/_layouts/15/onedrive.aspx?id=%2Fpersonal%2Fusr%5Fx%2FDocuments%2FA%2Ezip"
     "&parent=%2Fpersonal&share=TOK_1",
     [f"{SP}/personal/usr_x/_layouts/15/download.aspx?share=TOK_1", f"{SP}/:u:/g/personal/usr_x/TOK_1?download=1"]),
    ("https://a.sharepoint.com/sites/datos/_layouts/15/onedrive.aspx?id=%2Fsites%2Fdatos%2FA.zip&share=TOK2",
     ["https://a.sharepoint.com/sites/datos/_layouts/15/download.aspx?share=TOK2",
      "https://a.sharepoint.com/:u:/g/sites/datos/TOK2?download=1"]),
    ("https://drive.google.com/file/d/ABC_1/view",
     ["https://drive.usercontent.google.com/download?id=ABC_1&export=download&confirm=t"]),
    ("https://www.gob.mx/archivo.zip", ["https://www.gob.mx/archivo.zip"]),
])
def test_formas_de_descarga_directa(url, esperado):
    assert dx._urls_descarga(url) == esperado


class _Respuesta:
    """Respuesta HTTP mínima para simular el servidor de descargas."""

    def __init__(self, contenido=b"", tipo="application/zip", estado=200, nombre=""):
        self.content, self.status_code = contenido, estado
        self.headers = {"Content-Type": tipo, "Content-Length": str(len(contenido))}
        if nombre:
            self.headers["Content-Disposition"] = f'attachment; filename="{nombre}"'
        self.url, self.is_redirect, self.ok = "", False, estado < 400

    def raise_for_status(self):
        if self.status_code >= 400:
            raise dx.requests.HTTPError(f"{self.status_code}")

    def iter_content(self, chunk_size=1):
        return iter([self.content[i:i + 4] for i in range(0, len(self.content), 4)])

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class _Servidor:
    def __init__(self, rutas):
        self.rutas, self.pedidas = rutas, []

    def get(self, url, **_):
        self.pedidas.append(url)
        return self.rutas.get(url, _Respuesta(estado=404))


def test_si_una_forma_devuelve_una_pagina_web_se_prueba_la_siguiente(tmp_path):
    url = f"{SP}/:u:/r/personal/usr_x/_layouts/15/onedrive.aspx?id=A.zip&share=TOK"
    primera, segunda = dx._urls_descarga(url)
    servidor = _Servidor({
        primera: _Respuesta(b"\n <!DOCTYPE html><html>Iniciar sesi\xc3\xb3n</html>", tipo="application/octet-stream"),
        segunda: _Respuesta(b"PK\x03\x04contenido", nombre="RNID-2026.zip"),
    })
    ruta = dx.descargar(servidor, url, tmp_path, "prueba")
    assert ruta.name == "RNID-2026.zip" and ruta.read_bytes() == b"PK\x03\x04contenido"
    assert servidor.pedidas == [primera, segunda]


def test_si_ninguna_forma_funciona_el_error_lista_lo_que_se_probo(tmp_path):
    url = f"{SP}/:u:/g/personal/usr_x/TOK?e=1"
    servidor = _Servidor({u: _Respuesta(b"<html></html>", tipo="text/html") for u in dx._urls_descarga(url)})
    with pytest.raises(dx.ErrorDatos, match="Formas de descarga probadas.*download=1.*download.aspx.*--local"):
        dx.descargar(servidor, url, tmp_path, "prueba")


@pytest.fixture
def carpeta_vacia(datos, monkeypatch, tmp_path):
    """Carpeta de datos vacía (como la app recién reiniciada); regresa el contenido de los datos sintéticos."""
    nombres = ("ARCHIVO_DELITOS", "ARCHIVO_CATALOGO", "ARCHIVO_MUNICIPIOS", "ARCHIVO_POBLACION", "ARCHIVO_META")
    originales = {getattr(dx, n).name: getattr(dx, n).read_bytes() for n in nombres}
    monkeypatch.setattr(dx, "DIR_DATOS", tmp_path / "data")
    for n in nombres:
        monkeypatch.setattr(dx, n, tmp_path / "data" / getattr(dx, n).name)
    return originales


def test_restaura_la_copia_de_respaldo(carpeta_vacia):
    base = "https://respaldo.example/datos"
    servidor = _Servidor({f"{base}/{nombre}": _Respuesta(contenido) for nombre, contenido in carpeta_vacia.items()})
    assert not dx.datos_disponibles()
    assert dx.restaurar_respaldo(servidor, url_base=base)
    assert dx.datos_disponibles()
    assert dx.ARCHIVO_META.read_bytes() == carpeta_vacia["metadata.json"]
    assert not list(dx.DIR_DATOS.glob("respaldo_*")), "quedó la carpeta temporal"


@pytest.mark.parametrize("dano", ["falta_archivo", "filas_distintas", "parquet_cortado"])
def test_copia_incompleta_no_cambia_nada(carpeta_vacia, dano):
    base = "https://respaldo.example/datos"
    archivos = dict(carpeta_vacia)
    if dano == "falta_archivo":
        del archivos["poblacion.parquet"]
    elif dano == "filas_distintas":  # metadata de otra publicación
        archivos["metadata.json"] = archivos["metadata.json"].replace(b'"filas": ', b'"filas": 1')
    else:
        archivos["delitos.parquet"] = archivos["delitos.parquet"][:100]
    servidor = _Servidor({f"{base}/{nombre}": _Respuesta(contenido) for nombre, contenido in archivos.items()})
    assert not dx.restaurar_respaldo(servidor, url_base=base)
    assert not dx.datos_disponibles()
    assert not [p for p in dx.DIR_DATOS.iterdir()], "la carpeta debe quedar como estaba"


def test_sin_direccion_de_respaldo_no_se_consulta(carpeta_vacia):
    servidor = _Servidor({})
    assert not dx.restaurar_respaldo(servidor, url_base="")
    assert servidor.pedidas == []


@pytest.mark.parametrize("primer_mes, ultimo_mes, falla", [
    ("2015-01-01", "2026-11-01", False),   # un mes más
    ("2015-01-01", "2026-10-01", False),   # mismo periodo (republicación con correcciones)
    ("2026-01-01", "2026-11-01", True),    # solo se encontró el archivo 2026
    ("2015-01-01", "2025-12-01", True),    # solo se encontró el archivo histórico
])
def test_no_se_reemplazan_datos_por_un_periodo_menor(primer_mes, ultimo_mes, falla):
    previa = {"primer_mes": "2015-01-01", "ultimo_mes": "2026-10-01"}
    if falla:
        with pytest.raises(dx.ErrorDatos, match="se conservan los datos actuales"):
            dx._validar_cobertura(previa, primer_mes, ultimo_mes)
    else:
        dx._validar_cobertura(previa, primer_mes, ultimo_mes)
    dx._validar_cobertura({}, primer_mes, ultimo_mes)  # sin datos previos no hay con qué comparar


def _publicacion(descargado, ultimo_mes, sufijo):
    return {"descargado": descargado, "primer_mes": "2015-01-01", "ultimo_mes": ultimo_mes,
            "archivos": [{"nombre": f"Municipal-Delitos-2015-2025_{sufijo}.zip"},
                         {"nombre": f"RNID-Delitos_Municipal-2026-{sufijo}.zip"}]}


def test_registro_de_actualizaciones_una_fila_por_publicacion(tmp_path):
    ruta = tmp_path / "docs" / "actualizaciones.md"
    noviembre = _publicacion("2026-12-19T02:10:37", "2026-11-01", "nov2026")
    assert dx.registrar_actualizacion(ruta, noviembre)
    assert ruta.read_text(encoding="utf-8").startswith("# Actualizaciones de los datos")
    assert not dx.registrar_actualizacion(ruta, {**noviembre, "descargado": "2026-12-20T14:30:00"}), \
        "la misma publicación se registró dos veces"
    assert dx.registrar_actualizacion(ruta, _publicacion("2027-01-20T14:25:00", "2026-12-01", "dic2026"))
    filas = [linea for linea in ruta.read_text(encoding="utf-8").splitlines() if linea.startswith("| 20")]
    assert filas == [
        "| 2027-01-20 | enero 2015 a diciembre 2026 | Municipal-Delitos-2015-2025_dic2026.zip, "
        "RNID-Delitos_Municipal-2026-dic2026.zip |",
        "| 2026-12-19 | enero 2015 a noviembre 2026 | Municipal-Delitos-2015-2025_nov2026.zip, "
        "RNID-Delitos_Municipal-2026-nov2026.zip |",
    ], "la publicación más reciente debe quedar al principio"


def test_el_registro_del_repositorio_tiene_el_formato_que_usa_el_flujo(tmp_path):
    registro = dx.RAIZ / "docs" / "actualizaciones.md"
    copia = tmp_path / registro.name
    copia.write_text(registro.read_text(encoding="utf-8"), encoding="utf-8")
    assert dx.registrar_actualizacion(copia, _publicacion("2099-01-20T00:00:00", "2098-12-01", "prueba"))
    sin_tabla = tmp_path / "sin_tabla.md"
    sin_tabla.write_text("# Otro documento\n", encoding="utf-8")
    with pytest.raises(dx.ErrorDatos, match="no contiene la tabla"):
        dx.registrar_actualizacion(sin_tabla, _publicacion("2099-01-20T00:00:00", "2098-12-01", "prueba"))


def test_catalogo_de_metropolis_incluido():
    metro = pd.read_csv(dx.ARCHIVO_METROPOLIS)
    assert list(metro.columns) == ["metropoli", "tipo", "cve_mun", "municipio", "entidad"]
    assert metro["metropoli"].nunique() == 92
    assert metro.groupby("tipo")["metropoli"].nunique().to_dict() == {
        "Metrópoli municipal": 22, "Zona conurbada": 22, "Zona metropolitana": 48}
    assert len(metro[metro["metropoli"] == "Guadalajara"]) == 7
