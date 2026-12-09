#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Émissions dont le ▶ ne lirait rien (08/12/2026, demande de l'utilisateur).

generate_fiches.lisible() tient une fiche pour lisible dès qu'elle a un
trackId Apple : l'épisode est cherché au clic dans l'API publique d'Apple
(assets/liste.js). Or pour beaucoup d'émissions (Radio France surtout :
Affaires sensibles, 864 fiches dans ce cas au 08/12), Apple ne renvoie AUCUN
épisode : le ▶ affichait « Rien à écouter ici » puis disparaissait.

Ce script pose la même question qu'au clic, une fois, et retient la réponse
dans data/_apple_sans_episodes.json {slug: date de vérification}. Seules les
fiches qui n'ont RIEN d'autre (ni épisode récent, ni vidéo) sont vérifiées.
generate_fiches.ecrire_non_lisibles() y ajoute ces émissions : plus de ▶.

Prudence voulue : une erreur réseau n'inscrit rien (le ▶ reste) ; une entrée
de plus de RECHECK jours est revérifiée ; une fiche qui gagne des épisodes
récents redevient lisible d'elle-même (lisible() les regarde d'abord).
Le fichier commence par « _ » : Jekyll ne le publie pas.

Usage : python scripts/verifier_ecoute.py [--limit N] [--dry-run]
"""
import argparse
import json
import re
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent.parent
SORTIE = ROOT / "data" / "_apple_sans_episodes.json"
RECHECK = 60
UA = {"User-Agent": "Mozilla/5.0 (compatible; MediaCriticBot/1.0)"}
_A = re.compile(r"^https://")
_V = re.compile(r"^[\w-]{11}$")


def autre_source(d):
    for e in d.get("episodes_recents") or []:
        if isinstance(e, dict) and (_A.match(e.get("audio") or "") or _V.match(e.get("video") or "")):
            return True
    return any(isinstance(v, dict) and _V.match(v.get("video") or "") for v in d.get("videos") or [])


def apple_lit(tid):
    """True / False selon Apple ; None si la question n'a pas abouti."""
    url = f"https://itunes.apple.com/lookup?id={int(tid)}&country=fr&entity=podcastEpisode&limit=10"
    for essai in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                j = json.load(r)
            return any(x.get("wrapperType") == "podcastEpisode" and str(x.get("episodeUrl") or "").startswith("https://")
                       for x in j.get("results") or [])
        except Exception:
            time.sleep(15 * (essai + 1))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="nombre maximal de vérifications (0 = toutes)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    try:
        connu = json.loads(SORTIE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        connu = {}
    limite = (date.today() - timedelta(days=RECHECK)).isoformat()
    a_voir, gardes = [], {}
    for dossier in (ROOT / "data" / "content", ROOT / "data" / "content_intl"):
        for p in sorted(dossier.glob("*.json")):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(d, dict):
                continue
            tid = ((d.get("platforms") or {}).get("apple") or {}).get("trackId")
            if not d.get("slug") or not tid or autre_source(d):
                continue
            s = d["slug"]
            if s in connu and connu[s] > limite:
                gardes[s] = connu[s]
            else:
                a_voir.append((s, tid))
    if a.limit:
        for s, _ in a_voir[a.limit:]:
            if s in connu:
                gardes[s] = connu[s]          # pas revérifiée ce soir : constat gardé
        a_voir = a_voir[:a.limit]
    print(f"  écoute Apple : {len(gardes)} déjà vérifiées, {len(a_voir)} à vérifier")
    aujourdhui, sans, avec, echecs = date.today().isoformat(), 0, 0, 0
    for i, (s, tid) in enumerate(a_voir, 1):
        r = apple_lit(tid)
        if r is None:
            echecs += 1
            if s in connu:
                gardes[s] = connu[s]          # rien appris : on garde l'ancien constat
        elif r:
            avec += 1
        else:
            sans += 1
            gardes[s] = aujourdhui
        if i % 100 == 0:
            print(f"    {i}/{len(a_voir)}", flush=True)
            if not a.dry_run:
                ecrire(gardes, connu, a_voir[i:])   # une coupure ne perd pas tout
        time.sleep(3)                          # l'API d'Apple limite à ~20 requêtes/min
    print(f"  écoute Apple : {sans} sans épisode, {avec} lisibles, {echecs} sans réponse ; "
          f"{len(gardes)} émission(s) sans ▶")
    if not a.dry_run:
        ecrire(gardes, connu, [])
    return 0


def ecrire(gardes, connu, reste):
    """Écrit le constat ; les émissions pas encore revues gardent l'ancien."""
    tout = dict(gardes)
    for s, _ in reste:
        if s in connu:
            tout[s] = connu[s]
    SORTIE.write_text(json.dumps(dict(sorted(tout.items())), ensure_ascii=False, indent=0) + "\n",
                      encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.exit(main())
