# Installation

## Prérequis

- QGIS 3.34 ou plus récent : QGIS 3 (Qt5) à partir de 3.34, ou QGIS 4 (Qt6).
  Le plugin est testé par son intégration continue dans QGIS 3.34, 3.44 et
  4.2.
- Aucune autre extension ni bibliothèque Python supplémentaire.

## Depuis le gestionnaire d'extensions de QGIS (recommandé)

1. Dans QGIS, ouvrir **Extensions > Installer/Gérer les extensions**.
2. Dans l'onglet **Toutes**, rechercher *Remove Layer Shortcut*.
3. Le sélectionner et cliquer sur **Installer l'extension**.

Le plugin est activé immédiatement : un bouton apparaît à côté de chaque
couche du panneau **Couches** (voir [Utilisation](usage.md)). Aucun
redémarrage n'est nécessaire.

QGIS recherche les nouvelles versions de ses extensions au démarrage ; pour
mettre à jour le plugin manuellement, ouvrir l'onglet **Mises à jour
disponibles** de la même fenêtre et cliquer sur **Mettre à jour l'extension**.

## Depuis un fichier ZIP

Cette méthode sert sur un ordinateur sans accès au dépôt d'extensions de
QGIS, ou pour tester une version qui n'est pas encore publiée.

1. Télécharger le fichier `remove_layer_shortcut.X.Y.Z.zip` de la version
   voulue, depuis les
   [versions publiées du dépôt GitLab](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/releases)
   ou depuis la
   [page du plugin sur plugins.qgis.org](https://plugins.qgis.org/plugins/remove_layer_shortcut/).
2. Dans QGIS, ouvrir **Extensions > Installer/Gérer les extensions**, puis
   l'onglet **Installer depuis un ZIP**.
3. Choisir le fichier ZIP et cliquer sur **Installer l'extension**.

!!! warning "Attention"
    QGIS prévient qu'installer une extension depuis une source non fiable
    peut présenter un risque de sécurité. N'installer que des fichiers ZIP
    provenant des deux emplacements ci-dessus.

## Désactiver ou désinstaller

- Pour **désactiver** le plugin sans le supprimer, le décocher dans l'onglet
  **Installées** de **Extensions > Installer/Gérer les extensions**. Les
  boutons disparaissent aussitôt ; le recocher pour les retrouver.
- Pour le **désinstaller**, le sélectionner dans l'onglet **Installées** et
  cliquer sur **Désinstaller**.

Aucune de ces actions ne modifie vos projets : le plugin n'y enregistre rien.

## Langue

Le plugin suit la langue de l'interface de QGIS (**Préférences > Options >
Général > Traduction de l'interface utilisateur**). Ses propres textes
existent en anglais et en français ; les fenêtres qu'il reprend de QGIS
s'affichent dans toutes les langues dans lesquelles QGIS est traduit. Après
un changement de langue, redémarrer QGIS.
