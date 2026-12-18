"""Archivos sintéticos con el mismo formato que publican el SESNSP y CONAPO.

Permiten probar todo el proceso (lectura, unión de series, carga y la app) sin internet y en segundos.
Los municipios y las claves son reales para que coincidan con el catálogo de metrópolis; las cifras no.
"""
from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

CABECERA = ["Año", "Clave_Ent", "Entidad", "Cve. Municipio", "Municipio", "Bien jurídico afectado",
            "Tipo de delito", "Subtipo de delito", "Modalidad", "Enero", "Febrero", "Marzo", "Abril", "Mayo",
            "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]

# cve_mun: (entidad como la escribe el SESNSP, municipio, población 2020 o None si CONAPO no la tiene)
MUNICIPIOS = {
    1001: ("Aguascalientes", "Aguascalientes", 948_990),
    1005: ("Aguascalientes", "Jesús María", 129_929),
    1011: ("Aguascalientes", "San Francisco de los Romo", 61_997),
    1998: ("Aguascalientes", "No Especificado", None),
    5035: ("Coahuila de Zaragoza", "Torreón", 720_848),
    10007: ("Durango", "Gómez Palacio", 372_750),
    14002: ("Jalisco", "Acatlán de Juárez", 25_000),
    14039: ("Jalisco", "Guadalajara", 1_385_629),
    14044: ("Jalisco", "Ixtlahuacán de los Membrillos", 67_969),
    14051: ("Jalisco", "Juanacatlán", 30_855),
    14067: ("Jalisco", "Puerto Vallarta", 291_839),
    14070: ("Jalisco", "El Salto", 232_852),
    14097: ("Jalisco", "Tlajomulco de Zúñiga", 727_750),
    14098: ("Jalisco", "San Pedro Tlaquepaque", 687_127),
    14101: ("Jalisco", "Tonalá", 569_913),
    14120: ("Jalisco", "Zapopan", 1_476_491),
    14124: ("Jalisco", "Zapotlanejo", 69_119),
    14998: ("Jalisco", "No Especificado", None),
    24028: ("San Luis Potosí", "San Luis Potosí", 911_908),
    24059: ("San Luis Potosí", "Villa de Pozos", None),  # municipio nuevo: solo en 2026, sin población
}

VIDA, PATRIMONIO, SEXUAL, FAMILIA = ("La vida y la Integridad corporal", "El patrimonio",
                                     "La libertad y la seguridad sexual", "La familia")
COMUNES = [
    (VIDA, "Homicidio", "Homicidio doloso", "Con arma de fuego", 15),
    (VIDA, "Lesiones", "Lesiones dolosas", "Con arma blanca", 30),
    (PATRIMONIO, "Robo", "Robo de vehículo automotor", "Con violencia", 40),
    (PATRIMONIO, "Robo", "Robo de vehículo automotor", "Sin violencia", 90),
    (PATRIMONIO, "Robo", "Robo a casa habitación", "Sin violencia", 50),
    (FAMILIA, "Violencia familiar", "Violencia familiar", "Violencia familiar", 120),
]
# Como en los datos reales: «Violación simple» era un tipo y desde 2026 es un subtipo de «Violación»
# (homologacion_delitos.csv los une); «Extorsión» se desagregó en subtipos sin equivalente exacto, y
# «Tortura» solo existe desde 2026.
SOLO_ANTERIOR = [(SEXUAL, "Violación simple", "Violación simple", "Violación simple", 8),
                 (PATRIMONIO, "Extorsión", "Extorsión", "Extorsión", 6)]
SOLO_RNID = [(SEXUAL, "Violación", "Violación simple", "Violación simple", 8),
             (SEXUAL, "Violación", "Violación equiparada", "Violación equiparada", 3),
             (PATRIMONIO, "Extorsión", "Extorsión presencial", "Extorsión presencial", 4),
             (PATRIMONIO, "Extorsión", "Extorsión por otros medios", "Extorsión por otros medios", 2),
             (VIDA, "Tortura", "Tortura", "Tortura", 2)]
ANIOS_ANTERIOR = range(2015, 2026)

ULTIMO_MES_RNID = 10  # el archivo 2026 trae noviembre y diciembre en cero, como el real


def _filas(anios, delitos, meses_con_datos=12, semilla=0):
    azar = np.random.default_rng(semilla)
    for anio in anios:
        for cve, (entidad, municipio, poblacion) in MUNICIPIOS.items():
            if cve == 24059 and anio < 2026:
                continue
            base = (poblacion or 50_000) / 100_000
            for bien, tipo, subtipo, modalidad, tasa in delitos:
                medias = np.full(12, base * tasa / 12) * (1 + 0.02 * (anio - 2015))
                valores = azar.poisson(medias)
                valores[meses_con_datos:] = 0
                yield [anio, f"{cve // 1000:02d}", entidad, cve, municipio, bien, tipo, subtipo, modalidad,
                       *valores.tolist()]


def _csv(filas) -> str:
    salida = io.StringIO()
    escritor = csv.writer(salida, lineterminator="\r\n")
    escritor.writerow(CABECERA)
    escritor.writerows(filas)
    return salida.getvalue()


def escribir_sesnsp_anterior(carpeta: Path, anios=ANIOS_ANTERIOR) -> Path:
    """Zip con un CSV en cp1252, como el histórico 2015-2025 (aquí con Deflate normal)."""
    filas = list(_filas(anios, COMUNES + SOLO_ANTERIOR, semilla=1))
    filas[0][9] = 1234  # una cifra con separador de miles, como "1,234"
    texto = _csv(filas).replace(",1234,", ',"1,234",', 1)
    ruta = carpeta / f"Municipal-Delitos-{anios[0]}-{anios[-1]}_prueba.zip"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"Municipal-Delitos-{anios[0]}-{anios[-1]}_prueba.csv", texto.encode("cp1252"))
    return ruta


def escribir_sesnsp_rnid(carpeta: Path) -> Path:
    """CSV en UTF-8 con BOM, como el de la metodología RNID (2026)."""
    filas = _filas([2026], COMUNES + SOLO_RNID, meses_con_datos=ULTIMO_MES_RNID, semilla=2)
    ruta = carpeta / "RNID-Delitos_Municipal-2026-prueba.csv"
    ruta.write_bytes(_csv(filas).encode("utf-8-sig"))
    return ruta


def escribir_conapo(carpeta: Path) -> Path:
    """Zip con la tabla 2_Gran_Gedad (una fila por sexo y año), como la de CONAPO."""
    filas = []
    for cve, (entidad, municipio, poblacion) in MUNICIPIOS.items():
        if poblacion is None:
            continue
        for anio in range(2010, 2031):
            total = round(poblacion * 1.01 ** (anio - 2020))
            for sexo, parte in (("HOMBRES", total // 2), ("MUJERES", total - total // 2)):
                filas.append({"CLAVE": cve, "CLAVE_ENT": cve // 1000, "NOM_ENT": entidad, "NOM_MUN": municipio,
                              "SEXO": sexo, "AÑO": anio, "POB_TOTAL": parte})
    contenido = io.BytesIO()
    pd.DataFrame(filas).to_excel(contenido, index=False)
    ruta = carpeta / "00_Republica_mexicana.zip"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("00_Republica_mexicana/2_Gran_Gedad_00_RM.xlsx", contenido.getvalue())
    return ruta
