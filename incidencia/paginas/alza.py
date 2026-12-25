"""Página Delitos al alza: qué delitos aumentaron más en los últimos meses en cada lugar."""
import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import enlace
from incidencia import lugares
from incidencia import procesamiento as dp

VENTANAS = {"1 mes": 1, "3 meses": 3, "6 meses": 6, "1 año": 12}


def _ventana_inicial(d: dp.Datos) -> str:
    """La ventana más larga que no cruza el cambio de metodología (para evitar saltos falsos)."""
    for nombre, meses in sorted(VENTANAS.items(), key=lambda x: -x[1]):
        if not dp.ventana_cruza_cambio(d, meses):
            return nombre
    return "1 mes"


def _texto_nivel(ctx, nivel: str) -> str:
    nombres = {"tipo": "tipos", "subtipo": "subtipos", "modalidad": "modalidades"}
    if ctx.nivel_delito is None:
        return "Se revisa cada subtipo de delito."
    if nivel == ctx.nivel_delito:
        return f"Se revisa **{ctx.delito}**, que no tiene subcategorías."
    return f"Se revisa cada uno de los {nombres[nivel]} de **{ctx.delito}**."


def pagina(d: dp.Datos) -> None:
    ui.encabezado("Delitos al alza",
                  "Lista los delitos que más aumentaron en los meses recientes frente a los meses inmediatamente "
                  "anteriores; sirve como alerta temprana.")
    ctx = lugares.recuadro_lugares(d, lugares.REVISAR)
    if ctx is None:
        return

    with ui.panel_opciones():
        ctx = ui.filtro_delito(d, ctx)
        c1, c2, c3 = st.columns([2, 1.2, 1.6], vertical_alignment="bottom")
        ui.inicial("p_alza_ventana", _ventana_inicial(d))
        ventana = c1.radio("Periodo de comparación", list(VENTANAS), key="p_alza_ventana", horizontal=True)
        ui.inicial("p_alza_minimo", 20)
        minimo = c2.number_input("Mínimo de delitos", 1, 100_000, key="p_alza_minimo")
        ui.inicial("p_alza_referencia", True)
        con_referencia = c3.checkbox("Incluir la referencia", key="p_alza_referencia")
        # Se revisan las subcategorías del delito elegido (sin filtro, los subtipos); si no tiene, el delito mismo.
        nivel = dp.nivel_desglose(d, ctx.ids, ctx.nivel_delito, sin_filtro="subtipo") or ctx.nivel_delito
        meses = VENTANAS[ventana]
        fin = d.fechas[-1]
        inicio_actual = fin - pd.DateOffset(months=meses - 1)
        inicio_previo = inicio_actual - pd.DateOffset(months=meses)
        fin_previo = inicio_actual - pd.DateOffset(months=1)
        ui.resumen_ajustes(
            f"Se compara **{dp.mes_texto(inicio_actual)} – {dp.mes_texto(fin)}** con "
            f"**{dp.mes_texto(inicio_previo)} – {dp.mes_texto(fin_previo)}**.",
            _texto_nivel(ctx, nivel),
            f"Solo se incluyen los casos con al menos {int(minimo):,} delitos en alguno de los dos periodos: con "
            "pocos delitos, los porcentajes exageran (un aumento de 1 a 3 casos equivale a +200 %).")

    unidades = list(ctx.seleccionadas)
    if con_referencia:
        unidades.append(ctx.referencia)
    if not unidades:
        ui.pedir_seleccion(ctx)
        return

    if dp.ventana_cruza_cambio(d, meses):
        st.warning(f"Los periodos comparados incluyen el cambio de metodología del SESNSP "
                   f"({dp.mes_texto(d.cambio_metodologia)}): algunos aumentos o disminuciones pueden deberse a ese "
                   "cambio y no a una variación real. Las categorías que existen en una sola de las dos "
                   "metodologías no se comparan.", icon=":material/warning:")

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
    ui.explicar("**Cambio %:** aumento del periodo reciente respecto al anterior. Al hacer clic en el encabezado "
                "de una columna, la tabla se ordena por esa columna.")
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
    mostrar = st.toggle("Mostrar la serie mensual de los primeros delitos de la lista (últimos tres años)",
                        key="p_alza_graficas")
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
    enlace.mostrar_enlace()
