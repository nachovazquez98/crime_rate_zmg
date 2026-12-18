"""La app completa con AppTest: cada página y cada nivel deben mostrarse sin errores."""
import pytest
from streamlit.navigation import page as modulo_pagina
from streamlit.testing.v1 import AppTest

from conftest import RAIZ
from incidencia.barra_lateral import SIN_METROPOLI

PAGINAS = ["inicio", "comparar", "evolucion", "tipos-de-delito", "delitos-al-alza", "guia"]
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
    return at


def test_estados_es_el_nivel_inicial(app):
    assert app.sidebar.radio(key="nivel").value == "Estados"
    assert len(app.sidebar.multiselect(key="sel_estados").value) == 5
    recorrer(app, "Estados")


def test_botones_de_seleccion(app):
    app.sidebar.button(key="todos_estados").click().run()
    assert len(app.sidebar.multiselect(key="sel_estados").value) == 5
    app.sidebar.button(key="ninguno_estados").click().run()
    assert app.sidebar.multiselect(key="sel_estados").value == []
    recorrer(app, "Estados sin selección")
    app.sidebar.button(key="top_estados").click().run()
    assert len(app.sidebar.multiselect(key="sel_estados").value) == 5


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
    app.sidebar.radio(key="nivel").set_value("Zonas metropolitanas").run()
    recorrer(app, "Metrópolis")
    # Concordancia de género: «las zonas metropolitanas», no «los zonas metropolitanas».
    ir(app, "delitos-al-alza")
    assert "Todas las zonas metropolitanas" in app.radio(key="p_alza_alcance").options
    for pagina in ["comparar", "evolucion", "delitos-al-alza"]:
        ir(app, pagina)
        textos = [e.value for e in [*app.caption, *app.sidebar.caption, *app.markdown]]
        assert not any(m in t for t in textos for m in ("los zonas", "un zona ", "zonas metropolitanas elegidos")), pagina
    app.sidebar.radio(key="metro_tipo").set_value("Metrópoli municipal").run()
    sin_errores(app, "metrópolis municipales")
    app.sidebar.radio(key="metro_tipo").set_value("Todas").run()
    app.sidebar.selectbox(key="metro_estado").set_value(14).run()
    opciones = app.sidebar.multiselect(key="sel_metro_Todas_14").options
    assert "Guadalajara" in opciones and not any("AMG" in o for o in opciones)
    assert "La Laguna" not in opciones


def test_municipios_eligen_la_metropoli_del_estado(app):
    app.sidebar.radio(key="nivel").set_value("Municipios").run()
    ir(app, "comparar")
    assert any("Seleccione un estado en la barra lateral" in i.value for i in app.info)
    app.sidebar.selectbox(key="mun_estado").set_value(14).run()
    # Se elige sola la metrópoli más poblada, con sus municipios seleccionados y su total como referencia.
    assert app.sidebar.selectbox(key="mun_metro_14").value == "Guadalajara"
    seleccion = app.sidebar.multiselect(key="sel_mun_14_Guadalajara")
    assert len(seleccion.options) == 11 and len(seleccion.value) == 7
    recorrer(app, "Jalisco › ZM Guadalajara")
    ir(app, "evolucion")
    assert any("Referencia:** Total zona metropolitana de Guadalajara" in c.value for c in app.caption)
    ir(app, "comparar")
    assert "metropoli" in app.dataframe[0].value.columns


def test_municipios_sin_metropoli_usan_el_total_del_estado(app):
    app.sidebar.radio(key="nivel").set_value("Municipios").run()
    app.sidebar.selectbox(key="mun_estado").set_value(14).run()
    app.sidebar.selectbox(key="mun_metro_14").set_value(SIN_METROPOLI).run()
    app.sidebar.button(key="todos_mun_14").click().run()
    assert len(app.sidebar.multiselect(key="sel_mun_14").value) == 11
    recorrer(app, "Municipios de Jalisco")
    ir(app, "evolucion")
    assert any("Referencia:** Total Jalisco" in c.value for c in app.caption)


def test_metropoli_de_un_solo_municipio_usa_el_total_del_estado(app):
    app.sidebar.radio(key="nivel").set_value("Municipios").run()
    app.sidebar.selectbox(key="mun_estado").set_value(14).run()
    app.sidebar.selectbox(key="mun_metro_14").set_value("Puerto Vallarta").run()
    assert app.sidebar.multiselect(key="sel_mun_14_Puerto Vallarta").value == ["Puerto Vallarta"]
    ir(app, "evolucion")
    assert any("Referencia:** Total Jalisco" in c.value for c in app.caption)


def test_metropoli_de_varios_estados(app):
    app.sidebar.radio(key="nivel").set_value("Municipios").run()
    app.sidebar.selectbox(key="mun_estado").set_value(5).run()
    assert app.sidebar.selectbox(key="mun_metro_5").value == "La Laguna"
    assert any("municipios de Durango" in c.value for c in app.sidebar.caption)
    recorrer(app, "Coahuila › La Laguna")


def test_municipio_sin_poblacion(app):
    app.sidebar.radio(key="nivel").set_value("Municipios").run()
    app.sidebar.selectbox(key="mun_estado").set_value(24).run()
    app.sidebar.multiselect(key="sel_mun_24_San Luis Potosí").set_value(["Villa de Pozos"]).run()
    recorrer(app, "Villa de Pozos")
    ir(app, "evolucion")
    app.radio(key="p_evo_vista").set_value("Tendencia y estacionalidad").run()
    sin_errores(app, "Villa de Pozos › tendencia")


@pytest.mark.parametrize("tipo", ["Homicidio", "Violación", "Violación simple"])
def test_filtro_de_delito(app, tipo):
    app.sidebar.selectbox(key="delito_tipo").set_value(tipo).run()
    recorrer(app, tipo, ["comparar", "evolucion", "tipos-de-delito", "delitos-al-alza"])


def test_delitos_al_alza(app):
    ir(app, "delitos-al-alza")
    app.radio(key="p_alza_alcance").set_value("Todos los estados").run()
    app.toggle(key="p_alza_graficas").set_value(True).run()
    sin_errores(app, "alza con gráficas")
    app.number_input(key="p_alza_minimo").set_value(100_000).run()
    sin_errores(app, "alza sin resultados")
