# -*- coding: utf-8 -*-
"""Texte des episodes (verbatim) : import ponctuel des scripts Word.

Decision de l'utilisateur (19/12/2026) : publier, sous chaque critique, le
texte de l'episode a partir des SCRIPTS (pas de transcription de l'audio),
relus : fautes de frappe evidentes corrigees, notes de travail retirees,
aucune replique reecrite. Mention affichee : le texte peut differer
legerement de l'enregistrement.

Ce script ne tourne PAS dans les robots : les scripts vivent dans le dossier
OneDrive de l'equipe. Il ecrit data/verbatim/<slug>.json, que
generate_fiches.py lit ensuite.

  python scripts/importer_verbatim.py "<dossier MediaCritic>"            # tout
  python scripts/importer_verbatim.py "<dossier>" --ep 55 --montrer      # relire un episode

Les corrections (fautes, notes retirees) sont dans data/verbatim/_corrections.json :
chaque entree est {"ep": n|"*", "avant": "...", "apres": "..."}, appliquee
telle quelle et comptee : une correction qui ne trouve plus rien est signalee.
"""
import glob
import html
import json
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
OUT = ROOT / "data" / "verbatim"
CORR = OUT / "_corrections.json"

# Noms des voix (prenoms d'antenne, deja publics sur qui-sommes-nous.html).
VOIX = {"alex": "Alex", "lolo": "Lolo", "gaëlle": "Gaëlle", "gaelle": "Gaëlle",
        "jael": "Jael", "jaël": "Jael", "ali": "Ali", "steph": "Steph", "stéphanie": "Steph",
        "aly-bocar": "Ali"}
_NOMS = "|".join(sorted({re.escape(k) for k in VOIX}, key=len, reverse=True))
# « [Alex] », « Alex — », « LOLO : », « Lolo :Bonjour », « LOLO Bonjour » (majuscules)
_RX_DEBUT = re.compile(r"^\s*(?:\[\s*(" + _NOMS + r")\s*\]\s*|(" + _NOMS + r")\s*(?:\(.{0,30}?\)\s*)?[:—–]\s*|(" + _NOMS + r")\s*-\s+|([A-ZÀ-Ý]{3,8})\s+(?=[A-ZÀ-Ý][a-zà-ÿ]))", re.I)
# Nom colle a la replique (gras dans Word) : « LoloBonjour à toutes… »,
# ou suivi d'une simple espace : « Lolo J'allais demander. »
_RX_COLLE_NOM = re.compile(r"^\s*((?i:" + _NOMS + r"))\s?(?=[A-ZÀ-Ý«\"“])")
# Distribution en tete de script : « Lolo interroge Alex », « Alex reçoit Lolo »
_RX_DISTRIB = re.compile(r"^\s*(" + _NOMS + r")\s+(interroge|reçoit|reçoivent|avec)\b", re.I)
_RX_SEUL = re.compile(r"^\s*\[?\s*(" + _NOMS + r")\s*\]?\s*:?\s*$", re.I)
# Replique collee a la precedente : « …ailleurs ?GAËLLE :Parce que… »
_RX_COLLE = re.compile(r"(?<=[.!?…»)])\s*(?=(?:" + _NOMS + r")\s*:)", re.I)


def lire_docx(p):
    x = zipfile.ZipFile(p).read("word/document.xml").decode("utf-8")
    out = []
    for para in re.findall(r"<w:p[ >].*?</w:p>", x, re.S):
        t = "".join(m.group(1) if m.group(1) is not None else "\n"
                    for m in re.finditer(r"<w:t(?: [^>]*)?>([^<]*)</w:t>|<w:br/>|<w:cr/>", para))
        out.append(html.unescape(t).replace("\r", "\n").replace("\xa0", " "))
    return out


def choisir_scripts(racine):
    """{numero: chemin du .docx}. Dossier « EpisodeN-… » : le numero du DOSSIER
    fait foi (les noms de fichiers sont parfois decales). Plusieurs versions :
    la plus recente (les autres sont des copies de conflit de synchronisation). « MenuManga » (ep. 16) est un autre texte, ecarte."""
    dossiers = glob.glob(os.path.join(racine, "Episodes Diffusés", "Saison*", "Episode*")) + \
        glob.glob(os.path.join(racine, "Episodes Futurs", "Episode*"))
    choix = {}
    for d in dossiers:
        m = re.match(r"Episode\s*(\d+)", os.path.basename(d))
        if not m:
            continue
        fs = [f for f in glob.glob(os.path.join(d, "*.docx"))
              if not os.path.basename(f).startswith("~$") and "MenuManga" not in f and zipfile.is_zipfile(f)]
        if fs:
            choix[int(m.group(1))] = max(fs, key=os.path.getmtime)
    return choix


def _est_titre(l):
    """Intertitre de script : « INTRO », « LE FOND », « 1. LES SPEAKERS »,
    « BLOC 1 — Ouverture », « 3. Le ton (2:10) »."""
    s = l.strip().strip("🎧🎙️🎬 ").strip()
    if not s or len(s) > 70 or s.endswith((".", "…", ",")):
        return None
    if s.endswith(("?", "!")) and s.upper() != s:
        return None
    if "/" in s and len(s) <= 40 and not re.search(r"[.!?]", s):
        t = s             # « Bio / animateur » : etiquette de partie
    elif re.match(r"^(BLOC|PARTIE|SEGMENT)\s*\d+", s, re.I) or re.match(r"^\d+\s*[.)]\s*\S", s):
        t = re.sub(r"^(BLOC|PARTIE|SEGMENT)\s*\d+\s*[—–:-]?\s*|^\d+\s*[.)]\s*", "", s, flags=re.I)
    elif s.upper() == s and re.search(r"[A-ZÀ-Ý]{3}", s):
        t = s
    else:
        return None
    t = re.sub(r"\s*\(\s*\d+\s*[:h–-].*?\)\s*$|\s*\(\s*~?\d+.*?(sec|min).*?\)\s*$", "", t, flags=re.I).strip(" —–-:")
    return t[:1].upper() + t[1:].lower() if t else None


def analyser(paras):
    """Liste de blocs {"titre": str} ou {"voix": str|None, "texte": str}."""
    lignes = []
    for p in paras:
        for l in _RX_COLLE.sub("\n", p).split("\n"):
            lignes.append(l)
    blocs, voix, debut = [], None, False
    for l in lignes:
        s = l.strip().lstrip("🎙️🎧🎬🎤 \ufe0f").strip()
        if not s:
            continue
        if re.match(r"^SHOW NOTES|^Descriptif plateforme", s, re.I):
            break             # la description des plateformes suit le script : pas dite
        if _RX_DISTRIB.match(s) or "http" in s:
            continue          # distribution, ou liste de liens (notes de description)
        m = _RX_SEUL.match(s)
        if m:
            voix, debut = VOIX[m.group(1).lower()], True
            continue
        m = _RX_DEBUT.match(s) or _RX_COLLE_NOM.match(s)
        nom = None
        if m:
            brut = next(g for g in m.groups() if g)
            nom = VOIX.get(brut.lower())
        if nom:
            voix, debut = nom, True
            s = s[m.end():].strip()
            if s:
                blocs.append({"voix": voix, "texte": s})
            continue
        t = _est_titre(s)
        if t is not None:
            if debut:
                blocs.append({"titre": t})
            continue
        if not debut:
            continue          # titre du document, distribution, duree : avant la 1re replique
        if re.fullmatch(r"[\[(].*[\])]", s) or re.fullmatch(r"—.*—", s):
            continue          # indication de regie : [Musique de fin], (rires), — FIN —
        if blocs and "texte" in blocs[-1] and blocs[-1]["voix"] == voix:
            blocs[-1]["texte"] += "\n" + s
        else:
            blocs.append({"voix": voix, "texte": s})
    # Intertitres sans replique derriere (fin de script) : retires.
    while blocs and "titre" in blocs[-1]:
        blocs.pop()
    return blocs


MARQUE = re.compile(r"(?<![\w/@.])M[ée]dia ?[Cc]riti(?:que|c)(?!\w|\.\w|[@/])")


def corriger(ep, blocs, corrections, usage):
    for b in blocs:
        if "texte" not in b:
            continue
        t = b["texte"]
        for i, c in enumerate(corrections):
            if c["ep"] in ("*", ep) and c["avant"] in t:
                t = t.replace(c["avant"], c["apres"])
                usage[i] = usage.get(i, 0) + 1
        # Nom de la marque unifie (20/12/2026) : les scripts disent aussi
        # « Médiacritique », « Mediacritic », « MediaCritique ».
        t = MARQUE.sub("MediaCritic", t)
        # Surnoms (« Alex aka X ») : jamais publies (donnees personnelles, 19/12/2026).
        t = re.sub(r"\s+aka\s+[\w-]+", "", t)
        # Reperes de duree et bruitages : notes de realisation, pas du texte dit.
        t = re.sub(r"\s*\(\s*~?\d+\s*(min|sec)[^)]*\)|\s*\((ah ?ah|ahahah|rires?|sifflement|musique[^)]*)\)", "", t, flags=re.I)
        # « MediaCritic.Aujourd’hui » : espace manquante apres un point.
        t = re.sub(r"(?<=[a-zà-ÿ)»”]{2}[.!?…])(?=[A-ZÀ-Ý«])", " ", t)
        t = re.sub(r"(?<=[a-zà-ÿ][,;])(?=[a-zà-ÿA-ZÀ-Ý])", " ", t)
        t = re.sub(r"[ \t]{2,}", " ", t)
        t = re.sub(r" +([,.])", r"\1", t)
        t = re.sub(r"\(\s*\)", "", t)
        b["texte"] = "\n".join(x.strip() for x in t.split("\n") if x.strip())
    # Une correction peut couper une replique collee a la precedente :
    # « … largeur [[Lolo]] C'est beau. » -> nouvelle replique de Lolo.
    out = []
    for b in blocs:
        if "texte" not in b or "[[" not in b["texte"]:
            out.append(b)
            continue
        morceaux = re.split(r"\s*\[\[(\w+)\]\]\s*", b["texte"])
        if morceaux[0].strip():
            out.append({"voix": b["voix"], "texte": morceaux[0].strip()})
        for nom, txt in zip(morceaux[1::2], morceaux[2::2]):
            out.append({"voix": VOIX[nom.lower()], "texte": txt.strip()})
    return [b for b in out if b.get("titre") or b.get("texte")]


def main():
    racine = sys.argv[1]
    seul = int(sys.argv[sys.argv.index("--ep") + 1]) if "--ep" in sys.argv else None
    reviews = json.loads((ROOT / "data" / "mc_reviews.json").read_text(encoding="utf-8"))
    corrections = json.loads(CORR.read_text(encoding="utf-8")) if CORR.exists() else []
    usage = {}
    OUT.mkdir(exist_ok=True)
    for ep, chemin in sorted(choisir_scripts(racine).items()):
        if seul and ep != seul:
            continue
        r = reviews.get(str(ep)) or {}
        if not r.get("slug") or r.get("note") is None:
            continue          # hors-serie (FAQ) : pas de fiche
        blocs = corriger(ep, analyser(lire_docx(chemin)), corrections, usage)
        sans_voix = sum(1 for b in blocs if "texte" in b and not b["voix"])
        mots = sum(len(b["texte"].split()) for b in blocs if "texte" in b)
        if "--montrer" in sys.argv:
            for b in blocs:
                print(f"\n## {b['titre']}" if "titre" in b else f"{b['voix'] or '?'} — {b['texte']}")
            continue
        (OUT / f"{r['slug']}.json").write_text(json.dumps(
            {"ep": ep, "slug": r["slug"], "mots": mots, "blocs": blocs},
            ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"ép. {ep:2} {r['slug']:42} {mots:5} mots, {len(blocs):3} blocs"
              + (f", {sans_voix} sans voix" if sans_voix else ""))
    if not seul:
        for i, c in enumerate(corrections):
            if not usage.get(i):
                print("  ! correction sans effet :", c)


if __name__ == "__main__":
    main()
