# Paramètres

Le plugin a sa propre page dans les options de QGIS. L'ouvrir par
**Extensions > Remove Layer Shortcut > Paramètres**, ou par **Préférences >
Options…** puis la page **Remove Layer Shortcut** dans la liste de gauche.

Les paramètres sont enregistrés dans le profil utilisateur de QGIS à la
fermeture de la fenêtre **Options** par **OK**, et s'appliquent aussitôt :
les boutons apparaissent ou disparaissent dans le panneau **Couches** sans
redémarrer QGIS. **Annuler** conserve les paramètres précédents.

## Boutons de suppression dans le panneau des couches

Choisir les entrées du panneau **Couches** qui affichent un bouton :

- **Sur les couches et les groupes** (par défaut) : toutes les couches et
  tous les groupes ;
- **Sur les couches seulement** : les groupes n'ont pas de bouton ;
- **Sur les groupes seulement** : les couches n'ont pas de bouton.

## Types de couches sans bouton

Cocher les types de couches qui ne doivent pas afficher de bouton : couches
vecteur, raster, maillage, tuiles vectorielles, nuage de points, scènes 3D
tuilées, annotations et couches d'extension. Aucun n'est coché par défaut.
Cette partie est grisée lorsque seuls les groupes ont un bouton.

Une couche d'un type exclu perd seulement son propre bouton. Elle est
toujours supprimée avec son groupe, ou avec la sélection (voir plus bas),
avec les mêmes [garde-fous](safeguards.md) que toutes les autres couches,
exactement comme avec la commande *Supprimer la couche/groupe* de QGIS.

## Sélection

**Un clic sur le bouton d'une entrée sélectionnée supprime toute la
sélection** (coché par défaut) : lorsque l'on clique sur le bouton d'une
couche ou d'un groupe qui fait partie d'une sélection de plusieurs entrées
dans le panneau **Couches**, toutes les entrées sélectionnées sont
supprimées, comme le fait la commande *Supprimer la couche/groupe* de QGIS
(<kbd>Ctrl</kbd>+<kbd>D</kbd>). Voir
[Supprimer la sélection](usage.md#supprimer-la-selection).

Le décocher pour que chaque bouton ne supprime que sa propre entrée, quelle
que soit la sélection.

## Aide et paramètres par défaut

- **Aide** ouvre cette documentation, en français lorsque QGIS est en
  français.
- **Rétablir les paramètres par défaut** remet les valeurs par défaut dans la
  page ; elles sont enregistrées au clic sur **OK**.

**Extensions > Remove Layer Shortcut > Aide** ouvre aussi cette
documentation.
