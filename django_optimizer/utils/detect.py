"""Utility functions for package detection and environment probing."""
import importlib
import sys


def is_installed(package: str) -> bool:
    try:
        importlib.import_module(package)
        return True
    except ImportError:
        return False


def django_version():
    import django
    return django.VERSION


def is_production() -> bool:
    from django.conf import settings
    return not settings.DEBUG


def get_installed_packages() -> list:
    """Return list of top-level importable package names."""
    import importlib.metadata
    try:
        return [dist.metadata["Name"] for dist in importlib.metadata.distributions()]
    except Exception:
        return []
