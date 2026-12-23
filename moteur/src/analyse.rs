//! Kregg analyse une position en continu, comme un moteur d'échecs : on l'appelle par petits bouts de temps, et ses idées
//! s'améliorent à chaque fois. Utilisé par la page du simulateur (static/analyse.js).
//!
//! 1. Chaque achat possible est une « ligne ». Il cherche surtout dans les meilleures, sans abandonner les autres.
//! 2. Une idée est essayée contre quelques équipes adverses, puis de plus en plus. Dès qu'elle paraît moins bonne que la
//!    meilleure de sa ligne, il la met de côté : il peut ainsi en essayer beaucoup. Quand il ne trouve plus rien de neuf,
//!    il reprend celles qui ont peut-être été écartées trop tôt.
//! 3. Les chances montrées viennent d'autres équipes, le « jury » : une idée qui a eu de la chance pendant la recherche
//!    ne garde donc pas cet avantage.
//!
//! Plusieurs copies cherchent en même temps. Elles imaginent les mêmes équipes pour chercher (« commune »), mais se partagent
//! les idées et le jury. La page (static/analyse.js) rassemble tout.

use std::collections::HashSet;

use crate::jeu::*;
use crate::recherche::*;
use crate::reseau::Cerveau;

/// Ce que l'on sait de l'adversaire.
pub const DECK_INCONNU: i32 = 0;
pub const DECK_CONNU: i32 = 1;
/// Son équipe ne changera plus.
pub const EQUIPE_FIXE: i32 = 2;
/// Pareil, mais il n'y a pas de match autour : seul ce combat compte.
pub const COMBAT_SEUL: i32 = 3;

const LIGNES: usize = 6;            // achats différents montrés
const GARDEES: usize = 4;           // idées gardées dans chaque ligne
const DEBUTS: usize = 3;            // premières idées pour chaque achat
const JURY_RELANCE: usize = 32;     // équipes du jury pour noter une main imaginée
const MAINS: usize = 60;            // mains imaginées par une copie qui n'a plus rien d'autre à faire
const PART_RELANCE: f32 = 0.25;     // part du travail pour savoir si relancer vaut le coup

#[derive(Clone)]
struct Idee {
    joueur: Joueur,
    notes: Vec<f32>,
    jury: Vec<f32>,
    /// Combats gagnés devant le jury : 1, ou 0,5 pour une égalité.
    gagnes: f32,
}
impl Idee {
    fn new(joueur: Joueur) -> Self {
        Idee { joueur, notes: Vec::new(), jury: Vec::new(), gagnes: 0.0 }
    }
    fn force(&self) -> f32 {
        moyenne(&self.notes)
    }
}

/// Une relance depuis ce joueur : ce que valent les mains imaginées.
struct Espoir {
    joueur: Joueur,
    notes: Vec<f32>,
}

/// Une idée mise de côté. espoir : ce qu'elle peut encore valoir de plus que la meilleure de toutes, si elle a manqué de chance.
struct Ecartee {
    idee: Idee,
    espoir: f32,
}

pub struct Analyse {
    r: Regles,
    base: Partie,
    camp: usize,
    mode: i32,
    commune: u64,
    /// Cette copie est la numéro « rang » sur « copies ».
    rang: usize,
    copies: usize,
    h: Hasard,
    recherche: Vec<Adverse>,
    jury: Vec<Adverse>,
    /// Les achats possibles, chacun avec le joueur qui les fait : lui, ou lui après avoir revendu des unités de cette manche.
    achats: Vec<(Joueur, Achats)>,
    debuts: usize,
    /// Une liste d'idées par achat, la meilleure d'abord.
    lignes: Vec<Vec<Idee>>,
    ecartees: Vec<Ecartee>,
    actuel: Idee,
    /// Les idées que la page demande de noter devant le jury.
    jugees: Vec<Idee>,
    espoirs: Vec<Espoir>,
    vues: HashSet<u64>,
    recues: HashSet<u64>,
    pub combats: usize,
    pour_relances: usize,
    /// Essais d'affilée qui n'ont rien donné de neuf.
    vains: usize,
}

fn moyenne(l: &[f32]) -> f32 {
    l.iter().sum::<f32>() / l.len().max(1) as f32
}

fn empreinte(j: &Joueur) -> u64 {
    let mut l: Vec<[u8; 4]> = j.equipe.liste().iter().map(|p| [p.nom, p.case, p.tiers, p.gear]).collect();
    l.sort();
    let h = l.iter().flatten().fold(0xcbf2_9ce4_8422_2325, |h: u64, &o| (h ^ o as u64).wrapping_mul(0x0100_0000_01b3));
    h ^ h >> 29
}

/// Lui, puis lui après chaque revente possible : toute unité achetée dans la manche peut être revendue, au prix payé.
/// Les deux unités de départ ne se revendent pas. Voir « revendre » dans match.py.
fn reventes(j: &Joueur, couts: &[i32; 6], mode: i32) -> Vec<Joueur> {
    let mut l = vec![*j];
    if mode == COMBAT_SEUL {
        return l;
    }
    for p in j.equipe.liste().iter().filter(|p| p.neuve && !p.offerte) {
        for avant in l.clone() {
            let mut k = avant;
            let reste: Vec<_> = avant.equipe.liste().iter().filter(|q| q.nom != p.nom).copied().collect();
            k.equipe = Equipe { nombre: reste.len(), ..Default::default() };
            k.equipe.liste_mut().copy_from_slice(&reste);
            k.energie += couts[p.nom as usize] * (1 + p.tiers.count_ones() as i32);
            l.push(k);
        }
    }
    l
}

/// Donne aux unités de j les cases et les Gears qu'elles ont dans une autre idée.
fn imiter(j: &Joueur, modele: &Joueur) -> Joueur {
    let mut k = *j;
    for p in k.equipe.liste_mut() {
        if let Some(i) = modele.equipe.unite(p.nom) {
            let m = &modele.equipe.pieces[i];
            if p.neuve {
                p.case = m.case;
            }
            if p.gear == 0 || p.gear_neuf {
                (p.gear, p.gear_neuf) = (m.gear, m.gear_neuf);
            }
        }
    }
    if coherent(&k) { k } else { *j }
}

/// Un combat contre cette équipe. Rend la note (la suite du match, ou le combat seul), puis 1 s'il est gagné.
fn affronter(r: &Regles, c: &Cerveau, base: &Partie, camp: usize, mode: i32, j: &Joueur, a: &Adverse) -> (f32, f32) {
    let r = a.regles.as_ref().unwrap_or(r);
    let mut m = base.clone();
    m.joueurs[camp] = *j;
    m.joueurs[1 - camp] = a.joueur;
    let (gagnant, reste) = m.combat(r, a.premier);
    let (marge, victoire) = if gagnant == camp as i8 { (reste, 1.0) } else { (-reste, if gagnant < 0 { 0.5 } else { 0.0 }) };
    if mode == COMBAT_SEUL {
        return (victoire - 0.5 + 0.5 * marge, victoire);
    }
    m.finir_manche(gagnant);
    let suite = if m.finie() { m.note(camp) } else { c.apres_combat(&m, r, camp) };
    (suite + 0.03 * marge, victoire)
}

impl Analyse {
    /// p : la position telle que ce joueur la connaît. commune : le même nombre pour toutes les copies.
    #[allow(clippy::too_many_arguments)]
    pub fn new(r: &Regles, p: &Partie, camp: usize, mode: i32, rang: usize, copies: usize, commune: u64, propre: u64) -> Self {
        let mut r = r.clone();
        r.deck_cache = mode == DECK_INCONNU;
        let mut base = sans_secret(p, &r, camp);
        base.deplacements = [0; 2];
        base.quittees = [[0; 6]; 2];
        let achats = reventes(&base.joueurs[camp], &r.couts[camp], mode).into_iter()
            .flat_map(|j| tous_les_achats(&j, &r.couts[camp]).into_iter().map(move |a| (j, a))).collect();
        let actuel = Idee::new(base.joueurs[camp]);
        Analyse {
            r, camp, mode, commune, rang, copies: copies.max(1), h: Hasard(propre), recherche: Vec::new(), jury: Vec::new(), achats, debuts: 0,
            lignes: Vec::new(), ecartees: Vec::new(), actuel, jugees: Vec::new(), espoirs: Vec::new(), vues: HashSet::new(), recues: HashSet::new(),
            combats: 0, pour_relances: 0, vains: 0, base,
        }
    }

    /// L'équipe adverse numéro n. Elle ne dépend que de son numéro : toutes les copies ont les mêmes.
    fn adverse(&self, c: &Cerveau, n: usize, jury: bool) -> Adverse {
        if self.mode >= EQUIPE_FIXE {
            return Adverse { joueur: self.base.joueurs[1 - self.camp], premier: n as u8 % 2, regles: None };
        }
        let mut h = Hasard(self.commune ^ (n as u64 * 2 + jury as u64).wrapping_mul(0xD6E8_FEB8_6659_FD93));
        h.0 = h.suivant();
        Recherche::new(&self.r, c, Reglages::default()).imaginer_une(&self.base, self.camp, n, &mut h)
    }

    fn noter(&mut self, c: &Cerveau, idee: &mut Idee, jusqua: usize) {
        for a in &self.recherche[idee.notes.len().min(jusqua)..jusqua] {
            idee.notes.push(affronter(&self.r, c, &self.base, self.camp, self.mode, &idee.joueur, a).0);
            self.combats += 1;
        }
    }

    fn passer_au_jury(&mut self, c: &Cerveau, idee: &mut Idee, jusqua: usize) {
        for a in &self.jury[idee.jury.len().min(jusqua)..jusqua] {
            let (note, victoire) = affronter(&self.r, c, &self.base, self.camp, self.mode, &idee.joueur, a);
            idee.jury.push(note);
            idee.gagnes += victoire;
            self.combats += 1;
        }
    }

    /// Plus d'équipes adverses : les idées gardées les affrontent aussi. jury : la part de cette copie.
    fn grandir(&mut self, c: &Cerveau, recherche: usize, jury: usize) {
        let (recherche, jury) = if self.mode >= EQUIPE_FIXE { (2, 2) } else { (recherche.max(8), jury.max(8)) };
        while self.jury.len() < jury {
            // Une équipe adverse décidée d'avance : le même jury pour tous. Sinon, chaque copie a le sien.
            let n = self.jury.len();
            let a = self.adverse(c, if self.mode >= EQUIPE_FIXE { n } else { n * self.copies + self.rang }, true);
            self.jury.push(a);
        }
        if self.recherche.len() >= recherche {
            return;
        }
        while self.recherche.len() < recherche {
            let a = self.adverse(c, self.recherche.len(), false);
            self.recherche.push(a);
        }
        let mut lignes = std::mem::take(&mut self.lignes);
        for (n, ligne) in lignes.iter_mut().enumerate() {
            ligne.truncate(if n < LIGNES { GARDEES } else { 1 });
            for idee in ligne.iter_mut() {
                self.noter(c, idee, recherche);
            }
        }
        self.lignes = lignes;
        self.vains = 0;
        self.trier();
    }

    fn trier(&mut self) {
        for l in &mut self.lignes {
            l.sort_by(|a, b| b.force().total_cmp(&a.force()));
        }
        self.lignes.sort_by(|a, b| b[0].force().total_cmp(&a[0].force()));
    }

    /// Continue d'essayer une idée. Elle est mise de côté dès qu'elle paraît moins bonne que la meilleure de sa ligne, sauf si
    /// elle est « sure ».
    fn courir(&mut self, c: &Cerveau, mut idee: Idee, sure: bool) {
        let total = self.recherche.len();
        let ici = self.lignes.iter().position(|l| memes_achats(&l[0].joueur, &idee.joueur));
        if let Some(i) = ici {
            let mut n = (idee.notes.len() * 2).max(4);
            while !sure && n < 2 * total {
                self.noter(c, &mut idee, n.min(total));
                let ecarts: Vec<f32> = idee.notes.iter().zip(&self.lignes[i][0].notes).map(|(a, b)| a - b).collect();
                let m = moyenne(&ecarts);
                let hasard = (ecarts.iter().map(|e| (e - m).powi(2)).sum::<f32>() / ecarts.len() as f32).max(0.05) / ecarts.len() as f32;
                if m + hasard.sqrt() < 0.0 || n >= total && m <= 0.0 {
                    if self.mode < EQUIPE_FIXE {
                        let espoir = self.lignes[i][0].force() - self.lignes[0][0].force() + m + 2.0 * hasard.sqrt();
                        self.ecartees.push(Ecartee { idee, espoir });
                    }
                    return;
                }
                n *= 2;
            }
        }
        self.noter(c, &mut idee, total);
        let joueur = idee.joueur;
        match ici {
            Some(i) => {
                self.lignes[i].push(idee);
                self.trier();
                self.lignes.iter_mut().find(|l| memes_achats(&l[0].joueur, &joueur)).unwrap().truncate(GARDEES);
            }
            None => {
                self.lignes.push(vec![idee]);
                self.trier();
            }
        }
    }

    /// Essaie une nouvelle idée. Rend faux si elle a déjà été essayée, ou si c'est plutôt le travail d'une autre copie.
    fn essayer(&mut self, c: &Cerveau, joueur: Joueur) -> bool {
        let e = empreinte(&joueur);
        if self.vues.contains(&e) || e as usize % self.copies != self.rang && self.vains < 200 && self.h.entier(6) > 0 {
            return false;
        }
        self.vues.insert(e);
        self.courir(c, Idee::new(joueur), false);
        true
    }

    /// Une première idée pour cet achat, avec les cases que l'instinct propose.
    fn debuter(&mut self, c: &Cerveau) {
        let n = self.debuts;
        self.debuts += 1;
        let mut m = self.base.clone();
        if n > 0 {
            let (joueur, achats) = self.achats[(n - 1) % self.achats.len()].clone();
            m.joueurs[self.camp] = joueur;
            Recherche::new(&self.r, c, Reglages::default()).acheter(&mut m, self.camp, &achats, None, &mut self.h);
        }
        let seulement = m.joueurs[self.camp];
        if n > 0 {
            instinct(&mut m, &self.r, self.camp, c, &mut self.h, false, false);
        }
        // L'instinct a pu acheter autre chose en plus : on garde aussi l'achat prévu.
        let complet = m.joueurs[self.camp];
        for j in [complet, imiter(&seulement, &complet)] {
            if self.vues.insert(empreinte(&j)) {
                self.courir(c, Idee::new(j), false);
            }
        }
    }

    /// Change un peu une des bonnes idées.
    fn varier(&mut self, c: &Cerveau) -> bool {
        let hasard = |n: usize, h: &mut Hasard| (0..n).find(|_| h.entier(20) < 9).unwrap_or(0);
        let ligne = hasard(self.lignes.len(), &mut self.h);
        let idee = hasard(self.lignes[ligne].len(), &mut self.h);
        let mut m = self.base.clone();
        m.joueurs[self.camp] = self.lignes[ligne][idee].joueur;
        if ligne > 0 && self.h.entier(8) == 0 {
            m.joueurs[self.camp] = imiter(&m.joueurs[self.camp], &self.lignes[0][0].joueur);
        } else {
            // Quand tout ce qui est proche a déjà été essayé, il change plus de choses à la fois.
            for _ in 0..1 + self.h.entier(2) + 2 * (self.h.entier(12) == 0) as usize + self.vains / 300 {
                if self.h.entier(4) == 0 { changer_gear(&mut m.joueurs[self.camp], &mut self.h) } else { bouger(&mut m, self.camp, &mut self.h) }
            }
        }
        self.essayer(c, m.joueurs[self.camp])
    }

    /// Redonne sa chance à l'idée écartée qui a le plus d'espoir.
    fn reprendre(&mut self, c: &Cerveau) -> bool {
        let total = self.recherche.len();
        let meilleure = (0..self.ecartees.len()).filter(|&i| self.ecartees[i].idee.notes.len() < total && self.ecartees[i].espoir > 0.0)
            .max_by(|&a, &b| self.ecartees[a].espoir.total_cmp(&self.ecartees[b].espoir));
        let Some(i) = meilleure else { return false };
        let e = self.ecartees.swap_remove(i);
        self.courir(c, e.idee, false);
        true
    }

    /// Imagine une main après une relance : tout de suite, ou après les achats de sa meilleure ligne.
    fn relancer(&mut self, c: &Cerveau) {
        let avant = self.combats;
        let base = self.base.joueurs[self.camp];
        let mut choix = vec![base];
        if let Some(l) = self.lignes.first().filter(|l| l[0].joueur.energie != base.energie && l[0].joueur.energie >= 2) {
            choix.push(l[0].joueur);
        }
        // La moins essayée des deux.
        let combien = |j: &Joueur| self.espoirs.iter().find(|e| memes_achats(&e.joueur, j)).map_or(0, |e| e.notes.len());
        let joueur = choix.into_iter().min_by_key(combien).unwrap();
        let mut m = self.base.clone();
        m.joueurs[self.camp] = joueur;
        m.relancer(self.camp, &mut self.h);
        let mut r = Recherche::new(&self.r, c, Reglages::default());
        let trouve = r.chercher(&m, self.camp, &self.recherche[..self.recherche.len().min(24)], 120, &mut self.h).joueur;
        self.combats += r.combats;
        let mut idee = Idee::new(trouve);
        let n = self.jury.len().min(JURY_RELANCE);
        self.passer_au_jury(c, &mut idee, n);
        let note = moyenne(&idee.jury);
        match self.espoirs.iter_mut().find(|e| memes_achats(&e.joueur, &joueur)) {
            Some(e) => {
                e.joueur = joueur;
                e.notes.push(note);
            }
            None => self.espoirs.push(Espoir { joueur, notes: vec![note] }),
        }
        self.pour_relances += self.combats - avant;
    }

    /// Les meilleures idées de toutes les copies : cette copie les note devant son jury, et cherche aussi à partir d'elles.
    pub fn juger(&mut self, c: &Cerveau, joueurs: &[Joueur]) {
        let anciennes = std::mem::take(&mut self.jugees);
        self.jugees = joueurs.iter().map(|j| anciennes.iter().find(|i| i.joueur.equipe == j.equipe).cloned().unwrap_or(Idee::new(*j))).collect();
        for j in joueurs {
            let e = empreinte(j);
            if self.recues.insert(e) && !self.lignes.iter().flatten().any(|i| empreinte(&i.joueur) == e) {
                self.vues.insert(e);
                self.ecartees.retain(|x| empreinte(&x.idee.joueur) != e);
                self.courir(c, Idee::new(*j), true);
            }
        }
    }

    pub fn joueur(&self) -> &Joueur {
        &self.base.joueurs[self.camp]
    }

    /// Cherche pendant environ « combats » combats. Rend vrai s'il n'a plus rien d'utile à essayer.
    pub fn avancer(&mut self, c: &Cerveau, combats: usize, recherche: usize, jury: usize) -> bool {
        let fin = self.combats + combats;
        self.grandir(c, recherche, jury);
        // Le jury note d'abord la position telle quelle et les meilleures idées.
        let mut a_noter = std::mem::take(&mut self.jugees);
        a_noter.push(self.actuel.clone());
        for idee in &mut a_noter {
            self.passer_au_jury(c, idee, self.jury.len());
        }
        self.actuel = a_noter.pop().unwrap();
        self.jugees = a_noter;
        let (base, mut rien) = (*self.joueur(), 0);
        let relancable = self.mode != COMBAT_SEUL && base.relances > 0 && base.energie >= 2;
        while self.combats < fin && rien < 200 {
            if self.debuts <= self.achats.len() * DEBUTS {
                self.debuter(c);
            } else if relancable && self.combats > 400 && (self.pour_relances as f32) < PART_RELANCE * self.combats as f32 {
                self.relancer(c);
            } else if relancable && self.vains >= 1500 && self.espoirs.iter().map(|e| e.notes.len()).sum::<usize>() < MAINS {
                self.relancer(c);           // plus rien d'autre à faire : autant mieux connaître les relances
            } else if (self.vains >= 200 || self.h.entier(5) == 0) && self.reprendre(c) {
                rien = 0;
            } else if self.varier(c) {
                (self.vains, rien) = (0, 0);
            } else {
                self.vains += 1;
                rien += (self.vains > 1500) as usize;
            }
        }
        rien >= 200
    }

    /// Pour la page : la position telle quelle, les meilleures lignes, les idées jugées, puis les relances. Les notes vont de
    /// 0 à 10 000 : ses chances de gagner.
    pub fn ecrire(&self, epuise: bool, joueur: &dyn Fn(&mut Vec<i32>, &Joueur)) -> Vec<i32> {
        let chances = |v: f32| ((v.clamp(-1.0, 1.0) + 1.0) * 5000.0) as i32;
        let jugee = |i: &Idee| [i.jury.len() as i32, chances(moyenne(&i.jury)), (i.gagnes / i.jury.len().max(1) as f32 * 10000.0) as i32];
        let mut l = vec![self.combats as i32, self.recherche.len() as i32, epuise as i32];
        l.extend(jugee(&self.actuel));
        let montrees: Vec<&Idee> = self.lignes.iter().take(LIGNES).flat_map(|l| l.iter().take(2)).collect();
        l.push(montrees.len() as i32);
        for i in montrees {
            l.push(chances(i.force()));
            joueur(&mut l, &i.joueur);
        }
        l.push(self.jugees.len() as i32);
        for i in &self.jugees {
            l.extend(jugee(i));
            joueur(&mut l, &i.joueur);
        }
        // La note de la meilleure idée devant les mêmes équipes que les mains imaginées, pour comparer.
        let n = self.jury.len().min(JURY_RELANCE);
        l.extend([self.jugees.first().filter(|i| i.jury.len() >= n).map_or(-1, |i| chances(moyenne(&i.jury[..n]))), self.espoirs.len() as i32]);
        for e in &self.espoirs {
            let m = moyenne(&e.notes);
            let variance = e.notes.iter().map(|v| (v - m).powi(2)).sum::<f32>() / e.notes.len() as f32;
            l.extend([e.notes.len() as i32, chances(m), (variance.sqrt() * 5000.0) as i32]);
            joueur(&mut l, &e.joueur);
        }
        l
    }
}
