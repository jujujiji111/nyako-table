#!/usr/bin/env python3
"""GitLab の battle-cats-rolls から日本版のガチャデータを読み、index.html に埋め込んだ JSON を更新する。

使い方: python3 scripts/update.py <GitLabのクローン先> <index.html> [--today YYYY-MM-DD]
"""
import datetime
import json
import re
import sys

import yaml

try:
    Loader = yaml.CSafeLoader
except AttributeError:
    Loader = yaml.SafeLoader

START_DAYS = 90  # 開始がこの日数より前のイベントは載せない
END_DAYS = 80    # 終了がこの日数より前のイベントは載せない


def load(path):
    with open(path, encoding='utf-8') as f:
        return yaml.load(f, Loader=Loader)


def build(src, today):
    bc = load(f'{src}/build/bc-jp.yaml')
    names = load(f'{src}/data/jp/gacha.yaml')
    start_min = str(today - datetime.timedelta(days=START_DAYS))
    end_min = str(today - datetime.timedelta(days=END_DAYS))
    events, skipped = [], []
    for key in sorted(bc['events']):
        v = bc['events'][key]
        s, e = str(v['start_on']), str(v['end_on'])
        if s < start_min or e < end_min:
            continue
        pool = (bc['gacha'].get(v['id']) or {}).get('cats')
        if not pool:
            skipped.append(key)
            continue
        name = (names.get(v['id']) or {}).get('name') or v['name']
        ev = {'k': key, 's': s, 'e': e, 'n': name,
              'r': v['rare'], 'u': v['supa'], 'x': v['uber'],
              'g': 1 if v.get('guaranteed') else 0,
              'st': 1 if v.get('step_up') else 0,
              'p': list(pool)}
        if v.get('platinum'):
            ev['perm'] = 2 if v['platinum'] == 'legend' else 1
        events.append(ev)
    used = sorted({c for ev in events for c in ev['p']})
    cats = {}
    for cid in used:
        c = bc['cats'].get(cid)
        if not c or not c.get('name'):
            raise SystemExit(f'キャラ {cid} の名前がデータにありません')
        cats[str(cid)] = [c['rarity'], c['name'][0]]
    return {'events': events, 'cats': cats}, skipped


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    src, html_path = args[0], args[1]
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()
    if '--today' in sys.argv:
        today = datetime.date.fromisoformat(sys.argv[sys.argv.index('--today') + 1])
    data, skipped = build(src, today)
    if len(data['events']) < 20 or len(data['cats']) < 100:
        raise SystemExit(f'データが少なすぎます（イベント{len(data["events"])}件）。更新を中止します')
    with open(html_path, encoding='utf-8') as f:
        html = f.read()
    pat = re.compile(r'(<script type="application/json" id="data">)(.*?)(</script>)', re.S)
    if not pat.search(html):
        raise SystemExit('index.html にデータの場所が見つかりません')
    m = pat.search(html)
    old = json.loads(m.group(2))
    same = old.get('events') == data['events'] and old.get('cats') == data['cats']
    data['checked'] = str(today)
    data['changed'] = old.get('changed', str(today)) if same else str(today)
    new = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    out = pat.sub(lambda m: m.group(1) + new + m.group(3), html, count=1)
    print(f'イベント{len(data["events"])}件・キャラ{len(data["cats"])}体', f'（中身が無く除外: {skipped}）' if skipped else '')
    if out == html:
        print('変更なし')
        return
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(out)
    print('index.html を更新しました')


if __name__ == '__main__':
    main()
