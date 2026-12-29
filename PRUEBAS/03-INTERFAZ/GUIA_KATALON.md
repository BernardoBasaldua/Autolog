# Guía de Pruebas de Interfaz — AutoLog
## Para ejecutar en Katalon Studio

**Proyecto:** AutoLog — UTN FRD 2025  
**Tipo de pruebas:** Interfaz (Caja Negra)  
**Herramienta:** Katalon Studio + Chrome  
**URL base frontend:** `http://localhost:4200`  
**URL base backend:** `http://127.0.0.1:8000`

---

## Requisitos previos

1. Crear la base de pruebas con `seed_interfaz.py` (ver sección **Datos de prueba**).
2. Tener la aplicación corriendo **con esa base**. En Git Bash, desde la raíz del proyecto:
   `PYTHONUTF8=1 DJANGO_SETTINGS_MODULE=autolog.settings_interfaz bash start.sh`
3. En Katalon: `Project > Settings > Execution > Default Execution` → **Chrome**.

---

## Datos de prueba

| Rol      | Nombre de usuario    | Contraseña      | Email                         |
|----------|----------------------|-----------------|-------------------------------|
| Cliente  | `cliente_playwright` | `AutoLog2025!`  | `cliente_playwright@test.com` |
| Técnico  | `tecnico_playwright` | `AutoLog2025!`  | `tecnico_playwright@test.com` |

> El login pide el **nombre de usuario**, no el email. "Técnico" es el usuario que administra el taller; el "Responsable Técnico" de una OT es un texto libre y no necesita usuario.

Para crear la base, en PowerShell y desde `PRUEBAS/03-INTERFAZ`:

```powershell
..\..\BACKEND\venv\Scripts\python.exe seed_interfaz.py
```

El script crea los dos usuarios, el "Taller Playwright", los vehículos `PW001AA` y `PW002AA` (del cliente) y 7 OTs: 2 finalizadas, 1 anulada, 2 en proceso y 2 pendientes. Usa una base propia (`BACKEND/db_interfaz.sqlite3`) y no toca la de desarrollo.

> Volver a ejecutarlo antes de cada corrida completa: borra lo que crearon las pruebas anteriores y recalcula las fechas de los turnos.

---

## Módulo 1 — Autenticación (AU)

### CP-AU-01 | Login válido como Cliente

- **Requisito:** AU — Login con JWT  
- **Estrategia:** Caja Negra | **Técnica:** Clases de equivalencia  
- **Condición inicial:** Usuario en `http://localhost:4200/login`

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | Navegar a | `/login` | Se muestra el formulario de login |
| 2 | Ingresar nombre de usuario | `cliente_playwright` | Campo completo |
| 3 | Ingresar contraseña | `AutoLog2025!` | Campo completo (enmascarado) |
| 4 | Click en "Iniciar sesión" | — | Redirige a `/cliente` |
| 5 | Verificar URL | — | URL contiene `/cliente` |

---

### CP-AU-02 | Login válido como Técnico

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | Navegar a | `/login` | Formulario de login visible |
| 2 | Ingresar nombre de usuario | `tecnico_playwright` | Campo completo |
| 3 | Ingresar contraseña | `AutoLog2025!` | Campo completo |
| 4 | Click en "Iniciar sesión" | — | Redirige a `/taller` |

---

### CP-AU-03 | Login con contraseña incorrecta

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | Navegar a | `/login` | — |
| 2 | Ingresar nombre de usuario | `cliente_playwright` | — |
| 3 | Ingresar contraseña | `contraseña_mal` | — |
| 4 | Click en "Iniciar sesión" | — | **NO** redirige. Aparece mensaje de error (credenciales inválidas) |

---

### CP-AU-04 | Login con campos vacíos

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | Navegar a | `/login` | — |
| 2 | Click en "Iniciar sesión" sin llenar nada | — | Permanece en `/login`. Mensaje/indicador de campo requerido |

---

### CP-AU-05 | Login con usuario inexistente

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | Navegar a | `/login` | — |
| 2 | Nombre de usuario | `usuario_inexistente` | — |
| 3 | Contraseña | `cualquiera123` | — |
| 4 | Click en "Iniciar sesión" | — | Mensaje de error. Permanece en `/login` |

---

### CP-AU-06 | Cerrar sesión

- **Condición inicial:** Usuario Cliente autenticado en `/cliente`

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | Click en "Cerrar sesión" / botón logout | — | Redirige a `/login` |
| 2 | Intentar navegar a `/cliente` manualmente | — | Redirige a `/login` (token eliminado) |

---

## Módulo 2 — Registro (REG)

### CP-REG-01 | Pantalla /registrarse muestra opciones de tipo de usuario

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/registrarse` | Página con opción **Cliente** y opción **Taller/Establecimiento** |

---

### CP-REG-02 | Registro exitoso como Cliente

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | Navegar a `/registrarse` | | |
| 2 | Click en la opción "Registrar cliente" | | Formulario de cliente visible |
| 3 | Nombre de usuario | `maria_test` | |
| 4 | Nombre | `María` | |
| 5 | Apellido | `Test` | |
| 6 | DNI | `45000099` | |
| 7 | Teléfono | `+5493513999999` | |
| 8 | Correo electrónico | `nuevo_cliente@test.com` | |
| 9 | Contraseña | `AutoLog2025!` | |
| 10 | Confirmar contraseña | `AutoLog2025!` | Se habilita el botón "Registrar cliente" al pie del formulario |
| 11 | Click en el botón "Registrar cliente" del pie | | Redirige a `/login` |

> La opción del paso 2 y el botón del paso 11 tienen el mismo texto. En Katalon, identificar el segundo por `type="submit"`.

---

### CP-REG-03 | Registro con email duplicado muestra error

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1–2 | Igual que en CP-REG-02 | | Formulario de cliente visible |
| 3 | Nombre de usuario | `maria_duplicada` | |
| 4–5 | Nombre y apellido | `María` / `Test` | |
| 6 | DNI | `45000098` | |
| 7 | Teléfono | `+5493513999998` | |
| 8 | Correo electrónico (ya registrado) | `cliente_playwright@test.com` | |
| 9–10 | Contraseña y confirmación | `AutoLog2025!` | Se habilita el botón "Registrar cliente" |
| 11 | Click en el botón "Registrar cliente" del pie | | Mensaje de error que empieza con "Correo electrónico: Ya existe". Permanece en `/registrarse` |

> Usuario, DNI y teléfono son distintos de los de CP-REG-02 para que el único dato duplicado sea el email.

---

### CP-REG-04 | Registro con campos vacíos no procede

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/registrarse` y elegir "Registrar cliente" | Formulario de cliente visible |
| 2 | No completar nada y revisar el botón "Registrar cliente" del pie | Botón deshabilitado: no se puede enviar el formulario |

---

## Módulo 3 — Cliente (CL)

> **Condición inicial de todos los casos:** Usuario **Cliente** autenticado.

### CP-CL-01 | Dashboard muestra vehículos del cliente

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/cliente` | Lista de vehículos registrados **o** mensaje "Sin vehículos registrados" |

---

### CP-CL-02 | Acceso a ruta protegida sin sesión redirige a login

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Sin sesión activa, navegar a `/cliente` | Redirige automáticamente a `/login` |

---

### CP-CL-03 | Historial de vehículo muestra órdenes de trabajo

- **Condición:** El cliente tiene al menos un vehículo registrado.

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | En `/cliente`, hacer click en "Historial" del primer vehículo | Navega a `/cliente/historial/:vehiculoId` |
| 2 | Verificar contenido | Lista de OTs **o** mensaje "Sin historial" |

---

### CP-CL-04 | Próximo mantenimiento muestra datos estimados

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/cliente/pm` | En "Turnos", la orden "Alineación y balanceo" de PW001AA en Taller Playwright |
| 2 | Click en "Sugerido" | Una tarjeta por vehículo. PW002AA muestra la fecha estimada y 82.000 km. Un vehículo sin service preventivo finalizado muestra "Sin datos" |

---

### CP-CL-05 | Turnos del cliente muestra historial de turnos

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/cliente/turnos` | Lista de turnos pasados y/o futuros **o** "Sin turnos" |

---

### CP-CL-06 | Buscador de talleres muestra resultados

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/cliente/talleres` | Lista de talleres disponibles |

---

### CP-CL-08 | Configuración de cuenta muestra datos del perfil

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/cliente/config` | Datos del usuario (nombre, email, teléfono) visibles y editables |

---

## Módulo 4 — Taller / Técnico (TA)

> **Condición inicial de todos los casos:** Usuario **Técnico** autenticado.

### CP-TA-01 | Lista de OTs del taller

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/taller/ordenes` | Lista de órdenes de trabajo con columnas: patente, estado, fecha turno, responsable |

---

### CP-TA-02 | Filtros de OT funcionales

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | En `/taller/ordenes`, elegir "Vehículo" en "Filtrar por" y escribir la patente | `PW001AA` | Solo muestra OTs de ese vehículo |
| 2 | Elegir "Cliente" y escribir un nombre que no existe | `cliente inexistente` | "No hay órdenes para mostrar." |
| 3 | Click en "Limpiar" | — | Muestra todas las OTs |

---

### CP-TA-03 | Formulario nueva OT tiene los campos requeridos

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/taller/form-orden` | Formulario visible con: cliente, vehículo, fecha y hora de turno, tipo de mantenimiento, responsable técnico, odómetro, fecha de entrega y observaciones técnicas |

---

### CP-TA-04 | Crear OT con campos vacíos no procede

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | En `/taller/form-orden`, click en "Confirmar orden" sin elegir cliente ni vehículo | Permanece en el formulario. Mensaje "Seleccioná un cliente y un vehículo." |

---

### CP-TA-05 | Crear OT válida — estado inicial PENDIENTE

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | Navegar a `/taller/form-orden` | | |
| 2 | Buscar el cliente y elegirlo de la lista | `Carlos` | Debajo del campo se ve "Seleccionado:" con Carlos Playwright |
| 3 | Buscar el vehículo y elegirlo de la lista | `PW001AA` | Debajo del campo se ve "Seleccionado:" con ese vehículo |
| 4 | Fecha y hora turno (futura) | Un día hábil de la semana siguiente a la ejecución, `10:00` | |
| 5 | Responsable Técnico (texto libre, opcional) | `Juan Pérez` | |
| 6 | Observaciones técnicas | `Cambio de aceite — prueba Katalon` | |
| 7 | Fecha de entrega | Dejar vacía | Con el turno en el futuro no se puede cargar: aparece "El turno todavía no ocurrió: dejá vacía la fecha de entrega." |
| 8 | Click en "Confirmar orden" | — | Redirige a `/taller/ordenes` y la OT nueva aparece con estado **Pendiente** |

---

### CP-TA-06 | OT PENDIENTE — botones disponibles: Editar

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | En `/taller/ordenes`, identificar OT en estado "Pendiente" | Botón **Editar** visible |
| 2 | Click en "Editar" | Navega a `/taller/ordenes/:id/editar` con datos precargados |

---

### CP-TA-07 | OT EN PROCESO — botones disponibles: Finalizar y Anular

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Identificar OT en estado "En proceso" | Botones **Finalizar** y **Anular** visibles. Botón **Eliminar** NO visible |
| 2 | Click en "Finalizar" | Se abre un cuadro con la fecha de entrega, que propone la de hoy |
| 3 | Click en "Finalizar" dentro del cuadro | Mensaje "Orden finalizada." La OT pasa a **Finalizada** |

---

### CP-TA-08 | OT FINALIZADA — sin botones de edición

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | En `/taller/ordenes`, hacer click en una OT con estado "Finalizada" | Detalle de la OT **sin** botones Editar, Anular ni Eliminar |

---

### CP-TA-09 | Anular OT muestra confirmación

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | En OT "En proceso", click en "Anular" | Aparece modal/diálogo de confirmación |
| 2 | Confirmar anulación | OT cambia a estado "Anulada". Mensaje de éxito |
| 3 | Cancelar anulación (en otro intento) | OT permanece en "En proceso" |

---

### CP-TA-10 | Lista de clientes del taller

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/taller/clientes` | Lista de clientes con nombre, apellido, teléfono |

---

### CP-TA-11 | Lista de vehículos del taller

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/taller/vehiculos` | Lista de vehículos con patente, marca, modelo |

---

### CP-TA-12 | Cada taller define los días y horarios de sus turnos

- **Requisito:** RF-TU-01 — Configuración de disponibilidad horaria
- **Condición inicial:** Base recién creada con `seed_interfaz.py` (configuración por defecto)

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | En `/taller/config`, click en "Configurar horarios" | | Por defecto: lunes a sábado marcados, domingo sin marcar, de `07:00` a `18:00` |
| 2 | Abrir la lista "Primer turno" | | Ofrece horarios en punto, de `06:00` a `23:00` |
| 3 | Click en "← Volver" e ir a `/taller/turnos` | | Franjas de 1 hora, de 7 AM a 6 PM. Solo el domingo figura "Cerrado" |
| 4 | Volver a "Configurar horarios", cambiar los datos y guardar | Desmarcar Sábado; primer turno `06:00`; último turno `23:00` | Mensaje "Horarios actualizados correctamente" |
| 5 | Ir a `/taller/turnos` | | Franjas de 6 AM a 11 PM. Sábado y domingo figuran "Cerrado" |
| 6 | En `/taller/form-orden`, elegir como fecha un sábado | Un sábado futuro | Mensaje "El taller no atiende el día seleccionado." y ningún horario para elegir |
| 7 | Elegir como fecha un lunes | Un lunes futuro | La lista de horarios va de `06:00` a `23:00`, en punto |
| 8 | Crear dos OT con la misma fecha y hora | Ese lunes, `23:00` | Las dos se crean: no hay límite de un turno por franja |
| 9 | Restaurar la configuración | Marcar Sábado; de `07:00` a `18:00` | Mensaje "Horarios actualizados correctamente" |

---

### CP-TA-13 | Seleccionar fecha en agenda muestra turnos del día

| Paso | Acción | Dato | Resultado esperado |
|------|--------|------|--------------------|
| 1 | En `/taller/turnos`, seleccionar una fecha | Fecha hábil futura | Se muestran los turnos asignados para ese día |

---

### CP-TA-14 | Configuración del taller muestra datos del establecimiento

| Paso | Acción | Resultado esperado |
|------|--------|--------------------|
| 1 | Navegar a `/taller/config` | Nombre del taller, dirección, teléfono visibles y editables |

---

## Matriz de trazabilidad — Casos de prueba vs Requisitos ERS

| Caso | Requisito ERS | Módulo |
|------|--------------|--------|
| CP-AU-01 | AU — Login JWT (cliente) | Auth |
| CP-AU-02 | AU — Login JWT (técnico) | Auth |
| CP-AU-03 | AU — Prevención acceso inválido | Auth |
| CP-AU-04 | AU — Validación formulario | Auth |
| CP-AU-05 | AU — Usuario inexistente | Auth |
| CP-AU-06 | AU — Cierre de sesión manual | Auth |
| CP-REG-01 | US — Selección tipo usuario | Registro |
| CP-REG-02 | US — Registro cliente | Registro |
| CP-REG-03 | CL — Prevención duplicados (email) | Registro |
| CP-REG-04 | US — Validación campos obligatorios | Registro |
| CP-CL-01 | CL — Dashboard vehículos | Cliente |
| CP-CL-02 | AU — Protección de rutas (RBAC) | Cliente |
| CP-CL-03 | VH — Historial del vehículo | Cliente |
| CP-CL-04 | CM — Estimación próximo service | Cliente |
| CP-CL-05 | TU — Turnos pasados/futuros cliente | Cliente |
| CP-CL-06 | TU — Buscador de talleres | Cliente |
| CP-CL-08 | US — Edición de perfil cliente | Cliente |
| CP-TA-01 | OT — Lista de OTs del taller | Taller |
| CP-TA-02 | OT — Filtros de OT | Taller |
| CP-TA-03 | OT — Formulario nueva OT | Taller |
| CP-TA-04 | OT — Validación campos vacíos | Taller |
| CP-TA-05 | OT — Crear OT (estado inicial Pendiente) | Taller |
| CP-TA-06 | OT — Editar OT Pendiente | Taller |
| CP-TA-07 | OT — Transición En proceso → acciones disponibles | Taller |
| CP-TA-08 | OT — OT Finalizada sin edición | Taller |
| CP-TA-09 | OT — Anular OT con confirmación | Taller |
| CP-TA-10 | CL — Clientes del taller | Taller |
| CP-TA-11 | VH — Vehículos del taller | Taller |
| CP-TA-12 | TU — RF-TU-01: días y horarios definidos por cada taller | Taller |
| CP-TA-13 | TU — Turnos por fecha | Taller |
| CP-TA-14 | US — Configuración de taller | Taller |

---

## Cómo ejecutar los tests de Playwright (referencia)

```bash
# Desde Autolog/PRUEBAS/03-INTERFAZ/playwright/
npm install                         # Solo la primera vez
npx playwright install chromium     # Solo la primera vez

# Todos los tests en modo headed (ventana visible)
npm test

# Un módulo específico
npm run test:auth
npm run test:registro
npm run test:cliente
npm run test:taller

# Ver reporte HTML después de correr
npm run report
```

Los logs quedan en:
- `PRUEBAS/03-INTERFAZ/logs/exitosas/` — Un `.log` por prueba que pasó
- `PRUEBAS/03-INTERFAZ/logs/errores/` — Un `.log` por prueba que falló (con stack trace)
- `PRUEBAS/03-INTERFAZ/logs/reporte-html/` — Reporte visual navegable
- `PRUEBAS/03-INTERFAZ/logs/resultados.json` — JSON con todos los resultados

---

## Configuración en Katalon Studio

1. **Crear nuevo proyecto** → Web Testing → Ingresar nombre "AutoLog Pruebas"
2. **URL por defecto:** `http://localhost:4200`
3. **Navegador:** Chrome (seleccionar en la barra de ejecución)
4. Para cada caso de prueba:
   - `File > New > Test Case`
   - Usar el **modo Manual** (tabla de pasos) o **Script** (Groovy)
   - En modo Script, usar `WebUI.*` keywords
5. **Crear Test Suite** por módulo (Auth, Registro, Cliente, Taller)
6. **Crear Test Suite Collection** para correr todo junto

### Keywords más usados en Katalon

```groovy
WebUI.openBrowser('')
WebUI.navigateToUrl('http://localhost:4200/login')
WebUI.setText(findTestObject('Page_Login/input_username'), 'cliente_playwright')
WebUI.click(findTestObject('Page_Login/button_submit'))
WebUI.verifyCurrentUrl(Pattern: '.*\/cliente.*')
WebUI.verifyTextPresent('Dashboard', false)
WebUI.closeBrowser()
```
