// L'exercice « Tes manches perdues » : tu rejoues une manche que Kregg a gagnée, avec les cartes que tu avais ce jour-là.
// Le plateau et les achats sont ceux de jouer.js (« jeu »). Tes matchs viennent de ce navigateur, rien n'est envoyé.
function manchesPerdues(jeu) {
  const { PAGE, creer, image, dessin } = jeu, el = (id) => document.getElementById(id), CLE = "exercice-manches", JUGES = 300;
  const REPONSES = 20, REGLAGES = [10, 80, 3, 4, 3, 1, 1, 0, 1];       // combien de vraies réponses de Kregg, et comment il y réfléchit
  const pourcent = (v) => Math.round(v * 100) + " %", cle = (q) => `${q.match.date}#${q.n}`;
  let faites = {};                         // { "date#manche": { avant, apres, net } } : la part de manches gagnées, ce jour-là et maintenant
  try { faites = JSON.parse(localStorage.getItem(CLE)) || {}; } catch { /* rien d'enregistré */ }
  let toutes = [], ici = null, debut = true, essai = 0;      // debut : seulement les manches 1 et 2. essai : pour ignorer les calculs d'avant

  // ---------------------------------------------------------------- La liste
  function lire() {
    const perte = (q) => q.match.manches[q.n].jugement?.perte ?? 0;
    toutes = mesMatchs.lire().filter((m) => mesMatchs.correct(PAGE, m) && mesMatchs.aMoi(m)).flatMap((match) => match.manches.map((m, n) => ({ match, n, perdue: m.gagnant === 1 && (m.main || m.gestes.length || m.fin) }))).filter((q) => q.perdue)
      .sort((a, b) => perte(b) - perte(a) || b.match.date.localeCompare(a.match.date));       // d'abord celles où tu laissais passer le plus
  }
  const visibles = () => toutes.filter((q) => !debut || q.n < 2);
  function liste() {
    const l = visibles(), combien = l.filter((q) => faites[cle(q)]).length;
    el("filtre-manches").replaceChildren(...[[true, "Manches 1 et 2"], [false, "Toutes"]].map(([v, texte]) => {
      const b = creer("button", { type: "button", onclick: () => { debut = v; const n = visibles(); if (n.length && !n.includes(ici)) ouvrir(suivante()); else liste(); } }, texte);
      b.setAttribute("aria-pressed", String(debut === v));
      return b;
    }));
    el("avancee").textContent = l.length ? `${combien} refaite${combien > 1 ? "s" : ""} sur ${l.length}` : "";
    el("liste-perdues").replaceChildren(...l.map((q) => {
      const f = faites[cle(q)], jour = new Date(q.match.date).toLocaleDateString("fr", { day: "numeric", month: "short" });
      const b = creer("button", { type: "button", className: !f ? "" : f.net > 0 ? "mieux" : f.net < 0 ? "moins" : "pareil", title: `Manche ${q.n + 1}, ${q.match.carte}, ${jour}${f?.sur ? `\nManche gagnée : ${pourcent(f.avant)} ce jour-là, ${pourcent(f.apres)} en la refaisant` : ""}`, onclick: () => ouvrir(q) }, creer("b", {}, String(q.n + 1)), creer("small", {}, q.match.carte));
      b.setAttribute("aria-pressed", String(q === ici));
      return b;
    }));
  }
  function suivante() {
    const l = visibles(), apres = [...l.slice(l.indexOf(ici) + 1), ...l.slice(0, l.indexOf(ici) + 1)];
    return apres.find((q) => !faites[cle(q)]) || apres[0];
  }

  // ---------------------------------------------------------------- Refaire une manche
  const numeros = (d) => [...d.unites.map((x) => PAGE.noms.indexOf(x)), ...d.gears.map((g) => PAGE.cles_gears.indexOf(g) + 1)];
  const question = (q) => ({ match: q.match, numero: q.n, stats: PAGE.stats, couts: PAGE.couts, carte: PAGE.cartes[q.match.carte], noms_gears: Object.fromEntries(PAGE.cles_gears.map((g) => [g, PAGE.gears[g].nom])) });
  async function ouvrir(q) {
    const moi = ++essai;
    ici = q;
    liste();
    el("vide").hidden = true;
    el("partie").hidden = false;
    el("ta-note").hidden = el("apres").hidden = true;
    jeu.attendre("Chargement...");
    try {
      await jeu.pret;
      if (moi !== essai) return;
      const etat = await jeu.demander("reprendre", { question: question(q) });
      if (moi === essai) jeu.montrer(etat, { ...q.match, manches: q.match.manches.slice(0, q.n) });
    } catch (erreur) { if (moi === essai) jeu.message("Cette manche n'a pas pu être reprise. Choisis-en une autre.", true); console.error(erreur); }
  }

  const FICHES = PAGE.regles.slice(0, 26 * 8);
  const nombres = (equipes) => equipes.flatMap((u) => [PAGE.noms.indexOf(u.nom), u.camp, u.x, u.y, u.tiers.reduce((s, t) => s + 2 ** t, 0), u.gear ? PAGE.cles_gears.indexOf(u.gear) + 1 : 0]);

  // « Combat ! » : ton équipe contre celle que Kregg avait vraiment posée, puis la comparaison.
  async function corriger() {
    if (jeu.occupe()) return;
    const q = ici, moi = ++essai, vraie = q.match.manches[q.n], sienne = vraie.equipes.filter((u) => u.camp === 1), lettres = PAGE.cartes[q.match.carte].join("");
    const joue = jeu.manche();                             // tes cartes et tes gestes
    jeu.attendre("Regarde le combat. Kregg compare, quelques secondes...");
    const note = creer("div", {}, creer("p", { className: "aide" }, "Kregg note tes coups..."));
    el("ta-note").replaceChildren(note);
    el("ta-note").hidden = false;
    const barre = creer("div", { className: "barre" }, jeu.boutonIcone("suite", "Manche suivante", { id: "suite", onclick: () => ouvrir(suivante()) }), creer("button", { type: "button", onclick: () => ouvrir(q) }, dessin("relancer"), " Refaire"));
    el("apres").replaceChildren(barre);
    el("apres").hidden = false;
    try {
      const fini = await jeu.demander("plan_fini");
      const filmer = (equipe) => jeu.filmer(q.match.carte, [...equipe, ...sienne], vraie.premier);
      filmer(fini.equipe);
      // Ce que tu avais joué, puis Kregg à ta place : le même début de manche, les mêmes cartes.
      const ancien = await jeu.demander("plan_de_ce_jour", { question: question(q) });
      await jeu.demanderKregg("prendre", { carte: lettres, toi: numeros(q.match.toi), kregg: numeros(q.match.kregg), bloques: tiers.bloques(q.match.toi) });
      const situation = await jeu.demander("avant", { question: { ...question(q), main: joue.main } });
      const conseil = await jeu.demander("conseil", { reponse: (await jeu.demanderKregg("reflechir", { situation, reglages: PAGE.reflexion.vite })).reponse });
      const kregg = await jeu.demander("plan_fini"), plans = [ancien, fini, kregg];
      const notes = await jeu.demanderKregg("comparer", { situation: ancien.situation, joueurs: plans.map((p) => p.nombres), juges: JUGES });
      const combats = await jeu.demanderKregg("essayer", { carte: lettres, fiches: FICHES, combats: plans.map((p) => ({ unites: nombres([...p.equipe, ...sienne]), premier: vraie.premier })) });
      if (moi !== essai) return;
      const manche = { ...joue, equipes: [...fini.equipe, ...sienne], premier: vraie.premier, gagnant: combats[1][0] < 0 ? null : combats[1][0] };
      const issue = ([g, reste]) => (g === 0 ? `Gagné, ${pourcent(reste)} des PV` : g === 1 ? "Perdu" : "Égalité"), parts = plans.map(() => creer("td", {}, "..."));
      const ligne = (nom, i) => creer("tr", { className: i === 1 ? "choisi" : "" }, creer("th", { scope: "row" }, nom), creer("td", { className: combats[i][0] === 0 ? "bonus" : "adverse" }, issue(combats[i])), parts[i], creer("td", {}, pourcent(notes[i][0])),
        creer("td", {}, jeu.boutonIcone("lire", `Voir ce combat : ${nom}`, { onclick: () => { filmer(plans[i].equipe); el("film").scrollIntoView({ block: "nearest" }); } })));
      jeu.message("");
      const verdict = creer("p", { className: "issue" }, "Kregg joue contre toi..."), titre = (texte) => creer("th", { scope: "col" }, texte);
      el("apres").replaceChildren(verdict,
        creer("div", { className: "defile" }, creer("table", { className: "liste comparaison" }, creer("thead", {}, creer("tr", {}, creer("td"), titre("Ce combat"), titre("Gagner la manche"), titre("Gagner le match"), creer("td"))),
          creer("tbody", {}, ligne("Toi, maintenant", 1), ligne("Toi, ce jour-là", 0), ligne("Kregg à ta place", 2)))),
        creer("p", { className: "aide" }, `La manche : contre ${REPONSES} équipes que Kregg pose vraiment dans cette situation, avec d'autres cartes. Le match : son avis sur la suite. Il se trompe parfois de beaucoup.`), barre,
        creer("h2", {}, "À ta place, Kregg aurait joué"), creer("ol", {}, ...conseil.phrases.map((t) => creer("li", {}, t))), creer("p", { className: "aide" }, "Il avait tes cartes du début. S'il relance, les suivantes sont tirées au hasard."));

      // Kregg reprend sa place et rejoue cette manche, avec d'autres cartes à chaque fois.
      const gagnees = [0, 0, 0];
      for (let n = 1; n <= REPONSES; n++) {
        const sait = await jeu.demander("en_face", { question: question(q) });
        await jeu.demanderKregg("prendre", { carte: lettres, toi: numeros(q.match.toi), kregg: numeros(q.match.kregg), bloques: tiers.bloques(q.match.kregg), camp: 1 });
        const posee = await jeu.demander("reponse_en_face", { reponse: (await jeu.demanderKregg("reflechir", { situation: sait, reglages: REGLAGES })).reponse });
        const l = await jeu.demanderKregg("essayer", { carte: lettres, fiches: FICHES, combats: plans.flatMap((p) => [0, 1].map((premier) => ({ unites: nombres([...p.equipe, ...posee]), premier }))) });
        if (moi !== essai) return;
        l.forEach(([g], i) => { gagnees[i >> 1] += g === 0 ? 0.5 : 0; });
        parts.forEach((c, i) => { c.textContent = pourcent(gagnees[i] / n); });
      }
      // D'abord la manche. Si elles se valent (moins de 15 points), le match : un petit écart, ou plus petit que l'incertitude, ne compte pas.
      const [, ecart, hasard] = notes[1], manches = (gagnees[1] - gagnees[0]) / REPONSES;
      const net = Math.abs(manches) >= 0.15 ? Math.sign(manches) : Math.abs(ecart) > Math.max(0.03, 2 * hasard) ? Math.sign(ecart) : 0;
      verdict.textContent = net > 0 ? "Mieux que ce jour-là !" : net < 0 ? "Moins bien que ce jour-là." : "Ça se vaut.";
      verdict.className = "issue " + (net > 0 ? "bonus" : net < 0 ? "adverse" : "");
      faites[cle(q)] = { avant: gagnees[0] / REPONSES, apres: gagnees[1] / REPONSES, net, sur: REPONSES };
      try { localStorage.setItem(CLE, JSON.stringify(faites)); } catch { /* navigation privée */ }
      liste();
      const refait = { ...q.match, manches: [...q.match.manches.slice(0, q.n), manche] }, voir = (j) => { if (moi === essai) note.replaceChildren(creer("h3", {}, "Tes coups, notés par Kregg"), jugement.montrer(creer, j)); };
      await jeu.noter(refait, q.n, voir).then(voir);
    } catch (erreur) {
      console.error(erreur);
      if (moi === essai) { jeu.message("La correction n'a pas pu se faire. Clique sur Refaire.", true); note.replaceChildren(); }
    }
  }

  // ---------------------------------------------------------------- Au départ
  const champ = creer("input", { type: "file", accept: ".json,application/json", multiple: true, hidden: true, onchange: async () => {
    let n = 0;
    try { for (const f of champ.files) for (const m of JSON.parse(await f.text())) if (mesMatchs.correct(PAGE, m) && !mesMatchs.lire().some((v) => v.date === m.date)) { mesMatchs.garder(m, false); n++; } } catch (erreur) { console.error(erreur); }
    champ.value = "";
    lancer();
    el("avancee").textContent += n ? `, ${n} match${n > 1 ? "s" : ""} ajouté${n > 1 ? "s" : ""}` : ", aucun nouveau match dans ce fichier";
  } });
  el("fichiers").append(creer("button", { type: "button", onclick: () => champ.click() }, "Ouvrir un fichier"), champ);
  function lancer() {
    lire();
    if (!visibles().length) debut = false;
    liste();
    el("vide").hidden = toutes.length > 0;
    if (toutes.length && !toutes.includes(ici)) ouvrir(suivante());
  }
  el("pret").onclick = corriger;
  lancer();
}
