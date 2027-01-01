#!/usr/bin/env python3
"""
MediaCritic — Génération des fiches HTML statiques
Usage: python scripts/generate_fiches.py  (depuis la racine du repo)
"""

import json
import os
import re
import unicodedata
import sys
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path

import sys as _sys_charte
_sys_charte.path.insert(0, str(Path(__file__).parent))
from charte import src_vignette, appliquer as charte_appliquer  # noqa: E402  en-tete/pied uniques
from independance import INFOBULLE as INDEP_INFOBULLE, est_independant, libelle as indep_libelle  # noqa: E402
from urllib.parse import quote
import ecoute  # noqa: E402  lecteur du site (boutons Ecouter / + Ma liste)
import rangs  # noqa: E402  bulletin du createur (encart « N° x », image de partage)
import langue_reelle  # noqa: E402
import exclusions  # noqa: E402
import droits  # noqa: E402  textes de tiers (24/12/2026)
import presentations  # noqa: E402
import liens_episodes  # noqa: E402  « Aussi chez » sous les episodes (01/12/2026)
import statuts  # noqa: E402  termine / inactif / en cours (21/12/2026)
from desirs import section as desirs_section  # noqa: E402  categorie « Désirs & intimité »
import fusion  # noqa: E402  fusion fiche + critique (pilote du 30/11/2026)
import reco  # noqa: E402  « A decouvrir aussi » par ressemblance (06/12/2026)
import ordre_accueil  # noqa: E402  ordre des vignettes de l'accueil (30/12/2026)

# ─── Chemins ──────────────────────────────────────────────────────────────────
ROOT       = Path(__file__).parent.parent
DATA_DIR   = ROOT / "data" / "content"
FICHES_DIR = ROOT / "fiches"
CATALOG    = ROOT / "data" / "catalog.json"
SITEMAP    = ROOT / "sitemap.xml"

FICHES_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://www.mediacritic.fr"

# ─── Pages catégories statiques (SEO) ──────────────────────────────────────────
# Liens des fiches → page catégorie dédiée quand elle existe, sinon fallback
# vers catalogue.html?cat= (qui est Disallow dans robots.txt).
# Tenir à jour quand on ajoute une page dans categories/.
CATEGORY_PAGES = {
    "histoire", "gaming", "tech", "sport", "cuisine-gastronomie",
    "true-crime", "sciences", "business", "cinema-series",
    "culture-societe", "musique", "humour", "voyage",
}
CATEGORY_ALIASES = {  # catégorie du catalogue → nom de la page
    "cuisine": "cuisine-gastronomie",
    "gastronomie": "cuisine-gastronomie",
    "true crime": "true-crime",
    "vulgarisation": "sciences",
    "entrepreneuriat": "business",
    "economie": "business",
    "cinema": "cinema-series",
    "series": "cinema-series",
    "culture": "culture-societe",
    "societe": "culture-societe",
    "comedie": "humour",
    "numerique": "tech",
    "arts": "culture-societe",
}

LANGUES_EMISSION = {"fr": ("fr", "Français"), "en": ("gb", "Anglais"), "es": ("es", "Espagnol"),
                    "de": ("de", "Allemand"), "it": ("it", "Italien"), "pt": ("pt", "Portugais"),
                    # Sans drapeau dans assets/drapeaux : le nom seul (24/12/2026).
                    "nl": ("", "Néerlandais"), "ca": ("", "Catalan"), "sv": ("", "Suédois"),
                    "no": ("", "Norvégien"), "da": ("", "Danois"), "fi": ("", "Finnois"),
                    "pl": ("", "Polonais"), "cs": ("", "Tchèque"), "sk": ("", "Slovaque"),
                    "hu": ("", "Hongrois"), "ro": ("", "Roumain"), "id": ("", "Indonésien"),
                    "tr": ("", "Turc"), "ru": ("", "Russe"), "ar": ("", "Arabe"), "he": ("", "Hébreu"),
                    "ja": ("", "Japonais"), "ko": ("", "Coréen"), "zh": ("", "Chinois"),
                    "el": ("", "Grec"), "hi": ("", "Hindi"), "th": ("", "Thaï")}


# Bouton « Lire la critique … » quand le type de la fiche ne dit pas tout
# (29/11/2026 : l'episode 56 critique le site SensCritique ET sa chaine).
QUOI_CRITIQUE = {"senscritique": "du site et de la chaîne YouTube"}


def category_href(cat):
    import urllib.parse
    page = CATEGORY_ALIASES.get(cat, cat)
    if page in CATEGORY_PAGES:
        return f"../categories/{page}.html"
    return f"../catalogue.html?cat={urllib.parse.quote(cat)}"

# ─── Blocklist ────────────────────────────────────────────────────────────────
def load_blocklist():
    bl_path = ROOT / "data" / "blocklist.json"
    if bl_path.exists():
        try:
            return set(json.load(open(bl_path, encoding="utf-8")))
        except Exception:
            pass
    return set()

BLOCKLIST = load_blocklist()

# Notes MediaCritic par numéro d'épisode (note /10 + verdict)
def load_mc_reviews():
    p = ROOT / "data" / "mc_reviews.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {}

MC_REVIEWS = load_mc_reviews()


def _charger_du_jour():
    """slug -> dates ou l'emission a ete « podcast du jour » (du_jour.py)."""
    p = Path(__file__).parent.parent / "data" / "du_jour.json"
    out = {}
    try:
        for c in json.loads(p.read_text(encoding="utf-8"))["historique"]:
            out.setdefault(c["slug"], []).append(c["date"])
    except Exception:
        pass
    return out


DU_JOUR = _charger_du_jour()
_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
         "septembre", "octobre", "novembre", "décembre"]

# ─── CSS bloc (extrait de braincast.html) ─────────────────────────────────────
CSS_BLOCK = """\
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{--c-bg:#060b14;--c-bg2:#091220;--c-glass:rgba(255,255,255,.04);--c-border:rgba(255,255,255,.06);--c-border2:rgba(255,255,255,.10);--c-orange:#e8622d;--c-gold:#f5a623;--c-text:#f0e8d8;--c-muted:#7d93b0;--c-muted2:#a8bcd4}
body{font-family:'Inter',sans-serif;background:var(--c-bg);color:var(--c-text);line-height:1.7;min-height:100vh}
a{color:inherit;text-decoration:none}
body::before{content:'';position:fixed;inset:0;z-index:0;pointer-events:none;background:radial-gradient(ellipse 80% 50% at 20% -10%,rgba(232,98,45,.10) 0%,transparent 60%),radial-gradient(ellipse 60% 40% at 80% 10%,rgba(245,166,35,.06) 0%,transparent 55%)}
*{position:relative;z-index:1}
nav{position:sticky;top:0;z-index:100;background:rgba(6,11,20,.92);border-bottom:1px solid var(--c-border);backdrop-filter:blur(20px);padding:0 32px;display:flex;align-items:center;justify-content:space-between;height:64px}
.nav-left{display:flex;align-items:center;gap:16px}
.nav-back{color:var(--c-muted);font-size:.875rem;font-weight:500;transition:color .2s}
.nav-back:hover{color:var(--c-orange)}
.nav-brand{font-family:'Syne',sans-serif;font-weight:800;font-size:1.05rem;background:linear-gradient(90deg,#e8622d,#f5a623);-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.nav-tag{font-size:.78rem;color:var(--c-muted);font-weight:500}
.container{max-width:800px;margin:0 auto;padding:60px 24px 80px}
.fiche-header{display:flex;gap:28px;align-items:flex-start;margin-bottom:40px}
.fiche-cover{width:140px;height:140px;flex-shrink:0;border-radius:16px;overflow:hidden;box-shadow:0 8px 32px rgba(0,0,0,.5)}
.fiche-cover img{width:100%;height:100%;object-fit:cover;display:block}
.fiche-cover-ph{width:100%;height:100%;display:flex;align-items:center;justify-content:center;font-size:2rem;font-weight:800;font-family:'Syne',sans-serif;color:rgba(255,255,255,.55);background:linear-gradient(135deg,#1a2030,#0d1220)}
.fiche-meta{flex:1}
.breadcrumb{font-size:.75rem;color:var(--c-muted);margin-bottom:10px}
.breadcrumb a{color:var(--c-orange)}
.badges{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px;align-items:center}
.badge{display:inline-block;font-size:.72rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;padding:3px 12px;border-radius:99px}
.badge-type{color:var(--c-muted2);background:var(--c-glass);border:1px solid var(--c-border2)}
.badge-mc{color:var(--c-gold);background:rgba(245,166,35,.12);border:1px solid rgba(245,166,35,.3)}
.badge-cat{color:var(--c-muted);background:var(--c-glass);border:1px solid var(--c-border);font-size:.68rem}
h1{font-family:'Syne',sans-serif;font-size:clamp(1.5rem,4vw,2.2rem);font-weight:800;line-height:1.18;margin-bottom:6px}
.author{font-size:.85rem;color:var(--c-muted2);margin-bottom:14px}
.rating-row{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;margin-bottom:14px}
.stars{color:var(--c-gold);font-size:1rem}
.rating-num{font-weight:700}
.rating-count,.rating-src{font-size:.8rem;color:var(--c-muted);white-space:nowrap}
.actions{display:flex;gap:10px;flex-wrap:wrap}
.btn{display:inline-flex;align-items:center;gap:8px;padding:10px 20px;border-radius:99px;font-size:.85rem;font-weight:600;border:1px solid transparent;transition:transform .18s,opacity .18s}
.btn:hover{transform:translateY(-2px);opacity:.85}
.btn-spotify{background:rgba(29,185,84,.12);color:#4ade80;border-color:rgba(29,185,84,.3)}
.btn-youtube{background:rgba(255,0,0,.1);color:#ff6b6b;border-color:rgba(255,0,0,.25)}
.btn-apple{background:rgba(255,255,255,.06);color:var(--c-muted2);border-color:var(--c-border2)}
.btn-deezer{background:rgba(162,89,255,.10);color:#c084fc;border-color:rgba(162,89,255,.3)}
.btn-twitch{background:rgba(145,70,255,.10);color:#b794ff;border-color:rgba(145,70,255,.3)}
.btn-mc{background:linear-gradient(135deg,#e8622d,#f5a623);color:#fff;box-shadow:0 4px 16px rgba(232,98,45,.3)}
/* mc-partage */
.pt-card h2{margin-bottom:12px}
.pt-row{display:flex;gap:8px;flex-wrap:wrap}
.pt-btn{display:inline-block;padding:8px 15px;border-radius:9px;border:1px solid rgba(255,255,255,.10);font-size:.85rem;font-weight:600;text-decoration:none;cursor:pointer;font-family:inherit;line-height:1.4;transition:border-color .15s}
.pt-btn:hover{border-color:#e8622d}
.pt-x,.pt-copie{background:rgba(255,255,255,.05);color:#e8eaed}
.pt-li{background:rgba(10,102,194,.14);color:#6aa9e0}
.pt-fb{background:rgba(24,119,242,.12);color:#7ab0f5}
.pt-wa{background:rgba(37,211,102,.12);color:#5fd68f}
@media(max-width:520px){.pt-btn{padding:8px 12px;font-size:.8rem}}
.card{padding:28px 32px;border-radius:16px;background:var(--c-glass);border:1px solid var(--c-border);margin-bottom:20px}
.card h2{font-family:'Syne',sans-serif;font-size:1rem;font-weight:700;color:var(--c-orange);margin-bottom:14px;padding-bottom:10px;border-bottom:1px solid var(--c-border)}
.card p{color:var(--c-muted2);font-size:.925rem;line-height:1.75}
.stats-row{display:flex;gap:20px;flex-wrap:wrap;margin-top:14px}
.stat-item{display:flex;flex-direction:column;gap:2px}
.stat-val{font-size:1.1rem;font-weight:700;color:var(--c-text)}
.stat-lbl{font-size:.72rem;color:var(--c-muted);text-transform:uppercase;letter-spacing:.08em}
.mc-block{border:1px solid rgba(232,98,45,.3);background:rgba(232,98,45,.04);border-radius:16px;padding:28px 32px;margin-bottom:20px}
.mc-block h2{font-family:'Syne',sans-serif;font-size:1rem;font-weight:700;color:var(--c-orange);margin-bottom:14px;padding-bottom:10px;border-bottom:1px solid rgba(232,98,45,.2)}
.mc-block p{color:var(--c-muted2);font-size:.925rem;line-height:1.75}
footer{text-align:center;padding:24px;border-top:1px solid var(--c-border);color:var(--c-muted);font-size:.8rem}
footer a{color:var(--c-muted);transition:color .2s}
footer a:hover{color:var(--c-orange)}
/* Maillage lateral : bloc « A decouvrir aussi ». Sobre volontairement — la
   fiche doit rester lisible, la grille sert de rebond, pas de vitrine. */
.sim-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:14px}
.sim-item{display:flex;flex-direction:column;gap:6px;transition:transform .18s}
.sim-item:hover{transform:translateY(-3px)}
.sim-item:hover .sim-title{color:var(--c-orange)}
.sim-cover{position:relative;aspect-ratio:1;border-radius:10px;overflow:hidden;background:linear-gradient(135deg,#1a2030,#0d1220);display:flex;align-items:center;justify-content:center}
.sim-cover img{width:100%;height:100%;object-fit:cover;display:block}
.sim-ph{font-family:'Syne',sans-serif;font-weight:800;font-size:1.3rem;color:rgba(255,255,255,.5)}
.sim-mc{position:absolute;top:5px;right:5px;font-size:.7rem;color:var(--c-gold);background:rgba(6,11,20,.82);border-radius:99px;padding:1px 5px;line-height:1.4}
.sim-title{font-size:.82rem;font-weight:600;line-height:1.3;transition:color .2s;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.sim-author{font-size:.72rem;color:var(--c-muted)}
.sim-why{font-size:.68rem;line-height:1.3;color:var(--c-muted);opacity:.85;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.sim-why::first-letter{text-transform:uppercase}
.mc-ailleurs ul{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.mc-ailleurs li{font-size:.88rem;line-height:1.5}
.mc-ailleurs li a{color:var(--c-orange);text-decoration:underline;text-underline-offset:2px}
.mc-ailleurs-intro{font-size:.8rem;color:var(--c-muted);margin:0 0 12px}
/* Sous-notes et points forts / faibles d'une critique */
.crit-bloc{margin-top:18px;padding-top:16px;border-top:1px solid rgba(232,98,45,.2)}
.crit-list{list-style:none;display:flex;flex-direction:column;gap:9px;margin-bottom:16px}
.crit-list li{display:flex;align-items:center;gap:12px;font-size:.85rem}
.crit-nom{flex:0 0 40%;color:var(--c-muted2)}
.crit-jauge{flex:1;height:6px;border-radius:99px;background:rgba(255,255,255,.07);overflow:hidden}
.crit-jauge span{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,#e8622d,#f5a623)}
.crit-note{flex:0 0 34px;text-align:right;font-weight:700;color:var(--c-text)}
.pts{margin-top:14px}
.pts h3{font-size:.78rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase;margin-bottom:7px}
.pts.pf h3{color:#4ade80}
.pts.pw h3{color:#f5a623}
.pts ul{list-style:none;display:flex;flex-direction:column;gap:5px}
.pts li{font-size:.875rem;color:var(--c-muted2);padding-left:16px;position:relative}
.pts li::before{content:'';position:absolute;left:0;top:.6em;width:6px;height:6px;border-radius:50%;background:currentColor;opacity:.5}
.pts.pf li::before{background:#4ade80}
.pts.pw li::before{background:#f5a623}
@media(max-width:520px){.crit-nom{flex:0 0 34%;font-size:.8rem}}
/* Derniers contenus publies */
.ep-list{list-style:none;margin-top:12px;display:flex;flex-direction:column;gap:8px}
.ep-list li{display:flex;gap:12px;align-items:baseline;font-size:.88rem;color:var(--c-muted2);padding-bottom:8px;border-bottom:1px solid var(--c-border)}
.ep-list li:last-child{border-bottom:0;padding-bottom:0}
.ep-list li{flex-wrap:wrap}.ep-aussi{flex:1 0 100%;order:9;display:block;font-size:.78rem;color:var(--c-muted2);margin-top:2px}.ep-aussi a{color:var(--c-orange);font-weight:600;text-decoration:none}.ep-aussi a:hover{text-decoration:underline}
.ep-date{flex:0 0 84px;font-size:.75rem;color:var(--c-muted);font-variant-numeric:tabular-nums}
/* Avis publics : extraits reels cites, jamais de texte redige ni de
   repartition de notes (voir bloc_avis) */
.av-liste{list-style:none;display:flex;flex-direction:column;gap:12px;margin-top:14px}
.av-item{background:rgba(255,255,255,.03);border:1px solid var(--c-border);border-radius:10px;padding:13px 16px}
.av-tete{display:flex;align-items:baseline;gap:9px;flex-wrap:wrap;margin-bottom:5px}
.av-note{color:var(--c-gold);font-size:.82rem;letter-spacing:.06em}
.av-titre{font-weight:600;font-size:.9rem;color:var(--c-text)}
.av-auteur{font-size:.75rem;color:var(--c-muted)}
.av-texte{font-size:.87rem;line-height:1.65;color:var(--c-muted2)}
.av-source{margin-top:14px;font-size:.75rem;color:var(--c-muted)}
.av-source a{color:var(--c-orange);font-weight:600}
@media(max-width:520px){
.sim-grid{grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:11px}
.ep-list li{flex-direction:column;gap:2px}
.ep-date{flex:none}
}
@media(max-width:600px){.fiche-header{flex-direction:column}.fiche-cover{width:100%;height:200px}.container{padding:40px 18px 60px}}
/* Fusion fiche + critique (pilote du 30/11/2026) */
.mc-onglets{position:sticky;top:64px;z-index:40;display:flex;gap:6px;overflow-x:auto;margin:0 0 20px;padding:8px;border-radius:12px;background:rgba(9,18,32,.94);border:1px solid var(--c-border);scrollbar-width:none}
.mc-onglets::-webkit-scrollbar{display:none}
.mc-onglets a{flex:none;padding:8px 14px;border-radius:8px;font-size:.85rem;font-weight:600;color:var(--c-muted);text-decoration:none;white-space:nowrap}
.mc-onglets a:hover,.mc-onglets a.actif{background:rgba(232,98,45,.16);color:var(--c-text)}
#critique,#episodes,#a-propos,#decouvrir{scroll-margin-top:130px}
.mc-critique h2 .mc-crit-num{font-weight:600;color:var(--c-muted2);font-size:.8em}
.mc-crit-hotes{color:var(--c-muted);margin-bottom:12px}
.mc-crit-ecoute{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:4px 0 18px}
.mc-crit-ecoute .mc-ec{display:flex;flex-wrap:wrap;gap:8px;max-width:100%;margin:0}
.mc-crit-ecoute .ep-btn{display:inline-flex;align-items:center;gap:6px;padding:9px 16px;border-radius:10px;border:1px solid var(--c-border2);color:var(--c-text);font-size:.85rem;font-weight:600;text-decoration:none}
.mc-crit-bloc{margin-top:18px}
.mc-critique p{margin:0 0 12px}.mc-critique .trait-list li p,.mc-critique .highlight-box p{margin:4px 0 0}
.mc-crit-bloc h3{font-size:1.05rem;margin:0 0 10px}
.mc-crit-nav{display:flex;flex-wrap:wrap;gap:10px;justify-content:space-between;margin-top:22px}
.mc-crit-nav .btn{display:flex;flex-direction:column;gap:2px;align-items:flex-start}
.mc-crit-nav .btn span{font-size:.72rem;opacity:.75}
.mc-crit-nav .mc-crit-suiv{margin-left:auto;align-items:flex-end}
details.mc-officielle summary{cursor:pointer;font-weight:600;color:var(--c-muted);margin-bottom:8px}
details.mc-officielle summary span{font-weight:400;font-size:.85em}
.mc-faq h4{font-size:1rem;margin:16px 0 4px}.mc-faq p{margin:0 0 8px;line-height:1.6}
details.mc-verbatim{margin-top:22px;border-top:1px solid var(--c-border2);padding-top:14px}
details.mc-verbatim summary{cursor:pointer;font-weight:700}
details.mc-verbatim summary span{font-weight:400;font-size:.85em;color:var(--c-muted)}
.mc-verb-note{font-size:.85rem;color:var(--c-muted);margin:10px 0 14px}
.mc-verbatim h4{font-size:.95rem;margin:18px 0 8px;text-transform:uppercase;letter-spacing:.03em}
.mc-verbatim p{margin:0 0 10px;line-height:1.6;overflow-wrap:anywhere}
.mc-critique .trait-list{list-style:none;margin-top:16px;display:flex;flex-direction:column;gap:12px;padding:0}
.mc-critique .trait-list li{background:rgba(255,255,255,.03);border:1px solid var(--c-border);border-radius:10px;padding:14px 18px}
.mc-critique .trait-list li strong{color:var(--c-text);font-size:.95rem}
.mc-critique .trait-list li p{color:var(--c-muted2);font-size:.87rem;line-height:1.6;margin-top:4px}
.mc-critique .highlight-box{background:rgba(245,166,35,.06);border:1px solid rgba(245,166,35,.2);border-radius:12px;padding:16px 20px;margin-top:16px}
.mc-critique .highlight-box p{color:var(--c-gold);font-size:.88rem;font-style:italic}"""

# En-tete, pied de page et regles mobiles : charte.py + assets/mc.css.
# Les styles de l'ancien en-tete encore presents ci-dessus sont retires a
# l'ecriture de fiche.css (charte.nettoyer_feuille).
from charte import nettoyer_feuille as charte_nettoyer_feuille  # noqa: E402
import badges  # noqa: E402  badges MediaCritic pour les editeurs (vague 2 SEO)
import avis_auditeurs  # noqa: E402  avis recus par e-mail, relus (01/01/2027)
CSS_AVERT = """
.mc-avert{border:1px solid rgba(232,98,45,.55);background:rgba(232,98,45,.07)}
.mc-avert ul{margin:10px 0 12px 18px;display:flex;flex-direction:column;gap:6px}
.mc-avert li{font-size:.9rem}
.mc-avert .av-date{color:var(--c-muted2);font-size:.82rem;margin-left:6px}
.mc-avert .av-sources{font-size:.88rem}
.mc-avert .av-sources a{color:var(--c-orange)}
"""
CSS_BLOCK = charte_nettoyer_feuille(CSS_BLOCK + badges.CSS + CSS_AVERT + avis_auditeurs.CSS)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def h(text):
    """Escape HTML special characters."""
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def type_label(t):
    labels = {"podcast": "Podcast", "youtube": "Chaîne YouTube", "serie": "Série", "film": "Film"}
    return labels.get(t, t.capitalize() if t else "Média")


def clean_author(author, title):
    """Retourne un nom d'auteur propre — remplace les emails par le titre du média."""
    if author and "@" in author:
        return title
    return author or "MediaCritic"


def anciens_noms(d):
    """Anciens noms officiels d'une emission renommee (champ « anciens_noms »
    de data/content, saisi a la main ; 20/12/2026, Naufrages, ex-In Extremis)."""
    return [" ".join(str(x).split()) for x in (d.get("anciens_noms") or []) if str(x).strip()][:3]


def schema_type(t):
    # Une chaine YouTube etait declaree « WebPage » : le type le plus generique
    # du vocabulaire, qui ne dit rien de la nature du contenu. schema.org n'a
    # pas de type « chaine YouTube » ; CreativeWorkSeries est le plus proche
    # (une serie d'oeuvres publiees), et c'est le pendant exact de
    # PodcastSeries cote video. 1 237 fiches concernees.
    types = {"podcast": "PodcastSeries", "youtube": "CreativeWorkSeries"}
    return types.get(t, "CreativeWork")


def duree_iso(sec):
    """3725 -> « PT1H2M5S » (ISO 8601, attendu par schema.org)."""
    try:
        sec = int(sec)
    except (TypeError, ValueError):
        return None
    if sec <= 0 or sec >= 86400:
        return None
    hh, mm, ss = sec // 3600, sec % 3600 // 60, sec % 60
    return "PT" + (f"{hh}H" if hh else "") + (f"{mm}M" if mm else "") + (f"{ss}S" if ss or not (hh or mm) else "")


def episodes_ld(eps):
    """Noeuds PodcastEpisode pour les episodes affiches sur la fiche."""
    out = []
    for e in eps:
        titre = " ".join(str(e.get("titre") or "").split())
        jour = str(e.get("date") or "")
        if not titre or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", jour):
            continue
        n = {"@type": "PodcastEpisode", "name": titre[:200], "datePublished": jour}
        audio = e.get("audio") or ""
        if audio.startswith("https://"):
            media = {"@type": "AudioObject", "contentUrl": audio}
            d = duree_iso(e.get("duree"))
            if d:
                media["duration"] = d
            n["associatedMedia"] = media
        out.append(n)
    return out


def couper(txt, limite):
    """Tronque sur une frontiere de mot et ajoute une ellipse. Couper au
    caractere pres produisait « ...neuroscien » en fin de description."""
    txt = " ".join(txt.split())
    if len(txt) <= limite:
        return txt
    bout = txt[:limite - 1]
    espace = bout.rfind(" ")
    return (bout[:espace] if espace > limite * 0.6 else bout).rstrip(" ,;:—-") + "…"


def titre_page(titre, t_label, data):
    """Titre <= 60 caracteres, ecrit pour donner envie de cliquer (vague 1 SEO,
    07/11/2026 : « babel tv » affiche 3 989 fois en 6e position, 0,7 % de
    clics, avec un titre « Babel TV  — Chaine YouTube | MediaCritic »).

    Chaque mot du titre doit etre TENU par la page :
      - « avis » seulement si la fiche affiche de vrais avis d'auditeurs ;
      - « note » si une note Apple (podcast) ou MediaCritic existe ;
      - les fiches CRITIQUEES ne disent plus « critique » : c'est la page de
        notre critique qui porte ce mot (la fiche du Floodcast concurrencait
        notre critique, reléguée en 42e position).
    Degradation : complet + « | MediaCritic », complet, version courte, nom."""
    titre = " ".join((titre or "").split())
    # Fiche FUSIONNEE (porte notre critique) : c'est desormais elle qui dit
    # « critique » (decision du 28/11/2026, forme courte au-dela de 60 car.).
    if data.get("slug") in fusion.FUSION and note_mc(data) is not None:
        n = str(note_mc(data)).replace(".", ",").replace(",0", "")
        for t in (f"{titre} : critique et avis MediaCritic ({n}/10)", f"{titre} : critique et avis ({n}/10)"):
            if len(t) <= 60:
                return t
        return titre
    yt = t_label != "Podcast"
    note_mc_ = note_mc(data)
    note_apple = (data.get("platforms", {}).get("apple") or {}).get("rating")
    if note_mc_ is not None:
        n = str(note_mc_).replace(".", ",").replace(",0", "")
        complet = (f"chaîne YouTube notée {n}/10, où la regarder" if yt
                   else f"podcast noté {n}/10, où l'écouter")
        court = f"notée {n}/10" if yt else f"noté {n}/10"
    elif yt:
        # 06/12/2026 : les recherches qui cliquent sont « X avis », « X fiable »,
        # « X c'est quoi ». Sans avis d'auditeurs, la fiche repond par ses
        # elements de jugement (abonnes, rythme, rang, chaines similaires).
        complet = "que vaut cette chaîne YouTube ?"
        court = "chaîne YouTube"
    elif desirs_section(data) and (droits.signal(data, "lu") or (data.get("description") or "").strip()):
        # Categorie « Desirs & intimite » (16/11/2026) : les mots que tapent
        # les internautes (« audio erotique », « podcast sexualite »).
        fiction = desirs_section(data) == "fictions"
        complet = (("podcast audio érotique, " if fiction else "podcast sur la sexualité, ")
                   + "écoute et épisodes")
        court = "podcast érotique" if fiction else "podcast sexualité"
    else:
        complet = "que vaut ce podcast ?"
        court = "podcast"
    # Vague 3 (19/12/2026) : les fiches « que vaut… » en 1re page sans clic
    # (Dirty Tommy 1 026 affichages, 0 clic) affichent en tete un chiffre que la
    # page tient : abonnes, ou note Apple sur au moins 3 avis.
    essais = []
    if complet.startswith("que vaut"):
        chiffre = chiffre_cle(data)
        if chiffre:
            essais = [f"{titre} ({chiffre}) : {complet}",
                      f"{titre} ({chiffre}) : {complet.replace('cette ', 'la ').replace('ce ', 'le ')}"]
    for essai in (*essais, f"{titre} : {complet} | MediaCritic", f"{titre} : {complet}",
                  f"{titre} : {court} | MediaCritic", f"{titre} : {court}",
                  f"{titre} | MediaCritic", titre):
        if len(essai) <= 60:
            return essai
    garde_fin = 18
    tete = 60 - garde_fin - 1
    return titre[:tete].rstrip() + "…" + titre[-garde_fin:].lstrip()


_URL_RE = re.compile(r"(https?://|www\.)\S+|\S+@\S+\.\S+|(?<!\w)[@#][\w.]+", re.I)


def nettoyer_meta(txt):
    """Texte d'editeur rendu presentable dans Google : sans liens, adresses,
    @comptes, #hashtags, emojis ni caracteres casses (« Vision IA » affichait
    une URL d'affiliation et un emoji coupe en « ? »)."""
    txt = _URL_RE.sub(" ", txt or "")
    txt = "".join(ch for ch in txt if not (
        unicodedata.category(ch) in ("So", "Cs", "Co", "Cn") or ch == "\ufffd"
        or 0x1F000 <= ord(ch) <= 0x1FAFF or 0x2600 <= ord(ch) <= 0x27BF or ch in "\u200d\ufe0f"))
    txt = re.sub(r"\s*([|•·▶►→➡])\s*", " — ", txt)
    txt = re.sub(r"(\s*—\s*){2,}", " — ", txt)
    txt = " ".join(txt.split()).strip(" —-:;,")
    txt = re.sub(r"\s+([,.;:!?)])", lambda m: m.group(1) if m.group(1) in ",.)" else " " + m.group(1), txt)
    return txt


def accroche_meta(data, t_label):
    """Ce que la fiche OFFRE vraiment, en fin de description."""
    p = data.get("platforms", {})
    morceaux = []
    a = p.get("apple") or {}
    if a.get("rating") and a.get("ratingCount"):
        morceaux.append(f"note {float(a['rating']):.1f}".replace(".", ",") + "/5 sur Apple")
    y = p.get("youtube") or {}
    if y.get("subscribers"):
        n = int(y["subscribers"])
        morceaux.append((f"{n / 1e6:.1f}".replace(".", ",").replace(",0", "") + " M d'abonnés") if n >= 1e6
                        else (f"{round(n / 1000)} k abonnés" if n >= 1000 else f"{n} abonnés"))
    if data.get("episodes_recents"):
        morceaux.append("dernières vidéos" if t_label != "Podcast" else "derniers épisodes")
    if not morceaux:
        return ""
    phrase = ", ".join(morceaux)
    return " " + phrase[0].upper() + phrase[1:] + "."


def chiffre_cle(data):
    """« 127 k abonnés » ou « noté 4,8/5 » : le chiffre qui donne envie de
    cliquer, seulement s'il est affiché sur la fiche (19/12/2026)."""
    p = data.get("platforms", {})
    y = p.get("youtube") or {}
    if data.get("type") == "youtube" and y.get("subscribers"):
        n = int(y["subscribers"])
        if n >= 1000:
            return ((f"{n / 1e6:.1f}".replace(".", ",").replace(",0", "") + " M d'abonnés") if n >= 1e6
                    else f"{round(n / 1000)} k abonnés")
        return ""
    a = p.get("apple") or {}
    if a.get("rating") and int(a.get("ratingCount") or 0) >= 3:
        return f"noté {float(a['rating']):.1f}".replace(".", ",") + "/5"
    return ""


def dernier_meta(data, t_label):
    """« Dernière vidéo le 04/12/2026 : « Titre ». » : du concret et du frais
    dans l'extrait Google, tire de la liste affichee sur la fiche."""
    eps = data.get("episodes_recents") or []
    if not eps:
        return ""
    e = eps[0]
    jour = str(e.get("date") or "")
    titre = nettoyer_meta(str(e.get("titre") or "")).replace('"', "'").strip(" —-")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", jour) or len(titre) < 4:
        return ""
    quoi = "Dernière vidéo" if t_label != "Podcast" else "Dernier épisode"
    return f"{quoi} le {jour[8:10]}/{jour[5:7]}/{jour[:4]} : « {couper(titre, 70)} »."


def aussi_meta(data, t_label):
    """« À écouter aussi : A, B. » — les deux premieres recommandations par
    ressemblance (pas le renfort par categorie), si leurs noms sont courts."""
    noms = []
    for f in similaires(data):
        if not f.get("pourquoi") or f["pourquoi"].startswith("même thème"):
            continue
        n = nettoyer_meta(f["title"])
        if 2 < len(n) <= 28:
            noms.append(n)
        if len(noms) == 2:
            break
    if len(noms) < 2:
        return ""
    verbe = "À voir aussi" if t_label != "Podcast" else "À écouter aussi"
    return f" {verbe} : {noms[0]}, {noms[1]}."


def stars_html(rating):
    if not rating:
        return ""
    r = float(rating)
    full = int(r)
    half = 1 if (r - full) >= 0.5 else 0
    empty = 5 - full - half
    return "★" * full + ("½" if half else "") + "☆" * empty


# ─── Maillage latéral ─────────────────────────────────────────────────────────
# 88 % des fiches n'étaient atteignables que par le sitemap ou le JS, et aucune
# ne pointait vers une autre : chaque page était un cul-de-sac, pour le visiteur
# comme pour le crawl. Cet index alimente le bloc « à découvrir aussi ».
INDEX_SIMILAIRES = {}
ANNEAU = {}
FICHES_SIM = {}
RECO = None


def construire_index(all_data):
    global RECO
    INDEX_SIMILAIRES.clear()
    FICHES_SIM.clear()
    # Ressemblance reelle (reco.py) : vocabulaire des descriptions et des
    # titres d'episodes. L'ancien classement par categorie reste en renfort.
    RECO = reco.Index(all_data)
    for d in all_data:
        pf = d.get("platforms") or {}
        pop = (int((pf.get("apple") or {}).get("ratingCount") or 0)
               or int((pf.get("youtube") or {}).get("subscribers") or 0) // 1000)
        fiche = {"slug": d.get("slug"), "title": d.get("title", ""),
                 "image": d.get("image"), "type": d.get("type", "podcast"),
                 "auteur": d.get("author", ""), "pop": pop,
                 "mc": bool(d.get("mediacritic")),
                 "averti": bool(d.get("avertissement"))}
        FICHES_SIM[fiche["slug"]] = fiche
        # « Desirs & intimite » : ces fiches se recommandent ENTRE ELLES et
        # sortent des categories generiques (un podcast erotique ne doit pas
        # etre suggere sur une fiche d'education ou de societe).
        if desirs_section(d):
            INDEX_SIMILAIRES.setdefault("__desirs__", []).append(fiche)
            continue
        for c in (d.get("categories") or [])[:3]:
            INDEX_SIMILAIRES.setdefault(c, []).append(fiche)
    for lst in INDEX_SIMILAIRES.values():
        # Les contenus analysés d'abord : ce sont nos pages les plus
        # qualitatives, et elles ramènent vers le podcast.
        lst.sort(key=lambda f: (not f["mc"], -f["pop"], f["title"].lower()))
    # Anneau alphabétique : les recommandations par popularité ramènent
    # toujours les mêmes fiches, laissant les autres orphelines (11 % → 16 %
    # d'atteignabilité seulement). En liant chaque fiche à ses deux voisines
    # alphabétiques, on ferme une chaîne qui parcourt toute la catégorie et
    # rend chaque page joignable par un lien HTML.
    ANNEAU.clear()
    for c, lst in INDEX_SIMILAIRES.items():
        ordonne = sorted(lst, key=lambda f: (f["title"].lower(), f["slug"]))
        for i, f in enumerate(ordonne):
            ANNEAU.setdefault(f["slug"], []).append(ordonne[(i + 1) % len(ordonne)])


def similaires(data, maxi=6):
    """Même catégorie, même type de préférence, les plus consultés d'abord.
    Jamais de recommandation inventée : uniquement des fiches existantes."""
    vus = {data.get("slug")}
    choix = []
    # Au plus 2 contenus analyses : au-dela, une categorie large comme
    # « culture » ne remontait QUE nos propres critiques, au detriment de la
    # pertinence. Deux suffisent a ramener vers le podcast.
    MAX_MC = 2
    nb_mc = 0
    # 1) Ressemblance reelle (reco.py), avec sa raison. La section « Desirs »
    # reste fermee dans les deux sens ; les fiches sous avertissement ne sont
    # jamais suggerees.
    src_desirs = bool(desirs_section(data))
    if RECO is not None:
        admis = lambda d: bool(desirs_section(d)) == src_desirs and not d.get("avertissement")
        for autre, _s, mots in RECO.voisins(data.get("slug"), admis):
            f = FICHES_SIM.get(autre)
            if not f or autre in vus or (f["mc"] and nb_mc >= MAX_MC):
                continue
            vus.add(autre)
            choix.append(dict(f, pourquoi=RECO.raison(data.get("slug"), autre, mots)))
            nb_mc += f["mc"]
            if len(choix) >= maxi:
                break
        # Une place gardee pour une emission que nous avons critiquee (★) :
        # elle ramene vers le podcast. La plus suivie de la meme categorie.
        if len(choix) >= maxi and nb_mc == 0:
            for c in (["__desirs__"] if src_desirs else (data.get("categories") or [])):
                f = next((f for f in INDEX_SIMILAIRES.get(c, [])
                          if f["mc"] and f["slug"] not in vus and not f.get("averti")), None)
                if f:
                    theme = "" if c == "__desirs__" else c
                    choix[-1] = dict(f, pourquoi=("même thème : " + reco.LIB_CAT.get(theme, theme)) if theme else "")
                    break
        if len(choix) >= maxi:
            return choix
    # 2) Renfort : meme categorie, les plus suivis d'abord (ancienne methode).
    cats_sim = ["__desirs__"] if src_desirs else (data.get("categories") or [])
    for meme_type in (True, False):
        for c in cats_sim:
            for f in INDEX_SIMILAIRES.get(c, []):
                if f["slug"] in vus or f.get("averti"):
                    continue
                if meme_type and f["type"] != data.get("type", "podcast"):
                    continue
                if f["mc"] and nb_mc >= MAX_MC:
                    continue
                vus.add(f["slug"])
                theme = "" if c == "__desirs__" else c
                choix.append(dict(f, pourquoi=("même thème : " + reco.LIB_CAT.get(theme, theme)) if theme else ""))
                nb_mc += f["mc"]
                if len(choix) >= maxi:
                    return choix
    return choix


def bloc_similaires(data):
    items = similaires(data)
    # Voisins de l'anneau : garantissent qu'aucune fiche ne reste orpheline.
    # A ajouter AVANT la construction des cartes, sinon ils ne sont pas rendus.
    deja = {f["slug"] for f in items} | {data.get("slug")}
    for v in ANNEAU.get(data.get("slug"), []):
        if v["slug"] not in deja:
            items.append(v)
            deja.add(v["slug"])
    if not items:
        return ""
    cartes = []
    for f in items:
        if f["image"]:
            vign = '<img %s alt="%s" loading="lazy" />' % (src_vignette(f["image"]), h(f["title"]))
        else:
            ini = "".join(w[0].upper() for w in f["title"].split()[:2]) or "?"
            vign = '<span class="sim-ph">%s</span>' % h(ini)
        etoile = '<span class="sim-mc" title="Analysé par MediaCritic">★</span>' if f["mc"] else ""
        cartes.append(
            '<a class="sim-item" href="%s.html"><span class="sim-cover">%s%s</span>'
            '<span class="sim-title">%s</span><span class="sim-author">%s</span>%s</a>'
            % (h(f["slug"]), vign, etoile, h(f["title"]), h(f["auteur"][:30]),
               ('<span class="sim-why">%s</span>' % h(f["pourquoi"])) if f.get("pourquoi") else ""))
    cats = data.get("categories") or []
    lien = ""
    if desirs_section(data):
        lien = ('<div style="margin-top:18px"><a class="btn btn-mc" '
                'href="../categories/podcasts-erotiques.html">'
                'Tous les podcasts érotiques et sensuels →</a></div>')
    elif cats:
        lien = ('<div style="margin-top:18px"><a class="btn btn-mc" href="%s">'
                'Tout voir en %s →</a></div>' % (category_href(cats[0]), h(cats[0])))
    return ('  <div class="card">    <h2>À découvrir aussi</h2>'
            '    <div class="sim-grid">%s</div>%s  </div>'
            % ("".join(cartes), lien))




def bloc_criteres(review):
    """Sous-notes et points forts / faibles d'une critique MediaCritic.

    Tout est OPTIONNEL : les 42 episodes publies avant l'introduction de ce
    modele n'ont qu'une note globale et un verdict. Rien ne s'affiche quand la
    donnee manque -- on ne fabrique pas un detail qu'on n'a pas."""
    criteres = review.get("criteres") or {}
    forts = review.get("points_forts") or []
    faibles = review.get("points_faibles") or []
    if not criteres and not forts and not faibles:
        return ""
    out = []
    if criteres:
        barres = ""
        for nom, val in criteres.items():
            pct = max(0, min(100, float(val) * 10))
            note = str(val).replace(".", ",").replace(",0", "")
            barres += ('<li><span class="crit-nom">%s</span>'
                       '<span class="crit-jauge"><span style="width:%.0f%%"></span></span>'
                       '<span class="crit-note">%s</span></li>' % (h(nom), pct, h(note)))
        out.append('<ul class="crit-list">%s</ul>' % barres)
    for titre, items, cls in (("Points forts", forts, "pf"),
                              ("Points faibles", faibles, "pw")):
        if items:
            li = "".join("<li>%s</li>" % h(x) for x in items)
            out.append('<div class="pts %s"><h3>%s</h3><ul>%s</ul></div>' % (cls, titre, li))
    return '<div class="crit-bloc">%s</div>' % "".join(out)


def _charger_sujets():
    """« Ils en parlent » (12/12/2026) : fiche -> sujets dont une page /sujets/
    cite ses épisodes. Écrit par generate_sujets.py, qui tourne APRÈS ce script :
    la fiche reprend l'index de la nuit précédente (stable, pas de lastmod en yo-yo)."""
    try:
        return json.loads((ROOT / "data" / "sujets_fiches.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


SUJETS_FICHES = _charger_sujets()


def ligne_sujets(slug):
    l = [x for x in SUJETS_FICHES.get(slug or "", []) if (ROOT / "sujets" / (x[1] + ".html")).exists()]
    if not l:
        return ""
    return ('<p class="ep-aussi ep-sujets">Ils en parlent aussi : %s · <a href="/sujets/index.html">tous les sujets</a></p>'
            % " · ".join('<a href="/sujets/%s.html">%s</a>' % (h(sl), h(n)) for n, sl in l))


def ligne_aussi(slug, e):
    """« Teddy Riner » aussi chez : A · B · C (01/12/2026). Chaque lien est
    prouve par un episode reel de l'autre emission (titre en infobulle)."""
    r = liens_episodes.lien(slug, e)
    if not r:
        return ""
    nom, autres = r
    liens = " · ".join('<a href="%s.html" title="%s">%s</a>' % (h(s), h(t), h(tit)) for s, tit, t, _ in autres)
    return '<span class="ep-aussi">« %s » aussi chez : %s</span>' % (h(nom), liens)


def bloc_personnes(data):
    """« Ailleurs dans l'annuaire » (idee 4, 06/12/2026) : les personnes citees
    dans les episodes de cette emission, et les autres emissions ou elles
    apparaissent. « au micro de » seulement si le titre de l'episode le prouve
    (« avec X », « X : … ») ; sinon « on en parle aussi chez ». Titre de
    l'episode en infobulle : la preuve est toujours a portee de clic."""
    if droits.sexualite(data):   # jamais de personne nommee sur ces fiches (24/12/2026)
        return ""
    lignes = []
    for nom, autres in liens_episodes.personnes(data.get("slug"), data):
        micro = [a for a in autres if a[4]]
        cite = [a for a in autres if not a[4]]
        morceaux = []
        for libelle, lst in (("au micro de", micro), ("on en parle aussi chez", cite)):
            if lst:
                liens = ", ".join('<a href="%s.html" title="%s%s">%s</a>' % (
                    h(s), h(t), (" (%s)" % h(dt)) if dt else "", h(couper(tit, 45))) for s, tit, t, dt, _ in lst)
                morceaux.append("%s %s" % (libelle, liens))
        lignes.append('<li><strong>%s</strong> : %s</li>' % (h(nom), " · ".join(morceaux)))
    if not lignes:
        return ""
    return ('  <div class="card mc-ailleurs">    <h2>Ailleurs dans l\'annuaire</h2>'
            '    <p class="mc-ailleurs-intro">Des personnes citées dans les épisodes de cette émission, '
            'et d\'autres émissions où elles apparaissent.</p>'
            '    <ul>%s</ul>  </div>' % "".join(lignes))


def bloc_episodes(data):
    """Derniers episodes, frequence et derniere activite. Rien n'est affiche
    si la donnee manque : certains flux ne l'exposent pas."""
    eps = data.get("episodes_recents") or []
    freq = data.get("frequence_jours")
    derniere = data.get("derniere_activite")
    tous = ecoute.bloc_tous(data)          # etape 3 : tous les episodes
    if not eps and not freq and not derniere and not tous:
        return ""
    meta = []
    if freq is not None:
        if freq <= 2:
            meta.append("Publie quotidiennement")
        elif freq <= 9:
            meta.append("Publie chaque semaine environ")
        elif freq <= 20:
            meta.append("Publie tous les 15 jours environ")
        else:
            meta.append("Publie environ tous les %d jours" % freq)
    if derniere:
        try:
            j = date.fromisoformat(derniere)
            meta.append("dernier contenu le %s" % j.strftime("%d/%m/%Y"))
        except ValueError:
            pass
    # Lecteur du site (21/11/2026) : boutons « Ecouter / + Ma liste » sur
    # chaque episode lisible ; script charge seulement si la fiche en a un.
    lisibles = []
    lignes = ""
    for e in eps:
        el = ecoute.element(e, data.get("title"), f"/fiches/{data.get('slug')}.html", data.get("image"))
        if el:
            lisibles.append(el)
        lignes += ('<li><span class="ep-date">%s</span><span class="ep-titre">%s</span>%s%s</li>'
                   % (h(e.get("date") or ""), h(e.get("titre") or ""), ecoute.boutons(el) if el else "",
                      ligne_aussi(data.get("slug"), e)))
    liste = '<ul class="ep-list">%s</ul>' % lignes if lignes else ""
    intro = '<p>%s.</p>' % h(" — ".join(meta)) if meta else ""
    lecteur = ecoute.donnees(lisibles) + tous + (ecoute.SCRIPT if (lisibles or tous) else "")
    titre = "Derniers contenus publiés" if (eps or meta) else "Épisodes"
    return ('  <div class="card"><h2>%s</h2>%s%s%s%s</div>'
            % (titre, intro, liste, ligne_sujets(data.get("slug")) if liste else "", lecteur))


def bloc_presse(data):
    """Articles publies SUR l'emission (champ `presse`, saisi a la main avec un
    `resume`, ou ajoute la nuit par presse_flux.py : titre et lien seulement) :
    source nommee et liee, date, et un resume NEUTRE ecrit par nous -- jamais
    le texte de l'article. Une critique s'accompagne de la reponse de
    l'interesse quand l'article la publie. Ajoute le 14/11/2026."""
    articles = data.get("presse") or []
    if not articles:
        return ""
    items = "".join(
        '<li class="av-item"><div class="av-tete"><span class="av-titre">'
        '<a href="%s" rel="noopener" target="_blank">%s</a></span>'
        '<span class="av-auteur">— %s, %s</span></div>%s</li>'
        % (h(a["url"]), h(a["titre"]), h(a["source"]), h(a["date"]),
           '<p class="av-texte">%s</p>' % h(a["resume"]) if a.get("resume") else "")
        for a in articles)
    return ('  <div class="card"><h2>Ce qu\'en dit la presse</h2>'
            '<ul class="av-liste">%s</ul></div>' % items)


# ── Partage social ───────────────────────────────────────────────────────────
# Aucun widget tiers : les boutons officiels de X, LinkedIn ou Facebook sont
# des traceurs, ils pesent plusieurs dizaines de Ko et la CSP du site les
# bloquerait de toute facon. Ici : quatre liens <a> et un bouton qui copie
# l'URL. Zero requete reseau, zero cookie, ~700 octets par page.
RESEAUX = (
    ("X", "https://twitter.com/intent/tweet?text={texte}&url={url}", "x"),
    ("LinkedIn", "https://www.linkedin.com/sharing/share-offsite/?url={url}", "li"),
    ("Facebook", "https://www.facebook.com/sharer/sharer.php?u={url}", "fb"),
    ("WhatsApp", "https://wa.me/?text={texte}%20{url}", "wa"),
)


def note_mc(data):
    """Note MediaCritic d'une fiche, ou None. Gere les DEUX formes du champ
    `mediacritic` qui coexistent dans les donnees : 31 fiches en
    `episodeNumber`, 14 en `ep`. Tant que la normalisation n'est pas faite,
    lire une seule des deux formes perdrait un tiers des notes."""
    mc = data.get("mediacritic")
    if not isinstance(mc, dict):
        return None
    ep = mc.get("episodeNumber", mc.get("ep"))
    if ep is None:
        return None
    return (MC_REVIEWS.get(str(ep)) or {}).get("note")


def bloc_partage(data):
    """Rangee de partage. Le texte pre-rempli porte la note quand elle existe :
    « Floodcast : 8,5/10 sur MediaCritic » se partage, « Floodcast » non."""
    titre = data.get("title") or data["slug"]
    url = quote(f"{BASE_URL}/fiches/{data['slug']}.html", safe="")
    n = note_mc(data)
    if n is not None:
        texte = f"{titre} : {str(n).replace('.', ',')}/10 sur MediaCritic"
    else:
        texte = f"{titre} — dans l'annuaire MediaCritic"
    texte = quote(texte, safe="")

    liens = "".join(
        '<a class="pt-btn pt-%s" href="%s" target="_blank" '
        'rel="noopener noreferrer nofollow" aria-label="Partager sur %s">%s</a>'
        % (cls, gabarit.format(texte=texte, url=url), nom, nom)
        for nom, gabarit, cls in RESEAUX)

    # onclick inline plutot qu'un <script> : une balise de moins sur 8 300 pages.
    copie = ('<button type="button" class="pt-btn pt-copie" '
             "onclick=\"navigator.clipboard.writeText(location.href).then("
             "()=&gt;{this.textContent='Lien copié';"
             "setTimeout(()=&gt;{this.textContent='Copier le lien'},2000)},()=&gt;{this.textContent='Copie impossible'})\">"
             "Copier le lien</button>")

    return ('  <div class="card pt-card"><h2>🔗 Partager cette fiche</h2>'
            '<div class="pt-row">' + liens + copie + "</div></div>")

def bloc_avertissement(data):
    """Note de MediaCritic sur une fiche de media complotiste (decision de
    l'utilisateur, 16/11/2026). FACTUEL, jamais une accusation : leurs propres
    titres, cites et dates, et une source exterieure quand elle existe. La
    fiche reste indexee : l'internaute qui arrive par Google voit notre
    position. Champ `avertissement` saisi a la main : {faits?, exemples
    [{titre, date}], sources [{source, titre, url, date}]}."""
    a = data.get("avertissement")
    if not a:
        return ""
    # Deux phrases, rien de plus (decision de l'utilisateur, 16/11/2026 : les
    # titres cites et la source « c'est trop »). Les preuves restent dans le
    # champ `avertissement` (exemples, sources), non affichees.
    qui = "Cette chaîne" if data.get("type") == "youtube" else "Cette émission"
    # Texte exact de l'utilisateur (16/11/2026), accord « avérée » corrige.
    corps = ['<p>%s relaie des thèses contestées, présentées comme de l’information '
             'mais sans vérification avérée.</p>' % qui,
             "<p><strong>Référencer n’est pas recommander : MediaCritic recense, "
             "il ne cautionne pas.</strong></p>"]
    return ('  <div class="card mc-avert"><h2>⚠️ Note de MediaCritic</h2>%s</div>\n'
            % "".join(corps))


def bloc_badge(data):
    """« Vous faites cette emission ? » : le badge a afficher (vague 2 SEO).
    Emission critiquee : badge avec sa note, lien vers NOTRE CRITIQUE."""
    if data.get("avertissement"):
        return ""   # un badge MediaCritic vaudrait caution
    slug = data["slug"]
    n = note_mc(data)
    cible = None
    if n is not None:
        page = next((v.get("page") for v in MC_REVIEWS.values() if v.get("slug") == slug), None)
        if page:
            cible = fusion.lien_critique(page, absolu=True)
    return badges.bloc_fiche(slug, data.get("title") or slug, n, slug in DU_JOUR, cible=cible)




# ─── Fusion fiche + critique (lot 3, pilote du 30/11/2026) ─────────────────────
# Pour un slug de data/fusion.json, la fiche porte « Notre critique » : le
# contenu de l'ancienne page episode, extrait tel quel (data/critiques/<slug>.json,
# scripts/fusionner.py). Rien n'est reecrit ni ajoute ; seuls les renvois entre
# les deux anciennes pages disparaissent.
def _sans_balises(s):
    return re.sub(r"<[^>]+>", "", s or "")


def bloc_critique_fusion(slug, title):
    c = fusion.critique(slug)
    if not c:
        return ""
    ep = c["ep"]
    cartes = []
    for k, carte in enumerate(c.get("cartes_html") or []):
        inner = re.sub(r"^<div[^>]*>", "", carte.strip(), count=1)
        inner = re.sub(r"</div>\s*$", "", inner, count=1)
        if k == 0:   # « À propos de X » (notre texte) : à ne pas confondre avec l'onglet À propos
            inner = re.sub(r"<h2>.*?</h2>", "<h3>Notre présentation</h3>", inner, count=1, flags=re.S)
        else:
            inner = re.sub(r"<h2>(.*?)</h2>", r"<h3>\1</h3>", inner, count=1, flags=re.S)
        cartes.append(f'<div class="mc-crit-bloc">{inner}</div>')
    ecoute_html = (c.get("ecoute_html") or "").replace(
        ">▶ Écouter</button>", ">▶ Écouter notre critique</button>").replace(
        "Écouter l'épisode dans le lecteur du site", "Écouter notre critique dans le lecteur du site").replace(
        "Ajouter l'épisode à ma liste", "Ajouter notre critique à ma liste")
    liens = "".join(c.get("liens_html") or [])
    # Critique precedente / suivante (numeros d'episodes notes, hors-series exclus)
    nums = sorted(int(k) for k, v in MC_REVIEWS.items() if str(k).isdigit() and v.get("note") is not None)
    nav = []
    if ep in nums:
        i = nums.index(ep)
        for j, sens, cls in ((i - 1, "← Critique précédente", "prec"), (i + 1, "Critique suivante →", "suiv")):
            if 0 <= j < len(nums):
                r = MC_REVIEWS[str(nums[j])]
                nav.append(f'<a class="btn mc-crit-{cls}" href="/{fusion.lien_critique(r["page"])}">'
                           f'<span>{sens}</span>Ép. {nums[j]} — {h(r.get("title") or "")}</a>')
    hotes = c.get("hotes_html") or ""
    # Notre episode en donnees structurees (PodcastEpisode), comme sur
    # l'ancienne page critique : rien d'invente, tout vient de l'extraction et
    # de mc_reviews (fusion generale, 07/12/2026).
    rev = MC_REVIEWS.get(str(ep)) or {}
    ep_ld = {"@context": "https://schema.org", "@type": "PodcastEpisode", "episodeNumber": ep,
             "name": _sans_balises(c.get("titre") or title)}
    if rev.get("verdict"):
        ep_ld["description"] = rev["verdict"]
    _sp = re.search(r'href="(https://open\.spotify\.com/episode/[^"]+)"', liens)
    if _sp:
        ep_ld["url"] = _sp.group(1)
    ep_ld["partOfSeries"] = {"@type": "PodcastSeries", "name": "MediaCritic", "url": BASE_URL + "/"}
    _aut = re.findall(r"<strong>(.*?)</strong>", hotes)
    _aut = [n.strip() for a in _aut for n in re.split(r"\s*·\s*|\s*&amp;\s*|\s*&\s*|,\s*", _sans_balises(a)) if n.strip()]
    if _aut:
        ep_ld["author"] = [{"@type": "Person", "name": n} for n in dict.fromkeys(_aut)]
    ld = '\n  <script type="application/ld+json">' + json.dumps(ep_ld, ensure_ascii=False) + "</script>"
    return (ld + f'\n  <section class="card mc-critique" id="critique">'
            f'\n    <h2>Notre critique <span class="mc-crit-num"><span aria-hidden="true">· </span>Épisode {ep} — Saison {c["saison"]}</span></h2>'
            + (f'\n    <p class="mc-crit-hotes">{hotes}</p>' if hotes else "")
            + f'\n    <div class="mc-crit-ecoute">{ecoute_html}{liens}</div>\n    '
            + "\n    ".join(cartes)
            + bloc_faq(slug, ep)
            + bloc_verbatim(slug)
            + (f'\n    <nav class="mc-crit-nav" aria-label="Autres critiques">{"".join(nav)}</nav>' if nav else "")
            + "\n  </section>\n" + "".join(c.get("ecoute_donnees") or []) + "\n")


# Liens du texte des episodes vers les fiches de l'annuaire (19/12/2026) :
# chaque emission citee dans nos scripts renvoie a sa fiche (maillage interne
# depuis un contenu original). Prudence avant tout : un lien faux vaut moins
# que pas de lien. Titre exact, sensible a la casse, sans ambiguite, jamais un
# mot courant, jamais une fiche sous avertissement ou retiree.
LIENS_VERB = {"rx": None, "slug": {}}
_NON_LIENS = {"alex", "lolo", "gaëlle", "gaelle", "steph", "ali", "jael", "mediacritic",
              "youtube", "spotify", "apple", "deezer", "instagram", "linkedin", "twitch",
              "netflix", "france", "paris", "discord", "tiktok", "facebook", "google",
              "podcast", "podcasts", "radio france", "france inter", "france culture"}


def _personnes():
    try:
        d = json.loads((ROOT / "data" / "_sujets.json").read_text(encoding="utf-8"))
        return {(v.get("nom") or k).lower() for k, v in d.items() if isinstance(v, dict)}
    except (OSError, ValueError):
        return set()


def preparer_liens_verbatim(all_data):
    import collections
    mots = collections.Counter()
    for d in all_data:
        mots.update(re.findall(r"\b[a-zà-ÿœ']+\b", " ".join([d.get("description") or ""] + [str(e.get("titre") or "") for e in d.get("episodes_recents") or [] if isinstance(e, dict)])))   # mots ecrits en minuscules
    personnes = _personnes()
    cand = collections.defaultdict(dict)       # nom en minuscules -> {slug: (nom, insensible, mc)}
    for d in all_data:
        if d.get("avertissement") or d.get("retiree"):
            continue
        mc = bool(d.get("mediacritic"))
        t = (d.get("title") or "").strip()
        noms = {t}
        court = re.split(r"\s+[-–|:]\s+|\s*[(\[]", t)[0].strip()
        if len(court) >= 5:
            noms.add(court)
        sigle = re.match(r"^([A-Z0-9]{3,})\s+[-–:]\s+(.{5,})$", t)    # « IFTTD - If This Then Dev »
        if sigle:
            noms.update(sigle.groups())
        for n in noms:
            bas = n.lower()
            if len(n) < 5 or bas in _NON_LIENS or bas in personnes:
                continue
            if " " not in n:
                # un mot seul : nos critiques, NotaBene, IFTTD... jamais un mot courant
                if not re.search(r"[A-ZÀ-Ý]", n) or mots[bas] >= 3 or not (
                        mc or re.search(r"[a-zà-ÿ][A-Z]|^[A-Z0-9]{4,}$", n)):
                    continue
                insensible = False
            else:
                if not (mc or re.search(r"[A-ZÀ-Ý]", n[1:])):
                    continue
                # Ecrit autrement dans le script (« Affaires Sensibles ») : seulement
                # pour nos critiques ou un titre portant un mot rare (Hondelatte...).
                insensible = mc or any(len(w) >= 4 and mots[w] == 0 for w in re.findall(r"[a-zà-ÿœ]+", bas))
            cand[bas][d["slug"]] = (n, insensible, mc)
    choix = {}
    for bas, par in cand.items():
        if len(par) == 1:
            choix[bas] = (next(iter(par)),) + next(iter(par.values()))
        else:
            nos = [sl for sl, v in par.items() if v[2]]
            if len(nos) == 1:                    # homonymes : notre critique l'emporte
                choix[bas] = (nos[0],) + par[nos[0]]
    LIENS_VERB["slug"] = choix
    LIENS_VERB["rx"] = re.compile(
        r"(?<![\w-])(" + "|".join(re.escape(n) for n in sorted(choix, key=len, reverse=True)) + r")(?![\w’-])",
        re.I) if choix else None


def episodes_accueil():
    """{slug: numero} des critiques affichees comme telles par l'accueil (MC_EP)."""
    t = (ROOT / "index.html").read_text(encoding="utf-8")
    return {s: int(e) for s, e in re.findall(r'^\s*"([a-z0-9-]+)":\{ep:(\d+),', t, re.M)}


def precharger_accueil(lite, n=8):
    """Accueil : les n premieres jaquettes (ordre de ordre_accueil.py) et la liste
    legere sont demandees des le debut de la page, sans attendre les scripts
    (27/12/2026). Memes adresses que mcVignette (charte.JS_VIGNETTE), sinon
    l'image serait telechargee deux fois."""
    idx = ROOT / "index.html"
    t = idx.read_text(encoding="utf-8")
    if "<!--mc-pre-->" not in t:
        t = t.replace("</title>", "</title>\n  <!--mc-pre--><!--/mc-pre-->", 1)
    liens = ['<link rel="preload" href="data/catalog-lite.json" as="fetch" crossorigin="anonymous" />']
    for c in lite[:n]:
        u, ref = c.get("image") or "", ""
        if re.match(r"https://is\d-ssl\.mzstatic\.com/", u):
            u = re.sub(r"/(\d{2,4})x\1(bb|bf|sr|cc)?\.(jpg|jpeg|png|webp)$",
                       lambda m: "/{0}x{0}{1}.webp".format(min(int(m[1]), 300), m[2] or "bb"), u)
        elif re.match(r"https://yt3\.(googleusercontent|ggpht)\.com/", u):
            v = re.sub(r"=s(\d{3,4})(-.*?)?(-rj)?$",
                       lambda m: f"=s300{m[2] or ''}{'-rj-l75' if m[3] else ''}" if int(m[1]) > 300 else m[0], u)
            ref = ' referrerpolicy="no-referrer"' if v != u else ""
            u = v
        if u:
            liens.append(f'<link rel="preload" as="image" href="{h(u)}"{ref} fetchpriority="high" />')
    neuf = re.sub(r"<!--mc-pre-->.*?<!--/mc-pre-->", lambda m: "<!--mc-pre-->" + "".join(liens) + "<!--/mc-pre-->", t, count=1, flags=re.S)
    if neuf != idx.read_text(encoding="utf-8"):
        idx.write_text(neuf, encoding="utf-8")
        print(f"  index.html : {len(liens) - 1} jaquettes préchargées")


def _lier(texte, soi, deja, maxi=20):
    """Texte brut -> HTML echappe, premiere mention de chaque fiche liee.
    Pas de lien en debut de phrase pour un titre fait de mots ordinaires
    (« Quelle histoire ! ») : il faut une majuscule qui ne doit rien a la phrase."""
    rx = LIENS_VERB["rx"]
    if not rx:
        return h(texte)
    out, pos = [], 0
    for m in rx.finditer(texte):
        vu = m.group(1)
        cible, nom, insensible, _mc = LIENS_VERB["slug"][vu.lower()]
        if vu != nom and not (insensible and re.search(r"[A-ZÀ-Ý]", vu)):
            continue
        if re.match(r" [A-ZÀ-Ý]", texte[m.end():]):
            continue          # nom plus long : « chez Michel » Lafon n'est pas « Chez Michel »
        avant = texte[:m.start()].rstrip()
        debut_phrase = not avant or avant[-1] in ".!?…:—–«\"“"
        interne = re.search(r"[a-zà-ÿ0-9][A-ZÀ-Ý]|\s[A-ZÀ-Ý]|^[A-Z0-9]{4,}$", vu)
        if cible == soi or cible in deja or len(deja) >= maxi or (debut_phrase and not interne and not insensible):
            continue
        deja.add(cible)
        out.append(h(texte[pos:m.start()]) + f'<a href="{cible}.html">{h(vu)}</a>')
        pos = m.end()
    out.append(h(texte[pos:]))
    return "".join(out)


def bloc_verbatim(slug):
    """Texte de l'episode (scripts relus, data/verbatim/<slug>.json, ecrit par
    scripts/importer_verbatim.py). Decision de l'utilisateur du 19/12/2026 :
    deplie a la demande, sous la critique, avec la mention que l'enregistrement
    peut differer legerement. Sans fichier : rien."""
    try:
        v = json.loads((ROOT / "data" / "verbatim" / f"{slug}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    corps, deja = [], set()
    for b in v.get("blocs") or []:
        if b.get("titre"):
            corps.append(f"<h4>{h(b['titre'])}</h4>")
        elif b.get("texte"):
            txt = "<br>".join(_lier(l, slug, deja) for l in b["texte"].split("\n"))
            corps.append(f"<p><strong>{h(b['voix'])}</strong> — {txt}</p>" if b.get("voix") else f"<p>{txt}</p>")
    if not corps:
        return ""
    mots = f"{int(v.get('mots') or 0):,}".replace(",", "\u202f")
    return ('\n    <details class="mc-verbatim" id="texte"><summary>Lire le texte de l\'épisode '
            f'<span>({mots} mots)</span></summary>'
            '<p class="mc-verb-note">Le texte de notre script, relu. L\'enregistrement peut en différer légèrement.</p>'
            + "".join(corps) + "</details>")


def onglets_fusion(content_type, avec_episodes):
    liens = ['<a href="#critique">Notre critique</a>']
    if avec_episodes:
        liens.append('<a href="#episodes">%s</a>' % ("Ses vidéos" if content_type == "youtube" else "Ses épisodes"))
    liens += ['<a href="#a-propos">À propos</a>', '<a href="#decouvrir">À découvrir</a>']
    # Onglet de la section visible allumé (les deux apparences).
    js = ("<script>(function(){var n=document.querySelector('.mc-onglets');if(!n)return;"
          "var l=[].slice.call(n.querySelectorAll('a')),s=l.map(function(a){return document.querySelector(a.getAttribute('href'))});"
          "function m(){var i=0;s.forEach(function(x,k){if(x&&x.getBoundingClientRect().top<170)i=k});"
          "l.forEach(function(a,k){a.classList.toggle('actif',k===i)})}"
          "addEventListener('scroll',m,{passive:true});m()})();</script>")
    return ('\n  <nav class="mc-onglets" aria-label="Sections de la page">' + "".join(liens) + "</nav>" + js + "\n")


_OG_HD = None


def og_hd(slug):
    """Image de partage >= 1200 px choisie a la main (data/og_images.json), pour les
    fiches critiquees dont la pochette connue est trop petite (Discover, 14/12/2026)."""
    global _OG_HD
    if _OG_HD is None:
        try:
            with open(os.path.join(ROOT, "data", "og_images.json"), encoding="utf-8") as f:
                _OG_HD = {k: v for k, v in json.load(f).items() if isinstance(v, dict)}
        except (OSError, ValueError):
            _OG_HD = {}
    u = (_OG_HD.get(slug) or {}).get("image", "")
    return u if u.startswith("https://") else ""


DESC_PARTAGEES = set()   # rempli par main() avant le rendu


def twitch_officiel(data):
    """Chaine Twitch citee par l'emission ELLE-MEME dans sa description (jamais
    dans les episodes : ce sont des invites). Un seul compte, sinon rien : on ne
    devine pas (decision de l'utilisateur, 14/12/2026 : lien Twitch sur les fiches,
    pas de type Twitch)."""
    return droits.twitch(data)


def image_grande(url):
    """Image de partage ≥ 1200 px quand l'hebergeur sait la fournir (Discover)."""
    u = url or ""
    if "mzstatic.com" in u:
        return re.sub(r"/\d{3,4}x\d{3,4}(bb|bf|sr|cc)?\.(jpg|jpeg|png|webp)$", r"/1200x1200\1.\2", u)
    if re.search(r"//yt3\.(googleusercontent|ggpht)\.com/", u):
        return re.sub(r"=s\d{3,4}(-|$)", r"=s1200\1", u)
    return u


def render_fiche(data):
    slug = data["slug"]
    title = data.get("title", slug)
    author = data.get("author", "")
    content_type = data.get("type", "podcast")
    categories = data.get("categories", [])
    # Certains flux RSS laissent un retour chariot isole, sans saut de ligne.
    # Ecrit dans le HTML puis relu, Python le convertit : le fichier ne
    # correspondait jamais a ce qu'on venait de generer, et deux fiches
    # (verino, melan-officiel) etaient reecrites a chaque passage du bot.
    # Porte son propre saut de ligne : vide, il ne doit rien laisser.
    _presse = bloc_presse(data)
    _presse = _presse + chr(10) if _presse else ""
    # Jamais le texte de l'editeur : le notre, sinon des faits (droits.py).
    desc_full = droits.texte(data)
    image = data.get("image")
    platforms = data.get("platforms", {})
    mediacritic = data.get("mediacritic")

    t_label = type_label(content_type)
    author_display = clean_author(author, title)

    # Description de la META. Elle doit differer de celle de la page episode :
    # pour 20 contenus analyses, la fiche avait herite mot pour mot de la
    # description de l'episode (le champ `description` des donnees a ete rempli
    # avec elle). Deux URL du site se disputaient alors la meme requete.
    # La fiche parle annuaire (plateformes, note, similaires), l'episode parle
    # critique. On ne reecrit pas les donnees : seule la meta change.
    _note = note_mc(data)
    if _note is not None:
        _n = str(_note).replace(".", ",").replace(",0", "")
        desc_meta = couper(
            f"{title} : note {_n}/10 par MediaCritic. Plateformes d'écoute, "
            f"catégories et contenus similaires dans notre annuaire.", 160)
    else:
        # Vague 1 SEO (07/11/2026) : nom en tete (la requete est presque
        # toujours le nom de l'emission), texte d'editeur nettoye, puis ce que
        # la fiche offre reellement (note, abonnes, avis, episodes). Le nom en
        # tete regle aussi les descriptions d'editeur partagees (audit 18/10).
        nom = " ".join(title.split())
        fin = accroche_meta(data, t_label)
        _aussi = aussi_meta(data, t_label)
        if len(fin + _aussi) <= 95:   # garder au moins 65 car. de vraie description
            fin += _aussi
        texte = nettoyer_meta(droits.court(data)).replace('"', "'")
        if texte.lower().startswith(nom.lower()):
            texte = texte[len(nom):].lstrip(" :—-,")
        # « Bienvenue sur Babel TV, le media… » repetait le nom deja en tete.
        _i = texte.lower().find(nom.lower())
        if texte.lower().startswith("bienvenue") and 0 <= _i < 45:
            texte = texte[_i + len(nom):].lstrip(" !:—-,.")
        texte = texte[:1].upper() + texte[1:]
        _chiffre, _dernier = chiffre_cle(data), dernier_meta(data, t_label)
        if _dernier:
            # 19/12/2026 : faits d'abord (chiffre, derniere sortie), puis le
            # texte d'editeur s'il reste de la place, puis les similaires.
            tete = f"{nom}" + (f" ({_chiffre})" if _chiffre else "") + f". {_dernier}"
            reste = 160 - len(tete) - 1
            if _aussi and reste - len(_aussi) >= 0:
                queue = _aussi
            else:
                queue = ""
            place = reste - len(queue)
            corps = (" " + couper(texte, place - 1)) if texte and place >= 40 else ""
            desc_meta = couper(tete + corps + queue, 160)
        elif texte:
            desc_meta = couper(f"{nom} : {texte}", 160 - len(fin)) + fin
        else:
            desc_meta = couper(f"{nom}, {t_label.lower() if t_label == 'Podcast' else t_label} "
                               + ("francophone " if (data.get("langue") or "fr") == "fr" else "")
                               + "dans l'annuaire MediaCritic.", 160 - len(fin)) + fin

    # Cover block
    if image:
        cover_html = f'<img src="{h(image)}" alt="{h(title)}" loading="lazy" />'
    else:
        initials = "".join(w[0].upper() for w in title.split()[:2]) or title[0].upper()
        cover_html = f'<div class="fiche-cover-ph">{h(initials)}</div>'

    # Badges
    badges = [f'<span class="badge badge-type">{h(t_label)}</span>']
    # Langue parlee dans l'emission (23/11/2026), francaises comprises : le
    # catalogue data/content est francophone ; data/content_intl porte `langue`.
    _lg = data.get("langue") or "fr"
    _dr, _nom = LANGUES_EMISSION.get(_lg, ("fr", "Français"))
    badges.append(f'<span class="badge badge-langue mc-langue-emission" title="Langue de l&#39;émission">'
                  + (f'<img src="../assets/drapeaux/{_dr}.svg" alt="" width="18" height="12" />' if _dr else "")
                  + f'{_nom}</span>')
    if mediacritic:
        badges.append('<span class="badge badge-mc">✦ Analysé par MediaCritic</span>')
    if est_independant(data):
        # Label partagé avec les vignettes (classe .mc-indep de mc.css) ; le
        # lien explique ce que « indépendant » veut dire.
        badges.append('<a class="mc-indep mc-indep-lg" href="../podcasts-independants.html" '
                      f'title="{INDEP_INFOBULLE}">{indep_libelle(data)}</a>')
    for cat in categories:
        badges.append(f'<span class="badge badge-cat">{h(cat)}</span>')
    badges_html = " ".join(badges)
    # « Podcast du jour » : mention sous les labels, dates les plus recentes d'abord.
    dujour_html = ""
    if DU_JOUR.get(data.get("slug")):
        jours = []
        for iso in sorted(DU_JOUR[data["slug"]], reverse=True)[:3]:
            a_, m_, j_ = (int(x) for x in iso.split("-"))
            jours.append(f"{'1er' if j_ == 1 else j_} {_MOIS[m_ - 1]} {a_}")
        lib = "Chaîne du jour" if data.get("type") == "youtube" else "Podcast du jour"
        dujour_html = (f'<p class="mc-dujour-mention">🔥 {lib} le {", ".join(jours)} · '
                       f'<a href="../podcast-du-jour.html">voir pourquoi</a></p>')

    # Rating
    apple = platforms.get("apple", {})
    rating = apple.get("rating")
    rating_count = apple.get("ratingCount")
    rating_html = ""
    if rating:
        rating_html = (
            f'<div class="rating-row">'
            f'<span class="stars">{stars_html(rating)}</span>'
            # La source est nommee et le format est francais : « 4.2 (2,157
            # notes) » ne disait ni d'ou venait la note ni sur combien.
            + f'<span class="rating-num">{float(rating):.1f}'.replace(".", ",") + '/5</span>'
            + '<span class="rating-src">sur Apple Podcasts</span>'
            + (f'<span class="rating-count">({rating_count:,} notes)</span>'.replace(",", " ")
               if rating_count else "")
            + "</div>"
        )

    # Action buttons — plateformes d'abord, MediaCritic en dessous
    import urllib.parse
    platform_actions = []
    if platforms.get("youtube", {}).get("url"):
        platform_actions.append(f'<a href="{h(platforms["youtube"]["url"])}" target="_blank" rel="noopener" class="btn btn-youtube">▶ YouTube</a>')
    if content_type == "podcast":
        # Apple Podcasts
        if platforms.get("apple", {}).get("url"):
            platform_actions.append(f'<a href="{h(platforms["apple"]["url"])}" target="_blank" rel="noopener" class="btn btn-apple">🎵 Apple Podcasts</a>')
        # Spotify : URL exacte si connue, sinon lien de recherche
        spotify_url = platforms.get("spotify", {}).get("url") or \
            f'https://open.spotify.com/search/{urllib.parse.quote(title)}'
        platform_actions.append(f'<a href="{h(spotify_url)}" target="_blank" rel="noopener" class="btn btn-spotify">🎧 Spotify</a>')
        # Deezer : URL exacte si connue, sinon lien de recherche
        deezer_url = platforms.get("deezer", {}).get("url") or \
            f'https://www.deezer.com/search/{urllib.parse.quote(title)}'
        platform_actions.append(f'<a href="{h(deezer_url)}" target="_blank" rel="noopener" class="btn btn-deezer">🎵 Deezer</a>')

    _tw = twitch_officiel(data)
    if _tw:
        platform_actions.append(f'<a href="https://www.twitch.tv/{h(_tw)}" target="_blank" rel="noopener noreferrer" class="btn btn-twitch">Twitch</a>')
    actions_html = "\n      ".join(platform_actions)

    # MC block
    mc_block = ""
    mc_review_ld = ""
    if mediacritic:
        ep_num = mediacritic.get("episodeNumber") or mediacritic.get("ep") or ""
        # URL de l'analyse : supporte analyseUrl/url (absolue) ou episodeSlug
        analyse_url = mediacritic.get("analyseUrl") or mediacritic.get("url")
        if analyse_url:
            href = analyse_url.replace("https://www.mediacritic.fr", "")
        else:
            href = f"/episodes/{mediacritic.get('episodeSlug', slug)}.html"
        # Critique fusionnee : lien direct vers la fiche qui la porte (les
        # fiches Big 5, Step Back… vont vers celle des podcasts de L'Équipe).
        _pg = re.match(r"^/episodes/([^/#?]+)\.html$", href)
        if _pg and fusion.fusionne(_pg.group(1)):
            href = "/" + fusion.lien_critique(_pg.group(1))
        # Note MediaCritic (data/mc_reviews.json, clé = numéro d'épisode)
        review = MC_REVIEWS.get(str(ep_num), {})
        note_html = ""
        if review.get("note") is not None:
            note_str = str(review["note"]).replace(".", ",").replace(",0", "")
            note_html = (
                '\n  <div style="display:flex;align-items:center;gap:18px;margin-bottom:14px;">'
                f'<div style="font-family:\'Syne\',sans-serif;font-size:2.2rem;font-weight:800;line-height:1;'
                'background:linear-gradient(90deg,#e8622d,#f5a623);-webkit-background-clip:text;'
                f'-webkit-text-fill-color:transparent;white-space:nowrap;">{note_str}<span style="font-size:1rem;">/10</span></div>'
                f'<p style="color:var(--c-muted2);font-size:.9rem;line-height:1.6;font-style:italic;">{h(review.get("verdict",""))}</p>'
                "</div>"
                + ligne_publication(review, ep_num)
                + bloc_criteres(review)
            )
            # Bloc Review complete le 20/12/2026 (citabilite par les moteurs et
            # les IA) : nom, URL de la critique, date, type exact de l'oeuvre
            # (une chaine YouTube n'est pas une PodcastSeries) et lien officiel
            # deja affiche sur la fiche. Un champ inconnu est omis, jamais devine.
            # Pas d'AggregateRating ici : les notes Apple ne sont pas un avis
            # MediaCritic (elles restent sur le noeud PodcastSeries de la fiche).
            critique_url = (BASE_URL + href) if href.startswith("/fiches/") and "#critique" in href \
                else f"{BASE_URL}/fiches/{slug}.html#critique"
            oeuvre = {"@type": "CreativeWorkSeries" if content_type == "youtube" else "PodcastSeries",
                      "name": title}
            lien_officiel = lien_oeuvre(data, content_type)
            if lien_officiel:
                oeuvre["url"] = lien_officiel
            if anciens_noms(data):
                oeuvre["alternateName"] = anciens_noms(data)[0] if len(anciens_noms(data)) == 1 else anciens_noms(data)
            review_data = {
                "@context": "https://schema.org",
                "@type": "Review",
                "name": f"{title} : critique et avis MediaCritic",
                "url": critique_url,
                "itemReviewed": oeuvre,
                "reviewRating": {"@type": "Rating", "ratingValue": review["note"],
                                 "bestRating": 10, "worstRating": 0},
                "author": {"@type": "Organization", "name": "MediaCritic", "url": BASE_URL},
                "publisher": {"@type": "Organization", "name": "MediaCritic", "url": BASE_URL},
                "reviewBody": review.get("verdict", ""),
                "inLanguage": "fr",
            }
            if review.get("date"):
                review_data["datePublished"] = review["date"]
            # positiveNotes / negativeNotes : types prevus par schema.org pour
            # detailler un avis. Ajoutes seulement s'ils existent reellement.
            for cle, champ in (("points_forts", "positiveNotes"),
                               ("points_faibles", "negativeNotes")):
                if review.get(cle):
                    review_data[champ] = {
                        "@type": "ItemList",
                        "itemListElement": [
                            {"@type": "ListItem", "position": i + 1, "name": x}
                            for i, x in enumerate(review[cle])],
                    }
            mc_review_ld = ('\n  <script type="application/ld+json">'
                            + json.dumps(review_data, ensure_ascii=False) + "</script>")
        mc_block = f"""
  <div class="mc-block">
  <h2>✦ L'avis MediaCritic — Épisode {ep_num}</h2>{note_html}
  <p>{h(qui_a_analyse(review))} ont analysé <strong>{h(title)}</strong> dans l'épisode&nbsp;{ep_num} de MediaCritic. Fond, forme, intentions — le verdict complet est disponible en écoute libre.</p>
  <div style="margin-top:16px"><a href="{h(href)}" class="btn btn-mc">📖 Lire la critique {QUOI_CRITIQUE.get(slug) or ("de la chaîne YouTube" if content_type == "youtube" else "du podcast")}</a></div>
</div>
"""
        if slug in fusion.FUSION and fusion.critique(slug):
            # La critique est SUR cette page : le bouton y descend.
            mc_block = mc_block.replace(f'href="{h(href)}" class="btn btn-mc">', 'href="#critique" class="btn btn-mc">', 1)
            mc_block = re.sub(r"📖 Lire la critique [^<]*</a>", "Lire notre critique ↓</a>", mc_block, count=1)

    # Stats row
    stats_items = []
    if platforms.get("apple", {}).get("episodeCount"):
        stats_items.append(
            f'<div class="stat-item"><span class="stat-val">{platforms["apple"]["episodeCount"]}</span>'
            f'<span class="stat-lbl">épisodes</span></div>'
        )
    if platforms.get("youtube", {}).get("videoCount"):
        stats_items.append(
            f'<div class="stat-item"><span class="stat-val">{platforms["youtube"]["videoCount"]}</span>'
            f'<span class="stat-lbl">vidéos</span></div>'
        )
    if platforms.get("youtube", {}).get("subscribers"):
        # Une fiche podcast peut avoir sa chaine (L'Esprit Critique) : sans
        # cette case, ses abonnes n'apparaissaient nulle part (14/11/2026).
        n = int(platforms["youtube"]["subscribers"])
        val = (f"{n / 1e6:.1f}".replace(".", ",").replace(",0", "") + " M" if n >= 1e6
               else f"{round(n / 1000)} k" if n >= 1000 else str(n))
        stats_items.append(
            f'<div class="stat-item"><span class="stat-val">{val}</span>'
            f'<span class="stat-lbl">abonnés YouTube</span></div>'
        )
    if rating_count:
        # Format francais (« 1 472 », pas « 1,472 »), 14/11/2026.
        stats_items.append(
            f'<div class="stat-item"><span class="stat-val">{rating_count:,}</span>'.replace(",", "\u00a0")
            + '<span class="stat-lbl">notes</span></div>'
        )
    stats_html = ""
    if stats_items:
        stats_html = '\n    <div class="stats-row">' + "".join(stats_items) + "</div>"

    # Categories links
    cat_links = " · ".join(
        f'<a href="{category_href(cat)}" style="color:var(--c-orange);font-weight:600">{h(cat)}</a>'
        for cat in categories
    )
    if desirs_section(data):
        cat_links += (" · " if cat_links else "") + (
            '<a href="../categories/podcasts-erotiques.html" style="color:var(--c-orange);'
            'font-weight:600">Désirs &amp; intimité</a>')
    cats_html = f'\n    <p style="margin-top:14px;font-size:.85rem;color:var(--c-muted)">Catégories : {cat_links}</p>' if cat_links else ""

    _anciens = anciens_noms(data)
    ancien_html = ("\n      <div class=\"author mc-ancien-nom\">Anciennement "
                   + ", ".join(f"« {h(x)} »" for x in _anciens) + "</div>") if _anciens else ""
    # JSON-LD
    schema = {
        "@context": "https://schema.org",
        "@type": schema_type(content_type),
        "name": title,
        "description": desc_meta,
        "url": f"{BASE_URL}/fiches/{slug}.html",
        "image": image or f"{BASE_URL}/assets/banner.png",
        "inLanguage": data.get("langue") or "fr",
        "author": {"@type": "Person", "name": author_display},
    }
    if _anciens:
        schema["alternateName"] = _anciens if len(_anciens) > 1 else _anciens[0]
    # Note agregee de la plateforme. Condition posee par Google : la note doit
    # etre VISIBLE sur la page -- elle l'est, dans le bloc .rating-row.
    # C'est la note APPLE du podcast, pas celle de MediaCritic : la notre est
    # portee separement par le noeud Review, avec MediaCritic comme auteur.
    # Seuil de 3 avis : en dessous, une moyenne n'a aucune valeur statistique
    # et Google considere ces balisages comme trompeurs.
    _apple = platforms.get("apple") or {}
    _note, _nb = _apple.get("rating"), _apple.get("ratingCount")
    if _note and _nb and int(_nb) >= 3:
        schema["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": round(float(_note), 1),
            "ratingCount": int(_nb),
            "bestRating": 5,
            "worstRating": 1,
        }
    # Episodes visibles dans « Derniers contenus publiés » (lot 1 de la
    # refonte, item P3, 29/11/2026) : balisage PodcastEpisode, SEULEMENT pour
    # les podcasts et SEULEMENT ce que la page affiche (titre, date, et le
    # fichier audio publie par le podcasteur quand on l'a). Rien d'invente.
    if content_type == "podcast":
        _eps = episodes_ld(data.get("episodes_recents") or [])
        if _eps:
            schema["episode"] = _eps
    breadcrumb_schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MediaCritic", "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Catalogue", "item": f"{BASE_URL}/catalogue.html"},
            {"@type": "ListItem", "position": 3, "name": title, "item": f"{BASE_URL}/fiches/{slug}.html"},
        ],
    }

    # Fusion fiche + critique : la page porte notre critique (voir bloc_critique_fusion).
    fus = bool(mediacritic) and slug in fusion.FUSION and bool(fusion.critique(slug))
    episodes_html = bloc_episodes(data)
    similaires_html = bloc_personnes(data) + bloc_similaires(data)
    _cl = "" if data.get("type") == "youtube" or droits.maison(data) else ' class="mc-fiche-texte"'
    desc_html = f"<p{_cl}>{h(desc_full).replace(chr(10), '<br>')}</p>"
    # Extrait du flux officiel : il remplace nos phrases (utilisateur, 01/01/2027).
    desc_html = presentations.bloc(data) or desc_html
    # Origine declaree par les createurs (champ `origine` : texte + lien), ex.
    # une chaine dont les chansons viennent d'une serie de livres (02/12/2026).
    _o = data.get("origine") or {}
    if _o.get("texte") and str(_o.get("url", "")).startswith("https://"):
        desc_html += (chr(10) + f'<p class="mc-origine">{h(_o["texte"])} '
                      f'<a href="{h(_o["url"])}" target="_blank" rel="noopener">'
                      f'{h(_o.get("lien") or "Voir")}</a></p>')
    # ▶ d'en-tete ecrit dans la page (consolidation, 02/12/2026) : console.js
    # l'ajoutait apres coup. Masque en classique (console.css) ; clic : barre.js.
    lire_tete = (chr(10) + f'      <button type="button" class="cs-lire cs-lire-tete" data-mc-fiche="{h(slug)}">▶ Écouter</button>'
                 if ecoutable(data) else "")
    onglets_html = critique_html = apropos_id = ""
    robots_meta = "noindex, follow" if data.get("retiree") else "index, follow"
    og_image = rangs.og(slug, image or BASE_URL + '/assets/banner.png')
    if fus:
        robots_meta = "index, follow, max-image-preview:large"   # Discover (lot 3)
        og_image = rangs.og(slug, image_grande(og_hd(slug) or image) or BASE_URL + '/assets/banner.png')
        onglets_html = onglets_fusion(content_type, bool(episodes_html.strip()))
        critique_html = bloc_critique_fusion(slug, title)
        if critique_html:   # avis des auditeurs, juste apres (01/01/2027)
            critique_html += avis_auditeurs.bloc(slug, (MC_REVIEWS.get(str(fusion.critique(slug)["ep"])) or {}).get("note"))
        apropos_id = ' id="a-propos"'
        if data.get("type") == "youtube" and desc_full.strip() and not droits.maison(data):
            desc_html = ('<details class="mc-officielle"><summary>Sa présentation officielle '
                         "<span>(texte de l'émission)</span></summary>" + desc_html + "</details>")
        if episodes_html.strip():
            episodes_html = f'<div id="episodes">{episodes_html}</div>'
        similaires_html = f'<div id="decouvrir">{similaires_html}</div>'

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{h(titre_page(title, t_label, data))}</title>
  <meta name="description" content="{h(desc_meta)}" />
  <meta name="robots" content="{robots_meta}" />
  <link rel="canonical" href="{BASE_URL}/fiches/{slug}.html" />
  <link rel="icon" href="../assets/logo.png" type="image/png" />

  <meta property="og:type" content="website" />
  <meta property="og:url" content="{BASE_URL}/fiches/{slug}.html" />
  <meta property="og:title" content="{h(titre_page(title, t_label, data))}" />
  <meta property="og:description" content="{h(desc_meta)}" />
  <meta property="og:image" content="{h(og_image)}" />
  <meta property="og:site_name" content="MediaCritic" />
  <meta property="og:locale" content="fr_FR" />

  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{h(titre_page(title, t_label, data))}" />
  <meta name="twitter:description" content="{h(desc_meta)}" />
  <meta name="twitter:image" content="{h(og_image)}" />

  <script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>
  <script type="application/ld+json">{json.dumps(breadcrumb_schema, ensure_ascii=False)}</script>{mc_review_ld}

  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Syne:wght@700;800&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="../assets/fiche.css" />
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-3W2VTTEWG8"></script>
  <script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','G-3W2VTTEWG8');</script>
</head>
<body>
<nav>
  <div class="nav-left">
    <a href="../" class="nav-back">← Accueil</a>
    <span class="nav-brand">MediaCritic</span>
    <a href="../catalogue.html" class="nav-back">Annuaire</a>
    <a href="../classement.html" class="nav-back">Classement</a>
    <a href="../comparer.html" class="nav-back">Comparateur</a>
    <a href="../palmares.html" class="nav-back" style="color:var(--c-gold)">🏆 Palmarès</a>
  </div>
  <span class="nav-tag">{h(t_label)}</span>
</nav>

<div class="container">
  <div class="fiche-header">
    <div class="fiche-cover">{cover_html}</div>
    <div class="fiche-meta">
      <nav class="breadcrumb" aria-label="Fil d'Ariane">
        <a href="../">MediaCritic</a> ›
        <a href="../catalogue.html">Catalogue</a> ›
        {h(title)}
      </nav>
      <div class="badges">{badges_html}</div>{dujour_html}
      <h1>{h(title)}</h1>
      <div class="author">par {h(author_display)}</div>{ancien_html}
      {rating_html}
      <div class="actions">{actions_html}</div>{lire_tete}
    </div>
  </div>
{mc_block}{onglets_html}
{rangs.bloc(slug)}
{bloc_avertissement(data)}{critique_html}  <div class="card"{apropos_id}>
    <h2>À propos de {h(title)}</h2>
    {desc_html}{stats_html}{cats_html}
  </div>

{episodes_html}
{_presse}{similaires_html}
{bloc_partage(data)}
{bloc_badge(data)}
  <div class="card">
    <h2>📻 MediaCritic, c'est quoi ?</h2>
    <p>MediaCritic est le podcast francophone indépendant qui analyse et critique des podcasts, émissions et chaînes YouTube. Chaque semaine, Alex et Lolo décortiquent un média avec méthode, passion et humour.</p>
    <div style="margin-top:14px;display:flex;gap:10px;flex-wrap:wrap">
      <a href="../catalogue.html" class="btn btn-mc">← Retour au catalogue</a>
    </div>
  </div>
</div>

<footer>
  <p>© {date.today().year} <a href="../">MediaCritic</a> — <a href="../mentions-legales.html">Mentions légales</a> — <a href="mailto:mediacriticinc@gmail.com">mediacriticinc@gmail.com</a></p>
</footer>
<!-- Bouton « Partager » en tete de page. Composant autonome : il lit
     document.title et location.href, donc rien a regenerer quand un
     titre change. Voir assets/partage.js. -->
<script defer src="/assets/partage.js"></script>
</body>
</html>"""
    html = statuts.poser(html, data)
    # Charte : en-tete et pied de page uniques, feuille mc.css (scripts/charte.py).
    html, _ = charte_appliquer(html, "annuaire", "b")
    return html


LIEN_FICHE = re.compile(r'href="([a-z0-9-]+\.html)')


# Fiches retirées (16/12/2026, décision de l'utilisateur) : champ `retiree`
# {date, raison} dans data/content. Émission disparue ou chaîne fantôme, sans
# rien à lire. La page reste en ligne (aucun lien cassé) mais en noindex, et
# sort de l'annuaire, des recommandations et du sitemap. Réversible : retirer
# le champ. Rempli par main().
RETIREES = set()


_FAQ = {"lu": False, "d": {}}


def bloc_faq(slug, ep):
    """Mini-FAQ visible apres « Ce que MediaCritic en a pense » (20/12/2026,
    validee par l'utilisateur). Source : manifests/faq-critiques.json, reponses
    tirees de la critique seule ; la reponse « auto » (note) est calculee ici
    depuis mc_reviews. Pas de JSON-LD FAQPage (decision de l'utilisateur)."""
    if not _FAQ["lu"]:
        _FAQ["lu"] = True
        try:
            _FAQ["d"] = json.loads((ROOT / "manifests" / "faq-critiques.json")
                                   .read_text(encoding="utf-8")).get("critiques") or {}
        except (OSError, ValueError):
            _FAQ["d"] = {}
    e = _FAQ["d"].get(slug)
    if not e or e.get("episode") != ep:
        return ""
    rev = MC_REVIEWS.get(str(ep)) or {}
    corps = []
    for f in e.get("faq") or []:
        q, r = (f.get("q") or "").strip(), (f.get("r") or "").strip()
        if r == "auto":
            if rev.get("note") is None:
                continue
            note = f"{rev['note']:g}".replace(".", ",")
            r = f"MediaCritic lui donne {note}/10, dans l'épisode {ep} de son podcast"
            d = rev.get("date") or ""
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
                a_, m_, j_ = d.split("-")
                r += f", publié le {'1er' if j_ == '01' else int(j_)} {MOIS_FR[int(m_) - 1]} {a_}"
            r += "."
        if q and r:
            corps.append(f"<h4>{h(q)}</h4><p>{h(r)}</p>")
    if not corps:
        return ""
    return ('\n    <div class="mc-crit-bloc mc-faq" id="questions"><h3>Questions fréquentes</h3>'
            + "".join(corps) + "</div>")


def needs_update(json_path, html_path):
    """Return True if HTML doesn't exist or JSON is newer than HTML."""
    if os.environ.get("MC_FORCE_REGEN") == "1":
        return True
    # Fiches fusionnees : leur contenu depend aussi de data/critiques et de
    # data/mc_reviews (critique precedente/suivante). Toujours rendues ; elles ne
    # sont reecrites que si le resultat differe (comparaison dans main()).
    if html_path.stem in fusion.FUSION:
        return True
    if not html_path.exists():
        return True
    json_mtime = json_path.stat().st_mtime
    html_mtime = html_path.stat().st_mtime
    if json_mtime > html_mtime:
        return True
    # Fiche qui porte un avis MediaCritic (Review) : a refaire quand
    # data/mc_reviews.json change (date, verdict, note), 20/12/2026. Sans ca,
    # Big 5 ou Step Back gardaient un ancien bloc Review.
    _rev = ROOT / "data" / "mc_reviews.json"
    if _rev.exists() and _rev.stat().st_mtime > html_mtime \
            and '"@type": "Review"' in html_path.read_text(encoding="utf-8"):
        return True
    # 16/12/2026 : le refresh ne reecrit plus tout le catalogue. Une fiche qui
    # renvoie vers une fiche supprimee depuis doit quand meme etre refaite.
    return any(not (html_path.parent / lien).exists() or Path(lien).stem in RETIREES
               for lien in set(LIEN_FICHE.findall(html_path.read_text(encoding="utf-8"))))


MOIS_FR = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre")


def qui_a_analyse(review):
    """« Lolo et Gaëlle » : les voix reelles de l'episode (20/12/2026). Avant,
    la phrase disait toujours « Alex, Lolo et leurs invité·e·s », faux pour
    les episodes sans l'un des deux."""
    voix = [v for v in (review.get("voix") or []) if v]
    if len(voix) < 2:
        return "Alex, Lolo et leurs invité·e·s"
    return ", ".join(voix[:-1]) + " et " + voix[-1]


def ligne_publication(review, ep_num):
    """« Critique publiée le 20 décembre 2026 · Épisode 59 · par Lolo et
    Gaëlle », sous la note (20/12/2026). Chaque morceau inconnu est omis."""
    morceaux = []
    d = review.get("date") or ""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        a, m, j = d.split("-")
        jour = "1er" if j == "01" else str(int(j))
        morceaux.append(f'Critique publiée le <time datetime="{d}">{jour} {MOIS_FR[int(m) - 1]} {a}</time>')
    if ep_num:
        morceaux.append(f"Épisode {h(str(ep_num))}")
    voix = [v for v in (review.get("voix") or []) if v]
    if voix:
        noms = voix[0] if len(voix) == 1 else ", ".join(voix[:-1]) + " et " + voix[-1]
        morceaux.append("par " + h(noms))
    if not morceaux:
        return ""
    return ('\n  <p class="mc-crit-meta" style="color:var(--c-muted2);font-size:.82rem;margin:-6px 0 14px;">'
            + " · ".join(morceaux) + "</p>")


def lien_oeuvre(data, content_type):
    """Lien officiel de l'oeuvre critiquee, parmi ceux que la fiche affiche
    deja : site officiel, sinon la chaine pour YouTube, sinon la plateforme
    d'ecoute principale. Parametres de suivi d'Apple (?uo=) retires."""
    pl = data.get("platforms") or {}
    ordre = ("web", "youtube", "apple", "spotify", "deezer") if content_type == "youtube" \
        else ("web", "apple", "spotify", "deezer", "youtube")
    for cle in ordre:
        u = (pl.get(cle) or {}).get("url") if isinstance(pl.get(cle), dict) else None
        if u and u.startswith("https://"):
            return re.sub(r"[?&]uo=\d+$", "", u)
    return None


def cle_fichier_desc(cle):
    """Nom du fichier de descriptions d'une cle de section. Meme regle que
    MCMoteur.fichierDesc (assets/moteur-recherche.js) : « true crime » ->
    « true-crime »."""
    t = str(cle or "").lower().replace("œ", "oe").replace("æ", "ae")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", t).strip().replace(" ", "-")


def texte_recherche(d):
    """Texte cherche par le moteur au-dela du titre : le notre et les titres des
    derniers episodes, deja affiches sur la fiche (23/12/2026 : plus jamais la
    presentation de l'editeur)."""
    if d.get("type") == "youtube":        # presentation YouTube : inchangee
        t = d.get("description") or ""
        return re.sub(r"\s+", " ", t).strip() if len(t) > 80 else ""
    t = [droits.maison(d)] + [str(e.get("titre") or "") for e in d.get("episodes_recents") or [] if isinstance(e, dict)]
    return re.sub(r"\s+", " ", " · ".join(x for x in t if x)).strip()


def ecrire_descriptions(all_data, catalog):
    """data/desc/<cle>.json = {slug: description complete}, une par section
    (categorie, « desirs », « mc »), 20/12/2026. Le catalogue ne garde que 80
    caracteres de chaque description : la recherche faite DANS une section
    charge ce fichier pour chercher dans le texte entier (assets/recherche.js).
    Pas de fichier pour « Independants » ni pour un type : ce serait presque
    tout l'annuaire (1,8 Mo compresses). Un fichier n'est reecrit que si son
    contenu change ; ceux d'une cle disparue sont retires."""
    dossier = ROOT / "data" / "desc"
    dossier.mkdir(exist_ok=True)
    au_catalogue = {c["slug"]: c for c in catalog}
    par_cle = {}
    for d in all_data:
        sl = d.get("slug")
        c = au_catalogue.get(sl)
        if not c:
            continue
        texte = texte_recherche(d)
        if not texte:
            continue
        cles = list(c.get("categories") or [])
        if c.get("desirs"):
            cles.append("desirs")
        if c.get("hasMediacritic"):
            cles.append("mc")
        for k in {cle_fichier_desc(x) for x in cles}:
            if k:
                par_cle.setdefault(k, {})[sl] = texte
    ecrits = 0
    for k, textes in par_cle.items():
        sortie = dossier / f"{k}.json"
        contenu = json.dumps(dict(sorted(textes.items())), ensure_ascii=False, separators=(",", ":")) + "\n"
        if not sortie.exists() or sortie.read_text(encoding="utf-8") != contenu:
            sortie.write_text(contenu, encoding="utf-8", newline="\n")
            ecrits += 1
    for p in dossier.glob("*.json"):
        if p.stem not in par_cle:
            p.unlink()
    print(f"  data/desc : {len(par_cle)} sections, {ecrits} fichier(s) reecrit(s)")


# Mots ignores par l'index des descriptions (meme liste que IGNORES dans
# assets/moteur-recherche.js : controle dans ci_validate.py).
MOTS_IGNORES = set("""alors apres au aussi autour autre autres aux avant avec avez avoir bien car ce cela ces cet cette ceux chaque chez com comme comment dans de depuis des donc du elle elles en encore entre es est et ete etre eux facon fait faire fois hebergeur html http https ici il ils informations je la le les leur leurs lui ma mais meme mes moi moins mon ne ni nos notre nous on ont ou par pas peu peut plus podcast podcasts pour pourquoi qu quand que quel quelle qui quoi sa sans se ses si son sont sous sur ta te tes toi ton tous tout toute toutes travers tres tu un une vers via voici vos votre vous www""".split())


def norm_recherche(s):
    """Meme normalisation que norm() d'assets/moteur-recherche.js."""
    t = str(s or "").lower().replace("œ", "oe").replace("æ", "ae")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def empreinte_slug(slug):
    """FNV-1a 32 bits en base 36, 7 signes : identique a empreinte() du moteur."""
    n = 0x811C9DC5
    for o in slug.encode("ascii", "ignore"):
        n = ((n ^ o) * 0x01000193) & 0xFFFFFFFF
    s = ""
    for _ in range(7):
        n, r = divmod(n, 36)
        s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
    return s


def ecrire_mots(all_data, catalog):
    """data/mots/<2 lettres>.json = {mot: empreintes de slugs collees} pour les
    mots des descriptions absents des 80 caracteres du catalogue (21/12/2026).
    La recherche dans tout l'annuaire ne telecharge que le fichier du mot tape,
    au lieu des 1,9 Mo de toutes les descriptions. Pas de texte ici, des mots."""
    dossier = ROOT / "data" / "mots"
    dossier.mkdir(exist_ok=True)
    au_catalogue = {c["slug"]: c for c in catalog}
    par_cle = {}
    for d in all_data:
        c = au_catalogue.get(d.get("slug"))
        texte = texte_recherche(d)
        if not c or not texte:
            continue
        # Adresses et mention de l'hebergeur : ni l'une ni l'autre ne decrit l'emission.
        texte = re.sub(r"https?://\S+|www\.\S+", " ", texte)
        texte = re.sub(r"(?:H[ée]berg[ée]|Hosted|Distribu[ée])[^.]{0,30}(?:par|by|on) .{0,40}?\. ?(?:Visitez|Visit|See) .{0,140}?(?:informations|information)\.?", " ", texte)
        e = empreinte_slug(d["slug"])
        for m in set(norm_recherche(texte).split()) - set(norm_recherche(c.get("description")).split()):
            if 2 <= len(m) <= 24 and m not in MOTS_IGNORES:
                par_cle.setdefault(m[:2], {}).setdefault(m, []).append(e)
    ecrits = 0
    for k, mots in par_cle.items():
        sortie = dossier / f"{k}.json"
        contenu = json.dumps({m: "".join(sorted(v)) for m, v in sorted(mots.items())}, separators=(",", ":")) + "\n"
        if not sortie.exists() or sortie.read_text(encoding="utf-8") != contenu:
            sortie.write_text(contenu, encoding="utf-8", newline="\n")
            ecrits += 1
    for p in dossier.glob("*.json"):
        if p.stem not in par_cle:
            p.unlink()
    print(f"  data/mots : {len(par_cle)} fichiers, {ecrits} reecrit(s)")


def update_catalog(all_data):
    catalog = []
    for d in sorted(all_data, key=lambda x: x.get("slug", "")):
        catalog.append({
            "slug":           d.get("slug"),
            "title":          d.get("title"),
            "author":         d.get("author", ""),
            "type":           d.get("type"),
            "categories":     d.get("categories", []),
            "image":          d.get("image"),
            # « tags » retire du catalogue : duplique « categories » et n'est
            # lu par AUCUN consommateur. Description tronquee a 80 caracteres :
            # elle ne sert qu'a la recherche Fuse (poids 0,1) et n'est jamais
            # affichee. Mesure sur 11 requetes : premier resultat identique,
            # recouvrement du top 10 de 9 a 10 sur 10.
            # Gain : 5,22 Mo -> 4,21 Mo (-19 %) sur la page d'accueil.
            # Anciens noms en tete : la recherche les retrouve (20/12/2026).
            "description":    (" ".join(anciens_noms(d) + [droits.extrait(d)]))[:80 + sum(len(x) + 1 for x in anciens_noms(d))],
            "hasMediacritic": bool(d.get("mediacritic")),
            "mcEpisode":      (d.get("mediacritic") or {}).get("episodeNumber") or (d.get("mediacritic") or {}).get("ep"),
            "mcNote":         MC_REVIEWS.get(str((d.get("mediacritic") or {}).get("episodeNumber") or (d.get("mediacritic") or {}).get("ep")), {}).get("note"),
            "rating":         d.get("platforms", {}).get("apple", {}).get("rating"),
            "ratingCount":    d.get("platforms", {}).get("apple", {}).get("ratingCount"),
            # Date d'AJOUT (tri « Date » de l'accueil). Lisait updatedAt : le
            # refresh faisait passer ~6 500 contenus pour des nouveautes
            # (16/12/2026). Vide = collecte de mai 2026, d'avant ce champ.
            "addedAt":        d.get("addedAt") or "",
            "subscribers":    d.get("platforms", {}).get("youtube", {}).get("subscribers"),
        })
        # Champ present seulement s'il est vrai : 5 800 entrees sur 9 500,
        # inutile d'alourdir les autres. Lu par les vignettes (label + filtre).
        if est_independant(d):
            catalog[-1]["independant"] = True
        if d.get("langue"):      # langue reelle si ce n'est pas le francais (24/12/2026)
            catalog[-1]["langue"] = d["langue"]
        if twitch_officiel(d):   # filtre « Sur Twitch » de l'annuaire (14/12/2026)
            catalog[-1]["twitch"] = True
        if desirs_section(d):   # page categories/podcasts-erotiques.html
            catalog[-1]["desirs"] = desirs_section(d)
        _st, _j = statuts.statut(d)   # ruban des vignettes + filtre « Statut » (21/12/2026)
        if _st:
            catalog[-1]["statut"] = _st
            if _st == "inactif":
                catalog[-1]["depuis"] = _j.year
    with open(CATALOG, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, separators=(",", ":"))
    print(f"  catalog.json → {len(catalog)} entrées")
    ecrire_descriptions(all_data, catalog)
    ecrire_mots(all_data, catalog)

    # catalog-lite.json : charge en premier par l'accueil (perf mobile), dans
    # l'ordre d'affichage. La regle est dans ordre_accueil.py, nulle part ailleurs.
    lite = ordre_accueil.ordonner(
        catalog, episodes_accueil(),
        {d["slug"] for d in all_data if d.get("avertissement")})
    with open(CATALOG.with_name("catalog-lite.json"), "w", encoding="utf-8") as f:
        json.dump(lite, f, ensure_ascii=False, separators=(",", ":"))
    print(f"  catalog-lite.json → {len(lite)} entrées")
    precharger_accueil(lite)
    # Delegue a sync_compteurs : ce fichier avait sa PROPRE copie de la
    # logique (update_counters), qui ecrivait l'arrondi dans
    # numberOfItems la ou les donnees structurees veulent le compte
    # exact. Selon le script lance en dernier, le site servait 8 600
    # ou 8 613. Une seule implementation desormais.
    from sync_compteurs import appliquer
    appliquer()


def update_sitemap(slugs, modifies=None):
    """`modifies` : slugs dont la page HTML a reellement change lors de ce
    passage. Leur <lastmod> est rafraichi ; celui des autres ne bouge pas.

    Avant, le lastmod etait fige a la date de CREATION de l'URL : 1 296 fiches
    annonçaient le 03/05 alors qu'elles avaient change depuis (nav, partage,
    Top 10, notes). A l'inverse, le caler sur `updatedAt` l'aurait fait bouger
    pour 5 672 fiches par nuit sur de simples variations de compteurs d'avis --
    un signal que Google finit par ignorer quand il le juge peu fiable.
    Se fier au HTML reellement reecrit est le seul critere honnete."""
    today_str = date.today().isoformat()
    existing_urls = set()

    if SITEMAP.exists():
        try:
            tree = ET.parse(SITEMAP)
            root = tree.getroot()
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            for url_el in root.findall("sm:url", ns):
                loc_el = url_el.find("sm:loc", ns)
                if loc_el is not None:
                    existing_urls.add(loc_el.text)
        except ET.ParseError:
            # Sitemap malformé (ex. marqueurs de conflit git) : on récupère
            # quand même les <loc> via regex pour ne PAS tout ré-ajouter en double.
            import re as _re
            raw = SITEMAP.read_text(encoding="utf-8")
            existing_urls.update(_re.findall(r"<loc>([^<]+)</loc>", raw))

    # Purge des URLs devenues mortes. Ce generateur n'ajoutait jamais que des
    # URLs : les fiches supprimees (blocklist, purge linguistique) laissaient
    # leur <loc> derriere elles, et Google recoltait des 404. Toute URL locale
    # dont le fichier n'existe plus est retiree.
    if SITEMAP.exists():
        raw = SITEMAP.read_text(encoding="utf-8")
        gardees, retirees = [], 0
        for ligne in raw.splitlines(keepends=True):
            m = re.search(r"<loc>" + re.escape(BASE_URL) + r"/([^<]*)</loc>", ligne)
            if m and m.group(1) and (not (ROOT / m.group(1)).exists() or (
                    m.group(1).startswith("fiches/") and m.group(1)[7:-5] in RETIREES)):
                retirees += 1
                existing_urls.discard(f"{BASE_URL}/{m.group(1)}")
                continue
            gardees.append(ligne)
        if retirees:
            SITEMAP.write_text("".join(gardees), encoding="utf-8")
            print(f"  sitemap.xml → {retirees} URL(s) morte(s) ou retirée(s)")

    if modifies:
        raw = SITEMAP.read_text(encoding="utf-8") if SITEMAP.exists() else ""
        if raw:
            n = 0
            for slug in modifies:
                url = f"{BASE_URL}/fiches/{slug}.html"
                motif = re.compile(r"(<loc>" + re.escape(url) + r"</loc><lastmod>)[^<]*")
                raw, k = motif.subn(lambda m: m.group(1) + today_str, raw)
                n += k
            if n:
                SITEMAP.write_text(raw, encoding="utf-8")
                print(f"  sitemap.xml → {n} lastmod rafraîchi(s)")

    new_urls = []
    for slug in slugs:
        fiche_url = f"{BASE_URL}/fiches/{slug}.html"
        if fiche_url not in existing_urls:
            new_urls.append(fiche_url)

    if not new_urls:
        return

    # Append new URLs to sitemap
    if SITEMAP.exists():
        content = SITEMAP.read_text(encoding="utf-8")
        # Insert before </urlset>
        insertions = ""
        for url in new_urls:
            insertions += f'  <url><loc>{url}</loc><lastmod>{today_str}</lastmod><changefreq>monthly</changefreq><priority>0.7</priority></url>\n'
        content = content.replace("</urlset>", insertions + "</urlset>")
        SITEMAP.write_text(content, encoding="utf-8")
    else:
        lines = ['<?xml version="1.0" encoding="UTF-8"?>\n',
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n']
        for url in new_urls:
            lines.append(f'  <url><loc>{url}</loc><lastmod>{today_str}</lastmod><changefreq>monthly</changefreq><priority>0.7</priority></url>\n')
        lines.append("</urlset>\n")
        SITEMAP.write_text("".join(lines), encoding="utf-8")

    print(f"  sitemap.xml → {len(new_urls)} nouvelle(s) URL(s) ajoutée(s)")


# ─── Index « rien a ecouter » (refonte, lot 2) ─────────────────────────────────
# Le bouton ▶ ne doit pas s'afficher sur une emission dont on ne peut rien lire
# (decision de l'utilisateur, 28/11/2026). Meme regle que depuisFiche() dans
# assets/liste.js : un episode recent avec audio https ou video YouTube, une
# video, ou a defaut un trackId Apple (episode cherche au clic). On publie la
# liste COURTE (les emissions sans rien, ~150 sur ~10 900, quelques Ko) plutot
# que celle des lisibles. FR et international, puisque les fiches des deux
# catalogues portent le bouton.
_RE_AUDIO = re.compile(r"^https://")
_RE_VIDEO = re.compile(r"^[\w-]{11}$")


def lisible(data):
    for e in data.get("episodes_recents") or []:
        if isinstance(e, dict) and (_RE_AUDIO.match(e.get("audio") or "") or _RE_VIDEO.match(e.get("video") or "")):
            return True
    for v in data.get("videos") or []:
        if isinstance(v, dict) and _RE_VIDEO.match(v.get("video") or ""):
            return True
    return bool(((data.get("platforms") or {}).get("apple") or {}).get("trackId"))


# Emissions dont Apple ne renvoie aucun episode (scripts/verifier_ecoute.py,
# 08/12/2026) : pour elles, le trackId seul ne suffit pas, le ▶ ne lirait rien.
try:
    _SANS_APPLE = set(json.loads((ROOT / "data" / "_apple_sans_episodes.json").read_text(encoding="utf-8")))
except (OSError, json.JSONDecodeError):
    _SANS_APPLE = set()


def ecoutable(data):
    """Le ▶ lira quelque chose : episode recent, video, ou episodes chez Apple."""
    if data.get("slug") in _SANS_APPLE:
        return lisible({k: v for k, v in data.items() if k != "platforms"})
    return lisible(data)


def ecrire_non_lisibles():
    non = set()
    for dossier in (DATA_DIR, ROOT / "data" / "content_intl"):
        for p in dossier.glob("*.json"):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            if isinstance(d, dict) and d.get("slug") and not ecoutable(d):
                non.add(d["slug"])
    sortie = ROOT / "data" / "non-lisible.json"
    texte = json.dumps(sorted(non), ensure_ascii=False, separators=(",", ":")) + "\n"
    if not sortie.exists() or sortie.read_text(encoding="utf-8") != texte:
        sortie.write_text(texte, encoding="utf-8", newline="\n")
        print(f"  data/non-lisible.json : {len(non)} emissions sans rien a ecouter")


# ─── Main ──────────────────────────────────────────────────────────────────────

def main():
    exclusions.purger(DATA_DIR)
    droits.normaliser_dossier(DATA_DIR)
    langue_reelle.passer(DATA_DIR)
    json_files = sorted(DATA_DIR.glob("*.json"))
    if not json_files:
        print("Aucun fichier JSON trouvé dans data/content/")
        return

    # CSS partagé des fiches (externe : mis en cache par le navigateur,
    # au lieu d'être dupliqué inline dans chaque fiche)
    css_path = ROOT / "assets" / "fiche.css"
    if not css_path.exists() or css_path.read_text(encoding="utf-8") != CSS_BLOCK:
        css_path.write_text(CSS_BLOCK, encoding="utf-8")
        print("  assets/fiche.css mis à jour")

    generated = 0
    skipped = 0
    updated = 0
    all_data = []
    a_rendre = []
    processed_slugs = []

    for json_path in json_files:
        try:
            with open(json_path, encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            print(f"  ⚠ Erreur lecture {json_path.name}: {e}")
            continue

        slug = data.get("slug")
        if not slug:
            continue

        # Slug blackliste : supprimer le JSON et ignorer
        if slug in BLOCKLIST:
            json_path.unlink(missing_ok=True)
            fiche = FICHES_DIR / f"{slug}.html"
            fiche.unlink(missing_ok=True)
            continue

        if data.get("retiree"):
            RETIREES.add(slug)
        else:
            all_data.append(data)
            processed_slugs.append(slug)
        a_rendre.append((json_path, data))

    # Le bloc « similaires » a besoin de TOUT le corpus : impossible de rendre
    # une fiche avant d'avoir lu les autres. D'ou ces deux passes.
    construire_index(all_data)
    preparer_liens_verbatim(all_data)
    liens_episodes.construire(all_data)   # « Aussi chez » : index des noms communs
    # Descriptions partagees par plusieurs fiches (voir render_fiche).
    _vues = {}
    for _d in all_data:
        _desc = droits.extrait(_d).strip()
        if _desc and note_mc(_d) is None:
            _m = couper(_desc.replace('"', "'"), 160)
            _vues[_m] = _vues.get(_m, 0) + 1
    DESC_PARTAGEES.clear()
    DESC_PARTAGEES.update(m for m, n in _vues.items() if n > 1)
    slugs_modifies = set()
    for json_path, data in a_rendre:
        html_path = FICHES_DIR / f"{data['slug']}.html"
        if not needs_update(json_path, html_path):
            skipped += 1
            continue
        html = render_fiche(data)
        existed = html_path.exists()
        # On compare avant d'ecrire : `needs_update` se fie aux dates de
        # fichiers, donc un simple `touch` du JSON declenchait une reecriture
        # a contenu identique. Le sitemap ne doit pas s'en emouvoir.
        ancien = html_path.read_text(encoding="utf-8") if existed else None
        if ancien == html:
            skipped += 1
            continue
        html_path.write_text(html, encoding="utf-8")
        # Un ecart qui ne porte QUE sur des espaces ne change rien pour un
        # lecteur ni pour un moteur. On ecrit pour converger, mais on ne
        # touche pas au lastmod : une ligne blanche en trop avait fait
        # rafraichir 6 496 URLs du sitemap sans qu'aucun contenu ne bouge.
        if ancien is None or " ".join(ancien.split()) != " ".join(html.split()):
            slugs_modifies.add(data["slug"])
        if existed:
            updated += 1
        else:
            generated += 1

    print(f"Generated: {generated}, Skipped: {skipped}, Updated: {updated}")

    # Le statut depend de la date du jour : fiches non regenerees comprises.
    statuts.poser_partout(all_data, FICHES_DIR)

    # Update catalog.json
    update_catalog(all_data)

    ecrire_non_lisibles()

    # Update sitemap.xml
    update_sitemap(processed_slugs, slugs_modifies)

    print("\n✅ Terminé.")


if __name__ == "__main__":
    main()
