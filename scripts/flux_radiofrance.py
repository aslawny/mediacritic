#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Flux RSS des émissions Radio France (09/12/2026, demande de l'utilisateur).

Apple n'expose ni le flux ni les épisodes des émissions de Radio France
(361 fiches au 09/12 : France Inter, France Culture, France Musique,
franceinfo, FIP, Mouv'). enrich_episodes.py ne trouvait donc rien à lire et
le ▶ a dû être retiré. Radio France publie pourtant un flux par émission,
indiqué sur sa page : https://www.radiofrance.fr/<station>/podcasts/<nom>.

Ce script cherche cette page sous le nom de la fiche, en tire l'adresse du
flux (radiofrance-podcast.net/podcast09/…xml) et ne la retient QUE si le
titre du flux est identique à celui de la fiche (aucun lien supposé). Il
l'inscrit dans data/_feed_urls.json, la source qu'utilise déjà
enrich_episodes.py, et efface l'éventuelle marque d'échec de
data/_eps_state.json : le robot de la nuit lit alors le flux, remplit les
épisodes, et le ▶ revient de lui-même (generate_fiches.ecoutable()).

Page introuvable ou titre différent : rien n'est écrit, l'émission reste
sans ▶. Ne touche jamais une fiche qui a déjà une adresse de flux.

Usage : python scripts/flux_radiofrance.py [--dry-run] [--limit N]
"""
import argparse
import json
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.parent
FEEDS = ROOT / "data" / "_feed_urls.json"
ETAT = ROOT / "data" / "_eps_state.json"
UA = {"User-Agent": "Mozilla/5.0 (compatible; MediaCriticBot/1.0)"}
STATIONS = {"France Inter": "franceinter", "France Culture": "franceculture", "France Musique": "francemusique",
            "franceinfo": "franceinfo", "FIP": "fip", "Mouv'": "mouv"}
RE_FLUX = re.compile(r"https://radiofrance-podcast\.net/podcast09/[A-Za-z0-9_\-]+\.xml")
RE_TITRE = re.compile(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", re.S)
RE_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def norm(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", t.replace("&amp;", "&"))


def lire(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
        return r.read().decode("utf-8", "replace")


def audio(x):
    """Au moins 2 vrais épisodes audio. Les émissions passées en exclusivité
    sur l'appli Radio France gardent un flux réduit à un seul épisode
    d'annonce (« Retrouvez tous les épisodes sur l'appli… », fichier
    app_rf_promo) : le lire ne servirait qu'une publicité, on l'écarte."""
    urls = re.findall(r"<enclosure\b[^>]*\burl=[\"'](https://[^\"']+)[\"'][^>]*\btype=[\"']audio", x)
    return len([u for u in urls if "app_rf_promo" not in u]) >= 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    feeds = json.loads(FEEDS.read_text(encoding="utf-8"))
    etat = json.loads(ETAT.read_text(encoding="utf-8")) if ETAT.exists() else {}
    cibles = []
    for p in sorted((ROOT / "data" / "content").glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        s, st = d.get("slug"), STATIONS.get(d.get("author"))
        if not st or not s or not RE_SLUG.match(s) or feeds.get(s):
            continue
        if any(isinstance(e, dict) and str(e.get("audio") or "").startswith("https://") for e in d.get("episodes_recents") or []):
            continue
        cibles.append((s, d.get("title") or "", st))
    if a.limit:
        cibles = cibles[:a.limit]
    print(f"  Radio France : {len(cibles)} émission(s) sans flux à chercher")
    trouves, absents, differents = {}, 0, []
    for i, (s, titre, st) in enumerate(cibles, 1):
        try:
            m = RE_FLUX.search(lire(f"https://www.radiofrance.fr/{st}/podcasts/{s}"))
            if not m:
                absents += 1
                continue
            x = lire(m.group(0))
            t = RE_TITRE.search(x)
            if t and norm(t.group(1)) == norm(titre) and audio(x):
                trouves[s] = m.group(0)
            else:
                differents.append((s, t.group(1).strip() if t else "?"))
        except Exception:
            absents += 1                       # 404 surtout : page sous un autre nom
        if i % 50 == 0:
            print(f"    {i}/{len(cibles)}", flush=True)
        time.sleep(1)
    print(f"  Radio France : {len(trouves)} flux retenus, {absents} pages introuvables, "
          f"{len(differents)} titres différents ou flux réduits à l annonce de l appli (écartés)")
    for s, t in differents[:15]:
        print(f"    écarté : {s} -> « {t} »")
    if a.dry_run or not trouves:
        return 0
    feeds.update(trouves)
    for s in trouves:
        etat.pop(s, None)                      # relu dès la prochaine nuit
    FEEDS.write_text(json.dumps(feeds, ensure_ascii=False), encoding="utf-8")
    ETAT.write_text(json.dumps(etat, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
