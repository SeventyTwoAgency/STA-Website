#!/usr/bin/env python3
"""Writes the two pages of CopperTV QR codes, which link to each other.

    python3 -m pip install segno
    python3 _tools/coppertv-setup-codes.py

coppertv/setup-codes.html has a code for every country in the starter pack, and one for the whole pack. These hold only the
pack's address and a country code (CopperTV's spec/setup-code.md §6), so a changed pack needs no new codes.
coppertv/lineup-codes.html has a code for every country with its channel list inside (§1, coppertv_lineups.py). These don't
change after they are scanned: run this again for newer lists.
Run this again too when a country is added or removed, or when what a country has changes.
Only the unlisted coppertv/get.html links to these pages, and they link back. All three ask search engines to leave them out.
"""
import base64
import datetime
import html
import io
import json
import pathlib
import re
import urllib.request

import segno

import coppertv_lineups as lineups

PACK = "https://gist.githubusercontent.com/mattyg1/8575e867261def971d4ec152a6d6d707/raw/starter-pack.json"
FOLDER = pathlib.Path(__file__).resolve().parent.parent / "coppertv"


def link(code=""):
    return f"coppertv://setup#CTV2.{code}.{PACK}"


def flag(code):
    letters = {"UK": "GB"}.get(code, code)
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in letters) if len(letters) == 2 else "🌐"


def contents(region):
    """What a country's defaults bring: the things ticked when its code is opened."""
    def has(key):
        return any(not isinstance(i, dict) or i.get("default", True) for i in region.get(key, []))
    return [name for key, name in (("lineups", "channel list"), ("logo_folders", "logos"), ("guide_sources", "guide")) if has(key)]


def code_block(target, name):
    svg = segno.make(target, error="m", micro=False).svg_inline(scale=1, border=4, light="#fff", dark="#000", omitsize=True)
    svg = re.sub(r"<svg ", f'<svg role="img" aria-label="QR code: {html.escape(name, quote=True)}" ', svg, count=1)
    return f"""<div class="qr">{svg}</div>
        {buttons(target, name)}"""


def picture_block(target, name):
    """A code with a lot in it: a picture of one pixel a square, shown at a whole number of pixels a square."""
    code = segno.make(target, error="l", micro=False)
    side = code.symbol_size(border=4)[0]
    file = io.BytesIO()
    code.save(file, kind="png", scale=1, border=4)
    data = base64.b64encode(file.getvalue()).decode()
    return f"""<div class="qr big" style="width: {side * (640 // side)}px"><img alt="QR code: {html.escape(name, quote=True)}" width="{side}" height="{side}" src="data:image/png;base64,{data}"></div>
        {buttons(target, name)}"""


def buttons(target, name):
    return f"""<div class="actions qr-actions">
          <a class="btn btn-primary" href="{html.escape(target, quote=True)}">Open in CopperTV</a>
          <button class="btn btn-secondary" type="button" data-save="{html.escape(name, quote=True)}">Save picture</button>
          <button class="btn btn-secondary" type="button" data-copy>Copy link to this code</button>
        </div>"""


def country(region):
    code, name = region["code"], region["name"]
    has = contents(region)
    text = ", ".join(has).capitalize()
    note = "" if "channel list" in has else "<p class=\"muted\">There is no channel list for this country yet, so your channels stay in your provider's own groups.</p>"
    if not has:
        text, note = "Extras to choose from", ""
    return f"""    <details id="{code.lower()}" data-name="{html.escape(name.lower(), quote=True)} {code.lower()}">
      <summary><span>{flag(code)} {html.escape(name)} <span class="has">{text}</span></span></summary>
      <div>
        {note}
        {code_block(link(code), name)}
      </div>
    </details>"""


def lineup_country(region, found):
    code, name = region["code"], region["name"]
    lineup, groups, target, numbers = found
    count = sum(map(len, groups.values()))
    has = [f"{count} channels", *(c for c in contents(region) if c != "channel list")]
    source = f"{html.escape(lineup)} lineup, " if lineup != name else ""
    kinds = ", ".join(f"{html.escape(group)} {len(channels)}" for group, channels in groups.items())
    return f"""    <details id="{code.lower()}" data-name="{html.escape(name.lower(), quote=True)} {code.lower()}">
      <summary><span>{flag(code)} {html.escape(name)} <span class="has">{source}{", ".join(has)}</span></span></summary>
      <div>
        <p class="muted">{kinds}. {"With" if numbers else "Without"} channel numbers.</p>
        {picture_block(target, name)}
      </div>
    </details>"""


def write(file, page, **parts):
    text = TEMPLATE
    for key, value in {**page, **parts}.items():
        text = text.replace("{{" + key + "}}", value)
    assert "{{" not in text
    (FOLDER / file).write_text(text, encoding="utf-8")
    print(f"{file}: {(FOLDER / file).stat().st_size // 1024} KB")


def main():
    with urllib.request.urlopen(PACK, timeout=30) as response:
        pack = json.load(response)
    assert pack["format"] == "streamportal-starter-pack"
    regions = [r for r in pack["regions"] if r.get("code") and any(r.get(k) for k in ("lineups", "logo_folders", "guide_sources"))]
    # Countries by name, then the entries that belong to no country.
    regions.sort(key=lambda r: (r["code"] == "ALL", r["name"].replace("Ü", "U").replace("ü", "u")))
    codes = [r["code"] for r in regions]
    assert len(codes) == len(set(codes)) and all(re.fullmatch(r"[A-Z]{2,3}", c) for c in codes)
    countries = sum(c != "ALL" for c in codes)
    write("setup-codes.html", SETUP_PAGE, COUNTRIES="\n".join(map(country, regions)), COUNT=str(countries),
          PACK=html.escape(PACK, quote=True), ALL=code_block(link(), "All countries"))

    database = lineups.Database()
    rows = []
    for region in regions:
        if region["code"] == "ALL":
            continue
        found = lineups.published(region) or database.build(region)
        if found:
            rows.append(lineup_country(region, found))
        else:
            print(f"No list for {region['name']}")
    today = datetime.date.today()
    write("lineup-codes.html", LINEUP_PAGE, COUNTRIES="\n".join(rows), DATE=f"{today.day} {today:%B %Y}")



SETUP_PAGE = {
    "TITLE": "CopperTV setup codes",
    "HEADING": "Set up your country",
    "INTRO": "Scan a code to add a country's channel list, logos and guide to CopperTV. You see what it adds, and can change it, before anything is added.",
    "ABOUT": """Don't have CopperTV yet? <a href="get.html">Get CopperTV</a> first. Setups are part of CopperTV Pro. If CopperTV asks you to update, your version is too old for these codes.""",
    "OTHER": """Want the channel list inside the code itself? Use the <a href="lineup-codes.html">codes with the channel list inside</a>.""",
    "ENDING": """    <div class="callout all" id="everything">
      <h2>All countries in one code</h2>
      <p>Lists all {{COUNT}} countries, so you can tick the ones you want.</p>
      {{ALL}}
      <p class="note">The same list as a file: <a href="{{PACK}}">starter-pack.json</a>. Its address also works in CopperTV under Settings, Live TV, Lineups, Use a Starter Pack Link.</p>
    </div>

    <p class="muted">These codes hold no streams, logins or subscriptions. The channel lists, logos and guides come from other people's websites. Seventy Two Agency doesn't make them or promise that they are complete or stay available.</p>""",
}

LINEUP_PAGE = {
    "TITLE": "CopperTV channel list codes",
    "HEADING": "Channel lists inside a code",
    "INTRO": "Each code holds a country's whole channel list, so nothing has to be downloaded to read it. You see the list before anything is added.",
    "ABOUT": """Don't have CopperTV yet? <a href="get.html">Get CopperTV</a> first. Setups are part of CopperTV Pro. These codes have a lot in them: scan from a computer or tablet screen, hold your phone steady and let the code fill the picture.""",
    "OTHER": """A list doesn't change after you scan it. For lists that can update, use the <a href="setup-codes.html">setup codes</a>.""",
    "ENDING": """    <p class="muted">Lists made on {{DATE}}. These codes hold channel names, not streams, logins or subscriptions. Logos and guides are still downloaded from other people's websites, and you can turn them off before adding a list. Seventy Two Agency doesn't promise that the lists are complete.</p>
    <p class="muted">Lists named after a TV service come from <a href="https://github.com/PiratesIRC/Dispatcharr-Lineuparr-Plugin">Lineuparr</a>, copyright © 2026 Pirates IRC, used under the <a href="https://github.com/PiratesIRC/Dispatcharr-Lineuparr-Plugin/blob/main/LICENSE">MIT licence</a>, without their adult and radio groups. The others are made from the public domain <a href="https://github.com/iptv-org/database">iptv-org database</a>.</p>""",
}

TEMPLATE = """<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<meta name="robots" content="noindex, nofollow">
<link rel="icon" type="image/svg+xml" href="assets/icon.svg">
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">
<meta name="theme-color" content="#fbf7f3" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#1a1210" media="(prefers-color-scheme: dark)">
<link rel="stylesheet" href="assets/coppertv.css">
<style>
.has { display: block; font-weight: 400; font-size: 14px; color: var(--muted); }
.qr { width: 280px; max-width: 100%; margin: 8px auto 18px; border-radius: 12px; overflow: hidden; background: #fff; }
.qr svg { display: block; width: 100%; height: auto; }
.qr.big img { display: block; width: 100%; height: auto; image-rendering: pixelated; }
.qr-actions { justify-content: center; }
.qr-actions .btn { font-family: inherit; cursor: pointer; }
.all { text-align: center; }
.all h2 { margin-top: 0; }
#search { width: 100%; font: inherit; color: var(--text); background: var(--surface); border: 1px solid var(--line); border-radius: 14px; padding: 14px 18px; margin: 4px 0 16px; }
details { scroll-margin-top: 76px; }
button:focus-visible, #search:focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; }
@media (max-width: 600px) { .page-hero { padding-top: 32px; } }
</style>
</head>
<body>

<header class="site-header">
  <nav class="container nav" aria-label="Main">
    <a class="brand" href="./"><img src="assets/icon.svg" alt=""><span>CopperTV</span></a>
    <ul class="nav-links">
      <li class="hide-sm"><a href="./#features">Features</a></li>
      <li><a href="support.html">Support</a></li>
      <li><a href="privacy.html">Privacy</a></li>
      <li><a href="../apps">All apps</a></li>
    </ul>
  </nav>
</header>

<main>
  <div class="container narrow page-hero">
    <p class="eyebrow">Setup codes</p>
    <h1>{{HEADING}}</h1>
    <p>{{INTRO}}</p>
  </div>

  <div class="container narrow prose">
    <div class="callout">
      <p><strong>How to use a code</strong></p>
      <p>Add your own provider in CopperTV first. Then open a country below and scan its code with your phone's camera or from <strong>Add Your Setup</strong> in CopperTV. On this device, choose <strong>Open in CopperTV</strong>.</p>
      <p>{{ABOUT}}</p>
      <p>{{OTHER}}</p>
    </div>

    <h2 id="countries">Countries</h2>
    <label class="muted" for="search">Find a country</label>
    <input id="search" type="search" autocomplete="off" placeholder="Such as Spain">
{{COUNTRIES}}
    <p id="none" class="muted" hidden>No country matches that.</p>

{{ENDING}}
  </div>
</main>

<footer class="site-footer">
  <div class="container">
    <p class="footer-bottom">© 2026 <a href="https://www.seventytwoagency.co.uk/">Seventy Two Agency</a>. CopperTV supplies no channels, streams or subscriptions. <a href="privacy.html">Privacy policy</a> · <a href="terms.html">Terms of use</a></p>
  </div>
</footer>

<script>
const rows = [...document.querySelectorAll('details[data-name]')];
const search = document.getElementById('search');
const plain = text => text.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').trim();
search.addEventListener('input', () => {
  const words = plain(search.value);
  let shown = 0;
  for (const row of rows) { row.hidden = !plain(row.dataset.name).includes(words); if (!row.hidden) shown += 1; }
  document.getElementById('none').hidden = shown > 0;
});
// One code open at a time, so a camera can't read the wrong one.
for (const row of rows) row.addEventListener('toggle', () => { if (row.open) for (const other of rows) if (other !== row) other.open = false; });
// #uk opens on the United Kingdom.
function openFromAddress() {
  const row = rows.find(row => '#' + row.id === location.hash.toLowerCase());
  if (row) { row.open = true; row.scrollIntoView(); }
}
addEventListener('hashchange', openFromAddress);
openFromAddress();

document.addEventListener('click', async event => {
  const button = event.target.closest('button');
  if (!button) return;
  const block = button.closest('details, .all');
  if ('copy' in button.dataset) {
    const words = button.textContent;
    try {
      await navigator.clipboard.writeText(location.href.split('#')[0] + '#' + block.id);
      button.textContent = 'Copied';
    } catch { button.textContent = "Couldn't copy"; }
    setTimeout(() => { button.textContent = words; }, 1500);
  } else if (button.dataset.save) {
    const image = block.querySelector('.qr img');
    if (image) finish(image, image.naturalWidth * Math.ceil(1200 / image.naturalWidth), button.dataset.save);
    else save(block.querySelector('.qr svg'), button.dataset.save);
  }
});

// A PNG with the country's name under the code, ready to send.
function save(svg, name) {
  const copy = svg.cloneNode(true);
  copy.setAttribute('width', 900);
  copy.setAttribute('height', 900);
  const picture = new Image();
  picture.onload = () => finish(picture, 900, name);
  picture.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(copy));
}

function finish(picture, side, name) {
  const canvas = document.createElement('canvas');
  canvas.width = side;
  canvas.height = side + 100;
  const draw = canvas.getContext('2d');
  draw.fillStyle = '#fff';
  draw.fillRect(0, 0, side, side + 100);
  draw.imageSmoothingEnabled = false;
  draw.drawImage(picture, 0, 0, side, side);
  draw.fillStyle = '#000';
  draw.textAlign = 'center';
  draw.font = '600 44px -apple-system, "Segoe UI", Roboto, sans-serif';
  draw.fillText(name, side / 2, side + 25, side - 60);
  draw.font = '28px -apple-system, "Segoe UI", Roboto, sans-serif';
  draw.fillText('CopperTV setup', side / 2, side + 70, side - 60);
  const link = document.createElement('a');
  link.download = 'CopperTV setup - ' + name + '.png';
  link.href = canvas.toDataURL('image/png');
  link.click();
}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
