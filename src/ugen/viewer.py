"""Create a standalone regional map preview with the archive's real LOD steps."""
import html
import json
import os
import re
import tempfile
from pathlib import Path

from .reader import Reader


def preview(archive, output=None):
    archive = Path(archive).resolve()
    if output is not None and (Path(output).suffix.lower() != ".html" or Path(output).resolve() == archive):
        raise ValueError("choose a separate .html file for the preview")
    with Reader(archive) as reader:
        for _ in reader.patches(reader.meta["zooms"][-1]):
            pass
        arcs = {arc: [[point[0], point[1], birth] for _, (birth, point) in sorted(vertices.items())]
                for arc, vertices in reader.vertices.items()}
        features = [record for _, page in reader.feature_pages() for _, record in page]
        data = dict(meta=reader.meta, arcs=arcs, features=features, name=archive.name)
    page = render_page(archive, data)
    if output is None:
        with tempfile.NamedTemporaryFile(prefix="ugen-",suffix=".html",delete=False,mode="w",encoding="utf8") as f:
            f.write(page)
            return Path(f.name)
    output = Path(output).resolve()
    with tempfile.NamedTemporaryFile(dir=output.parent,delete=False,mode="w",encoding="utf8") as f:
        tmp = Path(f.name)
        try:
            f.write(page)
            f.close()
            os.replace(tmp, output)
        finally:
            if tmp.exists():
                tmp.unlink()
    return output


def render_page(archive, data):
    assets = Path(__file__).with_name("view_assets")
    script = (assets / "leaflet.js").read_text().split("//# sourceMappingURL=")[0]
    parts = {"DATA": json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c"),
             "TITLE": html.escape(archive.name), "LEAFLET": script,
             "LICENSE": html.escape((assets / "LICENSE").read_text()),
             "CSS": (assets / "leaflet.css").read_text()}
    parts["SPATIAL"] = (assets / "spatial.js").read_text() if data["arcs"] is None and data["meta"]["version"] == 2 else ""
    return re.sub(r"@@(DATA|TITLE|LEAFLET|LICENSE|CSS|SPATIAL)@@", lambda m: parts[m[1]],
                  (assets / "map.html").read_text())
