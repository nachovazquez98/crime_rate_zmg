"""Página Mapa: el indicador elegido en cada estado, zona metropolitana o municipio."""
import numpy as np
import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import enlace
from incidencia import geografia as geo
from incidencia import lugares
from incidencia import procesamiento as dp

INDICADORES = {"Tasa por 100 mil hab.": ("tasa", ",.1f"), "Número de delitos": ("delitos", ",.0f"),
               "Cambio % anual": ("cambio_pct", "+,.1f")}
UNIDADES = {"tasa": " delitos por 100 mil hab.", "delitos": " delitos", "cambio_pct": " %"}
DESCRIPCION_INDICADORES = {
    "Tasa por 100 mil hab.": "**Tasa por 100 mil hab.:** delitos por cada 100 mil habitantes; permite comparar "
                             "lugares de distinto tamaño.",
    "Número de delitos": "**Número de delitos:** total registrado en el periodo; los lugares más poblados "
                         "suelen registrar más.",
    "Cambio % anual": "**Cambio % anual:** variación frente a los mismos meses del año anterior.",
}


def pagina(d: dp.Datos) -> None:
    ui.encabezado("Mapa", "Muestra en el mapa la tasa, el número de delitos o su cambio anual en cada estado, zona "
                          "metropolitana o municipio.")
    ctx = lugares.recuadro_lugares(d, lugares.MAPA)
    if ctx is None:
        return

    ventanas = dp.opciones_ventana(d)
    ui.inicial("p_mapa_ventana", dp.ULTIMOS_12)
    if st.session_state["p_mapa_ventana"] not in ventanas:
        st.session_state["p_mapa_ventana"] = dp.ULTIMOS_12
    ui.inicial("p_mapa_indicador", "Tasa por 100 mil hab.")
    with ui.panel_opciones():
        ctx = ui.filtro_delito(d, ctx)
        c1, c2 = st.columns([2.6, 1.2])
        indicador = c1.radio("Indicador", list(INDICADORES), key="p_mapa_indicador", horizontal=True)
        opcion = c2.selectbox("Periodo", ventanas, key="p_mapa_ventana")
        ui.resumen_ajustes(DESCRIPCION_INDICADORES[indicador])

    columna, formato = INDICADORES[indicador]
    if not ctx.unidades:  # lista de lugares vacía
        ui.pedir_seleccion(ctx)
        return
    tabla = dp.tabla_comparativa(d, ctx.unidades + (ctx.referencia,), ctx.ids, opcion)
    referencia = tabla.loc[ctx.referencia.nombre]
    tabla = tabla.drop(ctx.referencia.nombre)
    if tabla[columna].isna().all():
        st.info(f"No hay cifras de **{ctx.delito}** para este indicador en el periodo elegido.")
        return

    st.subheader(f"{indicador}: {ctx.delito}")
    texto_referencia = ("" if pd.isna(referencia[columna]) else
                        f" · {ctx.referencia.nombre}: {format(referencia[columna], formato)}{UNIDADES[columna]}")
    st.caption(f"Periodo: {dp.texto_ventana(d, opcion)}{texto_referencia}".rstrip(".") + ".")
    divergente = columna == "cambio_pct"
    if ctx.nivel == "Estados":
        tabla["cve_ent"] = [ctx.unidad(n).cves[0] // 1000 for n in tabla.index]
        grafica = geo.coropletas(geo.estados(), "cve_ent", tabla, columna, indicador, formato, divergente)
    elif ctx.nivel == "Municipios":
        tabla["cve_mun"] = [ctx.unidad(n).cves[0] for n in tabla.index]
        cve_ent = int(tabla["cve_mun"].iloc[0]) // 1000
        grafica = geo.coropletas(geo.municipios(cve_ent), "cve_mun", tabla, columna, indicador, formato,
                                 divergente)
    elif ctx.nivel == dp.LISTA:
        grafica = _mapa_lista(d, ctx, tabla, columna, indicador, formato, divergente)
    else:
        puntos = _ubicar_metropolis(d, ctx, tabla)
        estados_ = {c // 1000 for u in ctx.unidades for c in u.cves}
        filtrado = st.session_state.get("metro_estado", 0) != 0
        fondo = [e for e in geo.estados() if not filtrado or e["properties"]["cve_ent"] in estados_]
        grafica = geo.circulos(fondo, puntos, columna, indicador, formato, divergente)
    geo.mostrar(grafica)
    ui.nota_lectura(_lectura(ctx, columna))
    st.caption(f"Límites geográficos: {geo.FUENTE}.")
    _datos(ctx, tabla, columna)
    enlace.mostrar_enlace()


def _mapa_lista(d: dp.Datos, ctx, tabla: pd.DataFrame, columna: str, indicador: str, formato: str,
                divergente: bool):
    """Estados y municipios de la lista como áreas y sus metrópolis como círculos, sobre sus estados."""
    por_tipo = {"e": [], "m": [], "z": []}
    for unidad in ctx.unidades:
        por_tipo[unidad.clave[:1]].append(unidad)
    estados_geo = {e["properties"]["cve_ent"]: e for e in geo.estados()}
    areas = [geo.con_cifras(estados_geo[u.cves[0] // 1000], tabla.loc[u.nombre], columna)
             for u in por_tipo["e"] if u.cves[0] // 1000 in estados_geo]
    for u in por_tipo["m"]:
        entidad = next((e for e in geo.municipios(u.cves[0] // 1000) if e["properties"]["cve_mun"] == u.cves[0]), None)
        if entidad is not None:
            areas.append(geo.con_cifras(entidad, tabla.loc[u.nombre], columna))
    puntos = _ubicar_metropolis(d, ctx, tabla.loc[[u.nombre for u in por_tipo["z"]]]) if por_tipo["z"] else None
    # De fondo, los estados donde están los lugares de la lista: el mapa se ajusta a ellos.
    presentes = {c // 1000 for u in ctx.unidades for c in u.cves}
    fondo = [e for cve, e in estados_geo.items() if cve in presentes]
    return geo.lugares_mixtos(fondo, areas, puntos, columna, indicador, formato, divergente)


def _ubicar_metropolis(d: dp.Datos, ctx, tabla: pd.DataFrame) -> pd.DataFrame:
    """Cada metrópoli se ubica en el promedio de los puntos de sus municipios, ponderado por población."""
    puntos = geo.puntos_municipios()
    poblacion = d.poblacion.iloc[-1]
    filas = []
    for nombre in tabla.index:
        cves = list(ctx.unidad(nombre).cves)
        ubicados = puntos.reindex(cves).dropna(subset=["x", "y"])
        if ubicados.empty:
            continue
        pesos = poblacion.reindex(ubicados.index).fillna(0).to_numpy(dtype=float)
        pesos = pesos if pesos.sum() > 0 else np.ones(len(ubicados))
        filas.append((nombre, np.average(ubicados["x"], weights=pesos), np.average(ubicados["y"], weights=pesos)))
    ubicacion = pd.DataFrame(filas, columns=["nombre", "x", "y"]).set_index("nombre")
    return tabla.join(ubicacion, how="inner")


def _lectura(ctx, columna: str) -> str:
    if ctx.nivel == dp.LISTA:
        texto = ("Cada área es un estado o un municipio de la lista; cada círculo, una zona metropolitana, con un "
                 "tamaño que indica su población. ")
    elif ctx.nivel == "Zonas metropolitanas":
        texto = "Cada círculo es una metrópoli: su tamaño indica la población y su color, el valor. "
    else:
        texto = f"Cada área es {ctx.g('un', 'una')} {ctx.singular}. "
    if columna == "cambio_pct":
        texto += "Rojo indica aumento y azul, disminución. "
    else:
        texto += "Los tonos más intensos corresponden a valores más altos. "
    return texto + "Al colocar el cursor sobre el mapa se muestran las cifras; en gris, los lugares sin cifras."


def _datos(ctx, tabla: pd.DataFrame, columna: str) -> None:
    st.subheader("Datos del mapa")
    vista = (tabla.sort_values(columna, ascending=False, na_position="last").reset_index()
             [["nombre", "poblacion", "delitos", "tasa", "cambio_pct"]])
    st.dataframe(vista, hide_index=True, column_config={
        "nombre": st.column_config.TextColumn(ctx.singular.capitalize()),
        "poblacion": ui.columna_entera("Población"),
        "delitos": ui.columna_entera("Delitos"),
        "tasa": st.column_config.NumberColumn("Tasa por 100 mil hab.", format="%.1f", help=ui.AYUDA_TASA),
        "cambio_pct": st.column_config.NumberColumn("Cambio %", format="%+.1f",
                                                    help="Respecto a los mismos meses del año anterior"),
    })
    ui.boton_csv(vista, f"mapa_{ctx.plural.replace(' ', '_')}", indice=False)
