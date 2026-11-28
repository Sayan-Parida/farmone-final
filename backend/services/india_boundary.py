"""Country-boundary validation shared by FarmOne analysis endpoints."""

import json
from pathlib import Path


BOUNDARY_PATH = Path(__file__).resolve().parents[2] / "public" / "india-boundary.geojson"

with BOUNDARY_PATH.open(encoding="utf-8") as boundary_file:
    INDIA_GEOMETRY = json.load(boundary_file)["features"][0]["geometry"]


def _point_on_segment(lon: float, lat: float, start: list[float], end: list[float]) -> bool:
    """Treat a coordinate on the country border as inside India."""
    x1, y1 = start
    x2, y2 = end
    cross_product = (lon - x1) * (y2 - y1) - (lat - y1) * (x2 - x1)
    if abs(cross_product) > 1e-9:
        return False
    return min(x1, x2) - 1e-9 <= lon <= max(x1, x2) + 1e-9 and min(y1, y2) - 1e-9 <= lat <= max(y1, y2) + 1e-9


def _point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    for index, end in enumerate(ring):
        start = ring[index - 1]
        if _point_on_segment(lon, lat, start, end):
            return True
        x1, y1 = start
        x2, y2 = end
        crosses_ray = (y1 > lat) != (y2 > lat)
        if crosses_ray and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def is_within_india(lat: float, lon: float) -> bool:
    """Return whether a WGS84 coordinate falls within India's country geometry."""
    geometry_type = INDIA_GEOMETRY["type"]
    polygons = INDIA_GEOMETRY["coordinates"] if geometry_type == "MultiPolygon" else [INDIA_GEOMETRY["coordinates"]]

    for polygon in polygons:
        outer_ring, *holes = polygon
        if _point_in_ring(lon, lat, outer_ring) and not any(_point_in_ring(lon, lat, hole) for hole in holes):
            return True
    return False
