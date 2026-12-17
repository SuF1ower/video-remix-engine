"""Generic manifest validation and render pipeline (1080x1920, 30 fps output)."""
import json
import math
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from ass_builder import build, clean
from audio_mixer import mix
from clip_cutter import concatenate, cut, master
from layout_guard import resolve_auto_layout
from video_composer import compose, invoke, probe

HOME = Path(__file__).resolve().parents[1]
RULES = HOME / "rules"
SOUNDS = ("cash", "boom", "whoosh", "ding", "pop", "triple_ping", "choir",
          "coin_shower", "confetti", "tv_bars")
OVERLAYS = ("strip", "live", "live_pill", "cta_live", "science_frame", "price", "blast",
            "basket", "word", "flower", "pill", "banner", "coin_rain", "confetti_burst",
            "speed_lines", "plus_one", "comment_card", "callout_tag", "arrow", "rays",
            "glitter", "haze", "laundry", "tv_bars")
TEXT_OVERLAYS = ("word", "price", "blast", "banner", "pill", "callout_tag", "comment_card")
TWO_LINE = ("banner", "live", "live_pill", "cta_live", "science_frame")
VARIANTS = ("bubble_talk", "variety_3d", "stamp_alert", "memo_tape", "bar_neon", "ribbon_pink")
COLORS = ("yellow", "pink", "gold", "rose", "lemon", "red", "orange")


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def numeric(x):
    return type(x) in (int, float) and math.isfinite(x)


def load_rules(names):
    """Each rule file: {"banned_copy": [regex, ...], "banned_sources": [file name, ...]}."""
    merged = {"banned_copy": [], "banned_sources": []}
    for name in names or []:
        path = Path(name) if str(name).endswith(".json") else RULES / f"{name}.json"
        check(path.is_file(), f"rules not found: {name}")
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        for key in merged:
            merged[key] += data.get(key, [])
    return merged


def resolve(base, value):
    path = Path(value)
    return (path if path.is_absolute() else base / path).resolve()


def check_copy(data, rules):
    if not rules["banned_copy"]:
        return
    fields = [str(e.get(k, "")) for e in data["captions"] + data["overlays"]
              for k in ("text", "line", "accent")]
    # Match across subtitle boundaries after removing punctuation and spaces.
    body = re.sub(r"[^\w.%]", "", unicodedata.normalize("NFKC", "".join(fields)))
    for pattern in rules["banned_copy"]:
        hit = re.search(pattern, body, re.IGNORECASE)
        check(not hit, f"banned copy: {hit.group(0) if hit else ''}")


def validate(data, duration, rules=None):
    rules = rules or {"banned_copy": [], "banned_sources": []}
    check(data.get("style", "bold") in ("serif", "bold"), "style")
    limit = data.get("max_duration")
    if limit is not None:
        check(numeric(limit) and 0 < duration <= limit, "duration exceeds max_duration")
    max_chars = data.get("caption_max_chars", 16)
    for key in ("captions", "overlays", "sounds"):
        check(isinstance(data.get(key, []), list), key)
    check_copy(data, rules)
    if data.get("bgm") is not None:
        check(numeric(data["bgm"]) and -30 <= data["bgm"] <= -12, "bgm level (-30..-12 dBFS)")
    if data.get("loudness_target") is not None:
        check(numeric(data["loudness_target"]) and -30 <= data["loudness_target"] <= -8,
              "loudness_target")
    for key in ("captions", "overlays", "sounds"):
        for e in data.get(key, []):
            t = e.get("start")
            check(numeric(t) and 0 <= t < duration, f"{key} start {t} outside 0..{duration:.2f}")
            if key == "sounds":
                check(numeric(e.get("db")) and -30 <= e["db"] <= -6, "sound db (-30..-6)")
                if "wav" in e:
                    check(re.fullmatch(r"[\w-]+\.wav", e["wav"]), "wav name")
                else:
                    check(e.get("kind") in SOUNDS, f"sound kind: {e.get('kind')}")
                continue
            check(numeric(e.get("end")) and t < e["end"] <= duration + .01, f"{key} end")
            for k in ("text", "line", "accent"):
                if k in e:
                    check(isinstance(e[k], str) and not re.search(r"[{}\\\r\n]", e[k]), "text")
            check(type(e.get("size", 72)) is int and 16 <= e.get("size", 72) <= 200, "size")
            check(type(e.get("y", 0)) is int and 0 <= e.get("y", 0) <= 1920, "y")
            if key == "captions":
                text = clean(e["text"])
                check(1 <= len(text.replace(" ", "")) <= max_chars, "caption length: " + text)
                check(e.get("accent", "") in text, "accent must be a substring of text")
                check(e.get("effect", "cut") in ("cut", "bounce", "wipe", "title"), "effect")
                check(e.get("color", "yellow") in COLORS, "color")
                continue
            check(e.get("kind") in OVERLAYS, f"overlay kind: {e.get('kind')}")
            if e["kind"] == "callout_tag":
                check(e.get("variant", "ribbon_pink") in VARIANTS, "callout variant")
            check(type(e.get("x")) is int and 0 <= e["x"] <= 1080 and "y" in e, "position")
            check(all(type(e.get(k)) is int and 0 < e[k] <= lim and e[k] % 2 == 0
                      for k, lim in (("w", 1080), ("h", 1920))), "w/h must be even ints")
            check(e.get("motion", "still") in ("rise", "pulse", "slide", "still", "fall"), "motion")
            check(numeric(e.get("angle", 0)) and
                  re.fullmatch("#[0-9a-fA-F]{6}", e.get("color", "#ffffff")), "graphic")
            if e["kind"] in TEXT_OVERLAYS:
                check(bool(e.get("text")), "overlay text")
            if e["kind"] in TWO_LINE:
                check(bool(e.get("text") and e.get("line")), "overlay needs text and line")
    prev = 0
    for a, b, z in data.get("zoom", []):
        check(all(numeric(v) for v in (a, b, z)) and prev <= a < b <= duration and .5 <= z <= 1.5,
              "zoom")
        prev = b


def segments(data, base):
    """Normalize every input form into [(path, row)] so any size / fps / orientation works."""
    if data.get("segments"):
        rows = data["segments"]
    else:
        check(isinstance(data.get("source"), str), "need segments or source")
        path = resolve(base, data["source"])
        check(path.is_file(), f"missing source: {path}")
        spans = data.get("spans") or [[0, probe(path)["duration"]]]
        rows = [dict(source=data["source"], start=a, end=b) for a, b in spans]
    out = []
    for row in rows:
        path = resolve(base, row["source"])
        check(path.is_file(), f"missing source: {path}")
        out.append((path, row))
    return out


def render_manifest(manifest, output, master_audio=True, previews=True):
    manifest = Path(manifest).resolve()
    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    data.setdefault("style", "bold")
    for key in ("captions", "overlays", "sounds"):
        data.setdefault(key, [])
    rules = load_rules(data.get("rules"))
    inputs = segments(data, manifest.parent)
    banned = set(rules["banned_sources"])
    check(all(p.name not in banned for p, _ in inputs), "banned source")
    target = Path(output).resolve()
    check(target.suffix.lower() == ".mp4" and all(target != p for p, _ in inputs),
          "output must be a new .mp4 path")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        stage = Path(temp)
        ready = stage / "normalized.mp4"
        concatenate(inputs, ready)
        composed = stage / "composed.mp4"
        info = _render(data, ready, composed, rules)
        final = stage / "final.mp4"
        stats = master(composed, final, int(info["nb_frames"])) if master_audio else dict(info)
        shutil.copyfile(final if master_audio else composed, target)
    shots = []
    if previews:
        folder = target.parent / "previews"
        folder.mkdir(exist_ok=True)
        times = data.get("preview") or [stats["duration"] * f for f in (.2, .5, .8)]
        for i, t in enumerate(times, 1):
            check(0 <= t < stats["duration"], "preview timestamp")
            image = folder / f"{target.stem}_{i:02}.png"
            invoke(["-ss", str(t), "-i", str(target), "-frames:v", "1", str(image)], folder)
            shots.append(str(image))
    return dict(stats, output=str(target), previews=shots)


def _render(data, source, target, rules):
    meta = probe(source)
    data = resolve_auto_layout(data, source)
    validate(data, meta["duration"], rules)
    with tempfile.TemporaryDirectory(dir=target.parent) as private:
        folder = Path(private)
        (folder / "type.ass").write_text(build(data), encoding="utf-8-sig")
        subprocess.run(["node", str(HOME / "src" / "overlay_renderer.mjs")], cwd=folder,
                       input=json.dumps(data["overlays"]).encode(), check=True)
        mix(folder, source, data, meta["duration"])
        compose(folder, source, data["overlays"], data.get("zoom", []))
        got = probe(folder / "result.mp4")
        check((got["width"], got["height"]) == (1080, 1920)
              and got["nb_frames"] == meta["nb_frames"], "output check")
        shutil.copyfile(folder / "result.mp4", target)
        return got


__all__ = ["render_manifest", "validate", "load_rules", "cut"]
