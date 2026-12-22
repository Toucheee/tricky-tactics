// Les pages « Unités » (tableau, cartes, nuage) et la fiche de chaque unité.
const filtresUnites = { vue: "tableau", role: "", tag: "", texte: "" };

const tagsDe = (u) => [...Object.entries(u.capacites).map(([t, ou]) => el("span", { class: "tag", "data-aide": `${t}\n${G.capacites[t]}${ou ? `\nSeulement avec ${ou}` : ""}` }, t, ou ? el("sup", {}, " " + ou) : null)),
  ...u.comportement.map(([t, aide]) => el("span", { class: "tag", style: "border-color:var(--jaune)", "data-aide": `${t}\n${aide}\nTiré de ses matchs, pas des textes du jeu` }, t))];

PAGES.unites = async () => {
  const unites = await charger("unites.json"), zone = el("div"), f = filtresUnites;
  const max = Math.max(...unites.map((u) => Math.abs(u.victoires - 0.5)));
  const meilleur = (valeurs) => classer(valeurs)[0];
  const vues = {
    tableau: (l) => tableau([{ titre: "Unité", valeur: (u) => u.nom, case: (u) => lienUnite(u.nom) }, { titre: "Rôle", valeur: (u) => u.role, case: (u) => etiquetteRole(u.role), aide: "Un classement du site, pas du jeu" }, { titre: "Coût", n: true, valeur: (u) => u.cout },
      { titre: "Victoires", n: true, valeur: (u) => u.victoires, case: (u) => el("span", { "data-aide": `${u.nom}\n± ${virgule(u.marge * 100)}, ${cas(u.n)}` }, pourcent(u.victoires, 1)), aide: "Quand elle est dans le deck de Lorelei et pas en face" }, { titre: "Écart", valeur: (u) => u.victoires, case: (u) => barreEcart(u.victoires - 0.5, max) },
      { titre: "Posée si vue", n: true, valeur: (u) => u.pose_si_proposee, case: (u) => pourcent(u.pose_si_proposee), aide: "Quand elle a la carte en main, peut la payer, et ne l'a pas déjà posée" },
      { titre: "Améliorée si vue", n: true, valeur: (u) => u.ameliore_si_proposee, case: (u) => pourcent(u.ameliore_si_proposee), aide: "Quand l'unité est déjà posée et que sa carte revient" },
      { titre: "Dégâts", n: true, valeur: (u) => u.part_degats, case: (u) => pourcent(u.part_degats), aide: "Sa part des dégâts de l'équipe" }, { titre: "Par énergie", n: true, valeur: (u) => u.degats_par_energie, case: (u) => virgule(u.degats_par_energie), aide: "Dégâts par combat et par énergie dépensée sur elle" },
      { titre: "Survie", n: true, valeur: (u) => u.vivante, case: (u) => pourcent(u.vivante), aide: "Part des combats qu'elle finit en vie" }, { titre: "Ligne", n: true, valeur: (u) => u.ligne, case: (u) => virgule(u.ligne), aide: "Place moyenne : 1 = devant, 4 = au fond" },
      { titre: "Mieux avec", case: (u) => { const g = meilleur(u.gears_effet), t = meilleur(u.tiers_effet), d = meilleur(u.duos.map((v, i) => (G.noms[i] === u.nom ? null : v))); return [t ? el("span", { "data-aide": `T${t[0] + 1} en premier\n${points(t[1])} points` }, imageTier(u.nom, t[0] + 1)) : null, g ? el("span", { "data-aide": `${NOM_GEAR(G.gears[g[0] - 1])}\n${points(g[1])} points` }, imageGear(G.gears[g[0] - 1])) : null, d ? el("span", { "data-aide": `${G.noms[d[0]]}\n${points(d[1])} points ensemble` }, portrait(G.noms[d[0]])) : null]; }, aide: "Sa meilleure première amélioration, son meilleur Gear et sa meilleure partenaire" }], l, { tri: 3 }),
    cartes: (l) => classement(l),
    nuage: (l) => {
      const boite = el("figure", { class: "courbes nuage" });
      const dessiner = () => {
        const L = Math.max(300, boite.clientWidth || 800), H = Math.min(560, Math.max(360, L * 0.55)), g = 50, b = 44, xs = l.map((u) => u.pose_si_proposee ?? 0), ys = l.map((u) => u.victoires);
        const [x0, x1, y0, y1] = [Math.min(...xs) - 0.02, Math.max(...xs) + 0.02, Math.min(...ys) - 0.02, Math.max(...ys) + 0.02], X = (v) => g + ((v - x0) / (x1 - x0)) * (L - g - 20), Y = (v) => 10 + ((y1 - v) / (y1 - y0)) * (H - b - 10), t = L > 600 ? 38 : 28;
        const svg = el("svg", { width: L, height: H, role: "img", "aria-label": "Victoires selon l'envie de poser" });
        for (let v = Math.ceil(y0 * 20) / 20; v <= y1; v += 0.05) svg.append(el("line", { x1: g, x2: L - 20, y1: Y(v), y2: Y(v), class: Math.abs(v - 0.5) < 0.001 ? "milieu" : "repere" }), el("text", { x: g - 6, y: Y(v) + 4, "text-anchor": "end" }, pourcent(v)));
        for (let v = Math.ceil(x0 * 20) / 20; v <= x1; v += 0.05) svg.append(el("text", { x: X(v), y: H - 24, "text-anchor": "middle" }, pourcent(v)));
        svg.append(el("text", { x: L - 20, y: H - 6, "text-anchor": "end" }, "Posée quand elle la voit"), el("text", { x: g, y: 10 }, "Victoires"));
        for (const u of l) { const p = { x: X(u.pose_si_proposee ?? 0) - t / 2, y: Y(u.victoires) - t / 2, "data-aide": `${u.nom}\n${pourcent(u.victoires, 1)} de victoires\nPosée ${pourcent(u.pose_si_proposee)} des fois` };
          svg.append(D.images[u.nom] ? el("image", { ...p, width: t, height: t, href: D.images[u.nom], onclick: () => { location.hash = "unite/" + encodeURIComponent(u.nom); } }) : el("text", { ...p, x: p.x + t / 2, y: p.y + t / 2 + 4, "text-anchor": "middle", class: "nom-serie", onclick: () => { location.hash = "unite/" + encodeURIComponent(u.nom); } }, u.nom)); }
        boite.replaceChildren(svg);
      };
      new ResizeObserver(() => { if (boite.clientWidth && boite.dataset.largeur !== String(boite.clientWidth)) { boite.dataset.largeur = boite.clientWidth; dessiner(); } }).observe(boite);
      return [el("p", { class: "aide" }, "En haut : elles font gagner. À droite : Lorelei les pose volontiers. En haut à gauche, elle les sous-estime peut-être. En bas à droite, elle les surestime peut-être."), el("div", { class: "bloc" }, boite)];
    } };
  const dessiner = () => {
    const l = unites.filter((u) => (!f.role || u.role === f.role) && (!f.tag || f.tag in u.capacites || u.comportement.some(([t]) => t === f.tag) || u.portee === f.tag || "Coût " + u.cout === f.tag) && u.nom.toLowerCase().includes(f.texte.toLowerCase()));
    zone.replaceChildren(...[l.length ? vues[f.vue](l) : el("p", { class: "aide" }, "Aucune unité ne correspond.")].flat());
  };
  dessiner();
  const tags = [...new Set(unites.flatMap((u) => ["Coût " + u.cout, u.portee, ...Object.keys(u.capacites), ...u.comportement.map(([t]) => t)]))].sort((a, b) => a.localeCompare(b));
  return [titre("Unités", "Toutes les unités, avec leurs tags. Passe la souris sur un titre de colonne pour savoir ce qu'il mesure, clique dessus pour trier."),
    el("div", { class: "filtres" }, choix([["tableau", "Tableau"], ["cartes", "Classement"], ["nuage", "Nuage"]], f.vue, (v) => { f.vue = v; dessiner(); }, "Présentation"),
      liste([["", "Tous les rôles"], ...G.roles.map((r) => [r, r])], f.role, (v) => { f.role = v; dessiner(); }, "Rôle"), liste([["", "Tous les tags"], ...tags.map((t) => [t, t])], f.tag, (v) => { f.tag = v; dessiner(); }, "Tag"),
      el("input", { type: "search", placeholder: "Chercher une unité", "aria-label": "Chercher une unité", value: f.texte, oninput: (ev) => { f.texte = ev.target.value; dessiner(); } })), zone];
};

PAGES.unite = async (nom) => {
  const [unites, cartes, pensees] = await Promise.all([charger("unites.json"), charger("cartes.json"), charger("pensees.json")]);
  const u = unites.find((x) => x.nom === nom);
  if (!u) return PAGES.unites();
  const moi = G.noms.indexOf(nom), rang = [...unites].sort((a, b) => b.victoires - a.victoires).indexOf(u) + 1;
  const extremes = (valeurs, k, tete, max, aide) => { const l = classer(valeurs.map((v, i) => (i === moi && valeurs.length === 24 ? null : v))); return [l.slice(0, k).map(([i, v]) => ligneEcart(tete(i), v, max, aide?.(i))), el("hr", { style: "border:0;border-top:1px solid var(--bord)" }), l.slice(-k).map(([i, v]) => ligneEcart(tete(i), v, max, aide?.(i)))]; };
  let mode = "cases";
  const zone = el("div"), dessiner = () => { const m = Math.max(...u.cases); zone.replaceChildren(demiPlateau({ couleur: (n) => (mode === "cases" ? intensite(u.cases[n] / m) : teinte(u.cases_effet[n], 0.1)), texte: (n) => (mode === "cases" ? (u.cases[n] >= 0.015 ? Math.round(u.cases[n] * 100) : "") : u.cases_effet[n] === null ? "" : points(u.cases_effet[n], 0)), aide: (n) => `Choisie ${pourcent(u.cases[n], 1)} des fois\nEffet : ${points(u.cases_effet[n])} points` })); };
  dessiner();
  const manches = [1, 2, 3, 4, 5], paires = ["T1 et T2", "T1 et T3", "T2 et T3"];
  const raisons = classer(pensees.contre_qui?.[moi] ?? []), peur = pensees.espoir_ennemis?.[moi], confort = pensees.espoir_allies?.[moi];
  return [el("p", {}, el("a", { href: "#unites" }, "Toutes les unités")),
    el("div", { class: "tete-unite" }, portrait(nom, ""), el("div", {}, el("h1", {}, nom), etiquetteRole(u.role), el("span", { class: "tag" }, "Coût " + u.cout), el("span", { class: "tag" }, u.portee), tagsDe(u), el("div", {}, el("a", { href: D.fiches[nom] }, "Ses capacités dans le jeu")))),
    el("div", { class: "tuiles" }, tuile(pourcent(u.victoires, 1), "de victoires", `± ${virgule(u.marge * 100)}, ${rang}ᵉ sur 24`, `Victoires\nQuand elle est dans le deck et pas en face, ${cas(u.n)}`), tuile(pourcent(u.pose_si_proposee), "posée quand elle la voit", `améliorée : ${pourcent(u.ameliore_si_proposee)}`),
      tuile(virgule(u.inflige), "dégâts par combat", `${pourcent(u.part_degats)} de l'équipe`), tuile(virgule(u.recu), "dégâts reçus", `soins donnés : ${virgule(u.soigne)}`), tuile(virgule(u.eliminations, 2), "éliminations", "par combat"), tuile(pourcent(u.vivante), "de survie", `sinon, tient ${pourcent(u.tient)} du combat`)),
    colonnes(bloc("Où elle la pose", "Son côté du plateau, toutes cartes mélangées : la première ligne est en haut.", el("div", { class: "filtres" }, choix([["cases", "Ses places"], ["effet", "Ce qui gagne"]], mode, (v) => { mode = v; dessiner(); }, "Quoi montrer")), zone, mode === "cases" ? null : echelle(0.1)),
      bloc("Ses améliorations", "À gauche, à la fin du match, la part des fois où elle l'a. L'écart compare la première amélioration choisie aux deux autres, à la même manche.",
        [1, 2, 3].map((t) => el("div", { class: "ligne-barre", "data-aide": `T${t}\n${D.textes[nom][t - 1]}\n${cas(u.tiers_n[t - 1])} en premier` }, el("span", {}, imageTier(nom, t), ` T${t} · ${pourcent(u.tiers[t - 1])}`), barreEcart(u.tiers_effet[t - 1], 0.12), el("span", {}, points(u.tiers_effet[t - 1])))),
        u.paires_effet.every((v) => v === null) ? null : el("h3", { style: "margin-top:14px" }, "Quand elle en a deux"), u.paires_effet.every((v) => v === null) ? null : paires.map((p, i) => ligneEcart(p, u.paires_effet[i], 0.12, `${p}\n${cas(u.paires_n[i])}`))),
      bloc("Manche par manche", "La part des matchs où elle est sur le plateau, quand elle est dans le deck.", manches.map((m, i) => el("div", { class: "ligne-barre", "data-aide": `Manche ${m}\nPosée à cette manche : ${pourcent(u.arrivee[i])} des fois\n${pourcent(u.gagne_par_manche[i], 1)} de combats gagnés avec elle` }, "Manche " + m, barre(u.presence[i]), el("span", {}, pourcent(u.presence[i]))))),
      bloc("Ses Gears", `Elle porte un Gear dans ${pourcent(1 - u.gears[0])} de ses combats. L'écart compare chaque Gear aux autres.`, classer(u.gears_effet).map(([i, v]) => ligneEcart(el("span", { class: "unite-lien" }, imageGear(G.gears[i - 1]), NOM_GEAR(G.gears[i - 1])), v, 0.12, `${NOM_GEAR(G.gears[i - 1])}\nPorté dans ${pourcent(u.gears[i], 1)} de ses combats`))),
      bloc("Avec qui la jouer", "En haut ses meilleures partenaires, en bas celles qui la gênent.", extremes(u.duos, 5, (i) => lienUnite(G.noms[i]), 0.05, (i) => `Avec ${G.noms[i]}\n${pourcent(u.duos_v[i], 1)} de victoires, ${cas(u.duos_n[i])}`)),
      bloc("Contre qui la jouer", "En haut ses proies, en bas ses pires adversaires.", extremes(u.duels, 5, (i) => lienUnite(G.noms[i]), 0.05, (i) => `Contre ${G.noms[i]}\n${pourcent(u.duels_v[i], 1)} de victoires, ${cas(u.duels_n[i])}`)),
      bloc("Pourquoi elle la pose", "On cache une unité adverse : a-t-elle encore envie de poser la sienne ? +50 % = cette ennemie augmente son envie de moitié.", raisons.length ? [...raisons.slice(0, 5), ...raisons.slice(-3)].map(([i, v]) => el("div", { class: "ligne-barre" }, lienUnite(G.noms[i]), barreEcart(v, 0.8), el("span", {}, (v >= 0 ? "+" : "−") + Math.round(Math.abs(v) * 100) + " %"))) : el("p", { class: "aide" }, "Pas assez de cas notés."),
        el("p", { class: "aide" }, peur !== null && peur !== undefined ? `En face, elle change ses chances estimées de ${points(peur)} points. Dans son équipe, de ${points(confort)} points.` : "")),
      bloc("Sur quelles cartes", "Par rapport à sa valeur moyenne.", extremes(u.cartes.map((v) => (v === null ? null : v - u.victoires)), 6, (i) => el("a", { href: "#cartes/" + encodeURIComponent(cartes[i].nom) }, cartes[i].nom), 0.1, (i) => `${cartes[i].nom}\n${pourcent(u.cartes[i], 1)} de victoires, ${cas(u.cartes_n[i])}`)))];
};
