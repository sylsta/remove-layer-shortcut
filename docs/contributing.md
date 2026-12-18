# Contributing

Remove Layer Shortcut is developed on
[GitLab Huma-Num](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut).
The [GitHub repository](https://github.com/sylsta/remove-layer-shortcut) is
a mirror of it: do not open pull requests there, but report bugs and suggest
ideas in its issue tracker.

## Report a bug or suggest an idea

Open an issue in the
[issue tracker](https://github.com/sylsta/remove-layer-shortcut/issues),
with the versions of QGIS and of the plugin, your operating system, and the
steps that lead to the problem. A screenshot of the dialog or of the message
bar helps.

## Translate the plugin

The plugin's own texts are few (the tooltip of the button and one warning):
a new language takes a few minutes. The dialogs borrowed from QGIS need no
work, QGIS translates them.

The translation files are Qt `.ts` files in
`remove_layer_shortcut/resources/i18n/`; they can be edited with Qt Linguist
or any text editor. The steps (extraction with pylupdate, compilation with
lrelease, new language) are described in the *Translations* section of
[CONTRIBUTING.md](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/blob/main/CONTRIBUTING.md#translations).
If you are not familiar with git, open an issue with your translations: they
will be added for you.

## Improve the documentation

This documentation is written in Markdown for [MkDocs](https://www.mkdocs.org/),
in `docs/`: one English page (`page.md`) and one French page (`page.fr.md`)
for each subject. Every change must be made in both languages. Preview it
with:

```sh
python -m pip install -r requirements/documentation.txt
mkdocs serve
```

The GitLab CI and Read the Docs build it with `mkdocs build --strict`: a dead
link or a missing French page fails the build.

## Change the code

[CONTRIBUTING.md](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/blob/main/CONTRIBUTING.md)
describes the development environment, the code style (black, isort, ruff and
flake8, run by pre-commit), the tests (unit tests, and QGIS tests in the
official QGIS 3.34, 3.44 and 4.2 Docker images) and the rules of the project:
QGIS 3 (Qt5) and QGIS 4 (Qt6) compatibility, behaviours of QGIS checked in
its sources, verbose English comments.
[PUBLISHING.md](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/blob/main/PUBLISHING.md)
describes how a version is released.

By contributing, you agree that your contribution is distributed under the
license of the plugin, the GNU GPL version 3 or later.
