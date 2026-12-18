"""Página Evolución en el tiempo: series de la selección, tendencia/estacionalidad y aporte al total."""
import streamlit as st

from incidencia import componentes as ui
from incidencia import procesamiento as dp

VISTAS = ["Comparar en el tiempo", "Tendencia y estacionalidad", "Aporte al total"]
DESCRIPCION_VISTAS = [
    "Una línea por lugar, mes a mes o por año.",
    "Separa la dirección general de los delitos de los altibajos que se repiten cada año.",
    "Contribución de cada lugar al total de delitos.",
]


def pagina(d: dp.Datos, ctx) -> None:
    ui.encabezado(
        "Evolución en el tiempo",
        "Esta sección muestra **la evolución de los delitos desde 2015** en los lugares elegidos en la barra "
        "lateral. Permite identificar aumentos y disminuciones, comparar la trayectoria de varios lugares y "
        "detectar meses o años atípicos.")
    if ctx is None:
        ui.pedir_estado()
        return
    ui.subtitulo(d, ctx)
    ctx = ui.filtro_delito(d, ctx)
    ui.inicial("p_evo_vista", VISTAS[0])
    vista = st.radio("Tipo de análisis", VISTAS, key="p_evo_vista", horizontal=True, captions=DESCRIPCION_VISTAS)
    st.divider()
    if vista == VISTAS[0]:
        _comparar(d, ctx)
    elif vista == VISTAS[1]:
        _tendencia(d, ctx)
    else:
        _aporte(d, ctx)


def _comparar(d: dp.Datos, ctx) -> None:
    if not ctx.seleccion:
        ui.pedir_seleccion(ctx)
        return
    with ui.panel_opciones():
        c1, c2, c3 = st.columns([1.4, 2, 1.4])
        ui.inicial("p_evo_indicador", "Tasa por 100 mil hab.")
        indicador = c1.radio("Indicador", list(ui.INDICADORES), key="p_evo_indicador",
                             captions=ui.DESCRIPCION_INDICADORES)
        periodo = ui.selector_periodo("p_evo_periodo", contenedor=c2)
        # La gráfica inicial depende de cuántos lugares hay elegidos; se recuerda por cada grupo de lugares.
        clave_grafica = f"p_evo_grafica_{ctx.clave}"
        ui.inicial(clave_grafica, "Líneas" if len(ctx.seleccion) <= 8 else "Mapa de calor")
        grafica = c3.radio("Gráfica", ["Líneas", "Mapa de calor"], key=clave_grafica,
                           captions=["Recomendada para pocos lugares.",
                                     "Recomendada para muchos lugares: una fila por lugar y el color indica el valor."])

        c4, c5 = st.columns([3, 1.4])
        anios = sorted({f.year for f in d.fechas})
        # Un select_slider de rango necesita `value`; lo elegido se guarda aparte para conservarlo entre páginas.
        desde, hasta = st.session_state.get("evo_anios", (anios[0], anios[-1]))
        rango = (desde if desde in anios else anios[0], hasta if hasta in anios else anios[-1])
        desde, hasta = c4.select_slider("Años", anios, value=rango)
        st.session_state["evo_anios"] = (desde, hasta)
        ui.explicar("Arrastre los extremos para limitar el periodo de la gráfica.", c4)
        ui.inicial("p_evo_referencia", True)
        con_referencia = c5.checkbox("Incluir la referencia", key="p_evo_referencia")
        ui.explicar(f"Agrega **{ctx.referencia.nombre}** a la gráfica, representada con una "
                    f"{ui.LINEA_REFERENCIA}.", c5)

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
    st.subheader(f"{titulo[0].upper()}{titulo[1:]}, {desde}–{hasta}")
    if grafica == "Líneas":
        ui.grafica_lineas(datos, titulo, d.cambio_metodologia, formato, referencia)
        ui.aviso_metodologia(d)
    else:
        ui.mapa_calor(datos, periodo, titulo, formato, referencia)
    ui.nota_periodo(d, periodo)
    ui.nota_lectura(
        f"- Cada línea (o fila del mapa de calor) es {ctx.g('uno de los', 'una de las')} {ctx.plural} "
        f"{ctx.g('elegidos', 'elegidas')} en la barra lateral"
        + (f"; la **{ui.LINEA_REFERENCIA}** es {ctx.referencia.nombre}.\n" if con_referencia else ".\n")
        + "- Una línea que sube indica más delitos; una que baja, menos.\n"
        "- Para agregar o quitar lugares, modifique la selección en la barra lateral (paso 2).")
    ui.tabla_periodos(datos, periodo, "evolucion", decimales=2 if es_tasa else 0)


def _tendencia(d: dp.Datos, ctx) -> None:
    opciones = [ctx.referencia.nombre, *ctx.seleccion]
    clave = f"p_evo_desc_{ctx.clave}"
    inicial_ = opciones[0]  # la referencia: panorama general del nivel elegido
    ui.inicial(clave, inicial_)
    if st.session_state[clave] not in opciones:  # se quitó de la selección
        st.session_state[clave] = inicial_
    with ui.panel_opciones():
        c1, c2 = st.columns([2, 1.4])
        nombre = c1.selectbox("Lugar", opciones, key=clave)
        ui.explicar(f"Inicialmente se muestra la referencia ({ctx.referencia.nombre}); también puede elegirse "
                    f"{ctx.g('alguno de los', 'alguna de las')} {ctx.plural} {ctx.g('elegidos', 'elegidas')} en la "
                    "barra lateral.", c1)
        ui.inicial("p_evo_desc_ind", "Tasa por 100 mil hab.")
        indicador = c2.radio("Indicador", list(ui.INDICADORES), key="p_evo_desc_ind",
                             captions=ui.DESCRIPCION_INDICADORES)
    conteos, poblacion = dp.series(d, [ctx.unidad(nombre)], ctx.ids)
    con_poblacion = poblacion[nombre].notna().any()
    if not con_poblacion:
        st.caption(f"{nombre} no cuenta con población de CONAPO; se muestra el número de delitos.")
    st.subheader(f"Tendencia y estacionalidad: {nombre}")
    ui.nota_lectura(
        "La serie mensual se separa en tres partes:\n"
        "- **Tendencia:** la dirección general, sin los altibajos de cada mes. Indica un aumento o un descenso "
        "sostenido de los delitos.\n"
        "- **Estacionalidad:** el patrón que se repite cada año (por ejemplo, meses con más robos).\n"
        "- **Residual:** la variación no explicada por los dos componentes anteriores; por ejemplo, picos o "
        "caídas fuera de lo común.")
    if ui.INDICADORES[indicador] == "tasa" and con_poblacion:
        serie = conteos[nombre] / poblacion[nombre] * 100_000
        ui.descomposicion(serie, "Delitos por 100 mil hab. (mensual)", d.cambio_metodologia, "tendencia_tasa", 2)
    else:
        ui.descomposicion(conteos[nombre], "Delitos por mes", d.cambio_metodologia, "tendencia_delitos")


def _aporte(d: dp.Datos, ctx) -> None:
    if len(ctx.seleccion) < 2:
        st.info(f"Seleccione al menos dos {ctx.plural} en la barra lateral o utilice el botón **Todos**.",
                icon=":material/arrow_back:")
        return
    conteos, _ = dp.series(d, ctx.seleccionadas, ctx.ids)
    st.subheader(f"Aporte de cada {ctx.singular} al total de delitos")
    ui.streamgraph(conteos, f"{ctx.delito}: aporte de cada {ctx.singular}", d.cambio_metodologia)
    ui.nota_lectura(
        f"- Cada franja de color es {ctx.g('un', 'una')} {ctx.singular}; mientras más ancha, más delitos aporta en "
        "ese momento.\n"
        "- La altura total es la suma de los lugares elegidos.\n"
        "- Se muestran los 10 lugares con más delitos; los demás se agrupan en *Resto*.")
    ultimos = conteos.iloc[-12:].sum().sort_values(ascending=False)
    participacion = (ultimos / ultimos.sum() * 100).round(1).rename("% de los delitos (últimos 12 meses)")
    st.subheader("Participación en los últimos 12 meses")
    ui.explicar("Porcentaje del total de los lugares elegidos que corresponde a cada uno.")
    st.dataframe(participacion, height=min(320, 36 * (len(participacion) + 1)))
