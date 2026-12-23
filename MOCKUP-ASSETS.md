# Assets

The HTML/CSS/JS in this folder was captured from the agency's previous site,
`https://www.emeraldmedia.agency/`, and rebranded to SUHAIL. The original
images and fonts were **not** captured, so everything under `images/` and
`assets/` is either generated stand-in artwork or built from the two brand
cutouts in `assets/brand/`.

## Brand assets — real

Built from the sources in `assets/brand/` by `tools/make-brand-assets.py`:

```
python -I tools/make-brand-assets.py
```

| Source | Output | Size | Used for |
|---|---|---|---|
| `assets/brand/figure-source.png` | `images/hero-figure.webp` | 503x1500 | the figure in the middle of the hero |
| `assets/brand/logo-source.png` | `images/logo-suhail.png` | 512 | logo mark (hero, top bar, footer, legal pages) |
| | `images/favicon.png`, `apple-touch-icon.png` | 48, 180 | icons |
| | `images/og-image.jpg` | 1200x630 | social share card |

Both sources already carry an alpha channel, so "cropping out the subject" is a
trim to the alpha bounding box — nothing of the subject is cut.

## Stand-in artwork — placeholder

Produced by `tools/make-mockups.py`:

```
python -I tools/make-mockups.py
```

| Path | Count | Size | Stands in for |
|---|---|---|---|
| `images/hero-bg.webp` | 1 | 1672x941 | the stats card's thumbnail |
| `images/logo-gem.png` | 1 | 354x480 | the old gem mark (unused since the rebrand) |
| `images/creator.jpg`, `business.jpg` | 2 | portrait | audience photos |
| `images/clients/*` | 16 | varies | client avatars and wordmarks |
| `assets/portfolio/long-NN.webp` | 4 | 1280x720 | 16:9 video posters |
| `assets/portfolio/short-NN.webp` | 6 | 720x1280 | 9:16 video posters |
| `assets/creators/step-N.webp` | 6 | 640x940 | process cards (creators page) |

The artwork is drawn in the original green and hue-rotated into the Teal Ocean
palette on the way out (`tealify`), which lands it on the stylesheet's values:
`#031417 · #062C30 · #0FA3A8 · #2ED4C7 · #D9FAF6`. Client logos keep their own
brand colours and are not rotated.

Dimensions match the `width`/`height` attributes in the markup and the
`aspect-ratio` rules in the CSS, so nothing reflows. Titles are taken from the
page's own `aria-label` text, so the placeholders carry the real captions.

## Not generated

**Fonts.** `fonts/Satoshi-Regular.otf`, `fonts/MonumentExtended-Ultrabold.otf`
and `fonts/Anton-Regular.ttf` are absent. Satoshi and Monument Extended are
commercial faces and are not mine to redistribute; Anton is OFL and can be
pulled from Google Fonts if you want it.

The CSS already declares fallbacks, so the pages render fine without them:

```css
--sans: "Satoshi", "Helvetica Neue", Arial, sans-serif;
--wide: "Monument Extended", "Arial Black", sans-serif;
```

The three JS text-fitters re-measure against whatever font actually loads, so
headings still fill their containers — they just won't match the original
proportions.

**Video.** The portfolio `<video>` elements point at
`https://media.suhail.agency/*.mp4`. That host does not exist yet: the posters
are local and render fine, but pressing play will fail until the videos are
published there (they used to stream from `media.emeraldmedia.agency`).

## Running it

Serve the folder rather than opening `index.html` from disk:

```
python -m http.server 8777
```

then open `http://127.0.0.1:8777/`.
