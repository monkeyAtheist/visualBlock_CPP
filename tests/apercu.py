"""Régénère les captures d'écran du README.

docs/apercu.png : le projet d'exemple DemoSequence après exécution, cadré sur les cadres 2 et 3 de sa
séquence, la condition à plusieurs cas sélectionnée.
docs/cadence.png : le projet d'exemple DemoCadence après exécution, sa boucle cadencée sélectionnée.
docs/projets.png : le panneau Workspace, le menu d'un projet ouvert.
docs/menu.png : le menu de pose, la tuile « Numérique » survolée et sa plaque ouverte à côté.
docs/traversee.png : trois boucles et trois fils, l'un qui traverse, l'autre qui passe derrière, le
troisième en cours de tirage, la boucle allumée et ses tunnels annoncés.
docs/code.png : le projet d'exemple DemoCode, une faute de frappe glissée dans le texte de son premier nœud
de code, et l'erreur du compilateur revenue sur sa ligne.
docs/types.png : la page « Types » du projet d'exemple DemoClusters, et le code C++ de ses types (0.38).
docs/enumerations.png : la page « Types » du projet d'exemple DemoTrames, ses deux énumérations et leur code (0.39).
docs/trames.png : le diagramme de DemoTrames, sa machine à états sur une énumération, après exécution (0.39).
docs/champs.png : le sous-VI Verifier de DemoClusters, un seul « Désassembler » qui lit « limites.min » et
« limites.max », et le menu « Choisir le champ » ouvert sur le sous-cluster « limites » (0.40).
docs/classes.png : la page « Types » du projet d'exemple DemoClasses, la classe Capteur, ses attributs, leurs cases
« Getter et setter » (le getter « lire_gain » coché), ses membres, et la classe C++ qui en est générée (0.41 à 0.44).
docs/objets.png : le VI principal de DemoClasses après exécution : deux capteurs instanciés, mesurés à chaque tour,
« Propriétés » qui lit deux attributs du premier, détruit ensuite, et ce qu'affiche le programme (0.41, 0.42).
docs/proprietes.png : le même VI, son nœud « Propriétés » sélectionné, sa fiche, et le menu de sa ligne « gain » ouvert
sur « Choisir l'attribut » (0.42).
docs/membre.png : la méthode « mesurer » de DemoClasses, sur « Cet objet », et sa fiche (0.41, 0.42).
docs/heritage.png : la page « Types » de DemoHeritage, la classe Voltmètre (sa base, son interface, ce qu'elle hérite, la
portée et la virtualité de ses membres), et la classe C++ qui en est générée (0.44).
docs/aide.png : la même page, la fenêtre d'aide ouverte par son « ? », sur le sujet « Héritage et interfaces » (0.44).
docs/surcharge.png : DemoSurcharge exécuté ; dans l'arbre, ses trois « Moyenne » et les surcharges de « écrire », suivies
de leurs entrées ; l'appel de « Moyenne (2) » sélectionné, sa fiche et sa liste « Surcharge » (0.45).
docs/operateurs.png : DemoOperateurs exécuté ; dans l'arbre, la classe Vecteur et ses opérateurs, chacun par son symbole ;
« Additionner » sur deux vecteurs sélectionné, et sa fiche, qui nomme l'opérateur qu'il applique (0.46).
docs/statiques.png : DemoStatiques exécuté ; dans l'arbre, ses trois classes et leurs marques, « finale », « unique », « de
classe », « constante » ; « Propriétés de la classe » sélectionné, et sa fiche, « Sur : la classe » (0.47).
docs/systeme.png : DemoSysteme exécuté, ce PC dans la console ; le haut du diagramme à 85 %, « Ce PC » et ses
« Formater » ; le menu de pose ouvert sur la famille Système et ses quatre groupes (0.48).
docs/bibliotheques.png : la page de la bibliothèque « crt » de DemoDll, ses fonctions cochées et les réglages de « strncpy »
dépliés ; dans l'arbre, ses trois bibliothèques et leurs fonctions (0.49).
docs/image.png : le diagramme du sous-VI « Mire » de DemoImage, à 70 % : l'image blanche, la boucle For dont le registre porte
l'image, ses bandes et ses gris, le cadre et ses diagonales ; les fils d'images (0.50).
docs/video.png : le VI principal de DemoVideo, à 65 %, de l'écriture du film à la mesure de son mouvement : la boucle dont le
registre porte la vidéo, « Fermer la vidéo » dont le chemin la rouvre, la boucle qui compare chaque image à la précédente ; les
fils des vidéos (0.51).
docs/son.png : le VI principal de DemoSon, à 62 %, tout entier : le la généré, écrit, relu, mesuré ; la mélodie bout à bout et en
stéréo ; la gestion d'erreur qui la joue et enregistre le micro ; les fils des sons (0.52).
docs/wifi.png : le VI principal de DemoWifi, à 60 %, tout entier : le modèle calibré, la série lissée par la médiane et pas à
pas dans une boucle, la distance et la position de trois points d'accès ; la gestion d'erreur qui lit les réseaux (0.53).
docs/bluetooth.png : le VI principal de DemoBluetooth, à 60 %, tout entier : la balise lue dans les données d'une annonce, la médiane
de son RSSI, sa distance et sa proximité ; la gestion d'erreur qui cherche les appareils, écoute les annonces et compte les iBeacon
dans une boucle (0.54).
docs/generique.png : DemoGenerique exécuté, son VI générique « Verifier » ouvert, et sa fiche : son modèle de fonction C++ et ses
deux instances (0.55).
docs/dictionnaires.png : le VI principal de DemoDictionnaire, à 70 %, tout entier : les mesures corrigées par le gain de leur voie, les
messages des codes d'erreur, les mots comptés, les réglages fusionnés, changés, réduits et écrits en JSON ; les fils des dictionnaires
(0.56).
docs/specialisation.png : DemoSpecialisation exécuté, son VI générique « Formater » ouvert, la structure de spécialisation sur son cadre
« flottant », et sa fiche : les sortes de type du cadre, le cadre que garde chaque appel (0.57).
docs/gatt.png : le VI principal de DemoGatt, à 70 %, tout entier : la connexion au cardiofréquencemètre, ses caractéristiques, son nom
et sa batterie lus, les notifications attendues dans une boucle For et décodées, la déconnexion ; les fils de l'appareil BLE (0.58).
docs/face-avant.png : la face-avant de « Banc », de DemoFaceAvant, pendant qu'il tourne : l'interrupteur, la glissière à 9,4 V, l'unité
en mV, le voyant allumé, quatre relevés dans la liste (0.59).
docs/face-avant-fiche.png : la même, en mode « Modifier », le bouton « Relever » choisi : sa fiche et son action mécanique (0.59).
docs/graphes.png : la face-avant d'« Oscilloscope », de DemoGraphes, pendant qu'il tourne : le graphe du signal, et le graphe
déroulant de sa valeur efficace et de sa crête, qui montent d'une marche là où l'amplitude a été réglée (0.60).
docs/graphes-signal.png : celle de « Main », exécuté : le signal et son spectre, deux signaux ; le pointeur sur la raie, à 120 Hz (0.60).
docs/graphes-xy.png : celle de « Constellation », exécuté : quatre nuages de points sur un repère orthonormé (0.60).
docs/ihm.png : la face-avant du VI principal de DemoIHM, en mode « Modifier » : le bouton « IHM du programme », enfoncé, le cadre
« Fenêtre du programme » et ses poignées, les deux indicateurs laissés dehors, et la fiche de la fenêtre (0.61).
docs/ihm-boite.png : la fenêtre du programme DemoIHM à son ouverture : la boîte « Saisir une valeur » demande le nom de l'opérateur (0.61).
docs/ihm-fenetre.png : la même fenêtre pendant que le programme tourne : la tension, le voyant, le graphe déroulant, trois relevés (0.61).
docs/ihm-echelle.png : la même encore, agrandie à 1264 × 672 : sa zone, réglée « à l'échelle de la fenêtre », grandit avec elle (0.62).
docs/vue-web.png : la fenêtre du programme DemoVueWeb pendant qu'il tourne : sa page écrite à la main, la consigne montée d'une
marche que la courbe suit, trois relevés (la vue web, après la 0.62).
docs/vue-dessinee.png : l'onglet « IHM » de DemoVueDessinee : la palette, la fenêtre du programme sur le canevas, la glissière
de la consigne choisie, et sa fiche (la vue dessinée, après la 0.62).
docs/globales-ihm.png : l'onglet « IHM » de DemoGlobalesIHM, dont le VI principal n'a pas une variable : la section « Variables
globales » de la palette, la fenêtre du programme, la glissière de la consigne choisie et sa fiche (les variables globales sur
une IHM, après la 0.62).
docs/vue-style.png : le même onglet de DemoVueDessinee, sur son sous-onglet « Style » : sa feuille de style colorée, une règle de
plus en cours d'écriture, et la liste ouverte sur les couleurs du thème (la vue web, troisième étape, après la 0.62).
docs/vue-theme.png : le même encore, la vue réglée sur le thème « Sombre » dans sa fiche : le canevas la montre sombre, dans
l'éditeur resté clair (la vue web, troisième étape, après la 0.62).
docs/vue-ecrans.png : l'onglet « IHM » de DemoVueEcrans : les onglets de ses trois écrans au-dessus de la fenêtre du
canevas, l'écran « Mesures » dessiné avec ce qui est sur tous — la barre d'écrans, « Précédent », « Suivant » —, la section
« Écrans » de la palette, et, dans la fiche de la vue, ses écrans et la variable de l'écran montré (plusieurs écrans dans une
même fenêtre, après la 0.62).
docs/vue-onglets.png : l'onglet « IHM » de DemoVueOnglets : dans la fenêtre du canevas, le panneau « Réglages » et les
onglets, « Mesures » dessiné ; les onglets choisis, leur fiche — leurs onglets, la place de leur barre, la variable de l'onglet
montré — et la section « Conteneurs » de la palette (un panneau, des onglets, après la 0.62).
docs/vue-menus.png : l'onglet « IHM » de DemoVueMenus : dans la fenêtre du canevas, la barre de menus du haut, choisie,
son menu « Compteur » déroulé, et la barre de gauche, debout ; la fiche de la barre — l'entrée qu'on règle, son titre, son nom,
le bord, la variable de l'article choisi — et, dans la palette, « Barre de menus » sous « Décor » (une barre de menus, après la
0.62).
docs/vue-fenetres.png : l'onglet « IHM » de DemoVueFenetres : sur la planche, la fenêtre du programme et, à côté et dessous, les
cinq autres, chacune sous son onglet et avec ce qu'on lit dessous ; « Réglages » choisie, sa fiche — dont elle dépend, comment
elle s'ouvre — et, dans la palette, « Écrans et fenêtres » (plusieurs fenêtres, après la 0.62).
docs/fenetres.png : la fenêtre du programme du même exemple pendant qu'il tourne : « Réglages » ouverte dans elle, « Seuil d'alarme »
dans « Réglages », et « Alarme », que le diagramme a ouverte (plusieurs fenêtres, après la 0.62).
docs/popups.png : huit popups du programme DemoPopups, ouvertes l'une après l'autre pendant qu'il tourne, posées ensemble sur une
page : des cases, un choix, un curseur, une image, une saisie, une erreur, une question, et une notification (des popups, après la
0.62).
docs/popups-fiche.png : le diagramme du même exemple, sa popup à cocher choisie, le logo de sa nature sur le bloc ; sa fiche : « Voir la
popup », son titre, son texte, ses cases, sa nature, ce qu'il faut cocher pour continuer (des popups, après la 0.62).
docs/tableur.png : la fenêtre du programme DemoVueTableur pendant qu'il tourne : le catalogue, un arbre, l'article qu'on vient
d'ajouter choisi ; le devis, le tarif et les montants, trois tableurs, une quantité en cours de saisie ; le total (un tableur, un
arbre, après la 0.62).
docs/vue-tableur.png : l'onglet « IHM » du même exemple : dans la fenêtre du canevas, le tarif choisi, sa colonne « Prix (€) »
cernée ; sa fiche, sur ses colonnes ; et, dans la palette, « Tableur » et « Arbre » (un tableur, un arbre, après la 0.62).
docs/cases.png : la fenêtre du programme DemoCases : une mesure du relevé tapée, dont la ligne seule est contrôlée une seconde fois ;
une pièce de l'arbre ouverte, dont les cotes viennent d'être lues (une case, une branche, après la 0.62).
docs/voies.png : la fenêtre du programme DemoVoies : les huit boutons rotatifs que la boucle a préparés, dont cinq ont été tournés
et que leur VI de rappel a colorés (un élément reçu sur un fil, après la 0.62).
docs/vue-bureau-tableur.png : le même devis, au même instant que docs/tableur.png, dans une fenêtre de bureau : une copie de
l'exemple dont la fenêtre est réglée « de bureau », que le programme dessine lui-même, sans navigateur (le tableur et l'arbre dans
la fenêtre de bureau, après la 0.62). Sautée sans écran virtuel ou sans la SDL3 du poste, comme docs/vue-bureau.png.
docs/face-onglets.png : la face-avant d'un projet écrit pour la capture, « Atelier », en mode « Modifier », après une exécution :
le panneau « Réglages » et ses commandes, des onglets qui montrent « Mesures » et sa courbe ; les onglets choisis, leur fiche —
l'onglet montré, son titre, son nom, la place de la barre, la variable de l'onglet montré (un panneau, des onglets sur la
face-avant, après la 0.62).
docs/face-menus.png : celle d'un autre « Atelier », qui est l'IHM du programme, de même : la barre de menus collée en haut de la
fenêtre, choisie, son menu « Affichage » déroulé ; des onglets que règle la même variable ; la fiche de la barre — l'entrée
qu'on règle, son titre, son nom, le bord, la variable (une barre de menus sur la face-avant, après la 0.62).
docs/tableau-de-bord.png : la fenêtre du programme DemoTableauDeBord pendant qu'il tourne, une vue sombre : le cadran du régime,
l'aiguille au bord de sa zone rouge, la vitesse et la température en grands chiffres, la barre à seuil, le réservoir, le
bouton rotatif de la consigne, le bouton lumineux, l'interrupteur à bascule, le voyant carré (après la 0.62).
docs/tableau-de-bord-bureau.png : le même tableau de bord, au même instant, dans une fenêtre de bureau : une copie de
l'exemple dont la fenêtre est réglée « de bureau », que le programme dessine lui-même, sans navigateur (les cadrans dans la
fenêtre de bureau, après la 0.62). Sautée sans écran virtuel ou sans la SDL3 du poste, comme docs/vue-bureau.png.
docs/elements.png : l'onglet « IHM » du même exemple, le cadran choisi : la palette et ses formes, la fiche du cadran et
les réglages de son échelle — couleur, graduations, divisions, repère, zones de couleur (après la 0.62).
docs/indicateurs.png : la fenêtre du programme d'un projet écrit pour la capture, « Poste de contrôle », pendant qu'il tourne :
deux afficheurs 7 segments, une tension et un compte ; une horloge à aiguilles et l'heure en chiffres, à dix heures huit d'où
que se fasse la capture ; l'image d'une caméra simulée, une cible sur un fond bleu (les indicateurs, après la 0.62).
docs/fichiers.png : la fenêtre du programme d'un projet écrit pour la capture, « Carnet de mesures », pendant qu'il tourne :
un explorateur de fichiers sur le dossier « Banc 2 », « essai 7.csv » choisi, sa courbe à droite ; dessous, un champ de texte
et le petit dossier à son bout (les fichiers, après la 0.62).
docs/decorations.png : la fenêtre du programme d'un projet écrit pour la capture, « Circuit de refroidissement », pendant qu'il
tourne : une plaque en creux, ses tuyaux, une pompe, une vanne et un échangeur faits de formes, un cadre en tirets ; une plaque en
relief, son cadre gravé, ses commandes et l'heure (les décorations, après la 0.62).
docs/cadre-web.png : la fenêtre du programme DemoCadreWeb pendant qu'il tourne : deux cadres web, la notice d'une pompe, dont le
script lit la courbe sous la souris, et les relevés, que le diagramme écrit en HTML ; le débit, « Relever » (le cadre web, après
la 0.62).
docs/familles.png : la fenêtre du programme d'un projet écrit pour la capture, « Cinq pupitres », pendant qu'il tourne : le même
panneau cinq fois, une fois par famille de design — un cadran, un afficheur 7 segments, une barre, un interrupteur, un voyant, un
bouton lumineux, un champ, un bouton (les familles de design, après la 0.62).
docs/mes-elements.png : l'onglet « IHM » d'un projet écrit pour la capture, « Station de pompage » : à gauche, la famille « Mes
éléments » de la palette, trois tuiles et « Nouvel élément » ; au milieu, une pompe et deux vannes sur une conduite, la même voie de
mesure deux fois ; la seconde vanne choisie, sa fiche et ses deux valeurs, liées (vos éléments, après la 0.62).
docs/suit-une-valeur.png : la page d'un élément à soi écrit pour la capture, « Vanne » : son volet choisi, sa fiche — son angle
qui suit « position », de 90° à 0° — et « Essayer », où « position » est au milieu : le canevas montre la vanne entrouverte, verte
(ce qui suit une valeur, après la 0.62).
docs/vanne.png : la fenêtre du programme DemoVanne pendant qu'il tourne : la pompe en marche, la vanne entrouverte, les tuyaux bleus,
la cuve qui monte (de même).
docs/evenements.png : DemoEvenements, sa structure d'événements choisie sur le cadre « ajouter » : la légende, le délai câblé sur
« ms », les bornes du cadre, et la fiche qui coche les événements qu'il traite (la structure d'événements, après la 0.62).
docs/gestes.png : DemoGestes, sa structure d'événements choisie sur le cadre qui attend un clic sur le plan : la légende, les
bornes « év », « x » et « y » d'un geste câblées, et la fiche, où le geste attendu a sa case (les gestes sur un élément, après
la 0.62).
docs/proprietes-ihm.png : DemoProprietes, son premier nœud « Propriétés » choisi : ses trois écritures câblées, le nœud qui écrit
le texte d'un décor, celui qui lit le maximum ; et sa fiche — ce qu'il vise, une rangée par ligne, lue ou écrite (le nœud
« Propriétés » de l'IHM, après la 0.62).
docs/methodes-ihm.png : DemoMethodes, le cadre « remarque » de sa structure d'événements, dont trois nœuds « Méthode » se suivent :
remettre le champ, montrer la dernière ligne du carnet, donner le clavier au champ ; et la fiche du deuxième — ce qu'il vise, ce
qu'il fait, ce que vaut son entrée sans fil (le nœud « Méthode » de l'IHM, après la 0.62).
docs/element-recu.png : DemoVoies, le sous-VI « Préparer une voie », son nœud « Propriétés » choisi : l'ID reçu câblé dans son
en-tête, ses trois écritures ; et sa fiche — « Vise », « Sorte » (un élément reçu sur un fil, après la 0.62).
docs/rappels.png : la face-avant du VI principal de DemoRappels, en mode « Modifier », le bouton « Marche » choisi : sa fiche, et
son VI de rappel, « Commuter », au champ « Au changement » ; à gauche, les VI de rappel rangés sous le VI principal (les VI de
rappel de l'IHM, après la 0.62).
docs/vue-apercu.png : le même enfin, sur son sous-onglet « Aperçu » : la page de la vue jouée sans compiler, la consigne réglée
à sa glissière et « Relever » cliqué ; à gauche le programme simulé, ses indicateurs qui varient, ses commandes, et le journal
de la page (la vue web, troisième étape, après la 0.62).
docs/vue-bureau.png : la fenêtre de bureau du programme DemoVueBureau pendant qu'il tourne, telle qu'il la dessine lui-même, sans
navigateur : l'opérateur saisi, la perturbation forte, que la courbe montre, trois relevés (la fenêtre de bureau d'une vue,
après la 0.62). Sautée sans écran virtuel (xvfb, openbox) ou sans la SDL3 du poste (tools/construire-sdl.sh).
docs/interface.png : l'éditeur en thème sombre, DemoSequence exécuté ; le menu « Affichage » déroulé, son sous-menu « Thème »
ouvert ; la barre d'outils à pictogrammes, la barre d'état (l'interface de l'éditeur, après la 0.62).
docs/parametres.png : la fenêtre « Paramètres », en thème clair, sur sa rubrique « Apparence » (après la 0.62).
docs/debogage.png : DemoBoucles arrêté au troisième tour de sa boucle While, devant « Supérieur ou égal ? » : le point d'arrêt,
deux sondes, la bulle d'un fil de la boucle For, qui a fini ; l'onglet « Débogage » et les boutons du pas à pas (après la 0.62).
docs/options-projet.png : la page « Options du projet » de DemoBibliotheque, qui produit une DLL, sur sa rubrique « Exécution » :
le programme cible, ses arguments, ses variables d'environnement, et la commande qui sera lancée (après la 0.62).
docs/chemins.png : un diagramme dont les blocs attendent des chemins : le petit dossier à droite de deux constantes et d'une
entrée du VI, pas à droite du motif ; la fiche de la constante choisie et son bouton « Parcourir… » (après la 0.62).
docs/chemins-navigateur.png : le navigateur de fichiers ouvert par ce petit dossier, réglé pour « Lire un fichier texte » : le
fichier écrit dans la constante y est sélectionné, et la case du bas l'écrit depuis le dossier du projet (après la 0.62).
docs/navigateur.png : le même navigateur pour « Importer un projet » : les emplacements, deux projets et un workspace qui
portent leur marque, le projet choisi (après la 0.62).
docs/projet-textuel.png : DemoTextuel, un projet sans diagramme, exécuté : ses fichiers et ses dossiers, une de ses sources, la
liste de ses fonctions, son histogramme dans la console (après la 0.62).
docs/explorateur.png : le même fichier, l'explorateur de bibliothèques ouvert sur les algorithmes du C++, la fiche de std::find
remplie et l'appel tel qu'il s'écrira (après la 0.62).
docs/ihm-textuelle.png : l'onglet « IHM » de DemoIHMTextuelle, un projet en C : la glissière « Consigne » choisie, et sa fiche, où
sont sa constante, les lignes qui la lisent et la règlent, la fonction qu'elle appelle (après la 0.62).
docs/ihm-textuelle-programme.png : la fenêtre de ce programme pendant qu'il tourne : le four a rejoint une première consigne, puis
celle d'un programme ; son journal le dit (après la 0.62).

Usage : python3 tests/apercu.py (sans le Chromium de Playwright : FILAIRE_CHROMIUM=<chrome>, comme pour les essais)
"""
import base64
import calendar
import json
import math
import os
import re
import shutil
import struct
import subprocess
import time
import zlib

from playwright.sync_api import sync_playwright

from harness import BINARY, DEV_ARGS, ROOT, Server, chromium_des_essais
from test_core import make_project, node, wire
from test_face_avant import projet
from test_ihm import avec_ihm
from test_ui import activate, center, new_project, open_vi, pin, place, unfold
from test_ui_debogage import menu_du_bloc, menu_du_fil, survole
from test_ui_structures import at, drag, set_value, spot
from test_ui_traversee import drop, pull
from test_variables import const, rd, var, wr
from test_vue_bureau import SDL, Image
from test_vue_web import vue

workspace = "/tmp/filaire/workspace"
shutil.rmtree("/tmp/filaire", ignore_errors=True)

# Depuis la barre de menus (après la 0.62), ce qui surmonte la feuille est plus haut de 24 pixels : les cadrages donnés en
# pixels de la fenêtre en tiennent compte.
HAUT = 24


def taille(largeur, hauteur):
    """La fenêtre d'une capture de l'éditeur, pour une feuille de la hauteur que laissait une fenêtre de largeur × hauteur
    avant la barre de menus et la barre d'état (après la 0.62) : les cadrages de ce script ont été réglés sur cette feuille-là.
    Les barres prennent 48 pixels de plus ; le panneau du bas suit la hauteur de la fenêtre (26 %, de 120 à 240 pixels)."""
    bas = min(240.0, max(120.0, 0.26 * hauteur))
    feuille = hauteur - 42 - 36 - bas                # la barre d'outils d'alors ; les onglets, la poignée du panneau du bas
    haute = feuille + 90 + 36 + 240                  # les trois barres d'aujourd'hui, et un panneau du bas à son maximum
    if 0.26 * haute < 240:
        haute = (feuille + 90 + 36) / 0.74
    return {"width": largeur, "height": round(haute)}


def show(page, project, vi="Main"):
    """Fait d'un projet le projet actif (F5 le compilera) et ouvre un de ses VI."""
    page.locator(f'.tree-row.project[data-project="{project}"]').click(button="right")
    page.locator(".menu-item", has_text="Définir comme projet actif").click()
    page.locator(f'.tree-row.vi[data-project="{project}"][data-vi="{vi}"]').first.click()


def atelier():
    """Le VI de la capture d'une face-avant à conteneurs : tension = consigne × gain à chaque tour, vingt millisecondes par
    tour, jusqu'à « arrêter ». Sa face-avant : le panneau « Réglages » et ses quatre commandes ; des onglets dont « onglet »,
    une commande de texte, dit celui qu'on voit — la courbe sur « Mesures », le compte des tours sur « Journal », un texte
    sur « Aide »."""
    interieur = ([
        rd("rc", "v1", 40, 40), rd("rg", "v2", 40, 100), node("mu", "num.mul", 200, 50), wr("wt", "v5", 340, 54),
        node("inc", "num.inc", 40, 180), wr("wn", "v6", 200, 184), rd("ra", "v3", 200, 260),
        node("c", "const.i32", 40, 330, value=20), node("at", "time.wait", 200, 320),
    ], [
        wire(1, ("rc", "out"), ("mu", "x")), wire(2, ("rg", "out"), ("mu", "y")), wire(3, ("mu", "out"), ("wt", "in")),
        wire(4, ("L", "i"), ("inc", "x")), wire(5, ("inc", "out"), ("wn", "in")),
        wire(6, ("ra", "out"), ("L", "stop")), wire(7, ("c", "out"), ("at", "ms")),
    ])
    boucle = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 520, "h": 420, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("v1", "consigne", "f64", "in", 5), var("v2", "gain", "f64", "in", 1), var("v3", "arrêter", "bool", "in", False),
                 var("v4", "onglet", "string", "in", ""), var("v5", "tension", "f64", "out", 0), var("v6", "tours", "i32", "out", 0)]
    elements = [
        {"id": "d1", "kind": "panel", "x": 30, "y": 30, "w": 250, "h": 320, "text": "Réglages"},
        {"var": "v1", "in": "d1", "x": 20, "y": 20, "style": "slider", "min": 0, "max": 10, "unit": "V", "digits": 2},
        {"var": "v2", "in": "d1", "x": 20, "y": 90, "min": 0, "max": 5, "digits": 2},
        {"var": "v4", "in": "d1", "x": 20, "y": 150, "w": 200},
        {"var": "v3", "in": "d1", "x": 20, "y": 220, "style": "button", "action": "latch-release", "text": "Arrêter"},
        {"id": "d2", "kind": "tabs", "x": 300, "y": 30, "w": 500, "h": 320, "pageVar": "v4",
         "pages": [{"id": "mesures", "title": "Mesures"}, {"id": "journal", "title": "Journal"}, {"id": "aide", "title": "Aide"}]},
        {"var": "v5", "in": "d2", "page": "mesures", "x": 20, "y": 20, "w": 460, "h": 250, "style": "chart", "label": "tension au fil des tours",
         "yLabel": "tension (V)", "history": 300},
        {"var": "v6", "in": "d2", "page": "journal", "x": 20, "y": 20},
        {"id": "d3", "kind": "text", "in": "d2", "page": "aide", "x": 20, "y": 20, "text": "Réglez la consigne : la courbe la suit."},
    ]
    return [boucle], [], variables, elements


def atelier_a_menus():
    """Le VI de la capture d'une barre de menus : tension = consigne × sin(tour ÷ 10), vingt millisecondes par tour, jusqu'à
    l'article « Quitter ». « commande », une variable locale de texte, reçoit l'article choisi, et dit l'onglet qu'on voit : la
    courbe, ou le compte des tours."""
    interieur = ([
        rd("rc", "v1", 40, 40), node("dix", "const.f64", 40, 120, value=10), node("div", "num.div", 200, 100), node("sin", "num.sin", 320, 100),
        node("mu", "num.mul", 440, 50), wr("wt", "v3", 560, 54), node("inc", "num.inc", 40, 200), wr("wn", "v4", 200, 204),
        rd("ra", "v2", 40, 280), node("q", "const.string", 40, 340, value="quitter"), node("eq", "cmp.eq", 200, 300),
        node("c", "const.i32", 40, 420, value=20), node("at", "time.wait", 200, 410),
    ], [
        wire(1, ("rc", "out"), ("mu", "x")), wire(2, ("L", "i"), ("div", "x")), wire(3, ("dix", "out"), ("div", "y")), wire(4, ("div", "out"), ("sin", "x")),
        wire(5, ("sin", "out"), ("mu", "y")), wire(6, ("mu", "out"), ("wt", "in")), wire(7, ("L", "i"), ("inc", "x")), wire(8, ("inc", "out"), ("wn", "in")),
        wire(9, ("ra", "out"), ("eq", "x")), wire(10, ("q", "out"), ("eq", "y")), wire(11, ("eq", "out"), ("L", "stop")), wire(12, ("c", "out"), ("at", "ms")),
    ])
    boucle = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 740, "h": 520, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("v1", "consigne", "f64", "in", 5), var("v2", "commande", "string", "local", ""), var("v3", "tension", "f64", "local", 0), var("v4", "tours", "i32", "out", 0)]
    menus = [{"id": "fichier", "title": "Fichier", "items": [{"id": "enregistrer", "title": "Enregistrer…"}, {"sep": True}, {"id": "quitter", "title": "Quitter"}]},
             {"id": "affichage", "title": "Affichage", "items": [{"id": "courbe", "title": "Courbe"}, {"id": "compteur", "title": "Compteur"}, {"sep": True},
                                                                 {"id": "effacer", "title": "Effacer la courbe"}]},
             {"id": "aide", "title": "Aide"}]
    elements = [
        {"id": "d1", "kind": "menu", "name": "Menu1", "x": 20, "y": 20, "w": 760, "h": 34, "menus": menus, "menuVar": "v2"},
        {"var": "v1", "x": 50, "y": 210, "w": 170, "h": 180, "style": "knob", "min": 0, "max": 10, "unit": "V", "digits": 1},
        {"id": "d2", "kind": "tabs", "name": "Onglets1", "x": 270, "y": 76, "w": 490, "h": 324, "pageVar": "v2",
         "pages": [{"id": "courbe", "title": "Courbe"}, {"id": "compteur", "title": "Compteur"}]},
        {"var": "v3", "role": "indicator", "in": "d2", "page": "courbe", "x": 20, "y": 20, "w": 450, "h": 252, "style": "chart", "label": "tension au fil des tours",
         "yLabel": "tension (V)", "history": 300},
        {"var": "v4", "in": "d2", "page": "compteur", "x": 20, "y": 20},
        {"var": "v2", "role": "control", "hidden": True},
    ]
    return [boucle], [], variables, elements


# L'image que voit la caméra simulée de « Poste de contrôle » : une cible claire, son point orange, sur un fond bleu.
CIBLE = """fl::img::Raster vue;
vue.width = 320;
vue.height = 240;
for (int32_t y = 0; y < vue.height; ++y)
    for (int32_t x = 0; x < vue.width; ++x) {
        const double dx = std::abs(x - 159.5), dy = std::abs(y - 119.5), rayon = std::sqrt(dx * dx + dy * dy);
        const double anneaux = (std::max)(2.0 - std::abs(rayon - 45.0), 2.0 - std::abs(rayon - 85.0));
        const double croix = rayon < 105.0 ? 1.2 - (std::min)(dx, dy) : 0.0;
        const double trait = (std::min)((std::max)((std::max)(anneaux, croix), 0.0), 1.0), point = (std::min)((std::max)(9.0 - rayon, 0.0), 1.0);
        const double fond[3] = {30.0 + 0.10 * y, 72.0 + 0.20 * y, 140.0 + 0.25 * y}, orange[3] = {244.0, 162.0, 97.0};
        for (int c = 0; c < 3; ++c) {
            const double clair = fond[c] + (235.0 - fond[c]) * trait;
            vue.rgba.push_back(static_cast<std::uint8_t>(clair + (orange[c] - clair) * point));
        }
        vue.rgba.push_back(255);
    }
photo = flrt::Image(std::move(vue));
"""


def poste_de_controle():
    """Le VI de la capture des indicateurs : à chaque tour, une tension, un compte de pièces et l'image d'une caméra
    simulée ; l'horloge de sa vue n'a pas de variable, elle montre l'heure du poste."""
    interieur = ([
        node("u", "const.f64", 40, 40, value=12.47), wr("wu", "v1", 200, 40), node("n", "const.i32", 40, 100, value=318), wr("wn", "v2", 200, 100),
        {**node("cam", "code", 40, 160, title="Caméra simulée", text=CIBLE, inputs=[], outputs=[{"id": "photo", "name": "photo", "type": "image"}]), "w": 420, "h": 300},
        wr("wp", "v3", 520, 200), rd("ra", "v4", 40, 500), node("c", "const.i32", 40, 560, value=50), node("at", "time.wait", 200, 560),
    ], [
        wire(1, ("u", "out"), ("wu", "in")), wire(2, ("n", "out"), ("wn", "in")), wire(3, ("cam", "photo"), ("wp", "in")),
        wire(4, ("ra", "out"), ("L", "stop")), wire(5, ("c", "out"), ("at", "ms")),
    ])
    boucle = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 760, "h": 680, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("v1", "tension", "f64", "out", 0), var("v2", "pièces", "i32", "out", 0), var("v3", "caméra", "image", "out"), var("v4", "arrêter", "bool", "in", False)]
    return [boucle], [], variables


INDICATEURS = {"format": 11, "window": {"title": "Poste de contrôle", "w": 860, "h": 350, "stop": "arrêter", "end": "close"}, "items": [
    {"id": "tension", "kind": "seven", "var": "tension", "x": 24, "y": 24, "w": 230, "h": 92, "label": "Tension", "unit": "V", "digits": 2, "places": 5, "color": "red", "fill": "#101418"},
    {"id": "pieces", "kind": "seven", "var": "pièces", "x": 24, "y": 136, "w": 230, "h": 92, "label": "Pièces", "places": 6, "zeros": True, "color": "green", "fill": "#101418"},
    {"id": "arreter", "kind": "button", "var": "arrêter", "x": 24, "y": 272, "w": 230, "h": 44, "text": "Arrêter"},
    {"id": "cadran", "kind": "clock", "x": 284, "y": 24, "w": 200, "h": 220, "numerals": True, "date": True, "hideLabel": True},
    {"id": "heure", "kind": "clock", "x": 284, "y": 262, "w": 200, "h": 56, "dial": "digits", "hideLabel": True},
    {"id": "camera", "kind": "picture", "var": "caméra", "x": 514, "y": 24, "w": 322, "h": 292, "label": "Caméra", "fit": "cover"},
]}


# Ce que « Carnet de mesures » fait d'un fichier : une valeur par ligne.
LECTURE = """courbe.clear();
if (!existe) return;
for (const std::string& ligne : flrt::read_lines(fichier, "Lire les mesures"))
    if (!ligne.empty()) courbe.push_back(std::strtod(ligne.c_str(), nullptr));
"""


def carnet_de_mesures():
    """Le VI de la capture des fichiers : à chaque tour, les mesures du fichier choisi dans l'explorateur, sur un graphe."""
    interieur = ([
        rd("rf", "v1", 40, 40), node("la", "file.exists", 40, 120),
        {**node("lit", "code", 240, 40, title="Lire les mesures", text=LECTURE, inputs=[{"id": "fichier", "name": "fichier", "type": "string"}, {"id": "existe", "name": "existe", "type": "bool"}],
                outputs=[{"id": "courbe", "name": "courbe", "type": "f64[]"}]), "w": 420, "h": 160},
        wr("wc", "v3", 700, 40), rd("ra", "v4", 40, 260), node("c", "const.i32", 40, 320, value=50), node("at", "time.wait", 200, 320),
    ], [
        wire(5, ("rf", "out"), ("la", "p")), wire(6, ("la", "file"), ("lit", "existe")), wire(1, ("rf", "out"), ("lit", "fichier")), wire(2, ("lit", "courbe"), ("wc", "in")), wire(3, ("ra", "out"), ("L", "stop")), wire(4, ("c", "out"), ("at", "ms")),
    ])
    boucle = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 860, "h": 440, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("v1", "fichier", "string", "in", ""), var("v2", "rapport", "string", "in", ""), var("v3", "courbe", "f64[]", "out"), var("v4", "arrêter", "bool", "in", False)]
    return [boucle], [], variables


FICHIERS = {"format": 13, "window": {"title": "Carnet de mesures", "w": 860, "h": 430, "stop": "arrêter", "end": "close"}, "items": [
    {"id": "fichier", "kind": "files", "var": "fichier", "x": 24, "y": 20, "w": 400, "h": 304, "label": "Mesures", "root": "Mesures", "files": "Mesures|*.csv;*.txt"},
    {"id": "courbe", "kind": "graph", "var": "courbe", "x": 448, "y": 20, "w": 388, "h": 304, "label": "Tension", "xLabel": "échantillon", "yLabel": "V"},
    {"id": "rapport", "kind": "text", "var": "rapport", "x": 24, "y": 344, "w": 640, "label": "Rapport", "browse": "save", "files": "Rapports|*.txt;*.md"},
    {"id": "arreter", "kind": "button", "var": "arrêter", "x": 688, "y": 362, "w": 148, "h": 40, "text": "Arrêter"},
]}


def dossier_de_mesures(projet_):
    """Les fichiers que montre l'explorateur : une oscillation amortie par essai, un dossier d'archives, un relevé. Leurs dates
    sont fixées : une capture refaite montre les mêmes."""
    banc = os.path.join(projet_, "Mesures", "Banc 2")
    os.makedirs(os.path.join(banc, "Archives"))
    for n in range(1, 13):
        with open(os.path.join(banc, f"essai {n}.csv"), "w", encoding="utf-8", newline="\n") as f:
            f.writelines(f"{5 * math.exp(-k / (30 + 6 * n)) * math.cos(k / (2 + n / 3)):.4f}\n" for k in range(120 + 10 * n))
        jour = calendar.timegm((2026, 12, 6 + 2 * n, 8, 15 + 3 * n, 0))
        os.utime(os.path.join(banc, f"essai {n}.csv"), (jour, jour))
    with open(os.path.join(banc, "relevé.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("Banc 2 : douze essais, du 8 au 30 décembre.\n")
    for nom in ("relevé.txt", "Archives"):
        os.utime(os.path.join(banc, nom), (jour, jour))


def circuit_de_refroidissement():
    """Le VI de la capture des décorations : à chaque tour, le niveau d'une cuve, une température, l'état de la pompe."""
    interieur = ([
        node("n", "const.f64", 40, 40, value=64), wr("wn", "v1", 200, 40), node("t", "const.f64", 40, 100, value=41.6), wr("wt", "v2", 200, 100),
        rd("rp", "v3", 40, 160), wr("wp", "v4", 200, 160), rd("ra", "v6", 40, 220), node("c", "const.i32", 40, 280, value=50), node("at", "time.wait", 200, 280),
    ], [
        wire(1, ("n", "out"), ("wn", "in")), wire(2, ("t", "out"), ("wt", "in")), wire(3, ("rp", "out"), ("wp", "in")),
        wire(4, ("ra", "out"), ("L", "stop")), wire(5, ("c", "out"), ("at", "ms")),
    ])
    boucle = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 420, "h": 380, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("v1", "niveau", "f64", "out", 0), var("v2", "température", "f64", "out", 0), var("v3", "pompe", "bool", "in", True),
                 var("v4", "en marche", "bool", "out", False), var("v5", "vitesse", "f64", "in", 60), var("v6", "arrêter", "bool", "in", False)]
    return [boucle], [], variables


def trait(nom, x, y, w, **plus):
    """Un trait couché, de w pixels ; « thick » en fait un tuyau."""
    return {"id": nom, "kind": "line", "x": x, "y": y, "w": w, **plus}


def forme(nom, figure, x, y, w, h, **plus):
    return {"id": nom, "kind": "shape", "figure": figure, "x": x, "y": y, "w": w, "h": h, **plus}


# Deux plaques, l'une en creux, l'autre en relief ; des tuyaux et le sens de l'eau, froide puis chaude ; une pompe, une vanne et
# un échangeur faits de formes ; un cadre en tirets, un cadre gravé.
FROID, CHAUD, METAL = "#3f7fb5", "#c4543c", {"fill": "#d9dee4", "relief": "raised"}
DECORATIONS = {"format": 14, "window": {"title": "Circuit de refroidissement", "w": 860, "h": 420, "stop": "arrêter", "end": "close"}, "items": [
    forme("fond", "rect", 20, 20, 590, 380, relief="sunken", borderWidth=3, radius=10),
    {"id": "titre", "kind": "label", "x": 40, "y": 36, "w": 340, "text": "Circuit de refroidissement", "size": 17},
    trait("retour", 142, 122, 310, thick=10, color=CHAUD), trait("sens_retour", 250, 106, 90, ends="start", color=CHAUD),
    trait("aspire", 142, 330, 80, thick=10, color=FROID), trait("pousse", 270, 330, 182, thick=10, color=FROID), trait("sens_aller", 288, 356, 50, ends="end", color=FROID),
    forme("corps", "ellipse", 212, 301, 68, 68, borderWidth=3, shadow=True, **METAL), forme("roue", "triangle", 232, 317, 34, 36, turn="right", fill=FROID, border=FROID),
    {"id": "tige", "kind": "line", "way": "v", "x": 369, "y": 300, "h": 36, "thick": 4, "color": "#7d8790"}, forme("volant", "hexagon", 356, 288, 30, 18, **METAL),
    forme("vanne_1", "triangle", 345, 317, 26, 36, turn="right", **METAL), forme("vanne_2", "triangle", 371, 317, 26, 36, turn="left", **METAL),
    {"id": "echangeur", "kind": "frame", "x": 430, "y": 78, "w": 160, "h": 302, "text": "Échangeur", "dash": "dash"},
    forme("plaques", "rect", 452, 108, 116, 250, fill="#e07a5f", fade="#4d8fc4", radius=14, borderWidth=2, shadow=True),
    *[trait(f"plaque_{k}", 466, 140 + 31 * k, 88, thick=4, relief="etched", color="#ffffff") for k in range(7)],
    {"id": "cuve", "kind": "tank", "var": "niveau", "x": 40, "y": 78, "w": 104, "h": 290, "label": "Cuve", "unit": "%", "digits": 0, "color": "blue", "lid": "dome"},
    {"id": "chaud", "kind": "seven", "var": "température", "x": 196, "y": 162, "w": 190, "h": 84, "label": "Température", "unit": "°C", "digits": 1, "places": 4, "color": "red", "fill": "#101418"},
    forme("pupitre", "rect", 630, 20, 210, 380, relief="raised", borderWidth=3, radius=10, shadow=True),
    {"id": "commandes", "kind": "frame", "x": 648, "y": 44, "w": 174, "h": 244, "text": "Pompe", "relief": "etched"},
    {"id": "pompe", "kind": "toggle", "var": "pompe", "x": 668, "y": 62, "w": 134, "hideLabel": True, "onText": "Marche", "offText": "Arrêt"},
    {"id": "tourne", "kind": "led", "var": "en marche", "x": 670, "y": 115, "w": 132, "hideLabel": True, "onText": "elle tourne", "offText": "à l'arrêt"},
    {"id": "vitesse", "kind": "knob", "var": "vitesse", "x": 666, "y": 142, "w": 138, "h": 142, "label": "Vitesse", "unit": "%", "min": 0, "max": 100},
    {"id": "heure", "kind": "clock", "x": 648, "y": 296, "w": 174, "h": 40, "dial": "digits", "hideLabel": True},
    {"id": "arreter", "kind": "button", "var": "arrêter", "x": 648, "y": 346, "w": 174, "h": 40, "text": "Arrêter"},
]}


def cinq_pupitres():
    """Le VI de la capture des familles de design : à chaque tour, il recopie ce que règlent les commandes."""
    interieur = ([
        rd("rc", "v1", 40, 40), wr("wc", "v2", 200, 40), rd("rm", "v3", 40, 100), wr("wm", "v4", 200, 100),
        rd("ra", "v6", 40, 160), node("c", "const.i32", 40, 220, value=50), node("at", "time.wait", 200, 220),
    ], [
        wire(1, ("rc", "out"), ("wc", "in")), wire(2, ("rm", "out"), ("wm", "in")), wire(3, ("ra", "out"), ("L", "stop")), wire(4, ("c", "out"), ("at", "ms")),
    ])
    boucle = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 420, "h": 320, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("v1", "consigne", "f64", "in", 62.5), var("v2", "mesure", "f64", "out", 0), var("v3", "marche", "bool", "in", True),
                 var("v4", "tourne", "bool", "out", False), var("v5", "alarme", "bool", "in", True), var("v6", "arrêter", "bool", "in", False)]
    return [boucle], [], variables


# Une même console, un panneau par famille de design ; le panneau en est aussi.
def console(k, famille, nom):
    dans = {"in": f"p{k}", "design": famille}
    return [
        {"id": f"p{k}", "kind": "panel", "x": 12 + 204 * k, "y": 12, "w": 196, "h": 486, "text": nom, "design": famille},
        {"id": f"cadran{k}", "kind": "gauge", "var": "mesure", "x": 12, "y": 8, "w": 170, "h": 138, "hideLabel": True, "unit": "%", "digits": 0, "zones": [[75, "red"]], **dans},
        {"id": f"chiffres{k}", "kind": "seven", "var": "mesure", "x": 12, "y": 152, "w": 170, "h": 50, "hideLabel": True, "digits": 1, "places": 4, **dans},
        {"id": f"barre{k}", "kind": "bar", "var": "mesure", "x": 12, "y": 212, "w": 170, "hideLabel": True, "unit": "%", "digits": 0, **dans},
        {"id": f"marche{k}", "kind": "switch", "var": "marche", "x": 12, "y": 252, "w": 104, "hideLabel": True, "onText": "marche", "offText": "arrêt", **dans},
        {"id": f"tourne{k}", "kind": "led", "var": "tourne", "x": 122, "y": 252, "w": 62, "hideLabel": True, "hideText": True, **dans},
        {"id": f"alarme{k}", "kind": "lit", "var": "alarme", "x": 12, "y": 290, "w": 170, "text": "Alarme", "color": "red", **dans},
        {"id": f"consigne{k}", "kind": "field", "var": "consigne", "x": 12, "y": 338, "w": 170, "label": "Consigne", "unit": "%", **dans},
        {"id": f"arreter{k}", "kind": "button", "var": "arrêter", "x": 12, "y": 402, "w": 170, "text": "Arrêter", **dans},
    ]


PUPITRES = {"format": 5, "window": {"title": "Cinq pupitres", "w": 1036, "h": 510, "stop": "arrêter", "end": "close"}, "items": [
    it for k, (famille, nom) in enumerate((("ink", "Encre"), ("soft", "Moderne"), ("relief", "Relief"), ("desk", "Pupitre"), ("neon", "Néon"))) for it in console(k, famille, nom)]}


# Trois éléments à soi, tels que le workspace les garde : une vanne et une pompe faites de formes, une voie de mesure faite d'un
# panneau et de ce qu'il contient.
def a_soi(nom, dit, w, h, valeurs, pieces):
    return {"format": "filaire-element", "view": 14, "key": nom[:5].lower(), "name": nom, "what": dit, "w": w, "h": h,
            "values": [{"id": v, "name": v, "type": t, "role": "indicator"} for v, t in valeurs], "items": pieces}


NU = {"design": "soft", "role": "indicator", "hideLabel": True}
A_SOI = [
    a_soi("Pompe", "Une pompe, en marche ou arrêtée", 92, 92, [("marche", "bool")], [
        forme("socle", "rect", 6, 78, 80, 12, radius=3, **METAL), forme("corps", "ellipse", 8, 4, 76, 76, borderWidth=3, **METAL),
        forme("roue", "triangle", 32, 22, 38, 40, turn="right", fill=FROID, border=FROID),
        {"id": "voyant", "kind": "led", "var": "marche", "x": 66, "y": 0, "w": 26, "h": 26, "hideText": True, **NU}]),
    a_soi("Vanne", "Ouverte ou fermée, et de combien", 100, 104, [("ouverte", "bool"), ("position", "f64")], [
        {"id": "tige", "kind": "line", "way": "v", "x": 48, "y": 20, "h": 40, "thick": 4, "color": "#7d8790"},
        forme("gauche", "triangle", 12, 38, 38, 44, turn="right", **METAL), forme("droite", "triangle", 50, 38, 38, 44, turn="left", **METAL),
        {"id": "voyant", "kind": "led", "var": "ouverte", "x": 37, "y": 0, "w": 26, "h": 26, "hideText": True, **NU},
        {"id": "ouverture", "kind": "bar", "var": "position", "x": 0, "y": 90, "w": 100, "h": 14, "readout": False, **NU}]),
    a_soi("Voie de mesure", "Une mesure et son alarme", 210, 206, [("mesure", "f64"), ("alarme", "bool")], [
        {"id": "voie", "kind": "panel", "x": 0, "y": 0, "w": 210, "h": 206, "text": "Voie", "design": "soft"},
        {"id": "cadran", "kind": "gauge", "in": "voie", "var": "mesure", "x": 12, "y": 4, "w": 184, "h": 138, "zones": [[80, "red"]], **NU},
        {"id": "alarme", "kind": "led", "in": "voie", "var": "alarme", "x": 14, "y": 144, "w": 180, "onText": "Trop haut", "offText": "Normal", "color": "red", **NU}]),
]
# La station où ils sont posés : ce qui n'est pas à soi — une conduite, une cuve —, puis chacun, sa place et ses variables.
STATION = {"format": 14, "window": {"title": "Station de pompage", "w": 720, "h": 430}, "items": [
    {"id": "titre", "kind": "label", "x": 30, "y": 22, "w": 340, "text": "Station de pompage", "size": 18},
    trait("conduite", 60, 134, 520, thick=10, color=FROID),
    {"id": "cuve", "kind": "tank", "var": "niveau", "x": 570, "y": 30, "w": 120, "h": 370, "label": "Cuve", "unit": "%", "digits": 0, "lid": "dome", "color": "blue", "design": "soft"},
]}
POSES = [("Pompe", 50, 97, {"marche": "pompe"}), ("Voie de mesure", 50, 204, {"mesure": "température", "alarme": "trop chaud"}),
         ("Voie de mesure", 290, 204, {"mesure": "pression", "alarme": "surpression"}),
         ("Vanne", 220, 79, {"ouverte": "vanne_1", "position": "pos_1"}), ("Vanne", 400, 79, {"ouverte": "vanne_2", "position": "pos_2"})]
# Une vanne qui change avec ses valeurs : son corps passe du rouge au vert, son volet tourne.
VANNE_QUI_TOURNE = {**a_soi("Vanne", "Ouverte ou fermée, et de combien", 260, 180, [("ouverte", "bool"), ("position", "f64")], [
    forme("gauche", "rect", 0, 66, 60, 48, **METAL), forme("droite", "rect", 200, 66, 60, 48, **METAL),
    forme("corps", "ellipse", 40, 0, 180, 180, fill="#ffffff", borderWidth=3, rules=[{"key": "fill", "var": "ouverte", "map": [[False, "red"], [True, "green"]]}]),
    forme("volet", "rect", 50, 78, 160, 24, angle=90, fill="#ffffff", radius=8, borderWidth=2, rules=[{"key": "angle", "var": "position", "map": [[0, 90], [100, 0]]}]),
    forme("axe", "ellipse", 121, 81, 18, 18, **METAL)]), "view": 17}


def station_de_pompage():
    """Le VI de cette capture : les variables de la station, sans rien qui les écrive."""
    return [], [], [var(f"v{k}", nom, sorte, "local") for k, (nom, sorte) in enumerate(
        [("pompe", "bool"), ("vanne_1", "bool"), ("pos_1", "f64"), ("vanne_2", "bool"), ("pos_2", "f64"), ("température", "f64"), ("trop chaud", "bool"),
         ("pression", "f64"), ("surpression", "bool"), ("niveau", "f64")], 1)]


def sans_cartouche(page):
    """Retire le cartouche d'un diagramme, quand il en couvrirait un coin. Par une règle de style, et non par son attribut
    `hidden` : le diagramme le remet à chaque fois qu'il se redessine (`updateChrome`), et un redessin venu entre le geste
    et la capture l'a fait reparaître une fois, sur celle du VI générique (après la 0.62)."""
    page.add_style_tag(content="#cartouche { display: none !important; }")


def png_d_un_bmp(bmp, png):
    """Recopie en PNG l'image qu'une fenêtre de bureau écrit d'elle-même : un BMP sans compression, que le PNG reprend ligne
    par ligne — rouge, vert, bleu, huit bits chacun."""
    image = Image(bmp)
    lignes = bytearray()
    for y in range(image.h):
        debut = image.debut + (y if image.haut_en_bas else image.h - 1 - y) * image.pas
        ligne, rvb = image.d[debut:debut + image.l * image.octets], bytearray(3 * image.l)
        for i, rang in enumerate(image.rangs):
            rvb[i::3] = ligne[rang::image.octets]
        lignes += b"\0" + rvb

    def bloc(nom, corps):
        return struct.pack(">I", len(corps)) + nom + corps + struct.pack(">I", zlib.crc32(nom + corps))
    with open(png, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", image.l, image.h, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(bytes(lignes), 9)) + bloc(b"IEND", b""))


with Server(workspace=workspace) as srv, sync_playwright() as p:
    browser = p.chromium.launch(executable_path=chromium_des_essais())
    page = browser.new_page(viewport=taille(1600, 960))
    page.goto(srv.url + "/")
    page.wait_for_selector(".node")
    show(page, "DemoSequence")
    page.wait_for_selector(".node.s-sequence")
    page.locator(".field.args").fill("--mode=complet")
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)

    # Échelle de 80 % : les cadres 2 et 3 tiennent dans la feuille.
    canvas = page.locator("#canvas").bounding_box()
    page.mouse.move(canvas["x"] + canvas["width"] / 2, canvas["y"] + canvas["height"] / 2)
    scale = page.locator('.cart-btn[title="Revenir à 100 %"]')
    for _ in range(60):
        if int(scale.inner_text().replace("%", "").strip()) >= 80:
            break
        page.mouse.wheel(0, -40)                       # la molette zoome autour du pointeur
        page.wait_for_timeout(40)
    # Le deuxième cadre contre le bord gauche de la feuille, la légende de la séquence en haut.
    band = page.locator('.node[data-id="n1"] .band-sep').first.bounding_box()
    top = page.locator('.node[data-id="n1"] > .frame').bounding_box()
    start = [canvas["x"] + canvas["width"] / 2, canvas["y"] + 30]
    page.mouse.move(*start)
    page.mouse.down(button="middle")
    page.mouse.move(start[0] + (canvas["x"] + 40 - band["x"]) / 2, start[1], steps=4)
    page.mouse.move(start[0] + canvas["x"] + 40 - band["x"], start[1] + canvas["y"] + 110 - top["y"], steps=4)
    page.mouse.up(button="middle")
    page.locator('.node[data-id="n7"] > .legend .nt-legend').first.click()      # la condition sur une chaîne : ses propriétés à droite
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "apercu.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # DemoCadence : la gestion d'erreur sur son cadre « Essayer », la boucle cadencée et ses bornes.
    page = browser.new_page(viewport=taille(1600, 900))
    page.goto(srv.url + "/")
    page.wait_for_selector(".node")
    show(page, "DemoCadence")
    page.wait_for_selector(".node.s-timed")
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)
    page.locator('.node[data-id="n2"] > .legend .nt-legend').first.click()      # la boucle cadencée : ses bornes à droite
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "cadence.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # Le panneau Workspace : DemoBoucles est le projet actif, déplié sur son VI principal et le
    # sous-VI qu'il appelle ; le menu d'un autre projet est ouvert. Un contexte neuf : l'arborescence
    # et les onglets ne gardent rien des captures précédentes.
    page = browser.new_context(viewport=taille(1280, 800)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".node")
    show(page, "DemoBoucles")
    page.wait_for_selector(".node.s-for")
    page.locator('.tree-row.project[data-project="DemoCadence"] .tree-name').click()      # replié : la liste reste courte
    page.locator('.tree-row.project[data-project="DemoCadence"]').click(button="right")
    page.wait_for_timeout(300)
    menu, etat = page.locator(".menu").bounding_box(), page.locator("#statusbar").bounding_box()
    assert menu["y"] + menu["height"] <= etat["y"], (menu, etat)          # tout le menu, jusqu'à « Supprimer »
    out = os.path.join(ROOT, "docs", "projets.png")
    page.screenshot(path=out, clip={"x": 0, "y": 0, "width": 760, "height": etat["y"]})
    print("capture écrite :", out)

    # Le menu de pose, sur un projet neuf où quelques blocs viennent d'être posés : ils figurent parmi
    # les « derniers posés ». La tuile « Numérique » est survolée, sa plaque ouverte, un bloc repéré.
    page = browser.new_context(viewport=taille(1280, 1130)).new_page()   # la plaque de Numérique y tient entière (0.39)
    page.goto(srv.url + "/")
    page.wait_for_selector(".node")
    page.locator("#btn-new-project").click()
    page.locator(".dialog input").fill("Essai")
    page.locator(".dialog button[type=submit]").click()
    # L'onglet actif s'appelle déjà « Main » (celui du projet d'avant) : on attend celui du nouveau projet, sans quoi, sur
    # un serveur lent, le premier bloc irait dans l'ancien.
    page.wait_for_selector('.tab.active[title="Essai / Main"]')
    page.wait_for_timeout(300)
    canvas = page.locator("#canvas").bounding_box()
    for label, x, y in (("Afficher", 560, 60), ("Boucle For", 80, 300), ("Additionner", 420, 60), ("Rampe", 250, 50)):
        page.locator("#palette-search").fill(label)
        page.locator(".pal-item", has_text=label).first.click()
        page.mouse.click(canvas["x"] + x, canvas["y"] + y)
        page.wait_for_timeout(150)
    page.locator("#palette-search").fill("")
    page.mouse.click(canvas["x"] + 60, canvas["y"] + 150, button="right")
    page.wait_for_selector(".pose")
    page.locator('.pose-tile[data-family="Numérique"]').hover()
    page.wait_for_selector(".pose-family:not([hidden])")
    page.locator('.pose-family .pose-item[title="Sinus"]').hover()
    page.wait_for_timeout(200)
    out = os.path.join(ROOT, "docs", "menu.png")
    # De sous la barre d'outils au bas de la fenêtre : la plaque, haute de 1079 pixels, y est calée.
    page.screenshot(path=out, clip={"x": 250, "y": 42 + HAUT, "width": 1010, "height": page.viewport_size["height"] - 42 - HAUT})
    print("capture écrite :", out)

    # Fils et structures. Trois fois la même scène : une valeur à gauche, une boucle For de trois tours
    # qui affiche son indice, une destination à droite, et une légende en commentaire.
    page = browser.new_context(viewport=taille(1440, 1200)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")              # le projet actif est celui de la capture précédente : sa feuille est vide
    new_project(page, "Traversee")

    def scene(y, n, value, last, name=None, constant="Constante numérique", last_y=62):
        place(page, constant, 40, y + 62)
        set_value(page, f"n{n}", value)
        place(page, "Boucle For", 190, y + 10)
        place(page, "Constante entière", 100, y + 14)
        set_value(page, f"n{n + 2}", "3")
        drag(page, spot(page, f"n{n + 2}", "out"), spot(page, f"n{n + 1}", "n", "outer"))
        place(page, "Afficher", 300, y + 95)
        drag(page, spot(page, f"n{n + 1}", "i", "inner"), center(pin(page, f"n{n + 3}", "x")))
        place(page, last, 560, y + last_y, name)
        return center(pin(page, f"n{n}", "out")), f"n{n + 4}"

    # Le fil tiré dans la boucle la traverse : deux tunnels.
    a, last = scene(40, 1, "2,5", "Sortie du VI", "après")
    pull(page, a, center(pin(page, last, "in")), via=[[a[0] + 260, a[1]]])
    drop(page)
    # Tiré autour, par le dessous, il passe derrière elle.
    a, last = scene(230, 6, "7", "Sortie du VI", "à côté")
    z = center(pin(page, last, "in"))
    pull(page, a, z, via=[[a[0] + 30, a[1] + 120], [z[0] - 30, z[1] + 120]])
    drop(page)
    # Le troisième n'est pas relâché : la capture montre ce que le geste annonce.
    a, last = scene(420, 11, "500", "Attendre (ms)", constant="Constante entière", last_y=42)
    for k, (y, text) in enumerate(((40, "Tiré dans la boucle : le fil la traverse, « après » attend sa fin"),
                                   (230, "Tiré autour : le fil passe derrière elle, estompé"),
                                   (420, "En cours : la boucle s'allume, les tunnels se montrent"))):
        place(page, "Commentaire", 440, y + 8)
        set_value(page, f"n{16 + k}", text)
    page.mouse.click(*at(page, 30, 590))               # plus rien de sélectionné
    pull(page, a, center(pin(page, last, "ms")), via=[[a[0] + 260, a[1]]])
    page.wait_for_timeout(200)
    canvas = page.locator("#canvas").bounding_box()
    out = os.path.join(ROOT, "docs", "traversee.png")
    page.screenshot(path=out, clip={"x": canvas["x"], "y": canvas["y"] + 20, "width": 840, "height": 590})
    drop(page)
    print("capture écrite :", out)

    # Nœud de code C++ : une variable mal orthographiée dans le texte, F5, et l'onglet Erreurs.
    page = browser.new_context(viewport=taille(1900, 900)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    show(page, "DemoCode")
    page.wait_for_selector(".node.k-code")
    page.locator('.node[data-id="n2"]').dblclick()
    text = page.locator("textarea.inline-edit.cpp")
    text.fill(text.input_value().replace("carres += ecart * ecart;", "carres += ecart * ecrat;"))
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out >> text=Échec de la compilation", timeout=60000)
    page.locator('button[data-tab="errors"]').click()
    page.locator("#pane-errors .diag.error").wait_for()
    page.mouse.click(*at(page, 600, 500))              # la feuille prend le clavier, rien n'est sélectionné
    page.keyboard.press("f")                           # tout le diagramme dans la feuille
    page.evaluate("document.activeElement.blur()")     # sans le liseré de la feuille qui a le clavier
    page.wait_for_timeout(300)
    canvas = page.locator("#canvas").bounding_box()
    out = os.path.join(ROOT, "docs", "code.png")
    # La feuille sous sa légende, puis la poignée du panneau du bas et le haut de l'onglet des erreurs : 130 pixels.
    page.screenshot(path=out, clip={"x": canvas["x"], "y": canvas["y"] + 60, "width": canvas["width"], "height": canvas["height"] - 60 + 130})
    print("capture écrite :", out)

    # La page « Types » de DemoClusters (0.38) : ses deux clusters, et fl_types.h dans l'onglet du code.
    page = browser.new_context(viewport=taille(1440, 900)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    page.locator('.tree-row.project[data-project="DemoClusters"] .tree-name').click()      # déplié
    page.locator('.tree-row.vi[data-project="DemoClusters"][data-vi="Verifier"]').first.click()
    page.locator('#tree .tree-row[data-project="DemoClusters"][data-page="types"]').click()
    page.locator("#page .type-card").first.wait_for()
    page.locator('button[data-tab="code"]').click()
    page.locator("#dock >> text=namespace flt").wait_for()
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "types.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # La page « Types » de DemoTrames (0.39) : ses deux énumérations, et fl_types.h dans l'onglet du code.
    page = browser.new_context(viewport=taille(1440, 1080)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    page.locator('.tree-row.project[data-project="DemoTrames"] .tree-name').click()        # déplié
    page.locator('.tree-row.vi[data-project="DemoTrames"][data-vi="Main"]').first.click()
    page.locator('#tree .tree-row[data-project="DemoTrames"][data-page="types"]').click()
    page.locator("#page .type-card.enum-card").first.wait_for()
    page.locator('button[data-tab="code"]').click()
    page.locator("#dock >> text=enum class").first.wait_for()
    # Le code, à partir du premier enum class : sans les lignes d'en-tête du fichier.
    page.evaluate("""() => {
        const lines = [...document.querySelectorAll('#dock *')].filter((e) => e.children.length === 0 && e.textContent.includes('Étape : où en est'));
        if (lines.length) lines[0].scrollIntoView({ block: 'start' });
    }""")
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "enumerations.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # Son diagramme, après exécution : la machine à états, ses constantes d'énumération, la trame d'octets.
    page = browser.new_context(viewport=taille(1800, 1240)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    page.locator('.tree-row.project[data-project="DemoTrames"] .tree-name').click()
    show(page, "DemoTrames")
    page.wait_for_selector('.node[data-id="C1"]')
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out >> text=Programme terminé", timeout=120000)
    page.mouse.click(*at(page, 40, 400))               # la feuille prend le clavier, rien n'est sélectionné
    page.keyboard.press("f")                           # tout le diagramme dans la feuille
    page.evaluate("document.activeElement.blur()")
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "trames.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # Le champ d'un champ (0.40) : le sous-VI Verifier de DemoClusters à 100 %, et le menu d'un champ montré par
    # « Désassembler », ouvert jusqu'au sous-cluster « limites ».
    page = browser.new_context(viewport=taille(1500, 900)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    page.locator('.tree-row.project[data-project="DemoClusters"] .tree-name').click()
    show(page, "DemoClusters", "Verifier")
    page.wait_for_selector('.node[data-id="u1"]')
    page.locator('.cart-btn[title="Revenir à 100 %"]').click()
    page.wait_for_timeout(300)
    pin(page, "u1", "f4.f1").click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Choisir le champ").hover()
    page.locator(".menu.sub > .menu-item.has-sub", has_text="limites").hover()
    page.locator(".menu.sub .menu.sub").wait_for()
    page.wait_for_timeout(300)
    canvas = page.locator("#canvas").bounding_box()
    out = os.path.join(ROOT, "docs", "champs.png")
    page.screenshot(path=out, clip={"x": canvas["x"], "y": canvas["y"] + 150, "width": canvas["width"], "height": 312})
    print("capture écrite :", out)

    # Les classes (0.41) : la page « Types » de DemoClasses, la carte de la classe Capteur en haut, fl_types.h dessous. Plus
    # large depuis la 0.43, pour la colonne « Getter et setter ».
    page = browser.new_context(viewport=taille(1700, 1080)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    page.locator('.tree-row.project[data-project="DemoClasses"] .tree-name').click()        # déplié
    page.locator('.tree-row.vi[data-project="DemoClasses"][data-vi="Main"]').first.click()
    page.locator('#tree .tree-row[data-project="DemoClasses"][data-page="types"]').click()
    page.locator("#page .type-card.class-card").first.wait_for()
    page.locator('button[data-tab="code"]').click()
    page.locator("#dock >> text=class Capteur : public flrt::Object").first.wait_for()
    page.evaluate("document.querySelector('#page .class-card').scrollIntoView({ block: 'start' })")
    page.evaluate("""() => {
        const lines = [...document.querySelectorAll('#dock *')].filter((e) => e.children.length === 0 && e.textContent.startsWith('// Capteur :'));
        if (lines.length) lines[0].scrollIntoView({ block: 'start' });
    }""")
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "classes.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # Son VI principal, après exécution : le diagramme et ce qu'affiche le programme. Le projet actif change par une
    # requête : F5 attend que la barre d'outils le montre.
    page = browser.new_context(viewport=taille(1600, 1000)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    page.locator('.tree-row.project[data-project="DemoClasses"] .tree-name').click()
    show(page, "DemoClasses")
    page.wait_for_function("document.querySelector('#sel-project').value === 'DemoClasses'")
    page.locator(".tab.active", has_text="DemoClasses").wait_for()
    page.wait_for_selector('.node[data-id="d1"]')
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out >> text=Programme terminé", timeout=120000)
    page.mouse.click(*at(page, 40, 600))               # la feuille prend le clavier, rien n'est sélectionné
    page.keyboard.press("f")                           # tout le diagramme dans la feuille
    page.evaluate("document.activeElement.blur()")
    page.wait_for_timeout(300)
    canvas = page.locator("#canvas").bounding_box()
    out = os.path.join(ROOT, "docs", "objets.png")
    page.screenshot(path=out, clip={"x": canvas["x"], "y": canvas["y"] + 140, "width": canvas["width"], "height": 750})
    print("capture écrite :", out)

    # La méthode « mesurer », à 100 %, et sa fiche.
    page.locator('.tree-row.member-row[data-vi="Capteur:mesurer"]').click()
    page.locator(".tab.active", has_text="mesurer").wait_for()
    page.wait_for_selector('.node[data-id="s1"]')
    page.locator('.cart-btn[title="Revenir à 100 %"]').click()
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "membre.png")
    page.screenshot(path=out, clip={"x": canvas["x"], "y": canvas["y"] - 30, "width": 1600 - canvas["x"], "height": 590})
    print("capture écrite :", out)

    # « Propriétés » (0.42) : le VI principal de DemoClasses à 100 %, glissé vers la gauche (bouton du milieu, sur un
    # endroit libre) pour que le menu tienne entre le nœud et la fiche ; le nœud u1 sélectionné, et le menu de sa ligne
    # « gain », lue par le getter « lire_gain » : « Choisir l'attribut » ouvert, « Changer en écriture » grisé.
    page = browser.new_context(viewport=taille(1600, 1000)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoClasses")                        # le projet actif est déjà déplié
    page.locator('.tree-row.vi[data-project="DemoClasses"][data-vi="Main"]').first.click()
    page.wait_for_selector('.node[data-id="u1"]')
    page.locator('.cart-btn[title="Revenir à 100 %"]').click()
    page.wait_for_timeout(300)
    canvas = page.locator("#canvas").bounding_box()
    page.mouse.move(canvas["x"] + 450, canvas["y"] + 527)
    page.mouse.down(button="middle")
    page.mouse.move(canvas["x"] + 150, canvas["y"] + 567, steps=8)
    page.mouse.move(canvas["x"] - 50, canvas["y"] + 567, steps=8)
    page.mouse.up(button="middle")
    page.wait_for_timeout(200)
    page.locator('.node[data-id="u1"] .nt-title').click()
    page.locator("#inspector .insp-ref", has_text="u1").wait_for()
    pin(page, "u1", "f2").click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Choisir l'attribut").hover()
    page.locator(".menu.sub").wait_for()
    page.wait_for_timeout(300)
    noeud = page.locator('.node[data-id="u1"]').bounding_box()
    volet = page.locator("#right").bounding_box()
    x0 = max(canvas["x"], noeud["x"] - 330)
    out = os.path.join(ROOT, "docs", "proprietes.png")
    page.screenshot(path=out, clip={"x": x0, "y": volet["y"], "width": volet["x"] + volet["width"] - x0, "height": 592})     # au-dessus du cartouche
    print("capture écrite :", out)

    # L'héritage (0.44) : la page « Types » de DemoHeritage, la carte de la classe Voltmètre en haut (« Hérite de »,
    # « Implémente », ce qu'elle hérite, les colonnes « Portée » et « Virtuelle »), et fl_types.h dessous, sur sa classe C++.
    page = browser.new_context(viewport=taille(1700, 1080)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    page.locator('.tree-row.project[data-project="DemoHeritage"] .tree-name').click()        # déplié
    page.locator('#tree .tree-row[data-project="DemoHeritage"][data-page="types"]').click()
    page.locator('#page .type-card[data-type="t3"] [data-key="t-inherited-methods-t3"]').wait_for()
    page.locator('button[data-tab="code"]').click()
    page.locator("#dock >> text=class Voltmetre : public Instrument, public Etalonnable").first.wait_for()
    page.evaluate("document.querySelector('#page .type-card[data-type=\"t3\"]').scrollIntoView({ block: 'start' })")
    page.evaluate("""() => {
        const lines = [...document.querySelectorAll('#dock *')].filter((e) => e.children.length === 0 && e.textContent.startsWith('// Voltmètre :'));
        if (lines.length) lines[0].scrollIntoView({ block: 'start' });
    }""")
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "heritage.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # L'aide (0.44) : le « ? » de la page ouvre la fenêtre d'aide à son sujet ; on passe à « Héritage et interfaces ».
    page.locator("#page .page-title-line .help-q").click()
    page.locator('.help-window .help-topic[data-topic="heritage"]').click()
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "aide.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # La surcharge (0.45) : DemoSurcharge exécuté, l'arbre sur ses lignes, l'appel de « Moyenne (2) » et sa fiche.
    page = browser.new_context(viewport=taille(1700, 1080)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoSurcharge")
    show(page, "DemoSurcharge")
    page.wait_for_function("document.querySelector('#sel-project').value === 'DemoSurcharge'")   # F5 exécute le projet actif
    page.locator(".tab.active", has_text="DemoSurcharge").wait_for()
    page.locator('.node[data-id="s2"]').wait_for()
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)
    page.evaluate("document.querySelector('.tree-row.class-row[data-project=\"DemoSurcharge\"][data-cls=\"Journal\"]').scrollIntoView({ block: 'start' })")
    page.locator('.node[data-id="s2"]').click()
    page.locator('#inspector [data-key="subvi-overload"]').wait_for()
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "surcharge.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # Les opérateurs (0.46) : DemoOperateurs exécuté, l'arbre sur sa classe, « Additionner » sur deux vecteurs et sa fiche.
    page = browser.new_context(viewport=taille(1700, 1080)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoOperateurs")
    show(page, "DemoOperateurs")
    page.wait_for_function("document.querySelector('#sel-project').value === 'DemoOperateurs'")   # F5 exécute le projet actif
    page.locator(".tab.active", has_text="DemoOperateurs").wait_for()
    page.locator('.node[data-id="a1"]').wait_for()
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)
    page.evaluate("document.querySelector('.tree-row.class-row[data-project=\"DemoOperateurs\"][data-cls=\"Vecteur\"]').scrollIntoView({ block: 'start' })")
    page.locator('.node[data-id="a1"]').click()
    page.locator('#inspector [data-key="block-operator"]').wait_for()
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "operateurs.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # Les membres de classe (0.47) : DemoStatiques exécuté, l'arbre sur ses classes, « Propriétés de la classe » et sa fiche.
    page = browser.new_context(viewport=taille(1700, 1080)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoStatiques")
    show(page, "DemoStatiques")
    page.wait_for_function("document.querySelector('#sel-project').value === 'DemoStatiques'")   # F5 exécute le projet actif
    page.locator(".tab.active", has_text="DemoStatiques").wait_for()
    page.locator('.node[data-id="p1"]').wait_for()
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)
    page.evaluate("document.querySelector('.tree-row.class-row[data-project=\"DemoStatiques\"][data-cls=\"Convertisseur\"]').scrollIntoView({ block: 'start' })")
    page.locator('.node[data-id="p1"]').click()
    page.locator('#inspector [data-key="objprop-on"]').wait_for()
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "statiques.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # La famille Système (0.48) : DemoSysteme exécuté, le haut de son diagramme à 100 %, la plaque de la famille ouverte.
    page = browser.new_context(viewport=taille(1600, 1000)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoSysteme")
    show(page, "DemoSysteme")
    page.wait_for_function("document.querySelector('#sel-project').value === 'DemoSysteme'")   # F5 exécute le projet actif
    page.locator(".tab.active", has_text="DemoSysteme").wait_for()
    page.locator('.node[data-id="p1"]').wait_for()
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)
    page.locator(".cart-btn.wide", has_text="Ajuster").click()
    page.wait_for_timeout(300)
    k = float(page.locator(".cart-cell.zoom .cart-btn.wide").first.inner_text().replace("%", "").strip()) / 100
    box = page.locator("#canvas").bounding_box()
    page.mouse.move(box["x"] + 0.205 * box["width"], box["y"] + 0.1 * box["height"])
    page.mouse.wheel(0, -math.log(0.85 / k) / 0.0016)   # à 85 %, autour de « Ce PC »
    page.wait_for_timeout(400)
    page.mouse.click(box["x"] + 0.9 * box["width"], box["y"] + 0.12 * box["height"], button="right")
    page.locator('.pose-tile[data-family="Système"]').hover()
    page.locator(".pose-family .pose-fam-name", has_text="Système").wait_for()
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "systeme.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # Les bibliothèques (0.49) : la page de « crt » de DemoDll, la fin de son en-tête, ses fonctions, les réglages de
    # « strncpy » dépliés ; dans l'arbre, ses bibliothèques et leurs fonctions.
    page = browser.new_context(viewport=taille(1600, 1000)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoDll")
    show(page, "DemoDll")
    page.wait_for_function("document.querySelector('#sel-project').value === 'DemoDll'")
    page.locator('.tree-row.library-row[data-library="crt"]').click()
    page.locator(".lib-page").wait_for()
    page.locator('[data-key="lp-fold-strncpy"]').click()
    page.locator('.lib-fn[data-fn="strncpy"] .lib-params').wait_for()
    page.evaluate("""() => {
      const fn = document.querySelector('.lib-fn[data-fn="strlen"]');
      const scroller = document.getElementById('page');
      scroller.scrollTop += fn.getBoundingClientRect().top - scroller.getBoundingClientRect().top - 190;
    }""")
    page.evaluate("""() => {
      const row = document.querySelector('.tree-row.project[data-project="DemoDll"]');
      let sc = row.parentElement;
      while (sc && sc.scrollHeight <= sc.clientHeight) sc = sc.parentElement;
      if (sc) sc.scrollTop += row.getBoundingClientRect().top - sc.getBoundingClientRect().top;
    }""")
    page.wait_for_timeout(400)
    out = os.path.join(ROOT, "docs", "bibliotheques.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # L'image (0.50) : le diagramme du sous-VI « Mire » de DemoImage, à 70 % ; la boucle et son registre d'image.
    page = browser.new_context(viewport=taille(1920, 1080)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoImage")
    show(page, "DemoImage", "Mire")
    page.locator(".tab.active", has_text="Mire").wait_for()
    page.locator('.node[data-id="lp"]').wait_for()
    page.locator(".cart-btn.wide", has_text="Ajuster").click()
    page.wait_for_timeout(300)
    k = float(page.locator(".cart-cell.zoom .cart-btn.wide").first.inner_text().replace("%", "").strip()) / 100

    def drawn():
        """Le rectangle de tout ce qui est dessiné sur la feuille : [gauche, haut, droite, bas]."""
        return page.evaluate("""() => {
          const r = [...document.querySelectorAll('#canvas .node')].map((e) => e.getBoundingClientRect()).filter((b) => b.width);
          return [Math.min(...r.map((b) => b.left)), Math.min(...r.map((b) => b.top)), Math.max(...r.map((b) => b.right)), Math.max(...r.map((b) => b.bottom))];
        }""")

    x0, y0, x1, y1 = drawn()
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2)
    page.mouse.wheel(0, -math.log(0.7 / k) / 0.0016)   # à 70 %, autour du diagramme
    page.wait_for_timeout(400)
    x0, y0, x1, y1 = drawn()
    box = page.locator("#canvas").bounding_box()
    left, top = max(box["x"], x0 - 24), max(box["y"], y0 - 24)
    clip = {"x": left, "y": top, "width": min(box["x"] + box["width"], x1 + 24) - left, "height": min(box["y"] + box["height"], y1 + 24) - top}
    out = os.path.join(ROOT, "docs", "image.png")
    page.screenshot(path=out, clip=clip)
    print("capture écrite :", out)

    # La vidéo (0.51) : le VI principal de DemoVideo, à 65 % ; le film écrit, rouvert, comparé image à image.
    page = browser.new_context(viewport=taille(1920, 1080)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoVideo")
    show(page, "DemoVideo", "Main")
    # La page rouvre d'abord le VI montré avant (celui de DemoImage, qui a aussi un « l2 ») : attendre l'onglet du projet (0.56).
    page.locator(".tab.active", has_text="DemoVideo").wait_for()
    page.locator('.node[data-id="l2"]').wait_for()
    page.locator(".cart-btn.wide", has_text="Ajuster").click()
    page.wait_for_timeout(300)
    k = float(page.locator(".cart-cell.zoom .cart-btn.wide").first.inner_text().replace("%", "").strip()) / 100

    def haut():
        """Le rectangle du film, de son nom à la moyenne des écarts : [gauche, haut, droite, bas]."""
        return page.evaluate("""() => {
          const ids = ['s2', 'f1', 'k1', 'k2', 'f2', 'k3', 'l1', 'f3', 'r1', 'r2', 'r3', 'o1', 'k4', 'r4', 'k5', 'r5', 'l2', 'r6', 'o2'];
          const r = ids.map((id) => document.querySelector(`#canvas .node[data-id="${id}"]`).getBoundingClientRect()).filter((b) => b.width);
          return [Math.min(...r.map((b) => b.left)), Math.min(...r.map((b) => b.top)), Math.max(...r.map((b) => b.right)), Math.max(...r.map((b) => b.bottom))];
        }""")

    x0, y0, x1, y1 = haut()
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2)
    page.mouse.wheel(0, -math.log(0.65 / k) / 0.0016)   # à 65 %, autour du film
    page.wait_for_timeout(400)
    # Le film au milieu de la feuille, pour qu'il y tienne tout entier : la feuille tirée du bouton du milieu.
    x0, y0, x1, y1 = haut()
    box = page.locator("#canvas").bounding_box()
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(cx, cy)
    page.mouse.down(button="middle")
    page.mouse.move(cx + cx - (x0 + x1) / 2, cy + cy - (y0 + y1) / 2, steps=8)
    page.mouse.up(button="middle")
    page.wait_for_timeout(400)
    sans_cartouche(page)   # le cartouche du VI couvrirait la moyenne
    x0, y0, x1, y1 = haut()
    box = page.locator("#canvas").bounding_box()
    left, top = max(box["x"], x0 - 24), max(box["y"], y0 - 24)
    clip = {"x": left, "y": top, "width": min(box["x"] + box["width"], x1 + 24) - left, "height": min(box["y"] + box["height"], y1 + 24) - top}
    out = os.path.join(ROOT, "docs", "video.png")
    page.screenshot(path=out, clip=clip)
    print("capture écrite :", out)

    # Le son (0.52) : le VI principal de DemoSon, à 62 %, tout entier.
    page = browser.new_context(viewport=taille(2600, 1500)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoSon")
    show(page, "DemoSon", "Main")
    page.locator(".tab.active", has_text="DemoSon").wait_for()
    page.locator('.node[data-id="tr1"]').wait_for()
    page.locator(".cart-btn.wide", has_text="Ajuster").click()
    page.wait_for_timeout(300)
    k = float(page.locator(".cart-cell.zoom .cart-btn.wide").first.inner_text().replace("%", "").strip()) / 100
    x0, y0, x1, y1 = drawn()
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2)
    page.mouse.wheel(0, -math.log(0.62 / k) / 0.0016)   # à 62 %, autour du diagramme
    page.wait_for_timeout(400)
    sans_cartouche(page)   # le cartouche du VI couvrirait la gestion d'erreur
    x0, y0, x1, y1 = drawn()
    box = page.locator("#canvas").bounding_box()
    left, top = max(box["x"], x0 - 24), max(box["y"], y0 - 24)
    clip = {"x": left, "y": top, "width": min(box["x"] + box["width"], x1 + 24) - left, "height": min(box["y"] + box["height"], y1 + 24) - top}
    out = os.path.join(ROOT, "docs", "son.png")
    page.screenshot(path=out, clip=clip)
    print("capture écrite :", out)

    # Le Wi-Fi (0.53) : le VI principal de DemoWifi, à 60 %, tout entier.
    page = browser.new_context(viewport=taille(2600, 1800)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoWifi")
    show(page, "DemoWifi", "Main")
    page.locator(".tab.active", has_text="DemoWifi").wait_for()
    page.locator('.node[data-id="tr1"]').wait_for()
    page.locator(".cart-btn.wide", has_text="Ajuster").click()
    page.wait_for_timeout(300)
    k = float(page.locator(".cart-cell.zoom .cart-btn.wide").first.inner_text().replace("%", "").strip()) / 100
    x0, y0, x1, y1 = drawn()
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2)
    page.mouse.wheel(0, -math.log(0.6 / k) / 0.0016)   # à 60 %, autour du diagramme
    page.wait_for_timeout(400)
    sans_cartouche(page)
    x0, y0, x1, y1 = drawn()
    box = page.locator("#canvas").bounding_box()
    left, top = max(box["x"], x0 - 24), max(box["y"], y0 - 24)
    clip = {"x": left, "y": top, "width": min(box["x"] + box["width"], x1 + 24) - left, "height": min(box["y"] + box["height"], y1 + 24) - top}
    out = os.path.join(ROOT, "docs", "wifi.png")
    page.screenshot(path=out, clip=clip)
    print("capture écrite :", out)

    # Le Bluetooth (0.54) : le VI principal de DemoBluetooth, à 60 %, tout entier.
    page = browser.new_context(viewport=taille(2600, 1800)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoBluetooth")
    show(page, "DemoBluetooth", "Main")
    page.locator(".tab.active", has_text="DemoBluetooth").wait_for()
    page.locator('.node[data-id="tr1"]').wait_for()
    page.locator(".cart-btn.wide", has_text="Ajuster").click()
    page.wait_for_timeout(300)
    k = float(page.locator(".cart-cell.zoom .cart-btn.wide").first.inner_text().replace("%", "").strip()) / 100
    x0, y0, x1, y1 = drawn()
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2)
    page.mouse.wheel(0, -math.log(0.6 / k) / 0.0016)   # à 60 %, autour du diagramme
    page.wait_for_timeout(400)
    sans_cartouche(page)
    x0, y0, x1, y1 = drawn()
    box = page.locator("#canvas").bounding_box()
    left, top = max(box["x"], x0 - 24), max(box["y"], y0 - 24)
    clip = {"x": left, "y": top, "width": min(box["x"] + box["width"], x1 + 24) - left, "height": min(box["y"] + box["height"], y1 + 24) - top}
    out = os.path.join(ROOT, "docs", "bluetooth.png")
    page.screenshot(path=out, clip=clip)
    print("capture écrite :", out)

    # Le VI générique (0.55) : DemoGenerique exécuté, son VI « Verifier » ouvert, et sa fiche, avec son modèle de fonction et ses
    # instances.
    page = browser.new_context(viewport=taille(1700, 1080)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoGenerique")
    show(page, "DemoGenerique")
    page.wait_for_function("document.querySelector('#sel-project').value === 'DemoGenerique'")   # F5 exécute le projet actif
    page.locator(".tab.active", has_text="DemoGenerique").wait_for()
    page.locator('.node[data-id="s3"]').wait_for()
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)
    page.locator('.tree-row.vi[data-project="DemoGenerique"][data-vi="Verifier"]').first.click()
    page.locator(".tab.active", has_text="Verifier").wait_for()
    page.locator('.node[data-id="k1"]').wait_for()
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + box["width"] - 60, box["y"] + 40)      # la feuille vide : la fiche du VI
    page.locator("#inspector", has_text="T = int32_t").wait_for()            # ses deux instances
    sans_cartouche(page)      # le cartouche couvrirait le coin de la condition
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "generique.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # Les dictionnaires (0.56) : le VI principal de DemoDictionnaire, à 70 %, tout entier.
    page = browser.new_context(viewport=taille(2600, 1800)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoDictionnaire")
    show(page, "DemoDictionnaire", "Main")
    page.locator(".tab.active", has_text="DemoDictionnaire").wait_for()
    page.locator('.node[data-id="js"]').wait_for()
    page.locator(".wire.t-dict").first.wait_for(state="attached")    # la vérification a typé les fils (un fil droit compte pour caché)
    page.locator(".cart-btn.wide", has_text="Ajuster").click()
    page.wait_for_timeout(300)
    k = float(page.locator(".cart-cell.zoom .cart-btn.wide").first.inner_text().replace("%", "").strip()) / 100
    x0, y0, x1, y1 = drawn()
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2)
    page.mouse.wheel(0, -math.log(0.7 / k) / 0.0016)   # à 70 %, autour du diagramme
    page.wait_for_timeout(400)
    sans_cartouche(page)
    x0, y0, x1, y1 = drawn()
    box = page.locator("#canvas").bounding_box()
    left, top = max(box["x"], x0 - 24), max(box["y"], y0 - 24)
    clip = {"x": left, "y": top, "width": min(box["x"] + box["width"], x1 + 24) - left, "height": min(box["y"] + box["height"], y1 + 24) - top}
    out = os.path.join(ROOT, "docs", "dictionnaires.png")
    page.screenshot(path=out, clip=clip)
    print("capture écrite :", out)

    # La structure de spécialisation (0.57) : DemoSpecialisation exécuté, « Formater » ouvert, la structure sur son cadre
    # « flottant », et sa fiche.
    page = browser.new_context(viewport=taille(1600, 1000)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoSpecialisation")
    show(page, "DemoSpecialisation")
    page.wait_for_function("document.querySelector('#sel-project').value === 'DemoSpecialisation'")   # F5 exécute le projet actif
    page.locator(".tab.active", has_text="DemoSpecialisation").wait_for()
    page.locator('.node[data-id="s4"]').wait_for()
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)
    page.locator('.tree-row.vi[data-project="DemoSpecialisation"][data-vi="Formater"]').first.click()
    page.locator(".tab.active", has_text="Formater").wait_for()
    sp = page.locator('.node[data-id="sp"]')
    sp.locator(".state-chip.types").wait_for()                       # la vérification a donné le cadre de chaque appel
    sp.locator(".frame-switch text").click()                         # le cadre « flottant »
    sp.locator(".state-chip.types", has_text="T = DBL").wait_for()
    sp.locator(".legend > text.nt-legend").first.click()             # la structure : sa fiche
    page.locator('#inspector [data-key="specialize-users"]').wait_for()
    sans_cartouche(page)
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "specialisation.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # La connexion BLE (0.58) : le VI principal de DemoGatt, à 70 %, tout entier.
    page = browser.new_context(viewport=taille(2600, 1800)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoGatt")
    show(page, "DemoGatt", "Main")
    page.locator(".tab.active", has_text="DemoGatt").wait_for()
    page.locator('.node[data-id="tr1"]').wait_for()
    page.locator(".wire.t-ble").first.wait_for(state="attached")     # la vérification a typé les fils
    page.locator(".cart-btn.wide", has_text="Ajuster").click()
    page.wait_for_timeout(300)
    k = float(page.locator(".cart-cell.zoom .cart-btn.wide").first.inner_text().replace("%", "").strip()) / 100
    x0, y0, x1, y1 = drawn()
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2)
    page.mouse.wheel(0, -math.log(0.7 / k) / 0.0016)   # à 70 %, autour du diagramme
    page.wait_for_timeout(400)
    sans_cartouche(page)
    x0, y0, x1, y1 = drawn()
    box = page.locator("#canvas").bounding_box()
    left, top = max(box["x"], x0 - 24), max(box["y"], y0 - 24)
    clip = {"x": left, "y": top, "width": min(box["x"] + box["width"], x1 + 24) - left, "height": min(box["y"] + box["height"], y1 + 24) - top}
    out = os.path.join(ROOT, "docs", "gatt.png")
    page.screenshot(path=out, clip=clip)
    print("capture écrite :", out)

    # La face-avant (0.59) : « Banc », de DemoFaceAvant, pendant qu'il tourne, puis en mode « Modifier ».
    page = browser.new_context(viewport=taille(1440, 820)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoFaceAvant")
    show(page, "DemoFaceAvant", "Banc")
    page.locator(".tab.active", has_text="Banc").wait_for()
    page.keyboard.press("Control+e")
    page.locator("#face .face-item").first.wait_for()
    page.locator("#face-run").click()
    page.locator("#face-state", has_text="En cours").wait_for(timeout=120000)
    element = lambda vid: page.locator(f'.face-item[data-key="v:{vid}"]')     # noqa: E731
    element("v2").locator("input[type=range]").fill("9.4")
    element("v3").locator("select").select_option(label="mV")
    for n in (1, 2, 3, 4):
        page.wait_for_timeout(350)
        element("v4").locator(".fe-key").click()
        page.locator(f'.face-item[data-key="v:v9"] .fe-row >> nth={n - 1}').wait_for()
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "face-avant.png")
    page.screenshot(path=out)
    print("capture écrite :", out)
    element("v5").locator(".fe-key").click()
    page.locator("#face-state", has_text="Terminé").wait_for(timeout=30000)
    page.locator("#face-edit").click()
    box = element("v4").bounding_box()
    page.mouse.click(box["x"] + 4, box["y"] + 4)                               # « Relever », choisi : sa fiche et son action mécanique
    page.locator('#inspector [data-key="fa-action"]').wait_for()
    page.wait_for_timeout(200)
    out = os.path.join(ROOT, "docs", "face-avant-fiche.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # Les graphes (0.60) : « Oscilloscope », de DemoGraphes, pendant qu'il tourne ; puis « Main » et « Constellation », exécutés.
    page = browser.new_context(viewport=taille(1440, 820)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoGraphes")
    element = lambda vid: page.locator(f'.face-item[data-key="v:{vid}"]')     # noqa: E731
    points = lambda vid, n: page.wait_for_function(                            # noqa: E731
        "([v, n]) => Number(document.querySelector(`.face-item[data-key=\"v:${v}\"] .fg`)?.dataset.points) >= n", arg=[vid, n], timeout=60000)

    def face_de(vi, premier=False):
        if premier:
            show(page, "DemoGraphes", vi)
        else:
            page.locator(f'.tree-row.vi[data-project="DemoGraphes"][data-vi="{vi}"]').first.click()
        page.locator(".tab.active", has_text=vi).wait_for()
        page.keyboard.press("Control+e")
        page.locator("#face .face-item").first.wait_for()
        page.locator("#face-run").click()

    face_de("Oscilloscope", premier=True)
    page.locator("#face-state", has_text="En cours").wait_for(timeout=120000)
    points("v6", 2 * 45)                                                       # quarante-cinq tours à 1 V
    element("v2").locator("input[type=range]").fill("1.8")
    points("v6", 2 * 80)                                                       # puis trente-cinq à 1,8 V
    page.wait_for_timeout(150)
    out = os.path.join(ROOT, "docs", "graphes.png")
    page.screenshot(path=out)
    print("capture écrite :", out)
    element("v4").locator(".fe-key").click()
    page.locator("#face-state", has_text="Terminé").wait_for(timeout=30000)

    # La page seule, sans les volets ni le panneau du bas : la barre de la face-avant, et ce que la feuille montre.
    page_seule = page.locator("#face").bounding_box()
    face_de("Main")
    page.locator("#face-state", has_text="Terminé").wait_for(timeout=120000)
    points("v4", 251)
    page.wait_for_timeout(200)
    box = element("v4").locator(".fg-plot").bounding_box()
    cadre = [float(x) for x in element("v4").locator(".fg").get_attribute("data-plot").split(",")]
    page.mouse.move(box["x"] + cadre[0] + cadre[2] * 120 / 500, box["y"] + cadre[1] + cadre[3] * 0.45)     # la raie, à 120 Hz
    element("v4").locator(".fg-tip").wait_for()
    out = os.path.join(ROOT, "docs", "graphes-signal.png")
    page.screenshot(path=out, clip=page_seule)
    print("capture écrite :", out)

    face_de("Constellation")
    page.locator("#face-state", has_text="Terminé").wait_for(timeout=120000)
    points("v3", 400)
    page.mouse.move(300, 600 + HAUT)
    page.wait_for_timeout(200)
    out = os.path.join(ROOT, "docs", "graphes-xy.png")
    page.screenshot(path=out, clip={**page_seule, "height": 450})
    print("capture écrite :", out)

    # L'IHM du programme (0.61) : la face-avant du VI principal de DemoIHM, son cadre et sa fiche ; puis la fenêtre du programme.
    page = browser.new_context(viewport=taille(1440, 960)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    unfold(page, "DemoIHM")
    show(page, "DemoIHM", "Main")
    page.locator(".tab.active", has_text="DemoIHM").wait_for()             # pas le « Main » d'un autre projet, encore affiché
    page.wait_for_timeout(250)
    page.keyboard.press("Control+e")
    page.locator("#face .face-item").first.wait_for()
    page.locator("#face-edit").click()
    page.locator("#face-zone .face-zone-grip").first.wait_for()
    page.locator('#inspector [data-key="ihm-stop"]').wait_for()
    page.wait_for_timeout(200)
    out = os.path.join(ROOT, "docs", "ihm.png")
    page.screenshot(path=out)
    print("capture écrite :", out)
    # Le programme, compilé par l'outil, lancé sans fenêtre : il dit son adresse, et sa page s'ouvre ici, à la taille de sa zone.
    code, res = srv.post("/api/build", {"project": "DemoIHM", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoIHM", "build", "bin", "DemoIHM" + (".exe" if os.name == "nt" else ""))], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 790, "height": 420}).new_page()
        fenetre.goto(adresse)
        fenetre.locator(".prog-dialog input").wait_for()
        fenetre.locator(".prog-dialog input").fill("Zoé")
        fenetre.wait_for_timeout(150)
        out = os.path.join(ROOT, "docs", "ihm-boite.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.keyboard.press("Enter")
        element = lambda vid: fenetre.locator(f'.face-item[data-key="v:{vid}"]')     # noqa: E731
        fenetre.wait_for_function("Number(document.querySelector('.face-item[data-key=\"v:v9\"] .fg')?.dataset.points) >= 30", timeout=60000)
        for n in (1, 2, 3):
            element("v3").locator(".fe-key").click()
            fenetre.locator(f'.face-item[data-key="v:v7"] .fe-row >> nth={n - 1}').wait_for()
            fenetre.wait_for_timeout(250)
        fenetre.mouse.move(700, 410)
        fenetre.wait_for_timeout(150)
        out = os.path.join(ROOT, "docs", "ihm-fenetre.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        # La fenêtre agrandie (0.62) : la zone de DemoIHM se met à l'échelle, ici 1,6 ; le graphe se retrace à sa nouvelle taille.
        fenetre.set_viewport_size({"width": 1264, "height": 672})
        fenetre.locator('#ihm-zone[data-scale="1.6"]').wait_for()
        fenetre.wait_for_function("(() => { const c = document.querySelector('.face-item[data-key=\"v:v9\"] canvas.fg-base'); return c && c.width === Math.round(c.clientWidth * 1.6 * devicePixelRatio); })()")
        fenetre.mouse.move(1120, 660)
        fenetre.wait_for_timeout(250)
        out = os.path.join(ROOT, "docs", "ihm-echelle.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.set_viewport_size({"width": 790, "height": 420})
        fenetre.locator('#ihm-zone[data-scale="1"]').wait_for()
        element("v4").locator(".fe-key").click()                                     # « Arrêter » : le message de fin, puis la fenêtre se ferme
        fenetre.locator(".prog-dialog .prog-text", has_text="Essai terminé").wait_for()
        fenetre.keyboard.press("Enter")
        fenetre.close(run_before_unload=True)
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
    # La vue web (après la 0.62) : la fenêtre du programme DemoVueWeb, dont l'IHM est une page écrite à la main. Deux pixels par
    # point : la courbe est tracée dans un canevas, qui suit la finesse de l'écran.
    code, res = srv.post("/api/build", {"project": "DemoVueWeb", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoVueWeb", "build", "bin", "DemoVueWeb" + (".exe" if os.name == "nt" else ""))], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 820, "height": 500}, device_scale_factor=2).new_page()
        fenetre.goto(adresse)
        fenetre.locator("dialog.filaire-boite input").fill("Zoé")
        fenetre.keyboard.press("Enter")
        fenetre.locator("#operateur", has_text="Zoé").wait_for()
        fenetre.wait_for_function("filaire.get('tours') >= 30", timeout=60000)
        fenetre.locator("#consigne").fill("6.5")                                     # une marche, que la courbe suit
        fenetre.locator("#consigne-lue", has_text="6,50 V").wait_for()
        for n in (1, 2, 3):
            fenetre.wait_for_function(f"filaire.get('tours') >= {30 + 12 * n}", timeout=60000)
            fenetre.locator("#relever").click()
            fenetre.locator(f"#releves li >> nth={n - 1}").wait_for()
        fenetre.wait_for_function("filaire.get('tours') >= 80", timeout=60000)
        fenetre.mouse.move(810, 494)
        fenetre.wait_for_timeout(150)
        out = os.path.join(ROOT, "docs", "vue-web.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.locator("#arreter").click()                                          # le message de fin, puis la fenêtre se ferme
        fenetre.locator("dialog.filaire-boite p", has_text="Essai terminé").wait_for()
        fenetre.keyboard.press("Enter")
        fenetre.close(run_before_unload=True)
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
    # La fenêtre de bureau d'une vue (après la 0.62) : celle du programme DemoVueBureau, que le programme dessine lui-même, sans
    # navigateur — il n'y a donc pas de page à photographier. Le programme joue un scénario sur un écran qui n'existe pas (Xvfb,
    # tenu par openbox) et écrit lui-même l'image de sa fenêtre (FILAIRE_BUREAU_SCRIPT, « capture: »), recopiée ici en PNG. Deux
    # pixels par point (FILAIRE_BUREAU_ECHELLE), sur un écran assez grand pour une fenêtre de 1680 × 1100.
    if not (shutil.which("xvfb-run") and shutil.which("openbox") and SDL):
        print("capture sautée : docs/vue-bureau.png — il y faut xvfb, openbox et la SDL3 du poste (tools/construire-sdl.sh)")
    else:
        code, res = srv.post("/api/build", {"project": "DemoVueBureau", "run": False})
        assert code == 200 and res.get("job"), res
        job, _ = srv.wait_job(timeout=600)
        assert job["ok"], job
        dossier = "/tmp/filaire/bureau"
        os.makedirs(dossier, exist_ok=True)
        with open(os.path.join(dossier, "scenario.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join([
                "voir:#boite~Nom de l'opérateur", "voir:#clavier=boite/saisie", "taper:Zoé", "touche:Entrée", "voir:operateur=Zoé",
                "voir:tours~30", "clic:perturbation", "voir:perturbation=forte", "attendre:2500",          # la courbe s'élargit
                "clic:relever", "voir:releves~.", "attendre:700", "clic:relever", "attendre:700", "clic:relever", "attendre:500",
                "capture:" + os.path.join(dossier, "fenetre.bmp"),
                "clic:arreter", "voir:#boite~Essai terminé", "clic:boite/0"]) + "\n")                      # le message de fin, puis la fenêtre se ferme
        joue = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 2560x1600x24", "bash", "-c", 'openbox >/dev/null 2>&1 & sleep 0.7; "$@"', "_",
                               os.path.join(workspace, "DemoVueBureau", "build", "bin", "DemoVueBureau")], capture_output=True, text=True, timeout=180,
                              env=dict(os.environ, FILAIRE_BUREAU_SCRIPT="@" + os.path.join(dossier, "scenario.txt"), FILAIRE_BUREAU_ECHELLE="2"))
        assert joue.returncode == 0 and "scénario" not in joue.stderr, joue.stderr
        out = os.path.join(ROOT, "docs", "vue-bureau.png")
        png_d_un_bmp(os.path.join(dossier, "fenetre.bmp"), out)
        print("capture écrite :", out)
    # La vue dessinée (deuxième étape de la vue web, après la 0.62) : l'onglet « IHM » de DemoVueDessinee — la palette, la
    # fenêtre du programme sur le canevas, et la fiche de la glissière « consigne », choisie. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVueDessinee")
    editeur.locator('.tree-row.view[data-project="DemoVueDessinee"]').click()
    editeur.locator('.vd-sheet .vue-item[data-key="tours"]').wait_for()
    editeur.locator('.vd-sheet .vue-item[data-key="consigne"]').click(position={"x": 4, "y": 4})
    editeur.wait_for_function("document.querySelector('#inspector [data-key=\"vi-id\"]')?.value === 'consigne'")
    editeur.mouse.move(1650, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "vue-dessinee.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Les variables globales sur une IHM (après la 0.62) : l'onglet « IHM » de DemoGlobalesIHM, dont le VI principal n'a pas
    # une variable — la section « Variables globales » de la palette, la fenêtre du programme sur le canevas, et la fiche de la
    # glissière « consigne », liée à une globale et posée en commande. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoGlobalesIHM")
    editeur.locator('.tree-row.view[data-project="DemoGlobalesIHM"]').click()
    editeur.locator('.vd-sheet .vue-item[data-key="courbe"]').wait_for()
    editeur.locator('.vd-sheet .vue-item[data-key="consigne"]').click(position={"x": 4, "y": 4})
    editeur.wait_for_function("document.querySelector('#inspector [data-key=\"vi-id\"]')?.value === 'consigne'")
    editeur.mouse.move(1650, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "globales-ihm.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Les textes d'une vue (troisième étape de la vue web, après la 0.62) : le sous-onglet « Style » de DemoVueDessinee — sa
    # feuille de style, colorée, une règle de plus en cours d'écriture, et la liste ouverte sur les couleurs du thème. Le
    # texte n'est pas enregistré : le workspace des captures garde l'exemple tel quel. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVueDessinee")
    editeur.locator('.tree-row.view[data-project="DemoVueDessinee"]').click()
    editeur.locator('.vd-sheet .vue-item[data-key="tours"]').wait_for()
    editeur.locator('.vd-tabs .tb[data-pane="perso.css"]').click()
    zone = editeur.locator('.vd-code [data-key="vd-text"]')
    editeur.wait_for_function("document.querySelector('.vd-code [data-key=\"vd-text\"]')?.value.includes('#titre')")
    zone.fill(zone.input_value() + "\n/* Le graphe, sur le fond de la fenêtre. */\n#courbe { --plot-bg: var(--); }\n")
    zone.evaluate("(t) => { const at = t.value.lastIndexOf('--') + 2; t.focus(); t.setSelectionRange(at, at); }")
    editeur.keyboard.type("p")
    editeur.locator(".cf-complete").wait_for()
    editeur.mouse.move(1650, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "vue-style.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Le thème d'une vue : la même, réglée sur « Sombre » dans sa fiche — le canevas la montre sombre, dans l'éditeur resté
    # clair. Le canevas est dans un arbre à part de la page : son thème se lit sur la racine de cet arbre.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVueDessinee")
    editeur.locator('.tree-row.view[data-project="DemoVueDessinee"]').click()
    editeur.locator('.vd-sheet .vue-item[data-key="tours"]').wait_for()
    editeur.locator('#inspector [data-key="vw-theme"]').select_option("dark")
    editeur.wait_for_function("document.querySelector('.vd-page').shadowRoot.querySelector('.filaire-racine').dataset.theme === 'dark'")
    editeur.mouse.move(1650, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "vue-theme.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Les écrans d'une vue (après la 0.62) : l'onglet « IHM » de DemoVueEcrans — au-dessus de la fenêtre du canevas, les
    # onglets de ses trois écrans ; l'écran « Mesures » dessiné, avec ce qui est sur tous : le titre, la barre d'écrans, les
    # boutons « Précédent » et « Suivant », le bouton « Arrêter ». La palette est descendue à sa section « Écrans » ; la fiche
    # de la vue montre la sienne, et la variable de l'écran montré, sans qu'on la descende. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVueEcrans")
    editeur.locator('.tree-row.view[data-project="DemoVueEcrans"]').click()
    editeur.locator('.vd-screen[data-screen="mesures"]').click()
    editeur.locator('.vd-sheet .vue-item[data-key="courbe"]').wait_for()
    editeur.locator('.vd-side [data-key="sec-pal-screens"]').evaluate("""(n) => { for (let s = n.parentElement; s; s = s.parentElement) {
        if (s.scrollHeight > s.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(s).overflowY)) { s.scrollTop = s.scrollHeight; return; } } }""")
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "vue-ecrans.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Un panneau, des onglets (après la 0.62) : l'onglet « IHM » de DemoVueOnglets — dans la fenêtre du canevas, le panneau
    # « Réglages » et les onglets, qui dessinent « Mesures ». Un clic sur cet onglet choisit les onglets : leur fiche dit leur
    # liste, la place de leur barre et la variable de l'onglet montré. La palette est descendue jusqu'au bout : ses sections
    # « Conteneurs » et « Écrans ». Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVueOnglets")
    editeur.locator('.tree-row.view[data-project="DemoVueOnglets"]').click()
    editeur.locator('.vd-sheet .vue-item[data-key="courbe"]').wait_for()
    editeur.locator('.vd-sheet .vue-item[data-key="classeur"] .fd-tab[data-onglet="mesures"]').click()
    editeur.locator('#inspector [data-key="vi-pages-var"]').wait_for()
    editeur.locator('.vd-side [data-key="sec-pal-holders"]').evaluate("""(n) => { for (let s = n.parentElement; s; s = s.parentElement) {
        if (s.scrollHeight > s.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(s).overflowY)) { s.scrollTop = s.scrollHeight; return; } } }""")
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "vue-onglets.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Une barre de menus (après la 0.62) : l'onglet « IHM » de DemoVueMenus — en haut de la fenêtre du canevas, la barre
    # « menus » ; à gauche, debout, la barre « cote ». Un clic sur le titre « Compteur » choisit la barre et ce menu : le canevas
    # le déroule, et la fiche règle cette entrée. Sur le canevas, c'est la boîte de l'élément qui reçoit la souris : on clique
    # au milieu du titre, là où il est. La palette est amenée sur sa ligne « Barre de menus », sous « Décor ». Deux pixels
    # par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVueMenus")
    editeur.locator('.tree-row.view[data-project="DemoVueMenus"]').click()
    titre = editeur.locator('.vd-sheet .vue-item[data-key="menus"] .fd-menu-title', has_text="Compteur")
    titre.wait_for()
    ou = titre.bounding_box()
    editeur.mouse.click(ou["x"] + ou["width"] / 2, ou["y"] + ou["height"] / 2)
    editeur.wait_for_function("""() => document.querySelector('#inspector [data-key="vi-menu-at"]')?.value === '1'""")
    editeur.locator('.vd-side .vd-pal[data-kind="menu"]').evaluate("(n) => n.scrollIntoView({ block: 'center' })")
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "vue-menus.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Plusieurs fenêtres (après la 0.62) : l'onglet « IHM » de DemoVueFenetres. La planche montre la fenêtre du programme et ses
    # cinq autres ; un clic sur l'onglet « Réglages » la choisit, et la fiche descend jusqu'à son comportement. La palette est
    # amenée sur « Écrans et fenêtres ». La fenêtre de la capture est plus haute : toutes y tiennent. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 1100), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVueFenetres")
    editeur.locator('.tree-row.view[data-project="DemoVueFenetres"]').click()
    editeur.locator('.vd-strip .vd-popup[data-popup="reglages"]').click()
    editeur.locator('#inspector [data-key="vi-parent"]').wait_for()
    for dedans in ('.vd-side [data-key="sec-pal-screens"]', '#inspector [data-key="vi-top"]'):
        editeur.locator(dedans).evaluate("(n) => n.scrollIntoView({ block: 'end' })")
    editeur.mouse.move(900, 1090)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "vue-fenetres.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # La fenêtre de son programme : « Réglages » ouverte d'un bouton, « Seuil d'alarme » d'un bouton de « Réglages » ; la consigne au
    # plus haut, le diagramme ouvre « Alarme » dès que la température passe le seuil, et « Journal », une vraie fenêtre, qu'on
    # ne voit pas ici. Deux pixels par point.
    code, res = srv.post("/api/build", {"project": "DemoVueFenetres", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoVueFenetres", "build", "bin", "DemoVueFenetres" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 620, "height": 330}, device_scale_factor=2).new_page()
        fenetre.goto(adresse)
        fenetre.locator("#ouvre").get_by_role("button").click()
        fenetre.locator("#alarmer").get_by_role("button").click()
        fenetre.locator("#consigne input").focus()
        fenetre.keyboard.press("End")
        fenetre.locator("#alarme").wait_for(state="visible")
        fenetre.mouse.move(610, 320)
        fenetre.wait_for_timeout(600)
        out = os.path.join(ROOT, "docs", "fenetres.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.locator("#finit").get_by_role("button").click()
        fenetre.locator("#oui").get_by_role("button").click()                         # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
    # Les popups (après la 0.62) : la fenêtre du programme DemoPopups pendant qu'il tourne. Chaque bouton ouvre la sienne ; elles
    # sont photographiées l'une après l'autre, puis posées ensemble sur une page. Deux pixels par point.
    code, res = srv.post("/api/build", {"project": "DemoPopups", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoPopups", "build", "bin", "DemoPopups" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 720, "height": 480}, device_scale_factor=2).new_page()
        fenetre.goto(adresse)
        fenetre.add_style_tag(content="body, .prog-back { background: #aab0b8 !important; } #ihm-zone { opacity: 0; }")   # rien derrière elles
        boite, vues = fenetre.locator(".prog-dialog"), {}
        valide = boite.locator("button[type=submit]")

        def ouvre(texte, titre):
            fenetre.get_by_text(texte, exact=True).first.click()
            boite.locator("h3", has_text=titre).wait_for()

        def garde(nom, quoi):
            fenetre.mouse.move(2, 2)
            fenetre.wait_for_timeout(250)
            b = quoi.bounding_box()                                                   # avec son ombre
            vues[nom] = fenetre.screenshot(clip={"x": math.floor(b["x"]) - 9, "y": math.floor(b["y"]) - 9, "width": math.ceil(b["width"]) + 19, "height": math.ceil(b["height"]) + 19})

        ouvre("Démarrer…", "Avant de démarrer")
        boite.locator("input").nth(0).check()
        boite.locator("input").nth(2).check()
        garde("cocher", boite)
        boite.locator("input").nth(1).check()
        valide.click()
        garde("avis", fenetre.locator(".prog-notice", has_text="Étuve en marche"))
        ouvre("Programme…", "Programme")
        boite.get_by_text("Rampe de 5 °C par minute").click()
        garde("choix", boite)
        valide.click()
        ouvre("Consigne…", "Consigne")
        fenetre.keyboard.press("ArrowRight")
        fenetre.keyboard.press("ArrowRight")
        garde("nombre", boite)
        valide.click()
        ouvre("Opérateur…", "Opérateur")
        garde("saisie", boite)
        fenetre.keyboard.type("Zoé Martin")
        valide.click()
        ouvre("À propos…", "Étuve simulée")
        boite.locator("canvas").wait_for()
        garde("image", boite)
        valide.click()
        ouvre("Simuler une panne", "Surchauffe")
        garde("erreur", boite)
        valide.click()
        ouvre("Quitter…", "Quitter l'étuve ?")
        garde("question", boite)
        valide.click()                                                                # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
    planche = browser.new_context(viewport={"width": 940, "height": 700}, device_scale_factor=2).new_page()
    colonnes = "".join('<div>' + "".join(f'<img src="data:image/png;base64,{base64.b64encode(vues[nom]).decode()}">' for nom in noms) + "</div>"
                       for noms in (("cocher", "choix", "nombre", "avis"), ("image", "saisie", "erreur", "question")))
    planche.set_content('<style>body { margin: 0; } #tout { display: flex; width: max-content; padding: 9px; background: #aab0b8; }'
                        ' #tout > div { display: flex; flex-direction: column; align-items: flex-start; justify-content: space-between; } img { zoom: .5; }</style>'
                        f'<div id="tout">{colonnes}</div>')
    planche.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "popups.png")
    planche.locator("#tout").screenshot(path=out)
    print("capture écrite :", out)
    # La fiche d'une popup : le diagramme du même exemple, sa structure d'événements sur le cadre « démarrer », la popup à cocher
    # choisie — son titre, son texte, ses cases, sa nature par son logo, ce qu'il faut cocher. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoPopups")
    show(editeur, "DemoPopups")
    editeur.locator(".tab.active", has_text="DemoPopups").wait_for()
    editeur.locator('.node[data-id="a1"] .nt-title').click()
    editeur.locator('#inspector [data-key="popup-see"]').wait_for()
    editeur.locator(".cart-cell.good .cart-val", has_text="Exécutable").wait_for()    # l'analyse est revenue : la fiche ne bouge plus
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "popups-fiche.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Un tableur et un arbre (après la 0.62) : la fenêtre du programme DemoVueTableur pendant qu'il tourne. Un article choisi
    # dans le catalogue, « Ajouter au devis » en fait une ligne ; sa quantité, tapée dans sa case, est validée, et le montant
    # suit ; puis celle de la ligne d'avant est rouverte, pour qu'on voie une saisie. Deux pixels par point.
    code, res = srv.post("/api/build", {"project": "DemoVueTableur", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoVueTableur", "build", "bin", "DemoVueTableur" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 960, "height": 540}, device_scale_factor=2).new_page()
        fenetre.goto(adresse)
        fenetre.locator('#catalogue .fn-line[data-branch="Électricité/Relais"]').click()
        fenetre.locator("#ajouter").get_by_role("button").click()
        fenetre.locator('#devis .ft-row[data-r="2"] .ft-td[data-c="1"]').click()
        fenetre.keyboard.type("5")
        fenetre.keyboard.press("Enter")
        fenetre.locator('#montants .ft-td[data-c="1"]', has_text="32.00").wait_for()
        fenetre.locator('#devis .ft-row[data-r="1"] .ft-td[data-c="1"]').dblclick()
        fenetre.mouse.move(950, 534)
        fenetre.wait_for_timeout(300)
        out = os.path.join(ROOT, "docs", "tableur.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.keyboard.press("Escape")
        fenetre.locator("#arreter").get_by_role("button").click()                    # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
    # Une case, une branche (format 53 des VI, après la 0.62) : la fenêtre du programme DemoCases. La mesure de l'entraxe tapée et
    # validée, sa ligne est contrôlée une seconde fois, et la case choisie est celle du dessous ; puis « Carter » ouvert, dont les
    # cotes viennent d'être lues. Deux pixels par point.
    code, res = srv.post("/api/build", {"project": "DemoCases", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoCases", "build", "bin", "DemoCases" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 1000, "height": 340}, device_scale_factor=2).new_page()
        fenetre.goto(adresse)
        fenetre.locator('#releve .ft-row[data-r="1"] .ft-td[data-c="3"]').click()
        fenetre.keyboard.type("45.02")
        fenetre.keyboard.press("Enter")
        fenetre.locator('#verdicts .ft-row[data-r="1"] .ft-td[data-c="2"]', has_text="2").wait_for()
        fenetre.locator('#pieces .fn-line[data-branch="Carter"] .fn-mark').click()
        fenetre.locator('#pieces .fn-line[data-branch="Carter/Épaisseur"]').wait_for()
        fenetre.mouse.move(990, 334)
        fenetre.wait_for_timeout(300)
        out = os.path.join(ROOT, "docs", "cases.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.locator("#quitter").get_by_role("button").click()                    # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
    # Un élément reçu sur un fil (format 54 des VI, après la 0.62) : la fenêtre du programme DemoVoies. Cinq voies tournées au
    # clavier : trois à leur tension nominale, une au bout de son échelle, une qui en est loin. Deux pixels par point.
    code, res = srv.post("/api/build", {"project": "DemoVoies", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoVoies", "build", "bin", "DemoVoies" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 720, "height": 490}, device_scale_factor=2).new_page()
        fenetre.goto(adresse)
        for voie, touche, fois in ((1, "PageUp", 10), (2, "PageUp", 10), (6, "PageUp", 10), (7, "End", 1), (5, "PageUp", 14)):
            fenetre.locator(f'.face-item[data-key="v:v{voie}"] [tabindex]').first.focus()
            for _ in range(fois):
                fenetre.keyboard.press(touche)
            fenetre.locator(f'.face-item[data-key="v:v{voie}"] .fe[style*="--tc"]').wait_for()      # son VI de rappel l'a colorée
        fenetre.evaluate("() => document.activeElement.blur()")
        fenetre.mouse.move(2, 2)
        fenetre.wait_for_timeout(300)
        out = os.path.join(ROOT, "docs", "voies.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.locator('.face-item[data-key="v:v10"] button').click()               # « Quitter » : la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
    # Leur fiche : l'onglet « IHM » de DemoVueTableur, le tarif choisi, sa colonne « Prix (€) » réglée — le canevas en cerne
    # le titre, la fiche dit son titre, sa largeur, ses décimales. La palette est amenée sur « Tableur » et « Arbre », parmi les
    # commandes. La fenêtre de la capture est plus large de deux cents pixels que les autres : celle de la vue, 960 × 540, y
    # tient entre la palette et la fiche. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1860, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVueTableur")
    editeur.locator('.tree-row.view[data-project="DemoVueTableur"]').click()
    editeur.locator('.vd-sheet .vue-item[data-key="tarif"]').click(position={"x": 4, "y": 4})
    editeur.wait_for_function("document.querySelector('#inspector [data-key=\"vi-id\"]')?.value === 'tarif'")
    titre = editeur.locator('.vd-sheet .vue-item[data-key="tarif"] .ft-th[data-col="0"]').bounding_box()
    editeur.mouse.click(titre["x"] + 8, titre["y"] + titre["height"] / 2)
    editeur.wait_for_function("document.querySelector('#inspector [data-key=\"vi-col\"]')?.value === '0'")
    editeur.locator('.vd-side .vd-pal[data-kind="tree"]').first.evaluate("(n) => n.scrollIntoView({ block: 'center' })")
    editeur.mouse.move(1000, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "vue-tableur.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Le même devis dans une fenêtre de bureau (après la 0.62) : une copie de l'exemple, hors du workspace, dont la fenêtre est
    # réglée « de bureau » — rien d'autre n'y change. Le programme la dessine lui-même et joue les gestes de la capture de sa
    # page : l'article choisi et ajouté, sa quantité tapée, celle de la ligne d'avant rouverte. Deux pixels par point.
    if not (shutil.which("xvfb-run") and shutil.which("openbox") and SDL):
        print("capture sautée : docs/vue-bureau-tableur.png — il y faut xvfb, openbox et la SDL3 du poste (tools/construire-sdl.sh)")
    else:
        dossier = "/tmp/filaire/devis-bureau"
        copie = os.path.join(dossier, "DemoVueTableur")
        if os.path.isdir(copie):
            shutil.rmtree(copie)
        shutil.copytree(os.path.join(ROOT, "examples", "DemoVueTableur"), copie)
        with open(os.path.join(copie, "ihm", "principale", "vue.ihm.json"), encoding="utf-8") as f:
            modele = json.load(f)
        modele["window"]["kind"] = "desktop"
        with open(os.path.join(copie, "ihm", "principale", "vue.ihm.json"), "w", encoding="utf-8") as f:
            json.dump(modele, f, ensure_ascii=False, indent=2)
        compile_ = subprocess.run([BINARY, "build", *DEV_ARGS, copie], capture_output=True, text=True, timeout=900)
        assert compile_.returncode == 0, compile_.stdout + compile_.stderr
        with open(os.path.join(dossier, "scenario.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join([
                "voir:catalogue~Relais", "voir:devis~Vis M4", "clic:catalogue/7", "clic:ajouter", "voir:devis~Relais", "clic:devis/2/1", "taper:5", "touche:Entrée",
                "voir:montants~32.00", "double:devis/1/1", "survol:#fenetre@0.99,0.99", "attendre:300",
                "capture:" + os.path.join(dossier, "fenetre.bmp"),
                "touche:Échap", "clic:arreter"]) + "\n")                                                  # la boucle finit, et la fenêtre se ferme
        joue = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 2560x1600x24", "bash", "-c", 'openbox >/dev/null 2>&1 & sleep 0.7; "$@"', "_",
                               os.path.join(copie, "build", "bin", "DemoVueTableur")], capture_output=True, text=True, timeout=180,
                              env=dict(os.environ, FILAIRE_BUREAU_SCRIPT="@" + os.path.join(dossier, "scenario.txt"), FILAIRE_BUREAU_ECHELLE="2"))
        assert joue.returncode == 0 and "scénario" not in joue.stderr, joue.stderr
        out = os.path.join(ROOT, "docs", "vue-bureau-tableur.png")
        png_d_un_bmp(os.path.join(dossier, "fenetre.bmp"), out)
        print("capture écrite :", out)
    # Un panneau, des onglets sur une face-avant (après la 0.62, format 48) : un projet écrit pour la capture, « Atelier ». Le VI
    # tourne un instant — la consigne montée d'une marche, que la courbe suit —, puis s'arrête ; en « Modifier », un clic sur
    # l'onglet « Mesures » choisit les onglets : leur fiche dit l'onglet montré, son titre, son nom, la place de leur barre et
    # la variable de l'onglet montré, « onglet », qui a reçu le nom de celui qu'on voit. Deux pixels par point.
    def dans_l_atelier(vi, ihm=None):
        """Écrit le projet « Atelier », l'ouvre sur la face-avant de son VI, et la lance. Rend la page, le projet actif d'avant."""
        projet(srv.workspace, {"Main": vi}, nom="Atelier")
        if ihm:
            avec_ihm(os.path.join(srv.workspace, "Atelier"), ihm)
        editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
        editeur.goto(srv.url + "/")
        editeur.wait_for_selector(".tab.active")
        actif = editeur.locator(".tree-row.project.current").get_attribute("data-project")
        if actif != "Atelier":
            activate(editeur, "Atelier")
        open_vi(editeur, "Main", project="Atelier")
        editeur.keyboard.press("Control+e")
        editeur.locator("#face").wait_for()
        editeur.locator("#face-run").click()
        editeur.locator("#face-state", has_text="En cours").wait_for(timeout=120000)
        return editeur, actif

    def range_l_atelier(editeur, actif):
        """Le projet de la capture s'en va, et le projet actif redevient celui d'avant : les captures qui suivent ne le voient pas."""
        if actif != "Atelier":
            activate(editeur, actif)
        editeur.close()
        shutil.rmtree(os.path.join(srv.workspace, "Atelier"))

    editeur, actif = dans_l_atelier(atelier())
    pose = lambda cle: editeur.locator(f'.face-item[data-key="{cle}"]')     # noqa: E731
    editeur.wait_for_timeout(900)
    pose("v:v1").locator("input[type=range]").fill("8")
    editeur.wait_for_timeout(1200)
    pose("v:v3").locator(".fe-key").click()
    editeur.locator("#face-state", has_text="Terminé").wait_for(timeout=30000)
    editeur.locator("#face-edit").click()
    editeur.locator(".face-sheet.editing").wait_for()
    pose("d:d2").locator('.fd-tab[data-onglet="mesures"]').click()
    editeur.locator('#inspector [data-key="fa-pages-var"]').wait_for()
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "face-onglets.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    range_l_atelier(editeur, actif)
    # Une barre de menus sur une face-avant (après la 0.62, format 49) : un autre « Atelier », dont la face-avant est l'IHM du
    # programme. Le VI tourne, trois cents tours, puis « Fichier », « Quitter » l'arrête ; en « Modifier », un clic sur le
    # titre « Affichage » choisit la barre et déroule ce menu : la fiche règle cette entrée-là. Deux pixels par point.
    editeur, actif = dans_l_atelier(atelier_a_menus(), {"on": True, "title": "Atelier", "zone": {"x": 20, "y": 20, "w": 760, "h": 400}, "end": "close"})
    barre = editeur.locator('.face-item[data-key="d:d1"]')
    titre = lambda nom: barre.locator(".fd-menu-title", has_text=nom)       # noqa: E731
    editeur.wait_for_timeout(6500)
    titre("Fichier").click()
    editeur.locator(".fd-menu-item", has_text="Quitter").click()
    editeur.locator("#face-state", has_text="Terminé").wait_for(timeout=30000)
    editeur.locator("#face-edit").click()
    editeur.locator(".face-sheet.editing").wait_for()
    au_milieu = titre("Affichage").bounding_box()
    for _ in range(2):                                                         # choisir la barre, puis son entrée
        editeur.mouse.click(au_milieu["x"] + au_milieu["width"] / 2, au_milieu["y"] + au_milieu["height"] / 2)
        editeur.locator('#inspector [data-key="fa-menu-count"]').wait_for()
        editeur.wait_for_timeout(600)                                          # deux clics, pas un double-clic
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "face-menus.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    range_l_atelier(editeur, actif)
    # Les éléments d'un tableau de bord (après la 0.62) : la fenêtre du programme DemoTableauDeBord pendant qu'il tourne, une vue
    # sombre — le cadran du régime, ses graduations et sa zone rouge ; la vitesse et la température en grands chiffres ; la
    # barre à seuil, son repère ; le réservoir ; et, sous eux, le bouton rotatif de la consigne, le bouton lumineux,
    # l'interrupteur à bascule, le voyant carré. La consigne est tournée à 45 au clavier — Page précédente ajoute dix pas
    # d'un demi — : l'aiguille arrive au bord de la zone rouge. Le moteur est simulé : la température et le niveau, qui
    # dépendent de l'instant, ne sont pas tout à fait les mêmes d'une capture à l'autre. Deux pixels par point.
    code, res = srv.post("/api/build", {"project": "DemoTableauDeBord", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoTableauDeBord", "build", "bin", "DemoTableauDeBord" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 1000, "height": 520}, device_scale_factor=2).new_page()
        fenetre.goto(adresse)
        fenetre.locator("#regime .fe-gauge").wait_for()
        fenetre.locator("#consigne .fe-rotary").focus()
        for _ in range(3):
            fenetre.keyboard.press("PageUp")
        fenetre.locator("#consigne .fe-dial-value", has_text="45.0 RPS").wait_for()
        fenetre.locator("#regime .fe-dial-value", has_text="45.0").wait_for(timeout=60000)
        fenetre.locator("#consigne .fe-rotary").evaluate("(n) => n.blur()")         # sans le trait du clavier autour du bouton
        fenetre.mouse.move(990, 514)
        fenetre.wait_for_timeout(150)
        out = os.path.join(ROOT, "docs", "tableau-de-bord.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.locator("#arreter button").click()                                   # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
    # Le même tableau de bord dans une fenêtre de bureau (après la 0.62) : une copie de l'exemple, hors du workspace, dont la
    # fenêtre est réglée « de bureau » — rien d'autre n'y change. Le programme la dessine lui-même, sans navigateur, et joue
    # le scénario de la capture d'avant : la consigne tournée à 45 au clavier — Tab mène au bouton rotatif, Page précédente
    # ajoute dix pas —, l'aiguille au bord de la zone rouge ; un clic à côté de tout retire le trait du clavier. Deux pixels
    # par point, sur un écran assez grand pour une fenêtre de 2000 × 1040.
    if not (shutil.which("xvfb-run") and shutil.which("openbox") and SDL):
        print("capture sautée : docs/tableau-de-bord-bureau.png — il y faut xvfb, openbox et la SDL3 du poste (tools/construire-sdl.sh)")
    else:
        dossier = "/tmp/filaire/tableau-bureau"
        copie = os.path.join(dossier, "DemoTableauDeBord")
        if os.path.isdir(copie):
            shutil.rmtree(copie)
        shutil.copytree(os.path.join(ROOT, "examples", "DemoTableauDeBord"), copie)
        with open(os.path.join(copie, "ihm", "principale", "vue.ihm.json"), encoding="utf-8") as f:
            modele = json.load(f)
        modele["window"]["kind"] = "desktop"
        with open(os.path.join(copie, "ihm", "principale", "vue.ihm.json"), "w", encoding="utf-8") as f:
            json.dump(modele, f, ensure_ascii=False, indent=2)
        compile_ = subprocess.run([BINARY, "build", *DEV_ARGS, copie], capture_output=True, text=True, timeout=900)
        assert compile_.returncode == 0, compile_.stdout + compile_.stderr
        with open(os.path.join(dossier, "scenario.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join([
                "voir:regime=30.0 RPS", "touche:Tab", "voir:#clavier=consigne", "touche:PagePréc", "touche:PagePréc", "touche:PagePréc",
                "voir:consigne=45.0 RPS", "voir:regime=45.0 RPS", "clic:#fenetre@0.99,0.99", "attendre:300",
                "capture:" + os.path.join(dossier, "fenetre.bmp"),
                "clic:arreter"]) + "\n")                                                                   # la boucle finit, et la fenêtre se ferme
        joue = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 2560x1600x24", "bash", "-c", 'openbox >/dev/null 2>&1 & sleep 0.7; "$@"', "_",
                               os.path.join(copie, "build", "bin", "DemoTableauDeBord")], capture_output=True, text=True, timeout=180,
                              env=dict(os.environ, FILAIRE_BUREAU_SCRIPT="@" + os.path.join(dossier, "scenario.txt"), FILAIRE_BUREAU_ECHELLE="2"))
        assert joue.returncode == 0 and "scénario" not in joue.stderr, joue.stderr
        out = os.path.join(ROOT, "docs", "tableau-de-bord-bureau.png")
        png_d_un_bmp(os.path.join(dossier, "fenetre.bmp"), out)
        print("capture écrite :", out)
    # Leur fiche : l'onglet « IHM » de DemoTableauDeBord, le cadran « regime » choisi — la palette et ses formes, la vue
    # sombre sur le canevas, et la fiche du cadran, de son ID aux réglages de son échelle : la couleur, la valeur en
    # chiffres, les graduations, les divisions, le repère, les zones de couleur. La fenêtre de la capture est plus large de
    # deux cents pixels que les autres : celle de la vue, 1000 × 520, y tient entre la palette et la fiche.
    editeur = browser.new_context(viewport=taille(1860, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoTableauDeBord")
    editeur.locator('.tree-row.view[data-project="DemoTableauDeBord"]').click()
    editeur.locator('.vd-sheet .vue-item[data-key="regime"]').click(position={"x": 4, "y": 4})
    editeur.wait_for_function("document.querySelector('#inspector [data-key=\"vi-id\"]')?.value === 'regime'")
    # La palette, montée jusqu'à ses commandes.
    editeur.locator(".vd-side .sec-name", has_text="Commandes").evaluate("""(n) => { for (let s = n.parentElement; s; s = s.parentElement) {
        if (s.scrollHeight > s.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(s).overflowY)) {
            s.scrollTop += n.getBoundingClientRect().top - s.getBoundingClientRect().top; return; } } }""")
    editeur.mouse.move(1000, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "elements.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Les indicateurs (après la 0.62) : la fenêtre du programme d'un projet écrit pour la capture, « Poste de contrôle », pendant
    # qu'il tourne — deux afficheurs 7 segments, une horloge à aiguilles, l'heure en chiffres, l'image d'une caméra simulée.
    # L'heure du navigateur est arrêtée à dix heures huit, celle de Paris : la capture est la même d'une fois à l'autre. Le
    # projet s'en va ensuite. Deux pixels par point.
    poste = vue(projet(srv.workspace, {"Main": poste_de_controle()}, nom="PosteDeControle"), INDICATEURS, {})
    code, res = srv.post("/api/build", {"project": "PosteDeControle", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(poste, "build", "bin", "PosteDeControle" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 860, "height": 350}, device_scale_factor=2, timezone_id="Europe/Paris").new_page()
        fenetre.clock.set_fixed_time("2026-12-30T09:08:36Z")
        fenetre.goto(adresse)
        fenetre.locator('#pieces svg[aria-label="000318"], #pieces svg[aria-label="318"]').wait_for()
        fenetre.locator('#heure .fe-clock-time', has_text="10:08:36").wait_for()
        fenetre.locator("#camera .fe-picture-image:not([hidden])").wait_for()
        fenetre.mouse.move(850, 344)
        fenetre.wait_for_timeout(300)
        out = os.path.join(ROOT, "docs", "indicateurs.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.locator("#arreter button").click()                                   # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
        shutil.rmtree(poste)

    # Les fichiers (après la 0.62) : la fenêtre du programme d'un projet écrit pour la capture, « Carnet de mesures », pendant
    # qu'il tourne, lancé dans son dossier, comme Filaire le lance. « Banc 2 » ouvert d'un double-clic, « essai 7.csv » choisi :
    # sa courbe à droite. Le projet s'en va ensuite. Deux pixels par point.
    carnet = vue(projet(srv.workspace, {"Main": carnet_de_mesures()}, nom="CarnetDeMesures"), FICHIERS, {})
    dossier_de_mesures(carnet)
    code, res = srv.post("/api/build", {"project": "CarnetDeMesures", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(carnet, "build", "bin", "CarnetDeMesures" + (".exe" if os.name == "nt" else ""))], cwd=carnet,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 860, "height": 430}, device_scale_factor=2, timezone_id="Europe/Paris").new_page()
        fenetre.goto(adresse)
        fenetre.locator("#fichier .fx-row", has_text="Banc 2").dblclick()
        fenetre.locator("#fichier .fx-row", has_text="essai 7.csv").click()
        fenetre.locator("#rapport input").fill("Rapports/banc-2.txt")
        fenetre.locator("#rapport input").press("Enter")
        fenetre.locator("#courbe [data-points='190']").wait_for()                              # ses 190 mesures sont tracées
        fenetre.mouse.click(850, 424)                                                 # sur le fond : plus rien n'a le clavier
        fenetre.wait_for_timeout(400)
        out = os.path.join(ROOT, "docs", "fichiers.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.locator("#arreter button").click()                                   # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
        shutil.rmtree(carnet)
    # Les décorations (après la 0.62) : la fenêtre du programme d'un projet écrit pour la capture, « Circuit de refroidissement »,
    # pendant qu'il tourne. Le projet s'en va ensuite. Deux pixels par point.
    circuit = vue(projet(srv.workspace, {"Main": circuit_de_refroidissement()}, nom="Circuit"), DECORATIONS, {})
    code, res = srv.post("/api/build", {"project": "Circuit", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(circuit, "build", "bin", "Circuit" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 860, "height": 420}, device_scale_factor=2, timezone_id="Europe/Paris").new_page()
        fenetre.clock.set_fixed_time("2026-12-31T09:08:36Z")
        fenetre.goto(adresse)
        fenetre.locator('#chaud svg[aria-label="41.6 °C"], #chaud svg[aria-label="41.6"]').wait_for()
        fenetre.locator("#heure .fe-clock-time", has_text="10:08:36").wait_for()
        fenetre.locator("#tourne", has_text="elle tourne").wait_for()
        fenetre.mouse.move(620, 414)
        fenetre.wait_for_timeout(300)
        out = os.path.join(ROOT, "docs", "decorations.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.locator("#arreter button").click()                                   # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
        shutil.rmtree(circuit)
    # Les familles de design (après la 0.62) : la fenêtre du programme d'un projet écrit pour la capture, « Cinq pupitres », pendant
    # qu'il tourne. Le projet s'en va ensuite. Deux pixels par point.
    pupitres = vue(projet(srv.workspace, {"Main": cinq_pupitres()}, nom="Pupitres"), PUPITRES, {})
    code, res = srv.post("/api/build", {"project": "Pupitres", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(pupitres, "build", "bin", "Pupitres" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 1036, "height": 510}, device_scale_factor=2).new_page()
        fenetre.goto(adresse)
        fenetre.locator('#chiffres4 svg[aria-label="62.5"]').wait_for()
        fenetre.locator("#tourne4 .fe-led.on, #tourne4 .on .fe-led").first.wait_for()
        fenetre.mouse.move(3, 505)
        fenetre.wait_for_timeout(500)                                                # les transitions d'un interrupteur, d'une aiguille
        out = os.path.join(ROOT, "docs", "familles.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.locator("#arreter0 button").click()                                  # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
        shutil.rmtree(pupitres)
    # Vos éléments (après la 0.62) : l'onglet « IHM » d'un projet écrit pour la capture, « Station de pompage ». Trois éléments sont dans
    # le workspace ; un clic sur leur tuile les pose, leur fiche les place et les lie. Tout s'en va ensuite. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1480, 700), device_scale_factor=2).new_page()
    station = vue(projet(srv.workspace, {"Main": station_de_pompage()}, nom="Station"), STATION, {})
    a_moi = os.path.join(srv.workspace, ".elements")
    os.makedirs(a_moi)
    for element in A_SOI:
        with open(os.path.join(a_moi, element["name"] + ".json"), "w", encoding="utf-8") as sortie:
            json.dump(element, sortie, ensure_ascii=False)
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "Station")
    editeur.locator("#sel-project").select_option("Station")
    editeur.locator('.tree-row.view[data-project="Station"]').click()
    editeur.locator("#fold-dock").click()                                             # toute la fenêtre se voit
    champ = lambda cle: editeur.locator(f'#inspector [data-key="{cle}"]')  # noqa: E731
    posee = ""
    for nom, x, y, liens in POSES:
        editeur.locator("#palette .pal-tile", has=editeur.get_by_text(nom, exact=True)).click()
        editeur.wait_for_function("(avant) => ![undefined, avant].includes(document.querySelector('#inspector [data-key=\"vi-id\"]')?.value)", arg=posee)
        posee = champ("vi-id").input_value()
        for cle, valeur in (("vi-x", x), ("vi-y", y)):
            champ(cle).fill(str(valeur))
            champ(cle).press("Tab")
        for valeur, variable in liens.items():
            champ("vi-own-" + valeur).select_option(label=next(t for t in champ("vi-own-" + valeur).locator("option").all_inner_texts() if t.startswith(variable)))
        if nom == "Voie de mesure":
            champ("vi-text").fill(next(iter(liens.values())).capitalize())
            champ("vi-text").press("Tab")
    # La palette, montée jusqu'à « Mes éléments ».
    editeur.locator(".vd-side .sec-name", has_text="Mes éléments").evaluate("""(n) => { for (let s = n.parentElement; s; s = s.parentElement) {
        if (s.scrollHeight > s.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(s).overflowY)) {
            s.scrollTop += n.getBoundingClientRect().top - s.getBoundingClientRect().top; return; } } }""")
    editeur.mouse.move(900, 690)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "mes-elements.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    editeur.context.close()
    shutil.rmtree(station)
    shutil.rmtree(a_moi)
    # Un réglage qui suit une valeur (après la 0.62) : la page de l'élément « Vanne », ouverte d'un clic droit sur sa tuile ; son volet
    # choisi, sa fiche descendue jusqu'à « Suit une valeur », ses deux valeurs essayées. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1480, 700), device_scale_factor=2).new_page()
    a_moi = os.path.join(workspace, ".elements")
    os.makedirs(a_moi)
    with open(os.path.join(a_moi, "Vanne.json"), "w", encoding="utf-8") as sortie:
        json.dump(VANNE_QUI_TOURNE, sortie, ensure_ascii=False)
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVanne")
    editeur.locator('.tree-row.view[data-project="DemoVanne"]').click()
    editeur.locator("#palette .pal-tile", has=editeur.get_by_text("Vanne", exact=True)).click(button="right")
    editeur.locator(".menu .menu-item", has_text="Modifier").click()
    editeur.locator(".tab.active", has_text="Vanne").wait_for()
    # « ouverte » se règle dans la fiche de l'élément ; celle d'une pièce ne montre que les valeurs qu'elle suit, et garde les autres.
    editeur.locator('#inspector [data-key="own-try-ouverte"] button').click()
    volet = editeur.locator('.vd-page .vue-item[data-key="volet"]').bounding_box()
    editeur.mouse.click(volet["x"] + volet["width"] / 2, volet["y"] + 12)
    editeur.locator('#inspector [data-key="vi-rules"]').wait_for()
    editeur.locator('#inspector [data-key="own-try-position"] input[type=range]').evaluate("(e) => { e.value = 50; e.dispatchEvent(new Event('input', { bubbles: true })); }")
    editeur.locator('#inspector [data-key="vi-rules"]').evaluate("""(n) => { for (let s = n.parentElement; s; s = s.parentElement) {
        if (s.scrollHeight > s.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(s).overflowY)) {
            s.scrollTop += n.getBoundingClientRect().top - s.getBoundingClientRect().top - 8; return; } } }""")
    editeur.mouse.move(900, 690)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "suit-une-valeur.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    editeur.context.close()
    shutil.rmtree(a_moi)
    # Le programme de l'exemple « DemoVanne », tel qu'il part : la pompe en marche, la vanne qui s'ouvre à 60 %, la cuve qui monte.
    code, res = srv.post("/api/build", {"project": "DemoVanne", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoVanne", "build", "bin", "DemoVanne" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 900, "height": 400}, device_scale_factor=2).new_page()
        fenetre.goto(adresse)
        fenetre.locator("#vanne1_etat", has_text="entrouverte").wait_for()
        fenetre.wait_for_timeout(3000)
        out = os.path.join(ROOT, "docs", "vanne.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.locator("#arreter button").click()                                   # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()

    # Le cadre web (après la 0.62) : la fenêtre du programme DemoCadreWeb pendant qu'il tourne. Quatre relevés, du plus grand débit au
    # plus petit : le premier est sous 4 bar, en rouge ; après le dernier, la notice est au chapitre « Courbe », que la souris lit.
    # Sans animation : la notice défile en douceur, et la souris viserait à côté. Deux pixels par point, par un navigateur à cette
    # échelle : celle qu'émule Playwright se trompe de taille pour une page d'une autre adresse.
    code, res = srv.post("/api/build", {"project": "DemoCadreWeb", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoCadreWeb", "build", "bin", "DemoCadreWeb" + (".exe" if os.name == "nt" else ""))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        double = p.chromium.launch(executable_path=chromium_des_essais(), args=["--force-device-scale-factor=2", "--window-size=960,700"])     # plus grande que la vue, qui s'y met au milieu
        fenetre = double.new_context(no_viewport=True, reduced_motion="reduce").new_page()
        fenetre.goto(adresse)
        montre = lambda nom: fenetre.frame_locator(f"#{nom} iframe.fe-web-page:not(.coming)")  # noqa: E731
        for n, debit in enumerate((50, 40, 25, 10), 1):
            fenetre.locator("#debit [role=slider]").focus()
            fenetre.keyboard.press("Home")
            for _ in range(debit):
                fenetre.keyboard.press("ArrowRight")
            fenetre.locator("#relever button").click()
            montre("releves").locator("tr:has(td)").nth(n - 1).wait_for()
        montre("notice").locator("nav a.ici", has_text="Courbe").wait_for()
        feuille = fenetre.locator("#filaire-zone").bounding_box()
        fenetre.mouse.click(feuille["x"] + 660, feuille["y"] + 490)                   # sur le fond : plus rien n'a le clavier
        montre("notice").locator("#trace").hover(position={"x": 236, "y": 90})
        montre("notice").locator("#lecture", has_text="l/min").wait_for()
        fenetre.wait_for_timeout(300)
        out = os.path.join(ROOT, "docs", "cadre-web.png")
        fenetre.screenshot(path=out, clip=feuille)
        print("capture écrite :", out)
        fenetre.locator("#arreter button").click()                                   # la boucle finit, et la fenêtre se ferme
        programme.wait(20)
        double.close()
    finally:
        if programme.poll() is None:
            programme.kill()

    # La structure d'événements (format 46 des VI, après la 0.62) : DemoEvenements, sa structure choisie sur le cadre
    # « ajouter » — sa légende et ses flèches, le délai câblé sur « ms », les bornes « ab », « v », « av » et « t » du cadre —
    # et sa fiche : le cadre affiché, les événements qu'il traite, une case par commande, puis ceux de la fenêtre. Deux
    # pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoEvenements")
    show(editeur, "DemoEvenements")
    editeur.locator(".tab.active", has_text="DemoEvenements").wait_for()
    editeur.locator(".node.s-event .legend > text.nt-legend").first.click()
    editeur.locator('#inspector [data-key="events"]').wait_for()
    editeur.locator(".cart-cell.good .cart-val", has_text="Exécutable").wait_for()   # l'analyse est revenue : la fiche ne bouge plus
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "evenements.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Un geste sur un élément (format 51 des VI, après la 0.62) : DemoGestes, sa structure choisie sur le cadre qui attend un
    # clic sur le plan — « Plan (clic) » dans sa légende ; l'endroit du clic, « x » et « y », câblé sur la cible du robot, le
    # geste en un mot, « év », sur « dernier geste » — et sa fiche : le geste attendu, coché, et « Attendre un geste… ». Deux
    # pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoGestes")
    show(editeur, "DemoGestes")
    editeur.locator(".tab.active", has_text="DemoGestes").wait_for()
    editeur.locator(".node.s-event .legend > text.nt-legend").first.click()
    editeur.locator('#inspector [data-key="gesture-add"]').wait_for()
    editeur.locator(".cart-cell.good .cart-val", has_text="Exécutable").wait_for()   # l'analyse est revenue : la fiche ne bouge plus
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "gestes.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Le nœud « Propriétés » de l'IHM (format 47 des VI, après la 0.62) : DemoProprietes, son premier nœud choisi — il écrit
    # « Maximum », « Repère » et « Couleur » du cadran « tension » —, celui qui écrit le texte d'un décor, celui qui lit le
    # maximum ; et la fiche du nœud choisi : ce qu'il vise, une rangée par ligne, lue ou écrite, le nombre de réglages. Deux
    # pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoProprietes")
    show(editeur, "DemoProprietes")
    editeur.locator(".tab.active", has_text="DemoProprietes").wait_for()
    editeur.locator('.node[data-id="P1"] .nt-title').click()
    editeur.locator('#inspector [data-key="ihmprop-target"]').wait_for()
    editeur.locator(".cart-cell.good .cart-val", has_text="Exécutable").wait_for()   # l'analyse est revenue : la fiche ne bouge plus
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "proprietes-ihm.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Le nœud « Méthode » de l'IHM (format 52 des VI, après la 0.62) : DemoMethodes, le cadre « remarque » de sa structure
    # d'événements, où trois nœuds se suivent ; celui qui montre une ligne du carnet est choisi, et sa fiche dit ce qu'il vise, ce
    # qu'il fait, ce que vaut son entrée sans fil. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoMethodes")
    show(editeur, "DemoMethodes")
    editeur.locator(".tab.active", has_text="DemoMethodes").wait_for()
    editeur.locator('.node[data-id="M1"] .nt-title').click()
    editeur.locator('#inspector [data-key="ihmcall-method"]').wait_for()
    editeur.locator(".cart-cell.good .cart-val", has_text="Exécutable").wait_for()   # l'analyse est revenue : la fiche ne bouge plus
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "methodes-ihm.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Un élément reçu sur un fil (format 54 des VI, après la 0.62) : le sous-VI « Préparer une voie » de DemoVoies, son nœud
    # « Propriétés » choisi ; l'ID de l'élément arrive dans son en-tête. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVoies")
    show(editeur, "DemoVoies", "Préparer une voie")
    editeur.locator(".tab.active", has_text="Préparer une voie").wait_for()
    editeur.locator('.node[data-id="n6"] .nt-title', has_text="Bouton rotatif").click()
    editeur.locator('#inspector [data-key="ihmprop-kind"]').wait_for()
    editeur.locator(".cart-cell.good .cart-val", has_text="Exécutable").wait_for()   # l'analyse est revenue : la fiche ne bouge plus
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "element-recu.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Les VI de rappel de l'IHM (format 50 des VI, après la 0.62) : la face-avant du VI principal de DemoRappels, en mode
    # « Modifier », le bouton « Marche » choisi. Sa fiche finit par ses VI de rappel : « Au changement », « Commuter », que
    # le bouton « Arrêt » appelle aussi, et de quoi l'ouvrir ; « Au clic » ; « Autres événements… ». À gauche, l'arborescence
    # range les VI de rappel sous le VI dont l'IHM les appelle. Deux pixels par point.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoRappels")
    show(editeur, "DemoRappels")
    editeur.locator(".tab.active", has_text="DemoRappels").wait_for()
    editeur.keyboard.press("Control+e")
    editeur.locator("#face-edit").click()
    editeur.locator(".face-sheet.editing").wait_for()
    marche = editeur.locator('.face-item[data-key="v:v1"]').bounding_box()
    editeur.mouse.click(marche["x"] + 6, marche["y"] + 6)
    editeur.locator('#inspector [data-key="fa-on"]').wait_for()
    editeur.locator(".sb-state", has_text="exécutable").wait_for()                   # l'analyse est revenue : la fiche ne bouge plus
    editeur.locator('.tree-row.project[data-project="DemoRappels"]').evaluate("(n) => n.scrollIntoView({ block: 'start' })")
    editeur.mouse.move(900, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "rappels.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # L'aperçu d'une vue : le sous-onglet « Aperçu » de DemoVueDessinee. À droite, la page de la vue, jouée sans compiler ; à
    # gauche, le programme simulé — ses indicateurs, qui varient tout seuls, ses commandes, et le journal de la page. La
    # consigne est réglée à la glissière de la page et « Relever » cliqué : les commandes et le journal le montrent. Les
    # indicateurs varient avec l'heure : d'une capture à l'autre, leurs valeurs et la courbe ne sont pas les mêmes. La fenêtre
    # de la capture est plus large de cent pixels que les autres : celle de la vue, 820 × 500, y tient à côté des deux volets.
    # La page de l'aperçu est servie à une autre adresse que l'éditeur, et le navigateur lui donne un processus à elle :
    # l'échelle qu'un contexte de Playwright simule ne l'atteint pas — la page s'y dessinerait à mi-taille dans son cadre, et
    # un clic la manquerait. Cette capture prend donc un navigateur lancé pour de bon à l'échelle deux.
    net = p.chromium.launch(executable_path=chromium_des_essais(), args=["--force-device-scale-factor=2"])
    editeur = net.new_context(viewport=taille(1760, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    unfold(editeur, "DemoVueDessinee")
    editeur.locator('.tree-row.view[data-project="DemoVueDessinee"]').click()
    editeur.locator('.vd-sheet .vue-item[data-key="tours"]').wait_for()
    editeur.locator('.vd-tabs .tb[data-pane="preview"]').click()
    editeur.locator(".vp-log li", has_text="La page s'est présentée au programme.").wait_for()
    vue = editeur.locator('[data-key="vp-frame"]').element_handle().content_frame()
    course = vue.locator("#consigne input.fe-range").bounding_box()
    editeur.mouse.click(course["x"] + course["width"] * 0.65, course["y"] + course["height"] / 2)
    editeur.locator(".vp-log li", has_text="« consigne »").wait_for()
    vue.locator("#relever button").click()
    editeur.locator(".vp-log li", has_text="« relever »").wait_for()
    editeur.mouse.move(1750, 950)
    editeur.wait_for_timeout(3000)                   # le graphe déroulant a de quoi tracer
    out = os.path.join(ROOT, "docs", "vue-apercu.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    net.close()
    # Le débogage sur le diagramme (après la 0.62) : DemoBoucles s'arrête à chaque tour de sa boucle While, trois fois. Une
    # sonde sur la tension, une sur le seuil ; la souris sur la tension de la boucle For, qui a fini. La case « Débogage »,
    # que le point d'arrêt coche, est au workspace : elle se décoche avant la suite.
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    show(page, "DemoBoucles")
    page.locator(".tab.active", has_text="DemoBoucles").wait_for()
    menu_du_fil(page, "w35", "Poser une sonde", 0.8)
    menu_du_fil(page, "w12", "Poser une sonde")
    menu_du_bloc(page, "n22", "Poser un point d'arrêt")
    page.keyboard.press("F5")
    for passages in ("1 passage", "2 passages", "3 passages"):
        page.locator(f'.dbg-row.probe .dbg-got[title="{passages}"]').first.wait_for(timeout=60000)
        if passages != "3 passages":
            page.keyboard.press("F5")
    page.locator("#toasts > *").first.wait_for(state="detached")
    survole(page, "w24", 0.75)
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "debogage.png")
    page.screenshot(path=out)
    print("capture écrite :", out)
    page.locator("#btn-stop").click()
    page.locator("#run-label", has_text="Exécuter").wait_for()
    page.close()
    code, res = srv.post("/api/settings", {"debug": False})
    assert code == 200, res
    # L'interface de l'éditeur (après la 0.62). En sombre : DemoSequence exécuté, le menu « Affichage » déroulé, son sous-menu
    # « Thème » ouvert. Puis, en clair : la fenêtre « Paramètres », sur sa rubrique « Apparence ». Le thème est une préférence
    # de la personne — le serveur des captures a son propre fichier de réglages : elle revient au clair avant de finir.
    code, res = srv.post("/api/prefs", {"theme": "dark"})
    assert code == 200, res
    page = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    show(page, "DemoSequence")
    page.wait_for_selector(".node.s-sequence")
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)
    # Le diagramme s'ouvre tout entier, à 37 % : à 65 %, son dernier cadre tient à droite du menu et de son sous-menu.
    k = float(page.locator(".cart-cell.zoom .cart-btn.wide").first.inner_text().replace("%", "").strip()) / 100
    box = page.locator("#canvas").bounding_box()
    page.mouse.move(box["x"] + 0.863 * box["width"], box["y"] + 0.517 * box["height"])
    page.mouse.wheel(0, -math.log(0.65 / k) / 0.0016)
    page.wait_for_timeout(300)
    page.locator('.menu-top[data-menu="affichage"]').click()
    page.locator('.menu.bar [data-key="m-theme"]').hover()
    page.locator('.menu.sub [data-key="m-theme-dark"]').wait_for()
    page.wait_for_timeout(200)
    out = os.path.join(ROOT, "docs", "interface.png")
    page.screenshot(path=out)
    print("capture écrite :", out)
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    code, res = srv.post("/api/prefs", {"theme": "light"})
    assert code == 200, res
    page.reload()
    page.wait_for_selector(".tab.active")
    page.locator("#btn-settings").click()
    page.locator(".settings-window .theme-card").first.wait_for()
    page.wait_for_timeout(200)
    out = os.path.join(ROOT, "docs", "parametres.png")
    page.screenshot(path=out)
    print("capture écrite :", out)
    page.keyboard.press("Escape")
    # Les options d'un projet qui produit une DLL (après la 0.62) : un banc d'essai, à lui, est le programme qui la charge.
    cible = os.path.join(srv.workspace, "DemoBibliotheque", "banc", "essai")
    os.makedirs(os.path.dirname(cible), exist_ok=True)
    shutil.copy2(BINARY, cible)
    code, res = srv.post("/api/project/options", {"project": "DemoBibliotheque", "set": {
        "build.name": "statistiques", "build.debug.defines": ["TRACE"], "run.program": "banc/essai", "run.args": '--voies 8 "%FILAIRE_SORTIE%"', "run.env": {"BANC_MODE": "%FILAIRE_MODE%"}}})
    assert code == 200, res
    page.reload()
    page.wait_for_selector(".tab.active")
    show(page, "DemoBibliotheque")
    page.locator('.tree-row.project[data-project="DemoBibliotheque"]').click(button="right")
    page.locator(".menu-item", has_text="Options du projet…").click()
    page.locator(".rub-item", has_text="Exécution").click()
    page.locator(".po-pre", has_text="--voies 8").wait_for()
    page.wait_for_timeout(200)
    out = os.path.join(ROOT, "docs", "options-projet.png")
    page.screenshot(path=out)
    print("capture écrite :", out)
    # Le navigateur de fichiers (après la 0.62). Un dossier personnel d'essai, pour que ses emplacements s'y voient — le
    # Bureau, les Documents, les Téléchargements —, et un workspace dans ses Documents : l'outil est lancé une seconde
    # fois, sur eux. Les dates des fichiers sont fixées : une capture refaite montre les mêmes.
    maison = "/tmp/filaire/maison"
    bancs = os.path.join(maison, "Documents", "Bancs")
    atelier = os.path.join(maison, "Documents", "Filaire")

    def date(chemin, mois, jour, heure, minute):
        t = time.mktime((2026, mois, jour, heure, minute, 0, 0, 0, -1))
        os.utime(chemin, (t, t))

    def fichier(chemin, octets, *quand):
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("1;2;3\n" * (octets // 6))
        date(chemin, *quand)

    for nom in ("Bureau", "Téléchargements"):
        os.makedirs(os.path.join(maison, nom))
    # Des projets à importer : deux exemples sous un autre nom, à côté d'un autre workspace, d'un dossier et de fichiers.
    for k, (nom, exemple) in enumerate((("Banc thermique", "DemoCadence"), ("Etalonnage des sondes", "DemoBoucles"))):
        shutil.copytree(os.path.join(ROOT, "examples", exemple), os.path.join(bancs, nom))
        date(os.path.join(bancs, nom), 12, 14 + 4 * k, 16, 20 + 7 * k)
    shutil.copytree(os.path.join(ROOT, "examples", "DemoSequence"), os.path.join(bancs, "Essais 2025", "Sequence de test"))
    date(os.path.join(bancs, "Essais 2025"), 1, 9, 11, 5)
    fichier(os.path.join(bancs, "Notices", "sonde PT100.txt"), 2400, 12, 9, 8, 30)
    date(os.path.join(bancs, "Notices"), 12, 9, 8, 30)
    fichier(os.path.join(bancs, "inventaire.csv"), 5200, 12, 21, 17, 48)
    fichier(os.path.join(bancs, "lisez-moi.txt"), 900, 10, 2, 9, 12)

    ancien = os.environ.get("HOME")
    os.environ["HOME"] = maison                    # le serveur hérite de l'environnement à son lancement
    try:
        srv2 = Server(workspace=atelier).start()
    finally:
        if ancien is None:
            del os.environ["HOME"]
        else:
            os.environ["HOME"] = ancien
    try:
        # Un projet dont les blocs attendent des chemins : un fichier à lire, un fichier à écrire, un dossier.
        projet = make_project(atelier, {"Main": (
            [const("n1", "string", "donnees/mesures.csv", 70, 70), node("n2", "file.read", 300, 60),
             const("n3", "string", "rapports/bilan.txt", 300, 130), node("n4", "file.write", 520, 110),
             rd("n5", "v1", 70, 240), const("n6", "string", "*.csv", 200, 290), node("n7", "file.list", 300, 230),
             node("n8", "console.print", 520, 230)],
            [wire(1, ("n1", "out"), ("n2", "p")), wire(2, ("n2", "out"), ("n4", "text")), wire(3, ("n3", "out"), ("n4", "p")),
             wire(4, ("n5", "out"), ("n7", "p")), wire(5, ("n6", "out"), ("n7", "pattern")), wire(6, ("n7", "files"), ("n8", "x"))],
            [var("v1", "dossier", "string", "in", "donnees")])}, name="Releves")
        fichier(os.path.join(projet, "donnees", "2026-11", "mesures.csv"), 15000, 11, 30, 18, 2)
        date(os.path.join(projet, "donnees", "2026-11"), 11, 30, 18, 2)
        fichier(os.path.join(projet, "donnees", "etalonnage.csv"), 3100, 12, 4, 10, 15)
        fichier(os.path.join(projet, "donnees", "mesures.csv"), 18400, 12, 22, 14, 37)
        fichier(os.path.join(projet, "donnees", "notes du banc.txt"), 1300, 12, 19, 9, 4)
        fichier(os.path.join(projet, "donnees", "sondes.ini"), 400, 12, 4, 10, 20)     # pas un fichier texte : la boîte le tait
        os.makedirs(os.path.join(projet, "rapports"))

        page = browser.new_context(viewport=taille(1280, 800)).new_page()
        page.goto(srv2.url + "/")
        page.wait_for_selector(".tab.active")
        show(page, "Releves")
        page.locator(".tab.active", has_text="Releves").wait_for()
        page.locator(".path-pick").nth(2).wait_for()                               # deux constantes et une entrée du VI
        page.locator('.node[data-id="n1"] > .body').click(position={"x": 6, "y": 6})     # sa fiche : « Parcourir… »
        page.locator('#inspector [data-key="browse-path"]').wait_for()
        page.mouse.move(640, 560 + HAUT)
        page.wait_for_timeout(200)
        out = os.path.join(ROOT, "docs", "chemins.png")
        page.screenshot(path=out)
        print("capture écrite :", out)

        # Le petit dossier de la constante : le navigateur, réglé pour « Lire un fichier texte », sur le fichier écrit.
        page.locator('.path-pick[data-node="n1"]').click()
        page.locator('.dialog.fb .fb-row.selected[data-name="mesures.csv"]').wait_for()
        page.locator("[data-key=fb-relative]").check()
        page.locator(".fb-note", has_text="Sera écrit").wait_for()
        page.locator(".fb-list").focus()                                           # la sélection, telle qu'on la voit en parcourant
        page.mouse.move(640, page.viewport_size["height"] - 10)
        page.wait_for_timeout(200)
        out = os.path.join(ROOT, "docs", "chemins-navigateur.png")
        page.screenshot(path=out)
        print("capture écrite :", out)
        page.keyboard.press("Escape")
        page.locator(".dialog.fb").wait_for(state="detached")

        # « Importer un projet » : un projet et un workspace portent leur marque, le projet choisi dit ce qu'il deviendra.
        page.locator("#btn-workspace-menu").click()
        page.locator(".menu-item", has_text="Importer un projet").click()
        page.locator(".dialog.fb .fb-crumb.here").wait_for()
        page.locator('.fb-place[data-id="documents"]').click()
        page.locator('.fb-row[data-name="Bancs"]').dblclick()
        page.locator('.fb-row[data-name="Banc thermique"]').click()
        page.locator(".fb-note", has_text="est un projet Filaire").wait_for()
        page.mouse.move(640, page.viewport_size["height"] - 10)
        page.wait_for_timeout(200)
        out = os.path.join(ROOT, "docs", "navigateur.png")
        page.screenshot(path=out)
        print("capture écrite :", out)
        page.keyboard.press("Escape")
    finally:
        srv2.stop()

    # Le code textuel (après la 0.62). DemoTextuel exécuté, son histogramme dans la console ; à gauche, tous ses fichiers.
    page = browser.new_context(viewport=taille(1440, 900)).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    if page.locator('.tree-row.file-row[data-project="DemoTextuel"]').count() == 0:
        page.locator('.tree-row.project[data-project="DemoTextuel"] .tree-name').click()
    page.locator("#sel-project").select_option("DemoTextuel")
    source = page.locator('.tree-row.file-row[data-project="DemoTextuel"][data-file="measurements/statistics.cpp"]')
    source.click()
    page.locator('.fp [data-key="fp-text"]').wait_for()
    page.locator("#palette-title").click()                                          # le volet des bibliothèques, replié
    page.locator('.tree-row.project[data-project="DemoTextuel"]').evaluate("(n) => n.scrollIntoView({ block: 'start' })")
    page.locator(".field.args").fill("code/data/temperatures.csv 8")
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)
    page.locator(".sym-row", has_text="summarize").first.click()
    page.wait_for_timeout(400)
    out = os.path.join(ROOT, "docs", "projet-textuel.png")
    page.screenshot(path=out)
    print("capture écrite :", out)
    # L'explorateur de bibliothèques : std::find, sa fiche, un champ par paramètre, et l'appel tel qu'il s'écrira.
    page.locator("#palette-title").click()
    page.locator("#tree-panel .panel-title").click()
    page.locator(".bib-tree .sec-title", has_text="C++").first.click()
    page.locator(".bib-group", has_text="Algorithmes").first.click()
    page.locator(".bib-group", has_text="Chercher").first.click()
    page.locator(".bib-row", has_text="std::find").first.click()
    for champ, valeur in (("first", "values.begin()"), ("last", "values.end()"), ("value", "0.0")):
        page.locator(f'[data-key="bib-{champ}"]').fill(valeur)
    page.locator('[data-key="bib-target"]').fill("const auto zero")
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "explorateur.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # L'IHM d'un projet textuel (après la 0.62) : l'onglet « IHM » de DemoIHMTextuelle, la glissière « Consigne » choisie, sa fiche.
    editeur = browser.new_context(viewport=taille(1660, 960), device_scale_factor=2).new_page()
    editeur.goto(srv.url + "/")
    editeur.wait_for_selector(".tab.active")
    editeur.locator("#sel-project").select_option("DemoIHMTextuelle")                # le projet actif se déplie de lui-même
    editeur.locator('.tree-row.view[data-project="DemoIHMTextuelle"]').click()
    editeur.locator('.vd-sheet .vue-item[data-key="Trend"]').wait_for()
    editeur.locator('.vd-sheet .vue-item[data-key="Setpoint"]').click(position={"x": 4, "y": 4})
    editeur.locator('#inspector [data-key="vi-constant"]', has_text="UI_SETPOINT").wait_for()
    editeur.locator('.tree-row.project[data-project="DemoIHMTextuelle"]').evaluate("(n) => n.scrollIntoView({ block: 'start' })")
    editeur.mouse.move(1650, 950)
    editeur.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "ihm-textuelle.png")
    editeur.screenshot(path=out)
    print("capture écrite :", out)
    # Le programme : le four rejoint 60 °C, sa consigne de départ, puis 120 °C, celle d'un programme choisi dans la liste.
    code, res = srv.post("/api/build", {"project": "DemoIHMTextuelle", "run": False})
    assert code == 200 and res.get("job"), res
    job, _ = srv.wait_job(timeout=300)
    assert job["ok"], job
    programme = subprocess.Popen([os.path.join(workspace, "DemoIHMTextuelle", "build", "bin", "DemoIHMTextuelle" + (".exe" if os.name == "nt" else ""))], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.PIPE, text=True, env=dict(os.environ, FILAIRE_IHM_BROWSER="aucun"))
    try:
        adresse = re.match(r"IHM : (http://\S+)", programme.stderr.readline()).group(1)
        fenetre = browser.new_context(viewport={"width": 940, "height": 560}, device_scale_factor=2).new_page()
        fenetre.goto(adresse)
        fenetre.locator("#Power").get_by_role("switch").click()
        fenetre.locator("#Log", has_text="La consigne est atteinte.").wait_for(timeout=60000)
        fenetre.locator("#Program select").select_option(index=2)
        fenetre.wait_for_function("document.querySelector('#Log').textContent.split('La consigne est atteinte.').length === 3", timeout=60000)
        fenetre.mouse.move(930, 555)
        fenetre.wait_for_timeout(2500)
        out = os.path.join(ROOT, "docs", "ihm-textuelle-programme.png")
        fenetre.screenshot(path=out)
        print("capture écrite :", out)
        fenetre.close(run_before_unload=True)                                        # la fenêtre fermée, le programme finit
        programme.wait(20)
    finally:
        if programme.poll() is None:
            programme.kill()
    browser.close()
