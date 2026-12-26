// Tes matchs contre Kregg, manche par manche : le combat, ce qui l'aurait changé, et ce que Kregg aurait joué à ta place.
// Tout est calculé ici, dans ton navigateur.
(function () {
  const PAGE = JSON.parse(document.getElementById("donnees").textContent);
  const PUBLIQUE = PAGE.publique;            // la version des testeurs : revoir ses matchs, noter Kregg, envoyer. Sans les analyses.
  const el = (id) => document.getElementById(id);
  const creer = (balise, options = {}, ...contenu) => { const e = Object.assign(document.createElement(balise), options); e.append(...contenu); return e; };
  const initiales = (nom) => nom.split(" ").map((mot) => mot[0]).join("");
  const image = (adresse, titre, classe = "") => (adresse ? creer("img", { src: adresse, alt: titre, title: titre, className: classe }) : creer("span", { className: "initiales " + classe, title: titre }, initiales(titre)));
  const dessin = (nom) => { const s = creer("span", { className: "ico" }); s.innerHTML = `<svg aria-hidden="true"><use href="#b-${nom}"/></svg>`; return s; };
  const pourcent = (v) => Math.round(v * 100) + "%";
  const adresse = (a) => new URL(a, location.href).href;

  // ---------------------------------------------------------------- Moteurs (les mêmes que pour jouer)
  function ouvrir(fichier) {
    const ouvrier = new Worker(PAGE.static + fichier, { type: "module" }), attentes = {};
    let numero = 0;
    ouvrier.onmessage = ({ data }) => {
      const { ok, non } = attentes[data.numero];
      delete attentes[data.numero];
      data.erreur ? non(new Error(data.erreur)) : ok(data.resultat);
    };
    return (genre, contenu = {}) => new Promise((ok, non) => { attentes[++numero] = { ok, non }; ouvrier.postMessage({ genre, numero, ...contenu }); });
  }
  const demanderKregg = PUBLIQUE ? null : kreggs(ouvrir);
  const kreggPret = PUBLIQUE ? null : demanderKregg("charger", { cerveau: adresse(PAGE.cerveau), moteur: adresse(PAGE.moteur), regles: PAGE.regles });
  let demander = null, reglesPretes = null;            // les règles en Python : chargées seulement si tu demandes un conseil
  function chargerRegles() {
    if (!demander) {
      demander = ouvrir("moteur-match.js");
      reglesPretes = demander("charger", { python: Object.fromEntries(Object.entries(PAGE.python).map(([n, a]) => [n, adresse(a)])) });
    }
    return reglesPretes;
  }

  // ---------------------------------------------------------------- Les notes de Kregg sur tes manches
  const noter = jugement.preparer(PAGE);
  async function toutNoter(match) {
    if (PUBLIQUE) return;
    for (let n = 0; n < match.manches.length && match === choisi; n++) {
      const deja = match.manches[n].jugement;
      let j = null;
      try { j = await noter(match, n, (debut) => { if (match === choisi && n === numero) montrerNote(debut); }); } catch (erreur) { console.error(erreur); }
      if (j && j !== deja) mesMatchs.garder(match, mesMatchs.nouveaux().some((m) => m.date === match.date));      // ce calcul ne fait pas de ce match un « nouveau »
      if (match !== choisi) return;
      const rond = el("manches").children[n]?.querySelector("button");
      if (j && rond && !rond.querySelector(".pastille")) rond.append(jugement.rond(creer, j.note));
      if (n === numero) montrerNote(j);
    }
  }
  function montrerNote(j) {
    el("note-kregg").replaceChildren(j ? jugement.montrer(creer, j, (equipe) => creer("div", { className: "variantes" }, creer("button", { type: "button", title: "Watch this fight", onclick: () => {
      tour++;
      filmer([...equipe, ...choisi.manches[numero].equipes.filter((u) => u.camp === 1)], "Test: the suggested plan");
      el("film").scrollIntoView({ block: "nearest" });
    } }, dessin("lire"), creer("span", {}, "Watch this plan against Kregg's team")))) : creer("p", { className: "aide" }, "Kregg couldn't rate this round."));
  }

  // ---------------------------------------------------------------- Essayer des combats
  const FICHES = PAGE.regles.slice(0, 26 * 8);
  const nombres = (equipes) => equipes.flatMap((u) => [PAGE.noms.indexOf(u.nom), u.camp, u.x, u.y, u.tiers.reduce((s, t) => s + 2 ** t, 0), u.gear ? PAGE.cles_gears.indexOf(u.gear) + 1 : 0]);
  const essayer = (carte, combats) => demanderKregg("essayer", { carte: PAGE.cartes[carte].join(""), fiches: FICHES, combats: combats.map(({ equipes, premier }) => ({ unites: nombres(equipes), premier })) });

  // Tout ce que ce camp pouvait changer d'un seul geste dans cette manche, sans dépenser plus.
  function changements(match, numero, camp) {
    const equipes = match.manches[numero].equipes, avant = numero ? match.manches[numero - 1].equipes.filter((u) => u.camp === camp) : [];
    const siennes = equipes.filter((u) => u.camp === camp), ancienne = (u) => avant.find((a) => a.nom === u.nom);
    const l = [], prise = (x, y) => siennes.some((u) => u.x === x && u.y === y);
    const avec = (texte, ...neuves) => l.push({ texte, equipes: equipes.map((u) => neuves.find((n) => n.nom === u.nom && n.camp === u.camp) || u) });
    const neuves = siennes.filter((u) => !ancienne(u));
    neuves.forEach((u, i) => {
      for (let y = camp ? 0 : 4; y < (camp ? 4 : 8); y++) for (let x = 0; x < 5; x++) {
        if (".P".includes(PAGE.cartes[match.carte][y][x]) && !prise(x, y)) avec(`${u.nom} on ${nomCase(x, y)}`, { ...u, x, y });
      }
      neuves.slice(i + 1).forEach((v) => avec(`Swap ${u.nom} and ${v.nom}`, { ...u, x: v.x, y: v.y }, { ...v, x: u.x, y: u.y }));
    });
    for (const u of siennes) {
      const deja = ancienne(u)?.tiers || [];
      for (const t of u.tiers.filter((t) => !deja.includes(t))) for (const autre of tiers.debloques(match[camp ? "kregg" : "toi"], u.nom)) {
        if (!u.tiers.includes(autre)) avec(`${u.nom}: T${autre} instead of T${t}`, { ...u, tiers: [...u.tiers.filter((x) => x !== t), autre].sort() });
      }
    }
    const gearPose = (u) => u.gear && ancienne(u)?.gear !== u.gear, libre = (u) => !u.gear || gearPose(u);
    for (const u of siennes.filter(gearPose)) for (const v of siennes.filter((v) => v !== u && libre(v))) {
      if (v.gear && siennes.indexOf(v) < siennes.indexOf(u)) continue;         // un échange, déjà vu dans l'autre sens
      avec(v.gear ? `Swap the Gears of ${u.nom} and ${v.nom}` : `${PAGE.gears[u.gear].nom} on ${v.nom} instead of ${u.nom}`, { ...u, gear: v.gear }, { ...v, gear: u.gear });
    }
    // Un Gear resté dans sa main.
    const poses = siennes.map((u) => u.gear);
    for (const g of match[camp ? "kregg" : "toi"].gears.filter((g) => !poses.includes(g))) for (const u of siennes.filter((u) => !u.gear)) avec(`${PAGE.gears[g].nom} on ${u.nom}`, { ...u, gear: g });
    return l;
  }

  // ---------------------------------------------------------------- Affichage
  let matchs = [], choisi = null, numero = 0, tour = 0;
  const garder = () => mesMatchs.garder(choisi);
  const filmPret = new Promise((ok) => window.addEventListener("message", (ev) => {
    if (ev.origin === location.origin && ev.source === el("film").contentWindow && ev.data === "pret") ok();
  }));
  el("film").src = PAGE.simulateur + "?match";
  // L'arène où l'on revoit ses coups, à la place du film. Fabriquée au premier coup montré.
  const cadre = el("arene-coups"), revenir = creer("button", { type: "button", className: "revenir-film", hidden: true, onclick: () => montrerFilm(true) }, dessin("lire"), " Watch the fight");
  let rejeu = null;
  cadre.after(revenir);
  import(PAGE.arene).then((m) => el("scene").append(m.boutonsVue())).catch((erreur) => console.error(erreur));
  function montrerFilm(oui) { rejeu?.then((r) => r.arreter()); el("film").hidden = !oui; cadre.hidden = revenir.hidden = oui; }
  async function voirCoup(match, n, i) {
    const film = el("film").contentDocument?.getElementById("lancer");
    if (film?.title === "Pause") film.click();
    montrerFilm(false);
    rejeu ??= Promise.all([import(PAGE.arene), import(PAGE.rejeu)]).then(([m, r]) => r.creerRejeu(m.creerScene(cadre, cadre.querySelector("table"), { gear: (cle) => PAGE.gears[cle].image, symbole: (nom, t) => PAGE.tiers[nom][t - 1], visage: (nom) => PAGE.images[nom] }), cadre, PAGE));
    (await rejeu).jouer(PAGE.cartes[match.carte], coups.etapes(PAGE, match, n), i);
  }
  async function filmer(equipes, texte) {
    const moi = tour;
    montrerFilm(true);
    await filmPret;
    if (moi !== tour) return;
    el("film").contentWindow.postMessage({ carte: choisi.carte, equipes, premier: choisi.manches[numero].premier }, location.origin);
    el("variante").textContent = texte;
  }
  const cartes = (d) => [...d.unites.map((nom) => image(PAGE.images[nom], nom)), ...d.gears.map((g) => image(PAGE.gears[g].image, PAGE.gears[g].nom))];
  const issue = (m) => (m.en_cours ? "Not finished" : m.gagnant === 0 ? "Won" : m.gagnant === 1 ? "Lost" : "Draw");

  function liste() {
    const heure = (d) => new Date(d).toLocaleTimeString("en", { hour: "2-digit", minute: "2-digit" }), neufs = mesMatchs.nouveaux().map((m) => m.date);
    boutonNeufs.disabled = !neufs.length;
    boutonNeufs.textContent = PUBLIQUE ? (neufs.length ? `Download my ratings (${neufs.length} match${neufs.length > 1 ? "es" : ""})` : "Ratings already downloaded")
      : neufs.length ? `Download the new ones (${neufs.length})` : "Everything is downloaded";
    const sessions = mesMatchs.sessions(matchs).reverse();
    el("liste-matchs").replaceChildren(...sessions.flatMap((session, i) => {
      const dernier = session[session.length - 1], d = creer("button", { type: "button", title: "Download this session", onclick: () => telecharger(session) }, dessin("garder"));
      d.setAttribute("aria-label", d.title);
      const coupsNotes = (m) => m.manches.reduce((s, x) => s + (x.remarques || []).filter((r) => r.note).length, 0);
      return [creer("li", { className: "session" }, creer("span", {}, creer("b", {}, new Date(dernier.date).toLocaleDateString("en", { weekday: "short", day: "numeric", month: "short" }) + ", " + heure(session[0].date)),
        ...(PUBLIQUE ? [] : [creer("small", {}, `Kregg ${session[0].version}, engine ${session[0].moteur || "older"}`)])), ...(PUBLIQUE ? [] : [d])), ...[...session].reverse().map((m) => {
      const points = (g) => m.manches.filter((x) => x.gagnant === g).length, notes = m.manches.reduce((s, x) => s + (x.remarques || []).length, 0);
      const b = creer("button", { type: "button", className: m.gagnant === 0 ? "gagne" : "", onclick: () => { choisi = m; numero = 0; liste(); montrer(); toutNoter(m); } }, creer("b", {}, `${points(0)} - ${points(1)}`),
        creer("span", {}, m.carte, creer("small", {}, `${issue(m)}, ${new Date(m.date).toLocaleTimeString("en", { hour: "2-digit", minute: "2-digit" })}${m.joueur ? `, ${m.joueur}` : ""}${PUBLIQUE ? "" : neufs.includes(m.date) ? ", new" : ""}`),
          ...(PUBLIQUE ? [creer("small", {}, coupsNotes(m) ? `${coupsNotes(m)} move${coupsNotes(m) > 1 ? "s" : ""} rated` : "not rated yet")] : [])), ...(notes ? [creer("span", { className: "drapeau pose", title: `${notes} note${notes > 1 ? "s" : ""}` }, dessin("drapeau"))] : []));
      b.setAttribute("aria-pressed", String(m === choisi));
      return creer("li", {}, b);
    })]; }));
  }

  // Une liste de changements qui auraient fait gagner ce camp. Un clic montre le combat.
  function gagnants(titre, l) {
    return [creer("h2", {}, titre), l.length ? creer("div", { className: "variantes" }, ...l.slice(0, 5).map((v) =>
      creer("button", { type: "button", title: "Watch this fight", onclick: () => { tour++; filmer(v.equipes, `Test: ${v.texte}`); el("film").scrollIntoView({ block: "nearest" }); } }, dessin("lire"), creer("span", {}, v.texte), creer("small", {}, `${pourcent(v.reste)} of HP`))))
      : creer("p", { className: "aide" }, "No single change (tile, upgrade or Gear) was enough.")];
  }

  async function montrer() {
    const moi = ++tour, match = choisi, n = numero, manche = match.manches[n], revue = el("revue");
    el("deck-toi").replaceChildren(...cartes(match.toi));
    el("deck-kregg").replaceChildren(...cartes(match.kregg));
    el("manches").replaceChildren(...match.manches.map((m, i) => creer("li", { className: m.gagnant === 0 ? "gagne" : "perdu" },
      Object.assign(creer("button", { type: "button", onclick: () => { numero = i; montrer(); } }, `Round ${i + 1}`, ...(m.jugement && !PUBLIQUE ? [jugement.rond(creer, m.jugement.note)] : [])), { ariaPressed: String(i === numero) }))));
    filmer(manche.equipes, "");
    const issueManche = manche.gagnant === 0 ? "You win this round." : manche.gagnant === 1 ? "Kregg wins this round." : "Draw.";
    const analyse = creer("div"), conseil = creer("div"), moments = creer("div", { id: "moments" });
    const resultat = creer("p", { className: "issue-manche" }, creer("b", { className: manche.gagnant === 0 ? "bonus" : "adverse" }, issueManche), ` Before the fight, Kregg gave himself a ${pourcent(manche.chances_kregg)} chance to win the match.`);
    const boutonMoment = creer("button", { type: "button", onclick: () => remarques.noterMoment(creer, moments, el("film"), manche, () => { garder(); liste(); }) }, dessin("drapeau"), " Comment on this moment");
    const coups = manche.coups_kregg ? [creer("h2", {}, "Rate Kregg's moves"),
      remarques.liste({ creer, dessin, PAGE, image, match, numero, garder: () => { garder(); liste(); }, scene: el("scene"), voir: (i) => voirCoup(match, n, i) }), remarques.legende(creer)] : [];
    if (PUBLIQUE) {
      revue.replaceChildren(resultat, ...coups, boutonMoment, moments);
      remarques.montrerMoments(creer, moments, manche);
      return;
    }
    revue.replaceChildren(resultat,
      creer("div", { id: "note-kregg" }, creer("p", { className: "aide" }, "Kregg is rating your round...")),
      boutonMoment, moments, analyse, conseil, ...coups);
    remarques.montrerMoments(creer, moments, manche);
    if (manche.jugement) montrerNote(manche.jugement);
    montrerConseil(conseil, match, numero);

    try {
      await kreggPret;
      const camps = [0, 1].map((camp) => changements(match, numero, camp));
      const combats = [{ equipes: manche.equipes }, ...camps.flat()].flatMap((v) => [manche.premier, 1 - manche.premier].map((premier) => ({ equipes: v.equipes, premier })));
      const r = await essayer(match.carte, combats);
      if (moi !== tour && match !== choisi || manche !== choisi.manches[numero]) return;
      const vrai = r[0][0] < 0 ? null : r[0][0];
      let i = 1;
      const bons = camps.map((l, camp) => l.map((v) => { const [a, b] = [r[2 * i], r[2 * i + 1]]; i++; return { ...v, gagne: a[0] === camp, sur: b[0] === camp, reste: a[1] }; })
        .filter((v) => v.gagne).sort((a, b) => b.sur - a.sur || b.reste - a.reste));
      const blocs = [];
      if (vrai !== manche.gagnant) blocs.push(creer("p", { className: "ma-remarque" }, "The simulator has been fixed since this match: this fight now ends differently."));
      if (vrai !== 0) blocs.push(...gagnants("You would have won with", bons[0]));
      if (vrai !== 1) blocs.push(...gagnants("Kregg would have won with", bons[1]));
      blocs.push(creer("p", { className: "aide" }, `One change at a time, against the team really played on the other side. ${combats.length} fights tried.`));
      analyse.replaceChildren(...blocs);
    } catch (erreur) { analyse.replaceChildren(creer("p", { className: "aide erreur" }, "The analysis couldn't load. Check your connection, then reload the page.")); console.error(erreur); }
  }

  // Kregg joue ta manche, avec les cartes que tu avais au début et sans savoir ce qui va être posé en face.
  function montrerConseil(boite, match, n) {
    const manche = match.manches[n], main = manche.main || (manche.gestes[0] && manche.gestes[0][0]);
    if (!main) return;
    const b = creer("button", { type: "button", onclick: async () => {
      b.disabled = true;
      b.textContent = "Kregg is thinking...";
      try {
        const lettres = PAGE.cartes[match.carte], numeros = (d) => [...d.unites.map((x) => PAGE.noms.indexOf(x)), ...d.gears.map((g) => PAGE.cles_gears.indexOf(g) + 1)];
        await Promise.all([kreggPret, chargerRegles()]);
        const situation = await demander("avant", { question: { match, numero: n, main, stats: PAGE.stats, couts: PAGE.couts, carte: lettres, noms_gears: Object.fromEntries(PAGE.cles_gears.map((g) => [g, PAGE.gears[g].nom])) } });
        await demanderKregg("prendre", { carte: lettres.join(""), toi: numeros(match.toi), kregg: numeros(match.kregg), bloques: tiers.bloques(match.toi) });
        const c = await demander("conseil", { reponse: (await demanderKregg("reflechir", { situation, reglages: PAGE.reflexion.vite })).reponse });
        const equipes = [...c.equipe, ...manche.equipes.filter((u) => u.camp === 1)], [[g, reste]] = await essayer(match.carte, [{ equipes, premier: manche.premier }]);
        boite.replaceChildren(creer("h2", {}, "In your place, Kregg would have played"), creer("ol", {}, ...c.phrases.map((t) => creer("li", {}, coups.dire(t)))),
          creer("div", { className: "variantes" }, creer("button", { type: "button", title: "Watch this fight", onclick: () => { tour++; filmer(equipes, "Test: Kregg's team in your place"); } }, dessin("lire"),
            creer("span", {}, g === 0 ? "This team wins the round" : g === 1 ? "This team loses the round" : "Draw"), creer("small", {}, g < 0 ? "" : `${pourcent(reste)} of HP`))),
          creer("p", { className: "aide" }, "He had your cards from the start of the round. If he rerolls, the next ones are random."));
      } catch (erreur) { b.disabled = false; b.textContent = "Kregg couldn't answer. Try again"; console.error(erreur); }
    } }, dessin("lire"), " What would Kregg do in your place?");
    boite.append(b);
  }

  // ---------------------------------------------------------------- Les fichiers
  // La page garde les mêmes matchs que le navigateur : tes remarques en cours ne se perdent pas.
  function telecharger(l) { mesMatchs.telecharger(creer, l); liste(); }
  const boutonNeufs = creer("button", { type: "button", onclick: () => { const dates = mesMatchs.nouveaux().map((m) => m.date); telecharger(matchs.filter((m) => dates.includes(m.date)));
    if (PUBLIQUE) el("message").textContent = "File downloaded. Now just send it to the person who gave you this link."; } });
  const correct = (m) => mesMatchs.correct(PAGE, m);
  function charger(texte) {
    matchs = mesMatchs.lire().filter(correct).sort((a, b) => a.date.localeCompare(b.date));
    choisi = matchs.find((m) => choisi && m.date === choisi.date) || matchs[matchs.length - 1] || null;
    el("revoir").hidden = !choisi;
    el("message").textContent = texte || (choisi ? "" : PUBLIQUE ? "No match yet. Play against Kregg, then come back here to rate his moves." : "No match yet. Play against Kregg, or open a downloaded file.");
    if (choisi) { numero = Math.min(numero, choisi.manches.length - 1); liste(); montrer(); toutNoter(choisi); }
  }
  const champ = creer("input", { type: "file", multiple: true, accept: ".json,application/json", hidden: true, onchange: async () => {
    let n = 0;
    try { for (const f of champ.files) for (const m of JSON.parse(await f.text())) if (correct(m)) { mesMatchs.garder(m, false); n++; } } catch (erreur) { console.error(erreur); }
    champ.value = "";
    charger(n ? `${n} match${n > 1 ? "es" : ""} added.` : "This file has no match in it.");
  } });
  const pseudo = creer("input", { type: "text", maxLength: 24, value: mesMatchs.pseudo(), placeholder: "Your nickname", title: "Written in the file, to know who the ratings come from", oninput: () => mesMatchs.changerPseudo(pseudo.value) });
  pseudo.setAttribute("aria-label", "Your nickname, written in the file");
  if (PUBLIQUE) boutonNeufs.className = "gros-bouton";
  el("fichiers").append(...(PUBLIQUE ? [pseudo] : [creer("button", { type: "button", onclick: () => champ.click() }, "Open a file")]), boutonNeufs, creer("button", { type: "button", onclick: () => telecharger(matchs) }, "Download everything"), champ);
  charger();
})();
