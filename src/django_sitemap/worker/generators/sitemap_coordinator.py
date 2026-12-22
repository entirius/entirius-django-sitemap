# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import os
import shutil
from datetime import datetime

import pytz
from django.utils import timezone
from process_logger import ProcessLogger

from django_sitemap import settings
from django_sitemap.models import DomainSitemap
from django_sitemap.worker.generators.category import CategorySitemapGenerator
from django_sitemap.worker.generators.contentdb import ContentDBSitemapGenerator
from django_sitemap.worker.generators.faq import FaqSitemapGenerator
from django_sitemap.worker.generators.index import IndexSitemapGenerator
from django_sitemap.worker.generators.paths import domain_dir
from django_sitemap.worker.generators.product import ProductSitemapGenerator
from django_sitemap.worker.generators.robots import RobotsTxtGenerator


class SitemapCoordinator:
    """
    Coordinator for the sitemap generation process.
    Manages the overall generation process and coordinates individual generators.
    """

    def __init__(self, domain_sitemap: DomainSitemap):
        self.domain_sitemap = domain_sitemap
        self.channel_temp_dir, self.channel_dir = self._domain_dirs(domain_sitemap.idx)
        self.generators = {
            "product": ProductSitemapGenerator(domain_sitemap),
            "category": CategorySitemapGenerator(domain_sitemap),
            "contentdb": ContentDBSitemapGenerator(domain_sitemap),
            "faq": FaqSitemapGenerator(domain_sitemap),
            "index": IndexSitemapGenerator(domain_sitemap),
            "robots": RobotsTxtGenerator(domain_sitemap),
        }

    @staticmethod
    def _domain_dirs(idx: str) -> tuple[str, str]:
        """The temporary and the final directory of a domain; an idx outside the roots is logged and refused."""
        try:
            return domain_dir(settings.TEMPORARY_PATH, idx), domain_dir(settings.SITEMAP_PATH, idx)
        except ValueError as exc:
            ProcessLogger("SITEMAP_COORDINATOR", module="django_sitemap").error(str(exc))
            raise

    def get_timezone(self) -> pytz.timezone:
        timezone_name = settings.TIMEZONE
        try:
            return pytz.timezone(timezone_name)
        except pytz.exceptions.UnknownTimeZoneError:
            return pytz.timezone("Europe/Warsaw")

    def get_current_time(self) -> datetime:
        tz = self.get_timezone()
        utc_tz = pytz.timezone("UTC")
        now = timezone.now().replace(tzinfo=utc_tz)
        return now.astimezone(tz)

    def check_settings(self):
        errors = []
        if settings.LIMIT is None:
            errors.append("SITEMAP_LIMIT")

        if errors:
            raise ValueError(f"You have to setup {', '.join(errors)} in service settings_local.py")

    def prepare_temporary_channel_directory(self):
        if not os.path.exists(settings.SITEMAP_PATH):
            os.makedirs(settings.SITEMAP_PATH)

        if not os.path.exists(settings.TEMPORARY_PATH):
            os.makedirs(settings.TEMPORARY_PATH)

        if not os.path.exists(self.channel_temp_dir):
            os.makedirs(self.channel_temp_dir)

    def move_to_final_directory(self):
        if os.path.exists(self.channel_dir):
            shutil.rmtree(self.channel_dir)

        os.rename(self.channel_temp_dir, self.channel_dir)

    def generate(self):
        self.check_settings()
        self.prepare_temporary_channel_directory()
        if self.generators["product"].pim_shop is None:
            ProcessLogger("SITEMAP_COORDINATOR", module="django_sitemap").warning(
                f"PIM has no channel idx={self.domain_sitemap.channel.idx}. No products and categories go to the sitemap."
            )
        self.generators["product"].generate()
        self.generators["category"].generate()
        self.generators["contentdb"].generate()
        self.generators["faq"].generate()
        self.generators["index"].generate()
        self.move_to_final_directory()
