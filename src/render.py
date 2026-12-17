"""Command line entry: python src/render.py manifest.json [-o out.mp4]."""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import render_manifest  # noqa: E402


def main():
    parser = argparse.ArgumentParser(
        description="Render captions, sticker overlays and sound effects onto vertical videos.")
    parser.add_argument("manifests", type=Path, nargs="+", help="one or more JSON manifests")
    parser.add_argument("-o", "--output", type=Path,
                        help="output .mp4 (single manifest) or folder (multiple manifests)")
    parser.add_argument("--no-master", action="store_true",
                        help="skip -16 LUFS loudness mastering")
    parser.add_argument("--no-preview", action="store_true", help="skip preview PNGs")
    args = parser.parse_args()
    for manifest in args.manifests:
        if args.output and args.output.suffix.lower() == ".mp4":
            if len(args.manifests) > 1:
                parser.error("use a folder for -o when rendering several manifests")
            target = args.output
        else:
            folder = args.output or manifest.resolve().parent / "out"
            target = folder / (manifest.stem + ".mp4")
        start = time.perf_counter()
        result = render_manifest(manifest, target, not args.no_master, not args.no_preview)
        result["seconds"] = round(time.perf_counter() - start, 2)
        print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
