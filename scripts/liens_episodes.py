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
import re
from pathlib import Path

from entites import cle, noms

ROOT = Path(__file__).parent.parent
MAX_EMISSIONS = 3        # liens affiches sous un episode
TROP_REPANDU = 40        # un nom present dans plus d'emissions est trop general

_INDEX = {}              # cle -> {slug: (date, titre episode)}
_NOM = {}                # cle -> forme affichee (la plus frequente)
_TITRES = {}             # slug -> titre de l'emission
_AUTEURS = {}            # slug -> auteur (cle)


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


def _episodes(d):
    """Episodes d'une fiche : les recents, puis les `passages` (noms des 50
    derniers episodes, collecte du 07/12/2026), sans doublon de titre."""
    vus = set()
    for e in d.get("episodes_recents") or []:
        if isinstance(e, dict):
            vus.add(e.get("titre"))
            yield e
    for p in d.get("passages") or []:
        if isinstance(p, dict) and p.get("t") not in vus:
            vus.add(p.get("t"))
            yield {"titre": p.get("t"), "date": p.get("d"), "noms": p.get("n") or []}


def construire(donnees):
    """donnees : liste de dicts de fiches (data/content)."""
    _INDEX.clear(); _NOM.clear(); _TITRES.clear(); _PRENOMS.clear(); _AUTEURS.clear()
    donnees = list(donnees)
    _apprendre_prenoms(donnees)
    _compter(e.get("titre") for d in donnees for e in (d.get("episodes_recents") or []) if isinstance(e, dict))
    formes = {}
    for d in donnees:
        s = d.get("slug")
        if not s:
            continue
        _TITRES[s] = d.get("title") or s
        _AUTEURS[s] = cle(d.get("author") or "")
        propre = cle(d.get("title") or "")
        for e in _episodes(d):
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


# ─── « Ils sont aussi passés chez… » (idée 4, 06/12/2026) ─────────────────────
# Une PERSONNE (pas un sujet) citée dans un épisode de cette émission et dans
# un épisode d'une autre. Deux formulations, selon la preuve :
#   - « aussi au micro de … » : le titre de l'autre épisode montre un invité
#     (« avec X », « ft. X », « X : … », « … - X ») ;
#   - « on en parle aussi chez … » : le nom est seulement cité.
# En cas de doute, la seconde. Formulations neutres (pas de genre deviné).
_PRENOMS = set()
_PAS_PRENOM = {"one", "game", "let's", "paris", "france", "claude", "louie", "saint", "sainte",
               "san", "santa", "mont", "lac", "cap", "port", "fort", "grand", "grande", "petit",
               "petite", "new", "big", "super", "radio", "studio", "label", "notre", "dame", "sciences",
               # 07/12/2026 : marques et institutions vues dans le bloc
               "apple", "club", "digital", "europe", "fondation", "institut", "learning", "marvel",
               "miss", "ouest", "sud", "travel"}
_PAS_PERSONNE = {"madeleine de proust"}   # expression, pas une personne
MAX_PERSONNES = 6


def _apprendre_prenoms(donnees):
    """Prénoms appris sur les noms d'auteurs du catalogue (« Pierre Bellemare »),
    vus au moins 3 fois. Aucune liste écrite à la main, sauf les exclusions."""
    vus = {}
    for d in donnees:
        for part in re.split(r",|&| et ", d.get("author") or ""):
            w = part.strip().split(" ")
            if len(w) in (2, 3) and len(w[0]) > 2 and w[0][:1].isupper() and w[0][1:].islower():
                vus[w[0].lower()] = vus.get(w[0].lower(), 0) + 1
    _PRENOMS.update(p for p, n in vus.items() if n >= 3 and p not in _PAS_PRENOM)


def est_personne(nom):
    mots = nom.split()
    return (2 <= len(mots) <= 3 and mots[0].lower() in _PRENOMS and nom.lower() not in _PAS_PERSONNE
            and _ratio(mots[-1]) <= 0.2 and valable(nom))


_PAS_INTERVIEW = re.compile(r"\b(le[çc]ons?|r[ée]sum[ée]s?|livres?|book|citations?|d'apr[èe]s|selon|biographie|hommage)\b", re.I)


def _invite(nom, titre):
    n = re.escape(nom)
    t = titre or ""
    # « X : … » peut etre une actualite SUR la personne (« Clara Luciani : la
    # reedition de son album ») : non retenu. Dans le doute, « on en parle ».
    # « 5 lecons … avec Peter Thiel » : resume de son livre, pas une interview
    # (07/12/2026). Un titre qui annonce un resume, des lecons, un livre ou
    # des citations ne prouve pas un passage au micro.
    if _PAS_INTERVIEW.search(t):
        return False
    return bool(re.search(r"\b(avec|feat\.?|ft\.?|re[çc]oit|invit[ée]e?s?\s*:|en compagnie de)\s+(?:[\w’'-]+\s+){0,2}?" + n, t, re.I))


def personnes(slug, donnees_fiche):
    """[(nom, [(slug, titre emission, titre episode, date, invite)...])] pour la
    fiche `slug` : personnes citees chez elle ET ailleurs. Les plus rares
    d'abord (un invite rare parle plus qu'un president cite partout)."""
    # Animateurs et equipe : cites dans la description ou l'auteur de la
    # fiche. Ils ne sont pas « passes » chez eux.
    soi = cle((donnees_fiche.get("description") or "") + " " + " | ".join((donnees_fiche.get("signaux") or {}).get("noms") or []) + " " + (donnees_fiche.get("author") or ""))
    propre = cle(donnees_fiche.get("title") or "")
    auteur = cle(donnees_fiche.get("author") or "")
    # Prenom seul dans l'auteur ou la description (« le podcast de Patrick » :
    # Patrick Beja sur AppLoad, 07/12/2026) : sans doute l'animateur. Mieux
    # vaut oublier un invite qu'en inventer un.
    mots_soi = set(re.findall(r"[a-zà-ÿ]+", ((donnees_fiche.get("description") or "") + " " + " ".join((donnees_fiche.get("signaux") or {}).get("noms") or []) + " "
                                             + (donnees_fiche.get("author") or "")).lower()))
    ici = {}
    for e in _episodes(donnees_fiche):
        for n in noms_episode(e):
            if est_personne(n) and cle(n) not in soi and n.split()[0].lower() not in mots_soi:
                ici.setdefault(cle(n), n)

    def meme_emission(s):
        """Doublon de l'annuaire (« C ce soir » / « C Ce Soir - France
        Télévisions ») : meme titre en tete, ou meme auteur et titre proche."""
        t2 = cle(_TITRES.get(s, ""))
        return bool(propre and t2 and (t2.startswith(propre) or propre.startswith(t2)
                                       or (auteur and _AUTEURS.get(s) == auteur and propre[:8] == t2[:8])))
    res = []
    for k, n in ici.items():
        autres = {s: v for s, v in (_INDEX.get(k) or {}).items() if s != slug and not meme_emission(s)}
        if not autres or len(_INDEX.get(k) or {}) > TROP_REPANDU:
            continue
        nom = _NOM.get(k, n)
        lst = [(s, _TITRES.get(s, s), t, dt, _invite(nom, t)) for s, (dt, t) in autres.items()]
        # Invites d'abord, puis les plus recents.
        lst.sort(key=lambda x: (not x[4], -(int((x[3] or "0").replace("-", "") or 0))))
        res.append((len(_INDEX[k]), nom, lst[:MAX_EMISSIONS]))
    res.sort(key=lambda x: (not any(i for *_, i in x[2]), x[0], x[1]))
    return [(nom, lst) for _, nom, lst in res[:MAX_PERSONNES]]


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
