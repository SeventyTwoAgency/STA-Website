"""Channel lists small enough to go inside a QR code, for coppertv-setup-codes.py.

A country the starter pack has a lineup for uses that one: the pack's own choice if a code can hold it, or else the biggest that
fits. Every other country's list is built here from iptv-org's public domain channel database: the channels that are
listed by the most TV guides, with the country's own before international ones, grouped by kind and without numbers.
The text and its limits are CopperTV's spec/setup-code.md §1 to §3.
"""
import base64
import collections
import csv
import io
import json
import re
import urllib.request
import zlib

DATABASE = "https://raw.githubusercontent.com/iptv-org/database/master/data/"
GUIDES = "https://iptv-org.github.io/api/guides.json"
MAX_CHANNELS = 300
MAX_LINK = 2900
# For the lists built here: a code with fewer channels is easier to scan.
MOST = 180
# Channels that no guide lists fill a short list up to this.
ENOUGH = 60

# Groups of a published lineup that don't go in a code: adult channels, and radio, which would crowd out the television.
LEFT_OUT = re.compile(r"\b(adults?|erotic|gay|charme|xxx|radio)\b", re.I)

# In the order the groups appear. A channel goes in the group of its first category found here.
KINDS = {
    "News": ("news", "business", "weather"),
    "Sport": ("sports", "auto"),
    "Kids": ("kids", "animation"),
    "Films": ("movies",),
    "Music": ("music",),
    "Documentaries": ("documentary", "education", "science", "travel", "outdoor"),
    "Lifestyle": ("lifestyle", "cooking", "relax", "interactive"),
    "Religious": ("religious",),
    "Entertainment": ("entertainment", "series", "comedy", "classic", "family", "culture"),
    "General": ("general", "public", "legislative"),
}
ORDER = ("General", "Entertainment", "Films", "Sport", "News", "Documentaries", "Lifestyle", "Kids", "Music", "Religious")
# For a channel with no category.
WORDS = (
    ("Sport", r"sports?|eurosport|espn|golf|f1|fight"), ("News", r"news|cnn|noticias"), ("Kids", r"kids|junior|jr|nick\w*|cartoon\w*|disney|baby\w*"),
    ("Films", r"movies?|films?|cine\w*|kino\w*|hbo|cinemax"), ("Music", r"music|mtv|hits"), ("Documentaries", r"discovery|history|geographic|nature|planet"),
)
# Which edition of an international channel it is. Providers leave it out.
EDITION = re.compile(r"\s+(Latin America|Southeast Asia|Western Europe|Scandinavia|Europe|Asia|CEE|EMEA|MENA|Africa|International|World)$")
# Online channels that no provider carries under these names.
ONLINE = re.compile(r"pluto tv|samsung tv plus|rakuten|xumo|plex|filmrise|xite", re.I)


def fetch(address):
    with urllib.request.urlopen(address, timeout=60) as response:
        return response.read().decode("utf-8")


def clean(text):
    return " ".join(re.sub(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]", " ", str(text)).split())[:80].strip()


def escape(text):
    text = text.replace("%", "%25").replace("|", "%7C")
    return "%23" + text[1:] if text.startswith("#") else text


def links(region):
    """The logo folders and guides a country's code turns on, as on the first page."""
    def chosen(key):
        return [i["url"] for i in region.get(key, []) if i.get("default", True)][:10]
    return ["L:" + url for url in chosen("logo_folders")] + ["G:" + url for url in chosen("guide_sources")]


def setup_link(region, name, groups, numbers):
    """The link with everything in it, or None when one code can't hold it."""
    count = sum(len(channels) for channels in groups.values())
    if not 0 < count <= MAX_CHANNELS:
        return None
    lines = [f"CTV1|{region['code']}|{escape(clean(name))}|{count}", *links(region)]
    for group, channels in groups.items():
        lines.append("#" + escape(group))
        lines += [escape(channel) + (f"|{number}" if numbers and number is not None else "") for channel, number in channels]
    packer = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
    packed = packer.compress("\n".join(lines).encode()) + packer.flush()
    link = "coppertv://setup#CTV1." + base64.urlsafe_b64encode(packed).decode().rstrip("=")
    return link if len(link) <= MAX_LINK else None


def published(region):
    """(name, groups, link, has numbers) for the pack's lineup, or None when it has none that fits."""
    found = []
    for entry in region.get("lineups", []):
        groups = {}
        for group, channels in json.loads(fetch(entry["url"]))["categories"].items():
            if LEFT_OUT.search(group):
                continue
            kept = [(clean(c["name"]), c.get("number")) for c in channels if clean(c["name"])]
            if kept:
                groups.setdefault(clean(group) or "Channels", []).extend(kept)
        for numbers in (True, False):
            link = setup_link(region, entry["name"], groups, numbers)
            if link:
                size = sum(map(len, groups.values()))
                found.append((entry.get("default", True), size, (entry["name"], groups, link, numbers)))
                break
    return max(found, key=lambda f: f[:2])[2] if found else None


class Database:
    def __init__(self):
        def table(name):
            return list(csv.DictReader(io.StringIO(fetch(DATABASE + name + ".csv"))))
        self.channels = [c for c in table("channels") if not c["closed"] and not c["replaced_by"] and c["is_nsfw"] != "TRUE"
                         and "shop" not in c["categories"] and not ONLINE.search(f"{c['name']} {c['network']} {c['owners']}")]
        self.areas = collections.defaultdict(set)
        for feed in table("feeds"):
            self.areas[feed["channel"]].update(feed["broadcast_area"].split(";"))
        sites = collections.defaultdict(set)
        for guide in json.loads(fetch(GUIDES)):
            if guide["channel"]:
                sites[guide["channel"]].add(guide["site"])
        self.listed = {channel: len(found) for channel, found in sites.items()}

    def build(self, region):
        """The same as `published`, from the database."""
        code, here = region["code"], "c/" + region["code"]
        ranked = []
        for channel in self.channels:
            home, areas = channel["country"] == code, self.areas[channel["id"]]
            listed = self.listed.get(channel["id"], 0)
            if not home and here not in areas:
                continue
            # A town's or a region's own channel, unless plenty of guides have it.
            if home and here not in areas and listed < 3 and all(a.startswith(("ct/", "s/")) for a in areas):
                continue
            ranked.append((not listed, not home, -listed, channel["name"].casefold(), channel))
        ranked.sort(key=lambda r: r[:4])
        # The country's own first, but keep room for the international channels people have too.
        own = [r for r in ranked if not r[0] and not r[1]]
        others = [r for r in ranked if not r[0] and r[1]]
        chosen = own[:MOST - min(len(others), MOST // 4)] + others
        chosen = (chosen + [r for r in ranked if r[0] and not r[1]][:max(0, ENOUGH - len(chosen))])[:MOST]
        groups, seen = {name: [] for name in ORDER}, set()
        for *_, channel in sorted(chosen, key=lambda r: r[:4]):
            name = clean(EDITION.sub("", re.sub(rf"\s+{re.escape(region['name'])}$", "", channel["name"])))
            if name and name.casefold() not in seen:
                seen.add(name.casefold())
                groups[kind(channel)].append((name, None))
        groups = {name: channels for name, channels in groups.items() if channels}
        link = setup_link(region, region["name"], groups, False)
        return (region["name"], groups, link, False) if link else None


def kind(channel):
    categories = channel["categories"].split(";")
    for name, members in KINDS.items():
        if any(c in members for c in categories):
            return name
    for name, words in WORDS:
        if re.search(rf"\b({words})\b", channel["name"], re.I):
            return name
    return "General"
