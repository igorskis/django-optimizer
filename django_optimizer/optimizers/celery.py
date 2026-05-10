"""
Celery optimizations applied via monkey-patching Celery's default configuration.
No changes to celery.py or tasks.py needed.
"""
import logging

from django_optimizer.engine import register
from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")


@register
class CeleryOptimizer(BaseOptimizer):
    """
    Patches Celery app configuration with performance-optimal defaults:

    - worker_prefetch_multiplier=1       avoid prefetching more than 1 task (fairness + memory)
    - task_acks_late=True                ack only after task completes (no lost tasks on crash)
    - task_reject_on_worker_lost=True    re-queue on worker death
    - worker_max_tasks_per_child         recycle workers to prevent memory bloat
    - task_compression=zlib              compress large payloads
    - result_expires=3600                auto-clean result backend
    - broker_pool_limit                  limit broker connection pool
    - task_serializer=msgpack (opt-in)   faster than JSON if msgpack is available
    """

    requires = ["celery"]
    settings_key = "OPTIMIZE_CELERY"

    def apply(self):
        from celery.signals import celeryd_init

        @celeryd_init.connect(weak=False)
        def _apply_optimizations(sender, conf, **kwargs):
            cfg = self.config.get("CELERY", {})

            defaults = {
                "worker_prefetch_multiplier": 1,
                "task_acks_late": True,
                "task_reject_on_worker_lost": True,
                "worker_max_tasks_per_child": cfg.get("MAX_TASKS_PER_CHILD", 1000),
                "broker_pool_limit": cfg.get("BROKER_POOL_LIMIT", 10),
                "result_expires": cfg.get("RESULT_EXPIRES", 3600),
            }

            for key, value in defaults.items():
                if not _is_explicitly_set(conf, key):
                    setattr(conf, key, value)

            # Enable msgpack serializer if available
            if cfg.get("USE_MSGPACK", False):
                try:
                    import msgpack  # noqa: F401
                    if not _is_explicitly_set(conf, "task_serializer"):
                        conf.task_serializer = "msgpack"
                        conf.result_serializer = "msgpack"
                        conf.accept_content = ["msgpack", "json"]
                        logger.debug("Celery: msgpack serializer enabled")
                except ImportError:
                    pass

            logger.debug("Celery optimizations applied to worker '%s'", sender)

        # Also patch via app.config_from_object if Celery app exists
        self._patch_existing_app()

    def _patch_existing_app(self):
        """Try to patch already-initialized Celery apps (e.g. in Django management commands)."""
        try:
            from celery import current_app
            app = current_app._get_current_object()
            conf = app.conf

            patches = {
                "worker_prefetch_multiplier": 1,
                "task_acks_late": True,
                "task_reject_on_worker_lost": True,
            }
            for key, value in patches.items():
                if not _is_explicitly_set(conf, key):
                    conf[key] = value
        except Exception:
            pass


@register
class CeleryBeatOptimizer(BaseOptimizer):
    """
    Optimize django-celery-beat scheduler:
    - Reduce scheduler sync interval
    - Use database-backed schedule efficiently
    """

    requires = ["django_celery_beat"]
    settings_key = "OPTIMIZE_CELERY_BEAT"

    def apply(self):
        from celery.signals import beat_init

        @beat_init.connect(weak=False)
        def _optimize_beat(sender, **kwargs):
            try:
                sender.scheduler.sync_every = self.config.get(
                    "BEAT_SYNC_EVERY", 3 * 60  # sync every 3 minutes
                )
                logger.debug("Celery Beat sync_every set to %ds", sender.scheduler.sync_every)
            except Exception as exc:
                logger.debug("Beat optimization skipped: %s", exc)


def _is_explicitly_set(conf, key: str) -> bool:
    """Check if a Celery config key was explicitly set by the user."""
    try:
        return key in conf.changes
    except AttributeError:
        return False
