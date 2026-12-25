"""Página Tipos de delito: un delito y sus subcategorías comparados entre varios lugares."""
import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import enlace
from incidencia import lugares
from incidencia import procesamiento as dp

# Indicador: (columna, formato). La tasa lleva un decimal porque las subcategorías tienen tasas pequeñas.
INDICADORES = {"Tasa por 100 mil hab.": ("tasa", ",.1f"), "Número de delitos": ("delitos", ",.0f"),
               "Cambio % anual": ("cambio_pct", "+,.1f")}
DESCRIPCION_INDICADORES = {
    "Tasa por 100 mil hab.": "**Tasa por 100 mil hab.:** delitos por cada 100 mil habitantes; permite comparar "
                             "lugares de distinto tamaño.",
    "Número de delitos": "**Número de delitos:** total registrado en el periodo.",
    "Cambio % anual": "**Cambio % anual:** variación frente a los mismos meses del año anterior.",
}
NOMBRE_NIVEL = {"tipo": "tipos", "subtipo": "subtipos", "modalidad": "modalidades",
                dp.BIEN_JURIDICO: "bienes jurídicos afectados"}
# Con «Todos los delitos», el mapa de calor puede agrupar por tipo de delito o por bien jurídico afectado.
AGRUPACIONES = {"Tipo de delito": "tipo", "Bien jurídico afectado": dp.BIEN_JURIDICO}
MAXIMO_FILAS = 15     # subcategorías en el mapa de calor
MAXIMO_LUGARES = 20   # columnas del mapa de calor (la referencia y los primeros 19 lugares elegidos)


def pagina(d: dp.Datos) -> None:
    ui.encabezado("Tipos de delito",
                  "Compara un delito y sus subcategorías entre varios lugares; por ejemplo, el robo y sus subtipos "
                  "en varios estados.")
    ctx = lugares.recuadro_lugares(d, lugares.GRAFICAR)
    if ctx is None:
        return

    ventanas = dp.opciones_ventana(d)
    ui.inicial("p_del_ventana", dp.ULTIMOS_12)
    if st.session_state["p_del_ventana"] not in ventanas:
        st.session_state["p_del_ventana"] = dp.ULTIMOS_12
    ui.inicial("p_del_indicador", "Tasa por 100 mil hab.")
    with ui.panel_opciones():
        ctx = ui.filtro_delito(d, ctx)
        todos = ctx.nivel_delito is None
        columnas = st.columns([2.6, 1.9, 1.2] if todos else [2.6, 1.2])
        indicador = columnas[0].radio("Indicador", list(INDICADORES), key="p_del_indicador", horizontal=True)
        if todos:
            ui.inicial("p_del_agrupar", "Tipo de delito")
            agrupar = columnas[1].radio("Agrupar por", list(AGRUPACIONES), key="p_del_agrupar", horizontal=True)
            nivel = AGRUPACIONES[agrupar]
        else:
            nivel = dp.nivel_desglose(d, ctx.ids, ctx.nivel_delito)
        opcion = columnas[-1].selectbox("Periodo", ventanas, key="p_del_ventana")
        ui.resumen_ajustes(DESCRIPCION_INDICADORES[indicador], _texto_desglose(ctx, nivel))
    if not ctx.seleccion:
        ui.pedir_seleccion(ctx)
        return

    columna, formato = INDICADORES[indicador]
    unidades = [ctx.referencia, *ctx.seleccionadas]
    tabla = dp.tabla_comparativa(d, unidades, ctx.ids, opcion)
    _comparacion(d, ctx, tabla, columna, indicador, formato, opcion)
    composicion = None
    if nivel is not None:
        composicion = _subcategorias(d, ctx, unidades, nivel, columna, indicador, formato, opcion)
    _datos(ctx, tabla, composicion)
    enlace.mostrar_enlace()


def _texto_desglose(ctx, nivel) -> str:
    if nivel is None:
        return f"**{ctx.delito}** no tiene subcategorías; se compara entre los lugares elegidos."
    if nivel == dp.BIEN_JURIDICO:
        return ("Se comparan todos los delitos y, en el mapa de calor, se agrupan según el bien jurídico afectado "
                "(por ejemplo, el patrimonio, la familia o la vida y la integridad corporal).")
    if ctx.nivel_delito is None:
        return "Se comparan todos los delitos y, en el mapa de calor, cada uno de sus tipos."
    return f"Se compara **{ctx.delito}** y, en el mapa de calor, cada uno de sus {NOMBRE_NIVEL[nivel]}."


def _comparacion(d: dp.Datos, ctx, tabla: pd.DataFrame, columna: str, indicador: str, formato: str,
                 opcion: str) -> None:
    """El delito elegido en cada lugar, con la referencia como una barra más."""
    referencia = ctx.referencia.nombre
    st.subheader(f"{ctx.delito}: comparación entre lugares")
    st.caption(f"Periodo: {dp.texto_ventana(d, opcion)}.")
    if tabla[columna].drop(referencia).isna().all():
        st.info(f"No hay cifras de **{ctx.delito}** para este indicador en el periodo elegido.")
        return
    ui.barras_ranking(tabla.drop(referencia), columna, indicador, ctx.seleccion,
                      (referencia, tabla.loc[referencia, columna]), formato, leyenda=False)
    ui.nota_lectura(
        f"Cada barra corresponde a {ctx.g('uno de los', 'una de las')} {ctx.plural} "
        f"{ctx.g('elegidos', 'elegidas')}; la {ui.BARRA_REFERENCIA} es {referencia}. "
        + ("En rojo, los lugares donde el delito aumentó; en verde, donde disminuyó." if columna == "cambio_pct"
           else "Los lugares que aparecen arriba de ella están por encima de la referencia."))


def _subcategorias(d: dp.Datos, ctx, unidades: list, nivel: str, columna: str, indicador: str, formato: str,
                   opcion: str) -> pd.DataFrame:
    """Mapa de calor: cada subcategoría del delito elegido (filas) en cada lugar (columnas)."""
    en_mapa = unidades[:MAXIMO_LUGARES]
    composicion = pd.concat([_composicion_lugar(d, u, nivel, ctx.ids, opcion) for u in unidades],
                            ignore_index=True)
    st.subheader("Todos los delitos por bien jurídico afectado y lugar" if nivel == dp.BIEN_JURIDICO else
                 f"Subcategorías de {ctx.delito.lower() if ctx.nivel_delito is None else ctx.delito} por lugar")
    if composicion.empty:
        st.info("No hay delitos registrados en el periodo elegido.")
        return composicion
    # Las filas se ordenan por el total en los lugares elegidos (sin la referencia, que suele dominar).
    elegidos = composicion[composicion["lugar"] != ctx.referencia.nombre]
    totales = (elegidos if not elegidos.empty else composicion).groupby("delito")["delitos"].sum()
    filas = totales.sort_values(ascending=False).index[:MAXIMO_FILAS].tolist()
    ui.mapa_calor_categorias(composicion, columna, indicador, formato, filas, [u.nombre for u in en_mapa])
    avisos = []
    if len(totales) > MAXIMO_FILAS:
        avisos.append(f"Se muestran las {MAXIMO_FILAS} subcategorías con más delitos en los lugares elegidos; "
                      "la tabla de datos incluye todas.")
    if len(unidades) > MAXIMO_LUGARES:
        avisos.append(f"El mapa de calor incluye la referencia y {MAXIMO_LUGARES - 1} lugares; la tabla de datos "
                      "incluye todos.")
    ui.nota_lectura(
        "Cada celda indica el valor de una subcategoría en un lugar. "
        + ("Rojo indica aumento y azul, disminución; las celdas vacías no tienen cifras comparables. "
           if columna == "cambio_pct" else "Los tonos más intensos corresponden a valores más altos. ")
        + " ".join(avisos))
    _nota_clasificacion_anterior(d, filas, nivel)
    return composicion


def _composicion_lugar(d: dp.Datos, unidad: dp.Unidad, nivel: str, ids, opcion: str) -> pd.DataFrame:
    tabla = dp.tabla_composicion(d, unidad, nivel, ids, opcion)
    # Como números: las cifras faltantes quedan vacías en la tabla y no como «None».
    tabla = tabla.reindex(columns=["delitos", "porcentaje", "tasa", "delitos_anteriores", "cambio_pct"]).astype(float)
    return tabla.reset_index().assign(lugar=unidad.nombre)


def _datos(ctx, tabla: pd.DataFrame, composicion) -> None:
    st.subheader("Datos")
    if composicion is not None and not composicion.empty:
        vista = composicion[["lugar", "delito", "delitos", "porcentaje", "tasa", "delitos_anteriores",
                             "cambio_pct"]]
        archivo = "tipos_de_delito_por_lugar"
    else:
        vista = tabla.reset_index().rename(columns={"nombre": "lugar"})[
            ["lugar", "poblacion", "delitos", "tasa", "delitos_anteriores", "cambio_pct"]]
        archivo = "delito_por_lugar"
    st.dataframe(vista, hide_index=True, column_config={
        "lugar": st.column_config.TextColumn("Lugar", width="medium"),
        "delito": st.column_config.TextColumn("Delito", width="large"),
        "poblacion": ui.columna_entera("Población"),
        "delitos": ui.columna_entera("Delitos"),
        "porcentaje": st.column_config.NumberColumn("% de los delitos del lugar", format="%.1f"),
        "tasa": st.column_config.NumberColumn("Tasa por 100 mil hab.", format="%.2f"),
        "delitos_anteriores": ui.columna_entera("Año anterior"),
        "cambio_pct": st.column_config.NumberColumn("Cambio %", format="%+.1f"),
    })
    ui.explicar("**Año anterior:** mismos meses del año previo. **Cambio %:** sin cifra (*None*) si no hubo "
                "registros el año anterior o si la categoría existe en una sola de las dos metodologías del SESNSP.")
    ui.boton_csv(vista, archivo, indice=False)


def _nota_clasificacion_anterior(d: dp.Datos, categorias, nivel: str) -> None:
    """Explica las categorías de la metodología anterior que la RNID desagregó (p. ej. «Extorsión»)."""
    if d.cambio_metodologia is None:
        return
    existe = dp.vigencia(d, nivel)
    anteriores = [f"«{c}»" for c in categorias if c in existe.index and not existe.loc[c, "en_rnid"]]
    if not anteriores:
        return
    lista = anteriores[0] if len(anteriores) == 1 else f"{', '.join(anteriores[:-1])} y {anteriores[-1]}"
    ultimo = dp.mes_texto(d.cambio_metodologia - pd.DateOffset(months=1))
    ui.explicar(f"**Clasificación anterior:** {lista} {'reúne' if len(anteriores) == 1 else 'reúnen'} registros "
                f"hasta {ultimo}. A partir de {dp.mes_texto(d.cambio_metodologia)}, esos delitos se registran en "
                "las categorías desagregadas de la metodología RNID.")
