"""Draw the README figure from the three exported GeoJSON snapshots."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
svg = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 414" width="1200" height="414">
<title>ugen • Progressive refinement of the Willow line</title>
<defs><pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
<path d="M32 0H0V32" fill="none" stroke="#203b48"/></pattern></defs>
<rect width="1200" height="414" rx="20" fill="#0c202c"/>
<g font-family="Arial, sans-serif" fill="#f1f8f8">
<text x="40" y="77" font-size="68" letter-spacing="-3" font-weight="700">ugen<tspan fill="#67efc0">.</tspan></text>
<text x="1156" y="70" text-anchor="end" font-size="24" fill="#afc9d4">GeoJSON  →  uLOD</text>
<rect x="0" y="112" width="1200" height="214" fill="url(#grid)"/>
<path d="M400 112V326M800 112V326" stroke="#385261"/>''']
previous = set()
for i, zoom in enumerate((6, 9, 12)):
    path = root / f"examples/river-z{zoom}.geojson"
    coords = json.loads(path.read_text())["features"][0]["geometry"]["coordinates"]
    points = [(round(40+i*400+(x-71.4)*1970, 2), round(220-(y-51.14)*3200, 2)) for x,y in coords]
    line = " ".join(f"{x},{y}" for x,y in points)
    svg.append(f'<polyline points="{line}" stroke="#70ebc1" stroke-width="4" stroke-linejoin="round" fill="none"/>')
    for (x,y), p in zip(points, coords):
        old = tuple(p) in previous
        color = "#f8c571" if old else "#70ebc1"
        radius = 5 if old or i < 2 else 2.3
        svg.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{color}" stroke="#0c202c" stroke-width="1"/>')
    count = len(coords)
    svg.append(f'<text x="{40+i*400}" y="375" font-size="25" font-weight="bold">z{zoom}</text>')
    svg.append(f'<text x="{359+i*400}" y="375" text-anchor="end" font-size="22" fill="#afc9d4">{count} vertices <tspan fill="#70ebc1">  +{count-len(previous)}</tspan></text>')
    previous = set(map(tuple, coords))
(root / "docs/river.svg").write_text("\n".join(svg + ["</g></svg>"])+"\n")
