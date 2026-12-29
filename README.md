# Day-Anger Kodi repository

The Kodi add-on repository (`repository.dayanger`): the index and the
add-on archives that Kodi reads when a box installs or updates an add-on.

This is a separate project from the add-ons themselves. The add-on source
lives in its own repository (e.g. `Day-Anger/context.addtolib`); this one
only holds the repository add-on and the published artifacts.

## Layout

```
repository.dayanger/        source of the repository add-on (id repository.dayanger)
tools/build_repo.py         builds the artifacts and the index
tools/gen_index.py          addons/*/addon.xml -> addons.xml (+ .gz, .sha256)
addons/<id>/                built archives (generated, committed)
addons.xml(.gz/.sha256)     index every box reads (generated, committed)
tests/                      checks of the layout and the artifacts
```

## Install in Kodi

1. *Install from zip file* →
   `addons/repository.dayanger/repository.dayanger-1.0.0.zip`.
2. *Install from repository* → *Day-Anger Add-on repository* → the add-on.

The repository index is published through GitHub Pages:
`https://day-anger.github.io/repository.dayanger/addons.xml`
(Pages: branch `master`, folder `/`).

## Build

An add-on publishes itself: a push to `master` in its repository runs
`.github/workflows/publish.yml`, which builds the artifacts here with
`tools/build_repo.py --addon <add-on>` and pushes the result to `master`.
Development branches are not watched; the add-on version in `addon.xml`
is what Kodi compares, so a release has to raise it.

The same can be done by hand:

```
python tools/build_repo.py --addon ../context.addtolib   # publish an add-on
python tools/build_repo.py                              # the repository add-on only
```

The script runs the add-on's own `build_zip.py`, stages
`addons/<addon-id>/<addon-id>-<version>.zip` together with its `.sha256`,
`addon.xml`, `icon.png`, `fanart.jpg` and `changelog-<version>.txt`,
packs the repository add-on itself and regenerates the index.

The layout follows the current official repository add-on (Omega 21 /
Piers 22): the index is served pre-gzipped (`addons.xml.gz`), its sha256
is published in `addons.xml.sha256` and the repository add-on declares
`<checksum verify="sha256">`, `<artdir>` and `<hashes>sha256</hashes>` —
Kodi verifies both the index and every archive before installing.

## Tests

```
python -m unittest discover -s tests
```
