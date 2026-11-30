# Источник: навык lending (NeuroAkyl, 19.10.2026). Нужен Python 3, без библиотек.
# python3 kgflat.py flat ru.json строки.txt   |   python3 kgflat.py build ru.json ответ.txt kg.json
# Плоский список строк ru.json для перевода и сборка kg.json обратно.
import json, re, sys
SKIP_KEYS = {'img', 'num', 'url', 'module', 'id', 'price', 'currency', 'day'}
def walk(o, path, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in SKIP_KEYS: continue
            walk(v, path + [k], out)
    elif isinstance(o, list):
        for i, v in enumerate(o): walk(v, path + [i], out)
    elif isinstance(o, str) and re.search(r'[А-Яа-яЁё]', o):
        out.append((path, o))
def setp(o, path, v):
    for p in path[:-1]: o = o[p]
    o[path[-1]] = v
mode, ru, a = sys.argv[1], sys.argv[2], sys.argv[3]
d = json.load(open(ru, encoding='utf-8'))
items = []; walk(d, [], items)
if mode == 'flat':
    open(a, 'w', encoding='utf-8').write('\n'.join(f'{i+1}. {s}' for i, (_, s) in enumerate(items)) + '\n')
    print(len(items), 'строк')
else:
    ans = {}
    for line in open(a, encoding='utf-8'):
        m = re.match(r'\s*(\d+)\.\s+(.*\S)', line)
        if m: ans[int(m.group(1))] = m.group(2)
    miss = [i+1 for i in range(len(items)) if i+1 not in ans]
    if miss: sys.exit(f'нет строк: {miss}')
    for i, (p, _) in enumerate(items): setp(d, p, ans[i+1])
    json.dump(d, open(sys.argv[4], 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('собрано', len(items))
