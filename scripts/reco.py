# -*- coding: utf-8 -*-
"""Recommandations « À découvrir aussi » par ressemblance réelle (06/12/2026).

Avant : même catégorie, triée par popularité. Toutes les fiches d'une
catégorie proposaient donc les 6 mêmes émissions.
Ici : on compare le vocabulaire des descriptions et des titres d'épisodes
récents (TF-IDF, similarité cosinus), puis on pondère :
  - catégorie commune, même type (podcast / YouTube), même rythme ;
  - émission encore active, popularité (faible poids, pour départager).
Chaque suggestion porte sa raison, tirée des données (mots communs, rythme).
Uniquement des fiches existantes. Aucune donnée inventée.

Calcul à la demande : l'index est construit une fois (rapide), les voisins
d'une fiche sont calculés seulement quand elle est rendue.
"""
import math
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date

# Mots trop génériques pour dire qu'on parle du même sujet. Le filtre par
# fréquence (MAX_DF) écarte déjà la plupart des mots-outils, dans toute langue.
VIDES = set("""
podcast podcasts episode episodes emission emissions chaine chaines video videos youtube
abonne abonnez abonnes abonnement saison saisons nouveau nouveaux nouvelle nouvelles chaque
semaine semaines mois jour jours annee annees invite invites invitee avec dans pour plus tout
tous toute toutes cette votre notre nous vous leur leurs aussi comme entre sans sous etre faire
fait bien tres encore depuis retrouvez ecoutez decouvrez suivez rejoignez instagram facebook
twitter tiktok spotify apple deezer contact partenariat gmail http https www lundi mardi
mercredi jeudi vendredi samedi dimanche part partie live direct complet integrale officiel
officielle bonus extrait extraits trailer teaser numero quoi pourquoi comment quand faut
alors voici voila meme autres autre avant apres toujours jamais rien chose choses
nbsp quot amp janvier fevrier mars avril juin juillet aout septembre octobre novembre decembre
entier entiere fonde fondee grand grande grands grandes petit petite format nouveaute nouveaute
premier premiere dernier derniere histoire histoires question questions sujet sujets
acast ausha podcastics utile utiles principal principale traite
""".split())

MAX_DF = 0.015     # mot présent dans plus de 1,5 % des fiches : trop banal
MIN_DF = 2         # mot propre à une seule fiche : ne relie rien
TERMES_DOC = 40    # mots les plus forts gardés par fiche
SEUIL = 0.06       # similarité minimale pour proposer une fiche
LIB_CAT = {"societe": "société", "economie": "économie", "sante": "santé",
           "litterature": "littérature", "developpement personnel": "développement personnel",
           "jeu video": "jeu vidéo", "geopolitique": "géopolitique", "education": "éducation",
           "actualite": "actualité", "bien-etre": "bien-être", "cinema": "cinéma",
           "series": "séries", "decouverte": "découverte"}
_MOT = re.compile(r"[a-zà-ÿœæ]{4,}", re.I)


def _plat(mot):
    s = unicodedata.normalize("NFKD", mot.lower())
    s = "".join(c for c in s if not unicodedata.combining(c)).replace("œ", "oe").replace("æ", "ae")
    if len(s) > 5 and s[-1] in "sx":
        s = s[:-1]
    if len(s) > 5 and s[-1] == "e":
        s = s[:-1]
    return s


# Comparés sous la même forme que les mots du texte (sans accent, sans pluriel).
VIDES = {_plat(m) for m in VIDES}


def _parlant(mot):
    """Mot montrable comme raison : pas un verbe ni un participe (« rater »,
    « incarné »). Les noms en -té (« santé », « liberté ») restent."""
    m = mot.lower()
    if m.endswith(("er", "ir")):
        return False
    if m.endswith(("é", "ée", "és", "ées")) and not m.endswith(("té", "tés")):
        return False
    return True


def rythme(d):
    f = d.get("frequence_jours")
    try:
        f = float(f)
    except (TypeError, ValueError):
        return None
    if f <= 0:
        return None
    if f <= 2:
        return "chaque jour"
    if f <= 10:
        return "chaque semaine"
    if f <= 45:
        return "chaque mois"
    return None


def _jours_inactif(d, auj):
    try:
        return (auj - date.fromisoformat(str(d.get("derniere_activite"))[:10])).days
    except ValueError:
        return None


class Index:
    def __init__(self, all_data, auj=None):
        self.auj = auj or date.today()
        self.docs = {}
        self.vec = {}
        self.post = defaultdict(list)
        self.affiche = defaultdict(Counter)
        brut = {}
        df = Counter()
        for d in all_data:
            slug = d.get("slug")
            if not slug:
                continue
            self.docs[slug] = d
            textes = [d.get("description") or "", d.get("description_mediacritic") or ""]
            for e in d.get("episodes_recents") or []:
                if isinstance(e, dict):
                    textes.append(e.get("titre") or "")
            tf = Counter()
            for t in textes:
                t = re.sub(r"&[a-z]+;|&#\d+;", " ", t)
                for m in _MOT.findall(t):
                    k = _plat(m)
                    if k in VIDES or k.isdigit() or k.endswith(("ez", "ment")):
                        continue
                    tf[k] += 1
                    self.affiche[k][m] += 1
            brut[slug] = tf
            df.update(tf.keys())
        n = max(len(brut), 1)
        for slug, tf in brut.items():
            poids = {}
            for k, c in tf.items():
                if df[k] < MIN_DF or df[k] > MAX_DF * n:
                    continue
                poids[k] = (1 + math.log(c)) * math.log(n / df[k])
            garde = sorted(poids.items(), key=lambda x: -x[1])[:TERMES_DOC]
            norme = math.sqrt(sum(w * w for _, w in garde)) or 1
            v = {k: w / norme for k, w in garde}
            self.vec[slug] = v
            for k, w in v.items():
                self.post[k].append((slug, w))
        self._cache = {}

    def mot(self, k):
        """Forme affichée : la plus fréquente dans les textes (accents, majuscule)."""
        formes = self.affiche[k]
        total = sum(formes.values())
        minus = Counter({f: c for f, c in formes.items() if f.islower()})
        if sum(minus.values()) >= 0.3 * total:
            return minus.most_common(1)[0][0]      # nom commun
        caps = Counter({f: c for f, c in formes.items() if not f.isupper()}) or formes
        f = caps.most_common(1)[0][0]
        return f[:1].upper() + f[1:]   # nom propre (Napoléon, OpenAI)

    def voisins(self, slug, admis=None, n=12):
        """[(slug, score, mots_communs)] triés. `admis(d)` filtre les candidats."""
        cle = (slug, n)
        if cle in self._cache:
            return self._cache[cle]
        src = self.docs.get(slug)
        v = self.vec.get(slug) or {}
        acc = defaultdict(float)
        for k, w in v.items():
            for autre, w2 in self.post[k]:
                if autre != slug:
                    acc[autre] += w * w2
        cats = set(src.get("categories") or []) if src else set()
        ry = rythme(src) if src else None
        res = []
        for autre, cos in acc.items():
            if cos < SEUIL:
                continue
            d = self.docs[autre]
            if admis and not admis(d):
                continue
            commun = bool(cats & set(d.get("categories") or []))
            if not commun and cos < 0.2:
                continue   # hors catégorie : seulement si le sujet est vraiment proche
            s = cos * (1.25 if commun else 1.0)
            if src and d.get("type") == src.get("type"):
                s *= 1.1
            if ry and rythme(d) == ry:
                s *= 1.1
            j = _jours_inactif(d, self.auj)
            s *= 0.8 if j is None else (0.5 if j > 365 else 0.8 if j > 120 else 1.0)
            pf = d.get("platforms") or {}
            pop = (int((pf.get("apple") or {}).get("ratingCount") or 0)
                   or int((pf.get("youtube") or {}).get("subscribers") or 0) // 1000)
            s *= 1 + 0.04 * math.log10(1 + pop)
            communs = [k for k in v if k in self.vec[autre]]
            # Un seul mot en commun : trop fragile (« réunir », « issus »)
            # sauf ressemblance forte.
            if len(communs) < 2:
                continue
            mots = [m for m in (self.mot(k) for k in sorted(
                communs, key=lambda k: -v[k] * self.vec[autre][k])) if _parlant(m)][:2]
            if not mots:
                continue   # seuls des verbes en commun : lien trop faible
            res.append((autre, s, mots))
        res.sort(key=lambda x: -x[1])
        res = res[:n]
        self._cache[cle] = res
        return res

    def raison(self, slug, autre, mots):
        """Une ligne courte, vraie dans la durée (pas de « cette semaine »)."""
        morceaux = []
        if mots:
            morceaux.append(" · ".join(mots))
        src, d = self.docs.get(slug) or {}, self.docs.get(autre) or {}
        ry = rythme(d)
        if ry and ry == rythme(src):
            morceaux.append(ry)
        return " — ".join(morceaux)
