// La page « Decks » : compose un deck, estime ses chances, et trouve quoi changer (voir ia/modele.py).
// Tout est compté en « forces » qu'on additionne, puis transformées en chances de gagner.
const decks = { camps: null, gears: [[], []], carte: "", actif: 0 };
const enChances = (z) => 1 / (1 + Math.exp(-z));
const moyenne = (l) => l.reduce((a, b) => a + b, 0) / l.length;

function modele(m) {
  const moyenneUnite = moyenne(m.unites), ecartUnite = moyenne(m.unites.map((v) => (v - moyenneUnite) ** 2)), moyenneGear = moyenne(m.gears), C = decks.carte === "" ? null : +decks.carte;
  const propre = (u) => m.unites[u] + (C === null ? 0 : m.cartes[u][C]);
  // Une place vide compte comme une unité moyenne, tirée au hasard.
  const contre = (u, face) => face.reduce((s, v) => s + m.duels[u][v], 0) + (6 - face.length) * moyenne(m.duels[u].filter((_, v) => v !== u));
  const equipe = (deck) => deck.reduce((s, u, i) => s + propre(u) + deck.slice(i + 1).reduce((t, v) => t + m.duos[u][v], 0), 0) + (6 - deck.length) * moyenneUnite;
  const gears = (g) => g.reduce((s, x) => s + m.gears[x], 0) + (2 - g.length) * moyenneGear;
  const force = (a, b, ga = [], gb = []) => equipe(a) - equipe(b) + (a.length ? a.reduce((s, u) => s + contre(u, b), 0) : -b.reduce((s, u) => s + contre(u, a), 0)) + gears(ga) - gears(gb);
  // Plus il y a de places vides, plus le résultat est incertain : les chances se rapprochent de 50 %.
  const estimer = (z, a, b) => enChances(z / Math.sqrt(1 + (Math.PI / 8) * ecartUnite * (12 - a.length - b.length)));
  return { propre, contre, equipe, force, estimer };
}

// Les meilleurs decks possibles autour des unités déjà choisies.
function meilleursDecks(m, outils, base, face, combien) {
  const valeurs = m.unites.map((_, u) => outils.propre(u) + outils.contre(u, face)), sortie = [], pris = new Set(base);
  const chercher = (deck, depuis, z) => {
    if (deck.length === 6) {
      if (sortie.length < combien || z > sortie[sortie.length - 1][0]) { sortie.push([z, deck]); sortie.sort((a, b) => b[0] - a[0]); sortie.length = Math.min(sortie.length, combien); }
      return;
    }
    for (let u = depuis; u < 24; u++) if (!pris.has(u)) chercher([...deck, u], u + 1, z + valeurs[u] + deck.reduce((s, v) => s + m.duos[u][v], 0));
  };
  chercher(base, 0, base.reduce((s, u, i) => s + valeurs[u] + base.slice(i + 1).reduce((t, v) => t + m.duos[u][v], 0), 0));
  return sortie.map(([, deck]) => deck);
}

PAGES.decks = async (...lien) => {
  const m = await charger("decks.json"), noms = G.noms, numero = (n) => noms.indexOf(n);
  const lire = (texte) => (texte || "").split(",").map(numero).filter((i, k, l) => i >= 0 && l.indexOf(i) === k).slice(0, 6);
  if (lien.length) { decks.camps = [lire(lien[0]), lire(lien[1])]; decks.carte = G.cartes.includes(lien[2]) ? String(G.cartes.indexOf(lien[2])) : ""; }
  decks.camps ??= [D.deck.map(numero), []];
  const haut = el("div"), bas = el("div");
  const mettre = (camp, deck) => { decks.camps[camp] = deck; dessiner(); };

  function dessiner() {
    const outils = modele(m), [a, b] = decks.camps, [ga, gb] = decks.gears, z = outils.force(a, b, ga, gb), p = outils.estimer(z, a, b);
    history.replaceState(null, "", "#decks/" + [a, b].map((d) => d.map((u) => encodeURIComponent(noms[u])).join(",")).join("/") + "/" + (decks.carte === "" ? "" : encodeURIComponent(G.cartes[decks.carte])));
    const rangee = (camp) => {
      const deck = decks.camps[camp], g = decks.gears[camp];
      return el("div", { class: "camp-deck" + (camp ? " rouge" : "") + (decks.actif === camp ? " actif" : ""), onclick: () => { if (decks.actif !== camp) { decks.actif = camp; dessiner(); } } },
        el("div", { class: "bandeau" + (camp ? " rouge" : "") }, el("b", {}, camp ? "Deck d'en face" : "Ton deck"), el("span", {}, deck.length === 6 ? "" : deck.length ? `${6 - deck.length} place${deck.length < 5 ? "s" : ""} au hasard` : "au hasard")),
        el("div", { class: "places-deck" }, [0, 1, 2, 3, 4, 5].map((i) => (deck[i] === undefined ? el("span", { class: "carte-u vide" }, "?") : el("button", { type: "button", class: "carte-u", "aria-label": "Enlever " + noms[deck[i]], "data-aide": `${noms[deck[i]]}\nClique pour l'enlever`, onclick: (ev) => { ev.stopPropagation(); decks.actif = camp; mettre(camp, deck.filter((u) => u !== deck[i])); } }, portrait(noms[deck[i]], ""), el("span", {}, noms[deck[i]]))))),
        el("div", { class: "gears-deck" }, G.gears.map((cle, i) => el("button", { type: "button", "aria-pressed": g.includes(i), "aria-label": NOM_GEAR(cle), "data-aide": NOM_GEAR(cle), onclick: (ev) => { ev.stopPropagation(); decks.actif = camp; decks.gears[camp] = g.includes(i) ? g.filter((x) => x !== i) : [...g, i].slice(-2); dessiner(); } }, imageGear(cle, "")))));
    };
    const deck = decks.camps[decks.actif], autre = decks.camps[1 - decks.actif];
    haut.replaceChildren(el("div", { class: "face-a-face" }, rangee(0), el("div", { class: "pari" }, el("b", {}, pourcent(p)), el("span", {}, "de chances de gagner"), el("div", { class: "chances" }, el("div", {}, el("i", { style: `width:${p * 100}%` })))), rangee(1)),
      el("div", { class: "filtres", style: "margin-top:14px" }, liste([["", "Toutes les cartes"], ...G.cartes.map((c, i) => [i, c])], decks.carte, (v) => { decks.carte = v; dessiner(); }, "Carte"),
        el("button", { type: "button", onclick: () => { decks.gears[decks.actif] = []; mettre(decks.actif, []); } }, "Vider"), el("button", { type: "button", onclick: () => mettre(decks.actif, noms.map((_, i) => [Math.random(), i]).sort((x, y) => x[0] - y[0]).slice(0, 6).map((x) => x[1])) }, "Au hasard"),
        el("button", { type: "button", onclick: () => { decks.camps.reverse(); decks.gears.reverse(); dessiner(); } }, "Échanger les camps")),
      el("div", { class: "reserve-deck" + (decks.actif ? " rouge" : ""), "aria-label": "Unités" }, noms.map((nom, u) => el("button", { type: "button", class: "carte-u", "aria-pressed": deck.includes(u), disabled: !deck.includes(u) && deck.length === 6, onclick: () => mettre(decks.actif, deck.includes(u) ? deck.filter((v) => v !== u) : [...deck, u]) }, portrait(nom, ""), el("span", {}, nom)))));

    // --- Ce qu'il faut changer
    const autour = (d) => outils.force(d, b, ga, gb), chancesDe = (d) => outils.estimer(autour(d), d, b), idees = [];
    noms.forEach((_, u) => { if (a.includes(u)) return; if (a.length < 6) idees.push([chancesDe([...a, u]), null, u]); else a.forEach((v) => idees.push([chancesDe(a.map((x) => (x === v ? u : x))), v, u])); });
    idees.sort((x, y) => y[0] - x[0]);
    const vues = new Set(), utiles = idees.filter(([, v, u]) => { const cle = v === null ? u : u; if (vues.has(cle)) return false; vues.add(cle); return true; }).slice(0, 6).filter(([q]) => a.length < 6 || q > p + 0.002);
    const blocIdees = bloc(a.length < 6 ? "Quoi ajouter ?" : "Quoi changer ?", a.length < 6 ? "Les unités qui augmentent le plus tes chances." : "Un seul échange, le meilleur pour chaque unité qui entre.",
      utiles.length ? utiles.map(([q, v, u]) => el("button", { type: "button", class: "echange", onclick: () => mettre(0, v === null ? [...a, u] : a.map((x) => (x === v ? u : x))) }, v === null ? null : [portrait(noms[v]), icone("b-suite")], portrait(noms[u]), el("span", {}, v === null ? `Ajouter ${noms[u]}` : `${noms[v]} devient ${noms[u]}`), el("b", {}, pourcent(q)))) : el("p", {}, "Aucun échange n'améliore ce deck."));

    // --- Ce qui pèse : ce que chaque unité, duo ou duel change aux chances
    const enPoints = (v) => v * p * (1 - p), detail = [];
    const lignesUnites = a.map((u) => [u, outils.propre(u) - moyenne(m.unites) + (outils.contre(u, b))]).sort((x, y) => y[1] - x[1]);
    a.forEach((u, i) => a.slice(i + 1).forEach((v) => detail.push([[u, v], `${noms[u]} avec ${noms[v]}`, m.duos[u][v]])));
    a.forEach((u) => b.forEach((v) => { if (u !== v) detail.push([[u, v], `${noms[u]} contre ${noms[v]}`, m.duels[u][v]]); }));
    detail.sort((x, y) => Math.abs(y[2]) - Math.abs(x[2]));
    const max = Math.max(0.05, ...lignesUnites.map((x) => Math.abs(enPoints(x[1]))));
    const blocUnites = a.length ? bloc("Tes unités", "Ce que chacune change à tes chances, par rapport à une unité moyenne, en points.", lignesUnites.map(([u, v]) => ligneEcart(lienUnite(noms[u]), enPoints(v), max))) : null;
    const blocDetail = detail.length ? bloc("Les relations qui comptent", b.length ? "Les duos de ton deck, et tes duels contre celui d'en face." : "Les duos de ton deck.", detail.slice(0, 9).map(([images, texte, v]) => el("div", { class: "ligne-barre" }, el("span", { class: "unite-lien" }, images.map((u) => portrait(noms[u])), texte), barreEcart(enPoints(v), 0.05), el("span", {}, points(enPoints(v)))))) : null;
    const meilleurs = meilleursDecks(m, outils, a.length < 6 ? a : [], b, 8);
    const blocDecks = bloc(a.length && a.length < 6 ? "Les meilleurs decks avec ces unités" : "Les meilleurs decks", `Parmi tous les decks possibles${b.length ? ", contre celui d'en face" : ""}${decks.carte === "" ? "" : ", sur cette carte"}. Sur 134 596 decks, les premiers doivent aussi un peu à la chance. Clique pour en prendre un.`,
      meilleurs.map((d) => el("button", { type: "button", class: "echange", "aria-label": d.map((u) => noms[u]).join(", "), onclick: () => mettre(0, [...d]) }, d.map((u) => el("span", { "data-aide": noms[u] }, portrait(noms[u]))), el("span"), el("b", {}, pourcent(chancesDe(d))))));
    const juge = m.bilan;
    const blocFiable = bloc("Est-ce fiable ?", `Sur ${nombre(juge.n)} matchs mis de côté, l'estimation trouve le bon gagnant ${pourcent(juge.juste)} du temps, avec les deux decks et la carte. Le reste dépend des cartes tirées et du jeu.`,
      courbes({ titreX: "Elle annonce", titreY: "Vraiment gagné", lireX: (v) => pourcent(v), lireY: (v) => pourcent(v), mini: 0, maxi: 1, diagonale: true, points: true, hauteur: 220, series: [{ nom: "Gagnés", couleur: COULEURS[0], valeurs: juge.confiance.map(([x, y, n]) => ({ x, y, aide: `(${nombre(n)} matchs)` })) }] }));
    bas.replaceChildren(colonnes(...[blocIdees, blocDecks, blocUnites, blocDetail, blocFiable].filter(Boolean)));
  }
  dessiner();
  return [titre("Decks", "Compose un deck et vois ses chances, si Lorelei jouait les deux camps. Clique sur un camp pour le remplir."), haut, bas];
};
