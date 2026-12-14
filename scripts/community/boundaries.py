"""Build the offline map layer from ABS ASGS Edition 3 SA2 polygons (GDA2020)."""
import hashlib
import json
from pathlib import Path

import numpy as np
import shapefile
import shapely
from pyproj import Transformer
from shapely.geometry import shape

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "data/raw/abs/boundaries/SA2_2021_AUST_SHP_GDA2020.zip"
TARGET = HERE / "sa2-map.json"
project = Transformer.from_crs(7844, 9473, always_xy=True).transform


def encode(geom):
    # Offset from the Albers origin in 20 m units. SVG has positive y downwards.
    parts = []
    bounds = [int(round(v / 20)) for v in geom.bounds]
    for poly in shapely.get_parts(geom):
        for ring in (poly.exterior, *poly.interiors):
            points = np.rint(np.array(ring.coords) / [20, -20]).astype(int)
            delta = np.diff(points, axis=0)[:-1]
            steps = delta[np.any(delta != 0, axis=1)]
            if len(steps) >= 2:
                parts.append("M%d %dl" % tuple(points[0]) + " ".join("%d %d" % tuple(p) for p in steps) + "z")
    if not parts:
        raise ValueError("Area collapsed during quantisation")
    return [bounds[0], -bounds[3], bounds[2], -bounds[1], "".join(parts)]


def main():
    layer = {}
    with shapefile.Reader(str(SOURCE)) as reader:
        for state in "123456789":
            geoms = {}
            for i, rec in enumerate(reader.iterRecords()):
                code = rec[0]
                if code[0] != state:
                    continue
                raw = reader.shape(i)
                if not raw.shapeType:
                    continue
                geom = shapely.transform(shape(raw.__geo_interface__), project, interleaved=False)
                # Omit tiny satellite islets while retaining the largest polygon of every SA2.
                polygons = sorted(shapely.get_parts(geom), key=lambda p: -p.area)
                geoms[code] = shapely.MultiPolygon([polygons[0], *[p for p in polygons[1:] if p.area >= 750000]])
            simplified = shapely.coverage_simplify(list(geoms.values()), tolerance=165)
            layer.update({code: encode(g) for code,g in zip(geoms,simplified)})
            print(state, len(layer), flush=True)
    if len(layer) != 2454:
        raise ValueError("Unexpected map coverage")
    payload = {"input_sha256":hashlib.sha256(SOURCE.read_bytes()).hexdigest(), "paths":layer}
    TARGET.write_text(json.dumps(payload,separators=(",",":")), encoding="utf-8")


if __name__ == "__main__":
    main()
