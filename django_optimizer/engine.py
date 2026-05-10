"""
Central optimization engine.
Discovers installed packages and applies relevant optimizations automatically.
"""
import logging
import importlib
from typing import List, Type

from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")

OPTIMIZER_REGISTRY: List[Type[BaseOptimizer]] = []


def register(cls: Type[BaseOptimizer]):
    """Decorator to register an optimizer."""
    OPTIMIZER_REGISTRY.append(cls)
    return cls


class OptimizationEngine:
    """
    Discovers which third-party packages are installed,
    instantiates the matching optimizers, and applies them
    without touching user code.
    """

    OPTIMIZER_MODULES = [
        "django_optimizer.optimizers.runtime",
        "django_optimizer.optimizers.database",
        "django_optimizer.optimizers.cache",
        "django_optimizer.optimizers.celery",
        "django_optimizer.optimizers.pillow",
        "django_optimizer.optimizers.serialization",
        "django_optimizer.optimizers.http",
        "django_optimizer.optimizers.templates",
        "django_optimizer.optimizers.static",
        "django_optimizer.optimizers.logging_opt",
    ]

    def __init__(self):
        self._applied: List[str] = []
        self._skipped: List[str] = []
        self._errors: List[str] = []

    def run(self):
        self._load_optimizers()
        self._apply_all()
        self._report()

    def _load_optimizers(self):
        for module_path in self.OPTIMIZER_MODULES:
            try:
                importlib.import_module(module_path)
            except ImportError as exc:
                logger.debug("Optimizer module not loaded: %s (%s)", module_path, exc)

    def _apply_all(self):
        from django.conf import settings
        config = getattr(settings, "DJANGO_OPTIMIZER", {})

        for optimizer_cls in OPTIMIZER_REGISTRY:
            optimizer = optimizer_cls(config)
            name = optimizer_cls.__name__

            if not optimizer.is_available():
                self._skipped.append(name)
                continue

            if not optimizer.is_enabled():
                self._skipped.append(f"{name} (disabled in settings)")
                continue

            try:
                optimizer.apply()
                self._applied.append(name)
                logger.debug("✓ Applied: %s", name)
            except Exception as exc:
                self._errors.append(f"{name}: {exc}")
                logger.warning("✗ Error applying %s: %s", name, exc)

    def _report(self):
        logger.info(
            "django-optimizer: applied=%d skipped=%d errors=%d",
            len(self._applied),
            len(self._skipped),
            len(self._errors),
        )
        if self._errors:
            for err in self._errors:
                logger.warning("  error: %s", err)
