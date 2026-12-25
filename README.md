# Incidencia delictiva en México

[![Aplicación](https://img.shields.io/badge/aplicaci%C3%B3n-abrir-FF4B4B?logo=streamlit&logoColor=white)](https://crime-rate-mexico.streamlit.app/)
[![Pruebas](https://github.com/nachovazquez98/crime_rate_zmg/actions/workflows/ci.yml/badge.svg)](https://github.com/nachovazquez98/crime_rate_zmg/actions/workflows/ci.yml)
[![Licencia: GPL v3](https://img.shields.io/badge/licencia-GPLv3-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)

Aplicación web para consultar y comparar la **incidencia delictiva del fuero común** de las 32 entidades federativas, las 92 metrópolis oficiales (zonas metropolitanas, metrópolis municipales y zonas conurbadas) y los más de 2,400 municipios de México, desde enero de 2015.

Utiliza los datos abiertos del Secretariado Ejecutivo del Sistema Nacional de Seguridad Pública (SESNSP) y la población municipal del Consejo Nacional de Población (CONAPO). La aplicación descarga, procesa y actualiza los datos de forma automática; no es necesario descargar archivos manualmente.

**Aplicación pública:** [crime-rate-mexico.streamlit.app](https://crime-rate-mexico.streamlit.app/)

## Características

- **Cuatro niveles de análisis.** Estados, zonas metropolitanas (delimitación oficial *Metrópolis de México 2020*), municipios y una lista de lugares. En municipios se elige un estado y su metrópoli más poblada se elige automáticamente: sus municipios quedan seleccionados y el total de la metrópoli es la referencia de comparación. La *Lista de lugares* combina estados, zonas metropolitanas y municipios de cualquier estado (se elige el estado y el lugar, y se pulsa **Agregar**). El comportamiento es el mismo en los 32 estados.
- **Comparación con una referencia.** Cada gráfica incluye el total nacional, estatal o metropolitano, según el nivel elegido; en las gráficas de barras es una barra rosa más, en su lugar de la clasificación, y en las de líneas, una línea rosa punteada.
- **Perfil de un lugar.** Un estado, una zona metropolitana o un municipio en una sola página: tasa frente a su zona metropolitana (en un municipio), su estado y el país, posición entre los lugares de su nivel, delitos más frecuentes, delitos con mayor aumento, evolución de los últimos tres años, posición año por año y lugares de población similar.
- **Varios delitos en un lugar.** La vista *Comparar delitos* de *Evolución en el tiempo* muestra hasta 10 delitos en el mismo lugar y cada delito en cada lugar elegido.
- **Análisis adicionales.** Índice con el primer periodo igual a 100, posición en la clasificación de cada año, calendario por año y mes, meses fuera de lo habitual, periodo acumulado del año (enero al último mes publicado frente a los mismos meses del año anterior), concentración de los delitos y agrupación por bien jurídico afectado.
- **Consultas guardadas en la dirección.** La dirección de la página conserva los lugares y el delito elegidos; al final de cada sección aparece para copiarla, guardarla en favoritos o compartirla.
- **Mapas.** Tasa, número de delitos o cambio anual de cada estado, de los municipios de un estado o de las metrópolis, con los límites del Marco Geoestadístico del INEGI.
- **Comparación del mismo delito entre varios lugares.** Varios estados, metrópolis o municipios a la vez, con un mapa de calor de las subcategorías del delito en cada lugar.
- **Selección rápida.** Botones **Todos**, **10 más poblados** y **Ninguno**.
- **Filtro de delitos.** Tipo, subtipo y modalidad en una sola fila, al inicio del recuadro **2. Ajustes** de cada sección de análisis, ordenados del más al menos frecuente en el país y con búsqueda al escribir; el subtipo y la modalidad aparecen solo cuando el delito elegido los tiene. La elección se conserva al cambiar de sección. Solo ofrece las categorías vigentes: las de la metodología anterior se unen a su equivalente de 2026, de modo que cada serie es continua.
- **Tasas por cada 100 mil habitantes**, calculadas con la población mensual interpolada de CONAPO.
- **Unión de metodologías.** Integra la serie histórica 2015-2025 y la serie 2026 del Registro Nacional de Incidencia Delictiva (RNID), y señala el cambio en las gráficas.
- **Diseño paso a paso.** Cada sección de análisis sigue el mismo orden: una frase sobre lo que muestra, el recuadro **1. Lugares**, el recuadro **2. Ajustes** con una línea que explica solo lo elegido, el resultado y una indicación breve de cómo leerlo. Sin ventanas ocultas: toda la información está a la vista, pero no toda a la vez. Las tablas se descargan en formato CSV.
- **Actualización automática.** El SESNSP publica cifras nuevas cada mes; una tarea diaria de GitHub Actions y la propia aplicación (como máximo cada 6 horas, mientras recibe visitas) verifican si hay datos nuevos y los descargan sin intervención (detalle en la [metodología](docs/metodologia.md#2-fuentes)).

## Secciones de la aplicación

El menú superior cambia de sección; la aplicación no tiene barra lateral. Cada sección de análisis inicia con dos recuadros: **1. Lugares** (nivel de análisis y lugares, solo con los controles que la sección utiliza) y **2. Ajustes** (delito y opciones de la sección). Lo elegido se conserva al cambiar de sección.

| Sección | Contenido |
|---|---|
| Inicio | Una tarjeta por sección de análisis (qué muestra, un dato actual del país y un botón para abrirla), panorama nacional e instrucciones de uso |
| Perfil de un lugar | Las cifras principales de un estado, una zona metropolitana, un municipio o el país, con su propio recuadro **1. Lugar** (estado y lugar) |
| Mapa | Tasa, número de delitos o cambio anual en el mapa: áreas por estado o por municipio de un estado, círculos por metrópoli (tamaño según la población) o los lugares de una lista |
| Comparar lugares | Clasificación de todos los lugares del nivel elegido por tasa, número de delitos o cambio porcentual, y concentración de los delitos |
| Evolución en el tiempo | Series mensuales, trimestrales, semestrales o anuales de varios lugares o de varios delitos; posición en la clasificación; tendencia, estacionalidad, calendario y meses fuera de lo habitual; aportación de cada lugar al total |
| Tipos de delito | Un delito comparado entre varios lugares (barras) y cada una de sus subcategorías, o cada bien jurídico afectado, en cada lugar (mapa de calor), por tasa, número o cambio anual |
| Delitos al alza | Delitos con mayor aumento en los meses recientes frente al periodo inmediato anterior |
| Guía y metodología | Fuentes, definiciones, criterios de cálculo y limitaciones |

## Instalación y ejecución local

Requisitos: Python 3.10 o posterior.

```bash
git clone https://github.com/nachovazquez98/crime_rate_zmg.git
cd crime_rate_zmg
python -m venv .venv
source .venv/bin/activate          # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

En la primera ejecución, la aplicación obtiene la copia de los datos ya procesados que publica este repositorio (alrededor de 6 MB; unos segundos), la guarda en la carpeta `data/` y verifica si el SESNSP publicó cifras posteriores; en ese caso, las descarga y procesa (alrededor de 180 MB; aproximadamente un minuto). Las ejecuciones posteriores abren de inmediato.

## Publicación en Streamlit Community Cloud

1. Subir el repositorio a GitHub (la rama que se desea publicar debe existir en GitHub).
2. Entrar a [share.streamlit.io](https://share.streamlit.io) con la cuenta de GitHub y elegir **Create app** › **Deploy a public app from GitHub**.
3. Indicar el repositorio, la rama y el archivo principal **`app.py`**. En *Advanced settings* se recomienda Python 3.12.
4. Elegir **Deploy**. La primera visita prepara los datos (unos segundos a partir de la copia de respaldo); después, la aplicación responde de inmediato.

La aplicación pública de este repositorio está en [crime-rate-mexico.streamlit.app](https://crime-rate-mexico.streamlit.app/).

Streamlit Community Cloud no conserva archivos al reiniciarse la aplicación o al entrar en reposo; en ese caso, los datos se obtienen de nuevo de la copia de respaldo en la siguiente visita.

## Copia de respaldo y aviso de fallas

El SESNSP cambia cada mes los enlaces de sus archivos y, en ocasiones, su formato. Para que un cambio de este tipo no deje la aplicación sin datos, el flujo [`.github/workflows/datos.yml`](.github/workflows/datos.yml) se ejecuta todos los días en GitHub Actions:

- Descarga y procesa los datos del SESNSP cuando hay una publicación nueva y publica la copia de los datos procesados en el release [`datos`](https://github.com/nachovazquez98/crime_rate_zmg/releases/tag/datos) del repositorio.
- La aplicación, al iniciarse sin datos, parte de esa copia y después consulta al SESNSP. Si la consulta o la descarga fallan, trabaja con la copia.
- Si la descarga falla, el flujo termina con error, GitHub envía un correo a la persona responsable del repositorio y se abre un *issue* con el detalle («Falla en la actualización automática de los datos»). El *issue* se cierra solo cuando una ejecución posterior termina bien.
- Cada vez que incorpora una publicación nueva del SESNSP, agrega una fila al [registro de actualizaciones](docs/actualizaciones.md) y la sube a `main` (un commit al mes).
- El flujo puede ejecutarse en cualquier momento desde la pestaña **Actions** › **Datos** › **Run workflow**.

Los avisos por correo dependen de la configuración de notificaciones de GitHub (*Settings* › *Notifications* › *Actions*). GitHub desactiva los flujos programados de un repositorio público sin actividad durante 60 días; los commits mensuales del registro de actualizaciones lo evitan. Si el flujo llegara a desactivarse (por ejemplo, porque el SESNSP no publica datos durante dos meses), GitHub avisa por correo antes de hacerlo y se reactiva desde la pestaña **Actions**.

En una copia (*fork*) del repositorio, la variable de entorno `INCIDENCIA_RESPALDO` indica la dirección de la copia de respaldo; vacía, la desactiva.

## Actualización de datos desde la terminal

```bash
python -m incidencia               # descarga solo si el SESNSP publicó datos nuevos
python -m incidencia --forzar      # vuelve a descargar y procesar todo
python -m incidencia --revisar     # solo indica si hay una versión nueva
python -m incidencia --local archivo1.zip archivo2.zip   # procesa archivos del SESNSP ya descargados
python -m incidencia --metropolis  # regenera el catálogo de metrópolis desde datos.gob.mx
python -m incidencia --registrar docs/actualizaciones.md   # agrega la publicación actual al registro
```

Estos comandos permiten programar la actualización en un servidor (por ejemplo, con `cron`). La variable de entorno `INCIDENCIA_DATOS` cambia la carpeta donde se guardan los datos procesados (por omisión, `data/`).

## Estructura del proyecto

```
├── app.py                     Punto de entrada de Streamlit
├── incidencia/                Paquete de la aplicación
│   ├── descarga.py            Descarga y lectura de SESNSP, CONAPO y metrópolis; línea de comandos
│   ├── procesamiento.py       Carga de datos, unidades de análisis, series, tasas y tablas
│   ├── componentes.py         Gráficas, controles y textos compartidos
│   ├── lugares.py             Recuadro «1. Lugares»: nivel de análisis y selección de lugares
│   ├── enlace.py              Consulta en la dirección de la página: la guarda y la restaura
│   ├── geografia.py           Límites de estados y municipios y mapas de la sección Mapa
│   ├── app.py                 Navegación entre secciones
│   ├── paginas/               Una función `pagina` por sección
│   └── catalogos/
│       ├── metropolis_2020.csv   Delimitación Metrópolis de México 2020
│       └── mapas/                Límites simplificados del INEGI (estados y municipios, GeoJSON comprimido)
├── herramientas/
│   └── generar_mapas.py       Regenera los límites desde el servicio del INEGI
├── tests/                     Pruebas automáticas con datos sintéticos (sin internet)
├── docs/                      Metodología, arquitectura y registro de actualizaciones de los datos
├── requirements.txt           Dependencias
└── pyproject.toml             Metadatos del paquete y configuración de herramientas
```

## Límites geográficos

Los archivos de `incidencia/catalogos/mapas/` se generan con [`herramientas/generar_mapas.py`](herramientas/generar_mapas.py), que descarga los municipios de los 32 estados del servicio web del INEGI y los simplifica con [mapshaper](https://github.com/mbloch/mapshaper) (requiere Node.js). Solo es necesario volver a ejecutarlo si el INEGI publica una nueva versión del Marco Geoestadístico:

```bash
python herramientas/generar_mapas.py
```

## Pruebas

```bash
pip install -r requirements.txt pytest ruff
pytest              # 106 pruebas; generan datos sintéticos y no requieren internet
ruff check .
```

Las pruebas también se ejecutan en GitHub Actions con Python 3.10 y 3.12 en cada cambio.

## Documentación

- [Metodología](docs/metodologia.md): fuentes, definiciones, cálculos, criterios y limitaciones.
- [Arquitectura](docs/arquitectura.md): flujo de datos, formato de los archivos procesados y guía para modificar la aplicación.
- [Guía para contribuir](CONTRIBUTING.md) y [registro de cambios](CHANGELOG.md).

## Fuentes de datos

- **Delitos:** [Datos abiertos de incidencia delictiva del SESNSP](https://www.gob.mx/sesnsp/acciones-y-programas/datos-abiertos-de-incidencia-delictiva), cifras municipales del fuero común.
- **Población:** CONAPO, [Reconstrucción y proyecciones de la población de los municipios de México 1990-2040](https://www.gob.mx/conapo/documentos/reconstruccion-y-proyecciones-de-la-poblacion-de-los-municipios-de-mexico-1990-2040).
- **Zonas metropolitanas:** SEDATU, CONAPO e INEGI, [Metrópolis de México 2020](https://www.datos.gob.mx/dataset/metropolis_mexico_2020) ([documento](https://www.gob.mx/cms/uploads/sedatu/MM2020_06022024.pdf)).
- **Límites de estados y municipios:** INEGI, [Marco Geoestadístico](https://www.inegi.org.mx/temas/mg/) (diciembre de 2025), obtenidos del [servicio web de catálogos](https://www.inegi.org.mx/servicios/catalogoUnico.html) y simplificados para su visualización. Fuente: INEGI, conforme a sus [términos de libre uso](https://www.inegi.org.mx/inegi/terminos.html).

## Limitaciones principales

- Las cifras corresponden a delitos denunciados que derivaron en una carpeta de investigación. Según la [ENVIPE 2026 del INEGI](https://www.inegi.org.mx/contenidos/saladeprensa/boletines/2026/envipe/ENVIPE2026_CP.pdf), el 93.4 % de los delitos ocurridos en 2025 no se denunció o no se investigó (*cifra oculta*).
- En enero de 2026 el SESNSP adoptó la metodología RNID; algunos delitos cambiaron de denominación o se desagregaron.
- Los registros sin municipio especificado (alrededor del 0.4 % del total nacional) se excluyen.

El detalle se encuentra en la [metodología](docs/metodologia.md) y en la sección *Guía y metodología* de la aplicación.

## Contribuir

Las contribuciones son bienvenidas. La [guía para contribuir](CONTRIBUTING.md) describe cómo preparar el entorno, ejecutar las pruebas y proponer cambios. Los errores y sugerencias pueden reportarse en [Issues](https://github.com/nachovazquez98/crime_rate_zmg/issues).

## Licencia

Distribuido bajo la [Licencia Pública General de GNU, versión 3](LICENSE).

## Contacto

Para dudas, comentarios o sugerencias: ignacio.vperez@alumnos.udg.mx

## Referencias

- Instituto Nacional de Estadística y Geografía (2026). *Encuesta Nacional de Victimización y Percepción sobre Seguridad Pública (ENVIPE) 2026*. https://www.inegi.org.mx/contenidos/saladeprensa/boletines/2026/envipe/ENVIPE2026_CP.pdf
- Instituto Nacional de Estadística y Geografía. *Encuesta Nacional de Victimización de Empresas 2020*. https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/bvinegi/productos/nueva_estruc/702825197889.pdf
- SEDATU, CONAPO e INEGI (2024). *Metrópolis de México 2020*. https://www.gob.mx/cms/uploads/sedatu/MM2020_06022024.pdf
- Espinosa, A., Hernández, J., Leal, R. y Ramos, G. *Las determinantes del crimen en México*. http://www.ree.economiatec.com/A1N1/206278.pdf
- Jiménez Ornelas, R. A. *La cifra negra de la delincuencia en México: sistema de encuestas sobre victimización*. https://archivos.juridicas.unam.mx/www/bjv/libros/1/479/17.pdf
