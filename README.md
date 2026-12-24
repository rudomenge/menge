# menge.nl

Static portfolio site of Rudo Menge (poster lanes). No build step: Cloudflare Pages serves the repository root as is.

- `index.html` – the whole site
- `img/`, `img/s/` – images, `vid/` – looping videos (every file under 25 MiB, the Cloudflare Pages limit)
- Test panels and desk objects: not in the live page at all (no ?test switch); testing happens in the artifact.
  `tools/live_clean.py` takes them out on every "zet live" and keeps their start values for the page code,
  fixes the hover lens on copied lane tiles, sets English labels and alt texts, and writes the SEO head
  (title, description, canonical, Open Graph with `img/og/home-1200x630.jpg`, JSON-LD).
- `robots.txt` and `sitemap.xml` are written by `make_live.py`. New homepage images need an alt text in `ALT` in `tools/live_clean.py` (make_live prints which ones are missing).

## Version and visitor counter

Top left the live site shows `version – visitors`, e.g. `1.0 – 123`.

- `VERSION` holds the current version. Every "zet live" raises it by 0.1:
  `python3 tools/make_live.py <downloaded artifact index.html> --bump`
  (the script also applies the live-only edits, see above).
- `functions/api/count.js` (Cloudflare Pages Function) counts each browser once, using a
  localStorage flag, no cookies. It needs a KV namespace bound as `COUNTER` to the Pages
  project; without it the label shows only the version.
