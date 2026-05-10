"""
Logging optimizations:
  - Disable propagation to root logger in production
  - Use QueueHandler for non-blocking logging
  - StructLog integration if available
"""
import logging

from django_optimizer.engine import register
from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")


@register
class AsyncLoggingOptimizer(BaseOptimizer):
    """
    Install a QueueListener so logging calls are non-blocking.
    Django logging calls happen synchronously during request handling —
    this moves them to a background thread.
    """

    settings_key = "ASYNC_LOGGING"

    def apply(self):
        import queue
        import logging.handlers

        log_queue = queue.SimpleQueue()
        queue_handler = logging.handlers.QueueHandler(log_queue)

        root = logging.getLogger()
        existing_handlers = root.handlers[:]

        if existing_handlers and not any(
            isinstance(h, logging.handlers.QueueHandler) for h in existing_handlers
        ):
            listener = logging.handlers.QueueListener(
                log_queue, *existing_handlers, respect_handler_level=True
            )
            root.handlers = [queue_handler]
            listener.start()

            import atexit
            atexit.register(listener.stop)
            logger.debug("Async QueueListener logging installed")


@register
class StructlogOptimizer(BaseOptimizer):
    """
    Configure structlog with optimal processors if available.
    Structlog is faster and produces machine-readable structured logs.
    """

    requires = ["structlog"]
    settings_key = "USE_STRUCTLOG"

    def apply(self):
        import structlog

        if structlog.is_configured():
            return

        structlog.configure(
            processors=[
                structlog.contextvars.merge_contextvars,
                structlog.processors.add_log_level,
                structlog.processors.StackInfoRenderer(),
                structlog.dev.set_exc_info,
                structlog.processors.TimeStamper(fmt="iso", utc=True),
                structlog.processors.JSONRenderer(),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
            context_class=dict,
            logger_factory=structlog.PrintLoggerFactory(),
            cache_logger_on_first_use=True,
        )
        logger.debug("structlog configured with JSON processors")
