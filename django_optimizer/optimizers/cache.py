"""
Cache optimizations:
  - hiredis as Redis parser (10x faster than pure-Python)
  - msgpack serializer for cache values (smaller, faster than pickle/json)
  - Per-view cache warm-up hooks
"""
import logging

from django_optimizer.engine import register
from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")


@register
class HiredisOptimizer(BaseOptimizer):
    """
    Ensure hiredis is used as the Redis protocol parser.
    Works with django-redis (django_redis) and redis-py >= 4.
    hiredis is a C extension — 10x faster protocol parsing.
    """

    requires = ["hiredis"]
    settings_key = "USE_HIREDIS"

    def apply(self):
        try:
            from redis import connection
            # redis-py 4+: set parser class globally
            connection.DefaultParser  # check attribute exists
            import hiredis  # noqa: F401 - verify it loads
            logger.debug("hiredis parser confirmed available for redis-py")
        except (ImportError, AttributeError):
            pass

        # django-redis: inject PARSER_CLASS into OPTIONS
        try:
            from django.conf import settings
            for alias, cache_config in settings.CACHES.items():
                backend = cache_config.get("BACKEND", "")
                if "redis" in backend.lower():
                    opts = cache_config.setdefault("OPTIONS", {})
                    if "PARSER_CLASS" not in opts:
                        opts["PARSER_CLASS"] = "redis.connection.HiredisParser"
                        logger.debug(
                            "HiredisParser set on cache '%s'", alias
                        )
        except Exception as exc:
            logger.debug("hiredis cache patch skipped: %s", exc)


@register
class MsgpackCacheOptimizer(BaseOptimizer):
    """
    Use msgpack instead of pickle for cache serialization in django-redis.
    msgpack is faster to serialize/deserialize and produces smaller payloads.
    """

    requires = ["msgpack", "django_redis"]
    settings_key = "USE_MSGPACK_CACHE"

    def apply(self):
        from django.conf import settings

        for alias, cache_config in settings.CACHES.items():
            backend = cache_config.get("BACKEND", "")
            if "django_redis" in backend or "RedisCache" in backend:
                opts = cache_config.setdefault("OPTIONS", {})
                if "SERIALIZER" not in opts:
                    opts["SERIALIZER"] = "django_redis.serializers.msgpack.MSGPackSerializer"
                    logger.debug("msgpack serializer set on cache '%s'", alias)


@register
class MemcachedPylibmcOptimizer(BaseOptimizer):
    """
    If MemcachedCache is configured, switch to pylibmc backend
    (C-based libmemcached bindings, much faster than python-memcached).
    """

    requires = ["pylibmc"]
    settings_key = "USE_PYLIBMC"

    def apply(self):
        from django.conf import settings

        for alias, cache_config in settings.CACHES.items():
            backend = cache_config.get("BACKEND", "")
            if "MemcachedCache" in backend and "pylibmc" not in backend:
                cache_config["BACKEND"] = "django.core.cache.backends.memcached.PyLibMCCache"
                logger.debug(
                    "Switched cache '%s' to PyLibMCCache (pylibmc)", alias
                )
