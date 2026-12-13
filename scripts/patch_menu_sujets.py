#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Passe unique (13/12/2026) : ajoute « Ils en parlent » (/sujets/index.html)
au menu et au pied de page de toutes les pages déjà générées, sans les
régénérer (pas de dérive de contenu, sitemap inchangé). Les générateurs le
produisent ensuite d'eux-mêmes (charte.RUBRIQUES et charte.pied()).
Idempotent. Usage : python scripts/patch_menu_sujets.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
MENU = re.compile(r'(<a href="/podcasts-independants\.html"(?: aria-current="page")?>Indépendants</a>)')
PIED = '<li><a href="/chaines-youtube.html">Chaînes YouTube</a></li>'
DEJA = re.compile(r'href="/sujets/index\.html"[^>]*>Ils en parlent</a>')
LIEN_PIED = '<li><a href="/sujets/index.html">Ils en parlent</a></li>'


def main():
    faits = 0
    for f in ROOT.rglob("*.html"):
        if ".git" in f.parts:
            continue
        t = f.read_text(encoding="utf-8")
        if "<!-- mc-header -->" not in t or DEJA.search(t.split("<!-- /mc-header -->")[0]):
            continue
        sujet = f.parent.name == "sujets" and f.parent.parent == ROOT
        lien = '<a href="/sujets/index.html"%s>Ils en parlent</a>' % (' aria-current="page"' if sujet else "")
        u, n = MENU.subn(lambda m: m.group(1) + lien, t, count=1)
        if not n:
            continue
        if sujet:   # ces pages se disaient « Annuaire »
            u = u.replace('<a href="/catalogue.html" aria-current="page">Annuaire</a>', '<a href="/catalogue.html">Annuaire</a>', 1)
        if LIEN_PIED not in u:
            u = u.replace(PIED, PIED + LIEN_PIED, 1)
        f.write_text(u, encoding="utf-8", newline="")
        faits += 1
    print(f"{faits} page(s) : « Ils en parlent » ajouté au menu et au pied de page")


if __name__ == "__main__":
    main()
