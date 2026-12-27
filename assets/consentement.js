/* Consentement à la mesure d'audience (10/12/2026, décision de l'utilisateur).
 *
 * Google Analytics (G-3W2VTTEWG8) n'est chargé QU'APRÈS « Accepter ». Les pages
 * gardent leur petit script qui définit gtag() et met la configuration en file
 * (dataLayer) : sans le chargeur de Google, rien ne part. Le chargeur
 * <script async src="googletagmanager…"> est retiré des pages par
 * scripts/charte.py (consentement()) : ne jamais le remettre en dur.
 *
 * Choix gardé 13 mois (recommandation CNIL) dans localStorage « mc-consentement-v1 »,
 * comme l'annoncent les mentions légales. « Tout refuser » est aussi visible et
 * aussi simple qu'« Accepter ». Un lien href="#mc-cookies" (mentions légales)
 * rouvre le bandeau pour changer d'avis.
 */
(function () {
  'use strict';
  var CLE = 'mc-consentement-v1', DUREE = 395 * 864e5, ID = 'G-3W2VTTEWG8';
  var d = document, h = d.documentElement, bandeau = null;

  function lire() {
    try {
      var c = JSON.parse(localStorage.getItem(CLE));
      if (c && (c.choix === 'oui' || c.choix === 'non') && Date.now() - c.date < DUREE) return c.choix;
    } catch (e) {}
    return null;
  }
  function garder(choix) {
    try { localStorage.setItem(CLE, JSON.stringify({ choix: choix, date: Date.now() })); } catch (e) {}
  }
  var charge = false;
  function chargerGA() {
    if (charge) return;
    charge = true;
    var s = d.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + ID;
    d.head.appendChild(s);
  }
  var EN = (function () {   // meme regle que lireChoix d'i18n.js : adresse, puis choix memorise
    try { var m = location.search.match(/[?&]lang=(fr|en)\b/); return (m ? m[1] : localStorage.getItem('mc-langue-site')) === 'en'; } catch (e) { return false; }
  })();
  function en() { return EN; }

  function style() {
    if (d.getElementById('mc-cs-style')) return;
    var st = d.createElement('style');
    st.id = 'mc-cs-style';
    st.textContent =
      '.mc-cs{position:fixed;left:12px;right:12px;bottom:12px;z-index:900;max-width:560px;margin:0 auto;' +
      'background:#141414;color:#f2f0eb;border-radius:16px;padding:16px 18px;box-shadow:0 8px 30px rgba(0,0,0,.35);' +
      'font:15px/1.45 Inter,system-ui,sans-serif}' +
      '.mc-cs p{margin:0 0 12px}.mc-cs a{color:#ff7a45}' +
      '.mc-cs-b{display:flex;gap:10px;flex-wrap:wrap}' +
      '.mc-cs button{flex:1 1 140px;min-height:44px;border-radius:12px;font:600 15px Inter,system-ui,sans-serif;cursor:pointer;' +
      'border:2px solid #f2f0eb;background:transparent;color:#f2f0eb}' +
      '.mc-cs button.mc-cs-oui{background:#f2f0eb;color:#141414}' +
      '.mc-cs button:focus-visible{outline:3px solid #ff7a45;outline-offset:2px}' +
      'html.mc-app .mc-cs{bottom:calc(76px + env(safe-area-inset-bottom,0px))}' +
      // Recherche ouverte (assets/recherche.js) : le bandeau s'efface le temps
      // de la recherche et revient à la fermeture (10/12/2026).
      'html.rq-ouvert .mc-cs{display:none}';
    d.head.appendChild(st);
  }

  function fermer() { if (bandeau) { bandeau.remove(); bandeau = null; } }
  function choisir(choix) {
    garder(choix);
    fermer();
    if (choix === 'oui') chargerGA();
    else if (charge) location.reload();   // déjà chargé puis refusé : repartir sans traceur
  }
  function ouvrir() {
    if (bandeau) return;
    style();
    bandeau = d.createElement('div');
    bandeau.className = 'mc-cs';
    bandeau.setAttribute('role', 'dialog');
    bandeau.setAttribute('aria-live', 'polite');
    bandeau.setAttribute('aria-label', en() ? 'Audience measurement' : 'Mesure d’audience');
    var p = d.createElement('p');
    p.textContent = en()
      ? 'MediaCritic measures its audience with Google Analytics, only if you accept. No advertising. '
      : 'MediaCritic mesure son audience avec Google Analytics, seulement si vous l’acceptez. Aucune publicité. ';
    var a = d.createElement('a');
    a.href = '/mentions-legales.html#cookies';
    a.textContent = en() ? 'Learn more' : 'En savoir plus';
    p.appendChild(a);
    var b = d.createElement('div');
    b.className = 'mc-cs-b';
    var non = d.createElement('button'), oui = d.createElement('button');
    non.type = oui.type = 'button';
    non.textContent = en() ? 'Refuse all' : 'Tout refuser';
    oui.textContent = en() ? 'Accept' : 'Accepter';
    oui.className = 'mc-cs-oui';
    non.addEventListener('click', function () { choisir('non'); });
    oui.addEventListener('click', function () { choisir('oui'); });
    b.appendChild(non); b.appendChild(oui);
    bandeau.appendChild(p); bandeau.appendChild(b);
    d.body.appendChild(bandeau);
  }

  // Lien « Modifier mon choix » des mentions légales.
  d.addEventListener('click', function (ev) {
    var l = ev.target.closest && ev.target.closest('a[href="#mc-cookies"]');
    if (!l) return;
    ev.preventDefault();
    try { localStorage.removeItem(CLE); } catch (e) {}
    ouvrir();
  });

  /* Compteur de visites SANS cookie (GoatCounter, 19/12/2026, décision de
   * l'utilisateur). Depuis le bandeau, GA ne voit plus qu'environ 1 visiteur sur 5 :
   * ce compteur donne le vrai total. Exempté de consentement (CNIL) : aucun
   * cookie, aucun stockage sur l'appareil, aucune donnée personnelle, statistiques
   * agrégées seulement. Envoyé par une image (img-src https: déjà permis par la
   * CSP) : aucun script tiers chargé. Seuls partent le chemin de la page (sans
   * paramètres ni #), son titre, le site d'origine et la largeur d'écran.
   * Opposition possible : lien href="#mc-compteur" (mentions légales), mémorisé
   * dans localStorage « mc-compteur-non ». GC vide = compteur éteint. */
  var GC = 'mediacritic';
  function compter() {
    if (!GC || GC === 'GC_' + 'CODE' || location.hostname !== 'www.mediacritic.fr') return;
    try { if (localStorage.getItem('mc-compteur-non')) return; } catch (e) {}
    var r = '';
    try { if (d.referrer && new URL(d.referrer).hostname !== location.hostname) r = d.referrer.split(/[?#]/)[0]; } catch (e) {}
    var q = 'p=' + encodeURIComponent(location.pathname) +
            '&t=' + encodeURIComponent(d.title.slice(0, 200)) +
            '&r=' + encodeURIComponent(r) +
            '&s=' + (screen && screen.width ? screen.width : '') +
            '&rnd=' + Math.random().toString(36).slice(2);
    new Image().src = 'https://' + GC + '.goatcounter.com/count?' + q;
  }
  d.addEventListener('click', function (ev) {
    var l = ev.target.closest && ev.target.closest('a[href="#mc-compteur"]');
    if (!l) return;
    ev.preventDefault();
    try {
      if (localStorage.getItem('mc-compteur-non')) { localStorage.removeItem('mc-compteur-non'); l.textContent = 'Ne plus être compté'; }
      else { localStorage.setItem('mc-compteur-non', '1'); l.textContent = 'Vous n’êtes plus compté (annuler)'; }
    } catch (e) {}
  });
  compter();
  function etiquette() {
    var l = d.querySelector('a[href="#mc-compteur"]');
    try { if (l && localStorage.getItem('mc-compteur-non')) l.textContent = 'Vous n’êtes plus compté (annuler)'; } catch (e) {}
  }
  if (d.body) etiquette(); else d.addEventListener('DOMContentLoaded', etiquette);

  var c = lire();
  if (c === 'oui') chargerGA();
  else if (c === null) { if (d.body) ouvrir(); else d.addEventListener('DOMContentLoaded', ouvrir); }
  window.MCConsentement = { ouvrir: ouvrir, choix: lire };
})();
