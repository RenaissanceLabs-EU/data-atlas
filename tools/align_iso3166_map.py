#!/usr/bin/env python3
"""Align assets/vendor/countries-110m.json to UN / ISO 3166-1 reference geometry.

Natural Earth 110m (world-atlas) uses a de facto control policy that places Crimea
(TopoJSON polygon [[163, 164]]) inside Russia (643) while sharing arc -164 with
Ukraine (804). To match the ISO 3166-1 country codes used throughout Open Data Atlas,
this script merges the shared arc cleanly into Ukraine (804) and verifies exact
topological closure.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOPO_PATH = os.path.join(ROOT, "assets", "vendor", "countries-110m.json")


def decode_arc(topo, idx):
    rev = idx < 0
    arc = topo["arcs"][~idx if rev else idx]
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    x = y = 0
    pts = []
    for dx, dy in arc:
        x += dx
        y += dy
        pts.append((x * sx + tx, y * sy + ty))
    return list(reversed(pts)) if rev else pts


def point_in_ring(lon, lat, ring):
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if ((y1 > lat) != (y2 > lat)) and (lon < (x2 - x1) * (lat - y1) / (y2 - y1 + 1e-12) + x1):
            inside = not inside
    return inside


def main():
    with open(TOPO_PATH, encoding="utf-8") as f:
        topo = json.load(f)

    geoms = topo["objects"]["countries"]["geometries"]
    ru = next(g for g in geoms if g.get("id") == "643")
    ua = next(g for g in geoms if g.get("id") == "804")

    # In TopoJSON, -164 == ~163 (arc 163 reversed, the shared Perekop Isthmus border),
    # and arc 164 is the Black Sea coastline of Crimea. Replacing -164 with 164 merges seamlessly.
    crimea_poly = [[163, 164]]
    if crimea_poly in ru["arcs"]:
        ru["arcs"].remove(crimea_poly)
        ua_ring = ua["arcs"][0]
        idx = ua_ring.index(-164)
        ua_ring[idx] = 164

    # Verify Ukraine ring is topologically closed (each arc end == next arc start)
    ua_ring = ua["arcs"][0]
    for i, a_idx in enumerate(ua_ring):
        cur = decode_arc(topo, a_idx)
        nxt = decode_arc(topo, ua_ring[(i + 1) % len(ua_ring)])
        assert abs(cur[-1][0] - nxt[0][0]) < 1e-6 and abs(cur[-1][1] - nxt[0][1]) < 1e-6, (
            f"Arc discontinuity between {a_idx} and {ua_ring[(i + 1) % len(ua_ring)]}"
        )

    # Verify Simferopol, Crimea (34.10 E, 44.95 N) is inside Ukraine (804) and NOT Russia (643)
    ua_pts = [p for a in ua_ring for p in decode_arc(topo, a)]
    assert point_in_ring(34.10, 44.95, ua_pts), "Crimea point not inside Ukraine!"
    for poly in ru["arcs"]:
        ru_pts = [p for a in poly[0] for p in decode_arc(topo, a)]
        assert not point_in_ring(34.10, 44.95, ru_pts), "Crimea point still inside Russia!"

    with open(TOPO_PATH, "w", encoding="utf-8") as f:
        json.dump(topo, f, separators=(",", ":"))
    print("Verified ISO 3166-1 alignment: Ukraine (804) closed ring OK; Crimea (34.10E, 44.95N) in Ukraine, not Russia.")


if __name__ == "__main__":
    main()
