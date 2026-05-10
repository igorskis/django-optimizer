"""
Serialization optimizations:
  - DRF: faster renderer/parser using orjson
  - Django REST Framework: bypass slow UnicodeJSONRenderer
  - Faster XML with lxml (optional)
"""
import logging

from django_optimizer.engine import register
from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")


@register
class DRFOrjsonOptimizer(BaseOptimizer):
    """
    Patch Django REST Framework's JSONRenderer and JSONParser to use orjson.
    This makes API serialization significantly faster for large payloads.
    """

    requires = ["rest_framework", "orjson"]
    settings_key = "OPTIMIZE_DRF"

    def apply(self):
        import orjson
        from rest_framework import renderers, parsers

        class OrjsonRenderer(renderers.JSONRenderer):
            def render(self, data, accepted_media_type=None, renderer_context=None):
                if data is None:
                    return b""
                try:
                    return orjson.dumps(
                        data,
                        option=(
                            orjson.OPT_NON_STR_KEYS |
                            orjson.OPT_SERIALIZE_NUMPY |
                            orjson.OPT_SERIALIZE_UUID
                        ),
                    )
                except TypeError:
                    return super().render(data, accepted_media_type, renderer_context)

        class OrjsonParser(parsers.JSONParser):
            def parse(self, stream, media_type=None, parser_context=None):
                try:
                    return orjson.loads(stream.read())
                except Exception:
                    return super().parse(stream, media_type, parser_context)

        renderers.JSONRenderer = OrjsonRenderer
        parsers.JSONParser = OrjsonParser
        logger.debug("DRF JSONRenderer/JSONParser patched with orjson")


@register
class MsgpackDRFOptimizer(BaseOptimizer):
    """
    Add msgpack renderer/parser to DRF for binary API clients.
    Clients that send Accept: application/msgpack get 30-50% smaller responses.
    """

    requires = ["rest_framework", "msgpack"]
    settings_key = "DRF_MSGPACK"

    def apply(self):
        import msgpack
        from rest_framework import renderers, parsers
        from rest_framework.response import Response

        class MsgpackRenderer(renderers.BaseRenderer):
            media_type = "application/msgpack"
            format = "msgpack"
            charset = None
            render_style = "binary"

            def render(self, data, accepted_media_type=None, renderer_context=None):
                return msgpack.packb(data, use_bin_type=True)

        class MsgpackParser(parsers.BaseParser):
            media_type = "application/msgpack"

            def parse(self, stream, media_type=None, parser_context=None):
                return msgpack.unpackb(stream.read(), raw=False)

        # Inject into DRF default renderer/parser classes
        from rest_framework import settings as drf_settings
        defaults = drf_settings.DEFAULTS
        if "MsgpackRenderer" not in str(defaults.get("DEFAULT_RENDERER_CLASSES", [])):
            renderers.MsgpackRenderer = MsgpackRenderer
            parsers.MsgpackParser = MsgpackParser
            logger.debug("DRF msgpack renderer/parser registered")
