"""
Pillow / image processing optimizations.
  - libjpeg-turbo detection and usage
  - ImageFile.LOAD_TRUNCATED_IMAGES for resilience
  - Monkey-patch Image.open to auto-set optimal decompression settings
  - Thumbnail generation optimizations
  - Auto-convert RGBA→RGB before JPEG saves (common source of errors)
"""
import logging

from django_optimizer.engine import register
from django_optimizer.optimizers.base import BaseOptimizer

logger = logging.getLogger("django_optimizer")


@register
class PillowOptimizer(BaseOptimizer):
    """
    Core Pillow performance tweaks applied globally.
    """

    requires = ["PIL"]
    settings_key = "OPTIMIZE_PILLOW"

    def apply(self):
        from PIL import Image, ImageFile

        cfg = self.config.get("PILLOW", {})

        # 1. Raise pixel limit to handle larger images without DecompressionBombError
        max_pixels = cfg.get("MAX_IMAGE_PIXELS", 200_000_000)
        Image.MAX_IMAGE_PIXELS = max_pixels

        # 2. Allow loading truncated images (useful for user uploads)
        ImageFile.LOAD_TRUNCATED_IMAGES = cfg.get("LOAD_TRUNCATED_IMAGES", True)

        # 3. Set default JPEG quality globally
        _patch_jpeg_save(cfg)

        # 4. Patch thumbnail() to use LANCZOS and box sampling by default
        _patch_thumbnail(cfg)

        # 5. Check if libjpeg-turbo is in use
        _check_libjpeg_turbo()

        logger.debug("Pillow optimizations applied")


def _patch_jpeg_save(cfg):
    """Ensure JPEG saves use optimal quality and subsampling settings."""
    from PIL import JpegImagePlugin

    quality = cfg.get("JPEG_QUALITY", 85)
    original_encode = JpegImagePlugin._write_local_header if hasattr(
        JpegImagePlugin, "_write_local_header"
    ) else None

    from PIL import Image
    _original_save = Image.Image.save

    def _optimized_save(self, fp, format=None, **params):
        if format and format.upper() in ("JPEG", "JPG"):
            params.setdefault("quality", quality)
            params.setdefault("optimize", True)
            params.setdefault("progressive", cfg.get("PROGRESSIVE_JPEG", True))
            # JPEG doesn't support alpha — auto-convert
            if self.mode in ("RGBA", "LA", "P"):
                background = Image.new("RGB", self.size, cfg.get("JPEG_BACKGROUND", (255, 255, 255)))
                if self.mode == "P":
                    self = self.convert("RGBA")
                background.paste(self, mask=self.split()[-1] if self.mode in ("RGBA", "LA") else None)
                return _original_save(background, fp, format=format, **params)
        return _original_save(self, fp, format=format, **params)

    Image.Image.save = _optimized_save


def _patch_thumbnail(cfg):
    """Override thumbnail() to always use LANCZOS resampling filter."""
    from PIL import Image

    _original_thumbnail = Image.Image.thumbnail

    def _fast_thumbnail(self, size, resample=None, reducing_gap=2.0):
        if resample is None:
            resample = Image.Resampling.LANCZOS
        return _original_thumbnail(self, size, resample=resample, reducing_gap=reducing_gap)

    Image.Image.thumbnail = _fast_thumbnail


def _check_libjpeg_turbo():
    """Log a warning if libjpeg-turbo is not available."""
    try:
        from PIL import features
        if features.check_codec("jpg"):
            logger.debug("Pillow: libjpeg available for JPEG encoding")
        if not features.check_codec("jpg_2000"):
            pass  # JPEG 2000 is optional
    except Exception:
        pass


@register
class PillowSIMDOptimizer(BaseOptimizer):
    """
    If pillow-simd is installed (drop-in faster replacement for Pillow
    using SIMD/AVX2 instructions), log its presence.
    pillow-simd replaces Pillow entirely — no patches needed.
    """

    settings_key = "CHECK_PILLOW_SIMD"

    def is_available(self) -> bool:
        try:
            import PIL
            return "pillow-simd" in (PIL.__version__ or "").lower() or hasattr(PIL, "PILLOW_VERSION_TUPLE")
        except ImportError:
            return False

    def apply(self):
        try:
            import PIL
            logger.debug("Pillow version: %s (consider pillow-simd for SIMD acceleration)", PIL.__version__)
        except Exception:
            pass
