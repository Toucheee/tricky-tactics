//! Le cerveau « toutes unités » : il connaît les 24 unités et les 11 Gears, au lieu d'un seul deck.
//!
//! Chaque unité passe par le même petit réseau, qui apprend ce que l'unité vaut selon son nom, ses
//! améliorations, son Gear et sa case. Leur somme résume chaque équipe. Un réseau commun lit ces
//! résumés, puis chaque carte du deck reçoit ses notes : où la poser, quoi améliorer, quel Gear mettre.

use crate::jeu::*;

/// Les unités jouables : les 24 premiers noms de combat::NOMS.
pub const UNITES: usize = 24;
const GEARS: usize = 11;
/// Par unité : son nom, son nom pour chaque amélioration, son Gear, sa case, puis 7 nombres.
pub const PAR_UNITE: usize = UNITES + UNITES * 3 + GEARS + 20 + 7;
/// Pour tout le match : manche, cœurs, énergies, relances, déplacements, résultats, Gears du deck.
pub const COMMUN: usize = 5 + 3 + 3 + 3 + 1 + 1 + 10 + 2 * GEARS;
/// Les cases de la carte, et ce qu'il peut y avoir dessus : haie, rocher, eau, etc.
pub const PLATEAU: usize = 40;
const TERRAINS: &[u8] = b"HREJXP";
/// Notes par carte du deck : 20 cases, 3 améliorations, 2 Gears, jeter.
const PAR_CARTE: usize = 26;
/// Premier nombre d'un fichier de ce genre, pour le reconnaître.
pub const MARQUE: f32 = 7777.0;

/// Une unité, en 8 petits nombres : c'est ce qui est écrit dans les leçons.
/// nom (255 = rien), améliorations (bits 1 à 3, puis en 4 à 6 celles qu'il n'a pas débloquées), Gear (0 à 11), case (255 = pas posée), cartes en main,
/// neuve, offerte, achetable.
pub type Brute = [u8; 8];

#[derive(Clone, Copy)]
pub struct Vue {
    pub unites: [Brute; 12],
    pub commun: [f32; COMMUN],
    /// La carte vue de son côté : 0 = case vide, sinon le numéro du terrain dans TERRAINS, plus un.
    pub carte: [u8; PLATEAU],
}

const RIEN: Brute = [255, 0, 0, 255, 0, 0, 0, 0];

pub fn voir(p: &Partie, r: &Regles, camp: usize) -> Vue {
    let (j, autre) = (&p.joueurs[camp], 1 - camp);
    let mut v = Vue { unites: [RIEN; 12], commun: [0.0; COMMUN], carte: [0; PLATEAU] };
    for (n, t) in v.carte.iter_mut().enumerate() {
        let l = r.carte[if camp == 0 { n } else { PLATEAU - 1 - n }];
        *t = TERRAINS.iter().position(|&x| x == l).map_or(0, |i| i as u8 + 1);
    }
    for i in 0..6 {
        let u = &mut v.unites[i];
        u[0] = r.noms[camp][i];
        u[4] = j.main.iter().filter(|&&c| c == i as u8).count() as u8;
        u[7] = (r.couts[camp][i] <= j.energie) as u8;
        if let Some(k) = j.equipe.unite(i as u8) {
            let q = &j.equipe.pieces[k];
            (u[1], u[3], u[5], u[6]) = (q.tiers, q.case, q.neuve as u8, q.offerte as u8);
            u[2] = if q.gear > 0 { r.gears[camp][q.gear as usize - 1] } else { 0 };
        }
        u[1] |= j.bloques[i] << 3;
    }
    for (k, q) in p.vus[autre].liste().iter().enumerate() {
        let u = &mut v.unites[6 + k];
        u[0] = r.noms[autre][q.nom as usize];
        // Son équipe est notée de son côté : vue d'ici, sa gauche est à droite.
        (u[1], u[3]) = (q.tiers, q.case / 5 * 5 + 4 - q.case % 5);
        u[2] = if q.gear > 0 { r.gears[autre][q.gear as usize - 1] } else { 0 };
    }
    let c = &mut v.commun;
    c[p.manche.min(5) as usize - 1] = 1.0;
    c[5 + (j.coeurs - 1).max(0) as usize] = 1.0;
    c[8 + (p.joueurs[autre].coeurs - 1).max(0) as usize] = 1.0;
    c[11] = j.energie as f32 / 10.0;
    c[12] = j.relances as f32 / 6.0;
    c[13] = p.energie_adverse(r, camp) as f32 / 10.0;
    c[14] = p.deplacements[camp] as f32 / 12.0;
    c[15] = j.main.iter().filter(|&&m| m == INCONNUE).count() as f32 / 3.0;
    for n in 0..p.jouees.min(5) {
        c[16 + n * 2 + (p.resultats[n] != camp as i8) as usize] = 1.0;
    }
    for g in 0..2 {
        if j.gears() >> g & 1 == 1 {
            c[26 + g * GEARS + r.gears[camp][g] as usize - 1] = 1.0;
        }
    }
    v
}

#[derive(Clone)]
struct Couche {
    entrees: usize,
    sorties: usize,
    /// Rangés par entrée.
    poids: Vec<f32>,
    biais: Vec<f32>,
}
impl Couche {
    /// Les nombres du fichier sont rangés par sortie, comme dans PyTorch.
    fn lire(n: &mut &[f32], entrees: usize, sorties: usize) -> Option<Couche> {
        if n.len() < (entrees + 1) * sorties {
            return None;
        }
        let (lignes, suite) = n.split_at(entrees * sorties);
        let (biais, suite) = suite.split_at(sorties);
        *n = suite;
        let mut poids = vec![0.0; entrees * sorties];
        for s in 0..sorties {
            for e in 0..entrees {
                poids[e * sorties + s] = lignes[s * entrees + e];
            }
        }
        Some(Couche { entrees, sorties, poids, biais: biais.to_vec() })
    }
    #[inline]
    fn ajouter(&self, y: &mut [f32], e: usize, v: f32) {
        for (s, p) in y.iter_mut().zip(&self.poids[e * self.sorties..(e + 1) * self.sorties]) {
            *s += p * v;
        }
    }
    /// Ajoute x (placé à partir de l'entrée « debut ») à y. Quatre entrées à la fois, dans le même ordre : le résultat est le même, en
    /// relisant y quatre fois moins souvent.
    fn cumuler(&self, x: &[f32], debut: usize, y: &mut [f32]) {
        debug_assert!(debut + x.len() <= self.entrees);
        let n = self.sorties;
        let y = &mut y[..n];
        let ligne = |e: usize| &self.poids[(debut + e) * n..][..n];
        let (mut quatre, mut combien) = ([0usize; 4], 0);
        for (e, &v) in x.iter().enumerate() {
            if v == 0.0 {
                continue;
            }
            quatre[combien] = e;
            combien += 1;
            if combien == 4 {
                combien = 0;
                let [a, b, c, d] = quatre.map(ligne);
                let [va, vb, vc, vd] = quatre.map(|e| x[e]);
                for i in 0..n {
                    y[i] = y[i] + a[i] * va + b[i] * vb + c[i] * vc + d[i] * vd;
                }
            }
        }
        for &e in &quatre[..combien] {
            self.ajouter(y, debut + e, x[e]);
        }
    }
}

/// tanh, calculé vite. PyTorch utilise la même formule (voir ia/tous.py).
#[inline]
fn plier(y: &mut [f32]) {
    for v in y {
        *v = *v / (1.0 + v.abs());
    }
}

/// Le bas du réseau : les deux lecteurs d'unités, puis les deux couches communes.
#[derive(Clone)]
struct Tronc {
    e: usize,
    c: usize,
    lecteurs: [[Couche; 2]; 2],
    communes: [Couche; 2],
}
impl Tronc {
    fn lire(n: &mut &[f32], e: usize, c: usize) -> Option<Tronc> {
        Some(Tronc {
            e, c,
            lecteurs: [[Couche::lire(n, PAR_UNITE, e)?, Couche::lire(n, e, e)?], [Couche::lire(n, PAR_UNITE, e)?, Couche::lire(n, e, e)?]],
            communes: [Couche::lire(n, 2 * e + COMMUN + PLATEAU * TERRAINS.len(), c)?, Couche::lire(n, c, c)?],
        })
    }
    /// Rend le résumé de chaque carte du deck, et le résumé du match.
    /// manques : ce que change chaque amélioration pas débloquée, si ce réseau le sait.
    fn passer(&self, v: &Vue, manques: Option<&Couche>) -> (Vec<f32>, Vec<f32>) {
        let e = self.e;
        let mut cartes = vec![0.0; 6 * e];
        let mut somme = vec![0.0; 2 * e];
        let (mut a, mut b) = (vec![0.0; e], vec![0.0; e]);
        for (i, u) in v.unites.iter().enumerate() {
            if u[0] == 255 {
                continue;
            }
            let [l1, l2] = &self.lecteurs[i / 6];
            a.copy_from_slice(&l1.biais);
            let nom = u[0] as usize;
            l1.ajouter(&mut a, nom, 1.0);
            for t in 1..4 {
                if u[1] >> t & 1 == 1 {
                    l1.ajouter(&mut a, UNITES + nom * 3 + t - 1, 1.0);
                }
            }
            if let Some(m) = manques.filter(|_| i < 6 && u[1] >> 4 > 0) {
                (1..4).filter(|t| u[1] >> (t + 3) & 1 == 1).for_each(|t| m.ajouter(&mut a, nom * 3 + t - 1, 1.0));
            }
            if u[2] > 0 {
                l1.ajouter(&mut a, UNITES * 4 + u[2] as usize - 1, 1.0);
            }
            let d = UNITES * 4 + GEARS + 20;
            if u[3] < 20 {
                l1.ajouter(&mut a, d - 20 + u[3] as usize, 1.0);
                l1.ajouter(&mut a, d, 1.0);
            }
            if u[4] > 0 {
                l1.ajouter(&mut a, d + 1, 1.0);
                l1.ajouter(&mut a, d + 2, u[4] as f32 / 3.0);
            }
            for (k, x) in [u[5], u[6], u[7], (u[4] > 0) as u8 & u[7]].into_iter().enumerate() {
                if x > 0 {
                    l1.ajouter(&mut a, d + 3 + k, 1.0);
                }
            }
            plier(&mut a);
            b.copy_from_slice(&l2.biais);
            l2.cumuler(&a, 0, &mut b);
            plier(&mut b);
            if i < 6 {
                cartes[i * e..(i + 1) * e].copy_from_slice(&b);
            }
            for (s, x) in somme[i / 6 * e..(i / 6 + 1) * e].iter_mut().zip(&b) {
                *s += x;
            }
        }
        let mut x = self.communes[0].biais.clone();
        self.communes[0].cumuler(&somme, 0, &mut x);
        self.communes[0].cumuler(&v.commun, 2 * e, &mut x);
        for (n, &t) in v.carte.iter().enumerate().filter(|(_, &t)| t > 0) {
            self.communes[0].ajouter(&mut x, 2 * e + COMMUN + n * TERRAINS.len() + t as usize - 1, 1.0);
        }
        plier(&mut x);
        let mut y = self.communes[1].biais.clone();
        self.communes[1].cumuler(&x, 0, &mut y);
        plier(&mut y);
        (cartes, y)
    }
}

#[derive(Clone)]
pub struct Note {
    tronc: Tronc,
    sortie: Couche,
    /// Appris à part (ia/manques.py) : sans amélioration manquante, il ne change rien.
    manques: Option<Couche>,
}
impl Note {
    fn lire(n: &mut &[f32], e: usize, c: usize) -> Option<Note> {
        Some(Note { tronc: Tronc::lire(n, e, c)?, sortie: Couche::lire(n, c, 1)?, manques: None })
    }
    pub fn valeur(&self, v: &Vue) -> f32 {
        let (_, x) = self.tronc.passer(v, self.manques.as_ref());
        let mut y = self.sortie.biais.clone();
        self.sortie.cumuler(&x, 0, &mut y);
        y[0].clamp(-1.0, 1.0)
    }
}

#[derive(Clone)]
pub struct General {
    tronc: Tronc,
    /// Prêt, relancer.
    general: Couche,
    /// Les notes d'une carte : [son résumé + celui du match] -> cachée -> PAR_CARTE.
    carte: [Couche; 2],
    pub note: Note,
    pub juge: Option<Note>,
}

impl General {
    /// Le fichier : MARQUE, taille des lecteurs, taille du reste, puis les couches dans l'ordre. À la fin, le juge, puis ses « manques ».
    pub fn lire(n: &[f32]) -> Option<General> {
        let (e, c) = (*n.get(1)? as usize, *n.get(2)? as usize);
        let mut n = &n[3..];
        let n = &mut n;
        let mut g = General {
            tronc: Tronc::lire(n, e, c)?,
            general: Couche::lire(n, c, 2)?,
            carte: [Couche::lire(n, e + c, e)?, Couche::lire(n, e, PAR_CARTE)?],
            note: Note::lire(n, e, c)?,
            juge: None,
        };
        if !n.is_empty() {
            let mut juge = Note::lire(n, e, c)?;
            if !n.is_empty() {
                juge.manques = Some(Couche::lire(n, UNITES * 3, e)?);
            }
            g.juge = Some(juge);
        }
        n.is_empty().then_some(g)
    }

    /// La note de chaque décision, avant de choisir.
    pub fn notes(&self, v: &Vue) -> Vec<f32> {
        let (cartes, x) = self.tronc.passer(v, None);
        let (e, c) = (self.tronc.e, self.tronc.c);
        let mut o = vec![0.0; ACTIONS];
        let mut y = self.general.biais.clone();
        self.general.cumuler(&x, 0, &mut y);
        (o[PRET], o[RELANCER]) = (y[0], y[1]);
        // La part du match est la même pour les six cartes : calculée une seule fois.
        let mut base = self.carte[0].biais.clone();
        self.carte[0].cumuler(&x, e, &mut base);
        debug_assert_eq!(x.len(), c);
        let mut z = [0.0f32; PAR_CARTE];
        for i in 0..6 {
            let mut y = base.clone();
            self.carte[0].cumuler(&cartes[i * e..(i + 1) * e], 0, &mut y);
            plier(&mut y);
            z.copy_from_slice(&self.carte[1].biais);
            self.carte[1].cumuler(&y, 0, &mut z);
            o[ACHETER + i * 20..ACHETER + i * 20 + 20].copy_from_slice(&z[..20]);
            o[AMELIORER + i * 3..AMELIORER + i * 3 + 3].copy_from_slice(&z[20..23]);
            o[GEAR + i] = z[23];
            o[GEAR + 6 + i] = z[24];
            if i < 2 {
                o[DEPLACER + i * 20..DEPLACER + i * 20 + 20].copy_from_slice(&z[..20]);
            }
            o[JETER + i] = z[25];
        }
        o
    }
}

/// Un deck au hasard : 6 unités différentes et 2 Gears différents. Les deux premières doivent coûter
/// 7 au plus : c'est l'énergie de départ.
pub fn deck_au_hasard(r: &mut Regles, camp: usize, h: &mut Hasard) {
    let mut noms: [u8; UNITES] = std::array::from_fn(|i| i as u8);
    loop {
        for i in 0..6 {
            noms.swap(i, i + h.entier(UNITES - i));
        }
        let cout = |i: usize| r.tarifs[noms[i] as usize];
        if cout(0) + cout(1) <= 7 {
            break;
        }
    }
    for i in 0..6 {
        r.noms[camp][i] = noms[i];
        r.couts[camp][i] = r.tarifs[noms[i] as usize];
    }
    let a = h.entier(GEARS);
    let b = (a + 1 + h.entier(GEARS - 1)) % GEARS;
    r.gears[camp] = [a as u8 + 1, b as u8 + 1];
}
