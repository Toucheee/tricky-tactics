// La pâte à modeler : des formes simples (boules, blocs, tubes...) collées ensemble pour faire un seul objet 3D.
// 1 = la largeur d'une case. x : la droite, y : le haut, z : vers la caméra (l'avant du personnage).
import * as T from "./three.min.js";

const cache = {};
const garder = (cle, faire) => (cache[cle] ??= faire());
const V = (x, y, z) => new T.Vector3(x, y, z);

export class Morceau {
  constructor() { this.points = []; this.normales = []; this.couleurs = []; }
  // Colle une forme, placée par sa matrice, d'une seule couleur.
  coller(forme, matrice, couleur) {
    const g = forme.index ? forme.toNonIndexed() : forme, p = g.attributes.position, n = g.attributes.normal;
    const m = new T.Matrix4().copy(matrice).invert().transpose(), c = new T.Color(couleur), v = V(0, 0, 0);
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(matrice); this.points.push(v.x, v.y, v.z);
      v.fromBufferAttribute(n, i).transformDirection(m); this.normales.push(v.x, v.y, v.z);
      this.couleurs.push(c.r, c.g, c.b);
    }
    return this;
  }
  placer(forme, couleur, [x, y, z], [ex, ey, ez] = [1, 1, 1], [rx, ry, rz] = [0, 0, 0]) {
    return this.coller(forme, new T.Matrix4().compose(V(x, y, z), new T.Quaternion().setFromEuler(new T.Euler(rx, ry, rz)), V(ex, ey, ez)), couleur);
  }
  // Une boule, plus ou moins aplatie. taille : un rayon, ou [x, y, z].
  boule(couleur, ou, taille, tourne) {
    return this.placer(garder("boule", () => new T.SphereGeometry(1, 20, 14)), couleur, ou, Array.isArray(taille) ? taille : [taille, taille, taille], tourne);
  }
  // Une demi-boule posée sur sa face plate : un bonnet, une coupe au bol.
  dome(couleur, ou, taille, tourne) {
    return this.placer(garder("dome", () => new T.SphereGeometry(1, 22, 9, 0, 7, 0, Math.PI / 2)), couleur, ou, Array.isArray(taille) ? taille : [taille, taille, taille], tourne);
  }
  bloc(couleur, ou, [l, h, p], rond = 0.03, tourne) {
    return this.placer(garder(`bloc${l},${h},${p},${rond}`, () => new T.RoundedBoxGeometry(l, h, p, 3, Math.min(rond, l / 2, h / 2, p / 2))), couleur, ou, [1, 1, 1], tourne);
  }
  // Un tube vertical aux bords arrondis : rayon du haut, rayon du bas, hauteur.
  tube(couleur, ou, haut, bas, h, tourne, rond = 0.03) {
    const forme = garder(`tube${haut},${bas},${h},${rond}`, () => {
      const r = Math.min(rond, h / 2, haut, bas), l = [new T.Vector2(0, -h / 2)];
      for (let i = 0; i <= 4; i++) { const a = (i / 4) * Math.PI / 2; l.push(new T.Vector2(bas - r + Math.sin(a) * r, -h / 2 + r - Math.cos(a) * r)); }
      for (let i = 0; i <= 4; i++) { const a = (i / 4) * Math.PI / 2; l.push(new T.Vector2(haut - r + Math.cos(a) * r, h / 2 - r + Math.sin(a) * r)); }
      l.push(new T.Vector2(0, h / 2));
      return new T.LatheGeometry(l, 22);
    });
    return this.placer(forme, couleur, ou, [1, 1, 1], tourne);
  }
  cone(couleur, ou, rayon, h, tourne) { return this.placer(garder("cone", () => new T.ConeGeometry(1, 1, 16)), couleur, ou, [rayon, h, rayon], tourne); }
  anneau(couleur, ou, rayon, epais, tourne = [Math.PI / 2, 0, 0], aplati = 1) {
    return this.placer(garder(`anneau${rayon},${epais}`, () => new T.TorusGeometry(rayon, epais, 8, 26)), couleur, ou, [1, 1, aplati], tourne);
  }
  // Un bras, une jambe, un manche : un tube rond d'un point à un autre.
  membre(couleur, a, b, ra, rb = ra) {
    const p = V(...a), q = V(...b), d = q.clone().sub(p), h = d.length();
    const tourne = new T.Quaternion().setFromUnitVectors(V(0, 1, 0), d.normalize());
    this.coller(garder(`membre${ra},${rb}`, () => new T.CylinderGeometry(rb, ra, 1, 12, 1, true)), new T.Matrix4().compose(p.clone().add(q).multiplyScalar(0.5), tourne, V(1, h, 1)), couleur);
    return this.boule(couleur, a, ra).boule(couleur, b, rb);
  }
  // Une plaque découpée : les points du contour, puis l'épaisseur.
  plaque(couleur, contour, epais, ou = [0, 0, 0], tourne, taille = [1, 1, 1]) {
    const forme = new T.ExtrudeGeometry(new T.Shape(contour.map(([x, y]) => new T.Vector2(x, y))), { depth: epais, bevelEnabled: true, bevelSize: epais / 3, bevelThickness: epais / 3, bevelSegments: 2 });
    return this.placer(forme, couleur, ou, taille, tourne);
  }
  feuille(couleur, ou, [l, h], tourne) {
    return this.placer(garder("feuille", () => new T.SphereGeometry(1, 12, 10)), couleur, ou, [l, h, Math.min(l, h) * 0.22], tourne);
  }
  finir() {
    const g = new T.BufferGeometry();
    g.setAttribute("position", new T.Float32BufferAttribute(this.points, 3));
    g.setAttribute("normal", new T.Float32BufferAttribute(this.normales, 3));
    g.setAttribute("color", new T.Float32BufferAttribute(this.couleurs, 3));
    return g;
  }
}
