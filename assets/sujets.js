/* Pages « Ils en parlent » (/sujets/, 11/12/2026, maquette) : ▶ lit l'épisode
 * cité (fichier publié par l'auteur, ou vidéo YouTube via le lecteur officiel),
 * + l'ajoute à Ma liste. Mêmes éléments que « Tous les épisodes » d'une fiche
 * (assets/episodes.js), lus par assets/liste.js et assets/barre.js. */
(function () {
  'use strict';
  var liste = document.getElementById('sj-liste');
  if (!liste) return;
  function hash(s) {                       // cyrb53, comme episodes.js : même identifiant d'épisode
    var h1 = 0xdeadbeef, h2 = 0x41c6ce57;
    for (var i = 0, c; i < s.length; i++) { c = s.charCodeAt(i); h1 = Math.imul(h1 ^ c, 2654435761); h2 = Math.imul(h2 ^ c, 1597334677); }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(16);
  }
  function element(li, b) {
    var src = b.getAttribute('data-sj-src');
    return { id: hash(src), type: b.getAttribute('data-sj-type'), src: src,
             titre: li.getAttribute('data-sj-titre'), emission: li.getAttribute('data-sj-emission'),
             lien: '/fiches/' + li.getAttribute('data-sj-fiche') + '.html', image: li.getAttribute('data-sj-image'),
             date: li.getAttribute('data-sj-date') || '', duree: null };
  }
  liste.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.mc-ec-btn');
    if (!b || !window.MCListe) return;
    var li = b.closest('li'), jouer = li.querySelector('[data-sj-src]');
    if (!jouer) return;
    var item = element(li, jouer);
    if (b.classList.contains('mc-ec-play')) {
      MCListe.ecouter(item);
      try { if (window.gtag) gtag('event', 'sujet_ecoute', { type: item.type }); } catch (x) {}
    } else {
      var r = MCListe.ajouter(item), nom = MCListe.nomActif ? MCListe.nomActif() : 'ta liste';
      if (MCListe.toast) MCListe.toast(r === 'deja' ? 'Déjà dans « ' + nom + ' »' : 'Ajouté à « ' + nom + ' » 🎧');
    }
  });
})();
