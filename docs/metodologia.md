# Metodología

Este documento describe el origen de los datos, las definiciones, los cálculos y los criterios que aplica la aplicación. La sección *Guía y metodología* de la aplicación presenta un resumen de este contenido con cifras actualizadas.

## 1. Contexto

El 31 de diciembre de 1994 se llevó a cabo una reforma constitucional en la que se creó un concepto nuevo y ampliado de seguridad pública. Esta dejó de ser atributo y responsabilidad exclusiva de las instituciones gubernamentales centrales para convertirse en responsabilidad de los tres órdenes de gobierno: federal, estatal y municipal. El 11 de diciembre de 1995 se publicó la Ley General que establecía las Bases de Coordinación del Sistema Nacional de Seguridad Pública. A partir de estas reformas, diversos estados de la República comenzaron a generar ordenamientos jurídicos especiales en materia de seguridad pública, así como consejos consultivos estatales y academias de policía o de cuerpos de seguridad pública.

La seguridad pública es la principal función del Estado y consiste en la protección de las personas y sus propiedades, y de las instituciones políticas, frente a las amenazas de violencia física tanto interna como transnacional, la intimidación, la corrupción o los actos de gobierno predatorios. De acuerdo con la Ley General del Sistema Nacional de Seguridad Pública, en México esta es una función a cargo de los tres órdenes de gobierno que tiene como fin salvaguardar la integridad y los derechos de las personas, así como preservar las libertades, el orden y la paz públicos.

### Medición de la criminalidad y sus sesgos

La criminalidad suele medirse dividiendo el número de delitos conocidos entre un determinado número de habitantes (usualmente 100 mil personas). El resultado representa el índice de criminalidad de una ciudad o un país. **Esta metodología es limitada, porque solo contabiliza los delitos registrados por las autoridades y deja fuera aquellos que no se denuncian.**

Otro problema es la inconsistencia de los registros: no todos los delitos denunciados se registran en las estadísticas finales, ya sea por errores de procedimiento, discrecionalidad o corrupción dentro de los sistemas de procuración y administración de justicia. Además, la información obtenida por este medio proporciona una interpretación parcial del problema delictivo, lo que dificulta el diseño de políticas de atención en la materia. Una consecuencia adicional es la erosión de la confianza entre autoridades y ciudadanos.

El miedo al delito, definido como el sentimiento de inseguridad general de la población, opera en contra de la información oficial sobre índices delictivos. La ausencia de denuncias genera la llamada *cifra negra* u *oculta* de la criminalidad. **El desconocimiento de la criminalidad real dificulta la planeación de las estrategias para combatir la delincuencia.**

## 2. Fuentes

| Fuente | Contenido | Uso en la aplicación |
|---|---|---|
| [SESNSP, datos abiertos de incidencia delictiva](https://www.gob.mx/sesnsp/acciones-y-programas/datos-abiertos-de-incidencia-delictiva) | Delitos del fuero común por municipio, mes, bien jurídico, tipo, subtipo y modalidad | Conteos de delitos |
| [CONAPO, proyecciones municipales 1990-2040](https://www.gob.mx/conapo/documentos/reconstruccion-y-proyecciones-de-la-poblacion-de-los-municipios-de-mexico-1990-2040) | Población a mitad de año por municipio, sexo y grupo de edad | Denominador de las tasas |
| [SEDATU, CONAPO e INEGI, Metrópolis de México 2020](https://www.datos.gob.mx/dataset/metropolis_mexico_2020) | 92 metrópolis y sus 421 municipios | Agrupación de municipios en metrópolis |
| [INEGI, Marco Geoestadístico (diciembre de 2025)](https://www.inegi.org.mx/temas/mg/) | Límites de los 32 estados y 2,478 municipios ([servicio web](https://www.inegi.org.mx/servicios/catalogoUnico.html)) | Mapas de la sección *Mapa* |

**Descarga automática.** El SESNSP cambia cada mes los enlaces de sus archivos, por lo que la aplicación lee la página de datos abiertos y selecciona los enlaces cuyo texto corresponde a *incidencia delictiva municipal del fuero común (delitos)* desde 2015. Se excluyen los archivos de víctimas, los tableros y los diccionarios. Los archivos se descargan desde SharePoint, se procesan y se eliminan; solo se conservan los datos procesados. El SESNSP no publica siempre el mismo tipo de enlace (enlaces para compartir o enlaces copiados del explorador de OneDrive, con token de invitado); para cada uno se prueban dos formas de descarga directa y se descarta cualquier respuesta que sea una página web en lugar del archivo. Si ninguna funciona, el flujo diario de GitHub Actions lo detecta y abre un aviso en el repositorio.

**Actualización.** El SESNSP publica cifras nuevas una vez al mes. La aplicación consulta su página con una frecuencia máxima de una vez cada 6 horas (`HORAS_ENTRE_REVISIONES` en `procesamiento.py`) y compara los nombres de los archivos publicados con los de la última descarga. Si hay archivos nuevos, los descarga y procesa (alrededor de 30 segundos) mostrando el avance; si la descarga falla, conserva los datos anteriores. Al reiniciarse la aplicación en el servidor, parte de la copia de los datos procesados que el flujo `.github/workflows/datos.yml` publica cada día en el release `datos` del repositorio y después consulta al SESNSP; si la consulta o la descarga fallan, trabaja con esa copia. Antes de reemplazar los datos se verifica que los archivos nuevos cubran al menos el mismo periodo que los actuales; si el SESNSP retira o renombra uno de sus archivos, se conservan los datos actuales. El botón **Buscar actualización** (sección *Guía y metodología*) realiza la consulta en cualquier momento, y `python -m incidencia` permite programarla desde un servidor (por ejemplo, con `cron`). Las publicaciones del SESNSP incorporadas a la copia de los datos se listan en [docs/actualizaciones.md](actualizaciones.md).

**Formatos.** El archivo histórico 2015-2025 es un CSV en codificación Windows-1252, comprimido con *Deflate64* (método que Python no lee de forma nativa; se usa el paquete `inflate64`). El archivo 2026 (metodología RNID) es un CSV en UTF-8 con BOM. La aplicación detecta la codificación y valida que el archivo tenga las 21 columnas esperadas (año, clave y nombre de entidad, clave y nombre de municipio, bien jurídico, tipo, subtipo, modalidad y los doce meses).

**Último mes publicado.** El archivo del año en curso trae en cero los meses aún no publicados. El último mes con datos se define como el último mes cuyo total nacional es mayor que cero.

**Catálogo de metrópolis.** La delimitación de 2020 no cambia hasta la siguiente publicación oficial, por lo que el catálogo se incluye en el repositorio (`incidencia/catalogos/metropolis_2020.csv`). Se regenera con `python -m incidencia --metropolis` mediante la API de datos.gob.mx.

## 3. Definiciones

- **Incidencia delictiva:** presunta ocurrencia de delitos registrados en carpetas de investigación iniciadas por las fiscalías o procuradurías de las entidades federativas.
- **Carpeta de investigación:** expediente que abre el Ministerio Público al recibir una denuncia. Una carpeta puede incluir más de un delito y más de una víctima.
- **Fuero común:** delitos que investigan las fiscalías estatales. Los delitos del fuero federal no se incluyen.
- **Clasificación del delito:** bien jurídico afectado › tipo › subtipo › modalidad. Ejemplo: *El patrimonio* › *Robo* › *Robo de vehículo automotor* › *Con violencia*.
- **Metrópoli** (Metrópolis de México 2020): conjunto de municipios con 50 mil habitantes o más y alta integración física o funcional. Tipos:
  - *Zona metropolitana* (48): varios municipios que suman 200 mil habitantes o más, en torno a una localidad de al menos 100 mil.
  - *Metrópoli municipal* (22): un municipio de 300 mil habitantes o más que no forma parte de una zona metropolitana.
  - *Zona conurbada* (22): municipios integrados en torno a una localidad de 50 mil a 100 mil habitantes.

## 4. Unidades de análisis

Todos los cálculos se realizan sobre *unidades*: conjuntos de municipios que se suman.

| Nivel | Unidades | Referencia |
|---|---|---|
| Estados | 32 entidades federativas | Nacional |
| Zonas metropolitanas | 92 metrópolis oficiales | Nacional |
| Municipios (con metrópoli) | Municipios de la entidad elegida; se seleccionan los de la metrópoli elegida | Total de la metrópoli |
| Municipios (opción «Ninguna») | Municipios de la entidad elegida | Total del estado |
| Lista de lugares | Estados, metrópolis y municipios de cualquier estado, elegidos uno por uno | Nacional |

En la *Lista de lugares*, un estado y uno de sus municipios pueden aparecer juntos; cada lugar se calcula por separado, por lo que no se suman entre sí. *Perfil de un lugar* analiza un solo lugar de cualquier nivel (o el país) y lo compara con su metrópoli (en un municipio que forma parte de una metrópoli de varios municipios), con su estado o estados, con el total nacional y con los lugares de su mismo nivel.

**Metrópoli de cada estado.** Todos los estados tienen al menos una metrópoli. Al elegir un estado en el nivel Municipios se elige automáticamente la metrópoli con más población dentro del estado; el criterio es el mismo para los 32 estados y no hay agrupaciones particulares. Si la metrópoli abarca varios estados (por ejemplo, Ciudad de México o La Laguna), su total incluye todos sus municipios. Si la metrópoli está formada por un solo municipio (metrópoli municipal), la referencia es el total del estado, porque el total de la metrópoli sería igual al municipio.

**Municipios nuevos.** Villa de Pozos (San Luis Potosí), Eldorado y Juan José Ríos (Sinaloa) se crearon después de la proyección de CONAPO. Sus delitos se suman al total de su estado; Villa de Pozos y Eldorado se suman también a la metrópoli de su municipio de origen (San Luis Potosí y Culiacán, respectivamente). No se calcula su tasa.

## 5. Cálculos

**Población mensual.** CONAPO publica la población a mitad de año (1 de julio). La población de cada mes se obtiene por interpolación lineal entre años. La población de una unidad es la suma de sus municipios con población disponible.

**Tasa por 100 mil habitantes.**

```
tasa = delitos del periodo / población promedio del periodo × 100,000
```

En las clasificaciones se usa un periodo de 12 meses, por lo que la tasa es anual. En *Delitos al alza*, la tasa corresponde al periodo reciente elegido (1, 3, 6 o 12 meses) y no se anualiza.

**Agregación por periodo.** Las series mensuales se agregan por trimestre, semestre o año sumando los delitos y promediando la población. El último periodo se omite si no tiene todos sus meses publicados.

**Periodos de comparación (Perfil, Mapa, Comparar lugares y Tipos de delito).** *Últimos 12 meses* abarca los 12 meses más recientes publicados; también puede elegirse el acumulado del año en curso (de enero al último mes publicado, por ejemplo *Enero a octubre 2026*; no se ofrece cuando el último mes es diciembre) o un año completo. El cambio porcentual compara el periodo con los mismos meses del año anterior:

```
cambio % = (delitos del periodo − delitos del mismo periodo un año antes) / delitos del mismo periodo un año antes × 100
```

**Delitos al alza.** Para cada unidad y categoría de delito se comparan los *n* meses más recientes con los *n* meses inmediatamente anteriores (*n* = 1, 3, 6 o 12). Se conservan las combinaciones con al menos el mínimo de delitos indicado en alguno de los dos periodos. Las combinaciones sin delitos en el periodo anterior se omiten porque su cambio porcentual no puede calcularse. Si los periodos incluyen el cambio de metodología, también se omiten las categorías que existen en una sola de las dos metodologías. La ventana inicial es la más larga que no incluye el cambio de metodología.

**Tendencia y estacionalidad.** Descomposición aditiva de la serie mensual con periodo de 12 meses (`statsmodels.tsa.seasonal.seasonal_decompose`, con extrapolación de la tendencia en los extremos). Requiere al menos 24 meses de datos.

**Meses fuera de lo habitual.** Con la descomposición anterior, el valor esperado de cada mes es la tendencia más la estacionalidad. Se listan los meses cuyo residual (valor observado menos esperado) supera en valor absoluto dos desviaciones estándar del residual de toda la serie, ordenados de la mayor a la menor diferencia porcentual, hasta seis. El calendario muestra la misma serie como una tabla de años (filas) por meses (columnas).

**Índice (primer periodo = 100).** Cada serie se divide entre su primer valor con cifras y se multiplica por 100. Permite comparar la evolución de lugares o delitos de magnitudes muy distintas; no se calcula para una serie cuyo primer valor es cero.

**Posición en la clasificación.** Para cada año, los lugares del nivel se ordenan por tasa, de la más alta (posición 1) a la más baja; los empates comparten la posición más alta. El año en curso usa solo los meses publicados. Los lugares sin población o sin cifras en un año no tienen posición ese año. En *Evolución en el tiempo* la posición se calcula entre los lugares disponibles en el recuadro **1. Lugares** (en Municipios, los del estado elegido; en Zonas metropolitanas, las del tipo y el estado elegidos); en el *Perfil*, entre los 32 estados, las 92 metrópolis o los municipios del estado del lugar, y para un municipio también entre todos los municipios del país.

**Concentración de los delitos (Comparar lugares).** Los lugares del nivel se ordenan de más a menos delitos en el periodo y se acumulan sus delitos. Se informa cuántos lugares reúnen al menos la mitad del total y qué porcentaje de la población de todos los lugares vive en ellos. No se calcula con menos de cinco lugares ni en la *Lista de lugares*.

**Lugares de población similar (Perfil).** Los lugares del mismo nivel se ordenan por la población del último mes; se muestran los cinco inmediatamente mayores y los cinco inmediatamente menores que el lugar elegido (en los extremos de la lista, los diez más cercanos). Los municipios se comparan con todos los municipios del país; los estados y las metrópolis, con los de su nivel.

**Bien jurídico afectado (Tipos de delito).** Con *Todos los delitos*, el mapa de calor puede agrupar los delitos por el bien jurídico que lesionan (por ejemplo, *El patrimonio* o *La familia*), en lugar de por tipo de delito. Las siete categorías de bien jurídico son las mismas en ambas metodologías del SESNSP, por lo que su serie es continua.

## 6. Criterios y limitaciones

- **Cifra oculta.** Según la [ENVIPE 2026 del INEGI](https://www.inegi.org.mx/contenidos/saladeprensa/boletines/2026/envipe/ENVIPE2026_CP.pdf), el 93.4 % de los delitos ocurridos en 2025 no se denunció o no se investigó. Las cifras permiten comparar lugares y tendencias, pero no estimar el total de delitos ocurridos.
- **Cambio de metodología (RNID).** Desde enero de 2026 el SESNSP publica con la metodología del Registro Nacional de Incidencia Delictiva ([nota metodológica](https://www.gob.mx/cms/uploads/attachment/file/1059821/Nota_metodol_gica_comparaci_n_hist_rica_RNID.pdf), [manual](https://www.gob.mx/cms/uploads/attachment/file/1058582/Manual_metodol_gico_RNID_V1.0_VF__2_.pdf)). La aplicación une la serie histórica y la nueva y señala el cambio con una línea punteada. Algunos delitos cambiaron de posición en la clasificación; por ejemplo, *Violación simple* y *Violación equiparada* eran tipos de delito y ahora son subtipos de *Violación*. Si dos archivos contienen el mismo año, se conserva el del archivo más reciente.
- **Homologación de categorías.** Las categorías de la metodología anterior que tienen un equivalente exacto en la RNID se renombran con su denominación vigente al cargar los datos, de modo que su serie es continua. Las equivalencias están en [`incidencia/catalogos/homologacion_delitos.csv`](../incidencia/catalogos/homologacion_delitos.csv): *Violación simple* y *Violación equiparada* (antes tipos) pasan a ser subtipos de *Violación*; las modalidades de *Secuestro* (extorsivo, con calidad de rehén, para causar daño y exprés) pasan a ser subtipos; las modalidades de *Robo de vehículo automotor* (coche de 4 ruedas, motocicleta y embarcaciones) y de *Robo de maquinaria* (herramienta industrial o agrícola, tractores y cables, tubos y otros objetos destinados a servicios públicos) pasan a ser subtipos con modalidad *Con violencia* o *Sin violencia*. En *Robo de tractores*, la categoría vigente es más amplia (*Tractores y/o montacargas*). El filtro de delito ofrece solo las categorías vigentes. Las categorías anteriores sin equivalente exacto (*Otro tipo de secuestros* y los totales de *Extorsión*, *Trata de personas* y *Narcomenudeo*, que la RNID desagrega) no se ofrecen por separado, pero se suman en el total de su tipo de delito.
- **Categorías de una sola metodología.** Las categorías que se registran a partir de enero de 2026 (por ejemplo, *Tortura*, *Discriminación* o *Extorsión presencial*) no tienen cifras en los meses anteriores: las gráficas y tablas las muestran vacías, no en cero. Los cambios porcentuales de *Tipos de delito* y las comparaciones de *Delitos al alza* solo se calculan para las categorías que existen en todos los meses de los dos periodos comparados.
- **Registros sin municipio especificado.** Las claves *No especificado* y *Otros municipios* (terminación 990-999) se excluyen. Representan alrededor del 0.4 % del total nacional, con mayor peso en algunos estados (por ejemplo, Oaxaca). Por ello, los totales estatales pueden ser ligeramente menores que los oficiales; la aplicación muestra el porcentaje excluido.
- **Población.** Las proyecciones de CONAPO están conciliadas con los censos y pueden diferir ligeramente del Censo de Población y Vivienda 2020.
- **Lugares con poca población.** Pocos delitos pueden producir tasas muy altas. La sección *Comparar lugares* incluye un filtro de población mínima.
- **Mapas.** Los límites del INEGI se simplificaron (se conserva alrededor del 3 % de los vértices, sin separar los límites compartidos) para que los mapas carguen rápido; no son aptos para mediciones. Cada metrópoli se representa con un círculo ubicado en el promedio de los puntos interiores de sus municipios, ponderado por su población, y su tamaño es proporcional a la población. Los municipios sin población de CONAPO aparecen en gris en el mapa de tasas.
- **Orden del filtro de delito.** Las opciones se ordenan por el número de delitos registrados en el país en los últimos 12 meses publicados; el orden puede cambiar con cada publicación.

## 7. Referencias

- Instituto Nacional de Estadística y Geografía (2026). *Encuesta Nacional de Victimización y Percepción sobre Seguridad Pública (ENVIPE) 2026*.
- Instituto Nacional de Estadística y Geografía. *Encuesta Nacional de Victimización de Empresas 2020*.
- SEDATU, CONAPO e INEGI (2024). *Metrópolis de México 2020*.
- Instituto Nacional de Estadística y Geografía (2025). *Marco Geoestadístico*, diciembre de 2025.
- Espinosa, A., Hernández, J., Leal, R. y Ramos, G. *Las determinantes del crimen en México*.
- Jiménez Ornelas, R. A. *La cifra negra de la delincuencia en México: sistema de encuestas sobre victimización*.
