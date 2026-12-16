#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""« Ils en parlent » (11-12/12/2026) : une page par sujet validé par
scripts/sujets.py (data/_sujets.json), qui liste les épisodes de podcasts et
les vidéos YouTube francophones dont le TITRE cite ce sujet.

Rien n'est inventé : chaque ligne est un vrai titre d'épisode, sa date, son
émission. ▶ lit l'épisode lui-même quand son fichier est connu (flux public
de l'auteur, ou vidéo YouTube) ; sinon, la ligne mène à la fiche.

Règles (décision de l'utilisateur du 12/12/2026) :
- une page si le sujet est cité par au moins 10 émissions ;
- les animateurs sont exclus : une personne qui anime un podcast ou une
  chaîne de l'annuaire (son nom en est l'auteur), ou que Wikipédia présente
  comme animateur, présentateur, chroniqueur, vidéaste, streameur ou
  influenceur. Une personnalité qui a sa propre chaîne (un responsable
  politique) garde sa page, sans les épisodes de sa propre chaîne ;
- archive (data/sujets_archive.json) : les épisodes repérés sont gardés d'une
  nuit à l'autre, les flux ne montrant que les derniers. Une page publiée
  n'est jamais retirée (pas d'URL cassée).

Écrit aussi data/sujets_fiches.json (fiche -> sujets), lu par
generate_fiches.py pour la ligne « Ils en parlent aussi » des fiches, et tient
le sitemap à jour (lastmod changé seulement si la page a changé).

Usage : python scripts/generate_sujets.py
"""
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from charte import appliquer as charte_appliquer, src_vignette  # noqa: E402
from entites import cle  # noqa: E402
import sujets as S  # noqa: E402

ROOT = Path(__file__).parent.parent
BASE = "https://www.mediacritic.fr"
GA = "G-3W2VTTEWG8"
DOSSIER = ROOT / "sujets"
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def h(s):
    return html.escape(str(s or ""), quote=True)


def slugifier(nom):
    n = unicodedata.normalize("NFD", nom)
    n = "".join(c for c in n if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", n).strip("-")


def date_fr(d):
    try:
        a, m, j = d.split("-")
        return f"{int(j)} {MOIS[int(m) - 1]} {a}"
    except (ValueError, IndexError):
        return d or ""


def nombre(n):
    return f"{n:,}".replace(",", " ")


def indexer(par):
    """Une seule normalisation par épisode, et un index par mot : sans lui,
    1 400 sujets × 200 000 titres prenaient plus de dix minutes."""
    eps, par_mot = [], {}
    for slug, em in par.items():
        for e in em["eps"].values():
            ct = " " + cle(e["t"]) + " "
            n = len(eps)
            eps.append((slug, e, ct))
            for m in set(ct.split()):
                par_mot.setdefault(m, []).append(n)
    return eps, par_mot


def collecter(index, cles):
    """Épisodes dont le titre cite l'une des clés du sujet, du plus récent au plus ancien."""
    eps, par_mot = index
    out, vus = [], set()
    for k in cles:
        mots = k.split()
        if not mots:
            continue
        motif = " " + k + " "
        # Candidats : les épisodes qui contiennent le mot le plus rare de la clé.
        rare = min(mots, key=lambda m: len(par_mot.get(m, ())))
        for n in par_mot.get(rare, ()):
            slug, e, ct = eps[n]
            if motif in ct and (slug, ct) not in vus:
                vus.add((slug, ct))
                out.append(dict(e, slug=slug))
    out.sort(key=lambda e: e.get("d") or "", reverse=True)
    return out


def page(sujet, eps, cat, nb_lues, voisins=()):
    nom = sujet["nom"]
    slug = slugifier(nom)
    ems = {}
    for e in eps:
        ems.setdefault(e["slug"], []).append(e)
    nb_pod = sum(1 for s in ems if (cat.get(s) or {}).get("type") != "youtube")
    nb_yt = len(ems) - nb_pod
    titre = f"{nom} en podcast et sur YouTube : {len(eps)} épisodes"
    if len(titre) > 60:
        titre = f"{nom} en podcast : {len(eps)} épisodes"
    desc = (f"{len(eps)} épisodes de {len(ems)} podcasts et chaînes YouTube francophones "
            f"parlent de {nom}. À écouter ici, du plus récent au plus ancien.")[:160]

    # Les émissions qui en parlent le plus (nos critiques d'abord à égalité).
    top = sorted(ems.items(), key=lambda x: (-len(x[1]), -((cat.get(x[0]) or {}).get("mcNote") or 0)))[:8]
    cartes = []
    for s, l in top:
        c = cat.get(s) or {}
        note = f'<span class="sj-mc">MC {str(c["mcNote"]).replace(".", ",")}</span>' if c.get("mcNote") is not None else ""
        cartes.append(
            f'<li><a class="sj-em" href="/fiches/{h(s)}.html">'
            f'<img {src_vignette(c.get("image"))} alt="" width="56" height="56" loading="lazy" decoding="async" />'
            f'<span class="sj-em-tx"><span class="sj-em-t">{h(c.get("title") or s)}</span>'
            f'<span class="sj-em-n">{len(l)} épisode{"s" if len(l) > 1 else ""} {note}</span></span></a></li>')

    lignes = []
    for e in eps:
        c = cat.get(e["slug"]) or {}
        jouer = ""
        if e.get("a") or e.get("v"):
            typ, src = ("youtube", e["v"]) if e.get("v") else ("audio", e["a"])
            jouer = (f'<span class="mc-ec sj-ec"><button type="button" class="mc-ec-btn mc-ec-play" data-sj-type="{typ}" '
                     f'data-sj-src="{h(src)}" aria-label="Écouter « {h(e["t"])} »">▶</button>'
                     f'<button type="button" class="mc-ec-btn mc-ec-add" data-sj-ajout aria-label="Ajouter « {h(e["t"])} » à ma liste">+</button></span>')
        lignes.append(
            f'<li data-sj-emission="{h(c.get("title") or e["slug"])}" data-sj-fiche="{h(e["slug"])}" data-sj-image="{h(c.get("image"))}" data-sj-date="{h(e.get("d"))}" data-sj-titre="{h(e["t"])}">'
            f'<span class="sj-d">{h(date_fr(e.get("d")))}</span>'
            f'<span class="sj-tx"><span class="sj-t">{h(e["t"])}</span>'
            f'<a class="sj-o" href="/fiches/{h(e["slug"])}.html">{h(c.get("title") or e["slug"])}</a></span>{jouer}</li>')

    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": f"{BASE}/sujets/{slug}.html", "url": f"{BASE}/sujets/{slug}.html",
         "name": titre, "description": desc, "inLanguage": "fr-FR", "about": {"@type": "Thing", "name": nom,
         "sameAs": "https://fr.wikipedia.org/wiki/" + sujet["wiki"].replace(" ", "_")},
         "isPartOf": {"@id": BASE + "/#annuaire"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MediaCritic", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Ils en parlent", "item": f"{BASE}/sujets/index.html"},
            {"@type": "ListItem", "position": 3, "name": nom, "item": f"{BASE}/sujets/{slug}.html"}]}]}

    bloc_voisins = ""
    if voisins:
        bloc_voisins = ('<h2>Dans les mêmes émissions</h2><p class="sj-voisins">' + " · ".join(
            f'<a href="/sujets/{h(sl)}.html">{h(n)}</a>' for n, sl in voisins) + "</p>")
    plus_ancien = date_fr(min((e.get("d") or "9") for e in eps))
    p = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{h(titre)} | MediaCritic</title>
<meta name="description" content="{h(desc)}" />
<meta name="robots" content="index, follow, max-image-preview:large" />
<meta name="referrer" content="strict-origin-when-cross-origin" />
<link rel="canonical" href="{BASE}/sujets/{slug}.html" />
<meta property="og:type" content="website" />
<meta property="og:url" content="{BASE}/sujets/{slug}.html" />
<meta property="og:title" content="{h(titre)}" />
<meta property="og:description" content="{h(desc)}" />
<meta property="og:image" content="{BASE}/assets/banner.png" />
<meta property="og:locale" content="fr_FR" />
<link rel="icon" href="/assets/logo.png" type="image/png" />
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>
.sj{{max-width:860px;margin:0 auto;padding:28px clamp(16px,4vw,32px) 60px}}
.sj-ariane{{font:500 13px var(--cs-mono,monospace);color:var(--mc-text-2);margin-bottom:10px}}
.sj-ariane a{{color:var(--cs-orange-txt,#c2410c)}}
.sj h1{{font-size:clamp(28px,5vw,44px);line-height:1.1;margin:0 0 12px}}
.sj-chapo{{color:var(--mc-text-2);line-height:1.6;margin:0 0 22px;max-width:680px}}
.sj-chiffres{{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 30px}}
.sj-chiffres span{{background:var(--cs-noir,#121212);color:#f2f0eb;border-radius:12px;padding:10px 14px;font:600 13px var(--cs-mono,monospace)}}
.sj-chiffres b{{display:block;font-size:24px;color:#ff7a45}}
.sj h2{{font-size:20px;margin:34px 0 12px}}
.sj-ems{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}}
.sj-em{{display:flex;gap:10px;align-items:center;padding:8px;border-radius:12px;background:var(--cs-touche,#f6f5f1);border:1px solid var(--mc-line,#ddd);color:inherit;text-decoration:none}}
.sj-em img{{width:56px;height:56px;border-radius:10px;object-fit:cover;flex:none;background:var(--cs-panneau,#eee)}}
.sj-em-tx{{min-width:0;display:flex;flex-direction:column;gap:3px}}
.sj-em-t{{font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.sj-em-n{{font-size:13px;color:var(--mc-text-2)}}
.sj-mc{{font:700 11px var(--cs-mono,monospace);color:var(--cs-orange-txt,#c2410c)}}
.sj-liste{{list-style:none;margin:0;padding:0}}
.sj-liste li{{display:flex;gap:12px;align-items:center;padding:10px 4px;border-bottom:1px solid var(--mc-line,#ddd)}}
.sj-d{{flex:none;width:92px;font:500 12px var(--cs-mono,monospace);color:var(--mc-text-2)}}
.sj-tx{{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}}
.sj-t{{font-weight:600;line-height:1.35}}
.sj-o{{font-size:13px;color:var(--cs-orange-txt,#c2410c);text-decoration:none}}
.sj-o:hover{{text-decoration:underline}}
.sj-ec{{flex:none;display:flex;gap:6px}}
.sj-voisins{{line-height:1.9}}.sj-voisins a{{color:var(--cs-orange-txt,#c2410c);font-weight:600}}
.sj-note{{margin-top:26px;font-size:13px;color:var(--mc-text-2);line-height:1.6}}
@media(max-width:560px){{.sj-liste li{{flex-wrap:wrap}}.sj-d{{width:100%}}}}
</style>
</head>
<body>
<nav></nav>
<main class="sj">
  <p class="sj-ariane"><a href="/">MediaCritic</a> › <a href="/sujets/index.html">Ils en parlent</a> › {h(nom)}</p>
  <h1>{h(nom)} en podcast et sur YouTube</h1>
  <p class="sj-chapo">Les épisodes de podcasts et les vidéos YouTube francophones qui parlent de
  <strong>{h(nom)}</strong>, repérés dans les titres de {nombre(nb_lues)} émissions de
  <a href="/catalogue.html">notre annuaire</a>. Du plus récent au plus ancien ; ▶ lance l'épisode ici même.</p>
  <div class="sj-chiffres"><span><b>{len(eps)}</b>épisodes</span><span><b>{nb_pod}</b>podcasts</span><span><b>{nb_yt}</b>chaînes YouTube</span></div>
  <h2>Les émissions qui en parlent le plus</h2>
  <ul class="sj-ems">{"".join(cartes)}</ul>
  <h2>Tous les épisodes</h2>
  <ul class="sj-liste" id="sj-liste">{"".join(lignes)}</ul>
  {bloc_voisins}
  <p class="sj-note">Liste établie automatiquement à partir des flux publics des émissions, depuis le
  {h(plus_ancien)}, et mise à jour chaque nuit. Un épisode est retenu quand son titre cite {h(nom)}.
  Une erreur ? <a href="/contact.html">Dites-le-nous</a>.</p>
</main>
<footer></footer>
<script async src="https://www.googletagmanager.com/gtag/js?id={GA}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA}');</script>
<script defer src="/assets/sujets.js"></script>
</body>
</html>"""
    p, etat = charte_appliquer(p, "sujets")
    assert etat is not None, "charte non appliquee"
    return slug, p


MIN_PAGE = 10           # émissions distinctes (décision du 12/12/2026)
ARCHIVE = ROOT / "data" / "sujets_archive.json"
FICHES_IDX = ROOT / "data" / "sujets_fiches.json"
SITEMAP = ROOT / "sitemap.xml"
_METIER_HOTE = re.compile(r"\b(animat(eur|rice)|présentat(eur|rice)|chroniqueu(r|se)|vidéaste|youtubeu(r|se)|"
                          r"streameu(r|se)|influenceu(r|se)|podcasteu(r|se))\b", re.I)
_PAS_PERSONNE = re.compile(r"^(série|film|jeu|franchise|personnage|roman|album|groupe|émission|label|marque|"
                           r"entreprise|compagnie|maison|parc|complexe|stade|festival|concours|soirée|évènement|"
                           r"guide|art|type|terme|modèle|genre|console|gamme|casque|régie|établissement|pays|ville|"
                           r"rue|pôle|tour|union|sous-continent|partie|région|nom|page|technique|artefacts|"
                           r"présentations|convention|finale|compétition|chambre|suite|tournoi)\b", re.I)
_POLITIQUE = re.compile(r"\b(politique|homme d'État|femme d'État|dirigeant)\b", re.I)


def est_personne(desc):
    return bool(desc) and not _PAS_PERSONNE.search(desc.strip())


def propres_emissions(sujet, cat):
    """Émissions de l'annuaire dont la personne est l'auteur (sa propre émission)."""
    motifs = [" " + k + " " for k in sujet["cles"]]
    return {sl for sl, i in cat.items() if any(m in " " + cle(i.get("author") or "") + " " for m in motifs)}


def animateur(sujet, cat):
    """Raison d'exclure (texte), ou None."""
    desc = sujet.get("description") or ""
    if not est_personne(desc):
        return None
    # « animateur de dessins animés » (Walt Disney) n'est pas un animateur d'émission.
    if _METIER_HOTE.search(desc.replace("dessins animés", "")) and "dessins animés" not in desc:
        return "Wikipédia : " + desc
    if propres_emissions(sujet, cat) and not _POLITIQUE.search(desc):
        return "anime une émission de l'annuaire"
    return None


def maj_sitemap(urls_changees, urls_toutes):
    """Ajoute les URLs absentes ; rafraîchit le lastmod des pages qui ont changé."""
    from datetime import date
    jour = date.today().isoformat()
    raw = SITEMAP.read_text(encoding="utf-8")
    presentes = set(re.findall(r"<loc>([^<]+)</loc>", raw))
    n = 0
    for u in urls_changees & presentes:
        raw, k = re.subn(r"(<loc>" + re.escape(u) + r"</loc><lastmod>)[^<]*", lambda m: m.group(1) + jour, raw)
        n += k
    nouvelles = sorted(u for u in urls_toutes if u not in presentes)
    if nouvelles:
        bloc = "".join(f"  <url><loc>{u}</loc><lastmod>{jour}</lastmod><changefreq>weekly</changefreq>"
                       f"<priority>0.6</priority></url>\n" for u in nouvelles)
        raw = raw.replace("</urlset>", bloc + "</urlset>", 1)
    SITEMAP.write_text(raw, encoding="utf-8")
    return len(nouvelles), n


def ecrire(chemin, contenu):
    """Écrit seulement si le contenu change ; renvoie True si changé."""
    if chemin.exists() and chemin.read_text(encoding="utf-8") == contenu:
        return False
    chemin.write_text(contenu, encoding="utf-8")
    return True


def hub(pages, cat):
    """Page d'accueil « Ils en parlent » : tous les sujets, par nombre d'émissions."""
    total = sum(p["eps"] for p in pages)
    titre = "Ils en parlent : les sujets des podcasts et de YouTube"
    desc = (f"{len(pages)} sujets (personnalités, films, jeux, lieux…) et les {nombre(total)} épisodes "
            f"de podcasts et vidéos YouTube francophones qui en parlent.")[:160]
    lis = "".join(f'<li><a href="/sujets/{h(p["slug"])}.html"><b>{h(p["nom"])}</b>'
                  f'<span>{p["ems"]} émissions · {p["eps"]} épisodes</span></a></li>'
                  for p in sorted(pages, key=lambda p: (-p["ems"], p["nom"])))
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": f"{BASE}/sujets/index.html", "url": f"{BASE}/sujets/index.html",
         "name": titre, "description": desc, "inLanguage": "fr-FR", "isPartOf": {"@id": BASE + "/#annuaire"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MediaCritic", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Ils en parlent", "item": f"{BASE}/sujets/index.html"}]}]}
    p = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{h(titre)} | MediaCritic</title>
<meta name="description" content="{h(desc)}" />
<meta name="robots" content="index, follow" />
<meta name="referrer" content="strict-origin-when-cross-origin" />
<link rel="canonical" href="{BASE}/sujets/index.html" />
<meta property="og:type" content="website" />
<meta property="og:url" content="{BASE}/sujets/index.html" />
<meta property="og:title" content="{h(titre)}" />
<meta property="og:description" content="{h(desc)}" />
<meta property="og:image" content="{BASE}/assets/banner.png" />
<meta property="og:locale" content="fr_FR" />
<link rel="icon" href="/assets/logo.png" type="image/png" />
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>
.sj{{max-width:960px;margin:0 auto;padding:28px clamp(16px,4vw,32px) 60px}}
.sj-ariane{{font:500 13px var(--cs-mono,monospace);color:var(--mc-text-2);margin-bottom:10px}}
.sj-ariane a{{color:var(--cs-orange-txt,#c2410c)}}
.sj h1{{font-size:clamp(28px,5vw,44px);line-height:1.1;margin:0 0 12px}}
.sj-chapo{{color:var(--mc-text-2);line-height:1.6;margin:0 0 26px;max-width:700px}}
.sj-tous{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:8px}}
.sj-tous a{{display:flex;flex-direction:column;gap:2px;padding:10px 12px;border-radius:10px;background:var(--cs-touche,#f6f5f1);border:1px solid var(--mc-line,#ddd);color:inherit;text-decoration:none}}
.sj-tous a:hover b{{color:var(--cs-orange-txt,#c2410c)}}
.sj-tous span{{font-size:12px;color:var(--mc-text-2)}}
</style>
</head>
<body>
<nav></nav>
<main class="sj">
  <p class="sj-ariane"><a href="/">MediaCritic</a> › Ils en parlent</p>
  <h1>Ils en parlent</h1>
  <p class="sj-chapo">Les personnalités, films, jeux, lieux et événements dont parlent les podcasts et
  les chaînes YouTube francophones de <a href="/catalogue.html">notre annuaire</a>. Pour chaque sujet,
  les épisodes qui le citent dans leur titre, à écouter ici même. Un sujet apparaît quand au moins
  {MIN_PAGE} émissions différentes en parlent. À lire aussi :
  <a href="/bilan-podcast-francophone-2026.html">Le bilan 2026 du podcast francophone en chiffres</a>.</p>
  <ul class="sj-tous">{lis}</ul>
</main>
<footer></footer>
</body>
</html>"""
    p, etat = charte_appliquer(p, "sujets")
    assert etat is not None, "charte non appliquee"
    return p


def main():
    sujets = json.loads((ROOT / "data" / "_sujets.json").read_text(encoding="utf-8"))
    cat = {i["slug"]: i for i in json.loads((ROOT / "data" / "catalog.json").read_text(encoding="utf-8"))}
    archive = json.loads(ARCHIVE.read_text(encoding="utf-8")) if ARCHIVE.exists() else {}
    par = S.episodes()
    index = indexer(par)
    DOSSIER.mkdir(exist_ok=True)
    retenus, exclus = [], []
    for s in sujets.values():
        slug = slugifier(s["nom"])
        raison = animateur(s, cat)
        if raison and slug not in archive:       # une page déjà publiée n'est jamais retirée
            exclus.append((s["nom"], raison))
            continue
        a_exclure = propres_emissions(s, cat) if est_personne(s.get("description")) else set()
        vus = archive.get(slug, {}).get("eps", {})
        for e in collecter(index, s["cles"]):
            if e["slug"] in a_exclure or e["slug"] not in cat:
                continue
            k = e["slug"] + "|" + cle(e["t"])
            ancien = vus.get(k, {})
            vus[k] = {"t": e["t"], "d": e.get("d") or ancien.get("d"), "slug": e["slug"],
                      "a": e.get("a") or ancien.get("a"), "v": e.get("v") or ancien.get("v")}
        vus = {k: v for k, v in vus.items() if v["slug"] in cat}   # fiche supprimée : épisode retiré
        ems = {v["slug"] for v in vus.values()}
        if len(ems) >= MIN_PAGE or slug in archive:
            archive[slug] = {"nom": s["nom"], "eps": vus}
            retenus.append((s, slug, vus))
    # Voisins : sujets qui partagent le plus d'émissions (maillage entre pages).
    ems_de = {slug: {v["slug"] for v in vus.values()} for _, slug, vus in retenus}
    noms = {slug: s["nom"] for s, slug, _ in retenus}
    changees, toutes, pages, par_fiche = set(), set(), [], {}
    for s, slug, vus in retenus:
        eps = sorted(({k: v[k] for k in ("t", "d", "a", "v", "slug") if v.get(k)} for v in vus.values()),
                     key=lambda e: e.get("d") or "", reverse=True)
        voisins = sorted((o for o in ems_de if o != slug and len(ems_de[o] & ems_de[slug]) >= 2),
                         key=lambda o: (-len(ems_de[o] & ems_de[slug]), noms[o]))[:8]
        _, contenu = page(s, eps, cat, len(par), [(noms[o], o) for o in voisins])
        url = f"{BASE}/sujets/{slug}.html"
        toutes.add(url)
        if ecrire(DOSSIER / f"{slug}.html", contenu):
            changees.add(url)
        pages.append({"nom": s["nom"], "slug": slug, "eps": len(eps), "ems": len(ems_de[slug])})
        for f in ems_de[slug]:
            par_fiche.setdefault(f, []).append((len(ems_de[slug]), s["nom"], slug))
    url_hub = f"{BASE}/sujets/index.html"
    toutes.add(url_hub)
    if ecrire(DOSSIER / "index.html", hub(pages, cat)):
        changees.add(url_hub)
    # Pages de maquette jamais publiées et plus retenues : retirées.
    for f in DOSSIER.glob("*.html"):
        if f"{BASE}/sujets/{f.name}" not in toutes:
            f.unlink()
    ARCHIVE.write_text(json.dumps(archive, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    idx = {f: [[n, sl] for _, n, sl in sorted(l, key=lambda x: (-x[0], x[1]))[:6]] for f, l in sorted(par_fiche.items())}
    ecrire(FICHES_IDX, json.dumps(idx, ensure_ascii=False, separators=(",", ":"), sort_keys=True))
    nouvelles, redatees = maj_sitemap(changees, toutes)
    print(f"sujets : {len(pages)} pages ({sum(p['eps'] for p in pages)} épisodes), {len(changees)} modifiée(s), "
          f"{nouvelles} ajoutée(s) au sitemap, {redatees} lastmod rafraîchi(s) ; {len(idx)} fiches liées ; "
          f"{len(exclus)} animateur(s) exclu(s)")
    if "--rapport" in sys.argv:
        for n, r in sorted(exclus):
            print(f"  exclu : {n} — {r}")


if __name__ == "__main__":
    main()
