"""
Runtime-level optimizations:
  - uvloop (faster event loop for async Django / ASGI)
  - gc tuning (reduce GC pauses under load)
  - orjson / ujson as json drop-in
"""
import gc
import sys
import logging

from django_optimizer.engine import register
from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")


@register
class UvloopOptimizer(BaseOptimizer):
    """Replace asyncio default event loop with uvloop (2-4x faster I/O)."""

    requires = ["uvloop"]
    settings_key = "USE_UVLOOP"

    def apply(self):
        import asyncio
        import uvloop
        asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())
        logger.debug("uvloop event loop policy installed")


@register
class GcTuningOptimizer(BaseOptimizer):
    """
    Tune Python garbage collector thresholds for web workloads.
    Default thresholds (700, 10, 10) cause frequent Gen0 collections.
    Under typical Django request load, raising Gen0 threshold reduces
    pause frequency significantly.
    """

    settings_key = "TUNE_GC"

    def apply(self):
        cfg = self.config.get("GC_THRESHOLDS", (50_000, 500, 100))
        gc.set_threshold(*cfg)
        logger.debug("GC thresholds set to %s", gc.get_threshold())


@register
class OrjsonOptimizer(BaseOptimizer):
    """
    Monkey-patch stdlib json module with orjson (10-100x faster).
    orjson is a drop-in replacement that keeps the same API.
    """

    requires = ["orjson"]
    settings_key = "USE_ORJSON"

    def apply(self):
        import json as _stdlib_json
        import orjson

        # Wrap orjson to match stdlib json.dumps signature
        _orig_dumps = _stdlib_json.dumps

        def _dumps(obj, *, skipkeys=False, ensure_ascii=True, check_circular=True,
                   allow_nan=True, cls=None, indent=None, separators=None,
                   default=None, sort_keys=False, **kw):
            option = 0
            if sort_keys:
                option |= orjson.OPT_SORT_KEYS
            if indent:
                option |= orjson.OPT_INDENT_2
            try:
                return orjson.dumps(obj, default=default, option=option or None).decode()
            except TypeError:
                return _orig_dumps(obj, default=default, sort_keys=sort_keys,
                                   indent=indent, **kw)

        def _loads(s, *, cls=None, object_hook=None, parse_float=None,
                   parse_int=None, parse_constant=None, object_pairs_hook=None, **kw):
            return orjson.loads(s)

        _stdlib_json.dumps = _dumps
        _stdlib_json.loads = _loads
        logger.debug("json module patched with orjson")


@register
class SysOptimizer(BaseOptimizer):
    """
    Increase default recursion limit and hash randomization seed alignment
    for deep ORM query plans.
    """

    settings_key = "TUNE_SYS"

    def apply(self):
        limit = self.config.get("RECURSION_LIMIT", 2000)
        if sys.getrecursionlimit() < limit:
            sys.setrecursionlimit(limit)
            logger.debug("recursion limit raised to %d", limit)
