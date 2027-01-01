#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
« Ce qu'en dit la presse », rempli chaque nuit pour tout le catalogue,
francais et etranger (demande de l'utilisateur, 01/01/2027).

Principe : on lit les flux RSS que les medias publient EUX-MEMES, et on cherche
nos emissions dans les titres. Une quarantaine de lectures par nuit couvrent
donc toutes les fiches. Jamais les flux de Google Actualites ni de Bing : leurs
conditions interdisent toute reprise sur un site.

Ce qui est garde : titre, media, date, adresse. Jamais le texte de l'article,
et aucun resume ecrit par une machine. Les articles saisis a la main (champ
`resume`) passent devant et ne sont jamais modifies.

Regles (un lien suppose ruine la credibilite) :
  - le NOM de l'emission est dans le titre, entre guillemets ou accole au mot
    podcast / chaine, ou c'est une chaine tres suivie dans un titre qui parle
    de YouTube ; un nom fait de mots courants ne suffit jamais seul ;
  - langue du media = langue de la fiche ; un nom porte par deux fiches de
    cette langue est ignore ;
  - ni proces, ni accusation, ni deces, ni vie privee : ces sujets demandent
    une relecture humaine (et la reponse de la personne) ;
  - jamais sur une fiche liee a la sexualite, signalee ou retiree.

Usage : python scripts/presse_flux.py [--dry-run]
"""
import argparse
import html
import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).parent))
import droits  # noqa: E402
import independance  # noqa: E402

ROOT = Path(__file__).parent.parent
MAXI = 4            # articles du robot par fiche, les plus recents
AGE_MAX = 400       # jours : un article plus vieux n'est pas ajoute
MOIS = droits.MOIS

# (langue, media affiche, adresse, flux consacre aux podcasts ou a YouTube)
FLUX = [
    ("fr", "Télérama", "https://www.telerama.fr/rss/radio.xml", 1),
    ("fr", "Le Monde", "https://www.lemonde.fr/actualite-medias/rss_full.xml", 0),
    ("fr", "Le Monde", "https://www.lemonde.fr/culture/rss_full.xml", 0),
    ("fr", "Le Figaro", "https://www.lefigaro.fr/rss/figaro_medias.xml", 0),
    ("fr", "Le Figaro", "https://www.lefigaro.fr/rss/figaro_culture.xml", 0),
    ("fr", "Les Gens d'Internet", "https://gensdinternet.fr/feed/", 0),
    ("fr", "Numerama", "https://www.numerama.com/feed/", 0),
    ("fr", "Konbini", "https://www.konbini.com/feed/", 0),
    ("fr", "20 Minutes", "https://www.20minutes.fr/feeds/rss-culture.xml", 0),
    ("fr", "La Lettre Pro", "https://www.lalettre.pro/xml/syndication.rss", 0),
    ("fr", "CB News", "https://www.cbnews.fr/rss.xml", 0),
    ("fr", "L'ADN", "https://www.ladn.eu/feed/", 0),
    ("fr", "Slate", "https://www.slate.fr/rss.xml", 0),
    ("fr", "JeuxVideo.com", "https://www.jeuxvideo.com/rss/rss.xml", 0),
    ("fr", "franceinfo", "https://www.franceinfo.fr/culture.rss", 0),
    ("fr", "RTS", "https://www.rts.ch/info/culture/?format=rss/news", 0),
    ("fr", "Libération", "https://www.liberation.fr/arc/outboundfeeds/rss/category/culture/?outputType=xml", 0),
    ("en", "Podnews", "https://podnews.net/rss", 1),
    ("en", "The Guardian", "https://www.theguardian.com/tv-and-radio/podcasts/rss", 1),
    ("en", "The Guardian", "https://www.theguardian.com/media/podcasting/rss", 1),
    ("en", "Inside Radio", "https://www.insideradio.com/search/?f=rss&t=article&l=50", 0),
    ("en", "The Hollywood Reporter", "https://www.hollywoodreporter.com/t/podcasts/feed/", 1),
    ("en", "Variety", "https://variety.com/t/podcasts/feed/", 1),
    ("en", "Deadline", "https://deadline.com/tag/podcast/feed/", 1),
    ("en", "Tubefilter", "https://www.tubefilter.com/feed/", 0),
    ("en", "Nieman Lab", "https://www.niemanlab.org/feed/", 0),
    ("en", "The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Arts.xml", 0),
    ("es", "El País", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/television/portada", 0),
    ("es", "La Vanguardia", "https://www.lavanguardia.com/rss/television.xml", 0),
    ("es", "El Mundo", "https://www.elmundo.es/rss/television.xml", 0),
    ("de", "DWDL", "https://www.dwdl.de/rss/allethemen.xml", 0),
    ("de", "Der Spiegel", "https://www.spiegel.de/kultur/index.rss", 0),
    ("de", "Übermedien", "https://uebermedien.de/feed/", 0),
    ("it", "Il Fatto Quotidiano", "https://www.ilfattoquotidiano.it/feed/", 0),
    ("it", "Corriere della Sera", "https://www.corriere.it/rss/spettacoli.xml", 0),
    ("pt", "g1", "https://g1.globo.com/rss/g1/pop-arte/", 0),
    ("pt", "UOL", "https://rss.uol.com.br/feed/entretenimento.xml", 0),
    ("pt", "Folha de S.Paulo", "https://feeds.folha.uol.com.br/ilustrada/rss091.xml", 0),
    ("pt", "Observador", "https://observador.pt/feed/", 0),
]

# Plateformes, chaines de television et radios : leur nom dans un titre ne dit pas
# que l'article parle de LEUR fiche.
MARQUES = {"netflix", "spotify", "youtube", "apple", "disney", "amazon", "hbo", "bbc", "bbc news", "cnn", "fox news",
           "nbc news", "abc news", "msnbc", "espn", "rtve", "rai", "zdf", "ard", "wdr", "globo", "sbt", "record",
           "tve", "dw", "sky", "vice", "vox", "ted", "wired", "the new york times", "the guardian", "el pais",
           "la repubblica", "corriere della sera", "der spiegel", "marvel", "nba", "nfl", "uefa", "fifa", "formula 1"}
CONTEXTE = r"(?:podcast\w*|podcasteur\w*|podcasteuse\w*|balado\w*)"
CHAINE = r"(?:youtub\w*|chaine|channel|canal|kanal|canale)"
# Radicaux, sans accent, six langues. Volontairement large : on prefere rater un article.
RESERVES = re.compile(
    r"\b(?:mort|morte|deces|deced|tue|suicid|meurtr|assassin|accus|plainte|proces\b|tribunal|justice|condamn|"
    r"mis en examen|garde a vue|enquete (?:judic|pour|contre|visant)|viol\b|viole|violen|agress|vibro|porno|erotiq|sexe|drogu|gagne|revenu|salaire|harcel|sexuel|sexis|racis|antisem|"
    r"polemi|scandal|derap|escroqu|arnaqu|fraud|couple|enceinte|divorc|separ|maladie|cancer|burn|"
    r"dead\b|death|died|dies|murder|kill|lawsuit|sued|sues|suing|alleg|charg|arrest|convict|guilty|abus|assault|harass|"
    r"rape|racism|scam|controvers|backlash|pregnan|engaged|married|wedding|"
    r"muert|muere|fallec|denunci|acusa|juicio|condena|acoso|abuso|embaraz|estafa|polemic|"
    r"tot\b|tod\b|gestorben|stirbt|klage|vorwurf|vorwurfe|anklage|prozess|missbrauch|belastig|schwanger|trennung|betrug|"
    r"morto|morta|morte|accusa|processo|indagat|arrest|abusi|incinta|truffa|"
    r"morre|morreu|acusad|processad|preso\b|presa\b|assedio|gravida|golpe)", re.I)


def plat(s):
    s = unicodedata.normalize("NFD", (s or "").replace("œ", "oe").replace("Œ", "Oe").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def noms_de(titre):
    """Nom entier, et nom court avant « : », « - » ou « | » s'il fait au moins deux mots."""
    out = [plat(titre)]
    tete = re.split(r"\s+[-–—|]\s+|\s*[:(\[]\s*", titre or "")[0]
    if tete and plat(tete) != out[0] and len(plat(tete).split()) >= 2:
        out.append(plat(tete))
    return [n for n in out if len(n) >= 4 and not n.isdigit()]


def catalogue():
    """{(langue, nom): [fiche]} et les mots courants du catalogue."""
    index, courants, fiches = {}, Counter(), {}
    for dos in ("content", "content_intl"):
        for p in sorted((ROOT / "data" / dos).glob("*.json")):
            brut = p.read_text(encoding="utf-8-sig")
            d = json.loads(brut)
            for t in [d.get("title")] + [e.get("titre") for e in d.get("episodes_recents") or [] if isinstance(e, dict)]:
                courants.update({plat(m) for m in re.findall(r"(?<![\w'’])[a-zà-ÿ]{3,}", t or "")})
            if d.get("retiree") or d.get("avertissement") or droits.sexualite(d):
                continue
            if plat(d.get("title")) in MARQUES:
                continue
            if dos == "content" and d.get("type") == "youtube" and not independance.est_independant(d):
                continue
            fiches[d["slug"]] = (p, d, brut)
            for n in noms_de(d.get("title")):
                index.setdefault((d.get("langue") or "fr", n), []).append(d["slug"])
    return index, {m for m, k in courants.items() if k >= 3}, fiches


def lire(f):
    langue, media, url, dedie = f
    r = subprocess.run(["curl", "-sL", "--compressed", "--max-time", "15", "-A",
                        "MediaCriticBot/1.0 (+https://www.mediacritic.fr)", url], capture_output=True)
    x, out = r.stdout.decode("utf-8", "replace"), []
    nu = lambda s: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(
        re.sub(r"<!\[CDATA\[|\]\]>", "", s)))).split())
    for it in re.findall(r"<(?:item|entry)\b.*?</(?:item|entry)>", x, re.S):
        t = re.search(r"<title[^>]*>(.*?)</title>", it, re.S)
        l = re.search(r"<link[^>]*>\s*([^<\s][^<]*?)\s*</link>", it, re.S) or re.search(r'<link[^>]*href="([^"]+)"', it)
        j = re.search(r"<(?:pubDate|dc:date|published|updated)[^>]*>(.*?)</", it, re.S)
        if not (t and l and j):
            continue
        brut_j = nu(j.group(1))
        try:
            quand = parsedate_to_datetime(brut_j).date()
        except (TypeError, ValueError, IndexError):
            try:
                quand = date.fromisoformat(brut_j[:10])
            except ValueError:
                continue
        lien = nu(l.group(1))
        if not lien.startswith("https://") or "�" in nu(t.group(1)):
            continue
        out.append({"langue": langue, "source": media, "dedie": dedie, "titre": nu(t.group(1)),
                    "url": lien.split("?")[0].split("#")[0], "jour": quand})
    return media, url, out


def retenir(art, index, courants, fiches):
    """Slug de l'emission dont parle l'article, ou None."""
    titre = art["titre"]
    p = plat(titre)
    mots = p.split()
    if not 4 <= len(mots) <= 40:
        return None
    cites = {plat(m) for m in re.findall(r"[«“„\"‘']\s*([^«»“”„\"]{3,80}?)\s*[»”“\"’'](?!\w)", titre)}
    trouves = {}
    for i in range(len(mots)):
        for j in range(i + 1, min(len(mots), i + 10) + 1):
            n = " ".join(mots[i:j])
            slugs = index.get((art["langue"], n))
            if slugs:
                trouves[n] = slugs
    bons = {}
    for n in sorted(trouves, key=len, reverse=True):
        if any(f" {n} " in f" {plus} " for plus in bons):
            continue                             # deja dans un nom plus long
        slugs = set(trouves[n])
        d = fiches[sorted(slugs)[0]][1]
        yt = d.get("type") == "youtube"
        podcast = re.search(rf"\b{CONTEXTE}\b", p)
        chaine = re.search(rf"\b{CHAINE}\b", p)
        autour = CONTEXTE + ("|" + CHAINE if yt else "")
        colle = re.search(rf"\b(?:{autour}) (?:\w+ )?{re.escape(n)}\b|\b{re.escape(n)} (?:{autour})\b", p)
        cite = n in cites
        if not cite and any(f" {n} " in f" {c} " for c in cites):
            continue                             # simple morceau d'un autre nom cite
        rare = not all(m in courants or len(m) < 3 for m in n.split())
        abonnes = ((d.get("platforms") or {}).get("youtube") or {}).get("subscribers") or 0
        if yt:
            bon = (cite and (chaine or podcast)) or (colle and rare) or (rare and chaine and abonnes >= 100000 and len(n) >= 5)
        else:
            bon = (cite and (podcast or (art["dedie"] and (rare or len(n.split()) > 2)))) or (colle and rare)
        if bon:
            bons[n] = (cite, slugs)
    # Un titre qui cite plusieurs emissions est un palmares ou une comparaison :
    # on ne garde que celle entre guillemets si elle est seule, sinon rien.
    if len(bons) > 1:
        bons = {n: v for n, v in bons.items() if v[0]}
    if len(bons) != 1:
        return None
    (n, (_, slugs)), = bons.items()
    if len(slugs) != 1 or RESERVES.search(re.sub(rf"\b{re.escape(n)}\b", " ", p)):
        return None                              # homonymes, ou sujet a relire par un humain
    return next(iter(slugs))


def en_clair(j):
    return f"{'1er' if j.day == 1 else j.day} {MOIS[j.month - 1]} {j.year}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    index, courants, fiches = catalogue()
    auj = datetime.now(timezone.utc).date()
    articles, muets = [], []
    with ThreadPoolExecutor(8) as ex:
        for media, url, arts in ex.map(lire, FLUX):
            articles += arts
            if not arts:
                muets.append(urlsplit(url).netloc)
    print(f"Presse : {len(articles)} articles lus dans {len(FLUX)} flux, {len(fiches)} fiches suivies")
    if muets:
        print(f"  flux muets cette nuit : {', '.join(sorted(set(muets)))}")
    ajouts, touchees = 0, set()
    for art in sorted(articles, key=lambda x: x["jour"]):
        if not 0 <= (auj - art["jour"]).days <= AGE_MAX:
            continue
        slug = retenir(art, index, courants, fiches)
        if not slug:
            continue
        d = fiches[slug][1]
        presse = d.get("presse") or []
        if any(x["url"] == art["url"] or plat(x["titre"]) == plat(art["titre"]) for x in presse):
            continue
        presse.append({"source": art["source"], "date": en_clair(art["jour"]), "titre": art["titre"],
                       "url": art["url"], "jour": art["jour"].isoformat()})
        main_, robot = [x for x in presse if x.get("resume")], [x for x in presse if not x.get("resume")]
        d["presse"] = main_ + sorted(robot, key=lambda x: x["jour"], reverse=True)[:MAXI]
        ajouts += 1
        touchees.add(slug)
        print(f"  + {slug} [{art['langue']}] {art['source']} : {art['titre'][:110]}")
    if not a.dry_run:
        for s in touchees:
            p, d, brut = fiches[s]
            p.write_text(json.dumps(d, ensure_ascii=False, indent=2 if '\n  "' in brut else None), encoding="utf-8")
    print(f"  {ajouts} article(s) pour {len(touchees)} fiche(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
