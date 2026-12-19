# FAQ

## Je ne vois aucun bouton à côté de mes couches

- Vérifier que le plugin est activé : il doit être coché dans l'onglet
  **Installées** de **Extensions > Installer/Gérer les extensions**.
- Vérifier la version de QGIS (**Aide > À propos**) : le plugin nécessite
  QGIS 3.34 ou plus récent. Avec un QGIS plus ancien, le gestionnaire
  d'extensions ne le propose pas.
- Si le panneau **Couches** est très étroit, l'élargir : le bouton est
  dessiné à droite du nom de la couche.
- Vérifier les [paramètres](settings.md) : les boutons peuvent être réservés
  aux groupes, ou retirés de certains types de couches.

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

## Pourquoi le plugin pose-t-il une question sur mes modifications alors que QGIS n'en pose pas ?

Seulement dans un projet réglé sur **Groupes de transactions automatiques**
(**Projet > Propriétés… > Sources de données > Mode de transaction**). Dans ce
mode, la commande *Supprimer la couche* de QGIS supprime sans demander une
couche modifiée qui n'appartient à aucun groupe de transactions (couche
mémoire, shapefile, CSV…), et ses modifications sont perdues. Le plugin pose
volontairement la question *Enregistrer / Ignorer / Annuler* à la place (voir
[Groupes de transactions](safeguards.md#groupes-de-transactions)).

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

Oui. Le bouton d'un groupe supprime le groupe avec toutes ses couches et ses
sous-groupes (voir [Supprimer un groupe](usage.md#supprimer-un-groupe)).
Pour supprimer plusieurs couches ou groupes, les sélectionner dans le
panneau **Couches**, puis cliquer sur le bouton de l'un d'eux : toute la
sélection est supprimée, avec les mêmes garde-fous (voir
[Supprimer la sélection](usage.md#supprimer-la-selection)).

## J'ai cliqué sur le bouton d'une couche et plusieurs couches ont été supprimées

La couche faisait partie d'une sélection de plusieurs entrées : le bouton
supprime alors toute la sélection, comme la commande *Supprimer la
couche/groupe* de QGIS. Pour ne supprimer que cette couche, cliquer d'abord
dessus (elle devient la seule entrée sélectionnée), ou décocher **Un clic
sur le bouton d'une entrée sélectionnée supprime toute la sélection** dans
les [paramètres](settings.md#selection).

## Peut-on masquer les boutons des groupes, ou de certaines couches ?

Oui, dans les [paramètres](settings.md) : boutons sur les couches et les
groupes, sur les couches seulement ou sur les groupes seulement, et types de
couches sans bouton.

## Le bouton du groupe a supprimé le groupe, mais l'une de ses couches est encore chargée

Cette couche apparaît aussi ailleurs dans l'arbre des couches. Comme QGIS, le
plugin ne retire du projet que les couches qui n'ont plus aucune entrée dans
l'arbre.

## Pourquoi certains textes sont-ils en anglais quand QGIS est dans une autre langue ?

Les textes propres au plugin existent en anglais, français, portugais,
espagnol, italien, chinois (simplifié), arabe et russe ; dans toute autre
langue, ils s'affichent en anglais. Les
fenêtres qu'il reprend de QGIS (confirmation, modifications non
enregistrées, couches requises, tâches en cours) sont traduites dans toutes
les langues de QGIS. Les traductions du plugin dans d'autres langues sont les
bienvenues : voir [Contribuer](contributing.md).

## Le plugin fonctionne-t-il avec QGIS 4 ?

Oui. Le plugin prend en charge QGIS 3.34 à 4.99, avec Qt5 (QGIS 3) et Qt6
(QGIS 4) ; ses tests s'exécutent dans QGIS 3.34, 3.44 et 4.2.

## Où signaler un bogue ou demander une fonctionnalité ?

Dans le
[gestionnaire de tickets du dépôt GitHub](https://github.com/sylsta/remove-layer-shortcut/issues).
Merci d'indiquer les versions de QGIS et du plugin, votre système
d'exploitation et les étapes qui mènent au problème.
