# -*- coding: utf-8 -*-
"""Textes de tiers : la regle, en UN seul endroit (24/12/2026).

Appele par l'import et par la generation : quel que soit son chemin d'entree,
une fiche de PODCAST passe ici avant d'etre publiee.

1. Presentation de l'editeur (Apple, flux) : lue pour en tirer des SIGNAUX
   (langue, section, noms propres...), puis jetee. Jamais enregistree.
2. Avis d'auditeurs Apple : jamais enregistres. La note, le nombre de notes et
   le lien restent.
3. Texte affiche : `description_mediacritic` (le notre, prioritaire), sinon des
   phrases construites sur des faits (nom, auteur, theme, langue, rythme).
4. Extrait court du flux officiel, cite et source, sur la fiche seulement :
   presentations.py (decision de l'utilisateur, 01/01/2027).
Chaines YouTube : leur presentation ne vient pas d'Apple, elle est conservee."""
import hashlib
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent

# --------------------------------------------------------------------- signaux
SEXE = re.compile(
    r"(?<![\wÀ-ÿ])(?:sex|sexe|sexes|sexo|sesso|seks|sexy|sexu[ae]l\w*|sexualit\w*|sexualid\w*|sexuell\w*|sessual\w*"
    r"|seksu\w*|sexolog\w*|sexpert\w*|erot\w*|erót\w*|érot\w*|porn\w*|kink\w*|bdsm|fetish\w*|f[eé]tich\w*|swing(?:er|ers|ing)"
    r"|libertin\w*|échangist\w*|orgas\w*|masturb\w*|tantra|tantri\w*|cuckold\w*|hotwif\w*|threesome\w*"
    r"|non-?monogam\w*|poly?amor\w*|poliamor\w*|femdom|domme|hentai|nsfw|libido|kamasutra|camasutra|gemidos)(?![\wÀ-ÿ])", re.I)
_TWITCH_RX = re.compile(r"twitch\.tv/([A-Za-z0-9_]{3,25})(?![A-Za-z0-9_/])", re.I)
_TWITCH_PAS_COMPTE = {"videos", "directory", "settings", "subscriptions", "downloads", "jobs",
                      "turbo", "store", "products", "team", "search", "p"}
_MAJ = "A-ZÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸ"
_CAPITALE = re.compile(r"(?<=[^\s.!?…:•|\-–—])\s+([%s][\w'’-]{2,})" % _MAJ)


def signaux(d, texte):
    """Ce que le site a besoin de savoir de la presentation, sans la garder :
    des drapeaux et des noms propres, jamais une phrase. Cles absentes = rien."""
    import desirs
    import detect_complot as dc
    import entites
    import langue_reelle
    from lang_filter import texte_manifestement_francais
    txt = " ".join((texte or "").split())
    if not txt:
        return {}
    s = {"lu": 1}
    if texte_manifestement_francais(d.get("title"), d.get("author"), txt):
        s["fr"] = 1
    s["lang"] = list(langue_reelle.detecter(f"{d.get('title') or ''}. {txt}"))
    if langue_reelle.FRANCAIS.search(f"{d.get('title') or ''} {txt}"):
        s["annonce_fr"] = 1
    if SEXE.search(d.get("title") or "") or len(SEXE.findall(txt)) >= 2:
        s["sexe"] = 1
    sec = desirs.section(dict(d, description=txt, signaux=None))
    if sec:
        s["section"] = sec
    points = dc._points(txt)
    if points:
        s["points"] = points
    if dc.DEMONTE.search(txt):
        s["demonte"] = 1
    tw = {m.lower() for m in _TWITCH_RX.findall(txt)} - _TWITCH_PAS_COMPTE
    if len(tw) == 1:
        s["twitch"] = tw.pop()
    from generate_categories import CATEGORIES
    tete = (d.get("title") or "") + " " + txt[:300]
    focus = [c["slug"] for c in CATEGORIES if c.get("focus")
             and re.search(c["focus"]["critique"], tete, re.I) and re.search(c["focus"]["sujet"], tete, re.I)]
    if focus:
        s["focus"] = focus
    # Animateurs et equipe cites : ils ne sont pas des « invites » chez eux.
    noms = entites.noms(txt, maxi=20)
    dans = " ".join(noms)
    noms += [m for m in dict.fromkeys(_CAPITALE.findall(txt)) if m not in dans][:15]
    if noms and not (s.get("sexe") or sec or "sexualite" in (d.get("categories") or [])):
        s["noms"] = noms            # jamais de noms gardes sur une fiche liee a la sexualite
    return s


def signal(d, cle, defaut=None):
    return (d.get("signaux") or {}).get(cle, defaut)


def sexualite(d):
    """Fiche liee a la sexualite, toutes langues et toutes categories : pas de
    bloc « Ailleurs dans l'annuaire » (personnes citees)."""
    import desirs
    if d.get("desirs") or "sexualite" in (d.get("categories") or []) or signal(d, "sexe") or desirs.section(d):
        return True
    return bool(SEXE.search(d.get("title") or "")) or len(SEXE.findall(d.get("description") or "")) >= 2


def normaliser(d):
    """Met une fiche en conformite, sur place. Renvoie True si elle a change.
    Sans danger a repeter : une fiche deja conforme n'est pas modifiee."""
    change = d.pop("avis_publics", None) is not None
    if d.get("type") == "youtube" or "description" not in d:
        return change
    texte = (d.pop("description") or "").strip()
    if texte and " ".join(texte.split()) != " ".join((d.get("description_mediacritic") or "").split()):
        d["signaux"] = signaux(d, texte)
    return True


def normaliser_dossier(dossier):
    """Filet de la generation : tout le dossier est conforme avant les pages."""
    n = 0
    for p in sorted(Path(dossier).glob("*.json")):
        try:
            brut = p.read_text(encoding="utf-8-sig")
            d = json.loads(brut)
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("slug") and normaliser(d):
            p.write_text(json.dumps(d, ensure_ascii=False, indent=2 if '\n  "' in brut else None), encoding="utf-8")
            n += 1
    if n:
        print(f"  droits : {n} fiche(s) sans texte de tiers")
    return n


# --------------------------------------------------------------- texte factuel
THEMES = {
    "societe": "société", "education": "éducation", "bien-etre": "bien-être", "actualite": "actualité",
    "sante": "santé", "cinema": "cinéma", "numerique": "numérique", "series": "séries",
    "developpement personnel": "développement personnel", "spiritualite": "spiritualité",
    "sexualite": "sexualité", "litterature": "littérature", "economie": "économie", "carriere": "carrière",
    "parentalite": "parentalité", "temoignage": "témoignage", "gaming": "jeu vidéo", "comedie": "comédie",
    "geopolitique": "géopolitique", "jeux inde": "jeux indépendants", "judaisme": "judaïsme",
    "renovation": "rénovation", "retro": "rétro", "football americain": "football américain",
    "mathematiques": "mathématiques", "creation": "création", "beaute": "beauté", "debat": "débat",
    "recit": "récit", "energie": "énergie", "communaute": "communauté", "jeux de role": "jeux de rôle",
    "diy": "faire soi-même", "news": "actualité", "business": "entreprise", "running": "course à pied",
    "enquete": "enquête", "medias": "médias", "ecologie": "écologie", "mystere": "mystère",
}
LANGUES = {"fr": "en français", "en": "en anglais", "es": "en espagnol", "de": "en allemand",
           "it": "en italien", "pt": "en portugais", "nl": "en néerlandais", "ca": "en catalan",
           "sv": "en suédois", "no": "en norvégien", "da": "en danois", "fi": "en finnois", "pl": "en polonais",
           "cs": "en tchèque", "sk": "en slovaque", "hu": "en hongrois", "ro": "en roumain", "id": "en indonésien",
           "tr": "en turc", "ru": "en russe", "ar": "en arabe", "he": "en hébreu", "ja": "en japonais",
           "ko": "en coréen", "zh": "en chinois", "el": "en grec", "hi": "en hindi", "th": "en thaï"}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def _theme(c):
    return THEMES.get(c.lower(), c.lower())


def _themes(d, maxi=2):
    out = []
    for c in d.get("categories") or []:
        t = _theme(str(c))
        if t not in out:
            out.append(t)
    return out[:maxi]


def _variante(slug, n, sel=""):
    return int(hashlib.sha1((sel + (slug or "")).encode()).hexdigest(), 16) % n


def _nombre(n):
    return f"{int(n):,}".replace(",", "\u00a0")


def _audience(n):
    n = int(n)
    if n >= 1e6:
        return f"{n / 1e6:.1f}".replace(".", ",").replace(",0", "") + f"\u00a0million{'s' if n >= 2e6 else ''} d'abonnés"
    return (f"{round(n / 1000)}\u00a0000 abonnés" if n >= 10000 else f"{_nombre(n)} abonnés")


def _auteur(d):
    a = " ".join((d.get("author") or "").split())
    plat = lambda s: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", s or "").lower())
    if not a or "@" in a or "http" in a or plat(a) == plat(d.get("title")) or len(a) > 90:
        return ""
    return a


def _rythme(d, quoi="épisode"):
    """Frequence mesuree sur les dates de publication ; rien si l'emission ne
    publie plus depuis six mois (la mention du dernier contenu suffit)."""
    f, u = d.get("frequence_jours"), "un" if quoi == "épisode" else "une"
    if not isinstance(f, (int, float)) or f <= 0 or not _active(d):
        return ""
    if f <= 1.5:
        return f"environ {u} {quoi} par jour"
    if f <= 4:
        return f"plusieurs {quoi}s par semaine"
    if f <= 9:
        return f"environ {u} {quoi} par semaine"
    if f <= 18:
        return f"environ {u} {quoi} toutes les deux semaines"
    if f <= 45:
        return f"environ {u} {quoi} par mois"
    return f"moins d'{u} {quoi} par mois"


def _dernier(d):
    try:
        return date.fromisoformat(str(d.get("derniere_activite"))[:10])
    except ValueError:
        return None


def _active(d):
    j = _dernier(d)
    # Reference = date de mise a jour de la fiche, pas le jour du passage : le
    # texte ne change pas tout seul entre deux generations.
    try:
        ref = date.fromisoformat(str(d.get("rafraichiLe") or d.get("updatedAt"))[:10])
    except ValueError:
        ref = date.today()
    return bool(j) and (ref - j).days <= 180


def faits(d):
    """Faits sans nom, type ni auteur (podcast du jour : deja ecrits a cote)."""
    yt, th = d.get("type") == "youtube", _themes(d)
    quoi = "vidéo" if yt else "épisode"
    out = [f"Thème{'s' if len(th) > 1 else ''} : {' et '.join(th)}."] if th else []
    pf, r = d.get("platforms") or {}, _rythme(d, quoi)
    nb = (pf.get("youtube") or {}).get("videoCount") if yt else (
        (pf.get("apple") or {}).get("episodeCount") or (pf.get("spotify") or {}).get("episodeCount"))
    if nb and int(nb) > 1:
        out.append(f"{_nombre(nb)} {quoi}s en ligne" + (f", {r}." if r else "."))
    elif r:
        out.append(f"{r[0].upper() + r[1:]}.")
    return " ".join(out)


def _de(nom):
    """« de Mathieu », « d'Armelle »."""
    voyelle = unicodedata.normalize("NFD", nom[:1]).lower()[:1] in tuple("aeiou")
    return f"d'{nom}" if voyelle and nom[1:2].islower() else f"de {nom}"


def _phrases(d):
    titre = " ".join((d.get("title") or d.get("slug") or "").split())
    lg = LANGUES.get(d.get("langue") or "fr", "en français")
    au, th = _auteur(d), _themes(d)
    themes = " et ".join(th)
    yt = d.get("type") == "youtube"
    pf = d.get("platforms") or {}
    v = _variante(d.get("slug"), 4)
    genre = f"chaîne YouTube {lg}" if yt else f"podcast {lg}"
    un = "une" if yt else "un"
    out = []
    e, s = ("e" if yt else ""), ("s" if len(th) > 1 else "")
    G = genre[0].upper() + genre[1:]
    if au and themes:
        out.append([
            f"{titre} est {un} {genre}, proposé{e} par {au}. Thème{s} : {themes}.",
            f"{au} publie {titre}, {un} {genre}. Thème{s} : {themes}.",
            f"{G} publié{e} par {au}, {titre} est classé{e} en {themes}.",
            f"Dans l'annuaire, {titre} est classé{e} en {themes}. {G} {_de(au)}.",
        ][v])
    elif themes:
        out.append([
            f"{titre} est {un} {genre}. Thème{s} : {themes}.",
            f"{titre}, {un} {genre}. Thème{s} : {themes}.",
            f"{G}, {titre} est classé{e} en {themes}.",
            f"Dans l'annuaire, {titre} est classé{e} en {themes}. {G}.",
        ][v])
    else:
        out.append(f"{titre} est {un} {genre}" + (f", proposé{e} par {au}." if au else "."))
    y, w = pf.get("youtube") or {}, _variante(d.get("slug"), 3, "b")
    if yt:
        nb, r = y.get("videoCount"), _rythme(d, "vidéo")
        if y.get("subscribers"):
            a = _audience(y["subscribers"])
            out.append([f"La chaîne compte {a}.", f"{a[0].upper() + a[1:]} la suivent.", f"Audience : {a}."][w])
        if nb and int(nb) > 1:
            out.append(f"{_nombre(nb)} vidéos en ligne" + (f", {r}." if r else "."))
        elif r:
            out.append(f"Rythme de publication : {r}.")
    else:
        nb, r = (pf.get("apple") or {}).get("episodeCount") or (pf.get("spotify") or {}).get("episodeCount"), _rythme(d)
        if nb and int(nb) > 1:
            n = _nombre(nb)
            out.append([f"{n} épisodes sont disponibles", f"Le catalogue compte {n} épisodes", f"À écouter : {n} épisodes"][w]
                       + (f", {r}." if r else "."))
        elif r:
            out.append(f"Rythme de publication : {r}.")
    j = _dernier(d)
    if j and not _active(d):
        out.append(f"Dernière {'vidéo' if yt else 'parution'} relevée en {MOIS[j.month - 1]} {j.year}.")
    return out


def maison(d):
    """Notre propre texte, s'il existe."""
    return (d.get("description_mediacritic") or "").strip()


def extrait(d):
    """Texte du catalogue : le notre ; chaine YouTube : sa presentation."""
    return maison(d) or ((d.get("description") or "") if d.get("type") == "youtube" else "")


def twitch(d):
    """Compte Twitch cite par l'emission elle-meme, seulement s'il est unique."""
    tw = {m.lower() for m in _TWITCH_RX.findall(d.get("description") or "")} - _TWITCH_PAS_COMPTE
    return signal(d, "twitch") or (tw.pop() if len(tw) == 1 else "")


def texte(d):
    """Texte « À propos » d'une fiche : le notre, sinon les faits ; chaine
    YouTube : sa presentation (hors du champ de la regle)."""
    if d.get("type") == "youtube" and not maison(d):
        return (d.get("description") or "").replace("\r\n", "\n").replace("\r", "\n")
    return maison(d) or " ".join(_phrases(d))


def court(d, maxi=0):
    """Faits sans repeter le nom de l'emission (meta description, listes,
    podcast du jour : le nom y est deja ecrit juste avant)."""
    if d.get("type") == "youtube" and not maison(d):
        t = d.get("description") or ""
        if maxi:
            t = " ".join(re.sub(r"(https?://|www\.)\S+|\S+@\S+|[@#][\w.]+", " ", t).split())
            if len(t) > maxi:
                t = t[:maxi - 1].rsplit(" ", 1)[0].rstrip(" ,;:—-") + "…"
        return t
    if maison(d) and not maison(d).startswith("Critique et analyse"):
        t = " ".join(maison(d).split())
        if maxi and len(t) > maxi:
            t = t[:maxi].rsplit(" ", 1)[0].rstrip(" ,.;:—-") + "…"
        return t
    yt, au, th = d.get("type") == "youtube", _auteur(d), _themes(d)
    t = f"{'Chaîne YouTube' if yt else 'Podcast'} {LANGUES.get(d.get('langue') or 'fr', 'en français')}"
    if au and len(au) <= 50:
        t += f" {_de(au)}"
    if th:
        t += f", {' et '.join(th)}"
    r = _rythme(d, "vidéo" if yt else "épisode")
    if r and (not maxi or len(t) + len(r) + 3 <= maxi):
        t += f", {r}"
    return t + "."
