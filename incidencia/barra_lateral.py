"""Barra lateral: qué se compara (estados, metrópolis o municipios) y la selección de lugares.

Solo se muestra en las secciones de análisis, que son las que usan estos filtros. El delito se elige dentro
de cada sección (componentes.filtro_delito).
"""
from typing import Optional

import streamlit as st

from incidencia import componentes as ui
from incidencia import procesamiento as dp

NIVELES = {
    "Estados": "Las 32 entidades federativas",
    "Zonas metropolitanas": "Las 92 metrópolis oficiales de México",
    "Municipios": "Municipios de un estado y de su zona metropolitana",
}
SIN_METROPOLI = "Ninguna (todo el estado)"
TIPOS_METROPOLI = ["Todas", "Zona metropolitana", "Metrópoli municipal", "Zona conurbada"]
# Solo se muestra la descripción del tipo elegido.
DESCRIPCION_TIPOS = {"Todas": "Las 92 metrópolis oficiales.",
                     "Zona metropolitana": "Varios municipios integrados, con 200 mil habitantes o más.",
                     "Metrópoli municipal": "Un solo municipio de 300 mil habitantes o más.",
                     "Zona conurbada": "Municipios alrededor de una ciudad de 50 mil a 100 mil habitantes."}


# Controles con valor (no botones) de la barra lateral; sus valores se conservan aunque se visite una
# sección sin barra lateral (Inicio, Guía).
_CLAVES_BARRA = ("nivel", "metro_tipo", "metro_estado", "mun_estado")
_PREFIJOS_CONSERVADOS = ("p_", "sel_", "mun_metro_")


def conservar_widgets() -> None:
    """Conserva lo elegido al cambiar de página: Streamlit borra el valor de un control que no se dibuja."""
    for clave in list(st.session_state.keys()):
        if isinstance(clave, str) and (clave.startswith(_PREFIJOS_CONSERVADOS) or clave in _CLAVES_BARRA):
            st.session_state[clave] = st.session_state[clave]


def barra_lateral(d: dp.Datos) -> Optional[dp.Contexto]:
    sb = st.sidebar
    sb.markdown("**Lugares que se analizan**")
    sb.caption("Se aplican a las cuatro secciones de análisis.")
    sb.subheader("1. Nivel de análisis")
    ui.inicial("nivel", "Estados")
    nivel = sb.radio("Nivel de análisis", list(NIVELES), captions=list(NIVELES.values()), key="nivel",
                     label_visibility="collapsed")
    estados = dp.estados(d)
    nacional = dp.unidad_nacional(d)

    if nivel == "Estados":
        unidades, referencia = dp.unidades_estados(d), nacional
        plural, singular, titulo, clave = "estados", "estado", "Estados de México", "estados"

    elif nivel == "Zonas metropolitanas":
        ui.inicial("metro_tipo", "Todas")
        tipo = sb.radio("Tipo de metrópoli", TIPOS_METROPOLI, key="metro_tipo")
        sb.caption(DESCRIPCION_TIPOS[tipo])
        ui.inicial("metro_estado", 0)
        cve = sb.selectbox("Estado", [0, *estados.index], key="metro_estado",
                           format_func=lambda c: "Todos los estados" if c == 0 else estados[c])
        unidades = dp.unidades_metropolis(d, None if tipo == "Todas" else tipo, cve or None)
        referencia = nacional
        plural, singular, clave = "zonas metropolitanas", "zona metropolitana", f"metro_{tipo}_{cve}"
        titulo = "Zonas metropolitanas" + (f" con municipios de {estados[cve]}" if cve else " de México")

    else:
        plural, singular = "municipios", "municipio"
        cve = sb.selectbox("Estado", list(estados.index), index=None, placeholder="Seleccione un estado",
                           format_func=lambda c: estados[c], key="mun_estado")
        if cve is None:
            sb.info("Seleccione un estado para comparar sus municipios.")
            return None
        unidades = dp.unidades_municipios(d, cve)
        metro, referencia = _zona_metropolitana(d, cve, estados[cve])
        if metro is None:
            titulo, clave = f"Municipios de {estados[cve]}", f"mun_{cve}"
        else:
            titulo = f"Municipios de {estados[cve]} ({metro.tipo.lower()} de {metro.nombre})"
            clave = f"mun_{cve}_{metro.nombre}"
            # Los municipios de la metrópoli se eligen automáticamente.
            ui.inicial(f"sel_{clave}", [u.nombre for u in unidades if u.cves[0] in metro.cves])

    # Unidades que aparecen en las gráficas
    sb.subheader("2. Lugares para las gráficas")
    los, elegidos = dp.genero(nivel, "los", "las"), dp.genero(nivel, "elegidos", "elegidas")
    todos = dp.genero(nivel, "todos", "todas")
    sb.caption(f"Aparecen en las gráficas. *Comparar lugares* muestra {todos} y resalta {los} {elegidos}.")
    nombres = [u.nombre for u in unidades]
    por_poblacion = dp.poblacion_reciente(d, unidades).sort_values(ascending=False).index.tolist()
    clave_sel = f"sel_{clave}"
    ui.inicial(clave_sel, por_poblacion[:5])
    sb.multiselect(f"{plural.capitalize()} {elegidos}", nombres, key=clave_sel, placeholder=f"Seleccione {plural}")
    botones = sb.container(horizontal=True, gap="small")
    botones.button("Todos", on_click=ui.poner, args=(clave_sel, nombres), key=f"todos_{clave}",
                   help=f"Seleccionar {los} {len(nombres)} {plural}")
    botones.button("Top 10", on_click=ui.poner, args=(clave_sel, por_poblacion[:10]), key=f"top_{clave}",
                   help=f"Seleccionar {los} 10 {plural} con más población")
    botones.button("Ninguno", on_click=ui.poner, args=(clave_sel, []), key=f"ninguno_{clave}",
                   help="Quitar la selección")
    sb.caption(f"Referencia de comparación: **{referencia.nombre}** ({ui.LINEA_REFERENCIA} en las gráficas).")
    return dp.Contexto(nivel, plural, singular, titulo, referencia, unidades, tuple(st.session_state[clave_sel]),
                       clave=clave)


def _enumerar(nombres: list) -> str:
    """«A», «A y B», «A, B e Hidalgo» (se usa «e» antes de palabras que empiezan con sonido de i)."""
    if len(nombres) == 1:
        return nombres[0]
    conjuncion = "e" if nombres[-1].lower().startswith(("i", "hi")) else "y"
    return f"{', '.join(nombres[:-1])} {conjuncion} {nombres[-1]}"


def _zona_metropolitana(d: dp.Datos, cve: int, estado: str) -> tuple:
    """Selector de la metrópoli del estado. Devuelve (metrópoli o None, unidad de referencia)."""
    sb = st.sidebar
    metros = {m.nombre: m for m in dp.metropolis_del_estado(d, cve)}
    total_estado = dp.unidad_estado(d, cve)
    if not metros:
        sb.caption(f"{estado} no tiene metrópolis en la delimitación oficial; la referencia es el total del estado.")
        return None, total_estado
    clave = f"mun_metro_{cve}"
    opciones = [*metros, SIN_METROPOLI]
    if st.session_state.get(clave) not in opciones:
        st.session_state[clave] = opciones[0]  # la metrópoli más poblada del estado
    elegida = sb.selectbox("Zona metropolitana", opciones, key=clave)
    if elegida == SIN_METROPOLI:
        sb.caption(f"Se comparan los municipios con el total de {estado}.")
        return None, total_estado
    metro = metros[elegida]
    n = len(metro.cves)
    texto = f"**{elegida}:** {metro.tipo.lower()} de {n} municipio{'s' if n > 1 else ''}. "
    if n == 1:
        # Con un solo municipio, el total de la metrópoli sería igual al municipio.
        sb.caption(texto + f"Al tener un solo municipio, la referencia es el total de {estado}.")
        return metro, total_estado
    texto += "Sus municipios quedan seleccionados y su total es la referencia."
    otros = [e for e in metro.entidad.split(", ") if e != estado]
    if otros:
        texto += f" Incluye además municipios de {_enumerar(otros)}."
    sb.caption(texto)
    return metro, dp.unidad_metropoli(d, elegida)

