/* Avis des auditeurs : le formulaire prepare un e-mail dans la messagerie du
   visiteur. Rien n'est envoye ni garde par le site. Bloc : scripts/avis_auditeurs.py */
(function () {
  'use strict';
  var d = document, f = d.getElementById('mca-form'), o = d.getElementById('mca-ouvrir');
  if (!f || !o) return;
  var $ = function (id) { return d.getElementById(id); };
  var texte = $('mca-texte'), etat = $('mca-etat'), corps = '';
  function mesure(nom) { if (typeof window.gtag === 'function') window.gtag('event', nom); }
  function montrer(oui) {
    f.hidden = !oui; o.hidden = oui; o.setAttribute('aria-expanded', String(oui));
    (oui ? f.querySelector('input') : o).focus();
  }
  o.hidden = false;
  o.addEventListener('click', function () { montrer(true); mesure('avis_ouvrir'); });
  $('mca-fermer').addEventListener('click', function () { montrer(false); });
  texte.addEventListener('input', function () {
    var n = texte.maxLength - texte.value.length;
    $('mca-reste').textContent = n > 1 ? n + ' caractères restants' : n + ' caractère restant';
  });
  f.addEventListener('submit', function (e) {
    e.preventDefault();
    var t = texte.value.trim(), p = $('mca-pseudo').value.trim();
    etat.textContent = '';
    if (!t || !p) { etat.textContent = 'Écrivez votre avis et votre pseudo.'; return; }
    var nom = d.querySelector('h1').textContent.trim();
    // Libelles en francais quelle que soit la langue affichee : l'equipe les relit.
    corps = ['Émission : ' + nom,
      'Fiche : ' + d.querySelector('link[rel=canonical]').href,
      'Note de MediaCritic : ' + f.dataset.note + '/10',
      'Ma position : ' + f.querySelector('input[type=radio]:checked').value,
      'Mon pseudo : ' + p, '', 'Mon avis :', t, '',
      "J'ai 15 ans ou plus, ce texte est de moi et j'accepte qu'il soit publié sur cette fiche avec mon pseudo."].join('\r\n');
    mesure('avis_preparer');
    $('mca-secours').hidden = false;
    location.href = 'mailto:' + f.dataset.contact + '?subject=' + encodeURIComponent('Avis auditeur : ' + nom) +
      '&body=' + encodeURIComponent(corps);
  });
  $('mca-copier').addEventListener('click', function () {
    var rate = function () { etat.textContent = 'La copie est bloquée par votre navigateur.'; };
    if (!navigator.clipboard) { rate(); return; }
    navigator.clipboard.writeText(corps).then(function () { etat.textContent = 'Avis copié.'; }, rate);
  });
})();
