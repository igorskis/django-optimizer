"""
Static file optimizations:
  - ManifestStaticFilesStorage with content-hash filenames
  - CDN URL injection
  - Async static file handling
"""
import logging

from django_optimizer.engine import register
from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")


@register
class ManifestStaticOptimizer(BaseOptimizer):
    """
    In production, use ManifestStaticFilesStorage which appends content
    hashes to filenames — enables far-future cache headers (1 year) so
    browsers never re-fetch unchanged assets.
    """

    settings_key = "MANIFEST_STATICFILES"

    def apply(self):
        from django.conf import settings

        if settings.DEBUG:
            return

        current = getattr(settings, "STATICFILES_STORAGE", "")
        if not current or current == "django.contrib.staticfiles.storage.StaticFilesStorage":
            settings.STATICFILES_STORAGE = (
                "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"
            )
            logger.debug("ManifestStaticFilesStorage enabled")
