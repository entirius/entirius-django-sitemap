# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""DomainSitemap.idx holds slug characters only, and generation writes only inside the sitemap roots."""

import logging
from unittest import mock

import pytest
from django.core.exceptions import ValidationError
from django_faq.models import FaqItem

from django_sitemap import settings as sitemap_settings
from django_sitemap.models import DomainSitemap
from django_sitemap.worker.generators.base import BaseSitemapGenerator
from django_sitemap.worker.generators.category import CategorySitemapGenerator
from django_sitemap.worker.generators.contentdb import ContentDBSitemapGenerator
from django_sitemap.worker.generators.paths import domain_dir
from django_sitemap.worker.generators.product import ProductSitemapGenerator
from django_sitemap.worker.sitemap import generate_robots, generate_sitemap


@pytest.fixture
def sitemap_roots(tmp_path, monkeypatch):
    monkeypatch.setattr(sitemap_settings, "SITEMAP_PATH", str(tmp_path / "sitemap") + "/")
    monkeypatch.setattr(sitemap_settings, "TEMPORARY_PATH", str(tmp_path / "tmp") + "/")
    return tmp_path


@pytest.mark.django_db
@pytest.mark.parametrize("idx", ["../x", "/abs", "a/b", "..", ".hidden", "a\\b", ""])
def test_full_clean_refuses_idx_outside_slug_characters(domain_sitemap, idx):
    domain_sitemap.idx = idx

    with pytest.raises(ValidationError) as excinfo:
        domain_sitemap.full_clean()

    assert "idx" in excinfo.value.message_dict


@pytest.mark.django_db
@pytest.mark.parametrize("idx", ["europe-domain", "shop.example.com", "EU_2"])
def test_full_clean_accepts_slug_idx(domain_sitemap, idx):
    domain_sitemap.idx = idx

    domain_sitemap.full_clean()


@pytest.mark.parametrize("idx", ["../x", "/abs", "a/../../x", "", "."])
def test_domain_dir_refuses_idx_resolving_outside_root(tmp_path, idx):
    with pytest.raises(ValueError, match="generation refused"):
        domain_dir(str(tmp_path / "sitemap"), idx)


def test_domain_dir_returns_directory_inside_root(tmp_path):
    root = tmp_path / "sitemap"

    assert domain_dir(f"{root}/", "europe-domain") == str((root / "europe-domain").resolve())


@pytest.mark.django_db
def test_generation_with_slug_idx_writes_sitemap_and_robots(domain_sitemap, faq_channel, sitemap_roots):
    FaqItem.objects.create(url_key="how-to-buy", question="Q?", answer="A.", is_active=True)

    with (
        mock.patch.object(BaseSitemapGenerator, "_get_pim_shop", return_value=None),
        mock.patch.object(ProductSitemapGenerator, "generate"),
        mock.patch.object(CategorySitemapGenerator, "generate"),
        mock.patch.object(ContentDBSitemapGenerator, "generate"),
    ):
        generate_sitemap(domain_sitemap)
        generate_robots(domain_sitemap)

    out_dir = sitemap_roots / "sitemap" / "europe-domain"
    assert sorted(path.name for path in out_dir.iterdir()) == ["django_faq-1.xml", "robots.txt", "sitemap.xml"]
    assert "Sitemap: https://example.com/sitemap/sitemap.xml" in (out_dir / "robots.txt").read_text()


@pytest.mark.django_db
def test_generation_refuses_stored_idx_outside_root_and_logs_it(domain_sitemap, sitemap_roots, caplog):
    DomainSitemap.objects.filter(pk=domain_sitemap.pk).update(idx="../outside")
    stored = DomainSitemap.objects.get(pk=domain_sitemap.pk)  # rows with an odd idx still load
    (sitemap_roots / "outside").mkdir()

    with caplog.at_level(logging.ERROR), pytest.raises(ValueError, match="generation refused"):
        generate_sitemap(stored)

    assert "'../outside'" in caplog.text
    assert (sitemap_roots / "outside").exists()
