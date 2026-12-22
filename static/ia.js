// Les pages de Lorelei : revoir ses matchs coup par coup, ses habitudes, ses progrès.
(function () {
  const PAGE = JSON.parse(document.getElementById("donnees").textContent);
  const el = (id) => document.getElementById(id);
  const pourcent = (n) => (n > 0 && n < 0.01 ? "< 1" : Math.round(n * 100)) + " %";
  const ADVERSAIRES = { hasard: "Bot au hasard", simple: "Bot au plan simple", calcul: "Bot qui calcule", instinct: "Elle-même, sans réfléchir" };
  const adversaire = (nom) => ADVERSAIRES[nom] || `Sa version ${nom}`;

  // Fabrique un élément : creer("b", { className: "x" }, "texte", autreElement)
  function creer(balise, options = {}, ...contenu) {
    const e = Object.assign(document.createElement(balise), options);
    e.append(...contenu);
    return e;
  }
  const image = (adresse, classe, titre) => creer("img", { src: adresse, className: classe, alt: titre, title: titre });

  // ---------------------------------------------------------------- Les trois parties de la page
  const PARTIES = ["matchs", "habitudes", "progres"];
  function changerDePartie() {
    const voulue = PARTIES.includes(location.hash.slice(1)) ? location.hash.slice(1) : "matchs";
    PARTIES.forEach((p) => { el(p).hidden = p !== voulue; });
    document.querySelectorAll("#menu-ia [data-partie]").forEach((a) => a.classList.toggle("ici", a.dataset.partie === voulue));
    if (voulue === "progres") dessinerCourbe();
    scrollTo(0, 0);
  }

  // ---------------------------------------------------------------- Comprendre une décision
  const gearNomme = (nom) => Object.values(PAGE.gears).find((g) => g.nom === nom);
  function lireCoup(texte) {
    let m;
    if ((m = texte.match(/^(Poser|Déplacer) (.+) en ([a-e])([1-4])$/))) {
      return { image: PAGE.images[m[2]], signe: m[1] === "Déplacer" ? "↔" : "", nom: m[2], x: "abcde".indexOf(m[3]), y: 3 + Number(m[4]) };
    }
    if ((m = texte.match(/^Améliorer (.+) en T([123])$/))) return { image: PAGE.tiers[m[1]][m[2] - 1], sur: m[1] };
    if ((m = texte.match(/^Mettre (.+) sur (.+)$/)) && gearNomme(m[1])) return { image: gearNomme(m[1]).image, sur: m[2] };
    if ((m = texte.match(/^Poser puis revendre (.+), pour/))) return { image: PAGE.images[m[1]], signe: "×" };
    return { signe: { "Prêt": "✓", "Ne rien acheter": "–" }[texte] || "↻" };
  }
  function icone(texte) {
    const c = lireCoup(texte), s = creer("span", { className: "icone-coup" + (c.image ? "" : " signe") });
    if (c.image) s.append(creer("img", { src: c.image, alt: "" }));
    if (c.signe) s.append(creer("i", {}, c.signe));
    return s;
  }

  // Un groupe d'achats : « Scarecrow T3, Haymaker »
  function icones(texte) {
    const boite = creer("span", { className: "icones-achats" });
    for (const achat of texte.split(", ")) {
      const nom = achat.replace(/( T[123])+$/, ""), tiers = achat.match(/ T[123]/g) || [];
      if (!PAGE.images[nom]) { boite.append(icone(texte)); break; }
      boite.append(creer("img", { src: PAGE.images[nom], alt: "" }), ...tiers.map((t) => creer("img", { src: PAGE.tiers[nom][t[2] - 1], alt: "" })));
    }
    return boite;
  }

  // ---------------------------------------------------------------- Liste des matchs
  let match = null, etapes = [], ici = 0, lecture = null;

  for (const nom of new Set(PAGE.ia.matchs.map((m) => m.adversaire))) el("filtre").append(new Option(adversaire(nom), nom));
  function lister() {
    const contre = el("filtre").value, resultat = el("filtre-resultat").value;
    const liste = PAGE.ia.matchs.filter((m) => (!contre || m.adversaire === contre) && (!resultat || String(m.resultat) === resultat));
    el("liste-matchs").replaceChildren(...(liste.length ? liste.map((m) => {
      const b = creer("button", { type: "button", className: m.resultat === 1 ? "gagne" : "perdu", onclick: () => ouvrir(m.id) },
        creer("b", {}, `${m.gagnees} - ${m.perdues}`),
        creer("span", {}, adversaire(m.adversaire), creer("small", {}, (m.resultat === 1 ? "Gagné" : m.resultat ? "Perdu" : "Égalité") + (m.version === PAGE.ia.meilleure ? "" : `, par sa version ${m.version}`))));
      b.setAttribute("aria-pressed", String(match !== null && match.id === m.id));
      return creer("li", {}, b);
    }) : [creer("li", { className: "aide" }, "Aucun match de ce genre.")]));
  }
  el("filtre").onchange = el("filtre-resultat").onchange = lister;

  async function ouvrir(id) {
    arreter();
    try {
      const reponse = await fetch(`${PAGE.dossier}match-${id}.json`);
      if (!reponse.ok) throw new Error();
      match = await reponse.json();
    } catch {
      el("coup").replaceChildren(creer("p", { className: "erreur" }, "Ce match ne se charge pas. Recharge la page."));
      return;
    }
    // Une étape par décision, puis une étape pour le combat de la manche.
    etapes = [];
    match.manches.forEach((m, i) => {
      match.decisions.filter((d) => d.manche === i + 1).forEach((d) => etapes.push({ manche: i + 1, d }));
      etapes.push({ manche: i + 1, combat: m });
    });
    el("nom-adverse").textContent = adversaire(match.adversaire);
    ici = 0;
    lister();
    dessinerFilm();
    montrer();
  }

  // ---------------------------------------------------------------- Tous les coups, manche par manche
  function dessinerFilm() {
    el("film-match").replaceChildren(...match.manches.map((m, i) => {
      const coups = etapes.map((e, n) => [e, n]).filter(([e]) => e.manche === i + 1).map(([e, n]) => {
        const texte = e.d ? e.d.choix : "Combat";
        const b = creer("button", { type: "button", title: texte, onclick: () => { arreter(); aller(n); } },
          e.d ? icone(texte) : creer("span", { className: "icone-coup signe combat" }, creer("i", {}, "⚔\uFE0E")));
        b.setAttribute("aria-label", texte);
        b.dataset.etape = n;
        return b;
      });
      const fin = m.gagnant === 1 ? "gagnée" : m.gagnant ? "perdue" : "égalité";
      return creer("div", { className: "manche " + (m.gagnant === 1 ? "gagne" : "perdu") }, creer("b", {}, `Manche ${i + 1}`, creer("small", {}, fin)), creer("div", {}, ...coups));
    }));
  }

  // ---------------------------------------------------------------- Plateau
  let montree = null;                              // l'unité dont on voit la portée
  function poser(cases, [nom, x, y, tiers, gear], adverse, fantome) {
    const u = creer("button", { type: "button", onclick: () => {
      montree = montree === nom + adverse ? null : nom + adverse;
      montrer();
    } }); u.append(image(PAGE.images[nom], "", nom)); Object.assign(u, { className: "pion" + (adverse ? " rouge" : "") + (fantome ? " fantome" : "") });
    if (gear) u.append(image(PAGE.gears[gear].image, "gear-pose", PAGE.gears[gear].nom));
    u.append(creer("span", { className: "tiers" }, ...tiers.map((t) => image(PAGE.tiers[nom][t - 1], "", `Amélioration ${t}`))));
    cases[y][x].append(u);
  }

  function plateau(miennes, adverses, decision) {
    const cases = [];
    el("vu").tBodies[0].replaceChildren(...PAGE.carte.map((ligne, y) => {
      cases[y] = [...ligne].map((c, x) => {
        const td = creer("td");
        td.dataset.nom = nomCase(x, y);
        if (c !== ".") td.innerHTML = `<svg class="terrain" aria-hidden="true"><use href="#t-${c}"/></svg>`;
        return td;
      });
      return creer("tr", {}, ...cases[y]);
    }));
    const c = decision ? lireCoup(decision.choix) : {};
    miennes.forEach((u) => poser(cases, u, false));
    // Le plateau adverse est noté de son côté : on le tourne.
    const enFace = adverses.map(([nom, x, y, tiers, gear]) => [nom, 4 - x, 7 - y, tiers, gear]);
    enFace.forEach((u) => poser(cases, u, true));
    const toutes = [...miennes.map((u) => [u, false]), ...enFace.map((u) => [u, true])]
      .map(([[nom, x, y, tiers, gear], adverse]) => ({ nom, x, y, tiers, gear, camp: adverse ? 1 : 0, cle: nom + adverse }));
    const choisie = toutes.find((u) => u.cle === montree);
    montrerPortees((x, y) => cases[y][x], el("legende-portees"), choisie ? portees(choisie, PAGE.carte, PAGE.portees[choisie.nom], toutes) : [], choisie ? choisie.nom : "");
    el("astuce-portees").hidden = Boolean(choisie);
    if (c.sur) {                                   // l'unité qui reçoit l'amélioration ou le Gear
      const u = miennes.find(([nom]) => nom === c.sur);
      if (u) cases[u[2]][u[1]].classList.add("visee");
    }
    if (c.x === undefined) return;
    const ancien = miennes.find(([nom]) => nom === c.nom);
    if (ancien) cases[ancien[2]][ancien[1]].classList.add("part");
    poser(cases, [c.nom, c.x, c.y, [], null], false, true);
  }

  // ---------------------------------------------------------------- Le coup affiché
  function coeurs(boite, n) {
    boite.replaceChildren(...[0, 1, 2].map((i) => creer("i", { className: i < n ? "" : "perdu-coeur" }, "♥")));
    boite.setAttribute("aria-label", `${n} cœurs`);
  }
  function hesitation(texte, valeur, choisi) {
    const trait = creer("i");
    trait.style.width = `${Math.max(1, valeur * 100)}%`;
    return creer("li", { className: choisi ? "choisi" : "" }, icones(texte), creer("span", {}, texte), creer("b", {}, pourcent(valeur)), creer("div", {}, trait));
  }
  function chances(valeur) {
    const trait = creer("i");
    trait.style.width = `${valeur * 100}%`;
    return creer("div", { className: "chances" }, creer("span", {}, "Elle pense gagner le match à ", creer("b", {}, pourcent(valeur))), creer("div", {}, trait));
  }

  function montrer() {
    const e = etapes[ici], n = e.manche, avant = match.manches[n - 2];
    const finies = match.manches.slice(0, n - 1);
    coeurs(el("coeurs-ia"), 3 - finies.filter((m) => m.gagnant !== 1).length);
    coeurs(el("coeurs-adverse"), 3 - finies.filter((m) => m.gagnant !== -1).length);
    el("position").textContent = `Coup ${ici + 1} sur ${etapes.length}`;
    el("avant").disabled = ici === 0;
    el("apres").disabled = ici === etapes.length - 1;
    document.querySelectorAll("#film-match button").forEach((b) => {
      const actif = Number(b.dataset.etape) === ici;
      b.setAttribute("aria-current", String(actif));
    });
    const boite = el("coup");

    if (e.combat) {
      const m = e.combat;
      plateau(m.equipe, m.equipe_adverse, null);
      el("info-adverse").textContent = "équipe du combat";
      el("info-ia").textContent = `${m.energie} énergie gardée`;
      const lien = "#" + [PAGE.ia.carte,
        ...m.equipe.map(([nom, x, y, tiers, gear]) => [nom, x, y, tiers.join(""), gear || ""].join(".")),
        ...m.equipe_adverse.map(([nom, x, y, tiers, gear]) => [nom, 4 - x, 7 - y, tiers.join(""), gear || ""].join("."))].map(encodeURIComponent).join("~");
      boite.replaceChildren(
        creer("h2", { className: m.gagnant === 1 ? "bonus" : "adverse" }, m.gagnant === 1 ? "Elle gagne ce combat" : m.gagnant ? "Elle perd ce combat" : "Combat nul"),
        creer("p", {}, "Les deux équipes se découvrent en même temps."),
        creer("p", {}, creer("a", { className: "gros-bouton", href: PAGE.simulateur + lien }, "Voir ce combat animé")));
      if (m.simulateur !== m.gagnant) {
        boite.append(creer("p", { className: "note" }, "Combat fragile : le simulateur montrera un autre gagnant, car ici l'adversaire agissait en premier au même instant."));
      }
      return;
    }

    const d = e.d;
    // À la manche 1, on voit les deux troupes de départ de chacun : les mêmes, car les decks sont les mêmes.
    plateau(d.equipe, avant ? avant.equipe_adverse : match.decisions[0].equipe, d);
    el("info-adverse").textContent = avant ? "son équipe au dernier combat" : "au départ";
    el("info-ia").textContent = `${d.energie} énergie, ${d.relances} relance${d.relances > 1 ? "s" : ""}`;
    boite.replaceChildren(
      creer("h2", {}, icone(d.choix), d.choix === "Prêt" ? "Elle lance le combat" : d.choix),
      creer("h3", {}, "Les achats qu'elle a comparés"),
      creer("p", { className: "aide" }, "En simulant les combats contre des équipes adverses possibles. Le chiffre : ses chances de gagner le match."),
      creer("ul", { className: "barres" }, ...d.hesitations.map(([nom, v]) => hesitation(nom, v, nom === d.hesitations[0][0]))),
      chances(d.chances),
      creer("h3", {}, "Ses cartes"),
      creer("div", { className: "main-ia" }, ...d.main.map((nom) => nom
        ? creer("span", {}, image(PAGE.images[nom], "", nom), creer("small", {}, nom))
        : creer("span", { className: "vide" }, creer("small", {}, "vide"))),
        ...d.gears.map((g) => creer("span", { className: "gear-main" }, image(PAGE.gears[g].image, "", PAGE.gears[g].nom), creer("small", {}, PAGE.gears[g].nom)))));
  }

  function aller(n) {
    if (!match) return;
    ici = Math.max(0, Math.min(etapes.length - 1, n));
    montrer();
  }
  function iconeLecture(dessin, nom) {
    const b = el("defiler");
    b.innerHTML = `<svg class="ico" aria-hidden="true"><use href="#b-${dessin}"/></svg>`;
    b.title = nom;
    b.setAttribute("aria-label", nom);
  }
  function arreter() {
    clearInterval(lecture);
    lecture = null;
    iconeLecture("lire", "Lire le match");
  }
  el("defiler").onclick = () => {
    if (lecture) { arreter(); return; }
    if (ici === etapes.length - 1) aller(0);
    iconeLecture("pause", "Pause");
    lecture = setInterval(() => { aller(ici + 1); if (ici === etapes.length - 1) arreter(); }, 1300);
  };
  el("avant").onclick = () => { arreter(); aller(ici - 1); };
  el("apres").onclick = () => { arreter(); aller(ici + 1); };
  document.addEventListener("keydown", (ev) => {
    if (el("matchs").hidden || ev.target.matches("input, select") || ev.ctrlKey || ev.altKey || ev.metaKey) return;
    if (ev.key === "ArrowLeft") { arreter(); aller(ici - 1); }
    if (ev.key === "ArrowRight") { arreter(); aller(ici + 1); }
  });

  // ---------------------------------------------------------------- Courbe des progrès
  function dessinerCourbe() {
    courbe(el("courbe"), PAGE.ia.progres.map((p) => ({ x: p.matchs, titre: `Version ${p.version},`, niveau: p.niveau })), [["niveau", "Niveau", "#3987e5"]], "points");
  }
  window.addEventListener("resize", () => { if (!el("progres").hidden) dessinerCourbe(); });
  window.addEventListener("hashchange", changerDePartie);

  changerDePartie();
  lister();
  if (PAGE.ia.matchs.length) ouvrir(PAGE.ia.matchs[0].id);
})();
