# -*- coding: utf-8 -*-
"""Fusion fiche + critique (refonte, lot 3 — pilote du 30/11/2026).

Une seule page par emission : la fiche /fiches/x.html porte « Notre critique ».
L'ancienne page /episodes/x.html devient un RENVOI (meta refresh + canonical,
noindex, hors sitemap) vers /fiches/x.html#critique : GitHub Pages ne permet
pas de 301, et les liens existants (badges, descriptions YouTube, Ausha...)
doivent continuer de marcher.

Source unique de la liste : data/fusion.json (« pilote »). Le contenu de la
critique, extrait UNE fois de l'ancienne page avant son remplacement, vit dans
data/critiques/<slug>.json (scripts/fusionner.py).

Tous les scripts qui fabriquent un lien vers une critique passent par
lien_critique(page) ; tous ceux qui parcourent episodes/*.html sautent les
renvois avec est_renvoi(texte)."""
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent
BASE = "https://www.mediacritic.fr"
MARQUE_RENVOI = "<!-- mc-renvoi-fusion -->"


def _charger():
    try:
        return json.loads((ROOT / "data" / "fusion.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


FUSION = set(_charger().get("pilote") or [])


def slug_de(page):
    """« trashtalk.html » ou « /episodes/trashtalk.html » -> « trashtalk »."""
    return str(page or "").rsplit("/", 1)[-1].removesuffix(".html")


def fusionne(page_ou_slug):
    return slug_de(page_ou_slug) in FUSION


def lien_critique(page, absolu=False, relatif=""):
    """Lien vers une critique : la fiche (#critique) si elle est fusionnee,
    sinon l'ancienne page episode. `relatif` = prefixe des liens relatifs
    (« ../ », « » ...) ; `absolu` = URL complete."""
    s = slug_de(page)
    chemin = f"fiches/{s}.html#critique" if s in FUSION else f"episodes/{s}.html"
    return f"{BASE}/{chemin}" if absolu else f"{relatif}{chemin}"


def est_renvoi(texte):
    return 'http-equiv="refresh"' in texte


def critique(slug):
    p = ROOT / "data" / "critiques" / f"{slug}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def page_renvoi(slug, titre, csp_meta):
    cible = f"/fiches/{slug}.html#critique"
    import html as _h
    t = _h.escape(titre)
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
{csp_meta}
  {MARQUE_RENVOI}
  <title>{t} : critique et avis MediaCritic</title>
  <meta name="robots" content="noindex, follow" />
  <link rel="canonical" href="{BASE}/fiches/{slug}.html" />
  <meta http-equiv="refresh" content="0; url={cible}" />
  <script>location.replace('{cible}');</script>
</head>
<body>
  <p>Notre critique de {t} est désormais sur sa fiche : <a href="{cible}">lire la critique de {t}</a>.</p>
</body>
</html>
"""
