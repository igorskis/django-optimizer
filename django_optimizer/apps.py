import logging
from django.apps import AppConfig

logger = logging.getLogger("django_optimizer")


class DjangoOptimizerConfig(AppConfig):
    name = "django_optimizer"
    verbose_name = "Django Optimizer"

    def ready(self):
        from django_optimizer.engine import OptimizationEngine
        engine = OptimizationEngine()
        engine.run()
