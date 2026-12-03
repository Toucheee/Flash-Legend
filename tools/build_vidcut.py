#!/usr/bin/env python3
"""Calcule où couper chaque vidéo de compétence (Q, W, E, R) pour enlever
les moments immobiles au début et à la fin. Résultat : data/vidcut.json
{"Ahri": {"Q": [début, fin], ...}} en secondes. Nécessite ffmpeg.
Seules les vidéos absentes du fichier sont analysées (relancer après un patch)."""
import json, os, re, subprocess, sys, tempfile, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.join(os.path.dirname(__file__), '..')
OUT = os.path.join(ROOT, 'data', 'vidcut.json')
FPS = 30
MAX_END = 1.5  # on ne retire jamais plus de 1,5 s à la fin (sorts discrets : furtivité, buffs…)

def cut(url):
    with tempfile.NamedTemporaryFile(suffix='.webm') as f:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        f.write(urllib.request.urlopen(req, timeout=60).read()); f.flush()
        dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f.name],
                                   capture_output=True, text=True).stdout.strip() or 0)
        log = subprocess.run(['ffmpeg', '-v', 'error', '-i', f.name, '-vf',
                              f'fps={FPS},scale=160:-1,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-',
                              '-f', 'null', '-'], capture_output=True, text=True).stdout
    d = [float(x) for x in re.findall(r'YAVG=([\d.]+)', log)]
    if os.environ.get('VIDCUT_RAW'):
        with open(os.environ['VIDCUT_RAW'], 'a') as f:
            f.write(json.dumps([url, dur, d]) + '\n')
    if not d or not dur:
        return None
    return trim(d, dur)

def trim(d, dur):
    """d : différence moyenne entre images successives (0 = image figée).
    Début : première image qui bouge. Fin : dernière image où l'action est nette ;
    l'animation d'attente du champion (petits mouvements) ne compte pas."""
    s = sorted(d); p75 = s[int(len(s) * .75)]
    act = [i for i, x in enumerate(d) if x > max(0.25, 0.2 * p75)]
    big = [i for i, x in enumerate(d) if x > max(0.55, 0.4 * p75)]
    if not act or not big:
        return None
    a = max(0, (act[0] + 1) / FPS - 0.1)
    b = min(dur, max((big[-1] + 1) / FPS + 0.4, dur - MAX_END))
    if b - a < 0.8:
        return None
    return [round(a, 2), round(b, 2), round(dur, 2)]

def main():
    wiki = json.load(open(os.path.join(ROOT, 'data', 'wiki.json')))['champs']
    done = json.load(open(OUT)) if os.path.exists(OUT) else {}
    jobs = []
    for cid, w in wiki.items():
        for k in 'QWER':
            u = ((w.get('riot') or {}).get(k) or {}).get('webm')
            if u and (os.environ.get('VIDCUT_ALL') or not (done.get(cid, {}).get(k) or [None] * 4)[3:] == [u]):
                jobs.append((cid, k, u))
    print(len(jobs), 'vidéos à analyser')
    def run(j):
        try:
            return j, cut(j[2])
        except Exception as e:
            print('erreur', j[0], j[1], e); return j, None
    with ThreadPoolExecutor(8) as ex:
        for n, ((cid, k, u), r) in enumerate(ex.map(run, jobs)):
            if r:
                done.setdefault(cid, {})[k] = r + [u]
            if n % 50 == 0:
                print(n)
    with open(OUT, 'w') as f:
        json.dump(done, f, separators=(',', ':'))

if __name__ == '__main__':
    main()
