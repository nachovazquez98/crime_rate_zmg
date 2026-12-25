"""Página Evolución en el tiempo: series de los lugares, comparación de delitos, posición en la clasificación,
tendencia y estacionalidad, y aporte al total."""
import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import enlace
from incidencia import lugares
from incidencia import procesamiento as dp

VISTAS = ["Comparar en el tiempo", "Comparar delitos", "Posición en la clasificación", "Tendencia y estacionalidad",
          "Aporte al total"]
DESCRIPCION_VISTAS = {
    "Comparar en el tiempo": "**Comparar en el tiempo:** una línea por lugar, para comparar sus trayectorias.",
    "Comparar delitos": "**Comparar delitos:** varios delitos en un mismo lugar y, en un mapa de calor, cada delito "
                        "en cada uno de los lugares elegidos.",
    "Posición en la clasificación": "**Posición en la clasificación:** el lugar que ocupa cada lugar elegido, año "
                                    "por año, al ordenar por tasa a todos los de su nivel.",
    "Tendencia y estacionalidad": "**Tendencia y estacionalidad:** separa la dirección general de los delitos de "
                                  "los altibajos que se repiten cada año.",
    "Aporte al total": "**Aporte al total:** cuánto contribuye cada lugar al total de delitos a lo largo del "
                       "tiempo.",
}
INDICE = "Índice (primer periodo = 100)"
DESCRIPCION_INDICE = ("**Índice:** la tasa de cada lugar como porcentaje de la de su primer periodo (100); permite "
                      "comparar la evolución de lugares de distinto tamaño. Por ejemplo, 120 indica una tasa 20 % "
                      "mayor que al inicio.")
MAXIMO_DELITOS = 10
MAXIMO_LUGARES = 20  # columnas del mapa de calor de delitos por lugar


def pagina(d: dp.Datos) -> None:
    ui.encabezado("Evolución en el tiempo", "Muestra cómo han cambiado los delitos desde 2015 en los lugares elegidos.")
    ctx = lugares.recuadro_lugares(d, lugares.GRAFICAR)
    if ctx is None:
        return
    with ui.panel_opciones():
        ctx = ui.filtro_delito(d, ctx)
        ui.inicial("p_evo_vista", VISTAS[0])
        if st.session_state["p_evo_vista"] not in VISTAS:
            st.session_state["p_evo_vista"] = VISTAS[0]
        vista = st.radio("Tipo de análisis", VISTAS, key="p_evo_vista", horizontal=True)
        # Cada tipo de análisis muestra solo sus propios controles.
        ajustes = {VISTAS[0]: lambda: _ajustes_comparar(d, ctx), VISTAS[1]: lambda: _ajustes_delitos(d, ctx),
                   VISTAS[3]: lambda: _ajustes_tendencia(ctx)}.get(vista, dict)()
        ui.resumen_ajustes(DESCRIPCION_VISTAS[vista], ajustes.pop("explicacion", ""))
    if vista == VISTAS[0]:
        _comparar(d, ctx, **ajustes)
    elif vista == VISTAS[1]:
        _comparar_delitos(d, ctx, **ajustes)
    elif vista == VISTAS[2]:
        _posicion(d, ctx)
    elif vista == VISTAS[3]:
        _tendencia(d, ctx, **ajustes)
    else:
        _aporte(d, ctx)
    enlace.mostrar_enlace()


# ----------------------------------------------------------------------------- comparar en el tiempo

def _ajustes_comparar(d: dp.Datos, ctx) -> dict:
    c1, c2, c3 = st.columns([2.9, 2.2, 1.4])
    indicadores = [*ui.INDICADORES, INDICE]
    ui.inicial("p_evo_indicador", "Tasa por 100 mil hab.")
    if st.session_state["p_evo_indicador"] not in indicadores:
        st.session_state["p_evo_indicador"] = indicadores[0]
    indicador = c1.radio("Indicador", indicadores, key="p_evo_indicador", horizontal=True)
    periodo = ui.selector_periodo("p_evo_periodo", contenedor=c2)
    # La gráfica inicial depende de cuántos lugares hay elegidos; se recuerda por cada grupo de lugares.
    clave_grafica = f"p_evo_grafica_{ctx.clave}"
    ui.inicial(clave_grafica, "Líneas" if len(ctx.seleccion) <= 8 else "Mapa de calor")
    grafica = c3.radio("Gráfica", ["Líneas", "Mapa de calor"], key=clave_grafica, horizontal=True)

    c4, c5 = st.columns([4.2, 1.4])
    anios = sorted({f.year for f in d.fechas})
    # Un select_slider de rango necesita `value`; lo elegido se guarda aparte para conservarlo entre páginas.
    desde, hasta = st.session_state.get("evo_anios", (anios[0], anios[-1]))
    rango = (desde if desde in anios else anios[0], hasta if hasta in anios else anios[-1])
    desde, hasta = c4.select_slider("Años", anios, value=rango)
    st.session_state["evo_anios"] = (desde, hasta)
    ui.inicial("p_evo_referencia", True)
    con_referencia = c5.checkbox("Incluir la referencia", key="p_evo_referencia")
    pista = ("Con muchos lugares, el mapa de calor (una fila por lugar) facilita la lectura."
             if grafica == "Líneas" and len(ctx.seleccion) > 8 else "")
    descripcion = DESCRIPCION_INDICE if indicador == INDICE else ui.DESCRIPCION_INDICADORES[indicador]
    return {"indicador": indicador, "periodo": periodo, "grafica": grafica, "desde": desde, "hasta": hasta,
            "con_referencia": con_referencia, "explicacion": f"{descripcion} {pista}".strip()}


def _indice(datos: pd.DataFrame) -> pd.DataFrame:
    """Cada serie como porcentaje de su primer valor con cifra (= 100)."""
    primeros = datos.apply(lambda s: s.dropna().iloc[0] if s.notna().any() else float("nan"))
    return datos / primeros.where(primeros > 0) * 100


def _comparar(d: dp.Datos, ctx, indicador: str, periodo: str, grafica: str, desde: int, hasta: int,
              con_referencia: bool) -> None:
    if not ctx.seleccion:
        ui.pedir_seleccion(ctx)
        return
    unidades = list(ctx.seleccionadas) + ([ctx.referencia] if con_referencia else [])
    conteos, poblacion = dp.series(d, unidades, ctx.ids)
    rango = slice(f"{desde}-01-01", f"{hasta}-12-31")
    conteos, poblacion = conteos.loc[rango], poblacion.loc[rango]
    c, tasa = dp.por_periodo(conteos, poblacion, periodo)
    es_indice = indicador == INDICE
    es_tasa = es_indice or ui.INDICADORES[indicador] == "tasa"
    datos = tasa if es_tasa else c
    if es_indice:
        datos = _indice(datos)
        titulo, formato = f"Índice de la tasa, primer periodo = 100 ({periodo.lower()})", ",.1f"
    else:
        titulo = f"{'Delitos por 100 mil hab.' if es_tasa else 'Delitos'} ({periodo.lower()})"
        formato = ",.1f" if es_tasa else ",.0f"
    referencia = ctx.referencia.nombre if con_referencia else None
    st.subheader(f"{titulo[0].upper()}{titulo[1:]}, {desde}–{hasta}")
    if grafica == "Líneas":
        ui.grafica_lineas(datos, titulo, d.cambio_metodologia, formato, referencia)
    else:
        ui.mapa_calor(datos, periodo, titulo, formato, referencia)
    ui.nota_lectura(
        ("Cada línea es" if grafica == "Líneas" else "Cada fila es")
        + f" {ctx.g('uno de los', 'una de las')} {ctx.plural} {ctx.g('elegidos', 'elegidas')}"
        + (f"; la {ui.LINEA_REFERENCIA} es {ctx.referencia.nombre}. " if con_referencia and grafica == "Líneas"
           else ". ")
        + ("Por encima de 100, la tasa es mayor que en el primer periodo; por debajo, menor." if es_indice else
           "Una línea que sube indica más delitos; una que baja, menos." if grafica == "Líneas" else
           "Un color más intenso indica más delitos."))
    if grafica == "Líneas":
        ui.aviso_metodologia(d)
    ui.nota_periodo(d, periodo)
    ui.tabla_periodos(datos, periodo, "evolucion", decimales=2 if es_tasa else 0)


# ----------------------------------------------------------------------------- comparar delitos

def _lista_delitos(d: dp.Datos) -> list:
    """Delitos de la comparación (texto «tipo|subtipo|modalidad»); al inicio, los tres tipos más frecuentes."""
    ui.inicial(enlace.LISTA_DELITOS, [enlace.texto_delito((t, None, None)) for t in dp.opciones_delito(d)[:3]])
    validos = [t for t in st.session_state[enlace.LISTA_DELITOS]
               if (c := enlace.categorias_de_texto(t)) is not None and dp.categorias_vigentes(d, *c)]
    st.session_state[enlace.LISTA_DELITOS] = list(dict.fromkeys(validos))
    return st.session_state[enlace.LISTA_DELITOS]


def _agregar_delito(categorias: tuple) -> None:
    lista = list(st.session_state.get(enlace.LISTA_DELITOS, []))
    texto = enlace.texto_delito(categorias)
    if texto not in lista and len(lista) < MAXIMO_DELITOS:
        st.session_state[enlace.LISTA_DELITOS] = [*lista, texto]


def _nombre_delito(d: dp.Datos, texto: str) -> str:
    return dp.delito_de_categorias(d, *enlace.categorias_de_texto(texto))[1]


def _ajustes_delitos(d: dp.Datos, ctx) -> dict:
    lista = _lista_delitos(d)
    c1, c2 = st.columns([1.1, 4.5], vertical_alignment="bottom")
    lleno = len(lista) >= MAXIMO_DELITOS
    c1.button("Agregar delito", key="evo_agregar_delito", type="primary", icon=":material/add:", width="stretch",
              on_click=_agregar_delito, args=(ctx.categorias,), disabled=lleno,
              help=f"Agrega «{ctx.delito}», el delito elegido arriba." if not lleno else
                   f"La comparación admite hasta {MAXIMO_DELITOS} delitos.")
    c2.multiselect("Delitos de la comparación", lista, key=enlace.LISTA_DELITOS,
                   format_func=lambda t: _nombre_delito(d, t),
                   placeholder="Elija un delito arriba y pulse Agregar delito")
    opciones = [ctx.referencia.nombre, *ctx.seleccion]
    clave = f"p_evo_del_lugar_{ctx.clave}"
    ui.inicial(clave, opciones[0])
    if st.session_state[clave] not in opciones:
        st.session_state[clave] = opciones[0]
    c3, c4, c5 = st.columns([1.8, 1.7, 2.1])
    lugar = c3.selectbox("Lugar de las líneas", opciones, key=clave)
    ui.inicial("p_evo_del_ind", "Tasa por 100 mil hab.")
    indicador = c4.radio("Indicador", list(ui.INDICADORES), key="p_evo_del_ind", horizontal=True)
    periodo = ui.selector_periodo("p_evo_del_periodo", contenedor=c5)
    return {"lista": list(st.session_state[enlace.LISTA_DELITOS]), "lugar": lugar, "indicador": indicador,
            "periodo": periodo,
            "explicacion": f"Para agregar un delito, elíjalo arriba y pulse **Agregar delito** (hasta {MAXIMO_DELITOS}). "
                           + ui.DESCRIPCION_INDICADORES[indicador]}


def _comparar_delitos(d: dp.Datos, ctx, lista: list, lugar: str, indicador: str, periodo: str) -> None:
    if not lista:
        st.info("Agregue al menos un delito: elíjalo en el recuadro **2. Ajustes** y pulse **Agregar delito**.",
                icon=":material/arrow_upward:")
        return
    unidad = ctx.unidad(lugar)
    es_tasa = ui.INDICADORES[indicador] == "tasa"
    columnas = {}
    for texto in lista:
        ids, nombre, _ = dp.delito_de_categorias(d, *enlace.categorias_de_texto(texto))
        conteos, poblacion = dp.series(d, [unidad], ids)
        c, tasa = dp.por_periodo(conteos, poblacion, periodo)
        columnas[nombre] = (tasa if es_tasa else c)[unidad.nombre]
    datos = pd.DataFrame(columnas)
    titulo = f"{'Delitos por 100 mil hab.' if es_tasa else 'Delitos'} ({periodo.lower()})"
    formato = ",.1f" if es_tasa else ",.0f"
    st.subheader(f"{titulo[0].upper()}{titulo[1:]}: {lugar}")
    ui.grafica_lineas(datos, titulo, d.cambio_metodologia, formato)
    ui.nota_lectura(f"Cada línea es uno de los delitos de la comparación en {lugar}. Una línea que sube indica más "
                    "delitos; una que baja, menos.")
    ui.aviso_metodologia(d)
    ui.nota_periodo(d, periodo)
    ui.tabla_periodos(datos, periodo, "comparar_delitos", decimales=2 if es_tasa else 0)
    _delitos_por_lugar(d, ctx, lista, "tasa" if es_tasa else "delitos", indicador)


def _delitos_por_lugar(d: dp.Datos, ctx, lista: list, columna: str, indicador: str) -> None:
    """Mapa de calor de los últimos 12 meses: cada delito (filas) en la referencia y cada lugar (columnas)."""
    unidades = [ctx.referencia, *ctx.seleccionadas][:MAXIMO_LUGARES]
    totales = dp.tabla_comparativa(d, unidades, None, dp.ULTIMOS_12)["delitos"]
    partes = []
    for texto in lista:
        ids, nombre, _ = dp.delito_de_categorias(d, *enlace.categorias_de_texto(texto))
        tabla = dp.tabla_comparativa(d, unidades, ids, dp.ULTIMOS_12)
        partes.append(pd.DataFrame({
            "lugar": tabla.index, "delito": nombre, "delitos": tabla["delitos"].to_numpy(dtype=float),
            "porcentaje": (tabla["delitos"] / totales.reindex(tabla.index) * 100).to_numpy(dtype=float),
            "tasa": tabla["tasa"].to_numpy(dtype=float),
            "delitos_anteriores": tabla["delitos_anteriores"].to_numpy(dtype=float),
            "cambio_pct": tabla["cambio_pct"].to_numpy(dtype=float)}))
    tabla = pd.concat(partes, ignore_index=True)
    st.subheader("Cada delito en cada lugar, últimos 12 meses")
    st.caption(f"Periodo: {dp.texto_ventana(d, dp.ULTIMOS_12)}.")
    filas = list(dict.fromkeys(tabla["delito"]))
    if len(unidades) > 1:
        formato = ",.1f" if columna == "tasa" else ",.0f"
        ui.mapa_calor_categorias(tabla, columna, indicador, formato, filas, [u.nombre for u in unidades])
        ui.nota_lectura("Cada celda indica el valor de un delito en un lugar; los tonos más intensos corresponden a "
                        f"valores más altos. La primera columna es la referencia ({ctx.referencia.nombre}).")
    else:
        ui.explicar(f"Para comparar cada delito entre varios lugares, elija {ctx.plural} en el recuadro "
                    "**1. Lugares**.")
    vista = tabla[["lugar", "delito", "delitos", "porcentaje", "tasa", "delitos_anteriores", "cambio_pct"]]
    st.dataframe(vista, hide_index=True, column_config={
        "lugar": st.column_config.TextColumn("Lugar", width="medium"),
        "delito": st.column_config.TextColumn("Delito", width="large"),
        "delitos": ui.columna_entera("Delitos"),
        "porcentaje": st.column_config.NumberColumn("% de los delitos del lugar", format="%.1f"),
        "tasa": st.column_config.NumberColumn("Tasa por 100 mil hab.", format="%.2f"),
        "delitos_anteriores": ui.columna_entera("Año anterior"),
        "cambio_pct": st.column_config.NumberColumn("Cambio %", format="%+.1f"),
    })
    ui.explicar("**Año anterior:** mismos meses del año previo. **Cambio %:** sin cifra (*None*) si no hubo "
                "registros el año anterior o si el delito existe en una sola de las dos metodologías del SESNSP.")
    ui.boton_csv(vista, "delitos_por_lugar", indice=False)


# ----------------------------------------------------------------------------- posición en la clasificación

def _posicion(d: dp.Datos, ctx) -> None:
    if ctx.nivel == dp.LISTA:
        st.info("La posición se calcula entre lugares del mismo nivel. Para consultarla, elija Estados, Zonas "
                "metropolitanas o Municipios en el recuadro **1. Lugares**.", icon=":material/arrow_upward:")
        return
    if not ctx.seleccion:
        ui.pedir_seleccion(ctx)
        return
    posiciones, tasas = dp.posiciones_anuales(d, ctx.unidades, ctx.ids)
    total = posiciones.notna().sum(axis=1)
    elegidos = list(ctx.seleccion)
    st.subheader(f"Posición por tasa entre {ctx.g('los', 'las')} {len(ctx.unidades)} {ctx.plural}")
    ui.grafica_posiciones(posiciones[elegidos], tasas[elegidos], total, ctx.plural)
    ui.nota_lectura(
        f"La posición 1 corresponde {ctx.g('al', 'a la')} {ctx.singular} con la tasa más alta. Una línea que sube "
        "indica que el lugar pasó a una posición más alta, es decir, con más delitos por habitante que el resto.")
    st.caption("El último año incluye solo los meses publicados. Se ordenan por la tasa por 100 mil habitantes; "
               "los lugares sin población de CONAPO no se ordenan.")
    tabla = posiciones[elegidos].T
    tabla.index.name = ctx.singular.capitalize()
    st.markdown("**Datos de la gráfica**")
    st.dataframe(tabla.round(0).astype("Int64"), height=min(320, 36 * (len(tabla) + 1)))
    ui.boton_csv(tabla, "posicion_en_la_clasificacion")


# ----------------------------------------------------------------------------- tendencia y estacionalidad

def _ajustes_tendencia(ctx) -> dict:
    opciones = [ctx.referencia.nombre, *ctx.seleccion]
    clave = f"p_evo_desc_{ctx.clave}"
    inicial_ = opciones[0]  # la referencia: panorama general del nivel elegido
    ui.inicial(clave, inicial_)
    if st.session_state[clave] not in opciones:  # se quitó de la selección
        st.session_state[clave] = inicial_
    c1, c2 = st.columns([2, 1.4])
    nombre = c1.selectbox("Lugar", opciones, key=clave)
    ui.inicial("p_evo_desc_ind", "Tasa por 100 mil hab.")
    indicador = c2.radio("Indicador", list(ui.INDICADORES), key="p_evo_desc_ind", horizontal=True)
    return {"nombre": nombre, "indicador": indicador,
            "explicacion": "La lista de lugares empieza con la referencia y sigue con los elegidos en el "
                           "recuadro **1. Lugares**."}


def _tendencia(d: dp.Datos, ctx, nombre: str, indicador: str) -> None:
    conteos, poblacion = dp.series(d, [ctx.unidad(nombre)], ctx.ids)
    con_poblacion = poblacion[nombre].notna().any()
    if not con_poblacion:
        st.caption(f"{nombre} no cuenta con población de CONAPO; se muestra el número de delitos.")
    st.subheader(f"Tendencia y estacionalidad: {nombre}")
    ui.nota_lectura(
        "**Tendencia:** dirección general, sin los altibajos de cada mes · **Estacionalidad:** patrón que se "
        "repite cada año (por ejemplo, meses con más robos) · **Residual:** variaciones fuera de lo común.")
    if ui.INDICADORES[indicador] == "tasa" and con_poblacion:
        serie = conteos[nombre] / poblacion[nombre] * 100_000
        titulo, archivo, decimales = "Delitos por 100 mil hab. (mensual)", "tendencia_tasa", 2
    else:
        serie, titulo, archivo, decimales = conteos[nombre], "Delitos por mes", "tendencia_delitos", 0
    formato = f",.{decimales}f"
    tabla = ui.descomposicion(serie, titulo, d.cambio_metodologia, decimales)

    st.markdown("**Calendario: cada mes de cada año**")
    ui.calendario(serie, titulo, ",.1f" if decimales else ",.0f")
    ui.nota_lectura("Cada celda es un mes de un año; los tonos más intensos indican más delitos. Permite ver en "
                    "qué meses se concentran los delitos y cómo cambian de un año a otro.")
    if tabla is not None:
        _meses_atipicos(d, tabla, formato)
        ui.tabla_periodos(tabla, "Mensual", archivo, decimales)


def _meses_atipicos(d: dp.Datos, tabla: pd.DataFrame, formato: str) -> None:
    st.markdown("**Meses fuera de lo habitual**")
    atipicos = ui.meses_atipicos(tabla)
    if atipicos.empty:
        st.caption("Ningún mes se aparta de lo esperado más de lo habitual.")
        return
    st.markdown("\n".join(
        f"- **{dp.mes_texto(f).capitalize()}:** {format(fila.valor, formato)} frente a "
        f"{format(fila.esperado, formato)} esperados ({fila.diferencia_pct:+.0f} %, "
        f"{'por encima' if fila.diferencia_pct > 0 else 'por debajo'} de lo esperado)."
        for f, fila in atipicos.iterrows()))
    texto = ("Lo esperado combina la tendencia y la estacionalidad; se listan los meses cuya diferencia supera dos "
             "desviaciones estándar del residual, de la mayor a la menor.")
    if d.cambio_metodologia is not None and (atipicos.index >= d.cambio_metodologia).any():
        texto += (f" Desde {dp.mes_texto(d.cambio_metodologia)}, algunas diferencias pueden deberse a la nueva "
                  "metodología del SESNSP.")
    st.caption(texto)


# ----------------------------------------------------------------------------- aporte al total

def _aporte(d: dp.Datos, ctx) -> None:
    if len(ctx.seleccion) < 2:
        ui.pedir_seleccion(ctx, minimo=2)
        return
    conteos, _ = dp.series(d, ctx.seleccionadas, ctx.ids)
    st.subheader(f"Aporte de cada {ctx.singular} al total de delitos")
    ui.streamgraph(conteos, f"{ctx.delito}: aporte de cada {ctx.singular}", d.cambio_metodologia)
    ui.nota_lectura(
        f"Cada franja corresponde a {ctx.g('un', 'una')} {ctx.singular}; su ancho es proporcional a los delitos "
        "que aporta. La altura total es la suma de los lugares elegidos; los que no se encuentran entre los 10 "
        "con más delitos se agrupan en *Otros lugares*.")
    ultimos = conteos.iloc[-12:].sum().sort_values(ascending=False)
    participacion = (ultimos / ultimos.sum() * 100).round(1).rename("% de los delitos (últimos 12 meses)")
    st.subheader("Participación en los últimos 12 meses")
    ui.explicar("Porcentaje del total de los lugares elegidos que corresponde a cada uno.")
    st.dataframe(participacion, height=min(320, 36 * (len(participacion) + 1)))
