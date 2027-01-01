# maihoapho-content

Downloadable content for the MaiHoaPho iOS app, served by GitHub Pages at
`https://appdev1307.github.io/maihoapho-content/`.

> GitHub Pages is public: anyone with the URL can download these files, also every older version in the git history.
> Pro locking is enforced inside the app (StoreKit 2), not by this site. Premium files can be encrypted (see below).

## Layout
```
catalog.json            catalog for app 1.4 and older (no file with a "FEN:" line)
catalog2.json           full catalog for app 1.5 and later (also handicap games and endgames)
files/<name>            NEW game files only (not shipped inside the app)
files/<name>_k1         a Premium game, encrypted with key 1
tools/bundled_files.txt files already inside the current app build - never re-upload them
tools/check_catalog.py  validator - run before every publish
```

## How the app uses it
1. On launch the app downloads `catalog2.json` (app 1.4 and older: `catalog.json`).
2. If its `version` is higher than the app's, the app downloads **only the files it does not have yet**
   (not in the app bundle, not downloaded before) from `files/`.
3. When every file is available, the new catalog becomes active at the **next launch**.

## Encrypted Premium games
- The AI program (repository `maihoapho-ai`) encrypts and publishes them. Do not write or change these files by hand.
- The end of the name says which key a file needs. **The keys are never in this repository.**
- An app without that key ignores the whole new catalog and keeps the games it has. So release the app with a new key first.
- `tools/check_catalog.py` cannot look inside these files. The AI program checks their moves before it publishes.

## Publish new content
1. Add the new game files to `files/` (header, `Start`, one move pair per line, `End`).
   Another start position: add a line `FEN: <position> w` before `Start`
   (upper case = side that moves first, its home row is the last row).
2. Edit `catalog2.json`, and `catalog.json` too if the new files have no `FEN:` line
   (keep the version of `catalog2.json` higher than the one of `catalog.json`):
   - add parts / sections / chapters, or a new book **at the end of `books`** (never reorder books; only the last one may be removed),
   - to correct a published game, give its file a **new name**: phones never download the same name again,
   - Pro: `"pro": true` + `"freeParts": N` on the book or on a section,
   - **increase `version` by 1**.
3. Run `python3 tools/check_catalog.py` until it prints `OK`. Run it **before** you commit, because it compares with the last commit.
4. Commit and push. GitHub Pages updates within a few minutes.

When a new app build is released with content moved into the app bundle,
regenerate `tools/bundled_files.txt` from that build's catalog.
