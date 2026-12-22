# Tricky Tactics

Simulateur et IA pour s'entraîner à Tricky Tactics.
Projet personnel non officiel, sans lien avec les développeurs du jeu.

**Le site : https://toucheee.github.io/tricky-tactics/**

## Lancer le site

**Sur le PC** : double-clic sur `lancer.bat`. Le site s'ouvre sur http://127.0.0.1:5050.
Fermer la fenêtre noire l'arrête.

C'est la version complète, avec les formulaires.

**Sur le web** : https://toucheee.github.io/tricky-tactics/, en lecture seule. GitHub la refait tout seul
à chaque envoi sur la branche `main`, si les tests passent (onglet **Actions**).

**Version complète ailleurs que sur le PC** : bouton **Code**, onglet **Codespaces** (pas encore testé).

## Le nom des cases

Les deux côtés se lisent depuis la coupure du milieu. Ton côté : la lettre d'abord. En face : le chiffre d'abord.

```
 4a  4b  4c  4d  4e
 3a  3b  3c  3d  3e
 2a  2b  2c  2d  2e
 1a  1b  1c  1d  1e
 ===== coupure =====
 a1  b1  c1  d1  e1
 a2  b2  c2  d2  e2
 a3  b3  c3  d3  e3
 a4  b4  c4  d4  e4
```

Dans la base de données de l'IA, ses cases sont notées de son côté : a1 = devant elle à gauche.

## Les fichiers

| Fichier | Rôle |
|---|---|
| `donnees/jeu.json` | Stats des unités et règles, avec la version du jeu. `null` = pas encore relevé |
| `donnees/cartes.json` | Les 23 cartes, une lettre par case |
| `donnees/doutes.json` | Les doutes affichés par le bouton d'avertissement |
| `donnees/archives/` | Copie des anciennes stats à chaque changement de version |
| `champs.py` | La liste des informations à relever |
| `combat.py` | Le moteur de combat : toutes les règles du jeu, sans affichage |
| `match.py` | Un match complet : énergie, cartes, relances, Gears, cœurs |
| `bots.py` | Trois bots simples, pour tester les règles et mesurer l'IA |
| `ia/` | L'IA : voir « L'IA » plus bas |
| `plateau.py` | Le dessin de la portée d'une unité |
| `stockage.py` | Lire, vérifier et enregistrer les données |
| `app.py` | Les pages du site |
| `templates/` et `static/` | Les pages, le style et les images |
| `static/simulateur.js` | Le plateau et l'animation des combats |
| `static/moteur.js` | Fait tourner `combat.py` dans le navigateur, avec MicroPython |
| `static/bulles.js` | Les bulles des mots-clés |
| `exporter.py` | Fabrique la version web dans `site/` |
| `.github/workflows/site.yml` | Publie la version web à chaque envoi |
| `tests.py` | Vérifications automatiques : `python tests.py` |

## L'IA

Elle apprend seule, en jouant dans le simulateur : +1 si elle gagne le match, -1 si elle le perd, rien d'autre.
Premier essai : une carte (Lineup), un deck, le même pour les deux joueurs.

- **Jouer contre elle** : page « L'IA » du site, bouton « Jouer contre elle ».
- **Revoir ses matchs** : même page. Chaque décision montre ses hésitations et ses chances de gagner, selon elle.
- **L'entraîner encore** : double-clic sur `ia/entrainer.bat`, sans internet et sans Claude. Elle reprend où elle en était.
- **Voir l'entraînement en direct** : http://127.0.0.1:5050/ia/direct, avec `lancer.bat` ouvert.
- **Mesurer les nouvelles versions et mettre à jour la page** : double-clic sur `ia/evaluer.bat`.
- **Toute la base** : `ia/resultats/matchs.db` (SQLite, seulement sur le PC). Les tables sont décrites dans `ia/journal.py`.

| Fichier | Rôle |
|---|---|
| `ia/vue.py` | Ce qu'elle voit et les décisions possibles (199 numéros, dont 128 jouables sur Lineup) |
| `ia/duel.py`, `ia/entrainer.py` | Les matchs d'entraînement et la méthode (PPO, avec Stable-Baselines3) |
| `ia/reseau.py` | Son cerveau, sans PyTorch : deux réseaux de 2 couches de 256 neurones |
| `ia/journal.py`, `ia/evaluer.py` | La base de données, les mesures et la sélection pour le site |
| `ia/partie.py`, `static/moteur-match.js` | Le match contre elle, dans le navigateur |
| `ia/tests_ia.py` | Ses vérifications |

Les outils (PyTorch, Gymnasium, Stable-Baselines3) sont dans un dossier à part : `tricky-ia`, dans le dossier de l'utilisateur.
Elle joue bien **dans le simulateur** : si le simulateur se trompe, elle apprend l'erreur aussi.

## Limites

- Ne jamais utiliser l'IA contre d'autres joueurs ni pendant un match en ligne.
- Pas de bot connecté au vrai jeu.
- Pas de reverse engineering : relever les stats affichées, mesurer le reste en filmant le bac à sable.
- Ne jamais inventer une stat : une valeur inconnue reste vide, une supposition va dans les doutes.

## Plan

1. [x] Relever les données (les détails à confirmer sont dans la page Doutes)
2. [x] Coder le combat (`combat.py`) et la page du simulateur
3. [ ] Comparer au vrai jeu et corriger les écarts (une dizaine de combats et des trajets filmés rejoués, voir ci-dessous)
4. [ ] Simuler des milliers de placements au hasard et garder les meilleurs (première version : bouton « Chercher un meilleur placement »)
5. [ ] Environnement Gymnasium et entraînement avec Stable-Baselines3 (premier essai fait : une carte, un deck)
6. [x] Ajouter les Gears, le terrain et les autres unités (faits dès l'étape 2)

## Fidélité du moteur

Comparé image par image aux vidéos :

- Farmer contre Batter, Farmer et Batter : mêmes coups, même ordre, à 0,15 s près ; le Farmer tombe à 5,4 s dans les deux cas.
- Hunter contre Bucketeer : mêmes dégâts (2, 2, 4, 4), aux mêmes moments pour le Hunter.
- Trajets d'unités peu gênées (Batter, Lobber, Hexcaster, Root Wizard) : identiques.
- Trajets d'une unité seule : 13 sur 13 identiques. En foule très serrée, c'est encore le point le plus faible.
- Match filmé sur Lineup : le Slinger adverse contourne le rocher par le même chemin.
- Exemple « 5 contre 5 » joué 3 fois dans le Tactics Hub : toujours le même résultat (Archer et Herbalist survivent). Le simulateur donne le même gagnant, mais l'Herbalist y meurt à la toute fin : le combat est très serré.
- Le jeu avance par pas de 0,05 s : une attaque dure le temps affiché plus un pas (mesuré sur 7 duels).
- 8 petits combats de mêlée filmés : mêmes sauts vers les mêmes cases, 8 fois sur 8.
- 8 combats variés de 5 à 7 unités sur Classic : même gagnant 8 fois sur 8 (pour deux d'entre eux, le film s'arrête juste avant la fin). La plupart des morts tombent à 1 s près ; les écarts plus grands sont notés dans `tests.py` (`test_combats_varies_filmes`).
- 8 combats de 7 ou 8 unités avec Gears, sur 8 autres cartes : même gagnant 8 fois sur 8, après réglage sur ces mêmes films. Collapse est très serré : 0,1 s de retard au départ peut changer le gagnant.
- 6 combats de 8 unités tirés au hasard sur 6 autres cartes, résultat noté avant de filmer : 5 gagnants justes sur 6. Le sixième a servi à corriger le simulateur.
- 3 autres combats tirés au hasard, filmés sur un vrai téléphone : 2 gagnants justes sur 3 avant correction. Total à l'aveugle : 7 sur 9.
- Roulade du Haymaker filmée sur 9 cartes (eau, haies, rochers, barils, ronces) : même arrivée et même premier pas, 20 fois sur 20.
- Essais faits dans le Tactics Hub : obstacles cassés ou contournés (6 essais), cible à égale distance, explosion du Seedling T2, délai de frappe des 24 unités, place des squelettes de la Frog Witch, soin de l'Herbalist. La plupart sont aussi des tests automatiques.

Au même instant, l'unité la plus proche du centre passe d'abord (filmé). À égalité parfaite, on ne sait pas quelle équipe commence.
Le simulateur joue les 2 cas : « Solide » si le gagnant est le même (99,9 % de 2 200 combats au hasard), « Fragile » sinon.
Tout ce qui est estimé est marqué « estimé » dans `combat.py` et listé dans la page Doutes.

## Informations manquantes

- [x] Taille et forme du plateau : 5 colonnes, 8 lignes, cases carrées
- [x] Stats de base, passifs et améliorations de 24 unités
- [x] PV gagnés par amélioration
- [x] Vitesse de déplacement (24 unités)
- [x] Déroulement d'une manche : ressources, nombre d'unités, condition de victoire
- [x] Règles de ciblage et de déplacement
- [x] Effets du terrain et des Gears
- [x] Mots-clés (Stun, Root, Shield, Invisible et Anti-Heal confirmés par le joueur, en français ; les autres sont les textes du jeu)

## Décisions

- 22/12/2026 : l'autorisation de l'équipe du jeu est considérée comme obtenue.
- 22/12/2026 : site fait avec Flask, données dans des fichiers JSON séparés du code.
- 22/12/2026 : stats relevées sur la v1.41, dans une vidéo du Tactics Hub. Textes gardés en anglais, comme dans le jeu.
- 22/12/2026 : les améliorations s'appellent T1, T2 et T3.
- 22/12/2026 : portée au contact = les 8 cases autour. À distance = écart en colonnes + écart en lignes.
- 22/12/2026 : dépôt public et version web sur GitHub Pages. Les réponses aux doutes passent par les Issues GitHub.
- 22/12/2026 : site en thème sombre, sur toute la largeur, avec les images du fan kit.
- 22/12/2026 : chaque amélioration donne le même nombre de PV, que ce soit T1, T2 ou T3 (vu dans un match).
- 22/12/2026 : Nugget n'est pas une unité, il est retiré du site.
- 22/12/2026 : vitesses notées en secondes par case, mesurées en vidéo à 60 images par seconde.
- 22/12/2026 : bonus de vitesse additionnés, puis temps = base ÷ (1 + bonus). Dégâts et soins arrondis au plus proche.
- 22/12/2026 : casser un obstacle compte comme 2 cases de marche par coup nécessaire (mesuré dans le Hub).
- 22/12/2026 : les essais dans le jeu se font uniquement dans le Tactics Hub, jamais pendant un match en ligne.
- 22/12/2026 : un seul moteur, en Python, pour le site, les tests et la future IA. Le navigateur le lit avec MicroPython 1.26, chargé depuis cdn.jsdelivr.net.
- 22/12/2026 : l'IA peut bouger ses unités de la manche autant qu'elle veut avant le combat (erreur signalée par le joueur). Avant la version 7, elle ne pouvait bouger chaque unité de départ qu'une fois.

## Images

Les images de `static/img` viennent du [fan kit officiel](https://trickytactics.com/fan-kit/) de Tricky Tactics.
Elles appartiennent à l'équipe du jeu : à créditer, et à ne jamais vendre.
Les icônes de `static/img/effets-combat` sont redessinées pour ce site.
La police des titres est Lilita One (licence SIL Open Font License).
