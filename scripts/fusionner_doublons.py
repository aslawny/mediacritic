#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fusionne des fiches en double (même émission, deux flux) : la fiche retirée
devient un renvoi vers la fiche gardée (noindex, canonical, refresh), son JSON
est supprimé, son slug va dans data/blocklist.json (sinon le bot la recrée) et
son URL sort du sitemap. Aucune URL cassée. Idempotent.
Décisions de l'utilisateur du 13/12/2026 (règle « Doublons » du skill
mediacritic-site : on retire la fiche non analysée / moins renseignée).
Usage : python scripts/fusionner_doublons.py
"""
import html
import json
import re
from pathlib import Path

import charte

ROOT = Path(__file__).parent.parent
FUSIONS = {
    # retirée                          : gardée
    "thinkerview-videos": "thinkerview",            # flux vidéo, 206 avis contre 3 185
    "echanges-avec-luccina": "luccina",              # mêmes épisodes, même description
    "em-selfcare": "les-conversations-selfcare-le-podcast-pour-etre-actrice-de-sa-sante-feminine",  # ancien flux, arrêté en 2021
}


def renvoi(slug, titre):
    t = html.escape(titre)
    u = "/fiches/%s.html" % slug
    return ("<!DOCTYPE html>\n<html lang=\"fr\">\n<head>\n  <meta charset=\"UTF-8\" />\n"
            "<meta http-equiv=\"Content-Security-Policy\" content=\"%s\" />\n"
            "  <!-- mc-renvoi-doublon -->\n  <title>%s : avis et épisodes | MediaCritic</title>\n"
            "  <meta name=\"robots\" content=\"noindex, follow\" />\n"
            "  <link rel=\"canonical\" href=\"https://www.mediacritic.fr%s\" />\n"
            "  <meta http-equiv=\"refresh\" content=\"0; url=%s\" />\n"
            "  <script>location.replace('%s');</script>\n</head>\n<body>\n"
            "  <p>Cette fiche a rejoint celle de %s : <a href=\"%s\">voir %s</a>.</p>\n</body>\n</html>\n"
            % (charte.CSP, t, u, u, u, t, u, t))


def main():
    bl_path = ROOT / "data" / "blocklist.json"
    bl = json.loads(bl_path.read_text(encoding="utf-8"))
    sm_path = ROOT / "sitemap.xml"
    sm = sm_path.read_text(encoding="utf-8")
    for vieux, garde in FUSIONS.items():
        g = json.loads((ROOT / "data" / "content" / ("%s.json" % garde)).read_text(encoding="utf-8"))
        (ROOT / "fiches" / ("%s.html" % vieux)).write_text(renvoi(garde, g.get("title") or garde), encoding="utf-8", newline="\n")
        (ROOT / "data" / "content" / ("%s.json" % vieux)).unlink(missing_ok=True)
        if vieux not in bl:
            bl.append(vieux)
        sm = re.sub(r"[ \t]*<url><loc>https://www\.mediacritic\.fr/fiches/%s\.html</loc>.*?</url>\r?\n" % re.escape(vieux), "", sm)
        print("%s -> %s" % (vieux, garde))
    bl_path.write_text(json.dumps(sorted(bl), ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    sm_path.write_text(sm, encoding="utf-8", newline="")


if __name__ == "__main__":
    main()
