#!/usr/bin/env python3
"""Validate catalog.json and catalog2.json before publishing.

Usage:  python3 tools/check_catalog.py
Checks:
  - JSON structure (books / chapters / sections / parts)
  - book ids unique, file names unique and safe (no "/" or "..")
  - every part file is either inside the app (tools/bundled_files.txt) or in files/
  - every file in files/ has "Start" and "End" and at least one move line
  - version is a positive integer (bump it for every publish)
  - catalog.json (app 1.4 and older) lists no file with a "FEN:" start position
  - catalog2.json (app 1.5 and later): "FEN:" lines are well formed, a file may then have no moves
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []

def err(msg):
    errors.append(msg)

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
for CATALOG in ('catalog.json', 'catalog2.json'):
    with open(os.path.join(ROOT, CATALOG), encoding='utf-8') as f:
        cat = json.load(f)

    if not isinstance(cat.get('version'), int) or cat['version'] < 1:
        err(f'{CATALOG}: version must be a positive integer')

    seen_books, seen_files = set(), set()
    new_files = []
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
                for p in s.get('parts', []):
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
                    text = open(path, encoding='utf-8').read()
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

    print(f'{CATALOG} v{cat.get("version")}: {len(seen_books)} books, {len(seen_files)} parts, {len(new_files)} new files')
    all_files |= seen_files
    versions.append(cat.get('version'))

if versions[1] <= versions[0]:
    err('catalog2.json version must be higher than catalog.json version')

extra = sorted(set(os.listdir(os.path.join(ROOT, 'files'))) - all_files - {'README.md'})
for name in extra:
    print(f'warning: files/{name} is not used in any catalog')

if errors:
    print('\nERRORS:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('OK - ready to publish')
