#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Validation CI du site (aucun secret requis). Échoue (exit 1) si :
- un JSON-LD est malformé (épisodes, index, palmarès, catalogue, catégories)
- le sitemap contient des doublons ou est malformé
- une page épisode de mc_reviews.json manque, ou l'inverse
- les compteurs de l'index sont incohérents avec mc_reviews
- catalog.json / catalog-lite.json / mc_reviews.json sont invalides
- un marqueur de conflit git traîne dans un fichier publié
"""
import html as _html
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
errors = []

def err(msg):
    errors.append(msg)
    print(f"  ✗ {msg}")

def check_jsonld(path):
    html = path.read_text(encoding="utf-8")
    for i, b in enumerate(re.findall(
            r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.DOTALL)):
        try:
            json.loads(b)
        except Exception as e:
            err(f"JSON-LD #{i+1} invalide dans {path.relative_to(ROOT)} : {e}")
    if "<<<<<<<" in html or ">>>>>>>" in html:
        err(f"marqueur de conflit git dans {path.relative_to(ROOT)}")

# 1. JSON de données
data = {}
for name in ("catalog.json", "catalog-lite.json", "mc_reviews.json", "blocklist.json"):
    p = ROOT / "data" / name
    try:
        data[name] = json.loads(p.read_text(encoding="utf-8"))
        print(f"  ✓ data/{name}")
    except Exception as e:
        err(f"data/{name} invalide : {e}")

# 2. JSON-LD des pages clés
pages = ([ROOT / p for p in ("index.html", "palmares.html", "catalogue.html",
                             "qui-sommes-nous.html", "contact.html")]
         + sorted((ROOT / "episodes").glob("*.html"))
         + sorted((ROOT / "categories").glob("*.html")))
for p in pages:
    if p.exists():
        check_jsonld(p)
print(f"  ✓ JSON-LD contrôlé sur {len(pages)} pages")

# 3. Sitemap
smap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
locs = re.findall(r"<loc>([^<]+)</loc>", smap)
if len(locs) != len(set(locs)):
    dupes = sorted({x for x in locs if locs.count(x) > 1})
    err(f"sitemap : {len(locs) - len(set(locs))} doublon(s), ex. {dupes[:3]}")
else:
    print(f"  ✓ sitemap : {len(locs)} URLs uniques")
if "<<<<<<<" in smap:
    err("marqueur de conflit git dans sitemap.xml")

# 4. Cohérence mc_reviews ↔ pages ↔ sitemap ↔ index
reviews = data.get("mc_reviews.json", {})
# Fusion fiche + critique (pilote du 30/11/2026, regle prevue au plan du
# 28/11) : pour une critique de data/fusion.json, l'ancienne page est un
# RENVOI vers la fiche (#critique), hors du sitemap ; la fiche existe, est dans
# le sitemap et porte la section « Notre critique » (id="critique").
from fusion import FUSION as _FUSION, est_renvoi as _est_renvoi, critique as _critique, fiche_de as _fiche_de  # noqa: E402
for ep, r in reviews.items():
    _pg = ROOT / "episodes" / r["page"]
    if not _pg.exists():
        err(f"mc_reviews ep{ep} : episodes/{r['page']} manquant")
        continue
    _s = _fiche_de(r["page"])   # fiche qui porte la critique (« coloscopie » -> laurent-baffie)
    if _s in _FUSION:
        _tx = _pg.read_text(encoding="utf-8")
        _fi = ROOT / "fiches" / f"{_s}.html"
        if not _est_renvoi(_tx) or f"/fiches/{_s}.html#critique" not in _tx:
            err(f"fusion ep{ep} : episodes/{r['page']} n'est pas un renvoi vers fiches/{_s}.html#critique")
        if f"/episodes/{r['page']}" in smap:
            err(f"fusion ep{ep} : le renvoi episodes/{r['page']} est encore dans le sitemap")
        if f"/fiches/{_s}.html" not in smap:
            err(f"fusion ep{ep} : fiches/{_s}.html absente du sitemap")
        if not _fi.exists() or 'id="critique"' not in _fi.read_text(encoding="utf-8"):
            err(f"fusion ep{ep} : fiches/{_s}.html ne porte pas « Notre critique »")
        if not _critique(_s):
            err(f"fusion ep{ep} : data/critiques/{_s}.json manquant")
        continue
    if f"/episodes/{r['page']}" not in smap:
        err(f"mc_reviews ep{ep} : absent du sitemap")
if _FUSION:
    print(f"  ✓ fusion fiche + critique : {len(_FUSION)} critique(s) sur leur fiche, renvois hors sitemap")
if reviews:
    last = max(int(k) for k in reviews)
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    if f'<div class="num">{last}</div>' not in idx:
        err(f"index : compteur 'analysés par MC' ≠ {last}")
    # La saison n'est plus figee a 1 : on controle le compte, pas le numero.
    if not re.search(rf"Saison \d+ · {last} épisodes", idx):
        err(f"index : 'Saison N · {last} épisodes' introuvable")
    mc_ep_entries = len(re.findall(r'\{ep:\d+,analyse:', idx))
    # Un hors-serie (FAQ, bilan de saison) n'analyse aucun contenu : il n'a pas
    # d'entree MC_EP. Le seuil porte donc sur les episodes qui analysent
    # vraiment quelque chose, pas sur le dernier numero.
    analyses = sum(1 for r in reviews.values()
                   if not r.get("hors_serie") and r.get("note") is not None)
    if mc_ep_entries < analyses:
        err(f"index : MC_EP n'a que {mc_ep_entries} entrées pour {analyses} épisodes analysés")
    hs = last - analyses
    print(f"  ✓ cohérence épisodes (dernier : {last}, MC_EP : {mc_ep_entries} entrées"
          + (f", {hs} hors-série" if hs else "") + ")")

# 5. Catalogue : les slugs notés ont bien mcEpisode
cat = {x["slug"]: x for x in data.get("catalog.json", [])}
for ep, r in reviews.items():
    if r.get("hors_serie") or r.get("note") is None:
        continue          # pas de contenu analyse, donc pas de fiche attendue
    c = cat.get(r["slug"])
    if not c:
        err(f"catalogue : slug {r['slug']} (ep{ep}) absent")
    elif c.get("mcEpisode") != int(ep):
        err(f"catalogue : {r['slug']} mcEpisode={c.get('mcEpisode')} ≠ {ep}")

# 6. Aucun contenu analyse ne doit avoir de fiche jumelle
#    L Heure du Crime apparaissait deux fois sur la page d accueil : deux
#    fiches pour un meme podcast, une seule portant la marque MediaCritic.
#    Ce controle rend la situation impossible a re-installer sans que la CI
#    echoue -- il tourne a chaque publication et a chaque passage du bot.
import unicodedata as _ud


def _fold(s):
    s = _ud.normalize("NFD", str(s or "").lower())
    s = "".join(c for c in s if _ud.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "", s)


_par_titre = {}
for _x in data.get("catalog.json", []):
    _par_titre.setdefault(_fold(_x.get("title")), []).append(_x)

# Homonymes verifies a la main : contenus distincts portant le meme titre.
# Sans cette soupape, le controle bloquerait a chaque passage sur un cas
# legitime et finirait par etre desactive.
_ok = set()
_hp = ROOT / "data" / "homonymes_verifies.json"
if _hp.exists():
    for _v in json.loads(_hp.read_text(encoding="utf-8")).get("verifies", []):
        _ok.add((_v["analyse"], _v["autre"]))

_jumelles = 0
for _ep, _r in reviews.items():
    _autres = [x for x in _par_titre.get(_fold(_r.get("title")), [])
               if x.get("slug") != _r["slug"]
               and (_r["slug"], x.get("slug")) not in _ok]
    if _autres:
        _jumelles += 1
        err(f"doublon : « {_r['title']} » (ep{_ep}) a une fiche jumelle "
            f"{[x['slug'] for x in _autres]} — supprimer celle qui n'est pas "
            f"analysée (scripts/dedupe_catalogue.py)")
if not _jumelles:
    print(f"  ✓ aucun doublon sur les {len(reviews)} contenus analysés")

# 7. Regles SEO du skill mediacritic-site, verifiees a chaque passage du bot
#    Bloquant : ce qui expose a une sanction ou degrade mesurablement le site.
#    Simple rapport : les longueurs de titres et descriptions, qui relevent du
#    texte editorial de l utilisateur et ne doivent pas casser le job de nuit.

# 7a. Balisage Review UNIQUEMENT sur les contenus reellement analyses.
#     En declarer un sur les 8 200 autres fiches serait du spam de donnees
#     structurees, passible d une action manuelle Google.
_analyses = set()
for _f in (ROOT / "data" / "content").glob("*.json"):
    try:
        if json.loads(open(_f, encoding="utf-8-sig").read()).get("mediacritic"):
            _analyses.add(_f.stem)
    except Exception:
        pass
_abusifs = [f.stem for f in (ROOT / "fiches").glob("*.html")
            if f.stem not in _analyses
            and '"Review"' in f.read_text(encoding="utf-8")]
if _abusifs:
    err(f"Review declare sur {len(_abusifs)} fiche(s) NON analysee(s) "
        f"{_abusifs[:5]} — spam de donnees structurees")
else:
    print(f"  ✓ Review limite aux {len(_analyses)} contenus analysés")

# 7b. Budget des images locales. Un favicon de 175 Ko servi sur 8 000 pages
#     coute plus cher que n importe quelle micro-optimisation de balise.
_lourdes = []
for _a in (ROOT / "assets").glob("*"):
    if _a.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        continue
    _ko = _a.stat().st_size / 1024
    if _ko > 320:
        _lourdes.append(f"{_a.name} ({_ko:.0f} Ko)")
if _lourdes:
    err(f"images hors budget (>320 Ko) : {_lourdes} — "
        f"lancer scripts/optimise_assets.py")
else:
    print("  ✓ images locales dans le budget")

# 7c. Longueurs de titres et descriptions : rapport, non bloquant.
_lt = _ld = 0
for _f in list(ROOT.glob("*.html")) + list((ROOT / "categories").glob("*.html")):
    _x = _f.read_text(encoding="utf-8")
    _m = re.search(r"<title>(.*?)</title>", _x, re.S)
    _d = re.search(r'name="description"[^>]*content="([^"]*)"', _x)
    # On mesure la longueur RENDUE, pas la source : « &amp; » occupe cinq
    # caracteres dans le fichier mais un seul dans l'onglet du navigateur et
    # dans les resultats Google. Sans desechappement, ce controle signalait
    # 1 550 titres trop longs dont l'immense majorite tenait dans la limite.
    if _m and len(_html.unescape(_m.group(1).strip())) > 60:
        _lt += 1
    if _d and len(_html.unescape(_d.group(1))) > 160:
        _ld += 1
if _lt or _ld:
    print(f"  ! {_lt} titre(s) > 60 car. et {_ld} description(s) > 160 car. "
          f"seront tronqués par Google (texte éditorial, non bloquant)")

# 7d. Champ `license` des donnees structurees.
#     Search Console a signale « Champ license manquant » sur les Dataset.
#     Le controle empeche qu'une refonte du JSON-LD le fasse disparaitre sans
#     qu'on s'en apercoive -- l'alerte ne reviendrait que des semaines plus tard.
_sans_licence = []
for _f in list(ROOT.glob("*.html")) + list((ROOT / "categories").glob("*.html")):
    _x = _f.read_text(encoding="utf-8")
    for _b in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', _x, re.S):
        try:
            _d = json.loads(_b)
        except Exception:
            continue
        for _n in (_d.get("@graph") or [_d]):
            if not isinstance(_n, dict):
                continue
            _cibles = [_n] if _n.get("@type") in ("DataCatalog", "Dataset") else []
            if isinstance(_n.get("dataset"), dict):
                _cibles.append(_n["dataset"])
            for _c in _cibles:
                if not _c.get("license"):
                    _sans_licence.append(f"{_f.name} ({_c.get('@type')})")
if _sans_licence:
    err("données structurées sans `license` : " + ", ".join(sorted(set(_sans_licence))[:4]))
else:
    print("  ✓ `license` présent sur tous les nœuds Dataset / DataCatalog")

# 7e. numberOfItems doit porter le compte EXACT du catalogue.
#     generate_fiches.py avait une copie de la logique des compteurs qui y
#     ecrivait l'ARRONDI : selon le script lance en dernier, le site servait
#     8 600 ou 8 613 dans ses donnees structurees. Le doublon est supprime,
#     ce controle empeche qu'il revienne.
_cat_html = (ROOT / "catalogue.html").read_text(encoding="utf-8")
_m_noi = re.search(r'"numberOfItems": (\d+)', _cat_html)
_attendu = len(data.get("catalog.json", []))
if _m_noi and _attendu and int(_m_noi.group(1)) != _attendu:
    err(f"catalogue.html : numberOfItems={_m_noi.group(1)} ≠ {_attendu} contenus réels")
else:
    print(f"  ✓ numberOfItems = {_attendu} (compte exact du catalogue)")

# 7e bis. « N catégories » de l'accueil = calcul de sync_compteurs.
#     Le chiffre avancait avec le numero d'episode (50 affichees pour 41
#     reelles) parce que publish_episode remplacait tout <div class="num">N</div>.
sys.path.insert(0, str(ROOT / "scripts"))
from sync_compteurs import compter as _compter  # noqa: E402
_nb_cats = _compter()["categories"]
_m_cats = re.search(r'<div class="num"[^>]*>(\d+)</div>\s*<div class="lbl">catégories',
                    (ROOT / "index.html").read_text(encoding="utf-8"))
if not _m_cats or int(_m_cats.group(1)) != _nb_cats:
    err(f"index.html : « {_m_cats.group(1) if _m_cats else '?'} catégories » "
        f"≠ {_nb_cats} réelles — relancer sync_compteurs.py")
else:
    print(f"  ✓ {_nb_cats} catégories affichées sur l'accueil (calcul réel)")

# 7f. Bouton « Partager » : present sur toutes les pages.
#     La balise vit dans les cinq generateurs ET dans patch_partage_global.py.
#     Ce controle attrape une page creee par un chemin qu'on n'aurait pas prevu.
_sans_partage = []
for _f in (list(ROOT.glob("*.html")) + list((ROOT / "categories").glob("*.html"))
           + list((ROOT / "episodes").glob("*.html"))):
    _tx = _f.read_text(encoding="utf-8")
    if "partage.js" not in _tx and not _est_renvoi(_tx):   # un renvoi n'affiche rien
        _sans_partage.append(_f.name)
if _sans_partage:
    err("bouton Partager absent : " + ", ".join(sorted(_sans_partage)[:5]))
else:
    print("  ✓ bouton « Partager » présent sur toutes les pages")

# 8. Double identite : annuaire ET critiques
#    Les moteurs generatifs ne percevaient le site que comme un blog de
#    critiques. Ce controle empeche l identite d annuaire de disparaitre
#    silencieusement a la prochaine refonte de balises.
for _page, _url in (("index.html", "accueil"), ("catalogue.html", "catalogue")):
    _t = (ROOT / _page).read_text(encoding="utf-8")
    _m = re.search(r"<title>(.*?)</title>", _t, re.S)
    if not _m or "annuaire" not in _m.group(1).lower():
        err(f"{_page} : le <title> ne contient plus « Annuaire » — "
            f"l'identité d'annuaire disparaît des résultats de recherche")
    if '"DataCatalog"' not in _t:
        err(f"{_page} : nœud JSON-LD DataCatalog absent — sans lui une IA ne "
            f"comprend pas que le site est un annuaire et non un blog")
    if not re.search(r"<h2[^>]*>", _t):
        err(f"{_page} : aucun H2, la hiérarchie sémantique est incomplète")

# Les pages categories doivent etre rattachees a l entite annuaire
_orphelines = [f.name for f in (ROOT / "categories").glob("*.html")
               if "#annuaire" not in f.read_text(encoding="utf-8")]
if _orphelines:
    err(f"{len(_orphelines)} page(s) catégorie sans isPartOf vers l'annuaire : "
        f"{_orphelines[:4]} — relancer generate_categories.py")
if not errors:
    print("  ✓ identité d'annuaire présente (title, DataCatalog, H2, "
          f"{len(list((ROOT / 'categories').glob('*.html')))} pages catégories rattachées)")

# 9. Charte (validée le 18/10/2026) : un seul en-tête, un seul pied de page,
#    une seule feuille. Le site comptait 7 en-têtes ; ce contrôle empêche une
#    page, un générateur ou une retouche à la main d'en réintroduire un 8e.
from charte import entete as _entete, pied as _pied, CSS_LIEN as _CSS_LIEN, CSP_META as _CSP_META  # noqa: E402
from charte import CSP_META_LECTEURS as _CSP_LECT, MARQUEUR_LECTEURS as _MARQ_LECT  # noqa: E402
from charte import CONSOLE_BLOC as _CONSOLE  # noqa: E402  bascule de la refonte
from charte import APP_BLOC as _APP  # noqa: E402  app installable (03/12/2026)
from charte import IMG_BLOC as _IMG  # noqa: E402  images plus rapides (03/12/2026)
_norm = lambda s: re.sub(r"©\s*\d{4}", "©", re.sub(r'\s*aria-current="page"', "", s))
_H_REF, _F_REF = _norm(_entete()), _norm(_pied())
_pages_charte = (sorted(ROOT.glob("*.html")) + sorted((ROOT / "categories").glob("*.html"))
                 + sorted((ROOT / "episodes").glob("*.html")) + sorted((ROOT / "fiches").glob("*.html"))
                 + [ROOT / "templates" / "episode.html"])
_ecarts = {"en-tête": [], "pied de page": [], "mc.css absente ou pas en dernier": [], "anciens styles de nav": [],
           "CSP absente ou différente de charte.CSP": [],
           "style Console (charte.CONSOLE_BLOC) absent, double ou mal placé": [],
           "app installable (charte.APP_BLOC) absente, double ou mal placée": [],
           "connexions images (charte.IMG_BLOC) absentes, doubles ou mal placées": []}
_vues = 0
for _f in _pages_charte:
    _t = _f.read_text(encoding="utf-8")
    if 'http-equiv="refresh"' in _t:
        continue                              # page de redirection, sans contenu
    _vues += 1
    _nom = _f.relative_to(ROOT).as_posix()
    _h = re.search(r"<!-- mc-header -->.*?<!-- /mc-header -->", _t, re.S)
    if not _h or _norm(_h.group(0)) != _H_REF:
        _ecarts["en-tête"].append(_nom)
    _p = re.search(r"<!-- mc-footer -->.*?<!-- /mc-footer -->", _t, re.S)
    if not _p or _norm(_p.group(0)) != _F_REF:
        _ecarts["pied de page"].append(_nom)
    _tete = _t.split("</head>")[0]
    # Variante « lecteurs » (lecteurs officiels en iframe) : seulement sur une
    # page qui porte le marqueur, et alors exactement celle de la charte.
    _csp_attendue = _CSP_LECT if _MARQ_LECT in _t else _CSP_META
    if _tete.count("Content-Security-Policy") != 1 or _csp_attendue not in _tete:
        _ecarts["CSP absente ou différente de charte.CSP"].append(_nom)
    if _CSS_LIEN not in _tete or _tete.rstrip().endswith(_CSS_LIEN) is False:
        _ecarts["mc.css absente ou pas en dernier"].append(_nom)
    # Bascule : apparence choisie avant l'affichage, bloc juste avant mc.css.
    if (_tete.count("/*mc-apparence*/") != 1 or _tete.count("/assets/console.css") != 1
            or not _tete.rstrip().endswith(_CONSOLE + "\n" + _CSS_LIEN)):
        _ecarts["style Console (charte.CONSOLE_BLOC) absent, double ou mal placé"].append(_nom)
    # App installable : manifeste et icone, une fois, juste avant le style Console.
    if (_tete.count("<!--mc-app-->") != 1 or _tete.count('rel="manifest"') != 1
            or _tete.count('rel="apple-touch-icon"') != 1 or _APP + "\n" + _CONSOLE not in _tete):
        _ecarts["app installable (charte.APP_BLOC) absente, double ou mal placée"].append(_nom)
    if _tete.count("<!--mc-img-->") != 1 or _IMG + "\n" + _APP not in _tete:
        _ecarts["connexions images (charte.IMG_BLOC) absentes, doubles ou mal placées"].append(_nom)
    if ('id="mc-nav-mobile"' in _t or "mc-burger" in _t
            or re.search(r"<style[^>]*>[^<]*?(?:^|[}\s])nav\s*\{", _t, re.S | re.M)):
        _ecarts["anciens styles de nav"].append(_nom)
_fiche_css = (ROOT / "assets" / "fiche.css").read_text(encoding="utf-8")
if re.search(r"(?:^|[}\s])nav\s*\{", _fiche_css):
    _ecarts["anciens styles de nav"].append("assets/fiche.css")
_ko = {k: v for k, v in _ecarts.items() if v}
for _k, _v in _ko.items():
    err(f"charte — {_k} : {len(_v)} page(s), ex. {_v[:3]} — relancer patch_charte.py "
        f"ou le générateur concerné")
if not _ko:
    print(f"  ✓ charte : même en-tête, même pied, même CSP, app installable, style Console et mc.css en dernier sur {_vues} pages")

# 9 bis. Une seule police : Inter partout, Syne pour le seul logo.
#    Les notes /10 etaient restees en Syne (« ancien format ») parce que la
#    charte procedait par liste de classes. La regle globale de mc.css les
#    couvre toutes, y compris styles en ligne et contenus crees en JS.
_mc_css = (ROOT / "assets" / "mc.css").read_text(encoding="utf-8")
if "body *:not(code,pre,kbd,samp){font-family:var(--mc-font)!important}" not in _mc_css:
    err("mc.css : règle globale de police (Inter partout) absente ou modifiée")
_mc_sans_com = re.sub(r"/\*.*?\*/", "", _mc_css, flags=re.S)
_syne_sel = [s.strip() for s in re.findall(r"([^{}]+)\{[^}]*--mc-font-brand[^}]*\}", _mc_sans_com)
             if not s.strip().startswith(":root")]
_hors_logo = [s for s in ",".join(_syne_sel).split(",") if s.strip() and "logo" not in s]
if _hors_logo:
    err(f"mc.css : Syne (--mc-font-brand) appliquée hors du logo : {_hors_logo[:3]}")
if not any(e.startswith("mc.css") for e in errors):
    print("  ✓ une seule police : Inter partout, Syne réservée au logo")

# 9 ter. Charte Console (bascule, regle reecrite avec l'utilisateur le 29/11/2026).
#    Apparence classique : 9 bis inchange. Console : TROIS polices seulement,
#    Doto (chiffres facon ecran), JetBrains Mono (etiquettes, boutons), Inter
#    (texte), toutes hebergees dans assets/polices/ (jamais Google Fonts) ;
#    Syne reste reservee au logo (console.css n'y touche pas).
_cs_css = re.sub(r"/\*.*?\*/", "", (ROOT / "assets" / "console.css").read_text(encoding="utf-8"), flags=re.S)
_CS_FAMILLES = {"Doto", "JetBrains Mono", "Inter"}
_CS_PERMIS = _CS_FAMILLES | {"var(--cs-mono)", "var(--cs-led-font)", "var(--mc-font)",  # = Inter (mc.css)
                             "ui-monospace", "Consolas", "monospace",
                             "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif", "inherit"}
_cs_err = []
_faces = re.findall(r"@font-face\s*\{([^}]*)\}", _cs_css)
_noms = set()
for _fc in _faces:
    _nm = re.search(r"font-family:\s*\"?([^\";]+)\"?", _fc)
    _src = re.findall(r"url\(([^)]+)\)", _fc)
    _noms.add(_nm.group(1).strip() if _nm else "?")
    for _u in _src:
        _u = _u.strip("'\"")
        if not _u.startswith("/assets/polices/") or not (ROOT / _u.lstrip("/")).exists():
            _cs_err.append(f"police non hébergée ou absente : {_u}")
if _noms != _CS_FAMILLES:
    _cs_err.append(f"@font-face : {sorted(_noms)} au lieu de {sorted(_CS_FAMILLES)}")
if re.search(r"fonts\.(googleapis|gstatic)\.com|@import", _cs_css):
    _cs_err.append("appel à Google Fonts ou @import")
if re.search(r"Syne|--mc-font-brand", _cs_css):
    _cs_err.append("Syne utilisée (réservée au logo, via mc.css)")


def _familles(v):
    return [x.strip().strip("'\"") for x in re.sub(r"!important", "", v).split(",") if x.strip()]


_hors = set()
for _v in re.findall(r"(?:font-family|--cs-mono|--cs-led-font)\s*:\s*([^;}]+)", _cs_css):
    _hors |= {f for f in _familles(_v) if f not in _CS_PERMIS}
for _v in re.findall(r"(?<![-\w])font\s*:\s*([^;}]+)", _cs_css):
    # Famille = ce qui suit la TAILLE (nombre + unite), pas la graisse.
    _m = re.search(r"\d[\d.]*(?:px|r?em|%|pt|vw|vh)(?:/[\w.%]+)?\s+(.+)$", re.sub(r"!important", "", _v).strip())
    if not _m:
        _hors.add("font: " + _v.strip())
    else:
        _hors |= {f for f in _familles(_m.group(1)) if f not in _CS_PERMIS}
if _hors:
    _cs_err.append(f"police hors charte Console : {sorted(_hors)[:5]}")
for _e in _cs_err:
    err("console.css : " + _e)
if not _cs_err:
    print("  ✓ charte Console : Doto, JetBrains Mono et Inter seulement, hébergées sur le site")

# 10. Securite et hygiene d'indexation (audit du 18/10/2026)
from datetime import datetime, timedelta, timezone  # noqa: E402
_sec = (ROOT / ".well-known" / "security.txt")
_m_exp = re.search(r"^Expires:\s*(\S+)", _sec.read_text(encoding="utf-8"), re.M) if _sec.exists() else None
if not _m_exp:
    err("security.txt absent ou sans Expires (RFC 9116)")
else:
    _exp = datetime.fromisoformat(_m_exp.group(1).replace("Z", "+00:00"))
    if _exp < datetime.now(timezone.utc) + timedelta(days=30):
        err(f"security.txt expire le {_exp.date()} : repousser Expires d'un an (RFC 9116, < 1 an)")
    else:
        print(f"  ✓ security.txt valide jusqu'au {_exp.date()}")
# Jekyll (GitHub Pages) ignore les dossiers « . » : sans cette inclusion,
# security.txt existe dans le depot mais repond 404 en ligne.
_cfg = ROOT / "_config.yml"
if not _cfg.exists() or not re.search(r"^\s*-\s*\.well-known\s*$", _cfg.read_text(encoding="utf-8"), re.M):
    err("_config.yml doit inclure .well-known, sinon security.txt n'est pas servi")
if (ROOT / ".nojekyll").exists():
    err(".nojekyll présent : il publierait les fichiers d'état internes (.run_state, data/_*.json)")
_p404 = ROOT / "404.html"
if not _p404.exists() or "noindex" not in _p404.read_text(encoding="utf-8"):
    err("404.html absente ou indexable : GitHub Pages servirait sa page générique sans lien retour")
_rob = (ROOT / "robots.txt").read_text(encoding="utf-8")
if "Sitemap: https://www.mediacritic.fr/sitemap.xml" not in _rob or re.search(r"^Disallow:\s*/\s*$", _rob, re.M):
    err("robots.txt : ligne Sitemap absente ou site entier bloqué")
# Aucune page indexable hors sitemap, aucune page noindex dans le sitemap
_locs_set = set(re.findall(r"<loc>(.*?)</loc>", (ROOT / "sitemap.xml").read_text(encoding="utf-8")))
_hors, _dedans = [], []
for _f in _pages_charte:
    if _f.parent.name == "templates":
        continue
    _t = _f.read_text(encoding="utf-8")
    if 'http-equiv="refresh"' in _t:
        continue
    _rel = _f.relative_to(ROOT).as_posix()
    _url = "https://www.mediacritic.fr/" + ("" if _rel == "index.html" else _rel)
    _noidx = bool(re.search(r'<meta name="robots" content="[^"]*noindex', _t.split("</head>")[0]))
    if _noidx and _url in _locs_set:
        _dedans.append(_rel)
    if not _noidx and _url not in _locs_set:
        _hors.append(_rel)
if _dedans:
    err(f"{len(_dedans)} page(s) noindex présentes dans le sitemap : {_dedans[:3]}")
if _hors:
    err(f"{len(_hors)} page(s) indexable(s) absentes du sitemap : {_hors[:3]}")
if not (_dedans or _hors):
    print("  ✓ sitemap ⇔ pages indexables : correspondance exacte")

# 11. Non-regression (29/11/2026, skill mediacritic-nonreg). La refonte ne
#     touche que la forme : ces fonctions doivent rester presentes dans le HTML
#     genere. Bloquant : un robot ne doit pas publier un accueil sans podcast
#     du jour ni bouton « Charger plus ». Ne pas assouplir : si la charte
#     change, reecrire le controle pour la nouvelle charte, avec l'utilisateur.
_nr = []
_idx = (ROOT / "index.html").read_text(encoding="utf-8")
for _id in ("search-input", "filters-container", "load-more-btn", "stat-total", "grid",
            "results-info", "empty-state", "clear-filters"):
    if f'id="{_id}"' not in _idx:
        _nr.append(f"index.html : #{_id} absent")
if "<!-- du-jour -->" not in _idx or "<!-- /du-jour -->" not in _idx:
    _nr.append("index.html : repères <!-- du-jour --> / <!-- /du-jour --> absents (generate_du_jour ne peut plus écrire)")
elif "mcj-verrou" not in _idx.split("<!-- du-jour -->", 1)[1].split("<!-- /du-jour -->", 1)[0]:
    _nr.append("index.html : bloc du jour sans verrou du Mystère (.mcj-verrou)")
if "épisodes publiés" not in _idx:
    _nr.append("index.html : compteur « épisodes publiés » absent (publish_episode s'ancre dessus)")
# Pas de scroll infini (decision de l'utilisateur, 28/11/2026) : le bouton reste.
if not re.search(r'id="load-more-btn"[^>]*>[^<]*Charger', _idx):
    _nr.append("index.html : le bouton « Charger … contenus de plus » a changé ou disparu")
_cat = (ROOT / "catalogue.html").read_text(encoding="utf-8")
for _id in ("search-input", "filters-container", "load-more-btn", "grid", "langues"):
    if f'id="{_id}"' not in _cat:
        _nr.append(f"catalogue.html : #{_id} absent")
if "<!-- mc-lecteurs -->" not in (ROOT / "ecouter.html").read_text(encoding="utf-8"):
    _nr.append("ecouter.html : marqueur mc-lecteurs absent (CSP des lecteurs officiels)")
# Le Mystere derive du choix du jour : chaque jour choisi doit avoir sa partie
# (dimanche 29/11/2026 : publication d'episode sans partie, jeu en erreur).
try:
    _dj = json.loads((ROOT / "data" / "du_jour.json").read_text(encoding="utf-8"))["historique"][0]["date"]
    _mys = json.loads((ROOT / "data" / "mystere.json").read_text(encoding="utf-8"))["jours"]
    if _dj not in _mys:
        _nr.append(f"mystere.json : pas de partie pour le podcast du jour du {_dj} (lancer generate_mystere.py)")
except (OSError, KeyError, IndexError, ValueError) as _e:
    _nr.append(f"du_jour.json / mystere.json illisibles : {_e}")
# « Tous les episodes » : present sur les fiches qui ont une source. 13 sur
# 10 229 n'en ont pas le 29/11 (ecart toleré) ; une refonte qui casse le bloc
# le ferait disparaitre partout.
_elig = _sans = 0
for _f in (ROOT / "data" / "content").glob("*.json"):
    try:
        _c = json.loads(_f.read_text(encoding="utf-8"))
    except ValueError:
        continue
    if not ((_c.get("platforms", {}).get("apple") or {}).get("trackId") or _c.get("videos")):
        continue
    _p = ROOT / "fiches" / (_f.stem + ".html")
    if _p.exists():
        _elig += 1
        if 'id="ep-tous"' not in _p.read_text(encoding="utf-8"):
            _sans += 1
if _elig and _sans > _elig * 0.02:
    _nr.append(f"fiches : « Tous les épisodes » absent sur {_sans}/{_elig} fiches (> 2 %)")
# Chaque critique renvoie vers sa fiche (boucle podcast <-> site, 24/08/2026)
_eps = [f for f in (ROOT / "episodes").glob("*.html")
        if 'http-equiv="refresh"' not in f.read_text(encoding="utf-8")]
_hs = {v.get("page") for v in json.loads((ROOT / "data" / "mc_reviews.json").read_text(encoding="utf-8")).values()
       if isinstance(v, dict) and v.get("hors_serie")}  # hors-serie : aucun contenu analyse, donc pas de fiche
_sans_fiche = [f.name for f in _eps if f.name not in _hs and "fiches/" not in f.read_text(encoding="utf-8")]
if _sans_fiche:
    _nr.append(f"{len(_sans_fiche)} critique(s) sans lien vers leur fiche : {_sans_fiche[:3]}")
for _m in _nr:
    err(_m)
if not _nr:
    print(f"  ✓ non-régression : accueil, annuaire, lecteur, Mystère, « Tous les épisodes » ({_elig - _sans}/{_elig}), critiques → fiche")
# Consolidation (02/12/2026) : ce que la Console posait apres coup est dans les pages.
from charte import JS_VIGNETTE as _JSV, SCRIPT_CONSOLE as _SCC, BOUTON_THEME as _BTH  # noqa: E402
_co = []
for _n in ("index.html", "catalogue.html", "comparer.html"):
    if (ROOT / _n).read_text(encoding="utf-8").count(_JSV) != 1:
        _co.append(f"{_n} : mcVignette (charte.JS_VIGNETTE) absent ou différent")
_acc = (ROOT / "index.html").read_text(encoding="utf-8")
if _acc.count("<!-- mc-disposition") != 1 or _acc.count("mcDispoGrille(document.getElementById('grid'))") != 1:
    _co.append("accueil : script mc-disposition absent ou double")
elif not (_acc.index("<!-- /du-jour -->") < _acc.index("<!-- mc-disposition") < _acc.index('id="search-input"')):
    _co.append("accueil : script mc-disposition mal placé (après le podcast du jour, avant la recherche)")
for _n in ("index.html", "catalogue.html", "palmares.html", "fiche.html"):
    _t = (ROOT / _n).read_text(encoding="utf-8")
    if _t.count(_SCC) != 1 or _t.count(_BTH) != 1:
        _co.append(f"{_n} : console.js ou bouton lune absent de l'en-tête")
for _m in _co:
    err(_m)
if not _co:
    print("  ✓ consolidation : disposition, vignettes et bouton lune écrits dans les pages")
# Consentement (10/12/2026) : Google Analytics ne se charge qu'apres « Accepter »
# (assets/consentement.js). Aucune page ne doit recharger le chargeur en dur, et
# toute page qui mesure (gtag) doit porter le bandeau. Voir charte.consentement().
from charte import CONSENTEMENT_LIEN as _CSL  # noqa: E402
_cs_dur, _cs_sans = [], []
for _f in ROOT.rglob("*.html"):
    if {".git", "node_modules", "scripts", "manifests"} & set(_f.relative_to(ROOT).parts):
        continue
    _t = _f.read_text(encoding="utf-8", errors="replace")
    if "googletagmanager.com/gtag/js" in _t:
        _cs_dur.append(_f.relative_to(ROOT).as_posix())
    elif "gtag(" in _t and _CSL not in _t:
        _cs_sans.append(_f.relative_to(ROOT).as_posix())
if not (ROOT / "assets" / "consentement.js").exists():
    err("consentement : assets/consentement.js absent")
if _cs_dur:
    err(f"consentement : {len(_cs_dur)} page(s) chargent Google Analytics sans consentement : {_cs_dur[:3]}")
if _cs_sans:
    err(f"consentement : {len(_cs_sans)} page(s) mesurent sans bandeau : {_cs_sans[:3]}")
if not (_cs_dur or _cs_sans):
    print("  ✓ consentement : Google Analytics chargé seulement après « Accepter » (bandeau sur toutes les pages mesurées)")
# Donnees personnelles du proprietaire (19/12/2026) : bloquant. Les mots
# interdits (nom de l'ordinateur, identifiants, nom de session Windows...) ne
# sont stockes qu'en empreintes SHA-256 : ce fichier public ne les revele pas.
# Ajouter une empreinte : hashlib.sha256(mot.lower().encode()).hexdigest()[:20]
import hashlib as _hl
_PERSO = {'2b87638665d7160af1e2', '361e3023ec26f9d6816c', '876aba7872e5baf04511', 'e0cec45ad0be4548ff58'}
_perso = []
for _f in ROOT.rglob("*"):
    if ".git" in _f.parts or not _f.is_file() or _f.suffix.lower() not in (
            ".html", ".json", ".js", ".css", ".xml", ".txt", ".py", ".md", ".yml", ".yaml", ".svg", ".webmanifest"):
        continue
    try:
        _mots = set(re.findall(r"[a-z0-9]+", _f.read_text(encoding="utf-8", errors="ignore").lower()))
    except OSError:
        continue
    if any(_hl.sha256(_m.encode()).hexdigest()[:20] in _PERSO for _m in _mots):
        _perso.append(str(_f.relative_to(ROOT)))
if _perso:
    err(f"donnees personnelles : {len(_perso)} fichier(s) contiennent un identifiant du proprietaire : {_perso[:5]}")
else:
    print("  ✓ donnees personnelles : aucun identifiant du proprietaire dans les fichiers publies")
# Index des mots des descriptions (21/12/2026) : la liste des mots ignores doit
# etre la meme dans le generateur et dans le moteur, sinon un mot tape ne
# trouverait rien ; et l'index doit exister.
_gm = re.search(r'MOTS_IGNORES = set\("""(.*?)"""', (ROOT / "scripts" / "generate_fiches.py").read_text(encoding="utf-8"), re.S)
_jm = re.search(r'var IGNORES = \{\};\s*"(.*?)"\.split', (ROOT / "assets" / "moteur-recherche.js").read_text(encoding="utf-8"), re.S)
_nm = len(list((ROOT / "data" / "mots").glob("*.json")))
if not _gm or not _jm or _gm.group(1).split() != _jm.group(1).split():
    err("recherche : mots ignores differents entre generate_fiches.py et moteur-recherche.js")
elif _nm < 200:
    err(f"recherche : index data/mots incomplet ({_nm} fichiers)")
else:
    print(f"  ✓ recherche : index des mots des descriptions ({_nm} fichiers), mots ignores identiques")
# Statuts (21/12/2026) : « Termine » exige une preuve ecrite ; valeurs connues.
_fins = json.loads((ROOT / "manifests" / "statuts-termines.json").read_text(encoding="utf-8"))
_sans = [s for s, v in _fins.items() if not v.get("preuve") or not re.fullmatch(r"\d{4}-\d\d-\d\d", v.get("date", ""))]
_cs = json.loads((ROOT / "data" / "catalog.json").read_text(encoding="utf-8"))
_faux = [c["slug"] for c in _cs if c.get("statut") not in (None, "cours", "inactif", "fini")
         or (c.get("statut") == "fini" and c["slug"] not in _fins) or (c.get("statut") == "inactif" and not c.get("depuis"))]
if _sans or _faux:
    err(f"statuts : fin sans preuve {_sans[:3]}, statut invalide {_faux[:3]}")
else:
    print(f"  ✓ statuts : {sum(1 for c in _cs if c.get('statut'))} contenus, {len(_fins)} fins annoncees avec preuve")
# Fiches a haut risque (23/12/2026) : un identifiant exclu ne revient jamais.
sys.path.insert(0, str(ROOT / "scripts"))
import exclusions as _ex  # noqa: E402
_rev = [p.name for _d in ("content", "content_intl") for p in (ROOT / "data" / _d).glob("*.json")
        if _ex.est_exclu(json.loads(p.read_text(encoding="utf-8-sig")))]
_rx_ex = re.compile(r"podcasts\.apple\.com/[^\"\s]*id(?:" + "|".join(sorted(_ex.EXCLUS)) + r")\b") if _ex.EXCLUS else None
if _rx_ex:
    _rev += [p.name for p in (ROOT / "fiches").glob("*.html") if _rx_ex.search(p.read_text(encoding="utf-8"))]
if _rev:
    err(f"exclusions : {len(_rev)} fiche(s) exclue(s) de retour, ex. {_rev[:3]}")
else:
    print(f"  ✓ exclusions : {len(_ex.EXCLUS)} identifiants a haut risque, aucun publie")
# Rapport non bloquant : critique publiee mais pas encore traduite en anglais
try:
    _en_pages = set(json.loads((ROOT / "i18n" / "en.json").read_text(encoding="utf-8")).get("pages", []))
    _non_trad = [f.name for f in _eps if "episodes/" + f.name not in _en_pages]
    if _non_trad:
        print(f"  ⚠ {len(_non_trad)} critique(s) sans traduction anglaise : {_non_trad[:3]} (i18n_extraire.py)")
except (OSError, ValueError):
    pass

# Textes de tiers (24/12/2026), bloquant : podcasts sans presentation d'editeur,
# aucun avis d'auditeur, dans les donnees comme sur les fiches ; pas de personnes
# citees sur les fiches liees a la sexualite (droits.py).
sys.path.insert(0, str(ROOT / "scripts"))
import droits as _dr  # noqa: E402
import presentations as _pz  # noqa: E402
_pn, _pe = 0, []
_tx, _pg, _ps, _pr, _npr = [], [], [], [], 0
_FAITS = re.compile(r"(?: (?:Rythme de publication :|Le catalogue compte|À écouter :|Dernière parution relevée en|"
                    r"[\d\s]+ épisodes)[^.]{0,90}\.)*")
for _dos in ("content", "content_intl"):
    for _p in (ROOT / "data" / _dos).glob("*.json"):
        _d = json.loads(_p.read_text(encoding="utf-8-sig"))
        _pod = _d.get("type") != "youtube"
        # Revue de presse : media, titre, date et lien ; rien d'autre, jamais le
        # texte de l'article ; ajout automatique interdit sur les fiches sensibles.
        for _a in _d.get("presse") or []:
            _npr += 1
            if (set(_a) - {"source", "titre", "url", "date", "jour", "resume"}
                    or not all(str(_a.get(_k) or "").strip() for _k in ("source", "titre", "url", "date"))
                    or not _a["url"].startswith("https://") or "news.google." in _a["url"] or "bing.com" in _a["url"]
                    or len(_a["titre"]) > 250 or len(_a.get("resume") or "") > 400
                    or (not _a.get("resume") and (_dr.sexualite(_d) or _d.get("avertissement")))):
                _pr.append(_p.stem)
        if "avis_publics" in _d or (_pod and "description" in _d):
            _tx.append(_p.stem)
        _f = ROOT / "fiches" / f"{_p.stem}.html"
        if not _f.exists():
            continue
        _h = _f.read_text(encoding="utf-8")
        # Extrait du flux officiel : court, sans lien, source affichee, jamais sur
        # une fiche sensible ou apres une demande de retrait, ni dans les balises.
        if 'class="mc-presentation"' in _h:
            _pn += 1
            _q = _html.unescape((re.search(r'<figure class="mc-presentation" data-i18n-non><blockquote>(.*?)</blockquote>', _h, re.S) or [0, ""])[1])
            if (not _pz.autorisee(_d) or not _q or len(_q) > _pz.MAXI or re.search(r"https?:|www\.|<", _q)
                    or 'class="mc-presentation-source"' not in _h or (_q[:60] in _html.unescape(_h.split("</head>")[0]) and " ".join(_pz._plat(_q[:60])[:-1]) not in " ".join(_pz._plat(" ".join([_d.get("title") or "", _d.get("author") or ""] + [str(_e.get("titre") or "") for _e in _d.get("episodes_recents") or [] if isinstance(_e, dict)]))))):
                _pe.append(_p.stem)
        if "Ce qu'en pense le public" in _h:
            _tx.append(_p.stem)
        if "Ailleurs dans l'annuaire" in _h and _dr.sexualite(_d):
            _ps.append(_p.stem)
        if 'class="mc-presentation"' in _h:
            if 'class="mc-fiche-texte"' in _h:      # l'extrait est seul
                _pe.append(_p.stem)
        elif _pod and not _dr.maison(_d):
            _m = re.search(r'<p class="mc-fiche-texte">(.*?)</p>', _h, re.S)
            _vu = " ".join(_html.unescape(_m.group(1)).split()) if _m else ""
            # Un compteur mis a jour apres la generation ne bloque pas le robot.
            _tete = " ".join(_dr._phrases(_d)[0].split())
            if not (_vu.startswith(_tete) and _FAITS.fullmatch(_vu[len(_tete):])):
                _pg.append(_p.stem)
for _nom, _l in (("texte d'editeur ou avis enregistre", _tx), ("presentation differente de nos faits", _pg),
                 ("personnes citees sur une fiche liee a la sexualite", _ps)):
    if _l:
        err(f"textes de tiers : {_nom}, {len(_l)} cas, ex. {sorted(set(_l))[:4]}")
if _pe:
    err(f"presentations : {len(_pe)} extrait(s) non conforme(s), ex. {sorted(_pe)[:4]}")
else:
    print(f"  ✓ presentations : {_pn} extraits courts des flux officiels, source et retrait affiches")
if _pr:
    err(f"revue de presse : {len(_pr)} article(s) non conforme(s), ex. {sorted(set(_pr))[:4]}")
else:
    print(f"  ✓ revue de presse : {_npr} article(s), source, date et lien presents")
if not (_tx or _pg or _ps):
    print("  ✓ textes de tiers : aucune presentation enregistree dans les donnees, aucun avis d'auditeur")

# Cle IndexNow (Bing) : sans ce fichier a la racine, tous les envois sont refuses.
import indexnow as _in  # noqa: E402
_kf = ROOT / f"{_in.CLE}.txt"
if not _kf.exists() or _kf.read_text(encoding="utf-8").strip() != _in.CLE:
    err("IndexNow : fichier de cle absent ou different de scripts/indexnow.py")

# Ordre de l'accueil (30/12/2026) : les 60 premieres entrees de la liste legere
# sont les cartes affichees. 4 dernieres critiques, puis une sur quatre au plus.
import ordre_accueil as _oa  # noqa: E402
_ep = {s: int(e) for s, e in re.findall(r'^\s*"([a-z0-9-]+)":\{ep:(\d+),',
                                        (ROOT / "index.html").read_text(encoding="utf-8"), re.M)}
_une = data.get("catalog-lite.json", [])[:_oa.PAGE]
_tete = [_ep.get(c["slug"], 0) for c in _une[:_oa.TETE]]
_nb = sum(c["slug"] in _ep for c in _une)
if _tete != sorted(set(_ep.values()), reverse=True)[:_oa.TETE]:
    err(f"accueil : la 1re rangee n'est pas celle des dernieres critiques (episodes {_tete})")
if len(_une) < _oa.PAGE or _nb > _oa.TETE + (_oa.PAGE - _oa.TETE) // _oa.RYTHME:
    err(f"accueil : {_nb} critiques sur les {len(_une)} premieres cartes")
if any(c.get("desirs") for c in _une):
    err("accueil : fiche « Desirs » parmi les premieres cartes")
if not any(e.startswith("accueil : ") for e in errors):
    print(f"  ✓ accueil : {_nb} critiques sur les {len(_une)} premieres cartes")

# Avis des auditeurs (01/01/2027) : champs autorises seulement, et le bloc sur
# toutes les fiches critiquees, nulle part ailleurs, sans donnee structuree.
import avis_auditeurs as _av  # noqa: E402
_mc = {_v["slug"] for _v in json.loads((ROOT / "data" / "mc_reviews.json").read_text(encoding="utf-8")).values()
       if _v.get("note") is not None and _v.get("slug")}
try:
    _avis = _av.lire()
    _da = _av.erreurs(_avis, _mc)
except (OSError, ValueError, AttributeError) as _e:
    _avis, _da = {}, [f"fichier illisible ({_e})"]
_vus = 0
for _p in (ROOT / "fiches").glob("*.html"):
    _h = _p.read_text(encoding="utf-8")
    _a_bloc = 'id="avis-auditeurs"' in _h
    _vus += _a_bloc
    if _a_bloc != ('id="critique"' in _h):
        _da.append(f"{_p.stem} : bloc absent ou de trop")
    elif _a_bloc and _h.count('class="mca-avis"') != len(_avis.get(_p.stem) or []):
        _da.append(f"{_p.stem} : avis affichés différents du fichier")
if _da:
    err(f"avis des auditeurs : {len(_da)} défaut(s), ex. {_da[:3]}")
else:
    print(f"  ✓ avis des auditeurs : {sum(map(len, _avis.values()))} avis, bloc sur {_vus} fiches critiquées")

if errors:
    print(f"\n{len(errors)} erreur(s).")
    sys.exit(1)
print("\nValidation OK.")
