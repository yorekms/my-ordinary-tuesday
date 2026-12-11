#!/usr/bin/env python3
"""
Standalone Archive Integrity, JS Syntax, Carrd CRLF & Commercial License Firewall Validator.
Automatically invoked by scripts/publish_release.py (and ready for GitHub Actions CI).
"""
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXCLUDE_SLUGS = {
    "room-not-safe-to-finish",
    "fall-beneath-the-scalp",
    "migrating-heart-valves-air-sprays",
    "lesion-that-needed-a-name",
    "thread-across-the-road-kite-string",
}


def main():
    for js_rel in ("assets/app.js", "assets/diagrams.js", "carrd/embed.js"):
        subprocess.run(["node", "--check", str(ROOT / js_rel)], check=True)

    diag_out = subprocess.check_output(
        ["node", "-e", f"global.window={{}}; require({json.dumps(str(ROOT / 'assets/diagrams.js'))}); console.log(JSON.stringify(window.OT_DIAGRAMS||{{}}));"],
        text=True,
    )
    diags = json.loads(diag_out)
    assert len(diags) >= 42, f"Expected >=42 bespoke diagrams, got {len(diags)}"
    for k, v in diags.items():
        ET.fromstring(v["svg"])

    cat = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))
    stories = json.loads((ROOT / "data/stories.json").read_text(encoding="utf-8"))
    exhibits = json.loads((ROOT / "data/exhibits.json").read_text(encoding="utf-8"))
    epi = json.loads((ROOT / "data/epidemiology.json").read_text(encoding="utf-8"))
    sidx = json.loads((ROOT / "data/search_index.json").read_text(encoding="utf-8"))

    slugs = [c["slug"] for c in cat["cases"]]
    assert len(slugs) == len(set(slugs)), "Duplicate slugs in catalog.json"
    assert set(slugs) == set(stories.keys()), "catalog.json vs stories.json slug mismatch"
    assert set(slugs).issubset(set(exhibits["stories"].keys())), "Missing slugs in exhibits.json"
    assert set(slugs) == set(epi["storyMap"].keys()), "Missing slugs in epidemiology.json"
    ch_epi = json.loads((ROOT / "data/chapter_epidemiology.json").read_text(encoding="utf-8"))
    assert set(slugs) == set(ch_epi.keys()), "Missing slugs in chapter_epidemiology.json"
    seen_labels, seen_headlines, seen_summaries, seen_pmids = set(), set(), set(), set()
    for sl in slugs:
        row = epi["storyMap"][sl]
        hl = (row.get("hazardLabel") or "").strip().upper()
        hs = (row.get("headlineStat") or "").strip().lower()
        su = (row.get("summary") or "").strip().lower()
        assert hl and hs and su and row.get("sourceCitation") and row.get("sourceUrl", "").startswith("https://"), f"Incomplete chapter epi box on {sl}"
        assert hl not in seen_labels, f"Duplicate hazardLabel on {sl}: {hl}"
        assert hs not in seen_headlines, f"Duplicate headlineStat on {sl}: {hs}"
        assert su not in seen_summaries, f"Duplicate summary on {sl}"
        seen_labels.add(hl)
        seen_headlines.add(hs)
        seen_summaries.add(su)
        pmid = (row.get("pmid") or "").strip()
        if pmid:
            assert pmid not in seen_pmids, f"Duplicate PMID across chapters on {sl}: {pmid}"
            seen_pmids.add(pmid)
    assert set(slugs) == set(sidx["previews"].keys()), "Missing preview slugs in search_index.json"
    assert set(slugs) == set(sidx["search"].keys()), "Missing search slugs in search_index.json"

    for fn in ("carrd/carrd_embed.html", "carrd/carrd_dynamic_embed.html"):
        txt = (ROOT / fn).read_text(encoding="utf-8")
        crlf = len(txt.replace("\n", "\r\n"))
        assert crlf < 16384, f"{fn} exceeds 16,384 CRLF limit: {crlf}"

    for ga_fn in (
        "index.html",
        "story.html",
        "cards.html",
        "poster.html",
        "carrd/embed.js",
        "carrd/carrd_embed.html",
        "carrd/carrd_dynamic_embed.html",
    ):
        ga_txt = (ROOT / ga_fn).read_text(encoding="utf-8")
        assert "G-EJ2SRH8M0G" in ga_txt and "GTM-PSHWV3TC" in ga_txt, f"{ga_fn} missing G-EJ2SRH8M0G / GTM-PSHWV3TC"

    img_count = 0
    for sl, ex in exhibits["stories"].items():
        figs = ex.get("clinicalFigures") or []
        if sl in EXCLUDE_SLUGS:
            assert all(fg.get("tier") != "primary" for fg in figs), f"Excluded slug has primary figure: {sl}"
        for fg in figs:
            img_count += 1
            fp = ROOT / fg["src"]
            assert fp.exists(), f"Missing image file: {fp}"
            lic = (fg.get("license", "") + " " + fg.get("licenseUrl", "")).lower()
            assert not re.search(r"by-sa|sharealike|by-nc|noncommercial|-nd|noderiv|gfdl", lic), f"Forbidden license on {sl}: {lic}"

    assert "PMC5134135" in json.dumps(stories["family-behind-the-enzyme-g6pd"]), "Case 198 missing PMC5134135"
    print(f"  [validate_archive] PASSED: {len(slugs)} chapters, {img_count} commercial-cleared exhibits, {len(diags)} valid XML SVGs, {len(epi['domains'])} epi domains.")


if __name__ == "__main__":
    main()
