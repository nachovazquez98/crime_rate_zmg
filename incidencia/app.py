"""Arma la app: descarga inicial, carga de datos y navegación entre páginas.

Se ejecuta desde ``app.py`` en la raíz del proyecto (``streamlit run app.py``).
"""
import streamlit as st

from incidencia import descarga as dx
from incidencia import enlace
from incidencia import procesamiento as dp
from incidencia.lugares import conservar_widgets
from incidencia.paginas import alza, comparar, delitos, evolucion, guia, inicio, mapa, perfil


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
    enlace.restaurar(d)  # una dirección guardada vuelve a abrir la misma consulta
    conservar_widgets()

    # Sin barra lateral: cada sección de análisis elige sus lugares en su propio recuadro «1. Lugares».
    paginas = {
        "inicio": st.Page(lambda: inicio.pagina(d, paginas), title="Inicio", icon=":material/home:",
                          url_path="inicio", default=True),
        "perfil": st.Page(lambda: perfil.pagina(d), title="Perfil de un lugar", icon=":material/location_on:",
                          url_path="perfil"),
        "mapa": st.Page(lambda: mapa.pagina(d), title="Mapa", icon=":material/map:", url_path="mapa"),
        "comparar": st.Page(lambda: comparar.pagina(d), title="Comparar lugares",
                            icon=":material/leaderboard:", url_path="comparar"),
        "evolucion": st.Page(lambda: evolucion.pagina(d), title="Evolución en el tiempo",
                             icon=":material/show_chart:", url_path="evolucion"),
        "delitos": st.Page(lambda: delitos.pagina(d), title="Tipos de delito",
                           icon=":material/category:", url_path="tipos-de-delito"),
        "alza": st.Page(lambda: alza.pagina(d), title="Delitos al alza",
                        icon=":material/trending_up:", url_path="delitos-al-alza"),
        "guia": st.Page(lambda: guia.pagina(d), title="Guía y metodología", icon=":material/menu_book:",
                        url_path="guia"),
    }
    pagina = st.navigation(list(paginas.values()), position="top")
    enlace.elegir_seccion(pagina.url_path)  # la dirección de la página lleva solo lo que usa la sección
    pagina.run()
    enlace.guardar()
