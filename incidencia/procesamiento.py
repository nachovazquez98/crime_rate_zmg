"""Carga de los datos procesados y cálculos que usan las páginas de la app.

Todo se calcula sobre "unidades": un estado, una metrópoli o un municipio, cada una definida por la
lista de municipios que la forman. Así las mismas funciones sirven para comparar cualquier nivel.
"""
from __future__ import annotations

import threading
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
import streamlit as st

from incidencia import descarga as dx

PERIODOS = {"Mensual": "MS", "Trimestral": "QS", "Semestral": "6MS", "Anual": "YS"}
MESES_POR_PERIODO = {"Mensual": 1, "Trimestral": 3, "Semestral": 6, "Anual": 12}
NIVELES_DELITO = {"Tipo de delito": "tipo", "Subtipo de delito": "subtipo", "Modalidad": "modalidad"}
NIVELES_CATALOGO = list(NIVELES_DELITO.values())
BIEN_JURIDICO = "bien_juridico"  # agrupación de los tipos de delito según el bien jurídico afectado
ULTIMOS_12 = "Últimos 12 meses"
TODOS_LOS_DELITOS = "Todos los delitos"
LISTA = "Lista de lugares"  # nivel de análisis con lugares de cualquier estado y nivel

# Nombres oficiales largos -> nombres cortos y sin ambigüedad ("México" se confunde con el país).
NOMBRES_ESTADOS = {
    "Coahuila de Zaragoza": "Coahuila",
    "México": "Estado de México",
    "Michoacán de Ocampo": "Michoacán",
    "Veracruz de Ignacio de la Llave": "Veracruz",
}

# Municipios creados después de la delimitación de 2020: se cuentan en la metrópoli de su
# municipio de origen (la población de CONAPO del municipio de origen todavía los incluye).
MUNICIPIO_DE_ORIGEN = {
    24059: 24028,  # Villa de Pozos  <- San Luis Potosí
    25019: 25006,  # Eldorado        <- Culiacán
}

# Si el SESNSP publica datos nuevos, la app los descarga sola (se revisa cada 6 horas).
ACTUALIZAR_AUTOMATICAMENTE = True
HORAS_ENTRE_REVISIONES = 6


@dataclass(frozen=True)
class Datos:
    marca: str                     # cambia con cada descarga
    delitos: pd.DataFrame          # fecha, cve_mun, id_delito, delitos (sin "No especificado")
    catalogo: pd.DataFrame         # índice id_delito
    municipios: pd.DataFrame       # índice cve_mun: cve_ent, entidad, municipio, tiene_poblacion
    poblacion: pd.DataFrame        # índice fecha (mensual), columnas cve_mun
    metropolis: pd.DataFrame       # metropoli, tipo, cve_mun
    fechas: pd.DatetimeIndex       # todos los meses con datos
    cambio_metodologia: Optional[pd.Timestamp]
    meta: dict
    por_estado: dict               # cve_ent -> filas de delitos de ese estado
    excluidos: pd.Series           # % de delitos sin municipio especificado, por estado (índice: entidad)
    excluidos_nacional: float


@dataclass(frozen=True)
class Unidad:
    nombre: str
    cves: tuple
    entidad: str = ""              # estado(s) donde está
    tipo: str = ""                 # tipo de metrópoli; en la lista de lugares, también «Estado» o «Municipio»
    clave: str = ""                # solo en la lista de lugares y el perfil: «e:14», «m:14120», «z:Guadalajara»


@dataclass(frozen=True)
class Contexto:
    """Lo elegido en el recuadro «1. Lugares» y, en el recuadro «2. Ajustes» de cada sección, el delito."""
    nivel: str                     # "Estados", "Zonas metropolitanas", "Municipios" o "Lista de lugares"
    plural: str                    # "estados", "zonas metropolitanas", "municipios", "lugares"
    singular: str                  # "estado", "zona metropolitana", "municipio", "lugar"
    referencia: Unidad             # Nacional, el total del estado o el de su zona metropolitana
    unidades: tuple                # todas las unidades que se pueden comparar
    seleccion: tuple               # nombres de los lugares elegidos (en Tipos de delito, uno solo)
    ids: Optional[tuple] = None    # filtro de delito de la sección (None = todos)
    delito: str = TODOS_LOS_DELITOS
    clave: str = field(default="")  # identifica el contexto, para las claves de los widgets
    nivel_delito: Optional[str] = None  # nivel del delito elegido: "tipo", "subtipo", "modalidad" o None (todos)
    categorias: tuple = (None, None, None)  # (tipo, subtipo, modalidad) del delito elegido; None = todos

    def unidad(self, nombre: str) -> Unidad:
        if nombre == self.referencia.nombre:
            return self.referencia
        return next(u for u in self.unidades if u.nombre == nombre)

    @property
    def seleccionadas(self) -> tuple:
        return tuple(self.unidad(n) for n in self.seleccion)

    def g(self, masculino: str, femenino: str) -> str:
        """Concordancia de género con el sustantivo del nivel (las zonas metropolitanas son femeninas)."""
        return genero(self.nivel, masculino, femenino)


def genero(nivel: str, masculino: str, femenino: str) -> str:
    return femenino if nivel == "Zonas metropolitanas" else masculino


# ----------------------------------------------------------------------------- carga

@st.cache_resource(max_entries=1, show_spinner="Cargando datos…")
def cargar_datos(marca: str) -> Datos:
    """Lee los parquet de data/. `marca` cambia con cada descarga, lo que renueva la caché."""
    meta = dx.leer_metadata()
    delitos = pd.read_parquet(dx.ARCHIVO_DELITOS)
    delitos["fecha"] = delitos["fecha"].astype("datetime64[ns]")
    catalogo = _agregar_etiquetas(_homologar(pd.read_parquet(dx.ARCHIVO_CATALOGO).set_index("id_delito")))
    municipios = pd.read_parquet(dx.ARCHIVO_MUNICIPIOS).set_index("cve_mun")
    municipios["entidad"] = municipios["entidad"].replace(NOMBRES_ESTADOS)

    # Se quitan las claves "No especificado" / "Otros municipios" (terminan en 998 o 999).
    no_especificado = delitos["cve_mun"] % 1000 >= 990
    estado = delitos["cve_mun"] // 1000
    por_estado_total = delitos.groupby(estado)["delitos"].sum()
    por_estado_ne = delitos[no_especificado].groupby(estado[no_especificado])["delitos"].sum()
    entidades = municipios.groupby("cve_ent")["entidad"].first()
    excluidos = (por_estado_ne.reindex(por_estado_total.index, fill_value=0) / por_estado_total * 100)
    excluidos.index = excluidos.index.map(entidades)
    excluidos_nacional = float(por_estado_ne.sum() / por_estado_total.sum() * 100)
    delitos = delitos[~no_especificado].reset_index(drop=True)
    municipios = municipios[municipios.index % 1000 < 990]

    fechas = pd.date_range(meta["primer_mes"], meta["ultimo_mes"], freq="MS")
    poblacion = _poblacion_mensual(pd.read_parquet(dx.ARCHIVO_POBLACION), fechas).reindex(columns=municipios.index)
    municipios["tiene_poblacion"] = poblacion.notna().any().to_numpy()
    cambio = pd.Timestamp(meta["cambio_metodologia"]) if meta.get("cambio_metodologia") else None
    por_estado = {int(e): g for e, g in delitos.groupby(delitos["cve_mun"] // 1000)}
    return Datos(marca, delitos, catalogo, municipios, poblacion, _cargar_metropolis(municipios), fechas,
                 cambio, meta, por_estado, excluidos.sort_values(ascending=False), excluidos_nacional)


def _homologar(catalogo: pd.DataFrame) -> pd.DataFrame:
    """Da a las categorías de la metodología anterior el nombre de su equivalente en la metodología RNID.

    Por ejemplo, el tipo «Violación simple» (hasta 2025) pasa a ser Violación › Violación simple, como desde
    2026, y la serie de ese subtipo queda continua. Las equivalencias están en catalogos/homologacion_delitos.csv;
    una categoría solo se renombra si su equivalente existe en los datos.
    """
    cat = catalogo.copy()
    destino = [f"{n}_rnid" for n in NIVELES_CATALOGO]
    nuevas = cat.loc[cat["en_rnid"], [*NIVELES_CATALOGO, "bien_juridico"]].drop_duplicates(NIVELES_CATALOGO)
    equivalencias = pd.read_csv(dx.ARCHIVO_HOMOLOGACION).merge(nuevas, left_on=destino, right_on=NIVELES_CATALOGO)
    for fila in equivalencias.itertuples(index=False):
        anterior = (~cat["en_rnid"] & (cat["tipo"] == fila.tipo_anterior) & (cat["subtipo"] == fila.subtipo_anterior)
                    & (cat["modalidad"] == fila.modalidad_anterior))
        cat.loc[anterior, ["bien_juridico", *NIVELES_CATALOGO]] = [fila.bien_juridico, fila.tipo_rnid,
                                                                   fila.subtipo_rnid, fila.modalidad_rnid]
    return cat


def _agregar_etiquetas(catalogo: pd.DataFrame) -> pd.DataFrame:
    """Nombres legibles por nivel; si un nombre se repite en varios padres se antepone el padre."""
    cat = catalogo.copy()
    cat["etiqueta_bien_juridico"] = cat["bien_juridico"]
    cat["etiqueta_tipo"] = cat["tipo"]
    repetido = cat["subtipo"].map(cat.groupby("subtipo")["tipo"].nunique() > 1)
    cat["etiqueta_subtipo"] = np.where(repetido, cat["tipo"] + " › " + cat["subtipo"], cat["subtipo"])
    cat["etiqueta_modalidad"] = np.where(cat["modalidad"] == cat["subtipo"], cat["etiqueta_subtipo"],
                                         cat["etiqueta_subtipo"] + " › " + cat["modalidad"])
    return cat


def _poblacion_mensual(poblacion: pd.DataFrame, fechas: pd.DatetimeIndex) -> pd.DataFrame:
    """Interpola linealmente la población a mitad de año (1 de julio) a cada mes."""
    anual = poblacion.pivot(index="anio", columns="cve_mun", values="poblacion").astype(float)
    anual.index = pd.to_datetime(anual.index.astype(str) + "-07-01")
    mensual = anual.reindex(anual.index.union(fechas)).interpolate(method="time", limit_area="inside")
    return mensual.reindex(fechas)


def _cargar_metropolis(municipios: pd.DataFrame) -> pd.DataFrame:
    metro = pd.read_csv(dx.ARCHIVO_METROPOLIS, usecols=["metropoli", "tipo", "cve_mun"])
    hijos = [{"metropoli": fila.metropoli, "tipo": fila.tipo, "cve_mun": hijo}
             for hijo, origen in MUNICIPIO_DE_ORIGEN.items()
             for fila in metro[metro["cve_mun"] == origen].itertuples()]
    metro = pd.concat([metro, pd.DataFrame(hijos)], ignore_index=True)
    return metro[metro["cve_mun"].isin(municipios.index)].drop_duplicates(["metropoli", "cve_mun"])


# ----------------------------------------------------------------------------- unidades

def unidad_nacional(d: Datos) -> Unidad:
    return Unidad("Nacional", tuple(d.municipios.index), "México")


def unidades_estados(d: Datos) -> tuple:
    grupos = d.municipios.groupby("cve_ent")
    unidades = [Unidad(g["entidad"].iloc[0], tuple(g.index), g["entidad"].iloc[0]) for _, g in grupos]
    return tuple(sorted(unidades, key=lambda u: u.nombre))


def unidad_estado(d: Datos, cve_ent: int) -> Unidad:
    m = d.municipios[d.municipios["cve_ent"] == cve_ent]
    return Unidad(f"Total {m['entidad'].iloc[0]}", tuple(m.index), m["entidad"].iloc[0])


def unidades_metropolis(d: Datos, tipo: Optional[str] = None, cve_ent: Optional[int] = None) -> tuple:
    metro = d.metropolis
    if tipo:
        metro = metro[metro["tipo"] == tipo]
    if cve_ent:
        con_estado = metro.loc[metro["cve_mun"] // 1000 == cve_ent, "metropoli"].unique()
        metro = metro[metro["metropoli"].isin(con_estado)]
    unidades = []
    for nombre, grupo in metro.groupby("metropoli"):
        estados = d.municipios.loc[grupo["cve_mun"], "entidad"].unique()
        unidades.append(Unidad(nombre, tuple(sorted(grupo["cve_mun"])), ", ".join(estados), grupo["tipo"].iloc[0]))
    return tuple(sorted(unidades, key=lambda u: u.nombre))


def unidades_municipios(d: Datos, cve_ent: Optional[int] = None, cves=None) -> tuple:
    """Un municipio por unidad: los de un estado o los de una lista de claves (p. ej. una metrópoli)."""
    m = d.municipios
    m = m[m["cve_ent"] == cve_ent] if cves is None else m[m.index.isin(list(cves))]
    m = m.sort_values(["municipio", "entidad"])
    repetido = m["municipio"].duplicated(keep=False)  # mismo nombre en dos estados de la misma metrópoli
    return tuple(Unidad(f"{fila.municipio} ({fila.entidad})" if repetido[cve] else fila.municipio, (cve,),
                        fila.entidad) for cve, fila in m.iterrows())


def unidad_metropoli(d: Datos, nombre: str) -> Unidad:
    """Total de una metrópoli (todos sus municipios, aunque estén en varios estados), como referencia."""
    metro = next(u for u in unidades_metropolis(d) if u.nombre == nombre)
    return Unidad(f"Total {metro.tipo.lower()} de {nombre}", metro.cves, metro.entidad, metro.tipo)


def metropolis_del_estado(d: Datos, cve_ent: int) -> tuple:
    """Metrópolis con municipios en el estado, de la más poblada a la menos poblada (población dentro del estado)."""
    ultima = d.poblacion.iloc[-1]

    def poblacion_en_estado(u: Unidad) -> float:
        return float(ultima.reindex([c for c in u.cves if c // 1000 == cve_ent]).sum())

    return tuple(sorted(unidades_metropolis(d, cve_ent=cve_ent), key=poblacion_en_estado, reverse=True))


# Claves de lugar de cualquier nivel (lista de lugares, perfil y dirección de la página): «e:14» (estado),
# «m:14120» (municipio), «z:Guadalajara» (metrópoli) y «nacional».
NACIONAL = "nacional"


def _orden_alfabetico(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def nombre_metropoli(unidad: Unidad) -> str:
    """«Zona metropolitana de Guadalajara», «Metrópoli municipal de Juárez», «Zona conurbada de Ocotlán»."""
    return f"{unidad.tipo} de {unidad.nombre}"


def unidad_por_clave(d: Datos, clave: str) -> Optional[Unidad]:
    """Lugar de cualquier nivel a partir de su clave; None si la clave no existe en los datos.

    Los nombres no se repiten entre niveles: el estado lleva su nombre («Jalisco»), el municipio el de su estado
    entre paréntesis («Zapopan (Jalisco)») y la metrópoli su tipo («Zona metropolitana de Guadalajara»).
    """
    if clave == NACIONAL:
        return unidad_nacional(d)
    tipo, _, valor = str(clave).partition(":")
    try:
        if tipo == "e":
            cve = int(valor)
            municipios = d.municipios[d.municipios["cve_ent"] == cve]
            if municipios.empty:
                return None
            entidad = municipios["entidad"].iloc[0]
            return Unidad(entidad, tuple(municipios.index), entidad, "Estado", clave)
        if tipo == "m":
            cve = int(valor)
            if cve not in d.municipios.index:
                return None
            fila = d.municipios.loc[cve]
            return Unidad(f"{fila['municipio']} ({fila['entidad']})", (cve,), fila["entidad"], "Municipio", clave)
    except ValueError:
        return None
    if tipo == "z":
        metro = next((u for u in unidades_metropolis(d) if u.nombre == valor), None)
        return (None if metro is None else
                Unidad(nombre_metropoli(metro), metro.cves, metro.entidad, metro.tipo, clave))
    return None


def nivel_de_clave(clave: str) -> str:
    """Nivel de análisis al que pertenece un lugar: «Estados», «Zonas metropolitanas» o «Municipios»."""
    return {"e": "Estados", "z": "Zonas metropolitanas", "m": "Municipios"}.get(str(clave)[:1], "Nacional")


def lugares_del_estado(d: Datos, cve_ent: int) -> dict:
    """Clave -> nombre de los lugares de un estado, en este orden: el estado completo («Todo el estado»), sus
    metrópolis (de la más poblada a la menos poblada) y sus municipios (en orden alfabético)."""
    municipios = d.municipios[d.municipios["cve_ent"] == cve_ent]["municipio"]
    lugares = {f"e:{cve_ent}": "Todo el estado"}
    lugares.update({f"z:{u.nombre}": nombre_metropoli(u) for u in metropolis_del_estado(d, cve_ent)})
    lugares.update({f"m:{c}": municipios[c] for c in sorted(municipios.index,
                                                            key=lambda c: _orden_alfabetico(municipios[c]))})
    return lugares


def estado_de_clave(d: Datos, clave: str) -> Optional[int]:
    """Estado de un lugar (el primero, en una metrópoli de varios estados)."""
    unidad = unidad_por_clave(d, clave)
    if unidad is None or clave == NACIONAL:
        return None
    return int(unidad.cves[0]) // 1000


def metropoli_de(d: Datos) -> pd.Series:
    """cve_mun -> metrópoli oficial a la que pertenece."""
    return d.metropolis.drop_duplicates("cve_mun").set_index("cve_mun")["metropoli"]


def estados(d: Datos) -> pd.Series:
    """cve_ent -> nombre, ordenado por nombre."""
    return d.municipios.groupby("cve_ent")["entidad"].first().sort_values()


def poblacion_reciente(d: Datos, unidades) -> pd.Series:
    """Población del último mes de cada unidad (para ordenar o elegir las más pobladas)."""
    ultima = d.poblacion.iloc[-1]
    return pd.Series({u.nombre: ultima.reindex(list(u.cves)).sum(min_count=1) for u in unidades})


# ----------------------------------------------------------------------------- series de tiempo

@st.cache_resource(max_entries=24, show_spinner=False)
def _matriz(marca: str, ids: Optional[tuple]) -> pd.DataFrame:
    """Delitos por mes (filas) y municipio (columnas) de todo el país, para un filtro de delito."""
    d = cargar_datos(marca)
    filas = d.delitos if ids is None else d.delitos[d.delitos["id_delito"].isin(ids)]
    tabla = filas.groupby(["fecha", "cve_mun"])["delitos"].sum().unstack(fill_value=0)
    tabla = tabla.reindex(index=d.fechas, columns=d.municipios.index, fill_value=0).astype(float)
    if solo_desde_cambio(d, ids):  # antes del cambio la categoría no existía: sin cifra, no cero
        tabla.loc[tabla.index < d.cambio_metodologia] = np.nan
    return tabla


def _pertenencia(d: Datos, unidades) -> pd.DataFrame:
    """Matriz municipio x unidad con 1 si el municipio forma parte de la unidad."""
    posicion = {c: i for i, c in enumerate(d.municipios.index)}
    matriz = np.zeros((len(posicion), len(unidades)))
    for j, unidad in enumerate(unidades):
        for c in unidad.cves:
            if c in posicion:
                matriz[posicion[c], j] = 1.0
    return pd.DataFrame(matriz, index=d.municipios.index, columns=[u.nombre for u in unidades])


def series(d: Datos, unidades, ids=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Delitos y población mensuales de cada unidad (columnas = nombres de las unidades)."""
    unidades = list(dict.fromkeys(unidades))
    pertenencia = _pertenencia(d, unidades)
    conteos = _matriz(d.marca, tuple(ids) if ids is not None else None).dot(pertenencia)
    poblacion = d.poblacion.fillna(0).dot(pertenencia)
    con_dato = d.poblacion.notna().astype(float).dot(pertenencia)
    return conteos, poblacion.where(con_dato > 0)


def por_periodo(conteos: pd.DataFrame, poblacion, periodo: str) -> tuple[pd.DataFrame, Optional[pd.DataFrame]]:
    """Agrupa por periodo: suma delitos, promedia población y calcula la tasa por 100 mil hab.

    Se omite el último periodo si está incompleto (p. ej. un año con 10 meses publicados).
    """
    regla = PERIODOS[periodo]
    c = conteos.resample(regla).sum(min_count=1)  # un periodo sin ninguna cifra queda vacío, no en cero
    meses = pd.Series(1, index=conteos.index).resample(regla).sum()
    completos = meses >= MESES_POR_PERIODO[periodo]
    c = c[completos]
    if poblacion is None:
        return c, None
    p = poblacion.resample(regla).mean()[completos]
    tasa = (c.div(p, axis=0) if isinstance(p, pd.Series) else c / p) * 100_000
    return c, tasa


def periodo_incompleto(d: Datos, periodo: str) -> Optional[str]:
    """Texto del periodo final que se omite por incompleto, o None."""
    ultimo = d.fechas[-1]
    if (ultimo.month % MESES_POR_PERIODO[periodo]) == 0:
        return None
    return {"Trimestral": f"{ultimo.year}-T{(ultimo.month - 1) // 3 + 1}",
            "Semestral": f"{ultimo.year}-S{(ultimo.month - 1) // 6 + 1}",
            "Anual": str(ultimo.year)}.get(periodo)


# ----------------------------------------------------------------------------- comparaciones

def opcion_acumulado(d: Datos) -> Optional[str]:
    """Del 1 de enero al último mes publicado del año en curso (p. ej. «Enero a octubre 2026»).

    None si el último mes publicado es diciembre (el año completo ya es una opción).
    """
    fin = d.fechas[-1]
    if fin.month == 12 or pd.Timestamp(f"{fin.year}-01-01") < d.fechas[0]:
        return None
    return mes_texto(fin).capitalize() if fin.month == 1 else f"Enero a {mes_texto(fin)}"


def opciones_ventana(d: Datos) -> list:
    """'Últimos 12 meses', el acumulado del año en curso y los años completos, del más reciente al más antiguo."""
    anios = sorted({f.year for f in d.fechas}, reverse=True)
    completos = [a for a in anios if pd.Timestamp(f"{a}-12-01") <= d.fechas[-1] and pd.Timestamp(f"{a}-01-01") >= d.fechas[0]]
    acumulado = opcion_acumulado(d)
    return [ULTIMOS_12, *([acumulado] if acumulado else []), *[str(a) for a in completos]]


def ventana(d: Datos, opcion: str) -> tuple:
    """(inicio, fin, inicio_anterior, fin_anterior) de la ventana elegida y la del año previo."""
    if opcion == ULTIMOS_12:
        fin = d.fechas[-1]
        inicio = fin - pd.DateOffset(months=11)
    elif opcion == opcion_acumulado(d):
        fin = d.fechas[-1]
        inicio = pd.Timestamp(f"{fin.year}-01-01")
    else:
        inicio, fin = pd.Timestamp(f"{opcion}-01-01"), pd.Timestamp(f"{opcion}-12-01")
    inicio_ant, fin_ant = inicio - pd.DateOffset(months=12), fin - pd.DateOffset(months=12)
    if inicio_ant < d.fechas[0]:
        inicio_ant = fin_ant = None
    return inicio, fin, inicio_ant, fin_ant


def texto_ventana(d: Datos, opcion: str) -> str:
    inicio, fin, inicio_ant, fin_ant = ventana(d, opcion)
    texto = f"{mes_texto(inicio)} a {mes_texto(fin)}"
    if inicio_ant is not None:
        texto += f", comparado con {mes_texto(inicio_ant)} a {mes_texto(fin_ant)}"
    return texto


def tabla_comparativa(d: Datos, unidades, ids, opcion: str) -> pd.DataFrame:
    """Delitos, población, tasa y cambio contra los 12 meses previos de cada unidad."""
    inicio, fin, inicio_ant, fin_ant = ventana(d, opcion)
    conteos, poblacion = series(d, unidades, ids)
    delitos = conteos.loc[inicio:fin].sum(min_count=1)  # sin cifra si el delito no existía en el periodo
    pob = poblacion.loc[inicio:fin].mean()
    tabla = pd.DataFrame({"delitos": delitos, "poblacion": pob, "tasa": delitos / pob * 100_000})
    if inicio_ant is not None:
        anteriores = conteos.loc[inicio_ant:fin_ant].sum(min_count=1)
        tabla["delitos_anteriores"] = anteriores
        tabla["cambio_pct"] = ((delitos - anteriores) / anteriores * 100).replace([np.inf, -np.inf], np.nan)
    else:
        tabla["delitos_anteriores"] = np.nan
        tabla["cambio_pct"] = np.nan
    info = {u.nombre: u for u in unidades}
    tabla["entidad"] = [info[n].entidad for n in tabla.index]
    tabla["tipo"] = [info[n].tipo for n in tabla.index]
    tabla.index.name = "nombre"
    return tabla


def tasas_municipales(d: Datos, ids, opcion: str) -> pd.DataFrame:
    """Delitos, población y tasa de todos los municipios del país en la ventana elegida (índice: cve_mun).

    Equivale a ``tabla_comparativa`` con un municipio por unidad, sin construir las unidades.
    """
    inicio, fin, _, _ = ventana(d, opcion)
    delitos = _matriz(d.marca, tuple(ids) if ids is not None else None).loc[inicio:fin].sum(min_count=1)
    poblacion = d.poblacion.loc[inicio:fin].mean()
    return pd.DataFrame({"delitos": delitos, "poblacion": poblacion, "tasa": delitos / poblacion * 100_000})


def resumen(d: Datos, unidad: Unidad, ids=None) -> dict:
    """Cifras clave de los últimos 12 meses de una unidad."""
    fila = tabla_comparativa(d, [unidad], ids, ULTIMOS_12).iloc[0]
    return fila.to_dict()


@st.cache_resource(max_entries=32, show_spinner=False)
def _categorias(marca: str, cves: tuple, nivel: str, ids: Optional[tuple]) -> pd.DataFrame:
    d = cargar_datos(marca)
    filas = _filas(d, cves, ids)
    etiqueta = filas["id_delito"].map(d.catalogo[f"etiqueta_{nivel}"])
    tabla = filas.groupby([filas["fecha"], etiqueta])["delitos"].sum().unstack(fill_value=0)
    tabla = tabla.reindex(index=d.fechas, fill_value=0).astype(float)
    if d.cambio_metodologia is not None:  # cada categoría queda sin cifra en los meses en que no existía
        existe = vigencia(d, nivel).reindex(tabla.columns)
        antes = tabla.index < d.cambio_metodologia
        tabla.loc[antes, existe.index[~existe["en_anterior"]]] = np.nan
        tabla.loc[~antes, existe.index[~existe["en_rnid"]]] = np.nan
    return tabla


def conteos_por_categoria(d: Datos, unidad: Unidad, nivel: str, ids=None) -> pd.DataFrame:
    """Delitos por mes (filas) y categoría del nivel indicado (columnas) en una unidad."""
    return _categorias(d.marca, tuple(unidad.cves), nivel, tuple(ids) if ids is not None else None)


def poblacion_unidad(d: Datos, unidad: Unidad) -> pd.Series:
    return d.poblacion.reindex(columns=list(unidad.cves)).sum(axis=1, min_count=1)


def tabla_composicion(d: Datos, unidad: Unidad, nivel: str, ids, opcion: str) -> pd.DataFrame:
    """Peso de cada delito en la unidad: delitos, % del total, tasa y cambio contra el año previo."""
    inicio, fin, inicio_ant, fin_ant = ventana(d, opcion)
    conteos = conteos_por_categoria(d, unidad, nivel, ids)
    pob = poblacion_unidad(d, unidad).loc[inicio:fin].mean()
    actuales = conteos.loc[inicio:fin].sum()
    tabla = pd.DataFrame({"delitos": actuales})
    tabla["porcentaje"] = actuales / actuales.sum() * 100 if actuales.sum() else np.nan
    tabla["tasa"] = actuales / pob * 100_000
    if inicio_ant is not None:
        previos = conteos.loc[inicio_ant:fin_ant]
        anteriores = previos.sum()
        # El cambio solo se calcula si la categoría existe en todos los meses de ambos periodos.
        comparable = conteos.loc[inicio:fin].notna().all() & previos.notna().all()
        tabla["delitos_anteriores"] = anteriores.where(previos.notna().any())
        tabla["cambio_pct"] = (((actuales - anteriores) / anteriores * 100).replace([np.inf, -np.inf], np.nan)
                               .where(comparable))
    tabla = tabla[(tabla["delitos"] > 0) | (tabla.get("delitos_anteriores", 0) > 0)]
    tabla.index.name = "delito"
    return tabla.sort_values("delitos", ascending=False)


def _filas(d: Datos, cves, ids=None) -> pd.DataFrame:
    cves = list(cves)
    estados_ = sorted({int(c) // 1000 for c in cves})
    vacio = d.delitos.iloc[:0]
    base = pd.concat([d.por_estado.get(e, vacio) for e in estados_]) if estados_ else vacio
    mascara = base["cve_mun"].isin(cves)
    if ids is not None:
        mascara &= base["id_delito"].isin(ids)
    return base[mascara]


def ids_delito(d: Datos, tipo=None, subtipo=None, modalidad=None) -> Optional[tuple]:
    """Identificadores del catálogo que cumplen el filtro; None significa todos los delitos."""
    if tipo is None:
        return None
    cat = d.catalogo[d.catalogo["tipo"] == tipo]
    if subtipo is not None:
        cat = cat[cat["subtipo"] == subtipo]
    if modalidad is not None:
        cat = cat[cat["modalidad"] == modalidad]
    return tuple(int(i) for i in cat.index)


def catalogo_vigente(d: Datos) -> pd.DataFrame:
    """Categorías que se registran actualmente (las de la metodología más reciente): las opciones del filtro.

    Las categorías de la metodología anterior sin equivalente exacto (p. ej. «Otro tipo de secuestros») no se
    ofrecen por separado, pero sus delitos se siguen sumando en el total de su tipo.
    """
    cat = d.catalogo
    return cat[cat["en_rnid"]] if d.cambio_metodologia is not None and cat["en_rnid"].any() else cat


@st.cache_resource(max_entries=2, show_spinner=False)
def _frecuencias(marca: str) -> dict:
    """Delitos de los últimos 12 meses en el país por tipo, por (tipo, subtipo) y por (tipo, subtipo, modalidad)."""
    d = cargar_datos(marca)
    # Se cuentan también los meses de la metodología anterior: sus categorías ya llevan el nombre vigente.
    cat = d.catalogo
    recientes = d.delitos[d.delitos["fecha"] > d.fechas[-1] - pd.DateOffset(months=12)]
    por_id = recientes.groupby("id_delito")["delitos"].sum().reindex(cat.index, fill_value=0)
    datos = cat[NIVELES_CATALOGO].assign(delitos=por_id)
    vigente = catalogo_vigente(d)
    frecuencias = {}
    for i, nivel in enumerate(NIVELES_CATALOGO):
        columnas = NIVELES_CATALOGO[:i + 1]
        claves = vigente[columnas].drop_duplicates()
        indice = pd.MultiIndex.from_frame(claves) if len(columnas) > 1 else pd.Index(claves[nivel], name=nivel)
        frecuencias[nivel] = datos.groupby(columnas)["delitos"].sum().reindex(indice, fill_value=0).sort_index()
    return frecuencias


def opciones_delito(d: Datos, tipo: Optional[str] = None, subtipo: Optional[str] = None) -> list:
    """Opciones del filtro de delito, de la más a la menos frecuente en el país en los últimos 12 meses.

    Sin argumentos, los tipos; con ``tipo``, sus subtipos; con ``tipo`` y ``subtipo``, sus modalidades.
    """
    frecuencias = _frecuencias(d.marca)
    if tipo is None:
        serie = frecuencias["tipo"]
    elif subtipo is None:
        serie = frecuencias["subtipo"].loc[tipo]
    else:
        serie = frecuencias["modalidad"].loc[(tipo, subtipo)]
    orden = serie.reset_index().set_axis(["nombre", "delitos"], axis=1)
    return orden.sort_values(["delitos", "nombre"], ascending=[False, True])["nombre"].tolist()


def nivel_desglose(d: Datos, ids, nivel_delito: Optional[str], sin_filtro: str = "tipo") -> Optional[str]:
    """Nivel en que se dividen los delitos elegidos: el siguiente con más de una categoría.

    Sin filtro de delito se usa ``sin_filtro``. Devuelve None si el delito elegido no tiene subcategorías.
    """
    if nivel_delito is None:
        return sin_filtro
    cat = catalogo_vigente(d)
    cat = cat[cat.index.isin(ids)]
    for nivel in NIVELES_CATALOGO[NIVELES_CATALOGO.index(nivel_delito) + 1:]:
        if cat[f"etiqueta_{nivel}"].nunique() > 1:
            return nivel
    return None


def delito_de_categorias(d: Datos, tipo: Optional[str] = None, subtipo: Optional[str] = None,
                         modalidad: Optional[str] = None) -> tuple:
    """(ids, nombre, nivel) del delito. Con modalidad, ``subtipo`` es el subtipo al que pertenece.

    El nombre es el del nivel más detallado; una modalidad lleva antes su subtipo («Robo a negocio › Con
    violencia»). Sin tipo, todos los delitos.
    """
    if tipo is None:
        return None, TODOS_LOS_DELITOS, None
    if modalidad is not None:
        return ids_delito(d, tipo, subtipo, modalidad), f"{subtipo or tipo} › {modalidad}", "modalidad"
    if subtipo is not None:
        return ids_delito(d, tipo, subtipo), subtipo, "subtipo"
    return ids_delito(d, tipo), tipo, "tipo"


def categorias_vigentes(d: Datos, tipo: Optional[str], subtipo: Optional[str] = None,
                        modalidad: Optional[str] = None) -> bool:
    """True si las categorías existen en el catálogo vigente (las que ofrece el filtro de delito)."""
    if tipo is None:
        return subtipo is None and modalidad is None
    cat = catalogo_vigente(d)
    cat = cat[cat["tipo"] == tipo]
    if subtipo is not None:
        cat = cat[cat["subtipo"] == subtipo]
    if modalidad is not None:
        cat = cat[cat["modalidad"] == modalidad]
    return not cat.empty


def periodos_anuales(d: Datos) -> list:
    """(etiqueta, inicio, fin) de cada año completo y del acumulado del año en curso, del más antiguo al más reciente."""
    periodos = []
    for anio in sorted({f.year for f in d.fechas}):
        inicio, fin = pd.Timestamp(f"{anio}-01-01"), min(pd.Timestamp(f"{anio}-12-01"), d.fechas[-1])
        if inicio < d.fechas[0]:
            continue
        mes = dx.MESES[fin.month - 1].lower()
        etiqueta = (str(anio) if fin.month == 12 else f"{anio} (enero)" if fin.month == 1
                    else f"{anio} (enero a {mes})")
        periodos.append((etiqueta, inicio, fin))
    return periodos


def posiciones_anuales(d: Datos, unidades, ids=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Posición de cada unidad entre ``unidades`` (1 = la tasa más alta) en cada año.

    Regresa las posiciones y las tasas (filas: periodos de ``periodos_anuales``; columnas: unidades). Las
    unidades sin población o sin cifras en un año quedan sin posición ese año.
    """
    conteos, poblacion = series(d, unidades, ids)
    posiciones, tasas = {}, {}
    for etiqueta, inicio, fin in periodos_anuales(d):
        delitos = conteos.loc[inicio:fin].sum(min_count=1)
        tasa = delitos / poblacion.loc[inicio:fin].mean() * 100_000
        tasas[etiqueta] = tasa
        posiciones[etiqueta] = tasa.rank(ascending=False, method="min")
    return pd.DataFrame(posiciones).T, pd.DataFrame(tasas).T


def solo_desde_cambio(d: Datos, ids) -> bool:
    """True si el filtro de delito solo existe desde el cambio de metodología (no hay cifras anteriores)."""
    return (ids is not None and len(ids) > 0 and d.cambio_metodologia is not None
            and not d.catalogo.loc[list(ids), "en_anterior"].any())


def vigencia(d: Datos, nivel: str) -> pd.DataFrame:
    """Por cada categoría del nivel: si existe en la metodología anterior (en_anterior) y en la RNID (en_rnid)."""
    return d.catalogo.groupby(f"etiqueta_{nivel}")[["en_anterior", "en_rnid"]].any()


def ids_por_etiqueta(d: Datos, nivel: str, etiqueta: str, ids=None) -> tuple:
    cat = d.catalogo[d.catalogo[f"etiqueta_{nivel}"] == etiqueta]
    if ids is not None:
        cat = cat[cat.index.isin(ids)]
    return tuple(int(i) for i in cat.index)


def tabla_tendencia(d: Datos, unidades, nivel: str, meses: int, min_delitos: int,
                    ids=None) -> tuple[pd.DataFrame, int, int]:
    """Compara los últimos `meses` meses contra los `meses` anteriores para cada unidad y delito.

    Regresa la tabla ordenada por cambio porcentual, cuántas filas se omitieron por no tener delitos en el
    periodo anterior (el cambio porcentual no se puede calcular) y cuántas por corresponder a categorías que
    solo existen en una de las dos metodologías, cuando los periodos incluyen el cambio de metodología.
    """
    fin = d.fechas[-1]
    inicio_actual = fin - pd.DateOffset(months=meses - 1)
    inicio_previo = inicio_actual - pd.DateOffset(months=meses)
    filas = d.delitos[d.delitos["fecha"] >= inicio_previo]
    if ids is not None:
        filas = filas[filas["id_delito"].isin(ids)]
    miembros = pd.DataFrame([(c, u.nombre) for u in unidades for c in u.cves], columns=["cve_mun", "zona"])
    datos = filas.merge(miembros, on="cve_mun")
    datos["delito"] = datos["id_delito"].map(d.catalogo[f"etiqueta_{nivel}"])
    datos["periodo"] = np.where(datos["fecha"] >= inicio_actual, "actual", "previo")

    tabla = (datos.groupby(["zona", "delito", "periodo"])["delitos"].sum()
             .unstack("periodo", fill_value=0).reindex(columns=["previo", "actual"], fill_value=0)
             .rename_axis(columns=None).reset_index())
    tabla = tabla[tabla[["previo", "actual"]].max(axis=1) >= min_delitos]
    no_comparables = 0
    if ventana_cruza_cambio(d, meses):
        existe = vigencia(d, nivel)
        en_ambas = tabla["delito"].isin(existe.index[existe["en_anterior"] & existe["en_rnid"]])
        no_comparables = int((~en_ambas).sum())
        tabla = tabla[en_ambas]
    sin_base = int((tabla["previo"] == 0).sum())
    tabla = tabla[tabla["previo"] > 0].copy()
    tabla["cambio_pct"] = (tabla["actual"] - tabla["previo"]) / tabla["previo"] * 100
    pob_actual = d.poblacion.loc[inicio_actual:fin].mean()
    pob = {u.nombre: pob_actual.reindex(list(u.cves)).sum(min_count=1) for u in unidades}
    tabla["tasa_actual"] = tabla["actual"] / tabla["zona"].map(pob).astype("float64") * 100_000
    tabla = tabla.sort_values(["cambio_pct", "actual"], ascending=False, ignore_index=True)
    return tabla, sin_base, no_comparables


def ventana_cruza_cambio(d: Datos, meses: int) -> bool:
    if d.cambio_metodologia is None:
        return False
    inicio = d.fechas[-1] - pd.DateOffset(months=2 * meses - 1)
    return inicio < d.cambio_metodologia <= d.fechas[-1]


def mes_texto(fecha) -> str:
    fecha = pd.Timestamp(fecha)
    return f"{dx.MESES[fecha.month - 1].lower()} {fecha.year}"


# ----------------------------------------------------------------------------- descarga desde la app

@st.cache_resource
def _candado_descarga() -> threading.Lock:
    return threading.Lock()


@st.cache_resource
def _estado_revision() -> dict:
    return {"ultima": 0.0}


def descargar_desde_app(forzar: bool = False, automatica: bool = False) -> bool:
    """Descarga/actualiza los datos mostrando el avance. Regresa True si terminó bien.

    En una actualización automática fallida no se muestra el detalle técnico a quien usa la aplicación:
    solo se indica con qué datos se continúa (la falla queda registrada por el flujo diario de GitHub).
    """
    with st.status("Descargando datos del SESNSP y CONAPO…", expanded=True) as estado:
        barra = st.progress(0.0)
        texto = st.empty()

        def progreso(mensaje: str, fraccion: Optional[float] = None) -> None:
            texto.write(mensaje)
            if fraccion is not None:
                barra.progress(float(min(max(fraccion, 0.0), 1.0)))

        marca_inicial = dx.marca_datos()
        habia_datos = dx.datos_disponibles()
        try:
            with _candado_descarga():  # si otra sesión ya está descargando, espera a que termine
                if not forzar and dx.datos_disponibles() and dx.marca_datos() != marca_inicial:
                    progreso("Otra sesión acaba de actualizar los datos.", 1.0)
                else:
                    dx.actualizar_datos(forzar=forzar, progreso=progreso)
            _estado_revision()["ultima"] = time.time()
        except dx.ErrorDatos as error:
            if not habia_datos and dx.datos_disponibles():
                # Se obtuvo la copia de respaldo, pero no la publicación más reciente del SESNSP:
                # se trabaja con la copia y se vuelve a intentar en la siguiente revisión.
                _estado_revision()["ultima"] = time.time()
                estado.update(label="Datos listos (copia de respaldo)", state="complete", expanded=False)
                cargar_datos.clear()
                return True
            if automatica and habia_datos:
                estado.update(label="No fue posible obtener la publicación más reciente del SESNSP; se continúa "
                                    f"con los datos hasta {mes_texto(dx.leer_metadata()['ultimo_mes'])}.",
                              state="error", expanded=False)
                return False
            estado.update(label="No fue posible descargar los datos", state="error")
            st.error(str(error))
            return False
        estado.update(label="Datos listos", state="complete", expanded=False)
    cargar_datos.clear()
    return True


def revisar_actualizacion_automatica() -> None:
    """Cada pocas horas busca datos nuevos del SESNSP y, si hay, los descarga."""
    if not ACTUALIZAR_AUTOMATICAMENTE:
        return
    revision = _estado_revision()
    if time.time() - revision["ultima"] < HORAS_ENTRE_REVISIONES * 3600:
        return
    revision["ultima"] = time.time()  # aunque falle, no se reintenta en cada clic
    try:
        hay_nuevo, _ = dx.revisar_actualizacion()
    except Exception:  # sin internet o la página no responde: se sigue con los datos que hay
        return
    if hay_nuevo:
        st.info("El SESNSP publicó datos nuevos; la descarga está en curso.")
        descargar_desde_app(automatica=True)
