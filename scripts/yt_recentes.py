#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dernieres videos des chaines YouTube ACTIVES, relues CHAQUE NUIT (05/12/2026,
app mobile etape 4a « Suivre », go de l'utilisateur).

Pourquoi : les « Nouveautes » de l'app melent podcasts et videos. Les podcasts
sont lus en direct dans l'API publique d'Apple ; YouTube n'a pas d'equivalent
lisible depuis le navigateur (pas de CORS). Les videos des fiches
(data/content, champ `videos`) ne sont relues que par roulement
(enrich_episodes.py : 7 a 90 jours) : trop vieux pour un fil de nouveautes.

Ce que fait le script : pour chaque chaine active (une publication depuis
JOURS_ACTIF jours), lire son flux public videos.xml (sans cle, sans quota) et
garder ses GARDER dernieres videos dans UN SEUL petit fichier :
    data/yt-recentes.json   {slug: [[videoId, AAAA-MM-JJ, titre], ...]}
Un fichier unique et compact, plutot que reecrire des centaines de fiches
chaque nuit : le depot (GitHub Pages) grossit le moins possible.
Flux muet ou en erreur : l'entree de la veille est gardee (rien d'efface).
Les fiches HTML et le sitemap ne sont pas touches.

Usage :
  python scripts/yt_recentes.py              # toutes les chaines actives
  python scripts/yt_recentes.py --max 30 --dry-run
"""
import argparse
import glob
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from enrich_episodes import _lire, _texte  # noqa: E402

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data" / "content"
SORTIE = ROOT / "data" / "yt-recentes.json"
JOURS_ACTIF = 45      # chaines sans video depuis plus longtemps : ignorees
JOURS_GARDES = 21     # au-dela, une video ne sert plus au fil (14 jours) : retiree
GARDER = 3            # videos par chaine
TITRE_MAX = 100


def chaines_actives(aujourdhui):
    limite = (aujourdhui - timedelta(days=JOURS_ACTIF)).isoformat()
    r = []
    for f in sorted(glob.glob(str(DATA / "*.json"))):
        try:
            d = json.loads(open(f, encoding="utf-8-sig").read())
        except Exception:
            continue
        cid = ((d.get("platforms") or {}).get("youtube") or {}).get("channelId")
        slug = d.get("slug")
        if not cid or not slug or not re.match(r"^UC[\w-]{22}$", cid):
            continue
        derniere = max([d.get("derniere_activite") or ""] +
                       [v.get("date") or "" for v in (d.get("videos") or [])])
        if derniere >= limite:
            r.append((slug, cid))
    return r


def videos(cid):
    x = _lire("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid, ko=40, timeout=20)
    r = []
    for e in re.findall(r"<entry>(.*?)</entry>", x, re.S):
        v = re.search(r"<yt:videoId>([\w-]{11})</yt:videoId>", e)
        t = re.search(r"<media:title>(.*?)</media:title>", e, re.S)
        p = re.search(r"<published>(.*?)</published>", e)
        if not (v and t and p):
            continue
        try:
            jour = datetime.fromisoformat(p.group(1).strip().replace("Z", "+00:00")).date().isoformat()
        except Exception:
            continue
        r.append([v.group(1), jour, _texte(t.group(1))[:TITRE_MAX]])
    r.sort(key=lambda x: x[1], reverse=True)
    return r[:GARDER]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0, help="essai : nombre de chaines")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    aujourdhui = date.today()
    cibles = chaines_actives(aujourdhui)
    if a.max:
        cibles = cibles[:a.max]
    avant = {}
    if SORTIE.exists():
        try:
            avant = json.loads(SORTIE.read_text(encoding="utf-8"))
        except Exception:
            avant = {}
    depart, lues, muettes = time.time(), 0, 0
    # Une chaine non relue (essai --max, chaine devenue inactive) garde son
    # entree ; la limite de JOURS_GARDES la fait sortir d'elle-meme.
    nouveau = dict(avant)
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(videos, cid): slug for slug, cid in cibles}
        for fu in as_completed(futs):
            slug = futs[fu]
            try:
                v = fu.result()
            except Exception:
                v = None
            if v:
                nouveau[slug] = v; lues += 1
            else:
                muettes += 1
    # Seulement les videos utiles au fil ; une chaine sans rien de recent sort.
    limite = (aujourdhui - timedelta(days=JOURS_GARDES)).isoformat()
    final = {}
    for slug in sorted(nouveau):
        l = [x for x in nouveau[slug] if x[1] >= limite]
        if l:
            final[slug] = l
    # Une chaine par ligne : le diff de chaque nuit ne touche que les lignes
    # des chaines qui ont publie (taille du depot surveillee).
    texte = "{\n" + ",\n".join(json.dumps(k, ensure_ascii=False) + ":" +
                               json.dumps(final[k], ensure_ascii=False, separators=(",", ":"))
                               for k in sorted(final)) + "\n}\n"
    change = final != avant
    print("  yt-recentes : %d chaine(s) active(s), %d lue(s), %d muette(s), %d gardee(s) dans le fichier, "
          "%.0f Ko, %.0f s%s" % (len(cibles), lues, muettes, len(final), len(texte.encode("utf-8")) / 1024,
                                  time.time() - depart, "" if change else " (inchange)"))
    if a.dry_run:
        print("  (simulation : rien ecrit)")
        return
    if change:
        SORTIE.write_text(texte, encoding="utf-8")


if __name__ == "__main__":
    main()
