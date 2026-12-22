"""La app completa con AppTest: cada página y cada nivel deben mostrarse sin errores."""
import json

import pytest
from streamlit.navigation import page as modulo_pagina
from streamlit.testing.v1 import AppTest

from conftest import RAIZ
from incidencia.lugares import SIN_METROPOLI

# Inicio y la Guía van primero para que cada recorrido termine en una sección con el recuadro de lugares.
PAGINAS = ["inicio", "guia", "mapa", "comparar", "evolucion", "tipos-de-delito", "delitos-al-alza"]
_hash = getattr(modulo_pagina, "calc_hash", None) or modulo_pagina.calc_md5


def ir(at: AppTest, url_path: str) -> AppTest:
    """Cambia a una página registrada con st.Page(url_path=...) (AppTest.switch_page solo acepta archivos)."""
    at._page_hash = _hash(url_path)
    return at.run()


def sin_errores(at: AppTest, donde: str) -> None:
    assert not at.exception, f"{donde}: {[e.value for e in at.exception]}"
    avisos = [w.value for w in at.warning if "Session State" in w.value]
    assert not avisos, f"{donde}: {avisos}"


def recorrer(at: AppTest, etiqueta: str, paginas=PAGINAS) -> None:
    for url in paginas:
        sin_errores(ir(at, url), f"{etiqueta} › {url}")


@pytest.fixture
def app(datos):
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=120)
    at.run()
    sin_errores(at, "primer run")
    return ir(at, "comparar")  # el recuadro «1. Lugares» está en las secciones de análisis


def test_estados_es_el_nivel_inicial(app):
    assert app.radio(key="nivel").value == "Estados"
    assert len(app.multiselect(key="sel_estados").value) == 5
    recorrer(app, "Estados")


def test_botones_de_seleccion(app):
    app.button(key="todos_estados").click().run()
    assert len(app.multiselect(key="sel_estados").value) == 5
    app.button(key="ninguno_estados").click().run()
    assert app.multiselect(key="sel_estados").value == []
    recorrer(app, "Estados sin selección")
    app.button(key="top_estados").click().run()
    assert len(app.multiselect(key="sel_estados").value) == 5


def test_vistas_de_evolucion(app):
    ir(app, "evolucion")
    for vista in ["Comparar en el tiempo", "Tendencia y estacionalidad", "Aporte al total"]:
        app.radio(key="p_evo_vista").set_value(vista).run()
        sin_errores(app, vista)
    app.radio(key="p_evo_vista").set_value("Comparar en el tiempo").run()
    app.radio(key="p_evo_grafica_estados").set_value("Mapa de calor").run()
    app.radio(key="p_evo_periodo").set_value("Anual").run()
    app.select_slider[0].set_range(2018, 2022).run()
    sin_errores(app, "mapa de calor anual 2018-2022")


def test_lo_elegido_se_conserva_al_cambiar_de_pagina(app):
    ir(app, "comparar")
    app.radio(key="p_comp_orden").set_value("Número de delitos").run()
    ir(app, "evolucion")
    ir(app, "comparar")
    assert app.radio(key="p_comp_orden").value == "Número de delitos"


def test_zonas_metropolitanas(app):
    app.radio(key="nivel").set_value("Zonas metropolitanas").run()
    recorrer(app, "Metrópolis")
    # Concordancia de género: «las zonas metropolitanas», no «los zonas metropolitanas».
    ir(app, "delitos-al-alza")
    assert "Todas las zonas metropolitanas" in app.radio(key="p_alza_alcance").options
    for pagina in ["mapa", "comparar", "evolucion", "tipos-de-delito", "delitos-al-alza"]:
        ir(app, pagina)
        textos = [e.value for e in [*app.caption, *app.markdown]]
        assert not any(m in t for t in textos for m in ("los zonas", "un zona ", "zonas metropolitanas elegidos")), pagina
    app.selectbox(key="metro_tipo").set_value("Metrópoli municipal").run()
    sin_errores(app, "metrópolis municipales")
    app.selectbox(key="metro_tipo").set_value("Todas").run()
    app.selectbox(key="metro_estado").set_value(14).run()
    opciones = app.multiselect(key="sel_metro_Todas_14").options
    assert "Guadalajara" in opciones and not any("AMG" in o for o in opciones)
    assert "La Laguna" not in opciones


def test_municipios_eligen_la_metropoli_del_estado(app):
    app.radio(key="nivel").set_value("Municipios").run()
    ir(app, "comparar")
    assert any("Seleccione un estado para comparar sus municipios" in i.value for i in app.info)
    app.selectbox(key="mun_estado").set_value(14).run()
    # Se elige sola la metrópoli más poblada, con sus municipios seleccionados y su total como referencia.
    assert app.selectbox(key="mun_metro_14").value == "Guadalajara"
    seleccion = app.multiselect(key="sel_mun_14_Guadalajara")
    assert len(seleccion.options) == 11 and len(seleccion.value) == 7
    recorrer(app, "Jalisco › ZM Guadalajara")
    ir(app, "evolucion")
    assert any("Referencia:** Total zona metropolitana de Guadalajara" in c.value for c in app.caption)
    ir(app, "comparar")
    assert "metropoli" in app.dataframe[0].value.columns


def test_municipios_sin_metropoli_usan_el_total_del_estado(app):
    app.radio(key="nivel").set_value("Municipios").run()
    app.selectbox(key="mun_estado").set_value(14).run()
    app.selectbox(key="mun_metro_14").set_value(SIN_METROPOLI).run()
    app.button(key="todos_mun_14").click().run()
    assert len(app.multiselect(key="sel_mun_14").value) == 11
    recorrer(app, "Municipios de Jalisco")
    ir(app, "evolucion")
    assert any("Referencia:** Total Jalisco" in c.value for c in app.caption)


def test_metropoli_de_un_solo_municipio_usa_el_total_del_estado(app):
    app.radio(key="nivel").set_value("Municipios").run()
    app.selectbox(key="mun_estado").set_value(14).run()
    app.selectbox(key="mun_metro_14").set_value("Puerto Vallarta").run()
    assert app.multiselect(key="sel_mun_14_Puerto Vallarta").value == ["Puerto Vallarta"]
    ir(app, "evolucion")
    assert any("Referencia:** Total Jalisco" in c.value for c in app.caption)


def test_metropoli_de_varios_estados(app):
    app.radio(key="nivel").set_value("Municipios").run()
    app.selectbox(key="mun_estado").set_value(5).run()
    assert app.selectbox(key="mun_metro_5").value == "La Laguna"
    assert any("municipios de Durango" in c.value for c in app.caption)
    recorrer(app, "Coahuila › La Laguna")


def test_municipio_sin_poblacion(app):
    app.radio(key="nivel").set_value("Municipios").run()
    app.selectbox(key="mun_estado").set_value(24).run()
    app.multiselect(key="sel_mun_24_San Luis Potosí").set_value(["Villa de Pozos"]).run()
    recorrer(app, "Villa de Pozos")
    ir(app, "evolucion")
    app.radio(key="p_evo_vista").set_value("Tendencia y estacionalidad").run()
    sin_errores(app, "Villa de Pozos › tendencia")


ANALISIS = ["mapa", "comparar", "evolucion", "tipos-de-delito", "delitos-al-alza"]


def test_el_delito_se_elige_en_las_secciones_de_analisis(app):
    claves = lambda at: [s.key for s in at.selectbox if s.key and s.key.startswith("p_delito")]  # noqa: E731
    assert not claves(ir(app, "inicio")), "Inicio no usa el filtro de delito"
    for url in ANALISIS:
        assert "p_delito_tipo" in claves(ir(app, url)), url
    assert not claves(ir(app, "guia"))


def test_el_filtro_solo_ofrece_categorias_vigentes(app):
    ir(app, "comparar")
    opciones = app.selectbox(key="p_delito_tipo").options
    assert "Violación" in opciones and "Tortura" in opciones
    assert "Violación simple" not in opciones, "ahora es subtipo de Violación"
    assert not [o for o in opciones if "(" in o]
    app.selectbox(key="p_delito_tipo").set_value("Extorsión").run()
    # De la más a la menos frecuente en el país.
    assert app.selectbox(key="p_delito_subtipo_Extorsión").options == ["Todos los subtipos",
                                                                       "Extorsión presencial",
                                                                       "Extorsión por otros medios"]
    ir(app, "tipos-de-delito")
    sin_errores(app, "Extorsión › tipos de delito")
    assert [c for c in app.caption if "Clasificación anterior:** «Extorsión» reúne" in c.value]


def test_todos_los_delitos_se_conserva_como_opcion_elegida(app):
    """Al volver a una sección, «Todos los delitos» debe seguir elegido y no quedar como lista vacía."""
    for url in ["evolucion", "inicio", "comparar"]:
        ir(app, url)
    delito = app.selectbox(key="p_delito_tipo")
    assert delito.value == "Todos los delitos" and delito.index == 0
    app.selectbox(key="p_delito_tipo").set_value("Robo").run()
    ir(app, "evolucion")
    subtipo = app.selectbox(key="p_delito_subtipo_Robo")
    assert subtipo.value == "Todos los subtipos" and subtipo.index == 0


@pytest.mark.parametrize("tipo", ["Homicidio", "Violación", "Extorsión", "Tortura"])
def test_filtro_de_delito(app, tipo):
    ir(app, "comparar")
    app.selectbox(key="p_delito_tipo").set_value(tipo).run()
    for url in ANALISIS:
        ir(app, url)
        sin_errores(app, f"{tipo} › {url}")
        assert app.selectbox(key="p_delito_tipo").value == tipo, f"la elección se conserva en {url}"
    nuevo = [i.value for i in app.info if "se registra a partir de" in i.value]
    assert bool(nuevo) == (tipo == "Tortura")


def test_categoria_nueva_en_todas_las_vistas(app):
    ir(app, "evolucion")
    app.selectbox(key="p_delito_tipo").set_value("Tortura").run()
    for vista in ["Comparar en el tiempo", "Tendencia y estacionalidad", "Aporte al total"]:
        app.radio(key="p_evo_vista").set_value(vista).run()
        sin_errores(app, f"Tortura › {vista}")
    ir(app, "comparar")
    app.selectbox(key="p_comp_ventana").set_value("2025").run()
    sin_errores(app, "Tortura › Comparar 2025")
    assert [i for i in app.info if "No hay cifras" in i.value]
    ir(app, "delitos-al-alza")
    app.radio(key="p_alza_ventana").set_value("1 año").run()
    sin_errores(app, "Tortura › alza 1 año")
    assert [i for i in app.info if "una sola de las dos metodologías" in i.value]


def test_subtipo_y_modalidad(app):
    ir(app, "tipos-de-delito")
    app.selectbox(key="p_delito_tipo").set_value("Robo").run()
    app.selectbox(key="p_delito_subtipo_Robo").set_value("Robo de vehículo automotor").run()
    app.selectbox(key="p_delito_modalidad_Robo_Robo de vehículo automotor").set_value("Con violencia").run()
    recorrer(app, "Robo de vehículo › Con violencia", ANALISIS)


def test_delitos_al_alza(app):
    ir(app, "delitos-al-alza")
    app.radio(key="p_alza_alcance").set_value("todos").run()
    app.toggle(key="p_alza_graficas").set_value(True).run()
    sin_errores(app, "alza con gráficas")
    app.number_input(key="p_alza_minimo").set_value(100_000).run()
    sin_errores(app, "alza sin resultados")


def test_actualizacion_automatica_fallida_no_interrumpe_la_app(datos, monkeypatch):
    """Si el SESNSP cambia sus enlaces, la revisión automática falla sin mostrar el detalle técnico."""
    from incidencia import descarga as dx
    from incidencia import procesamiento as dp

    def falla(**_):
        raise dx.ErrorDatos("detalle técnico de la falla")

    monkeypatch.setattr(dp, "ACTUALIZAR_AUTOMATICAMENTE", True)
    monkeypatch.setattr(dx, "revisar_actualizacion", lambda *_: (True, []))
    monkeypatch.setattr(dx, "actualizar_datos", falla)
    monkeypatch.setitem(dp._estado_revision(), "ultima", 0.0)
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=120).run()
    sin_errores(at, "actualización fallida")
    assert not at.error, [e.value for e in at.error]
    estado = next(b.label for b in at.main.children.values() if b.type == "status")
    assert estado.startswith("No fue posible obtener la publicación más reciente del SESNSP"), estado
    assert "Panorama nacional" in [h.value for h in at.header], "la app debe seguir con los datos que tiene"
    assert ir(at, "comparar").radio(key="nivel").value == "Estados"
    assert dx.datos_disponibles()


def test_sin_barra_lateral_y_lugares_dentro_de_cada_seccion(app):
    for url in PAGINAS:
        ir(app, url)
        sin_errores(app, url)
        assert not app.sidebar.children, f"{url} no debe tener barra lateral"
    for url in ["inicio", "guia"]:
        assert not [r for r in ir(app, url).radio if r.key == "nivel"], f"{url} no usa los filtros de lugares"
    for url in ANALISIS:
        assert ir(app, url).radio(key="nivel").value == "Estados", url
        assert not [b for b in app.button if b.key == "buscar_actualizacion"], url
    assert [b for b in ir(app, "guia").button if b.key == "buscar_actualizacion"], "el botón va en la Guía"


def test_cada_seccion_muestra_solo_los_controles_de_lugares_que_usa(app):
    multiselect = lambda at: [m.key for m in at.multiselect if m.key and m.key.startswith("sel_")]  # noqa: E731
    for url in ["comparar", "evolucion", "tipos-de-delito"]:
        assert multiselect(ir(app, url)) == ["sel_estados"], url
    # El mapa muestra todos los lugares del nivel: sin lista de lugares.
    assert not multiselect(ir(app, "mapa"))
    # Delitos al alza: la lista aparece solo con «Selección».
    ir(app, "delitos-al-alza")
    assert multiselect(app) == ["sel_estados"]
    app.radio(key="p_alza_alcance").set_value("todos").run()
    assert not multiselect(app)
    ir(app, "comparar")
    assert len(app.multiselect(key="sel_estados").value) == 5, "la lista se conserva aunque no se muestre"
    # Municipios en el mapa: solo el estado; la metrópoli elegida se conserva para las demás secciones.
    app.radio(key="nivel").set_value("Municipios").run()
    app.selectbox(key="mun_estado").set_value(14).run()
    ir(app, "mapa")
    assert not multiselect(app)
    assert not [s for s in app.selectbox if (s.key or "").startswith("mun_metro_")]
    ir(app, "comparar")
    assert app.selectbox(key="mun_metro_14").value == "Guadalajara"
    assert len(app.multiselect(key="sel_mun_14_Guadalajara").value) == 7


def test_la_seleccion_se_conserva_al_pasar_por_inicio_y_guia(app):
    app.radio(key="nivel").set_value("Municipios").run()
    app.selectbox(key="mun_estado").set_value(14).run()
    app.selectbox(key="mun_metro_14").set_value("Puerto Vallarta").run()
    app.selectbox(key="mun_metro_14").set_value("Guadalajara").run()
    app.multiselect(key="sel_mun_14_Guadalajara").set_value(["Zapopan", "Tonalá"]).run()
    for url in ["inicio", "guia", "evolucion"]:
        ir(app, url)
        sin_errores(app, url)
    assert app.radio(key="nivel").value == "Municipios"
    assert app.selectbox(key="mun_estado").value == 14
    assert app.selectbox(key="mun_metro_14").value == "Guadalajara"
    assert app.multiselect(key="sel_mun_14_Guadalajara").value == ["Zapopan", "Tonalá"]

    app.radio(key="nivel").set_value("Zonas metropolitanas").run()
    app.selectbox(key="metro_tipo").set_value("Zona metropolitana").run()
    app.selectbox(key="metro_estado").set_value(14).run()
    ir(app, "inicio")
    ir(app, "comparar")
    assert app.selectbox(key="metro_tipo").value == "Zona metropolitana"
    assert app.selectbox(key="metro_estado").value == 14


def test_estado_sin_elegir_se_conserva_al_pasar_por_inicio(app):
    app.radio(key="nivel").set_value("Municipios").run()
    ir(app, "inicio")
    ir(app, "comparar")
    sin_errores(app, "municipios sin estado")
    assert app.selectbox(key="mun_estado").value is None
    assert any("Seleccione un estado para comparar sus municipios" in i.value for i in app.info)


def test_inicio_tarjetas_con_dato_actual_y_boton(app):
    ir(app, "inicio")
    assert [b.key for b in app.button if (b.key or "").startswith("ir_")] == [
        "ir_mapa", "ir_comparar", "ir_evolucion", "ir_delitos", "ir_alza"]
    datos = [c.value for c in app.caption if c.value.startswith("**Dato actual.**")]
    assert len(datos) == 5, datos
    assert [b.label for b in app.button if (b.key or "").startswith("ir_")][1] == "Consultar la clasificación"
    app.button(key="ir_alza").click().run()
    sin_errores(app, "botón de la tarjeta")
    assert app.title[0].value == "Delitos al alza"
    ir(app, "inicio").button(key="ir_mapa").click().run()
    assert app.title[0].value == "Mapa"


def test_periodos_del_dato_de_inicio():
    import pandas as pd

    from incidencia.paginas.inicio import _cantidad, _meses
    mes = pd.Timestamp
    assert _meses(mes("2026-11-01"), mes("2026-11-01")) == "en noviembre de 2026"
    assert _meses(mes("2026-09-01"), mes("2026-11-01")) == "de septiembre a noviembre de 2026"
    assert _meses(mes("2025-12-01"), mes("2026-02-01")) == "de diciembre de 2025 a febrero de 2026"
    assert _cantidad(2_007_736, "delitos") == "2.01 millones de delitos"
    assert _cantidad(12_345, "delitos") == "12,345 delitos"
    assert _cantidad(1_653_418) == "1.65 millones"


# ----------------------------------------------------------------------------- Mapa y Tipos de delito

def graficas(at: AppTest) -> list:
    """Especificación de cada gráfica de Altair (el nombre del elemento cambió en Streamlit 1.51)."""
    elementos = at.get("vega_lite_chart") + at.get("arrow_vega_lite_chart")
    return [json.loads(g.proto.spec) for g in elementos]


def areas_del_mapa(at: AppTest) -> list:
    """Propiedades de cada área del mapa de coropletas (estados o municipios)."""
    spec = graficas(at)[0]
    assert "data" not in spec and "datasets" not in spec, "la geometría debe ir dentro de la capa (Streamlit 1.50)"
    return [f["properties"] for f in spec["layer"][0]["data"]["values"]]


@pytest.mark.parametrize("indicador", ["Tasa por 100 mil hab.", "Número de delitos", "Cambio % anual"])
def test_mapa_de_estados(app, indicador):
    ir(app, "mapa")
    app.radio(key="p_mapa_indicador").set_value(indicador).run()
    sin_errores(app, f"mapa › {indicador}")
    areas = areas_del_mapa(app)
    assert len(areas) == 32, "se dibujan todos los estados"
    con_cifras = {a["nombre"] for a in areas if a["valor"] is not None}
    assert {"Aguascalientes", "Jalisco", "San Luis Potosí"} <= con_cifras
    assert "Sin cifras" in {a["nombre"] for a in areas}, "los estados sin datos sintéticos van en gris"
    assert any("Nacional:" in c.value for c in app.caption), "el valor de referencia se indica junto al periodo"
    assert len(app.dataframe) == 1


def test_mapa_de_municipios_pide_el_estado(app):
    ir(app, "mapa")
    app.radio(key="nivel").set_value("Municipios").run()
    assert any("Seleccione un estado" in i.value for i in app.info)
    assert not graficas(app)
    app.selectbox(key="mun_estado").set_value(14).run()
    sin_errores(app, "mapa › municipios de Jalisco")
    areas = areas_del_mapa(app)
    assert len(areas) == 125 and {a["cve_ent"] for a in areas} == {14}, "todos los municipios de Jalisco"
    zapopan = next(a for a in areas if a["cve_mun"] == 14120)
    assert zapopan["nombre"] == "Zapopan" and zapopan["valor"] > 0
    # Un municipio sin población de CONAPO tiene delitos, pero no tasa.
    app.selectbox(key="mun_estado").set_value(24).run()
    pozos = next(a for a in areas_del_mapa(app) if a["cve_mun"] == 24059)
    assert pozos["valor"] is None and pozos["delitos"] > 0


def test_mapa_de_metropolis(app):
    ir(app, "mapa")
    app.radio(key="nivel").set_value("Zonas metropolitanas").run()
    for indicador in ["Tasa por 100 mil hab.", "Cambio % anual"]:
        app.radio(key="p_mapa_indicador").set_value(indicador).run()
        sin_errores(app, f"mapa › metrópolis › {indicador}")
        assert len(graficas(app)) == 1 and "layer" in graficas(app)[0], "círculos sobre los estados"
    nombres = set(app.dataframe[0].value["nombre"])
    assert {"Guadalajara", "La Laguna"} <= nombres
    app.selectbox(key="metro_estado").set_value(14).run()
    sin_errores(app, "mapa › metrópolis de Jalisco")
    assert "La Laguna" not in set(app.dataframe[0].value["nombre"])


def test_tipos_de_delito_compara_varios_lugares(app):
    ir(app, "tipos-de-delito")
    assert len(app.multiselect(key="sel_estados").value) == 5
    subtitulos = lambda: [s.value for s in app.subheader]  # noqa: E731
    assert "Todos los delitos: comparación entre lugares" in subtitulos()
    assert "Subcategorías de todos los delitos por lugar" in subtitulos()
    assert len(graficas(app)) == 2, "barras por lugar y mapa de calor"
    for indicador in ["Número de delitos", "Cambio % anual", "Tasa por 100 mil hab."]:
        app.radio(key="p_del_indicador").set_value(indicador).run()
        sin_errores(app, f"tipos de delito › {indicador}")
    app.selectbox(key="p_delito_tipo").set_value("Robo").run()
    assert "Subcategorías de Robo por lugar" in subtitulos()
    # Un subtipo con una sola modalidad no tiene subcategorías: solo la comparación entre lugares.
    app.selectbox(key="p_delito_subtipo_Robo").set_value("Robo a casa habitación").run()
    sin_errores(app, "Robo a casa habitación")
    assert len(graficas(app)) == 1 and not [s for s in subtitulos() if s.startswith("Subcategorías")]
    assert any("no tiene subcategorías" in c.value for c in app.caption)
    app.button(key="ninguno_estados").click().run()
    assert any("Seleccione al menos un estado" in i.value for i in app.info)
