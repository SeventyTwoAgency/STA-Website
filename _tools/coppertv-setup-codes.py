#!/usr/bin/env python3
"""Writes coppertv/setup-codes.html: a QR code for every country in the starter pack, and one for the whole pack.

    python3 -m pip install segno
    python3 _tools/coppertv-setup-codes.py

The codes hold only the pack's address and a country code (CopperTV's spec/setup-code.md §6), so a changed pack needs no
new codes. Run this again when a country is added or removed, or when what a country has changes.
The page is not linked from anywhere and asks search engines to leave it out.
"""
import html
import json
import pathlib
import re
import urllib.request

import segno

PACK = "https://gist.githubusercontent.com/mattyg1/8575e867261def971d4ec152a6d6d707/raw/starter-pack.json"
PAGE = pathlib.Path(__file__).resolve().parent.parent / "coppertv" / "setup-codes.html"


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
        <div class="actions qr-actions">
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
    page = TEMPLATE.replace("{{COUNT}}", str(countries)).replace("{{PACK}}", html.escape(PACK, quote=True))
    page = page.replace("{{ALL}}", code_block(link(), "All countries")).replace("{{COUNTRIES}}", "\n".join(map(country, regions)))
    PAGE.write_text(page, encoding="utf-8")
    print(f"{PAGE.name}: {countries} countries, {PAGE.stat().st_size // 1024} KB")


TEMPLATE = """<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CopperTV setup codes</title>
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
    <h1>Set up your country</h1>
    <p>Scan a code to add a country's channel list, logos and guide to CopperTV. You see what it adds, and can change it, before anything is added.</p>
  </div>

  <div class="container narrow prose">
    <div class="callout">
      <p><strong>How to use a code</strong></p>
      <p>Add your own provider in CopperTV first. Then open a country below and scan its code with your phone's camera or from <strong>Add Your Setup</strong> in CopperTV. On this device, choose <strong>Open in CopperTV</strong>.</p>
      <p>Setups are part of CopperTV Pro. If CopperTV asks you to update, your version is too old for these codes.</p>
    </div>

    <h2 id="countries">Countries</h2>
    <label class="muted" for="search">Find a country</label>
    <input id="search" type="search" autocomplete="off" placeholder="Such as Spain">
{{COUNTRIES}}
    <p id="none" class="muted" hidden>No country matches that.</p>

    <div class="callout all" id="everything">
      <h2>All countries in one code</h2>
      <p>Lists all {{COUNT}} countries, so you can tick the ones you want.</p>
      {{ALL}}
      <p class="note">The same list as a file: <a href="{{PACK}}">starter-pack.json</a>. Its address also works in CopperTV under Settings, Live TV, Lineups, Use a Starter Pack Link.</p>
    </div>

    <p class="muted">These codes hold no streams, logins or subscriptions. The channel lists, logos and guides come from other people's websites. Seventy Two Agency doesn't make them or promise that they are complete or stay available.</p>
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
// setup-codes.html#uk opens on the United Kingdom.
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
    save(block.querySelector('.qr svg'), button.dataset.save);
  }
});

// A PNG with the country's name under the code, ready to send.
function save(svg, name) {
  const copy = svg.cloneNode(true);
  copy.setAttribute('width', 900);
  copy.setAttribute('height', 900);
  const picture = new Image();
  picture.onload = () => {
    const canvas = document.createElement('canvas');
    canvas.width = 900;
    canvas.height = 1000;
    const draw = canvas.getContext('2d');
    draw.fillStyle = '#fff';
    draw.fillRect(0, 0, 900, 1000);
    draw.drawImage(picture, 0, 0, 900, 900);
    draw.fillStyle = '#000';
    draw.textAlign = 'center';
    draw.font = '600 44px -apple-system, "Segoe UI", Roboto, sans-serif';
    draw.fillText(name, 450, 925, 840);
    draw.font = '28px -apple-system, "Segoe UI", Roboto, sans-serif';
    draw.fillText('CopperTV setup', 450, 970, 840);
    const link = document.createElement('a');
    link.download = 'CopperTV setup - ' + name + '.png';
    link.href = canvas.toDataURL('image/png');
    link.click();
  };
  picture.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(copy));
}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
