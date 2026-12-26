// Avant un match contre Kregg : la carte, ton deck, tes decks enregistrés, et les cartes que Kregg a le droit d'utiliser.
// Et tes matchs passés, gardés dans ton navigateur : rien n'est envoyé.
const mesMatchs = {
  lire() {
    let l;
    try { l = JSON.parse(localStorage.getItem("mes-matchs")); } catch { /* illisible */ }
    if (!Array.isArray(l)) return [];
    // L'ancienne pastille « Perte de tempo » (la croix) est maintenant une « Imprécision ».
    for (const m of l) for (const manche of m?.manches || []) {
      for (const r of manche.remarques || []) if (r.note === "tempo") r.note = "imprecision";
      jugement.convertir(manche.jugement);
    }
    return l;
  },
  // Le pseudo du testeur, s'il en a donné un : il part avec son fichier, pour savoir de qui vient l'avis.
  pseudo() { try { return localStorage.getItem("pseudo") || ""; } catch { return ""; } },
  changerPseudo(nom) { try { localStorage.setItem("pseudo", nom.trim()); } catch { /* tant pis */ } },
  // Un match ouvert depuis le fichier d'un testeur ne compte pas dans tes scores ni dans tes manches perdues.
  aMoi(m) { return !m.joueur || m.joueur === this.pseudo(); },
  // Ce match est-il complet et lisible ?
  correct: (PAGE, m) => Boolean(m && typeof m.date === "string" && PAGE.cartes[m.carte] && [m.toi, m.kregg].every((d) => d && Array.isArray(d.unites) && d.unites.every((u) => PAGE.noms.includes(u)) && Array.isArray(d.gears) && d.gears.every((g) => PAGE.gears[g]))
    && Array.isArray(m.manches) && m.manches.length && m.manches.every((x) => Array.isArray(x.equipes) && Array.isArray(x.gestes) && x.equipes.every((u) => PAGE.noms.includes(u.nom) && Array.isArray(u.tiers)))),
  // Garde le match, ou le remplace s'il y est déjà : il est enregistré après chaque manche et chaque remarque.
  // Un match qui change redevient « nouveau » pour le prochain téléchargement.
  garder(match, nouveau = true) {
    match.telecharge = !nouveau;
    const tous = this.lire(), i = tous.findIndex((m) => m.date === match.date);
    if (i >= 0) tous[i] = match; else tous.push(match);
    let l = tous.slice(-400);
    while (l.length) { try { localStorage.setItem("mes-matchs", JSON.stringify(l)); return; } catch { l = l.slice(Math.ceil(l.length / 2)); } }   // plus de place : on oublie les plus vieux
  },
  // Pas encore téléchargé, ou changé depuis. Les matchs d'avant ce tri ont tous été téléchargés le 23/12/2026 à 14 h 28.
  nouveaux() { return this.lire().filter((m) => (m.telecharge === undefined ? m.date > "2026-12-23T13:28" : !m.telecharge)); },
  // Rangés par session : une nouvelle commence après une heure sans match, ou quand le moteur ou Kregg a changé.
  sessions(matchs) {
    const l = [];
    for (const m of matchs) {
      const avant = l.length ? l[l.length - 1].at(-1) : null;
      if (avant && new Date(m.date) - new Date(avant.date) < 3600e3 && m.moteur === avant.moteur && m.version === avant.version) l[l.length - 1].push(m); else l.push([m]);
    }
    return l;
  },
  telecharger(creer, liste) {
    if (!liste.length) return;
    const joueur = this.pseudo(), d = new Date(), deux = (n) => String(n).padStart(2, "0"), nom = `kregg-${joueur ? joueur.replace(/[^\p{L}\p{N}_-]+/gu, "_") + "-" : ""}${d.getFullYear()}-${deux(d.getMonth() + 1)}-${deux(d.getDate())}-${deux(d.getHours())}h${deux(d.getMinutes())}.json`;
    const lien = creer("a", { href: URL.createObjectURL(new Blob([JSON.stringify(liste.map((m) => (joueur && !m.joueur ? { ...m, joueur } : m)))], { type: "application/json" })), download: nom });
    lien.click();
    for (const m of liste) this.garder(m, false);
    setTimeout(() => URL.revokeObjectURL(lien.href), 10000);
  },
};

function avantMatch(PAGE, creer, image, lancer) {
  const boite = document.getElementById("avant"), NOMS = PAGE.noms, GEARS = PAGE.cles_gears;
  const garder = (cle, v) => { try { localStorage.setItem(cle, JSON.stringify(v)); } catch { /* tant pis */ } };
  const relire = (cle) => { try { return JSON.parse(localStorage.getItem(cle)); } catch { return null; } };
  const connus = (l, tous) => (Array.isArray(l) ? l.filter((x, i) => tous.includes(x) && l.indexOf(x) === i) : []);
  const moi = { unites: connus(mesCartes.unites, NOMS), gears: connus(mesCartes.gears, GEARS) };      // la page « Mes cartes »
  const suffit = (c) => c.unites.length >= 6 && c.gears.length >= 2;
  const choix = relire("avant-match") || {};
  let carte = PAGE.cartes[choix.carte] ? choix.carte : "";
  const six = connus(choix.unites, NOMS).slice(0, 6);
  const deck = { unites: [0, 1, 2, 3, 4, 5].map((i) => six[i] ?? null), gears: connus(choix.gears, GEARS).slice(0, 2) };
  // Les cartes que Kregg a le droit de jouer. La première fois : « Mes cartes » si elle est remplie, sinon tout.
  const siennes = choix.siennes ? { unites: connus(choix.siennes.unites, NOMS), gears: connus(choix.siennes.gears, GEARS) }
    : suffit(moi) ? { unites: [...moi.unites], gears: [...moi.gears] } : { unites: [...NOMS], gears: [...GEARS] };
  // Tes decks enregistrés. Les deux premières unités de chacun sont celles du départ.
  let decks = (Array.isArray(relire("mes-decks")) ? relire("mes-decks") : []).map((d) => ({ nom: String(d?.nom || "Deck"), unites: connus(d?.unites, NOMS), gears: connus(d?.gears, GEARS) }))
    .filter((d) => d.unites.length === 6 && d.gears.length === 2);
  let deckKregg = decks.some((d) => d.nom === choix.deckKregg) ? choix.deckKregg : "";       // vide : il compose le sien
  let nomDeck = "", info = "", efface = null, ouvert = window.matchMedia("(min-width: 1240px)").matches;

  const bouton = (contenu, options) => { const b = creer("button", { type: "button", ...options }, ...contenu); if ("choisi" in options) b.setAttribute("aria-pressed", String(options.choisi)); return b; };
  const tuile = (nom, options) => bouton([image(PAGE.images[nom], nom), creer("small", {}, nom), creer("span", { className: "cout" }, String(PAGE.couts[nom]))], { title: nom, ...options });
  const tuileGear = (g, options) => bouton([image(PAGE.gears[g].image, ""), PAGE.gears[g].nom], { className: "gear-choix", ...options });
  const auSort = (l, n) => l.map((x) => [Math.random(), x]).sort((a, b) => a[0] - b[0]).slice(0, n).map((x) => x[1]);
  const depart = () => deck.unites.slice(0, 2).reduce((s, nom) => s + (nom ? PAGE.couts[nom] : 0), 0);
  const pareil = (d) => d.unites.join() === deck.unites.join() && [...d.gears].sort().join() === [...deck.gears].sort().join();
  const deuxMoinsCheres = (l) => l.map((nom) => PAGE.couts[nom]).sort((x, y) => x - y).slice(0, 2).reduce((a, b) => a + b, 0);

  // Son deck : un des douze meilleurs qu'il peut faire avec ces cartes, tiré au sort. Il change donc d'un match à l'autre.
  async function deckDeKregg(nomCarte) {
    const impose = decks.find((d) => d.nom === deckKregg);
    if (impose) return { unites: [...impose.unites], gears: [...impose.gears] };
    const m = await (await fetch(PAGE.modele)).json();
    const outils = modele(m, Object.keys(PAGE.cartes).indexOf(nomCarte)), numeros = (l, tous) => l.map((x) => tous.indexOf(x));
    const trouver = (combien) => meilleursDecks(m, outils, [], [], numeros(siennes.unites, NOMS), numeros(siennes.gears, GEARS), [], combien).decks
      .filter((d) => deuxMoinsCheres(d.deck.map((u) => NOMS[u])) <= PAGE.energie);
    const jouables = trouver(12);
    if (!jouables.length) throw new Error("aucun deck possible");
    const d = auSort(jouables, 1)[0];
    return { unites: d.deck.map((u) => NOMS[u]), gears: d.gears.map((g) => GEARS[g]) };
  }

  const retenir = () => garder("avant-match", { carte, siennes, deckKregg, ...deck });
  async function partir() {
    retenir();
    const nomCarte = carte || auSort(Object.keys(PAGE.cartes), 1)[0];
    boite.hidden = true;
    await lancer({ carte: nomCarte, toi: { unites: [...deck.unites], gears: [...deck.gears], tiers: tiers.duDeck("toi", deck.unites) }, kregg: await deckDeKregg(nomCarte).then((d) => ({ ...d, tiers: tiers.duDeck("kregg", d.unites) })), cartes: deckKregg ? "deck choisi" : { unites: [...siennes.unites], gears: [...siennes.gears] } });
  }

  function mesDecks(pret) {
    const nomLibre = () => { let n = 1; while (decks.some((d) => d.nom === `Deck ${n}`)) n++; return `Deck ${n}`; };
    const enregistrer = (ev) => {
      ev.preventDefault();
      const nom = nomDeck.trim() || nomLibre(), neuf = { nom, unites: [...deck.unites], gears: [...deck.gears] }, i = decks.findIndex((d) => d.nom === nom);
      if (i >= 0) decks[i] = neuf; else decks.push(neuf);
      garder("mes-decks", decks);
      info = `« ${nom} » ${i >= 0 ? "remplacé" : "enregistré"}.`; nomDeck = ""; efface = null;
      montrer();
    };
    const effacer = (d) => { efface = [decks.indexOf(d), d]; decks = decks.filter((x) => x !== d); if (deckKregg === d.nom) deckKregg = ""; garder("mes-decks", decks); info = `« ${d.nom} » supprimé.`; montrer(); };
    const annuler = () => { decks.splice(efface[0], 0, efface[1]); garder("mes-decks", decks); efface = null; info = ""; montrer(); };
    const champ = creer("input", { type: "text", maxLength: 24, value: nomDeck, placeholder: "Nom du deck", oninput: () => { nomDeck = champ.value; } });
    champ.setAttribute("aria-label", "Nom du deck");
    return [
      ...(decks.length ? [creer("div", { className: "mes-decks" }, ...decks.map((d) => creer("div", {},
        bouton([creer("b", {}, d.nom), creer("span", {}, ...d.unites.map((nom) => image(PAGE.images[nom], nom)), ...d.gears.map((g) => image(PAGE.gears[g].image, PAGE.gears[g].nom, "gear-mini")))],
          { title: `Jouer « ${d.nom} »`, choisi: pareil(d), onclick: () => { deck.unites = [...d.unites]; deck.gears = [...d.gears]; info = ""; efface = null; montrer(); } }),
        bouton(["×"], { className: "effacer-deck", title: `Supprimer « ${d.nom} »`, onclick: () => effacer(d) }))))] : []),
      creer("form", { className: "barre", onsubmit: enregistrer }, champ, creer("button", { type: "submit", disabled: !pret }, "Enregistrer ce deck"),
        creer("span", { className: "aide", role: "status" }, info || (decks.length ? "" : "Pour le reprendre plus tard en un clic.")), ...(efface ? [bouton(["Annuler"], { onclick: annuler })] : [])),
    ];
  }

  function cartesDeKregg(probleme) {
    const changer = (l, x) => { l.includes(x) ? l.splice(l.indexOf(x), 1) : l.push(x); montrer(); };
    const mettre = (c) => { siennes.unites = [...c.unites]; siennes.gears = [...c.gears]; montrer(); };
    const choisir = creer("select", { onchange: () => { deckKregg = choisir.value; montrer(); } }, creer("option", { value: "" }, "un deck qu'il compose"),
      ...decks.map((d) => creer("option", { value: d.nom, selected: d.nom === deckKregg }, d.nom)));
    choisir.setAttribute("aria-label", "Le deck de Kregg");
    const boiteCartes = creer("details", { open: ouvert || Boolean(probleme), ontoggle: () => { ouvert = boiteCartes.open; } },
      creer("summary", {}, `Ses cartes : ${siennes.unites.length} unités sur ${NOMS.length}, ${siennes.gears.length} Gears sur ${GEARS.length}`),
      creer("div", { className: "barre" }, bouton(["Toutes"], { onclick: () => mettre({ unites: NOMS, gears: GEARS }) }), bouton(["Aucune"], { onclick: () => mettre({ unites: [], gears: [] }) }),
        ...(suffit(moi) ? [bouton(["Comme « Mes cartes »"], { onclick: () => mettre(moi) })] : [])),
      creer("div", { className: "main-ia reserve-match" }, ...NOMS.map((nom) => tuile(nom, { choisi: siennes.unites.includes(nom), onclick: () => changer(siennes.unites, nom) }))),
      creer("div", { className: "barre" }, ...GEARS.map((g) => tuileGear(g, { choisi: siennes.gears.includes(g), onclick: () => changer(siennes.gears, g) }))));
    return [creer("h2", {}, "Kregg"), creer("label", {}, "Il joue ", choisir), ...(probleme ? [creer("p", { className: "aide erreur" }, probleme)] : []), ...(deckKregg ? [] : [boiteCartes]), reglerTiers("kregg", deckKregg ? decks.find((d) => d.nom === deckKregg).unites : siennes.unites)];
  }

  // Les améliorations débloquées, repliées : on n'y touche que quand une nouvelle arrive.
  const reglerTiers = (qui, unites) => tiers.boite({ qui, noms: NOMS.filter((nom) => unites.includes(nom)), PAGE, ouverte: tiersOuverts[qui], ouvrir: (v) => { tiersOuverts[qui] = v; } });
  const tiersOuverts = { toi: false, kregg: false };

  function montrer() {
    retenir();
    const plein = !deck.unites.includes(null), trop = depart() > PAGE.energie, pret = plein && !trop && deck.gears.length === 2;
    const probleme = deckKregg ? "" : !suffit(siennes) ? "Il lui faut au moins 6 unités et 2 Gears." : deuxMoinsCheres(siennes.unites) > PAGE.energie ? `Il lui faut deux unités de départ à ${PAGE.energie} d'énergie au plus.` : "";
    const matchs = mesMatchs.lire().filter((m) => mesMatchs.aMoi(m)), neufs = mesMatchs.nouveaux(), points = (g) => matchs.filter((x) => !x.en_cours && x.gagnant === g).length;
    const basculer = (nom) => { const i = deck.unites.indexOf(nom); if (i >= 0) deck.unites[i] = null; else deck.unites[deck.unites.indexOf(null)] = nom; montrer(); };
    const changerGear = (g) => { deck.gears = deck.gears.includes(g) ? deck.gears.filter((x) => x !== g) : [...deck.gears, g].slice(-2); montrer(); };
    const cartes = creer("select", { onchange: () => { carte = cartes.value; montrer(); } }, ...[["", "Au hasard"], ...Object.keys(PAGE.cartes).map((c) => [c, c])].map(([v, texte]) => creer("option", { value: v, selected: v === carte }, texte)));
    const hasard = suffit(moi) && deuxMoinsCheres(moi.unites) <= PAGE.energie ? moi : { unites: NOMS, gears: GEARS };
    boite.replaceChildren(
      creer("div", { className: "barre reglages" }, creer("label", {}, "Carte ", cartes),
        bouton(["Commencer"], { id: "commencer", className: "gros-bouton", disabled: !pret || Boolean(probleme), onclick: partir })),
      creer("section", {}, creer("h2", {}, "Ton deck"),
      creer("div", { className: "deck-match" }, ...deck.unites.map((nom, i) => creer("div", { className: i < 2 ? "depart" : "" },
        nom ? tuile(nom, { title: `Enlever ${nom}`, onclick: () => basculer(nom) }) : creer("span", { className: "vide" }, "?"), creer("em", {}, i < 2 ? "départ" : "")))),
      creer("p", { className: "aide" + (trop ? " erreur" : "") }, trop ? `Tes deux unités de départ coûtent ${depart()} : ${PAGE.energie} au plus. Enlève-les et remets-les dans un autre ordre.`
        : `Les deux premières commencent sur le plateau. Il te restera ${PAGE.energie - depart()} d'énergie à la manche 1.`),
      creer("div", { className: "barre" }, bouton(["Deck au hasard"], { onclick: () => { do deck.unites = auSort(hasard.unites, 6); while (depart() > PAGE.energie); deck.gears = auSort(hasard.gears, 2); montrer(); } }),
        bouton(["Vider"], { onclick: () => { deck.unites.fill(null); deck.gears = []; montrer(); } })),
      ...mesDecks(pret),
      creer("h2", {}, "Tes unités"),
      creer("div", { className: "main-ia reserve-match" }, ...NOMS.map((nom) => tuile(nom, { choisi: deck.unites.includes(nom), disabled: plein && !deck.unites.includes(nom), onclick: () => basculer(nom) }))),
      reglerTiers("toi", NOMS),
      creer("h2", {}, "Tes Gears"),
      creer("div", { className: "barre" }, ...GEARS.map((g) => tuileGear(g, { choisi: deck.gears.includes(g), onclick: () => changerGear(g) })))),
      creer("section", {}, ...cartesDeKregg(probleme),
      ...(matchs.length ? [creer("h2", {}, "Tes matchs"), creer("p", {}, `Toi ${points(0)}, Kregg ${points(1)}${points(null) ? `, ${points(null)} nul` : ""}. `,
        creer("span", { className: "aide" }, "Gardés sur cet appareil seulement.")),
        creer("a", { className: "bouton-lien", href: "mes-matchs" }, PAGE.publique ? "Revoir mes matchs et envoyer mes avis" : "Revoir mes matchs"),
        ...(PAGE.publique ? [] : [bouton([neufs.length ? `Télécharger les nouveaux (${neufs.length})` : "Tout est téléchargé"], { disabled: !neufs.length, onclick: () => { mesMatchs.telecharger(creer, mesMatchs.nouveaux()); montrer(); } })])] : [])));
    boite.hidden = false;
  }
  return montrer;
}
