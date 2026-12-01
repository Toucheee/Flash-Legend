#!/usr/bin/env python3
"""Génère data/wiki.json à partir du wiki de LoL (wiki.leagueoflegends.com).

Pour chaque compétence de champion : cibles (soi / alliés / ennemis), type de dégâts,
mots-clés du wiki ({{tip|slow}}, {{tip|charm}}…) et description anglaise nettoyée.
Les compétences sont associées à Data Dragon par champion + touche.
Lancer : python3 tools/build_wiki.py
"""
import json, re, time, urllib.request, urllib.parse

UA = {'User-Agent': 'FlashLegends-study-tool (github.com/Toucheee/Flash-Legend)'}
WIKI = 'https://wiki.leagueoflegends.com/en-us/api.php?'
DD = 'https://ddragon.leagueoflegends.com'

def get(url):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60))

def wiki_pages(prefix):
    pages, cont = {}, {}
    while True:
        r = get(WIKI + urllib.parse.urlencode({'action': 'query', 'generator': 'allpages', 'gapnamespace': 10,
            'gapprefix': prefix, 'gaplimit': 50, 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main',
            'format': 'json', **cont}))
        for p in r.get('query', {}).get('pages', {}).values():
            if p.get('revisions'):
                pages[p['title']] = p['revisions'][0]['slots']['main']['*']
        if 'continue' not in r:
            return pages
        cont = r['continue']
        time.sleep(0.3)

def fields(t):
    out, cur = {}, None
    for line in t.split('\n'):
        m = re.match(r'^\|\s*([a-z0-9 _]+?)\s*=\s?(.*)$', line)
        if m:
            cur = m.group(1).strip(); out[cur] = m.group(2); continue
        if cur:
            out[cur] += '\n' + line
    return out

def clean_wiki(s):
    s = re.sub(r'\{\{(?:tip|as|ai|sti|ais|ci|cai|fd|pp|ap|nie|sbc|tt|rd)\|([^|{}]*)(?:\|([^|{}]*))?[^{}]*\}\}',
               lambda m: m.group(2) if m.group(2) and not m.group(2).startswith('icononly') else m.group(1), s)
    for _ in range(3):
        s = re.sub(r'\{\{[^{}]*\}\}', ' ', s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r'\1', s)
    s = re.sub(r"'''?|<[^>]+>", '', s)
    return re.sub(r'\s+', ' ', s).strip()

def main():
    v = get(DD + '/api/versions.json')[0]
    champs = get(f'{DD}/cdn/{v}/data/en_US/championFull.json')['data']
    by_name = {c['name'].lower(): c for c in champs.values()}
    by_name.update({c['id'].lower(): c for c in champs.values()})
    pages = wiki_pages('Data_')
    out = {}
    for title, t in pages.items():
        if t.lstrip().upper().startswith('#REDIRECT'):
            continue
        f = fields(t)
        champ, skill = f.get('champion', '').strip().lower(), f.get('skill', '').strip()[:1]
        c = by_name.get(champ)
        if not c or skill not in 'IQWER':
            continue
        key = f"{c['id']}_{'P' if skill == 'I' else skill}"
        raw = '\n'.join(f.get(k, '') for k in f if re.match(r'description\d*$', k))
        aff = f.get('affects', '').lower()
        e = out.setdefault(key, {'aff': [], 'dmg': [], 'tips': [], 'en': ''})
        for w, k in (('self', 'self'), ('all', 'ally'), ('enem', 'enemy')):
            if w in aff and k not in e['aff']:
                e['aff'].append(k)
        for w, k in (('phys', 'phys'), ('magic', 'mag'), ('true', 'tru')):
            if w in f.get('damagetype', '').lower() and k not in e['dmg']:
                e['dmg'].append(k)
        for tip in re.findall(r'\{\{tip\|([^|}]+)', raw):
            tip = tip.strip().lower()
            if tip not in e['tips']:
                e['tips'].append(tip)
        txt = clean_wiki(raw)
        if txt and txt not in e['en']:
            e['en'] = (e['en'] + ' ' + txt).strip()[:1500]
    champ_media = media(champs)
    for cid, info in champ_info(champs).items():
        champ_media.setdefault(cid, {})['info'] = info
    json.dump({'version': v, 'source': 'wiki.leagueoflegends.com', 'spells': out, 'champs': champ_media},
              open('data/wiki.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(v, len(out), 'compétences,', sum(1 for c in champ_media.values() if c.get('render')), 'rendus,',
          sum(len(c.get('video', {})) for c in champ_media.values()), 'vidéos wiki,',
          sum(len(c.get('riot', {})) for c in champ_media.values()), 'vidéos officielles')

def champ_info(champs):
    """Infos de base du wiki (Module:ChampionData) : postes, classe, portée, ressource, difficulté, sortie."""
    lua = urllib.request.urlopen(urllib.request.Request(
        'https://wiki.leagueoflegends.com/en-us/Module:ChampionData/data?action=raw', headers=UA), timeout=60).read().decode('utf-8')
    by_api = {c['id'].lower(): c['id'] for c in champs.values()}
    out = {}
    for blk in re.split(r'\n  \["', lua)[1:]:
        api = re.search(r'\["apiname"\]\s*=\s*"([^"]+)"', blk)
        cid = api and by_api.get(api.group(1).lower())
        if not cid:
            continue
        one = lambda k: (re.search(r'\["%s"\]\s*=\s*"?([^",\n}]+)"?' % k, blk) or [None, None])[1]
        lst = lambda k: re.findall(r'"([^"]+)"', (re.search(r'\["%s"\]\s*=\s*\{([^}]*)\}' % k, blk) or [None, ''])[1])
        out[cid] = {'pos': lst('client_positions') or lst('external_positions'), 'role': lst('role'), 'range': one('rangetype'),
                    'res': one('resource'), 'diff': one('difficulty'), 'date': one('date'), 'adapt': one('adaptivetype'),
                    'r': {k: one(k) for k in ('damage', 'toughness', 'control', 'mobility', 'utility')}}
    return out

def media(champs):
    """Rendu 3D, vidéos des compétences (wiki) et pronom (biographie anglaise de Riot) de chaque champion."""
    want = {}
    for c in champs.values():
        base = c['name'].replace(' ', '_')
        want[f'File:{base}_Render.png'] = (c['id'], 'render', None)

    res = {c['id']: {'video': {}} for c in champs.values()}
    titles = list(want)
    for i in range(0, len(titles), 50):
        r = get(WIKI + urllib.parse.urlencode({'action': 'query', 'titles': '|'.join(titles[i:i + 50]), 'prop': 'imageinfo',
                                               'iiprop': 'url', 'iiurlwidth': 520, 'format': 'json'}))
        norm = {n['to']: n['from'] for n in r['query'].get('normalized', [])}
        for pg in r['query']['pages'].values():
            if 'imageinfo' not in pg:
                continue
            t = norm.get(pg['title'], pg['title'])
            cid, kind, key = want.get(t) or want.get(t.replace(' ', '_')) or (None, None, None)
            if not cid:
                continue
            info = pg['imageinfo'][0]
            if kind == 'render':
                res[cid]['render'] = info.get('thumburl') or info['url']
            else:
                res[cid]['video'][key] = info['url']
        time.sleep(0.3)
    # vidéos des compétences : nommage variable (X_QVideo, X_Q_Video, X_IVideo, X_Passive_Video…)
    by_base = {c['name'].replace(' ', '_'): c['id'] for c in champs.values()}
    cont = {}
    while True:
        r = get(WIKI + urllib.parse.urlencode({'action': 'query', 'list': 'allimages', 'aimime': 'video/webm', 'aiprop': 'url',
                                               'ailimit': 500, 'format': 'json', **cont}))
        for im in r['query']['allimages']:
            m = re.match(r'^(.+?)_(I|P|Q|W|E|R|Passive)_?Video\.webm$', im['name'])
            if m and m.group(1) in by_base:
                k = m.group(2)
                k = 'P' if k in ('I', 'Passive') else k
                res[by_base[m.group(1)]]['video'].setdefault(k, im['url'])
        if 'continue' not in r:
            break
        cont = r['continue']
        time.sleep(0.3)
    # vidéos + images des compétences du site officiel (pages champions de leagueoflegends.com)
    for c in champs.values():
        slugs = [re.sub(r'[^a-z0-9]', '', c['name'].lower()), c['id'].lower(), 'wukong' if c['id'] == 'MonkeyKing' else '']
        for slug in [x for x in dict.fromkeys(slugs) if x]:
            try:
                html = urllib.request.urlopen(urllib.request.Request(f'https://www.leagueoflegends.com/fr-fr/champions/{slug}/',
                                                                     headers=UA), timeout=60).read().decode('utf-8', 'ignore')
            except Exception:
                continue
            found = {}
            for url, k, ext in re.findall(r'(https://[^"\'\s]*champion-abilities/\d+/ability_\d+_([PQWER])\d\.(webm|mp4|jpg))', html):
                found.setdefault(k, {}).setdefault(ext, url)
            if found:
                res[c['id']]['riot'] = found
                break
        time.sleep(0.15)
    for c in champs.values():
        txt = (c.get('lore', '') + ' ' + c.get('blurb', '')).lower()
        f = len(re.findall(r"\b(she|her|hers|herself)\b", txt))
        m = len(re.findall(r"\b(he|him|his|himself)\b", txt))
        res[c['id']]['g'] = 'f' if f > m else 'm' if m > f else 'n'
    return res

if __name__ == '__main__':
    main()
