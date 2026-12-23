// Le laboratoire : des milliers de matchs entiers, que le navigateur filtre lui-même. Presque tout se choisit en images.
// L'autre moitié, « Pourquoi ? », est dans donnees-pourquoi.js.
// Le fichier est rangé colonne par colonne (voir laboratoire() dans ia/statistiques.py).
let labo = null;
const demande = { carte: "", manche: "", conditions: [], detail: "allies", debloquees: true };

async function lireLabo() {
  const recu = new Uint8Array(await (await fetch(D.dossier + "labo.bin.gz?v=" + D.version)).arrayBuffer());
  // Certains serveurs décompressent déjà le fichier : on regarde ses deux premiers octets.
  const brut = recu[0] === 0x1f && recu[1] === 0x8b ? new Uint8Array(await new Response(new Blob([recu]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer()) : recu;
  const [matchs, manches, poses] = new Uint32Array(brut.buffer.slice(0, 12));
  let o = 12;
  const lire = (n, combien) => Array.from({ length: combien }, () => { const c = brut.subarray(o, o + n); o += n; return c; });
  const p = lire(matchs, 19), m = lire(manches, 4), q = lire(poses, 6);
  // De quel match vient chaque combat, et où commencent les unités de chaque camp.
  const match = new Uint32Array(manches), numero = new Uint8Array(manches), debuts = new Uint32Array(manches * 2 + 1);
  let c = 0, d = 0;
  for (let i = 0; i < matchs; i++) for (let j = 1; j <= p[2][i]; j++) { match[c] = i; numero[c] = j; debuts[2 * c] = d; d += m[2][c]; debuts[2 * c + 1] = d; d += m[3][c]; c++; }
  debuts[2 * manches] = d;
  if (c !== manches || d !== poses || o !== brut.length) throw new Error("fichier du laboratoire abîmé");
  return { matchs, manches, p, m, q, match, numero, debuts };
}

// Les images des choix. Une valeur vide veut dire « peu importe ».
const vide = (texte = "?") => el("span", { class: "signe-vide" }, texte);
const choixUnites = () => [["", () => vide(), "Choisis une unité"], ...G.noms.map((n, i) => [i, () => portrait(n, ""), n])];
const choixGears = (rien = true) => [["", () => vide("∗"), "Avec ou sans Gear"], ...(rien ? [[0, () => vide("0"), "Sans Gear"]] : []), ...G.gears.map((g, i) => [i + 1, () => imageGear(g, ""), NOM_GEAR(g)])];
const miniPlateau = (allumees) => el("span", { class: "mini-plateau", "aria-hidden": "true" }, Array.from({ length: 20 }, (_, n) => el("i", { class: allumees(n) ? "oui" : null })));
const ligneDe = (n) => Math.floor(n / 5) + 1;
// Les places : d'abord n'importe où et les 4 lignes, puis les 5 colonnes, puis les 20 cases rangées comme sur le plateau.
const LIEUX = () => [["", () => miniPlateau(() => true), "N'importe où"], ...[1, 2, 3, 4].map((l) => ["l" + l, () => miniPlateau((n) => ligneDe(n) === l), `Ligne ${l}${l === 1 ? ", devant" : l === 4 ? ", au fond" : ""}`]),
  ...[..."abcde"].map((l, i) => ["c" + i, () => miniPlateau((n) => n % 5 === i), "Colonne " + l]), ...Array.from({ length: 20 }, (_, n) => ["n" + n, () => el("b", {}, nomCase(n % 5, 4 + Math.floor(n / 5))), nomCase(n % 5, 4 + Math.floor(n / 5))])];

const toutDebloque = () => tiers.complet("toi", G.noms) && tiers.complet("kregg", G.noms);

// Compte tout ce qui répond aux conditions. Chaque combat est vu deux fois : une fois par camp.
function chercher(f) {
  const { p, m, q, match, numero, debuts } = labo, [unites, , ameliorations] = q, places = q[1];
  const conditions = f.conditions.filter((c) => c.unite !== "").map((c) => ({ ...c, unite: +c.unite, gear: c.gear === "" ? -1 : +c.gear, tier: c.tier === "" ? 0 : 1 << (+c.tier - 1), sorte: c.place[0], ou: +c.place.slice(1) }));
  const vue = () => ({ n: 0, gagne: 0, match: 0, matchs: 0 }), total = vue(), temoin = vue();
  const compte = (taille) => ({ n: new Uint32Array(taille), g: new Uint32Array(taille) });
  const d = { allies: compte(24), adverses: compte(24), cartes: compte(23), manches: compte(6), gears: compte(12), tiers: compte(8), cases: compte(20), taille: compte(7) };
  let duree = 0, dernier = -1;
  const ajouter = (t, i, g) => { t.n[i]++; t.g[i] += g; };
  const premiere = conditions.find((c) => c.camp === "elle" && c.presence === "avec");
  // Les améliorations débloquées : on écarte les combats où un camp en a une qu'il ne peut pas avoir. Un bit par amélioration.
  const permis = f.debloquees && !toutDebloque() ? ["toi", "kregg"].map((qui) => G.noms.map((nom) => tiers.de(qui, nom).reduce((s, t) => s | 1 << (t - 1), 0))) : null;
  const jouable = (debut, fin, l) => { for (let i = debut; i < fin; i++) if (ameliorations[i] & 7 & ~l[unites[i]]) return false; return true; };
  for (let k = 0; k < labo.manches; k++) {
    const x = match[k];
    if ((f.carte !== "" && p[0][x] !== +f.carte) || (f.manche !== "" && numero[k] !== +f.manche)) continue;
    const gagnant = (m[0][k] >> 1) - 1;
    for (let camp = 0; camp < 2; camp++) {
      const g = gagnant === camp ? 1 : 0;
      const a = debuts[2 * k + camp], b = debuts[2 * k + camp + 1], ea = debuts[2 * k + 1 - camp], eb = debuts[2 * k + 2 - camp];
      if (permis && !(jouable(a, b, permis[0]) && jouable(ea, eb, permis[1]))) continue;
      temoin.n++; temoin.gagne += g;
      let bon = true, sienne = -1;
      for (const c of conditions) {
        let trouvee = -1;
        for (let i = c.camp === "elle" ? a : ea, fin = c.camp === "elle" ? b : eb; i < fin; i++) {
          if (unites[i] !== c.unite || (c.tier && !(ameliorations[i] & c.tier)) || (c.gear >= 0 && ameliorations[i] >> 3 !== c.gear)) continue;
          const n = places[i] & 31;
          if (c.sorte === "l" ? Math.floor(n / 5) + 1 !== c.ou : c.sorte === "c" ? n % 5 !== c.ou : c.sorte === "n" && n !== c.ou) continue;
          trouvee = i; break;
        }
        if ((trouvee >= 0) !== (c.presence === "avec")) { bon = false; break; }
        if (c === premiere) sienne = trouvee;
      }
      if (!bon) continue;
      total.n++; total.gagne += g; duree += m[1][k] / 4;
      const vuePar = x * 2 + camp;
      if (vuePar !== dernier) { total.matchs++; total.match += p[1][x] === camp + 1 ? 1 : 0; dernier = vuePar; }
      for (let i = a; i < b; i++) ajouter(d.allies, unites[i], g);
      for (let i = ea; i < eb; i++) ajouter(d.adverses, unites[i], g);
      ajouter(d.cartes, p[0][x], g); ajouter(d.manches, numero[k], g); ajouter(d.taille, Math.min(6, b - a), g);
      if (sienne >= 0) { ajouter(d.gears, ameliorations[sienne] >> 3, g); ajouter(d.tiers, ameliorations[sienne] & 7, g); ajouter(d.cases, places[sienne] & 31, g); }
    }
  }
  return { total, temoin, d, duree: duree / Math.max(1, total.n), premiere, conditions };
}

const DETAILS = { allies: "Avec quelles unités", adverses: "Contre quelles unités", cases: "Où elle est posée", tiers: "Ses améliorations", gears: "Son Gear", cartes: "Sur quelle carte", manches: "À quelle manche", taille: "Taille de l'équipe" };

async function chercheur() {
  labo ??= await lireLabo();
  const zone = el("div"), conditions = el("div", { class: "conditions" });
  const montrer = () => {
    const r = chercher(demande), t = r.total, taux = t.gagne / Math.max(1, t.n), base = r.temoin.gagne / Math.max(1, r.temoin.n);
    if (t.n < 30) { zone.replaceChildren(el("p", { class: "note" }, `Seulement ${t.n} combats répondent à ces conditions : trop peu pour en tirer quelque chose. Enlève une condition${demande.debloquees && !toutDebloque() ? ", ou choisis « Toutes les améliorations »" : ""}.`)); return; }
    const suffisant = (n) => n >= 40;
    const lignes = (cle) => { const c = r.d[cle], sortie = []; for (let i = 0; i < c.n.length; i++) if (suffisant(c.n[i])) sortie.push({ i, n: c.n[i], v: c.g[i] / c.n[i] }); return sortie; };
    const NOMS = { allies: (i) => lienUnite(G.noms[i]), adverses: (i) => lienUnite(G.noms[i]), cartes: (i) => el("a", { href: "#cartes/" + encodeURIComponent(G.cartes[i]) }, G.cartes[i]), manches: (i) => "Manche " + i, taille: (i) => (i === 6 ? "6 unités" : `${i} unité${i > 1 ? "s" : ""}`),
      gears: (i) => (i ? lienGear(G.gears[i - 1]) : "Sans Gear"), tiers: (i) => (i ? [1, 2, 3].filter((k) => i >> (k - 1) & 1).map((k) => el("span", { "data-aide": `T${k}\n${D.textes[qui][k - 1]}` }, imageTier(qui, k), " T" + k + " ")) : "Aucune") };
    const TEXTE = { allies: (i) => G.noms[i], adverses: (i) => G.noms[i], cartes: (i) => G.cartes[i], manches: (i) => "" + i, taille: (i) => "" + i, gears: (i) => (i ? NOM_GEAR(G.gears[i - 1]) : " "), tiers: (i) => "" + i };
    const cles = Object.keys(DETAILS).filter((k) => r.premiere || !["cases", "tiers", "gears"].includes(k)), cle = cles.includes(demande.detail) ? demande.detail : "allies", dejaPrises = new Set(r.conditions.filter((c) => c.presence === "avec" && c.camp === (cle === "allies" ? "elle" : "face")).map((c) => c.unite));
    const l = lignes(cle).filter((x) => !(["allies", "adverses"].includes(cle) && dejaPrises.has(x.i)));
    const max = Math.max(0.05, ...l.map((x) => Math.abs(x.v - taux))), qui = r.premiere ? G.noms[r.premiere.unite] : "";
    let detail;
    if (cle === "cases") { const c = r.d.cases, m = 0.15; detail = [el("p", { class: "aide" }, `Les combats gagnés selon la case de ${qui}, en points d'écart avec ${pourcent(taux, 1)}.`), demiPlateau({ couleur: (n) => (suffisant(c.n[n]) ? teinte(c.g[n] / c.n[n] - taux, m) : "transparent"), texte: (n) => (suffisant(c.n[n]) ? points(c.g[n] / c.n[n] - taux, 0) : ""), aide: (n) => `${nombre(c.n[n])} combats${suffisant(c.n[n]) ? `\n${pourcent(c.g[n] / c.n[n], 1)} gagnés` : ""}` }), echelle(m)]; }
    else detail = tableau([{ titre: DETAILS[cle], valeur: (x) => TEXTE[cle](x.i), case: (x) => NOMS[cle](x.i) }, { titre: "Combats gagnés", n: true, valeur: (x) => x.v, case: (x) => pourcent(x.v, 1) }, { titre: "Marge", n: true, valeur: (x) => -x.n, case: (x) => "± " + virgule(erreurType(x.v, x.n) * 100) },
      { titre: "Écart", valeur: (x) => x.v, case: (x) => barreEcart(x.v - taux, max, `${points(x.v - taux)} points\nPar rapport à ta sélection (${pourcent(taux, 1)})`) }, { titre: "Combats", n: true, valeur: (x) => x.n, case: (x) => nombre(x.n) }], l, ["manches", "taille", "tiers"].includes(cle) ? { tri: 0, sens: 1 } : { tri: 1 });
    zone.replaceChildren(el("div", { class: "tuiles" }, tuile(pourcent(taux, 1), "de combats gagnés", `± ${virgule(erreurType(taux, t.n) * 100)}`), tuile(points(taux - base), "points d'écart", "avec les mêmes manches, sans tes unités"), tuile(pourcent(t.match / Math.max(1, t.matchs), 1), "de matchs gagnés", `sur ${nombre(t.matchs)} matchs`), tuile(nombre(t.n), "combats trouvés", `sur ${nombre(r.temoin.n)}`), tuile(virgule(r.duree) + " s", "par combat")),
      el("h2", {}, "Dans le détail"), el("div", { class: "filtres" }, choix(cles.map((k) => [k, DETAILS[k]]), cle, (v) => { demande.detail = v; montrer(); }, "Détail")), ...[detail].flat());
  };
  const filtre = el("div", { class: "filtres" }), siennes = (c) => tiers.de(c.camp === "elle" ? "toi" : "kregg", G.noms[c.unite]);
  const dessiner = () => {
    // Une amélioration pas débloquée ne se demande plus.
    for (const c of demande.conditions) if (c.tier !== "" && !siennes(c).includes(+c.tier)) c.tier = "";
    filtre.replaceChildren(...(toutDebloque() ? [] : [choix([["oui", "Seulement les débloquées"], ["non", "Toutes les améliorations"]], demande.debloquees ? "oui" : "non", (v) => { demande.debloquees = v === "oui"; montrer(); }, "Améliorations des combats")]));
    conditions.replaceChildren(...demande.conditions.map((c, i) => {
      const nom = c.unite === "" ? null : G.noms[c.unite], bascule = (actif, contenu, texte, changer, classe = "") => el("button", { type: "button", class: "bascule " + classe, "aria-pressed": actif, "aria-label": texte, "data-aide": texte, onclick: () => { changer(); dessiner(); } }, contenu);
      return el("div", { class: "condition" + (c.camp === "face" ? " adverse" : "") },
        bascule(c.camp === "elle", c.camp === "elle" ? "Avec toi" : "En face", c.camp === "elle" ? "Dans son équipe\nClique pour la mettre en face" : "En face\nClique pour la mettre dans son équipe", () => { c.camp = c.camp === "elle" ? "face" : "elle"; }, "camp"),
        bascule(c.presence === "avec", c.presence === "avec" ? "✓" : "✗", c.presence === "avec" ? "Présente\nClique pour demander qu'elle soit absente" : "Absente\nClique pour demander qu'elle soit présente", () => { c.presence = c.presence === "avec" ? "sans" : "avec"; }),
        choisirImage(choixUnites(), c.unite, (v) => { c.unite = String(v); c.tier = ""; dessiner(); }, "Unité"),
        nom ? siennes(c).map((t) => bascule(+c.tier === t, imageTier(nom, t, ""), `Seulement avec T${t}\n${D.textes[nom][t - 1]}`, () => { c.tier = +c.tier === t ? "" : t; }, "tier")) : null,
        choisirImage(choixGears(), c.gear, (v) => { c.gear = v; montrer(); }, "Gear"), choisirImage(LIEUX(), c.place, (v) => { c.place = v; montrer(); }, "Place", true),
        el("button", { type: "button", class: "bascule enlever", "aria-label": "Enlever cette condition", "data-aide": "Enlever", onclick: () => { demande.conditions.splice(i, 1); dessiner(); } }, "×"));
    }));
    montrer();
  };
  const ajouter = (camp) => { demande.conditions.push({ camp, presence: "avec", unite: "", tier: "", gear: "", place: "" }); dessiner(); };
  if (!demande.conditions.length) demande.conditions.push({ camp: "elle", presence: "avec", unite: String(G.noms.indexOf("Hunter")), tier: "", gear: "", place: "" });
  dessiner();
  return [el("p", { class: "aide" }, `Pose ta question à ${nombre(labo.matchs)} matchs. Les places sont notées du côté de l'unité : a1 = devant à gauche. Passe la souris sur une image pour savoir ce que c'est.`),
    el("div", { class: "filtres" }, liste([["", "Toutes les cartes"], ...G.cartes.map((c, i) => [i, c])], demande.carte, (v) => { demande.carte = v; montrer(); }, "Carte"), liste([["", "Toutes les manches"], ...[1, 2, 3, 4, 5].map((i) => [i, "Manche " + i])], demande.manche, (v) => { demande.manche = v; montrer(); }, "Manche"),
      el("button", { type: "button", onclick: () => ajouter("elle") }, "+ Une unité avec toi"), el("button", { type: "button", onclick: () => ajouter("face") }, "+ Une unité en face")), conditions,
    ...["toi", "kregg"].map((qui) => tiers.boite({ qui, noms: G.noms, PAGE: D, change: dessiner })), filtre,
    el("p", { class: "aide" }, "Attention : une unité améliorée ou équipée a souvent coûté plus cher, ce qui aide déjà à gagner. Choisis une manche précise pour comparer plus justement."), zone];
};

PAGES.labo = async (mode = "chercher", ...suite) => {
  const zone = el("div");
  const montrer = async (m) => { zone.replaceChildren(el("p", { class: "aide" }, "Chargement…")); const contenu = m === "pourquoi" ? await pagePourquoi(...suite) : await chercheur(); suite = []; zone.replaceChildren(...[contenu].flat(9).filter(Boolean)); };
  if (mode !== "pourquoi") mode = "chercher";
  await montrer(mode);
  return [titre("Laboratoire", "Cherche toi-même dans les matchs de Kregg, ou demande-lui pourquoi un choix vaut mieux qu'un autre."),
    el("div", { class: "filtres" }, choix([["chercher", "Chercher"], ["pourquoi", "Pourquoi ?"]], mode, (v) => { history.replaceState(null, "", "#labo" + (v === "pourquoi" ? "/pourquoi" : "")); montrer(v); }, "Partie du laboratoire")), zone];
};
