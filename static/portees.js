// Montre sur le plateau ce qu'une unité peut atteindre : sa portée, et les cases de ses effets.
// Ce sont les mêmes cases que dans combat.py (go, chapeau, arriver, secousse...).
(function () {
  const PLEIN = "HREJX", CACHE_VUE = "HR";
  const dedans = ([x, y]) => x >= 0 && x < 5 && y >= 0 && y < 8;
  const toutes = [];
  for (let y = 0; y < 8; y++) for (let x = 0; x < 5; x++) toutes.push([x, y]);
  const ecart = (a, b) => Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]);
  const autour = (a, b) => Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]));

  // Vrai si aucune haie ni aucun rocher n'est entre a et b (voir « voit » dans combat.py).
  function voit(carte, a, b) {
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const long = Math.max(Math.abs(dx), Math.abs(dy)), court = Math.min(Math.abs(dx), Math.abs(dy));
    for (let i = 1; i < long; i++) {
      for (const j of [Math.floor((2 * i * court + long - 1) / (2 * long)), Math.floor((2 * i * court + long) / (2 * long))]) {
        const [x, y] = Math.abs(dx) >= Math.abs(dy) ? [a[0] + Math.sign(dx) * i, a[1] + Math.sign(dy) * j] : [a[0] + Math.sign(dx) * j, a[1] + Math.sign(dy) * i];
        if (CACHE_VUE.includes(carte[y][x])) return false;
      }
    }
    return true;
  }

  // u : { nom, camp, x, y, tiers, gear }. unites : toutes celles qu'on voit sur le plateau.
  // Rend une liste de zones : { genre, texte, cases }.
  window.portees = function (u, carte, portee, unites) {
    const ici = [u.x, u.y], devant = u.camp ? 1 : -1, droite = u.camp ? -1 : 1, t = (n) => u.tiers.includes(n);
    const zones = [], ajouter = (genre, texte, cases) => { cases = cases.filter(dedans); if (cases.length) zones.push({ genre, texte, cases }); };
    const occupee = ([x, y]) => unites.some((v) => v.x === x && v.y === y && !(v.x === u.x && v.y === u.y));
    const pleine = ([x, y]) => PLEIN.includes(carte[y][x]);
    const poussee = ([x, y]) => [[x, y + devant], [x + droite, y + devant], [x - droite, y + devant], [x + droite, y], [x - droite, y]].find((c) => dedans(c) && !occupee(c) && !pleine(c));

    if (["Archer", "Slinger"].includes(u.nom) && t(2)) portee += 3;
    if (u.nom === "Lobber" && t(1)) portee = 99;
    ajouter("portee", portee === 1 ? "Range: the tiles around it" : portee > 12 ? "Range: the whole board" : `Range: ${portee} tiles`,
      toutes.filter((c) => (portee === 1 ? autour(ici, c) === 1 : ecart(ici, c) > 0 && ecart(ici, c) <= portee && (u.nom === "Lobber" || voit(carte, ici, c)))));

    const saute = u.gear === "frog_charm";           // il annule la roulade, le chapeau et le miel (filmé)
    if (u.nom === "Haymaker" && carte[u.y][u.x] === "P") ajouter("racines", "On brambles: he doesn't roll", [ici]);
    else if (u.nom === "Haymaker" && !saute) {
      let depart = ici;
      const chemin = [1, 2, 3].map((n) => [u.x, u.y + n * devant]).filter(dedans);
      ajouter("passage", "Rolls through and hurts (5 DMG)", chemin);
      for (const c of [...chemin].reverse()) {
        if (!occupee(c) && !pleine(c)) { depart = c; break; }
        const libre = poussee(c);
        if (libre) {
          depart = pleine(c) ? libre : c;
          break;
        }
      }
      ajouter("arrivee", "Where he lands", [depart]);
    }
    if (u.nom === "Scarecrow") ajouter("provoque", `Taunts at the start of the fight, for ${t(1) ? 5 : 2}s`,
      toutes.filter(([x, y]) => Math.abs(x - u.x) <= 1 && (y - u.y) * devant >= 1 && (y - u.y) * devant <= (t(2) ? 5 : 3)));
    if (u.nom === "Root Wizard") {
      ajouter("racines", `Roots: 6 DMG and ${t(1) ? 5 : 3}s rooted`, [[u.x, u.y + 4 * devant]]);
      if (t(3)) ajouter("bouclier", "Allies on each side: +10 Shield", [[u.x - 1, u.y], [u.x + 1, u.y]]);
    }
    if (u.nom === "Garden Gnome" && !saute) {
      const ligne = [];
      for (let y = u.y + devant; y >= 0 && y < 8; y += devant) { ligne.push([u.x, y]); if (CACHE_VUE.includes(carte[y][u.x])) break; }
      ajouter("bombe", `Hat: ${t(1) ? 20 : 12} DMG to the first enemy in line`, ligne);
    }
    if (u.nom === "Beekeeper" && !saute) ajouter("miel", `Honey: heals ${t(1) ? 3 : 2} HP per second`, toutes.filter((c) => autour(ici, c) <= 1));
    if (u.nom === "Juggernut") ajouter("bombe", `SPECIAL! ${t(2) ? 10 : 4} DMG and stuns`, toutes.filter((c) => ecart(ici, c) <= (t(1) ? 3 : 2)));
    if (u.nom === "Seedling") ajouter("bombe", `Explodes when defeated: ${t(1) ? 15 : 10} DMG and stuns`, toutes.filter((c) => ecart(ici, c) <= (t(2) ? 3 : 2)));
    if (u.nom === "Frog Witch") ajouter("arrivee", "SPECIAL! her skeletons come out here",
      [[u.x - 1, u.y], [u.x + 1, u.y], ...(t(1) ? [[u.x, u.y - 1], [u.x, u.y + 1]] : [])].filter((c) => dedans(c) && !pleine(c)));
    if (u.nom === "Vagabond") ajouter("passage", "Isolated if no ally is here: double damage", toutes.filter((c) => autour(ici, c) === 1));

    if (u.gear === "acorn_bomb") {
      const [x, y] = [u.x, u.y + 3 * devant];
      ajouter("bombe", "Acorn Bomb: 6 DMG", [[x, y], [x - 1, y], [x + 1, y], [x, y - 1], [x, y + 1]]);
    }
    if (saute) {
      const c = [1, 2, 3].map((n) => [u.x, u.y + n * devant]);
      const libre = (k) => dedans(k) && !occupee(k) && !pleine(k);
      const saut = libre(c[2]) ? c[2] : (dedans(c[2]) && poussee(c[2])) || (libre(c[1]) && c[1]) || (libre(c[0]) && c[0]);
      const perdu = { "Haymaker": " (without rolling)", "Garden Gnome": " (without throwing his hat)", "Beekeeper": " (without dropping honey)" }[u.nom] || "";
      if (saut) ajouter("arrivee", "Frog Charm: jumps here" + perdu, [saut]);
    }
    return zones;
  };

  // cellule(x, y) rend l'élément de la case. Sans zones : efface tout.
  window.montrerPortees = function (cellule, legende, zones, nom) {
    toutes.forEach(([x, y]) => cellule(x, y).querySelectorAll(".zone").forEach((z) => z.remove()));
    zones.forEach((z) => z.cases.forEach(([x, y]) => {
      const marque = document.createElement("i");
      marque.className = `zone zone-${z.genre}`;
      cellule(x, y).append(marque);
    }));
    legende.replaceChildren();
    if (!zones.length) return;
    const titre = document.createElement("b");
    titre.textContent = nom;
    legende.append(titre, ...zones.map((z) => {
      const ligne = document.createElement("span"), marque = document.createElement("i");
      marque.className = `zone zone-${z.genre}`;
      ligne.append(marque, z.texte);
      return ligne;
    }));
  };
})();
