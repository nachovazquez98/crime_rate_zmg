"""La consulta en la dirección de la página: lugares, delito, lista de delitos y lugar del perfil.

Al terminar cada ejecución, ``guardar`` escribe lo elegido en los parámetros de la dirección (por ejemplo,
``…/comparar?nivel=municipios&estado=14&lugar=Zapopan&tipo=Robo``). Al abrir esa dirección en una sesión nueva,
``restaurar`` vuelve a elegir lo mismo, de modo que la dirección sirve para guardar la consulta en favoritos o
compartirla. Los valores que ya no existen en los datos (por ejemplo, de una dirección antigua) se ignoran.
"""
from __future__ import annotations

from typing import Optional
from urllib.parse import urlencode

import streamlit as st

from incidencia import procesamiento as dp

NIVELES = {"Estados": "estados", "Zonas metropolitanas": "metropolis", "Municipios": "municipios",
           dp.LISTA: "lista"}
CLAVE_CONTEXTO = "_lugares_clave"      # clave del contexto de lugares vigente (la registra lugares.py)
CLAVE_DELITO = "_delito_categorias"    # (tipo, subtipo, modalidad) del filtro de delito (componentes.CLAVE_DELITO)
LISTA_DELITOS = "p_lista_delitos"      # delitos de la vista «Comparar delitos» («tipo|subtipo|modalidad»)
LUGAR_PERFIL = "p_perfil_lugar"        # clave del lugar de «Perfil de un lugar»
_RESTAURADO = "_enlace_restaurado"
_SEPARADOR = "|"
# Direcciones (url_path) de las secciones: las que no tienen consulta propia (sin parámetros; "" es Inicio, la
# sección predeterminada), la del perfil (no usa el recuadro «1. Lugares») y la de Evolución en el tiempo.
SIN_CONSULTA = {"inicio", "guia", ""}
PERFIL = "perfil"
EVOLUCION = "evolucion"
_SECCION = "_enlace_seccion"           # dirección de la sección que se está dibujando (``elegir_seccion``)


# ----------------------------------------------------------------------------- de la sesión a la dirección

def parametros(seccion: Optional[str] = None) -> dict:
    """Parámetros de la dirección que corresponden a lo elegido en la sesión para la sección indicada.

    Cada sección lleva solo lo que usa: el perfil, su lugar y el delito; Evolución en el tiempo, además de los
    lugares y el delito, la lista de delitos de «Comparar delitos»; Inicio y la guía, nada. Sin sección, todo.
    """
    if seccion in SIN_CONSULTA:
        return {}
    estado = st.session_state
    params: dict = {}
    if seccion == PERFIL:
        if estado.get(LUGAR_PERFIL):
            params["perfil"] = estado[LUGAR_PERFIL]
        params.update(_parametros_delito())
        return params
    nivel = estado.get("nivel", "Estados")
    params["nivel"] = NIVELES.get(nivel, "estados")
    if nivel == "Zonas metropolitanas":
        params["tipo_metropoli"] = estado.get("metro_tipo", "Todas")
        if estado.get("metro_estado"):
            params["estado"] = str(estado["metro_estado"])
    elif nivel == "Municipios" and estado.get("mun_estado") is not None:
        params["estado"] = str(estado["mun_estado"])
        metro = estado.get(f"mun_metro_{estado['mun_estado']}")
        if metro:
            params["metropoli"] = metro
    clave = estado.get(CLAVE_CONTEXTO)
    if clave and estado.get(f"sel_{clave}"):
        params["lugar"] = list(estado[f"sel_{clave}"])
    params.update(_parametros_delito())
    if estado.get(LISTA_DELITOS) and seccion in (None, EVOLUCION):
        params["delito"] = list(estado[LISTA_DELITOS])
    if estado.get(LUGAR_PERFIL) and seccion is None:
        params["perfil"] = estado[LUGAR_PERFIL]
    return params


def _parametros_delito() -> dict:
    tipo, subtipo, modalidad = st.session_state.get(CLAVE_DELITO, (None, None, None))
    return {nombre: valor for nombre, valor in (("tipo", tipo), ("subtipo", subtipo), ("modalidad", modalidad))
            if valor}


def elegir_seccion(seccion: str) -> None:
    """Registra la sección que se va a dibujar (su ``url_path``), antes de dibujarla."""
    st.session_state[_SECCION] = seccion


def guardar() -> None:
    """Escribe lo elegido en la dirección de la página (no vuelve a ejecutar la app)."""
    st.query_params.from_dict(parametros(st.session_state.get(_SECCION)))


def direccion() -> Optional[str]:
    """Dirección completa de la consulta actual, o None si no se conoce la dirección de la página."""
    try:
        base = st.context.url
    except Exception:  # fuera de una sesión del navegador (pruebas)
        return None
    if not base:
        return None
    base = base.replace("/~/+", "")  # Streamlit Community Cloud sirve la app dentro de un marco en «/~/+/»
    consulta = urlencode(parametros(st.session_state.get(_SECCION)), doseq=True)
    return f"{base}?{consulta}" if consulta else base


def mostrar_enlace() -> None:
    """Al final de cada sección: cómo guardar la consulta y el enlace para copiarlo."""
    st.divider()
    st.caption("**Guardar esta consulta.** La dirección de esta página conserva los lugares y el delito elegidos: "
               "al agregarla a favoritos o compartirla, la aplicación se abre con la misma consulta.")
    enlace = direccion()
    if enlace:
        st.code(enlace, language=None, wrap_lines=True)


# ----------------------------------------------------------------------------- de la dirección a la sesión

def restaurar(d: dp.Datos) -> None:
    """Una vez por sesión, antes de dibujar la página: elige lo que indica la dirección."""
    estado = st.session_state
    if estado.get(_RESTAURADO):
        return
    estado[_RESTAURADO] = True
    params = st.query_params
    if not params:
        return
    _restaurar_lugares(d, params)
    _restaurar_delito(d, params)
    delitos = [t for t in params.get_all("delito")
               if (c := categorias_de_texto(t)) is not None and dp.categorias_vigentes(d, *c)]
    if delitos:
        estado[LISTA_DELITOS] = list(dict.fromkeys(delitos))
    perfil = params.get("perfil")
    if perfil and dp.unidad_por_clave(d, perfil) is not None:
        estado[LUGAR_PERFIL] = perfil


def texto_delito(categorias: tuple) -> str:
    """(tipo, subtipo, modalidad) -> «tipo|subtipo|modalidad» (vacío en lugar de None)."""
    return _SEPARADOR.join(c or "" for c in categorias)


def categorias_de_texto(texto: str) -> Optional[tuple]:
    """«tipo|subtipo|modalidad» -> (tipo, subtipo, modalidad), con None en lugar de vacío."""
    if not isinstance(texto, str):
        return None
    partes = (texto.split(_SEPARADOR) + ["", "", ""])[:3]
    return tuple(p or None for p in partes)


def _entero(texto: Optional[str]) -> Optional[int]:
    try:
        return int(texto) if texto is not None else None
    except ValueError:
        return None


def _restaurar_lugares(d: dp.Datos, params) -> None:
    estado = st.session_state
    nivel = {v: k for k, v in NIVELES.items()}.get(params.get("nivel", ""))
    if nivel is None:
        return
    estado["nivel"] = nivel
    lugares = params.get_all("lugar")
    estados = dp.estados(d)
    if nivel == dp.LISTA:
        validas = [c for c in lugares if dp.unidad_por_clave(d, c) is not None]
        estado["sel_lista"] = list(dict.fromkeys(validas))
        return
    if nivel == "Estados":
        unidades, clave = dp.unidades_estados(d), "estados"
    elif nivel == "Zonas metropolitanas":
        from incidencia.lugares import TIPOS_METROPOLI  # evita la importación circular
        tipo = params.get("tipo_metropoli", "Todas")
        tipo = tipo if tipo in TIPOS_METROPOLI else "Todas"
        cve = _entero(params.get("estado"))
        cve = cve if cve in estados.index else 0
        estado["metro_tipo"], estado["metro_estado"] = tipo, cve
        unidades = dp.unidades_metropolis(d, None if tipo == "Todas" else tipo, cve or None)
        clave = f"metro_{tipo}_{cve}"
    else:
        cve = _entero(params.get("estado"))
        if cve not in estados.index:
            return
        estado["mun_estado"] = cve
        unidades = dp.unidades_municipios(d, cve)
        clave = f"mun_{cve}"
        metro = params.get("metropoli")
        from incidencia.lugares import SIN_METROPOLI
        metros = {m.nombre for m in dp.metropolis_del_estado(d, cve)}
        if metro in metros or metro == SIN_METROPOLI:
            estado[f"mun_metro_{cve}"] = metro
            if metro != SIN_METROPOLI:
                clave = f"mun_{cve}_{metro}"
    nombres = {u.nombre for u in unidades}
    if lugares:
        estado[f"sel_{clave}"] = [n for n in dict.fromkeys(lugares) if n in nombres]


def _restaurar_delito(d: dp.Datos, params) -> None:
    tipo, subtipo, modalidad = params.get("tipo"), params.get("subtipo"), params.get("modalidad")
    if tipo is None or not dp.categorias_vigentes(d, tipo, subtipo, modalidad):
        return
    estado = st.session_state
    estado["p_delito_tipo"] = tipo
    if subtipo:
        estado[f"p_delito_subtipo_{tipo}"] = subtipo
        if modalidad:
            estado[f"p_delito_modalidad_{tipo}_{subtipo}"] = modalidad
