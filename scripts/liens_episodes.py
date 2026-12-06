# -*- coding: utf-8 -*-
"""« Aussi chez » : sous chaque episode d'une fiche, d'autres emissions qui
parlent de la MEME personne ou du MEME sujet (decision de l'utilisateur,
01/12/2026 : personnes ET sujets, descriptions ajoutees a la collecte).

Preuve obligatoire : le nom figure dans le titre (ou la description, via
episodes_recents[].noms) d'un episode REEL de l'autre emission. Rien n'est
devine. Catalogue francophone seulement (data/content).

Index construit une fois par passage de generate_fiches.py (construire()),
puis lien(slug, episode) -> (nom, [(slug, titre emission, titre episode, date), ...]).
"""
import json
from pathlib import Path

from entites import cle, noms

ROOT = Path(__file__).parent.parent
MAX_EMISSIONS = 3        # liens affiches sous un episode
TROP_REPANDU = 40        # un nom present dans plus d'emissions est trop general

_INDEX = {}              # cle -> {slug: (date, titre episode)}
_NOM = {}                # cle -> forme affichee (la plus frequente)
_TITRES = {}             # slug -> titre de l'emission


def noms_episode(e):
    out, vus = [], set()
    for n in noms(e.get("titre") or "") + list(e.get("noms") or []):
        k = cle(n)
        if k not in vus:
            vus.add(k)
            out.append(n)
    return out


_MIN, _MAJ = {}, {}      # mot -> nombre d'emplois en minuscule / avec majuscule
_PARTICULES = {"de", "du", "des", "da", "di", "van", "von", "le", "la", "ben", "el", "y"}


def _ratio(mot):
    m = mot.lower()
    return _MIN.get(m, 0) / (_MAJ.get(m, 0) + 1)


def valable(nom):
    """Un vrai nom propre contient un mot qu'on n'ecrit presque jamais en
    minuscule (Corée, Zelda, Jensen, Wars) ; une formule n'est faite que de
    mots courants (« Bande Annonce », « Life Update »). Et un premier mot
    courant (« Quitter Twitter ») trahit un debut de phrase. Mesure faite sur
    les titres eux-memes, sans liste ecrite a la main."""
    mots = [w for w in nom.replace("’", "'").split(" ") if w.lower() not in _PARTICULES]
    if not mots:
        return False
    return min(_ratio(w) for w in mots) <= 0.2 and _ratio(mots[0]) < 1.0


def _compter(textes):
    import re
    _MIN.clear(); _MAJ.clear()
    for t in textes:
        for w in re.findall(r"[\wÀ-ÿ'’-]+", t or ""):
            if w[:1].islower():
                _MIN[w.lower()] = _MIN.get(w.lower(), 0) + 1
            elif w[:1].isupper() and not w.isupper():
                _MAJ[w.lower()] = _MAJ.get(w.lower(), 0) + 1


def construire(donnees):
    """donnees : liste de dicts de fiches (data/content)."""
    _INDEX.clear(); _NOM.clear(); _TITRES.clear()
    donnees = list(donnees)
    _compter(e.get("titre") for d in donnees for e in (d.get("episodes_recents") or []) if isinstance(e, dict))
    formes = {}
    for d in donnees:
        s = d.get("slug")
        if not s:
            continue
        _TITRES[s] = d.get("title") or s
        propre = cle(d.get("title") or "")
        for e in d.get("episodes_recents") or []:
            if not isinstance(e, dict):
                continue
            for n in noms_episode(e):
                k = cle(n)
                if not k or k == propre or not valable(n):   # l'emission qui se nomme elle-meme
                    continue
                prec = _INDEX.setdefault(k, {}).get(s)
                if not prec or (e.get("date") or "") > (prec[0] or ""):
                    _INDEX[k][s] = (e.get("date") or "", e.get("titre") or "")
                formes.setdefault(k, {}).setdefault(n, 0)
                formes[k][n] += 1
    for k, f in formes.items():
        _NOM[k] = max(f.items(), key=lambda x: x[1])[0]


def lien(slug, e):
    """Meilleur lien pour l'episode e de l'emission slug, ou None."""
    meilleur = None
    for n in noms_episode(e):
        k = cle(n)
        autres = {s: v for s, v in (_INDEX.get(k) or {}).items() if s != slug}
        if not autres or len(_INDEX.get(k) or {}) > TROP_REPANDU:
            continue
        # Le nom le plus RARE est le plus parlant (« Teddy Riner » avant « Paris »).
        rang = len(_INDEX[k])
        if meilleur is None or rang < meilleur[0]:
            meilleur = (rang, k, autres)
    if not meilleur:
        return None
    _, k, autres = meilleur
    choix = sorted(autres.items(), key=lambda x: x[1][0] or "", reverse=True)[:MAX_EMISSIONS]
    return _NOM.get(k, k), [(s, _TITRES.get(s, s), t, dt) for s, (dt, t) in choix]
