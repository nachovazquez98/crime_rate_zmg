"""Página Comparar lugares: ranking de todos los lugares del nivel elegido."""
import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import procesamiento as dp

ORDEN = {"Tasa por 100 mil hab.": "tasa", "Número de delitos": "delitos", "Cambio % respecto al año anterior": "cambio_pct"}
DESCRIPCION_ORDEN = ["Delitos por cada 100 mil habitantes. Es la forma justa de comparar lugares de distinto tamaño.",
                     "Total de delitos registrados. Los lugares más poblados suelen quedar arriba.",
                     "Aumento o disminución frente a los mismos meses del año anterior."]
FORMATOS = {"tasa": ",.0f", "delitos": ",.0f", "cambio_pct": "+,.1f"}
MAXIMO_GRAFICA = 40


def pagina(d: dp.Datos, ctx) -> None:
    plural = ctx.plural if ctx else "lugares"
    ui.encabezado(
        "Comparar lugares",
        f"Esta sección ordena **{ctx.g('todos los', 'todas las') if ctx else 'todos los'} {plural}** de mayor a "
        "menor según el indicador elegido. Permite identificar los lugares con más y menos delitos y determinar "
        "la posición de cada uno respecto a la referencia (el total nacional, estatal o metropolitano).")
    if ctx is None:
        ui.pedir_estado()
        return
    ui.subtitulo(d, ctx)
    ctx = ui.filtro_delito(d, ctx)

    with ui.panel_opciones():
        c1, c2, c3 = st.columns([1.1, 1.8, 1.1])
        opciones = dp.opciones_ventana(d)
        ui.inicial("p_comp_ventana", dp.ULTIMOS_12)
        if st.session_state["p_comp_ventana"] not in opciones:
            st.session_state["p_comp_ventana"] = dp.ULTIMOS_12
        opcion = c1.selectbox("Periodo", opciones, key="p_comp_ventana")
        ui.explicar("Los 12 meses más recientes o un año completo.", c1)
        ui.inicial("p_comp_orden", "Tasa por 100 mil hab.")
        orden = c2.radio("Ordenar por", list(ORDEN), key="p_comp_orden", captions=DESCRIPCION_ORDEN)
        minimo = 0
        if ctx.nivel != "Estados":
            ui.inicial("p_comp_minimo", 0)
            minimo = c3.select_slider("Población mínima", [0, 10_000, 50_000, 100_000, 500_000, 1_000_000],
                                      key="p_comp_minimo", format_func=lambda v: f"{v:,}")
            ui.explicar("Oculta los lugares con menos habitantes. En lugares muy pequeños, un número reducido de "
                        "delitos produce tasas muy altas.", c3)

    columna = ORDEN[orden]
    tabla = dp.tabla_comparativa(d, ctx.unidades + (ctx.referencia,), ctx.ids, opcion)
    if tabla["delitos"].isna().all():
        st.info(f"No hay cifras de **{ctx.delito}** en el periodo elegido, porque se registra a partir de "
                f"{dp.mes_texto(d.cambio_metodologia)}. Elija «{dp.ULTIMOS_12}» en Periodo.")
        return
    referencia = tabla.loc[ctx.referencia.nombre]
    tabla = tabla.drop(ctx.referencia.nombre)
    tabla = tabla[tabla["poblacion"].fillna(0) >= minimo] if minimo else tabla
    tabla = tabla.sort_values(columna, ascending=False, na_position="last")
    tabla.insert(0, "posicion", range(1, len(tabla) + 1))

    st.subheader(f"{orden}: {ctx.plural} de mayor a menor")
    st.caption(f"Periodo: {dp.texto_ventana(d, opcion)}.")
    _resumen_extremos(tabla, referencia, columna, ctx)

    mostrar = tabla
    if len(tabla) > MAXIMO_GRAFICA:
        ui.inicial("p_comp_todos", False)
        etiqueta = f"Mostrar {ctx.g('los', 'las')} {len(tabla)} {ctx.plural} en la gráfica"
        if not st.toggle(etiqueta, key="p_comp_todos"):
            mostrar = tabla.head(MAXIMO_GRAFICA)
            ui.explicar(f"Por legibilidad, la gráfica muestra {ctx.g('los primeros', 'las primeras')} "
                        f"{MAXIMO_GRAFICA}; la tabla de abajo {ctx.g('incluye todos', 'incluye todas')}. Active el "
                        f"interruptor para {ctx.g('verlos todos', 'verlas todas')} en la gráfica.")
    ui.barras_ranking(mostrar, columna, orden, ctx.seleccion, (ctx.referencia.nombre, referencia[columna]),
                      FORMATOS[columna])
    ui.nota_lectura(
        f"- Cada barra es {ctx.g('un', 'una')} {ctx.singular}. La **{ui.LINEA_REFERENCIA}** es el valor de "
        f"**{ctx.referencia.nombre}**: "
        "las barras que la rebasan están por encima de la referencia.\n"
        + ("- Rojo indica que los delitos aumentaron; verde, que disminuyeron.\n" if columna == "cambio_pct" else
           "- Las barras en azul intenso son los lugares elegidos en la barra lateral; las claras, el resto.\n")
        + "- Al colocar el cursor sobre una barra se muestra su valor exacto.")
    if columna == "cambio_pct" and d.cambio_metodologia is not None and ctx.ids is not None:
        st.caption("Si el periodo incluye enero de 2026, algunas variaciones pueden deberse a la nueva "
                   "metodología del SESNSP y no a un cambio real.")

    _tabla(tabla, referencia, ctx, d)


def _resumen_extremos(tabla: pd.DataFrame, referencia: pd.Series, columna: str, ctx) -> None:
    validos = tabla.dropna(subset=[columna])
    if validos.empty:
        return
    formato = FORMATOS[columna]
    sufijo = " %" if columna == "cambio_pct" else ""
    mayor, menor = validos.iloc[0], validos.iloc[-1]
    texto = (f"**Valor más alto:** {mayor.name} ({format(mayor[columna], formato)}{sufijo}) · "
             f"**Valor más bajo:** {menor.name} ({format(menor[columna], formato)}{sufijo})")
    if pd.notna(referencia[columna]):
        encima = int((validos[columna] > referencia[columna]).sum())
        texto += (f" · **{ctx.referencia.nombre}:** {format(referencia[columna], formato)}{sufijo} "
                  f"({encima} de {len(validos)} {ctx.plural} por encima)")
    st.markdown(texto)


def _tabla(tabla: pd.DataFrame, referencia: pd.Series, ctx, d: dp.Datos) -> None:
    vista = tabla.reset_index()
    columnas = ["posicion", "nombre"]
    if ctx.nivel == "Zonas metropolitanas":
        columnas += ["tipo", "entidad"]
    elif ctx.nivel == "Municipios":
        metro = dp.metropoli_de(d)
        vista["metropoli"] = [metro.get(ctx.unidad(n).cves[0], "—") for n in vista["nombre"]]
        columnas += ["metropoli"]
    columnas += ["poblacion", "delitos", "tasa", "cambio_pct"]
    vista = vista[columnas]
    vista[["poblacion", "delitos"]] = vista[["poblacion", "delitos"]].round()
    maximo = float(vista["tasa"].max()) if vista["tasa"].notna().any() else 1.0
    st.subheader("Tabla completa")
    ui.explicar("**Población:** promedio del periodo · **Delitos:** suma del periodo · **Tasa:** delitos por cada "
                "100 mil habitantes · **Cambio %:** respecto al mismo periodo del año anterior. Al hacer clic en el "
                "encabezado de una columna, la tabla se ordena por esa columna.")
    st.dataframe(
        vista, hide_index=True,
        column_config={
            "posicion": st.column_config.NumberColumn("#", format="%d", width="small"),
            "nombre": st.column_config.TextColumn(ctx.singular.capitalize()),
            "tipo": st.column_config.TextColumn("Tipo"),
            "entidad": st.column_config.TextColumn("Entidad"),
            "metropoli": st.column_config.TextColumn("Zona metropolitana",
                                                     help="Metrópoli oficial (2020) a la que pertenece"),
            "poblacion": ui.columna_entera("Población"),
            "delitos": ui.columna_entera("Delitos"),
            "tasa": st.column_config.ProgressColumn("Tasa por 100 mil hab.", format="%.0f", min_value=0,
                                                    max_value=maximo, help=ui.AYUDA_TASA),
            "cambio_pct": st.column_config.NumberColumn("Cambio %", format="%+.1f",
                                                        help="Respecto a los mismos meses del año anterior"),
        })
    st.caption(f"Referencia ({ctx.referencia.nombre}): {referencia['delitos']:,.0f} delitos, tasa "
               f"{referencia['tasa']:,.0f} por 100 mil hab."
               + (f", cambio {referencia['cambio_pct']:+.1f} %." if pd.notna(referencia["cambio_pct"]) else "."))
    ui.boton_csv(vista, f"comparar_{ctx.plural.replace(' ', '_')}", indice=False)
