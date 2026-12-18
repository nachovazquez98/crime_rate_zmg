"""Página de inicio: presentación de la herramienta, panorama nacional e instrucciones de uso."""
import streamlit as st

from incidencia import componentes as ui
from incidencia import procesamiento as dp

SECCIONES = [
    ("comparar", "Comparar",
     "Clasifica todos los estados, zonas metropolitanas o municipios por tasa, número de delitos o cambio "
     "porcentual, y los contrasta con una referencia: el total nacional, el estatal o el metropolitano."),
    ("evolucion", "Evolución en el tiempo",
     "Presenta series mensuales, trimestrales, semestrales o anuales desde 2015 en gráficas de líneas o mapas "
     "de calor. Incluye la descomposición en tendencia y estacionalidad, y la aportación de cada lugar al total."),
    ("delitos", "Tipos de delito",
     "Muestra la composición de los delitos registrados en un lugar y la variación de cada categoría respecto "
     "al año anterior."),
    ("alza", "Delitos al alza",
     "Identifica los delitos con mayor aumento en los meses recientes frente al periodo inmediato anterior."),
    ("guia", "Guía y metodología",
     "Describe las fuentes, las definiciones, las decisiones metodológicas y las limitaciones de los datos."),
]


def pagina(d: dp.Datos, paginas: dict) -> None:
    st.title("Incidencia delictiva en México")
    st.markdown(
        "Herramienta de consulta y comparación de la **incidencia delictiva del fuero común**: los delitos "
        "registrados en carpetas de investigación por las fiscalías de los estados y publicados por el "
        "Secretariado Ejecutivo del Sistema Nacional de Seguridad Pública (SESNSP). Cubre las "
        f"{d.municipios['cve_ent'].nunique()} entidades federativas, las zonas metropolitanas oficiales y los "
        f"{len(d.municipios):,} municipios del país, de {dp.mes_texto(d.fechas[0])} a "
        f"{dp.mes_texto(d.fechas[-1])}. Las cifras se presentan en números absolutos y como tasas por cada 100 "
        "mil habitantes, calculadas con la población del Consejo Nacional de Población (CONAPO). Los datos se "
        "descargan de las fuentes oficiales y se actualizan automáticamente: el SESNSP publica cifras nuevas cada mes "
        f"y la aplicación verifica cada {dp.HORAS_ENTRE_REVISIONES} horas si están disponibles.")

    st.header("Panorama nacional")
    ui.metricas(d, dp.unidad_nacional(d))
    st.caption(f"Últimos 12 meses: {dp.texto_ventana(d, dp.ULTIMOS_12)}. Todos los delitos del fuero común.")

    st.header("Funcionamiento")
    st.markdown(
        "La barra lateral, a la izquierda, contiene los tres controles que definen el análisis. Las secciones "
        "del menú utilizan esos controles.\n\n"
        "1. **Nivel de análisis.** Estados, zonas metropolitanas o municipios. Los municipios se agrupan por "
        "estado o por zona metropolitana; en el segundo caso, el total de la zona sirve como referencia para "
        "comparar a sus municipios.\n"
        "2. **Selección.** Lugares que aparecen en las gráficas. Los botones **Todos**, **Top 10** (los diez con "
        "más población) y **Ninguno** facilitan la selección.\n"
        "3. **Delito.** Filtro opcional por tipo, subtipo y modalidad de delito; se aplica en todas las "
        "secciones.\n\n"
        "Cada sección incluye una guía de lectura, gráficas interactivas y tablas descargables en formato CSV. "
        "En las gráficas, la **línea negra punteada** representa la referencia de comparación.")

    st.header("Secciones")
    columnas = st.columns(2)
    for i, (clave, titulo, texto) in enumerate(SECCIONES):
        with columnas[i % 2].container(border=True):
            st.markdown(f"**{titulo}**")
            st.write(texto)
            st.page_link(paginas[clave], label=f"Abrir {titulo}", icon=":material/arrow_forward:")

    st.header("Conceptos básicos")
    st.markdown(
        "- **Delitos registrados:** presuntos delitos denunciados ante el Ministerio Público que dieron origen a "
        "una carpeta de investigación.\n"
        "- **Tasa por 100 mil habitantes:** delitos divididos entre la población y multiplicados por 100,000. "
        "Permite comparar lugares de distinto tamaño.\n"
        "- **Cambio porcentual:** variación de un periodo respecto al mismo periodo del año anterior.\n"
        "- **Zona metropolitana:** conjunto de municipios con alta integración física y funcional, según la "
        "delimitación oficial *Metrópolis de México 2020* (SEDATU, CONAPO e INEGI).")

    st.info("**Alcance de los datos.** Las cifras corresponden a delitos denunciados que derivaron en una carpeta "
            "de investigación. De acuerdo con la ENVIPE 2026 del INEGI, el 93.4 % de los delitos ocurridos en "
            "2025 no se denunció o no se investigó (*cifra oculta*); por ello, la incidencia real es mayor. Los "
            "datos son adecuados para comparar lugares y tendencias, no para estimar el total de delitos "
            "ocurridos.", icon=":material/info:")

    st.divider()
    st.caption("La aplicación se encuentra en desarrollo y mejora continua. Para dudas, comentarios o "
               "sugerencias, escriba a ignacio.vperez@alumnos.udg.mx")
