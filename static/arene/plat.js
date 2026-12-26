// L'arène vue d'en haut, en 2D : mêmes ordres et mêmes réponses que celle en 3D (arene.js), sans carte graphique.
// Les unités sont leurs images du jeu, posées sur un pion à la couleur de leur camp.
import { TIRS, GENRES, COULEURS_ZONES } from "./arene.js";

const CASES = 8.7, MARGE = 0.45;             // la hauteur du cadre, en cases, et la place gardée au-dessus de la première ligne
const RAPPORT = 3 / 4;                       // largeur / hauteur du cadre
const entre = (p) => Math.max(0, Math.min(1, p)), doux = (p) => p * p * (3 - 2 * p), melange = (a, b, p) => a + (b - a) * p;

// Où se voit un point du plateau, en parts du cadre. h : la hauteur, dessinée comme un petit décalage vers le haut.
const GAUCHE = (CASES * RAPPORT - 5) / 2;
export const projeter = (x, y, h = 0) => [(x + GAUCHE) / (CASES * RAPPORT), (y + MARGE - h * 0.55) / CASES];
export const viser = (px, py) => [px * CASES * RAPPORT - GAUCHE, py * CASES - MARGE];
export function poserAuSol(cote, large, haut) {
  const [x, y] = projeter(0, 0), taille = haut / CASES / cote;
  return `translate(${x * large}px, ${y * haut}px) scale(${taille})`;
}

// Le dessin d'un terrain : le même que dans le Wiki (icones.svg, dans chaque page).
const terrains = {};
function terrainEnImage(lettre, pret) {
  if (terrains[lettre]) return terrains[lettre].complete ? terrains[lettre] : null;
  const s = document.getElementById("t-" + lettre);
  if (!s) return null;
  const i = terrains[lettre] = new Image();
  i.onload = pret;
  i.src = "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="${s.getAttribute("viewBox")}">${s.innerHTML}</svg>`);
  return null;
}

export function creerPlat(toile, { visage = () => null, enChargement = () => {} } = {}) {
  const c = toile.getContext("2d"), photos = {};
  let L = 0, H = 0, C = 0;                   // la taille du cadre, et celle d'une case
  const ou = (x, y, h = 0) => { const [a, b] = projeter(x, y, h); return [a * L, b * H]; };
  const photo = (src) => {
    if (!src) return null;
    if (!photos[src]) { photos[src] = new Image(); photos[src].onload = enChargement; photos[src].src = src; }
    return photos[src].complete && photos[src].naturalWidth ? photos[src] : null;
  };
  const carre = (x, y, part, rayon) => { const [a, b] = ou(x + 0.5, y + 0.5), t = C * part; c.beginPath(); c.roundRect(a - t / 2, b - t / 2, t, t, C * rayon); };
  const rond = (a, b, r) => { c.beginPath(); c.arc(a, b, Math.max(0, r), 0, 7); };

  function sol(lettres, touche, t) {
    c.fillStyle = "#4c8f63"; c.fillRect(0, 0, L, H);
    const [x0, y0] = ou(0, 0);
    c.fillStyle = "#3a7650"; c.beginPath(); c.roundRect(x0 - C * 0.12, y0 - C * 0.12, C * 5.24, C * 8.24, C * 0.2); c.fill();
    for (let y = 0; y < 8; y++) for (let x = 0; x < 5; x++) {
      const lettre = lettres[y][x], [a, b] = ou(x, y);
      c.fillStyle = (x + y) % 2 ? "#a9c6cc" : "#bcd6db"; c.fillRect(a, b, C + 0.6, C + 0.6);
      if (lettre === ".") continue;
      const im = terrainEnImage(lettre, enChargement), p = (t - (touche?.[x + "," + y] ?? -9999)) / 260, tremble = p >= 0 && p < 1 ? Math.sin(t / 16) * C * 0.05 * (1 - p) : 0;
      const bord = lettre === "E" ? 0 : C * 0.06;
      if (im) c.drawImage(im, a + bord + tremble, b + bord, C - bord * 2 + 0.6, C - bord * 2 + 0.6);
    }
    // La coupure entre les deux camps.
    const [g, m] = ou(0, 4);
    c.fillStyle = "rgba(20,30,40,.55)"; c.fillRect(g, m - 1.5, C * 5, 3);
  }

  // La place d'une unité à l'instant t (les mêmes déplacements qu'en 3D).
  function situer(a, t) {
    let { x, y } = a, h = 0;
    if (a.t0 >= 0 && t < a.t0 + a.d0) {
      const d = a.saut === "saut" ? Math.min(400, a.d0) : a.d0, p = entre((t - (a.t0 + a.d0 - d)) / d), q = a.saut === "teleporte" ? 1 : a.saut === "recule" ? 1 - (1 - p) * (1 - p) : p;
      x = melange(a.x0, a.x, q); y = melange(a.y0, a.y, q);
      if (a.saut === "saut") h = Math.sin(p * Math.PI) * 0.3;
    }
    return { x, y, h };
  }

  function unite(a, t, combat, repos) {
    let { x, y, h } = situer(a, t), taille = 1, tourne = 0, blanc = 0, alpha = a.pale ? 0.5 : 1;
    if (combat) {
      if (a.attaque) {                       // un petit recul, puis un coup vers la cible
        const q = (t - a.attaque.t) / Math.max(1, a.attaque.elan), dx = a.attaque.x - a.x, dy = a.attaque.y - a.y, n = Math.hypot(dx, dy) || 1, fin = entre((t - a.attaque.t - a.attaque.elan) / 260);
        const force = fin < 1 ? -0.08 * doux(entre(q / 0.72)) * (1 - entre((q - 0.72) / 0.28)) + (n < 1.6 ? 0.3 : 0.08) * entre((q - 0.72) / 0.28) * (1 - doux(fin)) : 0;
        x += dx / n * force; y += dy / n * force;
      }
      if (a.saut === "roule" && t < a.t0 + a.d0 && a.t0 >= 0) tourne = (t - a.t0) / 90;
      if (a.charge && t < a.charge.t + a.charge.d) taille = 1.06 + 0.05 * Math.sin(t / 30);
      if (a.ne >= 0 && t - a.ne < 300) taille = 0.2 + 0.8 * (t - a.ne) / 300;
      if (a.frappe > 0 && t - a.frappe < 180) blanc = 0.8 * (1 - (t - a.frappe) / 180);
      if (a.effets.invisible > t) alpha = 0.4;
      if (a.mort !== null) {
        const p = (t - a.mort) / 500, [dx, dy] = a.envol || [0, a.camp ? -1 : 1];
        if (p >= 1) return null;
        x += dx * p * 1.5; y += dy * p * 1.5; tourne = p * 5; taille = 1 - p * 0.6; alpha = 1 - p;
      }
    } else if (a.pose !== undefined && repos - a.pose < 420) {
      const p = (repos - a.pose) / 200;
      if (p < 1) { h += (1 - p * p) * 1.6; taille = 1 + (1 - p) * 0.35; } else taille = 1 - 0.12 * Math.sin(entre((p - 1) / 1.1) * Math.PI);
    } else if (a.change !== undefined && repos - a.change < 600) { const p = (repos - a.change) / 600; blanc = 0.6 * (1 - p); taille = 1 + 0.16 * Math.sin(p * Math.PI); }
    if (a.porte) { h += 0.3; taille *= 1.08; }

    const [cx, cy] = ou(x + 0.5, y + 0.5, h), [ox, oy] = ou(x + 0.5, y + 0.5), r = C * 0.43 * taille;
    c.globalAlpha = 0.28 * alpha; c.fillStyle = "#0b1a20"; c.beginPath(); c.ellipse(ox, oy + r * 0.82, r * 0.9, r * 0.32, 0, 0, 7); c.fill();
    c.globalAlpha = alpha;
    c.save(); c.translate(cx, cy); c.rotate(tourne);
    rond(0, 0, r); c.fillStyle = a.camp ? "#a82f45" : "#2f6fb8"; c.fill();
    c.lineWidth = Math.max(2, C * 0.045); c.strokeStyle = a.camp ? "#ff8b9d" : "#9fd0ff"; c.stroke();
    const maudit = combat && a.effets.maudit > t, im = maudit ? null : photo(visage(a.nom)), g = r * 1.72;
    if (im) { const k = Math.min(g / im.naturalWidth, g / im.naturalHeight); c.drawImage(im, -im.naturalWidth * k / 2, -im.naturalHeight * k / 2, im.naturalWidth * k, im.naturalHeight * k); }
    else { c.fillStyle = "#fff"; c.font = `${r * 0.95}px "Lilita One", Verdana, sans-serif`; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(maudit ? "HEX" : a.nom.split(" ").map((m) => m[0]).join(""), 0, r * 0.05); }
    if (blanc) { c.globalAlpha = alpha * blanc; rond(0, 0, r); c.fillStyle = "#fff"; c.fill(); }
    c.restore(); c.globalAlpha = 1;

    if (combat && a.mort === null) {         // les états : un anneau de couleur
      const E = a.effets, anneau = (couleur, k = 1.1) => { rond(cx, cy, r * k); c.strokeStyle = couleur; c.lineWidth = C * 0.05; c.stroke(); };
      if (E.defense > t || a.bouclier > 0) anneau("#e6f6ff");
      if (E.enracine > t) anneau("#6abf3a", 1.18);
      if (E.brulure > t) anneau("#ff7a2e", 1.18);
      if (E.inarretable > t || E.degats > t) anneau("#ffd23a", 1.24);
      if (E.etourdi > t) for (let i = 0; i < 3; i++) { const k = t / 170 + i * 2.1; rond(cx + Math.cos(k) * r * 0.7, cy - r * 0.85 + Math.sin(k) * r * 0.2, C * 0.05); c.fillStyle = "#ffd92e"; c.fill(); }
    }
    return { x: x + 0.5, y: y + 0.5, h, angle: 0 };
  }

  function tir(s, t) {
    const p = (t - s.q) / s.d, [couleur, r, traine] = (["tir", "cloche", "soin"].includes(s.genre) ? TIRS[s.nom] : null) || GENRES[s.genre] || GENRES.tir;
    const place = (q) => ou(melange(s.x0, s.x1, q) + 0.5, melange(s.y0, s.y1, q) + 0.5, s.genre === "cloche" ? Math.sin(q * Math.PI) * 2.2 : 0);
    if (p > 1) { const k = (t - s.q - s.d) / 260; c.globalAlpha = 1 - k; rond(...place(1), C * (0.12 + 0.3 * k)); c.strokeStyle = traine; c.lineWidth = C * 0.05; c.stroke(); c.globalAlpha = 1; return; }
    c.strokeStyle = traine; c.lineCap = "round"; c.lineWidth = C * r * 1.5; c.globalAlpha = 0.55;
    c.beginPath(); c.moveTo(...place(Math.max(0, p - 0.2))); c.lineTo(...place(p)); c.stroke();
    c.globalAlpha = 1; rond(...place(p), C * Math.max(0.07, r)); c.fillStyle = couleur; c.fill(); c.lineWidth = 1.5; c.strokeStyle = "rgba(10,20,30,.6)"; c.stroke();
  }

  function zone(z, t) {
    const p = (t - z.q) / z.d;
    if (p < 0 || p > 1) return;
    c.globalAlpha = 0.75 * (1 - p) ** 0.7; c.fillStyle = COULEURS_ZONES[z.genre] || "#fff";
    for (const [x, y] of z.cases) { carre(x, y, 0.94 * Math.min(1, 0.6 + p * 4), 0.12); c.fill(); }
    c.globalAlpha = 1;
  }

  // vue, t, repos : comme dans arene.js. Rend la place de chaque unité, pour les barres de vie.
  function dessiner(vue, t, repos) {
    const lieux = new Map();
    if (!C) return lieux;
    sol(vue.terrain, vue.touche, t);
    for (const m of vue.marques || []) {
      c.globalAlpha = Math.min(1, (m.alpha ?? 0.6) * (m.vide ? 1 : 0.8)); carre(m.x, m.y, 0.9, 0.12);
      if (m.vide) { c.strokeStyle = m.couleur; c.lineWidth = C * 0.07; c.stroke(); } else { c.fillStyle = m.couleur; c.fill(); }
      c.globalAlpha = 1;
    }
    for (const m of vue.miels || []) if (m.fin > t) { c.globalAlpha = Math.min(1, (m.fin - t) / 400) * 0.75; c.fillStyle = "#ffb52a"; for (const [x, y] of m.cases) { carre(x, y, 0.96, 0.14); c.fill(); } c.globalAlpha = 1; }
    for (const z of vue.zones || []) zone(z, t);
    for (const a of [...vue.unites].sort((a, b) => Boolean(a.porte) - Boolean(b.porte) || a.y - b.y)) { const lieu = unite(a, t, vue.combat, repos); if (lieu) lieux.set(a.cle, lieu); }
    for (const s of vue.tirs || []) if (t >= s.q && t < s.q + s.d + 260) tir(s, t);
    for (const k of vue.casses || []) { const p = (t - k.q) / 500; if (p >= 0 && p < 1) { const [a, b] = ou(k.x + 0.5, k.y + 0.5); c.globalAlpha = 1 - p; c.fillStyle = k.couleur; for (let i = 0; i < 8; i++) { rond(a + Math.cos(i * 0.785) * C * p * 0.8, b + Math.sin(i * 0.785) * C * p * 0.8, C * 0.08 * (1 - p)); c.fill(); } c.globalAlpha = 1; } }
    return lieux;
  }
  function taille(l, h, finesse = 1) {
    [L, H, C] = [l, h, h / CASES];
    toile.width = Math.round(l * finesse); toile.height = Math.round(h * finesse);
    c.setTransform(finesse, 0, 0, finesse, 0, 0);
  }
  return { dessiner, taille };
}
