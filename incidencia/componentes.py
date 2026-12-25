"""Controles, textos de ayuda y gráficas que comparten las páginas de la app."""
from __future__ import annotations

import json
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
BARRA_REFERENCIA = "barra rosa"
COLUMNAS_LEYENDA = 4
COLOR_SELECCION = "#1f77b4"
COLOR_RESTO = "#9ecae1"
TEXTO_CAMBIO = "Nueva metodología del SESNSP"

INDICADORES = {"Tasa por 100 mil hab.": "tasa", "Número de delitos": "delitos"}
# Se muestra solo la descripción de la opción elegida, en la línea de resumen de los ajustes.
DESCRIPCION_INDICADORES = {
    "Tasa por 100 mil hab.": "**Tasa por 100 mil hab.:** delitos por cada 100 mil habitantes; permite comparar "
                             "lugares de distinto tamaño.",
    "Número de delitos": "**Número de delitos:** total de delitos registrados en cada periodo.",
}
AYUDA_TASA = ("Delitos por cada 100 mil habitantes: permite comparar lugares de distinto tamaño. "
              "Por ejemplo, 1,500 significa que hubo 15 delitos por cada mil personas.")


# ----------------------------------------------------------------------------- estado de los widgets

def es_movil() -> bool:
    """True si la consulta viene de un teléfono: Streamlit no informa el ancho de la pantalla, pero sí el navegador."""
    try:
        agente = st.context.headers.get("User-Agent") or ""
    except Exception:  # fuera de una sesión (pruebas, scripts)
        return False
    return "Mobi" in agente or "Android" in agente


def color_texto() -> str:
    """Color de las cifras dentro de las gráficas: el del texto del tema (claro u oscuro) que usa la persona."""
    try:
        oscuro = st.context.theme.type == "dark"
    except Exception:  # fuera de una sesión (pruebas, scripts)
        oscuro = False
    return "#FAFAFA" if oscuro else "#31333F"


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


def panel_opciones(titulo: str = "2. Ajustes"):
    """Recuadro compacto con los controles de la sección (primero el delito, después las opciones propias).

    Va después del recuadro «1. Lugares» (``lugares.recuadro_lugares``).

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
    st.caption(f"**Lectura de la gráfica.** {texto}")


def pedir_seleccion(ctx: dp.Contexto, minimo: int = 1) -> None:
    cuantos = {1: ctx.g("un", "una"), 2: "dos"}.get(minimo, str(minimo))
    if ctx.nivel == dp.LISTA:
        st.info(f"Agregue al menos {cuantos} {'lugar' if minimo == 1 else 'lugares'} en el recuadro **1. Lugares**: "
                "elija el estado y el lugar, y pulse **Agregar**.", icon=":material/arrow_upward:")
        return
    st.info(f"Seleccione al menos {cuantos} {ctx.singular if minimo == 1 else ctx.plural} en el recuadro "
            "**1. Lugares** o utilice el botón **Todos**.", icon=":material/arrow_upward:")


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

CLAVE_DELITO = "_delito_categorias"  # (tipo, subtipo, modalidad) del filtro; lo usa enlace.py
TODOS_DELITOS, TODOS_SUBTIPOS, TODAS_MODALIDADES = dp.TODOS_LOS_DELITOS, "Todos los subtipos", "Todas las modalidades"


def filtro_delito(d: dp.Datos, ctx: dp.Contexto) -> dp.Contexto:
    """Selección del delito en una fila: tipo, subtipo y modalidad, al inicio del recuadro de ajustes.

    El subtipo y la modalidad aparecen solo si el tipo elegido los tiene, con «Todos» como opción inicial. Las
    opciones van de la más a la menos frecuente en el país, y solo se ofrecen las categorías vigentes (las de
    la metodología anterior ya están unidas a su equivalente). La elección se conserva al cambiar de sección.
    """
    # Lo que se muestra depende de lo ya elegido (guardado en la sesión): se calcula antes de dibujar los
    # controles para usar solo las columnas necesarias.
    tipos = dp.opciones_delito(d)
    tipo = _elegido("p_delito_tipo", tipos, TODOS_DELITOS)
    subtipos = dp.opciones_delito(d, tipo) if tipo else []
    con_subtipo = bool(subtipos) and (len(subtipos) > 1 or subtipos[0] != tipo)
    clave_subtipo = f"p_delito_subtipo_{tipo}"
    subtipo = _elegido(clave_subtipo, subtipos, TODOS_SUBTIPOS) if con_subtipo else None
    # Un tipo con un solo subtipo del mismo nombre (p. ej. Feminicidio) pasa directo a sus modalidades.
    subtipo_efectivo = subtipo or (subtipos[0] if tipo and not con_subtipo else None)
    modalidades = dp.opciones_delito(d, tipo, subtipo_efectivo) if subtipo_efectivo else []
    con_modalidad = len(modalidades) > 1
    clave_modalidad = f"p_delito_modalidad_{tipo}_{subtipo_efectivo}"

    n = 1 + con_subtipo + con_modalidad
    columnas = [st.container()] if n == 1 else st.columns([1.3, 2.7] if n == 2 else [1.2, 2, 1])
    columnas[0].selectbox("Tipo de delito", [TODOS_DELITOS, *tipos], key="p_delito_tipo",
                          help="De mayor a menor número de delitos registrados en el país en los últimos 12 "
                               "meses. Puede escribir parte del nombre para buscarlo.")
    if con_subtipo:
        columnas[1].selectbox("Subtipo", [TODOS_SUBTIPOS, *subtipos], key=clave_subtipo)
    modalidad = None
    if con_modalidad:
        modalidad = _elegido(clave_modalidad, modalidades, TODAS_MODALIDADES)
        columnas[-1].selectbox("Modalidad", [TODAS_MODALIDADES, *modalidades], key=clave_modalidad)

    # Con modalidad, el subtipo es el efectivo (en Feminicidio, el único subtipo, del mismo nombre que el tipo).
    categorias = (tipo, subtipo_efectivo if modalidad is not None else subtipo, modalidad)
    st.session_state[CLAVE_DELITO] = categorias  # para la dirección de la página (enlace.py)
    ids, nombre, nivel = dp.delito_de_categorias(d, *categorias)
    if dp.solo_desde_cambio(d, ids):
        st.info(f"**{nombre}** se registra a partir de {dp.mes_texto(d.cambio_metodologia)}, con la "
                "metodología RNID del SESNSP; no existen cifras de periodos anteriores.", icon=":material/info:")
    return replace(ctx, ids=ids, delito=nombre, nivel_delito=nivel, categorias=categorias)


def _elegido(clave: str, opciones: list, todos: str) -> Optional[str]:
    """Valor guardado del control (``None`` si es «Todos…»); si ya no es válido, vuelve a «Todos…».

    «Todos…» es una opción de texto y no ``None``: Streamlit interpreta ``None`` como «sin elegir» y, al
    conservar el valor entre secciones, mostraría el texto genérico de la lista vacía.
    """
    if st.session_state.get(clave) not in [todos, *opciones]:  # p. ej. una categoría que dejó de publicarse
        st.session_state[clave] = todos
    valor = st.session_state[clave]
    return None if valor == todos else valor


def selector_periodo(clave: str, inicial_: str = "Mensual", contenedor=st) -> str:
    inicial(clave, inicial_)
    return contenedor.radio("Agrupar por", list(dp.PERIODOS), key=clave, horizontal=True)


# ----------------------------------------------------------------------------- cifras clave

def metricas(d: dp.Datos, unidad: dp.Unidad, ids=None) -> None:
    r = dp.resumen(d, unidad, ids)
    c1, c2, c3, c4 = st.columns(4)
    delta = None if pd.isna(r["cambio_pct"]) else f"{r['cambio_pct']:+.1f} % frente a los 12 meses previos"
    c1.metric("Delitos registrados (12 meses)", f"{r['delitos']:,.0f}", delta, delta_color="inverse",
              help="Suma de los últimos 12 meses publicados. El cambio aparece en rojo si los delitos "
                   "aumentaron y en verde si disminuyeron.")
    c2.metric("Tasa por 100 mil hab.", "—" if pd.isna(r["tasa"]) else f"{r['tasa']:,.0f}", help=AYUDA_TASA)
    c3.metric("Población", "—" if pd.isna(r["poblacion"]) else numero_corto(r["poblacion"]),
              help="Población promedio en esos 12 meses, según las proyecciones de CONAPO.")
    c4.metric("Datos hasta", dp.mes_texto(d.fechas[-1]).capitalize(),
              help="El SESNSP publica mensualmente las cifras del mes anterior.")


def numero_corto(valor: float) -> str:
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


def mapa_calor_categorias(tabla: pd.DataFrame, columna: str, titulo: str, formato: str, filas: list,
                          columnas: list) -> None:
    """Mapa de calor de categorías de delito (filas) por lugar (columnas), con el valor en cada celda.

    ``tabla`` tiene una fila por lugar y categoría, con las columnas ``lugar``, ``delito``, ``delitos``,
    ``porcentaje`` y ``columna``. El cambio porcentual usa rojo para los aumentos y azul para las disminuciones.
    """
    datos = tabla[tabla["delito"].isin(filas) & tabla["lugar"].isin(columnas)].copy()
    divergente = columna == "cambio_pct"
    magnitud = datos[columna].abs() if divergente else datos[columna]
    movil = es_movil()
    # En el teléfono, las cifras sin «%» y en letra menor; con muchas columnas, solo el color (y el detalle al tocar).
    sufijo = " %" if divergente and not movil else ""
    con_texto = not movil or len(columnas) <= 6
    datos["texto"] = datos[columna].map(lambda v: "" if pd.isna(v) or not con_texto else format(v, formato) + sufijo)
    datos["oscuro"] = (magnitud > 0.6 * magnitud.max()).fillna(False)  # texto blanco sobre los tonos intensos
    escala = alt.Scale(scheme="redblue", reverse=True, domainMid=0) if divergente else alt.Scale(scheme="orangered")
    base = alt.Chart(datos).encode(
        x=alt.X("lugar:N", sort=columnas, title=None,
                axis=alt.Axis(orient="top", labelAngle=-90 if movil else -30, labelLimit=90 if movil else 200,
                              labelOverlap=False)),
        y=alt.Y("delito:N", sort=filas, title=None,
                axis=alt.Axis(labelLimit=130 if movil else 380, labelOverlap=False, labelFontSize=10 if movil else 11)))
    celdas = base.mark_rect(stroke="white", strokeWidth=1).encode(
        color=alt.Color(f"{columna}:Q", title=titulo, scale=escala,
                        legend=alt.Legend(orient="bottom", gradientLength=320, titleLimit=500)),
        tooltip=[alt.Tooltip("lugar:N", title="Lugar"), alt.Tooltip("delito:N", title="Delito"),
                 alt.Tooltip(f"{columna}:Q", title=titulo, format=formato),
                 alt.Tooltip("delitos:Q", title="Delitos", format=",.0f"),
                 alt.Tooltip("porcentaje:Q", title="% de los delitos del lugar", format=".1f")])
    textos = base.mark_text(fontSize=9 if movil else 11).encode(
        text="texto:N", color=alt.condition("datum.oscuro", alt.value("white"), alt.value("#222222")))
    # La altura incluye los nombres de los lugares (arriba) y la leyenda (abajo): unos 190 px fijos.
    st.altair_chart(alt.layer(celdas, textos).properties(height=32 * len(filas) + 190))


def columna_entera(etiqueta: Optional[str] = None, **kwargs):
    """Columna numérica sin decimales y con separador de miles según el idioma del navegador."""
    return st.column_config.NumberColumn(etiqueta, format="localized", step=1, **kwargs)


def barras_ranking(tabla: pd.DataFrame, columna: str, titulo: str, seleccion=(),
                   referencia: Optional[tuple] = None, formato: str = ",.0f", leyenda: bool = True) -> None:
    """Barras horizontales de mayor a menor; la referencia (nombre, valor) es una barra rosa más, en su lugar."""
    datos = tabla.reset_index()[["nombre", columna]].dropna()
    if datos.empty:
        st.info("No hay datos para graficar con los filtros actuales.")
        return
    if columna == "cambio_pct":
        datos["grupo"] = np.where(datos[columna] > 0, "Aumento", "Disminución")
        dominio, colores = ["Aumento", "Disminución"], ["#d62728", "#2ca02c"]
    else:
        datos["grupo"] = np.where(datos["nombre"].isin(seleccion), "Seleccionados", "Otros lugares")
        dominio, colores = ["Seleccionados", "Otros lugares"], [COLOR_SELECCION, COLOR_RESTO]
    # La leyenda muestra solo los grupos presentes (p. ej., en una lista de lugares no hay «Otros lugares»).
    presentes = set(datos["grupo"])
    pares = [(g, c) for g, c in zip(dominio, colores, strict=True) if g in presentes]
    dominio, colores = [g for g, _ in pares], [c for _, c in pares]
    nombre_referencia = None
    if referencia is not None and pd.notna(referencia[1]):
        nombre_referencia = referencia[0]
        fila = pd.DataFrame({"nombre": [nombre_referencia], columna: [float(referencia[1])],
                             "grupo": [nombre_referencia]})
        datos = pd.concat([datos, fila], ignore_index=True)
        dominio, colores = [*dominio, nombre_referencia], [*colores, COLOR_REFERENCIA]
    datos["etiqueta"] = datos[columna].map(
        lambda v: format(v, formato.replace("~", "")) + (" %" if columna == "cambio_pct" else ""))
    movil = es_movil()
    orden = datos.sort_values(columna, ascending=False)["nombre"].tolist()
    # Nombre y cifra de la referencia en negritas.
    es_referencia = f"datum.value === {json.dumps(nombre_referencia)}" if nombre_referencia else "false"
    eje_y = alt.Y("nombre:N", sort=orden, title=None, scale=alt.Scale(paddingInner=0.18),
                  axis=alt.Axis(labelLimit=140 if movil else 280, labelOverlap=False, labelFontSize=12, ticks=False,
                                labelFontWeight={"expr": f"{es_referencia} ? 'bold' : 'normal'"}))
    eje_x = alt.X(f"{columna}:Q", title=titulo, scale=_escala_con_margen(datos[columna], 0.3 if movil else 0.12))
    base = alt.Chart(datos).encode(x=eje_x, y=eje_y)
    barras = base.mark_bar().encode(
        color=alt.Color("grupo:N", scale=alt.Scale(domain=dominio, range=colores),
                        legend=alt.Legend(orient="top", title=None, labelFontSize=12, columns=2 if movil else alt.Undefined)
                        if leyenda else None),
        tooltip=[alt.Tooltip("nombre:N", title="Nombre"), alt.Tooltip(f"{columna}:Q", title=titulo, format=formato)],
    )
    # La cifra va fuera de la barra: a la derecha si es positiva y a la izquierda si es negativa.
    peso = {"expr": f"datum.grupo === {json.dumps(nombre_referencia)} ? 'bold' : 'normal'"
            } if nombre_referencia else "normal"
    textos = [base.mark_text(align=lado, baseline="middle", dx=dx, fontSize=13, fontWeight=peso,
                             color=color_texto())
              .encode(text="etiqueta:N").transform_filter(condicion)
              for lado, dx, condicion in [("left", 4, f"datum['{columna}'] >= 0"),
                                          ("right", -4, f"datum['{columna}'] < 0")]]
    # Unos 30 px por barra; la altura incluye además el eje, su título y la leyenda.
    alto = 30 * len(datos) + (85 if leyenda else 55)
    st.altair_chart(alt.layer(barras, *textos).properties(height=alto))


def _escala_con_margen(valores: pd.Series, margen: float = 0.12) -> alt.Scale:
    """Escala del eje con espacio para las cifras junto a los extremos de las barras."""
    bajo, alto = min(0.0, float(valores.min())), max(0.0, float(valores.max()))
    espacio = margen * ((alto - bajo) or 1)
    return alt.Scale(domain=[bajo - espacio if bajo < 0 else 0, alto + espacio if alto > 0 else 0], nice=False)


def streamgraph(df: pd.DataFrame, titulo: str, cambio: Optional[pd.Timestamp] = None, n: int = 10) -> None:
    """Aporte de cada serie al total; las que no están entre las `n` mayores se juntan en «Otros lugares»."""
    df = df.dropna(how="all").fillna(0)
    if df.empty:
        st.info("No hay datos para graficar con los filtros actuales.")
        return
    orden = df.sum().sort_values(ascending=False).index
    datos = df[orden[:n]].copy()
    if len(orden) > n:
        datos["Otros lugares"] = df[orden[n:]].sum(axis=1)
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


def descomposicion(serie: pd.Series, titulo_y: str, cambio: Optional[pd.Timestamp],
                   decimales: int = 0) -> Optional[pd.DataFrame]:
    """Gráficas de la serie, su tendencia, su estacionalidad y el residual (modelo aditivo de 12 meses).

    Regresa la tabla con las cuatro series (para la tabla de datos y los meses atípicos), o None si la serie es
    demasiado corta.
    """
    serie = serie.dropna()
    if len(serie) < 24:
        st.warning("Se requieren al menos 24 meses con datos para separar la tendencia y la estacionalidad.")
        return None
    resultado = seasonal_decompose(serie, model="additive", period=12, extrapolate_trend=12)
    tabla = pd.DataFrame({"Original": serie, "Tendencia": resultado.trend,
                          "Estacionalidad": resultado.seasonal, "Residual": resultado.resid})
    formato = f",.{decimales}f"
    st.markdown("**Serie original y tendencia**")
    grafica_lineas(tabla[["Original", "Tendencia"]], titulo_y, cambio, formato)
    st.markdown("**Estacionalidad y residual**")
    grafica_lineas(tabla[["Estacionalidad", "Residual"]], titulo_y, cambio, formato, altura=330)
    return tabla


def meses_atipicos(tabla: pd.DataFrame, maximo: int = 6) -> pd.DataFrame:
    """Meses cuyo residual supera dos desviaciones estándar: muy por encima o por debajo de lo esperado.

    Lo esperado es la tendencia más la estacionalidad. Regresa mes, valor, esperado y diferencia %, de la mayor a
    la menor diferencia.
    """
    residual = tabla["Residual"].dropna()
    if residual.std() == 0 or len(residual) < 24:
        return pd.DataFrame(columns=["valor", "esperado", "diferencia_pct"])
    esperado = tabla["Tendencia"] + tabla["Estacionalidad"]
    fuera = residual[residual.abs() > 2 * residual.std()]
    datos = pd.DataFrame({"valor": tabla.loc[fuera.index, "Original"], "esperado": esperado.loc[fuera.index]})
    datos["diferencia_pct"] = (datos["valor"] / datos["esperado"] - 1) * 100
    datos = datos.replace([np.inf, -np.inf], np.nan).dropna()
    return datos.reindex(datos["diferencia_pct"].abs().sort_values(ascending=False).index).head(maximo)


def calendario(serie: pd.Series, titulo: str, formato: str) -> None:
    """Mapa de calor de una serie mensual: una fila por año y una columna por mes."""
    serie = serie.dropna()
    if serie.empty:
        return
    movil = es_movil()
    meses = [m[:3] for m in dp.dx.MESES]
    datos = pd.DataFrame({"anio": serie.index.year.astype(str), "mes": [meses[f.month - 1] for f in serie.index],
                          "valor": serie.to_numpy(dtype=float)})
    datos["texto"] = "" if movil else datos["valor"].map(lambda v: format(v, formato))
    datos["oscuro"] = datos["valor"] > datos["valor"].min() + 0.6 * (datos["valor"].max() - datos["valor"].min())
    base = alt.Chart(datos).encode(
        x=alt.X("mes:O", sort=meses, title=None, axis=alt.Axis(orient="top", labelAngle=0)),
        y=alt.Y("anio:O", title=None, sort="descending"))
    celdas = base.mark_rect(stroke="white", strokeWidth=1).encode(
        color=alt.Color("valor:Q", title=titulo, scale=alt.Scale(scheme="orangered"),
                        legend=alt.Legend(orient="bottom", gradientLength=320, titleLimit=500)),
        tooltip=[alt.Tooltip("anio:O", title="Año"), alt.Tooltip("mes:O", title="Mes"),
                 alt.Tooltip("valor:Q", title=titulo, format=formato)])
    textos = base.mark_text(fontSize=10).encode(
        text="texto:N", color=alt.condition("datum.oscuro", alt.value("white"), alt.value("#222222")))
    st.altair_chart(alt.layer(celdas, textos).properties(height=26 * datos["anio"].nunique() + 110))


def grafica_posiciones(posiciones: pd.DataFrame, tasas: pd.DataFrame, total: pd.Series, plural: str) -> None:
    """Posición de cada lugar en cada periodo (1 = la tasa más alta), con el número 1 arriba."""
    datos = (posiciones.rename_axis("periodo").reset_index()
             .melt("periodo", var_name="lugar", value_name="posicion").dropna(subset=["posicion"]))
    if datos.empty:
        st.info("No hay posiciones que mostrar con los filtros actuales.")
        return
    datos["tasa"] = [tasas.loc[f, lugar] for f, lugar in zip(datos["periodo"], datos["lugar"], strict=True)]
    datos["de"] = datos["periodo"].map(total).astype(int)
    orden = list(posiciones.index)
    lugares = list(posiciones.columns)
    maximo = int(total.max())
    base = alt.Chart(datos).encode(
        x=alt.X("periodo:O", sort=orden, title=None,
                axis=alt.Axis(labelAngle=-45 if len(orden) > 8 else 0, labelLimit=220)),
        y=alt.Y("posicion:Q", title=f"Posición entre {maximo} {plural}",
                scale=alt.Scale(reverse=True, domain=[1, maximo], nice=False, zero=False)),
        color=alt.Color("lugar:N", title=None, scale=alt.Scale(domain=lugares, range=PALETA[:len(lugares)]),
                        legend=alt.Legend(orient="bottom", columns=COLUMNAS_LEYENDA, labelLimit=320)),
        tooltip=[alt.Tooltip("lugar:N", title="Lugar"), alt.Tooltip("periodo:O", title="Periodo"),
                 alt.Tooltip("posicion:Q", title="Posición", format=".0f"),
                 alt.Tooltip("de:Q", title="Lugares con cifras"),
                 alt.Tooltip("tasa:Q", title="Tasa por 100 mil hab.", format=",.1f")])
    lineas = base.mark_line(strokeWidth=2.4, point=alt.OverlayMarkDef(size=60, filled=True))
    textos = base.mark_text(dy=-11, fontSize=11, fontWeight="bold").encode(text=alt.Text("posicion:Q", format=".0f"))
    filas_leyenda = -(-len(lugares) // COLUMNAS_LEYENDA)
    st.altair_chart(alt.layer(lineas, textos).properties(height=380 + 22 * max(0, filas_leyenda - 2)))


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
