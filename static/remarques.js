// Tes remarques sur un coup de Kregg ou sur un moment du combat. Elles sont rangées dans le match, donc dans le fichier téléchargé.
// manche.remarques : { coup: numéro du coup, texte: ce qu'il a fait, note, commentaire } ou { temps: en ms, commentaire }
const PASTILLES = {
  brillant: ["!!", "Brillant", "je ne m'y attendais pas, et il gagne la partie ou met l'autre en très grande difficulté"],
  excellent: ["!", "Excellent", "un très bon coup, qui assure un avantage"],
  correct: ["✓", "Correct", "un bon coup"],
  ok: ["=", "OK", "sans plus, il y a mieux"],
  scolaire: ["", "Scolaire", "un coup normal, un grand principe du jeu"],
  tricky: ["!?", "Tricky", "bon si l'autre réagit mal, mais il peut se retourner contre lui"],
  imprecision: ["?!", "Imprécision", "pas vraiment un bon coup, ou une perte évitable de tempo, de mana ou de Gear"],
  blunder: ["??", "Blunder", "il fait perdre la partie, ou donne un désavantage majeur"],
};
// Ces coups-là sont « Scolaire » tant que tu n'as rien choisi d'autre. Ce n'est pas écrit dans le fichier : ce n'est pas ton avis.
const PAR_DEFAUT = { "Relancer les cartes": "scolaire", "Prêt": "scolaire" };
const remarques = {
  pastille(creer, note, options) {
    const [signe, nom, sens] = PASTILLES[note];
    const b = creer("button", { type: "button", className: `pastille p-${note}`, title: `${nom} : ${sens}`, ...options });
    if (signe) b.append(signe); else b.innerHTML = '<svg aria-hidden="true"><use href="#b-livre"/></svg>';
    b.setAttribute("aria-label", nom);
    return b;
  },
  // Les huit pastilles et leur sens, à déplier.
  legende: (creer) => creer("details", { className: "legende-pastilles" }, creer("summary", {}, "Les pastilles"),
    creer("ul", {}, ...Object.entries(PASTILLES).map(([note, [, nom, sens]]) => creer("li", {}, remarques.pastille(creer, note, { disabled: true }), creer("span", {}, creer("b", {}, nom), ` : ${sens}`))))),
  lire: (manche, coup) => (manche.remarques || []).find((r) => r.coup === coup),
  // Sans commentaire ni pastille, la remarque est enlevée.
  ecrire(manche, neuve) {
    const autres = (manche.remarques || []).filter((r) => (neuve.coup !== undefined ? r.coup !== neuve.coup : r.temps !== neuve.temps));
    manche.remarques = neuve.commentaire || neuve.note ? [...autres, neuve] : autres;
  },
  // Le petit formulaire. valider reçoit ton commentaire, annuler ferme.
  formulaire(creer, titre, commentaire, valider, annuler) {
    const champ = creer("textarea", { value: commentaire || "", rows: 2, maxLength: 1000, placeholder: "Pourquoi c'est bizarre ou mauvais ?" });
    champ.setAttribute("aria-label", titre);
    const f = creer("form", { className: "remarque", onsubmit: (ev) => { ev.preventDefault(); valider(champ.value.trim()); } },
      creer("b", {}, titre), champ, creer("div", { className: "barre" }, creer("button", { type: "submit" }, "Enregistrer"), creer("button", { type: "button", onclick: annuler }, "Annuler")));
    setTimeout(() => champ.focus());
    return f;
  },
  // Un moment du combat : le film se met en pause, et on retient où il en était. boite : là où s'affichent ces remarques.
  secondes: (temps) => `${(temps / 1000).toFixed(1).replace(".", ",")} s`,
  montrerMoments(creer, boite, manche) {
    boite.replaceChildren(...(manche.remarques || []).filter((r) => r.temps !== undefined).map((r) =>
      creer("p", { className: "ma-remarque" }, creer("b", {}, remarques.secondes(r.temps) + " "), r.commentaire)));
  },
  noterMoment(creer, boite, film, manche, garder) {
    const page = film.contentDocument, ferme = () => remarques.montrerMoments(creer, boite, manche);
    if (page.getElementById("lancer").title === "Pause") page.getElementById("lancer").click();
    const temps = Number(page.getElementById("temps").value);
    ferme();
    boite.prepend(remarques.formulaire(creer, `À ${remarques.secondes(temps)} du combat`, "", (commentaire) => { remarques.ecrire(manche, { temps, commentaire }); garder(); ferme(); }, ferme));
  },
  // Un coup de Kregg, avec son drapeau et ses pastilles. Une fois noté, seule ta pastille reste : un clic dessus pour changer. garder : enregistre le match.
  coup(creer, dessin, manche, coup, texte, garder) {
    const li = creer("li", { className: "coup-kregg" });
    const montrer = (choisir) => {
      const r = remarques.lire(manche, coup), actuelle = r?.note || PAR_DEFAUT[texte];
      const noter = (note) => { remarques.ecrire(manche, { ...r, coup, texte, note }); garder(); montrer(); };
      const notes = creer("span", { className: "pastilles" }, ...(actuelle && !choisir ? [remarques.pastille(creer, actuelle, { onclick: () => montrer(true) }), creer("small", {}, PASTILLES[actuelle][1])]
        : Object.keys(PASTILLES).map((note) => {
          const p = remarques.pastille(creer, note, { onclick: () => noter(note === r?.note ? undefined : note) });
          p.setAttribute("aria-pressed", String(note === actuelle));
          return p;
        })));
      const b = creer("button", { type: "button", className: "drapeau" + (r?.commentaire ? " pose" : ""), title: r?.commentaire ? "Modifier ton commentaire" : "Dire pourquoi", onclick: () => {
        li.append(remarques.formulaire(creer, texte, r?.commentaire, (commentaire) => { remarques.ecrire(manche, { ...remarques.lire(manche, coup), coup, texte, commentaire }); garder(); montrer(); }, () => montrer()));
        b.disabled = true;
      } }, dessin("drapeau"));
      b.setAttribute("aria-label", b.title);
      li.replaceChildren(creer("span", {}, texte), b, notes, ...(r?.commentaire ? [creer("em", { className: "ma-remarque" }, r.commentaire)] : []));
    };
    montrer();
    return li;
  },
};
