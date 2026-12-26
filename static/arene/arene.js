// L'arène en 3D : elle dessine l'état qu'on lui donne, à l'instant qu'on lui donne. Elle ne décide rien.
// C'est le même dessin à chaque fois pour le même instant : on peut donc reculer, mettre en pause ou ralentir le combat.
import * as T from "./three.min.js";
import { auSol, clairiere, dalles, obstacle } from "./decor.js";
import { modele } from "./personnages.js";

const PI = Math.PI;
const SOLEIL = new T.Vector3(0.42, 1, -0.55).normalize();
const entre = (p) => Math.max(0, Math.min(1, p));
const doux = (p) => p * p * (3 - 2 * p);
const melange = (a, b, p) => a + (b - a) * p;
const hasard = (n) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };   // toujours pareil pour le même n

// ---------------------------------------------------------------- La caméra du jeu (mesurée sur ses images : 1 pixel d'écart)
const LARGE = 720, HAUT = 960, DEBUT = 215;       // le morceau de l'écran du jeu que montre le cadre
export const FORMAT = LARGE / HAUT;
const camera = new T.PerspectiveCamera(17.46, 720 / 1600, 10, 90);
camera.position.set(0, 33.5, 24.8);
camera.rotation.x = -54.43 * PI / 180;
camera.setViewOffset(720, 1600, 0, DEBUT, LARGE, HAUT);
camera.updateMatrixWorld(); camera.updateProjectionMatrix();
const point = new T.Vector3();
// Où se voit un point du plateau, en parts du cadre (0 à 1). x, y en cases (le milieu de a4 est 0,5 ; 7,5), h : la hauteur.
export function projeter(x, y, h = 0) {
  point.set(x - 2.5, h, y - 4).project(camera);
  return [(point.x + 1) / 2, (1 - point.y) / 2];
}
// La case sous un point du cadre, avec ses décimales.
export function viser(px, py) {
  point.set(px * 2 - 1, 1 - py * 2, 0.5).unproject(camera).sub(camera.position);
  const k = -camera.position.y / point.y;
  return [camera.position.x + point.x * k + 2.5, camera.position.z + point.z * k + 4];
}

// ---------------------------------------------------------------- Les matières
// Les personnages ont leur propre lumière, douce, pour rester lisibles de tous les côtés. teinte : la couleur d'un coup, d'un soin...
const versVue = SOLEIL.clone().transformDirection(camera.matrixWorldInverse);
function matierePerso(instances = false) {
  const m = new T.MeshLambertMaterial({ vertexColors: !instances });
  m.userData.teinte = { value: { x: 1, y: 1, z: 1, w: 0, set(x, y, z, w) { Object.assign(this, { x, y, z, w }); } } };
  m.onBeforeCompile = (s) => {
    s.uniforms.teinte = m.userData.teinte; s.uniforms.versSoleil = { value: versVue };
    s.fragmentShader = "uniform vec4 teinte; uniform vec3 versSoleil;\n" + s.fragmentShader.replace("#include <opaque_fragment>", `
      float jour = dot(normal, versSoleil) * 0.5 + 0.5;
      vec3 ombre = vec3(0.42, 0.44, 0.58);
      outgoingLight = diffuseColor.rgb * mix(ombre, vec3(1.12, 1.08, 1.02), smoothstep(0.2, 0.86, jour));
      outgoingLight = mix(outgoingLight, teinte.rgb, teinte.a);
      #include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => "perso" + instances;
  return m;
}
const pinceau = (l, h, dessiner) => { const c = document.createElement("canvas"); c.width = l; c.height = h; dessiner(c.getContext("2d")); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; return t; };
const plate = (map, options = {}) => new T.MeshBasicMaterial({ map, transparent: true, depthWrite: false, ...options });

// ---------------------------------------------------------------- Les gestes
const GESTES = { Juggernut: "deux", "Mossy Elk": "tete", Lobber: "tete", Scarecrow: "tourne", Assassin: "deux", Archer: "tir", Slinger: "tir", "Dart Thrower": "tir", Leafblower: "tir",
  Hunter: "tir", Herbalist: "sort", Hexcaster: "sort", "Frog Witch": "sort", "Forest Spirit": "sort", "Root Wizard": "sort", "Garden Gnome": "deux", Bucketeer: "frappe" };
const PETITS = { Seedling: 0.95, "Forest Spirit": 0.95, Skeleton: 0.85, Strawman: 0.9 };
export const TIRS = {        // la boule, sa taille, sa traînée
  Slinger: ["#8f9ab8", 0.075, "#ffffff", 0.9], "Frog Witch": ["#ff8a1e", 0.13, "#ffb84a", 1.1], "Dart Thrower": ["#8d63ff", 0.06, "#b79bff", 1.4], Archer: ["#ffffff", 0.05, "#e8ffe0", 1.6], Lobber: ["#ffffff", 0.14, "#b9a5f2", 2.0],
  Hexcaster: ["#8a35e0", 0.13, "#c08aff", 1.2], Herbalist: ["#a8f0a0", 0.12, "#7dff7a", 1.0], Leafblower: ["#6fd034", 0.1, "#a8ee6a", 1.5], Beekeeper: ["#ffb21e", 0.12, "#ffd86a", 1.0], "Root Wizard": ["#7a5a2c", 0.12, "#9ad04a", 1.0], "Forest Spirit": ["#9af06a", 0.1, "#c8ffa0", 1.0] };
export const GENRES = { feuille: ["#6fd034", 0.11, "#a8ee6a", 1.6], soin: ["#8dff7a", 0.11, "#c8ffb8", 1.2], malediction: ["#8a35e0", 0.15, "#c08aff", 1.4], chapeau: ["#e8201a", 0.2, "#ffffff", 0.8], cloche: ["#ffffff", 0.14, "#b9a5f2", 2.2], fleche: ["#ffffff", 0.05, "#d9ffd0", 1.8], tir: ["#ffffff", 0.08, "#fff3c4", 1.2] };
export const COULEURS_ZONES = { taunt: "#e0405a", bombe: "#ff8a28", explosion: "#ff7a1e", racines: "#6abf3a", secousse: "#ffd04a", trou: "#7a3ad0", miel: "#ffb21e" };

export function creerArene(toile, { enChargement = () => {} } = {}) {
  const rendu = new T.WebGLRenderer({ canvas: toile, antialias: true, powerPreference: "low-power" });
  rendu.outputColorSpace = T.SRGBColorSpace; rendu.toneMapping = T.NoToneMapping;
  rendu.shadowMap.enabled = true; rendu.shadowMap.type = T.PCFSoftShadowMap;
  rendu.setClearColor("#3f7f58");
  const scene = new T.Scene();
  // À l'ombre, les dalles du jeu virent au bleu : c'est la lumière du ciel.
  const ciel = new T.AmbientLight(new T.Color().setRGB(0.2, 0.27, 0.38), PI), soleil = new T.DirectionalLight(new T.Color().setRGB(0.8, 0.73, 0.62), PI / SOLEIL.y);
  soleil.position.copy(SOLEIL).multiplyScalar(20); soleil.castShadow = true;
  soleil.shadow.mapSize.set(2048, 2048); soleil.shadow.radius = 5; soleil.shadow.bias = -0.0006; soleil.shadow.normalBias = 0.03;
  Object.assign(soleil.shadow.camera, { left: -6.5, right: 6.5, top: 7.5, bottom: -7.5, near: 5, far: 36 });
  scene.add(ciel, soleil);

  const matiereSol = new T.MeshLambertMaterial({ vertexColors: true });
  const objet = (geometrie, matiere = matiereSol) => { const o = new T.Mesh(geometrie, matiere); o.castShadow = o.receiveShadow = true; return o; };
  scene.add(objet(clairiere()));
  let sol = null, cleSol = "";
  const obstacles = [];

  // ---- Le terrain
  function terrain(lettres, touche, t) {
    const cle = lettres.map((l) => [...l].map((c) => (c === "E" ? "E" : ".")).join("")).join();
    if (cle !== cleSol) { cleSol = cle; if (sol) { scene.remove(sol); sol.geometry.dispose(); } scene.add(sol = objet(dalles(lettres))); }
    for (let y = 0; y < 8; y++) for (let x = 0; x < 5; x++) {
      const i = y * 5 + x, lettre = lettres[y][x], forme = obstacle(lettre);
      let o = obstacles[i];
      if (!forme) { if (o) o.visible = false; continue; }
      if (!o) { o = obstacles[i] = objet(forme, matierePerso()); o.position.set(x - 2, 0, y - 3.5); scene.add(o); }
      o.geometry = forme; o.visible = true;
      const p = (t - (touche?.[x + "," + y] ?? -9999)) / 260;       // touché : il tremble et blanchit
      const force = p >= 0 && p < 1 ? 1 - p : 0;
      o.rotation.z = Math.sin(t / 16) * 0.12 * force; o.scale.setScalar(1 + 0.08 * force);
      o.material.userData.teinte.value.set(1, 1, 1, p >= 0 && p < 0.4 ? 0.7 : 0);
    }
  }

  // ---- Les figurines : on en garde une par unité vue, et on la remet en place à chaque image
  const figurines = new Map();
  function figurine(cle, nom) {
    let f = figurines.get(cle);
    if (f && f.nom === nom) return f;
    if (f) scene.remove(f.racine);
    const m = modele(nom), racine = new T.Group(), pose = new T.Group(), matiere = matierePerso(), parties = {};
    for (const [p, geometrie] of Object.entries(m.parties)) {
      const o = parties[p] = new T.Mesh(geometrie, matiere);
      o.castShadow = true; o.position.set(...m.attaches[p]); o.userData.base = o.position.clone(); pose.add(o);
    }
    racine.add(pose); scene.add(racine);
    f = { nom, racine, pose, parties, matiere, quatre: m.quatre };
    figurines.set(cle, f);
    return f;
  }

  // La place d'une unité à l'instant t : en marche, en roulade, poussée... Rend aussi la hauteur du saut.
  function situer(a, t) {
    let x = a.x, y = a.y, h = 0, p = 1;
    if (a.t0 >= 0 && t < a.t0 + a.d0) {
      if (a.saut === "saut") {              // elle attend, puis bondit : les 400 dernières millisecondes du pas
        const d = Math.min(400, a.d0); p = entre((t - (a.t0 + a.d0 - d)) / d); h = Math.sin(p * PI) * 0.5;
        const q = p; x = melange(a.x0, a.x, q); y = melange(a.y0, a.y, q);
      } else {
        p = entre((t - a.t0) / a.d0);
        const q = a.saut === "teleporte" ? 1 : a.saut === "recule" ? 1 - (1 - p) * (1 - p) : p;
        x = melange(a.x0, a.x, q); y = melange(a.y0, a.y, q);
        if (a.saut === "recule") h = Math.sin(p * PI) * 0.25;
      }
    }
    return { x, y, h, p };
  }

  const angleVers = (dx, dy) => Math.atan2(dx, dy);
  function tourner(de, vers, p) { let d = (vers - de) % (2 * PI); if (d > PI) d -= 2 * PI; if (d < -PI) d += 2 * PI; return de + d * p; }

  function animer(cle, a, t, combat, repos) {
    const maudit = combat && a.effets.maudit > t, f = figurine(cle, maudit ? "Maudit" : a.nom), { pose, parties: P } = f;
    const lieu = situer(a, t), graine = hasard(a.id ?? a.nom.length * 3 + a.x) * 10, teinte = f.matiere.userData.teinte.value;
    let { x, y, h } = lieu, echelle = PETITS[a.nom] || 1, ex = 1, ey = 1, penche = 0, roule = 0, vrille = 0, alpha = a.pale ? 0.5 : 1;
    for (const p of Object.values(P)) { p.position.copy(p.userData.base); p.rotation.set(0, 0, 0); }
    const bouge = (nom, rx = 0, ry = 0, rz = 0) => { const p = P[nom]; if (p) { p.rotation.x += rx; p.rotation.y += ry; p.rotation.z += rz; } };
    teinte.set(1, 1, 1, 0);

    // Vers où elle regarde : sa cible, sa marche, sinon le camp d'en face.
    const face = a.camp === (a.demi ? 0 : 1) ? 0 : PI, r = a.regard;
    let angle = r ? tourner(r.avant === null ? face : angleVers(...r.avant), angleVers(...r.vers), entre((t - r.q) / 140)) : face;

    // Au repos : elle respire et se balance un peu.
    const souffle = Math.sin(repos / 420 + graine);
    ey += souffle * 0.018; bouge("brasG", 0, 0, souffle * 0.06); bouge("brasD", 0, 0, -souffle * 0.06); bouge("tete", souffle * 0.025, 0, Math.sin(repos / 900 + graine) * 0.03);

    if (combat) {
      if (a.t0 >= 0 && t < a.t0 + a.d0) {
        const p = lieu.p;
        if (a.saut === "saut") { const k = Math.sin(p * PI); ey += 0.1 * k - (p <= 0 ? 0.05 : 0); ex -= 0.05 * k; bouge("jambeG", k * 0.9); bouge("jambeD", -k * 0.9); bouge("brasG", -k * 0.8, 0, k * 0.5); bouge("brasD", k * 0.6, 0, -k * 0.5); }
        if (a.saut === "roule") { roule = p * Math.max(1, Math.round(Math.hypot(a.x - a.x0, a.y - a.y0))) * 2 * PI; h += 0.04; }
        if (a.saut === "recule") penche = -0.45 * Math.sin(p * PI);
        if (a.saut === "teleporte") { echelle *= p; vrille = (1 - p) * 4; }
      } else if (a.t0 >= 0 && a.saut !== "teleporte") {             // elle s'écrase un peu à l'arrivée
        const p = (t - a.t0 - a.d0) / 160;
        if (p >= 0 && p < 1) { const k = Math.sin(p * PI); ey -= 0.13 * k; ex += 0.09 * k; }
      }
      if (a.attaque) {
        const q = (t - a.attaque.t) / Math.max(1, a.attaque.elan), dx = a.attaque.x - a.x, dy = a.attaque.y - a.y, n = Math.hypot(dx, dy) || 1;
        const arme = entre(q / 0.72), coup = entre((q - 0.72) / 0.28), fin = entre((t - a.attaque.t - a.attaque.elan) / 260);
        if (fin < 1) {
          const recul = doux(arme) * (1 - coup), frappe = coup * (1 - doux(fin)), geste = GESTES[f.nom] || "frappe", pres = n < 1.6 && geste !== "tir" && geste !== "sort";
          const force = -0.07 * recul + (pres ? 0.27 : 0.04) * frappe;
          x += dx / n * force; y += dy / n * force; h += pres ? 0.1 * Math.sin(coup * PI) : 0;
          penche += -0.16 * recul + 0.26 * frappe; ey += 0.05 * recul - 0.05 * frappe;
          if (geste === "frappe") { bouge("brasD", -2.5 * recul - 0.9 * frappe, -0.5 * frappe, 0); vrille += -0.5 * recul + 0.6 * frappe; bouge("brasG", 0.6 * recul - 0.3 * frappe); }
          if (geste === "deux") { bouge("brasD", -2.3 * recul - 1.0 * frappe); bouge("brasG", -2.3 * recul - 1.0 * frappe); }
          if (geste === "tete") { bouge("tete", -0.55 * recul + 0.75 * frappe); bouge("brasG", -0.3 * recul); bouge("brasD", -0.3 * recul); }
          if (geste === "tourne") vrille += -0.6 * recul + 2 * PI * coup;
          if (geste === "tir") { bouge("brasD", -1.5 * Math.max(recul, frappe), 0.5 * recul); bouge("brasG", -1.3 * recul, 0.3 * recul); vrille += -0.45 * recul + 0.2 * frappe; }
          if (geste === "sort") { bouge("brasD", -2.6 * recul - 1.4 * frappe); bouge("brasG", -1.8 * recul - 1.2 * frappe); h += 0.05 * recul; }
        }
      }
      if (a.charge && t < a.charge.t + a.charge.d) { const p = (t - a.charge.t) / a.charge.d; x += Math.sin(t / 17) * 0.03; ey -= 0.1 * p; ex += 0.09 * p; teinte.set(0.4, 0.95, 1, 0.3 + 0.2 * Math.sin(t / 40)); bouge("brasD", -2.4 * p); bouge("brasG", -2.4 * p); }
      // Les états : un voile de couleur, et une façon de se tenir.
      const E = a.effets;
      if (E.brulure > t) teinte.set(1, 0.45, 0.1, 0.22 + 0.1 * Math.sin(t / 60));
      if (E.lent > t) teinte.set(0.5, 0.7, 1, 0.25);
      if (E.provoque > t) teinte.set(1, 0.3, 0.75, 0.3);
      if (E.defense > t) teinte.set(0.85, 0.92, 1, 0.3);
      if (E.etourdi > t) { bouge("tete", 0.25, 0, Math.sin(t / 130) * 0.25); penche += 0.08; }
      if (E.invisible > t) { teinte.set(0.3, 0.55, 1, 0.55); alpha = 0.45; }
      if (maudit) { h += 0.06 + Math.sin(t / 150) * 0.05; }
      if (a.soin !== undefined && t - a.soin < 260) teinte.set(0.45, 1, 0.4, 0.6 * (1 - (t - a.soin) / 260));
      const c = t - a.frappe;                                      // touchée : toute blanche, puis la couleur du coup s'efface
      if (a.frappe > 0 && c < 250) { c < 100 ? teinte.set(1, 1, 1, 0.92) : teinte.set(...(a.couleurCoup || [1, 0.95, 0.8]), 0.6 * (1 - (c - 100) / 150)); penche -= 0.1 * (1 - c / 250); }
      if (a.ne >= 0 && t - a.ne < 300) echelle *= 0.2 + 0.8 * (t - a.ne) / 300;
      if (a.mort !== null) {                                       // elle s'envole, à l'opposé de celui qui l'a eue
        const p = (t - a.mort) / 800;
        if (p >= 1) { f.racine.visible = false; return null; }
        const [dx, dy] = a.envol || [0, a.camp ? -1 : 1];
        x += dx * p * 5.2; y += dy * p * 5.2; h += Math.sin(Math.min(1, p * 1.05) * PI * 0.85) * 2.1; roule = -p * 9; vrille += p * 5; echelle *= 1 - 0.35 * p;
        if (p < 0.1) teinte.set(1, 1, 1, 1);
      }
    } else if (a.pose !== undefined && repos - a.pose < 420) {     // on vient de la poser : elle tombe du ciel et s'écrase un peu
      const p = (repos - a.pose) / 200;
      if (p < 1) { h += (1 - p * p) * 2.6; ey += 0.12; } else { const k = Math.sin(entre((p - 1) / 1.1) * PI); ey -= 0.24 * k; ex += 0.16 * k; }
    } else if (a.change !== undefined && repos - a.change < 600) { // une amélioration ou un Gear : un éclat bleu
      const p = (repos - a.change) / 600; teinte.set(0.45, 0.8, 1, 0.75 * (1 - p)); ey += 0.1 * Math.sin(p * PI); h += 0.12 * Math.sin(p * PI);
    }
    if (a.porte) { h += 0.45; penche = 0.12; bouge("jambeG", 0.4); bouge("jambeD", -0.3); }

    f.racine.visible = true;
    f.racine.position.set(x - 2, h, y - 3.5); f.racine.rotation.set(0, angle, 0);
    pose.rotation.set(0, 0, 0); pose.position.set(0, 0, 0);
    pose.rotation.set(penche + roule, vrille, 0);
    if (roule) { pose.position.y = 0.42 - Math.cos(roule) * 0.42; pose.position.z = -Math.sin(roule) * 0.42; }
    pose.scale.set(echelle * ex, echelle * ey, echelle * ex);
    f.matiere.transparent = alpha < 1; f.matiere.opacity = alpha;
    return { x: x + 0.5, y: y + 0.5, h, angle };
  }

  // ---- Les effets : des réserves d'objets, réutilisés à chaque image
  const reserve = (fabriquer) => { const liste = []; let n = 0; return { prendre() { const o = liste[n] ?? (liste.push(fabriquer()), scene.add(liste[n]), liste[n]); n++; o.visible = true; return o; }, vider() { for (let i = 0; i < n; i++) liste[i].visible = false; n = 0; } }; };
  const carre = pinceau(128, 128, (c) => { c.fillStyle = "rgba(255,255,255,.55)"; c.beginPath(); c.roundRect(5, 5, 118, 118, 16); c.fill(); c.lineWidth = 9; c.strokeStyle = "#fff"; c.beginPath(); c.roundRect(9, 9, 110, 110, 14); c.stroke(); });
  const cadre = pinceau(128, 128, (c) => { c.lineWidth = 11; c.strokeStyle = "#fff"; c.beginPath(); c.roundRect(9, 9, 110, 110, 16); c.stroke(); });
  const lueur = pinceau(64, 64, (c) => { const g = c.createRadialGradient(32, 32, 2, 32, 32, 32); g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(0.35, "rgba(255,255,255,.55)"); g.addColorStop(1, "rgba(255,255,255,0)"); c.fillStyle = g; c.fillRect(0, 0, 64, 64); });
  const rond = pinceau(128, 128, (c) => { c.lineWidth = 12; c.strokeStyle = "#fff"; c.beginPath(); c.arc(64, 64, 54, 0, 7); c.stroke(); });
  const miel = pinceau(128, 128, (c) => { c.fillStyle = "#e88a12"; c.beginPath(); c.roundRect(0, 0, 128, 128, 14); c.fill(); c.fillStyle = "#ffb52a"; c.beginPath(); c.roundRect(9, 9, 110, 110, 26); c.fill(); c.fillStyle = "rgba(255,240,180,.85)"; c.beginPath(); c.ellipse(42, 32, 22, 9, -0.4, 0, 7); c.ellipse(88, 86, 11, 6, -0.4, 0, 7); c.fill(); });
  const plan = new T.PlaneGeometry(1, 1), COUCHE = -PI / 2;
  const tuiles = reserve(() => { const o = new T.Mesh(plan, plate(carre)); o.rotation.x = COUCHE; o.renderOrder = 1; return o; });
  const halos = reserve(() => new T.Sprite(new T.SpriteMaterial({ map: lueur, transparent: true, depthWrite: false, blending: T.AdditiveBlending })));
  const boules = reserve(() => new T.Mesh(new T.IcosahedronGeometry(1, 2), matierePerso(true)));
  const cylindre = new T.CylinderGeometry(1, 0.05, 1, 10, 1, true);
  const traits = reserve(() => new T.Mesh(cylindre, new T.MeshBasicMaterial({ transparent: true, depthWrite: false, side: T.DoubleSide })));

  function tuile(x, y, couleur, alpha, map = carre, taille = 0.96, haut = 0.012) { const o = tuiles.prendre(); if (o.material.map !== map) o.material.map = map; o.material.color.set(couleur); o.material.opacity = alpha; o.position.set(x - 2.5, haut, y - 4); o.scale.set(taille, taille, 1); return o; }
  function halo(x, y, h, taille, couleur, alpha) { const o = halos.prendre(); o.position.set(x - 2.5, h, y - 4); o.scale.set(taille, taille, 1); o.material.color.set(couleur); o.material.opacity = alpha; }
  function boule(x, y, h, r, couleur, brille = 0) { if (r <= 0.004) return null; const o = boules.prendre(); o.position.set(x - 2.5, h, y - 4); o.scale.setScalar(r); o.rotation.set(0, 0, 0); o.material.color.set(couleur); const c = o.material.color; o.material.userData.teinte.value.set(c.r, c.g, c.b, brille); return o; }
  const A = new T.Vector3(), B = new T.Vector3(), DEBOUT = new T.Vector3(0, 1, 0);
  function trait([x0, y0, h0], [x1, y1, h1], r, couleur, alpha) {     // une traînée : fine derrière, large devant
    A.set(x0 - 2.5, h0, y0 - 4); B.set(x1 - 2.5, h1, y1 - 4);
    const n = A.distanceTo(B); if (n < 0.02) return;
    const o = traits.prendre(); o.position.copy(A).add(B).multiplyScalar(0.5); o.scale.set(r, n, r); o.quaternion.setFromUnitVectors(DEBOUT, B.sub(A).normalize()); o.material.color.set(couleur); o.material.opacity = alpha;
  }
  // Un nuage de fumée blanche, comme quand une unité tombe.
  function nuage(x, y, h, p, taille = 1, couleur = "#ffffff", graine = 1, n = 9) {
    if (p < 0 || p >= 1) return;
    for (let i = 0; i < n; i++) { const a = i / n * 2 * PI + graine, r = (0.12 + 0.42 * (1 - (1 - p) ** 3)) * (0.6 + 0.6 * hasard(i + graine)) * taille; boule(x + Math.sin(a) * r, y + Math.cos(a) * r, h + (0.1 + 0.5 * p * hasard(i * 3 + graine)) * taille, 0.19 * taille * (1 - p) * (0.6 + 0.7 * hasard(i * 7 + graine)), couleur, 0.72); }
  }
  function eclats(x, y, h, p, couleur, graine, n = 7, taille = 1) {
    if (p < 0 || p >= 1) return;
    for (let i = 0; i < n; i++) { const a = hasard(i + graine) * 2 * PI, v = (0.3 + 0.5 * hasard(i * 5 + graine)) * taille; boule(x + Math.sin(a) * v * p, y + Math.cos(a) * v * p, Math.max(0.03, h + p * 0.7 * taille - 1.3 * p * p * taille), 0.055 * (1 - p) * taille, couleur, 0.75); }
  }

  function tirer(s, t) {
    const p = (t - s.q) / s.d, [couleur, r, traine, long] = (s.genre === "tir" || s.genre === "cloche" || s.genre === "soin" ? TIRS[s.nom] : null) || GENRES[s.genre] || GENRES.tir;
    const n = Math.hypot(s.x1 - s.x0, s.y1 - s.y0) || 1, haut = s.genre === "cloche" ? 1.6 + n * 0.14 : 0;
    const ou = (q) => [melange(s.x0, s.x1, q) + 0.5, melange(s.y0, s.y1, q) + 0.5, 0.5 + Math.sin(q * PI) * haut];
    if (p > 1) return eclats(...ou(1), (t - s.q - s.d) / 260, traine, s.q);
    const [x, y, h] = ou(p), pas = Math.min(p, long / n) / 5;
    for (let i = 0; i < 5 && pas > 0; i++) trait(ou(p - pas * (i + 1)), ou(p - pas * i), r * (1 - i / 5) * 0.85, traine, 0.55 * (1 - i / 5));
    if (s.genre === "feuille" || s.nom === "Leafblower") for (let i = 0; i < 3; i++) { const o = boule(x + Math.sin(t / 45 + i * 2) * 0.1, y + Math.cos(t / 45 + i * 2) * 0.1, h + (i - 1) * 0.08, r, couleur, 0.2); if (o) { o.scale.set(r, r * 0.3, r * 1.5); o.rotation.set(t / 90 + i, t / 70 + i, 0); } }
    else if (s.genre === "chapeau") { const o = boule(x, y, h, 0.24, couleur); o.scale.set(0.24, 0.3, 0.24); o.rotation.y = t / 60; boule(x, y, h - 0.12, 0.27, "#c91812").scale.set(0.29, 0.06, 0.29); }
    else if (s.nom === "Lobber") { boule(x, y, h, r, "#ffffff", 0.3); boule(x, y + 0.05, h + r * 0.55, r * 0.5, "#d0206a", 0.3); }          // un gros œil
    else boule(x, y, h, r, couleur, 0.35);
    halo(x, y, h, r * 5, traine, 0.5);
    if (s.genre === "cloche") tuile(x, y, "#16324a", 0.35, lueur, 0.45);
  }

  function zone(z, t) {
    const p = (t - z.q) / z.d, couleur = COULEURS_ZONES[z.genre] || "#ffffff";
    if (p < 0 || p > 1) return;
    const cx = z.cases.reduce((s, c) => s + c[0], 0) / z.cases.length + 0.5, cy = z.cases.reduce((s, c) => s + c[1], 0) / z.cases.length + 0.5;
    z.cases.forEach(([x, y], i) => {
      tuile(x + 0.5, y + 0.5, couleur, 0.85 * (1 - p) ** 0.7, carre, 0.96 * Math.min(1, 0.6 + p * 4));
      if (z.genre === "explosion" || z.genre === "bombe") { nuage(x + 0.5, y + 0.5, 0.1, p * 1.2, 0.9, i % 2 ? "#ffb03a" : "#fff2d0", i + z.q, 6); }
      if (z.genre === "racines") for (let k = 0; k < 6; k++) { const a = k * PI / 3 + i, r = 0.3, h = Math.sin(Math.min(1, p * 5) * PI / 2) * (p > 0.85 ? (1 - p) / 0.15 : 1); trait([x + 0.5 + Math.sin(a) * r * 0.5, y + 0.5 + Math.cos(a) * r * 0.5, 0.75 * h], [x + 0.5 + Math.sin(a) * r, y + 0.5 + Math.cos(a) * r, 0], 0.07, k % 2 ? "#8a5a2c" : "#5f9a2c", 1); }
      if (z.genre === "secousse") eclats(x + 0.5, y + 0.5, 0.05, p * 1.4, "#c9d6dc", i * 9 + z.q, 5, 1.1);
    });
    if (["taunt", "secousse", "explosion", "bombe"].includes(z.genre)) { const o = tuile(cx, cy, couleur, 0.9 * (1 - p), rond, 0.4 + 5 * (1 - (1 - p) ** 2), 0.02); o.renderOrder = 2; }
  }

  // Ce qui tourne autour d'une unité étourdie, brûlée, soignée, protégée...
  function autour(a, lieu, t) {
    const { x, y, h } = lieu, E = a.effets, H = h + 1.0;
    if (E.etourdi > t) for (let i = 0; i < 3; i++) { const k = t / 170 + i * 2.1; boule(x + Math.sin(k) * 0.26, y + Math.cos(k) * 0.26, H + 0.06, 0.06, "#ffd92e", 0.6); }
    if (E.brulure > t) for (let i = 0; i < 6; i++) { const p = (t / 520 + i / 6) % 1, k = i * 2.4; boule(x + Math.sin(k) * 0.22, y + Math.cos(k) * 0.2, h + 0.15 + p * 0.95, 0.1 * (1 - p), i % 2 ? "#ffd23a" : "#ff6a4a", 0.85); }
    if (E.enracine > t) for (let i = 0; i < 6; i++) { const k = i * PI / 3; trait([x + Math.sin(k) * 0.2, y + Math.cos(k) * 0.2, h + 0.42], [x + Math.sin(k) * 0.34, y + Math.cos(k) * 0.34, 0], 0.055, i % 2 ? "#8a5a2c" : "#5f9a2c", 1); }
    if (E.vitesse > t || E.vitesse_attaque > t) for (let i = 0; i < 3; i++) { const p = (t / 420 + i / 3) % 1; trait([x + (i - 1) * 0.2, y + 0.05, h + 0.1 + p * 0.5], [x + (i - 1) * 0.2, y + 0.05, h + 0.4 + p * 0.6], 0.035, "#7fe8ff", 0.8 * (1 - p)); }
    if (E.degats > t) halo(x, y, h + 0.5, 1.5, "#ff5a3a", 0.35 + 0.1 * Math.sin(t / 90));
    if (E.inarretable > t) halo(x, y, h + 0.5, 1.6, "#ffd23a", 0.45);
    if (E.defense > t || a.bouclier > 0) tuile(x, y, "#9fdcff", 0.7, rond, 0.86);
    if (E.maudit > t) tuile(x, y, "#b06aff", 0.8, rond, 0.95);
    if (a.soin !== undefined && t - a.soin < 520) for (let i = 0; i < 5; i++) { const p = entre((t - a.soin) / 520 - i * 0.05), k = i * 1.3 + a.soin; boule(x + Math.sin(k) * 0.28, y + Math.cos(k) * 0.24, h + 0.2 + p * 0.9, 0.05 * (1 - p), "#8dff7a", 0.8); }
  }

  // Le Gear : un petit objet qui tourne autour de l'unité.
  const chargeur = new T.TextureLoader(), photos = {};
  const petits = reserve(() => new T.Sprite(new T.SpriteMaterial({ transparent: true, depthWrite: false })));
  function gear(src, x, y, h, temps, taille = 0.36, alpha = 1) {
    const p = photos[src] ??= chargeur.load(src, enChargement); p.colorSpace = T.SRGBColorSpace;
    if (!p.image) return;
    const o = petits.prendre(), a = temps / 620;
    if (o.material.map !== p) { o.material.map = p; o.material.needsUpdate = true; }
    o.material.opacity = alpha; o.position.set(x - 2.5 + Math.sin(a) * 0.4, h + 0.42 + Math.sin(temps / 300) * 0.04, y - 4 + Math.cos(a) * 0.4);
    const k = p.image.naturalHeight / p.image.naturalWidth || 1; o.scale.set(taille / Math.max(1, k), taille * Math.min(1, k), 1); o.renderOrder = 3;
  }

  // ---------------------------------------------------------------- Une image
  // vue : { terrain, unites: [{ cle, ... }], tirs, zones, miels, touche, marques, combat }. t : l'instant du combat. repos : l'horloge, pour respirer.
  // Rend la place de chaque unité, pour les barres de vie : Map cle -> { x, y, h }.
  function dessiner(vue, t, repos) {
    tuiles.vider(); halos.vider(); boules.vider(); traits.vider(); petits.vider();
    terrain(vue.terrain, vue.touche, t);
    for (const f of figurines.values()) f.vue = false;
    const lieux = new Map();
    for (const m of vue.marques || []) tuile(m.x + 0.5, m.y + 0.5, m.couleur, m.alpha ?? 0.6, m.vide ? cadre : carre, m.taille ?? 0.94, m.haut ?? 0.014);
    for (const m of vue.miels || []) if (m.fin > t) for (const [x, y] of m.cases) tuile(x + 0.5, y + 0.5, "#ffffff", Math.min(1, (m.fin - t) / 400) * 0.93, miel, 1, 0.01);
    for (const a of vue.unites) {
      const lieu = animer(a.cle, a, t, vue.combat, repos), f = figurines.get(a.cle);
      f.vue = true;
      if (!lieu) continue;
      lieux.set(a.cle, lieu);
      if (vue.combat && a.mort === null) autour(a, lieu, t);
      if (a.gearImage && (a.mort ?? null) === null) gear(a.gearImage, lieu.x, lieu.y, lieu.h, repos + lieu.x * 400, 0.36, a.pale ? 0.5 : 1);
      if (!vue.combat && a.change !== undefined && repos - a.change < 600) { const p = (repos - a.change) / 600; tuile(lieu.x, lieu.y, "#6ac8ff", 1 - p, rond, 0.4 + 1.1 * p); halo(lieu.x, lieu.y, 0.5, 1.8, "#4aa8ff", 0.6 * (1 - p)); }
      if (!vue.combat && a.pose !== undefined && repos - a.pose > 190) nuage(lieu.x, lieu.y, 0, (repos - a.pose - 190) / 330, 0.62, "#eef4f6", 2, 8);
      if (vue.combat && a.mort !== null) {       // la fumée sur place, puis la traînée derrière elle
        nuage(a.x + 0.5, a.y + 0.5, 0.25, (t - a.mort) / 520, 1.35, "#ffffff", a.id ?? 1, 12);
        const [dx, dy] = a.envol || [0, a.camp ? -1 : 1];
        for (let i = 1; i < 8; i++) { const p = (t - a.mort) / 800 - i * 0.055; if (p > 0) boule(a.x + 0.5 + dx * p * 5.2, a.y + 0.5 + dy * p * 5.2, Math.sin(Math.min(1, p * 1.05) * PI * 0.85) * 2.1 + 0.35, 0.17 * (1 - i / 9), "#ffffff", 0.72); }
      }
      if (vue.combat && a.saut === "roule" && t < a.t0 + a.d0 + 200) for (let i = 0; i < 5; i++) { const q = t - i * 45; if (q > a.t0 && q < a.t0 + a.d0) { const l = situer(a, q); boule(l.x + 0.5, l.y + 0.5, 0.08, 0.13 * (1 - i / 6), "#e8dcc0", 0.6); } }
      if (vue.combat && a.saut === "teleporte" && t - a.t0 < 420) nuage(a.x0 + 0.5, a.y0 + 0.5, 0.2, (t - a.t0) / 420, 1, "#b98aff", 3);
      if (vue.combat && a.frappe > 0 && t - a.frappe < 260) eclats(lieu.x, lieu.y, lieu.h + 0.5, (t - a.frappe) / 260, "#fff6d0", a.frappe, 6);
      if (vue.combat && a.ne >= 0 && t - a.ne < 450) nuage(lieu.x, lieu.y, 0.1, (t - a.ne) / 450, 0.9, "#ffffff", 4);
    }
    for (const [cle, f] of figurines) if (!f.vue) { scene.remove(f.racine); f.matiere.dispose(); figurines.delete(cle); }
    for (const s of vue.tirs || []) if (t >= s.q && t < s.q + s.d + 260) tirer(s, t);
    for (const z of vue.zones || []) zone(z, t);
    for (const c of vue.casses || []) { const p = (t - c.q) / 500; if (p >= 0 && p < 1) { nuage(c.x + 0.5, c.y + 0.5, 0.15, p, 1.1, "#ffffff", c.q, 9); eclats(c.x + 0.5, c.y + 0.5, 0.3, p, c.couleur, c.q + 1, 12, 1.8); } }
    rendu.render(scene, camera);
    return lieux;
  }
  function taille(l, h, finesse = 1) { rendu.setPixelRatio(finesse); rendu.setSize(l, h, false); }
  return { dessiner, taille, rendu };
}

// Pose un tableau plat de 5 x 8 cases (de « cote » pixels chacune) sur le sol de l'arène : le style « transform » qui fait la perspective.
export function poserAuSol(cote, large, haut) {
  const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = [[0, 0], [5, 0], [5, 8], [0, 8]].map(([x, y]) => { const [a, b] = projeter(x, y); return [a * large, b * haut]; });
  // Les huit nombres de la projection qui envoie les quatre coins à leur place.
  const dx1 = x1 - x2, dx2 = x3 - x2, dx3 = x0 - x1 + x2 - x3, dy1 = y1 - y2, dy2 = y3 - y2, dy3 = y0 - y1 + y2 - y3, d = dx1 * dy2 - dx2 * dy1;
  const g = (dx3 * dy2 - dx2 * dy3) / d, k = (dx1 * dy3 - dx3 * dy1) / d, L = 5 * cote, H = 8 * cote;
  const m = [(x1 - x0 + g * x1) / L, (y1 - y0 + g * y1) / L, 0, g / L, (x3 - x0 + k * x3) / H, (y3 - y0 + k * y3) / H, 0, k / H, 0, 0, 1, 0, x0, y0, 0, 1];
  return `matrix3d(${m.map((n) => +n.toFixed(9)).join(",")})`;
}
