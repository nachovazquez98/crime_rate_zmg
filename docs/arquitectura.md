# Arquitectura

Guía técnica para entender y modificar la aplicación.

## Flujo de datos

```mermaid
flowchart LR
    A[Página de datos abiertos del SESNSP] -->|enlaces vigentes| B[descarga.py]
    C[CONAPO: proyecciones municipales] --> B
    B -->|parquet + metadata.json| D[(data/)]
    E[catalogos/metropolis_2020.csv] --> F
    D --> F[procesamiento.py<br/>cargar_datos]
    F --> H[paginas/*.py]
    G[lugares.py<br/>Contexto] --> H
    I[componentes.py] --> H
    J[catalogos/mapas/*.json.gz<br/>INEGI] --> K[geografia.py]
    K --> H
    L[enlace.py<br/>dirección de la página] <--> G
```

1. `descarga.py` encuentra los archivos vigentes del SESNSP, los descarga, los convierte a formato largo y guarda los resultados en `data/`. También descarga la población de CONAPO cuando no existe o cuando se fuerza la descarga.
2. `procesamiento.cargar_datos` lee `data/`, excluye los registros sin municipio especificado, interpola la población mensual y carga el catálogo de metrópolis. El resultado (`Datos`) se guarda en caché con `st.cache_resource` y se renueva cuando cambia la marca de descarga.
3. Cada página recibe `Datos` y usa las funciones de `procesamiento` y `componentes`. La aplicación no tiene barra lateral: cada sección de análisis dibuja al inicio el recuadro **1. Lugares** con `lugares.recuadro_lugares(d, uso)`, que devuelve un `Contexto` con el nivel de análisis, las unidades, la referencia y la selección (o `None` mientras falte elegir el estado en el nivel Municipios). `uso` indica qué controles de lugares necesita la sección: `RESALTAR` (*Comparar lugares*), `GRAFICAR` (*Evolución en el tiempo* y *Tipos de delito*: la lista de lugares de las gráficas), `REVISAR` (*Delitos al alza*: todos los lugares o una selección) o `MAPA` (*Mapa*: todos los lugares del nivel, sin lista; en Municipios, solo el estado). En el nivel *Lista de lugares* (`procesamiento.LISTA`), el recuadro muestra el estado, el lugar y el botón **Agregar** en todas las secciones; los lugares se identifican con claves de cualquier nivel (ver *Lugares de cualquier nivel*) y la referencia es el total nacional. *Perfil de un lugar* no usa este recuadro: dibuja su propio recuadro **1. Lugar** (estado y lugar) y arma un `Contexto` con un solo lugar.
4. Después, las secciones abren el recuadro **2. Ajustes** (`componentes.panel_opciones`) y llaman primero a `componentes.filtro_delito`, que muestra en una fila el tipo, el subtipo y la modalidad (estos dos solo si el delito elegido los tiene), ordenados con `procesamiento.opciones_delito` del más al menos frecuente en el país en los últimos 12 meses, y devuelve el `Contexto` con el filtro de delito (`ids`, `delito`, `nivel_delito`). `procesamiento.nivel_desglose` deduce de ese filtro el nivel en que se dividen los delitos elegidos (por ejemplo, los subtipos de *Robo*), por lo que las secciones no piden un nivel de detalle. Las opciones no llevan una explicación cada una: `componentes.resumen_ajustes` escribe al final del recuadro una línea que explica solo lo elegido. Sus claves empiezan con `p_`, por lo que la elección se conserva al cambiar de sección.
5. `app.py` registra la sección que se va a dibujar (`enlace.elegir_seccion`) y, al terminar, `enlace.guardar` escribe lo elegido en la dirección de la página (`st.query_params`). Al abrir una dirección en una sesión nueva, `enlace.restaurar` (una vez por sesión, antes de `conservar_widgets`) vuelve a elegir los mismos lugares y delito, e ignora los valores que ya no existen. Cada sección lleva en la dirección solo lo que usa: Inicio y la Guía, nada; el Perfil, su lugar y el delito; *Evolución en el tiempo*, además, la lista de *Comparar delitos*. `enlace.mostrar_enlace`, al final de cada sección, muestra la dirección completa para copiarla.

## Módulos

| Módulo | Responsabilidad |
|---|---|
| `app.py` (raíz) | Configura la página de Streamlit y llama a `incidencia.app.main` |
| `incidencia/app.py` | Descarga inicial, actualización automática, carga de datos y navegación con menú superior (`st.navigation(position="top")`) |
| `incidencia/lugares.py` | Recuadro **1. Lugares** de las secciones de análisis (nivel, estado, metrópoli, lugares y lista de lugares) y conservación de lo elegido al cambiar de sección |
| `incidencia/enlace.py` | Consulta en la dirección de la página: parámetros de cada sección, restauración al abrir una dirección guardada y enlace para copiar |
| `incidencia/descarga.py` | Descarga, lectura (incluido Deflate64), validación y guardado atómico; línea de comandos (`python -m incidencia`) |
| `incidencia/procesamiento.py` | Clases `Datos`, `Unidad` y `Contexto`; claves de lugares de cualquier nivel; series, tasas, clasificaciones, posiciones por año, periodos (incluido el acumulado del año), composición y tendencias |
| `incidencia/componentes.py` | Gráficas (Altair y Matplotlib, incluidos los mapas de calor), métricas, selectores, encabezados de sección, panel de opciones, explicaciones visibles y tablas descargables |
| `incidencia/geografia.py` | Límites de estados y municipios (`catalogos/mapas/`), punto interior de cada municipio y mapas de la sección *Mapa*: áreas coloreadas (`coropletas`), círculos por metrópoli (`circulos`) y lugares de una lista (`lugares_mixtos`), dibujados con `mostrar` |
| `incidencia/paginas/` | `inicio`, `perfil`, `mapa`, `comparar`, `evolucion`, `delitos`, `alza` y `guia`; cada una expone `pagina(...)` |
| `herramientas/generar_mapas.py` | Regenera `catalogos/mapas/` desde el servicio web del INEGI (no se usa al ejecutar la aplicación) |

## Datos procesados (`data/`)

| Archivo | Columnas |
|---|---|
| `delitos.parquet` | `fecha`, `cve_mun`, `id_delito`, `delitos` (solo valores mayores que cero) |
| `catalogo_delitos.parquet` | `id_delito`, `bien_juridico`, `tipo`, `subtipo`, `modalidad`, `en_anterior`, `en_rnid` |
| `municipios.parquet` | `cve_mun`, `cve_ent`, `entidad`, `municipio` |
| `poblacion.parquet` | `cve_mun`, `anio`, `poblacion` |
| `metadata.json` | Archivos usados, primer y último mes, fecha del cambio de metodología, fecha de descarga |

Los archivos se escriben primero con extensión `.tmp` y se reemplazan al final; `metadata.json` se escribe en último lugar y marca los datos como completos. Una descarga interrumpida no deja datos a medias. La carpeta puede cambiarse con la variable de entorno `INCIDENCIA_DATOS`.

## Unidades

Una `Unidad` es un nombre y una tupla de claves municipales (`cves`). Un estado, una metrópoli y un municipio se representan igual, por lo que las mismas funciones sirven para todos los niveles. Las series se calculan con una matriz nacional mes × municipio (en caché por filtro de delito) multiplicada por una matriz de pertenencia.

Solo se usan las 92 metrópolis oficiales, sin agrupaciones particulares de un estado, para que todos los estados se comporten igual. `procesamiento.metropolis_del_estado` las ordena por población dentro del estado; el recuadro **1. Lugares** elige la primera al seleccionar un estado en el nivel Municipios.

### Lugares de cualquier nivel

La lista de lugares, el perfil y la dirección de la página identifican cada lugar con una clave de texto: `e:14` (estado), `m:14120` (municipio), `z:Guadalajara` (metrópoli) y `nacional`. `procesamiento.unidad_por_clave` devuelve la `Unidad` (o `None` si la clave no existe en los datos), con nombres que no se repiten entre niveles: «Jalisco», «Zapopan (Jalisco)» y «Zona metropolitana de Guadalajara». `lugares_del_estado` da las claves de un estado en el orden de los selectores: el estado completo, sus metrópolis de la más a la menos poblada y sus municipios en orden alfabético.

## Estado de los controles

- Los valores iniciales se asignan con `componentes.inicial(clave, valor)` en lugar del argumento `value`, para evitar advertencias de Streamlit cuando el valor también se modifica desde `st.session_state`.
- Las claves de los controles de las páginas empiezan con `p_`; las de los lugares son `nivel`, `metro_tipo`, `metro_estado`, `mun_estado`, `mun_metro_<estado>`, `lista_estado`, `lista_lugar` y `sel_<contexto>` (`sel_lista` en la lista de lugares). `lugares.conservar_widgets` las vuelve a asignar en cada ejecución para que se conserven al cambiar de sección, incluso en las secciones que no muestran ese control (por ejemplo, la lista de lugares en *Tipos de delito*).
- Cuando las opciones de un control dependen de la selección (por ejemplo, el subtipo según el tipo de delito), se verifica que el valor guardado siga siendo válido antes de dibujar el control.
- Las opciones «Todos los delitos», «Todos los subtipos» y «Todas las modalidades» son textos y no `None`: Streamlit interpreta `None` como «sin elegir» y mostraría un texto genérico en inglés al volver a la sección.
- Los botones **Todos**, **10 más poblados**, **Ninguno** y **Quitar todos** usan `on_click=componentes.poner`; **Agregar** (lista de lugares) y **Agregar delito** (*Comparar delitos*) agregan a la lista en su función `on_click`, antes de dibujar la lista.

## Actualización

- `procesamiento.revisar_actualizacion_automatica` compara, cada 6 horas como máximo, los nombres de los archivos publicados con los registrados en `metadata.json`. Si son distintos, descarga los datos nuevos.
- `procesamiento.descargar_desde_app` muestra el avance y usa un candado para que dos sesiones no descarguen al mismo tiempo.
- Si la descarga falla, la aplicación conserva los datos anteriores e informa del error.
- Sin datos (por ejemplo, al reiniciarse en Streamlit Community Cloud), `descarga.actualizar_datos` primero llama a `restaurar_respaldo`, que obtiene la copia de los datos procesados del release `datos` (`URL_RESPALDO`, variable de entorno `INCIDENCIA_RESPALDO`) y la valida (esquema, número de filas, catálogo completo) antes de usarla. Después consulta al SESNSP. Si esa consulta falla, `descargar_desde_app` continúa con la copia.
- `descarga._urls_descarga` genera, para cada enlace del SESNSP, las formas de descarga directa en orden de preferencia; `descargar` prueba cada una y descarta las respuestas que son páginas web.
- `descarga._validar_cobertura` impide reemplazar los datos por otros que cubren un periodo menor.
- El flujo `.github/workflows/datos.yml` se ejecuta cada día: actualiza la copia del release `datos` cuando hay datos nuevos y, si la descarga falla, termina con error y abre un *issue*, que se cierra solo en la siguiente ejecución correcta.
- Con cada publicación nueva, el flujo ejecuta `python -m incidencia --registrar docs/actualizaciones.md` (`descarga.registrar_actualizacion`), que agrega una fila al registro si los nombres de los archivos aún no aparecen, y sube el cambio a `main`. Estos commits mensuales evitan que GitHub desactive el flujo programado por falta de actividad. Si el commit no puede subirse, el paso no marca falla y la ejecución siguiente lo intenta de nuevo.

## Compatibilidad

La aplicación se prueba con Python 3.10 y 3.12, y con Streamlit 1.50 o posterior. Para mantener la compatibilidad:

- No pasar `width=` a `st.altair_chart` (no existe en Streamlit 1.50).
- Convertir explícitamente a `float64` las columnas que mezclan población y valores faltantes (pandas 3 es más estricto con los tipos).
- Un `select_slider` de rango requiere el argumento `value`; su elección se guarda en una clave aparte.
- Mapas: Streamlit 1.50 convierte a Arrow los datos del nivel superior de una gráfica, lo que descompone la geometría GeoJSON (las versiones recientes la detectan y la dejan intacta). `geografia.mostrar` pasa esos datos a las capas, que Streamlit envía sin cambios. Los anillos de los polígonos deben ir en el sentido que espera d3 (exterior en el de las manecillas del reloj); `herramientas/generar_mapas.py` los orienta.
- En `AppTest`, las gráficas de Altair son elementos `arrow_vega_lite_chart` en Streamlit 1.50 y `vega_lite_chart` en versiones recientes.
- Streamlit no informa el ancho de la pantalla; `componentes.es_movil` usa el navegador (`st.context.headers`) para ajustar en teléfonos la altura de los mapas y las etiquetas del mapa de calor.

## Pruebas

`tests/sinteticos.py` genera archivos con el mismo formato que los del SESNSP (histórico en Windows-1252 y RNID en UTF-8 con BOM) y la tabla de CONAPO, con municipios reales y cifras aleatorias. `tests/conftest.py` los procesa con el mismo flujo que usa la aplicación en una carpeta temporal, sin internet.

- `test_descarga.py`: lectura de archivos, codificaciones, último mes publicado, unión de series, catálogo de metodologías, búsqueda de enlaces, formas de descarga directa (incluido el reintento cuando el servidor devuelve una página web), copia de respaldo, validación del periodo cubierto y registro de actualizaciones.
- `test_procesamiento.py`: exclusiones, sumas por unidad, tasas, metrópolis, periodos incompletos y acumulado del año, tablas, orden de las opciones del filtro de delito, nivel de desglose, claves de lugares, posiciones por año y meses fuera de lo habitual.
- `test_geografia.py`: límites completos de los 32 estados y 2,478 municipios, puntos interiores y orientación de los anillos.
- `test_app.py`: la aplicación completa con `streamlit.testing.v1.AppTest` en todos los niveles y secciones, incluidos los mapas de cada nivel, la comparación de varios lugares en *Tipos de delito*, la lista de lugares, las vistas de *Evolución en el tiempo*, el perfil y la dirección de la página (`at.query_params`).

Las páginas se registran con `st.Page(url_path=...)`; para cambiar de sección en `AppTest` se asigna el hash del `url_path` (ver `tests/test_app.py`).

## Agregar una sección

1. Crear `incidencia/paginas/nueva.py` con una función `pagina(d)`.
2. Registrarla en el diccionario `paginas` de `incidencia/app.py` con `st.Page(..., url_path="nueva")`.
3. Iniciar con `componentes.encabezado(titulo, descripcion)` y `ctx = lugares.recuadro_lugares(d, uso)` (terminar si devuelve `None`); agrupar el delito y las opciones en `with componentes.panel_opciones():`, con `componentes.filtro_delito` primero y `componentes.resumen_ajustes(...)` al final; después de cada gráfica, agregar `componentes.nota_lectura(...)`. Terminar con `enlace.mostrar_enlace()`; si la sección usa controles propios que deban ir en la dirección, agregarlos en `enlace.parametros` y `enlace.restaurar`.
4. Agregar su tarjeta en `SECCIONES` de `incidencia/paginas/inicio.py` (qué muestra y el texto del botón) y, si corresponde, una función `_dato_<clave>` que devuelva el dato actual del país; `datos_destacados` lo calcula una vez por publicación de los datos.
5. Agregar el `url_path` a `PAGINAS` (y a `ANALISIS` si usa el filtro de delito) en `tests/test_app.py`.
