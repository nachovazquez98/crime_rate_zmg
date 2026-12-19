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


@pytest.mark.parametrize("url, esperado", [
    ("https://a.sharepoint.com/:u:/g/abc?e=1", "https://a.sharepoint.com/:u:/g/abc?e=1&download=1"),
    ("https://a.sharepoint.com/:u:/g/abc?download=0", "https://a.sharepoint.com/:u:/g/abc?download=1"),
    ("https://a-my.sharepoint.com/:u:/r/personal/usr_x/_layouts/15/onedrive.aspx?id=%2Fpersonal%2Fusr%5Fx"
     "%2FDocuments%2FA%2Ezip&parent=%2Fpersonal&share=TOK_1",
     "https://a-my.sharepoint.com/personal/usr_x/_layouts/15/download.aspx?share=TOK_1"),
    ("https://a.sharepoint.com/sites/datos/_layouts/15/onedrive.aspx?id=%2Fsites%2Fdatos%2FA.zip&share=TOK2",
     "https://a.sharepoint.com/sites/datos/_layouts/15/download.aspx?share=TOK2"),
    ("https://drive.google.com/file/d/ABC_1/view",
     "https://drive.usercontent.google.com/download?id=ABC_1&export=download&confirm=t"),
    ("https://www.gob.mx/archivo.zip", "https://www.gob.mx/archivo.zip"),
])
def test_url_de_descarga_directa(url, esperado):
    assert dx._url_descarga(url) == esperado


def test_catalogo_de_metropolis_incluido():
    metro = pd.read_csv(dx.ARCHIVO_METROPOLIS)
    assert list(metro.columns) == ["metropoli", "tipo", "cve_mun", "municipio", "entidad"]
    assert metro["metropoli"].nunique() == 92
    assert metro.groupby("tipo")["metropoli"].nunique().to_dict() == {
        "Metrópoli municipal": 22, "Zona conurbada": 22, "Zona metropolitana": 48}
    assert len(metro[metro["metropoli"] == "Guadalajara"]) == 7
