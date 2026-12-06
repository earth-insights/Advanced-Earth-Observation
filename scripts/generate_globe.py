"""Generate the site's self-contained orthographic globe using only stdlib.

Land source: Natural Earth, 1:110m physical land, public domain.
https://www.naturalearthdata.com/about/terms-of-use/
The input is a Natural Earth GeoJSON FeatureCollection; no web access is used.
"""

import argparse
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

CX, CY, R = 280.0, 224.0, 172.0
LON0, LAT0 = map(math.radians, (110.0, 18.0))


def vector(lon, lat):
    lam, phi = math.radians(lon) - LON0, math.radians(lat)
    return (math.cos(phi) * math.sin(lam),
            math.cos(LAT0) * math.sin(phi) - math.sin(LAT0) * math.cos(phi) * math.cos(lam),
            math.sin(LAT0) * math.sin(phi) + math.cos(LAT0) * math.cos(phi) * math.cos(lam))


def xy(v):
    return CX + R * v[0], CY - R * v[1]


def point(v):
    x, y = xy(v)
    return f"{x:.2f},{y:.2f}"


def horizon(a, b):
    t = a[2] / (a[2] - b[2])
    x, y = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
    length = math.hypot(x, y)
    return x / length, y / length, 0.0


def densify(ring):
    result = []
    for a, b in zip(ring, ring[1:]):
        dl = (b[0] - a[0] + 180) % 360 - 180
        steps = max(1, math.ceil(max(abs(dl), abs(b[1] - a[1])) / 1.25))
        for j in range(steps):
            t = j / steps
            result.append(vector(a[0] + dl * t, a[1] + (b[1] - a[1]) * t))
    return result


def land_path(ring):
    vertices = densify(ring)
    if len(vertices) < 3 or not any(v[2] >= 0 for v in vertices):
        return ""
    if all(v[2] >= 0 for v in vertices):
        return "M" + "L".join(map(point, vertices)) + "Z"
    # Start behind the limb, so every front-side run has an explicit entry.
    start = next(i for i, v in enumerate(vertices) if v[2] < 0)
    vertices = vertices[start:] + vertices[:start] + [vertices[start]]
    pieces, run = [], []
    for a, b in zip(vertices, vertices[1:]):
        if a[2] < 0 <= b[2]:
            run = [horizon(a, b), b]
        elif a[2] >= 0 and b[2] >= 0:
            run.append(b)
        elif a[2] >= 0 > b[2]:
            run.append(horizon(a, b))
            first, last = run[0], run[-1]
            angle = math.atan2(last[0] * first[1] - last[1] * first[0],
                               last[0] * first[0] + last[1] * first[1])
            # The visible piece closes on the true orthographic horizon.
            sweep = 0 if angle > 0 else 1
            pieces.append("M" + "L".join(map(point, run)) +
                          f"A{R:g},{R:g} 0 0 {sweep} {point(first)}Z")
            run = []
    return "".join(pieces)


def grid_path(coordinates):
    commands, drawing = [], False
    previous = None
    for lon, lat in coordinates:
        current = vector(lon, lat)
        visible = current[2] >= 0
        if visible:
            if not drawing:
                if previous is not None:
                    commands.append("M" + point(horizon(previous, current)))
                    commands.append("L" + point(current))
                else:
                    commands.append("M" + point(current))
                drawing = True
            else:
                commands.append("L" + point(current))
        elif drawing:
            commands.append("L" + point(horizon(previous, current)))
            drawing = False
        previous = current
    return "".join(commands)


def generate(source, output):
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    land = []
    for feature in data["features"]:
        geometry = feature["geometry"]
        polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
        for polygon in polygons:
            d = "".join(land_path(ring) for ring in polygon)
            if d:
                land.append(f'<path d="{d}"/>')
    grid = []
    for lon in range(-180, 181, 20):
        grid.append(grid_path((lon, lat / 2) for lat in range(-180, 181)))
    for lat in range(-80, 81, 20):
        grid.append(grid_path((lon / 2, lat) for lon in range(-360, 361)))
    graticule = "".join(f'<path d="{d}"/>' for d in grid)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="540" height="460" viewBox="0 0 540 460" fill="none" role="img" aria-labelledby="title desc">
  <title id="title">An open view of Earth</title>
  <desc id="desc">Orthographic globe centered on 110 degrees east and 18 degrees north, with real coastlines, a fine graticule and an orbital trace.</desc>
  <!-- Original illustration for Advanced Earth Observation. Land geometry: Natural Earth 1:110m land (public domain), https://www.naturalearthdata.com/about/terms-of-use/ -->
  <defs>
    <radialGradient id="sea" cx="31%" cy="23%" r="84%"><stop stop-color="#f7f8eb"/><stop offset=".58" stop-color="#e9efdd"/><stop offset="1" stop-color="#cddcc7"/></radialGradient>
    <linearGradient id="land" x1="162" y1="78" x2="428" y2="382" gradientUnits="userSpaceOnUse"><stop stop-color="#8da583"/><stop offset=".5" stop-color="#769371"/><stop offset="1" stop-color="#52775f"/></linearGradient>
    <radialGradient id="shade" cx="29%" cy="25%" r="77%"><stop offset=".6" stop-color="#173d2c" stop-opacity="0"/><stop offset="1" stop-color="#173d2c" stop-opacity=".15"/></radialGradient>
    <radialGradient id="halo"><stop offset=".65" stop-color="#dce8cb" stop-opacity=".35"/><stop offset="1" stop-color="#dce8cb" stop-opacity="0"/></radialGradient>
    <linearGradient id="orbit" x1="54" y1="224" x2="506" y2="224" gradientUnits="userSpaceOnUse"><stop stop-color="#7b956f" stop-opacity=".35"/><stop offset=".5" stop-color="#3d6d50"/><stop offset="1" stop-color="#7b956f" stop-opacity=".55"/></linearGradient>
    <filter id="soft" x="-40%" y="-100%" width="180%" height="300%"><feGaussianBlur stdDeviation="9"/></filter>
    <clipPath id="earth"><circle cx="280" cy="224" r="172"/></clipPath>
  </defs>
  <ellipse cx="286" cy="414" rx="116" ry="8" fill="#456843" opacity=".09" filter="url(#soft)"/>
  <circle cx="280" cy="224" r="207" fill="url(#halo)"/>
  <g stroke="#8ba17b" stroke-width=".65" opacity=".57"><path d="M73 92h7m-3.5-3.5v7"/><path d="M479 333h6m-3-3v6"/></g>
  <g fill="#849c77"><circle cx="130" cy="44" r="1.25" opacity=".65"/><circle cx="481" cy="119" r="1" opacity=".55"/><circle cx="67" cy="320" r="1" opacity=".6"/><circle cx="425" cy="414" r="1.1" opacity=".45"/></g>
  <ellipse cx="280" cy="224" rx="239" ry="65" transform="rotate(-24 280 224)" stroke="#a7b69a" stroke-width=".8" opacity=".67"/>
  <circle cx="280" cy="224" r="180" stroke="#d9e2ce" stroke-width=".6" stroke-dasharray="1 6"/>
  <circle cx="280" cy="224" r="172" fill="url(#sea)"/>
  <g clip-path="url(#earth)">
    <g stroke="#8ea481" stroke-width=".53" opacity=".39">{graticule}</g>
    <g fill="url(#land)" fill-rule="evenodd" stroke="#627f5d" stroke-width=".28" stroke-linejoin="round">{''.join(land)}</g>
    <g stroke="#f1f4e8" stroke-width=".45" opacity=".25">{graticule}</g>
    <circle cx="280" cy="224" r="172" fill="url(#shade)"/>
    <ellipse cx="228" cy="111" rx="100" ry="45" fill="#fffef4" opacity=".035" transform="rotate(-25 228 111)"/>
  </g>
  <circle cx="280" cy="224" r="172" stroke="#79946f" stroke-width=".8" opacity=".67"/>
  <path d="M519 224A239 65 0 0 1 41 224" transform="rotate(-24 280 224)" stroke="url(#orbit)" stroke-width="1.05"/>
  <g transform="translate(483 151) rotate(-24)"><rect x="-4" y="-4" width="8" height="8" rx="1" fill="#40694e"/><path d="M-10-2h5v4h-5zm15 0h5v4H5z" fill="#a8bb94" stroke="#f7f8f2" stroke-width=".65"/><path d="M0-8v3m0 10v3" stroke="#65865a" stroke-width=".8"/></g>
  <g stroke="#8d9f81" stroke-width=".6" opacity=".75"><path d="M436 90h38m-38 0-14 19"/><path d="M90 367h31l13-17"/></g>
  <g fill="#718169" font-family="ui-monospace, SFMono-Regular, Consolas, monospace" font-size="7.5" letter-spacing="1.1"><text x="438" y="81">110°E / 18°N</text><text x="47" y="383">A SHARED PLANET</text></g>
  <g stroke="#819574" stroke-width=".7" opacity=".55"><path d="M280 43v-6m0 374v-6M99 224h-6m374 0h-6"/></g>
</svg>
'''
    ET.fromstring(svg)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(svg, encoding="utf-8")
    print(f"Wrote {output}: {len(land)} land polygons, {len(svg):,} characters; XML valid.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geojson", help="Natural Earth land GeoJSON")
    parser.add_argument("output", help="Output SVG path")
    args = parser.parse_args()
    generate(args.geojson, args.output)
