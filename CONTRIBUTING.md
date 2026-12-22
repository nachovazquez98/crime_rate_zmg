# Guía para contribuir

Gracias por su interés en mejorar este proyecto. Se aceptan reportes de errores, sugerencias, mejoras de documentación y cambios de código.

## Reportar un problema

Abra un [issue](https://github.com/nachovazquez98/crime_rate_zmg/issues) con:

- la sección de la aplicación y los filtros usados (nivel, lugar, delito y periodo);
- lo que se esperaba y lo que ocurrió;
- el mensaje de error, si lo hubo.

Si la descarga de datos falla, incluya la salida de `python -m incidencia --revisar`. El SESNSP modifica su página con frecuencia y el error suele indicar qué cambió.

## Preparar el entorno

```bash
git clone https://github.com/nachovazquez98/crime_rate_zmg.git
cd crime_rate_zmg
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest ruff
streamlit run app.py
```

## Antes de proponer un cambio

```bash
ruff check .
pytest
```

Las pruebas usan datos sintéticos y no requieren internet. GitHub Actions las ejecuta con Python 3.10 y 3.12.

## Convenciones

- **Idioma.** Código, comentarios, interfaz y documentación en español.
- **Interfaz.** Lenguaje formal e impersonal (por ejemplo, «Seleccione un estado»). Las explicaciones deben estar visibles en la página, sin secciones desplegables. Cada sección inicia con `componentes.encabezado` (lo que muestra y para qué sirve), el recuadro **1. Lugares** (`lugares.recuadro_lugares`) y el recuadro **2. Ajustes** (`componentes.panel_opciones`), y muestra solo los controles que utiliza. En lugar de una explicación bajo cada control, una línea al final del recuadro (`componentes.resumen_ajustes`) explica solo lo elegido. Las gráficas se acompañan de `componentes.nota_lectura`.
- **Estilo.** Líneas de hasta 120 caracteres; `ruff` con las reglas configuradas en `pyproject.toml`.
- **Compatibilidad.** Streamlit 1.50 o posterior y pandas 2.2 o posterior. Las restricciones conocidas se listan en [docs/arquitectura.md](docs/arquitectura.md#compatibilidad).
- **Dependencias.** Se declaran en `requirements.txt`; `pyproject.toml` las lee de ese archivo.
- **Mapas.** Los límites de `incidencia/catalogos/mapas/` no se editan a mano: se regeneran con `python herramientas/generar_mapas.py` (requiere Node.js), que también orienta los polígonos como los espera la biblioteca de gráficas.
- **Pruebas.** Todo cambio de comportamiento debe incluir o actualizar una prueba en `tests/`.
- **Metodología.** Cualquier cambio en un cálculo debe reflejarse en [docs/metodologia.md](docs/metodologia.md) y en la sección *Guía y metodología* de la aplicación.

## Proceso

1. Actualice su copia local (`git pull`) y cree una rama a partir de `main`. El flujo «Datos» agrega a `main` un commit con cada publicación del SESNSP (archivo `docs/actualizaciones.md`), por lo que `main` puede tener cambios que no se hicieron a mano.
2. Haga cambios pequeños y enfocados, con mensajes de commit descriptivos.
3. Abra un *pull request* que explique el cambio y cómo se verificó.
4. Registre los cambios visibles para los usuarios en [CHANGELOG.md](CHANGELOG.md).

Al contribuir, acepta que su aporte se distribuya bajo la [licencia GPL v3](LICENSE) del proyecto.
