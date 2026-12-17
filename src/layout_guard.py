"""Automatic safe-zone placement for overlays (avoids native text & our own overlays/captions)."""
import subprocess

CANDIDATES = (108, 225, 1685)
W, H = 270, 480
EDGE_LIMIT = 0.035
CAPTION_HALF_H = 68


def _sample_gray(source, timestamp):
    cmd = [
        "ffmpeg", "-v", "error", "-ss", f"{max(0.0, timestamp):.3f}", "-i", str(source),
        "-vf", f"scale={W}:{H}", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-",
    ]
    raw = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True).stdout
    if len(raw) < W * H:
        return None
    return raw


def _region_density(gray, sy0, sy1, sx0, sx1):
    hits = total = 0
    for y in range(sy0, sy1):
        row = y * W
        nxt = row + W
        for x in range(sx0, sx1):
            p = gray[row + x]
            if abs(gray[row + x + 1] - p) + abs(gray[nxt + x] - p) > 36:
                hits += 1
            total += 1
    return hits / total if total else 0.0


def band_edge_density(gray, y_center, band_h):
    """Measure peak text/logo edge ratio (full width & center zone) in 1080x1920 coords."""
    if gray is None:
        return 0.0
    sy0 = max(1, int((y_center - band_h / 2) * H / 1920))
    sy1 = min(H - 2, int((y_center + band_h / 2) * H / 1920))
    if sy1 <= sy0:
        return 0.0
    full = _region_density(gray, sy0, sy1, int(W * 0.06), int(W * 0.94))
    center = _region_density(gray, sy0, sy1, int(W * 0.28), int(W * 0.72))
    return max(full, center)


def _overlaps_time(a0, a1, b0, b1):
    return a0 < b1 - 1e-3 and b0 < a1 - 1e-3


def _programmatic_conflict(y_center, band_h, start, end, captions, other_overlays):
    top, bot = y_center - band_h / 2 - 12, y_center + band_h / 2 + 12
    for cap in captions:
        if not _overlaps_time(start, end, cap["start"], cap["end"]):
            continue
        cy = cap.get("y", 1490)
        if top < cy + CAPTION_HALF_H and bot > cy - CAPTION_HALF_H:
            return True
    for ov in other_overlays:
        if not _overlaps_time(start, end, ov["start"], ov["end"]):
            continue
        if ov.get("kind") in ("rays", "glitter", "haze"):
            continue
        oy, oh = ov["y"], ov["h"]
        if top < oy + oh / 2 and bot > oy - oh / 2:
            return True
    return False


def _slice_boundaries(data, start, end):
    cuts = {round(start, 3), round(end, 3)}
    if "segments" in data:
        cursor = 0.0
        for row in data["segments"]:
            cursor += (row["end"] - row["start"]) / row.get("speed", 1)
            if start < cursor < end:
                cuts.add(round(cursor, 3))
    for item in data.get("captions", []) + data.get("overlays", []):
        if item.get("auto_y"):
            continue
        for key in ("start", "end"):
            t = item.get(key)
            if t is not None and start < t < end:
                cuts.add(round(t, 3))
    pts = sorted(cuts)
    return [(pts[i], pts[i + 1]) for i in range(len(pts) - 1) if pts[i + 1] - pts[i] >= 0.25]


def choose_y(source, start, end, band_h, captions, other_overlays,
             candidates=CANDIDATES, edge_limit=EDGE_LIMIT):
    """Pick the cleanest Y position, or None if every candidate collides."""
    mid = (start + end) / 2
    gray = _sample_gray(source, mid) if source is not None else None
    best_y, best_score = None, None
    for idx, y in enumerate(candidates):
        if _programmatic_conflict(y, band_h, start, end, captions, other_overlays):
            continue
        density = band_edge_density(gray, y, band_h)
        if density <= edge_limit:
            return y
        # Keep least-busy fallback only if moderately clean
        score = density + idx * 0.015
        if density <= edge_limit * 1.6 and (best_score is None or score < best_score):
            best_y, best_score = y, score
    return best_y


def resolve_auto_layout(data, source):
    """Expand any overlay with auto_y=True into collision-free per-slice overlays."""
    overlays = data.get("overlays", [])
    if not any(o.get("auto_y") for o in overlays):
        return data
    captions = data.get("captions", [])
    fixed = [o for o in overlays if not o.get("auto_y")]
    resolved = list(fixed)
    for ov in overlays:
        if not ov.get("auto_y"):
            continue
        cands = tuple(ov.get("candidates", CANDIDATES))
        limit = float(ov.get("edge_limit", EDGE_LIMIT))
        slices = _slice_boundaries(data, ov["start"], ov["end"])
        placed = []
        for s0, s1 in slices:
            y = choose_y(source, s0, s1, ov["h"], captions, fixed, cands, limit)
            if y is None:
                continue
            if placed and placed[-1]["y"] == y and abs(placed[-1]["end"] - s0) < 0.05:
                placed[-1]["end"] = s1
            else:
                clone = {k: v for k, v in ov.items() if k not in ("auto_y", "candidates", "edge_limit")}
                clone.update(start=s0, end=s1, y=y)
                placed.append(clone)
        resolved.extend(placed)
    return dict(data, overlays=resolved)
