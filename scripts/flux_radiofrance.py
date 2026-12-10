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

Usage : python scripts/flux_radiofrance.py [--dry-run] [--limit N] [--sitemaps]

--sitemaps (10/12/2026) : quand la page n'existe pas sous le nom de la fiche,
ouvre aussi les pages d'émissions de la station dont le nom ressemble au
titre (sitemaps mensuels de radiofrance.fr). Même règle : titre identique.
"""
import argparse
import difflib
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


def emissions_actives(depuis=2023):
    """Noms des pages d'émissions de chaque station, tirés des sitemaps mensuels
    de radiofrance.fr (…/<station>/sitemap-AAAA-MM-N.xml) depuis `depuis`."""
    out = {}
    for st in set(STATIONS.values()):
        noms = set()
        try:
            index = re.findall(r"<loc>([^<]+sitemap-(\d{4})-\d{2}-\d+\.xml)</loc>",
                               lire(f"https://www.radiofrance.fr/{st}/sitemap.xml"))
        except Exception:
            continue
        for url, an in index:
            if int(an) < depuis:
                continue
            try:
                noms.update(re.findall(rf"/{st}/podcasts/([a-z0-9-]+)/", lire(url)))
            except Exception:
                pass
            time.sleep(0.5)
        out[st] = sorted(noms)
        print(f"  sitemaps {st} : {len(noms)} émissions", flush=True)
    return out


def candidats(titre, noms, deja, n=3):
    """Au plus n pages dont le nom ressemble au titre (choix des pages à ouvrir)."""
    t = norm(titre)
    if not t:
        return []
    notes = []
    for nom in noms:
        if nom == deja:
            continue
        c = nom.replace("-", "")
        r = difflib.SequenceMatcher(None, t, c).ratio()
        if t in c or c in t:
            r = max(r, 0.8)
        if r >= 0.6:
            notes.append((r, nom))
    return [nom for _, nom in sorted(notes, reverse=True)[:n]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--sitemaps", action="store_true",
                    help="chercher aussi parmi les émissions listées dans les sitemaps de radiofrance.fr")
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
    emissions = emissions_actives() if a.sitemaps else {}
    for i, (s, titre, st) in enumerate(cibles, 1):
        # 1) page sous le nom de la fiche ; 2) (--sitemaps) pages d'émissions de
        # la station dont le nom ressemble au titre. Dans les deux cas, seul un
        # flux au titre IDENTIQUE est retenu : la ressemblance ne sert qu'à
        # choisir quelles pages ouvrir, jamais à décider.
        vu, retenu = None, None
        for nom in [s] + candidats(titre, emissions.get(st, ()), s):
            try:
                m = RE_FLUX.search(lire(f"https://www.radiofrance.fr/{st}/podcasts/{nom}"))
                if not m:
                    continue
                x = lire(m.group(0))
            except Exception:
                continue                       # 404 surtout : page sous un autre nom
            finally:
                time.sleep(1)
            t = RE_TITRE.search(x)
            if t and norm(t.group(1)) == norm(titre) and audio(x):
                retenu = m.group(0)
                break
            vu = vu or (nom, t.group(1).strip() if t else "?")
        if retenu:
            trouves[s] = retenu
        elif vu:
            differents.append((s, "%s -> %s" % vu))
        else:
            absents += 1
        if i % 50 == 0:
            print(f"    {i}/{len(cibles)}", flush=True)
    print(f"  Radio France : {len(trouves)} flux retenus, {absents} pages introuvables, "
          f"{len(differents)} titres différents ou flux réduits à l annonce de l appli (écartés)")
    for s, t in differents[:60]:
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
