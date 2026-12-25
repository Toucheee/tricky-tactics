// Ce qui ne bouge pas : la clairière autour du plateau, les dalles et les obstacles.
import { Morceau } from "./modeler.js";

const PI = Math.PI;
// Les places du décor sont relevées sur une photo du jeu (en pixels), puis ramenées au sol. Le plateau va de -2,5 à 2,5 et de -4 à 4.
const PENTE = 54.43 * PI / 180;
export function auSol(X, Y) {
  const px = (X - 562) * 0.8, py = (Y - 248) * 0.8 + 333, a = PENTE + Math.atan((py - 800) / 5209);
  return [px / 5209 * (33.5 / Math.sin(a)) * Math.cos(a - PENTE), 24.8 - 33.5 / Math.tan(a)];
}

const FLEURS = { orange: ["#f2843a", "#ffd04a"], bleue: ["#3f82e8", "#ffd04a"], rose: ["#ee5f92", "#f5c83c"], jaune: ["#f5b61e", "#c9a01e"], prune: ["#a83a72", "#c9b03a"] };
function fleur(m, sorte, x, z, haut = 0.3, r = 0.13, n = 4) {
  const [petale, coeur] = FLEURS[sorte];
  for (let i = 0; i < n; i++) { const a = i * 2 * PI / n + 0.4; m.boule(petale, [x + Math.sin(a) * r, haut, z + Math.cos(a) * r], [r * 0.82, r * 0.5, r * 0.82]); }
  m.boule(coeur, [x, haut + r * 0.35, z], r * 0.6);
}
const touffe = (m, x, z, l, p, h = 0.22) => m.bloc("#a9d24a", [x, h / 2, z], [l, h, p], 0.09);
function champignon(m, x, z, r, chapeau, pois = "#fff3f0") {
  m.tube("#e9d9c4", [x, r * 0.35, z], r * 0.45, r * 0.6, r * 0.9).boule(chapeau, [x, r * 1.05, z], [r, r * 0.86, r]);
  for (const [a, h] of [[0.3, 0.45], [1.6, 0.3], [2.9, 0.35], [4.2, 0.3], [5.3, 0.4], [0, 0.96]]) { const c = Math.sqrt(1 - h * h); m.boule(pois, [x + Math.sin(a) * c * r * 0.8, r * 1.05 + h * r * 0.69, z + Math.cos(a) * c * r * 0.8], [r * 0.27, r * 0.23, r * 0.27]); }
}
const rocher = (m, x, z, [l, h, p], tourne = [0, 0, 0], couleur = "#aeb7cd") => m.bloc(couleur, [x, h / 2 - 0.05, z], [l, h, p], 0.06, tourne);

export function clairiere() {
  const m = new Morceau(), s = auSol;
  // Le sol d'herbe, avec une place creusée pour les dalles et les bassins.
  const H = "#5b9a6e";
  m.bloc(H, [0, -0.32, -9], [24, 0.6, 9.96], 0.01).bloc(H, [0, -0.32, 9], [24, 0.6, 9.96], 0.01).bloc(H, [-7.3, -0.32, 0], [9.56, 0.6, 8.1], 0.01).bloc(H, [7.3, -0.32, 0], [9.56, 0.6, 8.1], 0.01);
  // En haut : la cabane de bois à la toile violette, la gemme, le gland.
  const B = "#b0905c", [cx, cz] = s(565, 130);
  m.membre(B, [cx - 0.85, 0.22, cz], [cx + 0.85, 0.22, cz], 0.2).membre("#c0a06a", [cx - 0.8, 0.3, cz - 0.1], [cx, 1.0, cz - 0.75], 0.17).membre("#c0a06a", [cx + 0.8, 0.3, cz - 0.1], [cx, 1.0, cz - 0.75], 0.17);
  m.plaque("#8a6f9e", [[-0.75, 0], [0.75, 0], [0, 1.05]], 0.03, [cx, 0.28, cz - 0.1], [-0.75, 0, 0]);
  for (const k of [-1, 1]) m.boule("#a5855a", [cx + k * 0.86, 0.22, cz + 0.03], [0.32, 0.27, 0.28]);
  let [x, z] = s(400, 45); m.tube("#e0b050", [x, 0.12, z], 0.36, 0.3, 0.26).cone("#ee1a66", [x, 0.42, z], 0.25, 0.3).boule("#ff4a8a", [x, 0.3, z], [0.26, 0.12, 0.24]);
  [x, z] = s(818, 100); m.boule("#a56a2c", [x, 0.28, z + 0.05], [0.3, 0.27, 0.38], [0.35, 0.3, 0]).boule("#5d3522", [x - 0.03, 0.42, z - 0.2], [0.34, 0.22, 0.27], [0.35, 0.3, 0]).membre("#4a2a1c", [x - 0.03, 0.6, z - 0.3], [x - 0.05, 0.75, z - 0.35], 0.04);
  // Les gros rochers clairs de la forêt.
  [x, z] = s(305, 110); rocher(m, x, z, [0.62, 1.5, 0.6], [-0.35, 0.2, 0.3]); [x, z] = s(340, 215); rocher(m, x, z, [0.55, 0.4, 0.45], [0, 0.4, 0]);
  [x, z] = s(930, 150); rocher(m, x, z, [0.85, 1.7, 0.7], [-0.3, -0.15, -0.1]); [x, z] = s(985, 275); rocher(m, x, z, [0.55, 0.85, 0.7], [0, 0.4, 0.15]);
  [x, z] = s(170, 95); rocher(m, x, z, [0.6, 0.7, 0.5], [0, 0.2, 0]); [x, z] = s(125, 325); rocher(m, x, z, [0.55, 0.3, 0.4], [0, 0.5, 0]);
  [x, z] = s(1005, 510); rocher(m, x, z, [0.5, 0.5, 0.65], [0.1, 0.25, 0.1], "#c3c9da"); [x, z] = s(1003, 665); rocher(m, x, z, [0.45, 0.45, 0.6], [0, -0.3, 0], "#c3c9da");
  [x, z] = s(100, 560); rocher(m, x, z, [0.6, 0.75, 0.5], [0, 0.3, 0]); m.bloc("#7d9cc0", [x, 0.82, z - 0.1], [0.85, 0.3, 0.42], 0.05, [0, 0.12, -0.25]);
  [x, z] = s(60, 700); rocher(m, x, z, [0.9, 0.4, 0.5], [0, 0.3, 0], "#5f7ba0");
  // Les pousses et les gemmes vertes.
  for (const [X, Y, r] of [[398, 190, 0.2], [972, 415, 0.24], [20, 420, 0.3]]) { [x, z] = s(X, Y); m.boule("#2f9f5c", [x, 0.2, z], [r, r * 1.3, r * 0.75], [0, 0, 0.25]); }
  [x, z] = s(1030, 770); m.cone("#1fae5a", [x, 0.45, z], 0.42, 1.0); m.cone("#26c268", [x + 0.2, 0.3, z + 0.3], 0.28, 0.7);
  // Les touffes et les fleurs.
  for (const [X, Y, l, p, h] of [[205, 225, 1.25, 0.45, 0.24], [155, 290, 0.55, 0.65, 0.2], [692, 205, 0.62, 0.45, 0.22], [752, 240, 0.8, 0.3, 0.2], [165, 480, 0.42, 0.6, 0.22], [185, 555, 0.3, 0.45, 0.2], [988, 925, 0.5, 0.85, 0.24], [990, 1050, 0.45, 0.8, 0.22],
    [130, 1015, 0.55, 0.65, 0.22], [152, 1200, 0.35, 0.75, 0.2], [335, 1290, 1.0, 0.52, 0.26], [935, 1290, 0.75, 0.4, 0.2], [440, 1370, 0.5, 0.3, 0.2], [720, 1375, 0.7, 0.3, 0.2]]) { [x, z] = s(X, Y); touffe(m, x, z, l, p, h); }
  for (const [sorte, X, Y, r, n] of [["prune", 222, 195, 0.16, 3], ["jaune", 682, 172, 0.15, 3], ["bleue", 778, 195, 0.17, 4], ["orange", 142, 465, 0.18, 4], ["rose", 100, 610, 0.17, 3], ["rose", 1000, 915, 0.18, 4], ["bleue", 120, 985, 0.18, 4], ["orange", 338, 1275, 0.19, 4], ["jaune", 520, 1390, 0.15, 3]]) { [x, z] = s(X, Y); fleur(m, sorte, x, z, 0.36, r, n); }
  [x, z] = s(157, 265); champignon(m, x, z, 0.29, "#dccb4e"); [x, z] = s(1015, 1190); champignon(m, x, z, 0.3, "#5a9bea"); [x, z] = s(935, 1285); champignon(m, x, z, 0.3, "#f2d23c");
  // En bas : la bûche au gros champignon rose, le muret et l'eau.
  [x, z] = s(620, 1345); m.membre("#5b3b38", [x - 0.6, 0.1, z + 0.35], [x + 0.62, 0.15, z - 0.05], 0.27).boule("#d9cbb8", [x - 0.65, 0.2, z + 0.02], [0.42, 0.28, 0.3]); champignon(m, x - 0.05, z + 0.0, 0.49, "#f2608e", "#ffeef0");
  for (const [X, Y, l, h, p, r] of [[45, 985, 0.85, 0.75, 0.7, 0.1], [95, 1075, 0.6, 0.6, 0.6, 0.25], [120, 1180, 0.5, 0.45, 0.7, 0.15], [150, 1290, 0.5, 0.45, 0.7, 0.45], [205, 1385, 0.55, 0.45, 0.8, 0.75]]) { [x, z] = s(X, Y); rocher(m, x, z, [l, h, p], [0, r, 0], "#c0c8dc"); }
  [x, z] = s(20, 1350); m.boule("#2f7d56", [x, 0.35, z - 0.7], [0.85, 0.45, 0.8]).boule("#277049", [x - 0.4, 0.5, z - 0.3], [0.7, 0.4, 0.7]); m.bloc("#17606f", [x - 1.2, 0.0, z + 0.6], [2.6, 0.05, 2.4], 0.01);
  [x, z] = s(990, 1375); for (const k of [0, 1, 2]) m.boule("#2a8f7c", [x + k * 0.3, 0.2 + k * 0.08, z - 0.1 - k * 0.15], [0.42, 0.36, 0.4]);
  [x, z] = s(80, 790); m.boule("#7d3f22", [x - 0.05, 0.3, z], [0.36, 0.42, 0.36]).boule("#5d2f1c", [x - 0.05, 0.55, z], [0.3, 0.2, 0.3]); m.boule("#257a68", [x - 0.65, 0.3, z + 0.3], [0.55, 0.45, 0.6]);
  // Les arbres au-dessus du cadre : on voit surtout leur ombre.
  [x, z] = s(40, 150); m.membre("#e4e6ea", [x, 0, z], [x + 0.1, 2.2, z - 0.8], 0.3); for (const [a, h, b] of [[-0.3, 2.1, -0.4], [0.5, 2.3, -0.9], [0.1, 2.5, -0.2]]) m.boule("#3b8c5c", [x + a, h * 0.8, z + b], [0.6, 0.22, 0.5]);
  for (const [a, h, b, r] of [[3.15, 2.5, -5.2, 0.55], [3.9, 2.6, -5.0, 0.7], [2.2, 3.0, -7.0, 0.6]]) m.boule("#2f7d56", [a, h, b], [r, r * 0.5, r]);
  return m.finir();
}

const CLAIRE = "#b9d8e1", FONCEE = "#96acb2";
// Les dalles, et les bassins à la place des cases d'eau. lettres : 8 lignes de 5 lettres.
export function dalles(lettres) {
  const m = new Morceau(), eau = (x, y) => lettres[y]?.[x] === "E";
  m.bloc("#83989e", [0, -0.6, 0], [5.04, 0.02, 8.04], 0.005);
  for (let y = 0; y < 8; y++) for (let x = 0; x < 5; x++) {
    const X = x - 2, Z = y - 3.5;
    if (!eau(x, y)) { m.bloc((x + y) % 2 ? CLAIRE : FONCEE, [X, -0.15, Z], [0.995, 0.3, 0.995], 0.045).bloc("#869ba1", [X, -0.2, Z], [1.01, 0.3, 1.01], 0.01); continue; }
    m.bloc("#36a7b4", [X, -0.24, Z], [1.02, 0.04, 1.02], 0.005);
    const bord = "#a4bfda";
    if (!eau(x, y - 1)) m.bloc(bord, [X, -0.1, Z - 0.42], [1, 0.26, 0.16], 0.04);
    if (!eau(x, y + 1)) m.bloc(bord, [X, -0.1, Z + 0.42], [1, 0.26, 0.16], 0.04);
    if (!eau(x - 1, y)) m.bloc(bord, [X - 0.42, -0.1, Z], [0.16, 0.26, 1], 0.04);
    if (!eau(x + 1, y)) m.bloc(bord, [X + 0.42, -0.1, Z], [0.16, 0.26, 1], 0.04);
  }
  return m.finir();
}

function baril(corps, dessus, creux) {
  const m = new Morceau(), CERCLE = "#3f55c4";
  m.tube(corps, [0, 0.28, 0], 0.345, 0.345, 0.5, undefined, 0.05);
  for (let i = 0; i < 12; i++) { const a = i * PI / 6; m.bloc("#4a2422", [Math.sin(a) * 0.342, 0.28, Math.cos(a) * 0.342], [0.012, 0.44, 0.012], 0.003, [0, a, 0]); }
  m.anneau(CERCLE, [0, 0.09, 0], 0.345, 0.05).anneau(CERCLE, [0, 0.47, 0], 0.345, 0.048);
  m.anneau(dessus, [0, 0.55, 0], 0.27, 0.085, undefined, 0.7).tube(creux, [0, 0.54, 0], 0.22, 0.22, 0.03, undefined, 0.01);
  for (let i = 0; i < 6; i++) { const a = i * PI / 3 + 0.3; m.bloc("#4a2422", [Math.sin(a) * 0.27, 0.6, Math.cos(a) * 0.27], [0.012, 0.03, 0.16], 0.004, [0, a, 0]); }
  return m.tube("#7a4a34", [0, 0.62, 0], 0.075, 0.06, 0.16, undefined, 0.025);
}
const FABRIQUES = {
  H() {        // la haie : un buisson rond à baies roses
    const m = new Morceau();
    m.boule("#1d6b48", [0, 0.13, 0], [0.4, 0.17, 0.4]).boule("#2f8a5c", [0, 0.27, 0], [0.38, 0.14, 0.38]);
    for (let i = 0; i < 9; i++) { const a = i * 2 * PI / 9; m.boule("#4fae7c", [Math.sin(a) * 0.29, 0.32, Math.cos(a) * 0.29], [0.13, 0.05, 0.1], [0.4, a, 0]); }
    for (let i = 0; i < 5; i++) { const a = i * 2 * PI / 5 + 0.3; m.boule(i % 2 ? "#1f7a4c" : "#2a8f58", [Math.sin(a) * 0.15, 0.4, Math.cos(a) * 0.15], [0.12, 0.075, 0.19], [0.35, a, 0]); }
    return m.boule("#2a8f58", [0, 0.45, 0], [0.12, 0.06, 0.12]).boule("#f0388a", [-0.24, 0.36, 0.22], 0.095).boule("#f0388a", [0.17, 0.4, -0.27], 0.095);
  },
  R() {        // le rocher : deux pierres bleues et de la mousse
    const m = new Morceau(), P = "#4f79cc";
    m.tube(P, [-0.12, 0.33, -0.08], 0.19, 0.3, 0.7, [0.04, 0.3, 0.06], 0.1).bloc("#7f9fe2", [0.2, 0.2, 0.17], [0.38, 0.46, 0.34], 0.12, [-0.25, 0.5, -0.1]);
    m.bloc("#1f7a4c", [-0.09, 0.68, -0.08], [0.4, 0.15, 0.36], 0.07, [0, 0.2, 0]); for (const [x, z, r] of [[-0.15, -0.05, 0.1], [0.03, -0.12, 0.085], [0.0, 0.03, 0.07]]) m.boule("#2a9560", [x, 0.78, z], [r, r * 0.8, r]);
    return m;
  },
  P() {        // les ronces : des tiges brunes et vertes qui font le tour de la case
    const m = new Morceau(), T = "#9a5a30", V = "#5f9a2c";
    const tour = [[-0.36, -0.3], [-0.15, -0.4], [0.05, -0.33], [0.28, -0.4], [0.42, -0.2], [0.34, 0.0], [0.42, 0.2], [0.3, 0.38], [0.08, 0.33], [-0.12, 0.42], [-0.34, 0.36], [-0.42, 0.14], [-0.33, -0.08]];
    tour.forEach(([x, z], i) => { const [a, b] = tour[(i + 1) % tour.length], h = i % 2 ? 0.05 : 0.11, k = i % 2 ? 0.11 : 0.05; m.membre(T, [x, h, z], [a, k, b], 0.036).membre(V, [x + 0.02, h - 0.02, z + 0.025], [a + 0.02, k - 0.02, b + 0.025], 0.034); m.cone("#3f6a1c", [(x + a) / 2, 0.14, (z + b) / 2], 0.02, 0.08); });
    m.membre(T, [-0.3, 0.06, -0.12], [-0.1, 0.09, 0.08], 0.03).membre(T, [0.05, 0.08, 0.2], [0.2, 0.05, 0.3], 0.026).membre(T, [-0.08, 0.1, -0.24], [0.12, 0.1, -0.2], 0.03);
    for (const [x, z, a] of [[0.24, -0.46, 0.4], [-0.45, -0.22, 1.4], [0.42, 0.42, 2], [-0.36, 0.3, 0.2]]) m.boule("#8ce03a", [x, 0.17, z], [0.055, 0.02, 0.085], [0.3, a, 0]);
    return m;
  },
  J: () => baril("#e39a1e", "#f7b52a", "#8f5220"),
  X: () => baril("#c4102c", "#ee1f3c", "#8f0f22"),
};
const prets = {};
export const obstacle = (lettre) => FABRIQUES[lettre] && (prets[lettre] ??= FABRIQUES[lettre]().finir());
