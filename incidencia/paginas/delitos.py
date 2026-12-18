"""Página Tipos de delito: qué delitos pesan más en un lugar y cómo han cambiado."""
import altair as alt
import streamlit as st

from incidencia import componentes as ui
from incidencia import procesamiento as dp


def pagina(d: dp.Datos, ctx) -> None:
    st.title("Tipos de delito")
    if ctx is None:
        ui.pedir_estado()
        return
    ui.subtitulo(d, ctx)
    ui.nota_lectura(
        "- Para el lugar elegido se muestran los delitos más frecuentes, el porcentaje que representan del total "
        "y su variación respecto a los mismos meses del año anterior.\n"
        "- **Nivel:** *Tipo* agrupa (por ejemplo, *Robo*); *Subtipo* desagrega (robo a casa habitación, a "
        "negocio, de vehículo); *Modalidad* precisa aún más (con o sin violencia).\n"
        "- Si en la barra lateral se eligió un delito, la página desglosa ese delito.")

    opciones = [ctx.referencia.nombre, *ctx.seleccion,
                *[u.nombre for u in ctx.unidades if u.nombre not in ctx.seleccion]]
    clave = f"p_del_lugar_{ctx.clave}"
    ui.inicial(clave, ctx.seleccion[0] if ctx.seleccion else ctx.referencia.nombre)
    if st.session_state[clave] not in opciones:
        st.session_state[clave] = ctx.referencia.nombre
    c1, c2, c3 = st.columns([1.6, 2, 1.1])
    nombre = c1.selectbox("Lugar", opciones, key=clave, help="Primero la referencia, después la selección y al final el resto.")
    ui.inicial("p_del_nivel", "Subtipo de delito")
    nivel = dp.NIVELES_DELITO[c2.radio("Nivel", list(dp.NIVELES_DELITO), key="p_del_nivel", horizontal=True)]
    ventanas = dp.opciones_ventana(d)
    ui.inicial("p_del_ventana", dp.ULTIMOS_12)
    if st.session_state["p_del_ventana"] not in ventanas:
        st.session_state["p_del_ventana"] = dp.ULTIMOS_12
    opcion = c3.selectbox("Periodo", ventanas, key="p_del_ventana")

    unidad = ctx.unidad(nombre)
    tabla = dp.tabla_composicion(d, unidad, nivel, ctx.ids, opcion)
    if tabla.empty or tabla["delitos"].sum() == 0:
        st.info("No hay delitos registrados con los filtros actuales en ese periodo.")
        return

    st.subheader(f"Delitos más frecuentes en {nombre}")
    st.caption(f"Periodo: {dp.texto_ventana(d, opcion)}.")
    _barras(tabla.head(15))
    vista = tabla.reset_index()
    st.dataframe(vista, hide_index=True, column_config={
        "delito": st.column_config.TextColumn("Delito"),
        "delitos": st.column_config.NumberColumn("Delitos", format="%.0f"),
        "porcentaje": st.column_config.ProgressColumn("% del total", format="%.1f", min_value=0, max_value=100),
        "tasa": st.column_config.NumberColumn("Tasa por 100 mil hab.", format="%.1f", help=ui.AYUDA_TASA),
        "delitos_anteriores": st.column_config.NumberColumn("Año anterior", format="%.0f"),
        "cambio_pct": st.column_config.NumberColumn("Cambio %", format="%+.1f"),
    })
    ui.boton_csv(vista, "tipos_de_delito", indice=False)

    st.subheader(f"Evolución de los principales delitos en {nombre}")
    categorias_todas = list(tabla.index)
    clave_cat = f"p_del_cats_{ctx.clave}_{nombre}_{nivel}"
    ui.inicial(clave_cat, categorias_todas[:5])
    guardadas = st.session_state[clave_cat]
    vigentes = [c for c in guardadas if c in categorias_todas]
    if len(vigentes) != len(guardadas):  # cambió el delito o el periodo y ya no existen algunas categorías
        st.session_state[clave_cat] = vigentes or categorias_todas[:5]
    categorias = st.multiselect("Delitos (ordenados de más a menos frecuentes)", categorias_todas, key=clave_cat)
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


def _barras(tabla) -> None:
    datos = tabla.reset_index()
    datos["etiqueta"] = datos["porcentaje"].map(lambda v: f"{v:.1f} %")
    base = alt.Chart(datos).encode(
        y=alt.Y("delito:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
        x=alt.X("delitos:Q", title="Delitos en el periodo"),
    )
    barras = base.mark_bar(color=ui.COLOR_SELECCION).encode(tooltip=[
        alt.Tooltip("delito:N", title="Delito"), alt.Tooltip("delitos:Q", title="Delitos", format=",.0f"),
        alt.Tooltip("porcentaje:Q", title="% del total", format=".1f"),
        alt.Tooltip("tasa:Q", title="Tasa por 100 mil hab.", format=",.1f")])
    textos = base.mark_text(align="left", dx=3, color="#444", fontSize=11).encode(text="etiqueta:N")
    st.altair_chart(alt.layer(barras, textos).properties(height=24 * len(datos) + 30))
