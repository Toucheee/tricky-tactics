// Exercice : apprendre le nom des cases (voir cases.js).
//   « Trouve la case » : un nom s'affiche, il faut cliquer sur la bonne case.
//   « Nomme la case »  : une case s'allume, il faut écrire son nom, dans le bon ordre (a1 et 1a sont deux cases différentes).
(function () {
  const el = (id) => document.getElementById(id);
  const damier = el("damier"), question = el("question");

  // Ce qu'on garde d'une visite à l'autre : les records, et les cases ratées (elles reviennent plus souvent).
  const CLE = "exercice-cases";
  let garde = { records: {}, ratees: {} };
  try { garde = { ...garde, ...JSON.parse(localStorage.getItem(CLE)) }; } catch { /* rien d'enregistré */ }
  const enregistrer = () => { try { localStorage.setItem(CLE, JSON.stringify(garde)); } catch { /* navigation privée */ } };

  let mode = "trouver", duree = 30;
  let enCours = false, attente = false;      // attente : la correction est affichée
  let cible = null, saisie = "";
  let justes = 0, ratees = 0, fin = 0, horloge = 0, minuteur = 0;
  let manquees = [];                         // les cases ratées de cette partie

  // ---------------------------------------------------------------- Le plateau
  const cases = [];
  for (let y = 0; y < 8; y++) for (let x = 0; x < 5; x++) {
    const bouton = document.createElement("button"), nom = nomCase(x, y);
    bouton.type = "button";
    bouton.className = ((x + y) % 2 ? "foncee" : "") + (y === 3 ? " milieu" : "");
    bouton.setAttribute("aria-label", `Colonne ${x + 1}, ligne ${y + 1} en partant du haut`);
    bouton.append(Object.assign(document.createElement("span"), { textContent: nom }));
    bouton.addEventListener("click", () => { if (mode === "trouver") repondre(nom); });
    damier.append(bouton);
    cases.push({ nom, bouton });
  }
  const trouver = (nom) => cases.find((c) => c.nom === nom);
  const nettoyer = () => cases.forEach((c) => c.bouton.classList.remove("cible", "juste", "fausse", "montree"));

  // ---------------------------------------------------------------- Les touches, pour écrire un nom
  for (const ligne of ["abcde", "1234"]) {
    const boite = document.createElement("div");
    for (const signe of ligne) {
      const touche = Object.assign(document.createElement("button"), { type: "button", textContent: signe });
      touche.addEventListener("click", () => ecrire(signe));
      boite.append(touche);
    }
    el("touches").append(boite);
  }
  function ecrire(signe) {
    if (!enCours || attente || mode !== "nommer") return;
    const lettre = (s) => "abcde".includes(s);
    // Une lettre et un chiffre : si on retape le même genre, il remplace le premier.
    saisie = saisie && lettre(saisie) !== lettre(signe) ? saisie + signe : signe;
    dire(saisie.padEnd(2, "_"), "grand");
    if (saisie.length === 2) repondre(saisie);
  }
  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    if (e.key === "Backspace" && enCours && !attente && mode === "nommer") { saisie = ""; dire("?", "grand"); }
    else if (/^[a-e1-4]$/i.test(e.key)) ecrire(e.key.toLowerCase());
  });

  // ---------------------------------------------------------------- Le jeu
  function dire(texte, classe = "") { question.textContent = texte; question.className = classe; }

  function suivante() {
    attente = false;
    saisie = "";
    nettoyer();
    // Jamais deux fois la même de suite. Une case ratée a plus de chances de sortir.
    const choix = cases.filter((c) => c !== cible), poids = choix.map((c) => 1 + 2 * (garde.ratees[c.nom] || 0));
    let reste = Math.random() * poids.reduce((a, b) => a + b, 0);
    cible = choix.find((c, i) => (reste -= poids[i]) < 0) || choix[0];
    if (mode === "nommer") { cible.bouton.classList.add("cible"); dire("?", "grand"); }
    else dire(cible.nom, "grand");
  }

  function repondre(nom) {
    if (!enCours || attente) return;
    attente = true;
    const juste = nom === cible.nom, combien = garde.ratees[cible.nom] || 0;
    cible.bouton.classList.remove("cible");
    cible.bouton.classList.add("juste", "montree");
    if (juste) {
      justes++;
      garde.ratees[cible.nom] = Math.max(0, combien - 1);
      dire(cible.nom, "grand bon");
    } else {
      ratees++;
      garde.ratees[cible.nom] = Math.min(4, combien + 2);
      if (!manquees.includes(cible.nom)) manquees.push(cible.nom);
      trouver(nom).bouton.classList.add("fausse", "montree");
      dire(mode === "nommer" ? `${nom} est la case rouge. Celle-ci : ${cible.nom}` : `Tu as cliqué sur ${nom}. ${cible.nom} est la case verte.`, "mauvais");
    }
    enregistrer();
    afficher();
    minuteur = setTimeout(suivante, juste ? 250 : 1600);
  }

  function commencer() {
    justes = ratees = 0;
    manquees = [];
    cible = null;
    enCours = true;
    montrerNoms(false);
    fin = Date.now() + duree * 1000;
    if (duree) horloge = setInterval(() => { afficher(); if (Date.now() >= fin) finir(); }, 200);
    suivante();
    afficher();
  }

  function finir() {
    if (!enCours) return;
    arreter();
    const avant = garde.records[mode] || 0;
    if (duree && justes > avant) { garde.records[mode] = justes; enregistrer(); }
    dire(`${justes} juste${justes > 1 ? "s" : ""}, ${ratees} ratée${ratees > 1 ? "s" : ""}.${duree && justes > avant ? " Nouveau record !" : ""}`);
    manquees.forEach((nom) => trouver(nom).bouton.classList.add("fausse"));
    montrerNoms(true);
    afficher();
  }

  function arreter() {
    enCours = attente = false;
    clearInterval(horloge);
    clearTimeout(minuteur);
    nettoyer();
  }

  // ---------------------------------------------------------------- L'affichage
  function montrerNoms(oui) {
    damier.classList.toggle("noms", oui);
    el("voir").setAttribute("aria-pressed", oui);
  }

  function afficher() {
    el("justes").textContent = justes;
    el("ratees").textContent = ratees;
    el("titre-temps").textContent = duree ? "Temps" : "Réussite";
    const total = justes + ratees;
    el("temps").textContent = duree ? (enCours ? Math.max(0, Math.ceil((fin - Date.now()) / 1000)) : duree) : total ? Math.round(100 * justes / total) + " %" : "-";
    el("record").textContent = garde.records[mode] || 0;
    el("lancer").textContent = enCours ? "Arrêter" : justes + ratees ? "Rejouer" : "Commencer";
    el("revoir").textContent = manquees.length ? "À revoir : " + manquees.join(", ") : "";
    el("touches").hidden = mode !== "nommer";
    document.querySelectorAll("#modes button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.mode === mode));
    document.querySelectorAll("#durees button").forEach((b) => b.setAttribute("aria-pressed", Number(b.dataset.duree) === duree));
  }

  function preparer() {
    arreter();
    justes = ratees = 0;
    manquees = [];
    dire(mode === "nommer" ? "Une case s'allume : écris son nom." : "Un nom s'affiche : clique sur la case.");
    montrerNoms(true);
    afficher();
  }

  el("modes").addEventListener("click", (e) => { if (e.target.dataset.mode) { mode = e.target.dataset.mode; preparer(); } });
  el("durees").addEventListener("click", (e) => { if (e.target.dataset.duree) { duree = Number(e.target.dataset.duree); preparer(); } });
  el("lancer").addEventListener("click", () => (enCours ? finir() : (arreter(), commencer())));
  el("voir").addEventListener("click", () => montrerNoms(!damier.classList.contains("noms")));
  preparer();
})();
