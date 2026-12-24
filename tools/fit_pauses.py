#!/usr/bin/env python3
"""Shorten long pauses in a voice take so a reel fits its length cap.

usage: python3 tools/fit_pauses.py IN.wav OUT.wav [--max 0.3] [--keep 0.25] [--db -35] [--map t1,t2,...]
Every silence longer than --max seconds is cut down to --keep seconds (taken from its middle).
--map converts times in the original take (e.g. beat cuts) to times in the new file.
Prints the new duration and the new pause list (start-end) to pick the beat cuts from.
"""
import re, subprocess, sys

def opt(name, default):
    return float(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default

src, dst = sys.argv[1], sys.argv[2]
mx, keep, db = opt('--max', 0.3), opt('--keep', 0.25), opt('--db', -35)

def silences(path):
    err = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-af', f'silencedetect=n={db}dB:d=0.2',
                          '-f', 'null', '-'], capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', err)]
    en = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', err)]
    return list(zip(st, en))

dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src],
                           capture_output=True, text=True).stdout)
keepseg, t = [], 0.0
for s, e in silences(src):
    if e - s > mx and s > 0.05:
        # keep `keep` seconds of the pause (half each side), drop the rest
        keepseg.append((t, s + keep / 2))
        t = e - keep / 2
keepseg.append((t, dur))
expr = '+'.join(f'between(t,{a:.3f},{b:.3f})' for a, b in keepseg)
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', src, '-af', f"aselect='{expr}',asetpts=N/SR/TB", dst], check=True)
nd = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', dst],
                          capture_output=True, text=True).stdout)
print(f'{dur:.2f} s -> {nd:.2f} s raw ({nd / 1.2:.1f} s after 1.2x)')
print('  '.join(f'{s:.2f}-{e:.2f}' for s, e in silences(dst)))

if '--map' in sys.argv:
    def conv(x):
        out = 0.0
        for a, b in keepseg:
            if x >= b:
                out += b - a
            elif x > a:
                out += x - a
        return out
    ts = [float(v) for v in sys.argv[sys.argv.index('--map') + 1].split(',')]
    print('cuts:', [round(conv(x), 2) for x in ts])
