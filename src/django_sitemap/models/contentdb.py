# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

try:
    from django_sitemap.settings import ContentType, Draft, Published, Route
except ImportError:  # no ContentDB installed
    ContentType = Draft = Published = Route = None

from django.db import models
from django.db.models import OuterRef, Q, Subquery


class ContentDBPage(models.Model):
    """
    A proxy model for ContentDB pages to be used in sitemap generation.
    This is not a real model, but a helper class to provide methods for sitemap generation.
    """

    class Meta:
        abstract = True

    @classmethod
    def get_active_drafts_pages(cls, language_iso2, access_rights: list[str] = None, content_types: list[str] = None):
        """
        Get all active published pages with routes.

        Each draft carries ``published_content_updated_at``: the date of its newest published version, the one the
        ContentDB public API returns as ``updated_at``. A draft saved without publishing does not move it.
        """
        if Draft is None:
            return []

        drafts = (
            Draft.objects.select_related("content")
            .annotate(
                published_content_updated_at=Subquery(
                    Published.objects.filter(draft=OuterRef("pk"))
                    .order_by("-content_id")
                    .values("content__updated_at")[:1]
                )
            )
            .filter(routes__isnull=False)
            .filter(content__isnull=False, published__isnull=False)
            .filter(language__iso2__iexact=language_iso2)
            .filter(content_type__slug__in=content_types)
        )
        if hasattr(ContentType, "is_layout_extender"):
            drafts = drafts.filter(content_type__is_layout_extender=False)

        if access_rights:
            drafts = drafts.filter(access_rights__access_level__in=access_rights)

        if hasattr(Route, "drafts"):
            drafts.annotate(
                routes_url=Subquery(
                    Route.objects.filter(drafts__in=OuterRef("pk")).values_list("url", flat=True).distinct(),
                    output_field=models.CharField(),
                )
            )
        else:
            drafts.annotate(
                routes_url=Subquery(
                    Route.objects.filter(draft__in=OuterRef("pk")).values_list("url", flat=True).distinct(),
                    output_field=models.CharField(),
                )
            )
        return drafts.distinct()

    @classmethod
    def filter_by_channel(cls, drafts: models.QuerySet, channel_idx: str) -> models.QuerySet:
        """Drafts of the channel plus the public ones (no channels assigned), as the ContentDB public API scopes them.

        A ContentDB without ``Draft.channels`` has no scoping: the drafts are returned unchanged.
        """
        if not hasattr(Draft, "channels"):
            return drafts
        return drafts.filter(Q(channels__idx=channel_idx) | Q(channels__isnull=True)).distinct()

    @classmethod
    def is_channel_known(cls, channel_idx: str) -> bool:
        """False only when ContentDB has channels and none of them has this idx."""
        if not hasattr(Draft, "channels"):
            return True
        channels = Draft._meta.get_field("channels").related_model.objects
        return not channels.exists() or channels.filter(idx=channel_idx).exists()
