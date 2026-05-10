from setuptools import setup, find_packages

with open("README.md", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="django-optimizer",
    version="0.1.0",
    author="Igor Usikow",
    description="Zero-code-change performance framework for Django, Celery, Pillow and more",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/igorskis/django-optimizer",
    packages=find_packages(exclude=["tests*"]),
    python_requires=">=3.9",
    install_requires=[
        "Django>=3.2",
    ],
    extras_require={
        "full": [
            "uvloop>=0.17",
            "orjson>=3.8",
            "hiredis>=2.0",
            "msgpack>=1.0",
            "brotli>=1.0",
            "whitenoise>=6.0",
            "structlog>=23.0",
        ],
        "celery": [
            "celery>=5.0",
            "django-celery-beat>=2.0",
        ],
        "pillow": [
            "Pillow>=9.0",
        ],
        "drf": [
            "djangorestframework>=3.14",
            "orjson>=3.8",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Framework :: Django",
        "Framework :: Django :: 3.2",
        "Framework :: Django :: 4.0",
        "Framework :: Django :: 4.1",
        "Framework :: Django :: 4.2",
        "Framework :: Django :: 5.0",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Internet :: WWW/HTTP",
        "Topic :: Software Development :: Libraries :: Application Frameworks",
    ],
    entry_points={
        "console_scripts": [],
    },
)
