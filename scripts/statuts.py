"""Statut d'une emission : terminee, inactive, en cours (21/12/2026).

SOURCE UNIQUE, lue par generate_fiches.py (fiche + catalogue).
  fini     : fin ANNONCEE par le createur (dernier episode, description ou flux
             declare complet). Liste relue a la main : manifests/statuts-termines.json.
             Un episode plus recent que la fin annoncee annule le statut.
  inactif  : aucun episode depuis plus de SEUIL_INACTIF jours. On ne dit jamais
             « arrete » : un silence n'est pas une preuve d'arret.
  cours    : un episode dans les SEUIL_COURS derniers jours.
  (rien)   : entre les deux, ou date inconnue.

La date retenue est la plus recente entre notre lecture du flux et la date
donnee par Apple (data/_dates_apple.json) : des emissions ont change de flux et
paraissaient muettes a tort.

  python scripts/statuts.py --candidats   fins probables a relire a la main
  python scripts/statuts.py --apple       relit toutes les dates chez Apple
"""
import html as _html
import json
import re
import sys
import time
import zlib
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent.parent
FINS_F = ROOT / "manifests" / "statuts-termines.json"
APPLE_F = ROOT / "data" / "_dates_apple.json"
SEUIL_INACTIF = 365
SEUIL_COURS = 90


def _json(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


FINS = _json(FINS_F)
APPLE = _json(APPLE_F)


def _jour(v):
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def dernier(d, auj=None):
    """Date du dernier episode connu, jamais dans le futur."""
    auj = auj or date.today()
    js = [_jour(d.get("derniere_activite")), _jour(APPLE.get(d.get("slug")))]
    js = [j for j in js if j and j <= auj + timedelta(days=1)]
    return max(js) if js else None


def statut(d, auj=None):
    """(code, date du dernier episode) ; code None = rien a afficher."""
    auj = auj or date.today()
    if d.get("retiree") or (d.get("langue") or "fr") != "fr":
        return None, None
    j = dernier(d, auj)
    fin = FINS.get(d.get("slug"))
    if fin and (j is None or j <= _jour(fin["date"])):
        return "fini", _jour(fin["date"])
    if j is None:
        return None, None
    age = (auj - j).days
    if age > SEUIL_INACTIF:
        return "inactif", j
    if age <= SEUIL_COURS:
        return "cours", j
    return None, j


def ruban(code, j):
    if code == "fini":
        return '<span class="mc-ruban mc-ruban-fini"><b>Terminé</b></span>'
    if code == "inactif":
        return f'<span class="mc-ruban mc-ruban-inactif"><b>Inactif</b><i>depuis {j.year}</i></span>'
    return ""


def pastille(code, j, slug, youtube=False):
    quoi = "Dernière vidéo" if youtube else "Dernier épisode"
    le = j.strftime("%d/%m/%Y") if j else ""
    if code == "fini":
        # La preuve est affichee, pas seulement au survol (illisible sur mobile).
        preuve = _html.escape(re.sub(r"^Derni(?:er épisode|ère vidéo) : ", "", FINS[slug]["preuve"]), quote=False)
        return ('<span class="mc-statut mc-statut-fini" title="Fin annoncée par le créateur">Terminé</span>'
                f'<span class="mc-statut-date">{quoi} le {le} · {preuve}</span>')
    if code == "inactif":
        return (f'<span class="mc-statut mc-statut-inactif" title="Aucun épisode depuis plus de 12 mois">Inactif depuis {j.year}</span>'
                f'<span class="mc-statut-date">{quoi} le {le}</span>')
    if code == "cours":
        return '<span class="mc-statut mc-statut-cours" title="Un épisode publié dans les 90 derniers jours">En cours</span>'
    return ""


_RUBAN = re.compile(r'(<div class="fiche-cover">)(?:<!--ruban-->.*?<!--/ruban-->)?')
_BADGES = re.compile(r'(<div class="badges">)(?:<!--statut-->.*?<!--/statut--> ?)?')
_RYTHME = re.compile(r'(Derniers contenus publiés</h2><p>)Publi(?:e|ait) ')


def poser(html, d):
    """Pose, met a jour ou retire le statut dans le HTML d'une fiche. Sert au
    gabarit ET aux fiches deja ecrites : le statut change avec le temps, sans
    que la fiche elle-meme change. Meme sortie dans les deux cas."""
    code, j = statut(d)
    r = ruban(code, j)
    p = pastille(code, j, d.get("slug"), d.get("type") == "youtube")
    html = _RUBAN.sub(lambda m: m.group(1) + (f"<!--ruban-->{r}<!--/ruban-->" if r else ""), html, count=1)
    html = _BADGES.sub(lambda m: m.group(1) + (f"<!--statut-->{p}<!--/statut--> " if p else ""), html, count=1)
    verbe = "Publiait " if code in ("fini", "inactif") else "Publie "
    return _RYTHME.sub(lambda m: m.group(1) + verbe, html, count=1)


def poser_partout(contenus, dossier):
    """Fiches deja ecrites dont le statut a change. Ne date pas le sitemap."""
    n = 0
    for d in contenus:
        f = dossier / f"{d['slug']}.html"
        if not f.exists():
            continue
        avant = f.read_bytes().decode("utf-8")
        apres = poser(avant, d)
        if apres != avant:
            f.write_bytes(apres.encode("utf-8"))
            n += 1
    print(f"  statuts : {n} fiche(s) mise(s) à jour")
    return n


def _contenus():
    for f in sorted((ROOT / "data" / "content").glob("*.json")):
        d = _json(f)
        if d.get("slug") and not d.get("retiree"):
            yield d


def relire_apple(tout=False):
    """Date du dernier episode chez Apple, pour les podcasts silencieux depuis
    plus de 90 jours. Un septieme par nuit (environ 5 appels), ou tout."""
    import subprocess
    auj = date.today()
    ids = {}
    for d in _contenus():
        t = ((d.get("platforms") or {}).get("apple") or {}).get("trackId")
        j = _jour(d.get("derniere_activite"))
        if d.get("type") == "youtube" or not t or (j and (auj - j).days <= SEUIL_COURS):
            continue
        if tout or zlib.crc32(d["slug"].encode()) % 7 == auj.toordinal() % 7:
            ids[str(t)] = d["slug"]
    cles, lus = list(ids), 0
    for i in range(0, len(cles), 150):
        if i:
            time.sleep(1.5)
        r = subprocess.run(["curl", "-s", "-m", "30", "https://itunes.apple.com/lookup?country=fr&id="
                            + ",".join(cles[i:i + 150])], capture_output=True)
        try:
            res = json.loads(r.stdout.decode("utf-8"))["results"]
        except (ValueError, KeyError):
            continue          # panne ou quota : on garde ce qu'on savait
        for x in res:
            slug, j = ids.get(str(x.get("trackId"))), _jour(x.get("releaseDate"))
            if slug and j and j <= auj + timedelta(days=1):
                APPLE[slug] = j.isoformat()
                lus += 1
    APPLE_F.write_text(json.dumps(dict(sorted(APPLE.items())), ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"  statuts : {lus} date(s) relue(s) chez Apple sur {len(cles)}")


_FIN_RE = re.compile(
    r"(voil[àa], c['’]est fini|: c['’]est fini|^c['’]est (?:fini|la fin)|la fin d[ue] (?:podcast|la cha[iî]ne|l['’][ée]mission)|"
    r"(?:ultime|dernier) [ée]pisode|dernière (?:[ée]mission|vid[ée]o)|[ée]pisode final|clap de fin|au revoir|"
    r"j['’]arr[êe]te|fin du podcast|podcast est (?:arr[êe]t[ée]|termin[ée])|s['’]est arr[êe]t[ée]e? en)", re.I)


def candidats():
    """Fins probables, a RELIRE : un titre peut tromper (« Bitcoin, c'est fini ! »)."""
    for d in _contenus():
        j = dernier(d)
        if d["slug"] in FINS or not j or (date.today() - j).days < 30:
            continue
        t = ((d.get("episodes_recents") or [{}])[0].get("titre") or "")
        m = _FIN_RE.search(t) or _FIN_RE.search(d.get("description") or "")
        if m:
            print(f"{d['slug']} | {j} | {t[:90]} | « {m.group(0)} »")


if __name__ == "__main__":
    if "--apple" in sys.argv:
        relire_apple(tout=True)
    elif "--candidats" in sys.argv:
        candidats()
    else:
        print(__doc__)
