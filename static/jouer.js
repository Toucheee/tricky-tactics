// Jouer un match contre Lorelei. Les règles sont dans match.py : ici, seulement l'affichage et les clics.
(function () {
  const PAGE = JSON.parse(document.getElementById("donnees").textContent);
  const el = (id) => document.getElementById(id);
  const creer = (balise, options = {}, ...contenu) => { const e = Object.assign(document.createElement(balise), options); e.append(...contenu); return e; };
  const image = (adresse, titre, classe = "") => creer("img", { src: adresse, alt: titre, title: titre, className: classe });

  // ---------------------------------------------------------------- Moteur
  const ouvrier = new Worker(PAGE.static + "moteur-match.js", { type: "module" });
  const attentes = {};
  let numero = 0;
  function demander(genre, contenu = {}) {
    return new Promise((ok, non) => { attentes[++numero] = { ok, non }; ouvrier.postMessage({ genre, numero, ...contenu }); });
  }
  ouvrier.onmessage = ({ data }) => {
    const { ok, non } = attentes[data.numero];
    delete attentes[data.numero];
    data.erreur ? non(new Error(data.erreur)) : ok(data.resultat);
  };

  let e = null;            // l'état du match, donné par partie.py
  let geste = null;        // ce que tu tiens : { genre: "carte", place } ou { genre: "gear", gear } ou { genre: "unite", nom }
  let occupe = true;
  const manches = [];      // les décisions de Lorelei, montrées après chaque combat

  // Un bouton avec une icône : son nom est dans la bulle et pour les lecteurs d'écran. suite : un nombre, une image...
  const dessin = (nom) => { const s = creer("span", { className: "ico" }); s.innerHTML = `<svg aria-hidden="true"><use href="#b-${nom}"/></svg>`; return s; };
  function boutonIcone(nom, texte, options, ...suite) {
    const b = creer("button", { type: "button", title: texte, className: "bouton-ico", ...options }, dessin(nom), ...suite);
    b.setAttribute("aria-label", texte);
    return b;
  }

  function message(texte, erreur) {
    el("message").textContent = texte;
    el("message").className = erreur ? "erreur" : "";
  }
  async function agir(...action) {
    if (occupe) return;
    occupe = true;
    // Après un déplacement, l'unité reste prise : on peut la bouger autant qu'on veut.
    try { e = await demander("agir", { action }); if (action[0] === "acheter") {
      geste = { genre: "unite", nom: e.unites[e.unites.length - 1].nom };      // on voit tout de suite ce qu'elle atteint
    } else if (action[0] !== "deplacer") geste = null; }
    catch (erreur) { message("Ce n'est pas possible.", true); console.error(erreur); occupe = false; return; }
    occupe = false;
    montrer();
  }

  // ---------------------------------------------------------------- Affichage
  const maUnite = (nom) => e.unites.find((u) => u.nom === nom);
  const prix = (n) => creer("span", { className: "cout" }, String(n));

  function pion(u, rouge) {
    const p = creer("div", { className: "pion" + (rouge ? " rouge" : "") }, image(PAGE.images[u.nom], u.nom));
    if (u.gear) p.append(image(PAGE.gears[u.gear].image, PAGE.gears[u.gear].nom, "gear-pose"));
    p.append(creer("span", { className: "tiers" }, ...u.tiers.map((t) => image(PAGE.tiers[u.nom][t - 1], `Amélioration ${t}`))));
    return p;
  }

  // La portée et les effets de ce que tu tiens. survol : la case où tu passes la souris.
  function voirPortees(survol) {
    const toutes = [...e.unites.map((u) => ({ ...u, camp: 0 })), ...e.adverses.map((u) => ({ ...u, camp: 1 }))];
    let u = null;
    if (geste && geste.genre === "unite") u = toutes.find((v) => v.camp === 0 && v.nom === geste.nom);
    if (geste && geste.genre === "adverse") u = toutes.find((v) => v.camp === 1 && v.nom === geste.nom);
    if (geste && geste.genre === "carte") {
      const nom = e.main[geste.place];
      u = toutes.find((v) => v.camp === 0 && v.nom === nom) || (survol && { nom, camp: 0, tiers: [], gear: null });
    }
    if (u && survol) u = { ...u, x: survol[0], y: survol[1] };
    const zones = u ? portees(u, PAGE.carte, PAGE.portees[u.nom], toutes.filter((v) => v.nom !== u.nom || v.camp !== u.camp)) : [];
    montrerPortees((x, y) => el("vu").rows[y].cells[x], el("legende-portees"), zones, u ? u.nom : "");
  }

  function plateau() {
    const tenue = geste && geste.genre === "unite" ? maUnite(geste.nom) : null;
    const poser = geste && (geste.genre === "carte" ? !maUnite(e.main[geste.place]) : tenue && tenue.neuve);
    el("vu").tBodies[0].replaceChildren(...PAGE.carte.map((ligne, y) => creer("tr", {}, ...[...ligne].map((c, x) => {
      const td = creer("td");
      td.dataset.nom = nomCase(x, y);
      const b = creer("button", { type: "button", onclick: () => cliquer(x, y) });
      if (c !== ".") b.innerHTML = `<svg class="terrain" aria-hidden="true"><use href="#t-${c}"/></svg>`;
      const mienne = e.unites.find((u) => u.x === x && u.y === y), adverse = e.adverses.find((u) => u.x === x && u.y === y);
      if (mienne) b.append(pion(mienne, false));
      if (adverse) b.append(pion(adverse, true));
      const libre = e.libres.some(([a, d]) => a === x && d === y);
      b.disabled = !mienne && !adverse && !(poser && libre);
      if (poser && libre) {
        td.className = "libre";
        b.onpointerenter = () => voirPortees([x, y]);
        b.onpointerleave = () => voirPortees();
      }
      if (mienne && geste && (geste.genre === "gear" ? !mienne.gear : geste.genre === "unite" && geste.nom === mienne.nom)) td.className = "libre";
      b.setAttribute("aria-label", mienne ? mienne.nom : adverse ? `${adverse.nom} adverse` : nomCase(x, y));
      td.append(b);
      return td;
    }))));
    voirPortees();
  }

  function cliquer(x, y) {
    const u = e.unites.find((v) => v.x === x && v.y === y);
    if (u && geste && geste.genre === "gear") { u.gear ? message("Cette unité a déjà un Gear.", true) : agir("poser_gear", geste.gear, u.nom); return; }
    if (u) { geste = geste && geste.genre === "unite" && geste.nom === u.nom ? null : { genre: "unite", nom: u.nom }; montrer(); return; }
    const adverse = e.adverses.find((v) => v.x === x && v.y === y);
    if (adverse) { geste = geste && geste.genre === "adverse" && geste.nom === adverse.nom ? null : { genre: "adverse", nom: adverse.nom }; montrer(); return; }
    if (geste && geste.genre === "carte") agir("acheter", geste.place, x, y);
    if (geste && geste.genre === "unite") agir("deplacer", geste.nom, x, y);
  }

  function coeurs(boite, n) {
    boite.replaceChildren(...[0, 1, 2].map((i) => creer("i", { className: i < n ? "" : "perdu-coeur" }, "♥")));
    boite.setAttribute("aria-label", `${Math.max(0, n)} cœurs`);
  }
  function bandeaux() {
    coeurs(el("coeurs-toi"), e.coeurs);
    coeurs(el("coeurs-adverse"), e.coeurs_adverses);
    el("energie-toi").textContent = e.energie;
    el("manches").replaceChildren(...[0, 1, 2, 3, 4].map((i) => {
      const jouee = i < e.resultats.length, g = e.resultats[i];
      return creer("li", { className: jouee ? (g === 0 ? "gagne" : "perdu") : !e.fini && i === e.manche - 1 ? "ici" : "" },
        jouee ? (g === 0 ? "Gagnée" : g === 1 ? "Perdue" : "Égalité") : `Manche ${i + 1}`);
    }));
  }

  function montrer() {
    el("film").hidden = true;
    el("vu").hidden = false;
    el("achats").hidden = false;
    el("apres").hidden = true;
    bandeaux();
    el("info-toi").textContent = "";
    el("info-adverse").textContent = e.manche > 1 ? "équipe du dernier combat" : "ses deux troupes de départ";
    plateau();

    el("main").replaceChildren(...e.main.map((nom, place) => {
      if (!nom) return creer("span", { className: "vide" }, creer("small", {}, "vide"));
      const posee = maUnite(nom), trop = PAGE.couts[nom] > e.energie, plein = posee && !e.possibles[nom].length;
      const b = creer("button", { type: "button", disabled: trop || plein, onclick: () => { geste = geste && geste.place === place ? null : { genre: "carte", place }; montrer(); } },
        image(PAGE.images[nom], ""), prix(PAGE.couts[nom]), creer("small", {}, nom), creer("small", { className: "aide" }, plein ? "au maximum" : trop ? "trop cher" : posee ? "améliorer" : "poser"));
      b.setAttribute("aria-pressed", String(Boolean(geste && geste.place === place)));
      return b;
    }));

    const carte = geste && geste.genre === "carte" ? e.main[geste.place] : null;
    el("ameliorer").replaceChildren(...(carte && maUnite(carte) ? e.possibles[carte].map((t) => creer("button", { type: "button", className: "choix-tier", onclick: () => agir("ameliorer", geste.place, t) },
      image(PAGE.tiers[carte][t - 1], ""), creer("span", {}, PAGE.textes[carte][t - 1] || "?"))) : []));

    el("tes-gears").replaceChildren(...(e.gears.length ? e.gears.map((g) => {
      const b = creer("button", { type: "button", className: "gear-choix", onclick: () => { geste = geste && geste.gear === g ? null : { genre: "gear", gear: g }; montrer(); } }, image(PAGE.gears[g].image, ""), PAGE.gears[g].nom);
      b.setAttribute("aria-pressed", String(Boolean(geste && geste.gear === g)));
      return b;
    }) : [creer("span", { className: "aide" }, "Tes deux Gears sont posés.")]));

    const u = geste && geste.genre === "unite" ? maUnite(geste.nom) : null;
    el("unite").replaceChildren(...(u ? [creer("h2", {}, u.nom), creer("div", { className: "barre" },
      ...(u.neuve && !u.offerte ? [boutonIcone("corbeille", `Revendre : +${PAGE.couts[u.nom] * (1 + u.tiers.length)} énergie`, { onclick: () => agir("revendre", u.nom) }, creer("span", { className: "energie" }, "+" + PAGE.couts[u.nom] * (1 + u.tiers.length)))] : []),
      ...(u.gear_neuf ? [boutonIcone("annuler", "Reprendre le Gear", { onclick: () => agir("reprendre_gear", u.nom) }, image(PAGE.gears[u.gear].image, ""))] : []))] : []));

    const relances = `Relancer les cartes : ${e.relances} restantes`;
    el("relancer").replaceChildren(dessin("relancer"), String(e.relances));
    el("relancer").title = relances;
    el("relancer").setAttribute("aria-label", relances);
    el("relancer").disabled = !e.relances;
    message(!geste ? `Choisis une carte, un Gear ou une de tes unités.` + (e.manche === 1 ? " Tu peux bouger tes deux unités de départ autant que tu veux avant le combat." : "")
      : geste.genre === "adverse" ? `Ce que le ${geste.nom} adverse peut atteindre, ${e.manche > 1 ? "comme au dernier combat" : "s'il ne bouge pas"}.`
      : geste.genre === "gear" ? "Clique sur l'unité qui le portera."
      : carte ? (maUnite(carte) ? "Choisis l'amélioration." : "Clique sur une case jaune pour la poser.")
      : u.neuve ? "Clique sur une case jaune pour la déplacer, autant de fois que tu veux avant le combat." : "Elle ne peut plus bouger : elle a déjà combattu.");
  }

  // ---------------------------------------------------------------- Combat
  let filmPret = null;
  function preparerFilm() {
    filmPret = new Promise((ok) => window.addEventListener("message", (ev) => {
      if (ev.origin === location.origin && ev.source === el("film").contentWindow && ev.data === "pret") ok();
    }));
    el("film").src = PAGE.simulateur + "?match";
  }

  el("pret").onclick = async () => {
    if (occupe) return;
    occupe = true;
    el("achats").hidden = true;
    message("Lorelei réfléchit : elle essaie des milliers de combats...");
    let r;
    try { r = await demander("combattre"); }
    catch (erreur) { message("Le calcul a échoué. Recharge la page.", true); console.error(erreur); return; }
    e = r.etat;
    manches.push(r);
    el("vu").hidden = true;
    el("film").hidden = false;
    await filmPret;
    el("film").contentWindow.postMessage({ carte: PAGE.ia.carte, equipes: r.combat.equipes, premier: r.combat.premier }, location.origin);
    const suite = boutonIcone("suite", "Continuer", { id: "suite", onclick: apresCombat });
    el("apres").replaceChildren(suite);
    el("apres").hidden = false;
    message("Regarde le combat, puis continue.");
  };

  function apresCombat() {
    const r = manches[manches.length - 1], n = manches.length;
    const pourcent = (v) => Math.round(v * 100) + " %";
    const fin = r.combat.gagnant === 0 ? "gagnée" : r.combat.gagnant === 1 ? "perdue" : "à égalité";
    const { plans } = r.pensee, { compares } = plans[plans.length - 1];
    el("historique").prepend(creer("details", { open: true },
      creer("summary", {}, `Manche ${n} ${fin} : ce que Lorelei a fait`),
      creer("p", {}, creer("b", {}, pourcent(plans[plans.length - 1].chances)), " de chances de gagner le match, d'après elle avant ce combat. ",
        creer("span", { className: "aide" }, `${r.pensee.combats.toLocaleString("fr")} combats essayés en ${r.pensee.duree.toFixed(1).replace(".", ",")} s.`)),
      creer("ol", {}, ...plans.flatMap((p) => p.phrases.map((texte) => creer("li", {}, texte)))),
      ...(compares.length > 1 ? [creer("p", { className: "aide" }, "Les achats qu'elle a comparés avec ses dernières cartes :"),
        creer("table", { className: "liste compares" }, ...compares.map(([texte, c], i) => creer("tr", { className: i ? "" : "choisi" },
          creer("td", {}, texte), creer("td", {}, pourcent(c)))))] : [])));
    [...el("historique").children].slice(1).forEach((d) => { d.open = false; });
    occupe = false;
    if (!e.fini) { montrer(); return; }
    bandeaux();
    el("info-adverse").textContent = "";
    message("");
    el("apres").replaceChildren(
      creer("p", { className: "issue " + (e.gagnant === 0 ? "bonus" : "adverse") }, e.gagnant === 0 ? "Tu gagnes le match !" : e.gagnant === 1 ? "Lorelei gagne le match." : "Match nul."),
      boutonIcone("relancer", "Nouveau match", { id: "suite", onclick: commencer }));
  }

  async function commencer() {
    occupe = true;
    manches.length = 0;
    el("historique").replaceChildren();
    e = await demander("nouvelle", { partie: { stats: PAGE.stats, couts: PAGE.couts, carte: PAGE.carte, graine: Math.floor(Math.random() * 1e9) } });
    geste = null;
    occupe = false;
    montrer();
  }

  el("relancer").onclick = () => agir("relancer");
  const adresse = (a) => new URL(a, location.href).href;
  preparerFilm();
  demander("charger", { cerveau: adresse(PAGE.cerveau), moteur: adresse(PAGE.moteur), regles: PAGE.regles, reflexion: PAGE.reflexion, python: Object.fromEntries(Object.entries(PAGE.python).map(([n, a]) => [n, adresse(a)])) })
    .then(commencer)
    .catch((erreur) => { message("Lorelei n'a pas pu se charger. Vérifie ta connexion, puis recharge la page.", true); console.error(erreur); });
})();
