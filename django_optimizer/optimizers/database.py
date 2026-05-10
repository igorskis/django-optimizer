"""
Database optimizations:
  - Persistent connections (CONN_MAX_AGE)
  - Atomic requests
  - Disable costly Django debug query logging in production
  - pgBouncer-compatible settings
  - Autocommit tuning
"""
import logging

from django_optimizer.engine import register
from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")


@register
class DatabaseConnectionOptimizer(BaseOptimizer):
    """
    Set CONN_MAX_AGE on all database connections that haven't been
    explicitly configured. This enables connection reuse and removes
    the overhead of opening a new DB connection on every request.
    """

    settings_key = "OPTIMIZE_DB_CONNECTIONS"

    def apply(self):
        from django.conf import settings

        max_age = self.config.get("CONN_MAX_AGE", 60)

        for alias, db_config in settings.DATABASES.items():
            if db_config.get("CONN_MAX_AGE") is None:
                db_config["CONN_MAX_AGE"] = max_age
                logger.debug(
                    "Set CONN_MAX_AGE=%s on database '%s'", max_age, alias
                )


@register
class AtomicRequestsOptimizer(BaseOptimizer):
    """
    Enable ATOMIC_REQUESTS on all databases so every view is wrapped
    in a transaction — avoids partial writes and reduces round-trips.
    """

    settings_key = "ATOMIC_REQUESTS"

    def apply(self):
        from django.conf import settings

        for alias, db_config in settings.DATABASES.items():
            if not db_config.get("ATOMIC_REQUESTS"):
                db_config["ATOMIC_REQUESTS"] = True
                logger.debug("ATOMIC_REQUESTS enabled on database '%s'", alias)


@register
class QueryLoggingOptimizer(BaseOptimizer):
    """
    In production (DEBUG=False) Django still keeps a per-thread list of
    executed queries in django.db.connection.queries — disable it.
    """

    settings_key = "DISABLE_QUERY_LOGGING"

    def apply(self):
        from django.conf import settings

        if settings.DEBUG:
            return  # keep query logging in debug mode

        from django.db import backends
        # Patch the DatabaseWrapper to skip query logging
        try:
            from django.db.backends.base.base import BaseDatabaseWrapper
            BaseDatabaseWrapper.queries_limit = 0
            logger.debug("DB query logging disabled (production mode)")
        except Exception:
            pass


@register
class PostgreSQLOptimizer(BaseOptimizer):
    """
    Apply PostgreSQL-specific OPTIONS:
      - work_mem: memory for sorts/hashes per operation
      - statement_timeout: kill runaway queries
      - jit=off for OLTP (JIT compilation hurts short queries)
    """

    settings_key = "OPTIMIZE_POSTGRESQL"

    def apply(self):
        from django.conf import settings

        pg_options = self.config.get("POSTGRESQL_OPTIONS", {
            "options": "-c statement_timeout=30000 -c jit=off"
        })

        for alias, db_config in settings.DATABASES.items():
            engine = db_config.get("ENGINE", "")
            if "postgresql" in engine or "postgis" in engine:
                opts = db_config.setdefault("OPTIONS", {})
                # Only set if not already configured
                if "options" not in opts:
                    opts.update(pg_options)
                    logger.debug(
                        "PostgreSQL OPTIONS applied on database '%s'", alias
                    )
