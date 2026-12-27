// La page « Decks » : compose un deck, estime ses chances, trouve quoi changer, les meilleurs decks avec tes cartes, et les départs.
// Tout est compté en « forces » qu'on additionne (voir ia/modele.py), puis transformées en chances de gagner.
const PLACES = [0, 1, 2, 3, 4, 5], VIDE = [null, null, null, null, null, null];
const decks = { camps: null, gears: [[], []], carte: "", actif: 0, conseil: "deck", vue: "composer" };
const pleines = (deck) => deck.filter((u) => u !== null);

PAGES.decks = async (...lien) => {
  const [m, unites] = await Promise.all([charger("decks.json"), charger("unites.json")]), noms = G.noms, numero = (n) => noms.indexOf(n);
  const lire = (texte) => { const l = (texte || "").split(",").map(numero).slice(0, 6).map((i, k, t) => (i < 0 || t.indexOf(i) !== k ? null : i)); return PLACES.map((i) => l[i] ?? null); };
  if (["mes-cartes", "departs"].includes(lien[0])) decks.vue = lien[0];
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
    const outils = modele(m, decks.carte === "" ? null : +decks.carte), [ca, cb] = decks.camps, a = pleines(ca), b = pleines(cb), [ga, gb] = decks.gears, z = outils.force(a, b, ga, gb), p = outils.estimer(z, a, b);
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
    const { liste: officiels } = D.officiel.decks, camp = decks.actif;
    const blocMeta = bloc("Les decks du moment", `Les cinq decks de l'affiche « ${D.officiel.decks.titre} », du mieux au moins bien noté. À droite : leurs chances contre un deck au hasard, d'après Kregg. Clique pour en mettre un ${camp ? "en face" : "dans ton deck"} : le camp se choisit en haut.`,
      officiels.map((o) => { const d = { deck: o.unites.map(numero), gears: o.gears.map((g) => G.gears.indexOf(g)) }; return ligneDeck(d, outils.estimer(outils.force(d.deck, [], d.gears), d.deck, []), camp, o.note); }));
    const juge = m.bilan;
    const blocFiable = bloc("Est-ce fiable ?", `Sur ${nombre(juge.n)} matchs mis de côté, l'estimation trouve le bon gagnant ${pourcent(juge.juste)} du temps, avec les deux decks, les Gears et la carte. Le reste dépend des cartes tirées et du jeu.`,
      courbes({ titreX: "L'estimation annonce", titreY: "Vraiment gagné", lireX: (v) => pourcent(v), lireY: (v) => pourcent(v), mini: 0, maxi: 1, diagonale: true, points: true, hauteur: 220, series: [{ nom: "Gagnés", couleur: COULEURS[0], valeurs: juge.confiance.map(([x, y, n]) => ({ x, y, aide: `(${nombre(n)} matchs)` })) }] }));
    bas.replaceChildren(colonnes(...[blocIdees, blocEquilibre, blocMeta, blocDecks, blocUnites, blocDetail, blocFiable].filter(Boolean)));
  }
  const ligneDeck = (d, q, camp = 0, note = null) => el("button", { type: "button", class: "echange deck", "aria-label": `Prendre ce deck : ${d.deck.map((u) => noms[u]).join(", ")}, avec ${d.gears.map((g) => NOM_GEAR(G.gears[g])).join(" et ")}`, onclick: () => { decks.gears[camp] = [...d.gears]; decks.camps[camp] = [...d.deck]; decks.vue = "composer"; choisirVue(); scrollTo(0, 0); } }, el("span", { class: "images" }, d.deck.map((u) => vignette(u)), el("i"), d.gears.map(portraitGear)), note && el("small", { "data-aide": "Tricky Rating\nLa note de l'affiche. Elle ne dit pas comment elle est calculée." }, `note ${virgule(note)}`), el("b", {}, pourcent(q)));

  // --- Mes cartes : ce que tu as, et les meilleurs decks avec
  function mesDecks() {
    history.replaceState(null, "", "#decks/mes-cartes");
    const zone = el("div"), basculer = (l, cle) => { const i = l.indexOf(cle); if (i < 0) l.push(cle); else l.splice(i, 1); garderMesCartes(); montrer(); };
    const montrer = () => {
      const outils = modele(m, decks.carte === "" ? null : +decks.carte), us = mesCartes.unites.map(numero).filter((u) => u >= 0), gs = mesCartes.gears.map((g) => G.gears.indexOf(g)).filter((g) => g >= 0);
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
  async function choisirVue() {
    const composer = decks.vue === "composer", partie = composer ? [haut, bas] : decks.vue === "departs" ? await pageDeparts() : mesDecks();
    if (decks.vue === "departs") history.replaceState(null, "", "#decks/departs");
    page.replaceChildren(...[el("div", { class: "filtres" }, choix([["composer", "Composer un deck"], ["mes-cartes", "Mes cartes"], ["departs", "Départs"]], decks.vue, (v) => { decks.vue = v; choisirVue(); }, "Partie")), partie].flat(9).filter(Boolean));
    if (composer) dessiner();
  }
  await choisirVue();
  return [titre("Decks", "Compose un deck et vois ses chances, trouve les meilleurs avec tes cartes, et choisis tes deux unités de départ. Tout est compté comme si Kregg jouait les deux camps."), page];
};
