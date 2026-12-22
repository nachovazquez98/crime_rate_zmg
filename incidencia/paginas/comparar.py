"""Página Comparar lugares: ranking de todos los lugares del nivel elegido."""
import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import lugares
from incidencia import procesamiento as dp

ORDEN = {"Tasa por 100 mil hab.": "tasa", "Número de delitos": "delitos", "Cambio % respecto al año anterior": "cambio_pct"}
DESCRIPCION_ORDEN = {
    "Tasa por 100 mil hab.": "**Tasa por 100 mil hab.:** delitos por cada 100 mil habitantes; es la forma adecuada "
                             "de comparar lugares de distinto tamaño.",
    "Número de delitos": "**Número de delitos:** total registrado; los lugares más poblados suelen registrar más "
                         "delitos.",
    "Cambio % respecto al año anterior": "**Cambio %:** aumento o disminución frente a los mismos meses del año "
                                         "anterior.",
}
FORMATOS = {"tasa": ",.0f", "delitos": ",.0f", "cambio_pct": "+,.1f"}
MAXIMO_GRAFICA = 40


def pagina(d: dp.Datos) -> None:
    ui.encabezado("Comparar lugares",
                  "Ordena de mayor a menor los lugares del nivel elegido y muestra la posición de cada uno "
                  "respecto a la referencia.")
    ctx = lugares.recuadro_lugares(d, lugares.RESALTAR)
    if ctx is None:
        return

    with ui.panel_opciones():
        ctx = ui.filtro_delito(d, ctx)
        municipal = ctx.nivel != "Estados"
        columnas = st.columns([1, 2.4, 1.2] if municipal else [1, 3.6])
        c1, c2 = columnas[:2]
        opciones = dp.opciones_ventana(d)
        ui.inicial("p_comp_ventana", dp.ULTIMOS_12)
        if st.session_state["p_comp_ventana"] not in opciones:
            st.session_state["p_comp_ventana"] = dp.ULTIMOS_12
        opcion = c1.selectbox("Periodo", opciones, key="p_comp_ventana")
        ui.inicial("p_comp_orden", "Tasa por 100 mil hab.")
        orden = c2.radio("Ordenar por", list(ORDEN), key="p_comp_orden", horizontal=True)
        minimo = 0
        if municipal:
            ui.inicial("p_comp_minimo", 0)
            minimo = columnas[2].select_slider("Población mínima", [0, 10_000, 50_000, 100_000, 500_000, 1_000_000],
                                      key="p_comp_minimo", format_func=lambda v: f"{v:,}")
        ui.resumen_ajustes(
            DESCRIPCION_ORDEN[orden],
            (f"Se omiten {ctx.g('los', 'las')} {ctx.plural} con menos de {minimo:,} habitantes." if minimo else
             "La población mínima permite omitir lugares muy pequeños, donde pocos delitos producen tasas muy "
             "altas.") if municipal else "")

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
            ui.explicar(f"La gráfica muestra {ctx.g('los primeros', 'las primeras')} {MAXIMO_GRAFICA}; la tabla "
                        f"completa está al final de la página.")
    ui.barras_ranking(mostrar, columna, orden, ctx.seleccion, (ctx.referencia.nombre, referencia[columna]),
                      FORMATOS[columna])
    ui.nota_lectura(
        f"Cada barra es {ctx.g('un', 'una')} {ctx.singular}; la {ui.LINEA_REFERENCIA} es "
        f"{ctx.referencia.nombre}, y las barras que la rebasan están por encima de la referencia. "
        + ("Rojo indica que los delitos aumentaron; verde, que disminuyeron." if columna == "cambio_pct" else
           f"En azul intenso, {ctx.g('los', 'las')} {ctx.plural} {ctx.g('resaltados', 'resaltadas')}."))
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
    ui.explicar("**Población:** promedio del periodo · **Cambio %:** respecto al mismo periodo del año anterior. "
                "Al hacer clic en el encabezado de una columna, la tabla se ordena por esa columna.")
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
