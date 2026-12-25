"""Página de inicio: presentación, secciones de análisis (primero, para entrar a ellas), panorama nacional y uso."""
from dataclasses import dataclass
from typing import Callable, Optional

import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import descarga as dx
from incidencia import procesamiento as dp
from incidencia.paginas import alza

# Nivel de detalle de los datos de ejemplo de Tipos de delito y Delitos al alza.
NIVEL_EJEMPLO = dp.NIVELES_DELITO["Subtipo de delito"]
# En el ejemplo de Delitos al alza se omiten los delitos poco frecuentes, cuyo porcentaje exagera el cambio.
MINIMO_ALZA = 100


@dataclass(frozen=True)
class Seccion:
    clave: str          # clave de la página en app.py
    titulo: str
    icono: str
    contenido: str      # lo que muestra y las opciones principales
    accion: str         # texto del botón que abre la sección


SECCIONES = [
    Seccion("perfil", "Perfil de un lugar", ":material/location_on:",
            "Un estado, una zona metropolitana o un municipio en una sola página: tasa frente a su metrópoli, su estado y el país, "
            "posición, delitos más frecuentes, aumentos y lugares de población similar.", "Consultar un perfil"),
    Seccion("mapa", "Mapa", ":material/map:",
            "Estados, municipios de un estado, zonas metropolitanas o una lista de lugares en el mapa, coloreados "
            "según la tasa, el número de delitos o el cambio anual.", "Consultar el mapa"),
    Seccion("comparar", "Comparar lugares", ":material/leaderboard:",
            "Clasificación de estados, zonas metropolitanas o municipios por tasa, número de delitos o cambio "
            "anual, frente a la referencia, y cuántos lugares concentran la mitad de los delitos.",
            "Consultar la clasificación"),
    Seccion("evolucion", "Evolución en el tiempo", ":material/show_chart:",
            "Series desde 2015 de varios lugares o de varios delitos; posición año por año, tendencia, "
            "estacionalidad, meses fuera de lo habitual y aporte de cada lugar al total.", "Consultar las series"),
    Seccion("delitos", "Tipos de delito", ":material/category:",
            "Un delito comparado entre varios lugares y, en un mapa de calor, cada uno de sus subtipos o "
            "modalidades, o cada bien jurídico afectado, en cada lugar.", "Consultar los tipos de delito"),
    Seccion("alza", "Delitos al alza", ":material/trending_up:",
            "Delitos con mayor aumento en el último mes, trimestre, semestre o año frente al periodo anterior; "
            "sirve como alerta temprana.", "Consultar los aumentos"),
]
# Tarjetas por fila: en pantallas angostas, Streamlit apila las columnas.
TARJETAS_POR_FILA = (3, 3)


def pagina(d: dp.Datos, paginas: dict) -> None:
    ui.encabezado(
        "Incidencia delictiva en México",
        "Consulta y comparación de los **delitos del fuero común registrados** en los estados, las zonas "
        f"metropolitanas y los municipios de México, de {dp.mes_texto(d.fechas[0])} a "
        f"{dp.mes_texto(d.fechas[-1])}, con datos oficiales del SESNSP y de CONAPO.")

    st.header("Secciones de análisis")
    st.caption(f"Cada tarjeta incluye un dato del país calculado con las cifras hasta {dp.mes_texto(d.fechas[-1])}; "
               "se actualiza con cada publicación del SESNSP.")
    datos = datos_destacados(d.marca)
    columnas = [c for n in TARJETAS_POR_FILA for c in st.columns(n)]
    for columna, seccion in zip(columnas, SECCIONES, strict=True):
        # Tarjetas de la misma altura, con el botón abajo en todas.
        with columna.container(border=True, height="stretch", vertical_alignment="distribute"):
            with st.container():
                st.markdown(f"{seccion.icono} **{seccion.titulo}**")
                st.markdown(seccion.contenido)
                if datos.get(seccion.clave):
                    st.caption(f"**Dato actual.** {datos[seccion.clave]}")
            if st.button(seccion.accion, key=f"ir_{seccion.clave}", icon=":material/arrow_forward:", width="stretch"):
                st.switch_page(paginas[seccion.clave])

    st.header("Panorama nacional")
    ui.metricas(d, dp.unidad_nacional(d))
    st.caption(f"Últimos 12 meses ({dp.texto_ventana(d, dp.ULTIMOS_12)}). Todos los delitos del fuero común.")

    st.header("Uso en tres pasos")
    st.markdown(
        "1. Abrir una sección en el **menú superior** o con el botón de su tarjeta.\n"
        "2. En el recuadro **1. Lugares**, elegir si se comparan estados, zonas metropolitanas, municipios o una "
        "lista de lugares de cualquier estado, y los lugares que se analizan.\n"
        "3. En el recuadro **2. Ajustes**, elegir el delito y las opciones de la sección. Lo elegido se conserva "
        "al cambiar de sección, y la dirección de la página guarda la consulta para abrirla de nuevo o "
        "compartirla.")
    st.info("**Ejemplo.** Homicidio doloso en los municipios de la zona metropolitana de Monterrey: abrir "
            "**Comparar lugares**; en **1. Lugares**, elegir **Municipios** y **Nuevo León** (su zona "
            "metropolitana se elige automáticamente); en **2. Ajustes**, elegir **Homicidio** › "
            "**Homicidio doloso**.", icon=":material/lightbulb:")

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


# ----------------------------------------------------------------------------- datos de las tarjetas

@st.cache_resource(max_entries=2, show_spinner=False)
def datos_destacados(marca: str) -> dict:
    """Un dato nacional por sección, en una frase. Se calcula una vez por publicación de los datos."""
    d = dp.cargar_datos(marca)
    calculos: dict[str, Callable[[dp.Datos], Optional[str]]] = {
        "perfil": _dato_perfil, "mapa": _dato_mapa, "comparar": _dato_comparar, "evolucion": _dato_evolucion,
        "delitos": _dato_delitos, "alza": _dato_alza}
    return {clave: calculo(d) for clave, calculo in calculos.items()}


def _tasas_estatales(d: dp.Datos) -> Optional[tuple[pd.Series, float]]:
    """Tasa de los últimos 12 meses de cada estado y la nacional."""
    nacional = dp.unidad_nacional(d)
    tabla = dp.tabla_comparativa(d, dp.unidades_estados(d) + (nacional,), None, dp.ULTIMOS_12)
    estados = tabla.drop(nacional.nombre)["tasa"].dropna()
    if estados.empty or pd.isna(tabla.loc[nacional.nombre, "tasa"]):
        return None
    return estados, tabla.loc[nacional.nombre, "tasa"]


def _dato_perfil(d: dp.Datos) -> Optional[str]:
    """Posición por tasa del municipio más poblado del país entre todos los municipios."""
    poblacion = d.poblacion.iloc[-1].dropna()
    tasas = dp.tasas_municipales(d, None, dp.ULTIMOS_12)["tasa"].dropna()
    if poblacion.empty or poblacion.idxmax() not in tasas.index:
        return None
    cve = poblacion.idxmax()
    municipio = d.municipios.loc[cve]
    posicion = int(tasas.rank(ascending=False, method="min")[cve])
    return (f"**{municipio['municipio']} ({municipio['entidad']})**, el municipio más poblado del país, ocupa la "
            f"posición {posicion:,} de {len(tasas):,} municipios por tasa en los últimos 12 meses "
            f"({tasas[cve]:,.0f} delitos por 100 mil hab.).")


def _dato_mapa(d: dp.Datos) -> Optional[str]:
    tasas = _tasas_estatales(d)
    if tasas is None:
        return None
    estados, nacional = tasas
    return (f"En los últimos 12 meses, {(estados > nacional).sum()} de los {len(estados)} estados tienen una tasa "
            f"mayor que la nacional ({nacional:,.0f} delitos por 100 mil hab.).")


def _dato_comparar(d: dp.Datos) -> Optional[str]:
    tasas = _tasas_estatales(d)
    if tasas is None:
        return None
    estados, nacional = tasas
    return (f"En los últimos 12 meses, **{estados.idxmax()}** tiene la tasa más alta: {estados.max():,.0f} "
            f"delitos por 100 mil hab. (nacional: {nacional:,.0f}).")


def _dato_evolucion(d: dp.Datos) -> Optional[str]:
    conteos, _ = dp.series(d, [dp.unidad_nacional(d)], None)
    anual = conteos.iloc[:, 0].groupby(conteos.index.year).agg(["sum", "count"])
    completos = anual[anual["count"] == 12]["sum"]
    if len(completos) < 2 or completos.iloc[0] == 0:
        return None
    primero, ultimo = completos.index[0], completos.index[-1]
    cambio = (completos.iloc[-1] / completos.iloc[0] - 1) * 100
    return (f"En el país se registraron {_cantidad(completos.iloc[0], 'delitos')} en {primero} y "
            f"{_cantidad(completos.iloc[-1])} en {ultimo} ({cambio:+.1f} %).")


def _dato_delitos(d: dp.Datos) -> Optional[str]:
    tabla = dp.tabla_composicion(d, dp.unidad_nacional(d), NIVEL_EJEMPLO, None, dp.ULTIMOS_12)
    if tabla.empty or tabla["delitos"].sum() == 0:
        return None
    return (f"En los últimos 12 meses, el delito más frecuente en el país es **{tabla.index[0]}**: "
            f"{tabla['porcentaje'].iloc[0]:.1f} % del total.")


def _dato_alza(d: dp.Datos) -> Optional[str]:
    nombre = alza._ventana_inicial(d)
    meses = alza.VENTANAS[nombre]
    tabla, _, _ = dp.tabla_tendencia(d, [dp.unidad_nacional(d)], NIVEL_EJEMPLO, meses, MINIMO_ALZA)
    if tabla.empty:
        return None
    fila = tabla.iloc[0]
    fin = d.fechas[-1]
    inicio = fin - pd.DateOffset(months=meses - 1)
    previo, fin_previo = inicio - pd.DateOffset(months=meses), inicio - pd.DateOffset(months=1)
    return (f"Mayor aumento en el país (delitos con al menos {MINIMO_ALZA} casos): **{fila['delito']}**, "
            f"{fila['actual']:,.0f} casos {_meses(inicio, fin)} frente a {fila['previo']:,.0f} "
            f"{_meses(previo, fin_previo)} ({fila['cambio_pct']:+.1f} %).")


def _cantidad(valor: float, unidad: str = "") -> str:
    """«1.65 millones de delitos» o «12,345 delitos»; sin unidad, solo la cifra."""
    if valor >= 1e6:
        return f"{valor / 1e6:.2f} millones" + (f" de {unidad}" if unidad else "")
    return f"{valor:,.0f}" + (f" {unidad}" if unidad else "")


def _meses(inicio: pd.Timestamp, fin: pd.Timestamp) -> str:
    """«en noviembre de 2026», «de septiembre a noviembre de 2026» o «de diciembre de 2025 a febrero de 2026»."""
    def mes(f):
        return dx.MESES[f.month - 1].lower()
    if inicio == fin:
        return f"en {mes(fin)} de {fin.year}"
    if inicio.year == fin.year:
        return f"de {mes(inicio)} a {mes(fin)} de {fin.year}"
    return f"de {mes(inicio)} de {inicio.year} a {mes(fin)} de {fin.year}"
