"""Página de inicio: presentación de la herramienta, panorama nacional e instrucciones de uso."""
import streamlit as st

from incidencia import componentes as ui
from incidencia import procesamiento as dp

SECCIONES = [
    ("comparar", "Comparar lugares", "Qué lugares registran más y menos delitos."),
    ("evolucion", "Evolución en el tiempo", "Cómo han cambiado los delitos desde 2015."),
    ("delitos", "Tipos de delito", "Qué delitos pesan más en un lugar."),
    ("alza", "Delitos al alza", "Qué delitos aumentaron en los meses recientes."),
]


def pagina(d: dp.Datos, paginas: dict) -> None:
    ui.encabezado(
        "Incidencia delictiva en México",
        "Consulta y comparación de los **delitos del fuero común registrados** en los estados, las zonas "
        f"metropolitanas y los municipios de México, de {dp.mes_texto(d.fechas[0])} a "
        f"{dp.mes_texto(d.fechas[-1])}, con datos oficiales del SESNSP y de CONAPO.")

    st.header("Panorama nacional")
    ui.metricas(d, dp.unidad_nacional(d))
    st.caption(f"Últimos 12 meses ({dp.texto_ventana(d, dp.ULTIMOS_12)}). Todos los delitos del fuero común.")

    st.header("Qué se puede consultar")
    columnas = st.columns(len(SECCIONES))
    for columna, (clave, titulo, texto) in zip(columnas, SECCIONES, strict=True):
        with columna.container(border=True):
            st.markdown(f"**{titulo}**")
            st.write(texto)
            st.page_link(paginas[clave], label="Abrir", icon=":material/arrow_forward:")

    st.header("Uso en tres pasos")
    st.markdown(
        "1. Abrir una sección en el **menú superior**.\n"
        "2. En la **barra lateral** (a la izquierda), elegir si se comparan estados, zonas metropolitanas o "
        "municipios, y los lugares que aparecerán en las gráficas.\n"
        "3. En el recuadro **Ajustes** de la sección, elegir el delito y las opciones. Lo elegido se conserva al "
        "cambiar de sección.")
    st.info("**Ejemplo.** Homicidio doloso en los municipios de la zona metropolitana de Monterrey: abrir "
            "**Comparar lugares**; en la barra lateral, elegir **Municipios** y **Nuevo León** (su zona "
            "metropolitana se elige automáticamente); en **Ajustes**, elegir **Homicidio** › **Homicidio doloso**.",
            icon=":material/lightbulb:")

    st.header("Antes de interpretar las cifras")
    st.markdown(
        "Las cifras corresponden a delitos **denunciados** que derivaron en una carpeta de investigación. De "
        "acuerdo con la ENVIPE 2026 del INEGI, el 93.4 % de los delitos ocurridos en 2025 no se denunció o no se "
        "investigó; por ello, sirven para comparar lugares y tendencias, no para estimar el total de delitos "
        "ocurridos.")
    st.page_link(paginas["guia"], label="Conceptos, fuentes y metodología: Guía y metodología",
                 icon=":material/menu_book:")

    st.divider()
    st.caption("La aplicación se encuentra en desarrollo y mejora continua. Para dudas, comentarios o "
               "sugerencias, escriba a ignacio.vperez@alumnos.udg.mx")
