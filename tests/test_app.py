"""La app completa con AppTest: cada página y cada nivel deben mostrarse sin errores."""
import pytest
from streamlit.navigation import page as modulo_pagina
from streamlit.testing.v1 import AppTest

from conftest import RAIZ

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
    app.radio(key="p_evo_grafica").set_value("Mapa de calor").run()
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
    app.sidebar.radio(key="metro_tipo").set_value("Metrópoli municipal").run()
    sin_errores(app, "metrópolis municipales")
    app.sidebar.radio(key="metro_tipo").set_value("Todas").run()
    app.sidebar.selectbox(key="metro_estado").set_value(14).run()
    opciones = app.sidebar.multiselect(key="sel_metro_Todas_14").options
    assert "Guadalajara" in opciones and "Guadalajara (AMG, 10 municipios)" in opciones
    assert "La Laguna" not in opciones


def test_municipios_de_un_estado(app):
    app.sidebar.radio(key="nivel").set_value("Municipios").run()
    ir(app, "comparar")
    assert any("Seleccione un estado o una zona" in i.value for i in app.info)
    app.sidebar.selectbox(key="mun_estado").set_value(14).run()
    app.sidebar.button(key="todos_mun_14").click().run()
    recorrer(app, "Municipios de Jalisco")
    ir(app, "comparar")
    assert "metropoli" in app.dataframe[0].value.columns


def test_municipios_de_una_zona_metropolitana(app):
    app.sidebar.radio(key="nivel").set_value("Municipios").run()
    app.sidebar.radio(key="mun_agrupar").set_value("Por zona metropolitana").run()
    app.sidebar.selectbox(key="mun_metro").set_value("Guadalajara").run()
    assert len(app.sidebar.multiselect(key="sel_munmet_Guadalajara").options) == 7
    recorrer(app, "ZM Guadalajara")
    ir(app, "evolucion")
    assert any("Referencia:** Total Guadalajara" in c.value for c in app.caption)


def test_municipio_sin_poblacion(app):
    app.sidebar.radio(key="nivel").set_value("Municipios").run()
    app.sidebar.selectbox(key="mun_estado").set_value(24).run()
    app.sidebar.multiselect(key="sel_mun_24").set_value(["Villa de Pozos"]).run()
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
