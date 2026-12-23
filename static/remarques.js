// Tes remarques sur un coup de Kregg ou sur un moment du combat. Elles sont rangées dans le match, donc dans le fichier téléchargé.
// manche.remarques : { coup: numéro du coup, texte: ce qu'il a fait, commentaire } ou { temps: en ms, commentaire }
const remarques = {
  lire: (manche, coup) => (manche.remarques || []).find((r) => r.coup === coup),
  // Un commentaire vide enlève la remarque.
  ecrire(manche, neuve) {
    const autres = (manche.remarques || []).filter((r) => (neuve.coup !== undefined ? r.coup !== neuve.coup : r.temps !== neuve.temps));
    manche.remarques = neuve.commentaire ? [...autres, neuve] : autres;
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
  // Un coup de Kregg, avec son drapeau. garder : enregistre le match.
  coup(creer, dessin, manche, coup, texte, garder) {
    const li = creer("li", { className: "coup-kregg" });
    const montrer = () => {
      const r = remarques.lire(manche, coup);
      const b = creer("button", { type: "button", className: "drapeau" + (r ? " pose" : ""), title: r ? "Modifier ta remarque" : "Ce coup est bizarre ? Dis pourquoi", onclick: () => {
        li.append(remarques.formulaire(creer, texte, r?.commentaire, (commentaire) => { remarques.ecrire(manche, { coup, texte, commentaire }); garder(); montrer(); }, montrer));
        b.disabled = true;
      } }, dessin("drapeau"));
      b.setAttribute("aria-label", b.title);
      li.replaceChildren(creer("span", {}, texte), b, ...(r ? [creer("em", { className: "ma-remarque" }, r.commentaire)] : []));
    };
    montrer();
    return li;
  },
};
