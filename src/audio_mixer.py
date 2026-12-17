"""Deterministic synthesis. Peak levels in dBFS before master limiting."""
import wave
import re
import subprocess
from pathlib import Path
import numpy as np
from video_composer import invoke

RATE = 48000


def tone(kind):
    t = np.arange(int(RATE * (2.4 if kind == "choir" else .87))) / RATE
    rng = np.random.default_rng(47)
    noise = rng.standard_normal(len(t))

    def ping(f, offset=0, decay=9):
        x = np.maximum(t-offset, 0)
        return np.sin(2*np.pi*f*x)*np.exp(-decay*x)

    if kind == "pop":
        return np.sin(2*np.pi*(980*t-2550*t*t))*np.exp(-25*t)
    if kind == "ding":
        return ping(1760)+.4*ping(2640,.04)+.24*ping(3520,.11)
    if kind == "boom":
        return np.sin(2*np.pi*(60*t+4*(1-np.exp(-39*t))))*np.exp(-11*t)+.2*noise*np.exp(-97*t)
    if kind == "whoosh":
        return np.convolve(noise, np.ones(9), "same")*np.exp(-11*t)*(.12+13*t)
    if kind == "coin_shower":
        return sum(ping(f, at, 16) + .38*ping(f*2.13, at, 25)
                   for at, f in zip((0, .065, .17, .205, .32, .46, .54, .62),
                                    (1760, 2349, 1976, 3136, 2637, 1760, 2349, 3520)))
    if kind == "confetti":
        crack = noise*np.exp(-38*t) + 1.4*ping(144, 0, 31)
        return crack + sum(.46*ping(f, .055+i*.065, 14)
                           for i, f in enumerate((1319, 1661, 1976, 2637, 3322, 3951)))
    if kind == "cash":
        clicks = noise*(np.exp(-80*t)+np.exp(-95*abs(t-.085)))
        return .44*clicks+ping(2093,.096,6)+.44*ping(2794,.11,7)+.6*ping(3136,.23,8)
    if kind == "choir":
        return sum(ping(f,0,.34)+.45*ping(f*2.005,0,.5)
                   for f in (330,415,494,659))*np.minimum(1,t*6)*np.minimum(1,(2.4-t)*3)
    if kind == "triple_ping":
        return sum(ping(f,i*.15,12)+.32*ping(f*2,i*.15,15)
                   for i,f in enumerate((988,1245,1480)))
    if kind == "tv_bars":
        gate = ((t >= 0.0) & (t < 0.28)).astype(float)
        env = gate * np.minimum(1, t/0.008) * np.minimum(1, np.maximum(0, 0.28-t)/0.012)
        static = noise * ((t < 0.045) | ((t > 0.235) & (t < 0.29))).astype(float) * 0.42
        return 0.78 * np.sin(2*np.pi*1000*t) * env + static
    raise ValueError(kind)


def backing(length):
    track = np.zeros(length)
    t = np.arange(RATE//2)/RATE
    rng = np.random.default_rng(11)
    for i, k in enumerate(range(0,length,RATE//4)):
        root = (48,45,41,43)[(i//8)%4]
        degree = (12,19,16,19,24,19,16,19)[i%8]
        if root == 45 and degree == 16:
            degree = 15
        phase = 2*np.pi*440*2**((root+degree-69)/12)*t
        note = (.52*np.sin(phase)+.19*np.sin(2*phase))*np.exp(-14*t)
        if i%2 == 0:
            note += .65*np.sin(2*np.pi*440*2**((root-81)/12)*t)*np.exp(-7*t)
        if i%4 == 0:
            note += np.sin(2*np.pi*(62*t+1-np.exp(-66*t)))*np.exp(-18*t)
        else:
            note += .12*rng.normal(size=len(t))*np.exp(-48*t)
        n = min(length-k,len(note))
        track[k:k+n] += note[:n]
    return track


def level(a, db):
    return a * (10**(db/20) / max(1e-8, np.max(abs(a))))


def mix(folder, source, data, duration):
    def read(path):
        raw = invoke(["-i", str(path), "-vn", "-ac", "2", "-ar", str(RATE),
                      "-f", "f32le", "-"], folder)
        return np.frombuffer(raw, "<f4").reshape(-1,2)

    length = round(duration*RATE)
    voice = read(source)[:length].astype(float)
    length = len(voice)
    if data.get("bgm") is not None:
        music = level(backing(length), data["bgm"])
        rms = np.sqrt(np.mean(voice[:length//480*480].reshape(-1,960)**2,axis=1))
        env = 1.0
        gains = []
        for r in rms:
            target = .38 if r>.035 else 1.
            env += (.5 if target<env else .045)*(target-env)
            gains.append(env)
        music *= np.interp(np.arange(length),np.arange(len(gains))*480,gains)
        music[-24000:] *= np.linspace(1,0,min(length,24000))
        voice += music[:,None]
    for event in data["sounds"]:
        if "wav" in event:
            path = Path(__file__).resolve().parents[1]/"assets"/"sfx"/event["wav"]
            samples = read(path).mean(axis=1)
        else:
            samples = tone(event["kind"])
        k = round(RATE*event["start"])
        n = min(len(samples),length-k)
        if n>0:
            voice[k:k+n] += level(samples,event["db"])[:n,None]
    if data.get("loudness_target") is not None:
        report = subprocess.run(
            ["ffmpeg", "-nostats", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-",
             "-af", "ebur128=framelog=verbose", "-f", "null", "-"],
            input=voice.astype("<f4").tobytes(), capture_output=True, check=True)
        integrated = float(re.findall(rb"I:\s+(-?[\d.]+) LUFS", report.stderr)[-1])
        voice *= 10 ** ((data["loudness_target"] - integrated) / 20)
    # Look ahead one 5 ms block, recover gently without changing the sample count.
    blocks = np.maximum.reduceat(np.abs(voice).max(axis=1),np.arange(0,length,240))
    gain = np.minimum(1, .91/np.maximum(blocks,1e-6))
    gain[:-1] = np.minimum(gain[:-1],gain[1:])
    for j in range(1,len(gain)):
        gain[j] = min(gain[j],gain[j-1]+.018)
    voice *= np.interp(np.arange(length),np.arange(len(gain))*240,gain)[:,None]
    with wave.open(str(folder/"mix.wav"),"wb") as out:
        out.setparams((2,2,RATE,0,"NONE",""))
        out.writeframes((np.clip(voice,-.94,.94)*32767).astype("<i2").tobytes())
