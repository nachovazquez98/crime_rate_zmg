"""Página Guía y metodología: conceptos, fuentes, decisiones, limitaciones, contexto y referencias."""
import pandas as pd
import streamlit as st

from incidencia import componentes as ui
from incidencia import descarga as dx
from incidencia import geografia as geo
from incidencia import procesamiento as dp

URL_ENVIPE = "https://www.inegi.org.mx/contenidos/saladeprensa/boletines/2026/envipe/ENVIPE2026_CP.pdf"
URL_NOTA_RNID = ("https://www.gob.mx/cms/uploads/attachment/file/1059821/"
                 "Nota_metodol_gica_comparaci_n_hist_rica_RNID.pdf")
URL_MANUAL_RNID = "https://www.gob.mx/cms/uploads/attachment/file/1058582/Manual_metodol_gico_RNID_V1.0_VF__2_.pdf"
URL_CONAPO_PAGINA = ("https://www.gob.mx/conapo/documentos/"
                     "reconstruccion-y-proyecciones-de-la-poblacion-de-los-municipios-de-mexico-1990-2040")
URL_METROPOLIS_PDF = "https://www.gob.mx/cms/uploads/sedatu/MM2020_06022024.pdf"

CONTEXTO = """
El 31 de diciembre de 1994, se llevó a cabo una reforma constitucional en la que se creó un concepto
nuevo y ampliado de seguridad pública. Esta dejó de ser atributo y responsabilidad exclusiva de las
instituciones gubernamentales centrales para convertirse en responsabilidad de los tres órdenes
federal, estatal y municipal.

El 11 de diciembre de 1995 se publicó la Ley General que establecía las Bases de Coordinación del
Sistema Nacional de Seguridad Pública y a partir de estas reformas diversos estados de la República
comenzaron a generar ordenamientos jurídicos especiales en materia de seguridad pública, así como
consejos consultivos estatales y academias de policía o de cuerpos de seguridad pública.

La Seguridad Pública es la principal función del Estado que consiste en la protección de las personas
y sus propiedades; de las instituciones políticas de las amenazas de violencia física tanto interna
como transnacional, de la intimidación, la corrupción o actos de gobierno predatorios. De acuerdo con
la Ley General del Sistema Nacional de Seguridad Pública, en México, esta es una función a cargo de
los tres órdenes de gobierno que tiene como fin el salvaguardar la integridad y los derechos de las
personas, así como preservar las libertades, el orden y la paz públicos.

La forma de medir la criminalidad es dividiendo el número de delitos conocidos entre un determinado
número de habitantes (usualmente 100 mil personas). El resultado de esta operación representa el
índice de criminalidad de una ciudad o un país determinado. La metodología para cuantificar la
criminalidad es limitada, porque sólo se contabilizan los delitos registrados por las autoridades,
quedando fuera aquellos que no son denunciados. Otro problema es la inconsistencia de los registros:
no todos los delitos denunciados se registran en las estadísticas finales, ya sea por errores de
procedimiento, discrecionalidad o corrupción dentro de los sistemas de procuración y administración de
justicia. En un segundo plano, la información obtenida por este medio proporciona una interpretación
errónea del problema delictivo al utilizar cifras parciales, lo que imposibilita un diseño adecuado de
políticas de atención en la materia. Una consecuencia negativa adicional es la erosión de la confianza
entre autoridades y ciudadanos.

Está comprobado que los ciudadanos viven constantemente con el temor de ser víctimas de un delito. El
miedo al delito, definido como el sentimiento de inseguridad general que tiene la población, es un
factor que opera de forma negativa en contra de la información oficial en cuanto a índices delictivos
se refiere. La ausencia de denuncias ciudadanas genera lo que se conoce como "cifra negra" u "oculta"
de la criminalidad. Este desconocimiento de la criminalidad real dificulta la planeación de las
estrategias para combatir la delincuencia.
"""

REFERENCIAS = """
- Instituto Nacional de Estadística y Geografía (2026). *Encuesta Nacional de Victimización y Percepción
  sobre Seguridad Pública (ENVIPE) 2026*, comunicado de prensa. [PDF]({envipe})
- Instituto Nacional de Estadística y Geografía. *Encuesta Nacional de Victimización de Empresas 2020*.
  [PDF](https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/bvinegi/productos/nueva_estruc/702825197889.pdf)
- SEDATU, CONAPO e INEGI (2024). *Metrópolis de México 2020*. [PDF]({metro})
- Alejandro Espinosa, Jonatan Hernández, Rubén Leal y Gilberto Ramos. *Las determinantes del crimen en
  México*. [PDF](http://www.ree.economiatec.com/A1N1/206278.pdf)
- René A. Jiménez Ornelas. *La cifra negra de la delincuencia en México: sistema de encuestas sobre
  victimización*. [PDF](https://archivos.juridicas.unam.mx/www/bjv/libros/1/479/17.pdf)
"""


def pagina(d: dp.Datos) -> None:
    st.title("Guía y metodología")
    st.markdown("Origen de las cifras, definiciones, criterios de cálculo y consideraciones para su interpretación.")

    st.header("Contenido de la herramienta")
    st.markdown(
        "La herramienta presenta los **delitos del fuero común registrados** en carpetas de investigación por las "
        f"fiscalías estatales, con periodicidad mensual, de {dp.mes_texto(d.fechas[0])} a "
        f"{dp.mes_texto(d.fechas[-1])}, para las {d.municipios['cve_ent'].nunique()} entidades federativas y "
        f"{len(d.municipios):,} municipios del país. Permite representarlos en mapas, comparar estados, zonas "
        "metropolitanas y municipios, analizar su evolución, identificar los delitos más frecuentes y detectar los "
        "que aumentan.")
    st.markdown(
        "- **Perfil de un lugar:** reúne en una sola página las cifras de un estado, una zona metropolitana o un "
        "municipio: su tasa frente a su zona metropolitana (en un municipio), su estado y el país, su posición entre los lugares de su nivel, sus delitos "
        "más frecuentes, los que más aumentaron, su evolución en los últimos tres años y los lugares de población "
        "similar.\n"
        "- **Lista de lugares:** en el recuadro **1. Lugares** de cada sección, el nivel *Lista de lugares* permite "
        "combinar estados, zonas metropolitanas y municipios de cualquier estado: se elige el estado y el lugar, y "
        "se pulsa **Agregar**. La referencia es el total nacional.\n"
        "- **Comparar delitos:** en *Evolución en el tiempo*, la vista *Comparar delitos* muestra varios delitos en "
        "un mismo lugar; cada delito se agrega con el filtro de delito y el botón **Agregar delito**.\n"
        "- **Guardar una consulta:** la dirección de la página conserva los lugares y el delito elegidos. Al final "
        "de cada sección aparece esa dirección para copiarla; al abrirla, la aplicación muestra la misma consulta.")

    st.header("Conceptos clave")
    nacional = dp.resumen(d, dp.unidad_nacional(d))
    st.markdown(
        "**Tasa por 100 mil habitantes.** Cociente de los delitos entre la población, multiplicado por 100,000. "
        "Permite comparar lugares de distinto tamaño: una ciudad grande registra más delitos que una localidad "
        "pequeña, pero no necesariamente una tasa mayor.")
    st.latex(r"\text{tasa} = \frac{\text{delitos}}{\text{población}} \times 100{,}000")
    st.markdown(
        f"*Ejemplo con los datos actuales:* en los últimos 12 meses se registraron "
        f"{nacional['delitos']:,.0f} delitos en el país, con una población promedio de "
        f"{nacional['poblacion']:,.0f} personas: {nacional['delitos']:,.0f} ÷ {nacional['poblacion']:,.0f} × "
        f"100,000 = **{nacional['tasa']:,.0f} delitos por cada 100 mil habitantes**.")

    st.subheader("Otros indicadores")
    st.markdown(
        "- **Índice (primer periodo = 100):** cada serie dividida entre su primer valor con cifras y multiplicada "
        "por 100. Un valor de 120 indica 20 % más que al inicio. Permite comparar la evolución de lugares o "
        "delitos de magnitudes muy distintas.\n"
        "- **Posición en la clasificación:** lugar que ocupa cada estado, zona metropolitana o municipio al "
        "ordenar por tasa, de la más alta (posición 1) a la más baja, en cada año. El año en curso incluye solo los "
        "meses publicados. Los lugares sin población o sin cifras en un año no tienen posición ese año.\n"
        "- **Periodo acumulado del año:** de enero al último mes publicado, comparado con los mismos meses del "
        "año anterior; sirve para conocer el avance del año sin esperar a que termine.\n"
        "- **Concentración:** cuántos lugares, ordenados de más a menos delitos, reúnen la mitad de los delitos de "
        "todos los lugares del nivel, y qué parte de la población vive en ellos.\n"
        "- **Tendencia y estacionalidad:** la serie mensual se separa en tendencia (promedio móvil de 12 meses), "
        "estacionalidad (patrón que se repite cada año) y residual (lo que no explican las dos anteriores), con "
        "un modelo aditivo.\n"
        "- **Meses fuera de lo habitual:** meses cuyo residual supera dos desviaciones estándar, es decir, con "
        "cifras muy por encima o por debajo de lo esperado según la tendencia y la estacionalidad. Pueden deberse "
        "a hechos extraordinarios o a cambios en el registro.\n"
        "- **Lugares de población similar:** en el perfil, los diez lugares del mismo nivel con la población más "
        "cercana en todo el país: cinco con más habitantes y cinco con menos (en los lugares más o menos poblados, "
        "los diez más cercanos). Comparar lugares de tamaño parecido evita que la diferencia de población explique "
        "por sí sola las diferencias de la tasa.")

    st.subheader("Glosario")
    st.markdown(
        "- **Incidencia delictiva:** presunta ocurrencia de delitos registrados en carpetas de investigación "
        "iniciadas por las fiscalías o procuradurías.\n"
        "- **Carpeta de investigación:** expediente que abre el Ministerio Público al recibir una denuncia. Una "
        "carpeta puede incluir más de un delito y más de una víctima.\n"
        "- **Fuero común:** delitos que investigan las fiscalías de los estados (robo, lesiones, homicidio, "
        "violencia familiar, entre otros). Los delitos del fuero federal (narcotráfico, portación de armas de uso "
        "exclusivo, entre otros) no se incluyen.\n"
        "- **Bien jurídico afectado:** valor que el delito lesiona: la vida y la integridad corporal, el "
        "patrimonio, la familia, la libertad y la seguridad sexual, la sociedad. En *Tipos de delito*, con "
        "*Todos los delitos*, el mapa de calor puede agrupar los delitos por bien jurídico afectado.\n"
        "- **Tipo, subtipo y modalidad:** clasificación del SESNSP de lo general a lo particular. Ejemplo: "
        "*Robo* › *Robo de vehículo automotor* › *Con violencia*.\n"
        "- **Cambio porcentual:** diferencia entre dos periodos dividida entre el periodo anterior. Un valor de "
        "+10 % indica 10 % más delitos.")

    st.subheader("Zonas metropolitanas")
    st.markdown(
        "Se utiliza la delimitación oficial **Metrópolis de México 2020** de SEDATU, CONAPO e INEGI: 92 "
        f"metrópolis integradas por 421 municipios ([documento]({URL_METROPOLIS_PDF}), "
        f"[datos]({dx.URL_METROPOLIS})). Una metrópoli es un conjunto de municipios con 50 mil habitantes o más "
        "y alta integración física o funcional. Existen tres tipos:\n"
        "- **Zona metropolitana (48):** varios municipios integrados que suman 200 mil habitantes o más, en torno "
        "a una ciudad de al menos 100 mil.\n"
        "- **Metrópoli municipal (22):** un solo municipio de 300 mil habitantes o más, relevante para su estado, "
        "que no forma parte de una zona metropolitana.\n"
        "- **Zona conurbada (22):** municipios integrados en torno a una ciudad de 50 mil a 100 mil habitantes.\n\n"
        "Todos los estados tienen al menos una metrópoli. En el nivel **Municipios**, al elegir un estado se "
        "elige automáticamente su metrópoli más poblada: sus municipios quedan seleccionados y el total de la "
        "metrópoli es la referencia de comparación. Es posible cambiar a otra metrópoli del estado o elegir "
        "«Ninguna» para comparar con el total del estado. Si la metrópoli abarca varios estados, su total incluye "
        "todos sus municipios; si está formada por un solo municipio, la referencia es el total del estado. La "
        "tabla siguiente contiene el catálogo completo.")
    catalogo = d.metropolis.join(d.municipios[["municipio", "entidad"]], on="cve_mun")
    st.dataframe(catalogo, hide_index=True, height=250,
                 column_config={"metropoli": "Metrópoli", "tipo": "Tipo", "cve_mun": "Clave INEGI",
                                "municipio": "Municipio", "entidad": "Estado"})
    ui.boton_csv(catalogo, "metropolis_y_municipios", indice=False)

    st.header("Fuentes de datos")
    st.markdown(
        f"- **Delitos:** [Datos abiertos de incidencia delictiva del SESNSP]({dx.URL_SESNSP}), cifras municipales "
        "del fuero común. La aplicación consulta esa página y descarga los archivos vigentes.\n"
        f"- **Población:** CONAPO, [Reconstrucción y proyecciones de la población de los municipios de México "
        f"1990-2040]({URL_CONAPO_PAGINA}); población a mitad de año interpolada a cada mes.\n"
        f"- **Zonas metropolitanas:** SEDATU, CONAPO e INEGI, [Metrópolis de México 2020]({dx.URL_METROPOLIS}).\n"
        f"- **Límites de estados y municipios (sección Mapa):** [{geo.FUENTE}]({geo.URL_FUENTE}).\n"
        f"- **Última descarga:** {d.meta.get('descargado', '').replace('T', ' ')}.")
    archivos = pd.DataFrame(d.meta.get("archivos", []))
    if not archivos.empty:
        st.markdown("**Archivos del SESNSP utilizados**")
        columnas = {"nombre": "Archivo", "metodologia": "Metodología", "anios": "Años", "ultimo_mes": "Último mes"}
        archivos = archivos.reindex(columns=list(columnas)).rename(columns=columnas)
        archivos["Años"] = archivos["Años"].map(lambda a: f"{a[0]}–{a[1]}" if isinstance(a, list) else a)
        st.dataframe(archivos, hide_index=True)

    st.subheader("Actualización de los datos")
    st.markdown(
        "- El SESNSP publica cifras nuevas una vez al mes.\n"
        "- Cada día, una tarea automática del repositorio del proyecto consulta la página del SESNSP. Cuando hay "
        "un mes nuevo, lo descarga, lo procesa y actualiza la copia de los datos que utiliza la aplicación.\n"
        "- Mientras se utiliza, la aplicación también consulta la página del SESNSP, como máximo una vez cada "
        f"{dp.HORAS_ENTRE_REVISIONES} horas. Si hay archivos nuevos, los descarga y procesa automáticamente "
        "(alrededor de 30 segundos) y muestra el avance en pantalla; si no hay cambios, continúa con los datos "
        "actuales.\n"
        "- Si la descarga falla, se conservan los datos anteriores.\n"
        "- Al reiniciarse la aplicación en el servidor, se obtiene la copia de los datos procesados y después se "
        "consulta al SESNSP. Si la consulta falla, la aplicación trabaja con esa copia.\n"
        "- El botón **Buscar actualización**, debajo de esta lista, realiza la consulta en cualquier momento.\n"
        f"- **Estado actual:** datos hasta {dp.mes_texto(d.fechas[-1])}; última descarga el "
        f"{d.meta.get('descargado', '').replace('T', ' a las ')}.")
    _buscar_actualizacion()

    st.header("Criterios y limitaciones")
    principales = ", ".join(f"{estado} ({pct:.1f} %)" for estado, pct in d.excluidos.head(3).items() if pct > 0)
    sin_pob = d.municipios[~d.municipios["tiene_poblacion"]]
    anio_cambio = d.cambio_metodologia.year if d.cambio_metodologia is not None else 2026
    st.markdown(
        f"- **Cifra oculta.** De acuerdo con la [ENVIPE 2026 del INEGI]({URL_ENVIPE}), el 93.4 % de los delitos "
        "ocurridos en 2025 no se denunció o no se investigó. Las cifras de esta herramienta reflejan únicamente "
        "los casos que llegaron a las fiscalías: son útiles para comparar lugares y tendencias, no para conocer "
        "el total de delitos.\n"
        f"- **Cambio de metodología en {anio_cambio}.** Desde enero de {anio_cambio} el SESNSP publica con la "
        f"metodología del Registro Nacional de Incidencia Delictiva (RNID) ([nota metodológica]({URL_NOTA_RNID}), "
        f"[manual]({URL_MANUAL_RNID})). La aplicación une la serie anterior y la nueva, y señala el cambio con una "
        "línea punteada. Los totales son comparables, aunque algunos delitos cambiaron de denominación o de "
        "posición en la clasificación (por ejemplo, *Violación simple* y *Violación equiparada* eran tipos de "
        "delito separados y ahora son subtipos de *Violación*). Cada categoría anterior con un equivalente exacto "
        "se une a su nombre vigente, por lo que su serie es continua; el filtro de delito ofrece solo las "
        "categorías vigentes. Las categorías que se registran a partir de "
        f"{anio_cambio} (por ejemplo, *Tortura* o *Extorsión presencial*) no tienen cifras de años anteriores, y "
        "las categorías anteriores sin equivalente (por ejemplo, *Otro tipo de secuestros*) se suman en el total "
        "de su tipo de delito.\n"
        "- **Delitos sin municipio especificado.** El SESNSP registra algunos delitos con la clave *No especificado* u "
        f"*Otros municipios*. Estos registros no se muestran ni se suman: representan el "
        f"{d.excluidos_nacional:.2f} % del total nacional, con mayor peso en {principales}. Por ello, los totales "
        "estatales pueden ser ligeramente menores que los oficiales.\n"
        + (f"- **Municipios sin población.** {', '.join(f'{r.municipio} ({r.entidad})' for r in sin_pob.itertuples())} "
           "se crearon después de la proyección de CONAPO: se muestran sus delitos, pero no su tasa. Sus delitos "
           "sí se suman al total de su estado y de su metrópoli.\n" if len(sin_pob) else "")
        + "- **Periodos incompletos.** Al agrupar por trimestre, semestre o año se omite el último periodo si aún "
        "no tiene todos sus meses publicados, para no compararlo con periodos completos.\n"
        "- **Población.** CONAPO estima la población a mitad de año conciliada con los censos; puede diferir "
        "ligeramente del Censo de Población y Vivienda 2020 del INEGI.\n"
        "- **Mapas.** Los límites del INEGI se simplificaron para agilizar su visualización, por lo que no son "
        "aptos para mediciones. Cada metrópoli se representa con un círculo ubicado en el promedio de los puntos "
        "interiores de sus municipios, ponderado por su población.")

    st.header("Contexto: seguridad pública y medición de la criminalidad")
    st.markdown(CONTEXTO)

    st.header("Referencias")
    st.markdown(REFERENCIAS.format(envipe=URL_ENVIPE, metro=URL_METROPOLIS_PDF))

    st.header("Contacto")
    st.markdown("La aplicación se encuentra en desarrollo y mejora continua. Para dudas, comentarios o "
                "sugerencias, escriba a ignacio.vperez@alumnos.udg.mx. El código fuente está disponible en "
                "[GitHub](https://github.com/nachovazquez98/crime_rate_zmg).")


def _buscar_actualizacion() -> None:
    """Consulta al SESNSP en este momento y, si hay datos nuevos, los descarga."""
    if st.button("Buscar actualización", key="buscar_actualizacion", icon=":material/refresh:"):
        try:
            with st.spinner("Consultando el sitio del SESNSP…"):
                hay_nuevo, _ = dx.revisar_actualizacion()
        except Exception as error:  # noqa: BLE001 - sin internet, página caída, etc.: se avisa al usuario
            st.error(f"No fue posible consultar el SESNSP: {error}")
            return
        if hay_nuevo:
            if dp.descargar_desde_app():
                st.rerun()
        else:
            st.success("Los datos están actualizados.")
