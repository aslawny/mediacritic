# -*- coding: utf-8 -*-
"""Noms propres d'un texte d'episode (titre ou description) : personnes,
oeuvres, sujets precis (« Teddy Riner », « Star Wars », « Intelligence
Artificielle »). Sert a relier des episodes d'emissions differentes qui
parlent de la MEME chose (decision de l'utilisateur, 01/12/2026).

Regle d'or (comme le podcast du jour) : un lien n'est propose que si le nom
figure reellement dans un episode de l'autre emission. Rien n'est devine :
on ne fait que reperer des noms ecrits.

Partage par scripts/enrich_episodes.py (noms tires des descriptions, stockes
dans episodes_recents[].noms) et scripts/liens_episodes.py (calcul des liens).
"""
import re
import unicodedata

_MAJ = "A-ZÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸ"
_MIN = "a-zàâäçéèêëîïôöùûüÿœæ"
# Mot a majuscule, noms composes compris (Marie-Dominique, Koh-Lanta, Lépine-Blondeau).
_MOT = r"[%s][%s'’]+(?:-[%s]?[%s'’]+)*" % (_MAJ, _MIN, _MAJ, _MIN)
# 2 a 4 mots a majuscule, particules permises au milieu (Charles de Gaulle).
_NOM = re.compile(r"(?<![\w%s])(%s(?:\s+(?:de|du|des|da|di|van|von|le|la|ben|el|y)\s+%s|\s+%s){1,3})(?![\w])"
                  % (_MAJ, _MOT, _MOT, _MOT))

# Premiers mots qui trahissent une phrase en « Title Case », pas un nom.
_DEBUT_INTERDIT = {
    "le", "la", "les", "un", "une", "des", "du", "de", "ce", "cet", "cette", "ces", "mon", "ma", "mes",
    "ton", "ta", "tes", "son", "sa", "ses", "notre", "nos", "votre", "vos", "leur", "leurs", "pourquoi",
    "comment", "quand", "qui", "quoi", "que", "quel", "quelle", "quels", "quelles", "où", "et", "ou",
    "mais", "avec", "sans", "pour", "par", "sur", "dans", "chez", "vers", "the", "a", "an", "how",
    "why", "what", "when", "who", "my", "your", "our", "this", "that", "is", "are", "episode", "épisode",
    "ep", "saison", "partie", "part", "chapitre", "bonus", "spécial", "special", "best", "replay",
    "live", "interview", "débat", "résumé", "hors", "teaser", "trailer", "extrait", "clip", "vlog",
    "tout", "toute", "tous", "toutes", "il", "elle", "ils", "elles", "on", "nous", "vous", "je", "tu",
    "si", "ne", "pas", "plus", "très", "trop", "faut", "voici", "voilà", "enfin", "encore", "bonjour",
}
# Mots qui, presents dans le nom, en font une formule et non un sujet.
_MOTS_INTERDITS = {
    "officiel", "officielle", "spécial", "special", "saison", "épisode", "episode", "partie", "bonus",
    "intégrale", "integrale", "replay", "podcast", "chaîne", "chaine", "live", "teaser", "trailer",
    "short", "shorts", "vlog", "clip", "best", "of", "édition", "edition", "numéro", "volume", "vol",
    "part", "chapitre", "semaine", "journal", "flash", "matinale", "émission", "emission",
}
# Lieux et formules trop generaux pour faire un « sujet en commun ».
_TROP_GENERAL = {
    "new york", "los angeles", "las vegas", "san francisco", "royaume uni", "etats unis", "états unis",
    "black friday", "noël", "nouvel an", "fête des mères", "fête des pères", "joyeux noël",
    "bonne année", "coupe du monde", "ligue des champions", "union européenne", "moyen orient",
    "côte d'azur", "île de france", "ile de france", "nouvelle aquitaine", "grand est", "world cup",
    # Antennes et plateformes : citees par routine (« retrouvez-nous sur l'appli Radio France »).
    "radio france", "france inter", "france culture", "france info", "franceinfo", "france bleu",
    "sud radio", "radio nova", "europe 1", "rtl 2", "fun radio", "radio classique", "france musique",
    "apple podcasts", "google podcasts", "spotify premium", "youtube music", "amazon music",
}


def cle(nom):
    """Forme de comparaison : sans accents, minuscules, espaces simples."""
    n = unicodedata.normalize("NFD", nom)
    n = "".join(c for c in n if unicodedata.category(c) != "Mn")
    return re.sub(r"[\s’'-]+", " ", n.lower()).strip()


def noms(texte, maxi=8):
    """Noms propres probables d'un texte, dans l'ordre, sans doublon."""
    vus, out = set(), []
    for m in _NOM.finditer(texte or ""):
        n = re.sub(r"\s+", " ", m.group(1)).strip(" -’'")
        mots = n.split(" ")
        # « Avec Bernard Werber » : on retire les mots de tete courants, on garde le nom.
        while mots and mots[0].lower() in _DEBUT_INTERDIT:
            mots = mots[1:]
        while mots and mots[0].lower() in ("de", "du", "des", "da", "di", "van", "von", "le", "la", "ben", "el", "y"):
            mots = mots[1:]
        n = " ".join(mots)
        if len(mots) < 2 or len(n) < 7:
            continue
        if any(w.lower().strip("’'") in _MOTS_INTERDITS for w in mots):
            continue
        k = cle(n)
        if k in _TROP_GENERAL or k in vus or k.startswith("radio ") or k.endswith(" radio"):
            continue
        vus.add(k)
        out.append(n)
        if len(out) >= maxi:
            break
    return out
