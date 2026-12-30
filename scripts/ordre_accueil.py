"""Ordre des vignettes de l'accueil (30/12/2026) : source unique.

  - 1re rangee : nos 4 dernieres critiques, la plus recente en tete ;
  - ensuite, par groupes de 4 : une critique, trois emissions populaires ;
  - les critiques de la suite changent chaque jour (tirage fixe pour une date
    donnee), les mieux notees ayant plus de chances de sortir.

generate_fiches.py ecrit catalog-lite.json dans cet ordre ; index.html affiche
les 60 premieres entrees telles quelles. Avant, la liste legere contenait
toutes nos critiques puis des 5/5 a un seul avis : une fois les cartes gardees
a l'ecran (27/12/2026), l'accueil montrait 40 critiques d'affilee.
"""
import random
from bisect import bisect_left
from datetime import datetime, timedelta, timezone

TETE = 4        # dernieres critiques, en premiere rangee
PAGE = 60       # = PAGE_SIZE d'index.html
RYTHME = 4      # ensuite, une critique toutes les 4 cartes
LITE = 300


def popularites(catalog):
    """Rang de 0 a 1 DANS SON TYPE (memes signaux que calcPopularite d'index.html)."""
    def val(c):
        return (c.get("subscribers") if c["type"] == "youtube" else c.get("ratingCount")) or 0
    listes = {t: sorted(val(c) for c in catalog if (c["type"] == "youtube") == t and val(c))
              for t in (True, False)}
    out = {}
    for c in catalog:
        l, v = listes[c["type"] == "youtube"], val(c)
        out[c["slug"]] = bisect_left(l, v) / len(l) if v else -1
    return out


def ordonner(catalog, episodes, ecartes=(), jour=None):
    """Liste legere (LITE entrees), les PAGE premieres dans l'ordre d'affichage.
    `episodes` : {slug: numero} des critiques affichees comme telles (MC_EP).
    `ecartes`  : slugs jamais mis en vitrine (avertissement)."""
    jour = jour or (datetime.now(timezone.utc) + timedelta(hours=1)).date().isoformat()
    pop = popularites(catalog)
    cle = lambda c: (-pop[c["slug"]], -(c.get("rating") or 0), c["slug"])

    nos, vus = [], set()          # un episode = une carte (L'Equipe : 4 fiches)
    for c in sorted((c for c in catalog if c["slug"] in episodes and c.get("mcNote")),
                    key=lambda c: (-episodes[c["slug"]],) + cle(c)):
        if episodes[c["slug"]] not in vus:
            vus.add(episodes[c["slug"]])
            nos.append(c)
    alea = random.Random("accueil-" + jour)
    # Tirage pondere sans remise : un 9/10 pese six fois un 7,5/10.
    tirage = sorted(nos[TETE:], key=lambda c: -alea.random() ** (1 / max(0.5, c["mcNote"] - 6.5) ** 2))
    popu = sorted((c for c in catalog if not c["hasMediacritic"] and c["slug"] not in episodes
                   and not c.get("desirs") and c["slug"] not in ecartes
                   and c.get("statut") == "cours"), key=cle)

    page, tirage, i = nos[:TETE], iter(tirage), 0
    while len(page) < PAGE:
        c = next(tirage, None) if (len(page) - TETE) % RYTHME == 0 else None
        if c is None:
            if i >= len(popu):
                break
            c, i = popu[i], i + 1
        page.append(c)
    pris = {c["slug"] for c in page}
    reste = [c for c in catalog if c["hasMediacritic"] and c["slug"] not in pris] + popu[i:]
    return (page + reste)[:LITE]
