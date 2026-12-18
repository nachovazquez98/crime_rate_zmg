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
    st.title("Delitos al alza")
    if ctx is None:
        ui.pedir_estado()
        return
    ui.subtitulo(d, ctx)
    ui.nota_lectura(
        "- Para cada lugar y delito se comparan los **meses más recientes** con el **mismo número de meses "
        "inmediatamente anteriores**. Los mayores aumentos aparecen primero.\n"
        "- **Mínimo de delitos** evita porcentajes engañosos: pasar de 1 a 3 casos equivale a +200 %, pero con "
        "muy pocos casos.\n"
        "- Si los periodos incluyen enero de 2026, pueden aparecer variaciones derivadas del cambio de "
        "metodología del SESNSP; por ello, la ventana inicial es la más larga que no incluye ese cambio.\n"
        "- El interruptor **Mostrar gráficas** presenta la evolución mensual de los primeros renglones.")

    c1, c2 = st.columns(2)
    ui.inicial("p_alza_ventana", _ventana_inicial(d))
    ventana = c1.radio("Periodo de comparación", list(VENTANAS), key="p_alza_ventana", horizontal=True,
                       help="Meses recientes que se comparan con el mismo número de meses previos.")
    ui.inicial("p_alza_nivel", "Subtipo de delito")
    nivel = dp.NIVELES_DELITO[c2.radio("Nivel del delito", list(dp.NIVELES_DELITO), key="p_alza_nivel",
                                       horizontal=True)]
    c3, c4, c5 = st.columns([1.6, 1.2, 1.2])
    alcances = ["Selección", f"Todos los {ctx.plural}"]
    ui.inicial("p_alza_alcance", alcances[0])
    if st.session_state["p_alza_alcance"] not in alcances:
        st.session_state["p_alza_alcance"] = alcances[0]
    alcance = c3.radio("Lugares", alcances, key="p_alza_alcance", horizontal=True)
    ui.inicial("p_alza_minimo", 20)
    minimo = c4.number_input("Mínimo de delitos", 1, 100_000, key="p_alza_minimo",
                             help="En alguno de los dos periodos.")
    ui.inicial("p_alza_referencia", True)
    con_referencia = c5.checkbox(f"Incluir {ctx.referencia.nombre}", key="p_alza_referencia")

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
                   "desagregaron, por lo que pueden aparecer aumentos o disminuciones que no son reales.",
                   icon=":material/warning:")

    tabla, sin_base = dp.tabla_tendencia(d, unidades, nivel, meses, int(minimo), ctx.ids)
    if tabla.empty:
        st.info("Ningún delito cumple el mínimo con los filtros actuales. Reduzca el mínimo de delitos.")
        return
    vista = tabla.rename(columns={"zona": "Lugar", "delito": "Delito", "previo": "Periodo anterior",
                                  "actual": "Periodo reciente",
                                  "cambio_pct": "Cambio %", "tasa_actual": "Tasa del periodo reciente por 100 mil hab."})
    st.dataframe(vista, hide_index=True, column_config={
        "Periodo anterior": st.column_config.NumberColumn(format="%.0f"),
        "Periodo reciente": st.column_config.NumberColumn(format="%.0f"),
        "Cambio %": st.column_config.NumberColumn(format="%+.0f"),
        "Tasa del periodo reciente por 100 mil hab.": st.column_config.NumberColumn(format="%.2f", help=ui.AYUDA_TASA),
    })
    if sin_base:
        st.caption(f"Se omiten {sin_base} combinaciones sin delitos en el periodo anterior, porque su cambio "
                   "porcentual no puede calcularse.")
    ui.boton_csv(vista, "delitos_al_alza", indice=False)

    ui.inicial("p_alza_graficas", False)
    if st.toggle("Mostrar gráficas", key="p_alza_graficas",
                 help="Evolución mensual de los últimos tres años para los primeros renglones de la tabla."):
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
