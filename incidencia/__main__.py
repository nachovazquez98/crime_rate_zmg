"""Descarga o actualiza los datos desde la terminal: ``python -m incidencia --help``."""
import sys

from incidencia.descarga import main

sys.exit(main())
