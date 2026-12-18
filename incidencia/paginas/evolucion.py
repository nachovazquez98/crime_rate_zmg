"""Página Evolución en el tiempo: series de la selección, tendencia/estacionalidad y aporte al total."""
import streamlit as st

from incidencia import componentes as ui
from incidencia import procesamiento as dp

VISTAS = ["Comparar en el tiempo", "Tendencia y estacionalidad", "Aporte al total"]


def pagina(d: dp.Datos, ctx) -> None:
    st.title("Evolución en el tiempo")
    if ctx is None:
        ui.pedir_estado()
        return
    ui.subtitulo(d, ctx)
    ui.inicial("p_evo_vista", VISTAS[0])
    vista = st.radio("Vista", VISTAS, key="p_evo_vista", horizontal=True, label_visibility="collapsed")
    if vista == VISTAS[0]:
        _comparar(d, ctx)
    elif vista == VISTAS[1]:
        _tendencia(d, ctx)
    else:
        _aporte(d, ctx)


def _comparar(d: dp.Datos, ctx) -> None:
    ui.nota_lectura(
        f"- Se muestran los {ctx.plural} seleccionados en la barra lateral; la **línea negra punteada** "
        f"corresponde a la referencia ({ctx.referencia.nombre}).\n"
        "- **Tasa por 100 mil hab.** permite comparar lugares de distinto tamaño; **Número de delitos** muestra "
        "el volumen.\n"
        "- **Agrupar por** suma los meses: las vistas trimestral, semestral y anual atenúan las variaciones "
        "mensuales.\n"
        "- El **mapa de calor** es preferible con muchos lugares (por ejemplo, con el botón *Todos*): cada fila "
        "es un lugar y la intensidad del color indica el valor.")
    if not ctx.seleccion:
        ui.pedir_seleccion(ctx)
        return
    c1, c2, c3 = st.columns([1.3, 2, 1.2])
    ui.inicial("p_evo_indicador", "Tasa por 100 mil hab.")
    indicador = c1.radio("Indicador", list(ui.INDICADORES), key="p_evo_indicador", help=ui.AYUDA_TASA)
    periodo = ui.selector_periodo("p_evo_periodo", contenedor=c2)
    ui.inicial("p_evo_grafica", "Líneas" if len(ctx.seleccion) <= 8 else "Mapa de calor")
    grafica = c3.radio("Gráfica", ["Líneas", "Mapa de calor"], key="p_evo_grafica")

    c4, c5 = st.columns([3, 1.2])
    anios = sorted({f.year for f in d.fechas})
    # Un select_slider de rango necesita `value`; lo elegido se guarda aparte para conservarlo entre páginas.
    desde, hasta = st.session_state.get("evo_anios", (anios[0], anios[-1]))
    rango = (desde if desde in anios else anios[0], hasta if hasta in anios else anios[-1])
    desde, hasta = c4.select_slider("Años", anios, value=rango)
    st.session_state["evo_anios"] = (desde, hasta)
    ui.inicial("p_evo_referencia", True)
    con_referencia = c5.checkbox(f"Incluir {ctx.referencia.nombre}", key="p_evo_referencia",
                                 help="Agrega la referencia para identificar los lugares por encima o por debajo.")

    unidades = list(ctx.seleccionadas) + ([ctx.referencia] if con_referencia else [])
    conteos, poblacion = dp.series(d, unidades, ctx.ids)
    rango = slice(f"{desde}-01-01", f"{hasta}-12-31")
    conteos, poblacion = conteos.loc[rango], poblacion.loc[rango]
    c, tasa = dp.por_periodo(conteos, poblacion, periodo)
    es_tasa = ui.INDICADORES[indicador] == "tasa"
    datos = tasa if es_tasa else c
    titulo = f"{'Delitos por 100 mil hab.' if es_tasa else 'Delitos'} ({periodo.lower()})"
    formato = ",.1f" if es_tasa else ",.0f"
    referencia = ctx.referencia.nombre if con_referencia else None
    if grafica == "Líneas":
        ui.grafica_lineas(datos, titulo, d.cambio_metodologia, formato, referencia)
        ui.aviso_metodologia(d)
    else:
        ui.mapa_calor(datos, periodo, titulo, formato, referencia)
    ui.nota_periodo(d, periodo)
    ui.tabla_periodos(datos, periodo, "evolucion", decimales=2 if es_tasa else 0)


def _tendencia(d: dp.Datos, ctx) -> None:
    ui.nota_lectura(
        "- La **tendencia** elimina las variaciones mensuales y muestra la dirección general de la serie "
        "(aumento o disminución).\n"
        "- La **estacionalidad** es el patrón que se repite cada año (por ejemplo, meses con más robos).\n"
        "- El **residual** es la parte que no explican la tendencia ni la estacionalidad: picos o caídas "
        "atípicos.")
    opciones = [ctx.referencia.nombre, *ctx.seleccion]
    clave = f"p_evo_desc_{ctx.clave}"
    inicial_ = opciones[1] if len(opciones) > 1 else opciones[0]
    ui.inicial(clave, inicial_)
    if st.session_state[clave] not in opciones:  # se quitó de la selección
        st.session_state[clave] = inicial_
    c1, c2 = st.columns([2, 1.3])
    nombre = c1.selectbox("Lugar", opciones, key=clave,
                          help=f"La referencia o alguno de los {ctx.plural} seleccionados.")
    ui.inicial("p_evo_desc_ind", "Tasa por 100 mil hab.")
    indicador = c2.radio("Indicador", list(ui.INDICADORES), key="p_evo_desc_ind", horizontal=True)
    conteos, poblacion = dp.series(d, [ctx.unidad(nombre)], ctx.ids)
    con_poblacion = poblacion[nombre].notna().any()
    if not con_poblacion:
        st.caption(f"{nombre} no cuenta con población de CONAPO; se muestra el número de delitos.")
    if ui.INDICADORES[indicador] == "tasa" and con_poblacion:
        serie = conteos[nombre] / poblacion[nombre] * 100_000
        ui.descomposicion(serie, "Delitos por 100 mil hab. (mensual)", d.cambio_metodologia, "tendencia_tasa", 2)
    else:
        ui.descomposicion(conteos[nombre], "Delitos por mes", d.cambio_metodologia, "tendencia_delitos")


def _aporte(d: dp.Datos, ctx) -> None:
    ui.nota_lectura(
        f"- Cada franja corresponde a un {ctx.singular} de la selección; su grosor es el número de delitos que "
        "aporta.\n"
        "- Permite identificar los lugares que concentran más delitos y la evolución de su peso en el tiempo.\n"
        "- Se muestran los 10 lugares con más delitos; los demás se agrupan en *Resto*.")
    if len(ctx.seleccion) < 2:
        st.info(f"Seleccione al menos dos {ctx.plural} en la barra lateral o utilice el botón **Todos**.",
                icon=":material/arrow_back:")
        return
    conteos, _ = dp.series(d, ctx.seleccionadas, ctx.ids)
    ui.streamgraph(conteos, f"{ctx.delito}: aporte de cada {ctx.singular}", d.cambio_metodologia)
    ultimos = conteos.iloc[-12:].sum().sort_values(ascending=False)
    participacion = (ultimos / ultimos.sum() * 100).round(1).rename("% de los delitos (últimos 12 meses)")
    st.subheader("Participación en los últimos 12 meses")
    st.dataframe(participacion, height=min(320, 36 * (len(participacion) + 1)))
