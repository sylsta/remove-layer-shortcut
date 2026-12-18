# Remove Layer Shortcut

**Remove Layer Shortcut** est un petit plugin QGIS qui ajoute un bouton
*Supprimer la couche* à côté de chaque couche et de chaque groupe du panneau
**Couches**, pour retirer une couche, ou un groupe entier avec ses couches, du
projet en un clic, sans passer par un menu.

La suppression est aussi sûre que la commande native *Supprimer la couche*
de QGIS (<kbd>Ctrl</kbd>+<kbd>D</kbd>) : les couches requises sont protégées,
les modifications non enregistrées ne sont jamais perdues, les couches
utilisées par une tâche en cours sont conservées, et QGIS demande confirmation
s'il est configuré pour le faire. Voir [Garde-fous](safeguards.md).

## En bref

- Un bouton par couche et par groupe, à droite de son nom, avec l'icône de
  la commande *Supprimer la couche* de QGIS.
- Les mêmes vérifications et les mêmes fenêtres que QGIS, dans la langue de
  QGIS.
- Un clic sur le bouton d'une entrée sélectionnée supprime toute la
  sélection.
- Maintenir ++shift++ enfoncée pendant le clic évite la confirmation, comme
  dans QGIS.
- [Paramètres](settings.md) : boutons sur les couches, les groupes ou les
  deux, et types de couches sans bouton.
- Compatible avec QGIS 3.34 à 4.99 (QGIS 3 avec Qt5, QGIS 4 avec Qt6), sous
  Windows, macOS et Linux.
- Disponible en anglais et en français.

## Par où continuer

| Je veux…                                          | Lire                              |
| :------------------------------------------------ | :-------------------------------- |
| installer, mettre à jour ou désinstaller le plugin | [Installation](installation.md)   |
| apprendre à utiliser le bouton                    | [Utilisation](usage.md)           |
| savoir ce qui est vérifié avant une suppression   | [Garde-fous](safeguards.md)       |
| choisir où les boutons s'affichent                | [Paramètres](settings.md)         |
| trouver la réponse à une question courante        | [FAQ](faq.md)                     |
| voir les changements de chaque version            | [Historique des versions](changelog.md) |
| signaler un bogue, traduire ou améliorer le code  | [Contribuer](contributing.md)     |

## Remerciements

Ce plugin s'inspire directement du plugin
[Attribute Table Shortcut](https://plugins.qgis.org/plugins/attributeshortcut/)
créé par Angus McBride, dont il reprend la majeure partie du code.

Il est développé par Sylvain Théry (CNRS, UMR 5281 ART-Dev).

## Licence

Remove Layer Shortcut est un logiciel libre, distribué selon les termes de la
[licence publique générale GNU](https://www.gnu.org/licenses/gpl-3.0.fr.html)
(GPL), version 3 ou (à votre choix) toute version ultérieure.
