// La page « Matchs commentés » : chaque décision de Lorelei, ce qu'elle a hésité à faire, et ce qui l'a poussée.
// Elle joue les deux camps. Le camp bleu est toujours en bas.
const vueMatch = { carte: "", unite: "", tri: "suspens", lecture: null };
const lieu = (camp, n) => (camp ? [4 - (n % 5), 3 - Math.floor(n / 5)] : [n % 5, 4 + Math.floor(n / 5)]);
const nomLieu = (camp, n) => nomCase(...lieu(camp, n));
const CAMP = ["bleue", "rouge"];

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

function pionMatch(camp, [u, , tiers, gear], classe = "") {
  const nom = G.noms[u], t = [1, 2, 3].filter((i) => tiers >> (i - 1) & 1);
  return el("div", { class: `pion ${camp ? "rouge" : ""} ${classe}`, "data-aide": `${nom}\n${t.length ? "Améliorations : " + t.map((i) => "T" + i).join(", ") : "Aucune amélioration"}${gear ? `\nGear : ${NOM_GEAR(G.gears[gear - 1])}` : ""}` },
    portrait(nom, ""), gear ? imageGear(G.gears[gear - 1], "gear-pose") : null, el("span", { class: "tiers" }, t.map((i) => imageTier(nom, i, ""))));
}

// Le match, étape par étape : ce que voit celle qui décide.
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
const surete = (bits) => (bits < 0.5 ? "Sûre d'elle." : `Elle hésite, comme entre ${Math.max(2, Math.round(2 ** bits))} choix.`);

// Ce qui l'a poussée ou retenue, du plus fort au plus faible.
function raisonsDe(e) {
  const noms = ["la carte", "le score", "son énergie et ses relances", "ses autres cartes en main"];
  const lignes = e.c[12].filter((r) => Math.abs(r[2]) >= 0.005 || Math.abs(r[3]) >= 0.005);
  if (!lignes.length) return el("p", { class: "aide" }, "Rien ne pèse nettement : aucun élément ne change son choix à lui seul.");
  return el("div", { class: "defile" }, el("table", { class: "liste raisons" }, el("tr", {}, el("th", {}, "Élément"), el("th", { "data-aide": "Son envie\nDe combien de points l'élément augmente ou réduit son envie de jouer ce coup" }, "Son envie"), el("th", { "data-aide": "Ses chances\nDe combien de points l'élément change ses chances estimées de gagner le match" }, "Ses chances")),
    lignes.map(([j, u, envie, espoir]) => el("tr", {}, el("td", {}, j < 12 ? el("span", { class: "unite-lien" }, portrait(G.noms[u]), `${G.noms[u]} ${j < 6 ? "(à elle)" : "(en face)"}`) : noms[j - 12][0].toUpperCase() + noms[j - 12].slice(1)),
      el("td", { class: "n" }, points(envie)), el("td", { class: "n" }, points(espoir))))));
}

function panneauCoup(m, e) {
  const [, camp, genre, u, quoi, energie, relances, main, chance, part, entropie, autres] = e.c, coup = [genre, u, quoi];
  return [el("h2", {}, iconeCoup(coup), direCoup(camp, coup)), el("p", { class: "aide" }, `Lorelei ${CAMP[camp]}, manche ${e.manche}. ${energie} énergie, ${relances} relance${relances > 1 ? "s" : ""}.`),
    el("h3", {}, "Ce qu'elle a envisagé"), barresChoix([[iconeCoup(coup), direCoup(camp, coup), part, true], ...autres.map((a) => [iconeCoup(a), direCoup(camp, a), a[3], false])]),
    el("p", { class: "aide" }, surete(entropie), part < Math.max(0, ...autres.map((a) => a[3])) ? " Ce n'était pas son premier choix : dans ces matchs, elle tire au sort selon ses envies, pour varier." : ""),
    el("div", { class: "chances" }, el("span", {}, "Elle pense gagner le match à ", el("b", {}, pourcent(chance))), el("div", {}, el("i", { style: `width:${chance * 100}%` }))),
    el("h3", { style: "margin-top:16px" }, "Pourquoi"), raisonsDe(e),
    el("h3", { style: "margin-top:16px" }, "Ses cartes"), el("div", { class: "main-ia" }, main.map((x) => (G.noms[x] ? el("span", {}, portrait(G.noms[x], ""), el("small", {}, G.noms[x])) : el("span", { class: "vide" }, el("small", {}, "vide")))),
      m.gears[camp].filter((g) => g && !e.mienne.some((a) => a[3] === g)).map((g) => el("span", {}, imageGear(G.gears[g - 1], ""), el("small", {}, NOM_GEAR(G.gears[g - 1])))))];
}

function panneauCombat(m, e) {
  const c = e.combat, lien = "#" + [G.cartes[m.carte], ...c.equipes.flatMap((equipe, camp) => equipe.map(([u, n, t, g]) => [G.noms[u], ...lieu(camp, n), [1, 2, 3].filter((i) => t >> (i - 1) & 1).join(""), g ? G.gears[g - 1] : ""].join(".")))].map(encodeURIComponent).join("~");
  const gagnant = c.gagnant, perdant = gagnant < 0 ? -1 : 1 - gagnant, p = perdant < 0 ? null : c.camps[perdant];
  return [el("h2", {}, el("span", { class: "icone-coup combat" }, icone("b-combat")), gagnant < 0 ? "Combat nul" : `Lorelei ${CAMP[gagnant]} gagne le combat`),
    el("p", { class: "aide" }, `Manche ${e.manche}, ${virgule(c.duree / 1000)} s. Avant le combat, la bleue pensait gagner le match à ${pourcent(c.camps[0][7])}, la rouge à ${pourcent(c.camps[1][7])}.`),
    p && p[3] ? el("p", { class: "note" }, p[4] ? `La ${CAMP[perdant]} pouvait gagner : ${p[4]} autre${p[4] > 1 ? "s" : ""} place${p[4] > 1 ? "s" : ""} sur ${p[3]} essayées suffisai${p[4] > 1 ? "en" : ""}t${p[5] !== 255 ? `, par exemple ${G.noms[p[5]]} en ${nomLieu(perdant, p[6])}` : ""}.` : `Aucune des ${p[3]} autres places essayées, une unité à la fois, ne sauvait la ${CAMP[perdant]}.`) : null,
    c.autre !== c.gagnant ? el("p", { class: "note" }, `Combat fragile : si l'autre camp avait agi en premier, le résultat aurait changé.${c.premier ? " Le simulateur, où la bleue commence, montrera donc une autre fin." : ""}`) : null,
    el("p", {}, el("a", { class: "gros-bouton", href: D.simulateur + lien }, "Voir ce combat animé")),
    el("div", { class: "defile" }, el("table", { class: "liste" }, el("tr", {}, ["Unité", "Dégâts", "Reçus", "Soins", "Élim.", "PV à la fin"].map((t) => el("th", {}, t))), c.equipes.flatMap((equipe, camp) => [...equipe].sort((a, b) => b[6] - a[6]).map((a) => el("tr", {},
      el("td", { style: `border-left:4px solid ${camp ? "#dc4a4b" : "#338ced"}` }, lienUnite(G.noms[a[0]])), [a[6], a[7], a[8], a[9]].map((v) => el("td", { class: "n" }, v)), el("td", { class: "n" }, a[5] ? `${a[10]} / ${a[11]}` : "éliminée"))))))];
}

PAGES.matchs = async (numero, place) => {
  const cle = (l) => ({ suspens: -l[7], surprise: -l[8], long: -l[3] * 1000 - l[6], numero: l[0] })[vueMatch.tri];
  const choisir = () => G.parties.filter((l) => (vueMatch.carte === "" || l[1] === +vueMatch.carte) && (vueMatch.unite === "" || l[4].includes(+vueMatch.unite) || l[5].includes(+vueMatch.unite))).sort((a, b) => cle(a) - cle(b));
  if (!G.parties.length) return [titre("Matchs commentés", "Pas encore de match à montrer.")];
  let n = G.parties.some((l) => l[0] === +numero) && numero ? +numero : choisir()[0]?.[0] ?? G.parties[0][0];
  let m, etapes, ici = 0;
  const listeBoite = el("ul", { class: "liste-parties" }), table = el("div"), pensee = el("div", { class: "pensee" });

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
    const e = etapes[ici], finies = m.manches.slice(0, e.manche - 1), carte = D.plateaux[G.cartes[m.carte]];
    const cases = [0, 1, 2, 3, 4, 5, 6, 7].map((y) => [0, 1, 2, 3, 4].map((x) => { const td = el("td", {}, carte[y][x] !== "." ? icone("t-" + carte[y][x], "terrain") : null); td.dataset.nom = nomCase(x, y); return td; }));
    const poser = (camp, u, classe) => { const [x, y] = lieu(camp, u[1]); cases[y][x].append(pionMatch(camp, u, classe)); };
    if (e.combat) e.combat.equipes.forEach((equipe, camp) => equipe.forEach((u) => poser(camp, u, u[5] ? "" : "elimine")));
    else {
      e.autre.forEach((u) => poser(1 - e.camp, u, ""));
      e.mienne.forEach((u) => poser(e.camp, u, e.c[2] === 5 && u[0] === e.c[3] ? "elimine" : ""));
      if (e.c[2] === 2 || e.c[2] === 5) poser(e.camp, [e.c[3], e.c[4], e.c[2] === 5 ? e.mienne.find((u) => u[0] === e.c[3])[2] : 0, 0], "fantome");
      const cible = [3, 4].includes(e.c[2]) && e.mienne.find((u) => u[0] === e.c[3]);
      if (cible) { const [x, y] = lieu(e.camp, cible[1]); cases[y][x].classList.add("visee"); }
    }
    const bandeau = (camp) => el("div", { class: "bandeau" + (camp ? " rouge" : "") }, el("b", {}, "Lorelei " + CAMP[camp]), coeursMatch(3 - finies.filter((c) => c.gagnant !== camp).length),
      el("span", {}, e.combat ? "équipe du combat" : e.camp === camp ? "elle joue" : e.manche === 1 ? "au départ" : "vue au dernier combat"));
    const vu = el("table", { id: "vu", class: "grille", "aria-label": "Plateau" }, el("tbody", {}, cases.map((l) => el("tr", {}, l))));
    table.replaceChildren(bandeau(1), vu, bandeau(0), el("p", { class: "aide" }, el("a", { href: "#cartes/" + encodeURIComponent(G.cartes[m.carte]) }, G.cartes[m.carte])));

    const bouton = (id, texte, f, eteint) => el("button", { type: "button", "aria-label": texte, title: texte, disabled: eteint, onclick: f }, icone(id));
    const film = el("div", { class: "fil" }, m.manches.map((c, i) => [0, 1].map((camp) => el("div", { class: "tour" + (camp ? " rouge" : "") }, el("b", {}, camp ? "" : "Manche " + (i + 1)),
      etapes.map((x, k) => [x, k]).filter(([x]) => x.manche === i + 1 && (x.combat ? camp === 1 : x.camp === camp)).map(([x, k]) => { const nom = x.combat ? "Combat" : direCoup(x.camp, x.c.slice(2, 5)); return el("button", { type: "button", "aria-label": nom, "data-aide": nom, "aria-current": k === ici ? "true" : null, onclick: () => { arreter(); aller(k); } }, x.combat ? el("span", { class: "icone-coup signe combat" }, icone("b-combat")) : iconeCoup(x.c.slice(2, 5))); })))));
    const ancien = pensee.querySelector(".fil")?.scrollTop ?? 0;
    pensee.replaceChildren(...[el("div", { class: "barre", id: "lecteur" }, el("button", { type: "button", "aria-label": "Coup précédent", disabled: ici === 0, onclick: () => { arreter(); aller(ici - 1); } }, "◀\uFE0E"),
      bouton(vueMatch.lecture ? "b-pause" : "b-lire", vueMatch.lecture ? "Pause" : "Lire le match", lire), el("button", { type: "button", "aria-label": "Coup suivant", disabled: ici === etapes.length - 1, onclick: () => { arreter(); aller(ici + 1); } }, "▶\uFE0E"),
      el("span", { class: "aide" }, `Étape ${ici + 1} sur ${etapes.length}`)), film, e.combat ? panneauCombat(m, e) : panneauCoup(m, e)].flat(9).filter(Boolean));
    film.scrollTop = ancien;
    const actif = film.querySelector("[aria-current]"), h = actif.offsetTop - film.offsetTop;
    if (h < film.scrollTop || h > film.scrollTop + film.clientHeight - 40) film.scrollTop = h - film.clientHeight / 2;
  }
  function arreter() { clearInterval(vueMatch.lecture); vueMatch.lecture = null; }
  function lire() {
    if (vueMatch.lecture) { arreter(); montrer(); return; }
    if (ici === etapes.length - 1) ici = -1;
    vueMatch.lecture = setInterval(() => { if (!table.isConnected || ici === etapes.length - 1) { arreter(); if (table.isConnected) montrer(); } else aller(ici + 1); }, 1500);
    aller(ici + 1);
  }
  PAGES.matchs.touche = (pas) => { arreter(); aller(ici + pas); };
  const filtre = (cleFiltre, options, nom) => liste(options, vueMatch[cleFiltre], (v) => { vueMatch[cleFiltre] = v; lister(); }, nom);
  await ouvrir(n, +place || 0);
  return [titre("Matchs commentés", "Lorelei contre elle-même. Pour chaque décision : ce qu'elle a envisagé, ce qui l'a poussée, et ses chances estimées. Quand elle change plusieurs fois une unité de place, seule la dernière est montrée."),
    el("div", { class: "filtres" }, filtre("tri", [["suspens", "Les plus renversants"], ["surprise", "Les plus surprenants"], ["long", "Les plus longs"], ["numero", "Dans l'ordre"]], "Trier"),
      filtre("carte", [["", "Toutes les cartes"], ...G.cartes.map((c, i) => [i, c])], "Carte"), filtre("unite", [["", "Toutes les unités"], ...G.noms.map((x, i) => [i, x]).sort((a, b) => a[1].localeCompare(b[1]))], "Unité")),
    el("div", { class: "table-matchs" }, listeBoite, table, pensee)];
};
document.addEventListener("keydown", (ev) => {
  if (!location.hash.startsWith("#matchs") || ev.target.matches("input, select") || ev.ctrlKey || ev.altKey || ev.metaKey) return;
  if (ev.key === "ArrowLeft") PAGES.matchs.touche?.(-1);
  if (ev.key === "ArrowRight") PAGES.matchs.touche?.(1);
});
