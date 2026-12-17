"""FFmpeg boundary. All scratch paths are relative to a private working directory."""
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


def probe(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
    ])
    data = json.loads(result)
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    audio = next(s for s in data["streams"] if s["codec_type"] == "audio")
    return {key: video[key] for key in ("width", "height", "r_frame_rate", "nb_frames")} | {
        "pix_fmt": video["pix_fmt"], "video_codec": video["codec_name"],
        "audio_codec": audio["codec_name"], "sample_rate": audio["sample_rate"],
        "channels": audio["channels"], "duration": float(data["format"]["duration"]), "audio": float(audio["duration"])
    }


def invoke(args, cwd, gpu=False):
    init = ["-init_hw_device", "cuda=g:0", "-filter_hw_device", "g"] if gpu else []
    proc = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *init, *args],
                          cwd=cwd, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace")[-1400:])
    return proc.stdout


def alpha_trial(folder):
    # Straight-alpha PNG, hard core, 50% band and an antialiased diagonal.
    rgba = np.zeros((96, 128, 4), np.uint8)
    rgba[:, :, :3] = (20, 210, 255)
    alpha = np.zeros((96, 128), np.uint8)
    cv2.circle(alpha, (64, 48), 42, 128, -1, cv2.LINE_AA)
    cv2.circle(alpha, (64, 48), 25, 255, -1, cv2.LINE_AA)
    rgba[:, :, 3] = alpha
    (folder / "edge.png").write_bytes(cv2.imencode(".png", rgba)[1].tobytes())

    def sample(gpu):
        upload = ",hwupload" if gpu else ""
        down = ",hwdownload,format=yuv420p" if gpu else ""
        op = "overlay_cuda" if gpu else "overlay"
        graph = (f"[0:v]format=yuv420p{upload}[base];[1:v]format=yuva420p{upload}[ink];"
                 f"[base][ink]{op}=enable='between(t,0,0.04)'{down},format=rgb24")
        raw = invoke(["-f", "lavfi", "-i", "color=0x4278ac:s=128x96:r=30:d=0.1",
                      "-i", "edge.png", "-filter_complex", graph,
                      "-frames:v", "3", "-f", "rawvideo", "-"], folder, gpu)
        return np.frombuffer(raw, np.uint8).reshape(3, 96, 128, 3).astype(int)

    cpu = sample(False)
    stats = {"cpu_rgb": [cpu[0, 48, x].tolist() for x in (0, 30, 64)]}
    if abs(cpu[0, 48, 30] - (cpu[0, 48, 0]+cpu[0, 48, 64])/2).max() > 6:
        raise RuntimeError("CPU alpha reference failed")
    try:
        gpu = sample(True)
        diff = abs(cpu - gpu)
        edge = diff[0][(alpha > 0) & (alpha < 255)]
        stats.update(gpu_rgb=[gpu[0, 48, x].tolist() for x in (0, 30, 64)],
                     edge_mae=round(float(edge.mean()), 3), max_error=int(diff.max()))
        if edge.mean() > 3 or diff.max() > 12:
            raise RuntimeError("edge / timeline mismatch")
        return True, stats
    except (RuntimeError, ValueError) as err:
        return False, stats | {"fallback": str(err)}


def encode(folder, source, overlays, gpu, prefilter, encoder):
    args = ["-i", str(source), "-i", "mix.wav"]
    upload = ",hwupload" if gpu else ""
    down = ",hwdownload,format=yuv420p" if gpu else ""
    op = "overlay_cuda" if gpu else "overlay"
    graph = [f"[0:v]fps=30,scale=1080:1920,setsar=1,{prefilter}format=yuv420p{upload}[v0]"]
    for i, item in enumerate(overlays):
        args += ["-i", f"{i}.png"]
        x, y = item["x"]-item["w"]//2, item["y"]-item["h"]//2
        start, end = item["start"], item["end"]
        motion = item.get("motion", "still")
        if motion == "fall":
            y = f"{y}-1920+3840*(t-{start})/({end}-{start})"
        if motion == "rise":
            y = f"{y}+100*pow(max(0,1-(t-{start})/0.18),2)-35*(t-{start})"
        if motion == "pulse":
            y = f"{y}+10*sin(16*(t-{start}))"
        if motion == "slide":
            x = f"{x}+120*pow(max(0,1-(t-{start})/0.13),2)"
        graph += [f"[{i+2}:v]format=yuva420p{upload}[s{i}]",
                  f"[v{i}][s{i}]{op}=x='{x}':y='{y}':"
                  f"enable='gte(t,{start})*lt(t,{end})'[v{i+1}]"]
    graph.append(f"[v{len(overlays)}]null{down},ass=type.ass[out]")
    codec = (["h264_nvenc", "-preset", "p4", "-cq", "17", "-b:v", "0"]
             if encoder == "nvenc" else ["libx264", "-preset", "veryfast", "-crf", "17"])
    invoke([*args, "-filter_complex_threads", "4", "-filter_complex", ";".join(graph),
            "-map", "[out]", "-map", "1:a", "-c:v", *codec, "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", "result.mp4"], folder, gpu)


def compose(folder, source, events, zoom):
    gpu, stats = alpha_trial(folder)
    print("Alpha test", stats, flush=True)
    prefilter = ""
    if zoom:
        # Center punch on beat, evaluated at video frame rate.
        factor = "1" + "".join(f"+{z-1:.4f}*gte(t,{a})*lt(t,{b})" for a,b,z in zoom)
        padding = ""
        if any(z < 1 for _, _, z in zoom):
            peak = max(1, max(z for _, _, z in zoom))
            padding = f"pad={2*round(540*peak)}:{2*round(960*peak)}:(ow-iw)/2:(oh-ih)/2:black:eval=frame,"
        prefilter = (f"scale=w='2*round(540*({factor}))':h='2*round(960*({factor}))':eval=frame,{padding}"
                     "crop=1080:1920,setsar=1,")
    for use_gpu, encoder in ([(True, "nvenc")] if gpu else []) + [(False, "nvenc"), (False, "cpu")]:
        try:
            encode(folder, source, events, use_gpu, prefilter, encoder)
            print("Composite", "overlay_cuda" if use_gpu else "CPU overlay", encoder)
            return
        except RuntimeError as err:
            print("Retry reason", str(err).splitlines()[0], flush=True)
            if encoder == "cpu":
                raise
