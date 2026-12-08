# tplfind

`tplfind` is a small Python library for finding, reading and filling in
template files. It has no dependencies.

| Loader | What it does |
|---|---|
| `FileSystemLoader` | Reads templates from one or more directories; the first directory that has the name wins |
| `DictLoader` | Serves templates from a dict, for tests and built-in defaults |
| `ChoiceLoader` | Tries several loaders in order |

```python
from tplfind import FileSystemLoader, render

loader = FileSystemLoader(["site/templates", "shared/templates"])
print(render(loader, "mail/welcome.txt", name="Ada"))
```

Template names always use `/`. A name can never reach a file outside the
loader's search paths.

## Open tasks

Open tasks are the open issues; [TASKS.md](TASKS.md) lists them. Each item states its terms in its issue. The checker is public: an item is complete when `python check.py <slug>` passes at the stated base commit, which runs every existing test plus that item's acceptance tests. Nobody reviews or approves the result.

## Running

```sh
PYTHONPATH=src python -m unittest discover -s tests   # existing tests
python check.py fallback-paths                        # one item's checker
```

Python 3.9 or newer.

## Research

Activity in this repository (issues, pull requests, check results) may be
analysed and published in aggregate as part of research on how open-source
tasks are found and solved. Questions or removal requests: open an issue.
