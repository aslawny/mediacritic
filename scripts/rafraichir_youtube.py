#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Abonnes, vues et nombre de videos de TOUTES les chaines YouTube, francaises
(data/content) et etrangeres (data/content_intl), par rotation.

Pourquoi (01/01/2027) : collect_data.refresh_all_youtube ne relit que la liste
fixe YOUTUBE_CHANNELS ; ~1 350 chaines gardaient le nombre d'abonnes de leur
jour d'import. L'API lit 50 chaines pour 1 unite de quota (10 000 par jour) :
300 chaines par nuit = 6 unites, tout le catalogue en une dizaine de nuits.

Garde-fous :
  - une chaine absente de la reponse, ou des abonnes masques, N'EFFACE RIEN ;
  - une fiche n'est reecrite que si un chiffre affiche a change ;
  - jamais plus de MAX_ECHECS lots en erreur : on arrete et on garde tout.

Usage : YOUTUBE_API_KEY=... python scripts/rafraichir_youtube.py [--max 300] [--dry-run]
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent
DOSSIERS = (ROOT / "data" / "content", ROOT / "data" / "content_intl")
ETAT = ROOT / "data" / "_yt_stats_state.json"
API = "https://www.googleapis.com/youtube/v3/channels?"
MAX_ECHECS = 3


def lire_lot(ids, cle):
    q = urllib.parse.urlencode({"part": "statistics", "id": ",".join(ids), "maxResults": 50, "key": cle})
    with urllib.request.urlopen(API + q, timeout=20) as r:
        return {c["id"]: c.get("statistics") or {} for c in json.load(r).get("items", [])}


def appliquer(d, st):
    """Met a jour les chiffres sur place. True si un chiffre a change."""
    yt, change = d["platforms"]["youtube"], False
    for champ, source in (("subscribers", "subscriberCount"), ("totalViews", "viewCount"), ("videoCount", "videoCount")):
        if champ == "subscribers" and st.get("hiddenSubscriberCount"):
            continue
        try:
            v = int(st.get(source) or 0)
        except ValueError:
            continue
        if v > 0 and v != yt.get(champ):
            # Les vues seules ne valent pas une reecriture (elles bougent chaque heure).
            change = change or champ != "totalViews"
            yt[champ] = v
    return change


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=300)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cle = os.environ.get("YOUTUBE_API_KEY", "").strip()
    etat = json.loads(ETAT.read_text(encoding="utf-8")) if ETAT.exists() else {}

    chaines = {}
    for dos in DOSSIERS:
        for p in sorted(dos.glob("*.json")):
            brut = p.read_text(encoding="utf-8-sig")
            if '"channelId"' not in brut:
                continue
            d = json.loads(brut)
            cid = ((d.get("platforms") or {}).get("youtube") or {}).get("channelId")
            if cid and str(cid).startswith("UC") and not d.get("retiree"):
                chaines.setdefault(cid, []).append((p, d, brut))
    # Les jamais relues d'abord, puis les plus anciennes.
    dues = sorted(chaines, key=lambda c: (etat.get(c, ""), c))[:a.max]
    print(f"Chaines YouTube : {len(chaines)} connues, {len(dues)} a relire cette nuit")
    if a.dry_run or not cle:
        print("  aucune lecture" + ("" if cle else " (pas de cle API)"))
        return 0

    auj, ecrites, echecs, absentes = date.today().isoformat(), 0, 0, 0
    for i in range(0, len(dues), 50):
        lot = dues[i:i + 50]
        try:
            stats = lire_lot(lot, cle)
        except Exception as e:                    # jamais l'adresse : elle porte la cle
            echecs += 1
            print(f"  ! lot illisible ({type(e).__name__} {getattr(e, 'code', '')})")
            if echecs >= MAX_ECHECS:
                break
            continue
        for cid in lot:
            etat[cid] = auj
            if cid not in stats:
                absentes += 1
                continue
            for p, d, brut in chaines[cid]:
                if appliquer(d, stats[cid]):
                    d["updatedAt"] = auj
                    p.write_text(json.dumps(d, ensure_ascii=False, indent=2 if '\n  "' in brut else None),
                                 encoding="utf-8")
                    ecrites += 1
    etat = {c: v for c, v in etat.items() if c in chaines}
    ETAT.write_text(json.dumps(etat, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(f"  {ecrites} fiche(s) mises a jour, {absentes} chaine(s) absente(s) de YouTube (rien efface)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
