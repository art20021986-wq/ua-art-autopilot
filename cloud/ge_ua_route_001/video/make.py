"""Builds the staff video: slides (render.js) + voice (piper, local) + ffmpeg.

Usage: python3 make.py <outdir> <voice.onnx> [slides|slides_client]
Needs: pip piper-tts, a Russian piper voice (ru_RU-irina-medium), ffmpeg, playwright.
"""
import importlib, json, os, re, subprocess, sys, wave

SCRIPT = sys.argv[3] if len(sys.argv) > 3 else 'slides'
SLIDES = importlib.import_module(SCRIPT).SLIDES

OUT, VOICE = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(OUT, exist_ok=True)
sj = os.path.join(OUT, 'slides.json')
json.dump(SLIDES, open(sj, 'w'), ensure_ascii=False)
MOD = importlib.import_module(SCRIPT)
env = dict(os.environ, THEME=getattr(MOD, 'THEME', ''), NATIVE=','.join(map(str, getattr(MOD, 'NATIVE', []))),
           VERTICAL='1' if getattr(MOD, 'VERTICAL', False) else '')
subprocess.run(['node', os.path.join(HERE, 'render.js'), sj, OUT], check=True, env=env)

LEAD, TAIL, FADE = getattr(MOD, 'LEAD', 0.6), getattr(MOD, 'TAIL', 0.9), 0.35
# Stress marks the voice gets wrong without help (checked by ear and speech recognition, 08.12).
STRESS = {r'Батуми': 'Бату\u0301ми', r'морск(ой|ом|ого|ому)\b': lambda m: 'морско\u0301' + m.group(1)[1:]}


def voiced(text):
    for k, v in STRESS.items():
        text = re.sub(k, v, text)
    return text

parts = []
for k, s in enumerate(SLIDES):
    base = os.path.join(OUT, f'slide_{k:02d}')
    wav = base + '.wav'
    subprocess.run([sys.executable, '-m', 'piper', '-m', VOICE, '-f', wav, '--sentence-silence', str(getattr(MOD, 'PAUSE', 0.45)),
                    '--length-scale', str(getattr(MOD, 'TEMPO', 1.08))], input=voiced(s['say']).encode(), check=True, capture_output=True)
    with wave.open(wav) as w:
        dur = w.getnframes() / w.getframerate() + LEAD + TAIL
    mp4 = base + '.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-framerate', '30', '-i', base + '.png',
                    '-i', wav, '-filter_complex',
                    f'[0:v]format=yuv420p,fade=t=in:d={FADE},fade=t=out:st={dur - FADE:.2f}:d={FADE}[v];'
                    f'[1:a]adelay={int(LEAD * 1000)}:all=1,apad,atrim=0:{dur:.2f},aresample=44100[a]',
                    '-map', '[v]', '-map', '[a]', '-t', f'{dur:.2f}', '-c:v', 'libx264', '-preset', 'medium',
                    '-crf', '16', '-tune', 'stillimage', '-c:a', 'aac', '-b:a', '160k', '-ac', '2', mp4], check=True)
    parts.append(mp4)
lst = os.path.join(OUT, 'list.txt')
open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
final = os.path.join(OUT, 'ge_ua_' + SCRIPT + '.mp4')
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy',
                '-movflags', '+faststart', final], check=True)
print(final)
