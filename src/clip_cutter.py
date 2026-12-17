"""Frame-constrained cuts and loudness / stream checks. Input spans are half open."""
import json
import math
import re
import subprocess
from pathlib import Path

from video_composer import invoke, probe


def frame_plan(spans):
    prev = 0
    plan = []
    total = 0
    for a,b in spans:
        if not (math.isfinite(a) and math.isfinite(b) and prev <= a < b):
            raise ValueError("overlap or invalid source time")
        # Round cumulative time rather than accumulating a frame of error at every cut.
        total += b-a
        frames = round(total*30) - sum(row[2] for row in plan)
        if frames < 1:
            raise ValueError("empty cut")
        plan.append((a,b,frames))
        prev = b
    if not plan:
        raise ValueError("no retained segments")
    return plan


def _landscape(path, info):
    # FFmpeg autorotates before filtering, while probe reports coded dimensions.
    data = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream_side_data=rotation:stream_tags=rotate", "-of", "json", str(path)])
    stream = json.loads(data)["streams"][0]
    angle = next((item["rotation"] for item in stream.get("side_data_list", [])
                  if "rotation" in item), stream.get("tags", {}).get("rotate", 0))
    width, height = info["width"], info["height"]
    return height > width if float(angle) % 180 == 90 else width > height


_COVER = ("scale=1080:1920:force_original_aspect_ratio=increase:reset_sar=1:out_range=tv,"
          "crop=1080:1920")


def _layout(i, landscape, portrait):
    if not landscape:
        return "fps=30," + portrait
    return (f"fps=30,split=2[back{i}][front{i}];"
            f"[back{i}]scale=270:480:force_original_aspect_ratio=increase:reset_sar=1:out_range=tv,"
            f"crop=270:480,boxblur=6:2,eq=brightness=-0.08,scale=1080:1920:flags=bilinear[bg{i}];"
            f"[front{i}]scale=1080:1920:force_original_aspect_ratio=decrease:"
            f"reset_sar=1:out_range=tv[fg{i}];"
            f"[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p")


def cut(source, spans, dest, silent=False, intermediate=False, mute=None):
    args, filters, streams = [], [], []
    plan = frame_plan(spans)
    landscape = _landscape(source, probe(source))
    for i,(a,b,n) in enumerate(plan):
        args.extend(["-ss",str(a),"-t",f"{b-a:.6f}","-i",str(source)])
        # Limit both streams before padding; never pull a frame from a banned interval.
        layout = _layout(i, landscape, "scale=1080:1920:flags=bicubic,setsar=1,format=yuv420p")
        filters.append(f"[{i}:v]trim=end={b-a:.6f},setpts=PTS-STARTPTS,{layout},"
                       f"tpad=stop_mode=clone:stop=3,trim=end_frame={n},setpts=N/(30*TB)[v{i}]")
        length = n*1600
        filters.append(f"[{i}:a]atrim=end={b-a:.6f},asetpts=PTS-STARTPTS,"
                       "aresample=48000,aformat=channel_layouts=stereo,"
                       f"apad=whole_len={length},atrim=end_sample={length},asetpts=N/SR/TB,"
                       f"afade=t=in:d=0.004,afade=t=out:st={n/30-.006:.6f}:d=0.006[a{i}]")
        streams.append(f"[v{i}][a{i}]")
    filters.append("".join(streams)+f"concat=n={len(plan)}:v=1:a=1[v][a]")
    af = "volume=0" if silent else "anull"
    if mute:
        lo,hi = mute
        af += (f",aeval=exprs='val(ch)*if(between(t,{lo},{hi}),0,1)':c=same")
    filters.append("[a]"+af+"[music]")
    invoke([*args,"-filter_complex_threads","4","-filter_complex",";".join(filters),
            "-map","[v]","-map","[music]","-c:v","libx264","-preset",
            "ultrafast" if intermediate else "veryfast","-crf","14" if intermediate else "16",
            "-r","30","-c:a","aac","-b:a","256k","-ar","48000",
            "-movflags","+faststart",str(dest)],dest.parent)
    return streams_ok(dest,sum(x[2] for x in plan))


def streams_ok(path,frames):
    info = probe(path)
    shift = abs(info["audio"]-int(info["nb_frames"])/30)
    if (info["width"],info["height"],info["r_frame_rate"],int(info["nb_frames"])) != (
            1080,1920,"30/1",frames) or shift>1/30 or not path.stat().st_size:
        raise ValueError((path,info,frames))
    return dict(info,bytes=path.stat().st_size,av_delta_ms=round(shift*1000,3))


def measure(path,black=False):
    args = ["ffmpeg","-nostdin","-hide_banner","-nostats","-xerror","-i",str(path)]
    args += ["-vf","scale=270:480,blackdetect=d=0:pix_th=0.06:pic_th=0.99"] if black else ["-vn"]
    proc = subprocess.run(args+["-af","loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
                               "-f","null","-"],capture_output=True,check=True)
    log = proc.stderr.decode(errors="replace")
    stats = json.loads(log[log.rfind("{"):log.rfind("}")+1])
    return stats,re.findall(r"black_start:([0-9.]+)",log)


def master(path, dest, frames):
    stats,_ = measure(path)
    alg = ("loudnorm=I=-16:TP=-1.5:LRA=11:linear=true:"
           f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
           f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
           f"offset={stats['target_offset']},aresample=48000,apad,atrim=end_sample={frames*1600},asetpts=N/SR/TB")
    invoke(["-i",str(path),"-map","0:v","-map","0:a","-c:v","copy","-af",alg,
            "-c:a","aac","-b:a","224k","-movie_timescale","48000",
            "-movflags","+faststart",str(dest)],dest.parent)
    result = streams_ok(dest,frames)
    if result["av_delta_ms"]>1:
        raise ValueError(result)
    final,black = measure(dest,True)
    result.update(lufs=float(final["input_i"]),true_peak=float(final["input_tp"]),black=black)
    # Black frames are reported, not fatal: fades and dark scenes are legitimate.
    if abs(result["lufs"]+16)>1:
        raise ValueError(result)
    return result

def concatenate(inputs, dest):
    """Decode only the selected windows. Quantize cumulative edits to 30 fps."""
    args, graph, pairs = [], [], []
    elapsed = frames = 0
    for i, (path, row) in enumerate(inputs):
        start, end = row["start"], row["end"]
        speed, gain = row.get("speed", 1), row.get("gain_db", 0)
        if not (all(type(x) in (int, float) and math.isfinite(x)
                    for x in (start, end, speed, gain)) and 0 <= start < end
                and .5 <= speed <= 2 and -60 <= gain <= 6):
            raise ValueError("invalid segment")
        info = probe(path)
        if end > info["duration"]:
            raise ValueError("segment exceeds source")
        duration = end - start
        elapsed += duration / speed
        count = round(elapsed * 30) - frames
        if count < 1:
            raise ValueError("empty segment")
        frames += count
        samples = count * 1600
        args.extend(["-ss", str(start), "-t", f"{duration:.8f}", "-i", str(path)])
        layout = _layout(i, _landscape(path, info), _COVER + ",format=yuv420p")
        graph.append(
            f"[{i}:v]trim=end={duration:.8f},setpts=(PTS-STARTPTS)/{speed},{layout},"
            "setrange=tv,tpad=stop_mode=clone:stop=4,"
            f"trim=end_frame={count},settb=1/30,setpts=N[v{i}]")
        volume = "0" if row.get("mute") else f"{gain}dB"
        # Even at 1x, atempo can move transients by several milliseconds.
        tempo = "" if speed == 1 else f"atempo={speed},"
        graph.append(
            f"[{i}:a]atrim=end={duration:.8f},asetpts=PTS-STARTPTS,aresample=48000,"
            f"aformat=channel_layouts=stereo,volume={volume},{tempo}"
            f"apad=whole_len={samples},atrim=end_sample={samples},asetpts=N/SR/TB,"
            f"afade=in:d=0.006,afade=out:st={count/30-.012:.7f}:d=0.012[a{i}]")
        pairs.append(f"[v{i}][a{i}]")
    graph.append("".join(pairs)+f"concat=n={len(inputs)}:v=1:a=1[v][a]")
    invoke([*args, "-filter_complex_threads", "4", "-filter_complex", ";".join(graph),
            "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast",
            "-crf", "14", "-r", "30", "-pix_fmt", "yuv420p", "-color_range", "tv", "-c:a", "aac", "-b:a", "256k", str(dest)], dest.parent)
    return streams_ok(dest, frames)
