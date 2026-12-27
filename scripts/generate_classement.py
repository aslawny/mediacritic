#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Genere classement.html : les classements MediaCritic.

Quatre classements, chacun repondant a une question differente. Aucun n'est
fabrique : tous reposent sur des donnees reellement presentes.

  1. Les mieux notes      note Apple, moyenne bayesienne, PLANCHER 50 avis (500 avant le 22/11/2026)
  2. Les plus populaires  volume d'avis Apple
  3. Top chaines YouTube  abonnes
  4. Les pepites          notes MediaCritic

Pourquoi un plancher de 500 avis sur le classement qualite : un tri par
moyenne brute placait en tete des podcasts a 5,0 sur 300 avis -- HelloSolos,
Investir avec Xavier -- pendant que Les Grosses Tetes et Affaires sensibles
disparaissaient. Un classement que personne en France ne trouverait credible,
donc contre-productif. La moyenne bayesienne seule ne corrigeait pas assez :
il fallait un seuil de notoriete. Avec 500 avis, 351 podcasts restent
eligibles et le haut du classement devient defendable.

« Ça monte » (19/12/2026) : hausses sur 30 jours tirees de data/history
(releve nocturne depuis le 24/08/2026, scripts/snapshot_metrics.py).

Usage : python scripts/generate_classement.py
"""
import html
import json
import re
import subprocess
from datetime import date
from pathlib import Path

import sys as _sys_charte
_sys_charte.path.insert(0, str(Path(__file__).parent))
from charte import src_vignette, appliquer as charte_appliquer  # noqa: E402  en-tete/pied uniques
import reponses  # noqa: E402

ROOT = Path(__file__).parent.parent
BASE = "https://www.mediacritic.fr"
GA = "G-3W2VTTEWG8"
# 22/11/2026 (decision de l'utilisateur) : 50 avis, comme les categories et
# le guide des independants ; M_BAYES garde le poids des notes sur peu d'avis.
PLANCHER_AVIS = 50
M_BAYES = 500


def h(s):
    return html.escape(str(s or ""), quote=True)


def _css():
    """CSS repris d'une page categorie : meme identite visuelle, zero
    duplication de maintenance."""
    src = subprocess.run(["git", "show", "HEAD:categories/gaming.html"],
                         cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8").stdout
    m = re.search(r"<style>.*?</style>", src, re.DOTALL)
    return m.group(0) if m else "<style></style>"


def _nombre(n):
    return f"{int(n):,}".replace(",", " ")


def ligne(rang, item, valeur, legende):
    slug = item.get("slug")
    img = item.get("image")
    if img:
        vign = f'<img {src_vignette(img)} alt="{h(item.get("title"))}" loading="lazy" />'
    else:
        ini = "".join(w[0].upper() for w in (item.get("title") or "?").split()[:2])
        vign = f'<span class="cl-ph">{h(ini)}</span>'
    badge = ""
    if item.get("mcNote"):
        note = str(item["mcNote"]).replace(".", ",")
        badge = f'<span class="cl-mc">★ {h(note)}/10</span>'
    return (
        f'<li class="cl-item"><span class="cl-rang">{rang}</span>'
        f'<a class="cl-lien" href="fiches/{h(slug)}.html">'
        f'<span class="cl-cover">{vign}</span>'
        f'<span class="cl-txt"><span class="cl-titre">{h(item.get("title"))}</span>'
        f'<span class="cl-auteur">{h((item.get("author") or "")[:40])}</span></span></a>'
        f'<span class="cl-val">{valeur}<span class="cl-leg">{legende(item) if callable(legende) else legende}</span></span></li>')


def section(cle, titre, chapo, items, valeur, legende):
    if not items:
        return "", None
    lignes = "".join(ligne(i + 1, x, valeur(x), legende) for i, x in enumerate(items))
    bloc = (f'<section class="cl-section" id="{cle}">'
            f'<h2>{h(titre)}</h2><p class="cl-chapo">{h(chapo)}</p>'
            f'<ol class="cl-list">{lignes}</ol></section>')
    ld = {"@type": "ItemList", "name": titre, "numberOfItems": len(items),
          "itemListElement": [
              {"@type": "ListItem", "position": i + 1,
               "url": f'{BASE}/fiches/{x["slug"]}.html', "name": x.get("title")}
              for i, x in enumerate(items[:30])]}
    return bloc, ld


FENETRE_MONTE = 30        # jours
MONTE_MINI_AVIS = 100     # avis au debut de la fenetre (en dessous, +3 avis = +10 %)
MONTE_MINI_GAIN = 10      # avis gagnes au minimum
MONTE_MINI_SUBS = 10000   # abonnes au debut de la fenetre
MONTE_MAX_SUBS = 100      # % : au-dela, saut de collecte (chaine confondue), pas une hausse


def ca_monte(cat, aujourdhui=None):
    """« Ça monte » (19/12/2026) : les plus fortes hausses relatives sur
    FENETRE_MONTE jours, d'apres data/history (releve nocturne depuis le
    24/08/2026, voir snapshot_metrics.py). Valeur de depart = dernier releve
    connu AU debut de la fenetre (seuls les changements sont ecrits).
    Exclus : fiches retirees ou sous avertissement (pas de promotion), contenus
    hors catalogue francophone. Aucune donnee inventee : listes vides sinon."""
    from datetime import timedelta
    aujourdhui = aujourdhui or date.today()
    debut = (aujourdhui - timedelta(days=FENETRE_MONTE)).isoformat()
    hist = {}
    for f in sorted((ROOT / "data" / "history").glob("*.json")):
        try:
            m = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for slug, js in m.items():
            for j, v in js.items():
                hist.setdefault(slug, {})[f"{f.stem}-{j}"] = v
    if not hist or min(d for v in hist.values() for d in v) > debut:
        return [], []           # historique plus court que la fenetre
    par_slug = {x["slug"]: x for x in cat}
    pods, yt = [], []
    for slug, v in hist.items():
        x = par_slug.get(slug)
        if not x:
            continue
        dates = sorted(v)
        avant = [d for d in dates if d <= debut]
        if not avant:
            continue                # entre dans l'annuaire pendant la fenetre
        a, b = v[avant[-1]], v[dates[-1]]
        try:
            c = json.loads((ROOT / "data" / "content" / f"{slug}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if c.get("retiree") or c.get("avertissement"):
            continue
        if x.get("type") == "youtube":
            if a[1] >= MONTE_MINI_SUBS and b[1] > a[1]:
                pc = (b[1] - a[1]) * 100 / a[1]
                if pc <= MONTE_MAX_SUBS:
                    yt.append(dict(x, _avant=a[1], _apres=b[1], _pc=pc, _gain=b[1] - a[1]))
        elif a[0] >= MONTE_MINI_AVIS and b[0] - a[0] >= MONTE_MINI_GAIN:
            pods.append(dict(x, _avant=a[0], _apres=b[0], _pc=(b[0] - a[0]) * 100 / a[0]))
    tri = lambda l: sorted(l, key=lambda x: (-x["_pc"], -x["_apres"]))[:10]
    # YouTube arrondit les abonnes (3 chiffres) : un pourcentage sur une petite
    # chaine serait du bruit d'arrondi. Les chaines se classent au gain brut.
    yt = sorted(yt, key=lambda x: -x["_gain"])[:10]
    return tri(pods), (yt if len(yt) >= 5 else [])


def _pc(x):
    return "+" + f'{x["_pc"]:.0f}' + " %" if x["_pc"] >= 1 else "+" + f'{x["_pc"]:.1f}'.replace(".", ",") + " %"


TEASER_N = 3
# 27/12/2026 : trois grandes touches (jaquette, nom entier, hausse) au lieu de
# liens de 17 px de haut, illisibles et impossibles a viser au doigt.
TEASER_CSS = (".mcm{max-width:1200px;margin:0 auto;padding:14px clamp(16px,4vw,48px) 0;box-sizing:border-box}"
              ".mcm-h{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:8px}"
              ".mcm-t{font-weight:700;font-size:1rem;color:var(--c-text,inherit);margin:0}"
              ".mcm-plus{display:inline-flex;align-items:center;min-height:44px;font-weight:700;font-size:.85rem;color:var(--c-orange,inherit);white-space:nowrap}"
              ".mcm ul{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}"
              ".mcm li a{display:flex;align-items:center;gap:12px;min-height:64px;padding:8px 12px 8px 8px;border-radius:10px;"
              "background:var(--cs-touche,var(--c-glass));border:1px solid var(--c-border2);box-shadow:var(--cs-touche-ombre,none);"
              "color:var(--c-text,inherit);text-decoration:none}"
              ".mcm li a:hover{border-color:var(--c-orange)}.mcm li a:active{transform:translateY(2px)}"
              ".mcm li img{width:48px;height:48px;border-radius:6px;object-fit:cover;flex:none}"
              ".mcm-n{flex:1;min-width:0;font-weight:700;font-size:.95rem;line-height:1.25;overflow-wrap:anywhere}"
              ".mcm-p{flex:none;text-align:right;line-height:1.15}.mcm-p b{display:block;font-size:1.05rem;color:#157a41}"
              ".mcm-p small{font-size:.75rem;color:var(--c-muted)}html.cs-sombre .mcm-p b{color:#4cd58a}"
              ".mcm.cs-dans-grille{grid-column:1/-1;padding:6px 0 10px;width:100%}"
              "@media(max-width:760px){.mcm ul{grid-template-columns:1fr;gap:8px}}")


def _vignette(u):
    """Petite jaquette : meme regle que mcVignette (charte.py), en 100 px."""
    u = u or ""
    if re.match(r"https://is\d-ssl\.mzstatic\.com/", u):
        return re.sub(r"/\d{2,4}x\d{2,4}(bb|bf|sr|cc)?\.(jpg|jpeg|png|webp)$", "/100x100bb.webp", u)
    return u


def teaser_accueil(monte_pods):
    """Teaser « Ça monte » de l'accueil (20/12/2026), juste au-dessus de la
    recherche, entre <!-- ca-monte --> et <!-- /ca-monte -->. Recalcule chaque
    nuit avec le classement. Liste vide : bloc vide (rien d'invente)."""
    idx = ROOT / "index.html"
    t = idx.read_text(encoding="utf-8")
    if "<!-- ca-monte -->" not in t:
        if "<!-- SEARCH + FILTERS -->" not in t:
            print("  ! teaser Ça monte : repère de la recherche introuvable dans index.html")
            return
        t = t.replace("<!-- SEARCH + FILTERS -->",
                      "<!-- ca-monte --><!-- /ca-monte -->\n<!-- SEARCH + FILTERS -->", 1)
    bloc = ""
    if monte_pods:
        lis = "".join(f'<li><a href="fiches/{h(x["slug"])}.html" data-mc-plus="">'
                      + (f'<img src="{h(_vignette(x.get("image")))}" alt="" width="48" height="48" loading="lazy" decoding="async" />'
                         if x.get("image") else "")
                      + f'<span class="mcm-n">{h(x.get("title"))}</span>'
                      f'<span class="mcm-p"><b>{h(_pc(x))}</b><small>d\'avis Apple</small></span></a></li>'
                      for x in monte_pods[:TEASER_N])
        bloc = (f'<section class="mcm" aria-label="Ça monte"><style>{TEASER_CSS}</style>'
                f'<div class="mcm-h"><h2 class="mcm-t">Ça monte ce mois-ci</h2>'
                f'<a class="mcm-plus" href="classement.html#ca-monte">Tout le classement →</a></div>'
                f'<ul>{lis}</ul></section>')
    neuf = re.sub(r"<!-- ca-monte -->.*?<!-- /ca-monte -->",
                  lambda m: f"<!-- ca-monte -->{bloc}<!-- /ca-monte -->", t, count=1, flags=re.S)
    if neuf != idx.read_text(encoding="utf-8"):
        idx.write_text(neuf, encoding="utf-8")
        print(f"  teaser Ça monte de l'accueil : {min(len(monte_pods), TEASER_N)} podcast(s)")


def main():
    cat = json.loads((ROOT / "data" / "catalog.json").read_text(encoding="utf-8"))
    monte_pods, monte_yt = ca_monte(cat)
    pods = [x for x in cat if x.get("type") != "youtube"
            and x.get("rating") and x.get("ratingCount")]
    moyenne = sum(float(x["rating"]) for x in pods) / max(1, len(pods))

    def bayes(x):
        v = int(x["ratingCount"])
        return (v / (v + M_BAYES)) * float(x["rating"]) + (M_BAYES / (v + M_BAYES)) * moyenne

    eligibles = [x for x in pods if int(x["ratingCount"]) >= PLANCHER_AVIS]
    mieux_notes = sorted(eligibles, key=lambda x: -bayes(x))[:50]
    populaires = sorted(pods, key=lambda x: -int(x["ratingCount"]))[:50]
    chaines = sorted([x for x in cat if x.get("type") == "youtube" and x.get("subscribers")],
                     key=lambda x: -int(x["subscribers"]))[:30]
    pepites = sorted([x for x in cat if x.get("mcNote")],
                     key=lambda x: (-float(x["mcNote"]), x.get("title", "").lower()))

    sections, listes = [], []
    for args in (
        ("mieux-notes", "Les podcasts les mieux notés",
         f"Note Apple Podcasts, parmi les {len(eligibles)} podcasts comptant au moins "
         f"{PLANCHER_AVIS} avis. En dessous de ce seuil, une moyenne parfaite ne veut "
         f"rien dire.", mieux_notes,
         lambda x: f'{float(x["rating"]):.1f}'.replace(".", ","), "sur 5 · Apple"),
        ("ca-monte", "Ça monte : les podcasts qui gagnent le plus d'avis",
         f"Hausse du nombre d'avis Apple Podcasts sur les {FENETRE_MONTE} derniers jours, "
         f"parmi les podcasts qui en comptaient déjà au moins {MONTE_MINI_AVIS}. "
         "Relevé chaque nuit par MediaCritic, mis à jour tous les jours.", monte_pods,
         _pc, lambda x: f'{_nombre(x["_avant"])} → {_nombre(x["_apres"])} avis'),
        ("ca-monte-youtube", "Ça monte : les chaînes YouTube qui gagnent le plus d'abonnés",
         f"Abonnés gagnés sur les {FENETRE_MONTE} derniers jours, parmi les chaînes "
         f"francophones qui en comptaient au moins {_nombre(MONTE_MINI_SUBS)}.", monte_yt,
         lambda x: "+" + _nombre(x["_gain"]), lambda x: f'{_nombre(x["_avant"])} → {_nombre(x["_apres"])} abonnés'),
        ("populaires", "Les podcasts les plus populaires",
         "Classés par nombre d'avis déposés sur Apple Podcasts — la mesure la plus "
         "objective de l'audience d'un podcast.", populaires,
         lambda x: _nombre(x["ratingCount"]), "avis"),
        ("chaines", "Les chaînes YouTube francophones les plus suivies",
         "Classées par nombre d'abonnés.", chaines,
         lambda x: _nombre(x["subscribers"]), "abonnés"),
        ("pepites", "Les pépites MediaCritic",
         "Les contenus que nous avons écoutés, analysés et notés en détail dans le "
         "podcast. Notre avis, pas celui d'un algorithme.", pepites,
         lambda x: str(x["mcNote"]).replace(".", ","), "sur 10"),
    ):
        bloc, ld = section(*args)
        if bloc:
            sections.append(bloc)
            listes.append(ld)

    phrases = (reponses.mieux_note(mieux_notes, "", len(eligibles), PLANCHER_AVIS)
               + reponses.plus_populaire(populaires) + reponses.plus_suivie(chaines)
               + reponses.meilleure_critique(pepites))
    maj = reponses.dater("classement.html", phrases, mieux_notes, monte_pods, monte_yt,
                         populaires, chaines, pepites)

    total = (len(cat) // 100) * 100
    # 49 caracteres : au-dela de 60, Google tronque.
    # La page classe aussi les chaines YouTube (section abonnes) : le titre le dit.
    titre = "Classement des podcasts et chaînes YouTube francophones"
    desc = (f"Le classement des meilleurs podcasts et chaînes YouTube francophones : "
            f"les mieux notés, ceux qui montent, les plus populaires et nos pépites.")

    ld = {"@context": "https://schema.org", "@graph": listes + [
        reponses.noeud_page("classement.html", titre, maj),
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MediaCritic", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Classement",
             "item": f"{BASE}/classement.html"}]},
        {"@type": "DataCatalog", "@id": BASE + "/#annuaire",
         "name": "Annuaire MediaCritic des podcasts et chaînes YouTube francophones",
         "url": f"{BASE}/catalogue.html", "inLanguage": "fr-FR",
         "isAccessibleForFree": True,
         # Search Console signale « Champ license manquant » sur les
         # Dataset. On pointe la clause de propriete intellectuelle du site
         # plutot qu'une licence Creative Commons : les metadonnees viennent
         # d'Apple, Spotify et des podcasteurs, on n'a pas le droit d'accorder
         # sur elles des permissions qu'on ne detient pas.
         "license": "https://www.mediacritic.fr/mentions-legales.html#propriete-intellectuelle"},
    ]}

    nav = ('<nav><div class="nav-left">'
           f'<a href="index.html" class="nav-back">← Accueil</a>'
           '<span class="nav-brand">MediaCritic</span></div>'
           '<div class="nav-links">'
           '<a href="catalogue.html">Annuaire</a>'
           '<a href="classement.html" class="active">Classement</a>'
           '<a href="comparer.html">Comparateur</a>'
           '<a href="palmares.html">🏆 Palmarès</a></div></nav>')

    page = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{h(titre)}</title>
<meta name="description" content="{h(desc)}" />
<meta name="robots" content="index, follow" />
<!-- Meme politique de securite que l'accueil et l'annuaire : une page
     generee ne doit pas etre le maillon faible. -->
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' data: https://*.spotifycdn.com https://*.spotify.com https://*.googleusercontent.com https://yt3.ggpht.com https://yt3.googleusercontent.com https://*.ytimg.com https://*.mzstatic.com https://image-cdn-fa.spotifycdn.com https://image-cdn-ak.spotifycdn.com https://i.scdn.co https://is1-ssl.mzstatic.com https://*.podcloud.fr; script-src 'self' 'unsafe-inline' https://www.googletagmanager.com https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; connect-src 'self' https://www.google-analytics.com https://analytics.google.com https://region1.google-analytics.com; frame-src 'none'; object-src 'none'; base-uri 'self'; form-action 'self' mailto:; frame-ancestors 'none';" />
<meta name="referrer" content="strict-origin-when-cross-origin" />
<meta http-equiv="Permissions-Policy" content="camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()" />
<link rel="canonical" href="{BASE}/classement.html" />
<meta property="og:type" content="website" />
<meta property="og:url" content="{BASE}/classement.html" />
<meta property="og:title" content="{h(titre)}" />
<meta property="og:description" content="{h(desc)}" />
<meta property="og:image" content="{BASE}/assets/banner.png" />
<meta property="og:locale" content="fr_FR" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="Classement des podcasts et chaînes YouTube — MediaCritic" />
<meta name="twitter:description" content="{h(desc)}" />
<meta name="twitter:image" content="{BASE}/assets/banner.png" />
<link rel="icon" href="assets/logo.png" type="image/png" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=Syne:wght@600;700;800&display=swap" rel="stylesheet" />
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
{_css()}
<style>
.cl-section{{max-width:820px;margin:0 auto 52px;padding:0 clamp(16px,4vw,32px)}}
.cl-section h2{{font-family:'Syne',sans-serif;font-size:1.35rem;font-weight:800;margin-bottom:6px}}
.cl-chapo{{color:var(--c-muted);font-size:.9rem;line-height:1.6;margin-bottom:20px}}
.cl-list{{list-style:none;display:flex;flex-direction:column;gap:2px}}
.cl-item{{display:flex;align-items:center;gap:12px;padding:9px 10px;border-radius:10px;transition:background .18s}}
.cl-item:hover{{background:rgba(255,255,255,.04)}}
.cl-rang{{flex:0 0 30px;text-align:right;font-family:'Syne',sans-serif;font-weight:800;color:var(--c-muted2);font-size:.95rem}}
.cl-lien{{flex:1;display:flex;align-items:center;gap:12px;min-width:0}}
.cl-cover{{flex:0 0 44px;height:44px;border-radius:8px;overflow:hidden;background:linear-gradient(135deg,#1a2030,#0d1220);display:flex;align-items:center;justify-content:center}}
.cl-cover img{{width:100%;height:100%;object-fit:cover;display:block}}
.cl-ph{{font-family:'Syne',sans-serif;font-weight:800;color:rgba(255,255,255,.5);font-size:.85rem}}
.cl-txt{{min-width:0;display:flex;flex-direction:column}}
.cl-titre{{font-weight:600;font-size:.92rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.cl-item:hover .cl-titre{{color:var(--c-orange)}}
.cl-auteur{{font-size:.75rem;color:var(--c-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.cl-val{{flex:0 0 auto;text-align:right;font-weight:700;font-size:.95rem;display:flex;flex-direction:column;line-height:1.2}}
.cl-leg{{font-size:.66rem;font-weight:500;color:var(--c-muted);text-transform:uppercase;letter-spacing:.05em}}
.cl-mc{{display:none}}
.cl-intro{{max-width:820px;margin:0 auto 40px;padding:0 clamp(16px,4vw,32px)}}
.cl-somm{{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}}
.cl-somm a{{font-size:.8rem;font-weight:600;padding:6px 14px;border-radius:99px;background:var(--c-glass);border:1px solid var(--c-border);color:var(--c-muted2)}}
.cl-somm a:hover{{border-color:rgba(232,98,45,.4);color:var(--c-text)}}
@media(max-width:520px){{.cl-cover{{flex:0 0 36px;height:36px}}.cl-rang{{flex:0 0 22px;font-size:.85rem}}
.cl-item{{gap:8px;padding:8px 4px}}.cl-lien{{gap:8px}}
.cl-titre{{white-space:normal;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;line-clamp:2;line-height:1.25;font-size:.88rem;overflow-wrap:anywhere}}
.cl-val{{max-width:62px;font-size:.88rem}}.cl-leg{{font-size:.6rem;letter-spacing:.02em;white-space:normal}}}}
</style>
</head>
<body>
{nav}
<header class="cl-intro">
  <h1 style="font-family:'Syne',sans-serif;font-size:clamp(1.6rem,4.5vw,2.4rem);font-weight:800;line-height:1.15;margin-bottom:12px">
    Le classement des podcasts et chaînes YouTube francophones</h1>
  <p style="color:var(--c-muted);line-height:1.7">
    Quatre classements tirés de notre annuaire de {_nombre(total)}+ contenus. Les notes
    et les audiences viennent des plateformes ; les pépites, de nos propres critiques.
    Mis à jour automatiquement. À lire aussi :
    <a href="bilan-podcast-francophone-2026.html">Le bilan 2026 du podcast francophone en chiffres</a>.</p>
  {reponses.bloc(phrases, maj)}
  <div class="cl-somm">
    <a href="#mieux-notes">Les mieux notés</a>
    <a href="#populaires">Les plus populaires</a>
    <a href="#chaines">Top YouTube</a>
    <a href="#pepites">Pépites MediaCritic</a>
  </div>
</header>
{"".join(sections)}
<footer style="text-align:center;padding:30px;border-top:1px solid var(--c-border);color:var(--c-muted);font-size:.8rem">
  <p>© {date.today().year} <a href="index.html" style="color:var(--c-muted)">MediaCritic</a> —
  <a href="catalogue.html" style="color:var(--c-muted)">Annuaire</a> —
  <a href="palmares.html" style="color:var(--c-muted)">Palmarès</a></p>
</footer>
<script async src="https://www.googletagmanager.com/gtag/js?id={GA}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA}');</script>
<!-- Bouton « Partager » en tete de page. Composant autonome : il lit
     document.title et location.href, donc rien a regenerer quand un
     titre change. Voir assets/partage.js. -->
<script defer src="/assets/partage.js"></script>
</body>
</html>"""

    page, _ = charte_appliquer(page, "classement")
    (ROOT / "classement.html").write_text(page, encoding="utf-8")
    print(f"classement.html généré — {len(mieux_notes)} mieux notés, "
          f"{len(populaires)} populaires, {len(chaines)} chaînes, {len(pepites)} pépites")
    print(f"  plancher qualité : {PLANCHER_AVIS} avis ({len(eligibles)} éligibles)")
    teaser_accueil(monte_pods)


if __name__ == "__main__":
    main()
