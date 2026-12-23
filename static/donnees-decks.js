// La page « Decks » : compose un deck, estime ses chances, trouve quoi changer, et les meilleurs decks avec tes cartes.
// Tout est compté en « forces » qu'on additionne (voir ia/modele.py), puis transformées en chances de gagner.
const PLACES = [0, 1, 2, 3, 4, 5], VIDE = [null, null, null, null, null, null];
const decks = { camps: null, gears: [[], []], carte: "", actif: 0, conseil: "deck", vue: "composer" };
const enChances = (z) => 1 / (1 + Math.exp(-z));
const moyenne = (l) => l.reduce((a, b) => a + b, 0) / l.length;
const pleines = (deck) => deck.filter((u) => u !== null);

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

function modele(m) {
  const moyenneUnite = moyenne(m.unites), ecartUnite = moyenne(m.unites.map((v) => (v - moyenneUnite) ** 2)), moyenneGear = moyenne(m.gears), C = decks.carte === "" ? null : +decks.carte;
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

PAGES.decks = async (...lien) => {
  const [m, unites] = await Promise.all([charger("decks.json"), charger("unites.json")]), noms = G.noms, numero = (n) => noms.indexOf(n);
  const lire = (texte) => { const l = (texte || "").split(",").map(numero).slice(0, 6).map((i, k, t) => (i < 0 || t.indexOf(i) !== k ? null : i)); return PLACES.map((i) => l[i] ?? null); };
  if (lien[0] === "mes-cartes") decks.vue = "mes-cartes";
  else if (lien.length) { decks.vue = "composer"; decks.camps = [lire(lien[0]), lire(lien[1])]; decks.carte = G.cartes.includes(lien[2]) ? String(G.cartes.indexOf(lien[2])) : ""; }
  decks.camps ??= [D.deck.map(numero), [...VIDE]];
  const haut = el("div"), bas = el("div"), page = el("div");
  const mettre = (camp, deck) => { decks.camps[camp] = PLACES.map((i) => deck[i] ?? null); dessiner(); };
  // Une unité prend la première case vide ; une case vidée reste vide.
  const poser = (camp, u) => { const d = [...decks.camps[camp]], ici = d.indexOf(u), vide = d.indexOf(null); if (ici >= 0) d[ici] = null; else if (vide >= 0) d[vide] = u; mettre(camp, d); };
  const vignette = (u, texte) => el("span", { "data-aide": texte ?? noms[u] }, portrait(noms[u]));
  const portraitGear = (g) => el("span", { "data-aide": NOM_GEAR(G.gears[g]) }, imageGear(G.gears[g]));
  const moyennes = ["recu", "inflige", "soigne"].map((k) => moyenne(unites.map((u) => u[k])));

  // Ce que le deck sait faire, comparé à un deck moyen.
  function bilan(deck) {
    if (!deck.length) return null;
    const barres = [["Encaisser", "recu", "Les dégâts reçus par ses unités dans les matchs de Kregg : ce qu'elles prennent à la place des autres"], ["Faire des dégâts", "inflige", "Les dégâts infligés par ses unités, par combat"], ["Soigner", "soigne", "Les PV rendus par ses unités, par combat"]];
    return barres.map(([nom, cle, aide], i) => { const v = moyenne(deck.map((u) => unites[u][cle])) / moyennes[i] - 1; return el("div", { class: "ligne-barre", "data-aide": `${nom}\n${aide}` }, el("span", { class: "explique" }, nom), barreEcart(v, i === 2 ? 2 : 0.6), el("span", {}, (v >= 0 ? "+" : "−") + Math.round(Math.abs(v) * 100) + " %")); });
  }
  // Des phrases sur l'équilibre, seulement quand le nombre d'unités d'un rôle change vraiment les chances.
  function conseils(outils, deck) {
    const n = outils.compter(deck), phrases = [];
    G.roles.forEach((nom, r) => {
      const ici = outils.role(r, n[r]), plus = n[r] < 6 ? outils.role(r, n[r] + 1) - ici : 0, moins = n[r] ? outils.role(r, n[r] - 1) - ici : 0, texte = (v) => `${points(v / 4)} points`;
      if (plus > 0.03 && plus >= moins) phrases.push([plus, el("li", {}, etiquetteRole(nom), n[r] ? ` ${n[r]} seulement : un${nom === "Tank" ? " de plus aide, car il encaisse pour les autres" : " de plus aide"} (${texte(plus)}).` : ` Aucun : ${nom === "Tank" ? "personne n'encaisse pour les autres" : "il manque ce rôle"} (en ajouter un : ${texte(plus)}).`)]);
      else if (moins > 0.03) phrases.push([moins, el("li", {}, etiquetteRole(nom), ` ${n[r]}, c'est trop : un de moins vaut ${texte(moins)}.`)]);
    });
    return phrases.sort((a, b) => b[0] - a[0]).map((x) => x[1]);
  }

  function dessiner() {
    const outils = modele(m), [ca, cb] = decks.camps, a = pleines(ca), b = pleines(cb), [ga, gb] = decks.gears, z = outils.force(a, b, ga, gb), p = outils.estimer(z, a, b);
    history.replaceState(null, "", "#decks/" + [ca, cb].map((d) => d.map((u) => (u === null ? "" : encodeURIComponent(noms[u]))).join(",")).join("/") + "/" + (decks.carte === "" ? "" : encodeURIComponent(G.cartes[decks.carte])));
    const rangee = (camp) => {
      const deck = decks.camps[camp], g = decks.gears[camp], n = pleines(deck).length;
      return el("div", { class: "camp-deck" + (camp ? " rouge" : "") + (decks.actif === camp ? " actif" : ""), onclick: () => { if (decks.actif !== camp) { decks.actif = camp; dessiner(); } } },
        el("div", { class: "bandeau" + (camp ? " rouge" : "") }, el("b", {}, camp ? "Deck d'en face" : "Ton deck"), el("span", {}, n === 6 ? "" : n ? `${6 - n} place${n < 5 ? "s" : ""} au hasard` : "au hasard")),
        el("div", { class: "places-deck" }, deck.map((u, i) => (u === null ? el("span", { class: "carte-u vide" }, "?") : el("button", { type: "button", class: "carte-u", "aria-label": "Enlever " + noms[u], "data-aide": `${noms[u]}\nClique pour l'enlever`, onclick: (ev) => { ev.stopPropagation(); decks.actif = camp; mettre(camp, deck.map((x, k) => (k === i ? null : x))); } }, portrait(noms[u], ""), el("span", {}, noms[u]))))),
        el("div", { class: "gears-deck" }, G.gears.map((cle, i) => el("button", { type: "button", "aria-pressed": g.includes(i), "aria-label": NOM_GEAR(cle), "data-aide": `${NOM_GEAR(cle)}\n${D.effets_gears[cle] ?? ""}`, onclick: (ev) => { ev.stopPropagation(); decks.actif = camp; decks.gears[camp] = g.includes(i) ? g.filter((x) => x !== i) : [...g, i].slice(-2); dessiner(); } }, imageGear(cle, "")))));
    };
    const deck = decks.camps[decks.actif], plein = !deck.includes(null);
    haut.replaceChildren(el("div", { class: "face-a-face" }, rangee(0), el("div", { class: "pari" }, el("b", {}, pourcent(p)), el("span", {}, "de chances de gagner"), el("div", { class: "chances" }, el("div", {}, el("i", { style: `width:${p * 100}%` })))), rangee(1)),
      el("div", { class: "filtres", style: "margin-top:14px" }, liste([["", "Toutes les cartes"], ...G.cartes.map((c, i) => [i, c])], decks.carte, (v) => { decks.carte = v; dessiner(); }, "Carte"),
        el("button", { type: "button", onclick: () => { decks.gears[decks.actif] = []; mettre(decks.actif, VIDE); } }, "Vider"), el("button", { type: "button", onclick: () => mettre(decks.actif, noms.map((_, i) => [Math.random(), i]).sort((x, y) => x[0] - y[0]).slice(0, 6).map((x) => x[1])) }, "Au hasard"),
        el("button", { type: "button", onclick: () => { decks.camps.reverse(); decks.gears.reverse(); dessiner(); } }, "Échanger les camps")),
      el("div", { class: "reserve-deck" + (decks.actif ? " rouge" : ""), "aria-label": "Unités" }, noms.map((nom, u) => el("button", { type: "button", class: "carte-u", "aria-pressed": deck.includes(u), disabled: !deck.includes(u) && plein, onclick: () => poser(decks.actif, u) }, portrait(nom, ""), el("span", {}, nom)))));

    // --- Quoi changer : ce qui va avec CE deck, ou seulement le plus fort
    const chancesDe = (d, g = ga) => outils.estimer(outils.force(d, b, g, gb), d, b), idees = [];
    const essayer = (reste, v, u) => { const d = [...reste, u], q = chancesDe(d); idees.push({ v, u, q, accord: outils.accord(reste, u, ga, b) - (v === null ? 0 : outils.accord(reste, v, ga, b)) }); };
    noms.forEach((_, u) => { if (a.includes(u)) return; if (a.length < 6) essayer(a, null, u); else a.forEach((v) => essayer(a.filter((x) => x !== v), v, u)); });
    const parDeck = decks.conseil === "deck", vues = new Set();
    const utiles = idees.filter((i) => a.length < 6 || i.q > p + 0.002).sort((x, y) => (parDeck ? y.accord - x.accord : y.q - x.q)).filter((i) => (vues.has(i.u) ? false : vues.add(i.u))).filter((i) => !parDeck || i.accord > 0).slice(0, 6);
    // Pourquoi cette idée : ce que la nouvelle apporte (son rôle d'abord, s'il manque), sinon ce que l'ancienne gênait.
    const pourquoi = ({ v, u }) => {
      const reste = a.filter((x) => x !== v), r = m.roles[u], n = outils.compter(reste)[r], role = G.roles[r].toLowerCase(), l = [], plusForte = (x) => x.reduce((p, q) => (q[0] > p[0] ? q : p), [0, ""]);
      const manque = (v === null || m.roles[v] !== r) && outils.role(r, n + 1) - outils.role(r, n) > 0.03 ? (n ? `un ${role} de plus` : `apporte le ${role} qui manque`) : "";
      reste.forEach((x) => l.push([m.duos[u][x], `s'entend avec ${noms[x]}`]));
      ga.forEach((g) => l.push([m.porteurs[u][g] - moyenne(m.porteurs[u]), `porte bien ${NOM_GEAR(G.gears[g])}`]));
      b.forEach((x) => l.push([m.duels[u][x], `forte contre ${noms[x]}`]));
      const [bien, texte] = plusForte(l), [mal, gene] = v === null ? [0, ""] : plusForte(reste.map((x) => [-m.duos[v][x], `${noms[v]} gênait ${noms[x]}`]));
      return [manque, bien > 0.02 ? texte : "", !manque && bien <= 0.02 && mal > 0.02 ? gene : ""].filter(Boolean).join(", ") || (outils.propre(u) > outils.moyenneUnite ? "solide presque partout" : "");
    };
    const blocIdees = bloc(a.length < 6 ? "Quoi ajouter ?" : "Quoi changer ?", parDeck ? "Les unités qui vont avec ton deck : ententes, équilibre des rôles, Gears et adversaires. Leur force propre ne compte pas dans le classement." : "Les unités qui donnent le plus de chances, quel que soit ton style.",
      el("div", { class: "filtres" }, choix([["deck", "Pour ce deck"], ["force", "Les plus fortes"]], decks.conseil, (v) => { decks.conseil = v; dessiner(); }, "Classer les idées")),
      utiles.length ? utiles.map((i) => el("button", { type: "button", class: "echange", "aria-label": i.v === null ? `Ajouter ${noms[i.u]}` : `Remplacer ${noms[i.v]} par ${noms[i.u]}`, onclick: () => (i.v === null ? poser(0, i.u) : mettre(0, ca.map((x) => (x === i.v ? i.u : x)))) }, i.v === null ? null : [vignette(i.v), icone("b-suite")], vignette(i.u), el("span", {}, el("strong", {}, noms[i.u]), el("small", {}, pourquoi(i))), el("b", {}, pourcent(i.q)))) : el("p", {}, "Aucun échange n'améliore ce deck."));

    const phrases = a.length ? conseils(outils, a) : [];
    const blocEquilibre = a.length ? bloc("L'équilibre du deck", "Comparé à un deck moyen.", el("p", {}, a.map((u) => el("span", { "data-aide": `${noms[u]}\n${G.roles[m.roles[u]]}` }, portrait(noms[u])))), bilan(a), a.length === 6 ? (phrases.length ? el("ul", { class: "conseils" }, phrases) : el("p", {}, "Les rôles sont bien répartis.")) : null) : null;

    // --- Ce qui pèse : ce que chaque unité, duo ou duel change aux chances
    const enPoints = (v) => v * p * (1 - p), detail = [];
    const lignesUnites = a.map((u) => [u, outils.propre(u) - outils.moyenneUnite + outils.contre(u, b)]).sort((x, y) => y[1] - x[1]);
    a.forEach((u, i) => a.slice(i + 1).forEach((v) => detail.push([[vignette(u), vignette(v)], "ensemble", m.duos[u][v]])));
    a.forEach((u) => b.forEach((v) => { if (u !== v) detail.push([[vignette(u), vignette(v)], "face à face", m.duels[u][v]]); }));
    a.forEach((u) => ga.forEach((g) => detail.push([[vignette(u), portraitGear(g)], "le porte", m.porteurs[u][g] - moyenne(m.porteurs[u])])));
    detail.sort((x, y) => Math.abs(y[2]) - Math.abs(x[2]));
    const max = Math.max(0.05, ...lignesUnites.map((x) => Math.abs(enPoints(x[1]))));
    const blocUnites = a.length ? bloc("Tes unités", "Ce que chacune change à tes chances, par rapport à une unité moyenne, en points.", lignesUnites.map(([u, v]) => ligneEcart(lienUnite(noms[u]), enPoints(v), max))) : null;
    const blocDetail = detail.length ? bloc("Les relations qui comptent", "Tes duos, tes duels contre le deck d'en face, et qui porte bien tes Gears.", detail.slice(0, 9).map(([images, texte, v]) => el("div", { class: "ligne-barre" }, el("span", { class: "unite-lien" }, images, texte), barreEcart(enPoints(v), 0.05), el("span", {}, points(enPoints(v)))))) : null;
    const trouves = meilleursDecks(m, outils, a.length < 6 ? a : [], b, noms.map((_, u) => u), G.gears.map((_, g) => g), ga, 8);
    const blocDecks = bloc(a.length && a.length < 6 ? "Les meilleurs decks avec ces unités" : "Les meilleurs decks", `Parmi les ${nombre(trouves.total)} possibles${b.length ? ", contre celui d'en face" : ""}${decks.carte === "" ? "" : ", sur cette carte"}, assez différents entre eux. Les premiers doivent aussi un peu à la chance. Clique pour en prendre un.`, trouves.decks.map((d) => ligneDeck(d, chancesDe(d.deck, d.gears))));
    const juge = m.bilan;
    const blocFiable = bloc("Est-ce fiable ?", `Sur ${nombre(juge.n)} matchs mis de côté, l'estimation trouve le bon gagnant ${pourcent(juge.juste)} du temps, avec les deux decks, les Gears et la carte. Le reste dépend des cartes tirées et du jeu.`,
      courbes({ titreX: "L'estimation annonce", titreY: "Vraiment gagné", lireX: (v) => pourcent(v), lireY: (v) => pourcent(v), mini: 0, maxi: 1, diagonale: true, points: true, hauteur: 220, series: [{ nom: "Gagnés", couleur: COULEURS[0], valeurs: juge.confiance.map(([x, y, n]) => ({ x, y, aide: `(${nombre(n)} matchs)` })) }] }));
    bas.replaceChildren(colonnes(...[blocIdees, blocEquilibre, blocDecks, blocUnites, blocDetail, blocFiable].filter(Boolean)));
  }
  const ligneDeck = (d, q) => el("button", { type: "button", class: "echange deck", "aria-label": `Prendre ce deck : ${d.deck.map((u) => noms[u]).join(", ")}, avec ${d.gears.map((g) => NOM_GEAR(G.gears[g])).join(" et ")}`, onclick: () => { decks.gears[0] = [...d.gears]; decks.camps[0] = [...d.deck]; decks.vue = "composer"; choisirVue(); scrollTo(0, 0); } }, el("span", { class: "images" }, d.deck.map((u) => vignette(u)), el("i"), d.gears.map(portraitGear)), el("b", {}, pourcent(q)));

  // --- Mes cartes : ce que tu as, et les meilleurs decks avec
  function mesDecks() {
    history.replaceState(null, "", "#decks/mes-cartes");
    const zone = el("div"), basculer = (l, cle) => { const i = l.indexOf(cle); if (i < 0) l.push(cle); else l.splice(i, 1); garderMesCartes(); montrer(); };
    const montrer = () => {
      const outils = modele(m), us = mesCartes.unites.map(numero).filter((u) => u >= 0), gs = mesCartes.gears.map((g) => G.gears.indexOf(g)).filter((g) => g >= 0);
      const grille = (cles, l, image, nom) => el("div", { class: "reserve-deck" }, cles.map((cle) => el("button", { type: "button", class: "carte-u a-cocher", "aria-pressed": l.includes(cle), onclick: () => basculer(l, cle) }, image(cle), el("span", {}, nom(cle)))));
      const tout = (l, cles) => el("div", { class: "filtres" }, el("button", { type: "button", onclick: () => { l.splice(0, l.length, ...cles); garderMesCartes(); montrer(); } }, "Tout"), el("button", { type: "button", onclick: () => { l.length = 0; garderMesCartes(); montrer(); } }, "Aucun"));
      let suite = el("p", { class: "note" }, `Coche au moins 6 unités${gs.length < 2 ? " et 2 Gears" : ""} : il t'en manque ${Math.max(0, 6 - us.length)}.`);
      if (us.length >= 6) {
        const r = meilleursDecks(m, outils, [], [], us, gs, [], 8);
        const manque = noms.map((_, u) => u).filter((u) => !us.includes(u)).map((u) => { const d = meilleursDecks(m, outils, [], [], [...us.slice().sort((x, y) => outils.propre(y) - outils.propre(x)).slice(0, 11), u], gs, [], 1).decks[0]; return [outils.estimer(outils.force(d.deck, [], d.gears), d.deck, []), u]; }).sort((x, y) => y[0] - x[0]);
        const actuel = outils.estimer(outils.force(r.decks[0].deck, [], r.decks[0].gears), r.decks[0].deck, []);
        suite = colonnes(bloc("Tes meilleurs decks", `Parmi les ${nombre(r.total)} que tu peux faire, contre un deck au hasard. Clique pour en prendre un et l'ajuster.`, r.decks.map((d) => ligneDeck(d, outils.estimer(outils.force(d.deck, [], d.gears), d.deck, [])))),
          manque.some(([q]) => q > actuel + 0.002) ? bloc("Quoi débloquer ensuite ?", "Les unités qui amélioreraient le plus ton meilleur deck.", manque.filter(([q]) => q > actuel + 0.002).slice(0, 5).map(([q, u]) => ligneEcart(lienUnite(noms[u]), Math.max(0, q - actuel), 0.1))) : null);
      }
      zone.replaceChildren(el("h2", {}, `Tes unités (${us.length} sur 24)`), tout(mesCartes.unites, noms), grille(noms, mesCartes.unites, (n) => portrait(n, ""), (n) => n),
        el("h2", {}, `Tes Gears (${gs.length} sur 11)`), tout(mesCartes.gears, G.gears), grille(G.gears, mesCartes.gears, (g) => imageGear(g, ""), NOM_GEAR), suite);
    };
    montrer();
    return [el("p", { class: "aide" }, "Coche ce que tu as débloqué dans le jeu. C'est gardé dans ton navigateur, sur cet appareil seulement."), zone];
  }
  function choisirVue() {
    const composer = decks.vue === "composer";
    page.replaceChildren(...[el("div", { class: "filtres" }, choix([["composer", "Composer un deck"], ["mes-cartes", "Mes cartes"]], decks.vue, (v) => { decks.vue = v; choisirVue(); }, "Partie")), composer ? [haut, bas] : mesDecks()].flat());
    if (composer) dessiner();
  }
  choisirVue();
  return [titre("Decks", "Compose un deck et vois ses chances, si Kregg jouait les deux camps. Clique sur un camp pour le remplir."), page];
};
