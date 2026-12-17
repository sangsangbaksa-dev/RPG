#!/usr/bin/env python3
"""잔광 2100 소리 생성기.

사각파, 삼각파, 잡음으로 효과음과 반복 음악을 합성한다. 시드가 고정이라 결과가 같다.
출력: 16비트 모노 22050Hz WAV. 실행: python3 tools/make_audio.py
"""
import math
import os
import random
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX = os.path.join(ROOT, "game", "assets", "audio", "sfx")
MUS = os.path.join(ROOT, "game", "assets", "audio", "music")
SR = 22050


def write(path, data, peak=0.85):
    data = np.asarray(data, dtype=np.float64)
    m = np.max(np.abs(data)) or 1.0
    data = data / m * peak
    pcm = (np.clip(data, -1, 1) * 32767).astype("<i2")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def t_axis(dur):
    return np.arange(int(dur * SR)) / SR


def phase_of(freq, dur):
    """주파수 배열(또는 상수)을 적분한 위상(주기 단위)."""
    n = int(dur * SR)
    f = np.broadcast_to(np.asarray(freq, dtype=np.float64), (n,))
    return np.cumsum(f) / SR


def square(freq, dur, duty=0.5):
    ph = phase_of(freq, dur) % 1.0
    return np.where(ph < duty, 1.0, -1.0)


def triangle(freq, dur):
    ph = phase_of(freq, dur) % 1.0
    return 4 * np.abs(ph - 0.5) - 1


def noise(dur, seed=0, hold=1):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    v = rng.uniform(-1, 1, n // hold + 1)
    return np.repeat(v, hold)[:n]


def env(dur, a=0.005, d=0.1, s=0.0, r=0.05, hold=None):
    """간단한 ADSR. hold 는 서스테인 유지 시간."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    e = np.ones(n)
    e = np.where(t < a, t / max(a, 1e-6), e)
    dec = np.exp(-(t - a) / max(d, 1e-6)) * (1 - s) + s
    e = np.where(t >= a, dec, e)
    if hold is not None:
        rel_start = a + hold
        e = np.where(t > rel_start, e * np.clip(1 - (t - rel_start) / max(r, 1e-6), 0, 1), e)
    return e


def sweep(f0, f1, dur, curve=1.0):
    t = np.linspace(0, 1, int(dur * SR))
    return f0 + (f1 - f0) * t ** curve


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


# ================================================================ 효과음
def make_sfx():
    s = {}
    d = 0.12
    s["hit"] = noise(d, 1, 3) * env(d, d=0.03) * 0.8 + square(sweep(220, 80, d), d) * env(d, d=0.04) * 0.6
    d = 0.3
    s["hurt"] = square(sweep(440, 110, d, 0.6), d, 0.3) * env(d, d=0.12) + noise(d, 2, 6) * env(d, d=0.05) * 0.4
    d = 0.18
    s["shoot"] = square(sweep(1400, 300, d, 0.5), d, 0.25) * env(d, d=0.06) * 0.7 + noise(d, 3, 1) * env(d, d=0.015) * 0.4
    d = 0.22
    f = np.where(t_axis(d) < 0.07, midi(84), midi(91))
    s["pickup"] = square(f, d, 0.25) * env(d, d=0.12)
    seq = [72, 76, 79, 84, 79, 84, 88]
    parts = []
    for i, n in enumerate(seq):
        dd = 0.09 if i < len(seq) - 1 else 0.35
        parts.append(square(midi(n), dd, 0.5) * env(dd, d=0.2 if i == len(seq) - 1 else 0.07, s=0.3)
                     + triangle(midi(n - 12), dd) * 0.5 * env(dd, d=0.3))
    s["levelup"] = np.concatenate(parts)
    d = 0.06
    s["select"] = square(midi(88), d, 0.25) * env(d, d=0.03) * 0.6
    d = 0.4
    s["door"] = noise(d, 4, 40) * env(d, a=0.02, d=0.2) * 0.6 + square(sweep(90, 60, d), d, 0.4) * env(d, d=0.15) * 0.5
    d = 0.9
    s["death"] = square(sweep(500, 40, d, 0.7), d, 0.5) * env(d, d=0.5) + noise(d, 5, 8) * env(d, d=0.3) * 0.5
    d = 0.95
    wob = 1 + 0.2 * np.sin(t_axis(d) * 2 * math.pi * 14)
    s["boss_roar"] = (square(sweep(120, 55, d) * wob, d, 0.4) * env(d, a=0.05, d=0.6)
                      + noise(d, 6, 12) * env(d, a=0.05, d=0.4) * 0.7)
    d = 0.25
    f = np.where(t_axis(d) < 0.06, midi(88), midi(95))
    s["coin"] = square(f, d, 0.5) * env(d, d=0.1) * 0.7
    parts = []
    for n in (67, 71, 74, 79):
        parts.append(triangle(midi(n + 12), 0.1) * env(0.1, d=0.08, s=0.3)
                     + square(midi(n + 12), 0.1, 0.125) * env(0.1, d=0.05) * 0.3)
    s["heal"] = np.concatenate(parts + [triangle(midi(91), 0.25) * env(0.25, d=0.15)])
    d = 0.2
    s["dash"] = noise(d, 7, 1) * env(d, a=0.02, d=0.07) * 0.7 * np.linspace(1, 0.3, int(d * SR)) \
        + square(sweep(200, 600, d), d, 0.125) * env(d, d=0.05) * 0.3
    d = 0.5
    s["chest"] = np.concatenate([
        noise(0.1, 8, 20) * env(0.1, d=0.05) * 0.6,
        square(midi(79), 0.1, 0.25) * env(0.1, d=0.06),
        square(midi(83), 0.1, 0.25) * env(0.1, d=0.06),
        square(midi(86), 0.2, 0.25) * env(0.2, d=0.12) + triangle(midi(74), 0.2) * env(0.2, d=0.15) * 0.6,
    ])
    d = 0.045
    s["talk"] = square(midi(76), d, 0.5) * env(d, d=0.02) * 0.5
    for name, data in s.items():
        assert len(data) < SR, name
        data = np.array(data, dtype=np.float64)
        fade = min(220, len(data) // 4)
        data[-fade:] *= np.linspace(1, 0, fade)  # 끝 딸깍 소리 방지
        write(os.path.join(SFX, name + ".wav"), data, peak=0.8)
    return list(s)


# ================================================================ 음악
NOTE = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6,
        "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
QUAL = {"": [0, 4, 7], "m": [0, 3, 7], "7": [0, 4, 7, 10], "m7": [0, 3, 7, 10], "maj7": [0, 4, 7, 11],
        "sus": [0, 5, 7], "dim": [0, 3, 6]}


def chord(name):
    root = name[:2] if len(name) > 1 and name[1] in "#b" else name[:1]
    q = name[len(root):]
    return NOTE[root], QUAL[q]


class Song:
    def __init__(self, bpm, bars, beats=4):
        self.bpm = bpm
        self.beat = 60.0 / bpm
        self.bars = bars
        self.beats = beats
        self.length = int(round(bars * beats * self.beat * SR))
        self.buf = np.zeros(self.length + SR * 2)

    def add(self, start_beats, sig):
        i = int(round(start_beats * self.beat * SR))
        self.buf[i:i + len(sig)] += sig

    def render(self):
        out = self.buf[:self.length].copy()
        tail = self.buf[self.length:]
        out[:len(tail)] += tail  # 꼬리를 앞으로 접어 이음새 없이 반복
        return out


def tone(kind, freq, dur, vol, duty=0.5, dec=0.25, sus=0.4, vib=0.0):
    n_dur = dur + 0.06
    f = freq
    if vib:
        tt = t_axis(n_dur)
        f = freq * (1 + vib * np.sin(2 * math.pi * 5.5 * tt) * np.clip((tt - 0.15) * 4, 0, 1))
    if kind == "sq":
        w = square(f, n_dur, duty)
    else:
        w = triangle(f, n_dur)
    return w * env(n_dur, a=0.004, d=dec, s=sus, r=0.05, hold=max(dur - 0.004, 0.01)) * vol


def drum(kind, vol=1.0, seed=0):
    if kind == "k":
        d = 0.16
        return (triangle(sweep(150, 40, d, 0.4), d) * env(d, d=0.07) * 1.0) * vol
    if kind == "s":
        d = 0.14
        return (noise(d, seed, 2) * env(d, d=0.05) * 0.7 + triangle(sweep(240, 160, d), d) * env(d, d=0.03) * 0.4) * vol
    d = 0.04
    return noise(d, seed + 99, 1) * env(d, d=0.012) * 0.35 * vol


def make_track(name, key_root, scale, bpm, prog, bars, seed, style):
    rng = random.Random(seed)
    song = Song(bpm, bars)
    beat_div = style.get("div", 2)
    lead_kind = style.get("lead", "sq")
    lead_duty = style.get("duty", 0.5)
    base = 60 + key_root + style.get("oct", 0)
    scale_notes = sorted({base + s + o for s in scale for o in (-12, 0, 12)})

    # 모티프: 2마디짜리 리듬과 음정 윤곽을 만들고 마디마다 화음에 맞게 변형
    rhythms = style["rhythms"]
    motif = []
    for b in range(2):
        r = rng.choice(rhythms)
        motif.append(r)
    pos_idx = len(scale_notes) // 2
    melody_cache = {}
    for bar in range(bars):
        cname = prog[bar % len(prog)]
        croot, cq = chord(cname)
        chord_pcs = {(croot + iv) % 12 for iv in cq}
        bass_root = 36 + croot + (12 if croot < 4 else 0) + style.get("bass_oct", 0)
        # 베이스
        bpat = style["bass"]
        for i, (bt, step) in enumerate(bpat):
            n = bass_root + step
            dur = song.beat * style.get("bass_len", 0.9)
            song.add(bar * 4 + bt, tone("tri", midi(n), dur, 0.55, dec=0.3, sus=0.6))
        # 화음 아르페지오 / 패드
        if style.get("arp"):
            notes = [base - 12 + ((croot - key_root) % 12) + iv for iv in cq]
            notes = sorted(n if n >= base - 14 else n + 12 for n in notes)
            steps = int(4 * style["arp"])
            for k in range(steps):
                n = notes[k % len(notes)] + (12 if (k // len(notes)) % 2 else 0)
                song.add(bar * 4 + k / style["arp"], tone("sq", midi(n), song.beat / style["arp"] * 0.8,
                                                         style.get("arp_vol", 0.12), duty=0.125, dec=0.08, sus=0.2))
        if style.get("pad"):
            for iv in cq[:3]:
                n = base - 12 + ((croot - key_root) % 12) + iv
                song.add(bar * 4, tone("sq", midi(n), song.beat * 3.9, 0.07, duty=0.25, dec=1.5, sus=0.5))
        # 멜로디
        phrase_bar = bar % 8
        if style.get("rest_bars") and phrase_bar in style["rest_bars"]:
            pass
        else:
            key = (phrase_bar % 4, cname)
            r = motif[phrase_bar % 2] if phrase_bar < 6 else rng.choice(rhythms)
            t = 0.0
            for j, ln in enumerate(r):
                if ln < 0:
                    t += -ln
                    continue
                strong = abs(t - round(t)) < 1e-6
                # 음 고르기
                cand = []
                for k in range(max(0, pos_idx - 3), min(len(scale_notes), pos_idx + 4)):
                    nn = scale_notes[k]
                    w = 3 if (nn % 12) in chord_pcs else (1 if not strong else 0.2)
                    w *= 1.0 / (1 + abs(k - pos_idx))
                    cand.append((k, w))
                if key in melody_cache and j < len(melody_cache[key]) and rng.random() < 0.6:
                    pos_idx = melody_cache[key][j]
                else:
                    tot = sum(w for _, w in cand)
                    x = rng.uniform(0, tot)
                    for k, w in cand:
                        x -= w
                        if x <= 0:
                            pos_idx = k
                            break
                melody_cache.setdefault(key, []).append(pos_idx)
                pos_idx = min(max(pos_idx, 4), len(scale_notes) - 5)
                n = scale_notes[pos_idx]
                song.add(bar * 4 + t, tone(lead_kind, midi(n), song.beat * ln * 0.92, style.get("lead_vol", 0.3),
                                           duty=lead_duty, dec=0.3, sus=0.5, vib=0.006 if ln >= 1 else 0))
                if style.get("echo"):
                    song.add(bar * 4 + t + 0.75, tone(lead_kind, midi(n), song.beat * ln * 0.8,
                                                      style.get("lead_vol", 0.3) * 0.3, duty=lead_duty, dec=0.2, sus=0.3))
                t += ln
        # 드럼
        dp = style.get("drums")
        if dp:
            for i, ch in enumerate(dp):
                if ch == ".":
                    continue
                if style.get("fill") and bar % 4 == 3 and i >= len(dp) - 4:
                    ch = "s"
                song.add(bar * 4 + i * 4 / len(dp), drum(ch, style.get("drum_vol", 0.8), seed=bar * 31 + i))
    data = song.render()
    write(os.path.join(MUS, name + ".wav"), data, peak=0.7)
    return len(data) / SR


MINOR = [0, 2, 3, 5, 7, 8, 10]
MAJOR = [0, 2, 4, 5, 7, 9, 11]
DORIAN = [0, 2, 3, 5, 7, 9, 10]
HARM = [0, 2, 3, 5, 7, 8, 11]


def make_music():
    out = {}
    out["title"] = make_track("title", NOTE["A"], MINOR, 84, ["Am", "F", "C", "G", "Am", "F", "Dm", "E"], 8, 11, dict(
        rhythms=[[1.5, 0.5, 2], [1, 1, 1, 1], [2, 1, 1], [-1, 1, 1.5, 0.5]],
        bass=[(0, 0), (2, 7), (3, 12)], arp=2, arp_vol=0.1, pad=True, echo=True, lead="sq", duty=0.25,
        drums="k...h...s...h..h", drum_vol=0.5))
    out["town"] = make_track("town", NOTE["F"], MAJOR, 96, ["F", "Dm", "Bb", "C", "F", "Am", "Bb", "C"], 8, 22, dict(
        rhythms=[[1, 0.5, 0.5, 2], [0.5, 0.5, 1, 1, 1], [1.5, 0.5, 1, 1], [2, 2]],
        bass=[(0, 0), (1, 7), (2, 12), (3, 7)], bass_len=0.7, arp=2, arp_vol=0.08, lead="tri", lead_vol=0.45,
        echo=True, drums="k.h.s.h.k.h.s.hh", drum_vol=0.35))
    out["dungeon"] = make_track("dungeon", NOTE["D"], HARM, 108, ["Dm", "Dm", "Bb", "A", "Dm", "Gm", "Bb", "A7"], 12, 33, dict(
        rhythms=[[2, -1, 1], [1, 1, 2], [-2, 1, 1], [3, 1]], rest_bars=[0, 4],
        bass=[(0, 0), (0.5, 0), (1, 12), (1.5, 0), (2, 0), (2.5, 0), (3, 13), (3.5, 12)], bass_len=0.4,
        lead="sq", duty=0.125, lead_vol=0.25, pad=True,
        drums="k.......s.......", drum_vol=0.6, oct=0))
    out["wild"] = make_track("wild", NOTE["E"], DORIAN, 120, ["Em", "A", "Em", "D", "C", "D", "Em", "Em"], 12, 44, dict(
        rhythms=[[0.5, 0.5, 1, 0.5, 0.5, 1], [1, 1, 0.5, 0.5, 1], [1.5, 0.5, 2], [0.5, 0.5, 0.5, 0.5, 2]],
        bass=[(0, 0), (1, 0), (1.5, 7), (2, 0), (3, 10), (3.5, 7)], bass_len=0.45, arp=4, arp_vol=0.08,
        lead="sq", duty=0.25, lead_vol=0.27, drums="k.h.s.hkk.h.s.hh", drum_vol=0.55, fill=True))
    out["boss"] = make_track("boss", NOTE["C"], HARM, 152, ["Cm", "Ab", "Bb", "G", "Cm", "Fm", "Ab", "G7"], 16, 55, dict(
        rhythms=[[0.5, 0.5, 0.5, 0.5, 1, 1], [1, 0.5, 0.5, 1, 1], [0.5, 0.5, 1, 0.5, 0.5, 1], [0.25, 0.25, 0.5, 1, 2]],
        bass=[(t / 2, 0 if i % 2 == 0 else 12) for i, t in enumerate(range(8))], bass_len=0.35, arp=4, arp_vol=0.1,
        lead="sq", duty=0.5, lead_vol=0.26, drums="k.hkk.hks.hkk.hs", drum_vol=0.7, fill=True))
    out["final"] = make_track("final", NOTE["B"], MINOR, 138, ["Bm", "G", "D", "A", "Em", "G", "F#", "F#7"], 16, 66, dict(
        rhythms=[[1, 0.5, 0.5, 1, 1], [2, 1, 1], [0.5, 0.5, 0.5, 0.5, 1, 1], [1.5, 1.5, 1]],
        bass=[(t / 2, [0, 0, 7, 0, 12, 0, 7, 10][t]) for t in range(8)], bass_len=0.4, arp=4, arp_vol=0.09,
        pad=True, lead="sq", duty=0.25, lead_vol=0.27, drums="k.h.s.hkk.hks.hs", drum_vol=0.65, fill=True, echo=True))
    out["ending"] = make_track("ending", NOTE["C"], MAJOR, 76, ["C", "G", "Am", "F", "C", "Em", "F", "G"], 8, 77, dict(
        rhythms=[[2, 1, 1], [1, 1, 2], [3, 1], [1.5, 0.5, 2]],
        bass=[(0, 0), (2, 7)], bass_len=1.8, arp=2, arp_vol=0.08, pad=True, lead="tri", lead_vol=0.5,
        echo=True, drums="k.......h.......", drum_vol=0.3))
    return out


def main():
    names = make_sfx()
    lens = make_music()
    print("sfx:", ", ".join(names))
    for k, v in lens.items():
        print("music %-8s %.1fs" % (k, v))


if __name__ == "__main__":
    main()
