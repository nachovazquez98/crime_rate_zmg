"""Página Perfil de un lugar: las cifras principales de un estado, una zona metropolitana, un municipio o el país.

Reúne, para un solo lugar, lo que las demás secciones muestran por separado: su tasa frente a su metrópoli (en un
municipio), su estado y el país, su posición entre los lugares de su nivel, sus delitos más frecuentes, los que más
aumentaron, su evolución reciente y la comparación con los lugares de población similar.
"""
from typing import Optional

import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import enlace
from incidencia import procesamiento as dp

TODO_EL_PAIS = 0
MAXIMO_DELITOS = 10   # filas de «Delitos más frecuentes»
MAXIMO_AUMENTOS = 5   # filas de «Delitos con mayor aumento»
MINIMO_AUMENTO = 20   # delitos en alguno de los dos periodos para considerar un aumento
SIMILARES = 5         # lugares de población similar por encima y por debajo
MESES_EVOLUCION = 36
# Nivel -> (singular, plural, artículo del plural)
NIVELES = {"Estados": ("estado", "estados", "los"),
           "Zonas metropolitanas": ("zona metropolitana", "zonas metropolitanas", "las"),
           "Municipios": ("municipio", "municipios", "los"), "Nacional": ("país", "país", "el")}


def pagina(d: dp.Datos) -> None:
    ui.encabezado("Perfil de un lugar",
                  "Reúne en una sola página las cifras principales de un estado, una zona metropolitana o un "
                  "municipio: su tasa frente a su metrópoli, su estado y el país, su posición entre los lugares de su nivel, sus "
                  "delitos más frecuentes, los que más aumentaron y su evolución reciente.")
    with st.container(border=True):
        st.markdown("**1. Lugar**")
        clave = _selector(d)
    unidad = dp.unidad_por_clave(d, clave)
    nivel = dp.nivel_de_clave(clave)
    es_pais = clave == dp.NACIONAL
    singular, plural, _ = NIVELES[nivel]
    nacional = dp.unidad_nacional(d)
    ctx = dp.Contexto(nivel, plural, singular, nacional, (unidad,), (unidad.nombre,), clave="perfil")

    ventanas = dp.opciones_ventana(d)
    ui.inicial("p_perfil_ventana", dp.ULTIMOS_12)
    if st.session_state["p_perfil_ventana"] not in ventanas:
        st.session_state["p_perfil_ventana"] = dp.ULTIMOS_12
    with ui.panel_opciones():
        ctx = ui.filtro_delito(d, ctx)
        opcion = st.selectbox("Periodo", ventanas, key="p_perfil_ventana")
        ui.resumen_ajustes(f"Periodo: {dp.texto_ventana(d, opcion)}. Todos los apartados corresponden a "
                           f"**{ctx.delito}**; la evolución y los aumentos usan siempre los meses más recientes.")

    # Lugares con los que se compara, del más cercano al más amplio (el país va aparte, como referencia).
    metro = _metropoli_de(d, unidad) if nivel == "Municipios" else None
    estados = [] if es_pais or nivel == "Estados" else _estados_de(d, unidad)
    contexto = ([metro] if metro is not None and len(metro.cves) > 1 else []) + estados
    frases = _frases_contexto(metro if contexto and contexto[0] is metro else None, estados)
    tabla = dp.tabla_comparativa(d, [unidad, *contexto, nacional], ctx.ids, opcion)
    if pd.isna(tabla.loc[unidad.nombre, "delitos"]):
        st.info(f"No hay cifras de **{ctx.delito}** en el periodo elegido. Elija «{dp.ULTIMOS_12}» en Periodo.")
        return
    st.header(unidad.nombre)
    if not es_pais:
        st.caption(_descripcion(unidad, nivel, metro))
    pares = () if es_pais else _pares(d, unidad, nivel)
    _metricas(d, ctx, unidad, nivel, pares, tabla, opcion)
    if not es_pais:
        _frente_a_contexto(unidad, contexto, frases, nacional, tabla)
    _delitos_frecuentes(d, ctx, unidad, contexto, frases, nacional, opcion, "el país" if es_pais else unidad.nombre)
    _aumentos(d, ctx, unidad)
    _evolucion(d, ctx, unidad, contexto, frases, nacional)
    if not es_pais:
        _posicion_anual(d, ctx, unidad, nivel, pares)
        _similares(d, ctx, unidad, nivel, pares, nacional, opcion)
    enlace.mostrar_enlace()


# ----------------------------------------------------------------------------- elección del lugar

def _selector(d: dp.Datos) -> str:
    """Estado (o todo el país) y, dentro del estado, el estado completo, una metrópoli o un municipio."""
    estados = dp.estados(d)
    guardado = st.session_state.get(enlace.LUGAR_PERFIL)
    if dp.unidad_por_clave(d, guardado or "") is None:
        guardado = dp.NACIONAL
    ui.inicial("p_perfil_estado", dp.estado_de_clave(d, guardado) or TODO_EL_PAIS)
    opciones = [TODO_EL_PAIS, *estados.index]
    if st.session_state["p_perfil_estado"] not in opciones:
        st.session_state["p_perfil_estado"] = TODO_EL_PAIS
    c1, c2 = st.columns([1.5, 3.5])
    cve = c1.selectbox("Estado", opciones, key="p_perfil_estado",
                       format_func=lambda c: "Todo el país" if c == TODO_EL_PAIS else estados[c])
    if cve == TODO_EL_PAIS:
        st.session_state[enlace.LUGAR_PERFIL] = dp.NACIONAL
        c2.selectbox("Lugar", ["Nacional"], disabled=True, key="perfil_lugar_pais")
        st.caption("Elija un estado para consultar el perfil del estado, de una de sus zonas metropolitanas o de "
                   "uno de sus municipios.")
        return dp.NACIONAL
    lugares = dp.lugares_del_estado(d, cve)
    if st.session_state.get(enlace.LUGAR_PERFIL) not in lugares:
        st.session_state[enlace.LUGAR_PERFIL] = next(iter(lugares))
    return c2.selectbox("Lugar", list(lugares), key=enlace.LUGAR_PERFIL, format_func=lugares.get,
                        help="El estado completo, sus zonas metropolitanas y sus municipios. Puede escribir parte del "
                             "nombre para buscarlo.")


def _estados_de(d: dp.Datos, unidad: dp.Unidad) -> list:
    """Estado o estados (en una metrópoli de varios estados) donde está el lugar."""
    return [dp.unidad_por_clave(d, f"e:{cve}") for cve in dict.fromkeys(int(c) // 1000 for c in unidad.cves)]


def _metropoli_de(d: dp.Datos, unidad: dp.Unidad) -> Optional[dp.Unidad]:
    """Metrópoli a la que pertenece un municipio (con el nombre de ``unidad_por_clave``), o None."""
    nombre = dp.metropoli_de(d).get(unidad.cves[0])
    return None if nombre is None else dp.unidad_por_clave(d, f"z:{nombre}")


def _frases_contexto(metro: Optional[dp.Unidad], estados: list) -> list:
    """«su zona metropolitana», «su estado» o «sus estados», en el orden de la comparación."""
    frases = [f"su {metro.tipo.lower()}"] if metro is not None else []
    if estados:
        frases.append("su estado" if len(estados) == 1 else "sus estados")
    return frases


def _enumerar(partes: list) -> str:
    """«a», «a y b», «a, b y c»."""
    return partes[0] if len(partes) == 1 else f"{', '.join(partes[:-1])} y {partes[-1]}"


def _descripcion(unidad: dp.Unidad, nivel: str, metro: Optional[dp.Unidad]) -> str:
    if nivel == "Municipios":
        if metro is not None:
            return f"Municipio del estado de {unidad.entidad}, en la {metro.nombre[0].lower()}{metro.nombre[1:]}."
        return f"Municipio del estado de {unidad.entidad}; no forma parte de una metrópoli."
    if nivel == "Zonas metropolitanas":
        municipios = f"{len(unidad.cves)} municipio{'s' if len(unidad.cves) > 1 else ''}"
        return f"{unidad.tipo} de {municipios} en {unidad.entidad}."
    return f"Estado con {len(unidad.cves)} municipios."


def _pares(d: dp.Datos, unidad: dp.Unidad, nivel: str) -> tuple:
    """Lugares del mismo nivel, con los nombres de ``unidad_por_clave``: los 32 estados, las metrópolis del país
    o los municipios de su estado."""
    if nivel == "Estados":
        return tuple(dp.unidad_por_clave(d, f"e:{c}") for c in dp.estados(d).index)
    if nivel == "Zonas metropolitanas":
        return tuple(dp.Unidad(dp.nombre_metropoli(u), u.cves, u.entidad, u.tipo, f"z:{u.nombre}")
                     for u in dp.unidades_metropolis(d))
    cve_ent = unidad.cves[0] // 1000
    return tuple(dp.unidad_por_clave(d, f"m:{c}") for c in d.municipios.index[d.municipios["cve_ent"] == cve_ent])


def _grupo(unidad: dp.Unidad, nivel: str) -> str:
    """«los municipios de Jalisco», «los estados», «las zonas metropolitanas del país»."""
    _, plural, articulo = NIVELES[nivel]
    if nivel == "Municipios":
        return f"{articulo} {plural} de {unidad.entidad}"
    return f"{articulo} {plural}" + (" del país" if nivel == "Zonas metropolitanas" else "")


# ----------------------------------------------------------------------------- cifras principales

def _posicion(d: dp.Datos, unidad: dp.Unidad, nivel: str, pares: tuple, ids, opcion: str) -> Optional[tuple]:
    """(posición, total) por tasa entre los lugares de su nivel y, en un municipio, también entre los del país."""
    tasas = dp.tabla_comparativa(d, pares, ids, opcion)["tasa"].dropna()
    if unidad.nombre not in tasas.index:
        return None
    posicion = (int(tasas.rank(ascending=False, method="min")[unidad.nombre]), len(tasas))
    if nivel != "Municipios":
        return posicion, None
    nacional = dp.tasas_municipales(d, ids, opcion)["tasa"].dropna()
    cve = unidad.cves[0]
    if cve not in nacional.index:
        return posicion, None
    return posicion, (int(nacional.rank(ascending=False, method="min")[cve]), len(nacional))


def _metricas(d: dp.Datos, ctx, unidad: dp.Unidad, nivel: str, pares: tuple, tabla: pd.DataFrame,
              opcion: str) -> None:
    fila = tabla.loc[unidad.nombre]
    referencia = tabla.loc[ctx.referencia.nombre]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tasa por 100 mil hab.", "—" if pd.isna(fila["tasa"]) else f"{fila['tasa']:,.1f}", border=True,
              help=ui.AYUDA_TASA)
    cambio = None if pd.isna(fila["cambio_pct"]) else f"{fila['cambio_pct']:+.1f} % frente al año previo"
    c2.metric("Delitos registrados", f"{fila['delitos']:,.0f}", cambio, delta_color="inverse", border=True,
              help="El cambio compara con los mismos meses del año previo; aparece en rojo si los delitos "
                   "aumentaron y en verde si disminuyeron.")
    posiciones = _posicion(d, unidad, nivel, pares, ctx.ids, opcion) if pares else None
    grupo = _grupo(unidad, nivel)
    if posiciones is not None:
        (lugar, total), _ = posiciones
        c3.metric("Posición por tasa", f"{lugar:,} de {total:,}", border=True,
                  help=f"Entre {grupo}; 1 es la tasa más alta.")
    else:
        c3.metric("Datos hasta", dp.mes_texto(d.fechas[-1]).capitalize(), border=True,
                  help="El SESNSP publica mensualmente las cifras del mes anterior.")
    c4.metric("Población", "—" if pd.isna(fila["poblacion"]) else ui.numero_corto(fila["poblacion"]), border=True,
              help="Población promedio del periodo, según las proyecciones de CONAPO.")

    frases = []
    if pares and pd.notna(fila["tasa"]) and pd.notna(referencia["tasa"]) and referencia["tasa"]:
        razon = fila["tasa"] / referencia["tasa"]
        if abs(razon - 1) < 0.05:
            frases.append(f"La tasa es similar a la nacional ({referencia['tasa']:,.1f}).")
        else:
            frases.append(f"La tasa es **{abs(razon - 1) * 100:.0f} % {'mayor' if razon > 1 else 'menor'}** que la "
                          f"nacional ({referencia['tasa']:,.1f}).")
    if posiciones is not None:
        (lugar, total), pais = posiciones
        frases.append(f"Ocupa la posición **{lugar:,}** entre {grupo} ({total:,} con cifras; 1 es la tasa más "
                      "alta).")
        if pais is not None:
            frases.append(f"Entre todos los municipios del país, la posición {pais[0]:,} de {pais[1]:,}.")
    if frases:
        st.markdown(" ".join(frases))


def _frente_a_contexto(unidad: dp.Unidad, contexto: list, frases: list, nacional: dp.Unidad,
                      tabla: pd.DataFrame) -> None:
    st.subheader(f"Frente a {_enumerar([*frases, 'el país'])}" if frases else "Frente al país")
    ui.barras_ranking(tabla.drop(nacional.nombre), "tasa", "Tasa por 100 mil hab.", (unidad.nombre,),
                      (nacional.nombre, tabla.loc[nacional.nombre, "tasa"]), ",.1f", leyenda=False)
    comparados = _enumerar([u.nombre for u in contexto]) if contexto else ""
    ui.nota_lectura(f"En azul intenso, {unidad.nombre}" + (f"; en azul claro, {comparados}" if contexto else "")
                    + f"; la {ui.BARRA_REFERENCIA} es el país.")


# ----------------------------------------------------------------------------- delitos

def _delitos_frecuentes(d: dp.Datos, ctx, unidad: dp.Unidad, contexto: list, frases: list, nacional: dp.Unidad,
                        opcion: str, nombre: str) -> None:
    nivel = dp.nivel_desglose(d, ctx.ids, ctx.nivel_delito)
    if nivel is None:
        return
    lugares = list(dict.fromkeys([unidad, *contexto, nacional]))
    partes = []
    for u in lugares:
        composicion = dp.tabla_composicion(d, u, nivel, ctx.ids, opcion)
        composicion = composicion.reindex(columns=["delitos", "porcentaje", "tasa", "cambio_pct"]).astype(float)
        partes.append(composicion.reset_index().assign(lugar=u.nombre))
    tabla = pd.concat(partes, ignore_index=True)
    propios = tabla[(tabla["lugar"] == unidad.nombre) & (tabla["delitos"] > 0)].head(MAXIMO_DELITOS)
    if propios.empty:
        return
    filas = propios["delito"].tolist()
    st.subheader("Delitos más frecuentes")
    ui.mapa_calor_categorias(tabla, "tasa", "Tasa por 100 mil hab.", ",.1f", filas, [u.nombre for u in lugares])
    comparacion = "" if len(lugares) == 1 else (
        f" Las columnas permiten ver qué delitos están por encima de {_enumerar([*frases, 'el país'])}." if frases
        else " Las columnas permiten ver qué delitos están por encima del país.")
    ui.nota_lectura(f"Los {len(filas)} delitos con más registros en {nombre}, de más a menos frecuente, con su "
                    "tasa por 100 mil habitantes; los tonos más intensos corresponden a valores más altos."
                    + comparacion)
    vista = propios[["delito", "delitos", "porcentaje", "tasa", "cambio_pct"]]
    st.dataframe(vista, hide_index=True, column_config={
        "delito": st.column_config.TextColumn("Delito", width="medium"),
        "delitos": ui.columna_entera("Delitos"),
        "porcentaje": st.column_config.NumberColumn("% del total", format="%.1f"),
        "tasa": st.column_config.NumberColumn("Tasa por 100 mil hab.", format="%.1f"),
        "cambio_pct": st.column_config.NumberColumn("Cambio % anual", format="%+.1f"),
    })


def _aumentos(d: dp.Datos, ctx, unidad: dp.Unidad) -> None:
    nivel = dp.nivel_desglose(d, ctx.ids, ctx.nivel_delito, sin_filtro="subtipo") or ctx.nivel_delito
    tabla, _, _ = dp.tabla_tendencia(d, [unidad], nivel, 12, MINIMO_AUMENTO, ctx.ids)
    fin = d.fechas[-1]
    inicio = fin - pd.DateOffset(months=11)
    st.subheader("Delitos con mayor aumento")
    st.caption(f"Últimos 12 meses ({dp.mes_texto(inicio)} a {dp.mes_texto(fin)}) frente a los 12 meses previos; "
               f"solo los delitos con al menos {MINIMO_AUMENTO} registros en alguno de los dos periodos.")
    aumentos = tabla[tabla["cambio_pct"] > 0].head(MAXIMO_AUMENTOS)
    if aumentos.empty:
        st.markdown("Ningún delito aumentó con esos criterios.")
        return
    st.dataframe(aumentos[["delito", "previo", "actual", "cambio_pct"]], hide_index=True, column_config={
        "delito": st.column_config.TextColumn("Delito", width="medium"),
        "previo": ui.columna_entera("12 meses previos"),
        "actual": ui.columna_entera("Últimos 12 meses"),
        "cambio_pct": st.column_config.NumberColumn("Cambio %", format="%+.0f"),
    })
    if dp.ventana_cruza_cambio(d, 12):
        st.caption(f"Los periodos incluyen el cambio de metodología del SESNSP ({dp.mes_texto(d.cambio_metodologia)}); "
                   "las categorías que existen en una sola de las dos metodologías no se comparan.")


def _evolucion(d: dp.Datos, ctx, unidad: dp.Unidad, contexto: list, frases: list, nacional: dp.Unidad) -> None:
    lugares = list(dict.fromkeys([unidad, *contexto, nacional]))
    conteos, poblacion = dp.series(d, lugares, ctx.ids)
    tasa = (conteos / poblacion * 100_000).iloc[-MESES_EVOLUCION:]
    st.subheader("Evolución en los últimos tres años")
    ui.grafica_lineas(tasa, "Delitos por 100 mil hab. (mensual)", d.cambio_metodologia, ",.1f",
                      referencia=nacional.nombre, altura=320)
    if len(lugares) > 1:
        de_contexto = f" y de {_enumerar(frases)}" if frases else ""
        ui.nota_lectura(f"Tasa mensual de {unidad.nombre}{de_contexto}; la {ui.LINEA_REFERENCIA} es el país.")


# ----------------------------------------------------------------------------- comparación con otros lugares

def _posicion_anual(d: dp.Datos, ctx, unidad: dp.Unidad, nivel: str, pares: tuple) -> None:
    posiciones, tasas = dp.posiciones_anuales(d, pares, ctx.ids)
    if unidad.nombre not in posiciones or posiciones[unidad.nombre].isna().all():
        return
    total = posiciones.notna().sum(axis=1)
    grupo = _grupo(unidad, nivel)
    st.subheader("Posición año por año")
    ui.grafica_posiciones(posiciones[[unidad.nombre]], tasas[[unidad.nombre]], total, NIVELES[nivel][1])
    ui.nota_lectura(f"Posición por tasa entre {grupo}; 1 es la tasa más alta. El último año incluye solo los meses "
                    "publicados.")


def _similares(d: dp.Datos, ctx, unidad: dp.Unidad, nivel: str, pares: tuple, nacional: dp.Unidad,
               opcion: str) -> None:
    """Los lugares del mismo nivel con la población más parecida (los municipios, de todo el país)."""
    if nivel == "Municipios":
        poblacion = d.poblacion.iloc[-1].dropna()
        propio = unidad.cves[0]

        def unidad_de(cve):
            return dp.unidad_por_clave(d, f"m:{cve}")
    else:
        poblacion = dp.poblacion_reciente(d, pares).dropna()
        propio = unidad.nombre
        unidad_de = {u.nombre: u for u in pares}.get
    if propio not in poblacion.index:
        return
    orden = poblacion.sort_values()
    i = orden.index.get_loc(propio)
    # Cerca de los extremos, la ventana se desplaza para mostrar siempre 2 × SIMILARES + 1 lugares.
    desde = min(max(0, i - SIMILARES), max(0, len(orden) - 2 * SIMILARES - 1))
    hasta = min(len(orden), desde + 2 * SIMILARES + 1)
    unidades = [unidad_de(c) for c in orden.index[desde:hasta]]
    tabla = dp.tabla_comparativa(d, [*unidades, nacional], ctx.ids, opcion)
    _, plural, articulo = NIVELES[nivel]
    st.subheader(f"{plural.capitalize()} con población similar")
    st.caption(f"{articulo.capitalize()} {len(unidades)} {plural} del país con la población más parecida: de "
               f"{orden.iloc[desde]:,.0f} a {orden.iloc[hasta - 1]:,.0f} habitantes.")
    ui.barras_ranking(tabla.drop(nacional.nombre), "tasa", "Tasa por 100 mil hab.", (unidad.nombre,),
                      (nacional.nombre, tabla.loc[nacional.nombre, "tasa"]), ",.1f", leyenda=False)
    ui.nota_lectura(f"En azul intenso, {unidad.nombre}; la {ui.BARRA_REFERENCIA} es el país. Comparar lugares de "
                    "tamaño parecido evita que la diferencia de población explique por sí sola las diferencias de "
                    "la tasa.")
    vista = tabla.drop(nacional.nombre).sort_values("tasa", ascending=False).reset_index()
    vista = vista[["nombre", "entidad", "poblacion", "delitos", "tasa"]]
    st.dataframe(vista, hide_index=True, height=35 * (len(vista) + 1) + 3, column_config={
        "nombre": st.column_config.TextColumn("Nombre", width="medium"),
        "entidad": st.column_config.TextColumn("Estado"),
        "poblacion": ui.columna_entera("Población"),
        "delitos": ui.columna_entera("Delitos"),
        "tasa": st.column_config.NumberColumn("Tasa por 100 mil hab.", format="%.1f"),
    })
    ui.boton_csv(vista, "lugares_de_poblacion_similar", indice=False)
