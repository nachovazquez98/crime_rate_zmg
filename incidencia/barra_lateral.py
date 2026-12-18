"""Barra lateral: qué se compara (estados, metrópolis o municipios), la selección y el filtro de delito."""
from typing import Optional

import streamlit as st

from incidencia import componentes as ui
from incidencia import descarga as dx
from incidencia import procesamiento as dp

NIVELES = {
    "Estados": "Las 32 entidades federativas",
    "Zonas metropolitanas": "Las 92 metrópolis oficiales de México",
    "Municipios": "Municipios de un estado y de su zona metropolitana",
}
SIN_METROPOLI = "Ninguna (todo el estado)"
TIPOS_METROPOLI = ["Todas", "Zona metropolitana", "Metrópoli municipal", "Zona conurbada"]
DESCRIPCION_TIPOS = ["Las 92 metrópolis.",
                     "Varios municipios integrados con 200 mil habitantes o más.",
                     "Un solo municipio de 300 mil habitantes o más.",
                     "Municipios alrededor de una ciudad de 50 mil a 100 mil habitantes."]


def conservar_widgets() -> None:
    """Conserva lo elegido en cada página al cambiar de página (Streamlit lo borraría)."""
    for clave in list(st.session_state.keys()):
        if isinstance(clave, str) and clave.startswith("p_"):
            st.session_state[clave] = st.session_state[clave]


def barra_lateral(d: dp.Datos) -> Optional[dp.Contexto]:
    sb = st.sidebar
    sb.markdown("**Filtros del análisis**")
    sb.caption("Se aplican a todas las secciones del menú superior.")
    sb.subheader("1. Nivel de análisis")
    sb.caption("Tipo de lugar que se compara.")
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
        tipo = sb.radio("Tipo de metrópoli", TIPOS_METROPOLI, key="metro_tipo", captions=DESCRIPCION_TIPOS)
        ui.inicial("metro_estado", 0)
        cve = sb.selectbox("Entidad", [0, *estados.index], key="metro_estado",
                           format_func=lambda c: "Todas las entidades" if c == 0 else estados[c])
        sb.caption("Muestra solo las metrópolis con municipios en el estado elegido.")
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
    sb.caption(f"{los.capitalize()} {plural} {elegidos} aparecen en las gráficas de Evolución, Tipos de delito y "
               f"Delitos al alza. La sección Comparar lugares muestra siempre {todos} y resalta {los} {elegidos}.")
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
    sb.caption(f"**Todos:** {los} {len(nombres)} {plural} · **Top 10:** {los} 10 con más población · **Ninguno:** "
               f"vacía la lista.")
    sb.caption(f"Referencia de comparación: **{referencia.nombre}** ({ui.LINEA_REFERENCIA} en las gráficas).")

    sb.subheader("3. Delito (opcional)")
    sb.caption("Con «Todos los delitos» se analiza el total. Al elegir un tipo, todas las secciones muestran solo "
               "ese delito; el subtipo y la modalidad permiten mayor detalle.")
    with sb:
        ids, delito = ui.selector_delito(d)
    return dp.Contexto(nivel, plural, singular, titulo, referencia, unidades, tuple(st.session_state[clave_sel]),
                       ids, delito, clave)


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
        sb.caption(f"Se comparan los municipios con el total de {estado}. Inicialmente se elige la metrópoli más "
                   "poblada del estado.")
        return None, total_estado
    metro = metros[elegida]
    n = len(metro.cves)
    texto = (f"**{elegida}:** {metro.tipo.lower()} de {n} municipio{'s' if n > 1 else ''}. Inicialmente se elige la "
             "metrópoli más poblada del estado. ")
    if n == 1:
        # Con un solo municipio, el total de la metrópoli sería igual al municipio.
        sb.caption(texto + f"Al tener un solo municipio, la referencia es el total de {estado}.")
        return metro, total_estado
    texto += f"Sus municipios quedan seleccionados y el total de la {metro.tipo.lower()} sirve como referencia."
    otros = [e for e in metro.entidad.split(", ") if e != estado]
    if otros:
        texto += f" Esta metrópoli incluye además municipios de {_enumerar(otros)}, que se suman a su total."
    sb.caption(texto)
    return metro, dp.unidad_metropoli(d, elegida)


def info_datos(d: dp.Datos) -> None:
    sb = st.sidebar
    sb.divider()
    sb.caption(f"Fuentes: SESNSP (datos hasta **{dp.mes_texto(d.fechas[-1])}**) y CONAPO. Última descarga: "
               f"{d.meta.get('descargado', '')[:10]}. La aplicación verifica cada "
               f"{dp.HORAS_ENTRE_REVISIONES} horas si hay datos nuevos y los descarga automáticamente.")
    if sb.button("Buscar actualización", key="buscar_actualizacion", icon=":material/refresh:"):
        try:
            with sb, st.spinner("Consultando el sitio del SESNSP…"):
                hay_nuevo, _ = dx.revisar_actualizacion()
        except Exception as error:  # noqa: BLE001 - sin internet, página caída, etc.: se avisa al usuario
            sb.error(f"No fue posible consultar el SESNSP: {error}")
            return
        if hay_nuevo:
            if dp.descargar_desde_app():
                st.rerun()
        else:
            sb.success("Los datos están actualizados.")
