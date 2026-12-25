// Les personnages, modelés à la main d'après le jeu (photos du Tactics Hub, de face et de dos).
// Chacun a des morceaux qui bougent séparément : corps, tete, brasG, brasD (celui qui frappe), jambeG, jambeD.
import { Morceau } from "./modeler.js";

const PI = Math.PI, NOIR = "#16161c", BLANC = "#f6f6f2", PEAU = "#f2bd98";
const deux = (f) => { f(-1); f(1); };       // la même chose à gauche et à droite

// Où s'attachent les morceaux d'un petit personnage ordinaire.
const ATTACHES = { corps: [0, 0.2, 0], tete: [0, 0.36, 0], brasG: [0.15, 0.27, 0], brasD: [-0.15, 0.27, 0], jambeG: [0.075, 0.2, 0], jambeD: [-0.075, 0.2, 0] };

// Un personnage ordinaire : les couleurs changent, puis chacun ajoute sa tête et ses affaires.
function bonhomme({ haut, bas, botte, manche = haut, main = PEAU, gros = 1, bras = 0.05 }) {
  const m = { attaches: ATTACHES };
  for (const nom of Object.keys(ATTACHES)) m[nom] = new Morceau();
  m.corps.tube(haut, [0, 0.17, 0], 0.115 * gros, 0.145 * gros, 0.27, [0, 0, 0], 0.09).tube(bas, [0, 0.05, 0], 0.14 * gros, 0.125 * gros, 0.13, [0, 0, 0], 0.05);
  deux((s) => {
    m[s > 0 ? "jambeG" : "jambeD"].membre(bas, [0, 0, 0], [0, -0.1, 0], 0.055, 0.05).boule(botte, [0, -0.145, 0.025], [0.06, 0.05, 0.085]);
    m[s > 0 ? "brasG" : "brasD"].membre(manche, [0, 0, 0], [s * 0.09, -0.09, 0.03], bras, bras * 0.92).boule(main, [s * 0.12, -0.135, 0.05], bras * 1.25);
  });
  return m;
}
// Des yeux ronds et noirs, avec des sourcils. y, z : leur place ; e : leur écart.
function yeux(t, y, z, e = 0.085, sourcil = null, r = 0.034) {
  deux((s) => {
    t.boule(BLANC, [s * e, y, z], [r * 1.35, r * 1.5, r * 0.6]).boule(NOIR, [s * e, y - 0.004, z + r * 0.45], [r * 0.85, r, r * 0.45]);
    if (sourcil) t.bloc(sourcil, [s * e, y + r * 2, z + 0.012], [r * 3, r, r], r / 2, [0, 0, s * 0.25]);
  });
}
const tete = (t, peau = PEAU, y = 0.24, r = 0.235) => t.boule(peau, [0, y, 0], [r, r * 0.93, r * 0.95]);
const oreilles = (t, peau = PEAU, y = 0.2, x = 0.235) => deux((s) => t.boule(peau, [s * x, y, 0], [0.045, 0.06, 0.035]));

const MODELES = {
  "Batter"() {
    const m = bonhomme({ haut: "#4f6fc0", bas: "#6b5a94", botte: "#e9b48c", manche: "#8fc4f2", main: "#9ccbf5" }), t = m.tete, C = "#f7b733";
    tete(t); oreilles(t); yeux(t, 0.2, 0.2, 0.08, "#6b3a22");
    t.dome(C, [0, 0.25, 0], [0.235, 0.215, 0.235]).anneau("#5b2d22", [0, 0.25, 0], 0.222, 0.036, undefined, 1.3);
    t.bloc(C, [0, 0.45, 0.13], [0.15, 0.1, 0.2], 0.05, [-0.5, 0, 0]).bloc(C, [0.02, 0.2, -0.25], [0.13, 0.36, 0.12], 0.05, [0.2, 0, 0]).bloc(C, [0.02, 0.38, -0.18], [0.13, 0.12, 0.2], 0.05, [0.7, 0, 0]);
    m.brasD.membre("#5a1f2c", [-0.12, -0.13, 0.06], [-0.2, 0.17, 0.16], 0.035, 0.075).tube(C, [-0.215, 0.2, 0.17], 0.115, 0.085, 0.09, [0.35, 0, 0.25], 0.02).tube("#6b2330", [-0.225, 0.24, 0.185], 0.075, 0.075, 0.03, [0.35, 0, 0.25], 0.01);
    return m;
  },
  "Bucketeer"() {
    const m = bonhomme({ haut: "#b98ad0", bas: "#8a2f22", botte: PEAU, manche: PEAU, gros: 1.35, bras: 0.075 }), t = m.tete, A = "#c3d1e4", O = "#c9782a";
    t.tube(O, [0, 0.2, 0], 0.235, 0.245, 0.3, undefined, 0.04).tube(A, [0, 0.42, 0], 0.235, 0.25, 0.23, undefined, 0.05).anneau("#93a5bd", [0, 0.32, 0], 0.243, 0.022).anneau(A, [0, 0.09, 0], 0.25, 0.035);
    for (let i = 0; i < 8; i++) t.boule("#aebfd6", [Math.sin(i * PI / 4) * 0.243, 0.42, Math.cos(i * PI / 4) * 0.243], [0.01, 0.09, 0.01]);
    oreilles(t, "#e8996e", 0.24, 0.255); yeux(t, 0.26, 0.225, 0.085, "#8c3a1a");
    t.boule("#e8604a", [0, 0.185, 0.27], 0.05); deux((s) => t.boule("#a8321c", [s * 0.07, 0.13, 0.25], [0.085, 0.04, 0.04], [0, 0, s * 0.35]));
    m.corps.bloc("#ffc21e", [0, 0.11, 0.2], [0.13, 0.08, 0.04], 0.02);
    m.brasG.boule(PEAU, [0.12, -0.13, 0.05], 0.09); m.brasD.boule(PEAU, [-0.12, -0.13, 0.05], 0.09);
    // Son chaudron, et la louche avec laquelle il frappe.
    m.corps.tube("#525d6b", [0.1, 0.03, -0.27], 0.135, 0.105, 0.18, undefined, 0.05).anneau("#6d7988", [0.1, 0.11, -0.27], 0.125, 0.025).tube("#20262e", [0.1, 0.115, -0.27], 0.11, 0.11, 0.01, undefined, 0.004);
    m.brasD.membre("#8c98a8", [-0.13, -0.14, 0.08], [-0.17, 0.02, 0.27], 0.018).boule("#aab6c6", [-0.18, 0.05, 0.31], [0.065, 0.045, 0.065]);
    return m;
  },
  "Archer"() {
    const m = bonhomme({ haut: "#7d3418", bas: "#234a9c", botte: "#1f2348", manche: "#8a3a1c", main: "#6d2a16" }), t = m.tete, H = "#a53a20", V = "#17a34c";
    tete(t); t.boule(V, [0, 0.2, -0.045], [0.262, 0.2, 0.235]); deux((s) => t.bloc(V, [s * 0.215, 0.13, 0.05], [0.08, 0.21, 0.16], 0.04));
    t.bloc(V, [0, 0.31, 0.2], [0.34, 0.07, 0.07], 0.03); yeux(t, 0.19, 0.205, 0.08, "#0f7a38");
    t.tube("#6d2415", [0, 0.35, 0], 0.262, 0.235, 0.13, undefined, 0.03).anneau(H, [0, 0.41, 0], 0.235, 0.03).dome(H, [0, 0.37, 0], [0.205, 0.13, 0.205]);
    t.feuille(BLANC, [0.2, 0.46, -0.06], [0.045, 0.12], [0.4, 0.6, -0.5]);
    m.corps.boule("#f2b51c", [0, 0.29, 0.03], [0.15, 0.08, 0.14]).boule("#f2b51c", [0, 0.22, 0.12], [0.1, 0.09, 0.05]).bloc("#ffcf2e", [0, 0.07, 0.14], [0.07, 0.06, 0.03], 0.015);
    // Son arc, tenu à plat.
    m.brasD.anneau("#8a3a1c", [-0.14, -0.13, 0.1], 0.15, 0.026, [1.2, 0.3, 0]).boule(BLANC, [-0.02, -0.1, 0.18], 0.035).boule(BLANC, [-0.27, -0.12, 0.05], 0.035);
    return m;
  },
  "Garden Gnome"() {
    const m = bonhomme({ haut: "#137a63", bas: "#6e2318", botte: "#5b1c14", manche: "#137a63", bras: 0.058 }), t = m.tete, R = "#e8201a";
    tete(t, PEAU, 0.22, 0.225); oreilles(t, PEAU, 0.21, 0.24); yeux(t, 0.22, 0.2, 0.08, BLANC, 0.036);
    t.dome(R, [0, 0.26, 0], [0.235, 0.26, 0.235]).anneau("#c91812", [0, 0.27, 0], 0.224, 0.022); t.boule("#ee7a62", [0, 0.17, 0.225], [0.05, 0.04, 0.04]);
    t.boule(BLANC, [0, 0.08, 0.14], [0.16, 0.12, 0.1]); deux((s) => t.boule(BLANC, [s * 0.075, 0.14, 0.215], [0.09, 0.035, 0.035], [0, 0, -s * 0.25]));
    m.corps.boule("#8f3a1e", [0, 0.17, -0.13], [0.155, 0.18, 0.12]).bloc("#ffc21e", [0, 0.07, 0.14], [0.09, 0.07, 0.03], 0.02);
    return m;
  },
  "Haymaker"() {
    const m = bonhomme({ haut: "#dc9a24", bas: "#2b55b8", botte: "#4a2416", manche: "#dc9a24", gros: 1.15, bras: 0.065 }), t = m.tete, H = "#4a2113", O = "#dc9a24";
    tete(t); oreilles(t); yeux(t, 0.19, 0.205, 0.085, H); t.boule(BLANC, [0, 0.1, 0.2], [0.09, 0.035, 0.03]);
    t.tube(H, [0, 0.27, -0.015], 0.24, 0.245, 0.24, undefined, 0.04).tube("#a8561f", [0, 0.42, -0.01], 0.232, 0.238, 0.14, undefined, 0.035);
    t.boule(PEAU, [0, 0.2, 0.07], [0.2, 0.12, 0.165]);
    for (const [y, r] of [[0.1, 0.15], [0.18, 0.16], [0.26, 0.145]]) m.corps.anneau(O, [0, y, 0], r, 0.045);
    deux((s) => { const b = m[s > 0 ? "brasG" : "brasD"]; b.anneau(O, [s * 0.07, -0.07, 0.03], 0.055, 0.032, [0, PI / 2, 0]).anneau(O, [s * 0.11, -0.1, 0.045], 0.06, 0.032, [0, PI / 2, 0]).boule("#e0222a", [s * 0.17, -0.09, 0.03], 0.038); m.corps.boule("#e0222a", [s * 0.12, 0.05, -0.17], 0.035); });
    m.corps.feuille("#2f62c8", [0.02, 0.05, -0.2], [0.05, 0.09], [0.6, 0, 0.4]);
    return m;
  },
  "Farmer"() {
    const m = bonhomme({ haut: "#d9242c", bas: "#2c62cf", botte: "#7a3a22", manche: "#d9242c", main: PEAU }), t = m.tete, R = "#f0461a";
    tete(t); oreilles(t); yeux(t, 0.17, 0.205, 0.08, "#b8350f");
    t.dome(R, [0, 0.21, -0.01], [0.258, 0.27, 0.255]).boule(R, [0, 0.215, -0.03], [0.255, 0.08, 0.235]);
    t.tube("#c9330e", [0, 0.482, -0.01], 0.02, 0.03, 0.03, undefined, 0.008);
    m.corps.bloc("#2c62cf", [0, 0.17, 0.115], [0.16, 0.15, 0.05], 0.02).bloc("#2c62cf", [0, 0.17, -0.115], [0.18, 0.17, 0.05], 0.02);
    // Sa fourche, avec un gant de cuir.
    const b = m.brasD, F = "#4a4d7c";
    b.boule("#8a4526", [-0.13, -0.14, 0.06], 0.07).membre("#8a4526", [-0.02, -0.2, 0.0], [-0.24, -0.04, 0.17], 0.028).bloc(F, [-0.27, -0.01, 0.195], [0.17, 0.06, 0.05], 0.02, [0, 0.4, 0.6]);
    for (const k of [-1, 0, 1]) b.membre(F, [-0.27 + k * 0.055, -0.01 - k * 0.035, 0.2], [-0.355 + k * 0.05, 0.12 - k * 0.04, 0.27], 0.022, 0.014);
    return m;
  },
  "Dart Thrower"() {
    const P = "#b9693f", m = bonhomme({ haut: "#d9302c", bas: "#6b3a26", botte: "#4a2a20", manche: P, main: "#f0c4a4" }), t = m.tete, C = "#f3b75c", B = "#2f5fe0";
    tete(t, P); yeux(t, 0.17, 0.205, 0.08, "#c98a2c");
    t.dome(C, [0, 0.25, 0], [0.245, 0.23, 0.245]).boule(C, [0, 0.1, -0.13], [0.225, 0.25, 0.14]).anneau("#d11f30", [0, 0.25, 0], 0.235, 0.034, undefined, 1.3);
    deux((s) => { t.boule("#f0c4a4", [s * 0.25, 0.3, 0.02], [0.05, 0.06, 0.05]); for (let i = 0; i < 4; i++) t.boule(B, [s * (0.27 + Math.cos(i * 1.57) * 0.035), 0.36 + Math.sin(i * 1.57) * 0.035, 0.02], [0.03, 0.03, 0.02]); });
    deux((s) => m.corps.boule(B, [s * 0.08, 0.04, -0.15], [0.05, 0.04, 0.03])); m.corps.membre("#ffc21e", [-0.1, 0.27, 0.1], [0.11, 0.08, 0.12], 0.02);
    m.brasD.membre("#7d5fd0", [-0.14, -0.1, 0.1], [-0.1, -0.02, 0.24], 0.014).cone("#d9dfee", [-0.092, 0.005, 0.28], 0.026, 0.08, [1.3, 0, 0]);
    return m;
  },
  "Slinger"() {
    const m = bonhomme({ haut: "#3f6fd0", bas: "#e0a12c", botte: "#f0c0a0", manche: "#e8a52a" }), t = m.tete, C = "#f7ae1e", N = "#3a2119";
    tete(t); oreilles(t); yeux(t, 0.18, 0.205, 0.085, "#c57a10");
    t.boule(N, [0.085, 0.185, 0.215], [0.06, 0.055, 0.03]);
    t.boule(C, [0, 0.28, -0.02], [0.25, 0.215, 0.24]).anneau(N, [0, 0.24, 0], 0.238, 0.036, [PI / 2 - 0.18, 0, 0], 1.3);
    t.cone(C, [0.03, 0.51, -0.02], 0.1, 0.22, [0.1, 0, -0.12]); deux((s) => t.cone(C, [s * 0.16, 0.42, 0.06], 0.085, 0.18, [0.3, 0, -s * 0.7]).cone(C, [s * 0.19, 0.19, -0.15], 0.075, 0.16, [-1.5, 0, -s * 0.5]));
    deux((s) => t.bloc(N, [s * 0.06, 0.13, -0.27], [0.07, 0.17, 0.03], 0.015, [0.25, 0, s * 0.45])); t.boule(N, [0, 0.22, -0.26], 0.045);
    m.brasD.membre("#c58a24", [-0.13, -0.13, 0.06], [-0.23, -0.19, 0.12], 0.01).boule("#23285a", [-0.25, -0.22, 0.13], [0.07, 0.05, 0.07]).anneau("#e8a52a", [-0.25, -0.185, 0.13], 0.05, 0.014);
    return m;
  },
  "Woodcarver"() {
    const m = bonhomme({ haut: "#aeb6c8", bas: "#27488f", botte: "#1d2140", manche: "#aeb6c8", main: "#2b2a44" }), t = m.tete, N = "#34304e";
    tete(t); oreilles(t); t.bloc("#5a4a72", [0, 0.2, 0.2], [0.34, 0.075, 0.08], 0.03);
    t.boule("#3a2430", [0, 0.17, -0.04], [0.24, 0.17, 0.225]).anneau("#c4cad8", [0, 0.27, 0], 0.228, 0.036, undefined, 1.4).tube(N, [0, 0.39, 0], 0.215, 0.24, 0.23, undefined, 0.1);
    deux((s) => t.boule("#4a2f3a", [s * 0.06, 0.1, 0.215], [0.075, 0.032, 0.035], [0, 0, s * 0.35]));
    m.corps.bloc("#f0561c", [0, 0.13, 0.13], [0.19, 0.2, 0.05], 0.03).bloc("#ffc21e", [0, 0.09, 0.165], [0.07, 0.05, 0.02], 0.01);
    m.brasD.boule("#2b2a44", [-0.12, -0.135, 0.05], 0.075).bloc("#f08a1e", [-0.13, -0.13, 0.13], [0.05, 0.1, 0.08], 0.02).plaque("#c9d6e6", [[0, 0], [0.36, 0.02], [0.36, 0.07], [0, 0.13]], 0.012, [-0.13, -0.18, 0.16], [0, -PI / 2, 0]);
    m.brasG.boule("#2b2a44", [0.12, -0.135, 0.05], 0.075);
    return m;
  },
  "Scarecrow"() {
    const m = bonhomme({ haut: "#46308f", bas: "#c4341e", botte: "#c4341e", manche: "#8f2f1c", main: "#8f2f1c" }), t = m.tete, P = "#f5ad2b", V = "#7a22d8", G = "#a03420";
    t.boule("#e87a1c", [0, 0.17, 0], [0.2, 0.17, 0.19]); deux((s) => t.cone("#2a0f12", [s * 0.075, 0.18, 0.175], 0.04, 0.06, [0, 0, s * 0.5])); t.bloc("#2a0f12", [0, 0.09, 0.17], [0.16, 0.03, 0.04], 0.01);
    t.tube(P, [0, 0.29, 0], 0.355, 0.375, 0.05, undefined, 0.022).dome("#fbb536", [0, 0.31, 0], [0.205, 0.2, 0.205]).anneau(V, [0, 0.335, 0], 0.205, 0.03, undefined, 1.4);
    for (let i = 0; i < 20; i++) { const a = i * PI / 10; t.bloc("#e79a1c", [Math.sin(a) * 0.355, 0.268, Math.cos(a) * 0.355], [0.085, 0.045, 0.05], 0.012, [0, a, 0]); }
    t.bloc(V, [0.17, 0.35, -0.13], [0.1, 0.06, 0.09], 0.02, [0, 0.6, 0]).bloc(V, [0.24, 0.34, -0.17], [0.12, 0.05, 0.07], 0.02, [0, 0.3, -0.2]);
    m.corps.boule(BLANC, [0, 0.12, 0.15], [0.045, 0.045, 0.02]);
    deux((s) => { const b = m[s > 0 ? "brasG" : "brasD"] = new Morceau(); b.membre("#4a2a7a", [0, 0, 0], [s * 0.09, 0, 0], 0.055).membre(G, [s * 0.1, 0, 0], [s * 0.21, -0.01, 0.01], 0.062, 0.07); for (const k of [-1, 0, 1]) b.membre(G, [s * 0.22, -0.01, k * 0.035], [s * 0.255, -0.11, k * 0.055], 0.028, 0.022); });
    m.jambeG = new Morceau(); m.jambeD = new Morceau().tube("#c4341e", [0.075, -0.1, 0], 0.095, 0.075, 0.17, undefined, 0.03);
    return m;
  },
  "Herbalist"() {
    const P = "#a5502c", m = bonhomme({ haut: "#63b32a", bas: "#17703f", botte: "#12603a", manche: P, main: P }), t = m.tete, C = "#f7e4a0", V = "#7c2fb8";
    tete(t, P); oreilles(t, P); yeux(t, 0.17, 0.205, 0.085, C, 0.036);
    t.dome(C, [0, 0.25, 0], [0.235, 0.225, 0.235]).boule(C, [0, 0.2, -0.03], [0.235, 0.12, 0.215]).anneau(V, [0, 0.25, 0], 0.232, 0.032, undefined, 1.3).boule(C, [0, 0.13, -0.26], 0.09); deux((s) => t.feuille(V, [-0.24, 0.27 + s * 0.03, -0.09], [0.05, 0.035], [0, 0, s * 0.6]));
    m.corps.tube("#17703f", [0, 0.03, 0], 0.145, 0.185, 0.17, undefined, 0.05).boule("#6cc22e", [0, 0.24, 0.05], [0.15, 0.09, 0.12]);
    m.jambeG = new Morceau(); m.jambeD = new Morceau();
    m.brasD.anneau("#c02a78", [-0.09, -0.1, 0.03], 0.045, 0.025, [0, PI / 2, 0.5]).membre("#8a3522", [-0.14, -0.27, 0.08], [-0.14, 0.15, 0.09], 0.024, 0.03).cone("#8fdc2a", [-0.14, 0.24, 0.09], 0.06, 0.14).boule("#7ac91f", [-0.14, 0.19, 0.09], [0.062, 0.05, 0.062]).membre("#8a3522", [-0.17, 0.14, 0.09], [-0.2, 0.22, 0.09], 0.02).membre("#8a3522", [-0.11, 0.14, 0.09], [-0.08, 0.22, 0.09], 0.02);
    m.brasG.anneau("#c02a78", [0.09, -0.08, 0.03], 0.045, 0.025, [0, PI / 2, -0.5]).boule("#a8f0a0", [0.17, -0.08, 0.08], 0.06).tube("#d06a3a", [0.17, -0.015, 0.08], 0.02, 0.02, 0.04, undefined, 0.008);
    return m;
  },
  "Leafblower"() {
    const m = bonhomme({ haut: "#1f7d3a", bas: "#1b6a34", botte: "#7a2418", manche: "#1f7d3a", bras: 0.058 }), t = m.tete, C = "#ffe21c", V = "#8c2bb0";
    tete(t); oreilles(t, PEAU, 0.22, 0.245); yeux(t, 0.18, 0.205, 0.08, "#e8c21a");
    deux((s) => t.dome(C, [s * 0.07, 0.25, 0], [0.18, 0.225, 0.245], [0, 0, -s * 0.1])); t.boule("#c9b01e", [0, 0.17, -0.07], [0.23, 0.17, 0.18]).anneau(V, [0, 0.245, 0], 0.238, 0.032, undefined, 1.3);
    deux((s) => t.boule("#f2cf1e", [s * 0.065, 0.11, 0.215], [0.08, 0.035, 0.035], [0, 0, s * 0.3])); t.feuille("#1f9a34", [0.17, 0.33, 0.17], [0.06, 0.04], [0.3, 0.5, 0.4]);
    m.corps.boule(V, [0, 0.27, 0.02], [0.16, 0.06, 0.13]).plaque("#6c1490", [[-0.11, 0.28], [0.11, 0.28], [0.2, -0.04], [0.07, 0.0], [-0.02, -0.06], [-0.1, 0.0], [-0.2, -0.04]], 0.02, [0, 0.02, -0.17], [0.16, 0, 0]).boule("#ffc21e", [0, 0.1, 0.145], [0.04, 0.035, 0.02]);
    m.brasD.feuille("#5cc92c", [-0.14, -0.08, 0.17], [0.05, 0.13], [1.1, 0, 0.2]);
    return m;
  },
  "Mossy Elk"() {
    const m = { attaches: { corps: [0, 0.24, 0], tete: [0, 0.4, 0.17], brasG: [0.1, 0.22, 0.17], brasD: [-0.1, 0.22, 0.17], jambeG: [0.1, 0.22, -0.18], jambeD: [-0.1, 0.22, -0.18] }, quatre: true };
    for (const nom of Object.keys(m.attaches)) m[nom] = new Morceau();
    const V = "#158a3c", F = "#0f6b34", M = "#b06a2c", C = "#5fce35";
    m.corps.bloc(V, [0, 0.15, -0.02], [0.33, 0.3, 0.52], 0.09).bloc(C, [0, 0.3, 0.06], [0.36, 0.08, 0.3], 0.04).boule("#2f9c55", [0, 0.29, -0.13], [0.13, 0.05, 0.1]);
    m.corps.boule("#c22a50", [-0.05, 0.17, -0.28], 0.05).boule("#c22a50", [0.05, 0.17, -0.28], 0.05).boule("#c22a50", [0, 0.23, -0.28], 0.05).boule("#c22a50", [0, 0.12, -0.28], 0.05).boule("#ffc21e", [0, 0.17, -0.31], 0.032);
    const t = m.tete; t.membre(M, [0, -0.08, -0.06], [0, 0.12, 0.05], 0.09).bloc(V, [0, 0.2, 0.09], [0.26, 0.24, 0.24], 0.06).bloc(F, [0, 0.3, 0.1], [0.27, 0.08, 0.25], 0.03).bloc("#d18a3e", [0, 0.13, 0.25], [0.15, 0.15, 0.15], 0.045).boule("#7a3f1c", [0, 0.18, 0.33], [0.05, 0.03, 0.02]);
    deux((s) => { t.boule(NOIR, [s * 0.09, 0.22, 0.215], 0.022).membre(M, [s * 0.1, 0.3, 0.06], [s * 0.19, 0.42, 0.05], 0.04, 0.045).membre(M, [s * 0.19, 0.42, 0.05], [s * 0.2, 0.6, 0.06], 0.045, 0.05).tube(C, [s * 0.2, 0.65, 0.06], 0.062, 0.055, 0.08, undefined, 0.03).boule(C, [s * 0.18, 0.27, 0.03], [0.07, 0.03, 0.045]);
      for (const nom of s > 0 ? ["brasG", "jambeG"] : ["brasD", "jambeD"]) m[nom].membre(F, [0, 0, 0], [0, -0.12, 0], 0.072, 0.066).tube("#a8622a", [0, -0.18, 0.01], 0.066, 0.075, 0.08, undefined, 0.03); });
    return m;
  },
  "Forest Spirit"() {
    const m = bonhomme({ haut: "#dff0c8", bas: "#4fa82a", botte: "#3f8f22", manche: "#e6f2d4", main: "#e6f2d4", bras: 0.036, gros: 0.8 }), t = m.tete, V = "#74c92c";
    tete(t, "#eef4dc", 0.19, 0.19); deux((s) => t.boule("#1c6b46", [s * 0.075, 0.18, 0.17], [0.04, 0.035, 0.02])); t.bloc("#e0482a", [0, 0.1, 0.175], [0.06, 0.02, 0.02], 0.008);
    t.dome(V, [0, 0.21, -0.01], [0.26, 0.2, 0.25]);
    for (let i = 0; i < 6; i++) { const a = i * PI / 3 + PI / 6; t.boule(i % 2 ? V : "#66b826", [Math.sin(a) * 0.22, 0.2, Math.cos(a) * 0.22 - 0.01], [0.11, 0.035, 0.13], [0.75, a, 0]); }
    t.membre("#2c8f3a", [0, 0.4, 0], [0, 0.52, -0.02], 0.014); for (let i = 0; i < 5; i++) t.boule("#ec3a1c", [Math.sin(i * 1.257) * 0.055, 0.53, Math.cos(i * 1.257) * 0.055 - 0.02], [0.038, 0.022, 0.038]); t.boule("#ffc21e", [0, 0.545, -0.02], 0.028);
    return m;
  },
  "Hunter"() {
    const m = bonhomme({ haut: "#8c2a1e", bas: "#c4622a", botte: "#5a2418", manche: "#e07a24", main: "#f2a01e", bras: 0.062, gros: 1.1 }), t = m.tete, R = "#c0182c", C = "#f6f0de", F = "#cdd2dc";
    // Un renard au masque blanc, avec une cape rouge et une grosse arbalète bleue.
    t.bloc(C, [0, 0.27, -0.03], [0.4, 0.33, 0.34], 0.09).bloc("#d8d2c0", [0, 0.27, -0.2], [0.012, 0.28, 0.02], 0.004).bloc(C, [0, 0.42, 0.06], [0.27, 0.13, 0.2], 0.04).bloc(F, [0, 0.2, 0.17], [0.23, 0.17, 0.22], 0.05).boule(NOIR, [0, 0.24, 0.285], [0.045, 0.032, 0.02]).bloc("#dc6a26", [0, 0.09, 0.14], [0.3, 0.1, 0.2], 0.04);
    deux((s) => { t.boule(NOIR, [s * 0.1, 0.3, 0.165], 0.025).bloc(R, [s * 0.21, 0.26, 0.02], [0.06, 0.26, 0.17], 0.03).cone(R, [s * 0.2, 0.44, 0.02], 0.05, 0.12); m.corps.boule("#f2a01e", [s * 0.2, 0.17, -0.06], [0.07, 0.085, 0.07]); });
    m.corps.plaque(R, [[0, 0.26], [0.2, -0.03], [0.1, 0.0], [0, -0.05], [-0.1, 0.0], [-0.2, -0.03]], 0.03, [0, 0.08, -0.22], [0.3, 0, 0]);
    const B = "#5f78e0"; m.brasD.membre(B, [0.16, -0.12, 0.2], [0.35, -0.1, 0.12], 0.035, 0.028).membre(B, [0.16, -0.12, 0.2], [-0.06, -0.1, 0.12], 0.035, 0.028).membre("#e8dcc0", [0.35, -0.08, 0.12], [-0.06, -0.08, 0.12], 0.009).membre("#8a3a22", [0.15, -0.11, 0.0], [0.15, -0.1, 0.27], 0.035, 0.03);
    return m;
  },
  "Seedling"() {
    const m = bonhomme({ haut: "#a5503a", bas: "#8c4232", botte: "#a5614c", manche: "#a5614c", main: "#a5614c", bras: 0.036, gros: 0.75 }), t = m.tete, B = "#7a2f28", P = "#cf7a58";
    t.boule("#a5503a", [0, 0.13, 0], [0.2, 0.14, 0.2]); yeux(t, 0.11, 0.175, 0.075, "#5a1f1c", 0.028);
    t.boule(B, [0, 0.29, -0.01], [0.325, 0.23, 0.32]).boule("#8a3a32", [0.02, 0.53, -0.03], [0.115, 0.105, 0.115]);
    t.bloc(P, [-0.19, 0.36, 0.205], [0.17, 0.035, 0.03], 0.012, [-0.75, -0.7, 0.5]).bloc(P, [-0.2, 0.35, 0.21], [0.035, 0.17, 0.03], 0.012, [-0.75, -0.7, 0.5]).bloc(P, [0.2, 0.4, -0.17], [0.12, 0.09, 0.03], 0.02, [0.8, 0.8, 0.3]).bloc(P, [-0.2, 0.33, -0.23], [0.11, 0.1, 0.03], 0.02, [0.6, -0.7, 0.2]);
    m.brasD.membre("#3f9a2a", [-0.11, -0.13, 0.05], [-0.16, -0.09, 0.09], 0.01).feuille("#4fae2c", [-0.21, -0.05, 0.11], [0.09, 0.06], [0.3, 0, 0.5]);
    return m;
  },
  "Juggernut"() {
    const m = { attaches: { corps: [0, 0.16, 0], tete: [0, 0.3, 0], brasG: [0.36, 0.27, 0.02], brasD: [-0.36, 0.27, 0.02], jambeG: [0.14, 0.14, 0], jambeD: [-0.14, 0.14, 0] } };
    for (const nom of Object.keys(m.attaches)) m[nom] = new Morceau();
    const R = "#c23a20", F = "#a42c17", P = "#e0744a";
    m.corps.tube(F, [0, 0.2, 0], 0.4, 0.33, 0.4, undefined, 0.12).anneau("#93240f", [0, 0.31, 0], 0.385, 0.032).anneau("#b8351d", [0, 0.23, 0], 0.395, 0.03);
    m.tete.tube(R, [0, 0.17, -0.02], 0.36, 0.4, 0.3, undefined, 0.13).dome("#d2442a", [0, 0.24, -0.02], [0.345, 0.17, 0.33]).bloc("#8a200e", [0, 0.08, 0.37], [0.4, 0.075, 0.08], 0.03);
    deux((s) => { m.tete.boule("#ffd23a", [s * 0.09, 0.035, 0.385], [0.045, 0.026, 0.02]); m.tete.bloc("#ff9a52", [-0.16 + s * 0.02, 0.36, 0.2], [0.035, 0.12, 0.02], 0.008, [-0.9, 0, s * 0.8]);
      const b = m[s > 0 ? "brasG" : "brasD"]; b.membre(P, [0, 0, 0], [s * 0.13, -0.02, 0.04], 0.075, 0.09).boule(P, [s * 0.17, -0.08, 0.06], [0.095, 0.1, 0.095]); for (const k of [-1, 0, 1]) b.membre(P, [s * 0.18 + k * 0.03, -0.12, 0.1 - Math.abs(k) * 0.02], [s * 0.18 + k * 0.05, -0.18, 0.11 - Math.abs(k) * 0.03], 0.034, 0.028);
      m[s > 0 ? "jambeG" : "jambeD"].tube(P, [0, -0.07, 0.03], 0.1, 0.1, 0.14, undefined, 0.05); });
    return m;
  },
  "Assassin"() {
    const m = bonhomme({ haut: "#eadfe4", bas: "#cfc4d2", botte: "#23285a", manche: "#eadfe4", main: "#23285a", gros: 0.85, bras: 0.042 }), t = m.tete, C = "#f3dcd6", O = "#a35c3c", B = "#5e68d0";
    tete(t, "#c98a6c", 0.2, 0.2); t.bloc("#6b3424", [0, 0.16, 0.185], [0.28, 0.06, 0.05], 0.02); deux((s) => t.boule("#ffd23a", [s * 0.07, 0.16, 0.215], [0.032, 0.02, 0.012]));
    t.boule(C, [0, 0.29, -0.01], [0.235, 0.22, 0.235]).anneau("#e6c9c4", [0, 0.13, -0.05], 0.225, 0.062); oreilles(t, O, 0.24, 0.24);
    deux((s) => t.membre(O, [s * 0.065, 0.4, 0.15], [s * 0.085, 0.58, 0.2], 0.028, 0.02));
    // Ses deux lames.
    for (const [b, s] of [[m.brasD, -1], [m.brasG, 1]]) b.membre("#23285a", [s * 0.09, -0.16, -0.02], [s * 0.15, -0.11, 0.12], 0.024).plaque(B, [[0, -0.03], [0.17, -0.045], [0.28, 0.02], [0.15, 0.05], [0, 0.035]], 0.012, [s * 0.15, -0.11, 0.11], [0, -PI / 2 + s * 0.25, 0.1]).plaque(B, [[0, -0.025], [0.1, -0.035], [0.17, 0.01], [0.08, 0.035], [0, 0.03]], 0.012, [s * 0.1, -0.16, -0.03], [0, PI / 2, 0]);
    return m;
  },
  "Vagabond"() {
    const m = bonhomme({ haut: PEAU, bas: "#c22a5a", botte: "#4a3a8a", manche: PEAU, gros: 1.2, bras: 0.075 }), t = m.tete, H = "#2c2654", V = "#7d6ad8";
    tete(t, PEAU, 0.21, 0.225); oreilles(t); yeux(t, 0.21, 0.205, 0.08, H, 0.03); t.boule(H, [0, 0.12, 0.2], [0.12, 0.035, 0.04]);
    t.boule(H, [0, 0.32, -0.04], [0.29, 0.2, 0.27]).boule(H, [0.09, 0.47, 0.0], [0.14, 0.13, 0.15]).boule(H, [-0.11, 0.45, -0.02], [0.14, 0.12, 0.15]).boule("#241f7a", [0, 0.13, -0.18], [0.28, 0.21, 0.17]).cone(H, [0.05, 0.27, 0.19], 0.06, 0.15, [PI + 0.25, 0, 0]);
    deux((s) => { const b = m[s > 0 ? "brasG" : "brasD"]; b.anneau(V, [s * 0.09, -0.09, 0.03], 0.07, 0.036, [0.6, PI / 2, 0], 1).boule(PEAU, [s * 0.13, -0.15, 0.055], 0.095); });
    // Sa grosse boîte à piques, tenue par le bras qui frappe.
    const b = m.brasD; b.bloc("#6a57b8", [-0.33, -0.1, 0.06], [0.33, 0.3, 0.3], 0.05); for (const [x, y, z, r] of [[-0.33, 0.08, 0.06, [0, 0, 0]], [-0.53, -0.1, 0.06, [0, 0, PI / 2]], [-0.33, -0.1, 0.24, [PI / 2, 0, 0]], [-0.33, -0.1, -0.12, [-PI / 2, 0, 0]]]) b.cone("#e84a72", [x, y, z], 0.065, 0.08, r);
    return m;
  },
  "Frog Witch"() {
    const m = bonhomme({ haut: "#2f7a4a", bas: "#46a83a", botte: "#1f5a3a", manche: "#c8182e", main: "#e0223c" }), t = m.tete, R = "#ee2042";
    t.boule(R, [0, 0.2, 0], [0.3, 0.245, 0.27]).boule("#c9152e", [0, 0.12, 0.05], [0.285, 0.1, 0.235]); t.bloc("#7a0f20", [0, 0.155, 0.262], [0.34, 0.012, 0.02], 0.004);
    deux((s) => t.boule(R, [s * 0.115, 0.39, 0.07], [0.1, 0.1, 0.1]).boule("#4f8f5a", [s * 0.115, 0.36, 0.155], [0.07, 0.05, 0.03]).bloc("#17171d", [s * 0.12, 0.44, 0.13], [0.185, 0.075, 0.1], 0.036).boule("#8f1022", [s * 0.03, 0.24, 0.265], 0.012));
    t.boule("#7d8aa4", [0, 0.33, -0.24], [0.185, 0.165, 0.13]); deux((s) => t.bloc("#59627c", [0, 0.36, -0.365], [0.13, 0.026, 0.02], 0.008, [0.2, 0, s * 0.78]));
    m.corps.tube("#74cc2f", [0, 0.2, 0], 0.13, 0.2, 0.1, undefined, 0.03).tube("#2f7a4a", [0, 0.05, 0], 0.16, 0.18, 0.2, undefined, 0.05);
    const T = "#1f7f8c"; m.brasD.membre(T, [-0.13, -0.14, 0.07], [-0.2, -0.05, 0.12], 0.022).anneau(T, [-0.23, 0.0, 0.14], 0.055, 0.02, [0.3, 0.3, 0]).boule("#d8305a", [-0.27, 0.05, 0.15], 0.032);
    return m;
  },
  "Beekeeper"() {
    const m = bonhomme({ haut: "#e85a1a", bas: "#e85a1a", botte: "#6a4fc0", manche: "#6a4fc0", main: "#6a4fc0", bras: 0.06 }), t = m.tete, B = "#f3f5fb";
    tete(t, "#a5502c", 0.19, 0.21); oreilles(t, "#a5502c", 0.2, 0.245); yeux(t, 0.17, 0.19, 0.08, "#6b3018");
    t.boule(B, [0, 0.29, -0.02], [0.25, 0.22, 0.25]).tube("#e3e8f4", [0, 0.17, -0.06], 0.235, 0.27, 0.16, undefined, 0.04).boule("#a5502c", [0, 0.16, 0.13], [0.17, 0.1, 0.1]).bloc("#8f7ad0", [0.12, 0.42, 0.12], [0.05, 0.17, 0.02], 0.008, [-0.9, 0.5, 0]); yeux(t, 0.17, 0.215, 0.07, null, 0.028);
    for (let i = 0; i < 5; i++) t.boule("#f0601a", [-0.24 + Math.sin(i * 1.257) * 0.035, 0.27 + Math.cos(i * 1.257) * 0.035, 0.1], 0.03); m.corps.boule("#ffc21e", [0, 0.22, 0.12], [0.1, 0.05, 0.04]);
    // Son gros gant et sa plaque de miel.
    m.brasD.boule("#f29a1a", [-0.2, -0.05, 0.08], [0.125, 0.125, 0.12]).boule("#e08a12", [-0.12, -0.02, 0.11], 0.05); for (const k of [-1, 0, 1]) m.brasD.boule("#f29a1a", [-0.26, 0.03 + k * 0.01, 0.08 + k * 0.07], [0.05, 0.06, 0.042]);
    m.brasG.tube("#5a48a8", [0.18, -0.13, 0.13], 0.12, 0.12, 0.05, [PI / 2, 0, 0], 0.015).tube("#f28a1a", [0.18, -0.13, 0.16], 0.09, 0.09, 0.03, [PI / 2, 0, 0], 0.01).tube("#ffc21e", [0.18, -0.13, 0.177], 0.055, 0.055, 0.02, [PI / 2, 0, 0], 0.008);
    return m;
  },
  "Hexcaster"() {
    const P = "#8f6a5c", m = bonhomme({ haut: "#2b2a9c", bas: "#23227a", botte: "#1c1c66", manche: "#3a35b4", main: "#a58a90" }), t = m.tete, C = "#e6dafa", L = "#9c8ee6";
    t.boule("#f0e8f2", [0, 0.2, 0.02], [0.2, 0.22, 0.2]); t.boule(C, [0, 0.27, -0.02], [0.215, 0.27, 0.22]).tube(L, [0, 0.08, -0.05], 0.215, 0.245, 0.22, undefined, 0.07);
    for (const a of [-0.9, -0.45, 0, 0.45, 0.9]) t.boule(L, [Math.sin(a) * 0.213, 0.3, -Math.cos(a) * 0.218 - 0.02], [0.007, 0.19, 0.007]);
    t.boule("#f4eef6", [0, 0.17, 0.12], [0.17, 0.17, 0.12]).boule("#19b368", [0, 0.29, 0.21], [0.08, 0.075, 0.03]).boule(BLANC, [0, 0.29, 0.225], [0.03, 0.076, 0.02]); deux((s) => { t.boule(NOIR, [s * 0.085, 0.21, 0.215], [0.055, 0.02, 0.02], [0, 0, s * 0.35]).cone(P, [s * 0.27, 0.23, 0], 0.06, 0.17, [0, 0, -s * 1.35]).anneau("#e8a52a", [s * 0.25, 0.12, 0.01], 0.035, 0.018, [0, 0.4, 0]); });
    t.bloc("#5a4a52", [0, 0.11, 0.232], [0.15, 0.014, 0.014], 0.005);
    m.corps.cone("#2b2a9c", [0, 0.16, 0.04], 0.17, 0.26, [PI, 0, 0]);
    deux((s) => m[s > 0 ? "jambeG" : "jambeD"].boule("#8fe0b0", [0, -0.12, -0.03], [0.045, 0.02, 0.04]));
    return m;
  },
  "Lobber"() {
    const m = { attaches: { corps: [0, 0.1, 0], tete: [0, 0.12, 0], brasG: [0.17, 0.12, 0.1], brasD: [-0.17, 0.12, 0.1], jambeG: [0.1, 0.1, 0.04], jambeD: [-0.1, 0.1, 0.04] } };
    for (const nom of Object.keys(m.attaches)) m[nom] = new Morceau();
    const V = "#7fce2c", R = "#ee1a7c", F = "#8f0f52", t = m.tete;
    m.corps.boule(V, [0, 0.12, -0.02], [0.225, 0.17, 0.225]).cone("#a4e05a", [0, 0.06, -0.26], 0.05, 0.14, [-2, 0, 0]);
    // La grande gueule ouverte vers l'avant, l'œil sur le côté, et la grosse feuille rose sur le dos.
    t.boule("#92da3a", [0, 0.2, 0.05], [0.23, 0.17, 0.22]).boule("#3c0d1c", [0, 0.16, 0.18], [0.17, 0.09, 0.13]).boule("#8fd83a", [0, 0.07, 0.17], [0.185, 0.05, 0.14]);
    for (const [x, y] of [[-0.12, 0.2], [-0.04, 0.215], [0.05, 0.215], [0.13, 0.2]]) t.cone(BLANC, [x, y, 0.29 - Math.abs(x) * 0.4], 0.026, 0.06, [PI, 0, 0]);
    deux((s) => t.boule(BLANC, [s * 0.2, 0.25, 0.14], 0.065).boule("#d0206a", [s * 0.235, 0.255, 0.165], [0.04, 0.045, 0.04]));
    t.boule(R, [0.02, 0.36, -0.05], [0.3, 0.2, 0.28], [0.35, 0, 0]).boule(R, [0.0, 0.27, -0.21], [0.22, 0.19, 0.13], [0.3, 0, 0]).cone(R, [0.04, 0.42, 0.19], 0.13, 0.16, [1.1, 0, 0]);
    t.membre(F, [0.02, 0.36, -0.315], [0.02, 0.565, -0.06], 0.011).membre(F, [0.02, 0.565, -0.06], [0.03, 0.52, 0.12], 0.011); deux((s) => t.membre(F, [0.02, 0.5, -0.2], [0.02 + s * 0.13, 0.52, -0.09], 0.01).membre(F, [0.02, 0.56, -0.04], [0.02 + s * 0.13, 0.51, 0.06], 0.01));
    deux((s) => { m[s > 0 ? "brasG" : "brasD"].membre(V, [0, 0, 0], [s * 0.05, -0.08, 0.06], 0.036, 0.03); m[s > 0 ? "jambeG" : "jambeD"].boule("#6fb826", [0, -0.055, 0.02], [0.06, 0.045, 0.085]); });
    return m;
  },
  // Dans le jeu, le Root Wizard n'est encore qu'un bloc vert.
  "Root Wizard"() {
    const m = { attaches: { corps: [0, 0, 0] }, corps: new Morceau() };
    m.corps.bloc("#8a9012", [0, 0.75, 0], [0.76, 1.5, 0.76], 0.004);
    return m;
  },
  "Skeleton"() {
    const O = "#eceadf", m = bonhomme({ haut: O, bas: "#d8d4c4", botte: O, manche: O, main: O, gros: 0.62, bras: 0.028 }), t = m.tete;
    t.boule(O, [0, 0.22, 0], [0.21, 0.195, 0.205]).bloc(O, [0, 0.07, 0.06], [0.2, 0.1, 0.2], 0.04); deux((s) => t.boule("#1a1a20", [s * 0.08, 0.2, 0.175], [0.055, 0.06, 0.04])); t.boule("#1a1a20", [0, 0.125, 0.2], [0.018, 0.025, 0.02]);
    for (const y of [0.12, 0.18, 0.24]) m.corps.anneau("#c9c4b0", [0, y, 0], 0.085, 0.016);
    return m;
  },
  "Strawman"() {
    const P = "#f0bf48", m = bonhomme({ haut: "#e3a832", bas: "#d89a28", botte: "#c58a20", manche: P, main: P }), t = m.tete;
    t.boule(P, [0, 0.2, 0], [0.2, 0.19, 0.19]).tube("#d99a26", [0, 0.32, 0], 0.28, 0.3, 0.045, undefined, 0.02).dome("#efb53a", [0, 0.33, 0], [0.17, 0.17, 0.17]); deux((s) => t.boule(NOIR, [s * 0.07, 0.2, 0.175], 0.028)); m.corps.anneau("#a8322a", [0, 0.27, 0], 0.1, 0.03);
    return m;
  },
  // Une unité maudite (Hexcaster) devient une petite créature violette.
  "Maudit"() {
    const m = { attaches: { corps: [0, 0, 0] }, corps: new Morceau() }, V = "#8a35e0";
    m.corps.boule(V, [0, 0.24, 0], [0.27, 0.25, 0.27]).boule("#a55cf0", [0, 0.42, -0.02], [0.17, 0.12, 0.17]).anneau("#d9a5ff", [0, 0.03, 0], 0.4, 0.014);
    deux((s) => m.corps.boule(BLANC, [s * 0.09, 0.3, 0.23], [0.045, 0.055, 0.03]).boule(NOIR, [s * 0.09, 0.3, 0.255], [0.024, 0.032, 0.015]).cone("#5a1fa8", [s * 0.14, 0.53, 0], 0.045, 0.13, [0, 0, -s * 0.5]));
    return m;
  },
};

const prets = {};
// Le personnage prêt à dessiner : { attaches, parties: { corps, tete... } }. Fabriqué une seule fois.
export function modele(nom) {
  if (!prets[nom]) {
    const m = (MODELES[nom] || MODELES.Skeleton)(), parties = {};
    for (const p of Object.keys(m.attaches)) if (m[p].points.length) parties[p] = m[p].finir();
    prets[nom] = { attaches: m.attaches, quatre: Boolean(m.quatre), parties };
  }
  return prets[nom];
}
export const NOMS = Object.keys(MODELES);
