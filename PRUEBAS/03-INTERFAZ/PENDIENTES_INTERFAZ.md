# Pruebas de interfaz: qué falta y qué reforzar

**Situación al 28/12/2026:** 36 casos, 36 pasan. Abren 16 de las 26 pantallas (61,5 %) y la consigna pide 80 %.
**Con los casos nuevos:** 49 casos y 23 de 26 pantallas (**88,5 %**).

Los casos ya están en `playwright/tests/`. Se probaron el 29/12/2026 en una copia aislada, con la base recién creada y los defectos de la orden ya corregidos: 49 de 49 pasaron, sin reintentos.

| Archivo en `playwright/tests/` | Qué cambió |
|---|---|
| `cobertura.spec.js` | Archivo nuevo con los 13 casos nuevos |
| `cliente.spec.js` | Refuerza CP-CL-01, 05, 06 y 09 |
| `registro.spec.js` | Refuerza CP-REG-03 |
| `taller.spec.js` | Refuerza CP-TA-01, 02, 07, 09, 10, 13 y 14. Amplía CP-TA-12 |

---

## 1. Paso a paso

**1.** Si la aplicación está corriendo, detenerla (`Ctrl+C` en su terminal).

**2.** Recrear la base de pruebas. En PowerShell:

```powershell
cd C:\Autolog\PRUEBAS\03-INTERFAZ
..\..\BACKEND\venv\Scripts\python.exe seed_interfaz.py
```

**3.** Levantar la aplicación. En Git Bash, desde `C:\Autolog`:

```bash
PYTHONUTF8=1 DJANGO_SETTINGS_MODULE=autolog.settings_interfaz bash start.sh
```

**4.** Esperar a que `http://localhost:4200` muestre el login.

**5.** Correr primero lo nuevo. En PowerShell:

```powershell
cd C:\Autolog\PRUEBAS\03-INTERFAZ\playwright
npx playwright test tests/cobertura.spec.js --headed
```

Resultado esperado: `13 passed`.

**6.** Repetir el paso 2 y correr todo, que es la corrida que queda como evidencia:

```powershell
npm test
npm run report
```

Resultado esperado: `49 passed`. No hace falta detener la aplicación para recrear la base.

**Si algo falla:** el detalle está en `logs/errores/` y la captura en el reporte. Si fallan todos, lo más probable es que la aplicación no esté corriendo o que falte `npx playwright install chromium`.

**Para el video:** Playwright solo guarda video de los casos que fallan. Para tener uno por caso, cambiar `video: 'retain-on-failure'` por `video: 'on'` en `playwright.config.js` antes del paso 6, o grabar la pantalla.

---

## 2. Lo que falta: casos nuevos

### Pantallas sin cubrir

| Caso | Pantalla | Pasos | Resultado esperado |
|---|---|---|---|
| **CP-CL-10** | `/cliente/seleccion-usuario/:id` | Como cliente, en PW002AA: "Administrar permisos" → "+ Nuevo permiso" → "Talleres existentes" → "Otorgar permiso" al Taller Playwright. Volver y "Revocar" | "Permiso creado con éxito" y el botón desaparece. El taller figura en los permisos otorgados. Al revocar: "No hay permisos otorgados." |
| **CP-CL-11** | `/cliente/vehiculos/seleccion-vehiculo` | Como cliente: "Agregar Vehículo" → "Crear nuevo vehículo" → FORD, Ranger, patente nueva, 2022 → "Registrar vehículo" | El titular está fijo. El botón se habilita con el formulario completo. Vuelve al inicio y el vehículo aparece |
| **CP-TA-15** | `/taller/vehiculos/:id/ordenes` | Como taller: Vehículos → "Ver detalles" de PW002AA | Título con marca, modelo y patente. Aparece "Service general" con 72.000 km. No aparecen órdenes de PW001AA |
| **CP-TA-16** | `/taller/clientes/seleccion-usuario` | Clientes → "+ Agregar cliente" → buscar `Carlos`; después, un nombre inexistente | Una sola tarjeta, con su email. Luego "No se encontraron usuarios." |
| **CP-TA-17** | `/taller/vehiculos/seleccion-vehiculo` y `/taller/form-cliente` | Vehículos → "+ Agregar vehículo" → "Crear nuevo vehículo" → "Nuevo cliente" → completar y registrar → elegirlo como propietario → registrar el vehículo | No se pide contraseña. Vuelve al alta del vehículo con el cliente disponible. El vehículo se encuentra por patente |
| **CP-TA-18** | `/taller/form-vehiculo` | "Nueva Orden" → fecha y hora → "Nuevo" junto a Cliente → registrar → "Nuevo" junto a Vehículo → registrar → "Confirmar orden" | Después de cada alta vuelve a la orden, con lo creado ya elegido y el mismo turno. El propietario del vehículo viene bloqueado. La orden queda Pendiente |

### Flujos principales sin probar

| Caso | Pasos | Resultado esperado |
|---|---|---|
| **CP-TA-19** Crear orden | "Nueva Orden" → PW001AA → fecha futura, 15:00 → 56500 km → observaciones → "Confirmar orden" | El cliente se completa solo. La orden nace **Pendiente**, con "Editar" y "Eliminar". Aparece en la agenda |
| **CP-TA-20** Finalizar | Crear una preventiva con turno pasado y 60000 km → "Finalizar" → confirmar | Nace **En proceso**. Se propone la fecha de hoy. Pasa a **Finalizada**, con próximo service a los 70000 km y sin botones |
| **CP-TA-21** Anular | Crear una con turno pasado → "Anular orden" → confirmar → recargar | "Orden anulada." Sigue **Anulada** después de recargar, sin botones |
| **CP-TA-22** Eliminar | Crear una futura → "Eliminar orden" → confirmar → recargar | "Orden eliminada." Ya no está en el listado |
| **CP-TA-23** Doble clic | Completar una orden → doble clic en "Confirmar orden" | Se envía una sola orden |
| **CP-TA-24** Entrega inválida | Completar una orden futura con fecha de entrega → confirmar. Después, borrar esa fecha → confirmar | "El turno todavía no ocurrió: dejá vacía la fecha de entrega." Sin la fecha, la orden se crea |
| **CP-REG-08** Registrar taller | `/registrarse` → "Registrar establecimiento" → datos del taller y del administrador → registrar → iniciar sesión | Va a `/login`. El usuario nuevo entra a su taller, sin órdenes |

### Pantallas que quedan afuera (3)

- `/cliente/talleres/:id/pedir_turno` y su pantalla `seleccionar`: el botón "Pedir turno" está retirado.
- `/taller/turnos/detalle`: ningún enlace llega a ella.

---

## 3. Lo que hay que reforzar

| Caso | Qué verificaba | Qué verifica ahora |
|---|---|---|
| CP-CL-01 | Que hubiera una lista o la palabra "vehículo" | Los dos vehículos y el próximo service calculado (82000 km) |
| CP-CL-05 | Que apareciera alguna palabra como "mantenimiento" | El turno próximo con su vehículo y taller, y el próximo service calculado (82.000 km) |
| CP-CL-06 | Que apareciera la palabra "turno" | Los filtros por fecha y por vehículo, con órdenes concretas |
| CP-CL-09 | Que apareciera algún dato | Editar la dirección, guardar, recargar y ver el cambio |
| CP-REG-03 | Que cambiara la URL | Que el usuario registrado pueda iniciar sesión |
| CP-TA-01 | Que apareciera la palabra "orden" | Columnas y órdenes en los cuatro estados |
| CP-TA-02 | Que existiera un campo de texto | Que filtre por vehículo y por cliente, y que "Limpiar" restaure la lista |
| CP-TA-07 | Podía pasar antes de cargar los datos | Que una orden finalizada y una anulada no tengan botones |
| CP-TA-09 | **Pasaba con la lista vacía** | Entrando por URL: los datos del cliente, su detalle y la búsqueda |
| CP-TA-10 | **Pasaba con la lista vacía** | Entrando por URL: los dos vehículos y el filtro por patente |
| CP-TA-12 | Días y horarios del taller | Además, que el "+" y el clic en una celda libre de la agenda lleven las 20:00 a la orden |
| CP-TA-13 | Que apareciera un número entre 07 y 17 | Que el turno esté en su día y que abra su detalle |
| CP-TA-14 | Que apareciera la palabra "taller" | Editar los datos, guardar y ver el cambio |

---

## 4. Defectos encontrados

### Corregidos el 29/12/2026

| Código | Defecto | Cómo quedó | Lo verifica |
|---|---|---|---|
| **DI-01** | Al crear un cliente o un vehículo desde "Nueva Orden" no se volvía a la orden | Vuelve con lo creado ya elegido y el mismo turno. Los demás campos se completan de nuevo | CP-TA-18 |
| **DI-03** | Clientes y Vehículos del taller quedaban vacíos al recargar o al entrar por URL | Cargan siempre: si el taller no está en memoria, se lo pide al servidor | CP-TA-09 y CP-TA-10 (entran por URL) |
| **DI-04** | `/cliente/pm` mostraba datos de ejemplo fijos | Muestra los turnos próximos y el próximo service de los vehículos del cliente. Todavía no tiene enlace en el menú: se entra por URL | CP-CL-05 |
| **DI-05** | El clic en una celda libre de la agenda iba a una ruta que no existe | Abre "Nueva Orden" con ese día y hora, igual que el "+" | CP-TA-12 |
| **DI-06** | La API aceptaba órdenes de clientes, de otro taller o con un cliente que no era el titular | Solo el personal del taller, para su propio taller y con el titular del vehículo | `BACKEND/ordenes/tests.py` |
| **DI-07** | El próximo service cambiaba al crear la orden | Cambia al finalizar el último preventivo. Sin odómetro no se estima el kilometraje | CP-TA-20 (cálculo) y `BACKEND/ordenes/tests.py` |
| **DI-08** | Una orden podía nacer Finalizada con el turno en el futuro, y borrar la fecha de entrega daba error | La entrega no puede ser anterior al turno ni cargarse antes de que ocurra. La pantalla muestra el motivo | CP-TA-24 |
| **DI-09** | Un doble clic creaba dos órdenes | El botón se deshabilita al enviar | CP-TA-23 |

### Pendientes

Las pruebas no fallan por estos defectos: los esquivan o no los tocan.

| Código | Defecto | Cómo verlo |
|---|---|---|
| **DI-02** | Al ceder la titularidad se navega a `/cliente/vehiculos`, que no existe (visto en el código, sin ejecutar) | "Ceder titularidad" a otro cliente |
| **DI-10** | La API permite que el taller elimine una orden ya finalizada. La pantalla no ofrece el botón | `DELETE /api/ordenes/{id}/` |

---

## 5. Después de la corrida

- [ ] Usar las tablas de las secciones 2 y 3 como base del documento del plan de pruebas.
- [ ] Grabar el video y subirlo a Drive con el plan y los archivos de Playwright. Después, avisar por mail.
- [ ] Actualizar el resultado en `CLAUDE.md` y en el Excel: todavía dicen 30 OK y 6 omitidos.
