/* « Une émission vous manque ? » (30/11/2026, demande de l'utilisateur).
 * Formulaire de la page Contact (#proposer). Rien n'est envoyé par le site :
 * le formulaire prépare un e-mail (destinataire, objet, texte) et ouvre la
 * messagerie du visiteur (mailto:, autorisé par la CSP : form-action mailto:).
 * Sans messagerie configurée : « Copier le message » + adresse affichée.
 * Préremplissage : /contact.html?nom=…&type=…#proposer (recherche sans
 * résultat de l'annuaire). Aucune donnée n'est conservée par le site. */
(function () {
  'use strict';
  var A = 'mediacriticinc@gmail.com';
  var f = document.getElementById('mc-proposer-form');
  if (!f) return;
  var nom = f.querySelector('[name=nom]'), type = f.querySelector('[name=type]'),
      lien = f.querySelector('[name=lien]'), mot = f.querySelector('[name=message]'),
      auteur = f.querySelector('[name=auteur]'), etat = document.getElementById('mc-proposer-etat'),
      copier = document.getElementById('mc-proposer-copier');

  // Préremplissage depuis l'annuaire (paramètres d'URL, jamais d'autre source).
  try {
    var q = new URLSearchParams(location.search);
    if (q.get('nom')) nom.value = q.get('nom').slice(0, 120);
    if (q.get('type') && [].some.call(type.options, function (o) { return o.value === q.get('type'); })) type.value = q.get('type');
  } catch (e) {}

  function texte() {
    var l = [
      'Bonjour MediaCritic,', '',
      'Une émission manque dans votre annuaire :', '',
      'Nom : ' + nom.value.trim(),
      'Type : ' + type.value,
      'Lien : ' + (lien.value.trim() || '(non précisé)')
    ];
    if (auteur.checked) l.push('Je fais partie de cette émission.');
    if (mot.value.trim()) l.push('', mot.value.trim());
    l.push('', '— Envoyé depuis le formulaire de mediacritic.fr');
    return l.join('\n');
  }
  function objet() { return 'Une émission manque : ' + nom.value.trim() + ' (' + type.value + ')'; }
  function ga(n, p) { try { if (window.gtag) gtag('event', n, p || {}); } catch (e) {} }

  f.addEventListener('submit', function (e) {
    e.preventDefault();
    if (!nom.value.trim()) { nom.focus(); etat.textContent = 'Indiquez au moins le nom de l\'émission.'; return; }
    if (lien.value.trim() && !/^https?:\/\/\S+\.\S+/i.test(lien.value.trim())) {
      lien.focus(); etat.textContent = 'Le lien doit commencer par https:// (ou laissez le champ vide).'; return;
    }
    var url = 'mailto:' + A + '?subject=' + encodeURIComponent(objet()) + '&body=' + encodeURIComponent(texte());
    ga('emission_proposer', { type: type.value });
    etat.textContent = 'Votre messagerie s\'ouvre avec le message prêt : il ne reste qu\'à l\'envoyer. '
      + 'Rien ne s\'ouvre ? Utilisez « Copier le message » et écrivez-nous à ' + A + '.';
    location.href = url;
  });

  copier.addEventListener('click', function () {
    if (!nom.value.trim()) { nom.focus(); etat.textContent = 'Indiquez au moins le nom de l\'émission.'; return; }
    var t = 'À : ' + A + '\nObjet : ' + objet() + '\n\n' + texte();
    var ok = function () { etat.textContent = 'Message copié : collez-le dans un e-mail à ' + A + '.'; ga('emission_proposer_copie', { type: type.value }); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(ok, function () {
      etat.textContent = 'Copie impossible ici : écrivez-nous directement à ' + A + '.';
    });
    else etat.textContent = 'Copie impossible ici : écrivez-nous directement à ' + A + '.';
  });
})();
