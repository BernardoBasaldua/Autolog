"""
Settings SOLO para las pruebas de rendimiento comparativas (antes/después de Argon2id).

Reproduce la configuración anterior del proyecto, en la que Django hasheaba las contraseñas
con PBKDF2-SHA256 (1.000.000 de iteraciones en Django 5.2). Se usa así:

    set DJANGO_SETTINGS_MODULE=autolog.settings_pbkdf2   (o $env:DJANGO_SETTINGS_MODULE en PowerShell)

No usar en producción: la configuración vigente es autolog.settings (Argon2id).
Ver PRUEBAS/02-RENDIMIENTO/README_RENDIMIENTO.md.
"""
from .settings import *  # noqa: F401,F403

# PBKDF2 primero: las contraseñas nuevas se guardan con PBKDF2 y las existentes en PBKDF2
# no se convierten a Argon2 al iniciar sesión.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "autolog.hashers.Argon2idOWASPPasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]
