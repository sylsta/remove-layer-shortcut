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
un groupe ou sortie d'un groupe.

Chaque groupe, à toute profondeur, affiche le même bouton, avec l'info-bulle
*Supprimer le groupe*. Il est ajouté aux groupes déjà présents dans le
projet, aux nouveaux groupes, et suit un groupe déplacé dans l'arbre.

Les [paramètres](settings.md) permettent de ne garder les boutons que sur les
couches ou que sur les groupes, et de les retirer de certains types de
couches.

D'autres extensions, et QGIS lui-même, peuvent afficher des indicateurs au
même endroit (par exemple le crayon d'une couche en cours d'édition, ou
l'entonnoir d'une couche filtrée) : le bouton se place simplement à côté.

## Supprimer une couche

1. Cliquer sur le bouton de la couche.
2. Répondre, le cas échéant, aux questions que QGIS poserait pour la même
   couche (voir plus bas). La plupart du temps, il n'y a que la confirmation.
3. La couche disparaît du panneau **Couches** et du projet, et la barre
   d'état affiche *1 entrée de légende supprimée.*

Le bouton supprime l'entrée cliquée. Si la même couche apparaît plusieurs
fois dans l'arbre des couches, ses autres entrées restent, et la couche
aussi, exactement comme avec la commande de QGIS.

## Supprimer un groupe

1. Cliquer sur le bouton du groupe.
2. Répondre, le cas échéant, aux questions que QGIS poserait pour le même
   groupe.
3. Le groupe disparaît avec toutes ses couches et ses sous-groupes, et la
   barre d'état affiche *1 entrée de légende supprimée.*

Les vérifications portent sur toutes les couches du groupe, sous-groupes
compris, avant toute suppression : si une seule couche ne peut pas être
supprimée (requise, modifications conservées par **Annuler**, tâche en
cours), le groupe entier reste. Une couche qui apparaît aussi hors du groupe
reste dans le projet, affichée par son autre entrée. Un groupe vide est
supprimé sans confirmation, comme dans QGIS.

## Supprimer la sélection

Sélectionner plusieurs couches ou groupes dans le panneau **Couches** (par
<kbd>Ctrl</kbd>+clic ou ++shift+++clic), puis cliquer sur le bouton de
**l'une des entrées sélectionnées** : toutes les entrées sélectionnées sont
supprimées ensemble, comme avec la commande *Supprimer la couche/groupe* de
QGIS (<kbd>Ctrl</kbd>+<kbd>D</kbd>).

- La confirmation est demandée une seule fois pour toutes (*Supprimer 3
  entrées de légende ?*).
- Les vérifications portent sur toutes les couches de la sélection, y
  compris celles des groupes sélectionnés, avant toute suppression : si
  l'une d'elles arrête la suppression, toutes les entrées sélectionnées
  restent, et la sélection est rétablie.
- Une couche sélectionnée avec son propre groupe part avec le groupe.

Un clic sur le bouton d'une entrée **non** sélectionnée ne supprime que
cette entrée, sans toucher à la sélection. Pour que chaque bouton ne
supprime que sa propre entrée, décocher **Un clic sur le bouton d'une entrée
sélectionnée supprime toute la sélection** dans les
[paramètres](settings.md#selection).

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

Avant de supprimer la couche ou le groupe, le plugin applique les mêmes vérifications que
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

Pour un groupe, les vérifications s'appliquent à chacune de ses couches.
Lorsque l'une d'elles arrête la suppression, la couche, ou le groupe entier,
reste dans le projet, avec ses modifications. La page [Garde-fous](safeguards.md) décrit chacune
d'elles, avec les fenêtres qui peuvent s'afficher.

## Annuler

QGIS ne peut pas annuler la suppression d'une couche, avec le plugin comme
avec sa propre commande. Pour retrouver une couche supprimée, l'ajouter de
nouveau (depuis le panneau **Explorateur**, ou par **Couche > Ajouter une
couche**), ou rouvrir le projet sans l'enregistrer.
