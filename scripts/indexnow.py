#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Signale a Bing (protocole IndexNow) les pages nouvelles, modifiees ou retirees.

Lance une fois par jour par indexnow.yml (branche main). La cle n'est pas un
secret : le protocole exige qu'elle soit lisible a la racine du site.

Pages envoyees = differences du sitemap entre le dernier envoi reussi et
maintenant. Un echec rend un code d'erreur : l'envoi suivant repart du dernier
succes, rien n'est perdu. Aucun fichier d'etat.

  python scripts/indexnow.py --depuis 2026-12-23T10:00:00Z [--essai]
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOTE = "www.mediacritic.fr"
BASE = f"https://{HOTE}"
CLE = "d03f8bf86a92d68c037f78f1a39fadd3"
SERVICE = "https://api.indexnow.org/indexnow"
LOT = 10000            # maximum du protocole par envoi
PREMIER = 7            # jours couverts par le tout premier envoi
_URL = re.compile(r"<loc>([^<]+)</loc>\s*(?:<lastmod>([^<]*)</lastmod>)?")


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")


def lire(url):
    r = subprocess.run(["curl", "-sS", "-L", "--compressed", "-m", "60", "-w", "\n%{http_code}", url], capture_output=True)
    corps, _, code = r.stdout.decode("utf-8", "replace").rpartition("\n")
    return code, corps


def plan(xml):
    return {u: d for u, d in _URL.findall(xml)}


def fichier(url):
    return url[len(BASE):].lstrip("/") or "index.html"


def a_envoyer(avant, apres, touches):
    """Nouvelles, redatees, retirees ; plus les pages modifiees deux fois le
    meme jour : leur date ne bouge pas, leur fichier si."""
    out = [u for u, d in apres.items() if u not in avant or avant[u] != d
           or (d == max(apres.values()) and fichier(u) in touches)]
    return out + [u for u in avant if u not in apres]


def en_ligne(attendu, essais=20):
    """Attend que GitHub serve la version du depot (10 min au plus)."""
    for i in range(essais):
        code, xml = lire(f"{BASE}/sitemap.xml?v={int(time.time())}")
        if code == "200" and plan(xml) == attendu:
            return True
        if i + 1 < essais:
            time.sleep(30)
    return False


def envoyer(urls):
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "envoi.json"
        p.write_text(json.dumps({"host": HOTE, "key": CLE, "keyLocation": f"{BASE}/{CLE}.txt", "urlList": urls}),
                     encoding="utf-8")
        r = subprocess.run(["curl", "-sS", "-m", "60", "-w", "\n%{http_code}", "-H",
                            "Content-Type: application/json; charset=utf-8", "--data-binary", f"@{p}", SERVICE],
                           capture_output=True)
    corps, _, code = r.stdout.decode("utf-8", "replace").rpartition("\n")
    return code, corps.strip()[:300]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--depuis", default="", help="date du dernier envoi reussi ; vide = premier envoi")
    ap.add_argument("--essai", action="store_true", help="affiche sans envoyer")
    o = ap.parse_args()
    depuis = o.depuis or (datetime.now(timezone.utc) - timedelta(days=PREMIER)).isoformat()
    ancien = git("rev-list", "-1", f"--before={depuis}", "HEAD").strip()
    if not ancien:
        sys.exit(f"Aucune version du site avant {depuis} : historique incomplet.")
    apres = plan(git("show", "HEAD:sitemap.xml"))
    urls = a_envoyer(plan(git("show", f"{ancien}:sitemap.xml")), apres,
                     set(git("diff", "--name-only", ancien, "HEAD").split("\n")))
    urls = [u for u in urls if u.startswith(BASE + "/")]
    retirees = sum(u not in apres for u in urls)
    print(f"Depuis {depuis} ({ancien[:9]}) : {len(urls)} page(s), dont {retirees} retiree(s).")
    if not urls:
        return
    if o.essai:
        print("\n".join(urls[:10]))
        return
    code, cle = lire(f"{BASE}/{CLE}.txt")
    if code != "200" or cle.strip() != CLE:
        sys.exit(f"Cle illisible en ligne (HTTP {code}) : rien envoye.")
    if not en_ligne(apres):
        sys.exit("Le site en ligne n'est pas encore a jour : rien envoye, reprise au prochain passage.")
    for i in range(0, len(urls), LOT):
        lot = urls[i:i + LOT]
        code, corps = envoyer(lot)
        print(f"  {len(lot)} page(s) -> HTTP {code} {corps}")
        if code not in ("200", "202"):     # 202 : recu, cle en cours de verification
            sys.exit("Envoi refuse : reprise au prochain passage.")
        time.sleep(2)


if __name__ == "__main__":
    main()
