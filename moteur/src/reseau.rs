//! Le cerveau de l'IA : de petits réseaux. Un pour choisir, un pour estimer ses chances pendant les
//! achats, et un « juge » (facultatif) pour estimer ses chances juste après un combat.

use crate::jeu::{Hasard, ACTIONS, VUE};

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

pub struct Cerveau {
    choix: [Couche; 3],
    note: [Couche; 3],
    juge: Option<[Couche; 3]>,
    /// D'autres joueurs, pour imaginer l'adversaire. Leur « note » ne sert pas.
    pub autres: Vec<Cerveau>,
}

impl Cerveau {
    /// nombres : le fichier cerveau.bin (poids puis biais de chaque couche, choix, note, puis juge).
    pub fn lire(nombres: &[f32]) -> Option<Cerveau> {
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
        let mut c = Cerveau {
            choix: [couche(VUE, cache), couche(cache, cache), couche(cache, ACTIONS)],
            note: [couche(VUE, cache), couche(cache, cache), couche(cache, 1)],
            juge: avec_juge.then(|| [couche(VUE, cache), couche(cache, cache), couche(cache, 1)]),
            autres: Vec::new(),
        };
        for _ in 0..autres {
            let choix = [couche(VUE, cache), couche(cache, cache), couche(cache, ACTIONS)];
            c.autres.push(Cerveau { choix, note: c.note.clone(), juge: None, autres: Vec::new() });
        }
        Some(c)
    }

    /// Les joueurs qu'elle imagine en face : elle-même une fois sur deux, sinon un autre style.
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

    /// Ses chances, de -1 (perdu) à 1 (gagné).
    pub fn valeur(&self, vue: &[f32]) -> f32 {
        Self::passer(&self.note, vue)[0].clamp(-1.0, 1.0)
    }

    /// Pareil, juste après un combat, quand les nouvelles cartes ne sont pas encore tirées.
    pub fn apres_combat(&self, vue: &[f32]) -> f32 {
        Self::passer(self.juge.as_ref().unwrap_or(&self.note), vue)[0].clamp(-1.0, 1.0)
    }

    /// La part de confiance donnée à chaque décision permise.
    pub fn probabilites(&self, vue: &[f32], permises: &[bool]) -> Vec<f32> {
        let mut s = Self::passer(&self.choix, vue);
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
