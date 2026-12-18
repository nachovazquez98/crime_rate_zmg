"""Página Tipos de delito: qué delitos pesan más en un lugar y cómo han cambiado."""
import altair as alt
import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import procesamiento as dp


def pagina(d: dp.Datos, ctx) -> None:
    ui.encabezado(
        "Tipos de delito",
        "Esta sección muestra **los delitos que más se registran en un lugar**, el porcentaje que representa cada "
        "uno y su variación frente al año anterior. Permite conocer la composición de la delincuencia de un "
        "lugar y seguir la evolución de cada tipo de delito.")
    if ctx is None:
        ui.pedir_estado()
        return
    ui.subtitulo(d, ctx)
    ctx = ui.filtro_delito(d, ctx)

    opciones = [ctx.referencia.nombre, *ctx.seleccion,
                *[u.nombre for u in ctx.unidades if u.nombre not in ctx.seleccion]]
    clave = f"p_del_lugar_{ctx.clave}"
    ui.inicial(clave, ctx.referencia.nombre)  # panorama general del nivel elegido
    if st.session_state[clave] not in opciones:
        st.session_state[clave] = ctx.referencia.nombre
    ventanas = dp.opciones_ventana(d)
    ui.inicial("p_del_ventana", dp.ULTIMOS_12)
    if st.session_state["p_del_ventana"] not in ventanas:
        st.session_state["p_del_ventana"] = dp.ULTIMOS_12
    ui.inicial("p_del_nivel", "Subtipo de delito")

    with ui.panel_opciones():
        c1, c2, c3 = st.columns([1.6, 2, 1.1])
        nombre = c1.selectbox("Lugar", opciones, key=clave)
        ui.explicar(f"Inicialmente se muestra la referencia ({ctx.referencia.nombre}). La lista sigue con los "
                    "lugares elegidos en la barra lateral y al final el resto.", c1)
        nivel = dp.NIVELES_DELITO[c2.radio("Nivel de detalle", list(dp.NIVELES_DELITO), key="p_del_nivel",
                                           captions=ui.DESCRIPCION_NIVELES_DELITO)]
        opcion = c3.selectbox("Periodo", ventanas, key="p_del_ventana")
        ui.explicar("Los 12 meses más recientes o un año completo.", c3)
    if ctx.ids is not None:
        st.caption(f"Se desglosa el delito elegido en el recuadro Delito: **{ctx.delito}**.")

    unidad = ctx.unidad(nombre)
    tabla = dp.tabla_composicion(d, unidad, nivel, ctx.ids, opcion)
    if tabla.empty or tabla["delitos"].sum() == 0:
        st.info("No hay delitos registrados con los filtros actuales en ese periodo.")
        return

    st.subheader(f"Delitos más frecuentes: {nombre}")
    st.caption(f"Periodo: {dp.texto_ventana(d, opcion)}.")
    _barras(tabla.head(15))
    ui.explicar("Cada barra es un delito; la cifra a la derecha es el porcentaje que representa del total. Se "
                "muestran los 15 más frecuentes; la tabla incluye todos.")
    vista = tabla.reset_index()
    ancho_delito = min(560, 30 + 7 * int(vista["delito"].str.len().max()))  # para que el nombre se lea completo
    st.dataframe(vista, hide_index=True, column_config={
        "delito": st.column_config.TextColumn("Delito", width=ancho_delito),
        "delitos": ui.columna_entera("Delitos"),
        "porcentaje": st.column_config.ProgressColumn("% del total", format="%.1f", min_value=0, max_value=100),
        "tasa": st.column_config.NumberColumn("Tasa por 100 mil hab.", format="%.1f"),
        "delitos_anteriores": ui.columna_entera("Año anterior"),
        "cambio_pct": st.column_config.NumberColumn("Cambio %", format="%+.1f"),
    })
    ui.explicar("**Año anterior:** delitos en los mismos meses del año previo · **Cambio %:** positivo si "
                "aumentaron, negativo si disminuyeron. El cambio queda vacío (None) si el delito no tuvo registros "
                "en el año anterior o si la categoría no existe en los dos periodos; por ejemplo, las que se "
                "registran a partir de la metodología 2026.")
    _nota_clasificacion_anterior(d, tabla.index, nivel)
    ui.boton_csv(vista, "tipos_de_delito", indice=False)

    st.subheader(f"Evolución de los principales delitos: {nombre}")
    categorias_todas = list(tabla.index)
    clave_cat = f"p_del_cats_{ctx.clave}_{nombre}_{nivel}"
    ui.inicial(clave_cat, categorias_todas[:5])
    guardadas = st.session_state[clave_cat]
    vigentes = [c for c in guardadas if c in categorias_todas]
    if len(vigentes) != len(guardadas):  # cambió el delito o el periodo y ya no existen algunas categorías
        st.session_state[clave_cat] = vigentes or categorias_todas[:5]
    with ui.panel_opciones():  # a todo el ancho: dentro de columnas la lista oculta los delitos que no caben
        categorias = st.multiselect("Delitos a graficar", categorias_todas, key=clave_cat)
        ui.explicar("Inicialmente, los cinco más frecuentes. Se pueden agregar o quitar delitos de la lista.")
        periodo = ui.selector_periodo("p_del_periodo")
    conteos = dp.conteos_por_categoria(d, unidad, nivel, ctx.ids)[categorias]
    poblacion = dp.poblacion_unidad(d, unidad)
    c, tasa = dp.por_periodo(conteos, poblacion, periodo)
    if poblacion.notna().any():
        datos, eje, formato, decimales = tasa, f"Por 100 mil hab. ({periodo.lower()})", ",.2f", 2
    else:
        st.caption(f"{nombre} no cuenta con población de CONAPO; se muestra el número de delitos.")
        datos, eje, formato, decimales = c, f"Delitos ({periodo.lower()})", ",.0f", 0
    ui.grafica_lineas(datos, eje, d.cambio_metodologia, formato)
    ui.aviso_metodologia(d)
    ui.nota_periodo(d, periodo)
    ui.tabla_periodos(datos, periodo, "tipos_de_delito_en_el_tiempo", decimales=decimales)


def _nota_clasificacion_anterior(d: dp.Datos, categorias, nivel: str) -> None:
    """Explica las categorías de la metodología anterior que la RNID desagregó (p. ej. «Extorsión»)."""
    if d.cambio_metodologia is None:
        return
    existe = dp.vigencia(d, nivel)
    anteriores = [f"«{c}»" for c in categorias if not existe.loc[c, "en_rnid"]]
    if not anteriores:
        return
    lista = anteriores[0] if len(anteriores) == 1 else f"{', '.join(anteriores[:-1])} y {anteriores[-1]}"
    ultimo = dp.mes_texto(d.cambio_metodologia - pd.DateOffset(months=1))
    ui.explicar(f"**Clasificación anterior:** {lista} {'reúne' if len(anteriores) == 1 else 'reúnen'} registros "
                f"hasta {ultimo}. A partir de {dp.mes_texto(d.cambio_metodologia)}, esos delitos se registran en "
                "las categorías desagregadas de la metodología RNID.")


def _barras(tabla) -> None:
    datos = tabla.reset_index()
    datos["etiqueta"] = datos["porcentaje"].map(lambda v: f"{v:.1f} %")
    base = alt.Chart(datos).encode(
        y=alt.Y("delito:N", sort="-x", title=None, axis=alt.Axis(labelLimit=420, labelOverlap=False)),
        x=alt.X("delitos:Q", title="Delitos en el periodo"),
    )
    barras = base.mark_bar(color=ui.COLOR_SELECCION).encode(tooltip=[
        alt.Tooltip("delito:N", title="Delito"), alt.Tooltip("delitos:Q", title="Delitos", format=",.0f"),
        alt.Tooltip("porcentaje:Q", title="% del total", format=".1f"),
        alt.Tooltip("tasa:Q", title="Tasa por 100 mil hab.", format=",.1f")])
    textos = base.mark_text(align="left", dx=3, color=ui.COLOR_ETIQUETAS, fontSize=11).encode(text="etiqueta:N")
    st.altair_chart(alt.layer(barras, textos).properties(height=28 * len(datos) + 60))  # + eje y su título
