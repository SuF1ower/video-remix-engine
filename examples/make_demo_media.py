"""Generate two synthetic demo clips (no copyrighted media): a portrait and a landscape one."""
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent / "media"


def make(name, size, color, seconds, freq):
    HERE.mkdir(exist_ok=True)
    target = HERE / name
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=s={size}:r=30:d={seconds}",
        "-f", "lavfi", "-i", f"color=c={color}:s={size}:r=30:d={seconds}",
        "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration={seconds}",
        "-filter_complex", "[0:v][1:v]blend=all_mode=overlay:all_opacity=0.35,format=yuv420p[v]",
        "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "veryfast",
        "-c:a", "aac", "-shortest", str(target)], check=True)
    print("created", target)


if __name__ == "__main__":
    make("portrait.mp4", "1080x1920", "0xff7aa8", 6, 330)
    make("landscape.mp4", "1920x1080", "0x3aa7ff", 5, 440)
