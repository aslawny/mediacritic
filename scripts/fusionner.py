#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fusion fiche + critique : bascule des critiques listees dans data/fusion.json.

Pour chaque slug pas encore bascule :
 1. extrait le contenu de episodes/<slug>.html -> data/critiques/<slug>.json
    (numero, saison, animateurs, bouton du lecteur du site, liens d'ecoute,
    cartes « A propos » et « Ce que MediaCritic en a pense ») ;
 2. copie la traduction anglaise de la page vers celle de la fiche ;
 3. remplace episodes/<slug>.html par un renvoi vers fiches/<slug>.html#critique ;
 4. retire l'URL de la critique du sitemap (la fiche y reste).
Idempotent : une critique deja extraite n'est jamais re-extraite (l'ancienne
page n'existe plus). Ensuite : generate_fiches.py (MC_FORCE_REGEN inutile :
la fiche change de contenu) et les generateurs qui font des liens.

Usage : python scripts/fusionner.py [--essai]
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fusion import FUSION, est_renvoi, page_renvoi, page_de  # noqa: E402
from charte import CSP_META  # noqa: E402

ROOT = Path(__file__).parent.parent
ESSAI = "--essai" in sys.argv


def bloc_equilibre(t, debut):
    """Renvoie le <div ...>...</div> qui commence a `debut` (divs imbriques)."""
    n, i = 0, debut
    for m in re.finditer(r"<div\b|</div>", t[debut:]):
        n += 1 if m.group(0) == "<div" else -1
        if n == 0:
            return t[debut:debut + m.end()]
    return None


def extraire(slug, t, page=None):
    page = page or slug
    corps = t.split("<!-- /mc-header -->", 1)[-1].split("<!-- mc-footer -->", 1)[0]
    m = re.search(r'class="ep-num-badge">\s*Épisode\s+(\d+)\s*—\s*Saison\s+(\d+)', corps)
    if not m:
        raise SystemExit(f"{slug} : numero / saison introuvables")
    ep, saison = int(m.group(1)), int(m.group(2))
    titre = re.search(r"<h1>(.*?)</h1>", corps, re.S).group(1).strip()
    hotes = re.search(r'<div class="ep-hosts">(.*?)</div>', corps, re.S)
    ecoute = re.search(r"<!-- mc-ecoute -->.*?<!-- /mc-ecoute -->", corps, re.S)
    donnees = re.findall(r'<script type="application/json" class="mc-ecoute-data">.*?</script>', t, re.S)
    rangee = re.search(r'<div class="ep-actions-row">(.*?)\n\s*</div>', corps, re.S)
    liens = []
    if rangee:
        for a in re.findall(r"<a\b[^>]*>.*?</a>", rangee.group(1), re.S):
            if "ep-btn-podcast" in a:       # le lien vers l'emission est deja sur la fiche
                continue
            liens.append(a)
    cartes = []
    for mc in re.finditer(r'<div class="card(?:\s[^"]*)?"', corps):
        b = bloc_equilibre(corps, mc.start())
        if not b:
            continue
        h2 = re.search(r"<h2>(.*?)</h2>", b, re.S)
        h2t = __import__('html').unescape(h2.group(1)) if h2 else ""
        if re.search(r"La fiche de|MediaCritic, c'est quoi|Partager|pt-card", h2t + b[:60]):
            continue
        cartes.append(b)
    if len(cartes) < 2:
        raise SystemExit(f"{slug} : {len(cartes)} carte(s) de critique seulement, extraction suspecte")
    return {
        "slug": slug, "titre": titre, "ep": ep, "saison": saison,
        "hotes_html": hotes.group(1).strip() if hotes else "",
        "ecoute_html": ecoute.group(0) if ecoute else "",
        "ecoute_donnees": donnees,
        "liens_html": liens,
        "cartes_html": cartes,
        "source": f"episodes/{page}.html (extrait avant fusion)",
    }


def main():
    smap_p = ROOT / "sitemap.xml"
    smap = smap_p.read_text(encoding="utf-8")
    en_p = ROOT / "i18n" / "en.json"
    en_txt = en_p.read_text(encoding="utf-8")
    en = json.loads(en_txt)
    pages_en = en.get("pages", [])
    ajout_pages = []
    for slug in sorted(FUSION):
        page = page_de(slug)   # ancienne page (« coloscopie ») de la fiche (« laurent-baffie »)
        ep_p = ROOT / "episodes" / f"{page}.html"
        cr_p = ROOT / "data" / "critiques" / f"{slug}.json"
        t = ep_p.read_text(encoding="utf-8") if ep_p.exists() else ""
        if cr_p.exists() and est_renvoi(t):
            print(f"  {slug} : deja fusionne")
            continue
        if not t or est_renvoi(t):
            raise SystemExit(f"{slug} : page critique absente et aucune extraction : rien a fusionner")
        d = extraire(slug, t, page)
        print(f"  {slug} : ep {d['ep']} saison {d['saison']}, {len(d['cartes_html'])} cartes, "
              f"{len(d['liens_html'])} lien(s) d'ecoute, lecteur {'oui' if d['ecoute_html'] else 'non'}")
        if ESSAI:
            continue
        cr_p.parent.mkdir(parents=True, exist_ok=True)
        cr_p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        # Traduction anglaise : memes blocs de texte, desormais sur la fiche.
        tr_ep = ROOT / "i18n" / "en" / "pages" / "episodes" / f"{page}.html.json"
        if tr_ep.exists():
            tr_f = ROOT / "i18n" / "en" / "pages" / "fiches" / f"{slug}.html.json"
            tr_f.parent.mkdir(parents=True, exist_ok=True)
            fus = json.loads(tr_f.read_text(encoding="utf-8")) if tr_f.exists() else {}
            for k, v in json.loads(tr_ep.read_text(encoding="utf-8")).items():
                fus.setdefault(k, v)
            tr_f.write_text(json.dumps(fus, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
            if f"fiches/{slug}.html" not in pages_en:
                ajout_pages.append(f"fiches/{slug}.html")
        ep_p.write_text(page_renvoi(slug, re.sub(r"<[^>]+>", "", d["titre"]), CSP_META),
                        encoding="utf-8", newline="\n")
        # Sitemap : l'URL de la critique sort (bloc <url> complet).
        smap, n = re.subn(r"\s*<url>\s*<loc>https://www\.mediacritic\.fr/episodes/%s\.html</loc>.*?</url>"
                          % re.escape(page), "", smap, flags=re.S)
        print(f"    sitemap : {n} URL retiree")
    if ESSAI:
        print("Essai : rien ecrit.")
        return
    smap_p.write_text(smap, encoding="utf-8", newline="\n")
    if ajout_pages:
        # Ajout textuel dans la liste « pages » (le fichier est maintenu a la main).
        dernier = pages_en[-1] if pages_en else None
        if dernier and en_txt.count(json.dumps(dernier, ensure_ascii=False)) == 1:
            en_txt = en_txt.replace(json.dumps(dernier, ensure_ascii=False),
                                    json.dumps(dernier, ensure_ascii=False) + "".join(
                                        ", " + json.dumps(p, ensure_ascii=False) for p in ajout_pages), 1)
            json.loads(en_txt)
            en_p.write_text(en_txt, encoding="utf-8", newline="\n")
        else:
            raise SystemExit("i18n/en.json : liste « pages » introuvable, ajout a faire a la main")
    # Accueil : liste statique des episodes et donnees des cartes (MC_EP)
    # pointent vers la critique ; publish_episode.py ne touche qu'au nouvel
    # episode, ces liens ne seront donc pas reecrits.
    idx_p = ROOT / "index.html"
    idx = idx_p.read_bytes().decode("utf-8")
    n = 0
    for slug in sorted(FUSION):
        idx, k = re.subn(r'(["\'])episodes/%s\.html\1' % re.escape(page_de(slug)),
                         lambda m, s=slug: m.group(1) + f"fiches/{s}.html#critique" + m.group(1), idx)
        n += k
    if n:
        idx_p.write_bytes(idx.encode("utf-8"))
    print(f"  accueil : {n} lien(s) vers les critiques fusionnees mis a jour")


if __name__ == "__main__":
    main()
