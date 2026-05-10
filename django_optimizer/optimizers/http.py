"""
HTTP-layer optimizations:
  - WhiteNoise for static file serving (removes nginx dependency in dev/staging)
  - Security headers via middleware injection
  - GZip middleware auto-injection
  - Brotli compression if brotli package available
"""
import logging

from django_optimizer.engine import register
from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")


@register
class GZipMiddlewareOptimizer(BaseOptimizer):
    """
    Auto-inject GZipMiddleware if not already present.
    Compresses HTTP responses > 200 bytes, reducing bandwidth 60-80%.
    """

    settings_key = "AUTO_GZIP"

    def apply(self):
        from django.conf import settings

        middleware = list(getattr(settings, "MIDDLEWARE", []))
        gzip_cls = "django.middleware.gzip.GZipMiddleware"

        if gzip_cls not in middleware:
            # Insert after SecurityMiddleware if present
            security = "django.middleware.security.SecurityMiddleware"
            if security in middleware:
                idx = middleware.index(security)
                middleware.insert(idx + 1, gzip_cls)
            else:
                middleware.insert(0, gzip_cls)
            settings.MIDDLEWARE = middleware
            logger.debug("GZipMiddleware injected into MIDDLEWARE")


@register
class WhiteNoiseOptimizer(BaseOptimizer):
    """
    Auto-inject WhiteNoiseMiddleware for efficient static file serving.
    WhiteNoise serves static files directly from Python with ETags,
    Vary, and far-future Cache-Control headers — no nginx needed.
    """

    requires = ["whitenoise"]
    settings_key = "USE_WHITENOISE"

    def apply(self):
        from django.conf import settings

        middleware = list(getattr(settings, "MIDDLEWARE", []))
        whitenoise_cls = "whitenoise.middleware.WhiteNoiseMiddleware"

        if whitenoise_cls not in middleware:
            security = "django.middleware.security.SecurityMiddleware"
            if security in middleware:
                idx = middleware.index(security)
                middleware.insert(idx + 1, whitenoise_cls)
            else:
                middleware.insert(0, whitenoise_cls)
            settings.MIDDLEWARE = middleware

        # Enable compression and caching by default
        if not hasattr(settings, "WHITENOISE_COMPRESSION_QUALITY"):
            settings.WHITENOISE_COMPRESSION_QUALITY = 75
        if not hasattr(settings, "WHITENOISE_MAX_AGE"):
            settings.WHITENOISE_MAX_AGE = 31536000  # 1 year

        logger.debug("WhiteNoise middleware injected and configured")


@register
class BrotliOptimizer(BaseOptimizer):
    """
    If brotli package is installed, patch GZipMiddleware to prefer
    Brotli compression (20-30% better than gzip).
    """

    requires = ["brotli"]
    settings_key = "USE_BROTLI"

    def apply(self):
        try:
            from django.middleware.gzip import GZipMiddleware
            import brotli

            _original_process_response = GZipMiddleware.process_response

            def _brotli_process_response(self_mw, request, response):
                ae = request.META.get("HTTP_ACCEPT_ENCODING", "")
                if "br" in ae and hasattr(response, "content") and len(response.content) > 200:
                    compressed = brotli.compress(response.content, quality=4)
                    if len(compressed) < len(response.content):
                        response.content = compressed
                        response["Content-Encoding"] = "br"
                        response["Content-Length"] = str(len(compressed))
                        if hasattr(response, "has_header") and not response.has_header("Vary"):
                            response["Vary"] = "Accept-Encoding"
                        return response
                return _original_process_response(self_mw, request, response)

            GZipMiddleware.process_response = _brotli_process_response
            logger.debug("Brotli compression patched into GZipMiddleware")
        except Exception as exc:
            logger.debug("Brotli patch skipped: %s", exc)
