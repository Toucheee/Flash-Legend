#!/usr/bin/env python3
"""Construit data/lanes.json depuis les statistiques classées d'op.gg (toutes régions).

Pour chaque niveau du site (Facile, Normal, Difficile, Pro), on additionne les
parties jouées dans les rangs correspondants. Un champion appartient à une lane
quand au moins 10 % de ses parties y sont jouées (ou que c'est sa lane principale).
Dans chaque lane, les champions sont triés du plus joué au moins joué :
les joueurs apprennent d'abord ceux qu'ils croiseront le plus dans leur elo.
"""
import json, urllib.request, os, sys
LEVELS = {'easy': ['iron', 'bronze', 'silver'], 'normal': ['gold', 'platinum'],
          'hard': ['emerald', 'diamond', 'master'], 'pro': ['grandmaster', 'challenger']}
LANES = ['TOP', 'JUNGLE', 'MID', 'ADC', 'SUPPORT']
MIN_SHARE = 0.10
UA = {'User-Agent': 'Mozilla/5.0 (flash-legends data build)'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)

def main():
    v = get('https://ddragon.leagueoflegends.com/api/versions.json')[0]
    champs = get(f'https://ddragon.leagueoflegends.com/cdn/{v}/data/en_US/champion.json')['data']
    key2id = {int(c['key']): c['id'] for c in champs.values()}
    out = {'source': 'op.gg (global)', 'levels': {}}
    for lvl, tiers in LEVELS.items():
        play = {}  # id -> {lane: parties}
        for t in tiers:
            d = get(f'https://lol-api-champion.op.gg/api/global/champions/ranked?tier={t}')
            out['patch'] = d.get('meta', {}).get('version')
            for c in d['data']:
                cid = key2id.get(c['id'])
                if not cid:
                    continue
                for p in c.get('positions') or []:
                    if p['name'] in LANES:
                        play.setdefault(cid, {}).setdefault(p['name'], 0)
                        play[cid][p['name']] += p['stats'].get('play', 0)
        lanes = {l: [] for l in LANES}
        for cid, pl in play.items():
            tot = sum(pl.values()) or 1
            main_l = max(pl, key=pl.get)
            for l, n in pl.items():
                if l == main_l or n / tot >= MIN_SHARE:
                    lanes[l].append((n, cid))
        out['levels'][lvl] = {l: [cid for n, cid in sorted(x, reverse=True)] for l, x in lanes.items()}
        # parties jouées, dans le même ordre (pour classer un mélange de plusieurs lanes)
        out['levels'][lvl]['n'] = {l: [n for n, cid in sorted(x, reverse=True)] for l, x in lanes.items()}
        out['levels'][lvl]['ALL'] = [cid for cid in sorted(play, key=lambda c: -sum(play[c].values()))]
        print(lvl, {l: len(x) for l, x in out['levels'][lvl].items()})
    path = os.path.join(os.path.dirname(__file__), '..', 'data', 'lanes.json')
    with open(path, 'w', encoding='utf8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))

if __name__ == '__main__':
    main()
