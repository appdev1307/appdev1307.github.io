# appdev1307.github.io

Developer website (GitHub Pages) for appdev1307's iOS apps.

## Structure
```
/                       developer home - lists all apps
/app-ads.txt            shared by ALL apps (one line per ad network account)
/assets/style.css       shared style
/maihoapho/             one folder per app
    index.html          app page        -> App Store Connect: Marketing URL
    support.html        support         -> App Store Connect: Support URL
    privacy.html        privacy policy  -> App Store Connect: Privacy Policy URL
    icon-256.png, apple-touch-icon.png
```

## Add a new app
1. Copy `maihoapho/` to `<new-app>/` and edit the 3 pages + icons.
2. Copy the `<div class="app">` block in `/index.html` and point it to `<new-app>/`.
3. In App Store Connect, set the app's Marketing URL to `https://appdev1307.github.io/` (or the app page),
   so ad networks find `/app-ads.txt` on this domain.
