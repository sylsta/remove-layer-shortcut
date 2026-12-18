# Contributing Guidelines

First off, thanks for considering to contribute to this project!

These are mostly guidelines, not rules. Use your best judgment, and feel free
to propose changes to this document in a merge request.

## Where to contribute

The main repository is on GitLab Huma-Num:
<https://gitlab.huma-num.fr/sthery/remove-layer-shortcut>. Open issues and
merge requests there.

The GitHub repository (<https://github.com/sylsta/remove-layer-shortcut>) is a
mirror, overwritten by the GitLab CI at every push to `main`: anything pushed
directly to GitHub is lost.

## Supported versions

The plugin supports **QGIS 3.34 to 4.99**, that is both Qt5 (QGIS 3) and Qt6
(QGIS 4). Every change must work in both:

- import Qt through `qgis.PyQt` only, never `PyQt5` / `PyQt6` directly (the
  flake8-qgis rules of the git hooks catch it);
- use the scoped names of the Qt and QGIS enums
  (`Qt.KeyboardModifier.ShiftModifier`, `QMessageBox.StandardButton.Ok`,
  `Qgis.MessageLevel.Warning`...): PyQt6 has no unscoped ones;
- check how QGIS behaves in its **source code** (branches `release-3_34`,
  `release-3_44`, `release-4_x` and `master` of
  <https://github.com/qgis/QGIS>), not from memory, and say in the code
  comments which sources were read.

## Development environment

> Typical commands on Linux. QGIS must be installed: the tests and the IDE need
> its Python bindings (PyQGIS).

1. Create a virtual environment that sees PyQGIS, with
   [qgis-venv-creator](https://pypi.org/project/qgis-venv-creator/):

    ```sh
    python3 -m pip install --user qgis-venv-creator
    create-qgis-venv --venv-name .venv
    . .venv/bin/activate
    ```

1. Install the development and test dependencies:

    ```sh
    python -m pip install -U -r requirements/development.txt
    python -m pip install -U -r requirements/testing.txt
    ```

1. Install the git hooks (see below):

    ```sh
    pre-commit install
    ```

1. Make QGIS load the plugin from the repository, for instance by setting the
   `QGIS_PLUGINPATH` environment variable to the root of the repository in
   *Settings > Options > System > Environment*, or by linking the
   `remove_layer_shortcut/` folder into the `python/plugins/` folder of your
   QGIS profile. Then enable the plugin in the plugin manager.

The `.vscode/` folder holds the recommended extensions, settings, tasks and a
`QGIS debugpy` launch configuration for Visual Studio Code.

## Git hooks

We use git hooks through [pre-commit](https://pre-commit.com/) to enforce and
automatically check some "rules". Please install them (`pre-commit install`)
before to push any commit.

See the relevant configuration file: `.pre-commit-config.yaml`. The GitLab CI
runs the same hooks on every file (`pre-commit run --all-files`): a commit that
does not pass them fails the pipeline and is never mirrored nor published.

## Code Style

Make sure your code *roughly* follows
[PEP-8](https://www.python.org/dev/peps/pep-0008/) and keeps things consistent
with the rest of the code:

- comments and docstrings: in English, and **verbose**. Explain *why* the code
  does what it does, which QGIS behaviour it reproduces, and where in the QGIS
  sources that behaviour was checked;
- docstrings:
  [sphinx-style](https://sphinx-rtd-tutorial.readthedocs.io/en/latest/docstrings.html#the-sphinx-docstring-format);
- formatting: [black](https://black.readthedocs.io/) (88 columns) is used to
  automatically format the code without debate;
- sorted imports: [isort](https://pycqa.github.io/isort/) (profile black);
- static analysis: [flake8](https://flake8.pycqa.org/en/latest/) with
  [flake8-qgis](https://github.com/GispoCoding/flake8-qgis), and
  [ruff](https://docs.astral.sh/ruff/) (rules in `pyproject.toml`).
- license: every Python file starts with the line
  `# SPDX-License-Identifier: GPL-3.0-or-later` (after the shebang line, if
  any). The plugin is distributed under the GNU GPL version 3 or later, and
  a unit test checks that no file is left without this line.

The configuration of these tools is in `setup.cfg` (flake8, isort, pytest,
coverage, qgis-plugin-ci) and `pyproject.toml` (ruff).

## Tests

```sh
# tests that do not need QGIS (metadata, changelog...)
python -m pytest -p no:qgis tests/unit

# tests in QGIS (pytest-qgis starts a QGIS application without display)
QT_QPA_PLATFORM=offscreen python -m pytest tests/qgis
```

The GitLab CI runs the QGIS tests in the official QGIS Docker images 3.34 and
3.44 (Qt5) and 4.2 (Qt6). To run them the same way on your computer:

```sh
docker run --rm -v "$PWD":/src -w /src -e QT_QPA_PLATFORM=offscreen qgis/qgis:4.2 \
    sh -c "python3 -m venv --system-site-packages /tmp/venv \
        && . /tmp/venv/bin/activate \
        && pip install -r requirements/testing.txt \
        && python3 -m pytest tests/qgis -p no:cacheprovider"
```

A known gap that a future change will fix is marked with
`pytest.mark.xfail(strict=True)`: the test fails loudly as soon as the gap is
fixed, so that the marker is removed.

## Translations

The plugin's interface is translated by hand with the Qt tools; the compiled
`.qm` files are committed next to their `.ts` sources in
`remove_layer_shortcut/resources/i18n/`.

1. After adding, renaming or removing a module, update the translation
   profile:

    ```sh
    python scripts/generate_translation_profile.py
    ```

1. Extract the strings into the `.ts` files (`pylupdate5` with QGIS 3,
   `pylupdate6` with QGIS 4), translate them with Qt Linguist, then compile
   them with `lrelease`.

Most user-visible texts are borrowed from QGIS itself (same strings, same
translation contexts as the native "Remove Layer" command): they are
translated in every language of QGIS and need no work here.

## Documentation

The user documentation is in `docs/`, written in Markdown for
[MkDocs](https://www.mkdocs.org/), in English (`page.md`) and French
(`page.fr.md`). It is published on Read the Docs. Preview it locally with:

```sh
python -m pip install -r requirements/documentation.txt
mkdocs serve
```

The GitLab CI builds it with `mkdocs build --strict`: a dead link or a missing
French page fails the pipeline.

## Changelog and releases

Describe every user-visible change in [CHANGELOG.md](CHANGELOG.md), under
`## Unreleased`. Releasing is described in [PUBLISHING.md](PUBLISHING.md).
