from django.contrib.auth.hashers import Argon2PasswordHasher


class Argon2idOWASPPasswordHasher(Argon2PasswordHasher):
    """
    Argon2id con los parámetros mínimos recomendados por OWASP
    (Password Storage Cheat Sheet): m = 19 MiB, t = 2, p = 1.

    Los valores por defecto de Django (m = 100 MiB, p = 8) y PBKDF2 con 1.000.000 de
    iteraciones hacían que cada login costara entre 90 y 430 ms de CPU, lo que limitaba
    la cantidad de usuarios concurrentes (ver EXPLICACION/MEDICION_EFICIENCIA_DESEMPENO.md).
    Con estos parámetros verificar una contraseña tarda unos 30 ms y sigue siendo
    resistente a ataques por GPU gracias al costo de memoria.

    Mantiene el algoritmo "argon2": los hashes guardan sus propios parámetros, y Django
    los actualiza automáticamente en el próximo login si no coinciden con estos.
    """

    time_cost = 2
    memory_cost = 19456  # KiB = 19 MiB
    parallelism = 1
