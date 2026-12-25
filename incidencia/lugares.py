"""Recuadro «1. Lugares»: qué se compara (estados, metrópolis o municipios) y qué lugares se analizan.

Cada sección de análisis lo muestra al inicio, antes del recuadro «2. Ajustes» (delito y opciones propias), y
solo con los controles que utiliza (``uso``):

* ``GRAFICAR``: lista de lugares para las gráficas (*Evolución en el tiempo*, *Tipos de delito*).
* ``RESALTAR``: lista de lugares que se resaltan en la clasificación (*Comparar lugares*).
* ``REVISAR``: todos los lugares o una lista (*Delitos al alza*).
* ``MAPA``: sin lista; el mapa muestra todos los lugares del nivel (en Municipios, los del estado elegido).

El nivel «Lista de lugares» reúne lugares de cualquier estado y nivel (estados, metrópolis y municipios): se
elige el estado, después el lugar, y se pulsa **Agregar**. En todas las secciones, la lista son los lugares que
se comparan.

Lo elegido se conserva al cambiar de sección (``conservar_widgets``).
"""
from typing import Optional

import streamlit as st

from incidencia import componentes as ui
from incidencia import enlace
from incidencia import procesamiento as dp

GRAFICAR, RESALTAR, REVISAR, MAPA = "graficar", "resaltar", "revisar", "mapa"

NIVELES = ["Estados", "Zonas metropolitanas", "Municipios", dp.LISTA]
CLAVE_LISTA = "sel_lista"  # claves («e:14», «m:14120», «z:Guadalajara») de los lugares de la lista
SIN_METROPOLI = "Ninguna (todo el estado)"
TIPOS_METROPOLI = ["Todas", "Zona metropolitana", "Metrópoli municipal", "Zona conurbada"]
# Solo se muestra la descripción del tipo elegido.
DESCRIPCION_TIPOS = {
    "Todas": "**Metrópolis:** las zonas metropolitanas, metrópolis municipales y zonas conurbadas de la "
             "delimitación oficial (92 en el país).",
    "Zona metropolitana": "**Zona metropolitana:** varios municipios integrados, con 200 mil habitantes o más.",
    "Metrópoli municipal": "**Metrópoli municipal:** un solo municipio de 300 mil habitantes o más.",
    "Zona conurbada": "**Zona conurbada:** municipios alrededor de una ciudad de 50 mil a 100 mil habitantes.",
}
ALCANCES = ("seleccion", "todos")

# Controles con valor (no botones) del recuadro; se conservan aunque se visite una sección sin él (Inicio,
# Guía) o una que no los muestra todos (el Mapa no muestra la lista de lugares).
_CLAVES_LUGARES = ("nivel", "metro_tipo", "metro_estado", "mun_estado", "lista_estado", "lista_lugar")
_PREFIJOS_CONSERVADOS = ("p_", "sel_", "mun_metro_")


def conservar_widgets() -> None:
    """Conserva lo elegido al cambiar de página: Streamlit borra el valor de un control que no se dibuja."""
    for clave in list(st.session_state.keys()):
        if isinstance(clave, str) and (clave.startswith(_PREFIJOS_CONSERVADOS) or clave in _CLAVES_LUGARES):
            st.session_state[clave] = st.session_state[clave]


def recuadro_lugares(d: dp.Datos, uso: str) -> Optional[dp.Contexto]:
    """Dibuja el recuadro y devuelve lo elegido; ``None`` mientras falte elegir el estado (nivel Municipios).

    Con ``REVISAR`` y «Todos», la selección son todos los lugares del nivel; con ``MAPA``, queda vacía.
    """
    with st.container(border=True):
        st.markdown("**1. Lugares**")
        ctx = _controles(d, uso)
    if ctx is not None and (uso != MAPA or ctx.nivel == dp.LISTA):  # el mapa no usa la selección
        st.session_state[enlace.CLAVE_CONTEXTO] = ctx.clave
    return ctx


def _controles(d: dp.Datos, uso: str) -> Optional[dp.Contexto]:
    ui.inicial("nivel", "Estados")
    if st.session_state["nivel"] not in NIVELES:
        st.session_state["nivel"] = "Estados"
    # Solo las columnas necesarias: en celular, una columna vacía deja un hueco.
    if st.session_state["nivel"] in ("Estados", dp.LISTA):
        c1 = c2 = c3 = st.container()
    elif st.session_state["nivel"] == "Municipios" and uso == MAPA:
        c1, c2 = st.columns([2.6, 3.4])
        c3 = c2
    else:
        c1, c2, c3 = st.columns([2.6, 1.7, 1.7])
    nivel = c1.radio("Nivel de análisis", NIVELES, key="nivel", horizontal=True)
    estados = dp.estados(d)
    nacional = dp.unidad_nacional(d)
    notas = []

    if nivel == dp.LISTA:
        return _lista(d, nacional)
    if nivel == "Estados":
        unidades, referencia = dp.unidades_estados(d), nacional
        plural, singular, clave = "estados", "estado", "estados"

    elif nivel == "Zonas metropolitanas":
        ui.inicial("metro_tipo", "Todas")
        tipo = c2.selectbox("Tipo de metrópoli", TIPOS_METROPOLI, key="metro_tipo")
        ui.inicial("metro_estado", 0)
        cve = c3.selectbox("Estado", [0, *estados.index], key="metro_estado",
                           format_func=lambda c: "Todos los estados" if c == 0 else estados[c])
        unidades = dp.unidades_metropolis(d, None if tipo == "Todas" else tipo, cve or None)
        referencia = nacional
        plural, singular, clave = "zonas metropolitanas", "zona metropolitana", f"metro_{tipo}_{cve}"
        notas.append(DESCRIPCION_TIPOS[tipo])

    else:
        plural, singular = "municipios", "municipio"
        cve = c2.selectbox("Estado", list(estados.index), index=None, placeholder="Seleccione un estado",
                           format_func=lambda c: estados[c], key="mun_estado")
        if cve is None:
            st.info("Seleccione un estado para comparar sus municipios.", icon=":material/info:")
            return None
        unidades = dp.unidades_municipios(d, cve)
        if uso == MAPA:  # el mapa muestra todos los municipios del estado
            return dp.Contexto(nivel, plural, singular, dp.unidad_estado(d, cve), unidades, (), clave=f"mun_{cve}")
        metro, referencia, nota = _zona_metropolitana(d, cve, estados[cve], c3)
        notas.append(nota)
        if metro is None:
            clave = f"mun_{cve}"
        else:
            clave = f"mun_{cve}_{metro.nombre}"
            # Los municipios de la metrópoli se eligen automáticamente.
            ui.inicial(f"sel_{clave}", [u.nombre for u in unidades if u.cves[0] in metro.cves])
            if len(metro.cves) > 1:
                notas.append("Sus municipios se eligen automáticamente.")

    por_poblacion = dp.poblacion_reciente(d, unidades).sort_values(ascending=False).index.tolist()
    ui.inicial(f"sel_{clave}", por_poblacion[:5])
    if uso == MAPA:
        seleccion = ()
    else:
        seleccion = _varios_lugares(nivel, plural, unidades, por_poblacion, clave, uso)
        notas.append(f"**Referencia:** {referencia.nombre} (en rosa en las gráficas).")
    if notas:
        st.caption(" ".join(notas))
    return dp.Contexto(nivel, plural, singular, referencia, unidades, seleccion, clave=clave)


def _varios_lugares(nivel: str, plural: str, unidades: tuple, por_poblacion: list, clave: str,
                    uso: str) -> tuple:
    nombres = [u.nombre for u in unidades]
    todos, elegidos = dp.genero(nivel, "todos los", "todas las"), dp.genero(nivel, "elegidos", "elegidas")
    if uso == REVISAR:  # (la lista de lugares no llega aquí: siempre se revisa completa)
        ui.inicial("p_alza_alcance", ALCANCES[0])
        etiquetas = {"seleccion": "Selección", "todos": f"{todos.capitalize()} {plural}"}
        alcance = st.radio("Lugares que se revisan", ALCANCES, key="p_alza_alcance", horizontal=True,
                           format_func=etiquetas.get)
        if alcance == "todos":
            return tuple(nombres)
    clave_sel = f"sel_{clave}"
    etiqueta = {GRAFICAR: f"{plural.capitalize()} en las gráficas",
                RESALTAR: f"{plural.capitalize()} {dp.genero(nivel, 'resaltados', 'resaltadas')} en la gráfica",
                REVISAR: f"{plural.capitalize()} {elegidos}"}[uso]
    st.multiselect(etiqueta, nombres, key=clave_sel, placeholder=f"Seleccione {plural}")
    los = dp.genero(nivel, "los", "las")
    botones = st.container(horizontal=True, gap="small")
    botones.button("Todos", on_click=ui.poner, args=(clave_sel, nombres), key=f"todos_{clave}",
                   help=f"Seleccionar {los} {len(nombres)} {plural}")
    botones.button(f"{dp.genero(nivel, '10 más poblados', '10 más pobladas')}", on_click=ui.poner,
                   args=(clave_sel, por_poblacion[:10]), key=f"top_{clave}",
                   help=f"Seleccionar {los} 10 {plural} con más población")
    botones.button("Ninguno", on_click=ui.poner, args=(clave_sel, []), key=f"ninguno_{clave}",
                   help="Quitar la selección")
    return tuple(st.session_state[clave_sel])


def _lista(d: dp.Datos, nacional: dp.Unidad) -> dp.Contexto:
    """Lista de lugares de cualquier estado y nivel, con la referencia nacional."""
    estados = dp.estados(d)
    c1, c2, c3 = st.columns([1.5, 2.7, 0.8], vertical_alignment="bottom")
    cve = c1.selectbox("Estado", list(estados.index), index=None, placeholder="Seleccione un estado",
                       format_func=lambda c: estados[c], key="lista_estado")
    if cve is None:
        c2.selectbox("Lugar", [], placeholder="Primero elija el estado", disabled=True, key="lista_lugar_inactivo")
        c3.button("Agregar", key="lista_agregar_inactivo", disabled=True, icon=":material/add:", width="stretch")
    else:
        lugares = dp.lugares_del_estado(d, cve)
        if st.session_state.get("lista_lugar") not in lugares:
            st.session_state["lista_lugar"] = next(iter(lugares))  # el estado completo
        c2.selectbox("Lugar", list(lugares), key="lista_lugar", format_func=lugares.get,
                     help="El estado completo, sus zonas metropolitanas y sus municipios. Puede escribir parte "
                          "del nombre para buscarlo.")
        c3.button("Agregar", key="lista_agregar", type="primary", icon=":material/add:", width="stretch",
                  on_click=_agregar_a_la_lista)

    # Se descartan las claves que ya no existen en los datos (p. ej. de un enlace antiguo).
    unidades = {c: u for c in st.session_state.get(CLAVE_LISTA, []) if (u := dp.unidad_por_clave(d, c))}
    st.session_state[CLAVE_LISTA] = list(unidades)
    st.multiselect("Lugares de la lista", list(unidades), key=CLAVE_LISTA,
                   format_func=lambda c: unidades[c].nombre if c in unidades else c,
                   placeholder="Elija el estado y el lugar, y pulse Agregar")
    if unidades:
        st.button("Quitar todos", key="lista_ninguno", on_click=ui.poner, args=(CLAVE_LISTA, []))
    vigentes = [unidades[c] for c in st.session_state[CLAVE_LISTA] if c in unidades]
    st.caption("Se pueden combinar estados, zonas metropolitanas y municipios de cualquier estado. "
               f"**Referencia:** {nacional.nombre} (en rosa en las gráficas).")
    return dp.Contexto(dp.LISTA, "lugares", "lugar", nacional, tuple(vigentes), tuple(u.nombre for u in vigentes),
                       clave="lista")


def _agregar_a_la_lista() -> None:
    clave = st.session_state.get("lista_lugar")
    lista = list(st.session_state.get(CLAVE_LISTA, []))
    if clave and clave not in lista:
        st.session_state[CLAVE_LISTA] = [*lista, clave]


def _enumerar(nombres: list) -> str:
    """«A», «A y B», «A, B e Hidalgo» (se usa «e» antes de palabras que empiezan con sonido de i)."""
    if len(nombres) == 1:
        return nombres[0]
    conjuncion = "e" if nombres[-1].lower().startswith(("i", "hi")) else "y"
    return f"{', '.join(nombres[:-1])} {conjuncion} {nombres[-1]}"


def _zona_metropolitana(d: dp.Datos, cve: int, estado: str, columna) -> tuple:
    """Selector de la metrópoli del estado. Devuelve (metrópoli o None, unidad de referencia, nota)."""
    metros = {m.nombre: m for m in dp.metropolis_del_estado(d, cve)}
    total_estado = dp.unidad_estado(d, cve)
    if not metros:
        return None, total_estado, f"{estado} no tiene metrópolis en la delimitación oficial."
    clave = f"mun_metro_{cve}"
    opciones = [*metros, SIN_METROPOLI]
    if st.session_state.get(clave) not in opciones:
        st.session_state[clave] = opciones[0]  # la metrópoli más poblada del estado
    elegida = columna.selectbox("Zona metropolitana", opciones, key=clave)
    if elegida == SIN_METROPOLI:
        return None, total_estado, f"Se analizan los municipios de {estado}."
    metro = metros[elegida]
    n = len(metro.cves)
    if n == 1:
        # Con un solo municipio, el total de la metrópoli sería igual al municipio.
        return metro, total_estado, (f"**{elegida}:** {metro.tipo.lower()} de un solo municipio; por ello, la "
                                     f"referencia es el total de {estado}.")
    texto = f"**{elegida}:** {metro.tipo.lower()} de {n} municipios."
    otros = [e for e in metro.entidad.split(", ") if e != estado]
    if otros:
        texto += f" Incluye además municipios de {_enumerar(otros)}."
    return metro, dp.unidad_metropoli(d, elegida), texto
