"""Configuración de las pruebas: todo corre sobre datos sintéticos en una carpeta temporal, sin internet."""
import os
import sys
import tempfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Debe definirse antes de importar `incidencia`: ahí se fija la carpeta de datos.
_CARPETA = Path(tempfile.mkdtemp(prefix="incidencia_pruebas_"))
os.environ["INCIDENCIA_DATOS"] = str(_CARPETA / "data")
os.environ["INCIDENCIA_RESPALDO"] = ""  # sin copia de respaldo: las pruebas no salen a internet

import sinteticos  # noqa: E402
from incidencia import descarga as dx  # noqa: E402
from incidencia import procesamiento as dp  # noqa: E402

dp.ACTUALIZAR_AUTOMATICAMENTE = False  # la app no debe salir a internet durante las pruebas


@pytest.fixture(scope="session")
def archivos():
    """Archivos de origen sintéticos: histórico (cp1252, zip), RNID 2026 (UTF-8 con BOM) y CONAPO."""
    carpeta = _CARPETA / "origen"
    carpeta.mkdir(exist_ok=True)
    return {
        "anterior": sinteticos.escribir_sesnsp_anterior(carpeta),
        "rnid": sinteticos.escribir_sesnsp_rnid(carpeta),
        "conapo": sinteticos.escribir_conapo(carpeta),
    }


@pytest.fixture(scope="session")
def datos(archivos):
    """Datos procesados con el mismo proceso que usa la app y cargados como los ve la app."""
    dx.actualizar_datos(archivos_locales=[archivos["anterior"], archivos["rnid"]],
                        poblacion_local=archivos["conapo"])
    return dp.cargar_datos(dx.marca_datos())
