# Registro de cambios

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el proyecto usa [versionado semántico](https://semver.org/lang/es/).

## [2.9.0] - 2026-12-24

### Añadido

- Sección *Perfil de un lugar*: un estado, una zona metropolitana, un municipio o el país en una sola página, con su tasa frente a su zona metropolitana (en un municipio), su estado y el país, su posición por tasa entre los lugares de su nivel (y, en un municipio, entre todos los del país), sus delitos más frecuentes comparados con su estado y el país, los delitos con mayor aumento en los últimos 12 meses, su evolución en los últimos tres años, su posición año por año y los diez lugares de su nivel con la población más parecida. Usa el filtro de delito y el periodo.
- Nivel *Lista de lugares* en el recuadro **1. Lugares** de todas las secciones de análisis, incluido el mapa: combina estados, zonas metropolitanas y municipios de cualquier estado (estado, lugar y botón **Agregar**), con el total nacional como referencia.
- La dirección de la página guarda la consulta (lugares, delito, lista de delitos y lugar del perfil). Al abrirla, la aplicación muestra la misma consulta; al final de cada sección aparece la dirección para copiarla. Los valores que ya no existen en los datos se ignoran.
- *Evolución en el tiempo*: vista *Comparar delitos* (hasta 10 delitos en un mismo lugar, con un mapa de calor de cada delito en cada lugar elegido), vista *Posición en la clasificación* (posición por tasa de cada lugar en cada año) e indicador *Índice (primer periodo = 100)*.
- *Tendencia y estacionalidad*: calendario de la serie por año y mes, y lista de los meses fuera de lo habitual (residual mayor que dos desviaciones estándar).
- Periodo acumulado del año en curso (por ejemplo, *Enero a octubre 2026*), comparado con los mismos meses del año anterior, en *Perfil*, *Mapa*, *Comparar lugares* y *Tipos de delito*.
- *Comparar lugares*: concentración de los delitos (cuántos lugares reúnen la mitad del total y qué parte de la población vive en ellos), con su curva acumulada.
- *Tipos de delito*: con *Todos los delitos*, el mapa de calor puede agrupar por bien jurídico afectado.
- *Inicio*: tarjeta de *Perfil de un lugar* con la posición por tasa del municipio más poblado del país; las seis tarjetas se distribuyen en dos filas de tres.
- *Guía y metodología*: descripción de las secciones y los indicadores nuevos.

### Cambiado

- Gráficas de barras: la referencia (por ejemplo, Nacional) es una barra rosa más, con su nombre y su cifra en negritas, en su lugar de la clasificación, en lugar de una línea vertical punteada. Las barras son más gruesas, las cifras más grandes y oscuras (claras con el tema oscuro), y la leyenda muestra solo los grupos presentes; en teléfonos, la leyenda ocupa dos columnas.

## [2.8.1] - 2026-12-22

### Añadido

- Registro de actualizaciones de los datos ([docs/actualizaciones.md](docs/actualizaciones.md)): fecha de procesamiento, periodo con datos y archivos del SESNSP de cada publicación incorporada, de la más reciente a la más antigua.
- Opción `python -m incidencia --registrar ARCHIVO`, que agrega al registro la publicación de los datos actuales si aún no aparece.
- Enlace a la aplicación pública ([crime-rate-mexico.streamlit.app](https://crime-rate-mexico.streamlit.app/)) en el README y en los metadatos del paquete.

### Cambiado

- El flujo *Datos* agrega una fila al registro con cada publicación nueva del SESNSP y la sube a `main`. Estos commits mensuales mantienen la actividad del repositorio, por lo que GitHub ya no desactiva el flujo programado tras 60 días sin cambios.

## [2.8.0] - 2026-12-21

### Añadido

- Sección *Mapa*: tasa por 100 mil habitantes, número de delitos o cambio % anual en el mapa, con el filtro de delito y el periodo. En Estados y en Municipios (los de un estado) cada área se colorea según el valor; en Zonas metropolitanas cada metrópoli es un círculo cuyo tamaño indica la población. El cambio anual usa rojo para los aumentos y azul para las disminuciones; los lugares sin cifras aparecen en gris. Al colocar el cursor se muestran las cifras de cada lugar; la tabla de datos se descarga en CSV.
- Límites de estados y municipios del INEGI (Marco Geoestadístico, diciembre de 2025), simplificados e incluidos en `incidencia/catalogos/mapas/` (0.7 MB). `herramientas/generar_mapas.py` los regenera desde el servicio web del INEGI.
- *Inicio*: tarjeta de *Mapa* con el número de estados cuya tasa supera la nacional. Las cinco tarjetas se distribuyen en dos filas.

### Cambiado

- *Tipos de delito* compara el delito elegido entre varios estados, zonas metropolitanas o municipios (lista de lugares con los botones *Todos*, *10 más poblados* y *Ninguno*), en lugar de analizar un solo lugar: barras por lugar frente a la referencia y un mapa de calor con cada subtipo o modalidad del delito en cada lugar. Indicadores: tasa, número de delitos o cambio % anual.
- Filtro de delito en una sola fila: *Tipo de delito*, *Subtipo* y *Modalidad*, ordenados del más al menos frecuente en el país en los últimos 12 meses y con búsqueda al escribir. El subtipo y la modalidad aparecen solo cuando el delito elegido los tiene; un tipo con un único subtipo del mismo nombre (por ejemplo, *Feminicidio*) pasa directamente a sus modalidades.
- Se retira el control *Nivel de detalle* de *Tipos de delito* y *Delitos al alza*: el nivel en que se dividen los delitos se deduce del delito elegido (por ejemplo, los subtipos de *Robo*). *Delitos al alza* presenta sus opciones en una fila.
- Redacción formal en toda la aplicación: botones de *Inicio* con «Consultar…» (*Consultar la clasificación* en lugar de *Ver el ranking*), «Lectura de la gráfica», «10 más poblados» en lugar de «Top 10», «Aumento» y «Disminución» en las leyendas y «Otros lugares» para los lugares agrupados.
- En teléfonos, los mapas son más bajos y el mapa de calor de *Tipos de delito* usa etiquetas más cortas, para que se lean completos.
- *Guía y metodología*: fuente de los límites geográficos y criterios de los mapas.

### Corregido

- Gráficas de barras con pocos lugares: las barras y sus nombres ya no se enciman, y las cifras negativas se muestran fuera de la barra.

## [2.7.0] - 2026-12-20

### Cambiado

- *Inicio*: las tarjetas de las secciones de análisis pasan al principio de la página, antes del panorama nacional, para entrar a cada sección desde la primera pantalla.
- Cada tarjeta indica con precisión lo que muestra la sección y sus opciones principales, incluye un dato actual del país que esa sección permite consultar (por ejemplo, el estado con la tasa más alta en los últimos 12 meses o el delito con el mayor aumento reciente) y termina con un botón con la acción concreta (*Ver el ranking*, *Ver las series*, *Ver la composición*, *Ver los aumentos*). Las tarjetas tienen la misma altura y el botón queda alineado abajo.
- Los datos de las tarjetas se calculan una vez por publicación del SESNSP.

## [2.6.0] - 2026-12-20

### Cambiado

- La aplicación ya no tiene barra lateral. El nivel de análisis y los lugares se eligen dentro de cada sección de análisis, en el recuadro **1. Lugares**, antes del recuadro **2. Ajustes** (delito y opciones). Lo elegido se conserva al cambiar de sección.
- Cada sección muestra solo los controles de lugares que utiliza: *Comparar lugares*, la lista de lugares que se resaltan; *Evolución en el tiempo*, la lista de lugares de las gráficas; *Tipos de delito*, un solo lugar; *Delitos al alza*, todos los lugares o una selección (la lista aparece solo con *Selección*).
- El tipo de metrópoli se elige en una lista de selección y el nivel de análisis en una sola fila, para que el recuadro ocupe poco espacio. Una sola línea al final del recuadro describe lo elegido y la referencia.
- Se retira la línea de resumen bajo el título de cada sección, que repetía lo elegido en los filtros.

### Corregido

- Al volver a una sección, el selector de delito mostraba un texto genérico en inglés en lugar de «Todos los delitos» (lo mismo ocurría con «Todos los subtipos» y «Todas las modalidades»).
- El aviso para elegir lugares en *Aporte al total* indica «al menos dos» en letra.

## [2.5.0] - 2026-12-20

### Cambiado

- La barra lateral aparece solo en las cuatro secciones de análisis, que son las que usan sus filtros. *Inicio* y *Guía y metodología* se muestran sin ella, a todo el ancho (en pantallas angostas, la barra conserva el menú de secciones). Lo elegido en la barra se conserva al pasar por esas dos secciones.
- El botón **Buscar actualización** pasa de la barra lateral a *Guía y metodología*, en el apartado *Actualización de los datos*.
- Diseño paso a paso en las secciones de análisis: una frase sobre lo que muestra cada sección; un solo recuadro **Ajustes** con el delito y las opciones en horizontal; una línea que explica solo lo elegido (en lugar de una explicación bajo cada opción); el resultado de inmediato, y una indicación breve de cómo leerlo. El resultado aparece en la primera pantalla.
- *Evolución en el tiempo*: cada tipo de análisis muestra solo sus propios controles.
- *Inicio*: presentación en una frase, panorama nacional, acceso directo a cada sección y uso en tres pasos; los conceptos quedan en *Guía y metodología*.
- Barra lateral con menos texto: solo se describe la opción elegida.

## [2.4.0] - 2026-12-18

### Añadido

- Copia de respaldo de los datos procesados: el flujo diario `.github/workflows/datos.yml` la publica en el release `datos` del repositorio. La aplicación, al iniciarse sin datos (por ejemplo, al reiniciarse en Streamlit Community Cloud), parte de esa copia en unos segundos y después consulta al SESNSP; si la consulta o la descarga fallan, trabaja con la copia. La variable de entorno `INCIDENCIA_RESPALDO` cambia o desactiva la dirección de la copia.
- Aviso de fallas: si la descarga del SESNSP falla, el flujo diario termina con error (GitHub avisa por correo) y abre un *issue* con el detalle, que se cierra solo cuando la descarga vuelve a funcionar.

### Cambiado

- Cada enlace del SESNSP se descarga con dos formas alternativas; si una devuelve una página web en lugar del archivo, se prueba la siguiente. El mensaje de error enumera las formas probadas.
- Los datos no se reemplazan por otros que cubren un periodo menor (por ejemplo, si el SESNSP retira o renombra uno de sus archivos).
- Si falla una actualización automática, la aplicación indica con qué datos continúa, sin mostrar el detalle técnico a quien la consulta; el detalle queda en el aviso del flujo diario.

## [2.3.1] - 2026-12-18

### Corregido

- Descarga de los datos de noviembre 2026: el SESNSP publicó el archivo de 2026 con un enlace del explorador de OneDrive (`…/onedrive.aspx?id=…&share=…`), que devolvía una página web en lugar del archivo. Ese tipo de enlace ahora se descarga con el token de invitado (`…/_layouts/15/download.aspx?share=…`).

## [2.3.0] - 2026-12-18

### Cambiado

- El filtro de delito sale de la barra lateral y se muestra en un recuadro **Delito** al inicio de cada sección de análisis (*Comparar lugares*, *Evolución en el tiempo*, *Tipos de delito* y *Delitos al alza*), con el ancho necesario para leer los nombres completos. *Inicio* y *Guía y metodología*, que no lo usan, ya no lo muestran. La elección se conserva al cambiar de sección.
- El filtro de delito solo ofrece las categorías vigentes, sin anotaciones entre paréntesis.
- Homologación de categorías entre metodologías (`incidencia/catalogos/homologacion_delitos.csv`): *Violación simple* y *Violación equiparada*, las modalidades de *Secuestro*, *Robo de vehículo automotor* y *Robo de maquinaria* se unen a su equivalente de 2026, por lo que sus series son continuas.

### Corregido

- Las categorías que se registran a partir de 2026 (por ejemplo, *Tortura*) ya no aparecen en cero antes de ese año: esos meses quedan sin cifra, y se indica en el recuadro **Delito**.
- *Tipos de delito* y *Delitos al alza* ya no calculan cambios porcentuales de categorías que existen en una sola de las dos metodologías dentro de los periodos comparados.
- *Tipos de delito*: la gráfica de barras muestra el nombre de todos los delitos, la tabla muestra los nombres completos y se explica qué categorías pertenecen a la clasificación anterior (por ejemplo, «Extorsión», que desde 2026 se desagrega). La lista *Delitos a graficar* ocupa todo el ancho para que se vean todos los delitos elegidos.
- Las gráficas de periodos cortos ya no repiten el mismo mes en el eje horizontal.

## [2.2.0] - 2026-12-18

### Cambiado

- Nivel Municipios: se elige el estado y su metrópoli más poblada se elige automáticamente, con sus municipios seleccionados y el total de la metrópoli como referencia; se puede cambiar a otra metrópoli del estado o a «Ninguna» (total del estado). Mismo comportamiento en los 32 estados.
- La referencia de una metrópoli se identifica por su tipo (por ejemplo, «Total zona metropolitana de Guadalajara») para no confundirla con el municipio o el estado del mismo nombre.
- *Tendencia y estacionalidad* y *Tipos de delito* inician con la referencia en lugar del primer lugar elegido.
- En *Evolución*, el tipo de gráfica inicial depende de cuántos lugares hay elegidos (mapa de calor si son más de 8) y se recuerda por cada grupo de lugares.
- La casilla de la referencia dice «Incluir la referencia» y la explicación indica la unidad de referencia.
- Redacción formal e impersonal en toda la interfaz y en la documentación pública: se sustituyen construcciones coloquiales («sirve para saber», «unos cuantos», «cuando alguien…») por expresiones técnicas («permite identificar», «un número reducido», «durante el uso…»).

### Corregido

- Concordancia de género en el nivel Zonas metropolitanas («todas las zonas metropolitanas», «una zona metropolitana»).
- El mapa de calor muestra el nombre de todas las filas y su altura incluye las etiquetas y la leyenda.
- La leyenda de las gráficas de líneas muestra todas las series (antes resumía «…N entries») y la gráfica no se reduce cuando hay muchas.
- El nombre de la metrópoli ya no se recorta en la barra lateral ni la columna *Lugar* en *Delitos al alza*.
- Se explica el cambio porcentual vacío de los delitos que solo existen en la metodología 2026.

### Eliminado

- Agrupación particular *Guadalajara (AMG, 10 municipios)*: solo se usan las 92 metrópolis oficiales, igual para todos los estados.

## [2.1.0] - 2026-12-18

### Cambiado

- Menú de secciones en la parte superior; la barra lateral queda solo para los filtros, numerados en tres pasos.
- Cada sección inicia con una explicación sencilla de lo que muestra y para qué sirve, seguida de un resumen de los filtros activos.
- Las opciones de cada sección se agrupan en un recuadro **Opciones** y cada una tiene debajo una descripción visible; las listas de opciones (nivel, tipo de metrópoli, indicador, tipo de gráfica, nivel de detalle) muestran la descripción de cada alternativa.
- Recuadro **Lectura de los resultados** después de cada gráfica y explicación de las columnas de cada tabla.
- La página de inicio presenta las secciones en tarjetas con enlace, el uso en tres pasos y un ejemplo.
- *Comparar* se llama ahora *Comparar lugares*.
- Cifras con separador de miles en las tablas y todos los nombres visibles en las gráficas de barras.
- Las gráficas de municipios sin población (sin tasa) muestran el número de delitos.
- La línea de referencia (total nacional, estatal o metropolitano) pasa de negro a rosa y es más gruesa, para que se vea con el tema claro y con el oscuro; las cifras junto a las barras usan un gris legible en ambos.

## [2.0.0] - 2026-12-17

### Agregado

- Cobertura nacional: 32 entidades federativas, 92 metrópolis oficiales (*Metrópolis de México 2020*) y todos los municipios del país.
- Descarga, procesamiento y actualización automáticos de los datos del SESNSP y de CONAPO, sin archivos manuales. Revisión de datos nuevos cada 6 horas y botón **Buscar actualización**.
- Lectura del archivo histórico comprimido con Deflate64 y unión de la serie 2015-2025 con la serie 2026 del Registro Nacional de Incidencia Delictiva (RNID), con el cambio señalado en las gráficas.
- Niveles de análisis: estados, zonas metropolitanas y municipios (por estado o por zona metropolitana, con el total de la zona como referencia).
- Botones de selección **Todos**, **Top 10** y **Ninguno**.
- Secciones: Inicio, Comparar, Evolución en el tiempo, Tipos de delito, Delitos al alza y Guía y metodología.
- Guía de lectura visible en cada sección y tablas descargables en CSV.
- Línea de comandos `python -m incidencia` (`--forzar`, `--revisar`, `--local`, `--poblacion`, `--metropolis`).
- Pruebas automáticas con datos sintéticos y GitHub Actions.
- Documentación: metodología, arquitectura y guía para contribuir.

### Cambiado

- Estructura de paquete (`incidencia/`) con punto de entrada `app.py`.
- Jalisco deja de ser la opción predeterminada; la aplicación inicia en el nivel nacional por estados.
- La zona metropolitana oficial de Guadalajara tiene 7 municipios; la definición estatal de 10 municipios se conserva como agrupación adicional.
- Interfaz con lenguaje formal y sin secciones desplegables.

### Eliminado

- Registros *No especificado* y *Otros municipios* de las comparaciones (se informa su porcentaje en la guía).
- Archivos de la versión anterior: datos en pickle, Pipfile, cuaderno de análisis, reporte PDF y tablas exportadas de la ZMG. Siguen disponibles en el historial de git.

### Corregido

- El total de la ZMG omitía Acatlán de Juárez.

## [1.0.0] - 2022

- Versión inicial: tablero de la tasa delictiva de la Zona Metropolitana de Guadalajara con datos del SESNSP descargados manualmente.
