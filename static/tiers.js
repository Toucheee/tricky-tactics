// Les améliorations (T1, T2, T3) que tu as débloquées, et celles de Kregg. Gardées dans ton navigateur : rien n'est envoyé.
// Utilisé par « Jouer contre Kregg », « Mes matchs » et le laboratoire. Une unité absente de la liste a tout débloqué.
const tiers = {
  TOUS: [1, 2, 3],
  lire() {
    let l = null;
    try { l = JSON.parse(localStorage.getItem("mes-tiers")); } catch { /* mémoire du navigateur bloquée ou abîmée */ }
    const propre = (o) => Object.fromEntries(Object.entries(o && typeof o === "object" ? o : {}).filter(([, v]) => Array.isArray(v)).map(([nom, v]) => [nom, this.TOUS.filter((t) => v.includes(t))]));
    return { toi: propre(l?.toi), kregg: propre(l?.kregg) };
  },
  garder(l) { try { localStorage.setItem("mes-tiers", JSON.stringify(l)); } catch { /* tant pis : gardées jusqu'à la fermeture */ } },
  // qui : "toi" ou "kregg".
  de(qui, nom) { return this.choix[qui][nom] ?? this.TOUS; },
  complet(qui, noms) { return noms.every((nom) => this.de(qui, nom).length === 3); },
  duDeck(qui, unites) { return Object.fromEntries(unites.map((nom) => [nom, [...this.de(qui, nom)]])); },
  // Pour un deck enregistré dans un match. Les vieux matchs ne disent rien : tout était débloqué.
  debloques(deck, nom) { return deck.tiers?.[nom] ?? this.TOUS; },
  // Ce qui manque à chaque unité du deck, comme Rust le lit : 2 pour T1, 4 pour T2, 8 pour T3.
  bloques(deck) { return deck.unites.map((nom) => this.TOUS.filter((t) => !this.debloques(deck, nom).includes(t)).reduce((s, t) => s + 2 ** t, 0)); },

  // Une grille : chaque unité avec ses trois améliorations, à allumer ou éteindre. change : appelé après chaque clic.
  boite({ qui, noms, PAGE, ouverte, ouvrir, change = () => {} }) {
    const creer = (balise, options = {}, ...contenu) => { const e = Object.assign(document.createElement(balise), options); e.append(...contenu); return e; };
    const resume = creer("summary"), grille = creer("div", { className: "grille-tiers" });
    const mettre = (f) => { for (const nom of noms) this.choix[qui][nom] = f(nom); fini(); };
    const fini = () => { this.garder(this.choix); dessiner(); change(); };
    const dessiner = () => {
      const n = noms.reduce((s, nom) => s + this.de(qui, nom).length, 0);
      resume.textContent = `${qui === "toi" ? "Tes améliorations débloquées" : "Celles de Kregg"} : ${n} sur ${noms.length * 3}`;
      grille.replaceChildren(...noms.map((nom) => creer("div", {},
        PAGE.images[nom] ? creer("img", { src: PAGE.images[nom], alt: "", title: nom }) : creer("b", { title: nom }, nom.split(" ").map((m) => m[0]).join("")),
        ...this.TOUS.map((t) => {
          const oui = this.de(qui, nom).includes(t), image = PAGE.tiers[nom]?.[t - 1];
          const b = creer("button", { type: "button", title: `${nom} T${t} : ${oui ? "débloquée" : "pas débloquée"}\n${PAGE.textes[nom][t - 1] || ""}`,
            onclick: () => { this.choix[qui][nom] = this.TOUS.filter((x) => (x === t ? !oui : this.de(qui, nom).includes(x))); fini(); grille.querySelector(`[data-cle="${nom}${t}"]`)?.focus(); } }, image ? creer("img", { src: image, alt: "" }) : "T" + t);
          b.dataset.cle = nom + t;
          b.setAttribute("aria-label", `${nom}, amélioration ${t}`);
          b.setAttribute("aria-pressed", String(oui));
          return b;
        }))));
    };
    dessiner();
    const bouton = (texte, f) => creer("button", { type: "button", onclick: () => mettre(f) }, texte);
    const e = creer("details", { className: "boite-tiers", open: Boolean(ouverte) }, resume,
      creer("div", { className: "barre" }, bouton("Toutes", () => [1, 2, 3]), bouton("Aucune", () => []), ...(qui === "kregg" ? [bouton("Comme les tiennes", (nom) => [...this.de("toi", nom)])] : [])), grille);
    e.ontoggle = () => ouvrir?.(e.open);
    return e;
  },
};
tiers.choix = tiers.lire();
