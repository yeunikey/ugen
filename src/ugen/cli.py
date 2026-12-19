import argparse
import json
import sqlite3
import sys

import zstandard

from . import Options, Reader, build


def main():
    parser = argparse.ArgumentParser(prog="ugen")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("build", help="compile a regional GeoJSON map")
    create.add_argument("source")
    create.add_argument("-o", "--output", required=True)
    create.add_argument("--minzoom", type=int, default=0)
    create.add_argument("--maxzoom", type=int, default=14)
    create.add_argument("--lod-zooms", default="")
    create.add_argument("--compression", default="")
    create.add_argument("--spatial", action="store_true", help="write a v2 archive with viewport-local polygon fills")
    create.add_argument("--member-repair", action="store_true",
                        help="use the original whole-member repair for spatial archives")
    create.add_argument("--error-px", type=float, default=1)
    create.add_argument("--cell-zoom", type=int, default=None)
    create.add_argument(
        "--grid-bits",
        type=int,
        help="override the automatically chosen coordinate precision",
    )
    view = commands.add_parser("view", help="open an offline interactive map in your browser")
    view.add_argument("archive")
    view.add_argument("-o", "--output", help="save the standalone HTML preview")
    view.add_argument("--no-open", action="store_true", help="only print the preview path")
    for cmd in ("inspect", "export", "verify"):
        sub = commands.add_parser(cmd)
        sub.add_argument("archive")
        if cmd == "inspect":
            sub.add_argument("--web", action="store_true", help="open a local interactive map")
            sub.add_argument("--port", type=int, default=0, help="local web server port (default: automatic)")
        if cmd == "verify":
            sub.add_argument("--source")
        if cmd == "export":
            sub.add_argument("--zoom", type=int, required=True)
    args = parser.parse_args()
    try:
        if args.command != "build":
            from .web import resolve_archive
            args.archive = resolve_archive(args.archive)
        if args.command == "build":
            steps = tuple(map(int, args.lod_zooms.split(","))) if args.lod_zooms else ()
            build(
                args.source,
                args.output,
                Options(
                    args.minzoom,
                    args.maxzoom,
                    steps,
                    args.error_px,
                    args.compression,
                    args.cell_zoom,
                    args.grid_bits,
                    args.spatial,
                    not args.member_repair,
                ),
            )
        elif args.command == "inspect":
            from .web import serve
            archive = args.archive
            if args.web:
                if not 0 <= args.port <= 65535:
                    raise ValueError("port outside 0..65535")
                serve(archive, args.port)
            else:
                with Reader(archive) as reader:
                    print(json.dumps(reader.inspect(), ensure_ascii=False))
        elif args.command == "view":
            import webbrowser
            from .viewer import preview
            page = preview(args.archive, args.output)
            print(page)
            if not args.no_open:
                webbrowser.open(page.as_uri())
        elif args.command == "verify":
            from .verify import verify

            print(json.dumps(verify(args.archive, args.source), ensure_ascii=False))
        else:
            with Reader(args.archive) as r:
                obj = r.geojson(args.zoom)
                json.dump(obj, sys.stdout, ensure_ascii=False)
                print()
    except (ValueError, OSError, sqlite3.Error, zstandard.ZstdError) as e:
        parser.exit(1, f"ugen: {e}\n")


if __name__ == "__main__":
    main()
