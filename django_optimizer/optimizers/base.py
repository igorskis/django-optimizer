"""Base class for all optimizers."""
import importlib
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class BaseOptimizer(ABC):
    """
    All optimizers inherit from this.
    
    Subclasses only need to implement:
      - requires: list of packages that must be installed
      - apply(): the actual optimization logic
    """

    #: pip package names (or importable module names) that must be present
    requires: list = []

    #: key in DJANGO_OPTIMIZER settings dict to enable/disable this optimizer
    settings_key: Optional[str] = None

    def __init__(self, config: Dict[str, Any]):
        self.config = config

    def is_available(self) -> bool:
        """Returns True if all required packages are importable."""
        for pkg in self.requires:
            try:
                importlib.import_module(pkg)
            except ImportError:
                return False
        return True

    def is_enabled(self) -> bool:
        """Returns True unless explicitly disabled in DJANGO_OPTIMIZER settings."""
        if self.settings_key is None:
            return True
        return self.config.get(self.settings_key, True)

    @abstractmethod
    def apply(self):
        """Apply the optimization. Must not raise unless something is truly broken."""
        ...

    def __repr__(self):
        return f"<{self.__class__.__name__}>"
