//! La porte d'entrée du moteur, pour Python (moteur.py) et pour le navigateur (moteur.js).
//! Tout passe par des tableaux de nombres : pas besoin d'autre bibliothèque.

pub mod analyse;
pub mod carnet;
pub mod combat;
pub mod departs;
pub mod entrainement;
pub mod jeu;
pub mod meta;
pub mod recherche;
pub mod relecture;
pub mod reseau;
pub mod tous;

use combat::{affiche, Combat, Fiche, Pion, CASES, NOMS};

/// Nombres par unité dans le tableau des fiches et dans celui des équipes.
pub const PAR_FICHE: usize = 8;
pub const PAR_PION: usize = 6;
/// Nombres par unité dans le bilan : camp, PV, PV max, infligé, reçu, soigné, éliminations.
pub const PAR_BILAN: usize = 7;

pub fn lire_fiches(f: &[f64]) -> Vec<Fiche> {
    f.chunks_exact(PAR_FICHE)
        .map(|f| Fiche {
            vie: f[0] as i64, amelioration_vie: f[1] as i64, degats: f[2], intervalle_attaque: f[3],
            portee: f[4] as i32, mana_depart: f[5] as i64, mana_max: f[6] as i64, intervalle_deplacement: f[7],
        })
        .collect()
}

pub fn lire_pions(p: &[i32]) -> Vec<Pion> {
    p.chunks_exact(PAR_PION)
        .map(|p| Pion { nom: p[0] as u8, camp: p[1] as u8, x: p[2], y: p[3], tiers: p[4] as u8, gear: p[5] as u8 })
        .collect()
}

/// Un combat. Écrit dans bilan : gagnant (-1 = égalité), durée, nombre d'événements, nombre
/// d'unités, puis PAR_BILAN nombres par unité. Rend le gagnant.
///
/// # Safety
/// Les tableaux doivent avoir la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn combattre(
    fiches: *const f64, pions: *const i32, nombre: i32, carte: *const u8, cote: i32, premier: i32,
    bilan: *mut i32, place: i32,
) -> i32 {
    let fiches = lire_fiches(std::slice::from_raw_parts(fiches, NOMS.len() * PAR_FICHE));
    let pions = lire_pions(std::slice::from_raw_parts(pions, nombre as usize * PAR_PION));
    let carte = std::slice::from_raw_parts(carte, CASES);
    let mut c = Combat::new(&fiches, &pions, carte, cote, premier as u8);
    let gagnant = c.jouer().map_or(-1, |g| g as i32);
    let mut lignes = vec![gagnant, c.t as i32, c.ordre as i32, c.unites.len() as i32];
    for u in &c.unites {
        lignes.extend([u.camp as i32, affiche(u.pv.max(0.0)) as i32, u.pv_max as i32, affiche(u.inflige) as i32,
                       affiche(u.recu) as i32, affiche(u.soigne) as i32, u.eliminations as i32]);
    }
    let bilan = std::slice::from_raw_parts_mut(bilan, place as usize);
    for (case, valeur) in bilan.iter_mut().zip(lignes) {
        *case = valeur;
    }
    gagnant
}

/// Les règles d'un match : 26 fiches, 40 lettres de la carte, 6 unités, 6 coûts, 2 Gears (le même deck
/// pour les deux). Ensuite, au choix : les coûts des 24 unités, puis des cartes de 40 lettres. Chaque match
/// tire alors sa carte et ses decks au hasard.
pub fn lire_regles(n: &[f64]) -> jeu::Regles {
    let (fiches, suite) = n.split_at(NOMS.len() * PAR_FICHE);
    let (carte, suite) = suite.split_at(CASES);
    jeu::Regles {
        fiches: lire_fiches(fiches),
        carte: carte.iter().map(|&l| l as u8).collect(),
        noms: [std::array::from_fn(|i| suite[i] as u8); 2],
        couts: [std::array::from_fn(|i| suite[6 + i] as i32); 2],
        gears: [std::array::from_fn(|i| suite[12 + i] as u8); 2],
        deck_cache: suite.len() > 14,
        tarifs: suite[14..].iter().take(tous::UNITES).map(|&v| v as i32).collect(),
        cartes: suite.get(14 + tous::UNITES..).unwrap_or(&[]).chunks_exact(CASES)
            .map(|c| c.iter().map(|&l| l as u8).collect()).collect(),
    }
}

/// Pour les tests : rejoue un match dont Python donne les décisions et les cartes tirées.
/// ordres : [0, camp, décision], [1, camp, 3 cartes], [2, camp qui joue en premier] = combat,
/// [3, camp] = écrire ce que ce camp voit et les décisions permises.
///
/// # Safety
/// Les tableaux doivent avoir la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn rejouer(regles: *const f64, taille: i32, ordres: *const i32, longueur: i32, sortie: *mut f32, place: i32) -> i32 {
    let r = lire_regles(std::slice::from_raw_parts(regles, taille as usize));
    let o = std::slice::from_raw_parts(ordres, longueur as usize);
    let sortie = std::slice::from_raw_parts_mut(sortie, place as usize);
    let mut h = jeu::Hasard(0);
    let mut p = jeu::Partie::nouvelle(&r, &mut h);
    let (mut i, mut n) = (0, 0);
    while i < o.len() {
        match o[i] {
            0 => {
                p.jouer(&r, o[i + 1] as usize, o[i + 2] as usize, &mut h);
                i += 3;
            }
            1 => {
                p.joueurs[o[i + 1] as usize].main = [o[i + 2] as u8, o[i + 3] as u8, o[i + 4] as u8];
                i += 5;
            }
            2 => {
                let (g, _) = p.combat(&r, o[i + 1] as u8);
                p.finir_manche(g);
                i += 2;
            }
            _ => {
                let camp = o[i + 1] as usize;
                for v in p.voir(&r, camp).into_iter().chain(p.permises(&r, camp).map(|b| b as u8 as f32)) {
                    sortie[n] = v;
                    n += 1;
                }
                i += 2;
            }
        }
    }
    n as i32
}

/// Des matchs d'entraînement. cerveaux : plusieurs cerveaux de même taille, à la suite.
/// Rend le nombre de leçons écrites (jamais plus que « place »).
///
/// # Safety
/// Les tableaux doivent avoir la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn generer(
    regles: *const f64, taille: i32, cerveaux: *const f32, par_cerveau: i32, nombre: i32,
    adversaires: *const i32, matchs: i32, graine: i64, fils: i32,
    sortie: *mut u8, place: i32, notes: *mut f32,
) -> i32 {
    let r = lire_regles(std::slice::from_raw_parts(regles, taille as usize));
    let poids = std::slice::from_raw_parts(cerveaux, par_cerveau as usize * nombre as usize);
    let cerveaux: Vec<_> = poids.chunks_exact(par_cerveau as usize).filter_map(reseau::Cerveau::lire).collect();
    if cerveaux.len() != nombre as usize {
        return -1;
    }
    let general = cerveaux[0].general();
    let adversaires = std::slice::from_raw_parts(adversaires, matchs as usize);
    let (octets, resultats) = entrainement::generer(&r, &cerveaux, adversaires, graine as u64, fils as usize);
    std::slice::from_raw_parts_mut(notes, matchs as usize).copy_from_slice(&resultats);
    let taille = if general { entrainement::LECON_GENERALE } else { entrainement::LECON };
    let n = (octets.len() / taille).min(place as usize);
    std::ptr::copy_nonoverlapping(octets.as_ptr(), sortie, n * taille);
    n as i32
}

/// Le style des prochains matchs d'entraînement (voir entrainement::STYLE).
#[no_mangle]
pub extern "C" fn regler_style(garder: f32, resister: f32, vite: f32) {
    entrainement::regler_style([garder, resister, vite]);
}

/// Les leçons du juge (voir entrainement::apres_combats). Rend leur nombre. manques : 1 pour des joueurs à qui il manque des améliorations.
///
/// # Safety
/// Les tableaux doivent avoir la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn generer_apres(
    regles: *const f64, taille: i32, cerveau: *const f32, nombre: i32, matchs: i32, graine: i64, fils: i32,
    sortie: *mut u8, place: i32, manques: i32,
) -> i32 {
    let r = lire_regles(std::slice::from_raw_parts(regles, taille as usize));
    let Some(cerveau) = reseau::Cerveau::lire(std::slice::from_raw_parts(cerveau, nombre as usize)) else {
        return -1;
    };
    let general = cerveau.general();
    let octets = entrainement::apres_combats(&r, &cerveau, matchs as usize, graine as u64, fils as usize, manques != 0);
    let taille = if general { entrainement::LECON_GENERALE } else { entrainement::LECON };
    let n = (octets.len() / taille).min(place as usize);
    std::ptr::copy_nonoverlapping(octets.as_ptr(), sortie, n * taille);
    n as i32
}

/// Plusieurs Kregg réfléchissent ensemble, un par cœur du processeur (voir recherche::tour_ensemble et static/ensemble.js).
/// ordre : 0 = commencer une manche (nombres : adversaires, essais, mains, graine commune, sa graine, puis « situation ») ;
/// 1 = proposer (rien) ; 2 = noter (nombre de plans, puis les plans) ; 3 = replacer (numéro de l'unité, puis le plan) ;
/// 4 = relancer les cartes (le joueur après ses achats) ; 5 = noter la suite du match (comme 2) ; 6 = les idées du joueur (le plan). Écrit : 0 et 4, le joueur au départ ; 1, le nombre de combats essayés, ce que
/// gagnerait une relance avant puis après les achats (en millionièmes), puis les plans ; 2, les notes en millionièmes ; 3, le plan ou rien.
///
/// # Safety
/// ia vient de « preparer », et les tableaux ont la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn ensemble(ia: *mut Ia, ordre: i32, nombres: *const i32, longueur: i32, sortie: *mut i32, place: i32) -> i32 {
    let ia = &mut *ia;
    let camp = ia.camp;
    let mut s = std::slice::from_raw_parts(nombres, longueur as usize).iter().copied();
    let mut lire = || s.next().unwrap_or(0);
    let mut l = Vec::new();
    if ordre == 0 {
        let reglages = recherche::Reglages { adversaires: lire() as usize, essais: lire() as usize, mains: lire() as usize, ..ia.plus };
        let melanger = |graine: i32| {
            let mut h = jeu::Hasard(graine as u64);
            h.0 = h.suivant();
            h
        };
        let (commun, mut hasard) = (melanger(lire()), melanger(lire()));
        let p = lire_situation(ia, &mut lire, &mut hasard);
        let mut c = recherche::Recherche::new(&ia.regles, &ia.cerveau, reglages);
        let en_face = c.preparer(&recherche::sans_secret(&p, &ia.regles, camp), camp, &mut hasard);
        let combats = c.combats;
        ia.equipier = Some(recherche::Equipier { p, en_face, reglages, commun, hasard, combats });
    }
    let Some(e) = ia.equipier.as_mut() else { return 0 };
    let million = |v: f32| (v * 1e6) as i32;
    if ordre == 4 {
        e.p.joueurs[camp] = lire_joueur(&mut lire, &e.p.joueurs[camp]);
        e.p.relancer(camp, &mut e.commun);
    }
    let base = e.base(&ia.regles, camp);
    let mut c = recherche::Recherche::new(&ia.regles, &ia.cerveau, e.reglages);
    match ordre {
        1 => {
            let avis = c.proposer(&base, camp, &e.en_face, &mut e.hasard);
            l.extend([(e.combats + c.combats) as i32, million(avis.relancer), million(avis.acheter_puis_relancer), avis.plans.len() as i32]);
            avis.plans.iter().for_each(|j| ecrire_joueur(&mut l, j));
        }
        2 | 5 => {
            let plans: Vec<jeu::Joueur> = (0..lire()).map(|_| lire_joueur(&mut lire, &base.joueurs[camp])).collect();
            let notes = if ordre == 2 { c.noter_plans(&base, camp, &e.en_face, &plans) } else { c.noter_la_suite(&base, camp, &e.en_face, &plans, &mut e.hasard) };
            l.extend(notes.into_iter().map(million));
        }
        6 => {
            let joueur = lire_joueur(&mut lire, &base.joueurs[camp]);
            c.proposer_idees(&base, camp, &joueur, &mut e.hasard).iter().for_each(|j| ecrire_joueur(&mut l, j));
        }
        3 => {
            let place = lire() as usize;
            let joueur = lire_joueur(&mut lire, &base.joueurs[camp]);
            if let Some(j) = c.replacer(&base, camp, &e.en_face, &joueur, place) {
                ecrire_joueur(&mut l, &j);
            }
        }
        _ => ecrire_joueur(&mut l, &base.joueurs[camp]),
    }
    e.combats += c.combats;
    let n = l.len().min(place as usize);
    std::slice::from_raw_parts_mut(sortie, n).copy_from_slice(&l[..n]);
    l.len() as i32
}

/// Ce que Kregg décide quand il prend son temps (voir entrainement::conseils). Rend le nombre de leçons.
/// reglages : équipes adverses, plans essayés, mains imaginées, équipes pour relire ses places, puis sur 100
/// manches, combien se jouent en réfléchissant (les autres en relisant les places), finalistes, malins, prévoit, logique, polit.
///
/// # Safety
/// Les tableaux doivent avoir la taille annoncée. reglages : 10 nombres.
#[no_mangle]
pub unsafe extern "C" fn generer_conseils(
    regles: *const f64, taille: i32, cerveau: *const f32, nombre: i32, matchs: i32, graine: i64, fils: i32,
    reglages: *const i32, sortie: *mut u8, place: i32,
) -> i32 {
    let r = lire_regles(std::slice::from_raw_parts(regles, taille as usize));
    let Some(cerveau) = reseau::Cerveau::lire(std::slice::from_raw_parts(cerveau, nombre as usize)) else {
        return -1;
    };
    let n: Vec<usize> = std::slice::from_raw_parts(reglages, 10).iter().map(|&v| v as usize).collect();
    let choix = recherche::Reglages {
        adversaires: n[0], essais: n[1], mains: n[2], finalistes: n[5], malins: n[6], prevoit: n[7] == 1, logique: n[8] == 1, polit: n[9] == 1,
        ..Default::default()
    };
    let octets = entrainement::conseils(&r, &cerveau, matchs as usize, graine as u64, fils as usize, choix, n[3], n[4]);
    let taille = if cerveau.general() { entrainement::LECON_GENERALE } else { entrainement::LECON };
    let n = (octets.len() / taille).min(place as usize);
    std::ptr::copy_nonoverlapping(octets.as_ptr(), sortie, n * taille);
    n as i32
}

/// Des matchs notés dans le détail (voir carnet.rs). Rend un bloc avec les 5 tableaux à la suite ;
/// « tailles » reçoit leurs octets. À rendre ensuite avec « oublier ».
///
/// # Safety
/// Les tableaux doivent avoir la taille annoncée. tailles : 5 nombres.
#[no_mangle]
pub unsafe extern "C" fn observer(
    regles: *const f64, taille: i32, cerveau: *const f32, nombre: i32, matchs: i32, avec_coups: i32, avec_raisons: i32,
    graine: i64, fils: i32, tailles: *mut i64,
) -> *mut u8 {
    let r = lire_regles(std::slice::from_raw_parts(regles, taille as usize));
    let Some(cerveau) = reseau::Cerveau::lire(std::slice::from_raw_parts(cerveau, nombre as usize)) else {
        return std::ptr::null_mut();
    };
    let t = carnet::observer(&r, &cerveau, matchs as usize, avec_coups as usize, avec_raisons as usize, graine as u64, fils as usize);
    for (i, v) in t.iter().enumerate() {
        *tailles.add(i) = v.len() as i64;
    }
    Box::leak(t.concat().into_boxed_slice()).as_mut_ptr()
}

/// Libère un bloc rendu par « observer ».
///
/// # Safety
/// L'adresse et la taille doivent être celles d'un bloc rendu par « observer ».
#[no_mangle]
pub unsafe extern "C" fn oublier(bloc: *mut u8, taille: i64) {
    drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(bloc, taille as usize)));
}

/// Réserve de la mémoire. Le navigateur y écrit ses tableaux avant d'appeler les autres fonctions.
#[no_mangle]
pub extern "C" fn reserver(octets: usize) -> *mut u8 {
    Box::leak(vec![0u64; octets.div_ceil(8)].into_boxed_slice()).as_mut_ptr() as *mut u8
}

/// Garde les règles et le cerveau en mémoire. À rendre à « reflechir ».
///
/// # Safety
/// Les tableaux doivent avoir la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn preparer(regles: *const f64, taille: i32, cerveau: *const f32, nombre: i32) -> *mut Ia {
    let regles = lire_regles(std::slice::from_raw_parts(regles, taille as usize));
    match reseau::Cerveau::lire(std::slice::from_raw_parts(cerveau, nombre as usize)) {
        Some(cerveau) => Box::into_raw(Box::new(Ia { regles, cerveau, camp: 0, bloques: [0; 6], plus: Default::default(), equipier: None })),
        None => std::ptr::null_mut(),
    }
}

pub struct Ia {
    regles: jeu::Regles,
    cerveau: reseau::Cerveau,
    /// Le côté où il joue.
    camp: usize,
    /// Les améliorations qu'il n'a pas (voir jeu::Joueur).
    bloques: [u8; 6],
    /// Les réglages facultatifs de « reflechir » (voir « regler »).
    plus: recherche::Reglages,
    /// Quand plusieurs Kregg réfléchissent ensemble : ce que celui-ci garde pendant la manche.
    equipier: Option<recherche::Equipier>,
}

/// Les réglages facultatifs de « reflechir » : finalistes, adversaires malins, prévoit, logique, marge en plus (en centièmes), dernier regard sur les cases, adversaire qui réfléchit, manches suivantes : essais, combien de manches, plans essayés dedans, et idées du joueur (garder, bloquer un Gnome),
/// achats différents dont il essaie d'autres cases et combien de Kregg réfléchissent ensemble.
///
/// # Safety
/// ia vient de « preparer ».
#[no_mangle]
pub unsafe extern "C" fn regler(ia: *mut Ia, finalistes: i32, malins: i32, prevoit: i32, logique: i32, marge: i32, polit: i32, fort: i32, loin: i32, manches: i32, pense: i32, idees: i32, large: i32, ensemble: i32) {
    (*ia).plus = recherche::Reglages {
        finalistes: finalistes as usize, malins: malins as usize, prevoit: prevoit != 0, logique: logique != 0,
        marge: marge as f32 / 100.0, polit: polit != 0, fort: fort as usize, loin: loin as usize, manches: manches as usize, pense: pense as usize, idees: idees != 0,
        large: large as usize, ensemble: ensemble as usize, ..Default::default()
    };
}

/// Les équipes que Kregg imagine en face. situation : comme « reflechir ». Écrit chaque joueur à la suite (voir ecrire_joueur).
///
/// # Safety
/// ia vient de « preparer », et les tableaux ont la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn imaginer(
    ia: *const Ia, situation: *const i32, longueur: i32, adversaires: i32, graine: i32, sortie: *mut i32, place: i32,
) -> i32 {
    let ia = &*ia;
    let mut s = std::slice::from_raw_parts(situation, longueur as usize).iter().copied();
    let mut h = jeu::Hasard(graine as u64);
    h.0 = h.suivant();
    let p = lire_situation(ia, &mut || s.next().unwrap_or(0), &mut h);
    let reglages = recherche::Reglages { adversaires: adversaires as usize, ..ia.plus };
    let base = recherche::sans_secret(&p, &ia.regles, ia.camp);
    let mut l = Vec::new();
    for a in recherche::Recherche::new(&ia.regles, &ia.cerveau, reglages).imaginer(&base, ia.camp, &mut h) {
        ecrire_joueur(&mut l, &a.joueur);
    }
    let n = l.len().min(place as usize);
    std::slice::from_raw_parts_mut(sortie, n).copy_from_slice(&l[..n]);
    l.len() as i32
}

/// Un nouveau match : 40 lettres de la carte (vue par le camp 0), le camp de Kregg, puis pour chaque camp
/// 6 unités et 2 Gears. Les règles de « preparer » doivent contenir les coûts des 24 unités.
/// Kregg ne se sert du deck d'en face que pour lire ce qui a déjà été montré (voir recherche::imaginer_deck).
///
/// # Safety
/// ia vient de « preparer », et nombres contient 57 entiers.
#[no_mangle]
pub unsafe extern "C" fn nouveau_match(ia: *mut Ia, nombres: *const i32) {
    let (ia, n) = (&mut *ia, std::slice::from_raw_parts(nombres, CASES + 17));
    let r = &mut ia.regles;
    r.carte = n[..CASES].iter().map(|&l| l as u8).collect();
    ia.camp = n[CASES] as usize;
    ia.bloques = [0; 6];
    for camp in 0..2 {
        let deck = &n[CASES + 1 + camp * 8..];
        r.noms[camp] = std::array::from_fn(|i| deck[i] as u8);
        r.couts[camp] = std::array::from_fn(|i| r.tarifs[deck[i] as usize]);
        r.gears[camp] = [deck[6] as u8, deck[7] as u8];
    }
}

/// Les améliorations que Kregg n'a pas débloquées : pour chacune de ses 6 unités, un bit par amélioration (2, 4, 8).
/// À appeler après « nouveau_match », qui débloque tout. Il ne sait rien de celles d'en face.
///
/// # Safety
/// ia vient de « preparer », et bloques contient 6 entiers.
#[no_mangle]
pub unsafe extern "C" fn bloquer(ia: *mut Ia, bloques: *const i32) {
    let n = std::slice::from_raw_parts(bloques, 6);
    (*ia).bloques = std::array::from_fn(|i| n[i] as u8);
}

/// Avec quelles deux unités de son deck Kregg préfère commencer : voir recherche::choisir_depart.
/// Rend premiere * 6 + seconde (leur place dans son deck), ou -1 si aucune paire ne coûte 7 ou moins.
///
/// # Safety
/// ia vient de « preparer », puis « nouveau_match ».
#[no_mangle]
pub unsafe extern "C" fn choisir_depart(ia: *const Ia, graine: i32) -> i32 {
    let (ia, mut h) = (&*ia, jeu::Hasard(graine as u64));
    h.0 = h.suivant();
    recherche::choisir_depart(&ia.regles, ia.camp, &mut h).map_or(-1, |(a, b)| (a * 6 + b) as i32)
}

fn lire_equipe(lire: &mut dyn FnMut() -> i32) -> jeu::Equipe {
    let mut e = jeu::Equipe { nombre: lire() as usize, ..Default::default() };
    for u in e.liste_mut() {
        *u = jeu::Piece {
            nom: lire() as u8, case: lire() as u8, tiers: lire() as u8, gear: lire() as u8,
            neuve: lire() != 0, offerte: lire() != 0, gear_neuf: lire() != 0,
        };
    }
    e
}

/// Le match tel que Kregg le connaît, à partir des nombres de « situation » (ia/reflexion.py).
fn lire_situation(ia: &Ia, lire: &mut dyn FnMut() -> i32, h: &mut jeu::Hasard) -> jeu::Partie {
    let (camp, autre) = (ia.camp, 1 - ia.camp);
    let mut p = jeu::Partie::nouvelle(&ia.regles, h);
    p.manche = lire();
    p.jouees = lire() as usize;
    for i in 0..5 {
        p.resultats[i] = match lire() {
            0 => camp as i8,
            1 => autre as i8,
            _ => -1,
        };
    }
    let j = &mut p.joueurs[camp];
    (j.coeurs, j.energie, j.relances) = (lire(), lire(), lire());
    j.main = [lire() as u8, lire() as u8, lire() as u8];
    j.equipe = lire_equipe(lire);
    j.bloques = ia.bloques;
    p.joueurs[autre].coeurs = lire();
    p.vus[autre] = lire_equipe(lire);
    p.joueurs[autre].equipe = p.vus[autre];
    p
}

/// Un joueur en nombres (voir « joueur » dans ia/reflexion.py).
fn ecrire_joueur(l: &mut Vec<i32>, j: &jeu::Joueur) {
    l.extend([j.energie, j.relances, j.main[0] as i32, j.main[1] as i32, j.main[2] as i32, j.equipe.nombre as i32]);
    for u in j.equipe.liste() {
        l.extend([u.nom as i32, u.case as i32, u.tiers as i32, u.gear as i32, u.neuve as i32, u.offerte as i32, u.gear_neuf as i32]);
    }
}

/// Note une manche déjà jouée (voir recherche::juger). situation : comme « reflechir », puis le joueur après ses
/// achats (énergie, relances, 3 cartes, équipe). Écrit, pour chacun des trois plans : ses chances sur 1000, ce
/// qu'il gagne sur le plan joué et l'incertitude de cet écart (sur 10000), puis le joueur.
///
/// # Safety
/// ia vient de « preparer », et les tableaux ont la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn juger_manche(
    ia: *const Ia, situation: *const i32, longueur: i32, adversaires: i32, essais: i32, juges: i32, graine: i32,
    sortie: *mut i32, place: i32,
) -> i32 {
    let ia = &*ia;
    let mut s = std::slice::from_raw_parts(situation, longueur as usize).iter().copied();
    let mut lire = || s.next().unwrap_or(0);
    let mut h = jeu::Hasard(graine as u64);
    h.0 = h.suivant();
    let p = lire_situation(ia, &mut lire, &mut h);
    let joue = lire_joueur(&mut lire, &p.joueurs[ia.camp]);
    let reglages = recherche::Reglages { adversaires: adversaires as usize, essais: essais as usize, mains: 0, ..Default::default() };
    let plans = recherche::Recherche::new(&ia.regles, &ia.cerveau, reglages).juger(&p, ia.camp, &joue, juges as usize, &mut h);
    let n = juges as f32;
    let mut l = Vec::new();
    for (joueur, notes) in &plans {
        let ecarts: Vec<f32> = notes.iter().zip(&plans[0].1).map(|(a, b)| (a - b) / 2.0).collect();
        let ecart = ecarts.iter().sum::<f32>() / n;
        let hasard = (ecarts.iter().map(|e| (e - ecart).powi(2)).sum::<f32>() / n / n).sqrt();
        l.extend([((notes.iter().sum::<f32>() / n).clamp(-1.0, 1.0) * 500.0 + 500.0) as i32, (ecart * 1e4) as i32, (hasard * 1e4) as i32]);
        ecrire_joueur(&mut l, joueur);
    }
    let n = l.len().min(place as usize);
    std::slice::from_raw_parts_mut(sortie, n).copy_from_slice(&l[..n]);
    l.len() as i32
}

/// Compare plusieurs façons de jouer la même manche. situation : le début de la manche, puis le nombre de joueurs et chaque
/// joueur après ses achats. Pour chacun : ses chances de gagner le match, son écart avec le premier, l'incertitude, et la part des combats gagnés.
/// # Safety
/// Les pointeurs doivent venir de « reserver » ou de ctypes, avec les bonnes longueurs.
#[no_mangle]
pub unsafe extern "C" fn comparer_plans(ia: *const Ia, situation: *const i32, longueur: i32, juges: i32, graine: i32, sortie: *mut i32, place: i32) -> i32 {
    let ia = &*ia;
    let mut s = std::slice::from_raw_parts(situation, longueur as usize).iter().copied();
    let mut lire = || s.next().unwrap_or(0);
    let mut h = jeu::Hasard(graine as u64);
    h.0 = h.suivant();
    let p = lire_situation(ia, &mut lire, &mut h);
    let combien = lire();
    let joueurs: Vec<jeu::Joueur> = (0..combien).map(|_| lire_joueur(&mut lire, &p.joueurs[ia.camp])).collect();
    let reglages = recherche::Reglages { adversaires: juges as usize, malins: ia.plus.malins, fort: ia.plus.fort, ..Default::default() };
    let notes = recherche::Recherche::new(&ia.regles, &ia.cerveau, reglages).comparer(&p, ia.camp, &joueurs, &mut h);
    let n = juges as f32;
    let mut l = Vec::new();
    for (plan, gagnes) in &notes {
        let ecarts: Vec<f32> = plan.iter().zip(&notes[0].0).map(|(a, b)| (a - b) / 2.0).collect();
        let ecart = ecarts.iter().sum::<f32>() / n;
        let hasard = (ecarts.iter().map(|e| (e - ecart).powi(2)).sum::<f32>() / n / n).sqrt();
        l.extend([((plan.iter().sum::<f32>() / n).clamp(-1.0, 1.0) * 500.0 + 500.0) as i32, (ecart * 1e4) as i32, (hasard * 1e4) as i32, (gagnes * 1000.0) as i32]);
    }
    let n = l.len().min(place as usize);
    std::slice::from_raw_parts_mut(sortie, n).copy_from_slice(&l[..n]);
    l.len() as i32
}

fn lire_joueur(lire: &mut dyn FnMut() -> i32, modele: &jeu::Joueur) -> jeu::Joueur {
    let mut j = *modele;
    (j.energie, j.relances) = (lire(), lire());
    j.main = [lire() as u8, lire() as u8, lire() as u8];
    j.equipe = lire_equipe(lire);
    j
}

/// Note chaque coup d'une manche déjà jouée (voir recherche::juger_coups). situation : comme « juger_manche », puis
/// le nombre de coups et, pour chacun : genre, unité, valeur, dernière main (0 ou 1), et le joueur à ce moment.
/// Écrit pour chaque coup : gain, incertitude et apport (sur 10000), relancer (0 ou 1), et le joueur qui fait mieux.
///
/// # Safety
/// ia vient de « preparer », et les tableaux ont la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn juger_coups(
    ia: *const Ia, situation: *const i32, longueur: i32, adversaires: i32, essais: i32, mains: i32, juges: i32, graine: i32,
    sortie: *mut i32, place: i32,
) -> i32 {
    let ia = &*ia;
    let mut s = std::slice::from_raw_parts(situation, longueur as usize).iter().copied();
    let mut lire = || s.next().unwrap_or(0);
    let mut h = jeu::Hasard(graine as u64);
    h.0 = h.suivant();
    let p = lire_situation(ia, &mut lire, &mut h);
    let joue = lire_joueur(&mut lire, &p.joueurs[ia.camp]);
    let coups: Vec<recherche::Coup> = (0..lire()).map(|_| recherche::Coup {
        genre: lire(), nom: lire() as u8, valeur: lire() as u8, derniere: lire() != 0, avant: lire_joueur(&mut lire, &joue),
    }).collect();
    let reglages = recherche::Reglages { adversaires: adversaires as usize, essais: essais as usize, mains: mains as usize, ..Default::default() };
    let notes = recherche::Recherche::new(&ia.regles, &ia.cerveau, reglages).juger_coups(&p, ia.camp, &joue, &coups, juges as usize, &mut h);
    let mut l = Vec::new();
    for n in &notes {
        l.extend([(n.gain * 1e4) as i32, (n.hasard * 1e4) as i32, (n.apport * 1e4) as i32, n.relance as i32]);
        ecrire_joueur(&mut l, &n.mieux);
    }
    let n = l.len().min(place as usize);
    std::slice::from_raw_parts_mut(sortie, n).copy_from_slice(&l[..n]);
    l.len() as i32
}

/// Commence une analyse en continu (voir analyse.rs). situation : comme « reflechir ». mode : ce que l'on sait de
/// l'adversaire. Cette copie est la numéro « rang » sur « copies ». commune : la même graine pour toutes. propre : une graine
/// à chacune. À rendre à « avancer », « juger_idees », puis « arreter ».
///
/// # Safety
/// ia vient de « preparer », puis « nouveau_match », et les tableaux ont la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn commencer(ia: *const Ia, situation: *const i32, longueur: i32, mode: i32, rang: i32, copies: i32, commune: i32, propre: i32) -> *mut analyse::Analyse {
    let ia = &*ia;
    let mut s = std::slice::from_raw_parts(situation, longueur as usize).iter().copied();
    let mut h = jeu::Hasard(commune as u64);
    let p = lire_situation(ia, &mut || s.next().unwrap_or(0), &mut h);
    let mut mienne = jeu::Hasard(propre as u64 ^ 0x5851_F42D_4C95_7F2D);
    Box::into_raw(Box::new(analyse::Analyse::new(&ia.regles, &p, ia.camp, mode, rang as usize, copies as usize, h.suivant(), mienne.suivant())))
}

/// Cherche encore un peu, puis écrit ses idées (voir analyse::ecrire). recherche et jury : combien d'équipes adverses.
///
/// # Safety
/// analyse vient de « commencer », avec la même ia. sortie contient « place » nombres.
#[no_mangle]
pub unsafe extern "C" fn avancer(ia: *const Ia, analyse: *mut analyse::Analyse, combats: i32, recherche: i32, jury: i32, sortie: *mut i32, place: i32) -> i32 {
    let a = &mut *analyse;
    let epuise = a.avancer(&(*ia).cerveau, combats as usize, recherche as usize, jury as usize);
    let l = a.ecrire(epuise, &ecrire_joueur);
    let n = l.len().min(place as usize);
    std::slice::from_raw_parts_mut(sortie, n).copy_from_slice(&l[..n]);
    l.len() as i32
}

/// Les meilleures idées de toutes les copies, à noter devant le jury : leur nombre, puis chaque joueur, écrit comme « avancer » les écrit.
///
/// # Safety
/// Comme « avancer ».
#[no_mangle]
pub unsafe extern "C" fn juger_idees(ia: *const Ia, analyse: *mut analyse::Analyse, nombres: *const i32, longueur: i32) {
    let mut s = std::slice::from_raw_parts(nombres, longueur as usize).iter().copied();
    let mut lire = || s.next().unwrap_or(0);
    let modele = *(*analyse).joueur();
    let joueurs: Vec<jeu::Joueur> = (0..lire()).map(|_| lire_joueur(&mut lire, &modele)).collect();
    (*analyse).juger(&(*ia).cerveau, &joueurs);
}

/// Oublie une analyse.
///
/// # Safety
/// analyse vient de « commencer », et ne servira plus.
#[no_mangle]
pub unsafe extern "C" fn arreter(analyse: *mut analyse::Analyse) {
    drop(Box::from_raw(analyse));
}

/// Kregg joue une manche. situation : voir « situation » dans ia/reflexion.py (0 = lui, 1 = l'autre), les
/// cases de chacun vues de son côté. Écrit les étapes (voir « lire_etapes ») et rend leur taille.
///
/// # Safety
/// ia vient de « preparer », et les tableaux ont la taille annoncée.
#[no_mangle]
pub unsafe extern "C" fn reflechir(
    ia: *const Ia, situation: *const i32, longueur: i32, adversaires: i32, essais: i32, mains: i32, graine: i32,
    sortie: *mut i32, place: i32,
) -> i32 {
    let ia = &*ia;
    let camp = ia.camp;
    let mut s = std::slice::from_raw_parts(situation, longueur as usize).iter().copied();
    let mut h = jeu::Hasard(graine as u64);
    h.0 = h.suivant();
    let mut p = lire_situation(ia, &mut || s.next().unwrap_or(0), &mut h);

    let reglages = recherche::Reglages { adversaires: adversaires as usize, essais: essais as usize, mains: mains as usize, ..ia.plus };
    let mut c = recherche::Recherche::new(&ia.regles, &ia.cerveau, reglages);
    // Aucun plan à essayer : il joue à l'instinct, puis relit ses places contre ces équipes (0 = sans relire).
    let etapes = if essais == 0 {
        vec![entrainement::manche_relue(&mut p, &ia.regles, camp, &ia.cerveau, adversaires as usize, &mut h)]
    } else {
        c.tour(&mut p, camp, &mut h)
    };
    let mille = |v: f32| ((v.clamp(-1.0, 1.0) + 1.0) * 500.0) as i32;     // chances de gagner, sur 1000
    let mut l = vec![c.combats as i32, etapes.len() as i32];
    for e in &etapes {
        l.extend([e.relance as i32, mille(e.valeur)]);
        ecrire_joueur(&mut l, &e.avant.joueurs[camp]);
        ecrire_joueur(&mut l, &e.apres);
        l.push(e.compares.len() as i32);
        for (j, v) in &e.compares {
            l.push(mille(*v));
            ecrire_joueur(&mut l, j);
        }
    }
    let n = l.len().min(place as usize);
    std::slice::from_raw_parts_mut(sortie, n).copy_from_slice(&l[..n]);
    l.len() as i32
}
