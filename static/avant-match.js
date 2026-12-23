// Avant un match contre Kregg : la carte, ton deck, et les cartes que Kregg a le droit d'utiliser.
// Et tes matchs passés, gardés dans ton navigateur : rien n'est envoyé.
const mesMatchs = {
  lire() { try { const l = JSON.parse(localStorage.getItem("mes-matchs")); return Array.isArray(l) ? l : []; } catch { return []; } },
  ajouter(match) {
    let l = [...this.lire(), match].slice(-400);
    while (l.length) { try { localStorage.setItem("mes-matchs", JSON.stringify(l)); return; } catch { l = l.slice(Math.ceil(l.length / 2)); } }   // plus de place : on oublie les plus vieux
  },
};

function avantMatch(PAGE, creer, image, lancer) {
  const boite = document.getElementById("avant"), NOMS = PAGE.noms, GEARS = PAGE.cles_gears;
  const garder = (cle, v) => { try { localStorage.setItem(cle, JSON.stringify(v)); } catch { /* tant pis */ } };
  const relire = (cle) => { try { return JSON.parse(localStorage.getItem(cle)); } catch { return null; } };
  const connus = (l, tous) => (Array.isArray(l) ? l.filter((x, i) => tous.includes(x) && l.indexOf(x) === i) : []);
  const moi = { unites: connus(mesCartes.unites, NOMS), gears: connus(mesCartes.gears, GEARS) };
  const assez = moi.unites.length >= 6 && moi.gears.length >= 2;            // sinon, toutes les cartes du jeu
  const permis = assez ? moi : { unites: NOMS, gears: GEARS };
  const choix = relire("avant-match") || {};
  let carte = PAGE.cartes[choix.carte] ? choix.carte : "", chezLui = assez && choix.chezLui !== "toutes" ? "miennes" : "toutes";
  const six = connus(choix.unites, permis.unites).slice(0, 6);
  const deck = { unites: [0, 1, 2, 3, 4, 5].map((i) => six[i] ?? null), gears: connus(choix.gears, permis.gears).slice(0, 2) };

  const bouton = (contenu, options) => { const b = creer("button", { type: "button", ...options }, ...contenu); if ("choisi" in options) b.setAttribute("aria-pressed", String(options.choisi)); return b; };
  const tuile = (nom, options) => bouton([image(PAGE.images[nom], nom), creer("small", {}, nom), creer("span", { className: "cout" }, String(PAGE.couts[nom]))], { title: nom, ...options });
  const auSort = (l, n) => l.map((x) => [Math.random(), x]).sort((a, b) => a[0] - b[0]).slice(0, n).map((x) => x[1]);
  const depart = () => deck.unites.slice(0, 2).reduce((s, nom) => s + (nom ? PAGE.couts[nom] : 0), 0);

  // Son deck : un des douze meilleurs qu'il peut faire avec ces cartes, tiré au sort. Il change donc d'un match à l'autre.
  async function deckDeKregg(nomCarte) {
    const m = await (await fetch(PAGE.modele)).json(), cartes = chezLui === "miennes" ? moi : { unites: NOMS, gears: GEARS };
    const outils = modele(m, Object.keys(PAGE.cartes).indexOf(nomCarte)), numeros = (l, tous) => l.map((x) => tous.indexOf(x));
    const { decks } = meilleursDecks(m, outils, [], [], numeros(cartes.unites, NOMS), numeros(cartes.gears, GEARS), [], 12);
    const jouables = decks.filter((d) => { const [a, b] = d.deck.map((u) => PAGE.couts[NOMS[u]]).sort((x, y) => x - y); return a + b <= PAGE.energie; });
    if (!jouables.length) throw new Error("aucun deck possible");
    const d = auSort(jouables, 1)[0];
    return { unites: d.deck.map((u) => NOMS[u]), gears: d.gears.map((g) => GEARS[g]) };
  }

  async function partir() {
    garder("avant-match", { carte, chezLui, ...deck });
    const nomCarte = carte || auSort(Object.keys(PAGE.cartes), 1)[0];
    boite.hidden = true;
    await lancer({ carte: nomCarte, toi: { unites: [...deck.unites], gears: [...deck.gears] }, kregg: await deckDeKregg(nomCarte), cartes: chezLui });
  }

  function montrer() {
    const plein = !deck.unites.includes(null), trop = depart() > PAGE.energie, pret = plein && !trop && deck.gears.length === 2;
    const matchs = mesMatchs.lire(), points = (g) => matchs.filter((x) => x.gagnant === g).length;
    const basculer = (nom) => { const i = deck.unites.indexOf(nom); if (i >= 0) deck.unites[i] = null; else deck.unites[deck.unites.indexOf(null)] = nom; montrer(); };
    const changerGear = (g) => { deck.gears = deck.gears.includes(g) ? deck.gears.filter((x) => x !== g) : [...deck.gears, g].slice(-2); montrer(); };
    const liste = (options, valeur, faire, nom) => { const s = creer("select", { onchange: () => { faire(s.value); montrer(); } }, ...options.map(([v, texte]) => creer("option", { value: v, selected: v === valeur }, texte))); s.setAttribute("aria-label", nom); return s; };
    boite.replaceChildren(
      creer("div", { className: "barre reglages" },
        creer("label", {}, "Carte ", liste([["", "Au hasard"], ...Object.keys(PAGE.cartes).map((c) => [c, c])], carte, (v) => { carte = v; }, "Carte")),
        creer("label", {}, "Kregg joue avec ", liste([...(assez ? [["miennes", "mes cartes"]] : []), ["toutes", "toutes les cartes"]], chezLui, (v) => { chezLui = v; }, "Les cartes de Kregg"))),
      creer("h2", {}, "Ton deck"),
      creer("div", { className: "deck-match" }, ...deck.unites.map((nom, i) => creer("div", { className: i < 2 ? "depart" : "" },
        nom ? tuile(nom, { title: `Enlever ${nom}`, onclick: () => basculer(nom) }) : creer("span", { className: "vide" }, "?"), creer("em", {}, i < 2 ? "départ" : "")))),
      creer("p", { className: "aide" + (trop ? " erreur" : "") }, trop ? `Tes deux unités de départ coûtent ${depart()} : ${PAGE.energie} au plus. Enlève-les et remets-les dans un autre ordre.`
        : `Les deux premières commencent sur le plateau. Il te restera ${PAGE.energie - depart()} d'énergie à la manche 1.`),
      creer("div", { className: "main-ia reserve-match" }, ...permis.unites.map((nom) => tuile(nom, { choisi: deck.unites.includes(nom), disabled: plein && !deck.unites.includes(nom), onclick: () => basculer(nom) }))),
      creer("h2", {}, "Tes Gears"),
      creer("div", { className: "barre" }, ...permis.gears.map((g) => bouton([image(PAGE.gears[g].image, ""), PAGE.gears[g].nom], { className: "gear-choix", choisi: deck.gears.includes(g), onclick: () => changerGear(g) }))),
      creer("p", { className: "aide" }, assez ? `Seulement tes ${moi.unites.length} unités et tes ${moi.gears.length} Gears de ` : "Coche au moins 6 unités et 2 Gears dans ",
        creer("a", { href: PAGE.mes_cartes }, "Mes cartes"), assez ? "." : " pour jouer, toi et lui, avec les cartes que tu as vraiment."),
      creer("div", { className: "barre fin-manche" },
        bouton(["Commencer"], { id: "commencer", className: "gros-bouton", disabled: !pret, onclick: partir }),
        bouton(["Deck au hasard"], { onclick: () => { do deck.unites = auSort(permis.unites, 6); while (depart() > PAGE.energie); deck.gears = auSort(permis.gears, 2); montrer(); } }),
        bouton(["Vider"], { onclick: () => { deck.unites.fill(null); deck.gears = []; montrer(); } })),
      ...(matchs.length ? [creer("h2", {}, "Tes matchs"), creer("p", {}, `Toi ${points(0)}, Kregg ${points(1)}${points(null) ? `, ${points(null)} nul` : ""}. `,
        creer("span", { className: "aide" }, "Gardés sur cet appareil seulement.")),
        bouton(["Télécharger mes matchs"], { onclick: () => {
          const lien = creer("a", { href: URL.createObjectURL(new Blob([JSON.stringify(matchs)], { type: "application/json" })), download: "matchs-contre-kregg.json" });
          lien.click(); setTimeout(() => URL.revokeObjectURL(lien.href), 10000);
        } })] : []));
    boite.hidden = false;
  }
  return montrer;
}
