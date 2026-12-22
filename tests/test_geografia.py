"""Límites del INEGI incluidos en el repositorio (generados con herramientas/generar_mapas.py)."""
import pytest

from incidencia import geografia as geo


def _area_con_signo(anillo: list) -> float:
    """Positiva si el anillo va en sentido contrario a las agujas del reloj (longitud, latitud)."""
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(anillo, anillo[1:], strict=False)) / 2


def _poligonos(entidad: dict) -> list:
    geometria = entidad["geometry"]
    return [geometria["coordinates"]] if geometria["type"] == "Polygon" else geometria["coordinates"]


def test_estados_y_municipios_completos():
    estados, municipios = geo.estados(), geo.municipios()
    assert sorted(e["properties"]["cve_ent"] for e in estados) == list(range(1, 33))
    assert len(municipios) == 2478
    assert len({m["properties"]["cve_mun"] for m in municipios}) == 2478
    assert len(geo.municipios(14)) == 125
    assert all(m["properties"]["cve_mun"] // 1000 == m["properties"]["cve_ent"] for m in municipios)


def test_punto_interior_de_cada_municipio():
    puntos = geo.puntos_municipios()
    assert len(puntos) == 2478 and puntos[["x", "y"]].notna().all().all()
    guadalajara = puntos.loc[14039]
    assert guadalajara["cve_ent"] == 14
    assert guadalajara["x"] == pytest.approx(-103.35, abs=0.1) and guadalajara["y"] == pytest.approx(20.67, abs=0.1)


@pytest.mark.parametrize("nombre", ["estados", "municipios"])
def test_anillos_orientados_como_los_espera_d3(nombre):
    """Exterior en el sentido de las agujas del reloj y huecos al revés; si no, d3 rellena todo el mundo."""
    for entidad in geo._entidades(nombre):
        for poligono in _poligonos(entidad):
            assert _area_con_signo(poligono[0]) < 0, entidad["properties"]
            assert all(_area_con_signo(hueco) > 0 for hueco in poligono[1:]), entidad["properties"]
