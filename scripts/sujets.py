#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""« Ils en parlent » (11/12/2026, en préparation) : une page par personne ou
par sujet, qui rassemble les épisodes de podcasts et les vidéos YouTube
francophones qui en parlent.

Étape 1 (ce script) : repérer les sujets et les valider.
  - Source : data/content/*.json, champs `passages` (titres des 50 derniers
    épisodes, noms repérés, habitués retirés) et `episodes_recents`.
  - Preuve : le nom figure dans le TITRE de l'épisode (pas seulement dans sa
    description, où l'on trouve les crédits : éditeur, licence, équipe).
  - Seuil : au moins MIN_EPISODES épisodes, venant d'au moins MIN_EMISSIONS
    émissions différentes. En dessous, pas de page (pas de page pauvre).
  - Validation : le nom doit avoir un article sur Wikipédia en français
    (homonymes, formules et faux noms écartés) ; les pages d'homonymie sont
    refusées. Résultats gardés dans data/_sujets_wiki.json (une seule
    requête par nom, jamais refaite).
  - Sortie : data/_sujets.json (non servi : fichier « _ »).

Usage : python scripts/sujets.py [--sans-reseau] [--rapport]
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from entites import cle, noms  # noqa: E402
import liens_episodes  # noqa: E402

MIN_EPISODES = 5
MIN_EMISSIONS = 3
CACHE = ROOT / "data" / "_sujets_wiki.json"
SORTIE = ROOT / "data" / "_sujets.json"
UA = "MediaCriticBot/1.0 (+https://www.mediacritic.fr)"
try:  # magasin de certificats à jour (celui de Python peut être périmé sous Windows)
    import certifi
    import ssl
    _SSL = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _SSL = None

# Noms valides sur Wikipédia mais qui ne sont pas un sujet d'écoute :
# plateformes, éditeurs, institutions citées par routine, formules.
EXCLUS = {
    "creative commons", "albin michel", "prime video", "app store", "google play", "binge audio",
    "louie media", "nouvelles ecoutes", "studio biloba", "france televisions", "tik tok", "apple music",
    "directeur general", "site internet", "site web", "en france", "united states", "page facebook",
    "instant gaming", "top achat", "mail pro", "free download", "droits reserves", "bonne nouvelle",
    "universite paris", "sciences po", "sciences po paris", "sorbonne universite", "college de france",
    "new york times", "warner bros", "netflix", "amazon prime", "disney plus", "canal plus",
    # 12/12/2026, revue des 231 sujets : homonymes (« Jean Paul » -> un écrivain
    # allemand, alors que les titres citent Jean-Paul Gaultier, Jean-Paul Quaire…),
    # formats et formules qui ne sont pas un sujet.
    "jean paul", "jean marie", "what s next", "comic con", "human design", "let s play",
    "artificial intelligence",
}

# Article Wikipédia corrigé à la main quand le plus proche est un homonyme :
# nom tel qu'écrit dans les titres -> (article, description).
CORRIGES = {
    "Roland Garros": ("Internationaux de France de tennis", "tournoi de tennis sur terre battue joué au stade Roland-Garros"),
    "Star Academy": ("Star Academy (France)", "émission française de télé réalité musicale"),
    "Star Ac": ("Star Academy (France)", "émission française de télé réalité musicale"),
    "Assemblée Nationale": ("Assemblée nationale (France)", "chambre basse du Parlement français"),
    "Clair Obscur": ("Clair Obscur: Expedition 33", "jeu vidéo français de 2025"),
}


def episodes():
    """slug -> {cle_titre: {t, d, n, a, v}} : passages + épisodes récents."""
    par = {}
    for f in sorted((ROOT / "data" / "content").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        eps = {}
        for p in d.get("passages") or []:
            if p.get("t"):
                eps[cle(p["t"])] = {"t": p["t"], "d": p.get("d") or "", "n": list(p.get("n") or [])}
        for e in (d.get("episodes_recents") or []) + (d.get("videos") or []):
            if not isinstance(e, dict) or not e.get("titre"):
                continue
            k = cle(e["titre"])
            x = eps.setdefault(k, {"t": e["titre"], "d": e.get("date") or "", "n": []})
            x["n"] = list(dict.fromkeys(x["n"] + list(e.get("noms") or [])))
            if e.get("audio"):
                x["a"] = e["audio"]
            if e.get("video"):
                x["v"] = e["video"]
        if eps:
            par[d["slug"]] = {"titre": d.get("title") or d["slug"], "type": d.get("type"), "eps": eps}
    return par


def candidats(par):
    """cle -> {nom affiché, épisodes [(slug, t, d)], émissions}."""
    trouves = defaultdict(list)
    formes = defaultdict(lambda: defaultdict(int))
    for slug, em in par.items():
        for e in em["eps"].values():
            dans_titre = {cle(n): n for n in noms(e["t"])}
            ct = " " + cle(e["t"]) + " "
            for n in e["n"]:                     # noms repérés, s'ils sont écrits dans le titre
                k = cle(n)
                if k not in dans_titre and " " + k + " " in ct:
                    dans_titre[k] = n
            for k, n in dans_titre.items():
                if k in EXCLUS or len(k) < 4:
                    continue
                trouves[k].append((slug, e["t"], e["d"]))
                formes[k][n] += 1
    out = {}
    for k, l in trouves.items():
        ems = {s for s, _, _ in l}
        if len(l) >= MIN_EPISODES and len(ems) >= MIN_EMISSIONS:
            nom = max(formes[k].items(), key=lambda x: x[1])[0]
            if liens_episodes.valable(nom):
                out[k] = {"nom": nom, "episodes": len(l), "emissions": len(ems)}
    return out


def wikipedia(noms_a_verifier, cache):
    """Complète le cache : nom -> {ok, titre, description} (50 par requête)."""
    a_faire = [n for n in noms_a_verifier if n not in cache]
    for i in range(0, len(a_faire), 50):
        lot = a_faire[i:i + 50]
        q = urllib.parse.urlencode({
            "action": "query", "format": "json", "formatversion": 2, "redirects": 1,
            "prop": "pageprops|description", "ppprop": "disambiguation", "titles": "|".join(lot)})
        req = urllib.request.Request("https://fr.wikipedia.org/w/api.php?" + q, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=30, context=_SSL) as r:
                j = json.loads(r.read().decode("utf-8"))
        except Exception as e:  # réseau : on garde ce qui est fait, on reprendra au prochain passage
            print("  Wikipédia injoignable :", e)
            break
        q = j.get("query", {})
        renvoi = {x["from"]: x["to"] for x in q.get("normalized", []) + q.get("redirects", [])}
        pages = {p["title"]: p for p in q.get("pages", [])}
        for n in lot:
            t = n
            for _ in range(3):
                t = renvoi.get(t, t)
            p = pages.get(t) or {}
            ok = bool(p) and not p.get("missing") and not p.get("invalid") \
                and "disambiguation" not in (p.get("pageprops") or {})
            cache[n] = {"ok": ok, "titre": p.get("title") if ok else None,
                        "description": p.get("description") if ok else None}
        time.sleep(0.5)
    return cache


def meme_nom(nom, titre_wiki):
    """Redirection acceptée seulement si elle garde le nom : « Carl Jung » ->
    « Carl Gustav Jung », « Game Awards » -> « The Game Awards ». Refusée si elle
    mène ailleurs (« Alexis de La Fléchère » -> « Étienne de La Fléchère »,
    « Dimitri Pavlenko » -> « Face à l'info »)."""
    a = [m for m in cle(nom).replace("-", " ").split() if m not in ("the", "le", "la", "les", "l")]
    b = set(cle(titre_wiki).replace("-", " ").replace("'", " ").split())
    return all(m in b for m in a)


def main():
    reseau = "--sans-reseau" not in sys.argv
    par = episodes()
    liens_episodes._compter([e["t"] for em in par.values() for e in em["eps"].values()])
    cands = candidats(par)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if reseau:
        wikipedia([c["nom"] for c in cands.values()], cache)
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    valides = {}
    for k, c in cands.items():
        w = cache.get(c["nom"]) or {}
        if c["nom"] in CORRIGES:
            w = {"ok": True, "titre": CORRIGES[c["nom"]][0], "description": CORRIGES[c["nom"]][1]}
        elif not w.get("ok") or not meme_nom(c["nom"], w["titre"]):
            continue
        # Deux formes du même sujet (« Star Ac », « Star Academy ») : une page.
        cw = cle(w["titre"])
        if cw in valides:
            v = valides[cw]
            v["alias"].append(c["nom"]); v["cles"].append(k)
            v["episodes"] += c["episodes"]; v["emissions"] = max(v["emissions"], c["emissions"])
        else:
            valides[cw] = dict(c, wiki=w["titre"], description=w.get("description"), alias=[], cles=[k])
    SORTIE.write_text(json.dumps(valides, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    nb_eps = sum(len(em["eps"]) for em in par.values())
    print(f"{len(par)} émissions, {nb_eps} épisodes lus ; {len(cands)} candidats "
          f"(≥ {MIN_EPISODES} épisodes, ≥ {MIN_EMISSIONS} émissions, nom dans le titre) ; "
          f"{len(valides)} validés par Wikipédia")
    if "--rapport" in sys.argv:
        for k, v in sorted(valides.items(), key=lambda x: -x[1]["episodes"])[:120]:
            print(f"  {v['episodes']:4d} ép. · {v['emissions']:3d} ém. · {v['nom']}  → {v['wiki']}" + (f"  (+ {', '.join(v['alias'])})" if v['alias'] else ''))
        rejetes = sorted((c for c in cands.values() if not (cache.get(c["nom"]) or {}).get("ok")
                          or not meme_nom(c["nom"], cache[c["nom"]]["titre"])),
                         key=lambda c: -c["episodes"])[:40]
        print("  Écartés (pas d'article, ou homonymie) :", ", ".join(c["nom"] for c in rejetes))


if __name__ == "__main__":
    main()
