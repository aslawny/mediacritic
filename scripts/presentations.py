#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
« Presentation par l'emission » : court extrait du flux RSS OFFICIEL de chaque
podcast, francais et etranger (decision de l'utilisateur, 01/01/2027 : elle
remplace celle du 23/12/2026 qui retirait tout texte d'editeur).

Garde-fous :
  - lu dans le flux publie par l'emission, JAMAIS chez Apple ;
  - extrait de 300 caracteres au plus, sans lien, adresse ni telephone ;
  - affiche comme une citation, source nommee, retrait sur demande ;
  - fiche seulement : ni balises Google et reseaux, ni JSON-LD, ni catalogue,
    ni recherche (ces textes restent les notres, droits.py) ;
  - rien sur une fiche liee a la sexualite, signalee, retiree ou exclue ;
  - quand l'extrait existe, il est SEUL dans « A propos » (utilisateur,
    01/01/2027) ; sans extrait, nos phrases factuelles restent ;
  - flux qui refuse l'annuaire (itunes:block) ou qui porte un autre nom : rien.

Retrait demande par une emission : ajouter son identifiant Apple (sans nom ni
motif, le depot est public) a data/_sans_presentation.json. L'extrait disparait
a la generation suivante et n'est plus jamais relu.

Textes dans data/_presentations.json ({slug: [texte, date de lecture]}), fichier
non publie : les robots qui reecrivent les fiches ne le croisent pas.

Usage : python scripts/presentations.py [--max 350] [--dry-run]
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import droits  # noqa: E402
import exclusions  # noqa: E402

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"
FICHIER = DATA / "_presentations.json"
REFUS = DATA / "_sans_presentation.json"
MAXI, MINI, RELIRE = 300, 40, 30
MENTIONS = re.compile(
    r"\s*(?:---\s*)?(?:H[ée]berg[ée]e? par (?:Acast|Ausha|Audiomeans|Podcastics)|Hosted (?:on|by) |Visitez (?:acast\.com|ausha\.co|audiomeans\.fr)|"
    r"Visit (?:megaphone|podcastchoices|acast)|See (?:acast\.com|omnystudio\.com|Privacy Policy)|Learn more about your ad choices|"
    r"Vous aimez ce podcast \?\s*Pour écouter tous|Become a supporter of this podcast|Support this podcast|"
    r"(?:Alojado|Ospitato|Gehostet|Hospedado) (?:en|da|auf|por) Acast)", re.I)


def _json(p, defaut):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return defaut


TEXTES = _json(FICHIER, {})
REFUSES = {str(x) for x in _json(REFUS, [])}


def autorisee(d):
    """Cette fiche peut-elle porter un extrait ? (lecture ET affichage)"""
    return not (d.get("type") == "youtube" or d.get("retiree") or d.get("avertissement")
                or exclusions.est_exclu(d) or exclusions.id_apple(d) in REFUSES or droits.sexualite(d))


def extrait(d):
    t = TEXTES.get(d.get("slug"))
    return t[0] if t and t[0] and autorisee(d) else ""


def flux_de(d, flux):
    u = flux.get(d.get("slug")) or ((d.get("platforms") or {}).get("apple") or {}).get("feedUrl") or ""
    return u if isinstance(u, str) and u.startswith("http") else ""


def bloc(d):
    t = extrait(d)
    if not t:
        return ""
    return ('<figure class="mc-presentation" data-i18n-non><blockquote>%s</blockquote></figure>'
            '<p class="mc-presentation-source">Présentation par l\'émission, extraite de son flux RSS officiel. '
            '<a href="/mentions-legales.html#propriete-intellectuelle">Droits et retrait</a></p>' % html.escape(t))


def nettoyer(brut):
    t = re.sub(r"<!\[CDATA\[|\]\]>", "", brut)
    for _ in range(2):
        t = html.unescape(t)
    t = re.sub(r"<(?:br|/p|/li|/div)\b[^>]*>", " ", t, flags=re.I)
    t = re.sub(r"<[^>]*>", "", t)
    if re.search("Ã[\u0080-\u00bf\u00a0]|Ã |â€", t):      # accents deja casses dans le flux
        return ""
    t = re.sub(r"\*{2,}|[_=~-]{3,}", " ", t)
    t = MENTIONS.split(" ".join(t.split()))[0]
    # Phrases entieres seulement : celles qui portent un lien, une adresse, un
    # compte ou un telephone sont retirees en bloc.
    out = ""
    for ph in re.split(r"(?<=[.!?…])\s+", t):
        if re.search(r"https?:|www\.|\S@\S|(?<!\w)[@#]\w|\b[\w-]+\.(?:com|fr|net|org|co|io|fm|tv|be|ch|ca|es|de|it|br|pt)\b"
                     r"|(?:\+?\d[\s.-]?){9,}|�|patreon|tipeee|ko-fi|utip\b|©|copyright|droits (?:de reproductions? )?réservés|all rights reserved", ph, re.I):
            continue
        if len(out) + len(ph) + 1 > MAXI:
            if len(out) < MINI:
                out = (out + " " + ph).strip()[:MAXI - 1].rsplit(" ", 1)[0].rstrip(" ,;:—–-") + "…"
            break
        out = (out + " " + ph).strip()
    return out if len(out) >= MINI else ""


def _plat(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    return re.sub(r"[^\w]+", " ", "".join(c for c in s if not unicodedata.combining(c))).split()


def meme_emission(titre, flux_titre):
    a, b = _plat(titre), _plat(flux_titre)
    if not a or not b:
        return False
    utiles = {m for m in a if len(m) > 3 and m != "podcast"} or set(a)
    return len(utiles & set(b)) * 2 >= len(utiles) or "".join(b) in "".join(a)


def tete_du_flux(url, ko=64):
    """Debut du flux seulement : certains serveurs ignorent « Range », on coupe."""
    p = subprocess.Popen(["curl", "-sL", "--compressed", "-m", "12", "--proto-redir", "=http,https", "-r", f"0-{ko * 1024}",
                          "-A", "MediaCriticBot/1.0 (+https://www.mediacritic.fr)", "--", url],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        brut = p.stdout.read(ko * 1024)
    finally:
        p.kill()
        p.stdout.close()
        p.wait()
    m = re.search(rb'encoding=["\']([\w-]+)', brut[:200])
    try:
        return brut.decode(m.group(1).decode() if m else "utf-8", "replace")
    except LookupError:
        return brut.decode("utf-8", "replace")


def repete(t, titre):
    """L'extrait ne dit rien de plus que le nom de l'emission."""
    return set(_plat(t)) <= set(_plat(titre)) | {"podcast", "le", "the", "der", "il", "el", "o", "un", "a"}


def lire(url, titre):
    """Extrait ; "" = flux lu, rien a montrer ; None = flux injoignable."""
    x = re.split(r"<item[\s>]", tete_du_flux(url))[0]
    if "<channel" not in x:
        return None
    t = re.search(r"<title[^>]*>(.*?)</title>", x, re.S)
    if re.search(r"<itunes:block>\s*yes", x, re.I) or not t or not meme_emission(titre, html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", t.group(1)))):
        return ""
    for rx in (r"<description[^>]*>(.*?)</description>", r"<itunes:summary[^>]*>(.*?)</itunes:summary>"):
        for m in re.finditer(rx, x, re.S | re.I):
            s = nettoyer(m.group(1))
            if s and not droits.SEXE.search(s) and not exclusions.haut_risque(m.group(1)) and not repete(s, titre):
                return s
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=350)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    flux = _json(DATA / "_feed_urls.json", {})
    auj, limite = date.today().isoformat(), (date.today() - timedelta(days=RELIRE)).isoformat()
    vues, chemins, a_lire = set(), {}, []
    for dos in ("content", "content_intl"):
        for p in (DATA / dos).glob("*.json"):
            d = json.loads(p.read_text(encoding="utf-8-sig"))
            s = d["slug"]
            if not autorisee(d):
                continue
            vues.add(s)
            chemins[s] = p
            u = flux_de(d, flux)
            lu = (TEXTES.get(s) or ["", ""])[1]
            if u and lu < limite:
                a_lire.append((lu, s, u, d.get("title") or ""))
    partis = [s for s in TEXTES if s not in vues]
    a_lire.sort()
    a_lire = a_lire[:a.max]

    def un(x):
        try:
            return x[1], lire(x[2], x[3])
        except Exception:
            return x[1], None
    n, muets, change = 0, 0, []
    with ThreadPoolExecutor(16) as ex:
        for s, t in ex.map(un, a_lire):
            avant = (TEXTES.get(s) or ["", ""])[0]
            if t is None:                     # panne : rien d'efface, on repassera
                muets += 1
                TEXTES[s] = [avant, auj]
                continue
            n += bool(t)
            TEXTES[s] = [t, auj]
            if t != avant:
                change.append(s)
    for s in partis:
        del TEXTES[s]
    print(f"Presentations : {len(a_lire)} flux lus, {n} extraits, {muets} injoignables, {len(change)} changements, "
          f"{len(partis)} retires ; {sum(bool(t[0]) for t in TEXTES.values())} en tout sur {len(vues)} podcasts")
    if not a.dry_run:
        FICHIER.write_text("{\n" + ",\n".join(f"{json.dumps(s)}: {json.dumps(TEXTES[s], ensure_ascii=False)}"
                                                for s in sorted(TEXTES)) + "\n}\n", encoding="utf-8", newline="\n")
        for s in change + partis:             # la fiche sera regeneree (needs_update)
            p = chemins.get(s) or next((q for q in (DATA / "content" / f"{s}.json", DATA / "content_intl" / f"{s}.json") if q.exists()), None)
            if p:
                os.utime(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
