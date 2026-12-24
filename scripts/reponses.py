# -*- coding: utf-8 -*-
"""Reponse courte (« En bref ») et vraie date de mise a jour des pages de liste.

Un moteur ou une IA cite plus facilement une page qui repond en deux ou trois
phrases completes, sourcees et datees. Tout est CALCULE depuis les listes deja
affichees sur la page : aucun fait nouveau, aucune valeur devinee. Une phrase
dont la donnee manque est omise.

Date : data/_dates_pages.json garde l'empreinte de chaque page (reponse +
listes, dans l'ordre). La date ne bouge que si ce contenu bouge ; un simple
changement de gabarit ne redate rien. La meme date va dans la page, dans les
donnees structurees (dateModified) et dans le sitemap.

Les noms sont toujours entre « » : assets/i18n.js coupe les phrases hors des
guillemets, un titre contenant « ? » ou « . » ne casse donc pas la traduction.
Toute phrase modifiee ici doit garder sa regle dans i18n/en.json
(regles_phrases), sinon elle s'affiche en francais dans le site anglais.
"""
import hashlib
import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.mediacritic.fr"
DATES = ROOT / "data" / "_dates_pages.json"
SITEMAP = ROOT / "sitemap.xml"
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def _signales():
    """Emissions portant une note de mise en garde : jamais citees en exemple."""
    try:
        d = json.loads((ROOT / "data" / "_complotistes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    out = set()

    def lire(x):
        if isinstance(x, str):
            out.add(x)
        elif isinstance(x, dict):
            for k, v in x.items():
                out.add(k)
                lire(v)
        elif isinstance(x, list):
            for v in x:
                lire(v)
    lire(d)
    return out


SIGNALES = _signales()


def nom(x):
    t = re.sub(r"\s+", " ", x.get("title") or "").strip()
    return "«\u00a0" + t.replace("«", "“").replace("»", "”") + "\u00a0»"


def _ok(x):
    return x.get("slug") not in SIGNALES and not x.get("avertissement")


def _et(noms):
    return noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " et " + noms[-1]


def _n(v):
    return f"{int(v):,}".replace(",", "\u202f")


def _dec(v):
    return f"{float(v):.1f}".replace(".", ",")


def _note(v):
    return f"{float(v):g}".replace(".", ",")


def _abonnes(v):
    v = int(v)
    if v >= 1_000_000:
        return _dec(v / 1e6).replace(",0", "") + " M d'abonnés"
    return (f"{round(v / 1000)} k" if v >= 1000 else str(v)) + " abonnés"


def mieux_note(classement, quoi, nb, plancher, rappel=None):
    """quoi : « de la catégorie Histoire », « indépendants » ou rien."""
    if not classement or not _ok(classement[0]):
        return []
    quoi = f" {quoi}" if quoi else ""
    x = classement[0]
    suite = [nom(y) for y in classement[1:3] if _ok(y)]
    return [f"{nom(x)} ({_dec(x['rating'])}/5, {_n(x['ratingCount'])} avis) est en tête des podcasts{quoi} "
            f"de notre annuaire francophone, selon les notes Apple Podcasts pondérées par le nombre d'avis"
            + (f", devant {_et(suite)}" if suite else "") + ".",
            f"Ce classement porte sur les {_n(nb)} podcasts{' ' + rappel if rappel else quoi} comptant au moins {plancher} avis."]


def plus_populaire(liste, quoi="podcast"):
    if not liste or not _ok(liste[0]):
        return []
    x = liste[0]
    return [f"Le {quoi} qui compte le plus d'avis sur Apple Podcasts est {nom(x)}, avec {_n(x['ratingCount'])} avis."]


def plus_suivie(liste, quoi="La chaîne YouTube la plus suivie de notre annuaire"):
    if not liste or not _ok(liste[0]):
        return []
    suite = [nom(y) for y in liste[1:3] if _ok(y)]
    return [f"{quoi} est {nom(liste[0])}, avec {_abonnes(liste[0]['subscribers'])}"
            + (f", devant {_et(suite)}" if suite else "") + "."]


def meilleure_critique(liste, cle="mcNote"):
    notes = [x for x in liste if x.get(cle)]
    if not notes:
        return []
    top = max(float(x[cle]) for x in notes)
    gagnants = [nom(x) for x in notes if float(x[cle]) == top]
    pour = _et(gagnants) if len(gagnants) <= 3 else f"{len(gagnants)} émissions"
    return [f"La meilleure note donnée ici par MediaCritic est {_note(top)}/10, pour {pour}."]


def moyenne_critiques(notes):
    if not notes:
        return []
    return [f"MediaCritic a publié {len(notes)} critiques, notées en moyenne {_dec(sum(notes) / len(notes))}/10."]


def dater(page, phrases, *listes):
    """Date ISO de la derniere vraie modification ; met a jour etat et sitemap."""
    # Sans les chiffres : un avis de plus chaque nuit n'est pas une mise a jour.
    phrases = [re.sub(r"\d[\d\s,]*", "#", p) for p in phrases]
    sig = hashlib.sha256(json.dumps(
        [phrases] + [[x.get("slug") for x in l] for l in listes],
        ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
    try:
        etat = json.loads(DATES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        etat = {}
    e = etat.get(page)
    if not e or e.get("sig") != sig:
        e = etat[page] = {"sig": sig, "date": date.today().isoformat()}
        DATES.write_text(json.dumps(etat, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    raw = SITEMAP.read_text(encoding="utf-8")
    neuf = re.sub(r"(<loc>" + re.escape(f"{BASE}/{page}") + r"</loc><lastmod>)[^<]*",
                  lambda m: m.group(1) + e["date"], raw)
    if neuf != raw:
        SITEMAP.write_text(neuf, encoding="utf-8")
    return e["date"]


def lisible(iso):
    d = date.fromisoformat(iso)
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def bloc(phrases, iso):
    if not phrases:
        return ""
    return ('<div class="mc-bref"><p class="mc-bref-t">En bref</p>'
            f'<p class="mc-reponse">{html.escape(" ".join(phrases), quote=False)}</p>'
            f'<p class="mc-bref-d"><time datetime="{iso}">Mis à jour le {lisible(iso)}</time></p></div>')


def noeud_page(page, nom_page, iso):
    """CollectionPage datee, pour les pages qui n'en avaient pas."""
    url = f"{BASE}/{page}"
    return {"@type": "CollectionPage", "@id": url, "url": url, "name": nom_page,
            "inLanguage": "fr-FR", "dateModified": iso, "isPartOf": {"@id": BASE + "/#annuaire"}}
