SECRET_KEY = "test-secret-key-for-django-optimizer"
DEBUG = True
INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django_optimizer",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}
DJANGO_OPTIMIZER = {
    "TUNE_GC": True,
    "USE_UVLOOP": False,  # disable in tests
    "ASYNC_LOGGING": False,
}
