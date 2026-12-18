"""Página de inicio: presentación de la herramienta, panorama nacional e instrucciones de uso."""
import streamlit as st

from incidencia import componentes as ui
from incidencia import procesamiento as dp

SECCIONES = [
    ("comparar", "Comparar lugares",
     "Ordena todos los estados, metrópolis o municipios de mayor a menor. Permite identificar los lugares con "
     "más y menos delitos y compararlos con el total nacional, estatal o metropolitano."),
    ("evolucion", "Evolución en el tiempo",
     "Muestra la trayectoria de los delitos desde 2015. Permite identificar aumentos y disminuciones y comparar "
     "la tendencia de varios lugares."),
    ("delitos", "Tipos de delito",
     "Muestra los delitos que más se registran en un lugar. Permite conocer la composición de la delincuencia "
     "y la variación de cada delito frente al año anterior."),
    ("alza", "Delitos al alza",
     "Lista los delitos que más aumentaron en los meses recientes. Constituye un indicador de alerta temprana."),
    ("guia", "Guía y metodología",
     "Explica el origen de los datos, los conceptos utilizados y las limitaciones de las cifras."),
]


def pagina(d: dp.Datos, paginas: dict) -> None:
    ui.encabezado(
        "Incidencia delictiva en México",
        "Esta herramienta permite **consultar y comparar los delitos registrados** en los estados, las zonas "
        "metropolitanas y los municipios de México, mes a mes, desde "
        f"{dp.mes_texto(d.fechas[0])} hasta {dp.mes_texto(d.fechas[-1])}.\n\n"
        "Las cifras provienen del Secretariado Ejecutivo del Sistema Nacional de Seguridad Pública (SESNSP) y "
        "corresponden a los delitos del fuero común denunciados ante las fiscalías de los estados. Para comparar "
        "lugares de distinto tamaño se calculan tasas por cada 100 mil habitantes con la población del Consejo "
        "Nacional de Población (CONAPO). Los datos se actualizan automáticamente: el SESNSP publica cifras nuevas "
        f"cada mes y la aplicación verifica cada {dp.HORAS_ENTRE_REVISIONES} horas si están disponibles.")

    st.header("Panorama nacional")
    ui.metricas(d, dp.unidad_nacional(d))
    st.caption(f"Últimos 12 meses: {dp.texto_ventana(d, dp.ULTIMOS_12)}. Todos los delitos del fuero común.")

    st.header("Uso de la herramienta en tres pasos")
    st.markdown(
        "Los filtros de la **barra lateral izquierda** definen los lugares; el **menú superior** cambia de "
        "sección. Las elecciones se conservan al cambiar de sección.\n\n"
        "1. **Nivel de análisis** (barra lateral): elegir si se comparan estados, zonas metropolitanas o "
        "municipios.\n"
        "2. **Lugares para las gráficas** (barra lateral): elegir los lugares que aparecerán en las gráficas. Los "
        "botones **Todos**, **Top 10** y **Ninguno** agilizan la elección.\n"
        "3. **Delito** (recuadro al inicio de cada sección de análisis): dejar «Todos los delitos» o elegir un "
        "tipo, subtipo y modalidad en particular.\n\n"
        "Cada sección describe al inicio su contenido y cada opción incluye debajo una explicación breve.")
    st.info("**Ejemplo.** Para comparar los municipios de la zona metropolitana de Monterrey en homicidio doloso: "
            "en el paso 1 elegir **Municipios** y el estado **Nuevo León** (su zona metropolitana, Monterrey, se "
            "elige automáticamente con sus municipios); después abrir **Comparar lugares** en el menú superior y, "
            "en el recuadro **Delito**, elegir **Homicidio** › **Homicidio doloso**.",
            icon=":material/lightbulb:")

    st.header("Secciones")
    columnas = st.columns(2)
    for i, (clave, titulo, texto) in enumerate(SECCIONES):
        with columnas[i % 2].container(border=True):
            st.markdown(f"**{titulo}**")
            st.write(texto)
            st.page_link(paginas[clave], label=f"Abrir {titulo}", icon=":material/arrow_forward:")

    st.header("Conceptos básicos")
    st.markdown(
        "- **Delitos registrados:** delitos denunciados ante el Ministerio Público que dieron origen a una carpeta "
        "de investigación.\n"
        "- **Tasa por 100 mil habitantes:** número de delitos por cada 100 mil personas. Por ejemplo, una tasa de "
        "1,500 equivale a 15 delitos por cada mil habitantes. Permite comparar lugares de distinto tamaño.\n"
        "- **Cambio porcentual:** aumento (positivo) o disminución (negativo) respecto al mismo periodo del año "
        "anterior.\n"
        "- **Referencia:** el total con el que se compara cada lugar (nacional, estatal o metropolitano). En las "
        f"gráficas se representa con una {ui.LINEA_REFERENCIA}.\n"
        "- **Zona metropolitana:** conjunto de municipios que forman una misma ciudad, según la delimitación "
        "oficial *Metrópolis de México 2020* (SEDATU, CONAPO e INEGI).")

    st.info("**Alcance de los datos.** Las cifras corresponden a delitos denunciados que derivaron en una carpeta "
            "de investigación. De acuerdo con la ENVIPE 2026 del INEGI, el 93.4 % de los delitos ocurridos en "
            "2025 no se denunció o no se investigó (*cifra oculta*); por ello, la incidencia real es mayor. Los "
            "datos son adecuados para comparar lugares y tendencias, no para estimar el total de delitos "
            "ocurridos.", icon=":material/info:")

    st.divider()
    st.caption("La aplicación se encuentra en desarrollo y mejora continua. Para dudas, comentarios o "
               "sugerencias, escriba a ignacio.vperez@alumnos.udg.mx")
