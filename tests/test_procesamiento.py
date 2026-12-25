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


# ----------------------------------------------------------------------------- lugares de cualquier nivel

def test_lugares_por_clave(datos):
    jalisco = dp.unidad_por_clave(datos, "e:14")
    assert (jalisco.nombre, jalisco.tipo, len(jalisco.cves)) == ("Jalisco", "Estado", 11)
    zapopan = dp.unidad_por_clave(datos, "m:14120")
    assert (zapopan.nombre, zapopan.cves, zapopan.entidad) == ("Zapopan (Jalisco)", (14120,), "Jalisco")
    laguna = dp.unidad_por_clave(datos, "z:La Laguna")
    assert laguna.nombre == "Zona metropolitana de La Laguna" and {5035, 10007} <= set(laguna.cves)
    assert dp.unidad_por_clave(datos, dp.NACIONAL) == dp.unidad_nacional(datos)
    for invalida in ["e:99", "m:14999", "m:abc", "z:No existe", "x:1", "", "14120"]:
        assert dp.unidad_por_clave(datos, invalida) is None, invalida
    assert [dp.nivel_de_clave(c) for c in ["e:14", "z:La Laguna", "m:14120", dp.NACIONAL]] == [
        "Estados", "Zonas metropolitanas", "Municipios", "Nacional"]
    assert dp.estado_de_clave(datos, "z:La Laguna") == 5 and dp.estado_de_clave(datos, dp.NACIONAL) is None


def test_lugares_del_estado_en_orden(datos):
    lugares = dp.lugares_del_estado(datos, 14)
    claves = list(lugares)
    assert claves[0] == "e:14" and lugares["e:14"] == "Todo el estado"
    assert claves[1] == "z:Guadalajara", "las metrópolis, de la más poblada a la menos poblada"
    municipios = [lugares[c] for c in claves if c.startswith("m:")]
    assert municipios[0] == "Acatlán de Juárez" and municipios.index("El Salto") < municipios.index("Guadalajara")
    assert len(municipios) == 11


def test_tasas_municipales_coinciden_con_la_tabla_comparativa(datos):
    robo = dp.ids_delito(datos, "Robo")
    rapidas = dp.tasas_municipales(datos, robo, dp.ULTIMOS_12)
    unidades = dp.unidades_municipios(datos, 14)
    tabla = dp.tabla_comparativa(datos, unidades, robo, dp.ULTIMOS_12)
    for u in unidades:
        assert rapidas.loc[u.cves[0], "tasa"] == pytest.approx(tabla.loc[u.nombre, "tasa"])


# ----------------------------------------------------------------------------- periodos y posiciones

def test_periodo_acumulado_del_anio(datos):
    opciones = dp.opciones_ventana(datos)
    assert opciones[:2] == [dp.ULTIMOS_12, "Enero a octubre 2026"]
    inicio, fin, inicio_ant, fin_ant = dp.ventana(datos, "Enero a octubre 2026")
    assert (inicio, fin) == (pd.Timestamp("2026-01-01"), pd.Timestamp("2026-10-01"))
    assert (inicio_ant, fin_ant) == (pd.Timestamp("2025-01-01"), pd.Timestamp("2025-10-01"))
    assert dp.periodos_anuales(datos)[-1][0] == "2026 (enero a octubre)"
    assert dp.periodos_anuales(datos)[0][0] == "2015"


def test_posiciones_anuales(datos):
    unidades = dp.unidades_municipios(datos, 14)
    posiciones, tasas = dp.posiciones_anuales(datos, unidades)
    assert list(posiciones.index) == [p[0] for p in dp.periodos_anuales(datos)]
    for periodo, fila in posiciones.iterrows():
        assert sorted(fila.dropna().astype(int)) == list(range(1, fila.notna().sum() + 1)), periodo
        assert fila.idxmin() == tasas.loc[periodo].idxmax(), "la posición 1 es la tasa más alta"


def test_delito_de_categorias(datos):
    assert dp.delito_de_categorias(datos) == (None, dp.TODOS_LOS_DELITOS, None)
    ids, nombre, nivel = dp.delito_de_categorias(datos, "Robo", "Robo de vehículo automotor", "Con violencia")
    assert (nombre, nivel) == ("Robo de vehículo automotor › Con violencia", "modalidad") and len(ids) >= 1
    assert dp.delito_de_categorias(datos, "Robo")[1:] == ("Robo", "tipo")
    assert dp.categorias_vigentes(datos, "Robo", "Robo a casa habitación")
    assert not dp.categorias_vigentes(datos, "Robo", "No existe")
    assert not dp.categorias_vigentes(datos, None, "Robo a casa habitación")


def test_texto_del_delito_en_la_direccion():
    from incidencia import enlace
    for categorias in [("Robo", None, None), ("Robo", "Robo de vehículo automotor", "Con violencia"),
                       (None, None, None)]:
        assert enlace.categorias_de_texto(enlace.texto_delito(categorias)) == categorias
    assert enlace.texto_delito(("Homicidio", "Homicidio doloso", None)) == "Homicidio|Homicidio doloso|"
    assert enlace.categorias_de_texto(None) is None


def test_meses_fuera_de_lo_habitual():
    from incidencia import componentes as ui
    fechas = pd.date_range("2020-01-01", periods=48, freq="MS")
    tendencia = pd.Series(100.0, index=fechas)
    estacionalidad = pd.Series(np.tile(np.linspace(-5, 5, 12), 4), index=fechas)
    residual = pd.Series(np.random.default_rng(0).normal(0, 1, 48), index=fechas)
    residual.iloc[30] = 25  # un mes muy por encima de lo esperado
    tabla = pd.DataFrame({"Original": tendencia + estacionalidad + residual, "Tendencia": tendencia,
                          "Estacionalidad": estacionalidad, "Residual": residual})
    atipicos = ui.meses_atipicos(tabla)
    assert atipicos.index[0] == fechas[30] and atipicos["diferencia_pct"].iloc[0] > 20
