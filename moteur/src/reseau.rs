//! Le cerveau de Kregg : de petits réseaux. Un pour choisir, un pour estimer ses chances pendant les
//! achats, et un « juge » (facultatif) pour estimer ses chances juste après un combat.

use crate::jeu::{Hasard, Partie, Regles, ACTIONS, VUE};
use crate::tous::{self, General};

#[derive(Clone)]
struct Couche {
    entrees: usize,
    sorties: usize,
    /// Rangés par entrée : on saute d'un coup toutes les entrées à zéro.
    poids: Vec<f32>,
    biais: Vec<f32>,
}

impl Couche {
    fn passer(&self, x: &[f32], y: &mut Vec<f32>) {
        y.clear();
        y.extend_from_slice(&self.biais);
        for (j, &v) in x.iter().enumerate().take(self.entrees) {
            if v != 0.0 {
                let colonne = &self.poids[j * self.sorties..(j + 1) * self.sorties];
                for (s, p) in y.iter_mut().zip(colonne) {
                    *s += p * v;
                }
            }
        }
    }
}

/// Deux genres : le « spécialiste » d'un seul deck, et le « général », qui connaît toutes les unités.
#[derive(Clone)]
pub enum Reseaux {
    Specialiste(Box<Specialiste>),
    General(Box<General>),
}

pub struct Cerveau {
    pub reseaux: Reseaux,
    /// D'autres joueurs, pour imaginer l'adversaire. Leur « note » ne sert pas.
    pub autres: Vec<Cerveau>,
    /// D'autres juges : son avis après un combat est la moyenne du sien et des leurs.
    pub juges: Vec<Cerveau>,
}

#[derive(Clone)]
pub struct Specialiste {
    choix: [Couche; 3],
    note: [Couche; 3],
    juge: Option<[Couche; 3]>,
}

impl Cerveau {
    /// nombres : le fichier cerveau.bin (poids puis biais de chaque couche, choix, note, puis juge).
    pub fn lire(nombres: &[f32]) -> Option<Cerveau> {
        if nombres.first() == Some(&tous::MARQUE) {
            return General::lire(nombres).map(|g| Cerveau { reseaux: Reseaux::General(Box::new(g)), autres: Vec::new(), juges: Vec::new() });
        }
        let taille = |c: usize, s: usize| (VUE + 1) * c + (c + 1) * c + (c + 1) * s;
        let base = |c: usize| taille(c, ACTIONS) + taille(c, 1);
        // Après le juge, il peut y avoir le « choix » d'autres joueurs, pour imaginer des styles différents.
        let (cache, avec_juge, autres) = (0..9).find_map(|n| {
            (8..2049).find_map(|c| {
                let reste = nombres.len().checked_sub(base(c) + n * taille(c, ACTIONS))?;
                (reste == 0 || reste == taille(c, 1)).then_some((c, reste > 0, n))
            })
        })?;
        let mut ici = 0;
        let mut couche = |entrees: usize, sorties: usize| {
            let lignes = &nombres[ici..ici + entrees * sorties];
            ici += entrees * sorties;
            let mut poids = vec![0.0; entrees * sorties];
            for s in 0..sorties {
                for e in 0..entrees {
                    poids[e * sorties + s] = lignes[s * entrees + e];
                }
            }
            let biais = nombres[ici..ici + sorties].to_vec();
            ici += sorties;
            Couche { entrees, sorties, poids, biais }
        };
        let s = Specialiste {
            choix: [couche(VUE, cache), couche(cache, cache), couche(cache, ACTIONS)],
            note: [couche(VUE, cache), couche(cache, cache), couche(cache, 1)],
            juge: avec_juge.then(|| [couche(VUE, cache), couche(cache, cache), couche(cache, 1)]),
        };
        let mut c = Cerveau { reseaux: Reseaux::Specialiste(Box::new(s.clone())), autres: Vec::new(), juges: Vec::new() };
        for _ in 0..autres {
            let choix = [couche(VUE, cache), couche(cache, cache), couche(cache, ACTIONS)];
            let s = Specialiste { choix, note: s.note.clone(), juge: None };
            c.autres.push(Cerveau { reseaux: Reseaux::Specialiste(Box::new(s)), autres: Vec::new(), juges: Vec::new() });
        }
        Some(c)
    }

    pub fn general(&self) -> bool {
        matches!(self.reseaux, Reseaux::General(_))
    }

    /// Les joueurs qu'il imagine en face : lui-même une fois sur deux, sinon un autre style.
    pub fn adversaires(&self) -> Vec<&Cerveau> {
        if self.autres.is_empty() { vec![self] } else { self.autres.iter().flat_map(|a| [self, a]).collect() }
    }

    fn passer(couches: &[Couche; 3], vue: &[f32]) -> Vec<f32> {
        let (mut x, mut y) = (Vec::with_capacity(512), Vec::with_capacity(512));
        couches[0].passer(vue, &mut x);
        x.iter_mut().for_each(|v| *v = v.tanh());
        couches[1].passer(&x, &mut y);
        y.iter_mut().for_each(|v| *v = v.tanh());
        couches[2].passer(&y, &mut x);
        x
    }

    /// Le cerveau « toutes unités », si c'en est un.
    pub fn toutes_unites(&self) -> Option<&General> {
        match &self.reseaux {
            Reseaux::General(g) => Some(g),
            _ => None,
        }
    }

    /// Ses chances, de -1 (perdu) à 1 (gagné).
    pub fn valeur(&self, p: &Partie, r: &Regles, camp: usize) -> f32 {
        match &self.reseaux {
            Reseaux::Specialiste(s) => Self::passer(&s.note, &p.voir(r, camp))[0].clamp(-1.0, 1.0),
            Reseaux::General(g) => g.note.valeur(&tous::voir(p, r, camp)),
        }
    }

    /// Pareil, juste après un combat, quand les nouvelles cartes ne sont pas encore tirées.
    pub fn apres_combat(&self, p: &Partie, r: &Regles, camp: usize) -> f32 {
        let autres: f32 = self.juges.iter().map(|j| j.apres_combat(p, r, camp)).sum();
        (self.son_avis(p, r, camp) + autres) / (1 + self.juges.len()) as f32
    }

    fn son_avis(&self, p: &Partie, r: &Regles, camp: usize) -> f32 {
        match &self.reseaux {
            Reseaux::Specialiste(s) => Self::passer(s.juge.as_ref().unwrap_or(&s.note), &p.voir(r, camp))[0].clamp(-1.0, 1.0),
            Reseaux::General(g) => g.juge.as_ref().unwrap_or(&g.note).valeur(&tous::voir(p, r, camp)),
        }
    }

    /// La part de confiance donnée à chaque décision permise.
    pub fn probabilites(&self, p: &Partie, r: &Regles, camp: usize, permises: &[bool]) -> Vec<f32> {
        let mut s = match &self.reseaux {
            Reseaux::Specialiste(s) => Self::passer(&s.choix, &p.voir(r, camp)),
            Reseaux::General(g) => g.notes(&tous::voir(p, r, camp)),
        };
        let max = s.iter().zip(permises).filter(|(_, &ok)| ok).fold(f32::MIN, |m, (&v, _)| m.max(v));
        let mut total = 0.0;
        for (v, &ok) in s.iter_mut().zip(permises) {
            *v = if ok { (*v - max).exp() } else { 0.0 };
            total += *v;
        }
        s.iter_mut().for_each(|v| *v /= total);
        s
    }
}

/// Tire un numéro au sort, selon les parts données.
pub fn tirer(parts: &[f32], h: &mut Hasard) -> Option<usize> {
    let mut reste = h.part() * parts.iter().sum::<f32>();
    let mut dernier = None;
    for (i, &p) in parts.iter().enumerate() {
        if p > 0.0 {
            dernier = Some(i);
            reste -= p;
            if reste < 0.0 {
                break;
            }
        }
    }
    dernier
}

pub fn prefere(parts: &[f32]) -> usize {
    let mut m = 0;
    for (i, &p) in parts.iter().enumerate() {
        if p > parts[m] {
            m = i;
        }
    }
    m
}
