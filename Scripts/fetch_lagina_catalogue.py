"""Cache research photographs and their file-level attribution.

Reference PDFs/photos stay outside the repository. Commons' standard 1280px
thumbnails reduce load on its image servers. The portable manifest is
kept with the editable artwork. No gallery login or private-site access is used.
"""
import hashlib
import json
import re
import time
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT.parent / "Research/LaginaCatalogue"
MANIFEST = ROOT / "ArtSource/LaginaResearch/catalogue-manifest.json"


def fetch(url):
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={"User-Agent": "LaginaAlive/1.0 (architectural research)"}), timeout=90) as response:
                return response.read()
        except HTTPError as error:
            if error.code not in (429, 503) or attempt == 3:
                raise
            time.sleep(min(45, 10 * (attempt+1)))


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    catalogue_file = ROOT.parent / "Lagina_Hekate_Visual_Research_Catalogue.md"
    if catalogue_file.exists():
        entries = []
        for match in re.finditer(r"\*\*(IMG-\d+) · (.*?)\*\*\s*\n(.*?)(?=\n\*\*IMG-|\n##|\Z)", catalogue_file.read_text(), re.S):
            id, title, details = match.groups()
            source = re.search(r"Source:.*?<([^>]+)>", details).group(1)
            credit = re.search(r"Creator: (.*)", details).group(1)
            entries.append(dict(id=id, title=title, source=source, catalogue_credit=credit))
    else:
        # A fresh checkout can recreate the cache from the checked-in index.
        entries = json.loads(MANIFEST.read_text())["entries"]
    assert entries, "No catalogue references found"
    selected = [e for e in entries if 35 <= int(e["id"][4:]) <= 66 or int(e["id"][4:]) in (9, 27, 67, 74, 81)]
    for offset in range(0, len(selected), 8):
        batch = selected[offset:offset+8]
        titles = [unquote(e["source"].split("/wiki/", 1)[1]).replace("_", " ") for e in batch]
        url = "https://commons.wikimedia.org/w/api.php?" + urlencode(dict(
            action="query", format="json", prop="imageinfo", iiprop="url|extmetadata|size", iiurlwidth=1280, titles="|".join(titles)))
        pages = json.loads(fetch(url))["query"]["pages"].values()
        by_title = {p["title"]: p["imageinfo"][0] for p in pages if "imageinfo" in p}
        for entry, title in zip(batch, titles):
            info = by_title[title]
            entry.update(original_url=info["url"].split("?", 1)[0], width=info["width"], height=info["height"],
                         download_url=info.get("thumburl", info["url"]),
                         verified_metadata=info["extmetadata"], verified_on=date.today().isoformat())
    def download(entry):
        dest = CACHE / (entry["id"] + ".jpg")
        if not dest.exists():
            dest.write_bytes(fetch(entry["download_url"]))
        entry["cache_file"] = str(dest.relative_to(ROOT.parent))
        entry["sha256"] = hashlib.sha256(dest.read_bytes()).hexdigest()
        return entry["id"]
    def save():
        MANIFEST.write_text(json.dumps(dict(catalogue="Lagina_Hekate_Visual_Research_Catalogue.md", entries=entries), ensure_ascii=False, indent=2) + "\n")
    save()
    for entry in selected:
        try:
            print("Cached", download(entry), flush=True)
        except Exception as error:
            entry["download_error"] = str(error)
            print("Reference unavailable", entry["id"], type(error).__name__, flush=True)
        save()
        time.sleep(1)
    print(f"Manifest: {len(entries)} entries; {sum('cache_file' in e for e in entries)} photographs cached.", flush=True)


if __name__ == "__main__":
    main()
