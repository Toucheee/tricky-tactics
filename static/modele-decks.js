// Le modèle des decks (voir ia/modele.py) et « Mes cartes ». Utilisé par la page « Decks » et par « Jouer contre Kregg ».
const enChances = (z) => 1 / (1 + Math.exp(-z));
const moyenne = (l) => l.reduce((a, b) => a + b, 0) / l.length;

// Tes cartes, gardées dans ton navigateur : rien n'est envoyé.
const mesCartes = (() => {
  let l = null;
  try { l = JSON.parse(localStorage.getItem("mes-cartes")); } catch { /* mémoire du navigateur bloquée ou abîmée */ }
  return { unites: Array.isArray(l?.unites) ? l.unites : [], gears: Array.isArray(l?.gears) ? l.gears : [] };
})();
const garderMesCartes = () => { try { localStorage.setItem("mes-cartes", JSON.stringify(mesCartes)); } catch { /* tant pis : gardées jusqu'à la fermeture */ } };

// Les chances de tirer j unités d'un rôle, en complétant un deck au hasard.
function tirages(reste, bonnes, combien) {
  const c = (n, k) => { if (k < 0 || k > n) return 0; let v = 1; for (let i = 0; i < k; i++) v = (v * (n - i)) / (i + 1); return v; };
  return Array.from({ length: combien + 1 }, (_, j) => (c(bonnes, j) * c(reste - bonnes, combien - j)) / c(reste, combien));
}

// carte : son numéro, ou null pour toutes les cartes.
function modele(m, C = null) {
  const moyenneUnite = moyenne(m.unites), ecartUnite = moyenne(m.unites.map((v) => (v - moyenneUnite) ** 2)), moyenneGear = moyenne(m.gears);
  const propre = (u) => m.unites[u] + (C === null ? 0 : m.cartes[u][C]);
  // Une place vide compte comme une unité moyenne, tirée au hasard.
  const contre = (u, face) => face.reduce((s, v) => s + m.duels[u][v], 0) + (6 - face.length) * moyenne(m.duels[u].filter((_, v) => v !== u));
  const duos = (deck) => deck.reduce((s, u, i) => s + deck.slice(i + 1).reduce((t, v) => t + m.duos[u][v], 0), 0);
  const total = m.equilibre.map((_, r) => m.roles.filter((x) => x === r).length);
  // Combien ce nombre de tanks, de tireurs... vaut. Au-delà de ce qui a été vu, on garde la dernière valeur connue.
  const role = (r, n) => { const connues = m.equilibre[r].map((v, i) => [v, i]).filter(([v]) => v !== null); return connues.reduce((a, b) => (Math.abs(b[1] - n) < Math.abs(a[1] - n) ? b : a))[0]; };
  const compter = (deck) => m.equilibre.map((_, r) => deck.filter((u) => m.roles[u] === r).length);
  const equilibre = (deck) => compter(deck).reduce((s, n, r) => s + (deck.length === 6 ? role(r, n) : tirages(24 - deck.length, total[r] - n, 6 - deck.length).reduce((t, p, j) => t + p * role(r, n + j), 0)), 0);
  const porter = (deck, g) => m.gears[g] - moyenneGear + deck.reduce((s, u) => s + m.porteurs[u][g] - moyenne(m.porteurs[u]), 0);
  const gears = (deck, l) => l.reduce((s, g) => s + porter(deck, g), 0);
  const equipe = (deck, l = []) => deck.reduce((s, u) => s + propre(u), 0) + duos(deck) + equilibre(deck) + (6 - deck.length) * moyenneUnite + gears(deck, l);
  const force = (a, b, ga = [], gb = []) => equipe(a, ga) - equipe(b, gb) + (a.length ? a.reduce((s, u) => s + contre(u, b), 0) : -b.reduce((s, u) => s + contre(u, a), 0));
  // Plus il y a de places vides, plus le résultat est incertain : les chances se rapprochent de 50 %.
  const estimer = (z, a, b) => enChances(z / Math.sqrt(1 + (Math.PI / 8) * ecartUnite * (12 - a.length - b.length)));
  // Ce qu'une unité apporte à CE deck, sans compter sa propre valeur : ententes, équilibre, Gears, adversaires.
  const accord = (deck, u, l, face) => { const avec = [...deck, u]; return duos(avec) - duos(deck) + equilibre(avec) - equilibre(deck) + gears(avec, l) - gears(deck, l) + contre(u, face); };
  return { propre, contre, equipe, force, estimer, porter, role, compter, accord, moyenneUnite };
}

// Les meilleurs decks parmi les unités et les Gears permis, autour des unités déjà choisies. Assez différents entre eux.
function meilleursDecks(m, outils, base, face, unites, gearsPermis, imposes, combien) {
  const valeurs = m.unites.map((_, u) => outils.propre(u) + outils.contre(u, face)), pris = new Set(base), libres = unites.filter((u) => !pris.has(u)), tous = [];
  const roles = m.equilibre.map((_, r) => [0, 1, 2, 3, 4, 5, 6].map((n) => outils.role(r, n)));
  const apportGear = m.gears.map((_, g) => m.gears[g]), porte = m.porteurs.map((l) => { const k = moyenne(l); return l.map((v) => v - k); });
  const finir = (deck, z) => {
    const n = [0, 0, 0, 0, 0];
    deck.forEach((u) => n[m.roles[u]]++);
    n.forEach((k, r) => { z += roles[r][k]; });
    // Chaque Gear s'ajoute à part : on prend les deux meilleurs pour ce deck.
    let g = imposes;
    if (g.length < 2) g = [...g, ...gearsPermis.filter((x) => !g.includes(x)).map((x) => [apportGear[x] + deck.reduce((s, u) => s + porte[u][x], 0), x]).sort((a, b) => b[0] - a[0]).slice(0, 2 - g.length).map((x) => x[1])];
    g.forEach((x) => { z += apportGear[x] + deck.reduce((s, u) => s + porte[u][x], 0); });
    tous.push([z, deck, g]);
  };
  const chercher = (deck, depuis, z) => {
    if (deck.length === 6) return finir(deck, z);
    for (let i = depuis; i <= libres.length - (6 - deck.length); i++) { const u = libres[i]; chercher([...deck, u], i + 1, z + valeurs[u] + deck.reduce((s, v) => s + m.duos[u][v], 0)); }
  };
  chercher(base, 0, base.reduce((s, u, i) => s + valeurs[u] + base.slice(i + 1).reduce((t, v) => t + m.duos[u][v], 0), 0));
  tous.sort((a, b) => b[0] - a[0]);
  const sortie = [];
  const commun = Math.max(4, base.length);          // deux decks montrés ont au plus ce nombre d'unités en commun
  for (const d of tous) { if (sortie.every((s) => s[1].filter((u) => d[1].includes(u)).length <= commun)) sortie.push(d); if (sortie.length === combien) break; }
  return { decks: sortie.map(([, deck, g]) => ({ deck, gears: g })), total: tous.length };
}
