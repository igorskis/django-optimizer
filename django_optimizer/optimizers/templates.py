"""
Template engine optimizations:
  - Jinja2 backend preference for performance-critical views
  - Template caching (auto-enable in production)
  - Django template loader ordering
"""
import logging

from django_optimizer.engine import register
from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")


@register
class TemplateCachingOptimizer(BaseOptimizer):
    """
    In production (DEBUG=False), swap the default filesystem/app_directories
    loaders with the cached equivalents. Compiled templates are stored in
    memory and not re-parsed on each request.
    """

    settings_key = "CACHE_TEMPLATES"

    def apply(self):
        from django.conf import settings

        if settings.DEBUG:
            return

        for engine_config in settings.TEMPLATES:
            if engine_config.get("BACKEND") != "django.template.backends.django.DjangoTemplates":
                continue
            opts = engine_config.setdefault("OPTIONS", {})
            loaders = opts.get("loaders")
            if loaders:
                continue  # user configured loaders manually — don't touch

            # Auto-build cached loader wrapping filesystem + app_directories
            app_dirs = engine_config.pop("APP_DIRS", True)
            raw_loaders = ["django.template.loaders.filesystem.Loader"]
            if app_dirs:
                raw_loaders.append("django.template.loaders.app_directories.Loader")

            opts["loaders"] = [
                ("django.template.loaders.cached.Loader", raw_loaders)
            ]
            logger.debug("Django template cached loader enabled")
            break


@register
class Jinja2Optimizer(BaseOptimizer):
    """
    If Jinja2 is installed, make it available as a template backend.
    Jinja2 is 10-20x faster than Django templates for rendering.
    Users opt in per-view via 'jinja2/' template prefix.
    """

    requires = ["jinja2"]
    settings_key = "ADD_JINJA2_BACKEND"

    def apply(self):
        from django.conf import settings

        for engine in settings.TEMPLATES:
            if "jinja2" in engine.get("BACKEND", "").lower():
                return  # already configured

        settings.TEMPLATES.append({
            "BACKEND": "django.template.backends.jinja2.Jinja2",
            "DIRS": [],
            "APP_DIRS": True,
            "OPTIONS": {
                "auto_reload": settings.DEBUG,
                "undefined": "jinja2.Undefined",
            },
        })
        logger.debug("Jinja2 template backend added")
