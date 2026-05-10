"""Tests for the optimization engine."""
import pytest
from django.test import TestCase


class TestOptimizationEngine(TestCase):

    def test_engine_runs_without_error(self):
        """Engine should not raise during startup."""
        from django_optimizer.engine import OptimizationEngine
        engine = OptimizationEngine()
        engine.run()  # should not raise

    def test_gc_tuning(self):
        """GC thresholds should be raised."""
        import gc
        from django_optimizer.optimizers.runtime import GcTuningOptimizer
        original = gc.get_threshold()
        optimizer = GcTuningOptimizer({})
        optimizer.apply()
        new = gc.get_threshold()
        assert new[0] >= original[0]

    def test_database_conn_max_age(self):
        """CONN_MAX_AGE should be set on databases."""
        from django.conf import settings
        from django_optimizer.optimizers.database import DatabaseConnectionOptimizer
        optimizer = DatabaseConnectionOptimizer({})
        optimizer.apply()
        for db in settings.DATABASES.values():
            assert db.get("CONN_MAX_AGE") is not None

    def test_base_optimizer_is_available(self):
        """Base is_available returns True when requires is empty."""
        from django_optimizer.optimizers.runtime import GcTuningOptimizer
        opt = GcTuningOptimizer({})
        assert opt.is_available() is True

    def test_missing_package_not_available(self):
        """Optimizer with missing requires should return is_available=False."""
        from django_optimizer.optimizers.base import BaseOptimizer
        from django_optimizer.engine import register

        class FakeOptimizer(BaseOptimizer):
            requires = ["__nonexistent_package_xyz__"]
            def apply(self): pass

        opt = FakeOptimizer({})
        assert opt.is_available() is False
