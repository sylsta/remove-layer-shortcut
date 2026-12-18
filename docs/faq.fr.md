# FAQ

## Je ne vois aucun bouton à côté de mes couches

- Vérifier que le plugin est activé : il doit être coché dans l'onglet
  **Installées** de **Extensions > Installer/Gérer les extensions**.
- Vérifier la version de QGIS (**Aide > À propos**) : le plugin nécessite
  QGIS 3.34 ou plus récent. Avec un QGIS plus ancien, le gestionnaire
  d'extensions ne le propose pas.
- Si le panneau **Couches** est très étroit, l'élargir : le bouton est
  dessiné à droite du nom de la couche.

## Le bouton n'a rien supprimé

L'un des [garde-fous](safeguards.md) a arrêté la suppression : la couche est
requise par le projet, la question sur les modifications non enregistrées a
été annulée, une tâche utilise la couche, ou la confirmation a été annulée.
Dans chaque cas, QGIS indique pourquoi dans une fenêtre ou dans la barre de
messages.

## Comment supprimer des couches sans confirmation à chaque fois ?

Maintenir ++shift++ enfoncée pendant le clic, ou décocher **Préférences >
Options > Général > Fichiers projet > Demander une confirmation lorsqu'une
couche va être ôtée**. Voir
[Éviter la confirmation](usage.md#eviter-la-confirmation).

## Peut-on récupérer une couche supprimée ?

Pas avec un *annuler* : QGIS ne peut pas annuler la suppression d'une
couche. Ajouter de nouveau la couche, ou rouvrir le projet sans
l'enregistrer.

## La source de données est-elle supprimée ?

Non. Comme la commande *Supprimer la couche* de QGIS, le plugin retire
seulement la couche du projet : le fichier, la table de la base de données ou
le service web ne sont pas touchés. Seules les modifications non enregistrées
sont en jeu, et le plugin ne les perd jamais sans demander.

## Le plugin peut-il supprimer plusieurs couches ou un groupe d'un coup ?

Un groupe, oui : son bouton supprime le groupe avec toutes ses couches et
ses sous-groupes (voir [Supprimer un groupe](usage.md#supprimer-un-groupe)).
Plusieurs couches qui ne sont pas dans le même groupe, non : chaque bouton
supprime sa propre entrée. Les sélectionner dans le panneau **Couches** et
utiliser la commande *Supprimer la couche/groupe* de QGIS
(<kbd>Ctrl</kbd>+<kbd>D</kbd>), qui applique les mêmes garde-fous.

## Le bouton du groupe a supprimé le groupe, mais l'une de ses couches est encore chargée

Cette couche apparaît aussi ailleurs dans l'arbre des couches. Comme QGIS, le
plugin ne retire du projet que les couches qui n'ont plus aucune entrée dans
l'arbre.

## Pourquoi certains textes sont-ils en anglais quand QGIS est dans une autre langue ?

Les textes propres au plugin n'existent qu'en anglais et en français. Les
fenêtres qu'il reprend de QGIS (confirmation, modifications non
enregistrées, couches requises, tâches en cours) sont traduites dans toutes
les langues de QGIS. Les traductions du plugin dans d'autres langues sont les
bienvenues : voir [Contribuer](contributing.md).

## Le plugin fonctionne-t-il avec QGIS 4 ?

Oui. Le plugin prend en charge QGIS 3.34 à 4.99, avec Qt5 (QGIS 3) et Qt6
(QGIS 4) ; ses tests s'exécutent dans QGIS 3.34, 3.44 et 4.2.

## Où signaler un bogue ou demander une fonctionnalité ?

Dans le
[gestionnaire de tickets du dépôt GitLab](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/issues).
Merci d'indiquer les versions de QGIS et du plugin, votre système
d'exploitation et les étapes qui mènent au problème.
