# Utilisation

Une fois le plugin activé, une icône *Supprimer la couche* apparaît à côté
de chaque couche du panneau **Couches**. Cliquer dessus retire la couche du
projet.

Avant de supprimer la couche, le plugin applique les mêmes vérifications
que la commande native de QGIS :

- une couche marquée comme *requise* (**Projet > Propriétés > Sources de
  données**) ne peut pas être supprimée ;
- si la couche est en cours d'édition avec des modifications non
  enregistrées, QGIS demande s'il faut les enregistrer, les abandonner ou
  annuler la suppression ;
- une couche utilisée par une tâche en cours ne peut pas être supprimée ;
- QGIS demande confirmation, sauf si cela a été désactivé dans
  **Préférences > Options > Général**, ou si la touche ++shift++ est
  maintenue enfoncée.
