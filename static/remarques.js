// Tes notes sur les coups de Kregg, et tes remarques sur un moment du combat. Elles sont rangées dans le match, donc dans le fichier téléchargé.
// manche.remarques : { coup: numéro du coup, texte: ce qu'il a fait, note, valeur, commentaire, suggestion (voir suggestions.js) } ou { temps: en ms, commentaire }
//   note   : le nom de la pastille la plus proche.
//   valeur : la place exacte du curseur, de 0 (poubelle) à 7 (brillant), avec ses décimales. Jamais affichée ; l'entraînement s'en sert (ia/avis.py).
//            Absente des anciens fichiers, et pour « Textbook » et « Tricky », qui ne sont pas sur l'échelle.
// Chaque pastille : son signe (ou son icône, avec #), son nom, son sens. Du meilleur au pire, puis les deux à part.
const PASTILLES = {
  brillant: ["!!", "Brilliant", "an extraordinary move I hadn't even thought of. Very rare"],
  excellent: ["!", "Great", "a surprise: even better than the move I had in mind"],
  meilleur: ["#b-etoile", "Best", "in his place, I probably couldn't have done better"],
  correct: ["✓", "Good", "a solid move"],
  ok: ["=", "OK", "nothing special, there was better"],
  imprecision: ["?!", "Inaccuracy", "not a good move, or an avoidable waste of tempo, energy or Gear"],
  blunder: ["??", "Blunder", "it loses the game, or gives a huge disadvantage"],
  poubelle: ["#b-corbeille", "Trash", "so bad that he should never play it again. Very rare"],
  scolaire: ["#b-livre", "Textbook", "a normal move, one of the game's basics"],
  tricky: ["!?", "Tricky", "good if the opponent reacts badly, but it can backfire"],
};
// Ces deux-là décrivent un genre de coup : elles ne sont ni au-dessus ni en dessous des autres. Affichées à part, à droite.
const A_PART = ["scolaire", "tricky"];
const NIVEAUX = Object.keys(PASTILLES).filter((n) => !A_PART.includes(n)).reverse();      // l'échelle du curseur : du pire au meilleur
// Ces coups-là sont « Textbook » tant que tu n'as rien choisi d'autre. Ce n'est pas écrit dans le fichier : ce n'est pas ton avis.
const PAR_DEFAUT = { "Relancer les cartes": "scolaire", "Prêt": "scolaire" };
const remarques = {
  // Met le signe ou l'icône dans la pastille.
  signer(boite, note) {
    const signe = PASTILLES[note][0];
    if (signe[0] === "#") boite.innerHTML = `<svg aria-hidden="true"><use href="${signe}"/></svg>`; else boite.textContent = signe;
  },
  pastille(creer, note, options) {
    const [, nom, sens] = PASTILLES[note];
    const b = creer("button", { type: "button", className: `pastille p-${note}`, title: `${nom}: ${sens}`, ...options });
    remarques.signer(b, note);
    b.setAttribute("aria-label", nom);
    return b;
  },
  // Toutes les pastilles et leur sens, à déplier.
  legende: (creer) => creer("details", { className: "legende-pastilles" }, creer("summary", {}, "What the marks mean"),
    creer("ul", {}, ...Object.entries(PASTILLES).map(([note, [, nom, sens]]) => creer("li", {}, remarques.pastille(creer, note, { disabled: true }), creer("span", {}, creer("b", {}, nom), `: ${sens}`))))),
  lire: (manche, coup) => (manche.remarques || []).find((r) => r.coup === coup),
  // Sans commentaire ni note, la remarque est enlevée.
  ecrire(manche, neuve) {
    const autres = (manche.remarques || []).filter((r) => (neuve.coup !== undefined ? r.coup !== neuve.coup : r.temps !== neuve.temps));
    manche.remarques = neuve.commentaire || neuve.note ? [...autres, neuve] : autres;
  },
  // Le petit formulaire. valider reçoit ton commentaire, annuler ferme.
  formulaire(creer, titre, commentaire, valider, annuler) {
    const champ = creer("textarea", { value: commentaire || "", rows: 2, maxLength: 1000, placeholder: "Why?" });
    champ.setAttribute("aria-label", titre);
    const f = creer("form", { className: "remarque", onsubmit: (ev) => { ev.preventDefault(); valider(champ.value.trim()); } },
      creer("b", {}, titre), champ, creer("div", { className: "barre" }, creer("button", { type: "submit" }, "Save"), creer("button", { type: "button", onclick: annuler }, "Cancel")));
    setTimeout(() => champ.focus());
    return f;
  },
  // Un moment du combat : le film se met en pause, et on retient où il en était. boite : là où s'affichent ces remarques.
  secondes: (temps) => `${(temps / 1000).toFixed(1)}s`,
  montrerMoments(creer, boite, manche) {
    boite.replaceChildren(...(manche.remarques || []).filter((r) => r.temps !== undefined).map((r) =>
      creer("p", { className: "ma-remarque" }, creer("b", {}, remarques.secondes(r.temps) + " "), r.commentaire)));
  },
  noterMoment(creer, boite, film, manche, garder) {
    const page = film.contentDocument, ferme = () => remarques.montrerMoments(creer, boite, manche);
    if (page.getElementById("lancer").title === "Pause") page.getElementById("lancer").click();
    const temps = Number(page.getElementById("temps").value);
    ferme();
    boite.prepend(remarques.formulaire(creer, `${remarques.secondes(temps)} into the fight`, "", (commentaire) => { remarques.ecrire(manche, { temps, commentaire }); garder(); ferme(); }, ferme));
  },

  // Le curseur. valeur : où il est (vide : pas encore noté). bouger : appelé pendant qu'il glisse. fixer : quand on le lâche.
  curseur(creer, nom, valeur, bouger, fixer) {
    const dernier = NIVEAUX.length - 1, champ = creer("input", { type: "range", min: 0, max: dernier, step: 0.01, value: valeur ?? dernier / 2 }), bouton = creer("span", { className: "bouton-curseur" });
    const boite = creer("div", { className: "curseur" + (valeur === undefined ? " vide" : "") },
      creer("span", { className: "piste" }, ...NIVEAUX.map((note, i) => { const s = creer("i", {}); remarques.signer(s, note); s.style.setProperty("--p", i / dernier); return s; })), bouton, champ);
    const montrer = () => {
      const v = Number(champ.value), note = NIVEAUX[Math.round(v)], vide = boite.classList.contains("vide");
      boite.style.setProperty("--p", v / dernier);
      bouton.className = "bouton-curseur" + (vide ? "" : " p-" + note);
      if (vide) bouton.replaceChildren("↔"); else remarques.signer(bouton, note);
      champ.setAttribute("aria-valuetext", vide ? "Not rated" : PASTILLES[note][1]);
      return note;
    };
    champ.setAttribute("aria-label", `Rate: ${nom}`);
    champ.oninput = () => { boite.classList.remove("vide"); bouger(montrer()); };
    champ.onchange = () => { boite.classList.remove("vide"); fixer(Number(champ.value), montrer()); };
    // Un simple appui au milieu compte aussi : le navigateur ne signale rien quand la valeur n'a pas changé.
    champ.onpointerup = () => { if (boite.classList.contains("vide")) champ.onchange(); };
    montrer();
    return boite;
  },

  // Les coups d'une manche. Passer la souris sur un coup (ou le toucher) le montre dans l'arène et fait apparaître son curseur ; celui d'avant disparaît.
  // voir(i) : montre le coup. quitter (facultatif) : la souris a quitté la liste. garder : enregistre le match. note (facultatif) : appelé après chaque note.
  // scene : l'arène. Sur un téléphone, elle vient se coller en haut de l'écran pendant qu'on regarde un coup.
  liste({ creer, dessin, PAGE, image, match, numero, garder, scene, voir = () => {}, quitter = null, note: apresNote = () => {} }) {
    const petit = matchMedia("(max-width: 760px)"), cale = creer("div");      // cale : garde la place de l'arène, pour que rien ne saute
    function flotter(oui) {
      if (scene.classList.contains("flottante") === oui) return;
      cale.style.height = scene.offsetHeight + "px";
      if (oui) scene.before(cale); else cale.remove();
      scene.classList.toggle("flottante", oui);
    }
    const manche = match.manches[numero], contexte = { PAGE, image, match };
    let actif = -1, verrou = false, sortie = 0;      // verrou : un formulaire est ouvert, la souris ne change plus de coup
    const lignes = manche.coups_kregg.map((texte, i) => {
      const dit = coups.dire(texte), li = creer("li", { className: "coup-kregg" }), lui = coups.lire(texte);
      const entree = (ev) => { clearTimeout(sortie); if (ev.pointerType === "mouse" && !ev.buttons && !verrou) activer(i); };
      li.onpointerenter = entree;
      const ecrire = (neuf) => { remarques.ecrire(manche, { ...remarques.lire(manche, i), coup: i, texte, ...neuf }); garder(); };
      const vignette = { poser: () => PAGE.images[lui.nom], deplacer: () => PAGE.images[lui.nom], tier: () => PAGE.tiers[lui.nom]?.[lui.tier - 1], gear: () => Object.values(PAGE.gears).find((g) => g.nom === lui.gear)?.image }[lui.genre];
      const icone = vignette ? image(vignette(), lui.nom) : dessin({ relancer: "relancer", pret: "pret", revendre: "corbeille", reprendre: "annuler" }[lui.genre] || "suite");
      icone.classList.add("icone-coup"); icone.setAttribute("aria-hidden", "true"); if (icone.alt) icone.alt = "";

      function rendre() {
        const r = remarques.lire(manche, i), ici = i === actif, note = r?.note || PAR_DEFAUT[texte];
        li.classList.toggle("actif", ici);
        const nom = creer("button", { type: "button", className: "nom-coup", onclick: () => (i === actif ? voir(i) : !verrou && activer(i)), onfocus: () => { if (nom.matches(":focus-visible") && !verrou) activer(i); } }, dit);
        const etat = creer("span", { className: "etat-coup" }), dire = (n) => etat.replaceChildren(n ? PASTILLES[n][1] : ici ? "Slide to rate" : "", ...(n ? idee(n) : []));
        const noter = (neuf) => { ecrire({ note: undefined, valeur: undefined, ...neuf, suggestion: suggestions.possible(texte, neuf.note) ? r?.suggestion : undefined }); apresNote(i, neuf.note); };
        // Ce que tu aurais fait à la place.
        function idee(n) {
          const s = remarques.lire(manche, i)?.suggestion;
          if (!suggestions.possible(texte, n) || (!ici && !s)) return [];
          return [" · ", creer("button", { type: "button", className: "bouton-suggestion" + (s ? " pose" : ""), onclick: () => { activer(i); ouvrir(() => suggestions.boite(creer, contexte, manche, texte, remarques.lire(manche, i)?.suggestion, (suggestion) => ecrire({ suggestion }), fermer)); } },
            suggestions.resume(s) || (suggestions.lire(texte).genre === "case" ? "Where I'd put it" : "What I'd pick"))];
        }
        const plus = creer("div", { className: "plus-coup" });
        function ouvrir(fabriquer) { verrou = true; plus.replaceChildren(fabriquer()); }
        const commenter = () => ouvrir(() => remarques.formulaire(creer, dit, remarques.lire(manche, i)?.commentaire, (commentaire) => { ecrire({ commentaire }); fermer(); }, fermer));
        let droite;
        if (ici) {
          const place = r?.valeur ?? (r?.note && !A_PART.includes(r.note) ? NIVEAUX.indexOf(r.note) : undefined);      // une ancienne note : le milieu de sa pastille
          const drapeau = creer("button", { type: "button", className: "drapeau" + (r?.commentaire ? " pose" : ""), title: r?.commentaire ? "Edit your comment" : "Say why", onclick: commenter }, dessin("drapeau"));
          drapeau.setAttribute("aria-label", drapeau.title);
          const apart = A_PART.map((n) => { const p = remarques.pastille(creer, n, { onclick: () => { noter(n === r?.note ? {} : { note: n }); rendre(); } }); p.setAttribute("aria-pressed", String(n === note)); return p; });
          droite = creer("div", { className: "noter-coup" }, remarques.curseur(creer, dit, place, (n) => { dire(n); for (const p of apart) p.setAttribute("aria-pressed", "false"); },
            (valeur, n) => { noter({ note: n, valeur: Math.round(valeur * 100) / 100 }); dire(n); }), ...apart, drapeau);
        } else droite = creer("div", { className: "note-coup" }, ...(r?.commentaire ? [creer("span", { className: "drapeau pose", title: r.commentaire }, dessin("drapeau"))] : []),
          note ? remarques.pastille(creer, note, { onclick: () => { if (!verrou) activer(i); } }) : creer("span", { className: "pas-note", title: "Not rated yet" }));
        dire(note);
        if (r?.commentaire) plus.append(creer("em", { className: "ma-remarque" }, r.commentaire));
        const avaitFocus = li.contains(document.activeElement) && document.activeElement.classList.contains("nom-coup");
        li.replaceChildren(icone, creer("div", { className: "dire-coup" }, nom, etat), droite, plus);
        if (avaitFocus) nom.focus();
      }
      function fermer() { verrou = false; rendre(); }
      return { li, rendre };
    });
    function activer(i) {
      if (i === actif) return;
      const avant = actif;
      actif = i;
      if (avant >= 0) lignes[avant].rendre();
      if (i >= 0) { flotter(petit.matches); lignes[i].rendre(); voir(i); if (petit.matches) lignes[i].li.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
    }
    for (const l of lignes) l.rendre();
    const ol = creer("ol", { className: "coups-kregg" }, ...lignes.map((l) => l.li));
    const partir = () => { if (verrou || actif < 0) return; activer(-1); flotter(false); quitter?.(); };
    // Au doigt : toucher ailleurs referme.
    document.addEventListener("pointerdown", function ailleurs(ev) {
      if (!ol.isConnected) { flotter(false); document.removeEventListener("pointerdown", ailleurs); return; }
      if (ev.pointerType !== "mouse" && !ol.contains(ev.target) && !scene.contains(ev.target)) partir();
    });
    if (quitter) {
      ol.onpointerleave = (ev) => { if (ev.pointerType === "mouse" && !ev.buttons) { clearTimeout(sortie); sortie = setTimeout(partir, 300); } };
      ol.onpointerenter = () => clearTimeout(sortie);
      ol.quitter = () => { verrou = false; partir(); };
    }
    return ol;
  },
};
