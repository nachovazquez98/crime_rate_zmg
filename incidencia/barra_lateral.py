"""Barra lateral: qué se compara (estados, metrópolis o municipios), la selección y el filtro de delito."""
from typing import Optional

import streamlit as st

from incidencia import componentes as ui
from incidencia import descarga as dx
from incidencia import procesamiento as dp

NIVELES = {
    "Estados": "Las 32 entidades federativas",
    "Zonas metropolitanas": "Las 92 metrópolis oficiales de México",
    "Municipios": "Municipios de un estado o de una zona metropolitana",
}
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
        ui.inicial("mun_agrupar", "Por estado")
        agrupar = sb.radio("Agrupar municipios", ["Por estado", "Por zona metropolitana"], key="mun_agrupar",
                           captions=["Municipios de un estado, comparados con el total del estado.",
                                     "Municipios de una metrópoli, comparados con el total de la metrópoli."])
        plural, singular = "municipios", "municipio"
        if agrupar == "Por estado":
            cve = sb.selectbox("Estado", list(estados.index), index=None, placeholder="Seleccione un estado",
                               format_func=lambda c: estados[c], key="mun_estado")
            if cve is None:
                sb.info("Seleccione un estado para comparar sus municipios.")
                return None
            unidades, referencia = dp.unidades_municipios(d, cve), dp.unidad_estado(d, cve)
            titulo, clave = f"Municipios de {estados[cve]}", f"mun_{cve}"
        else:
            metros = [u.nombre for u in dp.unidades_metropolis(d)]
            nombre = sb.selectbox("Zona metropolitana", metros, index=None, key="mun_metro",
                                  placeholder="Seleccione una zona metropolitana")
            if nombre is None:
                sb.info("Seleccione una zona metropolitana para comparar sus municipios.")
                return None
            referencia = dp.unidad_metropoli(d, nombre)
            unidades = dp.unidades_municipios(d, cves=referencia.cves)
            titulo, clave = f"Municipios de {nombre} ({referencia.tipo.lower()})", f"munmet_{nombre}"

    # Unidades que aparecen en las gráficas
    sb.subheader("2. Lugares para las gráficas")
    sb.caption(f"Los {plural} elegidos aparecen en las gráficas de Evolución, Tipos de delito y Delitos al alza. "
               f"La sección Comparar lugares muestra siempre todos y resalta los elegidos.")
    nombres = [u.nombre for u in unidades]
    por_poblacion = dp.poblacion_reciente(d, unidades).sort_values(ascending=False).index.tolist()
    clave_sel = f"sel_{clave}"
    ui.inicial(clave_sel, por_poblacion[:5])
    sb.multiselect(f"{plural.capitalize()} elegidos", nombres, key=clave_sel, placeholder=f"Seleccione {plural}")
    botones = sb.container(horizontal=True, gap="small")
    botones.button("Todos", on_click=ui.poner, args=(clave_sel, nombres), key=f"todos_{clave}",
                   help=f"Seleccionar los {len(nombres)} {plural}")
    botones.button("Top 10", on_click=ui.poner, args=(clave_sel, por_poblacion[:10]), key=f"top_{clave}",
                   help=f"Seleccionar los 10 {plural} con más población")
    botones.button("Ninguno", on_click=ui.poner, args=(clave_sel, []), key=f"ninguno_{clave}",
                   help="Quitar la selección")
    sb.caption(f"**Todos:** los {len(nombres)} {plural} · **Top 10:** los 10 con más población · **Ninguno:** "
               f"vacía la lista.")
    sb.caption(f"Referencia de comparación: **{referencia.nombre}** ({ui.LINEA_REFERENCIA} en las gráficas).")

    sb.subheader("3. Delito (opcional)")
    sb.caption("Con «Todos los delitos» se analiza el total. Al elegir un tipo, todas las secciones muestran solo "
               "ese delito; el subtipo y la modalidad permiten mayor detalle.")
    with sb:
        ids, delito = ui.selector_delito(d)
    return dp.Contexto(nivel, plural, singular, titulo, referencia, unidades, tuple(st.session_state[clave_sel]),
                       ids, delito, clave)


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
