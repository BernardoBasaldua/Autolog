"""
Settings SOLO para las pruebas de interfaz (Katalon y Playwright).

Es la configuración normal del proyecto, pero con una base propia (db_interfaz.sqlite3),
para no mezclar estos datos con los de desarrollo ni con los de rendimiento.

La base se crea con PRUEBAS/03-INTERFAZ/seed_interfaz.py.
"""
from .settings import *  # noqa: F401,F403
from .settings import BASE_DIR

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db_interfaz.sqlite3",
    }
}
