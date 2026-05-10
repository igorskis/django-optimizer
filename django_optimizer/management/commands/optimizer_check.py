"""
Management command: python manage.py optimizer_check

Scans the Django project and prints a detailed report of:
  - Applied optimizations
  - Available but disabled optimizations
  - Missing packages that would unlock additional optimizations
  - Performance recommendations
"""
import importlib
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = "Show django-optimizer status and recommendations"

    def add_arguments(self, parser):
        parser.add_argument(
            "--json", action="store_true",
            help="Output as JSON"
        )

    def handle(self, *args, **options):
        from django_optimizer.engine import OPTIMIZER_REGISTRY

        results = {
            "applied": [],
            "skipped": [],
            "missing_packages": [],
            "recommendations": [],
        }

        config = getattr(settings, "DJANGO_OPTIMIZER", {})

        for optimizer_cls in OPTIMIZER_REGISTRY:
            optimizer = optimizer_cls(config)
            name = optimizer_cls.__name__

            if not optimizer.is_available():
                missing = [r for r in optimizer.requires if not _can_import(r)]
                results["missing_packages"].append({
                    "optimizer": name,
                    "missing": missing,
                })
            elif not optimizer.is_enabled():
                results["skipped"].append(name)
            else:
                results["applied"].append(name)

        results["recommendations"] = _build_recommendations(settings)

        if options["json"]:
            import json
            self.stdout.write(json.dumps(results, indent=2))
            return

        self._print_report(results)

    def _print_report(self, results):
        self.stdout.write(self.style.SUCCESS("\n╔══════════════════════════════════════╗"))
        self.stdout.write(self.style.SUCCESS("║      django-optimizer  report        ║"))
        self.stdout.write(self.style.SUCCESS("╚══════════════════════════════════════╝\n"))

        self.stdout.write(self.style.SUCCESS(f"✓ Applied ({len(results['applied'])}):"))
        for name in results["applied"]:
            self.stdout.write(f"  • {name}")

        if results["skipped"]:
            self.stdout.write(self.style.WARNING(f"\n⏸ Skipped ({len(results['skipped'])}):"))
            for name in results["skipped"]:
                self.stdout.write(f"  • {name}")

        if results["missing_packages"]:
            self.stdout.write(self.style.ERROR(f"\n✗ Unlockable (install packages):"))
            for item in results["missing_packages"]:
                pkgs = ", ".join(item["missing"])
                self.stdout.write(f"  • {item['optimizer']}  →  pip install {pkgs}")

        if results["recommendations"]:
            self.stdout.write(self.style.WARNING(f"\n💡 Recommendations:"))
            for rec in results["recommendations"]:
                self.stdout.write(f"  • {rec}")

        self.stdout.write("")


def _can_import(module_name: str) -> bool:
    try:
        importlib.import_module(module_name)
        return True
    except ImportError:
        return False


def _build_recommendations(settings) -> list:
    recs = []

    if not getattr(settings, "CACHES", {}) or settings.CACHES == {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    }:
        recs.append("Use Redis as cache backend: pip install django-redis hiredis")

    for alias, db in getattr(settings, "DATABASES", {}).items():
        if db.get("CONN_MAX_AGE") is None:
            recs.append(f"Set CONN_MAX_AGE on database '{alias}' to enable connection reuse")

    if settings.DEBUG:
        recs.append("DEBUG=True — many optimizations are bypassed. Set DEBUG=False in production.")

    if not _can_import("uvloop"):
        recs.append("Install uvloop for 2-4x faster async I/O: pip install uvloop")

    if not _can_import("orjson"):
        recs.append("Install orjson for 10x faster JSON: pip install orjson")

    if not _can_import("hiredis"):
        recs.append("Install hiredis for 10x faster Redis parsing: pip install hiredis")

    return recs
