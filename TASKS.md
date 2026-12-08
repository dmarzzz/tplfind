# Tasks

Each item is independent and has its own checker, `tasks/<slug>/check.yml`: every existing test plus the acceptance tests in that folder, run with `python check.py <slug>` at base commit `db3a548`. Each item states its terms in its issue. Nobody reviews or approves the result.

## 1. Fallback search paths

Slug: `fallback-paths`

Give `FileSystemLoader` a second list of directories that is only consulted
when a template is not in any of the primary ones, so a theme can override
defaults without the defaults shadowing it.

`FileSystemLoader(searchpath, ..., fallback_searchpath=None)` accepts the same
forms as `searchpath` (one `str` or `os.PathLike`, or a sequence of them) and
stores them as `loader.fallback_searchpath`, a list of `str` (an empty list
when omitted or `None`). `loader.searchpath` is unchanged.

`get_source` tries every primary directory in order, then every fallback
directory in order, and raises `TemplateNotFound` only when none has the
template. `list_templates` covers both lists, sorted, without duplicates.

Acceptance tests (`tasks/fallback-paths/test_fallback_paths.py`):

- `default is an empty list`, `accepts the same forms as searchpath`.
- `template only in fallback is found`: source, filename and `uptodate` come
  from the fallback directory.
- `primary wins over fallback`, `last primary path still beats first fallback`,
  `fallbacks are tried in order`.
- `missing everywhere raises` `TemplateNotFound` with `.name` set.
- `list_templates includes fallbacks without duplicates`.

## 2. Normalize template names

Slug: `normalize-names`

Today `FileSystemLoader` refuses any name containing `..`, even one that stays
inside the search path such as `mail/../page.html`. Resolve those names first,
and keep refusing the ones that climb out.

Add `normalize_template_name(name)`, importable from `tplfind`. It works on
the text only, splitting on `/`: empty segments and `.` are dropped, and `..`
removes the segment before it. It returns the remaining segments joined with
`/`. It raises `TemplateNotFound(name)` when a `..` has nothing left to remove
or when no segment remains (`""`, `"."`, `"a/.."`).

`FileSystemLoader.get_source` normalizes the name before looking it up, so
`mail/../page.html` loads `page.html`. A `TemplateNotFound` it raises carries
the name as requested. `split_template_path` keeps its current behaviour.

Acceptance tests (`tasks/normalize-names/test_normalize_names.py`):

- `returns a clean name`: `./mail//welcome.txt` gives `mail/welcome.txt`,
  `a/b/c/../d/../../e.html` gives `a/e.html`, a leading `/` is dropped.
- `names that climb out are refused` (`../x.html`, `a/../../x.html`) and
  `names with nothing left are refused`.
- `inner parent segments resolve` when loading from disk.
- `cannot leave the search path`: a file one level above the search path is
  never returned.
- `missing template reports the requested name`.
- `split_template_path is unchanged`.

## 3. Validate template names

Slug: `validate-names`

Loaders accept names that should never reach a lookup: `/page.html` is
silently treated as `page.html`, and `None` fails with an `AttributeError`.
Reject malformed names in one place, with the error callers already handle.

Add `validate_template_name(name)`, importable from `tplfind`. It returns
`None` for a valid name and raises `TemplateNotFound(name)` when the name:

- is not a `str`, or is empty;
- starts with `/` or `\`;
- starts with a drive prefix: one ASCII letter followed by `:` (`C:/x`, `c:x`);
- contains a control character: any code point below 32, or 127.

Everything else is valid, including spaces, non-ASCII letters, `ab:c.txt` and
a backslash that is not the first character.

`split_template_path` validates before splitting, and `DictLoader.get_source`
validates before looking in its mapping, so an invalid name is not found even
when the mapping has it as a key.

Acceptance tests (`tasks/validate-names/test_validate_names.py`):

- `valid names return none`, `invalid names raise template not found` with
  `.name` equal to the value passed in.
- `file system loader refuses invalid names`, including `/page.html`, `None`
  and a name with a NUL byte.
- `dict loader refuses invalid names even when present`.
- `split_template_path validates first`.

## 4. Search path priority

Slug: `path-priority`

Search order is the order the directories were passed in, which is awkward
when the list is assembled from several places. Let an entry carry a priority.

Inside a sequence passed as `searchpath`, an entry may be a `(path, priority)`
tuple, where `priority` is an `int`. A plain entry has priority `0`. Higher
priorities are searched first and entries with equal priority keep the order
they were given in. `loader.searchpath` stays a list of `str`, now in search
order, so `get_source` and `list_templates` need no other change.

A priority that is not an `int` raises `TypeError` (`True` and `False` do not
count as ints here), and so does a tuple entry that does not have exactly two
items. A single `str` or `os.PathLike` still works as before.

Acceptance tests (`tasks/path-priority/test_path_priority.py`):

- `plain entries keep their order`, `plain entries have priority zero`:
  `[a, (b, 10), c, (d, -1)]` is searched as `b, a, c, d`.
- `higher priority is searched first`, `ties keep the given order`.
- `pathlike inside a tuple` is converted to `str`.
- `lookup follows priority`: the same name in two directories loads from the
  higher one.
- `priority must be an int`, `tuple entries must have two items`.

## 5. Remember where a template was found

Slug: `path-cache`

`FileSystemLoader` walks every search path on every call. Have it remember the
file each template resolved to and go straight there next time.

`loader.path_cache` is a `dict` from the template name as requested to the
filename `get_source` returned for it. Every loader starts with its own empty
one.

- A successful `get_source(name)` records `path_cache[name]`.
- When `name` is in the cache and that file still exists, the source is read
  from it without searching. The file is read again on every call; only its
  location is remembered. A same-named file added later to an earlier search
  path is therefore not picked up until the cache is cleared.
- When the cached file no longer exists, the entry is dropped and the normal
  search runs: a hit is recorded, a miss raises `TemplateNotFound` and leaves
  no entry.
- A name that was not found is never cached.
- `loader.clear_cache()` empties the cache and returns `None`.

Acceptance tests (`tasks/path-cache/test_path_cache.py`):

- `starts empty and is per loader`, `a hit is recorded under the requested name`.
- `misses are not cached`: a template created after a miss loads.
- `cached location is used until cleared`.
- `source is read again on every call`.
- `stale entry falls back to a fresh search`, `stale entry with no other copy
  is dropped`.

## 6. Transform names before lookup

Slug: `path-transform`

Applications often want logical names (`home`) that map to real ones
(`index.html`), or one place to lower-case or prefix every request. Let each
loader take a function that rewrites the name before it is looked up.

`FileSystemLoader`, `DictLoader` and `ChoiceLoader` accept a keyword argument
`path_transform=None`, stored as `loader.path_transform`. When it is set,
`get_source(name)` looks up `path_transform(name)` instead of `name`.

- The function is called exactly once per `get_source` call.
- `ChoiceLoader` applies its own transform once and passes the result to its
  child loaders, which then apply theirs.
- An exception raised by the function propagates unchanged.
- When the transformed name is not found, the `TemplateNotFound` raised by the
  loader carries the name the caller asked for, not the transformed one.
- `list_templates` is not affected.

Acceptance tests (`tasks/path-transform/test_path_transform.py`):

- `default is none` on all three loaders.
- `file system loader looks up the transformed name`, `dict loader`.
- `called exactly once per lookup`.
- `choice loader transforms then children transform`.
- `errors from the transform propagate`.
- `not found reports the requested name`.
- `listing is not transformed`.

## 7. Expand `~` and environment variables in search paths

Slug: `expand-paths`

Search paths usually come from configuration, where `~/templates` and
`$APP_ROOT/templates` are the natural way to write them. Today both are taken
literally.

`FileSystemLoader` expands every entry of `searchpath` once, when the loader
is created: environment variables first (`$NAME` and `${NAME}`), then a
leading `~` or `~user`, as `os.path.expandvars` followed by
`os.path.expanduser` do. `os.PathLike` entries are converted to `str` first
and expanded the same way. `loader.searchpath` holds the expanded paths.

A variable that is not set is left as written. Paths with nothing to expand
are unchanged, and so is a `~` that is not at the start. Changing the
environment after the loader exists does not change its search paths.

Acceptance tests (`tasks/expand-paths/test_expand_paths.py`):

- `environment variables`: `$TPL_ROOT/templates`, `${TPL_ROOT}/templates`,
  two variables in one path.
- `home directory`: `~/templates` and `~` alone, with `HOME` set by the test.
- `both together`: `~/${TPL_SUB}`.
- `every entry is expanded`, including `pathlib.Path` entries.
- `unset variables and plain paths are left alone`.
- `templates load from the expanded path`.
- `expansion happens once when the loader is made`.

## 8. Hide templates from listings

Slug: `list-filters`

`list_templates()` returns everything a loader can see, including partials,
backups and admin pages that a template picker should not offer. Let callers
register rules that hide names from the listing while leaving them loadable.

Every loader gets two methods, defined on `BaseLoader`:

- `add_filter(rule)` registers a rule and returns `None`. A rule is one of:
  a `str` glob matched against the whole name with `fnmatch.fnmatchcase` (so
  `admin/*` also hides `admin/deep/audit.html`, and matching is case
  sensitive); a compiled regular expression, which hides a name when
  `rule.search(name)` matches; or a callable, which hides a name when it
  returns a true value. Any other type raises `TypeError`.
- `clear_filters()` removes every rule and returns `None`.

A name is hidden when any rule matches it. Rules belong to the loader they
were added to. `FileSystemLoader`, `DictLoader` and `ChoiceLoader` apply their
rules in `list_templates`; a `ChoiceLoader` applies its own rules to the
merged list after each child has applied its own. `get_source` and `load`
ignore rules. Both methods must work on a subclass whose `__init__` does not
call `BaseLoader.__init__`.

Acceptance tests (`tasks/list-filters/test_list_filters.py`):

- `no rules changes nothing`.
- `glob rules match the whole name`, `glob rules are case sensitive`.
- `regex rules search the name`, `callable rules`.
- `a name is hidden when any rule matches`, and `clear_filters` restores it.
- `hidden templates still load`.
- `other rule types are refused`.
- `rules belong to one loader`.
- `choice loader applies its own rules and each child applies its own`.
- `subclasses that skip base init still work`.
