#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Catalogue international (decision de l'utilisateur, 23/11/2026) : podcasts
en anglais, espagnol, allemand, italien et portugais. Sans plafond depuis le
02/12/2026 (decision de l'utilisateur ; 10 000 avant).

ISOLE du catalogue francophone : donnees dans data/content_intl/ (jamais
data/content/), catalogue data/catalog-intl.json (generate_fiches_intl.py).
Purge linguistique, classements, categories, podcast du jour, Mystere et
compteurs continuent de ne lire QUE le catalogue francais.

Source : classements Apple par pays et par genre (RSS public, sans quota),
lus en rotation. Un contenu n'entre que si :
  - la langue DECLAREE dans son flux RSS fait partie des langues retenues
    (preuve positive : flux illisible = rejete, jamais accepte par defaut ;
    lecon du 16/11/2026, ou un filtre muet avait tout laisse passer) ;
  - il n'est pas deja au catalogue francais (meme trackId Apple).
Les rejets sont memorises (data/_intl_state.json) 90 jours.

Rafraichissement (02/12/2026) : apres l'import, les fiches les plus anciennement
relues sont mises a jour (note Apple, nombre d'episodes, pochette, derniers
episodes). Une source muette N'EFFACE RIEN. Date dans `rafraichiLe` :
`updatedAt` ne bouge pas (le tri « Date » lit `addedAt`).

Apple bride les appels rapproches (lookup, search) : ils sont espaces de
ESPACE secondes. Un classement illisible est saute, jamais redemande en boucle
(24/12/2026 : la rotation est restee figee au n° 136 pendant des semaines, le
quota etant epuise par « --desirs », lance avant et fiche par fiche). Trois
refus de suite = arret. Ordre voulu : top 50, genres, relecture, puis --desirs
EN DERNIER. Bilan des 14 dernieres nuits : cle « journal » de l'etat.

Reseau : urllib, puis curl en secours (le Python de la machine locale echoue
sur les certificats HTTPS).

Top 50 (21/12/2026) : chaque passage commence par le classement general
d'Apple de chaque pays de PAYS, pour que ses 50 premieres emissions aient
toujours leur fiche. `--top` : cette etape seule.

Usage : python scripts/import_international.py [--top] [--max N] [--combinaisons N] [--dry-run]
"""
import argparse
import glob
import html
import json
import re
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"
INTL = DATA / "content_intl"
ETAT = DATA / "_intl_state.json"
TOPS = DATA / "_tops_intl.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

LANGUES = ("en", "es", "de", "it", "pt")
# Etape GitHub limitee a 15 min, tout compris : on s'arrete avant, etat ecrit.
DUREE_IMPORT, DUREE_RAFRAICHIR, DUREE_DESIRS = 4 * 60, 3 * 60, 60
# Pays dont on lit les classements, par langue visee.
PAYS = {"en": ["us", "gb", "ca", "au", "ie"], "es": ["es", "mx", "ar", "co", "cl"],
        "de": ["de", "at", "ch"], "it": ["it"], "pt": ["br", "pt"]}
# Genres Apple -> categories du site (memes slugs que le catalogue francais).
GENRES = [
    (1311, ["actualite", "news"]), (1318, ["tech", "numerique"]),
    (1314, ["sciences", "vulgarisation"]), (1324, ["societe", "culture"]),
    (1316, ["sport"]), (1512, ["sante", "bien-etre"]), (1488, ["true crime", "societe"]),
    (1303, ["humour", "comedie"]), (1304, ["education"]), (1305, ["enfants", "famille"]),
    (1309, ["cinema", "series"]), (1310, ["musique", "culture"]), (1301, ["arts", "culture"]),
    (1321, ["business", "entrepreneuriat"]), (1487, ["histoire"]), (1502, ["loisirs"]),
]
RETENTER_APRES = 90
# Repli par identifiant de genre Apple (parents), si la fiche n'existe pas en
# France : les categories viennent TOUJOURS des genres du podcast, jamais du
# classement lu (le flux « par genre » d'Apple renvoie en partie le top general).
PARENTS = {gid: cats for gid, cats in GENRES}
PARENTS.update({1489: ["actualite", "news"], 1533: ["sciences", "vulgarisation"],
                1545: ["sport"], 1483: ["fiction", "culture"], 1314: ["spiritualite"],
                1511: ["societe", "politique"]})
sys.path.insert(0, str(Path(__file__).parent))
from apple_genre_map import categories_from_apple  # noqa: E402  libelles francais
import exclusions  # noqa: E402  fiches a haut risque : jamais importees
import droits  # noqa: E402  textes de tiers
import desirs_intl  # noqa: E402  « Desire & intimacy » par langue (23/11/2026)


def lire(url, binaire=False, ko=None, timeout=20):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            b = r.read(ko * 1024) if ko else r.read()
    except Exception:
        try:
            cmd = ["curl", "-s", "-L", "--compressed", "--max-time", str(timeout), "-A", UA["User-Agent"]]
            if ko:
                cmd += ["-r", f"0-{ko * 1024}"]
            b = subprocess.run(cmd + [url], capture_output=True, timeout=timeout + 10).stdout
        except Exception:
            return b"" if binaire else ""
    return b if binaire else b.decode("utf-8", "replace")


ESPACE = 3.0          # secondes entre deux appels lookup/search (~20 par minute)
_verrou, _dernier = threading.Lock(), [0.0]


def lire_json(url):
    if "itunes.apple.com/lookup" in url or "itunes.apple.com/search" in url:
        with _verrou:
            time.sleep(max(0.0, _dernier[0] + ESPACE - time.time()))
            _dernier[0] = time.time()
    t = lire(url)
    try:
        return json.loads(t)
    except Exception:
        return {}


def lire_json_patient(url, pauses=(5, 15, 30)):
    """Comme lire_json, mais attend quand Apple bride. {} = toujours rien."""
    for p in pauses:
        r = lire_json(url)
        if r:
            return r
        time.sleep(p)
    return lire_json(url)


def slugify(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:80]


def texte(s):
    s = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", s or "", flags=re.S)
    s = re.sub(r"<[^>]+>", " ", html.unescape(s))
    return " ".join(html.unescape(s).split())


def flux(feed_url):
    """(langue, description) lues dans l'en-tete du flux, ou (None, '')."""
    if not (feed_url or "").startswith("http"):
        return None, ""
    x = lire(feed_url, ko=96)
    tete = x.split("<item", 1)[0]
    m = re.search(r"<language>\s*(?:<!\[CDATA\[\s*)?([A-Za-z]{2})\b", tete)
    d = (re.search(r"<itunes:summary>(.*?)</itunes:summary>", tete, re.S)
         or re.search(r"<description>(.*?)</description>", tete, re.S))
    code = m.group(1).lower() if m else None
    if code in LANGUES and exclusions.flux_risque(lire(feed_url, ko=512)):
        return "exclu", ""       # lien vers une plateforme adulte : pas d'import
    return code, (texte(d.group(1))[:1500] if d else "")


def note_apple(track_id, pays):
    t = lire(f"https://podcasts.apple.com/{pays}/podcast/id{track_id}", timeout=15)
    m = re.search(r'"ratingValue":([0-9.]+),"reviewCount":([0-9]+)', t)
    if not m:
        return None, None
    rv, rc = float(m.group(1)), int(m.group(2))
    return (rv if rv > 0 else None), (rc if rc > 0 else None)


def charger(dossier):
    out = {}
    for p in glob.glob(str(dossier / "*.json")):
        try:
            out[Path(p).stem] = json.load(open(p, encoding="utf-8-sig"))
        except Exception:
            pass
    return out


TOP = 50


def noter(etat, **infos):
    """Bilan du passage, garde 14 jours : les journaux GitHub exigent un compte."""
    j = etat.setdefault("journal", {})
    j.setdefault(date.today().isoformat(), {}).update(infos)
    for vieux in sorted(j)[:-14]:
        del j[vieux]


def classement_general(pays):
    """trackIds du top, dans l'ordre. Second flux officiel d'Apple en secours."""
    feed = lire_json_patient(f"https://itunes.apple.com/{pays}/rss/toppodcasts/limit={TOP}/json", (3,))
    tids = [((e.get("id") or {}).get("attributes") or {}).get("im:id") for e in (feed.get("feed") or {}).get("entry") or []]
    if not any(tids):
        feed = lire_json_patient(f"https://rss.marketingtools.apple.com/api/v2/{pays}/podcasts/top/{TOP}/podcasts.json", (3,))
        tids = [r.get("id") for r in (feed.get("feed") or {}).get("results") or []]
    return [str(t) for t in tids if t]


def importer_top(etat, fr, intl, ids_fr, ids_intl, dry_run, duree=8 * 60):
    """Les 50 premieres emissions du classement general de chaque pays. Memes
    regles que l'import par genre : langue DECLAREE dans le flux, jamais un
    trackId du catalogue francais. Les fiches entrent avec note et episodes."""
    from concurrent.futures import ThreadPoolExecutor
    auj, fin, ajoutes, ecartes, lus, refus = date.today().isoformat(), time.time() + duree, 0, [], 0, []
    # Trackids du top de chaque pays : filtre « Pays » de l'annuaire (generate_fiches_intl).
    tops = json.loads(TOPS.read_text(encoding="utf-8")) if TOPS.exists() else {}
    for pays in [p for lp in PAYS.values() for p in lp]:
        if time.time() > fin:
            print("  top : duree atteinte")
            break
        tids = classement_general(pays)
        if not tids:
            print(f"  ! top {pays} illisible")
            continue
        tops[pays.upper()] = tids
        lus += 1
        manque = [t for t in tids if t and t not in ids_fr and t not in ids_intl and t not in etat["vus"]]
        if not manque:
            continue
        lot = ",".join(manque)
        res = (lire_json_patient(f"https://itunes.apple.com/lookup?country={pays}&id=" + lot, (3, 10)).get("results") or [])
        if not res:
            refus.append(pays)       # fiches manquantes : redemandees la nuit suivante
            continue
        genres_fr = {str(x.get("collectionId")): x.get("genres") or []
                     for x in (lire_json_patient("https://itunes.apple.com/lookup?country=fr&id=" + lot, (3, 10)).get("results") or [])}

        def un(r):
            code, desc = flux(r.get("feedUrl"))
            if code not in LANGUES:
                return r, code, None
            tid, nom = str(r.get("collectionId")), (r.get("collectionName") or "").strip()
            cats = categories_from_apple(genres_fr.get(tid)) or next(
                (PARENTS[int(g)] for g in r.get("genreIds") or [] if int(g) in PARENTS), ["culture"])
            d = {"slug": slugify(nom), "title": nom, "author": (r.get("artistName") or "").strip(),
                 "type": "podcast", "categories": cats, "tags": cats, "description": desc,
                 "image": r.get("artworkUrl600") or r.get("artworkUrl100") or "",
                 "langue": code, "language": code, "pays": pays.upper(),
                 "platforms": {"apple": {"url": (r.get("collectionViewUrl") or "").split("?")[0],
                                         "trackId": int(tid), "rating": None, "ratingCount": None,
                                         "episodeCount": r.get("trackCount"), "feedUrl": r.get("feedUrl")}},
                 "mediacritic": None, "addedAt": auj, "updatedAt": auj}
            relire(d, {tid: r})
            d["rafraichiLe"] = auj
            return r, code, d

        with ThreadPoolExecutor(6) as ex:
            faits = list(ex.map(un, res))
        n = 0
        for r, code, d in faits:
            tid = str(r.get("collectionId"))
            if tid in ids_intl:
                continue
            if d is None:
                # Francais : c'est le catalogue francais qui decide, pas nous.
                ecartes.append(f"{pays} {code or 'langue illisible'} : {(r.get('collectionName') or '')[:60]}")
                if code:
                    etat["vus"][tid] = f"{auj}:langue {code}"
                continue
            base = d["slug"]
            for slug in (base, f"{base}-{code}", f"{base}-{code}-{pays}"):
                if base and slug not in fr and slug not in intl and not (ROOT / "fiches" / f"{slug}.html").exists():
                    break
            else:
                ecartes.append(f"{pays} adresse prise : {d['title'][:60]}")
                continue
            d["slug"] = slug
            intl[slug] = d
            ids_intl.add(tid)
            n += 1
            droits.normaliser(d)
            if not dry_run:
                (INTL / f"{slug}.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        ajoutes += n
        print(f"  top {pays} : {n} ajoutees ({len(tids) - len(manque)} deja la)")
    if not dry_run:
        TOPS.write_text(json.dumps(tops, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    for e in ecartes:
        print("    ecarte", e)
    noter(etat, tops_lus=lus, top_ajoutes=ajoutes, top_refus=refus)
    print(f"  top {TOP} : {lus} classements lus, {ajoutes} fiches ajoutees")


def importer_desirs(a, etat, fr, intl, ids_fr, ids_intl, compte, total):
    """Section sensuelle de chaque langue : classement Apple « Sexualite » de
    chaque pays + recherches dans la langue. Tri et exclusions : desirs_intl."""
    deja = {lg: 0 for lg in desirs_intl.QUOTAS}
    for d in intl.values():
        if d.get("desirs") and d.get("langue") in deja:
            deja[d["langue"]] += 1
    print(f"  desirs : {deja} (quotas {desirs_intl.QUOTAS})")
    ajoutes, fin, bride = 0, time.time() + DUREE_DESIRS, False
    for lg, recherches in desirs_intl.RECHERCHES.items():
        if bride or time.time() > fin:
            print("  desirs : arret (Apple bride ou duree atteinte)")
            break
        if deja[lg] >= desirs_intl.QUOTAS[lg]:
            continue
        candidats = []          # (trackId, pays)
        for pays in PAYS[lg]:
            feed = lire_json(f"https://itunes.apple.com/{pays}/rss/toppodcasts/limit=200/genre={desirs_intl.GENRE_SEXUALITE}/json")
            for e in (feed.get("feed") or {}).get("entry") or []:
                tid = ((e.get("id") or {}).get("attributes") or {}).get("im:id")
                if tid:
                    candidats.append((tid, pays))
        for pays, terme in recherches:
            res = lire_json("https://itunes.apple.com/search?media=podcast&limit=100&country="
                            f"{pays}&term=" + urllib.request.quote(terme))
            for r in res.get("results") or []:
                if r.get("collectionId"):
                    candidats.append((str(r["collectionId"]), pays))
        vus_ici, ici = set(), 0
        candidats = [c for c in dict.fromkeys(candidats)
                     if c[0] not in ids_fr and c[0] not in ids_intl and c[0] not in etat["vus"]]
        infos, demandes, bride = {}, set(), False
        for n, (tid, pays) in enumerate(candidats):
            if time.time() > fin:
                break
            if deja[lg] >= desirs_intl.QUOTAS[lg] or ici >= a.max:      # --max : par langue
                break
            if tid in vus_ici or tid in ids_fr or tid in ids_intl or tid in etat["vus"]:
                continue
            vus_ici.add(tid)
            if tid not in demandes:          # par lots de 100, jamais fiche par fiche
                lot = [t for t, p in candidats[n:] if p == pays and t not in demandes][:100]
                res = lire_json(f"https://itunes.apple.com/lookup?country={pays}&id=" + ",".join(lot))
                if not res:
                    bride = True
                    break
                demandes.update(lot)
                infos.update({str(x.get("collectionId")): x for x in res.get("results") or []})
            r = infos.get(tid) or {}
            if not r.get("collectionName"):
                continue
            code, desc = flux(r.get("feedUrl"))
            if code != lg:
                etat["vus"][tid] = f"{date.today().isoformat()}:desirs langue {code or 'illisible'}"
                continue
            sec = desirs_intl.section(r.get("collectionName"), desc, r.get("genreIds"))
            if not sec:
                etat["vus"][tid] = f"{date.today().isoformat()}:desirs ecarte"
                continue
            nom = r["collectionName"].strip()
            slug = slugify(nom)
            if not slug:
                continue
            if slug in fr or slug in intl or (ROOT / "fiches" / f"{slug}.html").exists():
                slug = f"{slug}-{lg}"
                if slug in fr or slug in intl or (ROOT / "fiches" / f"{slug}.html").exists():
                    continue
            note, avis = note_apple(tid, pays)
            cats = ["sexualite", "couple"] if sec != "fictions" else ["fiction", "sexualite"]
            d = {
                "slug": slug, "title": nom, "author": (r.get("artistName") or "").strip(),
                "type": "podcast", "categories": cats, "tags": cats, "description": desc,
                "image": r.get("artworkUrl600") or r.get("artworkUrl100") or "", "langue": lg,
                "language": lg, "pays": pays.upper(), "desirs": sec,
                "platforms": {"apple": {
                    "url": (r.get("collectionViewUrl") or "").split("?")[0], "trackId": int(tid),
                    "rating": note, "ratingCount": avis, "episodeCount": r.get("trackCount"),
                    "feedUrl": r.get("feedUrl")}},
                "mediacritic": None, "addedAt": date.today().isoformat(), "updatedAt": date.today().isoformat(),
            }
            droits.normaliser(d)
            if not a.dry_run:
                (INTL / f"{slug}.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
            intl[slug] = d
            ids_intl.add(tid)
            deja[lg] += 1
            compte[lg] += 1
            ajoutes += 1
            ici += 1
            print(f"    + [{lg}/{sec}] {nom[:60]} ({pays})")
            time.sleep(0.1)
    noter(etat, desirs_ajoutes=ajoutes)
    print(f"  desirs : +{ajoutes}, maintenant {deja}")


def relire(d, infos):
    """Met a jour une fiche ; renvoie la liste des champs changes."""
    from enrich_episodes import VIDEOS, episodes_podcast, episodes_youtube
    faits = []

    def poser(cible, champ, v):
        if v not in (None, "", []) and cible.get(champ) != v:
            cible[champ] = v
            faits.append(champ)

    yt = d["platforms"].get("youtube") or {}
    if yt.get("channelId"):              # chaine (21/12/2026) : abonnes et videos du jour
        from rafraichir_fiche import stats_youtube
        for champ, v in stats_youtube(yt["channelId"]).items():
            poser(yt, champ, v)
        try:
            eps, derniere, freq = episodes_youtube(yt["channelId"])
        except Exception:
            eps, derniere, freq = [], None, None
        for e in eps:
            e.pop("noms", None)
        if eps and (derniere or "") >= (d.get("derniere_activite") or ""):
            poser(d, "episodes_recents", eps)
            poser(d, "videos", VIDEOS.get(yt["channelId"]))
            poser(d, "derniere_activite", derniere)
            poser(d, "frequence_jours", freq)
        return faits

    ap = d["platforms"]["apple"]
    note, avis = note_apple(ap["trackId"], (d.get("pays") or "us").lower())
    poser(ap, "rating", note)
    poser(ap, "ratingCount", avis)
    r = infos.get(str(ap["trackId"])) or {}
    poser(ap, "episodeCount", r.get("trackCount"))
    poser(ap, "feedUrl", r.get("feedUrl"))
    poser(d, "image", r.get("artworkUrl600"))
    if (ap.get("feedUrl") or "").startswith("http"):
        try:
            eps, derniere, freq = episodes_podcast(ap["feedUrl"])
        except Exception:
            eps, derniere, freq = [], None, None
        for e in eps:
            e.pop("noms", None)          # « Aussi chez » : catalogue francais seulement
        # Flux lu en partie ou redate : ne jamais reculer.
        if eps and (derniere or "") >= (d.get("derniere_activite") or ""):
            poser(d, "episodes_recents", eps)
            poser(d, "derniere_activite", derniere)
            poser(d, "frequence_jours", freq)
    return faits


def rafraichir(intl, nombre, dry_run):
    """Relit les fiches les plus anciennement relues (au moins 1/10 du catalogue)."""
    from concurrent.futures import ThreadPoolExecutor
    auj = date.today().isoformat()
    dues = [d for d in intl.values() if (((d.get("platforms") or {}).get("apple") or {}).get("trackId")
                                         or ((d.get("platforms") or {}).get("youtube") or {}).get("channelId"))
            and (d.get("rafraichiLe") or d.get("addedAt") or "") < auj]
    dues.sort(key=lambda d: (d.get("rafraichiLe") or d.get("addedAt") or "", d["slug"]))
    dues = dues[:max(nombre, len(intl) // 10)]
    fin, infos, par_pays = time.time() + DUREE_RAFRAICHIR, {}, {}
    for d in dues:
        if not (d["platforms"].get("apple") or {}).get("trackId"):
            continue
        par_pays.setdefault((d.get("pays") or "us").lower(), []).append(str(d["platforms"]["apple"]["trackId"]))
    for pays, ids in par_pays.items():
        for i in range(0, len(ids), 100):
            if time.time() > fin:
                break
            res = lire_json_patient(f"https://itunes.apple.com/lookup?country={pays}&id=" + ",".join(ids[i:i + 100]), (5, 15))
            for r in res.get("results") or []:
                infos[str(r.get("collectionId"))] = r

    def un(d):
        if time.time() > fin:
            return None
        faits = relire(d, infos)
        d["rafraichiLe"] = auj
        if not dry_run:
            (INTL / f"{d['slug']}.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        return faits

    with ThreadPoolExecutor(4) as ex:
        res = [x for x in ex.map(un, dues) if x is not None]
    champs = {}
    for f in res:
        for c in f:
            champs[c] = champs.get(c, 0) + 1
    print(f"  international : {len(res)}/{len(dues)} fiches relues, {sum(1 for f in res if f)} changees {champs}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=400, help="nouveaux contenus par passage")
    ap.add_argument("--combinaisons", type=int, default=60, help="classements (pays x genre) lus par passage")
    ap.add_argument("--par-classement", type=int, default=25, help="nouveaux contenus au plus par classement")
    ap.add_argument("--rafraichir", type=int, default=200, help="fiches existantes relues par passage (0 = aucune)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--top", action="store_true", help="top 50 general de chaque pays seulement")
    ap.add_argument("--desirs", action="store_true", help="section sensuelle de chaque langue seulement")
    a = ap.parse_args()

    INTL.mkdir(parents=True, exist_ok=True)
    try:
        etat = json.loads(ETAT.read_text(encoding="utf-8"))
    except Exception:
        etat = {"idx": 0, "vus": {}}
    seuil = (date.today() - timedelta(days=RETENTER_APRES)).isoformat()
    etat["vus"] = {k: v for k, v in etat.get("vus", {}).items() if v[:10] >= seuil}

    fr = charger(DATA / "content")
    intl = charger(INTL)
    ids_fr = {str(((d.get("platforms") or {}).get("apple") or {}).get("trackId")) for d in fr.values()} | exclusions.EXCLUS
    ids_intl = {str(((d.get("platforms") or {}).get("apple") or {}).get("trackId")) for d in intl.values()}
    compte = {k: 0 for k in LANGUES}
    for d in intl.values():
        if d.get("langue") in compte:
            compte[d["langue"]] += 1
    total = sum(compte.values())
    print(f"  international : {total} contenus ({compte})")

    if a.desirs:
        importer_desirs(a, etat, fr, intl, ids_fr, ids_intl, compte, total)
        if not a.dry_run:
            ETAT.write_text(json.dumps(etat, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
        return

    importer_top(etat, fr, intl, ids_fr, ids_intl, a.dry_run, 8 * 60 if a.top else 5 * 60)
    if not a.dry_run:
        ETAT.write_text(json.dumps(etat, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    if a.top:
        return

    # Genre par genre, tous les pays : chaque passage nourrit toutes les langues.
    combos = [(lg, pays, gid) for gid, _ in GENRES for lg, lp in PAYS.items() for pays in lp]
    ajoutes, lus, fin, refus = 0, 0, time.time() + DUREE_IMPORT, 0
    for k in range(min(a.combinaisons, len(combos))):
        if time.time() > fin:
            print("  duree d'import atteinte")
            break
        lg_vise, pays, gid = combos[(etat["idx"] + k) % len(combos)]
        feed = lire_json_patient(f"https://itunes.apple.com/{pays}/rss/toppodcasts/limit=200/genre={gid}/json", (3, 10))
        if not feed:
            print(f"  ! classement illisible ({pays}/{gid}) : saute")
            lus, refus = lus + 1, refus + 1
            if refus >= 3:
                break
            continue
        entrees = (feed.get("feed") or {}).get("entry") or []
        ids, pris, bride = [], 0, False
        for e in entrees:
            tid = ((e.get("id") or {}).get("attributes") or {}).get("im:id")
            if tid and tid not in ids_fr and tid not in ids_intl and tid not in etat["vus"]:
                ids.append(tid)
        for i in range(0, len(ids), 100):
            lot = ",".join(ids[i:i + 100])
            res = lire_json_patient(f"https://itunes.apple.com/lookup?country={pays}&id=" + lot, (5, 15))
            if not res:
                bride = True
                break
            genres_fr = {str(x.get("collectionId")): x.get("genres") or []
                         for x in (lire_json_patient("https://itunes.apple.com/lookup?country=fr&id=" + lot, (5,)).get("results") or [])}
            for r in res.get("results") or []:
                tid = str(r.get("collectionId") or r.get("trackId") or "")
                if not tid or tid in ids_intl:
                    continue
                code, desc = flux(r.get("feedUrl"))
                if code not in LANGUES:
                    etat["vus"][tid] = f"{date.today().isoformat()}:langue {code or 'illisible'}"
                    continue
                nom = (r.get("collectionName") or "").strip()
                slug = slugify(nom)
                if not slug:
                    continue
                if slug in fr or slug in intl or (ROOT / "fiches" / f"{slug}.html").exists():
                    slug = f"{slug}-{code}"
                    if slug in fr or slug in intl or (ROOT / "fiches" / f"{slug}.html").exists():
                        etat["vus"][tid] = f"{date.today().isoformat()}:slug pris"
                        continue
                cats = categories_from_apple(genres_fr.get(tid))
                if not cats:
                    for g in r.get("genreIds") or []:
                        if int(g) in PARENTS:
                            cats = PARENTS[int(g)]
                            break
                cats = cats or ["culture"]
                note, avis = note_apple(tid, pays)
                img = r.get("artworkUrl600") or r.get("artworkUrl100") or ""
                d = {
                    "slug": slug, "title": nom, "author": (r.get("artistName") or "").strip(),
                    "type": "podcast", "categories": cats, "tags": cats,
                    "description": desc, "image": img, "langue": code, "language": code,
                    "pays": pays.upper(),
                    "platforms": {"apple": {
                        "url": (r.get("collectionViewUrl") or "").split("?")[0],
                        "trackId": int(tid), "rating": note, "ratingCount": avis,
                        "episodeCount": r.get("trackCount"), "feedUrl": r.get("feedUrl")}},
                    "mediacritic": None, "addedAt": date.today().isoformat(),
                    "updatedAt": date.today().isoformat(),
                }
                droits.normaliser(d)
                if not a.dry_run:
                    (INTL / f"{slug}.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
                intl[slug] = d
                ids_intl.add(tid)
                compte[code] += 1
                total += 1
                ajoutes += 1
                pris += 1
                print(f"    + [{code}] {nom[:60]} ({pays})")
                if ajoutes >= a.max or pris >= a.par_classement or time.time() > fin:
                    break
                time.sleep(0.1)
            if ajoutes >= a.max or pris >= a.par_classement or time.time() > fin:
                break
        if bride:
            print(f"  ! fiches illisibles ({pays}/{gid}) : saute")
            lus, refus = lus + 1, refus + 1
            if refus >= 3:
                break
            continue
        lus, refus = lus + 1, 0
        if ajoutes >= a.max:
            break
    etat["idx"] = (etat["idx"] + lus) % len(combos)
    noter(etat, genres_lus=lus, genres_ajoutes=ajoutes, genres_refus_fin=refus)
    if not a.dry_run:
        ETAT.write_text(json.dumps(etat, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"  international : +{ajoutes} ({lus} classement(s) lu(s)), total {total} : {compte}")
    if a.rafraichir:
        rafraichir(intl, a.rafraichir, a.dry_run)


if __name__ == "__main__":
    main()
