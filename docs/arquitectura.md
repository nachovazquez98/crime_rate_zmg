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
```

1. `descarga.py` encuentra los archivos vigentes del SESNSP, los descarga, los convierte a formato largo y guarda los resultados en `data/`. También descarga la población de CONAPO cuando no existe o cuando se fuerza la descarga.
2. `procesamiento.cargar_datos` lee `data/`, excluye los registros sin municipio especificado, interpola la población mensual y carga el catálogo de metrópolis. El resultado (`Datos`) se guarda en caché con `st.cache_resource` y se renueva cuando cambia la marca de descarga.
3. Cada página recibe `Datos` y usa las funciones de `procesamiento` y `componentes`. La aplicación no tiene barra lateral: cada sección de análisis dibuja al inicio el recuadro **1. Lugares** con `lugares.recuadro_lugares(d, uso)`, que devuelve un `Contexto` con el nivel de análisis, las unidades, la referencia y la selección (o `None` mientras falte elegir el estado en el nivel Municipios). `uso` indica qué controles de lugares necesita la sección: `RESALTAR` (*Comparar lugares*), `GRAFICAR` (*Evolución en el tiempo*), `UNO` (*Tipos de delito*: un solo lugar, que queda como única selección) o `REVISAR` (*Delitos al alza*: todos los lugares o una selección).
4. Después, las secciones abren el recuadro **2. Ajustes** (`componentes.panel_opciones`) y llaman primero a `componentes.filtro_delito`, que muestra el selector de delito (el subtipo y la modalidad solo aparecen después de elegir el tipo) y devuelve el `Contexto` con el filtro de delito (`ids`, `delito`). Las opciones no llevan una explicación cada una: `componentes.resumen_ajustes` escribe al final del recuadro una línea que explica solo lo elegido. Sus claves empiezan con `p_`, por lo que la elección se conserva al cambiar de sección.

## Módulos

| Módulo | Responsabilidad |
|---|---|
| `app.py` (raíz) | Configura la página de Streamlit y llama a `incidencia.app.main` |
| `incidencia/app.py` | Descarga inicial, actualización automática, carga de datos y navegación con menú superior (`st.navigation(position="top")`) |
| `incidencia/lugares.py` | Recuadro **1. Lugares** de las secciones de análisis (nivel, estado, metrópoli y lugares) y conservación de lo elegido al cambiar de sección |
| `incidencia/descarga.py` | Descarga, lectura (incluido Deflate64), validación y guardado atómico; línea de comandos (`python -m incidencia`) |
| `incidencia/procesamiento.py` | Clases `Datos`, `Unidad` y `Contexto`; series, tasas, rankings, composición y tendencias |
| `incidencia/componentes.py` | Gráficas (Altair y Matplotlib), métricas, selectores, encabezados de sección, panel de opciones, explicaciones visibles y tablas descargables |
| `incidencia/paginas/` | `inicio`, `comparar`, `evolucion`, `delitos`, `alza` y `guia`; cada una expone `pagina(...)` |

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

## Estado de los controles

- Los valores iniciales se asignan con `componentes.inicial(clave, valor)` en lugar del argumento `value`, para evitar advertencias de Streamlit cuando el valor también se modifica desde `st.session_state`.
- Las claves de los controles de las páginas empiezan con `p_`; las de los lugares son `nivel`, `metro_tipo`, `metro_estado`, `mun_estado`, `mun_metro_<estado>` y `sel_<contexto>`. `lugares.conservar_widgets` las vuelve a asignar en cada ejecución para que se conserven al cambiar de sección, incluso en las secciones que no muestran ese control (por ejemplo, la lista de lugares en *Tipos de delito*).
- Cuando las opciones de un control dependen de la selección (por ejemplo, el lugar en *Tipos de delito*), la página verifica que el valor guardado siga siendo válido antes de dibujar el control.
- Los botones **Todos**, **Top 10** y **Ninguno** usan `on_click=componentes.poner`.

## Actualización

- `procesamiento.revisar_actualizacion_automatica` compara, cada 6 horas como máximo, los nombres de los archivos publicados con los registrados en `metadata.json`. Si son distintos, descarga los datos nuevos.
- `procesamiento.descargar_desde_app` muestra el avance y usa un candado para que dos sesiones no descarguen al mismo tiempo.
- Si la descarga falla, la aplicación conserva los datos anteriores e informa del error.
- Sin datos (por ejemplo, al reiniciarse en Streamlit Community Cloud), `descarga.actualizar_datos` primero llama a `restaurar_respaldo`, que obtiene la copia de los datos procesados del release `datos` (`URL_RESPALDO`, variable de entorno `INCIDENCIA_RESPALDO`) y la valida (esquema, número de filas, catálogo completo) antes de usarla. Después consulta al SESNSP. Si esa consulta falla, `descargar_desde_app` continúa con la copia.
- `descarga._urls_descarga` genera, para cada enlace del SESNSP, las formas de descarga directa en orden de preferencia; `descargar` prueba cada una y descarta las respuestas que son páginas web.
- `descarga._validar_cobertura` impide reemplazar los datos por otros que cubren un periodo menor.
- El flujo `.github/workflows/datos.yml` se ejecuta cada día: actualiza la copia del release `datos` cuando hay datos nuevos y, si la descarga falla, termina con error y abre un *issue*, que se cierra solo en la siguiente ejecución correcta.

## Compatibilidad

La aplicación se prueba con Python 3.10 y 3.12, y con Streamlit 1.50 o posterior. Para mantener la compatibilidad:

- No pasar `width=` a `st.altair_chart` (no existe en Streamlit 1.50).
- Convertir explícitamente a `float64` las columnas que mezclan población y valores faltantes (pandas 3 es más estricto con los tipos).
- Un `select_slider` de rango requiere el argumento `value`; su elección se guarda en una clave aparte.

## Pruebas

`tests/sinteticos.py` genera archivos con el mismo formato que los del SESNSP (histórico en Windows-1252 y RNID en UTF-8 con BOM) y la tabla de CONAPO, con municipios reales y cifras aleatorias. `tests/conftest.py` los procesa con el mismo flujo que usa la aplicación en una carpeta temporal, sin internet.

- `test_descarga.py`: lectura de archivos, codificaciones, último mes publicado, unión de series, catálogo de metodologías, búsqueda de enlaces, formas de descarga directa (incluido el reintento cuando el servidor devuelve una página web), copia de respaldo y validación del periodo cubierto.
- `test_procesamiento.py`: exclusiones, sumas por unidad, tasas, metrópolis, periodos incompletos y tablas.
- `test_app.py`: la aplicación completa con `streamlit.testing.v1.AppTest` en todos los niveles y secciones.

Las páginas se registran con `st.Page(url_path=...)`; para cambiar de sección en `AppTest` se asigna el hash del `url_path` (ver `tests/test_app.py`).

## Agregar una sección

1. Crear `incidencia/paginas/nueva.py` con una función `pagina(d)`.
2. Registrarla en el diccionario `paginas` de `incidencia/app.py` con `st.Page(..., url_path="nueva")`.
3. Iniciar con `componentes.encabezado(titulo, descripcion)` y `ctx = lugares.recuadro_lugares(d, uso)` (terminar si devuelve `None`); agrupar el delito y las opciones en `with componentes.panel_opciones():`, con `componentes.filtro_delito` primero y `componentes.resumen_ajustes(...)` al final; después de cada gráfica, agregar `componentes.nota_lectura(...)`.
4. Agregar una tarjeta en `SECCIONES` de `incidencia/paginas/inicio.py`.
5. Agregar el `url_path` a `PAGINAS` en `tests/test_app.py`.
