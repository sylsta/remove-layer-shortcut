# Contribuer

Remove Layer Shortcut est développé sur
[GitLab Huma-Num](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut).
Le [dépôt GitHub](https://github.com/sylsta/remove-layer-shortcut) en est
un miroir : ne pas y ouvrir de pull requests, mais y signaler les bogues et
proposer les idées dans son gestionnaire de tickets.

## Signaler un bogue ou proposer une idée

Ouvrir un ticket dans le
[gestionnaire de tickets](https://github.com/sylsta/remove-layer-shortcut/issues),
en indiquant les versions de QGIS et du plugin, le système d'exploitation et
les étapes qui mènent au problème. Une capture d'écran de la fenêtre ou de la
barre de messages aide.

## Traduire le plugin

Les textes propres au plugin sont peu nombreux (l'info-bulle du bouton et un
avertissement) : une nouvelle langue prend quelques minutes. Les fenêtres
reprises de QGIS ne demandent aucun travail : QGIS les traduit.

Les fichiers de traduction sont des fichiers Qt `.ts`, dans
`remove_layer_shortcut/resources/i18n/` ; ils se modifient avec Qt Linguist
ou n'importe quel éditeur de texte. Les étapes (extraction avec pylupdate,
compilation avec lrelease, nouvelle langue) sont décrites dans la section
*Translations* de
[CONTRIBUTING.md](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/blob/main/CONTRIBUTING.md#translations)
(en anglais). Sans connaissance de git, ouvrir un ticket avec les
traductions : elles seront ajoutées pour vous.

## Améliorer la documentation

Cette documentation est écrite en Markdown pour
[MkDocs](https://www.mkdocs.org/), dans `docs/` : une page en anglais
(`page.md`) et une page en français (`page.fr.md`) pour chaque sujet. Toute
modification doit être faite dans les deux langues. Pour la prévisualiser :

```sh
python -m pip install -r requirements/documentation.txt
mkdocs serve
```

La CI GitLab et Read the Docs la construisent avec `mkdocs build --strict` :
un lien mort ou une page française manquante fait échouer la construction.

## Modifier le code

[CONTRIBUTING.md](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/blob/main/CONTRIBUTING.md)
(en anglais) décrit l'environnement de développement, le style de code
(black, isort, ruff et flake8, lancés par pre-commit), les tests (tests
unitaires, et tests QGIS dans les images Docker officielles de QGIS 3.34,
3.44 et 4.2) et les règles du projet : compatibilité QGIS 3 (Qt5) et QGIS 4
(Qt6), comportements de QGIS vérifiés dans ses sources, commentaires
détaillés en anglais.
[PUBLISHING.md](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/blob/main/PUBLISHING.md)
décrit la publication d'une version.

En contribuant, vous acceptez que votre contribution soit distribuée sous la
licence du plugin, la GNU GPL version 3 ou ultérieure.
