# Utilisation

## Le bouton

Une fois le plugin activé, chaque couche du panneau **Couches** affiche un
petit bouton *Supprimer la couche* à droite de son nom. Il porte l'icône de
la commande *Supprimer la couche* de QGIS (prise dans le thème actif de
QGIS) et l'info-bulle *Supprimer la couche*.

Le bouton est ajouté à tous les types de couches (vecteur, raster, maillage,
nuage de points, tuiles vectorielles, annotations…), aux couches déjà
présentes dans le projet au démarrage du plugin, et à chaque couche ajoutée
ensuite. Il suit la couche lorsqu'elle est déplacée dans l'arbre, placée dans
un groupe ou sortie d'un groupe. Les groupes n'ont pas de bouton : pour
supprimer un groupe entier, utiliser la commande de QGIS.

D'autres extensions, et QGIS lui-même, peuvent afficher des indicateurs au
même endroit (par exemple le crayon d'une couche en cours d'édition, ou
l'entonnoir d'une couche filtrée) : le bouton se place simplement à côté.

## Supprimer une couche

1. Cliquer sur le bouton de la couche.
2. Répondre, le cas échéant, aux questions que QGIS poserait pour la même
   couche (voir plus bas). La plupart du temps, il n'y a que la confirmation.
3. La couche disparaît du panneau **Couches** et du projet, et la barre
   d'état affiche *1 entrée de légende supprimée.*

Si la même couche apparaît plusieurs fois dans l'arbre des couches, elle est
retirée du projet : toutes ses entrées disparaissent.

## Éviter la confirmation

Par défaut, QGIS demande *Supprimer 1 entrée de légende ?* avant de
supprimer une couche. Il y a deux façons d'éviter cette question, exactement
comme avec la commande de QGIS :

- maintenir ++shift++ enfoncée pendant le clic : la couche est supprimée sans
  question, cette fois seulement ;
- décocher **Préférences > Options > Général > Fichiers projet > Demander une
  confirmation lorsqu'une couche va être ôtée** : ni QGIS ni le plugin ne
  posent plus la question.

Les autres garde-fous s'appliquent toujours : une couche requise n'est
jamais supprimée, et les modifications non enregistrées ne sont jamais
perdues.

## Ce qui peut empêcher une suppression

Avant de supprimer la couche, le plugin applique les mêmes vérifications que
la commande native de QGIS, dans le même ordre :

1. une couche marquée comme *requise* par le projet ne peut pas être
   supprimée ;
2. si la couche est en cours d'édition avec des modifications non
   enregistrées, QGIS demande s'il faut les enregistrer, les abandonner ou
   annuler la suppression ;
3. une couche utilisée par une tâche en cours (export, algorithme de
   traitement…) ne peut pas être supprimée ;
4. QGIS demande confirmation, sauf s'il a été configuré pour ne pas le faire
   (voir plus haut).

Lorsque l'une d'elles arrête la suppression, la couche reste dans le projet,
avec ses modifications. La page [Garde-fous](safeguards.md) décrit chacune
d'elles, avec les fenêtres qui peuvent s'afficher.

## Annuler

QGIS ne peut pas annuler la suppression d'une couche, avec le plugin comme
avec sa propre commande. Pour retrouver une couche supprimée, l'ajouter de
nouveau (depuis le panneau **Explorateur**, ou par **Couche > Ajouter une
couche**), ou rouvrir le projet sans l'enregistrer.
