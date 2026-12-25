// La page « Ses progrès » de Kregg : comment il joue, et comment il a changé pendant l'entraînement.
PAGES.progres = async () => {
  const [e, unites] = await Promise.all([charger("evolution.json"), charger("unites.json")]);
  const tri = unites.map((u, i) => [u.victoires, i]).sort((a, b) => b[0] - a[0]).map(([, i]) => i), choisies = [tri[0], tri[1], tri[2], tri[tri.length - 1]];
  const mesures = { victoires: ["Victoires dans le deck", 0.5], presence: ["Présence à la fin du match"], equipee: ["Porte un Gear"], ligne: ["Place moyenne (1 = devant)"] };
  let mesure = "victoires";
  const X = (v) => (v >= 1e6 ? virgule(v / 1e6) + " M" : nombre(v / 1000) + " k") + " matchs", graphe = el("div"), liste_ = el("div", { class: "filtres" });
  const dessiner = () => {
    graphe.replaceChildren(courbes({ titreX: "Entraînement", titreY: mesures[mesure][0], lireX: X, lireY: (v) => (mesure === "ligne" ? virgule(v) : pourcent(v)), repere: mesures[mesure][1], hauteur: 320,
      series: choisies.map((i, k) => ({ nom: G.noms[i], couleur: COULEURS[k], valeurs: e.map((p) => ({ x: p.matchs, y: p[mesure][i] })) })) }));
    liste_.replaceChildren(...choisies.map((i, k) => el("button", { type: "button", class: "tag role", style: "--c:" + COULEURS[k], onclick: () => { if (choisies.length > 1) { choisies.splice(k, 1); dessiner(); } } }, G.noms[i] + " ×")),
      choisies.length < 5 ? liste([["", "Ajouter une unité…"], ...G.noms.map((n, i) => [i, n]).filter(([i]) => !choisies.includes(i)).sort((a, b) => a[1].localeCompare(b[1]))], "", (v) => { choisies.push(+v); dessiner(); }, "Ajouter une unité") : null);
  };
  dessiner();
  const seule = (nom, aide, cle, lire, reste = {}) => bloc(nom, aide, courbes({ titreX: "Entraînement", titreY: nom, lireX: X, lireY: lire, series: [{ nom, couleur: COULEURS[0], valeurs: e.map((p) => ({ x: p.matchs, y: p[cle] ?? null })) }], hauteur: 210, ...reste }));
  const etapes = [["L'instinct", "Un réseau de neurones propose des coups et estime ses chances. Il a appris seul, en jouant contre lui-même."],
    ["La réflexion", "Il imagine des équipes que tu pourrais poser, essaie des milliers de combats, et garde le plan qui marche le mieux contre toutes."],
    ["Les relances", "Il compare ce plan à ce qu'il peut espérer avec de nouvelles cartes."]];
  return [titre("Ses progrès", `${nombre(G.entrainement)} matchs d'entraînement. ${e.length} de ses versions ont rejoué ${nombre(e[0]?.sur ?? 0)} matchs chacune pour ces mesures : son instinct seul, sans la réflexion.`),
    el("div", { class: "a-retenir etapes-kregg" }, etapes.map(([nom, texte], i) => el("div", {}, el("b", { class: "rang-etape" }, i + 1), el("span", {}, el("strong", {}, nom), " : " + texte)))),
    bloc("Ses goûts, unité par unité", "Compare jusqu'à cinq unités. Clique sur un nom pour l'enlever.", el("div", { class: "filtres" }, choix(Object.entries(mesures).map(([k, v]) => [k, v[0]]), mesure, (v) => { mesure = v; dessiner(); }, "Mesure")), liste_, graphe),
    colonnes(seule("Son niveau", "Comme aux échecs : 200 points de plus = environ 76 % de victoires. La première version mesurée vaut 0.", "niveau", (v) => Math.round(v)),
      seule("Ses hésitations", "En bits : 1 = il hésite entre 2 choix, 3 = entre 8. Plus c'est bas, plus il est sûr de lui.", "hesitation", (v) => virgule(v)),
      seule("Sa lucidité", "0 % : ses estimations ne valent pas mieux qu'un pile ou face. 100 % : il devinerait toujours le gagnant, ce qui est impossible sans voir le jeu d'en face.", "confiance", (v) => pourcent(v)),
      seule("Relances par match", "Combien de fois il change ses cartes.", "relances", (v) => virgule(v)),
      seule("Durée d'un combat", "En secondes.", "duree", (v) => virgule(v)), seule("Longueur d'un match", "En manches.", "manches", (v) => virgule(v, 2)))];
};
