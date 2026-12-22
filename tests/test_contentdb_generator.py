# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""ContentDB pages end up in the sitemap file, with the filters of the language, access right and channel."""

import xml.etree.ElementTree as ET
from unittest import mock

import pytest
from django_contentdb.models import (
    AccessRights,
    AttributeSet,
    Content,
    ContentChannel,
    ContentType,
    Draft,
    Language,
    Published,
    Route,
)

from django_sitemap import settings as sitemap_settings
from django_sitemap.models import FileSplitMode
from django_sitemap.worker.generators.contentdb import ContentDBSitemapGenerator

_SM_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

pytestmark = pytest.mark.django_db


@pytest.fixture
def blog_type():
    return ContentType.objects.create(
        slug="blog", label="Blog", attribute_set=AttributeSet.objects.create(slug="blog", label="Blog")
    )


@pytest.fixture
def contentdb_pl():
    """ContentDB keeps its own languages, here in upper case; django-regional has `pl`."""
    language, _ = Language.objects.update_or_create(iso3="POL", defaults={"iso2": "PL"})
    return language


@pytest.fixture
def add_page(blog_type, contentdb_pl):
    def _add(url, channels=(), access_level=0, published=True):
        draft = Draft.objects.create(content_type=blog_type, content=Content.objects.create(), language=contentdb_pl)
        draft.access_rights.add(AccessRights.objects.get_or_create(access_level=access_level)[0])
        draft.channels.set(channels)
        Route.objects.create(url=url).drafts.add(draft)
        if published:
            Published.objects.create(draft=draft, content=Content.objects.create())
        return draft

    return _add


@pytest.fixture
def generate(domain_sitemap, language_sitemap, tmp_path, monkeypatch):
    monkeypatch.setattr(sitemap_settings, "SITEMAP_PATH", str(tmp_path / "sitemap") + "/")
    monkeypatch.setattr(sitemap_settings, "TEMPORARY_PATH", str(tmp_path / "tmp") + "/")
    language_sitemap.file_split_mode = FileSplitMode.PER_LANGUAGE
    language_sitemap.contentdb_content_types_to_process = {"blog": "blog"}

    def _generate(access_rights=None) -> list[str]:
        language_sitemap.contentdb_access_rights = access_rights
        language_sitemap.save()
        domain_sitemap.refresh_from_db()
        with mock.patch.object(ContentDBSitemapGenerator, "_get_pim_shop", return_value=None):
            ContentDBSitemapGenerator(domain_sitemap=domain_sitemap).generate()
        path = tmp_path / "tmp" / "europe-domain" / "django_contentdb-1-pl.xml"
        if not path.exists():
            return []
        return sorted(loc.text for loc in ET.parse(path).getroot().iter(f"{_SM_NS}loc"))

    return _generate


def test_published_page_is_in_the_sitemap(add_page, generate):
    add_page("first-post")
    add_page("not-published", published=False)
    assert generate() == ["https://example.com/blog/first-post"]


def test_access_rights_limit_the_pages(add_page, generate):
    add_page("first-post", access_level=0)
    add_page("members-only", access_level=1)
    assert generate(access_rights=[0]) == ["https://example.com/blog/first-post"]


def test_page_of_another_channel_is_left_out(add_page, generate):
    own = ContentChannel.objects.create(idx="default-europe")
    other = ContentChannel.objects.create(idx="default-usa")
    add_page("everywhere")
    add_page("shared", channels=[own, other])
    add_page("usa-only", channels=[other])
    assert generate() == ["https://example.com/blog/everywhere", "https://example.com/blog/shared"]
