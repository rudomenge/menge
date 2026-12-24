"""Live-only clean-up and SEO for menge.nl, run by make_live.py on every "zet live".

The artifact (Posterbanen 2) stays the place where Menge tests: it keeps its test panels.
The live page gets, on top of what make_live.py already did:
  - no test panels, no tweak buttons and no desk objects in the page (settings baked in)
  - the hover lens fixed on the copied lane tiles (--l was NaN there)
  - English aria-labels and alt texts
  - SEO: title, description, canonical, Open Graph, JSON-LD, a text h1
Every patch checks that the code it changes is still there, so a changed artifact fails loudly
instead of silently going live half-done.
"""
import html, json, re
from html.parser import HTMLParser

SITE = 'https://menge.nl/'
TITLE = 'Rudo Menge – Graphic Design & Art Direction, Groningen'
DESC = ('Graphic designer and art director in Groningen (NL). Posters, book design, exhibition design '
        'and brand identities for culture and museums.')
OG_IMAGE = SITE + 'img/og/home-1200x630.jpg'

PANELS = ('panel', 'casesPanel', 'aboutPanel')
TWEAK_BUTTONS = ('testbtn', 'casesTweak', 'aboutTweak')


def need(s, x, n=1):
    assert s.count(x) == n, f'live_clean: expected {n}x {x[:90]!r}, found {s.count(x)}'


def rep(s, old, new, n=1):
    need(s, old, n)
    return s.replace(old, new)


# ---------- 1. test panels out, their settings baked in ----------

class _Controls(HTMLParser):
    """Keeps only what the page's code reads from a panel: the controls and their values, no labels."""
    KEEP = {'input', 'select', 'option', 'button', 'output', 'textarea'}
    ATTRS = {'id', 'type', 'min', 'max', 'step', 'value', 'checked', 'selected', 'hidden', 'aria-pressed', 'class'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack, self.opt = [], [], False

    def _tag(self, tag, attrs):
        a = ''.join(f' {k}' if v is None else f' {k}="{html.escape(v, quote=True)}"'
                    for k, v in attrs if k in self.ATTRS or k.startswith('data-'))
        return f'<{tag}{a}>'

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        keep = tag in self.KEEP or 'id' in d or tag == 'section'
        if tag == 'input':
            self.out.append(self._tag(tag, attrs)); return   # void element
        self.stack.append(tag if keep else None)
        if keep:
            self.out.append(self._tag(tag, attrs))
        self.opt = tag == 'option' and 'value' not in d

    def handle_endtag(self, tag):
        if tag == 'input' or not self.stack: return
        t = self.stack.pop()
        if t: self.out.append(f'</{t}>')
        self.opt = False

    def handle_data(self, data):
        if self.opt: self.out.append(html.escape(data.strip()))


def strip_panels(s):
    kept = []
    for pid in PANELS:
        a = s.index(f'<section class="panel" id="{pid}"')
        b = s.index('</section>', a) + len('</section>')
        need(s[a:b], '<section', 1)
        p = _Controls(); p.feed(s[a:b]); p.close()
        kept.append(''.join(p.out))
        s = s[:a] + s[b:]
    for bid in TWEAK_BUTTONS:
        a = s.index(f'<button class="testbtn" id="{bid}"')
        b = s.index('</button>', a) + len('</button>')
        kept.append(f'<button id="{bid}" hidden></button>')
        s = s[:a] + s[b:].lstrip(' ')
    assert 'class="panel"' not in s and 'class="testbtn"' not in s
    # The page code reads its settings from the panel controls. On the live site those controls are
    # not in the page: they live in a detached box that only the code can reach, with the start values
    # of the artifact. Visitors see no panel, and remembered test settings (localStorage) are ignored.
    box = ''.join(kept).replace(' class="panel"', '').replace('\\', '\\\\').replace('`', '\\`').replace('${', '\\${')
    shim = ('<script>\n'
            '// live site: no test panels. Their controls hold the site settings; they are kept out of the page\n'
            '// in a detached box with the start values (made by tools/live_clean.py on "zet live").\n'
            '{ const box = document.createElement(\'div\'); box.innerHTML = `' + box + '`;\n'
            '  const byId = document.getElementById.bind(document);\n'
            '  document.getElementById = id => byId(id) || box.querySelector(\'#\' + CSS.escape(id)); }\n'
            '</script>\n')
    first = '<script>'
    i = s.index(first)
    s = s[:i] + shim + s[i:]
    # $() is the page's own getElementById, so it finds the box too
    need(s, 'const $ = id => document.getElementById(id);')
    # the one place that looks the panel up with a selector instead of an id
    s = rep(s, "[...document.querySelectorAll('#bgSeg button')]", "[...$('bgSeg').querySelectorAll('button')]")
    # test settings remembered by a browser (the store() helper and a few direct keys) do not count live
    s = rep(s, "const store = (k, v) => { try {", "const store = (k, v) => { return null; try {")
    for k in ('mgLogoWM2', 'mgLogoUp3', 'mgTkUp', 'mgNavS3', 'mgNavSM3', 'mgLoadbar2', 'mgLbStyle2'):
        s = rep(s, f"localStorage.getItem('{k}')", 'null')
    return s


# ---------- 2. desk objects (pen, pocket knife, eraser) out ----------

def strip_desk(s):
    m = re.search(r'<div class="sk-desk" aria-hidden="true">(?:<img [^>]*>)+</div>', s)
    assert m, 'live_clean: desk objects markup not found'
    return s[:m.start()] + s[m.end():]


# ---------- 3. bugs ----------

def fix_lens_on_copies(s):
    # cloneNode copies the tile but not its JS property _l, so the hover lens on copies computed NaN
    return rep(s, "c2.querySelectorAll('.tile').forEach(t => { t.classList.remove('near');",
               "c2.querySelectorAll('.tile').forEach(t => { t._l = 0; t.classList.remove('near');")


# ---------- 4. English labels and alt texts ----------

ARIA = {
    'Werk van Menge Ontwerpen': 'Work by Rudo Menge',
    'Over Rudo Menge: Art Direction &amp; Design. Posters, Identities, Books, Exhibitions':
        'About Rudo Menge: Art Direction &amp; Design. Posters, identities, books, exhibitions',
    'Volgend project': 'Next project',
    'Vorig project': 'Previous project',
    'Over Rudo Menge': 'About Rudo Menge',
    'Portret van Rudo Menge': 'Portrait of Rudo Menge',
    'Info sluiten': 'Close About',
    'Mail info@menge.nl': 'Email info@menge.nl',
    'Bel +31 6 23 86 61 65': 'Call +31 6 23 86 61 65',
    'Cases als speelkaarten': 'Work',
    'Terug naar home': 'Back to home',
    'Rudo Menge, Art Direction &amp; Design: terug naar de start': 'Rudo Menge, Art Direction &amp; Design: back to the start',
    'Kaart naar links wegvegen': 'Swipe card to the left',
    'Kaart naar rechts wegvegen': 'Swipe card to the right',
    'Kaart naar boven wegvegen': 'Swipe card up',
    'Kaart naar beneden wegvegen': 'Swipe card down',
    'Open het pakje met kaarten': 'Open the pack of cards',
}

# alt texts for the homepage lane images, by SLIDES id (written from the images themselves).
# New images without an entry get alt="" (and make_live prints them, so they can be added here).
ALT = {
    'h-mw6m3rhovtrw': 'Mondo Mendini book, book design',
    'h-mw6lkae0dafw': 'Iris van Herpen book, book design',
    'h-rudo-joram': 'Rudo Menge, photographed by Joram Krol',
    'h-mw6904i2qlaa': 'Poster for the exhibition Alaïa: Azzedine Alaïa in the 21st Century, Groninger Museum',
    'h-mw5vtl923xc8': 'Exhibition view, exhibition design',
    'h-mw5up5jhd556': 'Erwin Olaf: Silver book with red cover, book design',
    'h-mw5up36rcib5': 'Art book with a patterned cover, book design',
    'h-mw5umxpk0kds': 'Studio Job & the Groninger Museum book, cover design',
    'h-mw5uikamo6nd': 'Hussein Chalayan exhibition poster, Groninger Museum',
    'h-mw5uijbyi4ia': 'Mariko Mori: Oneness exhibition poster, Groninger Museum',
    'h-mw5uiihs19d2': 'Ooginoog poster for the photography collection of the Groninger Museum',
    'h-mw5uifxdkyac': 'Poster for the Groninger Museum collection',
    'h-mw5uietmzuhv': 'Joris Laarman Lab exhibition poster, Groninger Museum',
    'h-mw5uhbfj1foc': 'Bernhard Willhelm & Jutta Kraus exhibition poster, Groninger Museum',
    'h-mw5uhae92nqi': 'Alter Ego, Studio Job exhibition poster',
    'h-mw5uh902fxq4': 'Erik van Lieshout: Naughty Nature exhibition poster, Groninger Museum',
    'h-mw5ugg75s0o5': 'Marc Quinn: Recent Sculpture exhibition poster, Groninger Museum',
    'h-mw5ufxzum8bs': 'Marc Newson exhibition poster, Groninger Museum',
    'h-mw5u6jdvo2z2': 'Marc Quinn book, book design',
    'h-mw5u691eonmr': 'Rolling Stones tongue sculpture outdoors at night',
    'h-mw5u3rup5pa4': 'JR: Chronicles exhibition poster, Groninger Museum',
    'h-mw5tzyccfvjm': 'Exhibition view, exhibition design',
    'h-mw5t3vxbgc7m': 'Alaïa book with silver cover, book design',
    'h-mw5s92mmkm33': 'Red gift box with a champagne bottle, packaging design',
    'h-mw5s8xmn9jsg': 'Cartier book with an embossed white cover, book design',
    'gm-newson-detail-letters': 'Marc Newson exhibition, large lettering in the museum',
    'nno-season-2012': 'Noord Nederlands Orkest season 2012–2013 poster',
    'ag-ploeg-08a': 'Exhibition view with paintings on blue walls',
    'gm-2019-roosegaarde-poster': 'Daan Roosegaarde: Presence exhibition poster, Groninger Museum',
    'gm-book-alias-spread-01-1340': 'Alaïa book, inside spreads',
    'gm-2021-rodin-book-insert-3000x2120': 'Rodin book, book design',
    'book-tc': 'Tea & Coffee Piazza book, book design',
    'graffiti-3000x2000-px': 'Graffiti in Groningen exhibition poster',
    'fat-vrouw-a0-def-2x3': 'Fatale vrouwen exhibition poster, Groninger Museum',
    'gm-mag-jr-2': 'Groninger Museum magazine cover with JR',
    'ag-ploeg-11p': 'Exhibition view with a wall of framed portraits',
    'gm-jr-poster': 'JR: Chronicles exhibition poster, Groninger Museum',
    'abri-nacht': 'Het Onbekende Rusland poster in a bus shelter at night',
    'gm-2022-kleur-3000x2000': 'Kleur! exhibition poster, Groninger Museum',
    'bron-gm-teacoffee-allesandro': 'Tea & Coffee Piazza book, inside spread',
    '2022-gianni-versace-poster': 'Gianni Versace Retrospective exhibition poster, Groninger Museum',
    'werkman-combi': 'Exhibition view with a printing press and framed prints',
    'gm-rodin-poster': 'Rodin: Genius at Work exhibition poster, Groninger Museum',
    'gm-2021-poster-nnt-fellini-3000x2000': 'Fellini theatre poster, Noord Nederlands Toneel',
    'abri-1': 'Ooginoog poster in a bus shelter',
    'h-rudo-profiel': 'Portrait of Rudo Menge',
    'gm-poste-la-chapelle': 'LaChapelle: Good News for Modern Man exhibition poster, Groninger Museum',
    'nnt-posters': 'Oresteia theatre poster, Noord Nederlands Toneel',
    'gm-folker-poster': 'Folkert de Jong: Circle of Trust exhibition poster, Groninger Museum',
    'f-a-poster-nno-2013': 'Noord Nederlands Orkest concert poster',
    'rm-beme8983-hdr-mail': 'Wall of posters in a museum gallery',
    'mng-various-qee-gm': 'Qee toy figure on a tiled box, Groninger Museum',
    'gm-bowie-thank-you-adv-def': 'David Bowie is exhibition poster, Groninger Museum',
    'gm-mag-bowie2-2': 'Groninger Museum magazine cover, David Bowie is',
    'gm-2021-boek-iris-3000x2000': 'Iris van Herpen book, book design',
    'gm-empel-poster-010': 'Ruud van Empel: Photoworks exhibition poster, Groninger Museum',
    'gm-onbekende-rusland': 'Het Onbekende Rusland exhibition poster, Groninger Museum',
    'gm-2019-chihuly-poster': 'Chihuly exhibition poster, Groninger Museum',
    'gm-mariko-mori-poster': 'Mariko Mori: Oneness exhibition poster, Groninger Museum',
    'jr-rudo': 'Framed photographs in the JR: Chronicles exhibition',
    'affiche-a0-def-converted': 'Erik van Lieshout: Naughty Nature exhibition poster',
    'cycloon-ruw': 'Cycling jersey design for Cycloon',
    'gm-abri-wk32': 'Fatale vrouwen poster in a bus shelter',
    'f-b-poster-nno-2013': 'Noord Nederlands Orkest concert poster',
    'ag-ploeg-11j': 'Exhibition view with expressionist paintings',
    'gm-lamsweerde-2x3': 'Ooginoog poster, Groninger Museum',
    'f-c-poster-nno-2013': 'Noord Nederlands Orkest concert poster',
    'a0-affiche-repin-def02-converted': 'Ilja Repin exhibition poster, Groninger Museum',
    'menge-boeken-site-mag-current-view': 'Groninger Museum magazine, David Bowie is',
    'gm-book-alaia-10-spread': 'Alaïa book, inside spread',
    'gm-onthemove-wk36': 'Marc Quinn poster in a bus shelter',
    'gm-divers-showreel-v2': 'Gianni Versace Retrospective, exhibition design',
    'gm-divers-showreel': 'Posters on a curved museum wall',
    'joram-krol-showreel': 'Visitors in a photography exhibition',
    'gm-2021-erwin-olaf-silver-3000x2120': 'Erwin Olaf: Silver exhibition poster, Groninger Museum',
    'showreel-slow': 'Posters on a curved museum wall',
    'tattoo-showreel': 'Tattoo exhibition at Forum Groningen, exhibition design',
    'trump-serrano-showreel': 'Andres Serrano exhibition view',
}


def english(s):
    for nl, en in ARIA.items():
        n = s.count(f'aria-label="{nl}"') + s.count(f"'aria-label', '{nl}'")
        if not n:
            print(f'  note: aria-label {nl!r} no longer in the artifact')
        s = s.replace(f'aria-label="{nl}"', f'aria-label="{en}"').replace(f"'aria-label', '{nl}'", f"'aria-label', '{en}'")
    # lane tiles: alt text per image, videos get the same text as label
    j = s.index('const SLIDES = ') + len('const SLIDES = ')
    ids = [x['id'] for x in json.loads(s[j:s.index('];', j) + 1]) if not x.get('t')]
    missing = [i for i in ids if i not in ALT]
    if missing:
        print('  note: no alt text yet for', ', '.join(missing))
    alt = {i: ALT[i] for i in ids if i in ALT}
    s = rep(s, 'const BASE = SLIDES.map(',
            'const ALT = ' + json.dumps(alt, ensure_ascii=False) + ';   // alt texts (live only, tools/live_clean.py)\n'
            'const altOf = src => { const i = BASE.indexOf(src); return i < 0 ? \'\' : ALT[SLIDES[i].id] || \'\'; };\n'
            'const BASE = SLIDES.map(')
    s = rep(s, "img.dataset.src = src; img.alt = '';", 'img.dataset.src = src; img.alt = altOf(src);')
    s = rep(s, "v.muted = true; v.preload = 'none';",
            "v.muted = true; if (altOf(src)) v.setAttribute('aria-label', altOf(src)); v.preload = 'none';")
    # cards on the desktop About: same alt as the Work cards (their title)
    s = rep(s, 'let h = `<img src="${c.bk.src}" alt="" decoding="async">`;',
            'let h = `<img src="${c.bk.src}" alt="${(c.title || \'\').replace(/&/g, \'&amp;\').replace(/"/g, \'&quot;\').replace(/</g, \'&lt;\')}" decoding="async">`;')
    # the older Cases view: alt from its caption
    s = rep(s, "else { m = new Image(); m.alt = '';", "else { m = new Image(); m.alt = (c.cap || '').replace(/\\n/g, ', ');")
    return s


# ---------- 5. SEO head ----------

def seo(s):
    ld = {
        '@context': 'https://schema.org',
        '@type': 'ProfessionalService',
        'name': 'Rudo Menge',
        'url': SITE,
        'image': OG_IMAGE,
        'logo': SITE + 'img/icon/icon-192.png',
        'description': DESC,
        'email': 'info@menge.nl',
        'telephone': '+31623866165',
        'address': {'@type': 'PostalAddress', 'streetAddress': 'Aweg 4-2', 'postalCode': '9718 CS',
                    'addressLocality': 'Groningen', 'addressCountry': 'NL'},
        'areaServed': 'NL',
        'knowsAbout': ['Graphic design', 'Art direction', 'Book design', 'Exhibition design',
                       'Poster design', 'Brand identity'],
        'founder': {'@type': 'Person', 'name': 'Rudo Menge', 'jobTitle': 'Graphic designer and art director'},
    }
    e = lambda x: html.escape(x, quote=True)
    head = (f'<title>{e(TITLE)}</title>'
            f'<meta name="description" content="{e(DESC)}">'
            f'<link rel="canonical" href="{SITE}">'
            f'<meta property="og:type" content="website"><meta property="og:url" content="{SITE}">'
            f'<meta property="og:site_name" content="Rudo Menge">'
            f'<meta property="og:title" content="{e(TITLE)}"><meta property="og:description" content="{e(DESC)}">'
            f'<meta property="og:image" content="{OG_IMAGE}"><meta property="og:image:width" content="1200">'
            f'<meta property="og:image:height" content="630"><meta property="og:image:alt" content="Posters by Rudo Menge: Graffiti in Groningen, Fellini, Kleur!, Chihuly and LaChapelle">'
            f'<meta name="twitter:card" content="summary_large_image">'
            '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace('</', '<\\/') + '</script>')
    # make_live.py put in a title and description: replace them with the SEO ones
    s, n = re.subn(r'<title>[^<]*</title><link rel="preconnect"', '<link rel="preconnect"', s, 1)
    assert n == 1
    s, n = re.subn(r'<meta name="description" content="[^"]*">', head, s, 1)
    assert n == 1
    # a text h1 for search engines next to the logo picture (screen readers read it too)
    s = rep(s, '<h1 class="logo logo-d" id="logoD"><img src="img/logo-desktop.png" alt="Rudo Menge, Design &amp; Art Direction">',
            '<h1 class="logo logo-d" id="logoD"><img src="img/logo-desktop.png" alt="Rudo Menge, Design &amp; Art Direction">'
            '<span class="vh"> – graphic design, art direction, book and exhibition design in Groningen</span>')
    s = rep(s, '<style>:root{color-scheme',
            '<style>.vh{position:absolute!important;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}</style><style>:root{color-scheme')
    return s


def clean(s):
    s = strip_panels(s)
    s = strip_desk(s)
    s = fix_lens_on_copies(s)
    s = english(s)
    s = seo(s)
    return s
