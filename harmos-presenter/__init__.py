"""harmos_presenter: the voice presenter's package root.

The directory is named harmos-presenter. A hyphen cannot appear in a
Python package name, so the package is imported as harmos_presenter.
That is the name the scripts already use
(`python3 -m harmos_presenter.corpus.refresh`).

The modules below this directory use relative imports, such as
`from ..answer.cite import resolve_citation`. Those resolve only when
the module is imported as harmos_presenter.<subpackage>.<module>.
Importing a subpackage from inside this directory (`import api.app`)
makes it a top-level package, and every `..` then fails with
"attempted relative import beyond top-level package".

__main__.py binds this directory to the name harmos_presenter.

Stdlib only. This file imports nothing and defines nothing.
"""
