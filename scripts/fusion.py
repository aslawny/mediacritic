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


def _critiques_notees():
    """{page sans .html: slug de la fiche} pour chaque critique NOTEE de
    data/mc_reviews.json. Les hors-series (FAQ) n'ont pas de fiche : exclus."""
    try:
        r = json.loads((ROOT / "data" / "mc_reviews.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {str(v.get("page", "")).removesuffix(".html"): v["slug"] for v in r.values()
            if v.get("slug") and v.get("page") and v.get("note") is not None and not v.get("hors_serie")}


_CONF = _charger()
# Fusion generale (decision de l'utilisateur, 07/12/2026 : un seul format par
# emission) : TOUTE critique notee est sur sa fiche, y compris les episodes a
# venir, sans liste a tenir. Sinon (pilote du 30/11) : la liste « pilote ».
if _CONF.get("generale"):
    FICHE_DE_PAGE = _critiques_notees()
    FUSION = set(FICHE_DE_PAGE.values())
else:
    FICHE_DE_PAGE = {}
    FUSION = set(_CONF.get("pilote") or [])
# Page critique -> fiche quand les noms different (« coloscopie » -> fiche
# « laurent-baffie ») ; sans entree : meme nom.
PAGE_DE_FICHE = {f: p for p, f in FICHE_DE_PAGE.items()}


def slug_de(page):
    """« trashtalk.html » ou « /episodes/trashtalk.html » -> « trashtalk »."""
    return str(page or "").rsplit("/", 1)[-1].removesuffix(".html")


def fiche_de(page):
    """Slug de la fiche qui porte la critique de la page `page`."""
    s = slug_de(page)
    return FICHE_DE_PAGE.get(s, s)


def page_de(fiche):
    """Nom (sans .html) de l'ancienne page critique de la fiche `fiche`."""
    return PAGE_DE_FICHE.get(fiche, fiche)


def fusionne(page_ou_slug):
    return fiche_de(page_ou_slug) in FUSION


def lien_critique(page, absolu=False, relatif=""):
    """Lien vers une critique : la fiche (#critique) si elle est fusionnee,
    sinon l'ancienne page episode. `relatif` = prefixe des liens relatifs
    (« ../ », « » ...) ; `absolu` = URL complete."""
    s, f = slug_de(page), fiche_de(page)
    chemin = f"fiches/{f}.html#critique" if f in FUSION else f"episodes/{s}.html"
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
