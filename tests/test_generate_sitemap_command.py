# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The whole `generate_sitemap` run, nothing mocked: a generator that fails only logs, so its file has to be checked."""

import xml.etree.ElementTree as ET

import pytest
from django.core.management import call_command
from django_contentdb.models import AttributeSet, Content, ContentType, Draft, Published, Route
from django_contentdb.models import Language as ContentLanguage
from django_faq.models import FaqItem
from django_pim.models import (
    Channel as PimChannel,
)
from django_pim.models import (
    Feature,
    FeatureSet,
    ProductAttribute,
    ProductCategory,
    ProductInCategory,
    ProductSimple,
    RealProduct,
)
from django_pim.models.feature import FeatureScopeEnum, FeatureTypeEnum
from django_pim.settings import SYSTEM_FEATURE_URL_KEY_IDX
from django_regional.models import Currency

from django_sitemap import settings as sitemap_settings
from django_sitemap.models import FileSplitMode

_LOC = "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"


@pytest.fixture
def catalog(lang_en, lang_pl):
    currency = Currency.objects.get(iso3="PLN")
    shop = PimChannel.objects.create(
        idx="default-europe", name="Europe", default_language=lang_pl, default_currency=currency
    )
    shop.languages.set([lang_en, lang_pl])
    category = ProductCategory.objects.create(
        shop=shop, idx="mugs", url_key_t9n={"pl": "kubki"}, tree_deep=0, is_active=True
    )
    product = ProductSimple.objects.create(
        real_product=RealProduct.objects.create(sku="MUG-1"),
        shop=shop,
        feature_set=FeatureSet.objects.create(idx="default"),
        is_enabled=True,
    )
    ProductInCategory.objects.create(product=product, category=category)
    url_key = Feature.objects.create(
        idx=SYSTEM_FEATURE_URL_KEY_IDX,
        scope=FeatureScopeEnum.SYSTEM,
        feature_type=FeatureTypeEnum.TEXT_T9N,
        display_order=0,
    )
    ProductAttribute.objects.create(product=product, feature=url_key, value_txt_t9n={"pl": "kubek"})


@pytest.fixture
def page():
    language, _ = ContentLanguage.objects.update_or_create(iso3="POL", defaults={"iso2": "PL"})
    attribute_set = AttributeSet.objects.create(slug="blog", label="Blog")
    content_type = ContentType.objects.create(slug="blog", label="Blog", attribute_set=attribute_set)
    draft = Draft.objects.create(content_type=content_type, content=Content.objects.create(), language=language)
    Route.objects.create(url="wpis").drafts.add(draft)
    Published.objects.create(draft=draft, content=Content.objects.create())


@pytest.fixture
def generate(page, faq_channel, domain_sitemap, language_sitemap, tmp_path, monkeypatch):
    monkeypatch.setattr(sitemap_settings, "SITEMAP_PATH", str(tmp_path / "sitemap") + "/")
    monkeypatch.setattr(sitemap_settings, "TEMPORARY_PATH", str(tmp_path / "tmp") + "/")
    FaqItem.objects.create(url_key="pytanie", question="Q?", answer="A.", is_active=True)
    language_sitemap.file_split_mode = FileSplitMode.PER_LANGUAGE
    language_sitemap.contentdb_content_types_to_process = {"blog": "blog"}
    language_sitemap.save()

    def _generate() -> set[str]:
        call_command("generate_sitemap", sitemap=True)
        files = (tmp_path / "sitemap").rglob("*-pl.xml")
        return {loc.text for file in files for loc in ET.parse(file).getroot().iter(_LOC)}

    return _generate


@pytest.mark.django_db
def test_every_source_is_in_the_sitemap(catalog, generate):
    assert generate() == {
        "https://example.com/pl/p/kubek",
        "https://example.com/pl/c/kubki",
        "https://example.com/pl/faq/pytanie",
        "https://example.com/blog/wpis",
    }


@pytest.mark.django_db
def test_channel_without_pim_still_gets_pages_and_faq(generate):
    assert generate() == {"https://example.com/pl/faq/pytanie", "https://example.com/blog/wpis"}
