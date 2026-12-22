// La page de l'IA : revoir ses matchs, décision par décision.
(function () {
  const PAGE = JSON.parse(document.getElementById("donnees").textContent);
  const el = (id) => document.getElementById(id);
  const pourcent = (n) => (n > 0 && n < 0.01 ? "< 1" : Math.round(n * 100)) + " %";
  const ADVERSAIRES = { hasard: "Bot au hasard", simple: "Bot au plan simple", calcul: "Bot qui calcule" };
  const adversaire = (nom) => ADVERSAIRES[nom] || `Elle-même (version ${nom})`;

  // Fabrique un élément : creer("b", { className: "x" }, "texte", autreElement)
  function creer(balise, options = {}, ...contenu) {
    const e = Object.assign(document.createElement(balise), options);
    e.append(...contenu);
    return e;
  }

  // ---------------------------------------------------------------- Liste des matchs
  let match = null, etapes = [], ici = 0;

  for (const nom of new Set(PAGE.ia.matchs.map((m) => m.adversaire))) {
    el("filtre").append(new Option(adversaire(nom), nom));
  }
  function lister() {
    const voulu = el("filtre").value;
    el("liste-matchs").replaceChildren(...PAGE.ia.matchs.filter((m) => !voulu || m.adversaire === voulu).map((m) => {
      const b = creer("button", { type: "button", onclick: () => ouvrir(m.id) },
        creer("b", { className: m.resultat === 1 ? "bonus" : "adverse" }, `${m.resultat === 1 ? "Gagné" : m.resultat ? "Perdu" : "Égalité"} ${m.gagnees}-${m.perdues}`),
        creer("span", {}, adversaire(m.adversaire)),
        creer("small", {}, m.version === PAGE.ia.meilleure ? `version ${m.version}` : `version ${m.version}, la première`));
      b.dataset.id = m.id;
      b.setAttribute("aria-pressed", String(match !== null && match.id === m.id));
      return creer("li", {}, b);
    }));
  }
  el("filtre").onchange = lister;

  async function ouvrir(id) {
    try {
      const reponse = await fetch(`${PAGE.dossier}match-${id}.json`);
      if (!reponse.ok) throw new Error();
      match = await reponse.json();
    } catch {
      el("pensee").replaceChildren(creer("p", { className: "erreur" }, "Ce match ne se charge pas. Recharge la page."));
      return;
    }
    // Une étape par décision, puis une étape pour le combat de la manche.
    etapes = [];
    match.manches.forEach((m, i) => {
      match.decisions.filter((d) => d.manche === i + 1).forEach((d) => etapes.push({ manche: i + 1, d }));
      etapes.push({ manche: i + 1, combat: m });
    });
    el("etape").max = etapes.length - 1;
    ici = 0;
    lister();
    montrer();
  }

  // ---------------------------------------------------------------- Plateau
  function image(adresse, classe, titre) {
    return creer("img", { src: adresse, className: classe, alt: titre, title: titre });
  }

  function poser(cases, [nom, x, y, tiers, gear], adverse, fantome) {
    const td = cases[y][x];
    const u = creer("div", { className: "pion" + (adverse ? " rouge" : "") + (fantome ? " fantome" : "") }, image(PAGE.images[nom], "", nom));
    const bas = creer("span", { className: "tiers" });
    tiers.forEach((t) => bas.append(image(PAGE.tiers[nom][t - 1], "", `Amélioration ${t}`)));
    if (gear) u.append(image(PAGE.gears[gear].image, "gear-pose", PAGE.gears[gear].nom));
    u.append(bas);
    td.append(u);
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
    miennes.forEach((u) => poser(cases, u, false));
    // Le plateau adverse est noté de son côté : on le tourne.
    adverses.forEach(([nom, x, y, tiers, gear]) => poser(cases, [nom, 4 - x, 7 - y, tiers, gear], true));
    if (decision && decision.cases.length) {
      decision.cases.forEach((p, i) => {
        if (p < 0.005) return;
        const td = cases[4 + Math.floor(i / 5)][i % 5];
        td.style.boxShadow = `inset 0 0 0 100px rgba(255, 208, 74, ${0.12 + 0.6 * p})`;
        td.append(creer("em", {}, pourcent(p)));
      });
      const [, nom, lettre, rang] = decision.choix.match(/^(?:Poser|Déplacer) (.+) en ([a-e])([1-4])$/);
      poser(cases, [nom, "abcde".indexOf(lettre), 3 + Number(rang), [], null], false, true);
    }
  }

  // ---------------------------------------------------------------- Ce qu'elle pense
  function barre(nom, valeur, choisi) {
    const trait = creer("i");
    trait.style.width = `${Math.max(1, valeur * 100)}%`;
    return creer("li", { className: choisi ? "choisi" : "" }, creer("span", {}, nom), creer("b", {}, pourcent(valeur)), creer("div", {}, trait));
  }

  function montrer() {
    const e = etapes[ici], n = e.manche, avant = match.manches[n - 2];
    const p = el("pensee");
    el("etape").value = ici;
    el("position").textContent = `${ici + 1} / ${etapes.length}`;
    el("avant").disabled = ici === 0;
    el("apres").disabled = ici === etapes.length - 1;
    const manches = creer("div", { className: "barre manches" }, ...match.manches.map((m, i) => {
      const b = creer("button", { type: "button", onclick: () => aller(etapes.findIndex((s) => s.manche === i + 1)) },
        `Manche ${i + 1}`, creer("small", { className: m.gagnant === 1 ? "bonus" : "adverse" }, m.gagnant === 1 ? "gagnée" : m.gagnant ? "perdue" : "égalité"));
      b.setAttribute("aria-pressed", String(i + 1 === n));
      return b;
    }));
    const titre = creer("h3", {}, match.resultat === 1 ? "Match gagné" : match.resultat ? "Match perdu" : "Égalité", ` contre : ${adversaire(match.adversaire)}`);

    if (e.combat) {
      const m = e.combat;
      plateau(m.equipe, m.equipe_adverse, null);
      el("info-adverse").textContent = `${m.energie_adverse} énergie gardée`;
      el("info-ia").textContent = `${m.energie} énergie gardée`;
      const lien = "#" + [PAGE.ia.carte, ...m.equipe.map((u) => [u, false]), ...m.equipe_adverse.map((u) => [u, true])].map((u) => {
        if (typeof u === "string") return u;
        const [[nom, x, y, tiers, gear], adverse] = u;
        return [nom, adverse ? 4 - x : x, adverse ? 7 - y : y, tiers.join(""), gear || ""].join(".");
      }).map(encodeURIComponent).join("~");
      p.replaceChildren(titre, manches,
        creer("p", { className: "issue " + (m.gagnant === 1 ? "bonus" : "adverse") }, m.gagnant === 1 ? "Elle gagne le combat" : m.gagnant ? "Elle perd le combat" : "Combat nul"),
        creer("p", {}, creer("a", { className: "gros-bouton", href: PAGE.simulateur + lien }, "Voir le combat")));
      if (m.simulateur !== m.gagnant) {
        p.append(creer("p", { className: "note" }, "Combat fragile : le simulateur montrera un autre gagnant, car ici l'adversaire agissait en premier au même instant."));
      }
      return;
    }

    const d = e.d;
    plateau(d.equipe, avant ? avant.equipe_adverse : [], d);
    el("info-adverse").textContent = avant ? "tel qu'elle l'a vu au dernier combat" : "elle ne le connaît pas encore";
    el("info-ia").textContent = `${d.energie} énergie, ${d.relances} relance${d.relances > 1 ? "s" : ""}`;
    const cartes = creer("div", { className: "main-ia" }, ...d.main.map((nom) => nom
      ? creer("span", {}, image(PAGE.images[nom], "", nom), creer("small", {}, nom))
      : creer("span", { className: "vide" }, creer("small", {}, "vide"))));
    p.replaceChildren(titre, manches,
      creer("p", { className: "issue" }, d.choix),
      creer("h4", {}, "Ses hésitations"),
      creer("ul", { className: "barres" }, ...d.hesitations.map(([nom, v]) => barre(nom, v, nom === d.choix))),
      creer("h4", {}, "Ses chances de gagner le match, selon elle"),
      creer("ul", { className: "barres chances" }, barre("", d.chances, false)),
      creer("h4", {}, "Ses cartes"), cartes,
      creer("p", { className: "aide" }, d.gears.length ? "Gears pas encore posés : " + d.gears.map((g) => PAGE.gears[g].nom).join(", ") : "Ses deux Gears sont posés."));
  }

  function aller(n) {
    if (!match) return;
    ici = Math.max(0, Math.min(etapes.length - 1, n));
    montrer();
  }
  el("avant").onclick = () => aller(ici - 1);
  el("apres").onclick = () => aller(ici + 1);
  el("etape").oninput = () => aller(Number(el("etape").value));
  document.addEventListener("keydown", (ev) => {
    if (ev.target.matches("input, select") || ev.ctrlKey || ev.altKey || ev.metaKey) return;
    if (ev.key === "ArrowLeft") aller(ici - 1);
    if (ev.key === "ArrowRight") aller(ici + 1);
  });

  // ---------------------------------------------------------------- Courbe des progrès
  const dessinerCourbe = () => courbe(el("courbe"),
    PAGE.ia.courbe.map((p) => ({ ...p, titre: "Vers" })),
    [["hasard", "Contre le hasard", "#3987e5"], ["simple", "Contre le plan simple", "#d95926"], ["elle", "Contre ses anciennes versions", "#199e70"]]);
  dessinerCourbe();
  window.addEventListener("resize", dessinerCourbe);

  lister();
  if (PAGE.ia.matchs.length) ouvrir(PAGE.ia.matchs[0].id);
})();
