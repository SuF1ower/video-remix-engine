"""ASS uses centiseconds and BGR. Fonts can be overridden with VRE_FONT_SANS / VRE_FONT_SERIF."""
import os
import re

SANS = os.environ.get("VRE_FONT_SANS", "Microsoft YaHei")
SERIF = os.environ.get("VRE_FONT_SERIF", "SimSun")


def clean(text):
    return re.sub(r"\s+", " ", re.sub(r"[，。！？、；：,!?;:。]|(?<!\d)\.|\.(?!\d)", "", text)).strip()


def timestamp(t):
    minutes, cs = divmod(round(t * 100), 6000)
    return f"{minutes//60}:{minutes%60:02}:{cs//100:02}.{cs%100:02}"


def build(data):
    serif = data["style"] == "serif"
    font = SERIF if serif else SANS
    base = 64 if serif else 80
    border = 3.2 if serif else 6
    lines = [f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{font},{base},&H00FFFFFF,&HFFFFFFFF,&H00100A0A,&H88000000,-1,0,0,0,100,100,0,0,1,{border},4,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""]
    for cue in data["captions"]:
        text = clean(cue["text"])
        word = cue.get("accent", "")
        mode = cue.get("effect", "cut")
        y = cue.get("y", 1499 if serif else 1490)
        tags = rf"\an5\pos(540,{y})\b900\blur0.65"
        if mode == "bounce":
            tags += (r"\fscy150\fscx88\blur7\t(0,85,\fscy108\fscx108\blur0.6)"
                     r"\t(85,150,\fscx100\fscy100)")
        if mode == "title":
            tags += (rf"\fn{SANS}\fs134\bord6\shad3\fad(240,510)"
                     r"\t(2800,3400,\blur12\fscx108)")
        accent = {"red": "3B3BFF", "orange": "179BFF", "pink": "BEA3FF", "rose": "CFC5F7", "lemon": "0BE8F6", "yellow": "13EBF6", "gold": "3BD8FF"}[cue.get("color","yellow")]
        size = cue.get("size", 98)
        if cue.get("plain"):
            tags += rf"\fs{size}"
        start = text.find(word)
        parts = ["{" + tags + "}"]
        for i, ch in enumerate(text):
            if word and i == start:
                parts.append(rf"{{\1c&H{accent}&\fs{size}}}")
            if word and i == start+len(word):
                parts.append(rf"{{\1c&HFFFFFF&\fs{base}}}")
            if mode == "wipe":
                parts.append(r"{\kf6}")
            parts.append(ch)
        a, b = timestamp(cue["start"]), timestamp(cue["end"])
        body = "".join(parts)
        lines.append(f"Dialogue: 0,{a},{b},Main,,0,0,0,,{body}")
        if serif and mode != "title":
            # Reinforce fine horizontal strokes separately from the dark outline.
            face = body.replace(r"\1c",r"\3c").replace(r"\blur0.65",r"\blur0.3\shad0\bord0.85\3c&HFFFFFF&")
            face = re.sub(r"\\3c&H([A-F0-9]+)&",lambda m: m[0]+rf"\1c&H{m[1]}&",face)
            lines.append(f"Dialogue: 1,{a},{b},Main,,0,0,0,,{face}")
    return "\n".join(lines) + "\n"
