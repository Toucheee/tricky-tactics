//! Avant de se dire prêt, Kregg relit ses places : il imagine plusieurs équipes que l'adversaire pourrait
//! poser, avec seulement ce qu'il a le droit de savoir, et essaie chaque unité neuve sur les autres cases.
//!
//! Ses achats, ses améliorations et ses relances ne changent pas : son style reste le sien. Comme les
//! équipes imaginées sont variées, il garde des places solides contre plusieurs jeux, pas contre un seul.

use crate::jeu::*;
use crate::recherche::{imaginer_deck, instinct, sans_secret};
use crate::reseau::Cerveau;

/// Une équipe adverse imaginée, et qui agit en premier.
pub struct Imagine {
    match_: Partie,
    regles: Regles,
    premier: u8,
}

pub fn imaginer(p: &Partie, r: &Regles, camp: usize, cerveau: &Cerveau, combien: usize, h: &mut Hasard) -> Vec<Imagine> {
    let autre = 1 - camp;
    (0..combien).map(|k| {
        let regles = imaginer_deck(r, &p.vus[autre], autre, h);
        let mut m = sans_secret(p, r, camp);
        m.joueurs[autre].main = [INCONNUE; 3];
        m.remplir(autre, h);
        instinct(&mut m, &regles, autre, cerveau, h, false, true);
        Imagine { match_: m, regles, premier: (k % 2) as u8 }
    }).collect()
}

/// La part des combats gagnés par cette équipe contre les équipes imaginées.
pub fn solidite(equipe: &Equipe, camp: usize, contre: &mut [Imagine]) -> f32 {
    let mut points = 0.0;
    for i in contre.iter_mut() {
        i.match_.joueurs[camp].equipe = *equipe;
        points += match i.match_.combat(&i.regles, i.premier).0 {
            g if g == camp as i8 => 1.0,
            _ => 0.0,
        };
    }
    points / contre.len().max(1) as f32
}

/// Déplace ses unités neuves si c'est nettement mieux contre l'ensemble des équipes imaginées.
/// Rend la solidité avant et après, estimées sur ces mêmes équipes.
pub fn relire(p: &mut Partie, r: &Regles, camp: usize, cerveau: &Cerveau, combien: usize, h: &mut Hasard) -> (f32, f32) {
    let mut contre = imaginer(p, r, camp, cerveau, combien, h);
    let avant = solidite(&p.joueurs[camp].equipe, camp, &mut contre);
    let mut mieux = (avant, p.joueurs[camp].equipe);
    // Il faut un gain clair, sinon il préférerait des hasards à son instinct.
    let seuil = 1.5 / combien as f32;
    for _ in 0..2 {
        let depart = mieux;
        for i in 0..depart.1.nombre {
            if !depart.1.pieces[i].neuve {
                continue;
            }
            let mut m = p.clone();
            m.joueurs[camp].equipe = depart.1;
            for case in (0..20u8).filter(|&c| m.libres(camp) >> c & 1 == 1) {
                let mut essai = depart.1;
                essai.pieces[i].case = case;
                let s = solidite(&essai, camp, &mut contre);
                if s > mieux.0.max(depart.0 + seuil) {
                    mieux = (s, essai);
                }
            }
        }
        if mieux.0 <= depart.0 {
            break;
        }
    }
    p.joueurs[camp].equipe = mieux.1;
    (avant, mieux.0)
}
