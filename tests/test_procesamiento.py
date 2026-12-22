"""Carga de los datos procesados y cálculos sobre unidades (estados, metrópolis y municipios)."""
import numpy as np
import pandas as pd
import pytest
import sinteticos

from incidencia import procesamiento as dp


def test_fechas_y_cambio_de_metodologia(datos):
    assert datos.fechas[0] == pd.Timestamp("2015-01-01")
    assert datos.fechas[-1] == pd.Timestamp(f"2026-{sinteticos.ULTIMO_MES_RNID:02d}-01")
    assert datos.cambio_metodologia == pd.Timestamp("2026-01-01")


def test_quita_no_especificado_y_reporta_su_peso(datos):
    assert not (datos.municipios.index % 1000 >= 990).any()
    assert not (datos.delitos["cve_mun"] % 1000 >= 990).any()
    assert 0 < datos.excluidos_nacional < 100
    assert datos.excluidos["Jalisco"] > 0
    assert datos.excluidos["Durango"] == 0


def test_nombres_cortos_de_estados(datos):
    entidades = set(datos.municipios["entidad"])
    assert "Coahuila" in entidades and "Coahuila de Zaragoza" not in entidades


def test_nacional_es_la_suma_de_los_estados(datos):
    conteos, poblacion = dp.series(datos, [dp.unidad_nacional(datos), *dp.unidades_estados(datos)])
    estados = [u.nombre for u in dp.unidades_estados(datos)]
    assert np.allclose(conteos["Nacional"], conteos[estados].sum(axis=1))
    assert np.allclose(poblacion["Nacional"], poblacion[estados].sum(axis=1))


def test_tasa_por_100_mil(datos):
    jalisco = dp.unidad_estado(datos, 14)
    fila = dp.tabla_comparativa(datos, [jalisco], None, dp.ULTIMOS_12).iloc[0]
    assert fila["tasa"] == pytest.approx(fila["delitos"] / fila["poblacion"] * 100_000)


def test_municipio_sin_poblacion_cuenta_delitos_pero_no_tasa(datos):
    assert not datos.municipios.loc[24059, "tiene_poblacion"]
    pozos = next(u for u in dp.unidades_municipios(datos, 24) if u.nombre == "Villa de Pozos")
    fila = dp.tabla_comparativa(datos, [pozos], None, dp.ULTIMOS_12).iloc[0]
    assert fila["delitos"] > 0 and np.isnan(fila["tasa"])
    total_slp = dp.tabla_comparativa(datos, [dp.unidad_estado(datos, 24)], None, dp.ULTIMOS_12).iloc[0]
    assert not np.isnan(total_slp["tasa"])


def test_metropolis(datos):
    metros = {u.nombre: u for u in dp.unidades_metropolis(datos)}
    assert len(metros["Guadalajara"].cves) == 7
    assert not any("AMG" in nombre for nombre in metros), "solo metrópolis oficiales, sin agrupaciones particulares"
    assert set(metros["La Laguna"].entidad.split(", ")) == {"Coahuila", "Durango"}
    assert 24059 in metros["San Luis Potosí"].cves, "Villa de Pozos se suma a la metrópoli de su municipio de origen"
    solo_jalisco = {u.nombre for u in dp.unidades_metropolis(datos, cve_ent=14)}
    assert "La Laguna" not in solo_jalisco and "Guadalajara" in solo_jalisco
    assert {u.tipo for u in dp.unidades_metropolis(datos, "Zona metropolitana")} == {"Zona metropolitana"}


def test_municipios_de_una_metropoli_con_su_total_como_referencia(datos):
    referencia = dp.unidad_metropoli(datos, "Guadalajara")
    municipios = dp.unidades_municipios(datos, cves=referencia.cves)
    assert referencia.nombre == "Total zona metropolitana de Guadalajara"
    assert len(municipios) == 7
    conteos, _ = dp.series(datos, [referencia, *municipios])
    assert np.allclose(conteos[referencia.nombre], conteos[[m.nombre for m in municipios]].sum(axis=1))
    assert dp.metropoli_de(datos)[14039] == "Guadalajara"


def test_metropolis_del_estado_de_la_mas_poblada_a_la_menos_poblada(datos):
    jalisco = [m.nombre for m in dp.metropolis_del_estado(datos, 14)]
    assert jalisco[0] == "Guadalajara" and "Puerto Vallarta" in jalisco
    # La Laguna abarca Coahuila y Durango: aparece en los dos estados con todos sus municipios.
    for cve_ent in (5, 10):
        laguna = dp.metropolis_del_estado(datos, cve_ent)[0]
        assert laguna.nombre == "La Laguna" and len(laguna.cves) == 2
    assert all(dp.metropolis_del_estado(datos, cve) for cve in dp.estados(datos).index)


def test_filtro_de_delito(datos):
    homicidio = dp.ids_delito(datos, "Homicidio")
    total, _ = dp.series(datos, [dp.unidad_nacional(datos)])
    solo, _ = dp.series(datos, [dp.unidad_nacional(datos)], homicidio)
    assert 0 < solo["Nacional"].sum() < total["Nacional"].sum()


def test_periodos_incompletos_se_omiten(datos):
    conteos, poblacion = dp.series(datos, [dp.unidad_nacional(datos)])
    anual, tasa = dp.por_periodo(conteos, poblacion, "Anual")
    assert anual.index[-1].year == 2025
    assert dp.periodo_incompleto(datos, "Anual") == "2026"
    assert dp.periodo_incompleto(datos, "Mensual") is None
    assert tasa.notna().all().all()


def test_ventanas_y_cambio_de_metodologia(datos):
    assert dp.ventana_cruza_cambio(datos, 12)
    assert not dp.ventana_cruza_cambio(datos, 3)
    assert dp.opciones_ventana(datos)[0] == dp.ULTIMOS_12
    assert "2026" not in dp.opciones_ventana(datos), "2026 aún no está completo"


def test_composicion_suma_100(datos):
    tabla = dp.tabla_composicion(datos, dp.unidad_nacional(datos), "tipo", None, dp.ULTIMOS_12)
    assert tabla["porcentaje"].sum() == pytest.approx(100)


def test_tendencia(datos):
    tabla, sin_base, no_comparables = dp.tabla_tendencia(datos, list(dp.unidades_estados(datos)), "subtipo", 3, 1,
                                                         None)
    assert not tabla.empty
    assert tabla["cambio_pct"].is_monotonic_decreasing
    assert sin_base >= 0
    assert no_comparables == 0, "3 meses no incluyen el cambio de metodología"


def test_tendencia_no_compara_categorias_de_una_sola_metodologia(datos):
    tabla, _, no_comparables = dp.tabla_tendencia(datos, list(dp.unidades_estados(datos)), "subtipo", 12, 1, None)
    assert no_comparables > 0
    assert not tabla["delito"].isin(["Extorsión", "Extorsión presencial", "Tortura"]).any()
    assert tabla["delito"].isin(["Violación simple", "Homicidio doloso"]).any()


# ----------------------------------------------------------------------------- catálogo de delitos

def test_homologacion_une_cada_categoria_con_su_equivalente(datos):
    assert "Violación simple" not in set(datos.catalogo["tipo"])
    ids = dp.ids_delito(datos, "Violación", "Violación simple")
    filas = datos.catalogo.loc[list(ids)]
    assert filas["en_anterior"].any() and filas["en_rnid"].any()
    conteos, _ = dp.series(datos, [dp.unidad_nacional(datos)], ids)
    serie = conteos["Nacional"]
    assert serie.notna().all()
    assert serie[serie.index < datos.cambio_metodologia].sum() > 0
    assert serie[serie.index >= datos.cambio_metodologia].sum() > 0


def test_opciones_del_filtro_son_las_vigentes(datos):
    vigente = dp.catalogo_vigente(datos)
    assert vigente["en_rnid"].all()
    assert set(vigente.loc[vigente["tipo"] == "Extorsión", "subtipo"]) == {"Extorsión presencial",
                                                                          "Extorsión por otros medios"}
    # El subtipo anterior sin equivalente no se ofrece, pero sigue sumado en el total del tipo.
    conteos, _ = dp.series(datos, [dp.unidad_nacional(datos)], dp.ids_delito(datos, "Extorsión"))
    assert conteos["Nacional"][conteos.index < datos.cambio_metodologia].sum() > 0


def test_categoria_nueva_sin_cifras_antes_del_cambio(datos):
    ids = dp.ids_delito(datos, "Tortura")
    assert dp.solo_desde_cambio(datos, ids)
    assert not dp.solo_desde_cambio(datos, dp.ids_delito(datos, "Violación"))
    assert not dp.solo_desde_cambio(datos, None)
    conteos, _ = dp.series(datos, [dp.unidad_nacional(datos)], ids)
    antes = conteos.index < datos.cambio_metodologia
    assert conteos[antes].isna().all().all(), "antes de 2026 no hay cifra, no cero"
    assert conteos[~antes].notna().all().all()
    anual, _ = dp.por_periodo(conteos, None, "Anual")
    assert anual.isna().all().all(), "los años previos quedan vacíos y 2026 está incompleto"
    anio_previo = str(datos.cambio_metodologia.year - 1)
    assert dp.tabla_comparativa(datos, [dp.unidad_nacional(datos)], ids, anio_previo)["delitos"].isna().all()
    reciente = dp.tabla_comparativa(datos, [dp.unidad_nacional(datos)], ids, dp.ULTIMOS_12).iloc[0]
    assert reciente["delitos"] > 0 and pd.isna(reciente["cambio_pct"])


def test_composicion_no_compara_categorias_de_una_sola_metodologia(datos):
    tabla = dp.tabla_composicion(datos, dp.unidad_nacional(datos), "subtipo", dp.ids_delito(datos, "Extorsión"),
                                 dp.ULTIMOS_12)
    assert tabla["cambio_pct"].isna().all()
    assert pd.isna(tabla.loc["Extorsión presencial", "delitos_anteriores"])
    completa = dp.tabla_composicion(datos, dp.unidad_nacional(datos), "subtipo", None, "2025")
    assert completa.loc["Homicidio doloso", "cambio_pct"] == completa.loc["Homicidio doloso", "cambio_pct"]  # no NaN
    assert "Tortura" not in completa.index


def test_opciones_del_filtro_de_la_mas_a_la_menos_frecuente(datos):
    tipos = dp.opciones_delito(datos)
    assert set(tipos) == set(dp.catalogo_vigente(datos)["tipo"])
    frecuencias = dp._frecuencias(datos.marca)["tipo"]
    assert list(frecuencias.loc[tipos]) == sorted(frecuencias, reverse=True)
    assert tipos.index("Robo") < tipos.index("Homicidio") < tipos.index("Tortura")
    assert dp.opciones_delito(datos, "Robo") == ["Robo de vehículo automotor", "Robo a casa habitación"]
    assert dp.opciones_delito(datos, "Robo", "Robo de vehículo automotor") == ["Sin violencia", "Con violencia"]
    # «Violación simple» cuenta también sus meses de la metodología anterior, ya unidos al nombre vigente.
    assert dp.opciones_delito(datos, "Violación") == ["Violación simple", "Violación equiparada"]


def test_nivel_en_que_se_divide_el_delito_elegido(datos):
    assert dp.nivel_desglose(datos, None, None) == "tipo"
    assert dp.nivel_desglose(datos, None, None, sin_filtro="subtipo") == "subtipo"
    assert dp.nivel_desglose(datos, dp.ids_delito(datos, "Robo"), "tipo") == "subtipo"
    robo_vehiculo = dp.ids_delito(datos, "Robo", "Robo de vehículo automotor")
    assert dp.nivel_desglose(datos, robo_vehiculo, "subtipo") == "modalidad"
    assert dp.nivel_desglose(datos, dp.ids_delito(datos, "Robo", "Robo a casa habitación"), "subtipo") is None
    # Un tipo con un solo subtipo y una sola modalidad no tiene subcategorías.
    assert dp.nivel_desglose(datos, dp.ids_delito(datos, "Homicidio"), "tipo") is None
    assert dp.nivel_desglose(datos, dp.ids_delito(datos, "Extorsión"), "tipo") == "subtipo"
