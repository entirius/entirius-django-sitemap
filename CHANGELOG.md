# Changelog

## 4.1.1 — 2026-12-22

### Fixed

- `generate_sitemap` starts on Python 3.14: an argument option removed there stopped it with a `TypeError`.
- A channel that PIM does not have no longer stops `generate_sitemap` with an `AttributeError`: content pages, FAQ and
  the index are written, products and categories are left out and the process log says so.
- ContentDB pages are back in the sitemap. Since 4.0.0 no `django_contentdb-*.xml` was written: a wrong import left the
  page query without its models, and the error went only to the process log.
- ContentDB pages with `contentdb_access_rights` set: the filter raised `TypeError` on the current Django.
- ContentDB pages are found when ContentDB and django-regional write the language code in different case (`PL`, `pl`).
- ContentDB pages follow the channel, as in the ContentDB public API: the pages of the sitemap's channel and those
  without channels. A page of another channel only is left out. When ContentDB does not know the channel's idx, the
  process log says so.
- `lastmod` of a ContentDB page is the date of its published version, the `updated_at` of the ContentDB public API, which
  a storefront shows as `dateModified`. It was the date of the draft, so saving a draft without publishing moved it.

## 4.1.0 — 2026-12-22

- FAQ `lastmod` follows the text, not every write: it is the `content_updated_at` the public FAQ API returns for the
  same item and language, from django-faq's `resolve_translation()`. A reorder or an activation no longer moves it.
- An FAQ item that fails to resolve is logged and skipped; it no longer leaves a half-built `<url>` in the file.
- The `faq` extra needs entirius-django-faq 2.2.0 or newer. An older one has no text date: every FAQ item would be
  logged as an error and left out of the sitemap.

## 4.0.3 — 2026-11-29

- `DomainSitemap.idx` accepts slug characters only: letters, digits, `-`, `_` and `.` (not as the first character).
  The rule runs on `full_clean` (Django admin, forms), so existing rows keep loading; migration `0014` records the
  validator and changes no column.
- Generation writes only inside the sitemap roots: the domain directory is built from the idx in one place and an idx
  that does not name a directory inside `sitemap/` or `sitemap-processing/` stops generation for that domain with a
  logged error, before anything is written or removed.

## 4.0.2 — 2026-10-27

- Docs: `SITEMAP_ROBOTS_TEMPLATE_PATH` (default: the bundled `templates/admin/robots.txt`) is documented. The file
  is copied verbatim, not rendered, and holds directives only; `Sitemap:` lines are appended during generation, and a
  non-empty `LanguageSitemap.robots_txt` takes precedence. `docs/index.md` names `file_split_mode` in place of
  `merge_languages_in_sitemap` (renamed in 4.0.1). Behaviour unchanged.
- Dev lock refreshed (open Dependabot alerts): Django 5.2.18 / 6.0.9, djangorestframework 3.18.3, PyJWT 2.15.1,
  sqlparse 0.6.0, urllib3 2.8.0. The package's dependency ranges are unchanged.

## 4.0.1 — 2026-07-22

- File split mode and per-domain countries/currencies.
- `robots.txt` fix.

## 4.0.0 — 2026-07-11

- Initial public release: channel-scoped XML sitemap generation for PIM
  products and categories, ContentDB pages, and FAQ items — per-language
  files plus `robots.txt` assembly.
- `<lastmod>` reflects the real entity modification time (ISO 8601 with
  timezone), not the generation time.
- Soft imports of source modules — generators no-op when a module is not
  installed.
- Migrations squashed into a single initial migration for the Entirius epoch.
