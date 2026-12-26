// Un plateau de jeu complet dans un cadre : l'arène au fond (en 3D, ou vue d'en haut en 2D), les cases à cliquer couchées au sol, et par-dessus
// une toile plate pour les barres de vie, les icônes, les nombres et les flèches.
// Toutes les pages s'en servent : le simulateur, « Jouer contre Kregg », les manches perdues et les matchs commentés.
import * as troisD from "./arene.js";
import * as deuxD from "./plat.js";

const POLICE = '"Lilita One", Verdana, sans-serif';
export const JAUNE = "#ffd04a", VERT = "#3dff8a";
// La couleur au sol de ce qu'une unité peut atteindre (voir portees.js).
const MARQUES = { portee: "#4f9dff", provoque: "#e0405a", racines: "#58b83a", bombe: "#ff8a28", miel: "#ffb21e", bouclier: "#e9f3ff", passage: "#26313d", arrivee: "#2f7ee0" };
export const marquesDe = (zones) => zones.flatMap((z) => z.cases.map(([x, y]) => ({ x, y, couleur: MARQUES[z.genre] || MARQUES.portee, alpha: z.genre === "portee" ? 0.5 : 0.8, vide: z.genre === "passage" })));

// ---- 2D ou 3D : un seul choix pour tout le site, gardé dans le navigateur. Le film, dans son cadre à lui, le suit aussi.
const plateaux = new Set();
let secours = false;                         // vrai quand l'appareil ne sait pas faire de 3D
function lireVue() { try { return localStorage.getItem("vue") === "2d" ? "2d" : "3d"; } catch { return "3d"; } }
let choisie = lireVue();
export const vueChoisie = () => (secours ? "2d" : choisie);
export function changerVue(vue) {
  choisie = vue;
  try { localStorage.setItem("vue", vue); } catch { /* tant pis : jusqu'à la fermeture de la page */ }
  suivreVue();
}
function suivreVue() { for (const f of plateaux) f(); }
window.addEventListener("storage", (e) => { if (e.key === "vue") { choisie = lireVue(); suivreVue(); } });
// Les deux petits boutons « 2D » et « 3D » à poser sur un plateau.
export function boutonsVue() {
  const boite = document.createElement("div"), boutons = ["2d", "3d"].map((vue) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = vue.toUpperCase(); b.onclick = () => changerVue(vue);
    boite.append(b);
    return [vue, b];
  });
  boite.className = "choix-vue"; boite.setAttribute("role", "group"); boite.setAttribute("aria-label", "Board view");
  const suivre = () => { for (const [vue, b] of boutons) { b.setAttribute("aria-pressed", String(vue === vueChoisie())); b.disabled = secours && vue === "3d"; b.title = b.disabled ? "This device can't show the 3D arena" : `${vue.toUpperCase()} view`; } };
  plateaux.add(suivre); suivre();
  return boite;
}

// cadre : l'élément qui contient la grille. grille : le tableau de 5 x 8 cases de 100 pixels.
// gear(cle), symbole(nom, n), effet(nom), visage(nom) : les adresses des images (visage : l'unité, pour la vue en 2D). redessiner : appelé quand une image arrive ou que la taille change.
export function creerPlateau(cadre, grille, { gear, symbole, effet = () => null, visage = () => null, redessiner }) {
  const dessus = document.createElement("canvas"), ctx = dessus.getContext("2d"), sols = {};
  dessus.className = "dessus"; dessus.setAttribute("aria-hidden", "true");
  grille.after(dessus);
  let V = troisD;                              // les calculs de la vue affichée : où tombe une case sur l'écran
  // Fabrique la vue demandée la première fois, et cache l'autre. Sans 3D sur cet appareil : la 2D.
  function montrerVue() {
    const vue = vueChoisie();
    if (!sols[vue]) {
      const sol = document.createElement("canvas");
      sol.className = "sol3d"; sol.setAttribute("aria-hidden", "true");
      try { sols[vue] = { sol, arene: (vue === "2d" ? deuxD.creerPlat : troisD.creerArene)(sol, { visage, enChargement: () => redessiner() }) }; }
      catch (erreur) { if (vue === "2d") throw erreur; console.warn(erreur); secours = true; suivreVue(); return montrerVue(); }
      cadre.insertBefore(sol, grille);
    }
    for (const v in sols) sols[v].sol.hidden = v !== vue;
    V = vue === "2d" ? deuxD : troisD;
    P.arene = sols[vue].arene; P.plat = vue === "2d";
  }
  const P = { arene: null, plat: false, ctx, L: 0, H: 0, fin: { TROPHEE, RUBAN }, calme: matchMedia("(prefers-reduced-motion: reduce)").matches };

  function taille() {
    const L = cadre.clientWidth, H = cadre.clientHeight, r = Math.min(2, window.devicePixelRatio || 1);
    if (!L || !H) return;                       // le cadre est caché
    Object.assign(P, { L, H });
    dessus.width = Math.round(L * r); dessus.height = Math.round(H * r);
    ctx.setTransform(r, 0, 0, r, 0, 0);
    P.arene.taille(L, H, r);
    grille.style.transform = V.poserAuSol(100, L, H);
    redessiner();
  }

  const images = {};
  P.photo = (src) => {
    if (!src) return null;
    if (!images[src]) { images[src] = new Image(); images[src].onload = () => redessiner(); images[src].src = src; }
    return images[src].complete && images[src].naturalWidth ? images[src] : null;
  };
  // Un point de l'arène sur la toile. x, y : en cases (le milieu de la première case est 0,5 ; 0,5), h : la hauteur.
  const ecran = P.ecran = (x, y, h = 0) => { const [a, b] = V.projeter(x, y, h); return [a * P.L, b * P.H]; };
  const largeur = P.largeur = (x, y) => ecran(x + 0.5, y)[0] - ecran(x - 0.5, y)[0];      // d'une case, à cet endroit
  // Le point du plateau sous la souris, en cases, ou null si elle est ailleurs.
  P.sous = (cx, cy) => { const r = cadre.getBoundingClientRect(); return cx > r.left && cx < r.right && cy > r.top && cy < r.bottom ? V.viser((cx - r.left) / r.width, (cy - r.top) / r.height) : null; };

  P.ecrire = (texte, x, y, px, couleur) => {
    ctx.font = `${px}px ${POLICE}`;
    ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.lineJoin = "round";
    ctx.lineWidth = px / 4.5; ctx.strokeStyle = "#0a0c10"; ctx.strokeText(texte, x, y);
    ctx.fillStyle = couleur; ctx.fillText(texte, x, y);
  };

  function etoile(x, y, r, couleur) {
    ctx.beginPath();
    for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2 - Math.PI / 2, b = a + Math.PI / 4; ctx.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r); ctx.lineTo(x + Math.cos(b) * r * 0.5, y + Math.sin(b) * r * 0.5); }
    ctx.closePath(); ctx.lineJoin = "round"; ctx.lineWidth = r * 0.28; ctx.strokeStyle = "#23272e"; ctx.stroke(); ctx.fillStyle = couleur; ctx.fill();
  }
  // La barre de vie du jeu : arrondie, graduée, l'étoile des améliorations à sa gauche et le Gear au-dessus de l'étoile.
  // a : l'unité. lieu : sa place, rendue par arene.dessiner. t : l'instant du combat, ou null. icones : les symboles T1, T2, T3 à ses pieds.
  P.barre = (a, lieu, { t = null, rouge = Boolean(a.camp), icones = true, effets = {} } = {}) => {
    const [cx, bas] = ecran(lieu.x, lieu.y, 0), C = largeur(lieu.x, lieu.y), cy = bas - (bas - ecran(lieu.x, lieu.y, lieu.h)[1]) * 0.8;
    const l = C * 0.74, h = Math.max(5, C * 0.135), bx = cx - l / 2 + C * 0.03, by = cy - C * (P.plat ? 0.6 : 0.93), plein = Math.max(a.pv_max, a.pv + a.bouclier);
    ctx.globalAlpha = (a.pale ? 0.6 : 1) * (t !== null && a.effets.invisible > t ? 0.55 : 1);
    if (a.mana_max) {
      ctx.fillStyle = "#12333c"; ctx.beginPath(); ctx.roundRect(bx - 1, by + h * 0.7, l + 2, h * 0.95, h * 0.3); ctx.fill();
      ctx.fillStyle = "#2fd8ee"; ctx.beginPath(); ctx.roundRect(bx + 1, by + h * 0.9, Math.max(0, (l - 2) * a.mana / a.mana_max), h * 0.58, h * 0.2); ctx.fill();
    }
    ctx.fillStyle = rouge ? "#5a0f14" : "#16440d"; ctx.beginPath(); ctx.roundRect(bx - 1.5, by - 1.5, l + 3, h + 3, h * 0.32); ctx.fill();
    const morceau = (x0, large, clair, fonce) => { if (large <= 0) return; ctx.fillStyle = fonce; ctx.beginPath(); ctx.roundRect(x0, by, large, h, h * 0.22); ctx.fill(); ctx.fillStyle = clair; ctx.beginPath(); ctx.roundRect(x0, by, large, h * 0.74, h * 0.2); ctx.fill(); };
    const touchee = t !== null && a.frappe > 0 && t - a.frappe < 100, vie = l * Math.max(0, a.pv) / plein;
    touchee ? morceau(bx, vie, "#ffffff", "#dfe6ea") : rouge ? morceau(bx, vie, "#ff2f2f", "#cf1418") : morceau(bx, vie, "#5fff00", "#36b81e");
    morceau(bx + vie, l * a.bouclier / plein, "#ffffff", "#c4d6e4");
    ctx.fillStyle = rouge ? "rgba(90,10,14,.6)" : "rgba(20,80,10,.6)";          // un trait tous les 10 PV
    for (let n = 10; n < plein; n += 10) ctx.fillRect(bx + l * n / plein - 0.75, by, 1.5, h * 0.4);
    const ex = bx - C * 0.13, ey = by + h * 0.55, r = C * 0.125;
    if (a.tiers.length > 1) etoile(ex + r * 0.5, ey - r * 0.35, r * 0.9, "#ffc021");
    etoile(ex, ey, r, ["#4b5058", "#5fa8ff", "#ffd23a"][Math.min(2, a.tiers.length)]);
    const g = a.gear && P.photo(gear(a.gear));
    if (g) { const c = C * 0.26; ctx.drawImage(g, ex - c / 2, ey - r - c * 0.95, c, c * g.naturalHeight / g.naturalWidth); }
    if (icones) a.tiers.forEach((n) => {                                        // T1 à gauche, T2 au milieu, T3 à droite
      const im = P.photo(symbole(a.nom, n)), c = C * 0.25, tx = cx + (n - 2) * C * 0.29, ty = cy + C * 0.36;
      ctx.fillStyle = "#0a0c10"; ctx.beginPath(); ctx.roundRect(tx - c / 2 - 1.5, ty - c / 2 - 1.5, c + 3, c + 3, 3); ctx.fill();
      if (im) ctx.drawImage(im, tx - c / 2, ty - c / 2, c, c); else P.ecrire("T" + n, tx, ty, C * 0.17, JAUNE);
    });
    if (t !== null) {
      const c = C * 0.24;
      [...new Set(Object.keys(a.effets).filter((n) => a.effets[n] > t).map((n) => effets[n]))].forEach((n, i) => { const im = P.photo(effet(n)); if (im) ctx.drawImage(im, bx + l + C * 0.03, by - c * 0.25 + i * c * 0.95, c, c); });
    }
    ctx.globalAlpha = 1;
  };

  // Une flèche posée au sol, d'une case à une autre. arret : la distance à laquelle elle s'arrête avant le milieu de la case.
  P.fleche = (x0, y0, x1, y1, couleur, arret = 0) => {
    const n = Math.hypot(x1 - x0, y1 - y0) || 1, ux = (x1 - x0) / n, uy = (y1 - y0) / n, f = 0.15;
    const bx = x1 + 0.5 - ux * arret, by = y1 + 0.5 - uy * arret, trace = (points) => { ctx.beginPath(); points.forEach(([x, y]) => ctx.lineTo(...ecran(x, y, 0.02))); };
    ctx.save(); ctx.strokeStyle = ctx.fillStyle = couleur; ctx.lineWidth = 3; ctx.setLineDash([7, 5]);
    trace([[x0 + 0.5, y0 + 0.5], [bx - ux * f, by - uy * f]]); ctx.stroke(); ctx.setLineDash([]);
    trace([[bx + ux * f, by + uy * f], [bx - ux * f - uy * f, by - uy * f + ux * f], [bx - ux * f + uy * f, by - uy * f - ux * f]]); ctx.closePath(); ctx.fill(); ctx.restore();
  };
  // Une petite image encadrée, posée à un endroit du plateau.
  P.vignette = (src, x, y, part) => {
    const im = P.photo(src), [cx, cy] = ecran(x, y), g = largeur(x, y) * part;
    ctx.fillStyle = "#14181f"; ctx.fillRect(cx - g / 2, cy - g / 2, g, g); ctx.strokeStyle = JAUNE; ctx.lineWidth = 2; ctx.strokeRect(cx - g / 2, cy - g / 2, g, g);
    if (im) ctx.drawImage(im, cx - g / 2 + 1, cy - g / 2 + 1, g - 2, g - 2);
  };

  // Les unités en place, avant un combat. plats : ce qui se dessine par-dessus, une fois l'arène peinte.
  P.placement = ({ terrain, unites, marques = [], plats = [], icones = true }, maintenant) => {
    for (const a of unites) { a.gearImage = a.gear ? gear(a.gear) : null; a.effets ??= {}; }
    ctx.clearRect(0, 0, P.L, P.H);
    const lieux = P.arene.dessiner({ terrain, unites, marques }, 0, maintenant);
    [...unites].sort((a, b) => a.y - b.y).forEach((a) => P.barre(a, lieux.get(a.cle), { icones }));
    plats.forEach((f) => f());
  };

  // Fait vivre le plateau : 30 images par seconde, et rien quand il n'est pas à l'écran ou que l'appareil demande moins d'animations.
  P.vivre = (image, occupe = () => false) => {
    if (P.calme) return;
    let derniere = 0, vu = true;
    new IntersectionObserver((l) => { vu = l[l.length - 1].isIntersecting; }).observe(cadre);
    requestAnimationFrame(function battre(maintenant) {
      if (cadre.isConnected) requestAnimationFrame(battre); else return;
      if (!vu || occupe() || maintenant - derniere < 32) return;
      derniere = maintenant;
      image(maintenant);
    });
  };

  montrerVue();
  plateaux.add(() => { if (cadre.isConnected) { montrerVue(); taille(); } });
  new ResizeObserver(taille).observe(cadre);
  if (document.fonts) document.fonts.load(`20px ${POLICE}`).then(() => redessiner());
  P.taille = taille;
  return P;
}

// Le début d'une manche, comme dans le jeu : le rideau rond s'ouvre, puis une carte noire « Round N » arrive, se retourne, et retombe.
export function annoncerManche(cadre, n) {
  cadre.querySelector(".voile")?.remove();
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const voile = document.createElement("div"), rideau = document.createElement("i"), carte = document.createElement("b"), dos = document.createElement("span"), face = document.createElement("span");
  voile.className = "voile"; voile.setAttribute("aria-hidden", "true"); rideau.className = "rideau"; carte.className = "carte-manche";
  dos.className = "dos"; face.textContent = "Round " + n;
  carte.append(dos, face); voile.append(rideau, carte); cadre.append(voile);
  carte.addEventListener("animationend", (e) => { if (e.target === carte) voile.remove(); });
}

// La fin d'un match : le trophée et le ruban jaune, dessinés ici d'après les films.
const image = (l, h, dessin) => { const i = new Image(); i.src = "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${l}" height="${h}" viewBox="0 0 ${l} ${h}">${dessin}</svg>`); return i; };
export const TROPHEE = image(240, 260, `<g fill="none" stroke="#c98a06" stroke-width="18"><path d="M58 42H22c0 52 18 74 52 80M182 42h36c0 52-18 74-52 80"/></g>
  <path d="M50 18h140c4 78-18 128-54 140v34h-32v-34C68 146 46 96 50 18z" fill="#f2b51d"/><path d="M50 18h44c-2 70 6 118 24 140h-14C68 146 46 96 50 18z" fill="#ffd95a"/>
  <ellipse cx="120" cy="18" rx="76" ry="13" fill="#ffe27a"/><ellipse cx="120" cy="19" rx="60" ry="8" fill="#b57804"/><path d="M84 190h72l10 18H74z" fill="#e0a010"/><path d="M66 206h108l10 44H56z" fill="#8d3b1a"/><path d="M66 206h108l3 12H63z" fill="#b5532a"/>`);
export const RUBAN = image(640, 170, `<path d="M4 58h110v96H4l34-48zM636 58H526v96h110l-34-48z" fill="#d08a1c"/><path d="M62 130l52 24v-24zM578 130l-52 24v-24z" fill="#96600c"/><path d="M62 14h516v116H62z" fill="#f7b63c"/><path d="M62 14h516v12H62z" fill="#ffcf6e"/>`);
// Sur une page : tout reste affiché jusqu'au match suivant (retirerFin). coeurs : ceux qui te restent.
export const retirerFin = (cadre) => cadre.querySelector(".fin-match")?.remove();
export function annoncerFin(cadre, texte, coeurs) {
  retirerFin(cadre);
  const boite = document.createElement("div"), ruban = document.createElement("div"), mot = document.createElement("b"), rang = document.createElement("div"), trophee = TROPHEE.cloneNode();
  boite.className = "fin-match"; ruban.className = "ruban"; mot.textContent = texte; rang.className = "coeurs-fin"; trophee.alt = "";
  ruban.style.backgroundImage = `url("${RUBAN.src}")`;
  rang.append(...[0, 1, 2].map((i) => { const c = document.createElement("i"); c.className = i < coeurs ? "" : "brise"; c.textContent = "♥"; return c; }));
  ruban.append(mot); boite.append(trophee, ruban, rang); cadre.append(boite);
}

// Le plateau tout simple des autres pages : on lui dit ce qu'il y a dessus, il anime seul ce qui a changé depuis la dernière fois.
export function creerScene(cadre, grille, images) {
  let vue = null, connues = new Map();
  const dessiner = () => { if (vue && P.L) P.placement(vue, performance.now()); };
  const P = creerPlateau(cadre, grille, { ...images, redessiner: () => dessiner?.() });
  P.vivre(dessiner);
  // neuf : tout a changé (autre match), donc rien ne tombe du ciel.
  P.montrer = (nouvelle, neuf = false) => {
    const maintenant = performance.now(), avant = connues, premiere = !vue || neuf;
    connues = new Map();
    for (const a of nouvelle.unites) {
      a.cle ??= a.camp + a.nom;
      const b = avant.get(a.cle), c = { x: a.x, y: a.y, quoi: a.tiers.join() + a.gear, pose: b?.pose, change: b?.change };
      if (!premiere && !P.calme && !a.pale) {
        if (!b || b.x !== a.x || b.y !== a.y) c.pose = maintenant;
        else if (b.quoi !== c.quoi) c.change = maintenant;
      }
      Object.assign(a, { pose: c.pose, change: c.change });
      if (!a.pale) connues.set(a.cle, c);
    }
    vue = nouvelle;
    P.L ? dessiner() : P.taille();
  };
  return P;
}
