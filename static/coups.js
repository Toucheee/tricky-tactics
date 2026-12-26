// Les coups d'une manche. Ils sont écrits en français dans les fichiers des matchs (« Poser Archer en 4a »), depuis le début :
// ici, on les comprend, on les dit en anglais pour l'écran, et on retrouve le plateau juste avant chacun d'eux.
const coups = {
  // genre : poser, deplacer, tier, gear, reprendre, revendre, relancer ou pret. x, y : la case, vue par le joueur.
  lire(texte) {
    const ici = (nom) => { const lettre = "abcde".indexOf(/[a-e]/.exec(nom)[0]), n = Number(/\d/.exec(nom)[0]); return { case: nom, x: lettre, y: /^\d/.test(nom) ? 4 - n : 3 + n }; };
    let r = /^(Poser|Déplacer) (.+) en (\d[a-e]|[a-e]\d)$/.exec(texte);
    if (r) return { genre: r[1] === "Poser" ? "poser" : "deplacer", nom: r[2], ...ici(r[3]) };
    if ((r = /^Améliorer (.+) en T([123])$/.exec(texte))) return { genre: "tier", nom: r[1], tier: Number(r[2]) };
    if ((r = /^Mettre (.+) sur (.+)$/.exec(texte))) return { genre: "gear", gear: r[1], nom: r[2] };
    if ((r = /^Reprendre (.+)$/.exec(texte))) return { genre: "reprendre", gear: r[1] };
    if ((r = /^Poser puis revendre (.+), pour vider sa place$/.exec(texte))) return { genre: "revendre", nom: r[1] };
    return texte === "Relancer les cartes" ? { genre: "relancer" } : texte === "Prêt" ? { genre: "pret" } : { genre: "" };
  },
  dire(texte) {
    const c = coups.lire(texte);
    return { poser: () => `Play ${c.nom} on ${c.case}`, deplacer: () => `Move ${c.nom} to ${c.case}`, tier: () => `Upgrade ${c.nom} to T${c.tier}`, gear: () => `Give ${c.gear} to ${c.nom}`,
      reprendre: () => `Take back ${c.gear}`, revendre: () => `Play then sell ${c.nom}, to free its slot`, relancer: () => "Reroll the cards", pret: () => "Ready" }[c.genre]?.() ?? texte;
  },

  // Les deux troupes de départ d'un camp, sur les premières cases libres en partant du fond (voir « cases_libres » dans match.py).
  depart(lettres, deck, camp) {
    const l = [];
    for (const y of [7, 6, 5, 4]) for (const x of [2, 1, 3, 0, 4]) {
      const [cx, cy] = camp ? [4 - x, 7 - y] : [x, y];
      if (l.length < 2 && !"HREJX".includes(lettres[cy][cx])) l.push({ nom: deck.unites[l.length], camp, x: cx, y: cy, tiers: [], gear: null });
    }
    return l;
  },
  // L'équipe de Kregg avant chacun de ses coups, et la tienne comme il la voyait : celle du dernier combat.
  // Rend [{ coup, unites }], avec à la fin l'équipe obtenue.
  etapes(PAGE, match, n) {
    const lettres = PAGE.cartes[match.carte], avant = n ? match.manches[n - 1].equipes : [...coups.depart(lettres, match.toi, 0), ...coups.depart(lettres, match.kregg, 1)];
    const cle = (nom) => PAGE.cles_gears.find((g) => PAGE.gears[g].nom === nom) ?? null, copie = (l) => l.map((u) => ({ ...u, tiers: [...u.tiers] }));
    let ici = copie(avant);
    const l = [], kregg = (nom) => ici.find((u) => u.camp === 1 && u.nom === nom);
    for (const texte of match.manches[n].coups_kregg || []) {
      const coup = coups.lire(texte);
      l.push({ coup: { ...coup, gear: coup.gear && cle(coup.gear) }, unites: ici });
      ici = copie(ici);
      const u = kregg(coup.nom);
      if (coup.genre === "poser" && !u) ici.push({ nom: coup.nom, camp: 1, x: coup.x, y: coup.y, tiers: [], gear: null });
      if (coup.genre === "deplacer" && u) Object.assign(u, { x: coup.x, y: coup.y });
      if (coup.genre === "tier" && u) u.tiers = [...new Set([...u.tiers, coup.tier])].sort();
      if (coup.genre === "gear" && u) u.gear = cle(coup.gear);
      if (coup.genre === "reprendre") { const v = ici.find((w) => w.camp === 1 && w.gear === cle(coup.gear)); if (v) v.gear = null; }
    }
    return [...l, { coup: null, unites: ici }];
  },
};
if (typeof module !== "undefined") module.exports = { coups };        // pour les tests
