#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Passe unique (10/12/2026) : applique charte.consentement() a toutes les
pages deja ecrites, SANS rien regenerer d'autre (pas de derive « A decouvrir
aussi », sitemap intact). Les generateurs l'appliquent ensuite d'eux-memes via
charte.appliquer(). Idempotent.

Usage : python scripts/patch_consentement.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from charte import consentement  # noqa: E402

EXCLUS = {".git", "node_modules", "scripts", "manifests"}
n = 0
for p in ROOT.rglob("*.html"):
    if EXCLUS & set(p.relative_to(ROOT).parts):
        continue
    brut = p.read_bytes()
    try:
        html = brut.decode("utf-8")
    except UnicodeDecodeError:
        continue
    neuf = consentement(html)
    if neuf != html:
        p.write_bytes(neuf.encode("utf-8"))
        n += 1
print("pages mises a jour :", n)
