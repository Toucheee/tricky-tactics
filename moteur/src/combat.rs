//! Le moteur de combat, jumeau de combat.py : mêmes règles, mêmes noms, mêmes calculs.
//!
//! combat.py reste la version commentée (d'où vient chaque règle, quel film la prouve).
//! Ici, tout est écrit pour aller vite. tests.py vérifie que les deux donnent le même combat.
//! Une case est un numéro : colonne * 8 + ligne.

use std::cmp::Ordering;
use std::cell::Cell;
use std::collections::BinaryHeap;

pub const COLONNES: i32 = 5;
pub const LIGNES: i32 = 8;
pub const CASES: usize = 40;

const DEBUT: i64 = 1500;
const CHRONO: i64 = 30000;
const PERTE_FIN: f64 = 50.0;
const ATTENTE: i64 = 50;
const ELAN_ESTIME: f64 = 0.6;
const PAS: i64 = 50;
const VOL_ESTIME: f64 = 9.0;
const JAMAIS: i64 = 1_000_000_000;
const CASES_PAR_COUP: i64 = 2;
const GENE: f64 = 0.25;
const GENE_IMMOBILE: f64 = 0.8125; // exact en binaire : les égalités sont les mêmes en Python
const DETOUR: u16 = 17; // GENE + GENE_IMMOBILE, en seizièmes de pas
const GENE_BLOQUEE: f64 = 30.0;
const RETOUR: f64 = 4.0;
const VU_APRES: i64 = 175;
/// Filmé 4 fois : le Garden Gnome repart 0,9 s après le début de son geste s'il a tué sa cible.
const GNOME_LIBRE: f64 = 850.0;
/// Filmé 4 fois : juste après un étourdissement, ce SPECIAL! part plus vite.
const REVEIL: f64 = 250.0;
const ELAN_ELK: f64 = 600.0; // SPECIAL! du Mossy Elk : le coup, puis la suite, puis l'avance s'il frappe sans marcher
const SUITE_ELK: f64 = 200.0;
const COURT_ELK: f64 = 100.0;
/// Mesuré : seul le Hunter attend un peu avant de se remettre à marcher après une attaque.
const REPRISE_HUNTER: f64 = 150.0;
const MECHE: f64 = 500.0;
const POUSSEE: i64 = 650;
const RETARD_GEAR: f64 = 200.0;
const SAUT_GRENOUILLE: i64 = 1400;
const REBOND: i64 = 700;
const REBOND_FOIN: i64 = 1050;
const AVANCE_FOIN: i64 = 250;
/// Filmé 10 fois : quand il vient de marcher, son premier coup prend 0,1 s de plus.
const MARCHE_FOIN: f64 = 100.0;

/// L'ordre de ces noms sert de numéro : moteur.py et moteur.js lisent la même liste.
pub const NOMS: [&str; 26] = [
    "Farmer", "Batter", "Bucketeer", "Hunter", "Lobber", "Woodcarver", "Haymaker", "Archer",
    "Dart Thrower", "Slinger", "Herbalist", "Leafblower", "Mossy Elk", "Seedling", "Vagabond",
    "Juggernut", "Beekeeper", "Forest Spirit", "Hexcaster", "Frog Witch", "Root Wizard",
    "Scarecrow", "Assassin", "Garden Gnome", "Skeleton", "Strawman",
];
const FARMER: u8 = 0;
const BATTER: u8 = 1;
const BUCKETEER: u8 = 2;
const HUNTER: u8 = 3;
const LOBBER: u8 = 4;
const WOODCARVER: u8 = 5;
const HAYMAKER: u8 = 6;
const ARCHER: u8 = 7;
const DART_THROWER: u8 = 8;
const SLINGER: u8 = 9;
const HERBALIST: u8 = 10;
const LEAFBLOWER: u8 = 11;
const MOSSY_ELK: u8 = 12;
const SEEDLING: u8 = 13;
const VAGABOND: u8 = 14;
const JUGGERNUT: u8 = 15;
const BEEKEEPER: u8 = 16;
const FOREST_SPIRIT: u8 = 17;
const HEXCASTER: u8 = 18;
const FROG_WITCH: u8 = 19;
const ROOT_WIZARD: u8 = 20;
const SCARECROW: u8 = 21;
const ASSASSIN: u8 = 22;
const GARDEN_GNOME: u8 = 23;
const SKELETON: u8 = 24;
const STRAWMAN: u8 = 25;

/// Dans l'ordre de NOMS. 0 = pas mesuré : on prend 60 % du temps entre deux attaques.
const ELAN: [f64; 26] = [
    450., 750., 600., 1100., 800., 750., 750., 800., 700., 700., 750., 500., 900., 550., 750.,
    700., 400., 450., 600., 550., 800., 750., 750., 500., 400., 0.,
];

/// 0 = pas de Gear.
pub const GEARS: [&str; 12] = [
    "", "acorn_bomb", "frog_charm", "honey_band_aid", "magical_hourglass", "piranha",
    "shadow_veil", "shell_sprout", "spicy_pepper", "strawman", "sun_dagger", "turtle_charm",
];
const ACORN_BOMB: u8 = 1;
const FROG_CHARM: u8 = 2;
const HONEY_BAND_AID: u8 = 3;
const MAGICAL_HOURGLASS: u8 = 4;
const PIRANHA: u8 = 5;
const SHADOW_VEIL: u8 = 6;
const SHELL_SPROUT: u8 = 7;
const SPICY_PEPPER: u8 = 8;
const STRAWMAN_GEAR: u8 = 9;
const SUN_DAGGER: u8 = 10;
const TURTLE_CHARM: u8 = 11;

// Les effets. Un ensemble d'effets est un nombre où chaque bit est un effet.
const VITESSE: u8 = 0;
const VITESSE_ATTAQUE: u8 = 1;
const DEFENSE: u8 = 2;
const DEGATS: u8 = 3;
const INVISIBLE: u8 = 4;
const INARRETABLE: u8 = 5;
const ETOURDI: u8 = 6;
const ENRACINE: u8 = 7;
const PROVOQUE: u8 = 8;
const DESARME: u8 = 9;
const SANS_SOIN: u8 = 10;
const LENT: u8 = 11;
const MAUDIT: u8 = 12;
const POSITIFS: u32 = 0b11_1111;
const NEGATIFS: u32 = 0b11_1111_1100_0000;
const IMMOBILISE: u32 = (1 << ETOURDI) | (1 << ENRACINE) | (1 << PROVOQUE);

// D'où vient un effet : rien, une étiquette, ou une unité (UNITE + son numéro).
const RIEN: i32 = 0;
const CUMUL: i32 = 1;
const COLERE: i32 = 2;
const CHASSE: i32 = 3;
const ALLIE: i32 = 4;
const TORTUE: i32 = 5;
const UNITE: i32 = 100;

type Case = (i32, i32);

#[inline]
fn num(c: Case) -> usize {
    (c.0 * 8 + c.1) as usize
}
#[inline]
fn case(n: usize) -> Case {
    ((n / 8) as i32, (n % 8) as i32)
}
#[inline]
fn dedans(c: Case) -> bool {
    c.0 >= 0 && c.0 < COLONNES && c.1 >= 0 && c.1 < LIGNES
}
/// Les PV ont des virgules. On les garde au millième, pour que 0 soit exactement 0.
#[inline]
fn millieme(v: f64) -> f64 {
    (v * 1000.0 + 0.5) as i64 as f64 / 1000.0
}
/// Le nombre de PV que montre la barre.
#[inline]
pub fn affiche(v: f64) -> i64 {
    (v + 0.5) as i64
}
#[inline]
fn arrondi(v: f64) -> i64 {
    let entier = v as i64;
    if v - entier as f64 > 0.500001 { entier + 1 } else { entier }
}
#[inline]
fn ecart(a: Case, b: Case) -> i32 {
    (a.0 - b.0).abs() + (a.1 - b.1).abs()
}
/// Le plus grand des deux écarts : 1 = une des 8 cases autour.
#[inline]
fn autour(a: Case, b: Case) -> i32 {
    (a.0 - b.0).abs().max((a.1 - b.1).abs())
}
#[inline]
fn a_portee(a: Case, b: Case, portee: i32) -> bool {
    if portee == 1 {
        return autour(a, b) == 1;
    }
    let e = ecart(a, b);
    0 < e && e <= portee
}
/// Toutes les cases voulues, sous forme de bits.
fn masque(voulue: impl Fn(Case) -> bool) -> u64 {
    (0..CASES).filter(|&n| voulue(case(n))).fold(0, |m, n| m | 1 << n)
}
fn losange(centre: Case, rayon: i32) -> u64 {
    masque(|c| ecart(c, centre) <= rayon)
}
#[inline]
fn carre(centre: Case) -> u64 {
    if dedans(centre) { CARRES[num(centre)] } else { masque(|c| autour(c, centre) <= 1) }
}
/// Les cases de chaque carré, calculées une fois pour toutes.
const CARRES: [u64; CASES] = {
    let mut l = [0; CASES];
    let mut n = 0;
    while n < CASES * CASES {
        let (a, b) = (n / CASES, n % CASES);
        let (dx, dy) = ((a / 8) as i32 - (b / 8) as i32, (a % 8) as i32 - (b % 8) as i32);
        if dx * dx <= 1 && dy * dy <= 1 {
            l[a] |= 1 << b;
        }
        n += 1;
    }
    l
};
/// Les numéros des cases d'un masque, dans l'ordre (colonne puis ligne).
fn dans(mut m: u64) -> impl Iterator<Item = usize> {
    std::iter::from_fn(move || {
        if m == 0 {
            return None;
        }
        let n = m.trailing_zeros() as usize;
        m &= m - 1;
        Some(n)
    })
}
#[inline]
fn loin_du_centre(c: Case) -> i32 {
    (2 * c.0 - COLONNES + 1).pow(2) + (2 * c.1 - LIGNES + 1).pow(2)
}
#[inline]
fn distance(a: Case, b: Case) -> i64 {
    (((a.0 - b.0).abs() - 1).max(0) + ((a.1 - b.1).abs() - 1).max(0)) as i64
}
#[inline]
fn vol_d_oiseau(a: Case, b: Case) -> i64 {
    ((a.0 - b.0).pow(2) + (a.1 - b.1).pow(2)) as i64
}
#[inline]
fn bloque_passage(l: u8) -> bool {
    matches!(l, b'H' | b'R' | b'E' | b'J' | b'X')
}
#[inline]
fn bloque_vue(l: u8) -> bool {
    matches!(l, b'H' | b'R')
}
#[inline]
fn au_pas(instant: f64) -> i64 {
    ((instant + 0.5) as i64).div_euclid(PAS) * PAS
}

/// Une petite liste d'unités, sans réserver de mémoire : on en fait des centaines par combat. 40 cases, donc 40 unités en vie au plus.
#[derive(Clone, Copy)]
struct Liste {
    n: usize,
    v: [usize; CASES],
}
impl Liste {
    fn trier(voulues: impl Iterator<Item = usize>) -> Liste {
        let mut l = Liste { n: 0, v: [0; CASES] };
        voulues.for_each(|u| l.push(u));
        l
    }
    #[inline]
    fn push(&mut self, u: usize) {
        self.v[self.n] = u;
        self.n += 1;
    }
    fn retain(&mut self, garder: impl Fn(&usize) -> bool) {
        let mut n = 0;
        for i in 0..self.n {
            if garder(&self.v[i]) {
                self.v[n] = self.v[i];
                n += 1;
            }
        }
        self.n = n;
    }
}
impl std::ops::Deref for Liste {
    type Target = [usize];
    #[inline]
    fn deref(&self) -> &[usize] {
        &self.v[..self.n]
    }
}
impl std::ops::DerefMut for Liste {
    fn deref_mut(&mut self) -> &mut [usize] {
        &mut self.v[..self.n]
    }
}
impl IntoIterator for Liste {
    type Item = usize;
    type IntoIter = std::iter::Take<std::array::IntoIter<usize, CASES>>;
    fn into_iter(self) -> Self::IntoIter {
        self.v.into_iter().take(self.n)
    }
}

/// Pas de chemin (et rien ne peut coûter plus cher).
const LOIN: u16 = u16::MAX;
/// Une colonne de huit cases : le processeur les calcule d'un coup.
type Colonne = [u16; 8];
#[inline]
fn en_colonnes(v: &[u16; CASES]) -> [Colonne; 5] {
    std::array::from_fn(|x| std::array::from_fn(|y| v[x * 8 + y]))
}
/// Le moins cher des quatre voisins, pour les huit cases de la colonne x.
#[inline]
fn voisins(g: &[Colonne; 5], x: usize) -> Colonne {
    let c = &g[x];
    let haut = [LOIN, c[0], c[1], c[2], c[3], c[4], c[5], c[6]];
    let bas = [c[1], c[2], c[3], c[4], c[5], c[6], c[7], LOIN];
    let mut v: Colonne = std::array::from_fn(|y| haut[y].min(bas[y]));
    if x > 0 {
        v = std::array::from_fn(|y| v[y].min(g[x - 1][y]));
    }
    if x < 4 {
        v = std::array::from_fn(|y| v[y].min(g[x + 1][y]));
    }
    v
}
/// Les colonnes, de la plus proche de x à la plus loin : le chemin s'étend dans cet ordre.
const ORDRE: [[usize; 5]; 5] = [[0, 1, 2, 3, 4], [1, 0, 2, 3, 4], [2, 1, 3, 0, 4], [3, 4, 2, 1, 0], [4, 3, 2, 1, 0]];

/// Les chiffres d'une unité, tels qu'affichés dans le jeu.
#[derive(Clone, Copy, Default)]
pub struct Fiche {
    pub vie: i64,
    pub amelioration_vie: i64,
    pub degats: f64,
    pub intervalle_attaque: f64,
    pub portee: i32,
    pub mana_depart: i64,
    pub mana_max: i64,
    pub intervalle_deplacement: f64,
}

/// Une unité de l'équipe de départ. tiers : bit 1, 2, 3 = améliorations 1, 2, 3.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Pion {
    pub nom: u8,
    pub camp: u8,
    pub x: i32,
    pub y: i32,
    pub tiers: u8,
    pub gear: u8,
}

#[derive(Clone, Copy)]
struct Effet {
    nom: u8,
    valeur: f64,
    fin: i64,
    source: i32,
}

#[derive(Clone, Copy)]
struct Geste {
    jeton: u32,
    vitesse: f64,
    depuis: i64,
    elan: f64,
    total: f64,
    cible: Option<usize>,
    case: Option<usize>,
}

/// Le temps qu'il faut (ms, en pas de 0,05 s) pour remplir « reste » à cette vitesse.
fn pas_pour(reste: f64, vitesse: f64) -> i64 {
    (reste / (PAS as f64 * vitesse) - 1e-6).ceil() as i64 * PAS
}

/// Pareil pour l'élan, arrondi au pas le plus proche.
fn au_coup(reste: f64, vitesse: f64) -> i64 {
    (reste / (PAS as f64 * vitesse) + 0.5) as i64 * PAS
}

pub struct Unite {
    pub nom: u8,
    pub camp: u8,
    pub x: i32,
    pub y: i32,
    tiers: u8,
    gear: u8,
    pub pv: f64,
    pub pv_max: i64,
    degats: f64,
    attaque: f64,
    marche: f64,
    portee: i32,
    mana: i64,
    mana_max: i64,
    bouclier: f64,
    effets: Vec<Effet>,
    cible: Option<usize>,
    depart: Option<Case>,
    retour: Option<Case>, // case où elle évite de revenir (oubliée dès qu'elle se bat)
    arrivee: i64,
    brule: bool,
    feu: u32,
    fin_poussee: i64,
    /// Pendant la roulade du Haymaker : son début, sa ligne de départ, le nombre de cases.
    roulade: Option<(i64, i32, i32)>,
    cible_2: Option<usize>,
    a_frappe: bool,
    elan_court: bool,
    etourdi_a: i64,
    reveil: bool,
    vient_de_marcher: bool,
    bonus_mana: u32,
    fin_marche: f64,
    vu: i64,
    vise: Option<usize>,
    suivi: Option<usize>,
    heure_coup: i64,
    geste: Option<Geste>,
    jeton: u32,
    pub vivant: bool,
    blesse: bool,
    attaques: u32,
    patience: u32,
    piranha: bool,
    coup_double: bool,
    /// Assassin : l'instant de sa dernière téléportation.
    disparu: i64,
    epouvantails: u32,
    zone: Option<usize>,
    pub inflige: f64,
    pub recu: f64,
    pub soigne: f64,
    pub eliminations: i64,
    /// L'instant de sa mort (0 = encore en vie). Seulement pour les statistiques.
    pub mort_a: i64,
}

impl Unite {
    fn new(p: Pion, f: &Fiche) -> Unite {
        let mut u = Unite {
            nom: p.nom, camp: p.camp, x: p.x, y: p.y, tiers: p.tiers, gear: p.gear,
            pv: 0.0,
            pv_max: f.vie + f.amelioration_vie * p.tiers.count_ones() as i64,
            degats: f.degats,
            attaque: f.intervalle_attaque * 1000.0,
            marche: f.intervalle_deplacement * 1000.0,
            portee: f.portee, mana: f.mana_depart, mana_max: f.mana_max,
            bouclier: 0.0, effets: Vec::new(), cible: None, depart: None, retour: None, arrivee: 0,
            brule: p.gear == SUN_DAGGER,
            feu: 0, fin_poussee: 0, roulade: None, disparu: -1, cible_2: None, a_frappe: false, elan_court: false,
            etourdi_a: -1, reveil: false, vient_de_marcher: false,
            bonus_mana: 0, fin_marche: 0.0, vu: 0,
            vise: None, suivi: None, heure_coup: 0, geste: None, jeton: 0, vivant: true, blesse: false,
            attaques: 0, patience: 0, piranha: true, coup_double: false, epouvantails: 0,
            zone: None, inflige: 0.0, recu: 0.0, soigne: 0.0, eliminations: 0, mort_a: 0,
        };
        if u.nom == BATTER && u.a(1) {
            u.degats += 1.0;
        }
        if (u.nom == ARCHER || u.nom == SLINGER) && u.a(2) {
            u.portee += 3;
        }
        if u.nom == LOBBER && u.a(1) {
            u.portee = 99;
        }
        if u.nom == HERBALIST && u.a(1) {
            u.mana_max = 4;
        }
        u.pv = u.pv_max as f64;
        u
    }
    #[inline]
    fn a(&self, tier: u8) -> bool {
        self.tiers & (1 << tier) != 0
    }
    #[inline]
    fn pos(&self) -> Case {
        (self.x, self.y)
    }
    #[inline]
    fn devant(&self) -> i32 {
        if self.camp == 0 { -1 } else { 1 }
    }
    #[inline]
    fn en_forme(&self) -> bool {
        self.pv * 2.0 >= self.pv_max as f64
    }
}

struct Zone {
    camp: Option<u8>,
    cases: u64,
    soin: f64,
    lenteur: f64,
    fin: i64,
    source: Option<usize>,
}

struct Fleche {
    u: usize,
    depart: Case,
    sens: (f64, f64),
    degats: f64,
    touches: Vec<usize>,
}

/// Ce qui peut arriver plus tard (dans combat.py : la fonction à appeler).
#[derive(Clone, Copy)]
enum Suite {
    Annonce,
    Commencer(bool),
    FinDuTemps,
    PerdreUnPv,
    Rallumer,
    Bruler(usize, u32),
    Agir(usize, u32),
    Repartir(usize, usize, u32),
    Frapper(usize, Option<usize>, Option<usize>, u32),
    Toucher(usize, usize, f64),
    AvancerFleche(usize, i32),
    ChangerRythme(usize),
    PointDeMana(usize, u32),
    ViderMana(usize, u32),
    Chapeau(usize),
    ChapeauTouche(usize, usize),
    Abimer(usize, i64),
    Baril(usize, u8),
    Renverser(usize, usize),
    Arriver(usize, usize, usize),
    AvancerDe3(usize),
    Bombe(usize, [i8; 5]),
    PousserBouclier(usize, i32),
    SoinMiel(usize),
    Exploser(usize),
    /// qui, sur qui, quel SPECIAL!, jeton
    Lancer(usize, usize, u8, u32),
    Special(usize, usize, u8),
    Soigner(usize, f64, usize),
    SoinDuCoup(usize, f64, bool),
    CoupDeBois(usize, usize, u32),
    Souffler(usize, u32),
    Secousse(usize, u32),
    Disparaitre(usize, u32),
    Sortir(usize, [i8; 4], u32),
    FinMalediction(usize, usize, i64),
    Accelerer(usize, u32),
}

struct Rendezvous {
    quand: i64,
    choix: bool, // au même instant, les coups passent avant les décisions (filmé)
    ordre: u32,
    suite: Suite,
}
impl PartialEq for Rendezvous {
    fn eq(&self, b: &Self) -> bool {
        self.ordre == b.ordre
    }
}
impl Eq for Rendezvous {}
impl PartialOrd for Rendezvous {
    fn partial_cmp(&self, b: &Self) -> Option<Ordering> {
        Some(self.cmp(b))
    }
}
impl Ord for Rendezvous {
    /// À l'envers : BinaryHeap sort le plus grand, on veut le plus tôt.
    fn cmp(&self, b: &Self) -> Ordering {
        (b.quand, b.choix, b.ordre).cmp(&(self.quand, self.choix, self.ordre))
    }
}

const PERSONNE: u8 = 255;

pub struct Combat<'a> {
    fiches: &'a [Fiche],
    cote: i32,
    premier: u8,
    pub t: i64,
    agenda: BinaryHeap<Rendezvous>,
    pub ordre: u32,
    temps_ecoule: bool,
    pub unites: Vec<Unite>,
    cases: [u8; CASES],
    /// Les cases prises, celles à casser, et l'eau : un bit par case.
    occupees: u64,
    casses: u64,
    eau: u64,
    departs: [i64; CASES],
    quittees: [i64; CASES],
    pas: [f64; CASES], // durée du pas de celui qui a quitté la case en sautant
    zones: Vec<Zone>,
    fleches: Vec<Fleche>,
    trous: [u8; CASES],
    terrain: [u8; CASES],
    pv_terrain: [i64; CASES], // 0 = rien à casser
    vue_libre: bool,
    /// D'où l'on voit chaque case, calculé une seule fois tant que les obstacles ne changent pas (0 = pas encore calculé).
    vues: [Cell<u64>; CASES],
}

impl<'a> Combat<'a> {
    /// carte : 40 lettres, ligne par ligne.
    pub fn new(fiches: &'a [Fiche], equipes: &[Pion], carte: &[u8], cote: i32, premier: u8) -> Self {
        let mut c = Combat {
            fiches, cote, premier, t: 0, agenda: BinaryHeap::with_capacity(64), ordre: 0,
            temps_ecoule: false, unites: Vec::with_capacity(16), cases: [PERSONNE; CASES], occupees: 0, casses: 0, eau: 0,
            departs: [0; CASES], quittees: [0; CASES], pas: [0.0; CASES], zones: Vec::new(), fleches: Vec::new(),
            trous: [PERSONNE; CASES], terrain: [b'.'; CASES], pv_terrain: [0; CASES], vue_libre: true,
            vues: [const { Cell::new(0) }; CASES],
        };
        for y in 0..LIGNES {
            for x in 0..COLONNES {
                let l = carte[(y * COLONNES + x) as usize];
                let n = num((x, y));
                c.terrain[n] = l;
                c.pv_terrain[n] = match l {
                    b'H' => 10,
                    b'R' => 25,
                    b'J' | b'X' => 8,
                    _ => 0,
                };
                c.casses |= ((c.pv_terrain[n] != 0) as u64) << n;
                c.eau |= ((l == b'E') as u64) << n;
            }
        }
        c.vue_libre = !c.terrain.iter().any(|&l| bloque_vue(l));
        for &p in equipes {
            c.poser(Unite::new(p, &fiches[p.nom as usize]));
        }
        c
    }

    // --- Outils

    fn poser(&mut self, u: Unite) {
        self.occuper(num(u.pos()), self.unites.len());
        self.unites.push(u);
    }

    #[inline]
    fn occuper(&mut self, n: usize, u: usize) {
        self.cases[n] = u as u8;
        self.occupees |= 1 << n;
    }
    #[inline]
    fn liberer(&mut self, n: usize) {
        self.cases[n] = PERSONNE;
        self.occupees &= !(1 << n);
    }

    fn prevoir(&mut self, delai: f64, suite: Suite) {
        let mut quand = au_pas(self.t as f64 + delai);
        if delai > 0.0 {
            quand = quand.max(self.t + PAS);
        }
        self.ordre += 1;
        let choix = matches!(suite, Suite::Agir(..));
        self.agenda.push(Rendezvous { quand, choix, ordre: self.ordre, suite });
    }

    #[inline]
    fn occupant(&self, c: Case) -> Option<usize> {
        if !dedans(c) {
            return None;
        }
        let u = self.cases[num(c)];
        if u == PERSONNE { None } else { Some(u as usize) }
    }

    fn lettre(&self, c: Case) -> u8 {
        if dedans(c) { self.terrain[num(c)] } else { b'.' }
    }

    fn allies(&self, u: usize) -> Liste {
        let camp = self.unites[u].camp;
        Liste::trier((0..self.unites.len()).filter(|&a| self.unites[a].vivant && self.unites[a].camp == camp))
    }

    fn autres_allies(&self, u: usize) -> Liste {
        let mut l = self.allies(u);
        l.retain(|&a| a != u);
        l
    }

    fn visable(&self, e: usize) -> bool {
        self.unites[e].fin_poussee <= self.t && !self.a_effet(e, INVISIBLE)
    }

    fn ennemis(&self, u: usize, invisibles: bool) -> Liste {
        let camp = self.unites[u].camp;
        Liste::trier((0..self.unites.len()).filter(|&e| {
            let v = &self.unites[e];
            v.vivant && v.camp != camp && (invisibles || self.visable(e))
        }))
    }

    fn par_distance(&self, u: usize, mut liste: Liste, marche: bool) -> Liste {
        if liste.len() < 2 {
            return liste;
        }
        let moi = &self.unites[u];
        let centre = marche && moi.portee == 1;
        let chemins = if centre { Some(self.longueurs(u, false)) } else { None };
        let (pos, devant, droite) = (moi.pos(), moi.devant(), self.droite(u));
        let ordre = |e: usize| {
            let c = self.vue(e);
            let vol = vol_d_oiseau(c, pos);
            let mut pas = distance(pos, c);
            if let Some(chemins) = &chemins {
                pas = Self::autour_de(chemins, c, pas + 100);
            }
            // Filmé 5 fois sur 5 : tant qu'elle peut l'atteindre, une unité de mêlée garde l'ennemi vers qui
            // elle marchait, même si un autre est devenu plus proche.
            let change = if centre { (pas >= 100, moi.suivi != Some(e)) } else { (false, false) };
            (
                change,
                if moi.portee == 1 { pas } else { vol },
                // Filmé : à égalité, un tireur garde l'ennemi vers qui il marchait.
                if centre { (0, loin_du_centre(c)) } else { ((moi.portee > 1 && moi.suivi != Some(e)) as i64, 0) },
                vol,
                -devant * c.1,
                -droite * c.0,
            )
        };
        // Un tri par insertion : la liste est courte, et chaque note n'est calculée qu'une fois.
        let mut notes = [ordre(liste[0]); CASES];
        for i in 1..liste.len() {
            notes[i] = ordre(liste[i]);
        }
        // À nombre de pas égal, le chemin libre d'abord (filmé).
        if centre && (1..liste.len()).any(|i| notes[..i].iter().any(|n| (n.0, n.1) == (notes[i].0, notes[i].1))) {
            let libres = self.longueurs(u, true);
            for i in 0..liste.len() {
                notes[i].2.0 = Self::autour_de(&libres, self.vue(liste[i]), 1600);
            }
        }
        for i in 1..liste.len() {
            let (e, note) = (liste[i], notes[i]);
            let mut k = i;
            while k > 0 && note < notes[k - 1] {
                (liste[k], notes[k]) = (liste[k - 1], notes[k - 1]);
                k -= 1;
            }
            (liste[k], notes[k]) = (e, note);
        }
        liste
    }

    #[inline]
    fn vue(&self, e: usize) -> Case {
        let e = &self.unites[e];
        if e.vu > self.t { e.depart.unwrap() } else { e.pos() }
    }

    #[inline]
    fn droite(&self, u: usize) -> i32 {
        if self.unites[u].camp == 0 { self.cote } else { -self.cote }
    }

    // --- Effets

    #[inline]
    fn a_effet(&self, u: usize, nom: u8) -> bool {
        let u = &self.unites[u];
        u.effets.iter().any(|e| e.nom == nom && e.fin > self.t)
            || (nom == INARRETABLE && u.nom == HAYMAKER && u.a(3) && u.en_forme())
    }

    fn somme(&self, u: usize, nom: u8) -> f64 {
        let mut total = 0.0;
        for e in &self.unites[u].effets {
            if e.nom == nom && e.fin > self.t {
                total += e.valeur;
            }
        }
        total
    }

    /// maximum : 0 = pas de limite.
    fn ajouter_effet(&mut self, u: usize, nom: u8, valeur: f64, duree: Option<f64>, source: i32, maximum: usize) -> bool {
        if !self.unites[u].vivant || self.temps_ecoule {
            return false;
        }
        if IMMOBILISE >> nom & 1 == 1 && self.a_effet(u, INARRETABLE) {
            return false;
        }
        let t = self.t;
        let mut duree = duree;
        if POSITIFS >> nom & 1 == 1 {
            if self.maudit_t3(u) {
                return false;
            }
            if self.gear(u) == MAGICAL_HOURGLASS {
                duree = duree.map(|d| d * 1.75);
            }
        }
        let effets = &mut self.unites[u].effets;
        effets.retain(|e| e.fin > t);
        if maximum > 0 && effets.iter().filter(|e| e.nom == nom && e.source == source).count() >= maximum {
            return false;
        }
        if t < DEBUT {
            duree = duree.map(|d| d + (DEBUT - t) as f64);
        }
        let fin = match duree {
            Some(d) => t + d as i64,
            None => JAMAIS,
        };
        effets.push(Effet { nom, valeur, fin, source });
        let aussitot = self.unites[u].nom == BATTER || (self.unites[u].nom == SLINGER && self.unites[u].a(1));
        if (nom == VITESSE || nom == VITESSE_ATTAQUE || nom == LENT) && (source != CUMUL || aussitot) {
            self.changer_rythme(u);
            if let Some(d) = duree {
                self.prevoir((d as i64) as f64, Suite::ChangerRythme(u));
            }
        }
        if NEGATIFS >> nom & 1 == 1 && self.unites[u].nom == WOODCARVER && self.unites[u].a(3) {
            self.ajouter_effet(u, VITESSE, 0.22, None, COLERE, 3);
        }
        if nom == DESARME {
            self.unites[u].effets.retain(|e| e.source != TORTUE);
        }
        if nom == INARRETABLE {
            self.retirer(u, IMMOBILISE);
        }
        if nom == INVISIBLE {
            self.perdre_de_vue(u, 1);
        }
        if nom == ETOURDI {
            self.arreter_roulade(u);
            self.unites[u].jeton += 1;
            self.unites[u].etourdi_a = t;
            self.unites[u].reveil = true;
            self.prevoir((fin - t) as f64, Suite::Agir(u, self.unites[u].jeton));
        }
        true
    }

    fn effet(&mut self, u: usize, nom: u8, valeur: f64, duree: f64) -> bool {
        self.ajouter_effet(u, nom, valeur, Some(duree), RIEN, 0)
    }

    fn retirer(&mut self, u: usize, noms: u32) {
        let etourdi = self.a_effet(u, ETOURDI);
        self.unites[u].effets.retain(|e| noms >> e.nom & 1 == 0);
        if etourdi && noms >> ETOURDI & 1 == 1 {
            self.unites[u].jeton += 1;
            self.prevoir(0.0, Suite::Agir(u, self.unites[u].jeton));
        }
    }

    /// Le Gear de l'unité, 0 s'il est désarmé.
    #[inline]
    fn gear(&self, u: usize) -> u8 {
        let g = self.unites[u].gear;
        if g == 0 || self.a_effet(u, DESARME) { 0 } else { g }
    }

    fn isole(&self, u: usize) -> bool {
        let moi = &self.unites[u];
        // Filmé : un allié projeté compte encore sur sa case de départ tant qu'il n'est pas retombé.
        !self.unites.iter().enumerate()
            .any(|(i, a)| {
                // Même à l'instant où il retombe ou meurt : les coups passent avant.
                i != u && (a.vivant || a.mort_a == self.t) && a.camp == moi.camp
                    && autour(if a.vu == self.t { a.depart.unwrap_or(a.pos()) } else { self.vue(i) }, moi.pos()) == 1
            })
    }

    fn bonus_vitesse(&self, u: usize) -> f64 {
        let moi = &self.unites[u];
        let mut bonus = self.somme(u, VITESSE) - self.somme(u, LENT);
        if moi.nom == HAYMAKER && moi.a(3) && moi.en_forme() {
            bonus += 0.33;
        }
        if moi.nom == VAGABOND && moi.a(1) && self.isole(u) {
            bonus += 0.25;
        }
        if self.gear(u) == SUN_DAGGER {
            bonus += 1.2;
        }
        for z in &self.zones {
            if z.lenteur != 0.0 && z.fin > self.t && z.camp != Some(moi.camp) && z.cases >> num(moi.pos()) & 1 == 1 {
                bonus -= z.lenteur;
            }
        }
        bonus
    }

    fn temps_attaque(&self, u: usize) -> f64 {
        let mut bonus = self.bonus_vitesse(u) + self.somme(u, VITESSE_ATTAQUE);
        let moi = &self.unites[u];
        if moi.nom == LOBBER && moi.a(2) {
            bonus -= 0.2;
        }
        moi.attaque / f64::max(0.1, 1.0 + bonus)
    }

    // --- PV, soins, mana

    fn blesser(&mut self, u: usize, montant: f64, source: Option<usize>, direct: bool) {
        if !self.unites[u].vivant || self.temps_ecoule {
            return;
        }
        let mut perdu = montant;
        if !direct {
            let defense = self.somme(u, DEFENSE);
            perdu = if montant != 0.0 && defense < 1.0 { millieme(montant * (1.0 - defense)).max(1.0) } else { 0.0 };
            if self.unites[u].nom == MOSSY_ELK || self.unites[u].nom == JUGGERNUT {
                self.gagner_mana(u, 1);
            }
        }
        let v = &mut self.unites[u];
        let absorbe = v.bouclier.min(perdu);
        v.bouclier = millieme(v.bouclier - absorbe);
        let perte = v.pv.min(perdu - absorbe);
        v.pv = millieme(v.pv - perte);
        v.recu += perte + absorbe;
        let (mort, touche) = (v.pv <= 0.0, !v.en_forme() && !v.blesse);
        if let Some(s) = source {
            self.unites[s].inflige += perte + absorbe;
        }
        if mort {
            self.mourir(u, source);
        } else if touche {
            self.unites[u].blesse = true;
            self.wounded(u);
        }
        self.haymaker_change(u);
    }

    /// Filmé 4 fois : sous la moitié de ses PV, le Haymaker T3 ralentit dès le geste en cours.
    #[inline]
    fn haymaker_change(&mut self, u: usize) {
        if self.unites[u].vivant && self.unites[u].nom == HAYMAKER && self.unites[u].a(3) {
            self.changer_rythme(u);
        }
    }

    fn soigner(&mut self, u: usize, montant: f64, source: Option<usize>) {
        if !self.unites[u].vivant || self.temps_ecoule || self.a_effet(u, SANS_SOIN) {
            return;
        }
        let mut montant = montant;
        if self.unites[u].brule && self.gear(u) == SUN_DAGGER {
            montant *= 0.4;
        }
        if montant <= 0.0 {
            return;
        }
        let montant = millieme(montant).max(1.0);
        let v = &mut self.unites[u];
        let gagne = montant.min(v.pv_max as f64 - v.pv);
        v.pv = millieme(v.pv + gagne);
        if let Some(s) = source {
            self.unites[s].soigne += gagne;
        }
        self.haymaker_change(u);
    }

    fn plus_de_pv_max(&mut self, u: usize, montant: i64) {
        self.unites[u].pv_max += montant;
        self.unites[u].pv += montant as f64;
    }

    fn proteger(&mut self, u: usize, montant: i64) {
        if self.unites[u].vivant {
            self.unites[u].bouclier += montant as f64;
        }
    }

    fn gagner_mana(&mut self, u: usize, montant: i64) {
        let u = &mut self.unites[u];
        if u.vivant && u.mana_max != 0 {
            u.mana = u.mana_max.min(u.mana + montant).max(0);
        }
    }

    fn mana_progressif(&mut self, u: usize, total: i64, duree: f64) {
        if self.maudit_t3(u) {
            return;
        }
        let duree = if self.gear(u) == MAGICAL_HOURGLASS { duree * 1.75 } else { duree };
        let attente = (DEBUT - self.t).max(0) as f64;
        let numero = self.unites[u].bonus_mana;
        for i in 0..total {
            self.prevoir(attente + duree * (i + 1) as f64 / total as f64, Suite::PointDeMana(u, numero));
        }
    }

    fn maudit_t3(&self, u: usize) -> bool {
        self.unites[u].effets.iter().any(|e| e.nom == MAUDIT && e.valeur == 3.0 && e.fin > self.t)
    }

    // --- Moments : GO!, WOUNDED!, CRUSH!, REVENGE!

    fn go(&mut self, u: usize) {
        if !self.unites[u].vivant {
            return;
        }
        let v = &self.unites[u];
        let (nom, camp, pos, devant) = (v.nom, v.camp, v.pos(), v.devant());
        let (t1, t2, t3) = (v.a(1), v.a(2), v.a(3));
        let saute = self.gear(u) == FROG_CHARM; // il annule le chapeau, la roulade et le miel (filmé)
        match nom {
            BUCKETEER => {
                self.effet(u, DEFENSE, if t1 { 0.75 } else { 0.5 }, if t2 { 6000.0 } else { 4000.0 });
            }
            ARCHER if t3 => {
                self.effet(u, VITESSE_ATTAQUE, 1.5, 4000.0);
            }
            GARDEN_GNOME => {
                if t3 {
                    self.effet(u, VITESSE_ATTAQUE, 0.5, 4000.0);
                    self.effet(u, DEGATS, 1.0, 4000.0);
                }
                if !saute {
                    self.prevoir(550.0, Suite::Chapeau(u));
                }
            }
            SCARECROW => {
                let profondeur = if t2 { 5 } else { 3 };
                for e in self.ennemis(u, true) {
                    let c = self.unites[e].pos();
                    let n = (c.1 - pos.1) * devant;
                    if (c.0 - pos.0).abs() <= 1 && n >= 1 && n <= profondeur {
                        self.ajouter_effet(e, PROVOQUE, 1.0, Some(if t1 { 5000.0 } else { 2000.0 }), UNITE + u as i32, 0);
                    }
                }
            }
            MOSSY_ELK if t2 => self.mana_progressif(u, 16, 6000.0),
            FROG_WITCH if t3 => self.mana_progressif(u, 14, 4000.0),
            HEXCASTER if t2 => {
                let manque = self.unites[u].mana_max - self.unites[u].mana;
                self.mana_progressif(u, manque, 2000.0);
            }
            BEEKEEPER if !saute => {
                let z = self.creer_miel(Some(camp), carre(pos), if t1 { 3.0 } else { 2.0 }, if t2 { 0.35 } else { 0.0 }, Some(u));
                self.unites[u].zone = Some(z);
            }
            _ => {}
        }
        match self.gear(u) {
            ACORN_BOMB => {
                let (x, y) = (pos.0, pos.1 + 3 * devant);
                let mut cases = [-1i8; 5];
                for (i, c) in [(x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)].into_iter().enumerate() {
                    if dedans(c) {
                        cases[i] = num(c) as i8;
                    }
                }
                self.prevoir(1250.0, Suite::Bombe(u, cases));
            }
            FROG_CHARM => self.prevoir(RETARD_GEAR, Suite::AvancerDe3(u)),
            SHELL_SPROUT => {
                self.proteger(u, 2);
                self.prevoir(RETARD_GEAR + 1000.0, Suite::PousserBouclier(u, 2));
            }
            TURTLE_CHARM => {
                self.ajouter_effet(u, DEFENSE, 1.0, None, TORTUE, 0);
            }
            _ => {}
        }
    }

    fn wounded(&mut self, u: usize) {
        let v = &self.unites[u];
        let (t1, t2, t3) = (v.a(1), v.a(2), v.a(3));
        match v.nom {
            BUCKETEER if t3 => {
                let proches = self.par_distance(u, self.autres_allies(u), false);
                if let Some(&a) = proches.first() {
                    self.effet(a, DEFENSE, if t1 { 0.75 } else { 0.5 }, if t2 { 6000.0 } else { 4000.0 });
                }
            }
            FARMER if t2 => {
                self.effet(u, VITESSE, 0.8, 5000.0);
            }
            WOODCARVER if t1 => {
                self.ajouter_effet(u, DEGATS, 2.0, None, RIEN, 0);
            }
            HUNTER if t3 => {
                self.effet(u, INVISIBLE, 1.0, 2000.0);
                self.effet(u, DEGATS, 2.0, 2000.0);
            }
            VAGABOND if t2 => {
                self.proteger(u, 8);
                self.effet(u, INARRETABLE, 1.0, 8000.0);
            }
            _ => {}
        }
        if self.gear(u) == SHADOW_VEIL {
            self.effet(u, INVISIBLE, 1.0, 2000.0);
        }
    }

    fn crush(&mut self, u: usize, c: Case) {
        self.unites[u].eliminations += 1;
        let v = &self.unites[u];
        let (t2, t3, camp) = (v.a(2), v.a(3), v.camp);
        match v.nom {
            BATTER if t3 => {
                self.effet(u, DEGATS, 2.0, 5000.0);
            }
            DART_THROWER if t2 => {
                self.effet(u, DEGATS, 1.0, 8000.0);
            }
            WOODCARVER if t2 => self.soigner(u, self.unites[u].pv_max as f64 * 0.15, Some(u)),
            HUNTER if t2 => {
                self.ajouter_effet(u, VITESSE_ATTAQUE, 0.5, Some(4000.0), CHASSE, 3);
            }
            ASSASSIN if t2 => {
                self.effet(u, INVISIBLE, 1.0, 2000.0);
            }
            _ => {}
        }
        match self.gear(u) {
            PIRANHA => self.unites[u].piranha = true,
            STRAWMAN_GEAR if self.unites[u].epouvantails < 4 && self.occupant(c).is_none() => {
                self.unites[u].epouvantails += 1;
                self.invoquer(STRAWMAN, camp, c, None, PAS as f64);
            }
            _ => {}
        }
    }

    fn perdre_de_vue(&mut self, u: usize, portee: i32) {
        for e in 0..self.unites.len() {
            let v = &self.unites[e];
            if v.vivant && v.vise == Some(u) && self.t < v.heure_coup && v.portee as i32 >= portee {
                // Filmé : un coup de contact qui allait partir au pas suivant part quand même, dans le vide.
                if !self.unites[u].vivant && v.portee == 1 && v.heure_coup <= self.t + PAS {
                    continue;
                }
                self.unites[e].vise = None;
                self.unites[e].a_frappe = false;
                if !self.a_effet(e, ETOURDI) {
                    self.unites[e].jeton += 1;
                    self.prevoir(PAS as f64, Suite::Agir(e, self.unites[e].jeton));
                }
            }
        }
    }

    fn mourir(&mut self, u: usize, tueur: Option<usize>) {
        self.unites[u].vivant = false;
        self.unites[u].mort_a = self.t;
        self.unites[u].jeton += 1;
        let (nom, camp, pos, t3) = (self.unites[u].nom, self.unites[u].camp, self.unites[u].pos(), self.unites[u].a(3));
        if self.occupant(pos) == Some(u) {
            self.liberer(num(pos));
        }
        // Filmé : tuée par le coup qui la projette, elle ne garde plus sa case de départ.
        if let (Some(depart), true) = (self.unites[u].depart, self.unites[u].fin_poussee > self.t) {
            self.quittees[num(depart)] = self.t;
        }
        self.perdre_de_vue(u, 1);
        for a in self.allies(u) {
            if self.unites[a].nom == DART_THROWER && self.unites[a].a(3) {
                self.ajouter_effet(a, VITESSE, 0.14, None, ALLIE, 6);
            }
        }
        if let Some(q) = tueur {
            if self.unites[q].vivant && self.unites[q].camp != camp {
                self.crush(q, pos);
            }
        }
        if nom == SEEDLING {
            self.prevoir(MECHE, Suite::Exploser(u));
        } else if nom == SCARECROW && t3 {
            if let Some(q) = tueur {
                if self.unites[q].vivant {
                    self.effet(q, ETOURDI, 1.0, 1000.0);
                    self.blesser(q, 13.0, Some(u), false);
                }
            }
        }
    }

    fn exploser(&mut self, u: usize) {
        let v = &self.unites[u];
        let (t1, t2, t3, pos) = (v.a(1), v.a(2), v.a(3), v.pos());
        for e in self.ennemis(u, true) {
            if ecart(self.unites[e].pos(), pos) <= if t2 { 3 } else { 2 } {
                self.effet(e, ETOURDI, 1.0, 1500.0);
                if t3 {
                    self.effet(e, ENRACINE, 1.0, 6000.0);
                }
                self.blesser(e, if t1 { 15.0 } else { 10.0 }, Some(u), false);
            }
        }
    }

    // --- Détail des capacités GO!

    fn chapeau(&mut self, u: usize) {
        let v = &self.unites[u];
        if !v.vivant {
            return;
        }
        let (x, depart, devant, camp) = (v.x, v.y, v.devant(), v.camp);
        let degats = if v.a(1) { 20 } else { 12 };
        let rouleur = self.haymaker_en_face(u);
        let mut y = depart + devant;
        while (0..LIGNES).contains(&y) {
            let cases = (y - depart).abs() as f64;
            if rouleur.is_some_and(|(_, dans)| dans <= cases * 125.0) {
                break;
            }
            if bloque_vue(self.terrain[num((x, y))]) {
                self.prevoir(cases * 125.0, Suite::Abimer(num((x, y)), degats));
                return;
            }
            if let Some(e) = self.occupant((x, y)) {
                if self.unites[e].camp != camp && !self.en_l_air(e) {
                    self.prevoir(cases * 1000.0 / 8.0, Suite::ChapeauTouche(u, e));
                    return;
                }
            }
            y += devant;
        }
        if let Some((e, dans)) = rouleur {
            self.prevoir(dans, Suite::ChapeauTouche(u, e));
        }
    }

    /// Le Haymaker qui roule vers ce Garden Gnome, et dans combien de ms le chapeau le croise.
    fn haymaker_en_face(&self, u: usize) -> Option<(usize, f64)> {
        let v = &self.unites[u];
        let mut choix: Option<(usize, f64)> = None;
        for (i, e) in self.unites.iter().enumerate() {
            let Some((depart, ligne, cases)) = e.roulade else { continue };
            if !e.vivant || e.camp == v.camp || e.x != v.x {
                continue;
            }
            let reste = cases as f64 - (self.t - depart) as f64 / 300.0;
            let loin = (ligne as f64 + e.devant() as f64 * (cases as f64 - reste) - v.y as f64) * v.devant() as f64;
            if loin <= 0.0 {
                continue;
            }
            let mut dans = loin / (1.0 / 125.0 + 1.0 / 300.0);
            if dans > reste * 300.0 {
                dans = (loin - reste) * 125.0;
            }
            if choix.is_none_or(|(_, d)| dans < d) {
                choix = Some((i, dans));
            }
        }
        choix
    }

    fn deplacer_vers(&mut self, u: usize, c: Case, saut: bool, duree: f64) {
        let ancienne = self.unites[u].pos();
        let n = num(ancienne);
        self.liberer(n);
        self.departs[n] = self.t;
        self.quittees[n] = self.t + duree as i64;
        self.pas[n] = 0.0;
        let v = &mut self.unites[u];
        v.depart = Some(ancienne);
        v.retour = v.depart;
        v.arrivee = self.t + duree as i64;
        v.vu = if saut { self.t + VU_APRES.min(duree as i64 / 2) } else { 0 };
        (v.x, v.y) = c;
        self.occuper(num(c), u);
    }

    fn roulades(&mut self) {
        let mut rouleurs = self.dans_l_ordre();
        rouleurs.retain(|&u| self.unites[u].nom == HAYMAKER && !self.a_effet(u, ENRACINE) && self.gear(u) != FROG_CHARM);
        for u in rouleurs {
            for e in 0..self.unites.len() {
                let (a, b) = (&self.unites[u], &self.unites[e]);
                let mut devant = ((b.y - a.y) * a.devant()) as f64;
                if !b.vivant || b.camp == a.camp || b.x != a.x || devant < 1.0 {
                    continue;
                }
                if rouleurs.contains(&e) {
                    devant /= 2.0;
                }
                if devant <= 3.0 {
                    self.prevoir(300.0 * devant - 50.0, Suite::Renverser(u, e));
                }
            }
        }
        for u in rouleurs {
            let v = &self.unites[u];
            let (depart, devant) = (v.pos(), v.devant());
            let mut longueur = 0;
            while longueur < 3 && dedans((depart.0, depart.1 + (longueur + 1) * devant)) {
                longueur += 1;
            }
            self.liberer(num(depart));
            self.unites[u].roulade = Some((self.t, depart.1, longueur));
            self.unites[u].y = depart.1 + longueur * devant;
            self.prevoir((300 * longueur) as f64, Suite::Arriver(u, num(depart), longueur as usize));
        }
    }

    /// Étourdi en pleine roulade, il s'arrête net sur la dernière case atteinte, ou celle d'avant si elle est prise.
    fn arreter_roulade(&mut self, u: usize) {
        let Some((debut, ligne, cases)) = self.unites[u].roulade.take() else { return };
        let (x, devant) = (self.unites[u].x, self.unites[u].devant());
        let depart = (x, ligne);
        let mut arret = if self.occupant(depart).is_none() { depart } else { self.case_de_poussee(u, depart).unwrap_or(depart) };
        for n in (1..=cases.min(((self.t - debut) / 300) as i32)).rev() {
            let c = (x, ligne + n * devant);
            if self.praticable(c) && self.quittees[num(c)] <= self.t {
                arret = c;
                break;
            }
        }
        (self.unites[u].x, self.unites[u].y) = arret;
        self.occuper(num(arret), u);
    }

    /// Elle saute avec son Frog Charm : les GO! qui mettent du temps à partir (chapeau, roulade, Acorn Bomb) ne la touchent pas.
    fn en_l_air(&self, e: usize) -> bool {
        self.gear(e) == FROG_CHARM && self.unites[e].fin_poussee > self.t
    }

    fn renverser(&mut self, u: usize, e: usize) {
        if !self.unites[u].vivant || !self.unites[e].vivant || self.unites[u].roulade.is_none() || self.en_l_air(e) {
            return;
        }
        self.blesser(e, 5.0, Some(u), false);
        if self.unites[u].a(1) {
            self.ajouter_effet(u, DEGATS, 1.0, None, RIEN, 0);
        }
        if self.unites[u].a(2) {
            self.plus_de_pv_max(u, 8);
        }
    }

    fn arriver(&mut self, u: usize, depart: usize, longueur: usize) {
        if self.unites[u].roulade.take().is_none() || !self.unites[u].vivant {
            return;
        }
        let (depart, devant) = (case(depart), self.unites[u].devant());
        let mut reste = longueur as i32;
        let c = loop {
            let c = (depart.0, depart.1 + reste * devant);
            let occupant = self.occupant(c);
            // Une grenouille en l'air garde la case qu'elle quitte, et celle où ils devaient tomber tous les deux (filmé).
            let tenue = self.quittees[num(c)] > self.t;
            if occupant.is_none() && !bloque_passage(self.lettre(c)) && !tenue {
                break c;
            }
            if let Some(libre) = self.case_de_poussee(u, c) {
                if let Some(o) = occupant {
                    self.deplacer_vers(o, libre, false, 600.0);
                    let retour = self.t + POUSSEE;
                    if retour > DEBUT {
                        self.unites[o].fin_poussee = retour;
                        self.unites[o].jeton += 1;
                        self.prevoir(POUSSEE as f64, Suite::Agir(o, self.unites[o].jeton));
                    }
                    break c;
                }
                (self.unites[u].x, self.unites[u].y) = c;
                self.occuper(num(c), u);
                self.deplacer_vers(u, libre, true, REBOND_FOIN as f64);
                self.unites[u].fin_poussee = self.t + REBOND_FOIN;
                self.unites[u].jeton += 1;
                if tenue {
                    self.unites[u].retour = None; // filmé : il peut revenir tout de suite sur cette case
                }
                // Contre une grenouille, on le voit retomber un pas avant qu'il agisse (filmé).
                let suite = REBOND_FOIN + if tenue { ATTENTE } else { 0 };
                self.prevoir(suite as f64, Suite::Agir(u, self.unites[u].jeton));
                return;
            }
            if reste == 0 {
                break c;
            }
            reste -= 1;
        };
        (self.unites[u].x, self.unites[u].y) = c;
        self.occuper(num(c), u);
    }

    fn praticable(&self, c: Case) -> bool {
        dedans(c) && self.cases[num(c)] == PERSONNE && !bloque_passage(self.terrain[num(c)])
    }

    fn case_de_poussee(&self, u: usize, c: Case) -> Option<Case> {
        let (d, v, (x, y)) = (self.droite(u), self.unites[u].devant(), c);
        [(x, y + v), (x + d, y + v), (x - d, y + v), (x + d, y), (x - d, y)]
            .into_iter()
            .find(|&c| self.praticable(c))
    }

    fn avancer_de_3(&mut self, u: usize) {
        if !self.unites[u].vivant || self.a_effet(u, ENRACINE) || self.gear(u) != FROG_CHARM {
            return; // dernier cas : Haymaker T3 désarmé, il roule au lieu de sauter (estimé)
        }
        let (pos, devant) = (self.unites[u].pos(), self.unites[u].devant());
        for n in [3, 2, 1] {
            let mut c = Some((pos.0, pos.1 + n * devant));
            if !dedans(c.unwrap()) {
                continue;
            }
            let mut duree = SAUT_GRENOUILLE;
            // Un Haymaker roule vers la même case : chacun rebondit une case devant lui, sans se pousser (filmé 2 fois).
            let visee = c.filter(|&c| self.unites.iter().any(|e| e.vivant && e.roulade.is_some() && e.pos() == c));
            if visee.is_some() || !self.praticable(c.unwrap()) {
                c = if n == 3 { self.case_de_poussee(u, c.unwrap()) } else { None };
                duree += REBOND;
            }
            if let Some(c) = c {
                self.deplacer_vers(u, c, true, duree as f64);
                if let Some(v) = visee {
                    self.quittees[num(v)] = self.t + duree - ATTENTE;
                    (self.departs[num(v)], self.pas[num(v)]) = (self.t, 0.0); // personne ne peut y entrer d'ici là
                }
                // Les autres la voient retomber un pas avant qu'elle agisse : ils partent les premiers (filmé 4 fois).
                self.unites[u].fin_poussee = self.t + duree - ATTENTE;
                if duree > SAUT_GRENOUILLE {
                    self.unites[u].vu = self.unites[u].fin_poussee; // filmé : tant qu'elle rebondit, les autres la croient à son départ
                }
                self.unites[u].jeton += 1;
                self.prevoir(duree as f64, Suite::Agir(u, self.unites[u].jeton));
                return;
            }
        }
    }

    fn bombe(&mut self, u: usize, cases: [i8; 5]) {
        let mut touches = self.ennemis(u, true);
        touches.retain(|&e| cases.contains(&(num(self.unites[e].pos()) as i8)) && !self.en_l_air(e));
        for e in touches {
            self.blesser(e, 6.0, Some(u), false);
        }
        for c in cases {
            if c >= 0 {
                self.abimer(c as usize, 6);
            }
        }
        if !touches.is_empty() {
            self.mana_progressif(u, 2 * touches.len() as i64, 3000.0);
        }
    }

    fn pousser_bouclier(&mut self, u: usize, donnes: i32) {
        if self.unites[u].vivant && self.unites[u].bouclier > 0.0 && donnes < 28 && self.gear(u) == SHELL_SPROUT {
            self.proteger(u, 1);
            self.prevoir(1000.0, Suite::PousserBouclier(u, donnes + 1));
        }
    }

    fn racines(&mut self, u: usize) {
        let v = &self.unites[u];
        let (pos, camp, devant, t1, t2, t3) = (v.pos(), v.camp, v.devant(), v.a(1), v.a(2), v.a(3));
        if let Some(e) = self.occupant((pos.0, pos.1 + 4 * devant)) {
            if self.unites[e].camp != camp {
                self.effet(e, ENRACINE, 1.0, if t1 { 5000.0 } else { 3000.0 });
                if t2 {
                    self.effet(e, DESARME, 1.0, 10000.0);
                }
                self.blesser(e, 6.0, Some(u), false);
            }
        }
        if t3 {
            for x in [pos.0 - 1, pos.0 + 1] {
                if let Some(a) = self.occupant((x, pos.1)) {
                    if self.unites[a].camp == camp {
                        self.effet(a, ENRACINE, 1.0, 5000.0);
                        self.proteger(a, 10);
                    }
                }
            }
        }
    }

    // --- Miel

    fn creer_miel(&mut self, camp: Option<u8>, cases: u64, soin: f64, lenteur: f64, source: Option<usize>) -> usize {
        let attente = (DEBUT - 300 - self.t).max(0);
        self.zones.push(Zone { camp, cases, soin, lenteur, fin: self.t + 6000 + attente, source });
        let z = self.zones.len() - 1;
        self.prevoir((1000 + attente) as f64, Suite::SoinMiel(z));
        z
    }

    fn soin_miel(&mut self, z: usize) {
        let Zone { camp, cases, soin, fin, source, .. } = self.zones[z];
        if self.t > fin {
            return;
        }
        for u in 0..self.unites.len() {
            let v = &self.unites[u];
            if v.vivant && cases >> num(v.pos()) & 1 == 1 && (camp.is_none() || camp == Some(v.camp)) {
                self.soigner(u, soin, source);
            }
        }
        self.prevoir(1000.0, Suite::SoinMiel(z));
    }

    // --- Terrain

    fn abimer(&mut self, n: usize, montant: i64) {
        if self.pv_terrain[n] == 0 {
            return;
        }
        self.pv_terrain[n] -= montant;
        if self.pv_terrain[n] > 0 {
            return;
        }
        self.pv_terrain[n] = 0;
        self.casses &= !(1 << n);
        let lettre = self.terrain[n];
        self.terrain[n] = b'.';
        self.vue_libre = !self.terrain.iter().any(|&l| bloque_vue(l));
        self.vues.iter().for_each(|v| v.set(0));
        if lettre == b'J' || lettre == b'X' {
            self.prevoir(1000.0, Suite::Baril(n, lettre));
        }
    }

    fn abimer_zone(&mut self, cases: u64, montant: i64) {
        for n in dans(cases) {
            self.abimer(n, montant);
        }
    }

    fn baril(&mut self, n: usize, lettre: u8) {
        let cases = carre(case(n));
        if lettre == b'J' {
            self.creer_miel(None, cases, 2.0, 0.0, None);
            return;
        }
        for u in 0..self.unites.len() {
            if self.unites[u].vivant && cases >> num(self.unites[u].pos()) & 1 == 1 {
                self.effet(u, ETOURDI, 1.0, 2000.0);
                self.blesser(u, 10.0, None, false);
            }
        }
        self.abimer_zone(cases, 10);
    }

    fn voit(&self, a: Case, b: Case) -> bool {
        if self.vue_libre {
            return true;
        }
        let (dx, dy) = (b.0 - a.0, b.1 - a.1);
        let (long, court) = (dx.abs().max(dy.abs()), dx.abs().min(dy.abs()));
        for i in 1..long {
            let dessous = (2 * i * court + long - 1) / (2 * long);
            let dessus = (2 * i * court + long) / (2 * long);
            for j in [dessous, dessus] {
                let c = if dx.abs() >= dy.abs() {
                    (a.0 + dx.signum() * i, a.1 + dy.signum() * j)
                } else {
                    (a.0 + dx.signum() * j, a.1 + dy.signum() * i)
                };
                if bloque_vue(self.terrain[num(c)]) {
                    return false;
                }
            }
        }
        true
    }

    /// Les cases d'où cette unité toucherait la case b. Pareil que « touche_case » pour chaque case, en plus rapide.
    fn d_ou_toucher(&self, u: usize, b: Case) -> u64 {
        let u = &self.unites[u];
        let proches = if u.portee == 1 { carre(b) & !(1 << num(b)) } else { masque(|c| a_portee(c, b, u.portee)) };
        if u.portee == 1 || u.nom == LOBBER || self.vue_libre {
            return proches;
        }
        let vue = &self.vues[num(b)];
        if vue.get() == 0 {
            vue.set(masque(|c| self.voit(c, b)));       // jamais 0 : une case se voit elle-même
        }
        proches & vue.get()
    }

    // --- Cible et déplacement

    fn peut_toucher(&self, u: usize, depuis: Case, e: usize) -> bool {
        if self.touche_case(u, depuis, self.vue(e)) {
            return true;
        }
        let v = &self.unites[e];
        self.unites[u].cible == Some(e) && v.arrivee > self.t && self.touche_case(u, depuis, v.depart.unwrap())
    }

    #[inline]
    fn touche_case(&self, u: usize, depuis: Case, c: Case) -> bool {
        let u = &self.unites[u];
        a_portee(depuis, c, u.portee) && (u.portee == 1 || u.nom == LOBBER || self.voit(depuis, c))
    }

    /// L'ennemi le plus loin. À égalité, l'ordre habituel.
    fn plus_loin(&self, u: usize, ennemis: Liste) -> Option<usize> {
        let pos = self.unites[u].pos();
        let loin = |e: usize| (ecart(pos, self.unites[e].pos()), vol_d_oiseau(pos, self.unites[e].pos()));
        let mut meilleur: Option<usize> = None;
        for e in self.par_distance(u, ennemis, false) {
            if meilleur.is_none_or(|m| loin(e) > loin(m)) {
                meilleur = Some(e);
            }
        }
        meilleur
    }

    /// Le Scarecrow que l'unité doit attaquer : le dernier posé, s'il y en a plusieurs.
    fn provocateur(&self, u: usize) -> Option<usize> {
        self.unites[u].effets.iter()
            .filter(|e| e.nom == PROVOQUE && e.fin > self.t)
            .map(|e| (e.source - UNITE) as usize)
            .filter(|&q| self.unites[q].vivant)
            .max()
    }

    fn choisir_cible(&self, u: usize) -> Option<usize> {
        let moi = &self.unites[u];
        if let Some(q) = self.provocateur(u) {
            return if self.peut_toucher(u, moi.pos(), q) { Some(q) } else { None };
        }
        // Tant qu'elle peut toucher sa cible, elle la garde.
        if let Some(c) = moi.cible {
            let v = &self.unites[c];
            if v.vivant && v.camp != moi.camp && self.visable(c) && self.peut_toucher(u, moi.pos(), c) {
                return Some(c);
            }
        }
        let mut proches = self.ennemis(u, false);
        proches.retain(|&e| self.peut_toucher(u, moi.pos(), e));
        if proches.is_empty() {
            return None;
        }
        if moi.nom == LOBBER {
            return self.plus_loin(u, proches);
        }
        let rang = self.par_distance(u, proches, false);
        if moi.portee == 1 {
            // min_by_key garde le premier à égalité, comme en Python.
            return rang.into_iter().min_by_key(|&e| -moi.devant() * self.vue(e).1);
        }
        Some(rang[0])
    }

    #[inline]
    fn cout(&self, n: usize, degats: i64) -> i64 {
        if self.pv_terrain[n] == 0 {
            return 1;
        }
        1 + CASES_PAR_COUP * ((self.pv_terrain[n] + degats - 1) / degats)
    }

    fn gene(&self, u: usize, n: usize) -> f64 {
        let moi = &self.unites[u];
        let autre = self.cases[n];
        if autre == PERSONNE && moi.retour.is_some_and(|d| num(d) == n)
            && (moi.patience > 0 || self.provocateur(u).is_some()) {
            return RETOUR;
        }
        let immobile;
        if autre == PERSONNE {
            if moi.portee > 1 || self.libre(u, n) {
                return 0.0;
            }
            let depuis = self.t - self.departs[n];
            if (0..PAS).contains(&depuis) {
                return 0.0; // filmé : quittée à cet instant, elle attend qu'elle se libère
            }
            immobile = depuis < 0;
            if immobile && ecart(moi.pos(), case(n)) <= 1 {
                return GENE_BLOQUEE;
            }
        } else {
            let autre = &self.unites[autre as usize];
            if autre.fin_poussee > self.t {
                return 0.0;
            }
            immobile = autre.fin_marche <= self.t as f64;
            if !immobile && autre.camp == moi.camp && autre.cible.is_some_and(|c| self.unites[c].vivant) {
                return GENE_BLOQUEE; // filmé : cet allié saute vers la place d'où il va frapper
            }
        }
        match (immobile, moi.patience > 0) {
            (true, true) => GENE_BLOQUEE,
            (true, false) => GENE + GENE_IMMOBILE, // filmé : trois pas plutôt que buter derrière un allié
            _ => GENE,
        }
    }

    /// Ce que coûte chaque case à cette unité, en seizièmes de pas : son prix, puis la gêne.
    fn poids(&self, u: usize, degats: i64) -> [u16; CASES] {
        let mut poids = [16; CASES];
        for n in dans(self.casses) {
            poids[n] = 16 * self.cout(n, degats) as u16;
        }
        // Une case vide, et libérée depuis longtemps, ne gêne personne.
        let mut genantes = self.occupees | self.unites[u].retour.map_or(0, |c| 1 << num(c));
        for (n, &q) in self.quittees.iter().enumerate() {
            genantes |= ((q > self.t) as u64) << n;
        }
        for n in dans(genantes) {
            poids[n] += (16.0 * self.gene(u, n)) as u16;
        }
        poids
    }

    /// Ce qu'il reste à payer depuis chaque case jusqu'à la plus proche des arrivées, autour de b. Les cases plus loin que l'unité restent à LOIN.
    fn distances(&self, arrivees: u64, u: usize, poids: &[u16; CASES], b: Case) -> [u16; CASES] {
        let but = num(self.unites[u].pos());
        let prix = en_colonnes(poids);
        let mut mur = [[0; 8]; 5];
        dans(self.eau).for_each(|n| mur[n / 8][n % 8] = LOIN);
        let mut couts: [Colonne; 5] = std::array::from_fn(|x| std::array::from_fn(|y| if arrivees >> (x * 8 + y) & 1 == 1 { 0 } else { LOIN }));
        // Le coût d'une case, plus son poids : ce que paie la voisine.
        let mut sortir: [Colonne; 5] = std::array::from_fn(|x| std::array::from_fn(|y| couts[x][y].saturating_add(prix[x][y])));
        let mut change = arrivees != 0;
        while change {
            change = false;
            for x in ORDRE[b.0 as usize] {
                let (v, m, c, p) = (voisins(&sortir, x), &mur[x], couts[x], &prix[x]);
                let nouveau: Colonne = std::array::from_fn(|y| c[y].min(v[y] | m[y]));
                if nouveau != c {
                    change = true;
                    couts[x] = nouveau;
                    sortir[x] = std::array::from_fn(|y| nouveau[y].saturating_add(p[y]));
                }
            }
        }
        let limite = couts[but / 8][but % 8];
        std::array::from_fn(|n| {
            let c = couts[n / 8][n % 8];
            if c > limite || (c == limite && n > but) { LOIN } else { c }
        })
    }

    fn force(&self, u: usize) -> i64 {
        arrondi(self.puissance(u)).max(1)
    }

    /// Le nombre de pas jusqu'à chaque case. libres : en seizièmes de pas, avec ce que coûtent les cases occupées.
    fn longueurs(&self, u: usize, libres: bool) -> [Colonne; 5] {
        let degats = self.force(u);
        let mut prix = [if libres { 16u16 } else { 1 }; CASES];
        for n in dans(self.casses) {
            prix[n] *= self.cout(n, degats) as u16;
        }
        if libres {
            dans(self.occupees).for_each(|n| prix[n] += DETOUR);
        }
        dans(self.eau).for_each(|n| prix[n] = LOIN);
        let prix = en_colonnes(&prix);
        let depart = self.unites[u].pos();
        let mut total = [[LOIN; 8]; 5];
        total[depart.0 as usize][depart.1 as usize] = 0;
        let mut change = true;
        while change {
            change = false;
            for x in ORDRE[depart.0 as usize] {
                let (v, c, p) = (voisins(&total, x), total[x], &prix[x]);
                let nouveau: Colonne = std::array::from_fn(|y| c[y].min(v[y].saturating_add(p[y])));
                if nouveau != c {
                    change = true;
                    total[x] = nouveau;
                }
            }
        }
        total
    }

    /// Le plus petit total parmi les cases autour de c.
    fn autour_de(total: &[Colonne; 5], c: Case, depart: i64) -> i64 {
        dans(carre(c) & !(1 << num(c))).fold(depart, |m, n| m.min(total[n / 8][n % 8] as i64))
    }

    fn prochain_pas(&mut self, u: usize) -> Option<usize> {
        let buts = self.par_distance(u, self.ennemis(u, false), true);
        self.unites[u].suivi = buts.first().copied();
        let buts = self.provocateur(u).map(|q| Liste::trier([q].into_iter())).unwrap_or(buts);
        let moi = &self.unites[u];
        let degats = self.force(u);
        let ici = num(moi.pos());
        // Si tout est pris autour du premier ennemi, on essaie les suivants, puis on revient au premier.
        let poids = self.poids(u, degats);
        const GARDES: usize = 7; // au-delà (très rare), on refait le calcul
        let mut calculs = [[LOIN; CASES]; GARDES + 1];
        let tours = (0..buts.len()).map(|i| (i, false)).chain((0..buts.len()).map(|i| (i, true)));
        for (i, bouche) in tours {
            let b = self.vue(buts[i]);
            if !bouche || i >= GARDES {
                calculs[i.min(GARDES)] = self.distances(self.d_ou_toucher(u, b) & !self.eau & !(1 << num(b)), u, &poids, b);
            }
            let couts = &calculs[i.min(GARDES)];
            if couts[ici] == LOIN || (couts[ici] >= (16.0 * GENE_BLOQUEE) as u16 && moi.patience != 0 && !bouche) {
                continue;
            }
            let choix = self.meilleure_voisine(u, ici, couts, &poids, b);
            if let Some(c) = choix {
                if self.pv_terrain[c] == 0 {
                    if let Some(s) = self.meilleure_voisine(u, c, couts, &poids, b) {
                        if self.pv_terrain[s] != 0 && autour(moi.pos(), case(s)) == 1 {
                            return Some(s);
                        }
                    }
                }
            }
            return choix;
        }
        None
    }

    fn duree_du_pas(&self, u: usize) -> f64 {
        let mut bonus = self.bonus_vitesse(u);
        if self.unites[u].nom == VAGABOND && self.unites[u].a(1) && self.isole(u) {
            bonus -= 0.18; // mesuré (7 sauts) : 0,7 s par case, son T1 accélère surtout ses coups
        }
        self.unites[u].marche / f64::max(0.1, 1.0 + bonus)
    }

    /// Filmé (10 combats) : on entre aussitôt dans une case quittée si on n'est pas plus rapide que
    /// celui qui part. Sinon, on attend presque la fin de son pas.
    fn libre(&self, u: usize, n: usize) -> bool {
        self.quittees[n] <= self.t
            || (self.pas[n] > 0.0 && self.departs[n] < self.t && self.pas[n] <= self.duree_du_pas(u))
    }

    fn meilleure_voisine(&self, u: usize, depuis: usize, couts: &[u16; CASES], poids: &[u16; CASES], b: Case) -> Option<usize> {
        let (x, y) = case(depuis);
        let droite = self.droite(u);
        let mut meilleure = None;
        for (sx, sy) in [(0, -1), (-1, 0), (1, 0), (0, 1)] {
            let c = (x + sx, y + sy);
            if !dedans(c) || couts[num(c)] == LOIN {
                continue;
            }
            let n = num(c);
            let total = couts[n].saturating_add(poids[n]);
            if total == couts[depuis] && self.libre(u, n) {
                let bon_sens = if sx != 0 { sx == (b.0 - x).signum() } else { sy == (b.1 - y).signum() };
                let note = (self.pv_terrain[n] != 0, loin_du_centre(c), !bon_sens, sx != droite, n);
                if meilleure.is_none_or(|m| note < m) {
                    meilleure = Some(note);
                }
            }
        }
        meilleure.map(|m| m.4)
    }

    // --- Le tour d'une unité

    fn agir(&mut self, u: usize, jeton: u32) {
        if !self.unites[u].vivant || jeton != self.unites[u].jeton || self.temps_ecoule {
            return;
        }
        if self.a_effet(u, ETOURDI) {
            let fin = self.unites[u].effets.iter().filter(|e| e.nom == ETOURDI).map(|e| e.fin).max().unwrap();
            self.prevoir((fin - self.t) as f64, Suite::Agir(u, jeton));
            return;
        }
        let reveil = std::mem::replace(&mut self.unites[u].reveil, false);
        if self.unites[u].mana_max != 0 && self.unites[u].mana >= self.unites[u].mana_max {
            if let Some(duree) = self.special(u, reveil) {
                self.unites[u].a_frappe = self.unites[u].nom != MOSSY_ELK;
                self.unites[u].elan_court = self.unites[u].nom == MOSSY_ELK;
                self.prevoir(duree, Suite::Agir(u, jeton));
                return;
            }
        }
        let cible = self.choisir_cible(u);
        self.unites[u].cible = cible;
        if cible.is_some() {
            self.commencer_attaque(u, cible, None);
            return;
        }
        let moi = &self.unites[u];
        let vol = self.unites.iter()
            .filter(|e| e.vivant && e.camp != moi.camp && e.fin_poussee > self.t && e.vu <= self.t && self.touche_case(u, moi.pos(), e.pos()))
            .map(|e| e.fin_poussee - self.t)
            .min();
        if let Some(vol) = vol {
            self.prevoir(vol as f64, Suite::Agir(u, jeton));
            return;
        }
        let choix = if self.a_effet(u, ENRACINE) { self.obstacle_voisin(u) } else { self.prochain_pas(u) };
        if let Some(n) = choix {
            if self.pv_terrain[n] != 0 {
                self.commencer_attaque(u, None, Some(n));
                return;
            }
        }
        if self.unites[u].a_frappe && self.unites[u].nom == HUNTER {
            self.unites[u].a_frappe = false;
            self.prevoir(REPRISE_HUNTER, Suite::Agir(u, jeton));
            return;
        }
        let occupant = choix.and_then(|n| self.occupant(case(n)));
        if choix.is_none() || occupant.is_some() {
            self.unites[u].patience += 1;
            let vol = occupant.map_or(0, |a| self.unites[a].fin_poussee - self.t);
            self.prevoir(ATTENTE.max(vol) as f64, Suite::Agir(u, jeton));
            return;
        }
        let duree = self.duree_du_pas(u);
        let depart = num(self.unites[u].pos());
        self.deplacer_vers(u, case(choix.unwrap()), true, f64::min(350.0, duree * 0.6));
        self.unites[u].vient_de_marcher = true;
        self.pas[depart] = duree;
        self.quittees[depart] = self.t + (duree * 0.8) as i64; // mesuré : 0,6 s derrière un Vagabond
        self.unites[u].cible = self.choisir_cible(u); // filmé (18 combats) : déjà choisie au moment du saut
        self.unites[u].fin_marche = self.t as f64 + duree;
        self.prevoir(duree, Suite::Agir(u, jeton));
    }

    fn obstacle_voisin(&self, u: usize) -> Option<usize> {
        let moi = &self.unites[u];
        dans(carre(moi.pos()))
            .filter(|&n| self.pv_terrain[n] != 0)
            .min_by_key(|&n| {
                let (avance, droite) = (moi.devant() * (case(n).1 - moi.y), -moi.devant() * (case(n).0 - moi.x));
                (-avance, droite.abs(), if avance > 0 { -droite } else { droite })
            })
    }

    fn deuxieme_cible(&mut self, u: usize, cible: usize) -> Option<usize> {
        let pos = self.unites[u].pos();
        let mut autres = self.ennemis(u, false);
        autres.retain(|&e| e != cible && self.peut_toucher(u, pos, e));
        if !self.unites[u].cible_2.is_some_and(|c| autres.contains(&c)) {
            self.unites[u].cible_2 = self.plus_loin(u, autres);
        }
        self.unites[u].cible_2
    }

    fn elan(&self, u: usize) -> f64 {
        let u = &self.unites[u];
        let e = ELAN[u.nom as usize];
        if e != 0.0 { e } else { u.attaque * ELAN_ESTIME }
    }

    fn commencer_attaque(&mut self, u: usize, cible: Option<usize>, obstacle: Option<usize>) {
        // Filmé avec le Batter : à chaque pas, le geste avance de 0,05 s x la vitesse du moment.
        let mut total = self.unites[u].attaque;
        let vitesse = total / self.temps_attaque(u);
        let mut elan = self.elan(u);
        if self.unites[u].elan_court {
            if !self.unites[u].vient_de_marcher {
                (elan, total) = (elan - COURT_ELK, total - COURT_ELK);
            }
            self.unites[u].elan_court = false;
        }
        if self.unites[u].nom == HAYMAKER && self.unites[u].vient_de_marcher {
            (elan, total) = (elan + MARCHE_FOIN, total + MARCHE_FOIN);
        }
        self.unites[u].vient_de_marcher = false;
        let (avant_coup, duree) = (au_coup(elan, vitesse), pas_pour(total, vitesse) + PAS);
        self.unites[u].a_frappe = true;
        self.unites[u].vise = cible;
        if let Some(c) = cible {
            self.unites[u].patience = 0;
            self.unites[u].retour = None; // filmé : après un combat, elle peut revenir sur ses pas
            if self.unites[u].nom == LOBBER && self.unites[u].a(2) {
                self.deuxieme_cible(u, c);
            }
        }
        let jeton = self.unites[u].jeton;
        self.unites[u].heure_coup = self.t + avant_coup;
        self.unites[u].geste = Some(Geste { jeton, vitesse, depuis: self.t, elan, total, cible, case: obstacle });
        self.prevoir(avant_coup as f64, Suite::Frapper(u, cible, obstacle, jeton));
        self.prevoir(duree as f64, Suite::Agir(u, jeton));
        self.prevoir_depart(u);
    }

    /// Garden Gnome : l'instant où il peut repartir si sa cible est morte.
    fn prevoir_depart(&mut self, u: usize) {
        let v = &self.unites[u];
        let Some(g) = v.geste else { return };
        let reste = GNOME_LIBRE - (v.attaque - g.total);
        if v.nom == GARDEN_GNOME && reste > 0.0 {
            if let Some(cible) = g.cible {
                self.prevoir((pas_pour(reste, g.vitesse) + PAS) as f64, Suite::Repartir(u, cible, g.jeton));
            }
        }
    }

    fn repartir(&mut self, u: usize, cible: usize, jeton: u32) {
        if self.unites[u].vivant && jeton == self.unites[u].jeton && !self.unites[cible].vivant {
            self.unites[u].jeton += 1;
            self.agir(u, jeton + 1);
        }
    }

    fn changer_rythme(&mut self, u: usize) {
        let Some(g) = self.unites[u].geste else { return };
        if !self.unites[u].vivant || g.jeton != self.unites[u].jeton {
            return;
        }
        let vitesse = self.unites[u].attaque / self.temps_attaque(u);
        let fait = (self.t - g.depuis) as f64 * g.vitesse;
        if vitesse == g.vitesse || fait >= g.total {
            return;
        }
        self.unites[u].jeton += 1;
        let jeton = self.unites[u].jeton;
        let (elan, total) = (g.elan - fait, g.total - fait);
        self.unites[u].geste = Some(Geste { jeton, vitesse, depuis: self.t, elan, total, ..g });
        if self.unites[u].heure_coup > self.t {
            let avant_coup = au_coup(elan, vitesse).max(PAS);
            self.unites[u].heure_coup = self.t + avant_coup;
            self.prevoir(avant_coup as f64, Suite::Frapper(u, g.cible, g.case, jeton));
        }
        self.prevoir((pas_pour(total, vitesse) + PAS) as f64, Suite::Agir(u, jeton));
        self.prevoir_depart(u);
    }

    fn puissance(&self, u: usize) -> f64 {
        let moi = &self.unites[u];
        let mut degats = moi.degats + self.somme(u, DEGATS);
        if moi.nom == VAGABOND && self.isole(u) {
            degats *= 2.0;
        }
        if self.gear(u) == SPICY_PEPPER {
            degats += moi.degats * (0.08 + 1.06 * (moi.pv_max as f64 - moi.pv) / moi.pv_max as f64);
        }
        degats
    }

    fn bonus_contre(&self, u: usize, e: usize, mut degats: f64) -> f64 {
        let (moi, lui) = (&self.unites[u], &self.unites[e]);
        if moi.nom == ARCHER && autour(moi.pos(), lui.pos()) > 1 {
            degats += if moi.a(1) { 3.0 } else { 2.0 };
        }
        if moi.nom == SLINGER && moi.a(3) && (lui.bouclier != 0.0 || self.somme(e, DEFENSE) > 0.0) {
            degats += 2.0 * self.puissance(u);      // x3, sans tripler les +5 du Piranha
        }
        if moi.nom == LOBBER && moi.a(3) && self.a_effet(e, ETOURDI) {
            degats *= 3.0; // version 1.41 : tout le coup est triplé, bonus de Gear compris
        }
        if moi.nom == VAGABOND && moi.a(3) && lui.gear != 0 {
            degats += 2.0;
        }
        degats
    }

    fn frapper(&mut self, u: usize, cible: Option<usize>, obstacle: Option<usize>, jeton: u32) {
        // Filmé : deux Batters qui se tuent au même instant meurent tous les deux. Le coup prévu à
        // l'instant même de sa mort part donc quand même.
        let v = &self.unites[u];
        let part = if v.vivant { jeton == v.jeton } else { v.mort_a == self.t && jeton + 1 == v.jeton };
        if !part || self.temps_ecoule {
            return;
        }
        let pos = self.unites[u].pos();
        let mut cible = cible;
        if cible.is_some() {
            cible = self.unites[u].vise;
            match cible {
                Some(c) if self.unites[c].vivant => {
                    if self.unites[u].portee == 1 && !self.peut_toucher(u, pos, c) {
                        self.unites[u].vise = None;
                        self.unites[u].jeton += 1;
                        self.prevoir(0.0, Suite::Agir(u, self.unites[u].jeton));
                        return;
                    }
                }
                Some(_) if self.unites[u].vivant => {
                    // Sa cible vient de mourir : pas de dégâts, mais le coup compte.
                    self.unites[u].attaques += 1;
                    self.apres_attaque(u);
                    return;
                }
                _ => return,
            }
        }
        self.unites[u].attaques += 1;
        let mut degats = self.puissance(u);
        if self.gear(u) == PIRANHA && self.unites[u].piranha {
            degats += 5.0;
            self.unites[u].piranha = false;
        }
        let moi = &mut self.unites[u];
        if moi.nom == DART_THROWER && moi.attaques % (if moi.a(1) { 2 } else { 3 }) == 0 {
            degats *= 3.0;
        }
        if moi.coup_double {
            degats *= 3.0;
            moi.coup_double = false;
        }
        let (nom, portee, t2) = (moi.nom, moi.portee, moi.a(2));

        if let Some(n) = obstacle {
            self.abimer(n, arrondi(degats));
        } else if let Some(c) = cible {
            match nom {
                HUNTER => self.fleche(u, c, degats),
                WOODCARVER => {
                    for e in self.ennemis(u, true) {
                        if autour(self.unites[e].pos(), self.unites[u].pos()) == 1 {
                            self.blesser(e, degats, Some(u), false);
                        }
                    }
                    self.abimer_zone(carre(self.unites[u].pos()), arrondi(degats));
                }
                LOBBER => {
                    let mut visees = vec![c];
                    if t2 {
                        visees.push(self.deuxieme_cible(u, c).unwrap_or(c));
                    }
                    for e in visees {
                        let d = (vol_d_oiseau(pos, self.unites[e].pos()) as f64).sqrt() * 1000.0 / 5.0;
                        self.prevoir(d, Suite::Toucher(u, e, degats));
                    }
                }
                _ if portee > 1 => {
                    let vol = match nom {
                        HEXCASTER => 8.0,
                        HERBALIST | FROG_WITCH => 7.0,
                        DART_THROWER => 10.0,
                        SLINGER => 8.2,
                        ROOT_WIZARD => 6.0,
                        GARDEN_GNOME => 5.5,
                        _ => VOL_ESTIME,
                    };
                    let d = (vol_d_oiseau(pos, self.unites[c].pos()) as f64).sqrt() * 1000.0 / vol;
                    self.prevoir(d, Suite::Toucher(u, c, degats));
                }
                _ => self.toucher(u, c, degats),
            }
        }
        self.apres_attaque(u);
    }

    fn toucher(&mut self, u: usize, e: usize, degats: f64) {
        if !self.unites[e].vivant {
            return;
        }
        if self.unites[u].nom == ASSASSIN && self.unites[u].a(3) && self.unites[e].mana_max != 0 {
            let vole = self.unites[e].mana.min(2);
            self.gagner_mana(e, -vole);
            self.gagner_mana(u, vole);
        }
        self.blesser(e, self.bonus_contre(u, e, degats), Some(u), false);
    }

    fn fleche(&mut self, u: usize, cible: usize, degats: f64) {
        let (a, b) = (self.unites[u].pos(), self.unites[cible].pos());
        let (dx, dy) = ((b.0 - a.0) as f64, (b.1 - a.1) as f64);
        let longueur = (dx * dx + dy * dy).sqrt();
        self.fleches.push(Fleche { u, depart: a, sens: (dx / longueur, dy / longueur), degats, touches: Vec::new() });
        for demi in 1..19 {
            self.prevoir((demi * 500) as f64 / 15.0, Suite::AvancerFleche(self.fleches.len() - 1, demi));
        }
    }

    fn avancer_fleche(&mut self, f: usize, demi: i32) {
        let parcouru = demi as f64 / 2.0;
        let Fleche { u, depart, sens, degats, .. } = self.fleches[f];
        let mut nouveaux: Vec<(f64, usize)> = Vec::new();
        for e in self.ennemis(u, true) {
            let v = &self.unites[e];
            let (dx, dy) = ((v.x - depart.0) as f64, (v.y - depart.1) as f64);
            let avance = dx * sens.0 + dy * sens.1;
            let de_cote = (dx * sens.1 - dy * sens.0).abs();
            if parcouru - 0.75 < avance && avance <= parcouru + 0.01 && de_cote <= 0.5 && !self.fleches[f].touches.contains(&e) {
                nouveaux.push((avance, e));
            }
        }
        nouveaux.sort_by(|a, b| a.partial_cmp(b).unwrap());
        for (_, e) in nouveaux {
            let bonus = if self.unites[u].a(1) { 2 * self.fleches[f].touches.len() } else { 0 };
            self.fleches[f].touches.push(e);
            self.toucher(u, e, degats + bonus as f64);
        }
    }

    fn apres_attaque(&mut self, u: usize) {
        if !self.unites[u].vivant {
            return;
        }
        self.gagner_mana(u, 1);
        let v = &self.unites[u];
        let (t1, t2, t3) = (v.a(1), v.a(2), v.a(3));
        match v.nom {
            BATTER => {
                self.ajouter_effet(u, VITESSE, 0.14, None, CUMUL, if t2 { 0 } else { 12 });
            }
            SLINGER => {
                self.ajouter_effet(u, VITESSE, if t1 { 0.10 } else { 0.07 }, None, CUMUL, 0);
            }
            FARMER if v.attaques % 4 == 0 => {
                self.prevoir(0.0, Suite::SoinDuCoup(u, if t1 { 0.16 } else { 0.10 }, t3));
            }
            BEEKEEPER if t3 => {
                if let Some(z) = v.zone {
                    if self.zones[z].fin > self.t {
                        self.zones[z].fin += 1000;
                    }
                }
            }
            _ => {}
        }
        match self.gear(u) {
            HONEY_BAND_AID => self.prevoir(0.0, Suite::SoinDuCoup(u, 0.03, false)),
            TURTLE_CHARM => {
                for e in &mut self.unites[u].effets {
                    if e.source == TORTUE {
                        e.valeur = f64::max(0.0, e.valeur - 0.35);
                    }
                }
            }
            _ => {}
        }
    }

    // --- SPECIAL!

    fn special(&mut self, u: usize, reveil: bool) -> Option<f64> {
        let mut duree = self.temps_attaque(u);
        let ennemis = self.par_distance(u, self.ennemis(u, false), false);
        let v = &self.unites[u];
        let (nom, attaque, jeton, pos, portee) = (v.nom, v.attaque, v.jeton, v.pos(), v.portee);
        let t1 = v.a(1);
        let mut elan = None;
        match nom {
            HERBALIST => {
                let mut blesse = u;
                let mut note = (f64::INFINITY, 0);
                for a in self.allies(u) {
                    let v = &self.unites[a];
                    let n = (v.pv / v.pv_max as f64, ecart(pos, v.pos()));
                    if n < note {
                        (blesse, note) = (a, n);
                    }
                }
                let rythme = duree / attaque;
                duree = 1050.0 * rythme;
                self.prevoir(600.0 * rythme, Suite::Lancer(u, blesse, HERBALIST, jeton));
            }
            LEAFBLOWER => {
                if !ennemis.iter().any(|&e| a_portee(pos, self.unites[e].pos(), portee)) {
                    return None;
                }
                self.prevoir(300.0, Suite::Souffler(u, jeton));
                elan = Some(700.0);
            }
            MOSSY_ELK => {
                let cible = self.choisir_cible(u)?;
                let avance = if reveil { REVEIL } else { 0.0 };
                duree = ELAN_ELK + SUITE_ELK - avance;
                self.prevoir(ELAN_ELK - avance, Suite::CoupDeBois(u, cible, jeton));
                elan = Some(ELAN_ELK - avance); // le mana retombe à 0 au moment du coup (lu sur la barre)
            }
            FOREST_SPIRIT => {
                duree = 1000.0 * (duree / attaque);
                self.prevoir(0.6 * duree, Suite::Accelerer(u, jeton));
                elan = Some(0.6 * duree);
            }
            JUGGERNUT => {
                // Filmé : il ne le lance que s'il voit quelqu'un dans son losange. Sinon il avance d'abord.
                if !ennemis.iter().any(|&e| ecart(pos, self.vue(e)) <= if t1 { 3 } else { 2 }) {
                    return None;
                }
                self.prevoir(1000.0, Suite::Secousse(u, jeton));
                duree = 1300.0;
                elan = Some(1000.0);
            }
            ASSASSIN => {
                if !ennemis.iter().any(|&e| self.cases_libres_autour(self.unites[e].pos()) != 0) {
                    return None;
                }
                self.prevoir(650.0, Suite::Disparaitre(u, jeton));
                duree = 1000.0;
                elan = Some(650.0);
            }
            FROG_WITCH => {
                let rythme = duree / attaque;
                if !self.squelettes(u, 600.0 * rythme) {
                    return None;
                }
                duree = 1000.0 * rythme;
                elan = Some(0.6 * duree);
            }
            HEXCASTER => {
                let e = *ennemis.iter().find(|&&e| !self.a_effet(e, MAUDIT))?;
                self.prevoir(self.elan(u) * duree / attaque, Suite::Lancer(u, e, HEXCASTER, jeton));
                duree += 300.0;
            }
            _ => return None,
        }
        let elan = elan.unwrap_or_else(|| self.elan(u) * duree / attaque);
        self.prevoir(f64::min(elan, duree - PAS as f64), Suite::ViderMana(u, self.unites[u].jeton));
        Some(duree)
    }

    /// SPECIAL! du Forest Spirit : lui et ses vraies unités alliées les plus proches (pas les squelettes).
    fn accelerer(&mut self, u: usize, jeton: u32) {
        if !self.unites[u].vivant || jeton != self.unites[u].jeton {
            return;
        }
        let (t1, t2, t3) = (self.unites[u].a(1), self.unites[u].a(2), self.unites[u].a(3));
        let mut vraies = self.autres_allies(u);
        vraies.retain(|&a| self.unites[a].nom < SKELETON);
        let aides = self.par_distance(u, vraies, false);
        for a in std::iter::once(u).chain(aides.into_iter().take(if t1 { 2 } else { 1 })) {
            self.effet(a, VITESSE, if t2 { 0.5 } else { 0.35 }, 4000.0);
            if t3 && a != u {
                self.gagner_mana(a, 1);
            }
        }
    }

    /// Filmé : deux Juggernuts qui frappent le sol au même instant s'étourdissent tous les deux.
    fn trop_tard(&self, u: usize, jeton: u32) -> bool {
        let v = &self.unites[u];
        !v.vivant || !(jeton == v.jeton || (jeton + 1 == v.jeton && v.nom == JUGGERNUT && v.etourdi_a == self.t))
    }

    fn vider_mana(&mut self, u: usize, jeton: u32) {
        if self.trop_tard(u, jeton) {
            return;
        }
        self.unites[u].mana = 0;
        if self.unites[u].nom == FOREST_SPIRIT && self.unites[u].a(3) {
            self.gagner_mana(u, 1);
        }
    }

    fn lancer(&mut self, u: usize, e: usize, genre: u8, jeton: u32) {
        if !self.unites[u].vivant || jeton != self.unites[u].jeton || !self.unites[e].vivant {
            return;
        }
        let vol = match genre {
            HERBALIST => 7,
            HEXCASTER => 8,
            _ => 9,
        };
        let duree = ecart(self.unites[u].pos(), self.unites[e].pos()) * 1000 / vol;
        self.prevoir(duree as f64, Suite::Special(u, e, genre));
    }

    /// Les cibles des feuilles sont choisies 0,3 s après le début du geste, 0,4 s avant leur départ.
    fn souffler(&mut self, u: usize, jeton: u32) {
        if !self.unites[u].vivant || jeton != self.unites[u].jeton {
            return;
        }
        let visees = self.par_distance(u, self.ennemis(u, false), false);
        for &e in visees.iter().take(if self.unites[u].a(2) { 4 } else { 2 }) {
            self.prevoir(400.0, Suite::Lancer(u, e, LEAFBLOWER, jeton));
        }
    }

    fn potion(&mut self, u: usize, blesse: usize) {
        let mut cibles = Liste::trier([blesse].into_iter());
        if self.unites[u].a(2) {
            let centre = self.unites[blesse].pos();
            cibles = self.allies(u);
            cibles.retain(|&a| ecart(self.unites[a].pos(), centre) <= 1);
        }
        for a in cibles {
            if self.unites[u].a(3) {
                self.retirer(a, NEGATIFS);
                self.unites[a].brule = false;
                self.unites[a].feu += 1;
            }
            self.soigner(a, self.unites[a].pv_max as f64 * 0.10, Some(u));
            for n in [1.0, 2.0] {
                self.prevoir(1000.0 * n, Suite::Soigner(a, self.unites[a].pv_max as f64 * 0.10, u));
            }
        }
    }

    fn feuille(&mut self, u: usize, e: usize) {
        if self.unites[u].a(3) {
            self.effet(e, SANS_SOIN, 1.0, 5000.0);
        }
        self.blesser(e, if self.unites[u].a(1) { 10.0 } else { 7.0 }, Some(u), false);
    }

    fn coup_de_bois(&mut self, u: usize, e: usize, jeton: u32) {
        if !self.unites[u].vivant || jeton != self.unites[u].jeton || !self.unites[e].vivant {
            return;
        }
        if self.unites[u].a(3) {
            self.soigner(u, self.unites[u].pv_max as f64 * 0.10, Some(u));
        }
        let t1 = self.unites[u].a(1);
        self.pousser(u, e, if t1 { 4 } else { 2 });
        self.blesser(e, self.puissance(u) * if t1 { 3.0 } else { 2.0 }, Some(u), false);
    }

    fn pousser(&mut self, u: usize, e: usize, cases: i32) {
        if self.a_effet(e, INARRETABLE) || self.a_effet(e, ENRACINE) {
            return;
        }
        let (a, b) = (self.unites[u].pos(), self.unites[e].pos());
        let (sx, sy) = ((b.0 - a.0).signum(), (b.1 - a.1).signum());
        // Filmé : elle vole au-dessus du terrain. Seuls une unité ou le bord l'arrêtent.
        let mut arrivee = b;
        for pas in 1..=cases {
            let c = (b.0 + sx * pas, b.1 + sy * pas);
            if !dedans(c) || self.cases[num(c)] != PERSONNE {
                break;
            }
            if self.praticable(c) {
                arrivee = c;
            }
        }
        if arrivee != b {
            self.deplacer_vers(e, arrivee, false, 600.0);
            // Sa case reste prise pendant le vol.
            self.quittees[num(b)] = self.t + POUSSEE;
            self.pas[num(b)] = 0.0;
            self.departs[num(b)] = self.t + POUSSEE;
            let v = &mut self.unites[e];
            v.fin_poussee = self.t + POUSSEE;
            v.vu = v.fin_poussee;
            self.perdre_de_vue(e, 2); // filmé : les tireurs qui la visaient cherchent ailleurs
            let v = &mut self.unites[e];
            v.jeton += 1;
            v.a_frappe = false;
            let jeton = v.jeton;
            self.prevoir(POUSSEE as f64, Suite::Agir(e, jeton));
        }
    }

    fn secousse(&mut self, u: usize, jeton: u32) {
        if self.trop_tard(u, jeton) {
            return;
        }
        let v = &self.unites[u];
        let (t1, t2, t3) = (v.a(1), v.a(2), v.a(3));
        let cases = losange(v.pos(), if t1 { 3 } else { 2 });
        for e in self.ennemis(u, true) {
            if cases >> num(self.unites[e].pos()) & 1 == 1 {
                if t3 {
                    self.proteger(u, 4);
                }
                self.effet(e, ETOURDI, 1.0, 2000.0);
                self.blesser(e, if t2 { 10.0 } else { 4.0 }, Some(u), false);
            }
        }
        self.abimer_zone(cases, if t2 { 10 } else { 4 });
    }

    fn cases_libres_autour(&self, c: Case) -> u64 {
        dans(carre(c)).filter(|&n| self.praticable(case(n))).fold(0, |m, n| m | 1 << n)
    }

    fn disparaitre(&mut self, u: usize, jeton: u32) {
        if !self.unites[u].vivant || jeton != self.unites[u].jeton {
            return;
        }
        // Deux Assassins qui disparaissent ensemble : chacun vise la case que l'autre vient de quitter.
        let mut vus = self.ennemis(u, true);
        vus.retain(|&e| self.unites[e].disparu == self.t || self.visable(e));
        let ensemble: Vec<(usize, Case)> = vus.iter().filter(|&&e| self.unites[e].disparu == self.t)
            .map(|&e| (e, self.unites[e].pos())).collect();
        for &(e, _) in &ensemble {
            (self.unites[e].x, self.unites[e].y) = self.unites[e].depart.unwrap();
        }
        let choix = self.choisir_case(u, vus);
        for &(e, c) in &ensemble {
            (self.unites[e].x, self.unites[e].y) = c;
        }
        if let Some((e, c)) = choix {
            self.deplacer_vers(u, c, false, 200.0);
            self.unites[u].disparu = self.t;
            self.unites[u].cible = Some(e);
            self.effet(u, INVISIBLE, 1.0, 500.0);
            self.unites[u].coup_double = self.unites[u].a(1);
        }
    }

    fn choisir_case(&self, u: usize, vus: Liste) -> Option<(usize, Case)> {
        let ennemis = self.par_distance(u, vus, false);
        let (devant, droite) = (self.unites[u].devant(), self.droite(u));
        for &e in ennemis.iter().rev() {
            let p = self.unites[e].pos();
            let choix = dans(self.cases_libres_autour(p)).map(case).max_by_key(|c| {
                let (dos, cote) = (devant * (c.1 - p.1), droite * (c.0 - p.0));
                (dos, cote.abs(), if dos > 0 { -cote } else { cote })
            });
            if let Some(c) = choix {
                return Some((e, c));
            }
        }
        None
    }

    fn squelettes(&mut self, u: usize, attente: f64) -> bool {
        let v = &self.unites[u];
        let (camp, (x, y), devant, t1) = (v.camp, v.pos(), v.devant(), v.a(1));
        let mut en_jeu = self.unites.iter().filter(|a| a.vivant && a.camp == camp && a.nom == SKELETON).count() as i32;
        en_jeu += self.trous.iter().filter(|&&c| c == camp).count() as i32;
        let nombre = (if t1 { 4 } else { 2 }).min(12 - en_jeu).max(0) as usize;
        let mut places = vec![(x - 1, y), (x + 1, y)];
        if t1 {
            places.extend([(x, y + devant), (x, y - devant)]);
        }
        places.truncate(nombre);
        let mut choisies: Vec<Case> = places.iter().copied().filter(|&c| self.case_libre(c)).collect();
        for &c in &choisies {
            self.trous[num(c)] = camp;
        }
        for c in places {
            if !choisies.contains(&c) {
                if let Some(s) = self.case_de_secours(u, c) {
                    choisies.push(s);
                    self.trous[num(s)] = camp;
                }
            }
        }
        if choisies.is_empty() {
            return false;
        }
        let mut cases = [-1i8; 4];
        for (i, c) in choisies.into_iter().enumerate() {
            cases[i] = num(c) as i8;
        }
        self.prevoir(attente, Suite::Sortir(u, cases, self.unites[u].jeton));
        true
    }

    fn case_libre(&self, c: Case) -> bool {
        self.praticable(c) && self.trous[num(c)] == PERSONNE
    }

    fn case_de_secours(&self, u: usize, prise: Case) -> Option<Case> {
        let moi = &self.unites[u];
        let but = match moi.cible {
            Some(c) if self.unites[c].vivant => c,
            _ => self.par_distance(u, self.ennemis(u, false), false).first().copied().unwrap_or(u),
        };
        let but = self.unites[but].pos();
        let (devant, droite) = (moi.devant(), self.droite(u));
        // La case libre la plus proche de la case prise (1 case autour, puis 2...), du côté de la
        // cible, puis en avant, puis à droite (18 placements filmés).
        (0..CASES).map(case).filter(|&c| self.case_libre(c)).min_by_key(|c| {
            let anneau = (c.0 - prise.0).abs().max((c.1 - prise.1).abs());
            (anneau, vol_d_oiseau(*c, but), -devant * c.1, -droite * c.0)
        })
    }

    fn sortir(&mut self, u: usize, choisies: [i8; 4], jeton: u32) {
        for n in choisies {
            if n >= 0 {
                self.trous[n as usize] = PERSONNE;
            }
        }
        if !self.unites[u].vivant || jeton != self.unites[u].jeton {
            return; // filmé : tuée ou étourdie pendant que les trous s'ouvrent, ils se referment
        }
        let (camp, pv) = (self.unites[u].camp, if self.unites[u].a(2) { 14 } else { 10 });
        for n in choisies {
            if n < 0 {
                continue;
            }
            let mut c = Some(case(n as usize));
            if !self.case_libre(c.unwrap()) {
                c = self.case_de_secours(u, c.unwrap());
            }
            if let Some(c) = c {
                self.invoquer(SKELETON, camp, c, Some(pv), 200.0);
                // Filmé 3 fois : dès son premier pas, il contourne ceux qui ne bougent pas.
                self.unites.last_mut().unwrap().patience = 1;
            }
        }
    }

    fn invoquer(&mut self, nom: u8, camp: u8, c: Case, pv: Option<i64>, attente: f64) {
        let mut u = Unite::new(Pion { nom, camp, x: c.0, y: c.1, tiers: 0, gear: 0 }, &self.fiches[nom as usize]);
        if let Some(pv) = pv {
            (u.pv, u.pv_max) = (pv as f64, pv);
        }
        self.poser(u);
        self.prevoir(attente, Suite::Agir(self.unites.len() - 1, 0));
    }

    fn maudire(&mut self, u: usize, e: usize) {
        let (t1, t3) = (self.unites[u].a(1), self.unites[u].a(3));
        if t3 {
            self.retirer(e, POSITIFS);
            self.unites[e].bonus_mana += 1;
        }
        let duree = if t1 { 6000 } else { 10000 };
        if self.effet(e, MAUDIT, if t3 { 3.0 } else { 1.0 }, duree as f64) {
            self.prevoir(duree as f64, Suite::FinMalediction(e, u, self.t + duree));
        }
    }

    fn fin_malediction(&mut self, e: usize, u: usize, fin: i64) {
        let v = &mut self.unites[e];
        if v.vivant && !self.temps_ecoule && v.effets.iter().any(|f| f.nom == MAUDIT && f.fin == fin) {
            let pv = v.pv;
            v.recu += pv;
            v.pv = 0.0;
            self.unites[u].inflige += pv;
            self.mourir(e, None);
        }
    }

    // --- Le déroulement

    fn bruler(&mut self, u: usize, feu: u32) {
        if self.unites[u].vivant && feu == self.unites[u].feu {
            if self.gear(u) == SUN_DAGGER {
                self.blesser(u, 2.0, None, true);
            }
            self.prevoir(1000.0, Suite::Bruler(u, feu));
        }
    }

    fn rallumer(&mut self) {
        for u in 0..self.unites.len() {
            if self.gear(u) == SUN_DAGGER && !self.unites[u].brule {
                self.unites[u].brule = true;
                self.prevoir(1000.0, Suite::Bruler(u, self.unites[u].feu));
            }
        }
        self.prevoir(3000.0, Suite::Rallumer);
    }

    fn annonce(&mut self) {
        for y in 0..LIGNES {
            for x in 0..COLONNES {
                if self.terrain[num((x, y))] == b'P' {
                    if let Some(u) = self.occupant((x, y)) {
                        self.effet(u, ENRACINE, 1.0, 5000.0);
                    }
                    self.terrain[num((x, y))] = b'.';
                    self.vues.iter().for_each(|v| v.set(0));
                }
            }
        }
        for u in self.dans_l_ordre() {
            self.go(u);
        }
        for u in self.dans_l_ordre() {
            if self.unites[u].nom == ROOT_WIZARD {
                self.racines(u);
            }
        }
        self.roulades();
    }

    fn dans_l_ordre(&self) -> Liste {
        let mut l = Liste::trier((0..self.unites.len()).filter(|&u| self.unites[u].vivant));
        l.sort_by_key(|&u| (loin_du_centre(self.unites[u].pos()), self.unites[u].camp != self.premier, u));
        l
    }

    /// Filmé le 25/12/2026 : au même instant, de la plus proche du centre à la plus loin, puis la colonne du
    /// milieu d'abord. Les squelettes gardent l'ordre de leurs trous.
    fn agir_dans_l_ordre(&mut self, u: usize, jeton: u32) {
        let suivant = |c: &Self| match c.agenda.peek() {
            Some(r) if r.quand == c.t => match r.suite {
                Suite::Agir(v, j) => Some((v, j)),
                _ => None,
            },
            _ => None,
        };
        let Some(deuxieme) = suivant(self) else {
            return self.agir(u, jeton); // seule à cet instant : le cas le plus courant
        };
        self.agenda.pop();
        let mut groupe = vec![(u, jeton), deuxieme];
        while let Some(autre) = suivant(self) {
            self.agenda.pop();
            groupe.push(autre);
        }
        groupe.sort_by_key(|&(u, _)| {
            let u = &self.unites[u];
            if u.nom == SKELETON { (1, 0, 0) } else { (0, loin_du_centre(u.pos()), (u.pos().0 - 2).abs()) }
        });
        for (u, jeton) in groupe {
            self.agir(u, jeton);
        }
    }

    fn commencer(&mut self, haymakers: bool) {
        for u in self.dans_l_ordre() {
            if (self.unites[u].nom == HAYMAKER) == haymakers && self.unites[u].fin_poussee <= self.t
                && !self.a_effet(u, ETOURDI)
            {
                let jeton = self.unites[u].jeton;
                self.agir(u, jeton);
            }
        }
    }

    fn perdre_un_pv(&mut self) {
        for u in 0..self.unites.len() {
            if self.unites[u].vivant {
                self.unites[u].pv -= 1.0;
                if self.unites[u].pv <= 0.0 {
                    self.mourir(u, None);
                }
            }
        }
        self.prevoir(PERTE_FIN, Suite::PerdreUnPv);
    }

    fn faire(&mut self, suite: Suite) {
        match suite {
            Suite::Annonce => self.annonce(),
            Suite::Commencer(h) => self.commencer(h),
            Suite::FinDuTemps => {
                self.temps_ecoule = true;
                self.prevoir(PERTE_FIN, Suite::PerdreUnPv);
            }
            Suite::PerdreUnPv => self.perdre_un_pv(),
            Suite::Rallumer => self.rallumer(),
            Suite::Bruler(u, feu) => self.bruler(u, feu),
            Suite::Agir(u, j) => self.agir(u, j),
            Suite::Repartir(u, e, j) => self.repartir(u, e, j),
            Suite::Frapper(u, c, o, j) => self.frapper(u, c, o, j),
            Suite::Toucher(u, e, d) => self.toucher(u, e, d),
            Suite::AvancerFleche(f, demi) => self.avancer_fleche(f, demi),
            Suite::ChangerRythme(u) => self.changer_rythme(u),
            Suite::PointDeMana(u, numero) => {
                // sinon la malédiction de l'Hexcaster T3 a effacé ce bonus
                if numero == self.unites[u].bonus_mana {
                    self.gagner_mana(u, 1);
                }
            }
            Suite::ViderMana(u, j) => self.vider_mana(u, j),
            Suite::Chapeau(u) => self.chapeau(u),
            Suite::ChapeauTouche(u, e) => {
                if self.unites[u].a(2) {
                    self.effet(e, ETOURDI, 1.0, 2500.0);
                }
                self.blesser(e, if self.unites[u].a(1) { 20.0 } else { 12.0 }, Some(u), false);
            }
            Suite::Abimer(n, m) => self.abimer(n, m),
            Suite::Baril(n, l) => self.baril(n, l),
            Suite::Renverser(u, e) => self.renverser(u, e),
            Suite::Arriver(u, d, l) => self.arriver(u, d, l),
            Suite::AvancerDe3(u) => self.avancer_de_3(u),
            Suite::Bombe(u, c) => self.bombe(u, c),
            Suite::PousserBouclier(u, d) => self.pousser_bouclier(u, d),
            Suite::SoinMiel(z) => self.soin_miel(z),
            Suite::Exploser(u) => self.exploser(u),
            Suite::Lancer(u, e, g, j) => self.lancer(u, e, g, j),
            Suite::Special(u, e, g) => match g {
                HERBALIST => self.potion(u, e),
                HEXCASTER => self.maudire(u, e),
                _ => self.feuille(u, e),
            },
            Suite::Soigner(a, m, u) => self.soigner(a, m, Some(u)),
            Suite::SoinDuCoup(u, part, plus) => {
                // Filmé : les dégâts de tout le monde passent d'abord, puis les soins, au même instant.
                if plus && self.unites[u].vivant {
                    self.plus_de_pv_max(u, 2);
                }
                self.soigner(u, self.unites[u].pv_max as f64 * part, Some(u));
            }
            Suite::CoupDeBois(u, e, j) => self.coup_de_bois(u, e, j),
            Suite::Souffler(u, j) => self.souffler(u, j),
            Suite::Secousse(u, j) => self.secousse(u, j),
            Suite::Disparaitre(u, j) => self.disparaitre(u, j),
            Suite::Sortir(u, c, j) => self.sortir(u, c, j),
            Suite::FinMalediction(e, u, f) => self.fin_malediction(e, u, f),
            Suite::Accelerer(u, j) => self.accelerer(u, j),
        }
    }

    fn camps_vivants(&self) -> (bool, bool) {
        self.unites.iter().filter(|u| u.vivant).fold((false, false), |(a, b), u| (a || u.camp == 0, b || u.camp == 1))
    }

    /// Joue tout le combat et rend le camp gagnant (None = égalité).
    pub fn jouer(&mut self) -> Option<u8> {
        self.prevoir(100.0, Suite::Annonce);
        for u in 0..self.unites.len() {
            if self.gear(u) == SUN_DAGGER {
                self.prevoir((DEBUT + 1000) as f64, Suite::Bruler(u, 0));
            }
        }
        self.prevoir(100.0 + RETARD_GEAR + 3000.0, Suite::Rallumer);
        self.prevoir((DEBUT - AVANCE_FOIN) as f64, Suite::Commencer(true));
        self.prevoir(DEBUT as f64, Suite::Commencer(false));
        self.prevoir(CHRONO as f64, Suite::FinDuTemps);
        while let Some(r) = self.agenda.pop() {
            self.t = r.quand;
            if let Suite::Agir(u, jeton) = r.suite {
                self.agir_dans_l_ordre(u, jeton);
            } else {
                self.faire(r.suite);
            }
            let (a, b) = self.camps_vivants();
            if !(a && b) && self.agenda.peek().is_none_or(|r| r.quand > self.t) {
                break;
            }
        }
        match self.camps_vivants() {
            (true, false) => Some(0),
            (false, true) => Some(1),
            _ => None,
        }
    }
}
