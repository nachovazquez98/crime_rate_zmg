"""Controles, textos de ayuda y gráficas que comparten las páginas de la app."""
from __future__ import annotations

from dataclasses import replace
from typing import Optional

import altair as alt
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from statsmodels.tsa.seasonal import seasonal_decompose  # noqa: E402

from incidencia import procesamiento as dp  # noqa: E402

alt.data_transformers.disable_max_rows()

# Sin tonos rosados, reservados para la referencia.
PALETA = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#17becf", "#bcbd22",
          "#7f7f7f", "#393b79", "#ad494a", "#637939", "#8c6d31", "#3182bd", "#e6550d", "#31a354",
          "#756bb1", "#636363"]
# Rosa mexicano: visible con el tema claro y con el oscuro.
COLOR_REFERENCIA = "#E4007C"
LINEA_REFERENCIA = "línea rosa punteada"
COLUMNAS_LEYENDA = 4
COLOR_SELECCION = "#1f77b4"
COLOR_RESTO = "#c6dbef"
# Gris medio para las cifras junto a las barras: legible con fondo claro y oscuro.
COLOR_ETIQUETAS = "#8a8a8a"
TEXTO_CAMBIO = "Nueva metodología del SESNSP"

INDICADORES = {"Tasa por 100 mil hab.": "tasa", "Número de delitos": "delitos"}
# Se muestra solo la descripción de la opción elegida, en la línea de resumen de los ajustes.
DESCRIPCION_INDICADORES = {
    "Tasa por 100 mil hab.": "**Tasa por 100 mil hab.:** delitos por cada 100 mil habitantes; permite comparar "
                             "lugares de distinto tamaño.",
    "Número de delitos": "**Número de delitos:** total de delitos registrados; muestra el volumen.",
}
DESCRIPCION_NIVELES_DELITO = {
    "Tipo de delito": "**Tipo de delito:** categorías generales (por ejemplo, Robo).",
    "Subtipo de delito": "**Subtipo de delito:** más detalle (por ejemplo, Robo de vehículo automotor).",
    "Modalidad": "**Modalidad:** máximo detalle (por ejemplo, con o sin violencia).",
}
AYUDA_TASA = ("Delitos por cada 100 mil habitantes: permite comparar lugares de distinto tamaño. "
              "Por ejemplo, 1,500 significa que hubo 15 delitos por cada mil personas.")


# ----------------------------------------------------------------------------- estado de los widgets

# Inicio y la Guía no tienen filtros. Si se llega a ellas desde una sección de análisis, Streamlit conserva
# la barra lateral vacía; esta regla la oculta. En pantallas angostas la barra contiene el menú de secciones
# (stSidebarNav) y entonces no se oculta.
_SIN_BARRA_LATERAL = """<style>
body:not(:has([data-testid="stSidebarNav"])) [data-testid="stSidebar"],
body:not(:has([data-testid="stSidebarNav"])) [data-testid="stExpandSidebarButton"],
body:not(:has([data-testid="stSidebarNav"])) [data-testid="stSidebarCollapsedControl"]
{ display: none !important; }
</style>"""


def ocultar_barra_lateral_vacia() -> None:
    st.markdown(_SIN_BARRA_LATERAL, unsafe_allow_html=True)


def inicial(clave: str, valor) -> None:
    """Valor inicial de un widget (sin pasarlo como `value`, para poder conservarlo entre páginas)."""
    if clave not in st.session_state:
        st.session_state[clave] = valor


def poner(clave: str, valor) -> None:
    st.session_state[clave] = valor


# ----------------------------------------------------------------------------- textos

def encabezado(titulo: str, descripcion: str) -> None:
    """Título de la sección y una explicación sencilla de lo que muestra y para qué sirve."""
    st.title(titulo)
    st.markdown(descripcion)


def subtitulo(d: dp.Datos, ctx: dp.Contexto) -> None:
    """Resumen de los filtros elegidos en la barra lateral."""
    partes = [f"**Lugares:** {ctx.titulo}", f"**Referencia:** {ctx.referencia.nombre}",
              f"**Datos hasta:** {dp.mes_texto(d.fechas[-1])}"]
    st.caption(" · ".join(partes))


def panel_opciones(titulo: str = "Ajustes"):
    """Recuadro compacto con los controles de la sección (primero el delito, después las opciones propias).

    Las opciones no llevan una explicación cada una: la línea de resumen (``resumen_ajustes``) explica solo lo
    elegido, para no presentar toda la información a la vez.
    """
    caja = st.container(border=True)
    caja.markdown(f"**{titulo}**")
    return caja


def resumen_ajustes(*frases: str) -> None:
    """Una línea, al final del recuadro de ajustes, que explica en palabras sencillas lo elegido."""
    st.caption(" ".join(f for f in frases if f))


def explicar(texto: str, contenedor=st) -> None:
    """Explicación visible de un control, justo debajo de él."""
    contenedor.caption(texto)


def nota_lectura(texto: str) -> None:
    """Indicación breve, debajo de la gráfica, de cómo interpretarla."""
    st.caption(f"**Cómo leer la gráfica.** {texto}")


def pedir_estado() -> None:
    st.info("Seleccione un estado en la barra lateral para comparar sus municipios.",
            icon=":material/arrow_back:")


def pedir_seleccion(ctx: dp.Contexto) -> None:
    st.info(f"Seleccione al menos {ctx.g('un', 'una')} {ctx.singular} en la barra lateral o utilice el botón "
            "**Todos**.",
            icon=":material/arrow_back:")


def aviso_metodologia(d: dp.Datos) -> None:
    if d.cambio_metodologia is not None:
        st.caption(
            f"La línea vertical punteada marca {dp.mes_texto(d.cambio_metodologia)}, inicio de la nueva metodología "
            "del SESNSP (RNID); algunos delitos cambiaron de nombre o se desagregaron en esa fecha.")


def nota_periodo(d: dp.Datos, periodo: str) -> None:
    incompleto = dp.periodo_incompleto(d, periodo)
    if incompleto:
        st.caption(f"Se omite el periodo {incompleto} por estar incompleto (datos disponibles hasta "
                   f"{dp.mes_texto(d.fechas[-1])}).")


# ----------------------------------------------------------------------------- controles

def filtro_delito(d: dp.Datos, ctx: dp.Contexto) -> dp.Contexto:
    """Selección del delito al inicio del recuadro de ajustes: tipo › subtipo › modalidad.

    El subtipo y la modalidad aparecen solo después de elegir un tipo que los tenga (un paso a la vez). Solo
    se ofrecen las categorías vigentes (las de la metodología más reciente); las de la metodología anterior
    ya están unidas a su equivalente. La elección se conserva al cambiar de sección.
    """
    cat = dp.catalogo_vigente(d)
    # Un control por renglón y a todo el ancho: los nombres oficiales llegan a 82 caracteres.
    tipo = _opcion_delito("Delito", sorted(cat["tipo"].unique()), "p_delito_tipo", "Todos los delitos")
    subtipo = modalidad = None
    del_tipo = cat[cat["tipo"] == tipo]
    subtipos = sorted(del_tipo["subtipo"].unique())
    if tipo is not None and (len(subtipos) > 1 or subtipos[0] != tipo):
        subtipo = _opcion_delito("Subtipo", subtipos, f"p_delito_subtipo_{tipo}", "Todos los subtipos")
    del_subtipo = del_tipo[del_tipo["subtipo"] == subtipo]
    modalidades = sorted(del_subtipo["modalidad"].unique())
    if subtipo is not None and len(modalidades) > 1:
        modalidad = _opcion_delito("Modalidad", modalidades, f"p_delito_modalidad_{tipo}_{subtipo}",
                                   "Todas las modalidades")

    if tipo is None:
        ids, nombre = None, "Todos los delitos"
    elif subtipo is None:
        ids, nombre = dp.ids_delito(d, tipo), tipo
    elif modalidad is None:
        ids, nombre = dp.ids_delito(d, tipo, subtipo), subtipo
    else:
        ids, nombre = dp.ids_delito(d, tipo, subtipo, modalidad), f"{subtipo} › {modalidad}"
    if dp.solo_desde_cambio(d, ids):
        st.info(f"**{nombre}** se registra a partir de {dp.mes_texto(d.cambio_metodologia)}, con la "
                "metodología RNID del SESNSP; no existen cifras de periodos anteriores.", icon=":material/info:")
    return replace(ctx, ids=ids, delito=nombre)


def _opcion_delito(etiqueta: str, opciones: list, clave: str, todos: str):
    if st.session_state.get(clave) not in [None, *opciones]:  # p. ej. una categoría que dejó de publicarse
        st.session_state[clave] = None
    return st.selectbox(etiqueta, [None, *opciones], key=clave, format_func=lambda o: todos if o is None else o)


def selector_periodo(clave: str, inicial_: str = "Mensual", contenedor=st) -> str:
    inicial(clave, inicial_)
    return contenedor.radio("Agrupar por", list(dp.PERIODOS), key=clave, horizontal=True)


# ----------------------------------------------------------------------------- cifras clave

def metricas(d: dp.Datos, unidad: dp.Unidad, ids=None) -> None:
    r = dp.resumen(d, unidad, ids)
    c1, c2, c3, c4 = st.columns(4)
    delta = None if pd.isna(r["cambio_pct"]) else f"{r['cambio_pct']:+.1f} % vs. 12 meses previos"
    c1.metric("Delitos registrados (12 meses)", f"{r['delitos']:,.0f}", delta, delta_color="inverse",
              help="Suma de los últimos 12 meses publicados. El cambio aparece en rojo si los delitos "
                   "aumentaron y en verde si disminuyeron.")
    c2.metric("Tasa por 100 mil hab.", "—" if pd.isna(r["tasa"]) else f"{r['tasa']:,.0f}", help=AYUDA_TASA)
    c3.metric("Población", "—" if pd.isna(r["poblacion"]) else _numero_corto(r["poblacion"]),
              help="Población promedio en esos 12 meses, según las proyecciones de CONAPO.")
    c4.metric("Datos hasta", dp.mes_texto(d.fechas[-1]).capitalize(),
              help="El SESNSP publica mensualmente las cifras del mes anterior.")


def _numero_corto(valor: float) -> str:
    if valor >= 1e6:
        return f"{valor / 1e6:,.1f} millones"
    if valor >= 1e3:
        return f"{valor / 1e3:,.0f} mil"
    return f"{valor:,.0f}"


# ----------------------------------------------------------------------------- gráficas

def _eje_tiempo(indice: pd.DatetimeIndex) -> alt.Axis:
    if len(indice) and (indice.max() - indice.min()).days > 3 * 365:
        return alt.Axis(format="%Y", tickCount="year", title=None)
    meses = (indice.max().year - indice.min().year) * 12 + indice.max().month - indice.min().month if len(indice) else 0
    paso = 1 if meses <= 14 else 3 if meses <= 40 else 6  # una marca por mes, trimestre o semestre, sin repetir
    return alt.Axis(format="%m/%Y", title=None, tickCount={"interval": "month", "step": paso})


def grafica_lineas(df: pd.DataFrame, titulo_y: str, cambio: Optional[pd.Timestamp] = None,
                   formato: str = ",.0f", referencia: Optional[str] = None, altura: int = 400) -> None:
    """Líneas por serie; la referencia (p. ej. Nacional) va en rosa, más gruesa y punteada."""
    df = df.dropna(how="all")  # meses en que el delito aún no se registraba
    if df.shape[1] == 0 or df.empty:
        st.info("No hay series para graficar con los filtros actuales.")
        return
    series_ = list(df.columns)
    colores, i = [], 0
    for s in series_:
        if s == referencia:
            colores.append(COLOR_REFERENCIA)
        else:
            colores.append(PALETA[i % len(PALETA)])
            i += 1
    datos = df.rename_axis("fecha").reset_index().melt("fecha", var_name="serie", value_name="valor")
    datos["referencia"] = datos["serie"] == referencia
    resaltar = alt.selection_point(fields=["serie"], bind="legend")
    base = alt.Chart(datos).encode(
        x=alt.X("fecha:T", axis=_eje_tiempo(df.index)),
        y=alt.Y("valor:Q", title=titulo_y),
        color=alt.Color("serie:N", title=None, scale=alt.Scale(domain=series_, range=colores),
                        legend=alt.Legend(orient="bottom", columns=COLUMNAS_LEYENDA, labelLimit=320,
                                          symbolStrokeWidth=3, symbolLimit=0)),  # 0: todas las series
    )
    tooltip = [alt.Tooltip("serie:N", title="Serie"), alt.Tooltip("fecha:T", title="Fecha", format="%m/%Y"),
               alt.Tooltip("valor:Q", title=titulo_y, format=formato)]
    lineas = base.mark_line().encode(
        strokeDash=alt.condition(alt.datum.referencia, alt.value([6, 4]), alt.value([1, 0])),
        strokeWidth=alt.condition(alt.datum.referencia, alt.value(3.2), alt.value(2.2)),
        opacity=alt.condition(resaltar, alt.value(1.0), alt.value(0.12)),
    ).add_params(resaltar)
    puntos = base.mark_point(size=70, opacity=0, filled=True).encode(tooltip=tooltip)  # para el cursor
    capas = [lineas, puntos]
    if cambio is not None and df.index.min() < cambio <= df.index.max():
        marca = pd.DataFrame({"fecha": [cambio], "texto": [TEXTO_CAMBIO]})
        capas.append(alt.Chart(marca).mark_rule(strokeDash=[3, 3], color="#999").encode(x="fecha:T"))
        capas.append(alt.Chart(marca).mark_text(align="right", baseline="top", dx=-4, dy=4, color="#888",
                                                fontSize=11).encode(x="fecha:T", y=alt.value(0), text="texto:N"))
    # La altura incluye la leyenda: se suma su espacio para que el área de la gráfica no se reduzca.
    filas_leyenda = -(-len(series_) // COLUMNAS_LEYENDA)
    st.altair_chart(alt.layer(*capas).properties(height=altura + 22 * max(0, filas_leyenda - 2)))
    st.caption("Al colocar el cursor sobre las líneas se muestran los valores; al seleccionar un elemento de la "
               "leyenda se resalta esa serie.")


def mapa_calor(df: pd.DataFrame, periodo: str, titulo: str, formato: str = ",.0f",
               referencia: Optional[str] = None) -> None:
    """Una fila por serie y una columna por periodo; el color indica el valor. Útil para comparar muchas."""
    df = df.dropna(how="all")
    if df.shape[1] == 0 or df.empty:
        st.info("No hay series para graficar con los filtros actuales.")
        return
    tabla = df.copy()
    tabla.index = etiquetas_periodo(df.index, periodo)
    ultimo = df.iloc[-1].sort_values(ascending=False)
    orden = ([referencia] if referencia in ultimo.index else []) + [s for s in ultimo.index if s != referencia]
    datos = tabla.rename_axis("periodo").reset_index().melt("periodo", var_name="serie", value_name="valor")
    grafica = alt.Chart(datos).mark_rect().encode(
        x=alt.X("periodo:O", title=None, sort=list(tabla.index), axis=alt.Axis(labelAngle=-45, labelOverlap=True)),
        y=alt.Y("serie:N", title=None, sort=orden, axis=alt.Axis(labelLimit=260, labelOverlap=False)),
        color=alt.Color("valor:Q", title=titulo, scale=alt.Scale(scheme="orangered"),
                        legend=alt.Legend(orient="bottom", gradientLength=320, titleLimit=500)),
        tooltip=[alt.Tooltip("serie:N", title="Serie"), alt.Tooltip("periodo:O", title="Periodo"),
                 alt.Tooltip("valor:Q", title=titulo, format=formato)],
    ).properties(height=max(160, 24 * len(orden)) + 130)  # + etiquetas de periodos y leyenda
    st.altair_chart(grafica)
    st.caption("Los tonos más oscuros corresponden a valores más altos. Las filas se ordenan de mayor a menor "
               "según el último periodo.")


def columna_entera(etiqueta: Optional[str] = None, **kwargs):
    """Columna numérica sin decimales y con separador de miles según el idioma del navegador."""
    return st.column_config.NumberColumn(etiqueta, format="localized", step=1, **kwargs)


def barras_ranking(tabla: pd.DataFrame, columna: str, titulo: str, seleccion=(),
                   referencia: Optional[tuple] = None, formato: str = ",.0f") -> None:
    """Barras horizontales ordenadas; resalta la selección y marca la referencia con una línea."""
    datos = tabla.reset_index()[["nombre", columna]].dropna()
    if datos.empty:
        st.info("No hay datos para graficar con los filtros actuales.")
        return
    if columna == "cambio_pct":
        datos["grupo"] = np.where(datos[columna] > 0, "Subió", "Bajó")
        escala = alt.Scale(domain=["Subió", "Bajó"], range=["#d62728", "#2ca02c"])
    else:
        datos["grupo"] = np.where(datos["nombre"].isin(seleccion), "Seleccionados", "Resto")
        escala = alt.Scale(domain=["Seleccionados", "Resto"], range=[COLOR_SELECCION, COLOR_RESTO])
    datos["etiqueta"] = datos[columna].map(lambda v: format(v, formato.replace("~", "")) + (" %" if columna == "cambio_pct" else ""))
    orden = datos.sort_values(columna, ascending=False)["nombre"].tolist()
    eje_y = alt.Y("nombre:N", sort=orden, title=None, axis=alt.Axis(labelLimit=260, labelOverlap=False))
    barras = alt.Chart(datos).mark_bar().encode(
        x=alt.X(f"{columna}:Q", title=titulo), y=eje_y,
        color=alt.Color("grupo:N", scale=escala, legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("nombre:N", title="Nombre"), alt.Tooltip(f"{columna}:Q", title=titulo, format=formato)],
    )
    textos = barras.mark_text(align="left", baseline="middle", dx=3, fontSize=11).encode(
        text="etiqueta:N", color=alt.value(COLOR_ETIQUETAS))
    capas = [barras, textos]
    if referencia is not None and pd.notna(referencia[1]):
        regla = pd.DataFrame({"valor": [referencia[1]],
                              "texto": [f"{referencia[0]}: {format(referencia[1], formato.replace('~', ''))}"]})
        capas.append(alt.Chart(regla).mark_rule(color=COLOR_REFERENCIA, strokeDash=[6, 4], size=2.5)
                     .encode(x="valor:Q"))
        capas.append(alt.Chart(regla).mark_text(align="left", baseline="top", dx=4, dy=-14, fontSize=11,
                                                color=COLOR_REFERENCIA, fontWeight="bold")
                     .encode(x="valor:Q", y=alt.value(0), text="texto:N"))
    st.altair_chart(alt.layer(*capas).properties(height=24 * len(datos) + 40))


def streamgraph(df: pd.DataFrame, titulo: str, cambio: Optional[pd.Timestamp] = None, n: int = 10) -> None:
    """Aporte de cada serie al total; las que no están entre las `n` mayores se juntan en 'Resto'."""
    df = df.dropna(how="all").fillna(0)
    if df.empty:
        st.info("No hay datos para graficar con los filtros actuales.")
        return
    orden = df.sum().sort_values(ascending=False).index
    datos = df[orden[:n]].copy()
    if len(orden) > n:
        datos["Resto"] = df[orden[n:]].sum(axis=1)
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.stackplot(datos.index, datos.T.to_numpy(dtype=float), labels=datos.columns, baseline="weighted_wiggle",
                 colors=PALETA[:datos.shape[1]])
    if cambio is not None and datos.index.min() < cambio <= datos.index.max():
        ax.axvline(cambio, color="#888", linestyle="--", linewidth=1)
    ax.set_title(titulo)
    ax.set_yticks([])
    for borde in ("top", "right", "left"):
        ax.spines[borde].set_visible(False)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False, fontsize=8)
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


def descomposicion(serie: pd.Series, titulo_y: str, cambio: Optional[pd.Timestamp], archivo: str,
                   decimales: int = 0) -> None:
    serie = serie.dropna()
    if len(serie) < 24:
        st.warning("Se requieren al menos 24 meses con datos para separar la tendencia y la estacionalidad.")
        return
    resultado = seasonal_decompose(serie, model="additive", period=12, extrapolate_trend=12)
    tabla = pd.DataFrame({"Original": serie, "Tendencia": resultado.trend,
                          "Estacionalidad": resultado.seasonal, "Residual": resultado.resid})
    formato = f",.{decimales}f"
    st.markdown("**Serie original y tendencia**")
    grafica_lineas(tabla[["Original", "Tendencia"]], titulo_y, cambio, formato)
    st.markdown("**Estacionalidad y residual**")
    grafica_lineas(tabla[["Estacionalidad", "Residual"]], titulo_y, cambio, formato, altura=330)
    tabla_periodos(tabla, "Mensual", archivo, decimales)


# ----------------------------------------------------------------------------- tablas

def etiquetas_periodo(indice: pd.DatetimeIndex, periodo: str) -> list:
    if periodo == "Trimestral":
        return [f"{f.year}-T{(f.month - 1) // 3 + 1}" for f in indice]
    if periodo == "Semestral":
        return [f"{f.year}-S{(f.month - 1) // 6 + 1}" for f in indice]
    if periodo == "Anual":
        return [str(f.year) for f in indice]
    return [f.strftime("%Y-%m") for f in indice]


def boton_csv(tabla: pd.DataFrame, archivo: str, indice: bool = True) -> None:
    st.download_button("Descargar tabla (CSV)", tabla.to_csv(index=indice).encode("utf-8-sig"),
                       file_name=f"{archivo}.csv", mime="text/csv", key=f"descarga_{archivo}",
                       icon=":material/download:")


def tabla_periodos(df: pd.DataFrame, periodo: str, archivo: str, decimales: int = 0) -> None:
    df = df.dropna(how="all")
    tabla = df.round(decimales)
    tabla.index = pd.Index(etiquetas_periodo(df.index, periodo), name="Periodo")
    st.markdown("**Datos de la gráfica**")
    st.dataframe(tabla, height=min(320, 36 * (len(tabla) + 1)))
    boton_csv(tabla, archivo)
