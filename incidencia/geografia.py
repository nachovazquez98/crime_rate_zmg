"""Límites de estados y municipios (INEGI, Marco Geoestadístico) y mapas de la sección Mapa.

Los archivos de ``catalogos/mapas/`` se generan con ``herramientas/generar_mapas.py``: geometría simplificada,
un punto interior por municipio (``x``, ``y``) y anillos orientados como los espera d3.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Optional

import altair as alt
import pandas as pd
import streamlit as st

from incidencia.componentes import es_movil

CARPETA = Path(__file__).parent / "catalogos" / "mapas"
FUENTE = "INEGI, Marco Geoestadístico (diciembre de 2025)"
URL_FUENTE = "https://www.inegi.org.mx/temas/mg/"
GRIS_SIN_DATO = "#d9d9d9"
ALTURA, ALTURA_MOVIL = 560, 360


@st.cache_resource(show_spinner=False)
def _entidades(nombre: str) -> tuple:
    with gzip.open(CARPETA / f"{nombre}.json.gz", "rt", encoding="utf-8") as f:
        return tuple(json.load(f)["features"])


def estados() -> tuple:
    return _entidades("estados")


def municipios(cve_ent: Optional[int] = None) -> list:
    return [e for e in _entidades("municipios") if cve_ent is None or e["properties"]["cve_ent"] == cve_ent]


@st.cache_resource(show_spinner=False)
def puntos_municipios() -> pd.DataFrame:
    """Punto interior de cada municipio (longitud ``x``, latitud ``y``), índice ``cve_mun``."""
    filas = [e["properties"] for e in _entidades("municipios")]
    return pd.DataFrame(filas).set_index("cve_mun")[["cve_ent", "x", "y"]]


def _altura() -> int:
    return ALTURA_MOVIL if es_movil() else ALTURA


def _escala(divergente: bool) -> alt.Scale:
    # Cambio %: rojo si aumentó y azul si disminuyó, con el blanco en cero.
    if divergente:
        return alt.Scale(scheme="redblue", reverse=True, domainMid=0)
    return alt.Scale(scheme="orangered")


def _leyenda(titulo: str) -> alt.Legend:
    return alt.Legend(orient="bottom", title=titulo, gradientLength=320, titleLimit=500)


def _tooltip(prefijo: str, titulo: str, formato: str) -> list:
    return [alt.Tooltip(f"{prefijo}nombre:N", title="Lugar"),
            alt.Tooltip(f"{prefijo}valor:Q", title=titulo, format=formato),
            alt.Tooltip(f"{prefijo}delitos:Q", title="Delitos", format=",.0f"),
            alt.Tooltip(f"{prefijo}poblacion:Q", title="Población", format=",.0f")]


def _propiedades(fila: pd.Series, columna: str) -> dict:
    def numero(v):
        return None if pd.isna(v) else float(v)
    return {"nombre": fila.name, "valor": numero(fila[columna]), "delitos": numero(fila["delitos"]),
            "poblacion": numero(fila["poblacion"])}


def coropletas(entidades, clave: str, tabla: pd.DataFrame, columna: str, titulo: str, formato: str,
               divergente: bool = False) -> alt.LayerChart:
    """Mapa de áreas coloreadas. ``tabla`` (índice: nombre) trae la columna ``clave`` con la clave del área."""
    por_clave = {int(fila[clave]): fila for _, fila in tabla.iterrows()}
    sin_dato = {"nombre": "Sin cifras", "valor": None, "delitos": None, "poblacion": None}
    valores = []
    for entidad in entidades:  # las áreas sin cifras se dibujan en gris
        fila = por_clave.get(entidad["properties"][clave])
        propiedades = _propiedades(fila, columna) if fila is not None else sin_dato
        valores.append({**entidad, "properties": {**entidad["properties"], **propiedades}})
    color = alt.Color("properties.valor:Q", scale=_escala(divergente), legend=_leyenda(titulo))
    areas = (alt.Chart(alt.Data(values=valores)).mark_geoshape(stroke="white", strokeWidth=0.6)
             .encode(color=alt.condition("isValid(datum.properties.valor)", color, alt.value(GRIS_SIN_DATO)),
                     tooltip=_tooltip("properties.", titulo, formato)))
    return alt.layer(areas).project("mercator").properties(height=_altura())


def mostrar(mapa: alt.LayerChart) -> None:
    """Dibuja el mapa con la geometría dentro de sus capas.

    Streamlit 1.50 convierte a Arrow los datos del nivel superior de la especificación, lo que descompone la
    geometría GeoJSON; los datos de cada capa los envía sin cambios. Altair sube al nivel superior los datos
    comunes a todas las capas, por lo que aquí se regresan a ellas.
    """
    if mapa.data is alt.Undefined:  # cada capa tiene sus propios datos
        st.altair_chart(mapa)
        return
    spec = mapa.to_dict()
    datos = spec.pop("data")
    for capa in spec["layer"]:
        capa.setdefault("data", datos)
    st.vega_lite_chart(spec=spec)


def _fondo(entidades) -> alt.Chart:
    return alt.Chart(alt.Data(values=list(entidades))).mark_geoshape(fill="#f0f0f0", stroke="#b5b5b5",
                                                                     strokeWidth=0.6)


def _marcas_circulos(puntos: pd.DataFrame, columna: str, titulo: str, formato: str, divergente: bool) -> alt.Chart:
    datos = (puntos.assign(valor=puntos[columna], millones=puntos["poblacion"] / 1e6).reset_index()
             [["nombre", "x", "y", "valor", "delitos", "poblacion", "millones"]])
    color = alt.Color("valor:Q", scale=_escala(divergente), legend=_leyenda(titulo))
    # Streamlit 1.50 reserva para cada elemento de la leyenda el ancho de un símbolo pequeño: con círculos
    # moderados y más separación entre columnas, las etiquetas no se enciman.
    tamano = alt.Size("millones:Q", title="Población (millones)", scale=alt.Scale(range=[30, 1000]),
                      legend=alt.Legend(orient="bottom", values=[0.5, 2, 5, 10, 20], format="~g", columnPadding=36))
    # Como tabla de pandas: Altair convierte las cifras faltantes en nulos válidos.
    return (alt.Chart(datos).mark_circle(opacity=0.85, stroke="white", strokeWidth=0.8)
            .encode(longitude="x:Q", latitude="y:Q", size=tamano,
                    color=alt.condition("isValid(datum.valor)", color, alt.value(GRIS_SIN_DATO)),
                    tooltip=_tooltip("", titulo, formato)))


def circulos(fondo, puntos: pd.DataFrame, columna: str, titulo: str, formato: str,
             divergente: bool = False) -> alt.LayerChart:
    """Círculos sobre los estados: el color indica el valor y el tamaño, la población."""
    marcas = _marcas_circulos(puntos, columna, titulo, formato, divergente)
    return alt.layer(_fondo(fondo), marcas).project("mercator").properties(height=_altura())


def lugares_mixtos(fondo, areas: list, puntos: Optional[pd.DataFrame], columna: str, titulo: str, formato: str,
                   divergente: bool = False) -> alt.LayerChart:
    """Lista de lugares: estados y municipios como áreas coloreadas y metrópolis como círculos, sobre ``fondo``.

    ``areas`` son entidades GeoJSON con las cifras en sus propiedades (``nombre``, ``valor``, ``delitos``,
    ``poblacion``); los estados van antes que los municipios para que estos queden encima.
    """
    capas = [_fondo(fondo)]
    if areas:
        color = alt.Color("properties.valor:Q", scale=_escala(divergente), legend=_leyenda(titulo))
        capas.append(alt.Chart(alt.Data(values=areas)).mark_geoshape(stroke="white", strokeWidth=0.6)
                     .encode(color=alt.condition("isValid(datum.properties.valor)", color, alt.value(GRIS_SIN_DATO)),
                             tooltip=_tooltip("properties.", titulo, formato)))
    if puntos is not None and not puntos.empty:
        capas.append(_marcas_circulos(puntos, columna, titulo, formato, divergente))
    return alt.layer(*capas).project("mercator").properties(height=_altura())


def con_cifras(entidad: dict, fila: pd.Series, columna: str) -> dict:
    """La entidad GeoJSON con las cifras de ``fila`` en sus propiedades."""
    return {**entidad, "properties": {**entidad["properties"], **_propiedades(fila, columna)}}
