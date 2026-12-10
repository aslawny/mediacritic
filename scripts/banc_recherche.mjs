// Banc d'essai de la recherche (10/12/2026). Usage : node scripts/banc_recherche.mjs [avant|apres]
// « avant » = classement Fuse brut (accueil et vue mobile jusqu'au 10/12) ;
// « apres » = assets/moteur-recherche.js. Ne touche à rien, lit data/catalog.json.
import { readFileSync, existsSync } from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const R = new URL('..', import.meta.url).pathname.replace(/^\/([A-Z]:)/, '$1');
const Fuse = require(R + 'assets/vendor/fuse-7.2.0.min.js');
const cat = JSON.parse(readFileSync(R + 'data/catalog.json', 'utf8'));
const banc = JSON.parse(readFileSync(R + 'scripts/banc_recherche.json', 'utf8'));
const mode = process.argv[2] || 'avant';
let chercher;
if (mode === 'avant') {
  const fuse = new Fuse(cat, { keys: [{ name: 'title', weight: .5 }, { name: 'author', weight: .2 },
    { name: 'categories', weight: .2 }, { name: 'description', weight: .1 }], threshold: .35, includeScore: true, minMatchCharLength: 2 });
  chercher = q => fuse.search(q).map(r => r.item);
} else {
  globalThis.Fuse = Fuse;
  const M = require(R + 'assets/moteur-recherche.js');
  const m = M.creer(cat);
  chercher = q => m.chercher(q);
}
let t1 = 0, t3 = 0, rr = 0; const echecs = [];
const t0 = Date.now();
for (const c of banc) {
  const res = chercher(c.q).slice(0, 20).map(i => i.slug);
  const rang = res.findIndex(s => c.ok.includes(s)) + 1;
  const vise = c.top || 1;
  if (rang && rang <= vise) t1++;
  if (rang && rang <= 3) t3++;
  rr += rang ? 1 / rang : 0;
  if (!(rang && rang <= vise)) echecs.push(`  ✗ « ${c.q} » (${c.genre}) : rang ${rang || '>20'} — en tête : ${res.slice(0, 3).join(', ')}`);
}
const n = banc.length;
console.log(`${mode} : ${t1}/${n} au bon rang, ${t3}/${n} dans les 3 premiers, MRR ${(rr / n).toFixed(2)}, ${Date.now() - t0} ms pour ${n} recherches`);
console.log(echecs.join('\n'));
