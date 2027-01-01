# -*- coding: utf-8 -*-
"""« Avis des auditeurs » sur les fiches critiquees (01/01/2027, decisions de
l'utilisateur) : seulement sous « Notre critique », pas de deuxieme note mais une
position par rapport a la notre, totaux affiches a partir de SEUIL_BILAN avis.

Aucun serveur : le formulaire (assets/avis.js) ouvre la messagerie du visiteur.
L'equipe relit l'e-mail, puis l'avis retenu est ajoute a la main dans
data/avis_auditeurs.json :

  {"avis": {"<slug>": [
    {"pseudo": "Prenom A.", "date": "2027-01-03", "position": "accord",
     "texte": "...", "reponse": "facultatif"}]}}

position : accord, partie ou desaccord. AUCUN autre champ : jamais d'adresse
e-mail ni de nom complet (le depot est public). Jamais d'avis invente, ni recopie
d'Apple, Spotify ou YouTube. Un avis n'entre jamais dans le JSON-LD."""
import json
import re
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).parent.parent
FICHIER = ROOT / "data" / "avis_auditeurs.json"
CONTACT = "mediacriticinc@gmail.com"
SEUIL_BILAN = 5
TEXTE_MAX, PSEUDO_MAX = 500, 30
POSITIONS = {"accord": "D'accord", "partie": "En partie", "desaccord": "Pas d'accord"}
CHAMPS = {"pseudo", "date", "position", "texte", "reponse"}
ACCORD = ("J'ai 15 ans ou plus, ce texte est de moi et j'accepte qu'il soit publié "
          "sur cette fiche avec mon pseudo.")
_MOIS = ("janvier février mars avril mai juin juillet août septembre octobre "
         "novembre décembre").split()
_COORD = re.compile(r"[\w.+-]+@[\w-]+\.\w|https?://|www\.|(?:\+33|\b0)[ .-]?[1-9](?:[ .-]?\d\d){4}\b", re.I)


def lire():
    return json.loads(FICHIER.read_text(encoding="utf-8")).get("avis") or {}


def erreurs(tous, slugs):
    """Liste des defauts (vide = bon). Appelee par ci_validate et au rendu."""
    out = []
    for slug, liste in tous.items():
        if slug not in slugs:
            out.append(f"{slug} : fiche sans critique notée")
        for n, a in enumerate(liste, 1):
            ou = f"{slug} n° {n}"
            if not isinstance(a, dict) or set(a) - CHAMPS:
                out.append(f"{ou} : champ non autorisé")
                continue
            p, t, r = (str(a.get(k) or "").strip() for k in ("pseudo", "texte", "reponse"))
            if not 0 < len(p) <= PSEUDO_MAX:
                out.append(f"{ou} : pseudo vide ou trop long")
            if not 0 < len(t) <= TEXTE_MAX:
                out.append(f"{ou} : texte vide ou trop long")
            if a.get("position") not in POSITIONS:
                out.append(f"{ou} : position inconnue")
            try:
                if date.fromisoformat(a.get("date") or "") > date.today():
                    out.append(f"{ou} : date future")
            except (TypeError, ValueError):
                out.append(f"{ou} : date illisible")
            if _COORD.search(" ".join((p, t, r))):
                out.append(f"{ou} : adresse, lien ou téléphone")
    return out


def _jour(iso):
    d = date.fromisoformat(iso)
    return f"{'1er' if d.day == 1 else d.day} {_MOIS[d.month - 1]} {d.year}"


def _un(a):
    rep = (a.get("reponse") or "").strip()
    return ('<li class="mca-avis"><div class="mca-qui">'
            f'<strong data-i18n-non>{escape(a["pseudo"].strip())}</strong>'
            f'<time datetime="{a["date"]}">{_jour(a["date"])}</time>'
            f'<span class="mca-pos">{POSITIONS[a["position"]]}</span></div>'
            f'<p data-i18n-non>{escape(a["texte"].strip())}</p>'
            + (f'<div class="mca-rep"><strong>Réponse de MediaCritic</strong><p data-i18n-non>{escape(rep)}</p></div>'
               if rep else "") + "</li>")


def bloc(slug, note, tous=None):
    """Bloc HTML d'une fiche critiquee ; rien si elle n'a pas de note."""
    if note is None:
        return ""
    avis = sorted((lire() if tous is None else tous).get(slug) or [], key=lambda a: a["date"], reverse=True)
    n10 = f"{note:g}".replace(".", ",")
    if avis:
        invite = "Êtes-vous d'accord avec notre note ? Voici les avis reçus."
    else:
        invite = "Êtes-vous d'accord avec notre note ? Soyez la première personne à donner votre avis."
    bilan = ""
    if len(avis) >= SEUIL_BILAN:
        bilan = ('\n    <ul class="mca-bilan" aria-label="Répartition des avis">' + "".join(
            f'<li class="mca-pos">{lib} : {sum(a["position"] == k for a in avis)}</li>'
            for k, lib in POSITIONS.items()) + "</ul>")
    liste = ('\n    <ul class="mca-liste">' + "".join(map(_un, avis)) + "</ul>") if avis else ""
    choix = "".join(f'<label><input type="radio" name="mca-position" value="{lib}" required /> <span>{lib}</span></label>'
                    for lib in POSITIONS.values())
    return f"""  <section class="card mca" id="avis-auditeurs">
    <h2>Avis des auditeurs</h2>
    <div class="mca-tete"><p>{invite}</p><button type="button" class="mca-btn" id="mca-ouvrir" aria-expanded="false" aria-controls="mca-form" hidden>Donner mon avis</button></div>{bilan}{liste}
    <form class="mca-form" id="mca-form" data-note="{n10}" data-contact="{CONTACT}" hidden>
      <fieldset><legend>Avec notre note de {n10}/10, vous êtes…</legend><div class="mca-choix">{choix}</div></fieldset>
      <label for="mca-texte">Votre avis</label>
      <textarea id="mca-texte" maxlength="{TEXTE_MAX}" required aria-describedby="mca-reste"></textarea>
      <p class="mca-aide" id="mca-reste">{TEXTE_MAX} caractères au maximum</p>
      <label for="mca-pseudo">Votre prénom ou pseudo</label>
      <input type="text" id="mca-pseudo" maxlength="{PSEUDO_MAX}" autocomplete="nickname" required />
      <label class="mca-ok"><input type="checkbox" required /> <span>{ACCORD}</span></label>
      <div class="mca-actions"><button type="submit" class="mca-btn">Préparer mon e-mail</button><button type="button" class="mca-btn mca-sec" id="mca-fermer">Annuler</button></div>
      <p class="mca-aide">Votre messagerie s'ouvre avec l'avis déjà écrit : il ne reste qu'à l'envoyer. Votre adresse e-mail n'est jamais publiée.</p>
      <div class="mca-secours" id="mca-secours" hidden><p>Rien ne s'ouvre ? Copiez votre avis et envoyez-le à cette adresse :</p><p><strong data-i18n-non>{CONTACT}</strong></p><button type="button" class="mca-btn mca-sec" id="mca-copier">Copier mon avis</button></div>
      <p class="mca-aide" id="mca-etat" role="status"></p>
    </form>
    <p class="mca-pied">Avis relus avant publication, positifs comme négatifs, du plus récent au plus ancien. Nous ne pouvons pas vérifier que l'auteur a écouté l'émission. Pour modifier ou retirer votre avis, <a href="mailto:{CONTACT}">écrivez-nous</a>.</p>
  </section>
  <script defer src="/assets/avis.js"></script>
"""


CSS = """
/* Avis des auditeurs (scripts/avis_auditeurs.py) */
#avis-auditeurs{scroll-margin-top:130px}
.mca [hidden]{display:none!important}
.mca-tete{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center}
.mca .mca-tete p{margin:0;flex:1 1 260px}
.mca-bilan,.mca-liste{list-style:none;margin:16px 0 0;padding:0}
.mca-bilan{display:flex;flex-wrap:wrap;gap:8px}
.mca-liste{display:grid;gap:12px}
.mca-pos{display:inline-flex;align-items:center;font-size:13px;font-weight:700;padding:5px 10px;border-radius:8px;border:1px solid var(--mc-line-2);color:var(--mc-text)}
.mca-avis{background:var(--mc-surface-2);border:1px solid var(--mc-line);border-radius:12px;padding:16px;overflow-wrap:anywhere}
.mca-qui{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;margin-bottom:8px;color:var(--mc-text)}
.mca-qui time{font-size:13px;color:var(--mc-text-3)}
.mca-qui .mca-pos{margin-left:auto}
.mca .mca-avis p{margin:0;color:var(--mc-text);font-size:16px;line-height:1.6;white-space:pre-line}
.mca-rep{margin-top:12px;padding-left:12px;border-left:3px solid var(--mc-accent)}
.mca .mca-rep p{font-size:15px;color:var(--mc-text-2)}
.mca-rep strong{display:block;font-size:13px;color:var(--mc-text)}
.mca-btn{min-height:44px;padding:10px 18px;border:0;border-radius:8px;cursor:pointer;font-size:15px;font-weight:700;background:var(--mc-accent);color:#121212}
html.mc-console:not(.cs-sombre) .mca-btn:not(.mca-sec){background:var(--cs-noir);color:#f3f1ec;box-shadow:0 3px 0 var(--mc-accent)}
.mca-btn.mca-sec{background:none;color:var(--mc-text);box-shadow:inset 0 0 0 1.5px var(--mc-line-2)}
.mca-btn:focus-visible,.mca-form :focus-visible{outline:3px solid var(--mc-accent);outline-offset:2px}
.mca-form{margin-top:16px;padding-top:16px;border-top:1px solid var(--mc-line-2)}
.mca-form label,.mca-form legend{display:block;font-size:15px;font-weight:700;color:var(--mc-text);margin:0 0 6px;padding:0}
.mca-form fieldset{border:0;margin:0 0 16px;padding:0;min-width:0}
.mca-choix,.mca-actions{display:flex;flex-wrap:wrap;gap:8px}
.mca-choix label{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:0 14px;margin:0;border-radius:8px;background:var(--mc-surface-2);border:1px solid var(--mc-line-2);cursor:pointer}
.mca-choix label:has(:checked){border-color:var(--mc-accent);box-shadow:inset 0 0 0 1px var(--mc-accent)}
.mca-form input[type=text],.mca-form textarea{display:block;width:100%;box-sizing:border-box;padding:12px;margin:0 0 16px;border-radius:8px;border:1px solid var(--mc-text-3);background:var(--mc-surface-2);color:var(--mc-text);font-size:16px}
.mca-form textarea{min-height:120px;resize:vertical;margin-bottom:4px}
.mca-form .mca-ok{display:flex;gap:10px;align-items:flex-start;font-weight:400;margin-bottom:16px;line-height:1.5}
.mca-ok input,.mca-choix input{width:20px;height:20px;flex:none;margin:0;accent-color:var(--mc-accent)}
.mca .mca-aide,.mca .mca-pied{font-size:13px;color:var(--mc-text-3);margin:0 0 16px}
.mca .mca-actions+.mca-aide{margin-top:12px}
.mca .mca-pied{margin:16px 0 0}
.mca .mca-secours p{margin:0 0 8px;color:var(--mc-text)}
.mca .mca-secours{margin-bottom:12px}
@media(max-width:600px){.mca-qui .mca-pos{margin-left:0}.mca-btn{width:100%}}
"""
