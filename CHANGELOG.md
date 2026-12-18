# Registro de cambios

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el proyecto usa [versionado semántico](https://semver.org/lang/es/).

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
