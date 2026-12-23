#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fiches a haut risque : ne plus les importer, ne jamais les faire revenir.

- data/_exclusions.json : identifiants Apple retires a la main. Aucun nom,
  aucun motif (le depot est public). Lu par l'import ET par la generation.
- flux_risque : une emission n'est plus importee si un LIEN vers une plateforme
  de contenu adulte payant figure dans sa presentation, dans au moins 3 de ses
  episodes, ou dans un seul si l'emission elle-meme parle de sexualite. Un lien
  isole chez une emission generaliste ne compte pas (The Adam Buxton Podcast,
  23/12/2026), ni un theme ou le seul nom d'une plateforme."""
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.parent
FICHIER = ROOT / "data" / "_exclusions.json"
LIEN_ADULTE = re.compile(
    r"(?<![a-z0-9-])(?:onlyfans\.com|fansly\.com|manyvids\.com|mym\.fans|justfor\.fans|loyalfans\.com|fanvue\.com"
    r"|fancentro\.com|clips4sale\.com|chaturbate\.com|stripchat\.com)(?![a-z0-9-])", re.I)
TRACES = ["sujets_archive", "sujets_fiches", "_dates_apple", "_desc_state", "_eps_state", "_feed_langs",
          "_feed_urls", "_avis_state", "_avis_epuises", "_apple_genres", "_apple_sans_episodes"]


def _lire():
    try:
        return {str(x) for x in json.loads(FICHIER.read_text(encoding="utf-8"))}
    except FileNotFoundError:
        return set()


EXCLUS = _lire()


def id_apple(d):
    t = ((d.get("platforms") or {}).get("apple") or {}).get("trackId")
    return str(t) if t else ""


def est_exclu(d):
    return id_apple(d) in EXCLUS


def haut_risque(texte):
    return bool(LIEN_ADULTE.search(texte or ""))


def flux_a_risque(feed_url, timeout=15):
    """Lit 512 Ko du flux et applique flux_risque. Flux muet : False."""
    if not (feed_url or "").startswith("http"):
        return False
    try:
        req = urllib.request.Request(feed_url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; MediaCriticBot/1.0)", "Range": "bytes=0-524287"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return flux_risque(r.read(524288).decode("utf-8", "ignore"))
    except Exception:
        return False


def exclure(track_id):
    """Ajoute un identifiant a la liste : il ne sera plus jamais propose."""
    if track_id and str(track_id) not in EXCLUS:
        EXCLUS.add(str(track_id))
        FICHIER.write_text(json.dumps(sorted(EXCLUS), indent=0) + "\n", encoding="utf-8")


THEME_ADULTE = re.compile(r'<itunes:category text="Sexuality"|(?<![a-z])(?:sex|sexual|sexuality|swing(?:er|ers|ing)|kinks?|kinky|bdsm'
                          r'|fetish|erotic\w*|erotik\w*|er[oó]tic\w*|porn\w*|cuck\w*|non-?monogam\w*|sexo|sesso|gemidos)(?![a-z])', re.I)


def flux_risque(xml):
    """Verdict sur le debut d'un flux RSS deja lu."""
    tete, *episodes = re.split(r"<item[\s>]", xml or "")
    if haut_risque(tete):
        return True
    n = sum(1 for e in episodes if haut_risque(e))
    return n >= 3 or (n >= 1 and bool(THEME_ADULTE.search(tete)))


def _net(x, slugs):
    if isinstance(x, dict):
        return {k: _net(v, slugs) for k, v in x.items() if k not in slugs and k.split("|", 1)[0] not in slugs
                and not (isinstance(v, dict) and v.get("slug") in slugs)}
    if isinstance(x, list):
        return [_net(v, slugs) for v in x if not (isinstance(v, dict) and v.get("slug") in slugs)]
    return x


def effacer_traces(slugs):
    """Oublie des fiches retirees dans les fichiers d'etat et l'historique."""
    slugs = set(slugs)
    if not slugs:
        return
    for f in [ROOT / "data" / f"{n}.json" for n in TRACES] + sorted((ROOT / "data" / "history").glob("*.json")):
        try:
            brut = f.read_text(encoding="utf-8")
            avant = json.loads(brut)
        except (OSError, ValueError):
            continue
        apres = _net(avant, slugs)
        if apres != avant:
            m = re.match(r"[{\[]\n( *)", brut)
            indent = len(m.group(1)) if m else None
            serre = indent is None and not re.search(r'": |", "', brut[:5000])
            f.write_text(json.dumps(apres, ensure_ascii="\\u00" in brut, indent=indent,
                                    separators=(",", ":") if serre else None)
                         + ("\n" if brut.endswith("\n") else ""), encoding="utf-8")


def purger(dossier):
    """Supprime d'un dossier de fiches les identifiants exclus (donnees, page,
    traces). Appele au debut de chaque generation."""
    retires = []
    for p in sorted(Path(dossier).glob("*.json")) if EXCLUS else []:
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and est_exclu(d) and not d.get("mediacritic"):
            p.unlink()
            (ROOT / "fiches" / f"{p.stem}.html").unlink(missing_ok=True)
            retires.append(p.stem)
    effacer_traces(retires)
    if retires:
        print(f"  exclusions : {len(retires)} fiche(s) retiree(s)")
    return retires
