// Avant un match contre Kregg : ton deck et la carte (voir deck.js), et les cartes que Kregg a le droit d'utiliser.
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
  const connus = (l, tous) => (Array.isArray(l) ? l.filter((x, i) => tous.includes(x) && l.indexOf(x) === i) : []);
  const moi = { unites: connus(mesCartes.unites, NOMS), gears: connus(mesCartes.gears, GEARS) };      // la page « Mes cartes »
  const suffit = (c) => c.unites.length >= 6 && c.gears.length >= 2;
  const choix = memoire.lire("avant-match", {});
  // Les cartes que Kregg a le droit de jouer. La première fois : « Mes cartes » si elle est remplie, sinon tout.
  const siennes = choix.siennes ? { unites: connus(choix.siennes.unites, NOMS), gears: connus(choix.siennes.gears, GEARS) }
    : suffit(moi) ? { unites: [...moi.unites], gears: [...moi.gears] } : { unites: [...NOMS], gears: [...GEARS] };
  let deckKregg = choix.deckKregg || "";                    // le nom d'un de tes decks. Vide : il compose le sien
  let ouvert = false;

  const bouton = (contenu, options) => { const b = creer("button", { type: "button", ...options }, ...contenu); if ("choisi" in options) b.setAttribute("aria-pressed", String(options.choisi)); return b; };
  const tuile = (nom, options) => bouton([image(PAGE.images[nom], nom), creer("small", {}, nom), creer("span", { className: "cout" }, String(PAGE.couts[nom]))], { title: nom, ...options });
  const tuileGear = (g, options) => bouton([image(PAGE.gears[g].image, ""), PAGE.gears[g].nom], { className: "gear-choix", ...options });
  const auSort = (l, n) => l.map((x) => [Math.random(), x]).sort((a, b) => a[0] - b[0]).slice(0, n).map((x) => x[1]);
  const deuxMoinsCheres = (l) => l.map((nom) => PAGE.couts[nom]).sort((x, y) => x - y).slice(0, 2).reduce((a, b) => a + b, 0);

  // Son deck : un des douze meilleurs qu'il peut faire avec ces cartes, tiré au sort. Il change donc d'un match à l'autre.
  async function deckDeKregg(nomCarte) {
    const impose = createur.etat().decks.find((d) => d.nom === deckKregg);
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

  const retenir = () => memoire.ecrire("avant-match", { ...memoire.lire("avant-match", {}), siennes, deckKregg });
  async function partir() {
    retenir();
    const { carte, unites, gears } = createur.etat(), nomCarte = carte || auSort(Object.keys(PAGE.cartes), 1)[0];
    boite.hidden = true;
    await lancer({ carte: nomCarte, toi: { unites, gears, tiers: tiers.duDeck("toi", unites) }, kregg: await deckDeKregg(nomCarte).then((d) => ({ ...d, tiers: tiers.duDeck("kregg", d.unites) })), cartes: deckKregg ? "deck choisi" : { unites: [...siennes.unites], gears: [...siennes.gears] } });
  }

  function cartesDeKregg(probleme, decks) {
    const changer = (l, x) => { l.includes(x) ? l.splice(l.indexOf(x), 1) : l.push(x); montrer(); };
    const mettre = (c) => { siennes.unites = [...c.unites]; siennes.gears = [...c.gears]; montrer(); };
    const choisir = creer("select", { onchange: () => { deckKregg = choisir.value; montrer(); } }, creer("option", { value: "" }, "a deck he builds himself"),
      ...decks.map((d) => creer("option", { value: d.nom, selected: d.nom === deckKregg }, d.nom)));
    choisir.setAttribute("aria-label", "Kregg's deck");
    const boiteCartes = creer("details", { open: ouvert || Boolean(probleme), ontoggle: () => { ouvert = boiteCartes.open; } },
      creer("summary", {}, `Cards he may use: ${siennes.unites.length} of ${NOMS.length} units, ${siennes.gears.length} of ${GEARS.length} Gears`),
      creer("div", { className: "barre" }, bouton(["All"], { onclick: () => mettre({ unites: NOMS, gears: GEARS }) }), bouton(["None"], { onclick: () => mettre({ unites: [], gears: [] }) }),
        ...(suffit(moi) ? [bouton(["Same as “My cards”"], { onclick: () => mettre(moi) })] : [])),
      creer("div", { className: "main-ia reserve-match" }, ...NOMS.map((nom) => tuile(nom, { choisi: siennes.unites.includes(nom), onclick: () => changer(siennes.unites, nom) }))),
      creer("div", { className: "barre" }, ...GEARS.map((g) => tuileGear(g, { choisi: siennes.gears.includes(g), onclick: () => changer(siennes.gears, g) }))));
    return [creer("label", {}, "Kregg plays ", choisir), ...(probleme ? [creer("p", { className: "aide erreur" }, probleme)] : []), ...(deckKregg ? [] : [boiteCartes])];
  }

  // Les améliorations débloquées, repliées : on n'y touche que quand une nouvelle arrive.
  const reglerTiers = (qui, unites) => tiers.boite({ qui, noms: NOMS.filter((nom) => unites.includes(nom)), PAGE, ouverte: tiersOuverts[qui], ouvrir: (v) => { tiersOuverts[qui] = v; } });
  const tiersOuverts = { toi: false, kregg: false };

  // Le créateur reste en place : seules les options, en dessous, sont redessinées.
  const commencer = bouton(["Start the match"], { id: "commencer", className: "gros-bouton", onclick: partir }), options = creer("section", { className: "options-match" });
  let pret = false, installe = false;                       // installe : le créateur s'affiche une première fois avant que tout soit là
  const createur = createurDeck({ PAGE, creer, image, changer: (etat) => { pret = etat.pret; if (installe) montrerOptions(); } });
  installe = true;
  function montrerOptions() {
    const { decks } = createur.etat();
    if (deckKregg && !decks.some((d) => d.nom === deckKregg)) deckKregg = "";
    retenir();
    const probleme = deckKregg ? "" : !suffit(siennes) ? "He needs at least 6 units and 2 Gears." : deuxMoinsCheres(siennes.unites) > PAGE.energie ? `He needs two starters that cost ${PAGE.energie} energy at most.` : "";
    commencer.disabled = !pret || Boolean(probleme);
    commencer.title = pret ? "" : "Finish your deck first";
    const matchs = mesMatchs.lire().filter((m) => mesMatchs.aMoi(m)), neufs = mesMatchs.nouveaux(), points = (g) => matchs.filter((x) => !x.en_cours && x.gagnant === g).length;
    options.replaceChildren(
      creer("div", {}, creer("h2", {}, "Kregg"), ...cartesDeKregg(probleme, decks), reglerTiers("kregg", deckKregg ? decks.find((d) => d.nom === deckKregg).unites : siennes.unites)),
      creer("div", {}, creer("h2", {}, "You"), reglerTiers("toi", NOMS),
        ...(matchs.length ? [creer("p", {}, `So far: you ${points(0)}, Kregg ${points(1)}${points(null) ? `, draws ${points(null)}` : ""}. `),
          creer("a", { className: "bouton-lien", href: "mes-matchs" }, PAGE.publique ? "Review my matches and send my ratings" : "Review my matches"),
          ...(PAGE.publique ? [] : [bouton([neufs.length ? `Download the new ones (${neufs.length})` : "Everything is downloaded"], { disabled: !neufs.length, onclick: () => { mesMatchs.telecharger(creer, mesMatchs.nouveaux()); montrer(); } })])] : [])));
  }
  function montrer() { montrerOptions(); boite.hidden = false; }
  montrer.partir = () => { if (!commencer.disabled) partir(); };
  boite.replaceChildren(createur.element, creer("div", { className: "lancer-match" }, commencer), options);
  return montrer;
}
