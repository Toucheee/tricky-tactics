// Ce que tu aurais fait à la place d'un coup de Kregg. Rangé dans ta remarque (voir remarques.js), donc dans le fichier téléchargé :
//   une unité posée ou déplacée : suggestion = { cases: [{ case: "2c", x: 2, y: 2 }, ...] }
//   une amélioration            : suggestion = { prendre: [1], eviter: [2] }
const suggestions = {
  // Ce que dit le texte du coup. null : une relance, un Gear... rien à suggérer.
  lire(texte) {
    let r = /^(?:Poser|Déplacer) (.+) en (\d[a-e]|[a-e]\d)$/.exec(texte);
    if (r) return { genre: "case", nom: r[1], case: r[2] };
    r = /^Améliorer (.+) en T([123])$/.exec(texte);
    return r && { genre: "tier", nom: r[1], tier: Number(r[2]) };
  },
  // Une case se propose en dessous de « Meilleur », une amélioration en dessous de « Correct ». Jamais pour « Scolaire » et « Tricky ».
  possible(texte, note) {
    const c = suggestions.lire(texte), ordre = Object.keys(PASTILLES);
    return Boolean(c && note) && !A_PART.includes(note) && ordre.indexOf(note) > ordre.indexOf(c.genre === "case" ? "meilleur" : "correct");
  },
  // Les cases proposées. Les toutes premières suggestions n'en avaient qu'une, écrite sans liste.
  cases: (s) => s?.cases || (s?.case ? [s] : []),
  // En quelques mots, pour l'afficher à côté du coup.
  resume(s) {
    if (!s) return "";
    const suite = (l, mot) => (l.length < 2 ? l.join("") : `${l.slice(0, -1).join(", ")} ${mot} ${l[l.length - 1]}`), noms = (l) => suite(l.map((t) => "T" + t), "et");
    if (suggestions.cases(s).length) return `Plutôt en ${suite(suggestions.cases(s).map((c) => c.case), "ou")}`;
    return [s.prendre?.length ? `Prendre ${noms(s.prendre)}` : "", s.eviter?.length ? `Ne pas prendre ${noms(s.eviter)}` : ""].filter(Boolean).join(", ");
  },

  // Le plateau, avec les deux équipes du combat. On ne peut choisir que de son côté, sur une case où une unité peut aller.
  // Un clic ajoute la case, un autre l'enlève.
  plateau(creer, { PAGE, image, match }, manche, coup, actuelle, choisir) {
    const boite = creer("div", { className: "choix-case" });
    let choisies = [...suggestions.cases(actuelle)].map(({ case: nom, x, y }) => ({ case: nom, x, y }));
    [...PAGE.cartes[match.carte]].forEach((ligne, y) => [...ligne].forEach((terrain, x) => {
      const nom = nomCase(x, y), u = manche.equipes.find((v) => v.x === x && v.y === y);
      const b = creer("button", { type: "button", title: nom + (u ? ` (${u.nom})` : ""), disabled: y > 3 || !".P".includes(terrain), onclick: () => {
        const deja = choisies.some((c) => c.case === nom);
        choisies = deja ? choisies.filter((c) => c.case !== nom) : [...choisies, { case: nom, x, y }];
        b.setAttribute("aria-pressed", String(!deja));
        choisir(choisies.length ? { cases: choisies } : undefined);
      } });
      if (terrain !== ".") b.innerHTML = `<svg class="terrain" aria-hidden="true"><use href="#t-${terrain}"/></svg>`;
      if (u) b.append(image(PAGE.images[u.nom], u.nom));
      b.append(creer("small", {}, nom));
      b.className = ((x + y) % 2 ? "foncee" : "") + (y === 3 ? " milieu" : "") + (nom === coup.case ? " jouee" : "");
      b.setAttribute("aria-label", b.title + (nom === coup.case ? ", la case de Kregg" : ""));
      b.setAttribute("aria-pressed", String(choisies.some((c) => c.case === nom)));
      boite.append(b);
    }));
    return boite;
  },

  // Deux lignes de T1, T2, T3. Une amélioration ne peut pas être dans les deux.
  tiers(creer, { PAGE, image }, coup, actuelle, choisir) {
    const s = { prendre: [...(actuelle?.prendre || [])], eviter: [...(actuelle?.eviter || [])] }, boite = creer("div", { className: "choix-tiers" });
    const dessiner = () => boite.replaceChildren(...[["prendre", "Il fallait prendre"], ["eviter", "Il ne fallait pas prendre"]].map(([cle, titre]) => creer("div", { className: cle }, creer("span", {}, titre), ...[1, 2, 3].map((t) => {
      const oui = s[cle].includes(t), b = creer("button", { type: "button", title: PAGE.textes[coup.nom]?.[t - 1] || "", onclick: () => {
        const autre = cle === "prendre" ? "eviter" : "prendre";
        s[cle] = oui ? s[cle].filter((v) => v !== t) : [...s[cle], t].sort();
        s[autre] = s[autre].filter((v) => v !== t);
        choisir(s.prendre.length || s.eviter.length ? { prendre: [...s.prendre], eviter: [...s.eviter] } : undefined);
        dessiner();
        boite.querySelector(`.${cle} button:nth-of-type(${t})`).focus();
      } }, ...(PAGE.tiers[coup.nom]?.[t - 1] ? [image(PAGE.tiers[coup.nom][t - 1], "")] : []), "T" + t);
      b.setAttribute("aria-pressed", String(oui));
      b.setAttribute("aria-label", `${titre} T${t}`);
      return b;
    }))));
    dessiner();
    return boite;
  },

  // Le bloc à ouvrir sous le coup. garder : reçoit la suggestion (rien = effacée). fermer : range le bloc.
  boite(creer, contexte, manche, texte, actuelle, garder, fermer) {
    const coup = suggestions.lire(texte), surPlateau = coup.genre === "case";
    return creer("div", { className: "suggestion" }, creer("b", {}, surPlateau ? `Où aurais-tu mis ${coup.nom} ? Une ou plusieurs cases` : `Quelle amélioration pour ${coup.nom} ?`),
      surPlateau ? suggestions.plateau(creer, contexte, manche, coup, actuelle, garder) : suggestions.tiers(creer, contexte, coup, actuelle, garder),
      creer("div", { className: "barre" }, creer("button", { type: "button", onclick: fermer }, "OK"),
        ...(actuelle ? [creer("button", { type: "button", onclick: () => { garder(); fermer(); } }, "Effacer")] : [])));
  },
};
