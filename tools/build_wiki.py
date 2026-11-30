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
    json.dump({'version': v, 'source': 'wiki.leagueoflegends.com', 'spells': out}, open('data/wiki.json', 'w'),
              ensure_ascii=False, separators=(',', ':'))
    print(v, len(out), 'compétences')

if __name__ == '__main__':
    main()
