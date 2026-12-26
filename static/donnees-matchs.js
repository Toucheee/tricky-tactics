// La page « Matchs commentés » : un match montré comme dans le jeu, et à côté chaque décision de Kregg expliquée.
// Il joue les deux camps. On choisit lequel est en bas de l'écran, comme quand on joue.
const vueMatch = { carte: "", unite: "", tri: "suspens", lecture: null, bas: 0 };
const lieuBleu = (camp, n) => (camp ? [4 - (n % 5), 3 - Math.floor(n / 5)] : [n % 5, 4 + Math.floor(n / 5)]);   // le bleu en bas
const lieu = (camp, n) => lieuBleu(camp === vueMatch.bas ? 0 : 1, n);                                             // comme à l'écran
const nomLieu = (camp, n) => nomCase(...lieu(camp, n));
const CAMP = ["bleu", "rouge"];

// Une décision en clair. c = [genre, unité, quoi]
function direCoup(camp, [genre, u, quoi]) {
  const nom = G.noms[u];
  return [() => "Lancer le combat", () => "Relancer ses cartes", () => `Poser ${nom} en ${nomLieu(camp, quoi)}`, () => `Améliorer ${nom} en T${quoi}`,
    () => `Donner ${NOM_GEAR(G.gears[quoi - 1])} à ${nom}`, () => `Déplacer ${nom} en ${nomLieu(camp, quoi)}`, () => `Jeter une carte${nom ? " : " + nom : ""}`][genre]();
}
function iconeCoup([genre, u, quoi]) {
  const dessin = { 0: "b-combat", 1: "b-relancer", 6: "b-corbeille" }[genre];
  const image = genre === 3 ? D.tiers[G.noms[u]]?.[quoi - 1] : genre === 4 ? D.gears[G.gears[quoi - 1]]?.image : D.images[G.noms[u]];
  if (dessin || !image) return el("span", { class: "icone-coup signe" }, dessin ? icone(dessin) : G.noms[u]?.[0] ?? "?");
  return el("span", { class: "icone-coup" }, el("img", { src: image, alt: "" }), genre === 5 ? el("i", {}, "↔") : null);
}

// Une unité sur le plateau, pour l'arène en 3D. camp 0 : celui du bas.
function figurineMatch(camp, [u, , tiers, gear], [x, y], pale = false) {
  const nom = G.noms[u], t = [1, 2, 3].filter((i) => tiers >> (i - 1) & 1), [vie, plus, mana, manaMax] = D.vies[nom], pv = vie + plus * t.length;
  return { nom, camp: camp === vueMatch.bas ? 0 : 1, x, y, tiers: t, gear: gear ? G.gears[gear - 1] : null, pv, pv_max: pv, bouclier: 0, mana, mana_max: manaMax, pale };
}
// Et ce qu'on lit quand la souris passe dessus.
function aideMatch(camp, a) {
  return `${a.nom}, Kregg ${camp ? "rouge" : "bleu"}\n${a.tiers.length ? a.tiers.map((i) => `T${i} : ${D.textes[a.nom][i - 1]}`).join("\n") : "Aucune amélioration"}${a.gear ? `\nGear : ${NOM_GEAR(a.gear)}` : ""}`;
}

// Le match, étape par étape : ce que voit celui qui décide.
function etapesDuMatch(m) {
  const etapes = [];
  let dernieres = m.depart;
  m.manches.forEach((combat, i) => {
    // Son équipe juste avant chaque décision est écrite à plat : unité, case, améliorations, Gear, unité, case...
    for (const c of m.coups.filter((x) => x[0] === i + 1)) etapes.push({ manche: i + 1, camp: c[1], c, mienne: Array.from({ length: c[13].length / 4 }, (_, k) => c[13].slice(4 * k, 4 * k + 4)), autre: dernieres[1 - c[1]] });
    etapes.push({ manche: i + 1, combat });
    dernieres = combat.equipes;
  });
  return etapes;
}

const coeursMatch = (n) => el("span", { class: "coeurs", "aria-label": n + " cœurs" }, [0, 1, 2].map((i) => el("i", { class: i < n ? "" : "perdu-coeur" }, "♥")));
const barresChoix = (lignes) => el("ul", { class: "barres" }, lignes.map(([icones, texte, v, choisi]) => el("li", { class: choisi ? "choisi" : null }, icones, el("span", {}, texte), el("b", {}, pourcent(v)), el("div", {}, el("i", { style: `width:${Math.max(1, v * 100)}%` })))));
const surete = (bits) => (bits < 0.5 ? "Sûr de lui." : `Il hésite, comme entre ${Math.max(2, Math.round(2 ** bits))} choix.`);

// Ce qui l'a poussé ou retenu, en phrases. Kregg refait son choix en cachant un élément à la fois : l'écart est ce que l'élément pesait.
function raisonsDe(e) {
  const quoi = (j, u) => (j < 6 ? `${G.noms[u]} dans son deck` : j < 12 ? `${G.noms[u]} en face` : ["la carte", "le score", "son énergie et ses relances", "ses autres cartes en main"][j - 12]);
  const lignes = e.c[12].filter((r) => Math.abs(r[2]) >= 0.005 || Math.abs(r[3]) >= 0.005), fortes = lignes.filter((r) => Math.abs(r[2]) >= 0.03).slice(0, 4);
  const pousse = (plusieurs, v) => (v > 0 ? (plusieurs ? "l'y poussent" : "l'y pousse") : plusieurs ? "l'en retiennent" : "l'en retient") + (Math.abs(v) > 0.25 ? "" : " un peu");
  const majuscule = (t) => t[0].toUpperCase() + t.slice(1);
  return [fortes.length ? el("ul", { class: "motifs" }, fortes.map(([j, u, envie]) => el("li", { class: envie > 0 ? "pour" : "malgre" }, j < 12 ? portrait(G.noms[u]) : null, el("span", {}, `${majuscule(quoi(j, u))} ${pousse(j === 15, envie)}`), el("b", {}, points(envie, 0)))))
    : el("p", { class: "aide" }, "Aucun élément ne change son choix à lui seul."),
  lignes.length ? el("details", {}, el("summary", {}, "Tous les chiffres"), el("div", { class: "defile" }, el("table", { class: "liste raisons" }, el("tr", {}, el("th", {}, enTeteAide("Élément", "Ce que Kregg voit. Il refait son choix en le cachant, pour savoir combien il pèse.")), el("th", {}, enTeteAide("Son envie", "De combien de points l'élément augmente ou réduit son envie de jouer ce coup.")), el("th", {}, enTeteAide("Ses chances", "De combien de points l'élément change ses chances estimées de gagner le match."))),
    lignes.map(([j, u, envie, espoir]) => el("tr", {}, el("td", {}, j < 12 ? el("span", { class: "unite-lien" }, portrait(G.noms[u]), `${G.noms[u]} ${j < 6 ? "(à lui)" : "(en face)"}`) : majuscule(quoi(j, u))), el("td", { class: "n" }, points(envie)), el("td", { class: "n" }, points(espoir))))))) : null];
}

// Ce que ses autres matchs en disent : cette place, ce Gear ou cette amélioration, contre l'autre choix envisagé.
function enGeneral(e, unites) {
  const [genre, u, quoi] = e.c.slice(2, 5), pose = [2, 5].includes(genre), sujet = pose ? "cases" : { 3: "tiers", 4: "gears" }[genre];
  if (!sujet || !G.noms[u]) return null;
  const memes = e.c[11].filter((a) => a[1] === u && a[2] !== quoi && (pose ? [2, 5].includes(a[0]) : a[0] === genre)), a = genre === 3 ? quoi - 1 : quoi, b = memes.length ? (genre === 3 ? memes[0][2] - 1 : memes[0][2]) : null;
  if (genre === 3 && e.mienne.find((x) => x[0] === u)?.[2]) return null;       // les chiffres ne portent que sur la première amélioration
  const x = expliquer({ i: u, p: POURQUOI.unites[u], fiche: unites[u], unites }, sujet, a, b);
  if (x.vide) return null;
  return [el("h3", {}, "Dans ses autres matchs"), el("p", { class: "aide" }, x.verdict), el("ul", { class: "motifs" }, [...x.raisons.slice(0, 2).map(([, sens, t]) => el("li", { class: sens === true ? "pour" : sens === false ? "malgre" : null }, t)), ...x.suite.slice(0, 1).map((t) => el("li", {}, t))]),
    el("p", {}, el("a", { href: `#labo/pourquoi/${encodeURIComponent(G.noms[u])}/${sujet}/${a}${b === null ? "" : "/" + b}` }, "Voir en détail"))];
}

function panneauCoup(m, e, unites) {
  const [, camp, genre, u, quoi, , , , chance, part, entropie, autres] = e.c, coup = [genre, u, quoi];
  return [el("h2", {}, iconeCoup(coup), direCoup(camp, coup)), el("p", { class: "aide" }, `Kregg ${CAMP[camp]}, manche ${e.manche}.`),
    el("h3", {}, "Ce qu'il a envisagé"), barresChoix([[iconeCoup(coup), direCoup(camp, coup), part, true], ...autres.map((a) => [iconeCoup(a), direCoup(camp, a), a[3], false])]),
    el("p", { class: "aide" }, surete(entropie), part < Math.max(0, ...autres.map((a) => a[3])) ? " Ce n'était pas son premier choix : dans ces matchs, il tire au sort selon ses envies, pour varier." : ""),
    el("div", { class: "chances" }, el("span", {}, "Il pense gagner le match à ", el("b", {}, pourcent(chance))), el("div", { class: camp ? "rouge" : null }, el("i", { style: `width:${chance * 100}%` }))),
    el("h3", {}, "Ce qui le décide"), raisonsDe(e), enGeneral(e, unites)];
}

function panneauCombat(m, e) {
  const c = e.combat, lien = "#" + [G.cartes[m.carte], ...c.equipes.flatMap((equipe, camp) => equipe.map(([u, n, t, g]) => [G.noms[u], ...lieuBleu(camp, n), [1, 2, 3].filter((i) => t >> (i - 1) & 1).join(""), g ? G.gears[g - 1] : ""].join(".")))].map(encodeURIComponent).join("~");
  const gagnant = c.gagnant, perdant = gagnant < 0 ? -1 : 1 - gagnant, p = perdant < 0 ? null : c.camps[perdant];
  const reste = [0, 1].map((k) => 3 - m.manches.slice(0, e.manche).filter((x) => x.gagnant !== k).length), fini = e.manche === m.manches.length;
  return [el("h2", {}, el("span", { class: "icone-coup combat" }, icone("b-combat")), gagnant < 0 ? "Combat nul" : `Kregg ${CAMP[gagnant]} gagne le combat${fini ? " et le match" : ""}`), fini ? el("p", {}, `Il lui reste ${Math.max(...reste)} cœur${Math.max(...reste) > 1 ? "s" : ""}.`) : null,
    el("p", { class: "aide" }, `Manche ${e.manche}, ${virgule(c.duree / 1000)} s. Avant le combat, le bleu pensait gagner le match à ${pourcent(c.camps[0][7])}, le rouge à ${pourcent(c.camps[1][7])}.`),
    p && p[3] ? el("p", { class: "note" }, p[4] ? `Le ${CAMP[perdant]} pouvait gagner, en connaissant l'équipe d'en face : ${p[4]} autre${p[4] > 1 ? "s" : ""} place${p[4] > 1 ? "s" : ""} sur ${p[3]} essayées suffisai${p[4] > 1 ? "en" : ""}t${p[5] !== 255 ? `, par exemple ${G.noms[p[5]]} en ${nomLieu(perdant, p[6])}` : ""}.` : `Aucune des ${p[3]} autres places essayées, une unité à la fois, ne sauvait le ${CAMP[perdant]}.`) : null,
    c.autre !== c.gagnant ? el("p", { class: "note" }, "Combat fragile : si l'autre camp avait agi en premier, le résultat aurait changé.") : null,
    el("p", {}, el("a", { class: "gros-bouton", href: D.simulateur + lien }, "Ouvrir dans le simulateur")),
    el("div", { class: "defile" }, el("table", { class: "liste" }, el("tr", {}, [["Unité", "Bleu ou rouge : la couleur du bord dit son camp."], ["Dégâts", "Les dégâts qu'elle a faits pendant ce combat."], ["Reçus", "Les dégâts qu'elle a pris."], ["Soins", "Les PV qu'elle a rendus."], ["Élim.", "Les ennemis qu'elle a éliminés."], ["PV à la fin", "Ce qui lui restait, sur son maximum."]].map((t) => el("th", {}, enTeteAide(...t)))), c.equipes.flatMap((equipe, camp) => [...equipe].sort((a, b) => b[6] - a[6]).map((a) => el("tr", {},
      el("td", { style: `border-left:4px solid ${camp ? "#dc4a4b" : "#338ced"}` }, lienUnite(G.noms[a[0]])), [a[6], a[7], a[8], a[9]].map((v) => el("td", { class: "n" }, v)), el("td", { class: "n" }, a[5] ? `${a[10]} / ${a[11]}` : "éliminée"))))))];
}

PAGES.matchs = async (numero, place) => {
  const cle = (l) => ({ suspens: -l[7], surprise: -l[8], long: -l[3] * 1000 - l[6], numero: l[0] })[vueMatch.tri];
  const choisir = () => G.parties.filter((l) => (vueMatch.carte === "" || l[1] === +vueMatch.carte) && (vueMatch.unite === "" || l[4].includes(+vueMatch.unite) || l[5].includes(+vueMatch.unite))).sort((a, b) => cle(a) - cle(b));
  if (!G.parties.length) return [titre("Matchs commentés", "Pas encore de match à montrer.")];
  let n = G.parties.some((l) => l[0] === +numero) && numero ? +numero : choisir()[0]?.[0] ?? G.parties[0][0];
  let m, etapes, ici = 0;
  const [unites] = await Promise.all([charger("unites.json"), charger("pourquoi.json").then((p) => { POURQUOI = p; })]);
  const listeBoite = el("ul", { class: "liste-parties" }), pensee = el("div", { class: "pensee" });
  // L'écran du jeu. Le cadre du combat reste en place : le recréer le rechargerait à chaque étape.
  const hautJeu = el("div", { class: "haut-jeu" }), grilleMatch = el("table", { id: "vu", class: "cases-sol", "aria-label": "Plateau" }, el("tbody", {}, [0, 1, 2, 3, 4, 5, 6, 7].map((y) => el("tr", {}, [0, 1, 2, 3, 4].map((x) => { const td = el("td", {}); td.dataset.nom = nomCase(x, y); return td; }))))), plateau = el("div", { class: "cadre-arene" }, grilleMatch), basJeu = el("div", { class: "bas-jeu" });
  const film = el("iframe", { class: "film-jeu", title: "Le combat", hidden: true }), ecran = el("div", { class: "ecran-jeu" }, hautJeu, plateau, film, basJeu);
  const table = el("div", {}, ecran, el("div", { class: "filtres sous-jeu" }, choix([[0, "Bleu en bas"], [1, "Rouge en bas"]], vueMatch.bas, (v) => { vueMatch.bas = +v; montrer(); }, "De quel côté regarder")));
  let filmPret = null, mancheVue = null, matchVu = null;
  // L'arène en 3D, la même que dans le simulateur (voir arene/plateau.js).
  let arene = null, scene = null;
  const arenePrete = import(D.arene).then((x) => { arene = x; scene = x.creerScene(plateau, grilleMatch, { gear: (cle) => D.gears[cle].image, symbole: (nom, t) => D.tiers[nom][t - 1], visage: (nom) => D.images[nom] }); }).catch(console.error);
  const recevoir = (ev) => {
    if (!film.isConnected) { if (filmPret) window.removeEventListener("message", recevoir); return; }
    if (ev.origin !== location.origin || ev.source !== film.contentWindow) return;
    if (ev.data === "pret") filmPret.ok();
    if (ev.data === "fini" && vueMatch.lecture) suivant(900);
  };
  async function filmer(m, e) {
    if (!filmPret) { let ok; const p = new Promise((r) => { ok = r; }); filmPret = { ok, p }; window.addEventListener("message", recevoir); film.src = D.simulateur + "?match"; }
    const ici0 = ici, n0 = n, bas = vueMatch.bas;
    await filmPret.p;
    if (ici !== ici0 || n !== n0 || bas !== vueMatch.bas || !film.isConnected) return;
    const equipes = e.combat.equipes.flatMap((equipe, camp) => equipe.map(([u, k, t, g]) => { const [x, y] = lieuBleu(camp, k); return { nom: G.noms[u], x, y, tiers: [1, 2, 3].filter((i) => t >> (i - 1) & 1), gear: g ? G.gears[g - 1] : null }; }));
    film.contentWindow.postMessage({ carte: G.cartes[m.carte], equipes, premier: e.combat.premier, tourne: vueMatch.bas === 1, jeu: true }, location.origin);
  }

  const lister = () => {
    const l = choisir();
    listeBoite.replaceChildren(...(l.length ? l.map(([num, carte, gagnant, , a, b, , , , suite]) => el("li", {}, el("button", { type: "button", class: gagnant === 2 ? "rouge" : null, "aria-pressed": String(num === n), onclick: () => ouvrir(num, 0) },
      el("span", { class: "face" }, a.map((u) => portrait(G.noms[u], ""))), el("span", { class: "face" }, b.map((u) => portrait(G.noms[u], ""))),
      el("small", { class: "aide" }, `${G.cartes[carte]}, ${[...suite].filter((s) => s === "0").length} - ${[...suite].filter((s) => s === "1").length}`)))) : [el("li", { class: "aide" }, "Aucun match de ce genre.")]));
  };
  async function ouvrir(num, etape) {
    arreter();
    n = num;
    const recu = await charger(`match-${num}.json`);
    if (n !== num) return;
    m = recu; etapes = etapesDuMatch(m);
    lister();
    aller(etape);
  }
  function aller(k) {
    ici = Math.max(0, Math.min(etapes.length - 1, k));
    history.replaceState(null, "", `#matchs/${n}/${ici}`);
    montrer();
  }
  function montrer() {
    const e = etapes[ici], bas = vueMatch.bas, finies = m.manches.slice(0, e.manche - 1), dessin = D.plateaux[G.cartes[m.carte]], carte = bas ? [...dessin].reverse().map((l) => [...l].reverse().join("")) : dessin;
    const plaque = (camp) => el("div", { class: "plaque" }, el("span", { class: "tete" + (camp ? " rouge" : "") }, "K"), el("div", {}, el("b", {}, "Kregg " + CAMP[camp]), coeursMatch(3 - finies.filter((c) => c.gagnant !== camp).length)));
    hautJeu.replaceChildren(plaque(1 - bas), el("div", { class: "plaque droite" }, el("b", {}, "Manche " + e.manche), el("span", {}, e.combat ? `${virgule(e.combat.duree / 1000)} s` : "Préparation")));
    film.hidden = !e.combat; plateau.style.visibility = e.combat ? "hidden" : "";
    ecran.classList.toggle("en-combat", Boolean(e.combat));

    // --- Le plateau
    const vues = [], marques = [], cellule = (x, y) => grilleMatch.rows[y].cells[x], entourer = (x, y, quelle) => marques.push({ x, y, quelle });
    grilleMatch.querySelectorAll("td").forEach((td) => td.removeAttribute("data-aide"));
    if (!e.combat) {
      const deja = new Set(e.manche > 1 ? m.manches[e.manche - 2].equipes[e.camp].map((u) => u[0]) : []);
      const poser = (camp, u, part = false) => {
        const [x, y] = lieu(camp, u[1]), a = figurineMatch(camp, u, [x, y], part);
        if (part) a.cle = "part";                  // là où elle était avant de bouger
        vues.push(a); cellule(x, y).dataset.aide = aideMatch(camp, a);
        if (camp === e.camp && !deja.has(u[0]) && !part) entourer(x, y, "VERT");
      };
      e.autre.forEach((u) => poser(1 - e.camp, u));
      e.mienne.forEach((u) => poser(e.camp, u, e.c[2] === 5 && u[0] === e.c[3]));
      if (e.c[2] === 2 || e.c[2] === 5) poser(e.camp, [e.c[3], e.c[4], ...(e.c[2] === 5 ? e.mienne.find((u) => u[0] === e.c[3]).slice(2) : [0, 0])]);
      const cible = [3, 4].includes(e.c[2]) && e.mienne.find((u) => u[0] === e.c[3]);
      if (cible) entourer(...lieu(e.camp, cible[1]), "JAUNE");
      const neuf = matchVu !== n + "/" + bas, nouvelle = mancheVue !== n + "/" + e.manche, numero = e.manche;
      matchVu = n + "/" + bas;
      arenePrete.then(() => {
        if (!scene || etapes[ici] !== e) return;
        scene.montrer({ terrain: carte, unites: vues, marques: marques.map(({ x, y, quelle }) => ({ x, y, couleur: arene[quelle], alpha: 1, vide: true })), icones: false }, neuf);
        if (nouvelle) arene.annoncerManche(plateau, numero);
      });
    }

    // --- Le bas de l'écran : la main, l'énergie, les relances, les Gears et GO, de celui qui joue
    if (e.combat) { basJeu.replaceChildren(plaque(bas)); filmer(m, e); }
    else {
      const [, camp, genre, u, quoi, energie, relances, main] = e.c, jouee = [2, 3, 6].includes(genre) ? main.indexOf(u) : -1, dispo = m.gears[camp].filter((g) => g && !e.mienne.some((a) => a[3] === g));
      basJeu.replaceChildren(plaque(bas), el("span", { class: "aqui" + (camp ? " rouge" : "") }, `Kregg ${CAMP[camp]} joue`),
        el("div", { class: "main-jeu" }, main.map((x, i) => (G.noms[x] ? el("div", { class: "carte-jeu" + (i === jouee ? " joue" : ""), "data-aide": `${G.noms[x]}\n${e.mienne.some((a) => a[0] === x) ? "Déjà posée : la carte sert à l'améliorer" : "Coûte " + unites[x].cout}` }, portrait(G.noms[x], ""), el("b", {}, unites[x].cout), el("small", {}, G.noms[x])) : el("div", { class: "carte-jeu vide" })))),
        el("div", { class: "energie-jeu", "data-aide": `Énergie : ${energie}` }, el("b", {}, energie), el("div", {}, el("i", { style: `width:${Math.min(100, energie * 10)}%` }))),
        el("div", { class: "relances-jeu" + (genre === 1 ? " joue" : ""), "data-aide": `Relances : ${relances}` }, icone("b-relancer"), el("b", {}, relances)),
        el("div", { class: "etui", "data-aide": "Ses Gears pas encore donnés" }, dispo.map((g) => el("span", { class: genre === 4 && quoi === g ? "joue" : null, "data-aide": `${NOM_GEAR(G.gears[g - 1])}\n${D.effets_gears[G.gears[g - 1]] ?? ""}` }, imageGear(G.gears[g - 1], "")))),
        el("div", { class: "go-jeu" + (genre === 0 ? " joue" : "") }, "GO"));
    }
    mancheVue = n + "/" + e.manche;

    const bouton = (id, texte, f, eteint) => el("button", { type: "button", "aria-label": texte, title: texte, disabled: eteint, onclick: f }, icone(id));
    const fil = el("div", { class: "fil" }, m.manches.map((c, i) => [0, 1].map((camp) => el("div", { class: "tour" + (camp ? " rouge" : "") }, el("b", {}, camp ? "" : "Manche " + (i + 1)),
      etapes.map((x, k) => [x, k]).filter(([x]) => x.manche === i + 1 && (x.combat ? camp === 1 : x.camp === camp)).map(([x, k]) => { const nom = x.combat ? "Combat" : direCoup(x.camp, x.c.slice(2, 5)); return el("button", { type: "button", "aria-label": nom, "data-aide": nom, "aria-current": k === ici ? "true" : null, onclick: () => { arreter(); aller(k); } }, x.combat ? el("span", { class: "icone-coup signe combat" }, icone("b-combat")) : iconeCoup(x.c.slice(2, 5))); })))));
    const ancien = pensee.querySelector(".fil")?.scrollTop ?? 0;
    pensee.replaceChildren(...[el("div", { class: "barre", id: "lecteur" }, el("button", { type: "button", "aria-label": "Coup précédent", disabled: ici === 0, onclick: () => { arreter(); aller(ici - 1); } }, "◀\uFE0E"),
      bouton(vueMatch.lecture ? "b-pause" : "b-lire", vueMatch.lecture ? "Pause" : "Lire le match", lire), el("button", { type: "button", "aria-label": "Coup suivant", disabled: ici === etapes.length - 1, onclick: () => { arreter(); aller(ici + 1); } }, "▶\uFE0E"),
      el("span", { class: "aide" }, `Étape ${ici + 1} sur ${etapes.length}`)), fil, e.combat ? panneauCombat(m, e) : panneauCoup(m, e, unites)].flat(9).filter(Boolean));
    fil.scrollTop = ancien;
    const actif = fil.querySelector("[aria-current]"), h = actif.offsetTop - fil.offsetTop;
    if (h < fil.scrollTop || h > fil.scrollTop + fil.clientHeight - 40) fil.scrollTop = h - fil.clientHeight / 2;
  }
  // Lire le match : 1,5 s par décision. Un combat se regarde jusqu'au bout (son cadre prévient quand il est fini).
  function arreter() { clearTimeout(vueMatch.lecture); vueMatch.lecture = null; }
  function suivant(delai) {
    clearTimeout(vueMatch.lecture);
    vueMatch.lecture = setTimeout(() => {
      if (!table.isConnected || ici === etapes.length - 1) { arreter(); if (table.isConnected) montrer(); return; }
      suivant(etapes[ici + 1].combat ? 180000 : 1500);
      aller(ici + 1);
    }, delai);
  }
  function lire() {
    if (vueMatch.lecture) { arreter(); montrer(); return; }
    if (ici === etapes.length - 1) ici = -1;
    suivant(0);
  }
  PAGES.matchs.touche = (pas) => { arreter(); aller(ici + pas); };
  const filtre = (cleFiltre, options, nom) => liste(options, vueMatch[cleFiltre], (v) => { vueMatch[cleFiltre] = v; lister(); }, nom);
  await ouvrir(n, +place || 0);
  return [titre("Matchs commentés", "Kregg contre lui-même, comme dans le jeu. Pour chaque décision : ce qu'il a envisagé, ce qui le décide, et ce qu'en disent ses autres matchs. Quand il change plusieurs fois une unité de place, seule la dernière est montrée."),
    el("div", { class: "filtres" }, filtre("tri", [["suspens", "Les plus renversants"], ["surprise", "Les plus surprenants"], ["long", "Les plus longs"], ["numero", "Dans l'ordre"]], "Trier"),
      filtre("carte", [["", "Toutes les cartes"], ...G.cartes.map((c, i) => [i, c])], "Carte"), filtre("unite", [["", "Toutes les unités"], ...G.noms.map((x, i) => [i, x]).sort((a, b) => a[1].localeCompare(b[1]))], "Unité")),
    el("div", { class: "table-matchs" }, listeBoite, table, pensee)];
};
document.addEventListener("keydown", (ev) => {
  if (!location.hash.startsWith("#matchs") || ev.target.matches("input, select") || ev.ctrlKey || ev.altKey || ev.metaKey) return;
  if (ev.key === "ArrowLeft") PAGES.matchs.touche?.(-1);
  if (ev.key === "ArrowRight") PAGES.matchs.touche?.(1);
});
