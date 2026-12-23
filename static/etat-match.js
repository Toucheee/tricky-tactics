// Le simulateur : l'état d'un match (decks, cœurs, énergie, cartes en main) et l'analyse de Kregg, en direct.
// La recherche est dans analyse.js. Ici, on lui décrit la position, puis on montre ses idées.

// ---------------------------------------------------------------- La position, en nombres
const position = {
  vide: () => ({ decks: [null, null], coeurs: [3, 3], energie: 0, relances: 0, main: [null, null, null], ferme: false }),

  // N'accepte qu'un état correct (il peut venir d'un lien). energie et relances : l'écart avec ce qui est calculé.
  verifier(m, K) {
    const v = this.vide(), connus = (l, tous, n) => (Array.isArray(l) ? l.filter((x, i) => tous.includes(x) && l.indexOf(x) === i).slice(0, n) : []);
    if (!m || !K) return v;
    v.decks = [0, 1].map((c) => { const d = m.decks?.[c], unites = connus(d?.unites, K.noms, 6), gears = connus(d?.gears, K.cles_gears, 2); return unites.length || gears.length ? { unites, gears } : null; });
    v.coeurs = [0, 1].map((c) => ([0, 1, 2, 3].includes(m.coeurs?.[c]) ? m.coeurs[c] : 3));
    if (!v.coeurs[0] && !v.coeurs[1]) v.coeurs = [3, 3];
    for (const cle of ["energie", "relances"]) if (Number.isInteger(m[cle]) && Math.abs(m[cle]) < 60) v[cle] = m[cle];
    v.main = [0, 1, 2].map((i) => (v.decks[0]?.unites.includes(m.main?.[i]) ? m.main[i] : null));
    v.ferme = Boolean(m.ferme);
    return v;
  },
  // Dans l'adresse de la page : =cœurs.énergie.relances.main.ton deck.son deck.ferme, une lettre par carte.
  ecrire(m, K) {
    const lettre = (l, x) => { const i = l.indexOf(x); return i < 0 ? "_" : i.toString(36); };
    const deck = (d) => (d ? d.unites.map((x) => lettre(K.noms, x)).join("") + "-" + d.gears.map((x) => lettre(K.cles_gears, x)).join("") : "");
    return "=" + [m.coeurs.join(""), m.energie, m.relances, m.main.map((x) => lettre(K.noms, x)).join(""), deck(m.decks[0]), deck(m.decks[1]), Number(m.ferme)].join(".");
  },
  lire(texte, K) {
    if (!K) return null;
    const [coeurs, energie, relances, main, ...reste] = texte.slice(1).split("."), nom = (l, c) => l[parseInt(c, 36)] ?? null;
    const deck = (t) => { const [u, g] = (t || "").split("-"); return u ? { unites: [...u].map((c) => nom(K.noms, c)), gears: [...(g || "")].map((c) => nom(K.cles_gears, c)) } : null; };
    return this.verifier({ coeurs: [...coeurs].map(Number), energie: Number(energie), relances: Number(relances), main: [...(main || "")].map((c) => nom(K.noms, c)), decks: [deck(reste[0]), deck(reste[1])], ferme: reste[2] === "1" }, K);
  },

  manche: (m) => 1 + (3 - m.coeurs[0]) + (3 - m.coeurs[1]) - Number(m.coeurs.includes(0)),       // match fini : la dernière manche jouée
  fini: (m) => (m.coeurs[0] === 0 ? "Match perdu." : m.coeurs[1] === 0 ? "Match gagné !" : ""),
  // Tout ce qu'il a reçu depuis le début, moins ce que coûte son équipe (comme vue_adverse dans match.py).
  energie(m, camp, equipes, cout) {
    const recu = 7 * this.manche(m) + 3 - m.coeurs[camp], pose = equipes.filter((e) => e.camp === camp).reduce((s, e) => s + cout(e), 0);
    return recu - pose + (camp ? 0 : m.energie);
  },
  relances(m) { return Math.max(0, 3 + 2 * (this.manche(m) - 1) + m.relances); },
  // Le combat est fini : le perdant perd un cœur, chacun reçoit son énergie et ses relances (comme finir_manche dans match.py).
  // L'énergie et les relances se recalculent depuis les cœurs. Les cartes qui restent en main sont gardées.
  finirManche(e, gagne) {
    e.match.coeurs[gagne ? 1 : 0]--;
    e.match.ferme = false;
    this.bloquer(e);
  },
  // Une nouvelle manche commence : les unités déjà là, et leurs Gears, ne bougent plus.
  bloquer(e) { for (const u of e.equipes) u.neuve = u.gearNeuf = false; },
  depart: (m, nom) => Boolean(m.decks[0]?.unites.slice(0, 2).includes(nom)),
  // Seule une unité arrivée dans la manche peut encore bouger. Sans deck, on cherche un placement : tout bouge.
  mobile(m, e) { return !m.decks[0] || Boolean(e.neuve) || this.manche(m) === 1; },

  // Ce que Kregg reçoit (voir « situation » dans ia/reflexion.py), ou { attente : ce qui manque }.
  preparer({ carte, equipes, match: m }, K, cout, bloques) {
    const [miens, siens] = [0, 1].map((c) => equipes.filter((e) => e.camp === c)), complet = (d) => d && d.unites.length === 6 && d.gears.length === 2;
    if (m.decks[0] && this.fini(m)) return { attente: this.fini(m) };
    if (!miens.length) return { attente: "Pose ton équipe en bas, ou charge un deck." };
    if (!m.decks[0] && !siens.length) return { attente: "Pose une équipe en haut, ou charge ton deck." };
    if (m.decks[0] && !complet(m.decks[0])) return { attente: "Ton deck n'est pas complet : 6 unités et 2 Gears." };
    const mode = !m.decks[0] ? 3 : m.ferme ? 2 : complet(m.decks[1]) ? 1 : 0;
    if (mode === 2 && !siens.length) return { attente: "Pose en haut son équipe définitive." };
    const decks = [];
    for (const [camp, l] of [miens, siens].entries()) {
      const qui = camp ? "Son équipe" : "Ton équipe", unites = l.map((e) => e.nom), gears = l.map((e) => e.gear).filter(Boolean);
      if (new Set(unites).size < unites.length) return { attente: `${qui} a deux fois la même unité : impossible dans un match.` };
      if (new Set(gears).size < gears.length) return { attente: `${qui} a deux fois le même Gear : impossible dans un match.` };
      const impose = camp ? mode === 1 && m.decks[1] : m.decks[0];
      if (impose) {
        const intrus = unites.find((nom) => !impose.unites.includes(nom)) || gears.find((g) => !impose.gears.includes(g));
        if (intrus) return { attente: `${K.noms.includes(intrus) ? intrus : "Un Gear posé"} n'est pas dans ${camp ? "son" : "ton"} deck.` };
        decks.push(impose);
        continue;
      }
      if (unites.length > 6) return { attente: `${qui} a plus de 6 unités : impossible dans un match.` };
      if (gears.length > 2) return { attente: `${qui} a plus de 2 Gears : impossible dans un match.` };
      decks.push({ unites: [...unites, ...K.noms.filter((nom) => !unites.includes(nom))].slice(0, 6), gears });
    }
    const manche = this.manche(m), energie = m.decks[0] ? this.energie(m, 0, equipes, cout) : 0;
    if (energie < 0) return { attente: `Ton équipe coûte ${-energie} de plus que l'énergie reçue. Corrige l'énergie, les cœurs ou l'équipe.` };
    const equipe = (l, deck, camp) => [l.length, ...l.flatMap((e) => {
      const [x, y] = camp ? [4 - e.x, 7 - e.y] : [e.x, e.y], bouge = camp ? manche === 1 : this.mobile(m, e);
      return [deck.unites.indexOf(e.nom), (y - 4) * 5 + x, e.tiers.reduce((s, t) => s + 2 ** t, 0), e.gear ? deck.gears.indexOf(e.gear) + 1 : 0,
        Number(bouge), Number(deck.unites.indexOf(e.nom) < 2), Number(Boolean(e.gear) && (bouge || Boolean(e.gearNeuf)))];
    })];
    const resultats = [...Array(3 - m.coeurs[0]).fill(1), ...Array(3 - m.coeurs[1]).fill(0)];
    const situation = [manche, manche - 1, ...[...resultats, 0, 0, 0, 0, 0].slice(0, 5), m.coeurs[0], energie, m.decks[0] ? this.relances(m) : 0,
      ...m.main.map((nom) => (nom && m.decks[0] ? decks[0].unites.indexOf(nom) : 255)), ...equipe(miens, decks[0], 0), m.coeurs[1], ...equipe(siens, decks[1], 1)];
    const numeros = (d) => [...d.unites.map((nom) => K.noms.indexOf(nom)), ...[0, 1].map((i) => K.cles_gears.indexOf(d.gears[i]) + 1)];
    return { mode, deck: decks[0], carte: carte.join(""), toi: numeros(decks[0]), kregg: numeros(decks[1]), bloques: m.decks[0] ? bloques(decks[0].unites) : Array(6).fill(0), situation };
  },

  // Ce qui change, en phrases courtes : les achats, puis les cases, puis les Gears.
  phrases(avant, apres, nomGear) {
    const achats = [], cases = [], gears = [];
    for (const u of apres) {
      const a = avant.find((v) => v.nom === u.nom), neufs = u.tiers.filter((t) => !a?.tiers.includes(t)).map((t) => "T" + t).join(" et ");
      if (!a) achats.push(`poser ${u.nom}${neufs && " avec " + neufs} en ${nomCase(u.x, u.y)}`);
      else if (neufs) achats.push(`${neufs} pour ${u.nom}`);
      if (a && (a.x !== u.x || a.y !== u.y)) cases.push(`${u.nom} de ${nomCase(a.x, a.y)} à ${nomCase(u.x, u.y)}`);
      if (u.gear && a?.gear !== u.gear) gears.push(`${nomGear(u.gear)} sur ${u.nom}`);
      if (a?.gear && a.gear !== u.gear && !apres.some((v) => v.gear === a.gear)) gears.push(`garder ${nomGear(a.gear)} pour plus tard`);
    }
    const ventes = avant.filter((a) => !apres.some((v) => v.nom === a.nom)).map((a) => `revendre ${a.nom}`);
    return [...ventes, ...achats, ...cases, ...gears];
  },
  // Un joueur de Rust redevient une équipe du plateau et des cartes en main.
  traduire(joueur, deck) {
    return { energie: joueur.energie, main: joueur.main.map((i) => deck.unites[i] ?? null),
      equipe: joueur.unites.map((e) => ({ nom: deck.unites[e.nom], camp: 0, x: e.case % 5, y: 4 + Math.floor(e.case / 5), tiers: e.tiers, gear: deck.gears[e.gear - 1] ?? null, neuve: e.neuve, gearNeuf: Boolean(e.gear) && e.gear_neuf })) };
  },
};

// ---------------------------------------------------------------- Le panneau de la page
// S : ce que le simulateur prête (son état, « changer », l'aperçu sur le plateau...). Rend ce que le simulateur appelle.
function panneauDuMatch(PAGE, S) {
  const K = PAGE.kregg, el = (id) => document.getElementById(id), COUPS = 5;
  const creer = (balise, options = {}, ...contenu) => { const e = Object.assign(document.createElement(balise), options); e.append(...contenu); return e; };
  const dessin = (nom) => { const s = creer("span"); s.innerHTML = `<svg class="ico" aria-hidden="true"><use href="#b-${nom}"/></svg>`; return s.firstChild; };
  const bouton = (cle, nom, contenu, action, options = {}) => { const { choisi, unite, camp, place, ...reste } = options, b = creer("button", { type: "button", title: nom, onclick: action, ...reste }, ...contenu); b.dataset.cle = cle; if (unite) Object.assign(b.dataset, { unite, camp, ...(place === undefined ? {} : { place }) }); b.setAttribute("aria-label", nom); if (choisi !== undefined) b.setAttribute("aria-pressed", String(choisi)); return b; };
  const visage = (nom) => (PAGE.unites[nom].image ? creer("img", { src: PAGE.unites[nom].image, alt: "" }) : creer("b", {}, nom.split(" ").map((m) => m[0]).join("")));
  const gear = (g) => creer("img", { src: PAGE.gears[g].image, alt: "" });
  const lireLocal = (cle) => { try { return JSON.parse(localStorage.getItem(cle)); } catch { return null; } };
  const pour100 = (v) => Math.round(v * 100) + " %", QUI = ["toi", "adverse"];

  // ---------------------------------------------------------------- Decks, cœurs, énergie, main
  let compose = null;          // le camp dont on compose le deck, ou null
  const decksGardes = () => {
    const l = Array.isArray(lireLocal("mes-decks")) ? lireLocal("mes-decks") : [], propre = (d) => position.verifier({ decks: [d, null] }, K).decks[0];
    const bons = l.map((d) => ({ nom: String(d?.nom || "Deck"), deck: propre(d) })), dernier = lireLocal("avant-match");
    if (dernier) bons.push({ nom: "Dernier deck joué", deck: propre(dernier) });
    return bons.filter((d) => d.deck?.unites.length === 6 && d.deck.gears.length === 2);
  };

  // Met un deck. Les unités posées qui n'en font pas partie s'en vont, et les deux de départ arrivent.
  function mettreDeck(camp, deck) {
    S.changer((e) => {
      const m = e.match;
      m.decks[camp] = deck && { unites: [...deck.unites], gears: [...deck.gears] };
      if (!camp) { m.main = [null, null, null]; m.energie = m.relances = 0; }
      if (deck) ajuster(e, camp);
    });
  }
  function ajuster(e, camp) {
    const deck = e.match.decks[camp];
    e.equipes = e.equipes.filter((u, i, l) => u.camp !== camp || (deck.unites.includes(u.nom) && l.findIndex((v) => v.camp === camp && v.nom === u.nom) === i));
    for (const u of e.equipes) if (u.camp === camp && u.gear && !deck.gears.includes(u.gear)) u.gear = null;
    for (const nom of deck.unites.slice(0, 2)) if (!e.equipes.some((u) => u.camp === camp && u.nom === nom)) S.poserAuFond(e, camp, nom);
  }
  // Le début d'un match : seulement les unités de départ.
  function debutDeMatch(e) {
    e.equipes = [];
    Object.assign(e.match, { coeurs: [3, 3], energie: 0, relances: 0, main: [null, null, null], ferme: false });
    for (const camp of [0, 1]) if (e.match.decks[camp]) ajuster(e, camp);
  }

  function ligneDeck(camp) {
    const { match: m, equipes } = S.etat(), deck = m.decks[camp], gardes = decksGardes(), pareil = (d) => deck && d.unites.join() === deck.unites.join() && [...d.gears].sort().join() === [...deck.gears].sort().join();
    const choisi = gardes.findIndex((d) => pareil(d.deck)), choix = creer("select", { className: "choix-deck" },
      creer("option", { value: "" }, camp ? "Deck inconnu" : "Sans deck"), ...gardes.map((d, i) => creer("option", { value: i, selected: i === choisi }, d.nom)),
      creer("option", { value: "composer", selected: Boolean(deck) && choisi < 0 }, "Composer..."));
    choix.setAttribute("aria-label", camp ? "Le deck de l'adversaire" : "Ton deck");
    choix.dataset.cle = "deck" + camp;
    choix.onchange = () => {
      compose = choix.value === "composer" ? camp : null;
      if (choix.value !== "composer") return mettreDeck(camp, choix.value === "" ? null : gardes[choix.value].deck);
      const l = equipes.filter((e) => e.camp === camp);       // on part de ce qui est déjà posé
      if (deck) montrerMatch();
      else S.changer((e) => { e.match.decks[camp] = { unites: [...new Set(l.map((u) => u.nom))].slice(0, 6), gears: [...new Set(l.map((u) => u.gear).filter(Boolean))].slice(0, 2) }; });
    };
    const e = creer("div", { className: "ligne-match " + QUI[camp] }, creer("b", {}, camp ? "Lui" : "Toi"), choix);
    if (deck) e.append(bouton("compose" + camp, compose === camp ? "Fermer le deck" : "Changer les cartes du deck", [dessin(compose === camp ? "croix" : "livre")], () => { compose = compose === camp ? null : camp; montrerMatch(); }, { className: "bouton-ico" }));
    if (m.decks[0]) e.append(creer("span", { className: "coeurs" }, ...[1, 2, 3].map((n) => bouton(`coeur${camp}${n}`, `${n} cœur${n > 1 ? "s" : ""}`, ["♥"], () => S.changer((x) => { const avant = position.manche(x.match); x.match.coeurs[camp] = n; x.match.energie = x.match.relances = 0; if (position.manche(x.match) !== avant) position.bloquer(x); }), { className: n > m.coeurs[camp] ? "perdu-coeur" : "" }))));
    return e;
  }

  // Met l'unité numéro i de ton deck dans la première place libre de ta main.
  function mettreEnMain(i) {
    const m = S.etat().match, nom = m.decks[0]?.unites[i], place = m.main.indexOf(null);
    if (nom && place >= 0) S.changer((e) => { e.match.main[place] = nom; });
  }

  function cartesDuDeck(camp) {
    const { match: m, equipes } = S.etat(), deck = m.decks[camp];
    if (!deck) return [];
    const posee = (nom) => equipes.some((e) => e.camp === camp && e.nom === nom), place = m.main.indexOf(null);
    const bande = creer("div", { className: "bande-deck" }, ...deck.unites.map((nom, i) => bouton(`u${camp}${nom}`, camp ? `${nom} : clique ou glisse pour la poser` : place < 0 ? `${nom} : ta main est pleine` : `${nom} : clique (ou touche ${i + 1}) pour la mettre dans ta main, glisse pour la poser`, [visage(nom), ...(camp ? [] : [creer("span", { className: "touche" }, String(i + 1))])],
      () => (camp ? S.armer(nom, null) : mettreEnMain(i)), { className: (i < 2 ? "depart " : "") + (posee(nom) ? "posee" : ""), unite: nom, camp })),
      ...deck.gears.map((g) => creer("span", { className: "gear-bande", title: PAGE.gears[g].nom }, gear(g))));
    if (compose !== camp) return [bande];
    const basculer = (cle, x, max) => S.changer((e) => {
      const l = e.match.decks[camp][cle];
      if (l.includes(x)) l.splice(l.indexOf(x), 1); else if (l.length < max) l.push(x);
      if (!camp) e.match.main = e.match.main.map((nom) => (l.includes(nom) ? nom : cle === "unites" ? null : nom));
      if (e.match.decks[camp].unites.length === 6 && cle === "unites") ajuster(e, camp);
    });
    return [bande, creer("div", { className: "compose" }, creer("p", { className: "aide" }, `${deck.unites.length} unités sur 6, ${deck.gears.length} Gears sur 2. Les deux premières unités sont celles du départ.`),
      creer("div", { className: "bande-deck" }, ...K.noms.map((nom) => bouton("cu" + nom, nom, [visage(nom)], () => basculer("unites", nom, 6), { choisi: deck.unites.includes(nom), disabled: deck.unites.length >= 6 && !deck.unites.includes(nom) }))),
      creer("div", { className: "bande-deck" }, ...K.cles_gears.map((g) => bouton("cg" + g, PAGE.gears[g].nom, [gear(g)], () => basculer("gears", g, 2), { choisi: deck.gears.includes(g), disabled: deck.gears.length >= 2 && !deck.gears.includes(g) }))))];
  }

  // Les améliorations que tu as débloquées : les mêmes que dans « Jouer contre Kregg » (tiers.js). Il n'en conseille pas d'autres.
  const reglage = { images: {}, tiers: {}, textes: {} };
  for (const [nom, f] of Object.entries(PAGE.unites)) {
    const t = [1, 2, 3].map((n) => f.capacites.find((c) => c.nom === "T" + n));
    reglage.images[nom] = f.image; reglage.tiers[nom] = t.map((c) => c?.image); reglage.textes[nom] = t.map((c) => (c?.texte || "").replace(/<[^>]*>/g, ""));
  }
  let tiersOuverts = false;
  function ameliorations(unites) {
    return tiers.boite({ qui: "toi", noms: unites, PAGE: reglage, ouverte: tiersOuverts, ouvrir: (v) => { tiersOuverts = v; }, change: analyser });
  }

  // Victoire ou défaite : on passe à la manche suivante. Au dernier cœur, le match est fini.
  function finDeManche() {
    const fini = position.fini(S.etat().match);
    const b = (gagne, nom, classe) => bouton("fin" + Number(gagne), `${nom} : passe à la manche suivante (cœurs, énergie, relances). Tes unités déjà là ne bougent plus.`, [nom], () => S.changer((e) => position.finirManche(e, gagne)), { className: classe, disabled: Boolean(fini) });
    return creer("div", { className: "ligne-match fin-manche" }, b(true, "Victoire", "gagnee"), b(false, "Défaite", "perdue"), creer("strong", {}, fini));
  }

  function relancer(m) { m.main = [null, null, null]; m.relances--; }

  function montrerMatch() {
    const { match: m, equipes, prete } = S.etat(), boite = el("etat-match"), actif = boite.contains(document.activeElement) && document.activeElement.dataset.cle;
    const compteur = (cle, nom, valeur) => creer("span", { className: "compteur" }, nom + " ", bouton(cle + "-", `${nom} : un de moins`, ["−"], () => S.changer((e) => { e.match[cle]--; }), { disabled: valeur <= 0 }), creer("b", { className: valeur < 0 ? "erreur" : "" }, String(valeur)),
      bouton(cle + "+", `${nom} : un de plus`, ["+"], () => S.changer((e) => { e.match[cle]++; })));
    const contenu = [creer("h2", {}, m.decks[0] ? `Match : manche ${position.manche(m)}` : "Match"), ligneDeck(1), ...cartesDuDeck(1)];
    if (m.decks[0]) {
      const reste = position.energie(m, 1, equipes, S.cout);
      contenu.push(creer("div", { className: "ligne-match" }, creer("span", { className: reste < 0 ? "erreur" : "aide" }, reste < 0 ? `Son équipe coûte ${-reste} de trop` : !equipes.some((e) => e.camp) ? "Pose en haut l'équipe de son dernier combat" : `Il lui reste ${reste} d'énergie`),
        bouton("ferme", "Coche si tu vois son équipe définitive. Sinon, Kregg imagine ce qu'il peut encore acheter.", ["Son équipe est définitive"], () => S.changer((e) => { e.match.ferme = !e.match.ferme; }), { className: "bascule", choisi: m.ferme })));
    }
    contenu.push(ligneDeck(0), ...cartesDuDeck(0));
    if (m.decks[0]) contenu.push(creer("div", { className: "ligne-match" }, compteur("energie", "Énergie", position.energie(m, 0, equipes, S.cout)), compteur("relances", "Relances", position.relances(m)),
      bouton("relancer", "Relancer : vide ta main et consomme une relance. Remets ensuite tes nouvelles cartes.", [dessin("relancer")], () => S.changer((e) => relancer(e.match)), { className: "bouton-ico", disabled: position.relances(m) <= 0 })),
      finDeManche(),
      creer("div", { className: "ligne-match main-match" }, creer("span", { className: "aide" }, "Main"), ...m.main.map((nom, i) => {
        if (!nom) return creer("span", { className: "carte-vide", title: "Clique sur une unité de ton deck pour la mettre ici" }, "?");
        const la = equipes.some((e) => e.camp === 0 && e.nom === nom);
        return creer("span", { className: "carte-main" }, bouton("main" + i, la ? `Améliorer ${nom} : clique ici, puis choisis T1, T2 ou T3` : `Poser ${nom} : clique ici, puis sur une case`, [visage(nom), creer("span", { className: "cout" }, String(PAGE.unites[nom].cout))], () => S.armer(nom, i), { choisi: prete === i, unite: nom, camp: 0, place: i }),
          bouton("oter" + i, `Enlever ${nom} de ta main`, ["×"], () => S.changer((e) => { e.match.main[i] = null; }), { className: "oter" }));
      })), ...(m.decks[0].unites.length ? [ameliorations(m.decks[0].unites)] : []));
    else contenu.push(creer("p", { className: "aide" }, "Avec ton deck, Kregg analyse aussi les achats et les relances. Sans deck, il cherche le meilleur placement."));
    boite.replaceChildren(...contenu);
    if (actif) boite.querySelector(`[data-cle="${CSS.escape(actif)}"]`)?.focus();
  }

  // ---------------------------------------------------------------- L'analyse
  const lireChoix = () => { try { return localStorage.getItem("tt-analyse") !== "non"; } catch { return true; } };
  let allume = lireChoix(), moteur = null, minuteur = 0, cle = "", demande = null, resultat = null, survol = -1, epingle = null, plans = [], souris = 0, reprise = 0;
  const copies = Math.max(1, Math.min(6, Math.floor((navigator.hardwareConcurrency || 4) / 2)));

  function ouvrir() {
    const ouvrier = new Worker(PAGE.static + "cerveau-match.js", { type: "module" }), attentes = {};
    let numero = 0;
    const casser = () => { for (const n of Object.keys(attentes)) { attentes[n].non(new Error("le calcul s'est arrêté")); delete attentes[n]; } };
    ouvrier.onerror = casser;
    ouvrier.onmessage = ({ data }) => { const { ok, non } = attentes[data.numero]; delete attentes[data.numero]; data.erreur ? non(new Error(data.erreur)) : ok(data.resultat); };
    return (genre, contenu = {}) => new Promise((ok, non) => { attentes[++numero] = { ok, non }; ouvrier.postMessage({ genre, numero, ...contenu }); });
  }

  // La position a peut-être changé : on recommence, un court instant après le dernier clic.
  function analyser() {
    const e = S.etat(), p = S.enCombat() ? { attente: "" } : position.preparer({ ...e, carte: S.lettres() }, K, S.cout, (unites) => tiers.bloques({ unites, tiers: tiers.duDeck("toi", unites) }));
    const nouvelle = JSON.stringify(p) + allume;
    if (nouvelle === cle) return;
    cle = nouvelle; demande = p; resultat = null; epingle = null; plans = [];
    clearTimeout(minuteur); clearTimeout(reprise);
    moteur?.arreter();
    apercevoir();
    // Sa première idée arrive presque tout de suite : en attendant, les anciennes restent à l'écran, grisées.
    const cherche = allume && !p.attente && p.situation && !document.hidden;
    el("analyse").classList.toggle("ancien", Boolean(cherche && moteur));
    if (!cherche || !moteur) montrerAnalyse();
    if (cherche) minuteur = setTimeout(lancer, 20);
  }
  function lancer() {
    moteur ??= analyse.preparer(K, [0, 1].map(() => Array.from({ length: copies }, ouvrir)), (r) => { resultat = r; montrerAnalyse(); });
    const { deck, attente, ...p } = demande;
    moteur.chercher(p);
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { clearTimeout(minuteur); moteur?.arreter(); } else if (resultat?.fini !== true) { cle = ""; analyser(); }
  });

  const lignes = el("coups-kregg"), rangs = Array.from({ length: COUPS }, (_, i) => {
    const voir = creer("button", { type: "button", className: "coup" }), jouer = bouton("jouer" + i, "Jouer ce coup sur le plateau", [dessin("suite")], () => jouerPlan(plans[i]), { className: "bouton-ico" });
    const li = creer("li", { hidden: true }, voir, jouer);
    voir.onclick = () => { if (!plans[i]) return; epingle = epingle === plans[i].cle ? null : plans[i].cle; survol = -1; apercevoir(); };
    li.onpointerenter = (e) => { if (e.pointerType === "mouse") { survol = i; apercevoir(); } };
    li.onpointermove = (e) => { if (e.pointerType === "mouse") souris = performance.now(); };
    li.onpointerleave = () => { survol = -1; souris = 0; apercevoir(); };
    lignes.append(li);
    return { li, voir, jouer };
  });
  function apercevoir() {
    const p = plans[survol] || plans.find((x) => x.cle === epingle), mieux = plans[0];
    rangs.forEach(({ voir }, i) => voir.setAttribute("aria-pressed", String(Boolean(epingle) && plans[i]?.cle === epingle)));
    S.apercevoir(p?.phrases.length ? p.equipe : null, !p && mieux?.phrases.length ? mieux.equipe : null);
  }
  function jouerPlan(p) {
    if (!p) return;
    S.changer((e) => {
      e.equipes = [...e.equipes.filter((u) => u.camp === 1), ...p.equipe.map((u) => ({ ...u, tiers: [...u.tiers] }))];
      if (!e.match.decks[0]) return;
      e.match.main = p.main;                                    // l'énergie se recalcule depuis l'équipe
      if (p.relance) relancer(e.match);
    });
  }

  const duel = (x) => {        // contre une équipe décidée d'avance : le résultat du combat
    if (x.manche > 0.75 || x.manche < 0.25) { const reste = Math.round(Math.min(1, Math.abs((x.chances * 2 - 1 - (x.manche - 0.5)) * 2)) * 100); return x.manche > 0.5 ? `Gagné, ${reste} % des PV` : `Perdu, ${reste} % des PV en face`; }
    return "Serré";
  };
  function montrerAnalyse() {
    const r = resultat, etat = el("etat-kregg"), seul = demande?.mode === 3, b = el("marche-kregg");
    b.replaceChildren(dessin(allume ? "pause" : "lire"));
    b.title = allume ? "Arrêter l'analyse" : "Analyser cette position";
    b.setAttribute("aria-label", b.title);
    const mieux = r?.lignes?.[0], barre = el("barre-kregg"), equipe = S.etat().equipes.filter((e) => e.camp === 0);
    barre.classList.toggle("vide", !mieux);
    if (mieux) barre.firstElementChild.style.height = mieux.chances * 100 + "%";
    barre.title = mieux ? (seul ? duel(mieux) : `Tes chances de gagner le match : ${pour100(mieux.chances)}`) : "";
    el("score-kregg").textContent = !mieux ? "" : seul ? duel(mieux) : pour100(mieux.chances);
    el("detail-kregg").textContent = !mieux ? "" : (seul ? "" : `de gagner le match au mieux${mieux.manche === null ? "" : `, ${pour100(mieux.manche)} cette manche`}. `) + `Sans rien changer : ${seul ? duel(r.actuel).toLowerCase() : pour100(r.actuel.chances)}.`;
    etat.className = r?.erreur ? "erreur" : "aide";
    etat.textContent = !allume ? "Analyse arrêtée." : demande?.attente ? demande.attente : r?.erreur ? "L'analyse a échoué : " + r.erreur.message : !r ? (moteur ? "Kregg regarde..." : "Kregg arrive...")
      : `${Math.floor(r.secondes)} s, ${r.combats.toLocaleString("fr-FR")} combats. ${r.fini ? "Terminé" : r.secondes < analyse.FIN ? "Recherche" : "Ajustements"}${!r.fini && r.stable ? ", coup stable" : ""}.`;
    el("analyse").classList.remove("ancien");
    // La souris bouge sur les coups : ils ne changent pas de place sous elle.
    clearTimeout(reprise);
    if (r && plans.length && performance.now() - souris < 700) { reprise = setTimeout(montrerAnalyse, 250); return; }
    const vus = new Set();
    plans = !r?.lignes ? [] : r.lignes.filter((x) => !seul || x.jugee).map((x) => ({ ...x, ...position.traduire(x.joueur, demande.deck), cle: Number(x.relance) + x.joueur.cle }))
      .map((x) => ({ ...x, phrases: position.phrases(equipe, x.equipe, (g) => PAGE.gears[g].nom) })).filter((x) => { const t = Number(x.relance) + x.phrases.join(); return !vus.has(t) && vus.add(t); }).slice(0, COUPS);
    rangs.forEach(({ li, voir, jouer }, i) => {
      const x = plans[i];
      li.hidden = !x;
      if (!x) return;
      const texte = x.relance ? [...x.phrases, x.phrases.length ? "puis relancer" : "relancer"].join(", ") : x.phrases.join(", ") || (seul ? "garder ce placement" : "ne rien changer");
      const reste = !seul && !x.relance && x.energie ? ` Reste ${x.energie} d'énergie.` : "";
      voir.replaceChildren(creer("b", { title: x.jugee ? "" : "Première estimation" }, (x.jugee ? "" : "~") + (seul ? (x.manche === null ? "..." : duel(x)) : pour100(x.chances))), creer("span", {}, texte[0].toUpperCase() + texte.slice(1) + (x.relance ? "" : "."), creer("small", {}, x.relance ? ` En moyenne sur ${x.mains} mains.` : reste)));
      jouer.disabled = !x.relance && !x.phrases.length;
    });
    if (!plans.some((x) => x.cle === epingle)) epingle = null;
    apercevoir();
  }
  el("marche-kregg").onclick = () => { allume = !allume; try { localStorage.setItem("tt-analyse", allume ? "oui" : "non"); } catch { /* tant pis */ } analyser(); };

  return { actualiser() { montrerMatch(); analyser(); }, analyser, debutDeMatch, mettreEnMain };
}
