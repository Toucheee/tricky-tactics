// Le créateur de deck, comme l'écran Deck du jeu : tes six unités et tes deux Gears au-dessus, la réserve en dessous, et deux boutons
// pour passer des unités aux Gears. On glisse les images avec la souris ou le doigt ; un simple clic marche aussi.
// Sert sur l'accueil et avant un match contre Kregg. Tout est gardé dans ton navigateur : rien n'est envoyé.
const memoire = {
  lire(cle, sinon = null) { try { return JSON.parse(localStorage.getItem(cle)) ?? sinon; } catch { return sinon; } },
  ecrire(cle, v) { try { localStorage.setItem(cle, JSON.stringify(v)); } catch { /* tant pis : gardé jusqu'à la fermeture */ } },
};

// PAGE : les données de la page. changer(etat) : appelé après chaque changement. enregistre(deck) : quand un deck vient d'être nommé.
function createurDeck({ PAGE, creer, image, changer = () => {}, enregistre = () => {} }) {
  const NOMS = PAGE.noms, GEARS = PAGE.cles_gears;
  const connus = (l, tous) => (Array.isArray(l) ? l.filter((x, i) => tous.includes(x) && l.indexOf(x) === i) : []);
  const places = (l, n) => Array.from({ length: n }, (_, i) => l[i] ?? null);
  const avant = memoire.lire("avant-match", {});
  let carte = PAGE.cartes[avant.carte] ? avant.carte : "";                 // vide : au hasard
  const deck = { unites: places(connus(avant.unites, NOMS).slice(0, 6), 6), gears: places(connus(avant.gears, GEARS).slice(0, 2), 2) };
  // Tes decks enregistrés. Les deux premières unités de chacun sont celles du départ.
  const lesDecks = () => (Array.isArray(memoire.lire("mes-decks")) ? memoire.lire("mes-decks") : []).map((d) => ({ nom: String(d?.nom || "Deck"), unites: connus(d?.unites, NOMS), gears: connus(d?.gears, GEARS) }))
    .filter((d) => d.unites.length === 6 && d.gears.length === 2);
  let decks = lesDecks(), page = "unites", efface = null;

  const pareil = (d) => d.unites.join() === deck.unites.join() && [...d.gears].sort().join() === [...deck.gears].sort().join();
  let actif = decks.find((d) => d.nom === avant.deck)?.nom ?? decks.find(pareil)?.nom ?? "";        // le deck enregistré qu'on est en train de voir
  const depart = () => deck.unites.slice(0, 2).reduce((s, nom) => s + (nom ? PAGE.couts[nom] : 0), 0);
  const plein = () => !deck.unites.includes(null) && !deck.gears.includes(null), trop = () => depart() > PAGE.energie, pret = () => plein() && !trop();
  const etat = () => ({ carte, unites: [...deck.unites], gears: [...deck.gears], pret: pret(), nom: actif, decks });
  let pretAvant = pret();

  // ---------------------------------------------------------------- Changer le deck
  const liste = (genre) => deck[genre];
  const nomDe = (genre, x) => (genre === "unites" ? x : PAGE.gears[x].nom), dessinDe = (genre, x) => (genre === "unites" ? PAGE.images[x] : PAGE.gears[x].image);
  function mettre(genre, x, place) {                                       // place vide : la première libre
    const l = liste(genre), deja = l.indexOf(x), ou = place ?? l.indexOf(null);
    if (ou < 0 || ou === deja) return;
    if (deja >= 0) l[deja] = l[ou];                                          // déjà dans le deck : les deux échangent leur place
    l[ou] = x;
    apres();
  }
  function enlever(genre, place) { liste(genre)[place] = null; apres(); }
  function basculer(genre, x) { const i = liste(genre).indexOf(x); if (i >= 0) enlever(genre, i); else mettre(genre, x); }
  function apres() {
    efface = null;
    const complet = pret();
    if (complet && pretAvant && actif) {                                     // un deck enregistré qu'on réarrange : il se met à jour tout seul
      decks = decks.map((d) => (d.nom === actif ? { nom: actif, unites: [...deck.unites], gears: [...deck.gears] } : d));
      memoire.ecrire("mes-decks", decks);
    }
    const demande = complet && !pretAvant && !decks.some(pareil);
    if (complet && !demande) actif = decks.find(pareil)?.nom ?? actif;
    pretAvant = complet;
    dessiner();
    if (demande) nommer();
  }
  function ouvrir(d) { [deck.unites, deck.gears, actif, efface] = [[...d.unites], [...d.gears], d.nom, null]; pretAvant = pret(); dessiner(); }
  function nouveau() { [deck.unites, deck.gears, actif, efface, page] = [places([], 6), places([], 2), "", null, "unites"]; pretAvant = false; dessiner(); }
  function supprimer(d) {
    efface = [decks.indexOf(d), d]; decks = decks.filter((x) => x !== d); actif = "";
    memoire.ecrire("mes-decks", decks); dessiner();
  }

  // ---------------------------------------------------------------- La fenêtre pour nommer le deck
  const champ = creer("input", { type: "text", maxLength: 24, placeholder: "Deck name", autocomplete: "off" }), apercu = creer("div", { className: "apercu-deck" }), dejaPris = creer("p", { className: "aide" });
  champ.setAttribute("aria-label", "Deck name");
  const fenetre = creer("dialog", { className: "fenetre-deck" }, creer("form", { method: "dialog", onsubmit: (ev) => {
    ev.preventDefault();
    const nom = champ.value.trim() || champ.placeholder, neuf = { nom, unites: [...deck.unites], gears: [...deck.gears] }, i = decks.findIndex((d) => d.nom === nom);
    if (i >= 0) decks[i] = neuf; else decks.push(neuf);
    memoire.ecrire("mes-decks", decks);
    actif = nom;
    fenetre.close();
    dessiner();
    enregistre(neuf);
  } }, creer("h2", {}, "Your deck is ready!"), apercu, creer("label", {}, "Name it ", champ), dejaPris,
    creer("div", { className: "barre" }, creer("button", { type: "submit", className: "gros-bouton" }, "Save deck"), creer("button", { type: "button", className: "second-bouton", onclick: () => fenetre.close() }, "Not now"))));
  fenetre.addEventListener("click", (ev) => { if (ev.target === fenetre) fenetre.close(); });
  champ.oninput = () => { dejaPris.textContent = decks.some((d) => d.nom === champ.value.trim()) ? "This replaces your deck with the same name." : ""; };
  function nommer() {
    let n = 1; while (decks.some((d) => d.nom === `Deck ${n}`)) n++;
    champ.placeholder = `Deck ${n}`; champ.value = actif; champ.oninput();
    apercu.replaceChildren(...deck.unites.map((x) => image(PAGE.images[x], x)), ...deck.gears.map((g) => image(PAGE.gears[g].image, PAGE.gears[g].nom, "petit-gear")));
    fenetre.showModal();
    champ.select();
  }

  // ---------------------------------------------------------------- Glisser une image
  // La souris glisse tout de suite. Au doigt, il faut appuyer un court instant : sinon, on fait défiler la page.
  let prise = null, vientDeGlisser = false;
  function saisir(ev, genre, x, place) {
    if (ev.button || prise) return;
    const doigt = ev.pointerType !== "mouse";
    prise = { genre, x, place, source: ev.currentTarget, x0: ev.clientX, y0: ev.clientY, actif: false, id: ev.pointerId, minuteur: doigt ? setTimeout(() => prise && soulever(prise.x0, prise.y0), 220) : 0, doigt };
    vientDeGlisser = false;
  }
  function soulever(px, py) {
    prise.actif = true;
    prise.fantome = creer("div", { className: "fantome " + prise.genre }, image(dessinDe(prise.genre, prise.x), nomDe(prise.genre, prise.x)));
    document.body.append(prise.fantome);
    prise.source.classList.add("soulevee");
    boite.classList.add("glisse-" + prise.genre);
    if (prise.doigt) navigator.vibrate?.(12);
    suivre(px, py);
  }
  const sous = (px, py) => document.elementFromPoint(px, py)?.closest("[data-place]");
  function suivre(px, py) {
    prise.fantome.style.transform = `translate(${px}px, ${py}px) translate(-50%, -50%) rotate(-4deg)`;
    const cible = sous(px, py), bonne = cible?.dataset.genre === prise.genre ? cible : null;
    if (bonne !== prise.cible) { prise.cible?.classList.remove("visee"); bonne?.classList.add("visee"); prise.cible = bonne; }
  }
  function lacher(annule) {
    const p = prise;
    prise = null;
    clearTimeout(p.minuteur);
    if (!p.actif) return;
    vientDeGlisser = true; setTimeout(() => { vientDeGlisser = false; });        // le clic qui suit ne compte pas
    p.fantome.remove(); p.source.classList.remove("soulevee"); p.cible?.classList.remove("visee");
    boite.classList.remove("glisse-unites", "glisse-gears");
    if (annule) return;
    if (p.cible) mettre(p.genre, p.x, Number(p.cible.dataset.place)); else if (p.place !== undefined) enlever(p.genre, p.place);
  }
  window.addEventListener("pointermove", (ev) => {
    if (!prise || ev.pointerId !== prise.id) return;
    const loin = Math.hypot(ev.clientX - prise.x0, ev.clientY - prise.y0);
    if (!prise.actif) {
      if (prise.doigt) { if (loin > 10) { clearTimeout(prise.minuteur); prise = null; } return; }
      if (loin < 5) return;
      soulever(ev.clientX, ev.clientY);
    }
    suivre(ev.clientX, ev.clientY);
  });
  window.addEventListener("pointerup", (ev) => { if (prise && ev.pointerId === prise.id) lacher(false); });
  window.addEventListener("pointercancel", (ev) => { if (prise && ev.pointerId === prise.id) lacher(true); });
  window.addEventListener("touchmove", (ev) => { if (prise?.actif) ev.preventDefault(); }, { passive: false });
  window.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && prise?.actif) lacher(true); });

  // ---------------------------------------------------------------- La carte : une liste de noms, et l'image de celui qu'on survole
  const bouton = (contenu, options) => creer("button", { type: "button", ...options }, ...contenu);
  const svg = (nom) => { const s = creer("span", { className: "ico" }); s.innerHTML = `<svg aria-hidden="true"><use href="#b-${nom}"/></svg>`; return s; };
  function plan(nom) {
    if (!nom) return creer("div", { className: "plan-hasard" }, svg("des"), "A random map each match");
    const t = creer("table", { className: "grille" }, ...PAGE.cartes[nom].map((ligne) => creer("tr", {}, ...[...ligne].map((c) => { const td = creer("td"); if (c !== ".") td.innerHTML = `<svg class="terrain" aria-hidden="true"><use href="#t-${c}"/></svg>`; return td; }))));
    t.setAttribute("aria-hidden", "true");
    return t;
  }
  const boutonCarte = bouton([], { className: "bouton-carte", onclick: () => derouler(menuCarte.hidden) }), vueCarte = creer("div", { className: "vue-carte" }), nomsCartes = creer("div", { className: "noms-cartes" }), menuCarte = creer("div", { className: "menu-carte", hidden: true }, nomsCartes, vueCarte);
  boutonCarte.setAttribute("aria-haspopup", "listbox"); nomsCartes.setAttribute("role", "listbox"); nomsCartes.setAttribute("aria-label", "Map");
  const choixCartes = ["", ...Object.keys(PAGE.cartes)].map((nom) => {
    const voir = () => vueCarte.replaceChildren(plan(nom)), b = bouton([nom || "Random"], { onpointerenter: voir, onfocus: voir, onclick: () => { carte = nom; derouler(false); boutonCarte.focus(); dessiner(); } });
    b.setAttribute("role", "option");
    return [nom, b];
  });
  nomsCartes.append(...choixCartes.map(([, b]) => b));
  const boiteCarte = creer("div", { className: "choix-carte" }, creer("span", {}, "Map"), boutonCarte, menuCarte);
  function derouler(oui) {
    menuCarte.hidden = !oui;
    boutonCarte.setAttribute("aria-expanded", String(oui));
    if (oui) choixCartes.find(([nom]) => nom === carte)[1].focus();
  }
  boiteCarte.addEventListener("keydown", (ev) => {
    if (menuCarte.hidden) return;
    const l = choixCartes.map(([, b]) => b), i = l.indexOf(document.activeElement);
    if (ev.key === "Escape") { derouler(false); boutonCarte.focus(); }
    if (ev.key === "ArrowDown" || ev.key === "ArrowUp") { ev.preventDefault(); l[(i + (ev.key === "ArrowDown" ? 1 : l.length - 1)) % l.length].focus(); }
  });
  document.addEventListener("pointerdown", (ev) => { if (!menuCarte.hidden && !boiteCarte.contains(ev.target)) derouler(false); });

  // ---------------------------------------------------------------- Affichage
  const mesDecks = creer("div", { className: "liste-decks" }), emplacements = creer("div", { className: "emplacements" }), emplacementsGears = creer("div", { className: "emplacements gears" }), dit = creer("p", { className: "dit-deck" });
  const bascule = creer("div", { className: "bascule-deck" }), reserve = creer("div", { className: "reserve-deck" }), outils = creer("div", { className: "barre outils-deck" });
  bascule.setAttribute("role", "tablist"); dit.setAttribute("role", "status");
  const boite = creer("div", { className: "createur" }, creer("div", { className: "haut-createur" }, mesDecks, boiteCarte),
    creer("div", { className: "table-createur" }, creer("div", { className: "deck-pose" }, creer("div", { className: "deux-rangs" }, emplacements, emplacementsGears), dit, outils), creer("div", { className: "reserve-boite" }, bascule, reserve)), fenetre);

  function carteDe(genre, x, options, place) {
    const b = bouton([image(dessinDe(genre, x), nomDe(genre, x)), creer("small", {}, nomDe(genre, x)), ...(genre === "unites" ? [creer("span", { className: "cout" }, String(PAGE.couts[x]))] : [])],
      { className: "carte-deck " + genre, title: nomDe(genre, x) + (genre === "gears" ? `: ${PAGE.effets_gears[x]}` : ""), ...options });
    b.querySelector("img")?.setAttribute("draggable", "false");
    b.onpointerdown = (ev) => saisir(ev, genre, x, place);
    b.oncontextmenu = (ev) => { if (prise) ev.preventDefault(); };
    return b;
  }
  const clic = (f) => () => { if (!vientDeGlisser) f(); };
  function rangee(genre) {
    return liste(genre).map((x, i) => {
      const e = creer("div", { className: "emplacement" + (genre === "unites" && i < 2 ? " depart" : "") }, x ? carteDe(genre, x, { onclick: clic(() => enlever(genre, i)) }, i) : creer("span", { className: "vide" }, genre === "unites" ? String(i + 1) : "Gear"),
        ...(genre === "unites" && i < 2 ? [creer("em", { title: "Your first two units start on the board" }, "Starter")] : []));
      if (x) e.firstChild.setAttribute("aria-label", `Remove ${nomDe(genre, x)}`);
      e.dataset.genre = genre; e.dataset.place = i;
      return e;
    });
  }
  function dessiner() {
    memoire.ecrire("avant-match", { ...memoire.lire("avant-match", {}), carte, deck: actif, ...deck });
    mesDecks.replaceChildren(...decks.map((d) => {
      const ici = d.nom === actif, b = bouton([d.nom], { className: "un-deck", onclick: () => ouvrir(d) });
      b.setAttribute("aria-pressed", String(ici));
      return creer("span", { className: ici ? "ici" : "" }, b, ...(ici ? [bouton(["×"], { className: "jeter-deck", title: `Delete “${d.nom}”`, onclick: () => supprimer(d) })] : []));
    }), bouton(["+ New deck"], { className: "nouveau-deck", onclick: nouveau }),
      ...(efface ? [creer("span", { className: "annonce" }, `“${efface[1].nom}” deleted. `, bouton(["Undo"], { onclick: () => { decks.splice(efface[0], 0, efface[1]); memoire.ecrire("mes-decks", decks); ouvrir(efface[1]); } }))] : []));
    boutonCarte.replaceChildren(creer("b", {}, carte || "Random"), svg("bas"));
    for (const [nom, b] of choixCartes) b.setAttribute("aria-selected", String(nom === carte));
    emplacements.replaceChildren(...rangee("unites")); emplacementsGears.replaceChildren(...rangee("gears"));
    const u = deck.unites.filter(Boolean).length, g = deck.gears.filter(Boolean).length;
    dit.classList.toggle("erreur", trop());
    dit.textContent = trop() ? `Your two starters cost ${depart()} energy, and you only have ${PAGE.energie}. Swap one of them with another unit.`
      : u + g === 0 ? "Drag units and Gears into your deck, or just click them." : u < 6 ? `${6 - u} more unit${u === 5 ? "" : "s"}${g < 2 ? ` and ${2 - g} Gear${g === 1 ? "" : "s"}` : ""} to go.`
      : g < 2 ? `Now press Gears and pick ${2 - g}${g ? " more" : ""}.` : `Deck complete. After your starters, you keep ${PAGE.energie - depart()} energy for round 1.`;
    outils.replaceChildren(bouton([svg("des"), "Random deck"], { onclick: () => { const melange = (l, n) => [...l].map((x) => [Math.random(), x]).sort((a, b) => a[0] - b[0]).slice(0, n).map((x) => x[1]);
      actif = ""; pretAvant = false; do deck.unites = melange(NOMS, 6); while (trop()); deck.gears = melange(GEARS, 2); apres(); } }),
      ...(pret() && !decks.some(pareil) ? [bouton(["Save deck"], { onclick: nommer })] : []), ...(u + g && !actif ? [bouton(["Clear"], { onclick: nouveau })] : []));
    bascule.replaceChildren(...[["unites", "Units", u, 6], ["gears", "Gears", g, 2]].map(([genre, titre, n, sur]) => {
      const b = bouton([titre, creer("small", {}, `${n}/${sur}`)], { className: n === sur ? "plein" : genre === "gears" && u === 6 && page === "unites" ? "appelle" : "", onclick: () => { page = genre; dessiner(); } });
      b.setAttribute("role", "tab"); b.setAttribute("aria-selected", String(page === genre));
      return b;
    }));
    reserve.className = "reserve-deck " + page;
    reserve.replaceChildren(...(page === "unites" ? NOMS : GEARS).map((x) => {
      const pris = liste(page).includes(x), b = carteDe(page, x, { onclick: clic(() => basculer(page, x)) });
      b.setAttribute("aria-pressed", String(pris));
      return b;
    }));
    changer(etat());
  }
  dessiner();
  return { element: boite, etat, dessiner };
}
