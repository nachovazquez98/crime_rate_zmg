"""Página Delitos al alza: qué delitos aumentaron más en los últimos meses en cada lugar."""
import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import procesamiento as dp

VENTANAS = {"1 mes": 1, "3 meses": 3, "6 meses": 6, "1 año": 12}


def _ventana_inicial(d: dp.Datos) -> str:
    """La ventana más larga que no cruza el cambio de metodología (para evitar saltos falsos)."""
    for nombre, meses in sorted(VENTANAS.items(), key=lambda x: -x[1]):
        if not dp.ventana_cruza_cambio(d, meses):
            return nombre
    return "1 mes"


def pagina(d: dp.Datos, ctx) -> None:
    ui.encabezado(
        "Delitos al alza",
        "Esta sección identifica **los delitos que más aumentaron recientemente** en cada lugar. Compara los meses "
        "más recientes con el mismo número de meses inmediatamente anteriores (por ejemplo, los últimos 3 meses "
        "contra los 3 previos) y ordena los resultados del mayor al menor aumento. Constituye un indicador de "
        "alerta temprana.")
    if ctx is None:
        ui.pedir_estado()
        return
    ui.subtitulo(d, ctx)
    ctx = ui.filtro_delito(d, ctx)

    alcances = ["Selección", f"{ctx.g('Todos los', 'Todas las')} {ctx.plural}"]
    ui.inicial("p_alza_alcance", alcances[0])
    if st.session_state["p_alza_alcance"] not in alcances:
        st.session_state["p_alza_alcance"] = alcances[0]
    with ui.panel_opciones():
        c1, c2, c3 = st.columns([1.5, 1.5, 1.5])
        ui.inicial("p_alza_ventana", _ventana_inicial(d))
        ventana = c1.radio("Periodo de comparación", list(VENTANAS), key="p_alza_ventana", horizontal=True)
        ui.explicar("Meses recientes que se comparan con el mismo número de meses previos. Inicialmente se elige "
                    "el periodo más largo que no mezcla las dos metodologías del SESNSP.", c1)
        ui.inicial("p_alza_nivel", "Subtipo de delito")
        nivel = dp.NIVELES_DELITO[c2.radio("Nivel de detalle", list(dp.NIVELES_DELITO), key="p_alza_nivel",
                                           captions=ui.DESCRIPCION_NIVELES_DELITO)]
        alcance = c3.radio("Lugares", alcances, key="p_alza_alcance",
                           captions=["Solo los elegidos en la barra lateral.",
                                     f"{ctx.g('Los', 'Las')} {len(ctx.unidades)} {ctx.plural} del nivel elegido."])
        c4, c5 = st.columns([1.5, 3])
        ui.inicial("p_alza_minimo", 20)
        minimo = c4.number_input("Mínimo de delitos", 1, 100_000, key="p_alza_minimo")
        ui.explicar("Solo se muestran los casos con al menos esta cantidad de delitos en alguno de los dos periodos. "
                    "Con pocos delitos los porcentajes engañan (pasar de 1 a 3 casos es +200 %).", c4)
        ui.inicial("p_alza_referencia", True)
        con_referencia = c5.checkbox("Incluir la referencia", key="p_alza_referencia")
        ui.explicar(f"Agrega **{ctx.referencia.nombre}** a la tabla para comparar sus aumentos con los de cada "
                    "lugar.", c5)

    meses = VENTANAS[ventana]
    unidades = list(ctx.seleccionadas) if alcance == alcances[0] else list(ctx.unidades)
    if con_referencia:
        unidades.append(ctx.referencia)
    if not unidades:
        ui.pedir_seleccion(ctx)
        return

    fin = d.fechas[-1]
    inicio_actual = fin - pd.DateOffset(months=meses - 1)
    inicio_previo = inicio_actual - pd.DateOffset(months=meses)
    fin_previo = inicio_actual - pd.DateOffset(months=1)
    st.caption(f"Se compara {dp.mes_texto(inicio_actual)} – {dp.mes_texto(fin)} contra "
               f"{dp.mes_texto(inicio_previo)} – {dp.mes_texto(fin_previo)}.")
    if dp.ventana_cruza_cambio(d, meses):
        st.warning(f"Los periodos comparados incluyen el cambio de metodología del SESNSP "
                   f"({dp.mes_texto(d.cambio_metodologia)}). Algunos delitos cambiaron de denominación o se "
                   "desagregaron; en consecuencia, pueden aparecer aumentos o disminuciones que no son reales. "
                   "Las categorías que existen en una sola de las dos metodologías no se comparan.",
                   icon=":material/warning:")

    tabla, sin_base, no_comparables = dp.tabla_tendencia(d, unidades, nivel, meses, int(minimo), ctx.ids)
    if tabla.empty:
        if no_comparables:
            st.info("Las categorías del delito elegido existen en una sola de las dos metodologías y los periodos "
                    "comparados incluyen el cambio de metodología. Elija un periodo de comparación más corto.")
        else:
            st.info("Ningún delito cumple el mínimo con los filtros actuales. Reduzca el mínimo de delitos.")
        return
    tasa = "Tasa del periodo reciente por 100 mil hab."
    vista = tabla.rename(columns={"zona": "Lugar", "delito": "Delito", "previo": "Periodo anterior",
                                  "actual": "Periodo reciente", "cambio_pct": "Cambio %", "tasa_actual": tasa})
    st.subheader("Delitos ordenados del mayor al menor aumento")
    ui.explicar("**Periodo anterior** y **Periodo reciente:** delitos registrados en cada periodo · **Cambio %:** "
                "aumento respecto al periodo anterior · **Tasa:** delitos del periodo reciente por cada 100 mil "
                "habitantes. Al hacer clic en el encabezado de una columna, la tabla se ordena por esa columna.")
    ancho_lugar = min(320, 30 + 7 * int(vista["Lugar"].str.len().max()))  # para que el nombre se lea completo
    st.dataframe(vista, hide_index=True, column_config={
        "Lugar": st.column_config.TextColumn(width=ancho_lugar),
        "Periodo anterior": ui.columna_entera(),
        "Periodo reciente": ui.columna_entera(),
        "Cambio %": st.column_config.NumberColumn(format="%+.0f"),
        tasa: st.column_config.NumberColumn(format="%.2f"),
    })
    if sin_base:
        st.caption(f"Se omiten {sin_base} combinaciones sin delitos en el periodo anterior, porque su cambio "
                   "porcentual no puede calcularse.")
    if no_comparables:
        st.caption(f"Se omiten {no_comparables} combinaciones de categorías que existen en una sola de las dos "
                   "metodologías del SESNSP, porque sus periodos no son comparables.")
    ui.boton_csv(vista, "delitos_al_alza", indice=False)

    ui.inicial("p_alza_graficas", False)
    mostrar = st.toggle("Mostrar gráficas", key="p_alza_graficas")
    ui.explicar("Muestra la evolución mensual de los últimos tres años de los primeros renglones de la tabla.")
    if mostrar:
        maximo = min(20, len(tabla))
        n = 1
        if maximo > 1:
            ui.inicial("p_alza_n", 5)
            st.session_state["p_alza_n"] = min(max(int(st.session_state["p_alza_n"]), 1), maximo)
            n = st.slider("Número de gráficas", 1, maximo, key="p_alza_n")
        for fila in tabla.head(n).itertuples():
            ids = dp.ids_por_etiqueta(d, nivel, fila.delito, ctx.ids)
            unidad = ctx.unidad(fila.zona)
            conteos, poblacion = dp.series(d, [unidad], ids)
            if poblacion[fila.zona].notna().any():
                serie = conteos[fila.zona] / poblacion[fila.zona] * 100_000
                eje, formato = "Por 100 mil hab. (mensual, últimos 3 años)", ",.2f"
            else:
                serie, eje, formato = conteos[fila.zona], "Delitos (mensual, últimos 3 años)", ",.0f"
            st.markdown(f"**{fila.delito} · {fila.zona} ({fila.cambio_pct:+.0f} %)**")
            ui.grafica_lineas(serie.iloc[-36:].to_frame(fila.zona), eje, d.cambio_metodologia, formato, altura=240)
