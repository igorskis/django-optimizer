"""
Optional profiling middleware — attach to MIDDLEWARE in development.
Adds X-Request-Time and X-DB-Queries headers to every response.
"""
import time
import logging

from django.db import connection

logger = logging.getLogger("django_optimizer")


class ProfilingMiddleware:
    """
    Adds diagnostic headers:
      X-Request-Time: <ms>
      X-DB-Queries: <count>
      X-DB-Time: <ms>

    Use in development only. Add to MIDDLEWARE:
      'django_optimizer.middleware.profiling.ProfilingMiddleware'
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()
        query_count_before = len(connection.queries)

        response = self.get_response(request)

        elapsed_ms = (time.perf_counter() - start) * 1000
        queries = connection.queries[query_count_before:]
        db_time_ms = sum(float(q.get("time", 0)) * 1000 for q in queries)

        response["X-Request-Time"] = f"{elapsed_ms:.2f}ms"
        response["X-DB-Queries"] = str(len(queries))
        response["X-DB-Time"] = f"{db_time_ms:.2f}ms"

        if elapsed_ms > 1000:
            logger.warning(
                "Slow request: %s %s took %.0fms (%d queries)",
                request.method, request.path, elapsed_ms, len(queries)
            )

        return response


class SlowQueryMiddleware:
    """
    Logs queries that take longer than a threshold.
    Add to MIDDLEWARE and configure:
      DJANGO_OPTIMIZER = {"SLOW_QUERY_MS": 100}
    """

    def __init__(self, get_response):
        from django.conf import settings
        self.get_response = get_response
        cfg = getattr(settings, "DJANGO_OPTIMIZER", {})
        self.threshold_ms = cfg.get("SLOW_QUERY_MS", 100)

    def __call__(self, request):
        response = self.get_response(request)
        return response

    def process_response(self, request, response):
        for query in connection.queries:
            duration = float(query.get("time", 0)) * 1000
            if duration > self.threshold_ms:
                logger.warning(
                    "Slow query (%.0fms): %s", duration, query["sql"][:200]
                )
        return response
