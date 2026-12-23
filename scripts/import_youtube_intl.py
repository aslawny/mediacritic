#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Grandes chaines YouTube internationales (21/12/2026) -> data/content_intl/.

YouTube ne publie aucun classement de chaines par pays. Les CANDIDATES viennent
donc de Wikidata (chaines d'au moins 500 000 abonnes, par pays) ; tout ce qui
s'affiche vient de la page publique de la chaine : nom, abonnes du jour, pays
DECLARE par la chaine, videos. Classement = abonnes lus, jamais ceux de
Wikidata. C'est « 50 des plus grosses chaines connues », pas un top officiel.

Ecartees : page illisible, pays declare absent, chaine sans video depuis un an,
chaine reservee aux adultes, artistes de musique (Wikidata : chanteur, groupe...
sans etre videaste) et chaines « Topic »/VEVO : ce ne sont pas des emissions ;
chaine deja presente dans le catalogue francais ou international.
La langue est verifiee sur les titres et la description, pas deduite du pays.

A lancer a la main : python scripts/import_youtube_intl.py CANDIDATES.json [--dry-run]
CANDIDATES.json : {"US": [[channelId, "artiste" ou ""], ...], ...}
"""
import html
import json
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import enrich_episodes  # noqa: E402
import exclusions  # noqa: E402
from import_international import INTL, DATA, ROOT, charger, slugify  # noqa: E402

TOP = 50
PLANCHER = 100_000        # en dessous, ce n'est pas une chaine majeure
PAYS = {"US": ("United States", "en"), "CA": ("Canada", "en"), "GB": ("United Kingdom", "en"),
        "AU": ("Australia", "en"), "IE": ("Ireland", "en"), "ES": ("Spain", "es"), "MX": ("Mexico", "es"),
        "AR": ("Argentina", "es"), "CO": ("Colombia", "es"), "CL": ("Chile", "es"), "DE": ("Germany", "de"),
        "AT": ("Austria", "de"), "CH": ("Switzerland", "de"), "IT": ("Italy", "it"),
        "BR": ("Brazil", "pt"), "PT": ("Portugal", "pt")}
MAXI = 80                 # par pays : on continue jusqu'a TOP chaines DANS LA LANGUE du pays
# Relus a la main (21/12/2026) : pas des emissions (marques, administrations,
# armees, partis, elus), clips d'artistes, adultes, ou choix editorial de ne pas
# les faire entrer. Comparaison sur le nom normalise (slugify).
EXCLUS = set("""
youtube apple mercedes-benz bmw red-bull rolex nespresso iwc-watches scott-sports swiss-international-air-lines
farming-simulator proton lamborghini ferrari gucci swarovski wiener-linien continente entel naranja-x ford-argentina
hagalo-usted-mismo-con-sodimac levelup-com osterreichs-bundesheer ejercito-nacional-de-colombia-canal-oficial
sena ministerio-tic-colombia ministerio-de-educacion-nacional world-economic-forum un-watch storyful
fpo-tv auf1 gerald-grosz ignaz-bearth el-nacional-libertario kontrafunk-die-stimme-der-vernunft rebel-news avi-yemini
brasil-paralelo chega-tv andres-manuel-lopez-obrador cristina-fernandez-de-kirchner gustavo-petro urgente-milei
el-villegas ana-dias maria-becerra shirin-david me-contro-te-music serca-music-oficial andre-antunes lyrical-lemonade
fedezchannel fabio-rovazzi kenia-os prime-asia-tv adnan-ibrahim like-nastya-ae
anses gcba palacio-libertad bradesco porsche universidad-nacional-abierta-y-a-distancia-unad instituto-nacional-de-bellas-artes-y-literatura international-labour-organization international-committee-of-the-red-cross-icrc wwf-international charlie-puth dua-lipa michele-bravi worldstarhiphop defensamx
""".split())
MOTS_EXCLUS = re.compile(r"\b(ej[eé]rcito|bundesheer|bundeswehr|minist[eé]rio|ministry of|army|c[aá]mara de diputados|senado|"
                         r"presidencia|parlamento|partido|sexy?|playboy)\b", re.I)
NOMS = {v[0]: k for k, v in PAYS.items()}
# Rubrique que YouTube donne a la derniere video -> categories du site.
RUBRIQUES = {"Gaming": ["gaming"], "Comedy": ["humour"], "Entertainment": ["culture"], "Music": ["musique"],
             "Education": ["education"], "Science &amp; Technology": ["tech", "sciences"], "Science & Technology": ["tech", "sciences"],
             "Sports": ["sport"], "News & Politics": ["actualite"], "Film & Animation": ["cinema"],
             "Howto & Style": ["loisirs"], "People & Blogs": ["societe", "culture"], "Travel & Events": ["voyage"],
             "Pets & Animals": ["nature"], "Autos & Vehicles": ["loisirs"], "Nonprofits & Activism": ["societe"]}
MOTS = {"en": "the and you your with this that for how what why was are my we of to in is on".split(),
        "es": "el los las que con por para una del mi como más y esto está cuando muy es al se".split(),
        "de": "der die das und ich mit nicht ist ein eine wir auf für von im den dem wie so zu".split(),
        "it": "il che di per una con non sono della gli mi nel più come alla questo ho del ma è".split(),
        "pt": "o que não uma com para do da em os meu você mais como na no foi ele um eu".split(),
        "fr": "le les des une est dans pour avec sur pas je du et qui ce au nous mon plus".split()}


def lire(url):
    for _ in range(2):
        try:
            b = subprocess.run(["curl", "-s", "-L", "--compressed", "--max-time", "25", "-H", "Accept-Language: en-US",
                                "-H", "Cookie: SOCS=CAESEwgDEgk4NjM5OTEzODIaAmZyIAEaBgiA4P-oBg; CONSENT=YES+cb", url],
                               capture_output=True, timeout=40).stdout.decode("utf-8", "replace")
            if len(b) > 2000:
                return b
        except Exception:
            pass
    return ""


def nombre(t):
    m = re.match(r"([\d.,]+)\s*([KMB]?)", t or "")
    return int(float(m.group(1).replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2)]) if m else None


def langue(texte):
    mots = re.findall(r"[a-zà-ÿß]+", texte.lower())
    # Un mot commun a deux langues (« que », « com ») compte pour les deux.
    pts = sorted(((sum(m in set(v) for m in mots), k) for k, v in MOTS.items()), reverse=True)
    return pts[0][1] if pts[0][0] >= 4 and pts[0][0] >= 1.25 * pts[1][0] else None


def autre_ecriture(t):
    """Titres surtout en cyrillique, arabe, chinois... : pas une langue du catalogue."""
    lettres = [c for c in t if c.isalpha()]
    return bool(lettres) and sum(ord(c) > 0x24F for c in lettres) > 0.3 * len(lettres)


def page(cid):
    x = lire(f"https://www.youtube.com/channel/{cid}/about")

    def un(motif):
        m = re.search(motif, x)
        return html.unescape(json.loads('"' + m.group(1) + '"') if "\\" in m.group(1) else m.group(1)) if m else None
    d = {"cid": cid, "titre": un(r'<meta property="og:title" content="([^"]+)"'),
         "image": un(r'<meta property="og:image" content="([^"]+)"'),
         "abonnes": nombre(un(r'"subscriberCountText":"([^"]+)"')), "pays": un(r'"country":"([^"]+)"'),
         "vues": nombre(un(r'"viewCountText":"([\d,]+)')), "videos": nombre(un(r'"videoCountText":"([\d,]+)')),
         "url": (un(r'"vanityChannelUrl":"([^"]+)"') or f"https://www.youtube.com/channel/{cid}").replace("http://", "https://"),
         "sur": '"isFamilySafe":true' in x}
    m = re.search(r'"aboutChannelViewModel":\{"description":"((?:[^"\\]|\\.)*)"', x)
    d["description"] = " ".join(json.loads('"' + m.group(1) + '"').split())[:1500] if m else ""
    return d


def main():
    sec = "--dry-run" in sys.argv
    cand = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    cache_p = Path(sys.argv[1]).with_suffix(".pages.json")      # hors depot : reprise sans tout relire
    cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
    fr, intl = charger(DATA / "content"), charger(INTL)

    def chaine(d):
        return ((d.get("platforms") or {}).get("youtube") or {}).get("channelId")
    pris_fr = {chaine(d) for d in fr.values()} - {None}
    pris = {chaine(d): d for d in intl.values() if chaine(d)}
    artistes = {c for l in cand.values() for c, a in l if a}
    tous = list(dict.fromkeys(c for l in cand.values() for c, a in l if not a))
    a_lire = [c for c in tous if not (cache.get(c) or {}).get("titre")]
    with ThreadPoolExecutor(6) as ex:
        for n, d in enumerate(ex.map(page, a_lire), 1):
            cache[d["cid"]] = d
            if n % 100 == 0:
                print(f"  {n}/{len(a_lire)} pages", flush=True)
                cache_p.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    cache_p.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print(f"  {len(tous)} chaines candidates, {len(artistes)} artistes ecartes, "
          f"{sum(1 for c in tous if cache[c].get('titre'))} pages lues")
    par_pays = {}
    for c in tous:
        d = cache[c]
        p = NOMS.get(d.get("pays"))
        if p and d.get("titre") and (d.get("abonnes") or 0) >= PLANCHER and d.get("sur") and not re.search(r"vevo$| - topic$", d["titre"], re.I) \
                and slugify(d["titre"]) not in EXCLUS and not MOTS_EXCLUS.search(d["titre"]):
            par_pays.setdefault(p, []).append(d)
    limite, auj, rejets = (date.today() - timedelta(days=365)).isoformat(), date.today().isoformat(), Counter()

    def completer(d):
        eps, derniere, freq = enrich_episodes.episodes_youtube(d["cid"])
        vids = enrich_episodes.VIDEOS.get(d["cid"]) or []
        rub = None
        if vids and (derniere or "") >= limite:
            m = re.search(r'"category":"([^"]+)"', lire("https://www.youtube.com/watch?v=" + vids[0]["video"]))
            rub = json.loads('"' + m.group(1) + '"') if m else None
        for e in eps:
            e.pop("noms", None)
        return d, eps, derniere, freq, vids, rub

    for p, (nom, lg_pays) in PAYS.items():
        l = sorted(par_pays.get(p, []), key=lambda d: -d["abonnes"])
        gardes, i = [], 0
        while sum(g[6] == lg_pays for g in gardes) < TOP and len(gardes) < MAXI and i < len(l):
            lot = l[i:i + 20]
            i += 20
            with ThreadPoolExecutor(6) as ex:
                for d, eps, derniere, freq, vids, rub in ex.map(completer, lot):
                    if sum(g[6] == lg_pays for g in gardes) >= TOP or len(gardes) >= MAXI:
                        break
                    if not vids or (derniere or "") < limite:
                        rejets["sans video depuis un an"] += 1
                        continue
                    if rub == "Music":
                        rejets["musique"] += 1
                        continue
                    titres = " ".join(v["titre"] for v in vids)
                    if autre_ecriture(titres):
                        rejets["autre ecriture"] += 1
                        continue
                    # Les titres d'abord : beaucoup de presentations sont en anglais.
                    lg = langue(titres) or langue(titres + " " + d["description"]) or lg_pays
                    if lg == "fr":
                        rejets["francaise"] += 1
                        continue
                    gardes.append((d, eps, derniere, freq, vids, rub, lg))
        neufs = 0
        for d, eps, derniere, freq, vids, rub, lg in gardes:
            if d["cid"] in pris_fr or d["cid"] in pris:
                continue
            if exclusions.haut_risque(d["description"]):
                rejets["plateforme adulte"] += 1
                continue
            base = slugify(d["titre"]) or slugify(d["url"].rsplit("@", 1)[-1])
            for slug in (base, f"{base}-youtube", f"{base}-{p.lower()}", f"{base}-youtube-{p.lower()}"):
                if slug not in fr and slug not in intl and not (ROOT / "fiches" / f"{slug}.html").exists():
                    break
            else:
                rejets["adresse prise"] += 1
                continue
            cats = RUBRIQUES.get(rub) or ["culture"]
            f = {"slug": slug, "title": d["titre"], "author": d["titre"], "type": "youtube", "categories": cats, "tags": cats,
                 "description": d["description"], "image": d["image"].replace("=s900-", "=s800-"), "langue": lg, "language": lg, "pays": p,
                 "platforms": {"youtube": {"url": d["url"], "channelId": d["cid"], "subscribers": d["abonnes"],
                                           "totalViews": d["vues"], "videoCount": d["videos"]}},
                 "mediacritic": None, "addedAt": auj, "updatedAt": auj, "rafraichiLe": auj,
                 "episodes_recents": eps, "videos": vids, "derniere_activite": derniere, "frequence_jours": freq}
            intl[slug] = pris[d["cid"]] = f
            neufs += 1
            if not sec:
                (INTL / f"{slug}.json").write_text(json.dumps(f, ensure_ascii=False, indent=2), encoding="utf-8")
        mini = min((g[0]["abonnes"] for g in gardes), default=0)
        print(f"  {p} : {len(gardes)} chaines, {sum(g[6] == lg_pays for g in gardes)}/{TOP} dans la langue (dont {neufs} nouvelles), de {gardes[0][0]['titre'] if gardes else '-'} a {mini:,} abonnes, "
              f"langues {dict(Counter(g[6] for g in gardes))}", flush=True)
    print("  ecartees :", dict(rejets))


if __name__ == "__main__":
    main()
