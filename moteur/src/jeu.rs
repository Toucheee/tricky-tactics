//! Un match complet et ce que Kregg en voit : le jumeau de match.py et de ia/vue.py.
//! Chaque joueur voit le plateau de son côté : ses lignes sont 4 (devant) à 7 (au fond).

use crate::combat::{Combat, Fiche, Pion, CASES};

pub const VUE: usize = 334;
pub const ACTIONS: usize = 198;
pub const PRET: usize = 0;
pub const RELANCER: usize = 1;
pub const ACHETER: usize = 2;
pub const AMELIORER: usize = ACHETER + 6 * 20;
pub const GEAR: usize = AMELIORER + 6 * 3;
pub const DEPLACER: usize = GEAR + 2 * 6;
pub const JETER: usize = DEPLACER + 2 * 20;
/// Une place vide : la carte vient d'être jouée.
pub const VIDE: u8 = 255;
/// Une carte pas encore tirée, dans un match imaginé.
pub const INCONNUE: u8 = 254;
const MAX_DEPLACEMENTS: u8 = 12;
/// Le premier déplacement d'une manche compte tout de suite pour 10 : l'instinct en a donc 3. Avec 12, il
/// promenait ses unités jusqu'à la limite, sans jouer mieux. (Le réseau, lui, lit toujours un nombre sur 12.)
const PREMIER_DEPLACEMENT: u8 = 10;
const MAX_TIERS: u32 = 2;

/// Un petit générateur de nombres au hasard (SplitMix64).
#[derive(Clone)]
pub struct Hasard(pub u64);
impl Hasard {
    pub fn suivant(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    /// Un entier de 0 à n - 1.
    pub fn entier(&mut self, n: usize) -> usize {
        ((self.suivant() >> 32) * n as u64 >> 32) as usize
    }
    /// Un nombre de 0 à 1.
    pub fn part(&mut self) -> f32 {
        (self.suivant() >> 40) as f32 / (1u64 << 24) as f32
    }
}

/// Ce qui ne change pas pendant un match : la carte, le deck de chacun et les chiffres des unités.
#[derive(Clone)]
pub struct Regles {
    pub fiches: Vec<Fiche>,
    pub carte: Vec<u8>,
    /// Pour chaque unité du deck : son numéro dans combat::NOMS, et son coût.
    pub noms: [[u8; 6]; 2],
    pub couts: [[i32; 6]; 2],
    pub gears: [[u8; 2]; 2],
    /// Vrai si personne ne connaît le deck d'en face : seulement ce qu'il a déjà montré.
    pub deck_cache: bool,
    /// Le coût des 24 unités, quand les decks sont tirés au hasard à chaque match (vide sinon).
    pub tarifs: Vec<i32>,
    /// Les cartes possibles, quand chaque match tire la sienne au hasard (vide sinon).
    pub cartes: Vec<Vec<u8>>,
}

impl Regles {
    /// Les cases (0 à 19) où ce camp peut poser une unité, sous forme de bits.
    fn posables(&self, camp: usize) -> u32 {
        (0..20).filter(|&c| {
            let (x, y) = (c % 5, c / 5 + 4);
            let (x, y) = if camp == 1 { (4 - x, 7 - y) } else { (x, y) };
            matches!(self.carte[y * 5 + x], b'.' | b'P')
        }).fold(0, |m, c| m | 1 << c)
    }
}

/// Une unité posée. case : 0 à 19, de devant à gauche à au fond à droite.
#[derive(Clone, Copy, Debug, PartialEq, Default)]
pub struct Piece {
    pub nom: u8,
    pub case: u8,
    pub tiers: u8,
    /// 0 = aucun, 1 ou 2 = le Gear du deck.
    pub gear: u8,
    /// Arrivée dans cette manche : elle peut encore bouger.
    pub neuve: bool,
    pub offerte: bool,
    pub gear_neuf: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Default)]
pub struct Equipe {
    pub pieces: [Piece; 6],
    pub nombre: usize,
}
impl Equipe {
    pub fn liste(&self) -> &[Piece] {
        &self.pieces[..self.nombre]
    }
    pub fn liste_mut(&mut self) -> &mut [Piece] {
        &mut self.pieces[..self.nombre]
    }
    pub fn unite(&self, nom: u8) -> Option<usize> {
        self.liste().iter().position(|p| p.nom == nom)
    }
    fn prises(&self) -> u32 {
        self.liste().iter().fold(0, |m, p| m | 1 << p.case)
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Joueur {
    pub coeurs: i32,
    pub energie: i32,
    pub relances: i32,
    pub main: [u8; 3],
    pub equipe: Equipe,
    /// Les améliorations pas débloquées de ses 6 unités (bits 1, 2, 3). 0 = tout est débloqué.
    pub bloques: [u8; 6],
}

impl Joueur {
    /// Les Gears pas encore posés, un bit par Gear.
    pub fn gears(&self) -> u8 {
        self.equipe.liste().iter().filter(|p| p.gear > 0).fold(3, |m, p| m & !(1 << (p.gear - 1)))
    }
    pub fn tiers_possibles(&self, i: usize) -> impl Iterator<Item = u8> {
        let p = &self.equipe.pieces[i];
        let (tiers, bloques) = (p.tiers, self.bloques[p.nom as usize]);
        (1..4u8).filter(move |t| tiers.count_ones() < MAX_TIERS && (tiers | bloques) >> t & 1 == 0)
    }
}

#[derive(Clone)]
pub struct Partie {
    pub joueurs: [Joueur; 2],
    /// L'équipe de chacun au dernier combat : ce que l'autre a vu.
    pub vus: [Equipe; 2],
    pub manche: i32,
    /// Le gagnant de chaque manche (-1 = égalité).
    pub resultats: [i8; 8],
    pub jouees: usize,
    pub deplacements: [u8; 2],
    pub quittees: [[u32; 6]; 2],
    pub posables: [u32; 2],
}

/// Ordre des cases en partant du fond, comme Match.cases_libres.
const DU_FOND: [u8; 20] = [17, 16, 18, 15, 19, 12, 11, 13, 10, 14, 7, 6, 8, 5, 9, 2, 1, 3, 0, 4];

impl Partie {
    pub fn nouvelle(r: &Regles, h: &mut Hasard) -> Partie {
        let posables = [r.posables(0), r.posables(1)];
        let joueur = |camp: usize| {
            let mut e = Equipe::default();
            for nom in 0..2u8 {
                let case = DU_FOND.into_iter().find(|&c| (posables[camp] & !e.prises()) >> c & 1 == 1).unwrap();
                e.pieces[e.nombre] = Piece { nom, case, neuve: true, offerte: true, ..Piece::default() };
                e.nombre += 1;
            }
            Joueur { coeurs: 3, energie: 7 - r.couts[camp][0] - r.couts[camp][1], relances: 3, main: [VIDE; 3], equipe: e, bloques: [0; 6] }
        };
        let mut p = Partie {
            joueurs: [joueur(0), joueur(1)], vus: [Equipe::default(); 2], manche: 1, resultats: [0; 8],
            jouees: 0, deplacements: [0; 2], quittees: [[0; 6]; 2], posables,
        };
        p.vus = [p.joueurs[0].equipe, p.joueurs[1].equipe];
        p.remplir(0, h);
        p.remplir(1, h);
        p
    }

    /// Filmé : une unité qui a déjà ses 2 améliorations ne sort plus.
    pub fn remplir(&mut self, camp: usize, h: &mut Hasard) {
        let j = &mut self.joueurs[camp];
        let (mut cartes, mut combien) = ([0u8; 6], 0);
        for nom in 0..6u8 {
            if !j.equipe.liste().iter().any(|p| p.nom == nom && p.tiers.count_ones() >= MAX_TIERS) {
                cartes[combien] = nom;
                combien += 1;
            }
        }
        if combien == 0 {
            (cartes, combien) = ([0, 1, 2, 3, 4, 5], 6);
        }
        for c in &mut j.main {
            if *c >= 6 {
                *c = cartes[h.entier(combien as _) as usize];
            }
        }
    }

    pub fn libres(&self, camp: usize) -> u32 {
        self.posables[camp] & !self.joueurs[camp].equipe.prises()
    }

    pub fn acheter(&mut self, r: &Regles, camp: usize, place: usize, case: u8) {
        let j = &mut self.joueurs[camp];
        let nom = j.main[place];
        j.energie -= r.couts[camp][nom as usize];
        j.main[place] = VIDE;
        j.equipe.pieces[j.equipe.nombre] = Piece { nom, case, neuve: true, ..Piece::default() };
        j.equipe.nombre += 1;
    }

    pub fn ameliorer(&mut self, r: &Regles, camp: usize, place: usize, tier: u8) {
        let j = &mut self.joueurs[camp];
        let nom = j.main[place];
        j.energie -= r.couts[camp][nom as usize];
        j.main[place] = VIDE;
        let i = j.equipe.unite(nom).unwrap();
        j.equipe.pieces[i].tiers |= 1 << tier;
    }

    pub fn relancer(&mut self, camp: usize, h: &mut Hasard) {
        self.joueurs[camp].relances -= 1;
        self.joueurs[camp].main = [VIDE; 3];
        self.remplir(camp, h);
    }

    /// Les unités des deux camps, telles que le combat les attend.
    pub fn pions(&self, r: &Regles) -> Vec<Pion> {
        let mut l = Vec::with_capacity(12);
        for camp in 0..2 {
            for p in self.joueurs[camp].equipe.liste() {
                let (x, y) = (p.case as i32 % 5, p.case as i32 / 5 + 4);
                let (x, y) = if camp == 1 { (4 - x, 7 - y) } else { (x, y) };
                l.push(Pion {
                    nom: r.noms[camp][p.nom as usize], camp: camp as u8, x, y, tiers: p.tiers,
                    gear: if p.gear == 0 { 0 } else { r.gears[camp][p.gear as usize - 1] },
                });
            }
        }
        l
    }

    /// Joue le combat. Rend le gagnant et la part de PV qui lui reste.
    pub fn combat(&self, r: &Regles, premier: u8) -> (i8, f32) {
        let (gagnant, pv, _) = self.combat_minute(r, premier);
        (gagnant, pv)
    }

    /// Pareil, avec en plus la durée du combat, en millisecondes.
    pub fn combat_minute(&self, r: &Regles, premier: u8) -> (i8, f32, i64) {
        let mut c = Combat::new(&r.fiches, &self.pions(r), &r.carte, 1, premier);
        let Some(g) = c.jouer() else { return (-1, 0.0, c.t) };
        let (mut pv, mut total) = (0.0, 0);
        for u in c.unites.iter().filter(|u| u.camp == g) {
            pv += u.pv.max(0.0);
            total += u.pv_max;
        }
        (g as i8, pv as f32 / total.max(1) as f32, c.t)
    }

    /// Après le combat. Les cartes jouées sont remplacées par des inconnues : appeler ensuite « remplir ».
    pub fn finir_manche(&mut self, gagnant: i8) {
        self.resultats[self.jouees.min(7)] = gagnant;
        self.jouees += 1;
        for camp in 0..2 {
            let j = &mut self.joueurs[camp];
            let perdu = gagnant != camp as i8;
            j.coeurs -= perdu as i32;
            j.energie += 7 + perdu as i32;
            j.relances += 2;
            j.main.iter_mut().filter(|c| **c == VIDE).for_each(|c| *c = INCONNUE);
            for p in j.equipe.liste_mut() {
                p.neuve = false;
                p.gear_neuf = false;
            }
            self.vus[camp] = j.equipe;
        }
        self.manche += 1;
        self.deplacements = [0; 2];
        self.quittees = [[0; 6]; 2];
    }

    pub fn finie(&self) -> bool {
        self.joueurs[0].coeurs <= 0 || self.joueurs[1].coeurs <= 0
    }

    /// 1 = ce camp a gagné le match, -1 = perdu, 0 = égalité.
    pub fn note(&self, camp: usize) -> f32 {
        match (self.joueurs[camp].coeurs > 0, self.joueurs[1 - camp].coeurs > 0) {
            (true, false) => 1.0,
            (false, true) => -1.0,
            _ => 0.0,
        }
    }

    /// L'énergie de l'autre, calculée avec ce que ce camp a vu.
    pub fn energie_adverse(&self, r: &Regles, camp: usize) -> i32 {
        let autre = 1 - camp;
        let recu: i32 = 7 + self.resultats[..self.jouees].iter().map(|&g| 7 + (g != autre as i8) as i32).sum::<i32>();
        recu - self.vus[autre].liste().iter().map(|p| r.couts[autre][p.nom as usize] * (1 + p.tiers.count_ones() as i32)).sum::<i32>()
    }

    // --- Ce que Kregg voit et peut faire (vue.py)

    /// Les nombres donnés au réseau. Une carte pas encore tirée compte pour un sixième de chaque unité.
    pub fn voir(&self, r: &Regles, camp: usize) -> [f32; VUE] {
        let j = &self.joueurs[camp];
        let mut o = [0.0; VUE];
        o[self.manche.min(5) as usize - 1] = 1.0;
        o[5 + (j.coeurs - 1).max(0) as usize] = 1.0;
        o[8 + (self.joueurs[1 - camp].coeurs - 1).max(0) as usize] = 1.0;
        o[11] = (j.energie as f64 / 10.0) as f32;
        o[12] = (j.relances as f64 / 6.0) as f32;
        o[13] = (self.energie_adverse(r, camp) as f64 / 10.0) as f32;
        for nom in j.main {
            if nom == INCONNUE {
                for i in 0..6 {
                    o[14 + i] += 0.5 / 6.0;
                }
            } else if nom != VIDE {
                o[14 + nom as usize] += 0.5;
            }
        }
        for g in 0..2 {
            o[20 + g] = (j.gears() >> g & 1) as f32;
            o[22 + g] = (self.deplacements[camp] as f64 / MAX_DEPLACEMENTS as f64) as f32;
        }
        for n in 0..self.jouees.min(5) {
            o[24 + n * 2 + (self.resultats[n] != camp as i8) as usize] = 1.0;
        }
        for (d, equipe) in [(34, &j.equipe), (184, &self.vus[1 - camp])] {
            for p in equipe.liste() {
                let k = d + p.nom as usize * 25;
                // L'équipe adverse est notée de son côté : vue d'ici, sa gauche est à droite.
                let case = if d == 34 { p.case } else { p.case / 5 * 5 + 4 - p.case % 5 };
                o[k + case as usize] = 1.0;
                for t in 1..4 {
                    o[k + 19 + t] = (p.tiers >> t & 1) as f32;
                }
                if p.gear > 0 {
                    o[k + 22 + p.gear as usize] = 1.0;
                }
            }
        }
        o
    }

    /// Combien d'unités l'instinct peut encore déplacer dans cette manche.
    pub fn deplacements_restants(&self, camp: usize) -> usize {
        match self.deplacements[camp] {
            0 => (MAX_DEPLACEMENTS - PREMIER_DEPLACEMENT) as usize + 1,
            n => (MAX_DEPLACEMENTS - n) as usize,
        }
    }

    pub fn permises(&self, r: &Regles, camp: usize) -> [bool; ACTIONS] {
        let j = &self.joueurs[camp];
        let mut m = [false; ACTIONS];
        m[PRET] = true;
        m[RELANCER] = j.relances > 0;
        let libres = self.libres(camp);
        for nom in 0..6 {
            let u = j.equipe.unite(nom as u8);
            if j.main.contains(&(nom as u8)) && r.couts[camp][nom] <= j.energie {
                if let Some(i) = u {
                    for t in j.tiers_possibles(i) {
                        m[AMELIORER + nom * 3 + t as usize - 1] = true;
                    }
                } else {
                    for c in 0..20 {
                        m[ACHETER + nom * 20 + c] = libres >> c & 1 == 1;
                    }
                    m[JETER + nom] = true;
                }
            }
            let Some(i) = u else { continue };
            let p = &j.equipe.pieces[i];
            if self.deplacements[camp] < MAX_DEPLACEMENTS && p.neuve {
                let debut = if p.offerte { DEPLACER } else { ACHETER } + nom * 20;
                for c in 0..20 {
                    m[debut + c] = (libres & !self.quittees[camp][nom]) >> c & 1 == 1;
                }
            }
            if p.gear == 0 {
                for g in 0..2 {
                    m[GEAR + g * 6 + nom] = j.gears() >> g & 1 == 1;
                }
            }
        }
        m
    }

    fn deplacer(&mut self, camp: usize, nom: usize, case: u8) {
        let i = self.joueurs[camp].equipe.unite(nom as u8).unwrap();
        let p = &mut self.joueurs[camp].equipe.pieces[i];
        self.quittees[camp][nom] |= 1 << p.case;
        p.case = case;
        self.deplacements[camp] = (self.deplacements[camp] + 1).max(PREMIER_DEPLACEMENT);
    }

    fn place(&self, camp: usize, nom: usize) -> usize {
        self.joueurs[camp].main.iter().position(|&c| c == nom as u8).unwrap()
    }

    /// Fait une décision permise. Rend true si ce joueur est prêt.
    pub fn jouer(&mut self, r: &Regles, camp: usize, action: usize, h: &mut Hasard) -> bool {
        if (ACHETER..AMELIORER).contains(&action) {
            let (nom, c) = ((action - ACHETER) / 20, ((action - ACHETER) % 20) as u8);
            if self.joueurs[camp].equipe.unite(nom as u8).is_some() {
                self.deplacer(camp, nom, c);
                return false;
            }
            self.quittees[camp] = [0; 6];
            self.acheter(r, camp, self.place(camp, nom), c);
            return false;
        }
        if (DEPLACER..JETER).contains(&action) {
            self.deplacer(camp, (action - DEPLACER) / 20, ((action - DEPLACER) % 20) as u8);
            return false;
        }
        self.quittees[camp] = [0; 6];
        if action == PRET {
            return true;
        }
        if action == RELANCER {
            self.relancer(camp, h);
        } else if action < GEAR {
            let (nom, t) = ((action - AMELIORER) / 3, (action - AMELIORER) % 3 + 1);
            self.ameliorer(r, camp, self.place(camp, nom), t as u8);
        } else if action < DEPLACER {
            let (g, nom) = ((action - GEAR) / 6, (action - GEAR) % 6);
            let i = self.joueurs[camp].equipe.unite(nom as u8).unwrap();
            let p = &mut self.joueurs[camp].equipe.pieces[i];
            p.gear = g as u8 + 1;
            p.gear_neuf = true;
        } else {
            let place = self.place(camp, action - JETER);
            self.joueurs[camp].main[place] = VIDE;
        }
        false
    }
}

const _: () = assert!(CASES == 40);
