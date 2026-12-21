"""Arma la app: descarga inicial, carga de datos, barra lateral y navegación entre páginas.

Se ejecuta desde ``app.py`` en la raíz del proyecto (``streamlit run app.py``).
"""
import streamlit as st

from incidencia import componentes as ui
from incidencia import descarga as dx
from incidencia import procesamiento as dp
from incidencia.barra_lateral import barra_lateral, conservar_widgets
from incidencia.paginas import alza, comparar, delitos, evolucion, guia, inicio

SECCIONES_ANALISIS = ("comparar", "evolucion", "delitos", "alza")


def main() -> None:
    if not dx.datos_disponibles():
        st.title("Incidencia delictiva en México")
        st.markdown("Herramienta de consulta y comparación de la incidencia delictiva de los estados, zonas "
                    "metropolitanas y municipios de México, con datos abiertos del SESNSP y de CONAPO.")
        st.info("Preparación de los datos: se obtiene la copia más reciente de las cifras oficiales del SESNSP y "
                "de CONAPO ya procesadas y se verifica si el SESNSP publicó cifras posteriores. En ese caso, se "
                "descargan y procesan (alrededor de 180 MB; aproximadamente un minuto). Las consultas "
                "posteriores utilizan los datos ya preparados.", icon=":material/download:")
        if dp.descargar_desde_app():
            st.rerun()
        st.stop()

    dp.revisar_actualizacion_automatica()
    d = dp.cargar_datos(dx.marca_datos())
    conservar_widgets()

    contexto: dict = {}
    paginas = {
        "inicio": st.Page(lambda: inicio.pagina(d, paginas), title="Inicio", icon=":material/home:",
                          url_path="inicio", default=True),
        "comparar": st.Page(lambda: comparar.pagina(d, contexto["ctx"]), title="Comparar lugares",
                            icon=":material/leaderboard:", url_path="comparar"),
        "evolucion": st.Page(lambda: evolucion.pagina(d, contexto["ctx"]), title="Evolución en el tiempo",
                             icon=":material/show_chart:", url_path="evolucion"),
        "delitos": st.Page(lambda: delitos.pagina(d, contexto["ctx"]), title="Tipos de delito",
                           icon=":material/category:", url_path="tipos-de-delito"),
        "alza": st.Page(lambda: alza.pagina(d, contexto["ctx"]), title="Delitos al alza",
                        icon=":material/trending_up:", url_path="delitos-al-alza"),
        "guia": st.Page(lambda: guia.pagina(d), title="Guía y metodología", icon=":material/menu_book:",
                        url_path="guia"),
    }
    navegacion = st.navigation(list(paginas.values()), position="top")
    # Solo las secciones de análisis usan los filtros; Inicio y la Guía se muestran sin barra lateral.
    analisis = navegacion.url_path in {paginas[clave].url_path for clave in SECCIONES_ANALISIS}
    if analisis:
        contexto["ctx"] = barra_lateral(d)
    navegacion.run()
    if not analisis:
        ui.ocultar_barra_lateral_vacia()
