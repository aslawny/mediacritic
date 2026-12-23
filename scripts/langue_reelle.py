#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Langue reelle d'une emission, lue dans ses textes (24/12/2026).

La langue declaree dans un flux est souvent fausse ou absente. On compte ici les
mots-outils de chaque langue dans la presentation et les titres d'episodes.
Regle d'or du catalogue : jamais de verdict sans preuve positive. Texte trop
court ou partage -> None, et la fiche garde sa langue actuelle ; du francais
franc dans l'un des deux textes suffit a garder « fr »."""
import re
import unicodedata

MOTS = {
    "fr": "le les des une du aux est sont avec pour dans qui que nous vous chaque sans cette leur ainsi chez ce ces et ou au sur pas plus tout tous notre votre vos nos mon ma mes son ses je tu il elle on comment pourquoi avoir etre fait faire comme mais meme d l qu c j n s m",
    "en": "the and of to is are with for your you we our this that from about how what why who their they his her on at by be it all have has not will can my i as an into more when or if was us new",
    "es": "el los las y con para por del una como su sus es son en al lo mas pero que este esta estos nuestro nuestra donde cuando quien muy sobre todo todos hay ser tu mi nos se la un de",
    "de": "der die das und ist mit fur von zu den dem ein eine einen nicht sich auf wir ihr ich du sie es im in wie was warum auch aus bei uber oder euch uns wird sind am zum zur mehr aber",
    "it": "il gli che di e con per una del della dei delle nel nella sono come questo questa piu anche ma noi ci si non al alla da dal un lo la le i in su tra perche chi",
    "pt": "o os as e com para por uma do da dos das no na nos nas que nao mais como voce voces seu sua sao em um ao pelo pela sobre isso este esta mas tambem muito quem eu",
    "nl": "de het een en van met voor niet zijn is op te dat die in je wij we ik over aan ook naar bij uit wat hoe waarom maar door om er deze dit",
    "ca": "el els les i amb per una del dels que es son com mes aquest aquesta amb nosaltres tot tots la un de en al als",
    "sv": "och att det som en pa ar av for med den till inte om ett vi jag du har var fran hur", "no": "og at det som en pa er av for med den til ikke om et vi jeg du har fra hvordan",
    "pl": "i w na z do nie sie to jest o jak co po dla przez ze oraz od", "cs": "a je se na to ze v s z do pro jak si co ale nebo podcast jsou jsem ktery ktera ktere nove kazdou jeho",
    "sk": "a je sa na to ze v s z do pre ako si co ale alebo su som ktory ktora ktore nove kazdy jeho",
    "da": "og at det som en pa er af for med den til ikke om et vi jeg du har fra hvordan hvad os blive",
    "hu": "a az es hogy nem is egy van olyan mint meg vagy ha csak ezt azt mi amely", "ro": "si de la in cu pe un o ca nu este din pentru care mai despre sunt ce",
    "id": "yang dan di dari untuk dengan ini itu kita akan bisa ke pada tidak adalah juga", "fi": "ja on se etta ei ole kun niin mutta tai myos joka mita",
    "tr": "ve bir bu ile icin da de ne nasil daha cok olarak",
}
PRINCIPALES = {"fr", "en", "es", "de", "it", "pt"}
MOTS = {k: set(v.split()) for k, v in MOTS.items()}
ECRITURES = [("ru", "Ѐ-ӿ"), ("ar", "؀-ۿ"), ("he", "֐-׿"), ("ja", "぀-ヿ"), ("ko", "가-힯"),
             ("zh", "一-鿿"), ("el", "Ͱ-Ͽ"), ("hi", "ऀ-ॿ"), ("th", "฀-๿")]
_BRUIT = re.compile(r"https?://\S+|www\.\S+|\S+@\S+|[@#]\w+|<[^>]+>")


def _mots(t):
    t = _BRUIT.sub(" ", str(t or "")).lower().replace("’", "'")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-zß]+", t)


def detecter(texte, mini=4):
    """(langue, points, points du suivant) ; langue None sans preuve nette."""
    brut = _BRUIT.sub(" ", str(texte or ""))
    lettres = sum(c.isalpha() for c in brut)
    for code, plage in ECRITURES:
        if lettres >= 8 and len(re.findall(f"[{plage}]", brut)) > lettres * .4:
            return code, lettres, 0
    m = _mots(brut)
    if not m:
        return None, 0, 0
    pts = {}
    for mot in m:
        porteurs = [k for k, v in MOTS.items() if mot in v]
        for k in porteurs:                       # un mot partage compte moins
            pts[k] = pts.get(k, 0) + 1 / len(porteurs)
    if not pts:
        return None, 0, 0
    r = sorted(pts.items(), key=lambda x: -x[1]) + [("", 0)]
    (l1, p1), (_, p2) = r[0], r[1]
    if l1 not in PRINCIPALES and (p1 < 6 or len({x for x in m if x in MOTS[l1] and len(x) > 1}) < 5):
        return None, round(p1, 1), round(p2, 1)  # langue rare : preuve plus large exigee
    return (l1 if p1 >= mini and p1 >= 1.5 * p2 else None), round(p1, 1), round(p2, 1)


# Une emission qui annonce du francais se garde en l'etat, meme bilingue.
FRANCAIS = re.compile(r"\b(?:en|du|le) fran[cç]ais\b|francophone|fran[cç]ais[- ]|\bfrench[- /&]+(?:english|anglais)", re.I)


def _presentation(d):
    """Mesure sur le texte s'il est la, sinon celle gardee par droits.signaux."""
    garde = (d.get("signaux") or {}).get("lang")
    if garde and not d.get("description"):
        return tuple(garde)
    return detecter(f"{d.get('title') or ''}. {d.get('description') or ''}")


def langue_fiche(d):
    """(langue ou None, langue de la presentation, langue des titres)."""
    pres = _presentation(d)
    titres = detecter(" . ".join(str(e.get("titre") or e.get("title") or "") for e in
                                 (d.get("videos") or d.get("episodes_recents") or [])), 3)
    a, b = pres[0], titres[0]
    if "fr" in (a, b):
        return "fr", a, b
    if a and b and a != b:
        return None, a, b
    # Une chaine YouTube francaise a souvent une presentation en anglais : il
    # faut que ses titres de videos le confirment.
    if d.get("type") == "youtube" and not (a and b):
        return None, a, b
    if (d.get("signaux") or {}).get("annonce_fr") or FRANCAIS.search(f"{d.get('title') or ''} {d.get('description') or ''}"):
        return None, a, b
    return a or b, a, b


def appliquer(d, declaree=""):
    """Met a jour d["langue"] (catalogue francophone) ; vrai si change.
    Champ absent = francais. Sans preuve nette, rien ne bouge."""
    if d.get("mediacritic") or d.get("langue_verifiee"):
        return False
    l, _, _ = langue_fiche(d)
    if l and l != "fr" and str(declaree).lower().startswith("fr"):
        return False                              # le flux se dit francais
    if not l or l == (d.get("langue") or "fr"):
        return False
    if l == "fr":
        d.pop("langue", None)
    else:
        d["langue"] = l
    return True


def corriger_intl(d, langues):
    """Catalogue international : la langue du pays d'import n'est corrigee que
    si presentation ET titres disent la meme autre langue, ou si la
    presentation seule est sans ambiguite et les titres muets."""
    if d.get("langue_verifiee"):
        return False
    a, p1, p2 = _presentation(d)
    _, _, b = langue_fiche(d)
    if a and a in langues and a != d.get("langue") and (b == a or (not b and p1 >= 2.5 * p2)):
        d["langue"] = a
        return True
    return False


def passer(dossier, langues=None):
    """Tout un dossier de fiches, avant la generation des pages."""
    import json
    from pathlib import Path
    dossier, n = Path(dossier), 0
    try:
        flux = json.loads((dossier.parent / "_feed_langs.json").read_text(encoding="utf-8"))
    except Exception:
        flux = {}
    for p in sorted(dossier.glob("*.json")):
        try:
            brut = p.read_text(encoding="utf-8-sig")
            d = json.loads(brut)
        except Exception:
            continue
        if corriger_intl(d, langues) if langues else appliquer(d, flux.get(d.get("slug")) or ""):
            ret = 2 if brut.lstrip().startswith("{\n  ") else None
            p.write_text(json.dumps(d, ensure_ascii=False, indent=ret) + ("\n" if brut.endswith("\n") else ""),
                         encoding="utf-8")
            n += 1
    print(f"  langue corrigee : {n} fiche(s) de {dossier.name}")
    return n
