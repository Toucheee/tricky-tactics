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
    ajouter("portee", portee === 1 ? "Portée : les cases autour" : portee > 12 ? "Portée : tout le plateau" : `Portée : ${portee} cases`,
      toutes.filter((c) => (portee === 1 ? autour(ici, c) === 1 : ecart(ici, c) > 0 && ecart(ici, c) <= portee && (u.nom === "Lobber" || voit(carte, ici, c)))));

    const saute = u.gear === "frog_charm";           // il annule la roulade, le chapeau et le miel (filmé)
    if (u.nom === "Haymaker" && carte[u.y][u.x] === "P") ajouter("racines", "Sur des ronces : il ne roule pas", [ici]);
    else if (u.nom === "Haymaker" && !saute) {
      let depart = ici;
      const chemin = [1, 2, 3].map((n) => [u.x, u.y + n * devant]).filter(dedans);
      ajouter("passage", "Traverse et blesse (5 dégâts)", chemin);
      for (const c of [...chemin].reverse()) {
        if (!occupee(c) && !pleine(c)) { depart = c; break; }
        const libre = poussee(c);
        if (libre) {
          depart = pleine(c) ? libre : c;
          break;
        }
      }
      ajouter("arrivee", "Son arrivée", [depart]);
    }
    if (u.nom === "Scarecrow") ajouter("provoque", `Provoque au début du combat, ${t(1) ? 5 : 2} s`,
      toutes.filter(([x, y]) => Math.abs(x - u.x) <= 1 && (y - u.y) * devant >= 1 && (y - u.y) * devant <= (t(2) ? 5 : 3)));
    if (u.nom === "Root Wizard") {
      ajouter("racines", `Racines : 6 dégâts et ${t(1) ? 5 : 3} s sur place`, [[u.x, u.y + 4 * devant]]);
      if (t(3)) ajouter("bouclier", "Alliés à côté : +10 de bouclier", [[u.x - 1, u.y], [u.x + 1, u.y]]);
    }
    if (u.nom === "Garden Gnome" && !saute) {
      const ligne = [];
      for (let y = u.y + devant; y >= 0 && y < 8; y += devant) { ligne.push([u.x, y]); if (CACHE_VUE.includes(carte[y][u.x])) break; }
      ajouter("bombe", `Chapeau : ${t(1) ? 20 : 12} dégâts au premier ennemi de la ligne`, ligne);
    }
    if (u.nom === "Beekeeper" && !saute) ajouter("miel", `Miel : soigne ${t(1) ? 3 : 2} PV par seconde`, toutes.filter((c) => autour(ici, c) <= 1));
    if (u.nom === "Juggernut") ajouter("bombe", `SPECIAL! : ${t(2) ? 10 : 4} dégâts et étourdit`, toutes.filter((c) => ecart(ici, c) <= (t(1) ? 3 : 2)));
    if (u.nom === "Seedling") ajouter("bombe", `Explose en mourant : ${t(1) ? 15 : 10} dégâts et étourdit`, toutes.filter((c) => ecart(ici, c) <= (t(2) ? 3 : 2)));
    if (u.nom === "Frog Witch") ajouter("arrivee", "SPECIAL! : ses squelettes sortent ici",
      [[u.x - 1, u.y], [u.x + 1, u.y], ...(t(1) ? [[u.x, u.y - 1], [u.x, u.y + 1]] : [])].filter((c) => dedans(c) && !pleine(c)));
    if (u.nom === "Vagabond") ajouter("passage", "Seul si aucun allié n'est là : dégâts doublés", toutes.filter((c) => autour(ici, c) === 1));

    if (u.gear === "acorn_bomb") {
      const [x, y] = [u.x, u.y + 3 * devant];
      ajouter("bombe", "Acorn Bomb : 6 dégâts", [[x, y], [x - 1, y], [x + 1, y], [x, y - 1], [x, y + 1]]);
    }
    if (saute) {
      const c = [1, 2, 3].map((n) => [u.x, u.y + n * devant]);
      const libre = (k) => dedans(k) && !occupee(k) && !pleine(k);
      const saut = libre(c[2]) ? c[2] : (dedans(c[2]) && poussee(c[2])) || (libre(c[1]) && c[1]) || (libre(c[0]) && c[0]);
      const perdu = { "Haymaker": " (sans rouler)", "Garden Gnome": " (sans lancer son chapeau)", "Beekeeper": " (sans poser son miel)" }[u.nom] || "";
      if (saut) ajouter("arrivee", "Frog Charm : elle saute ici" + perdu, [saut]);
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
