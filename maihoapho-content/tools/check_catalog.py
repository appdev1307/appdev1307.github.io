#!/usr/bin/env python3
"""Validate catalog.json and catalog2.json before publishing.

Usage:  python3 tools/check_catalog.py [--readable FOLDER]
Checks:
  - JSON structure (books / chapters / sections / parts)
  - book ids unique, file names unique and safe (no "/" or "..")
  - every part file is either inside the app (tools/bundled_files.txt) or in files/
  - every file in files/ has "Start" and "End" and at least one move line
  - every move line is written the way the app reads it, because a badly written move can crash the app
    (it does not check that the moves are legal)
  - version is a positive integer
  - compared with the last commit: a changed catalog has a higher version, the books keep their order
    (only books at the end may be added or removed), and a published file is not changed,
    because phones never download the same file name again
  - catalog.json (app 1.4 and older) lists no file with a "FEN:" start position
  - catalog2.json (app 1.5 and later): "FEN:" lines are well formed, a file may then have no moves
  - encrypted Premium files: the name ends with "_k" and the number of the key in the file, only in catalog2.json, and when
    one Premium file is encrypted, all are (except those inside the app)

This public folder has no key, so what is inside an encrypted file is not checked here. The AI program has the key. It gives
this script a folder with readable copies, and then the moves of those files are checked too.
"""
import hashlib, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAGIC = b'\xffMHP\x01'       # an encrypted file: MAGIC, key number, 12 bytes nonce, the encrypted text, 16 bytes tag
READABLE = sys.argv[sys.argv.index('--readable') + 1] if '--readable' in sys.argv else None
errors = []

def err(msg):
    errors.append(msg)

# "1. P2-5 M8.7", a move may be followed by (T) or (S); the last line may have only the first move.
# The app splits the line at every single space.
MOVE = r'(Tg|[XPMTSC])[1-9][-./][1-9]( \([TS]\))?'
MOVE_LINE = re.compile(r'\d+\. ?%s( %s)?' % (MOVE, MOVE))

def committed(path):
    """The content of a file in this folder in the last commit, None when it was not there."""
    r = subprocess.run(['git', 'show', 'HEAD:./' + path], cwd=ROOT, capture_output=True)
    return None if r.returncode else r.stdout

def committed_files():
    """{file name: git's id of the content} of files/ in the last commit."""
    r = subprocess.run(['git', 'ls-tree', '-z', 'HEAD', 'files/'], cwd=ROOT, capture_output=True)
    out = {}
    for line in r.stdout.decode('utf-8').split('\0') if r.returncode == 0 else []:
        if line:
            about, name = line.split('\t', 1)
            out[name[len('files/'):]] = about.split()[2]
    return out

def fen_ok(fen):
    rows = fen.split(' ')[0].split('/')
    if len(rows) != 10 or fen.count('K') != 1 or fen.count('k') != 1:
        return False
    for r in rows:
        if any(c.lower() not in 'rnhbeakcp123456789' for c in r):
            return False
        if sum(int(c) if c.isdigit() else 1 for c in r) != 9:
            return False
    return True

with open(os.path.join(ROOT, 'tools', 'bundled_files.txt'), encoding='utf-8') as f:
    bundled = set(line.strip() for line in f if line.strip())

all_files, versions = set(), []
closed = set()              # encrypted files that nobody looked into
for CATALOG in ('catalog.json', 'catalog2.json'):
    with open(os.path.join(ROOT, CATALOG), encoding='utf-8') as f:
        cat = json.load(f)

    if not isinstance(cat.get('version'), int) or cat['version'] < 1:
        err(f'{CATALOG}: version must be a positive integer')

    before = committed(CATALOG)
    if before is not None:
        before = json.loads(before.decode('utf-8'))
        if cat != before and not cat.get('version', 0) > before['version']:
            err(f'{CATALOG}: changed, so the version must be higher than {before["version"]}')
        ids, old_ids = [b.get('id') for b in cat.get('books', [])], [b['id'] for b in before['books']]
        n = min(len(ids), len(old_ids))
        if ids[:n] != old_ids[:n]:
            err(f'{CATALOG}: the order of the books changed ({old_ids} became {ids})')

    seen_books, seen_files = set(), set()
    new_files, encrypted, open_premium = [], set(), []
    for b in cat.get('books', []):
        bid = b.get('id')
        if not bid or bid in seen_books:
            err(f'book id missing or duplicated: {bid}')
        seen_books.add(bid)
        if b.get('treeLevel') not in (1, 3):
            err(f'{bid}: treeLevel must be 1 or 3')
        if not b.get('title'):
            err(f'{bid}: title missing')
        if not b.get('chapters'):
            err(f'{bid}: no chapters')
        for ch in b.get('chapters', []):
            if not ch.get('sections'):
                err(f'{bid}/{ch.get("title")}: no sections')
            for s in ch.get('sections', []):
                if not s.get('parts'):
                    err(f'{bid}/{s.get("title")}: no parts')
                free = s.get('freeParts', b.get('freeParts')) or 0 if s.get('pro', b.get('pro')) else len(s.get('parts', []))
                for number, p in enumerate(s.get('parts', [])):
                    name = p.get('file', '')
                    if not name or '/' in name or '..' in name:
                        err(f'{bid}: bad file name "{name}"')
                        continue
                    if name in seen_files:
                        err(f'duplicated file name: {name}')
                    seen_files.add(name)
                    if b.get('treeLevel') == 1 and not p.get('title'):
                        err(f'{bid}: part {name} needs a "title" (treeLevel 1)')
                    if name in bundled:
                        continue
                    path = os.path.join(ROOT, 'files', name)
                    if not os.path.isfile(path):
                        err(f'missing file: files/{name}')
                        continue
                    new_files.append(name)
                    data = open(path, 'rb').read()
                    key = re.search(r'_k([1-9]\d*)$', name)
                    if data.startswith(MAGIC):
                        encrypted.add(name)
                        if CATALOG == 'catalog.json':
                            err(f'files/{name}: is encrypted, only allowed in catalog2.json')
                        if len(data) <= len(MAGIC) + 1 + 12 + 16 or not key or int(key.group(1)) != data[len(MAGIC)]:
                            err(f'files/{name}: is damaged, or its name does not end with "_k" and the number of its key')
                            continue
                        copy = os.path.join(READABLE, name) if READABLE else ''
                        if not os.path.isfile(copy):
                            closed.add(name)
                            continue
                        data = open(copy, 'rb').read()
                    elif key:
                        err(f'files/{name}: the name says that it is encrypted, but it is not')
                    elif number >= free:
                        open_premium.append(name)
                    try:
                        text = data.decode('utf-8')
                    except UnicodeDecodeError:
                        err(f'files/{name}: is not a text file')
                        continue
                    lines = text.split('\n')
                    if 'Start' not in text or 'End' not in text:
                        err(f'files/{name}: needs "Start" and "End" lines')
                    else:
                        a = next(i for i, l in enumerate(lines) if 'Start' in l)
                        b2 = next((i for i, l in enumerate(lines) if 'End' in l and i > a), None)
                        moves = [l for l in lines[a + 1:b2] if l.strip()] if b2 else []
                        fen = next((l[4:].strip() for l in lines[:a] if l.startswith('FEN:')), None)
                        if fen is not None and CATALOG == 'catalog.json':
                            err(f'files/{name}: has "FEN:", only allowed in catalog2.json')
                        if fen is not None and not fen_ok(fen):
                            err(f'files/{name}: bad FEN "{fen}"')
                        if not moves and fen is None:
                            err(f'files/{name}: no moves between Start and End')
                        if b2 is None:
                            err(f'files/{name}: "End" must come after "Start"')
                        last = max((i for i in range(a + 1, b2 or 0) if lines[i].strip()), default=0)
                        for i in range(a + 1, last + 1):
                            line = lines[i].strip(' \t')
                            m = MOVE_LINE.fullmatch(line)
                            if not m or i < last and not m.group(3):
                                err(f'files/{name}: line {i + 1} is not a move line: "{line}"')

    if encrypted:
        for name in open_premium:
            err(f'files/{name}: is a Premium game that everyone can read. Publish it with the AI program, which encrypts it')
    print(f'{CATALOG} v{cat.get("version")}: {len(seen_books)} books, {len(seen_files)} parts, {len(new_files)} new files, {len(encrypted)} encrypted')
    all_files |= seen_files
    versions.append(cat.get('version'))

if versions[1] <= versions[0]:
    err('catalog2.json version must be higher than catalog.json version')

old_files = committed_files()
for name in sorted(all_files & set(old_files)):
    path = os.path.join(ROOT, 'files', name)
    if os.path.isfile(path):
        data = open(path, 'rb').read()
        if hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest() != old_files[name]:
            err(f'files/{name}: a published file was changed. Give the corrected game a new file name')

extra = sorted(set(os.listdir(os.path.join(ROOT, 'files'))) - all_files - {'README.md'})
for name in extra:
    print(f'warning: files/{name} is not used in any catalog')

if closed:
    print(f'note: {len(closed)} encrypted files were not opened, because this folder has no key')

if errors:
    print('\nERRORS:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('OK - ready to publish')
