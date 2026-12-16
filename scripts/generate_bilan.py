#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bilan annuel du podcast francophone (16/12/2026) : une page de chiffres tirés
de l'annuaire, faite pour être citée.

Chiffres FIGÉS ET DATÉS : `--calculer` les mesure une fois dans
data/bilan-2026.json, la page n'affiche que ce fichier. Ce script n'est donc
PAS dans les robots : un bilan qui bougerait chaque nuit ne serait plus citable.

Choix de méthode (repris en clair sur la page) :
  - un sujet se compte en ÉMISSIONS différentes dont un titre de 2026 le cite,
    jamais en épisodes : une chaîne très bavarde ne fait pas un phénomène ;
  - clés relues à la main : « Trump » et non « Donald Trump » (156 émissions
    contre 44), mais jamais un nom qui est aussi un prénom ou un mot courant ;
  - l'émission qui porte le nom du sujet (sa propre chaîne) n'est pas comptée ;
  - les annuaires ne gardent que les titres récents : ce sont des minimums ;
  - pas d'évolution d'abonnés YouTube : des relevés d'août étaient faux.

Usage : python scripts/generate_bilan.py [--calculer]
"""
import collections
import csv
import io
import json
import statistics
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from charte import appliquer as charte_appliquer  # noqa: E402
from entites import cle  # noqa: E402
from generate_sujets import ecrire, h, maj_sitemap  # noqa: E402

ROOT = Path(__file__).parent.parent
BASE = "https://www.mediacritic.fr"
GA = "G-3W2VTTEWG8"
ANNEE = 2026
PAGE = f"bilan-podcast-francophone-{ANNEE}.html"
DONNEES = ROOT / "data" / f"bilan-{ANNEE}.json"
CSV = ROOT / "assets" / f"bilan-podcast-francophone-{ANNEE}.csv"

# nom affiché, clés cherchées dans les titres, page /sujets/ éventuelle
POLITIQUES = [
    ("Donald Trump", ["trump"], "donald-trump"),
    ("Emmanuel Macron", ["macron"], "emmanuel-macron"),
    ("Jean-Luc Mélenchon", ["melenchon"], "jean-luc-melenchon"),
    ("Marine Le Pen", ["le pen"], "marine-le-pen"),
    ("Vladimir Poutine", ["poutine"], "vladimir-poutine"),
    ("David Lisnard", ["lisnard"], "david-lisnard"),
    ("Nicolas Sarkozy", ["sarkozy"], "nicolas-sarkozy"),
    ("Raphaël Glucksmann", ["glucksmann"], "raphael-glucksmann"),
    ("Jordan Bardella", ["bardella"], "jordan-bardella"),
    ("Édouard Philippe", ["edouard philippe", "edouard phillippe", "edouard philipe"], "edouard-philippe"),
    ("Benyamin Netanyahou", ["netanyahou", "netanyahu"], None),
    ("François Hollande", ["hollande"], "francois-hollande"),
    ("Gabriel Attal", ["attal"], None),
    ("Bruno Retailleau", ["retailleau"], "bruno-retailleau"),
]
SAUF = {"Marine Le Pen": ["jean marie le pen", "marion marechal le pen"]}
OEUVRES = [
    ("Grand Theft Auto", ["gta", "grand theft auto"], "grand-theft-auto"),
    ("Resident Evil", ["resident evil"], "resident-evil"),
    ("Star Wars", ["star wars"], "star-wars"),
    ("Spider-Man", ["spider man", "spiderman"], None),
    ("Marvel", ["marvel"], None),
    ("Pokémon", ["pokemon"], None),
    ("Zelda", ["zelda"], None),
    ("Godzilla", ["godzilla"], None),
    ("Backrooms", ["backrooms"], None),
    ("One Piece", ["one piece"], "one-piece"),
    ("Hunger Games", ["hunger games"], None),
    ("Avengers", ["avengers"], None),
    ("Evil Dead", ["evil dead"], None),
    ("James Bond", ["james bond"], "james-bond"),
]
IA = [
    ("L'intelligence artificielle", ["ia", "intelligence artificielle"], None),
    ("Nvidia", ["nvidia"], None),
    ("ChatGPT", ["chatgpt", "chat gpt"], None),
    ("Anthropic", ["anthropic"], None),
    ("OpenAI", ["openai", "open ai"], None),
]
NOMS_CAT = {"gaming": "Jeux vidéo", "cinema": "Cinéma", "sport": "Sport", "musique": "Musique",
            "entrepreneuriat": "Entrepreneuriat", "culture": "Culture", "humour": "Humour", "tech": "Tech",
            "litterature": "Littérature", "societe": "Société", "histoire": "Histoire", "sante": "Santé",
            "business": "Business", "education": "Éducation", "actualite": "Actualité", "enfants": "Enfants",
            "voyage": "Voyage", "religion": "Religion"}


def calculer(jour):
    import sujets
    fiches = {}
    for p in (ROOT / "data" / "content").glob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        if not d.get("retiree"):
            fiches[d["slug"]] = d
    cat = {x["slug"]: x for x in json.loads((ROOT / "data" / "catalog.json").read_text(encoding="utf-8"))}
    pods = [x for x in fiches.values() if x["type"] == "podcast"]
    yts = [x for x in fiches.values() if x["type"] == "youtube"]
    il_y_a = lambda mois: (date(jour.year - 1, jour.month, jour.day) if mois == 12  # noqa: E731
                           else date(jour.year, jour.month - mois, jour.day)).isoformat()
    pc = lambda a, b: round(100 * a / b, 1)  # noqa: E731
    dates = [x["derniere_activite"] for x in pods if x.get("derniere_activite")]
    dyt = [x["derniere_activite"] for x in yts if x.get("derniere_activite")]
    r = {"annee": ANNEE, "releve": jour.isoformat(), "contenus": len(fiches), "podcasts": len(pods), "chaines": len(yts)}
    r["activite"] = {
        "podcasts_dates": len(dates), "actifs_3_mois": sum(d >= il_y_a(3) for d in dates),
        "muets_1_an": sum(d < il_y_a(12) for d in dates),
        "chaines_datees": len(dyt), "chaines_muettes_1_an": sum(d < il_y_a(12) for d in dyt)}
    a = r["activite"]
    a["pc_actifs_3_mois"], a["pc_muets"] = pc(a["actifs_3_mois"], len(dates)), pc(a["muets_1_an"], len(dates))
    a["pc_chaines_muettes"] = pc(a["chaines_muettes_1_an"], len(dyt))
    # Durées : médiane par émission (au moins 3 épisodes de l'année), puis médiane des émissions.
    du = {}
    for x in pods:
        v = [e["duree"] for e in x.get("episodes_recents") or []
             if e.get("duree") and str(e.get("date"))[:4] == str(ANNEE) and 60 <= e["duree"] <= 6 * 3600]
        if len(v) >= 3:
            du[x["slug"]] = statistics.median(v) / 60
    v = list(du.values())
    par = collections.defaultdict(list)
    for s, m in du.items():
        c = (fiches[s].get("categories") or [None])[0]
        if c in NOMS_CAT:
            par[c].append(m)
    r["duree"] = {"emissions": len(v), "mediane": round(statistics.median(v)), "pc_moins_15": round(pc(sum(m < 15 for m in v), len(v))),
                  "pc_plus_60": round(pc(sum(m > 60 for m in v), len(v))),
                  "themes": sorted(({"nom": NOMS_CAT[c], "min": round(statistics.median(l)), "emissions": len(l)}
                                    for c, l in par.items() if len(l) >= 60), key=lambda t: -t["min"])}
    # Indépendants
    ind = [x for x in pods if cat[x["slug"]].get("independant")]
    def note(l):
        n = [x["platforms"]["apple"]["rating"] for x in l
             if ((x["platforms"].get("apple") or {}).get("ratingCount") or 0) >= 50]
        return {"emissions": len(n), "mediane": statistics.median(n)}
    r["independants"] = {"podcasts": len(ind), "pc": pc(len(ind), len(pods)), "note": note(ind),
                         "note_autres": note([x for x in pods if not cat[x["slug"]].get("independant")])}
    # Sujets
    titres = [(s, " " + cle(e["t"]) + " ") for s, em in sujets.episodes().items() for e in em["eps"].values()
              if f"{ANNEE}-01-01" <= (e["d"] or "") <= jour.isoformat()]
    r["titres"] = {"episodes": len(titres), "emissions": len({s for s, _ in titres})}

    def compter(liste, garder=10):
        out = []
        for nom, cles, page in liste:
            propres = {s for s, x in fiches.items() if any(" " + k + " " in " " + cle(x["title"]) + " " for k in cles)}
            vus, n = set(), 0
            for s, t in titres:
                for ex in SAUF.get(nom, ()):
                    t = t.replace(" " + ex + " ", " ")
                if s not in propres and any(" " + k + " " in t for k in cles):
                    vus.add(s)
                    n += 1
            if page and not (ROOT / "sujets" / f"{page}.html").exists():
                page = None
            out.append({"nom": nom, "emissions": len(vus), "episodes": n, "page": page})
        return sorted(out, key=lambda x: (-x["emissions"], -x["episodes"]))[:garder]
    r["politiques"], r["oeuvres"], r["ia"] = compter(POLITIQUES), compter(OEUVRES), compter(IA)
    # Progressions : avis Apple entre le premier relevé (29 août) et aujourd'hui
    hist = collections.defaultdict(dict)
    for q in sorted((ROOT / "data" / "history").glob("*.json")):
        for s, m in json.loads(q.read_text(encoding="utf-8")).items():
            for j, w in m.items():
                hist[s][q.stem + "-" + j] = w[0]
    prog = []
    for s, m in hist.items():
        d = sorted(m)
        if s in fiches and not fiches[s].get("avertissement") and d[0] == "2026-08-29" and m[d[0]] >= 100 and m[d[-1]] > m[d[0]]:
            prog.append({"slug": s, "titre": fiches[s]["title"], "avant": m[d[0]], "apres": m[d[-1]],
                         "pc": round(100 * (m[d[-1]] - m[d[0]]) / m[d[0]])})
    r["progressions"] = {"depuis": "2026-08-29", "liste": sorted(prog, key=lambda x: (-x["pc"], -x["apres"]))[:10]}
    DONNEES.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def nombre(n):
    """Espace insécable : « 2 056 » ne se coupe pas en fin de ligne."""
    return f"{int(n):,}".replace(",", "\u00a0")


def virgule(x):
    return f"{x:g}".replace(".", ",")


def barres(l, valeur, unite, lien=lambda x: None, detail=None):
    """Classement en barres : une seule teinte, la valeur toujours écrite."""
    maxi = max(valeur(x) for x in l)
    out = []
    for x in l:
        nom = h(x.get("nom") or x.get("titre"))
        u = lien(x)
        if u:
            nom = f'<a href="{h(u)}">{nom}</a>'
        d = f"<small>{h(detail(x))}</small>" if detail else ""
        out.append(f'<li><span class="bl-nom">{nom}{d}</span>'
                   f'<span class="bl-piste" aria-hidden="true"><i style="width:{100 * valeur(x) / maxi:.1f}%"></i></span>'
                   f'<b>{nombre(valeur(x))}{unite}</b></li>')
    return f'<ol class="bl-barres">{"".join(out)}</ol>'


def page(r):
    a, d, i = r["activite"], r["duree"], r["independants"]
    j = date.fromisoformat(r["releve"])
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    jour = f"{j.day} {mois[j.month - 1]} {j.year}"
    titre = f"Bilan {ANNEE} du podcast francophone en chiffres"
    desc = (f"Un podcast sur trois muet depuis un an, {d['mediane']} minutes en médiane, les sujets de l'année : "
            f"le bilan {ANNEE} tiré de {nombre(r['contenus'])} contenus.")
    ia = r["ia"][0]
    longs, court = d["themes"][0], d["themes"][-1]
    sujet = lambda x: f"/sujets/{x['page']}.html" if x.get("page") else None  # noqa: E731
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "@id": f"{BASE}/{PAGE}#article", "headline": titre, "description": desc, "inLanguage": "fr-FR",
         "datePublished": r["releve"], "dateModified": r["releve"], "mainEntityOfPage": f"{BASE}/{PAGE}",
         "image": f"{BASE}/assets/banner.png",
         "author": {"@type": "Organization", "name": "MediaCritic", "url": BASE + "/"},
         "publisher": {"@type": "Organization", "name": "MediaCritic", "url": BASE + "/"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MediaCritic", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": f"Bilan {ANNEE}", "item": f"{BASE}/{PAGE}"}]}]}
    p = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{h(titre)} | MediaCritic</title>
<meta name="description" content="{h(desc)}" />
<meta name="robots" content="index, follow, max-image-preview:large" />
<meta name="referrer" content="strict-origin-when-cross-origin" />
<link rel="canonical" href="{BASE}/{PAGE}" />
<meta property="og:type" content="article" />
<meta property="og:url" content="{BASE}/{PAGE}" />
<meta property="og:title" content="{h(titre)}" />
<meta property="og:description" content="{h(desc)}" />
<meta property="og:image" content="{BASE}/assets/banner.png" />
<meta property="og:locale" content="fr_FR" />
<meta name="twitter:card" content="summary_large_image" />
<link rel="icon" href="/assets/logo.png" type="image/png" />
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>
.bl{{max-width:860px;margin:0 auto;padding:28px clamp(16px,4vw,32px) 60px}}
.bl a{{color:var(--cs-orange-txt,#c2410c)}}
.bl-ariane{{font:500 13px var(--cs-mono,monospace);color:var(--mc-text-2);margin-bottom:10px}}
.bl h1{{font-size:clamp(28px,5vw,44px);line-height:1.1;margin:0 0 12px}}
.bl h2{{font-size:clamp(21px,3vw,27px);line-height:1.2;margin:52px 0 10px}}
.bl p{{line-height:1.65;margin:0 0 14px;max-width:700px}}
.bl .bl-note{{font-size:13px;color:var(--mc-text-2)}}
.bl-cles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;margin:26px 0 0;padding:0;list-style:none}}
.bl-cles li{{padding:16px;border-radius:12px;background:var(--cs-touche,#f6f5f1);border:1px solid var(--mc-line,#ddd);font-size:14px;line-height:1.45;color:var(--mc-text-2)}}
.bl-cles b{{display:block;font-size:32px;line-height:1.1;margin-bottom:6px;color:var(--mc-text)}}
.bl-barres{{list-style:none;margin:20px 0 14px;padding:0}}
.bl-barres li{{display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr) 74px;gap:12px;align-items:center;padding:7px 0}}
.bl-nom{{font-size:14.5px;line-height:1.3;overflow-wrap:anywhere}}
.bl-nom small{{display:block;font-size:12px;color:var(--mc-text-2)}}
.bl-piste{{height:14px}}
.bl-piste i{{display:block;height:100%;min-width:3px;background:var(--cs-orange,#e8622d);border-radius:0 4px 4px 0}}
.bl-barres b{{text-align:right;font-variant-numeric:tabular-nums;font-size:14.5px;white-space:nowrap}}
.bl-cadre{{margin-top:52px;padding:20px;border-radius:12px;border:1px solid var(--mc-line,#ddd)}}
.bl-cadre h2{{margin-top:0}}
.bl-cadre ul{{margin:0;padding-left:20px;line-height:1.6}}
.bl-cadre li{{margin-bottom:8px}}
@media(max-width:560px){{.bl-barres li{{grid-template-columns:minmax(0,1fr) 74px;gap:4px 12px}}.bl-piste{{grid-column:1/-1;grid-row:2;height:10px}}}}
</style>
</head>
<body>
<nav></nav>
<main class="bl">
  <p class="bl-ariane"><a href="/">MediaCritic</a> › Bilan {ANNEE}</p>
  <h1>Le podcast francophone en {ANNEE}</h1>
  <p>Qui publie encore, de quoi on parle, combien de temps ça dure. Ce bilan s'appuie sur
  <a href="/catalogue.html">notre annuaire</a> : {nombre(r['podcasts'])} podcasts et {nombre(r['chaines'])} chaînes YouTube.
  Chiffres relevés le {jour}.</p>
  <ul class="bl-cles">
    <li><b>1 sur 3</b>podcast n'a rien publié depuis un an</li>
    <li><b>{d['mediane']} min</b>la durée médiane d'un podcast</li>
    <li><b>{nombre(ia['emissions'])}</b>émissions au moins ont mis l'IA dans un titre</li>
    <li><b>{round(i['pc'])} %</b>des podcasts de l'annuaire sont indépendants</li>
  </ul>

  <h2>Un podcast sur trois s'est tu</h2>
  <p>Sur {nombre(a['podcasts_dates'])} podcasts dont nous connaissons le dernier épisode, {nombre(a['muets_1_an'])} n'ont rien publié
  depuis un an, soit {virgule(a['pc_muets'])} %. La moitié seulement ({virgule(a['pc_actifs_3_mois'])} %) a sorti un épisode
  dans les trois derniers mois. Sur YouTube, les chaînes de l'annuaire tiennent mieux : {virgule(a['pc_chaines_muettes'])} %
  sont muettes depuis un an.</p>
  <p class="bl-note">Un podcast muet n'est pas toujours abandonné : une série documentaire terminée compte aussi.</p>

  <h2>{d['mediane']} minutes, mais tout dépend du thème</h2>
  <p>Un podcast sur quatre ({d['pc_plus_60']} %) dépasse l'heure, et {d['pc_moins_15']} % tiennent en moins d'un quart d'heure.
  Les plus longs parlent de {longs['nom'].lower()} ({longs['min']} minutes), les plus courts s'adressent aux enfants ({court['min']} minutes).</p>
  {barres(d['themes'], lambda x: x['min'], ' min')}
  <p class="bl-note">Durée médiane des épisodes de {ANNEE}, sur {nombre(d['emissions'])} podcasts. Thèmes comptant au moins 60 podcasts.</p>

  <h2>Le sujet de l'année : l'IA</h2>
  <p>Au moins {nombre(ia['emissions'])} émissions ont cité l'intelligence artificielle dans un titre, sur {nombre(ia['episodes'])} épisodes
  ou vidéos. Aucune personnalité ni aucune œuvre de ce bilan n'approche ce total. Les entreprises et outils du secteur suivent de loin :</p>
  {barres(r['ia'][1:], lambda x: x['emissions'], '', sujet)}
  <p class="bl-note">Nombre d'émissions différentes.</p>

  <h2>Les politiques les plus cités</h2>
  <p>{h(r['politiques'][0]['nom'])} devance {h(r['politiques'][1]['nom'])} chez les podcasts et les chaînes francophones.</p>
  {barres(r['politiques'], lambda x: x['emissions'], '', sujet, lambda x: f"{nombre(x['episodes'])} épisodes")}
  <p class="bl-note">Nombre d'émissions différentes qui citent ce nom dans un titre. Être cité n'est pas être soutenu : la critique compte autant que l'éloge.</p>

  <h2>Les films, jeux et licences les plus cités</h2>
  <p>{h(r['oeuvres'][0]['nom'])} écrase tout : {nombre(r['oeuvres'][0]['emissions'])} émissions, contre {r['oeuvres'][1]['emissions']} pour {h(r['oeuvres'][1]['nom'])}.</p>
  {barres(r['oeuvres'], lambda x: x['emissions'], '', sujet, lambda x: f"{nombre(x['episodes'])} épisodes")}
  <p class="bl-note">Nombre d'émissions différentes. Les œuvres dont le titre est aussi un mot courant (L'Odyssée, Mario…) sont écartées.</p>

  <h2>Les indépendants, majoritaires et bien notés</h2>
  <p>{nombre(i['podcasts'])} podcasts de l'annuaire ne dépendent ni d'un média, ni d'une marque, ni d'un studio. Sur Apple Podcasts, leur note
  médiane est de {virgule(i['note']['mediane'])} sur 5, contre {virgule(i['note_autres']['mediane'])} pour les autres. Leur public, souvent plus restreint,
  est peut-être aussi plus fidèle. Voir <a href="/podcasts-independants.html">le guide des indépendants</a>.</p>
  <p class="bl-note">Podcasts comptant au moins 50 avis : {nombre(i['note']['emissions'])} indépendants, {nombre(i['note_autres']['emissions'])} autres.</p>

  <h2>Ceux qui montent depuis la fin août</h2>
  <p>Les plus fortes hausses du nombre d'avis déposés sur Apple Podcasts.</p>
  {barres(r['progressions']['liste'], lambda x: x['pc'], ' %', lambda x: f"/fiches/{x['slug']}.html", lambda x: f"de {nombre(x['avant'])} à {nombre(x['apres'])} avis")}
  <p class="bl-note">Entre le 29 août, date de notre premier relevé, et le {jour}. Podcasts comptant au moins 100 avis au départ. Un nombre d'avis n'est pas un nombre d'auditeurs.</p>

  <section class="bl-cadre">
    <h2>Méthode et limites</h2>
    <ul>
      <li>Notre annuaire est vaste, mais pas exhaustif : ces chiffres décrivent les contenus qu'il recense, pas tous les podcasts francophones.</li>
      <li>Pour les sujets, nous lisons {nombre(r['titres']['episodes'])} titres de {ANNEE}, venus de {nombre(r['titres']['emissions'])} émissions. Nous ne gardons que les
      titres récents de chaque émission : les totaux sont des minimums, et la fin de l'année pèse plus que le début.</li>
      <li>Nous comptons des émissions, pas des épisodes, pour qu'une chaîne très active ne fausse pas le classement. La chaîne d'une personnalité n'est pas comptée pour elle.</li>
      <li>L'indépendance se juge sur le nom de l'éditeur, qui peut tromper. Une erreur ? <a href="/contact.html">Dites-le-nous</a>.</li>
      <li>Ces chiffres sont figés au {jour}. Ils ne bougeront plus.</li>
    </ul>
  </section>
  <section class="bl-cadre" style="margin-top:16px">
    <h2>Reprendre ces chiffres</h2>
    <p>Journalistes, podcasteurs : vous pouvez les citer, avec la mention « MediaCritic » et un lien vers cette page.
    <a href="/assets/{CSV.name}" download>Télécharger les données (CSV)</a>.</p>
  </section>
</main>
<footer></footer>
<script async src="https://www.googletagmanager.com/gtag/js?id={GA}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA}');</script>
<script defer src="/assets/partage.js"></script>
</body>
</html>"""
    p, etat = charte_appliquer(p, "bilan")
    assert etat is not None, "charte non appliquee"
    return p


def en_csv(r):
    s = io.StringIO()
    w = csv.writer(s, delimiter=";", lineterminator="\n")
    w.writerow(["rubrique", "element", "valeur", "unite"])
    a, d, i = r["activite"], r["duree"], r["independants"]
    for l in (["annuaire", "podcasts", r["podcasts"], "podcasts"], ["annuaire", "chaines YouTube", r["chaines"], "chaines"],
              ["activite", "podcasts muets depuis un an", a["pc_muets"], "%"], ["activite", "podcasts actifs depuis 3 mois", a["pc_actifs_3_mois"], "%"],
              ["activite", "chaines YouTube muettes depuis un an", a["pc_chaines_muettes"], "%"],
              ["duree", "mediane", d["mediane"], "minutes"], ["independants", "part des podcasts", i["pc"], "%"]):
        w.writerow(l)
    for t in d["themes"]:
        w.writerow(["duree par theme", t["nom"], t["min"], "minutes"])
    for k, n in (("ia", "IA"), ("politiques", "politiques"), ("oeuvres", "oeuvres")):
        for x in r[k]:
            w.writerow([f"sujets : {n}", x["nom"], x["emissions"], "emissions"])
    for x in r["progressions"]["liste"]:
        w.writerow(["progression des avis Apple depuis le 29/08/2026", x["titre"], x["pc"], "%"])
    return "﻿" + s.getvalue()


def main():
    r = calculer(date.today()) if "--calculer" in sys.argv or not DONNEES.exists() else json.loads(DONNEES.read_text(encoding="utf-8"))
    change = ecrire(ROOT / PAGE, page(r))
    ecrire(CSV, en_csv(r))
    url = f"{BASE}/{PAGE}"
    maj_sitemap({url} if change else set(), {url})
    print(f"{PAGE} généré, chiffres du {r['releve']}")


if __name__ == "__main__":
    main()
