# Matriz de cobertura de rendimiento de AutoLog

## Alcance y criterio de conteo

Se cuenta una operación por **método HTTP y ruta canónica**. Los parámetros de ruta y los filtros de consulta representan variantes de la misma operación. El total incluye las operaciones registradas bajo `/api/`, aun cuando una acción registrada tenga un defecto que impida su uso. **Cubierto en JMeter** significa que el plan actual contiene un sampler HTTP habilitado que invoca esa operación. Es cobertura del diseño del plan, sin inferir resultados de ejecución ni cobertura de todas las ramas.

Las rutas se contrastaron con el resolver de Django. El URLconf principal monta los routers de usuarios, órdenes, vehículos, talleres y agendas en `BACKEND/autolog/urls.py:25–38`. Los registros están en `BACKEND/usuarios/urls.py:8–19`, `BACKEND/ordenes/urls.py:5–8`, `BACKEND/vehiculos/urls.py:5–10`, `BACKEND/talleres/urls.py:6–9` y `BACKEND/agendas/urls.py:9–13`. La repetición de `clientes` y las distintas declaraciones de la raíz resuelven a una sola operación por método y ruta. La primera raíz, la del router de usuarios, atiende `GET /api/`. Los sufijos de formato de `DefaultRouter` (por ejemplo `/api/vehiculo.json` o `/api/.json`) y los métodos automáticos `HEAD` y `OPTIONS` de Django/DRF se consideran variantes de formato y metadatos HTTP. En particular, `acceso` solo implementa las ramas explícitas `GET` y `POST` (`BACKEND/usuarios/views.py:103–127`). Las rutas canónicas de vehículos, marcas y modelos usan los prefijos singulares `vehiculo`, `marca` y `modelo`.

Las referencias de vista son relativas a `BACKEND/`. Para los CRUD heredados se indica la clase concreta y el método DRF correspondiente. En `rest_framework/mixins.py` (DRF del entorno del proyecto), los métodos están en las líneas 37 (`list`), 16 (`create`), 53 (`retrieve`), 63 (`update`), 80 (`partial_update`) y 89 (`destroy`). La referencia de SimpleJWT apunta a su paquete en el entorno virtual.

**Permisos efectivos**

| Clave | Control efectivo |
| --- | --- |
| A | `IsAuthenticated` con JWT. Se aplica por configuración global o por declaración de la vista (`BACKEND/autolog/settings.py:142–148`). |
| P | Acceso público. Las vistas JWT de emisión y refresh usan listas vacías de autenticación y permisos. Las marcadas `AllowAny` permiten acceso sin JWT y conservan la autenticación global si se presenta un token. |
| U | A, con queryset de perfil propio para el usuario común y todos los usuarios para staff/superusuario (`BACKEND/usuarios/views.py:35–43`). |
| C | A, con queryset de cliente propio para el usuario común y todos los clientes para staff/superusuario (`BACKEND/usuarios/views.py:51–68`). |
| T | A, con queryset del perfil técnico asociado al usuario autenticado (`BACKEND/usuarios/views.py:382–392`). |
| O | A, con queryset de OT del taller del técnico. Un superusuario sin taller asociado ve todas y un usuario común sin perfil técnico obtiene un queryset vacío (`BACKEND/ordenes/views.py:20–51`). |

Las operaciones de creación heredadas usan el serializer y las validaciones de la vista. Los querysets restringidos se indican en las operaciones que consultan objetos existentes. Las vistas de taller, vehículo y catálogos aplican A sin restricción por objeto en el ViewSet. La agenda aplica `AllowAny` a toda la vista (`BACKEND/agendas/views.py:12–17`).

**Requisitos.** Los módulos se toman de `CLAUDE.md:237–253` y los códigos `RF-…` de la [ERS AutoLog 1.0.0](../../ERS_AutoLog_1.0.0.pdf), páginas 12–18 del PDF. Una asociación funcional describe la parte del requisito a la que aporta la operación. La abreviatura `RF-OT-07/08`, por ejemplo, representa `RF-OT-07` y `RF-OT-08`. Los identificadores de casos de `PRUEBAS/01-SERVICIOS/TESTSERVICES.md:20–24` se anotan por separado. Allí `AU-01` prueba el login JWT, `OT-04` prueba la anulación y `TU-02` prueba la consulta de turnos asignados. En la ERS, `RF-AU-01` corresponde a Google, `RF-OT-04` a la visualización de órdenes por el cliente, `RF-OT-08` al ciclo de estados y `RF-TU-02` a la asignación manual.

**Grupos del JMX**

- **01** `01 - Cliente consulta vehículo e historial (CARGA)` (JMX:38).
- **02** `02 - Taller gestiona órdenes de trabajo (CARGA)` (JMX:813).
- **03** `03 - Login concurrente (CARGA)` (JMX:2139).
- **04** `04 - Cliente consulta vehículo (ESTRÉS)` (JMX:2292). El grupo está habilitado y usa `usuarios_estres=0` por defecto (JMX:2298). Sus samplers repiten operaciones de 01, así que con cualquier cantidad de hilos el porcentaje de operaciones únicas es igual.

`JMX:n` indica la línea del sampler en [Autolog_Rendimiento.jmx](Autolog_Rendimiento.jmx). Las asignaciones CSV por hilo son samplers locales JSR223.

## Inventario de operaciones HTTP

| Método | Ruta canónica | Vista | Permisos | Clasificación | Requisito o módulo | Cubierto en JMeter |
| --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/` | `rest_framework/routers.py:322` · `APIRootView.get` | A | Genérico/soporte | — | No |
| POST | `/api/token/` | `auth/views.py:26` · `TokenViewBase.post` | P sin autenticación de vista | Genérico/soporte | AU · caso `AU-01` (servicios) | Sí · 01 · `POST /api/token/ (login cliente)` (JMX:124)<br>Sí · 02 · `POST /api/token/ (login técnico)` (JMX:899)<br>Sí · 03 · `POST /api/token/ (login concurrente)` (JMX:2216)<br>Sí · 04 · `POST /api/token/ (login cliente) [estrés]` (JMX:2378) |
| POST | `/api/token/refresh/` | `autolog/urls.py:35` · `rest_framework_simplejwt/views.py:42,65` | P sin autenticación de vista | Genérico/soporte | RF-AU-05 (gestión de vigencia) | No |
| POST | `/api/auth/google/` | `auth/views.py:33` · `GoogleLoginView.post` | P (`AllowAny`) | Genérico/soporte | RF-AU-01, RF-AU-03 | No |
| GET | `/api/usuarios/` | `usuarios/views.py:30` · list | U | Genérico/soporte | RF-US-04 | No |
| POST | `/api/usuarios/` | `usuarios/views.py:30` · create | A | Genérico/soporte | US (alta base) | No |
| GET | `/api/usuarios/{id}/` | `usuarios/views.py:30` · retrieve | U | Genérico/soporte | RF-US-04 | No |
| PUT | `/api/usuarios/{id}/` | `usuarios/views.py:30` · update | U | Genérico/soporte | RF-US-04 | No |
| PATCH | `/api/usuarios/{id}/` | `usuarios/views.py:30` · partial_update | U | Genérico/soporte | RF-US-04 | No |
| DELETE | `/api/usuarios/{id}/` | `usuarios/views.py:30` · destroy | U | Genérico/soporte | RF-US-05 | No |
| GET | `/api/clientes/` | `usuarios/views.py:46` · list | C | Negocio principal | RF-CL-03, RF-US-04 | Sí · 02 · `GET /api/clientes/ (selector de clientes del taller)` (JMX:1118) |
| POST | `/api/clientes/` | `usuarios/views.py:46` · create | P (`AllowAny`) | Genérico/soporte | RF-US-03, RF-CL-04 | No |
| GET | `/api/clientes/{cliente_id}/` | `usuarios/views.py:46` · retrieve | C | Negocio principal | RF-CL-06, RF-US-04 | Sí · 02 · `GET /api/clientes/{id}/ (ficha del cliente)` (JMX:1165) |
| PUT | `/api/clientes/{cliente_id}/` | `usuarios/views.py:46` · update | C | Genérico/soporte | RF-US-04, RF-CL-05 | No |
| PATCH | `/api/clientes/{cliente_id}/` | `usuarios/views.py:46` · partial_update | C | Genérico/soporte | RF-US-04, RF-CL-05 | No |
| DELETE | `/api/clientes/{cliente_id}/` | `usuarios/views.py:46` y `usuarios/views.py:72` · destroy | C | Genérico/soporte | RF-US-05 | No |
| GET | `/api/clientes/publicos/` | `usuarios/views.py:97` | A | Negocio principal | RF-VH-04, RF-VH-05 | Sí · 01 · `GET /api/clientes/publicos/ (selector de destinatarios)` (JMX:599) |
| GET | `/api/clientes/{cliente_id}/acceso/` | `usuarios/views.py:104` | C | Negocio principal | RF-VH-09 | Sí · 01 · `GET /api/clientes/{id}/acceso/ (listar permisos otorgados)` (JMX:711) |
| POST | `/api/clientes/{cliente_id}/acceso/` | `usuarios/views.py:104` | C + titular del vehículo | Negocio principal | RF-VH-05 | Sí · 01 · `POST /api/clientes/{id}/acceso/ (otorgar permiso al taller)` (JMX:646) |
| DELETE | `/api/clientes/{cliente_id}/eliminar_permiso/?permiso_id={permiso_id}` | `usuarios/views.py:130` | C + permiso otorgado por el cliente de la ruta | Negocio principal | RF-VH-10 | Sí · 01 · `DELETE /api/clientes/{id}/eliminar_permiso/ (revocar permiso)` (JMX:764) |
| GET | `/api/clientes/historial_todos/` | `usuarios/views.py:146` | A + perfil cliente propio | Negocio principal | RF-OT-04, TU | Sí · 01 · `GET /api/clientes/historial_todos/ (historial de todos mis vehículos)` (JMX:505) |
| DELETE | `/api/clientes/orden/{orden_id}/eliminar/` | `usuarios/views.py:191` | A + vehículo propio y turno futuro | Negocio principal | RF-OT-06 | No |
| GET | `/api/clientes/{cliente_id}/historial/?vehiculo_id={vehiculo_id}` | `usuarios/views.py:229` | C + titular o cliente autorizado | Negocio principal | RF-VH-05, RF-OT-04 | Sí · 01 · `GET /api/clientes/{id}/historial/ (historial del vehículo)` (JMX:317)<br>Sí · 04 · `GET /api/clientes/{id}/historial/ (historial del vehículo) [estrés]` (JMX:2503) |
| GET | `/api/clientes/vehiculos/` | `usuarios/views.py:261` | A + perfil cliente propio | Negocio principal | RF-VH-07 | Sí · 01 · `GET /api/clientes/vehiculos/ (mis vehículos)` (JMX:270)<br>Sí · 04 · `GET /api/clientes/vehiculos/ (mis vehículos) [estrés]` (JMX:2456) |
| GET | `/api/clientes/{cliente_id}/service/?vehiculo_id={vehiculo_id}` | `usuarios/views.py:274` | C + titular o cliente autorizado | Negocio principal | RF-CM-03 | Sí · 01 · `GET /api/clientes/{id}/service/ (próximo mantenimiento)` (JMX:364)<br>Sí · 04 · `GET /api/clientes/{id}/service/ (próximo mantenimiento) [estrés]` (JMX:2550) |
| POST | `/api/clientes/{cliente_id}/crear_vehiculo/` | `usuarios/views.py:302` | C | Negocio principal | RF-VH-01, RF-VH-03, RF-VH-08 | Sí · 01 · `POST /api/clientes/{id}/crear_vehiculo/ (alta de vehículo propio)` (JMX:194) |
| GET | `/api/tecnicos/` | `usuarios/views.py:323` · list | T | Genérico/soporte | RF-US-04 | No |
| POST | `/api/tecnicos/` | `usuarios/views.py:323` · create | A | Genérico/soporte | RF-US-02 | No |
| GET | `/api/tecnicos/{tecnico_id}/` | `usuarios/views.py:323` · retrieve | T | Genérico/soporte | RF-US-04 | No |
| PUT | `/api/tecnicos/{tecnico_id}/` | `usuarios/views.py:323` · update | T | Genérico/soporte | RF-US-04 | No |
| PATCH | `/api/tecnicos/{tecnico_id}/` | `usuarios/views.py:323` · partial_update | T | Genérico/soporte | RF-US-04 | No |
| DELETE | `/api/tecnicos/{tecnico_id}/` | `usuarios/views.py:323` · destroy | T | Genérico/soporte | US (baja del perfil técnico) | No |
| GET | `/api/tecnicos/me/` | `usuarios/views.py:329` | A + perfil técnico propio | Genérico/soporte | RF-US-04 | No |
| POST | `/api/tecnicos/registrar-establecimiento/` | `usuarios/views.py:396` | P (`AllowAny`) | Genérico/soporte | RF-US-01, RF-US-02 | No |
| GET | `/api/tecnicos/{tecnico_id}/vehiculo/{vehiculo_id}/ordenes/` | `usuarios/views.py:346` | T + taller; OT propias o todas con permiso | Negocio principal | RF-VH-06, RF-OT-05 | Sí · 02 · `GET /api/tecnicos/{id}/vehiculo/{vehiculo_id}/ordenes/ (historial desde el taller)` (JMX:1259) |
| GET | `/api/tecnicos/vehiculos-autorizados/` | `usuarios/views.py:371` | A + técnico propio con taller | Negocio principal | RF-VH-05, RF-VH-06, RF-OT-05 | Sí · 02 · `GET /api/tecnicos/vehiculos-autorizados/ (vehículos con permiso)` (JMX:1306) |
| POST | `/api/tecnicos/{tecnico_id}/crear_cliente/` | `usuarios/views.py:462` | T | No aplica | RF-CL-01, RF-CL-04 (fallida) | No |
| POST | `/api/tecnicos/{tecnico_id}/crear_vehiculo/` | `usuarios/views.py:485` | T | Negocio principal | RF-VH-02, RF-VH-03, RF-VH-08 | Sí · 02 · `POST /api/tecnicos/{id}/crear_vehiculo/ (alta de vehículo por el técnico)` (JMX:1573) |
| POST | `/api/tecnicos/{tecnico_id}/crear_orden/` | `usuarios/views.py:500` | T | No aplica | RF-OT-01 (legacy) | No |
| PATCH | `/api/tecnicos/{tecnico_id}/actualizar_orden/?orden_id={orden_id}` | `usuarios/views.py:517` | T | No aplica | RF-OT-07 (legacy) | No |
| DELETE | `/api/tecnicos/{tecnico_id}/orden/{orden_id}/eliminar/` | `usuarios/views.py:546` | T | No aplica | RF-OT-06 (legacy) | No |
| GET | `/api/tecnicos/{tecnico_id}/ordenes_del_taller/` | `usuarios/views.py:558` | T; OT propias y vía permisos | Negocio principal | RF-OT-03, RF-OT-05 | Sí · 02 · `GET /api/tecnicos/{id}/ordenes_del_taller/ (listado OT del técnico)` (JMX:1927) |
| GET | `/api/tecnicos/{tecnico_id}/orden/{orden_id}/` | `usuarios/views.py:593` | T + OT del taller | Negocio principal | RF-OT-03 | Sí · 02 · `GET /api/tecnicos/{id}/orden/{orden_id}/ (detalle OT del técnico)` (JMX:1974) |
| GET | `/api/ordenes/` | `ordenes/views.py:17` · list | O | Negocio principal | RF-OT-03 | Sí · 02 · `GET /api/ordenes/ (listado OT del taller)` (JMX:977) |
| POST | `/api/ordenes/` | `ordenes/views.py:17` y `ordenes/views.py:53` · create | A | Negocio principal | RF-OT-01, RF-OT-02, RF-CL-02, RF-TU-02/05, RF-CM-01/02 | Sí · 02 · `POST /api/ordenes/ (crear OT)` (JMX:1734) |
| GET | `/api/ordenes/{orden_id}/` | `ordenes/views.py:17` · retrieve | O | Negocio principal | RF-OT-03 | Sí · 02 · `GET /api/ordenes/{id}/ (detalle OT creada)` (JMX:1832) |
| PUT | `/api/ordenes/{orden_id}/` | `ordenes/views.py:17` y `ordenes/views.py:74` · update | O + OT editable | Negocio principal | RF-OT-02/07/08, RF-CM-02 | No |
| PATCH | `/api/ordenes/{orden_id}/` | `ordenes/views.py:17` y `ordenes/views.py:74` · partial_update | O + OT editable | Negocio principal | RF-OT-02/07/08, RF-CM-02 | Sí · 02 · `PATCH /api/ordenes/{id}/ (editar observaciones de la OT)` (JMX:2021) |
| DELETE | `/api/ordenes/{orden_id}/` | `ordenes/views.py:17` · destroy | O | Negocio principal | RF-OT-06 | No |
| GET | `/api/ordenes/vehiculo/{vehiculo_id}/historial/` | `ordenes/views.py:94` | A + técnico con taller; OT propias o todas con permiso | Negocio principal | RF-VH-06, RF-OT-03/05 | Sí · 02 · `GET /api/ordenes/vehiculo/{id}/historial/` (JMX:1071) |
| POST | `/api/ordenes/{orden_id}/anular/` | `ordenes/views.py:115` | O + técnico del taller + OT en proceso | Negocio principal | RF-OT-08 · caso `OT-04` (servicios) | Sí · 02 · `POST /api/ordenes/{id}/anular/ (anular OT en proceso)` (JMX:2081) |
| GET | `/api/vehiculo/` | `vehiculos/views.py:17` · list | A | Negocio principal | RF-VH-07 (consulta general del inventario) | Sí · 02 · `GET /api/vehiculo/ (inventario de vehículos)` (JMX:1353) |
| POST | `/api/vehiculo/` | `vehiculos/views.py:17` · create | A | Negocio principal | RF-VH-01/02/03/08 | Sí · 02 · `POST /api/vehiculo/ (alta de vehículo descartable)` (JMX:1494) |
| GET | `/api/vehiculo/{vehiculo_id}/` | `vehiculos/views.py:17` · retrieve | A | Negocio principal | VH (detalle de vehículo), RF-CM-03 | Sí · 01 · `GET /api/vehiculo/{id}/ (ficha de mi vehículo)` (JMX:552) |
| PUT | `/api/vehiculo/{vehiculo_id}/` | `vehiculos/views.py:17` · update | A | Negocio principal | VH (edición), CM (intervalos) | No |
| PATCH | `/api/vehiculo/{vehiculo_id}/` | `vehiculos/views.py:17` · partial_update | A | Negocio principal | VH (edición), CM (intervalos) | Sí · 02 · `PATCH /api/vehiculo/{id}/ (editar intervalo de servicio)` (JMX:1633) |
| DELETE | `/api/vehiculo/{vehiculo_id}/` | `vehiculos/views.py:17` · destroy | A | Negocio principal | VH (baja de vehículo) | Sí · 02 · `DELETE /api/vehiculo/{id}/ (borrar vehículo descartable)` (JMX:1687) |
| POST | `/api/vehiculo/{vehiculo_id}/transferir-titularidad/` | `vehiculos/views.py:24` | A + cliente titular | Negocio principal | RF-VH-04, RF-VH-10 · caso `VH-04` (servicios) | No |
| GET | `/api/marca/` | `vehiculos/views.py:83` · list | A | Genérico/soporte | VH (catálogo) | No |
| POST | `/api/marca/` | `vehiculos/views.py:83` · create | A | Genérico/soporte | VH (catálogo) | No |
| GET | `/api/marca/{id}/` | `vehiculos/views.py:83` · retrieve | A | Genérico/soporte | VH (catálogo) | No |
| PUT | `/api/marca/{id}/` | `vehiculos/views.py:83` · update | A | Genérico/soporte | VH (catálogo) | No |
| PATCH | `/api/marca/{id}/` | `vehiculos/views.py:83` · partial_update | A | Genérico/soporte | VH (catálogo) | No |
| DELETE | `/api/marca/{id}/` | `vehiculos/views.py:83` · destroy | A | Genérico/soporte | VH (catálogo) | No |
| GET | `/api/modelo/` | `vehiculos/views.py:90` · list | A | Genérico/soporte | VH (catálogo) | No |
| POST | `/api/modelo/` | `vehiculos/views.py:90` · create | A | Genérico/soporte | VH (catálogo) | No |
| GET | `/api/modelo/{id}/` | `vehiculos/views.py:90` · retrieve | A | Genérico/soporte | VH (catálogo) | No |
| PUT | `/api/modelo/{id}/` | `vehiculos/views.py:90` · update | A | Genérico/soporte | VH (catálogo) | No |
| PATCH | `/api/modelo/{id}/` | `vehiculos/views.py:90` · partial_update | A | Genérico/soporte | VH (catálogo) | No |
| DELETE | `/api/modelo/{id}/` | `vehiculos/views.py:90` · destroy | A | Genérico/soporte | VH (catálogo) | No |
| GET | `/api/talleres/` | `talleres/views.py:15` · list | A | Negocio principal | TU (selección de establecimiento) | Sí · 01 · `GET /api/talleres/ (listado de talleres)` (JMX:411)<br>Sí · 04 · `GET /api/talleres/ (listado de talleres) [estrés]` (JMX:2597) |
| POST | `/api/talleres/` | `talleres/views.py:15` · create | A | Genérico/soporte | RF-US-02 (alta base) | No |
| GET | `/api/talleres/{taller_id}/` | `talleres/views.py:15` · retrieve | A | Negocio principal | TU (detalle del establecimiento) | Sí · 01 · `GET /api/talleres/{id}/ (detalle del taller)` (JMX:458) |
| PUT | `/api/talleres/{taller_id}/` | `talleres/views.py:15` · update | A | Genérico/soporte | RF-US-04 | No |
| PATCH | `/api/talleres/{taller_id}/` | `talleres/views.py:15` · partial_update | A | Genérico/soporte | RF-US-04 | No |
| DELETE | `/api/talleres/{taller_id}/` | `talleres/views.py:15` y `talleres/views.py:19` · destroy | A | Genérico/soporte | RF-US-05 | No |
| GET | `/api/talleres/{taller_id}/clientes/` | `talleres/views.py:40` | A | Negocio principal | RF-CL-02/03/06 | Sí · 02 · `GET /api/talleres/{id}/clientes/ (clientes del taller)` (JMX:1212) |
| GET | `/api/talleres/{taller_id}/vehiculos/` | `talleres/views.py:51` | A | Negocio principal | RF-VH-06, RF-CL-02 | Sí · 02 · `GET /api/talleres/{id}/vehiculos/` (JMX:1024) |
| GET | `/api/agendas/` | `agendas/views.py:12` · list | P (`AllowAny`) | Negocio principal | RF-TU-01 | Sí · 02 · `GET /api/agendas/ (listado de agendas)` (JMX:1400) |
| POST | `/api/agendas/` | `agendas/views.py:12` · create | A, solo técnico del taller | No aplica | RF-TU-01 (alta fallida) | No |
| GET | `/api/agendas/{agenda_id}/` | `agendas/views.py:12` · retrieve | P (`AllowAny`) | Negocio principal | RF-TU-01 | Sí · 02 · `GET /api/agendas/{id}/ (configuración de agenda)` (JMX:1447) |
| PUT | `/api/agendas/{agenda_id}/` | `agendas/views.py:12` · update | A, solo técnico del taller | Negocio principal | RF-TU-01 | No |
| PATCH | `/api/agendas/{agenda_id}/` | `agendas/views.py:12` · partial_update | A, solo técnico del taller | Negocio principal | RF-TU-01 | No |
| DELETE | `/api/agendas/{agenda_id}/` | `agendas/views.py:12` · destroy | A, solo técnico del taller | Negocio principal | TU (baja de agenda) | No |
| GET | `/api/agendas/{agenda_id}/turnos-asignados/?fecha=YYYY-MM-DD` | `agendas/views.py:20` | P (`AllowAny`) | Negocio principal | TU (consulta) · caso `TU-02` (servicios) | Sí · 02 · `GET /api/agendas/{id}/turnos-asignados/` (JMX:1880) |

## Decisiones de clasificación

- **Clientes y talleres.** Los GET de `clientes` se cuentan por selección en los formularios de vehículos y OT y por la consulta de datos desde el taller. `publicos` participa en la selección del destinatario de permisos y transferencias. El registro público y la edición o baja del perfil son soporte, incluso cuando el serializer permite editar datos del cliente. El descubrimiento y detalle del taller son negocio por su uso previo a la consulta de turnos. Las escrituras del recurso taller corresponden al perfil del establecimiento. Referencias en `FRONTEND/src/app/components/registro/form-ordenes/form-ordenes.ts:224–233`, `FRONTEND/src/app/components/registro/form-vehiculos/form-vehiculos.ts:166`, `FRONTEND/src/app/services/usuarios/clientes/cliente.service.ts:58–84`, `FRONTEND/src/app/services/talleres/talleres.service.ts:35–62,92–93` y `BACKEND/usuarios/serializers.py:172–189`.
- **Consultas de OT por técnico.** Se cuentan las tres consultas vigentes del técnico como rutas separadas, aunque tengan resultados en común con las de `ordenes`. El listado por técnico reúne las OT del taller y las de los vehículos autorizados. El historial de un vehículo cambia su alcance según el permiso. Los `print` de depuración son internos a las vistas de listado y detalle. Referencias en `BACKEND/usuarios/views.py:345–367,557–609`, `BACKEND/usuarios/models/admin_tecnico.py:151–160,185–190` y `FRONTEND/src/app/services/ordenes/orden.service.ts:37–39`.
- **Acciones técnicas de OT registradas con implementación anterior.** `crear_orden` intenta crear con el argumento `tecnico` retirado del modelo. `actualizar_orden` y `eliminar_orden` consultan `tecnico_id`, también retirado. Permanecen en el total HTTP como **No aplica**. El flujo vigente usa `/api/ordenes/`. Referencias en `BACKEND/usuarios/views.py:499–554`, `BACKEND/usuarios/models/admin_tecnico.py:64–92,138–149`, `BACKEND/ordenes/models/ordenDeTrabajo.py:50–64` y `FRONTEND/src/app/services/ordenes/orden.service.ts:18–26,41–44,62–84`.
- **Alta de cliente desde el técnico.** El serializer valida `dni`, `telefono` y `direccion` dentro de `usuario`. La vista lee esos campos fuera de `usuario` y termina pasando un teléfono vacío al modelo, que lo rechaza al guardar. La ruta queda inventariada como **No aplica** y asociada a RF-CL-01 para dejar visible el defecto. El registro público sigue en soporte. Referencias en `BACKEND/usuarios/serializers.py:28–42,142–157`, `BACKEND/usuarios/views.py:461–481`, `BACKEND/usuarios/models/admin_tecnico.py:26–50` y `BACKEND/usuarios/models/usuario.py:59–62,80–83`.
- **Agendas.** Se cuenta su configuración, consulta y baja como dominio. El POST aparece en el router por herencia de `ModelViewSet`, pero el serializer descarta el campo `taller` como solo lectura y la relación es obligatoria. El alta efectiva ocurre al crear el taller mediante la señal. El POST queda como **No aplica**. `reservar-turno` está comentada, y la consulta de turnos vigente es la registrada en la matriz. Referencias en `BACKEND/agendas/views.py:12–20,40–55`, `BACKEND/agendas/serializers.py:6–12`, `BACKEND/agendas/models/agendas.py:77–100`, `BACKEND/agendas/apps.py:9–10` y `BACKEND/agendas/signals.py:8–15`.
- **Superficies fuera de `/api/` y operaciones sin URL.** `/admin/` y sus subrutas son soporte de Django, protegido por sesión de staff activo. Su árbol queda fuera del total de la API. El proyecto no monta rutas de debug, las rutas comentadas de usuarios y agenda no están habilitadas y las vistas de presupuestos y notificaciones son esqueletos. RF-NOT-01 se implementa mediante comandos de gestión. El envío WhatsApp vive en `send_due_notifications`. Referencias en `BACKEND/autolog/urls.py:19–39`, `BACKEND/usuarios/urls.py:14–15,22–34`, `BACKEND/usuarios/views.py:612–666`, `BACKEND/agendas/views.py:40–55`, `BACKEND/presupuestos/views.py:1`, `BACKEND/notificaciones/views.py:1–3` y `BACKEND/notificaciones/management/commands/send_due_notifications.py:34,88`.

## Cobertura actual

| Alcance | Operaciones | Cubiertas en JMeter | Cobertura |
| --- | ---: | ---: | ---: |
| Negocio principal | 42 | 34 | **80,95 %** |
| Genérico/soporte | 38 | 1 | 2,63 % |
| No aplica, registradas | 5 | 0 | 0,00 % |
| **Total HTTP bajo `/api/`** | **85** | **35** | **41,18 %** |

Se cubren 35 de las 80 operaciones utilizables (43,75 %). Los 24 samplers nuevos llevan la cobertura de negocio de 10 a 34 operaciones. Los ocho endpoints de negocio sin sampler siguen en el denominador.

## Samplers implementados

El grupo **01** usa el JWT de cada cliente y el **02** el JWT de `tecnico_perf`. Cada grupo asigna independientemente `cliente_id` y `vehiculo_id` desde el CSV. Las propiedades `taller_id`, `agenda_id`, `tecnico_id`, `modelo_id` y `vehiculo_autorizado_id` tienen valor por defecto **1** en una base recién migrada. El seed imprime los IDs reales como argumentos `-J`. El PK de técnico corresponde a `AdministradorTecnico`. En una base recién migrada, usar el CSV generado con el seed nuevo, que crea el cliente y el vehículo auxiliares antes de asignar los IDs de los clientes del CSV.

Los cuerpos JSON usan `Content-Type: application/json` y los IDs se envían como números. Las aserciones de lista buscan elementos por ID. Las respuestas 204 se validan por código y cuerpo vacío.

### Grupo 01 · cliente

Los samplers #1–#7 se ejecutan en cada iteración. El POST de permiso limpia el ID anterior y guarda el ID válido de la respuesta 201. El GET consulta el permiso recién otorgado. El DELETE depende del ID capturado y se ejecuta aunque falle la consulta intermedia. Los vehículos del CSV deben iniciar sin permiso para el taller del seed. Una interrupción puede dejar un permiso residual. Para repetir la prueba desde el mismo estado, restaurar la base de ensayo. El alta #8 se ejecuta dentro del controlador de una sola ejecución, después del login.

| # | Método y ruta exacta | Cuerpo JSON y datos | HTTP y aserción de contenido | Mutación y referencia |
| ---: | --- | --- | --- | --- |
| 1 | `GET /api/talleres/${taller_id}/` | Sin cuerpo. Taller del seed. | 200. `id == taller_id` y `nombre == "Taller Rendimiento"`. | Lectura. `BACKEND/talleres/views.py:15–17`, `BACKEND/talleres/serializers.py:6–18`. |
| 2 | `GET /api/clientes/historial_todos/` | Sin cuerpo. JWT del cliente y `vehiculo_id` del CSV. | 200. Lista con una OT que tenga `vehiculo == vehiculo_id` y `estado == "finalizada"`. | Lectura para el flujo de turnos e historial agregado. `BACKEND/usuarios/views.py:145–187`, `BACKEND/ordenes/serializers.py:16–28`, `FRONTEND/src/app/services/turnos/turno.service.ts:18`. |
| 3 | `GET /api/vehiculo/${vehiculo_id}/` | Sin cuerpo. `vehiculo_id`, `cliente_id`. | 200. `id == vehiculo_id` y `propietario == cliente_id`. | Lectura de la ficha. `BACKEND/vehiculos/views.py:17–21`, `BACKEND/vehiculos/serializers.py:14–35`. |
| 4 | `GET /api/clientes/publicos/` | Sin cuerpo. `cliente_id`, `username` del CSV. | 200. Lista con `id == cliente_id` y `first_name == username` del seed. | Lectura del selector de destinatarios. `BACKEND/usuarios/views.py:96–100`, `BACKEND/usuarios/serializers.py:18–26`, `seed_rendimiento.py:47–54`. |
| 5 | `POST /api/clientes/${cliente_id}/acceso/` | `{"autoriza":${cliente_id},"vehiculo_autorizado":${vehiculo_id},"taller_autorizado":${taller_id}}` | 201. `id > 0`, `autoriza == cliente_id`, `vehiculo_autorizado == vehiculo_id` y `taller_autorizado == taller_id`. Guardar `id` como `permiso_id`. | Crea un permiso sobre el vehículo propio para un único destinatario, el taller. Revocar con #7. `BACKEND/usuarios/views.py:103–119`, `BACKEND/usuarios/serializers.py:106–139`, `BACKEND/usuarios/models/cliente.py:64–97`. |
| 6 | `GET /api/clientes/${cliente_id}/acceso/` | Sin cuerpo. `cliente_id`, `permiso_id` de #5 y `vehiculo_id`. | 200. Lista con `id == permiso_id` y `vehiculo_autorizado == vehiculo_id`. | Lectura antes de revocar. `BACKEND/usuarios/views.py:122–127`, `BACKEND/usuarios/models/cliente.py:27–29`. |
| 7 | `DELETE /api/clientes/${cliente_id}/eliminar_permiso/?permiso_id=${permiso_id}` | Sin cuerpo. `cliente_id`, `permiso_id` recién creado. | 204. Cuerpo vacío en HTTP. | Borra el permiso de esa iteración y permite repetir el flujo. `BACKEND/usuarios/views.py:129–142`. |
| 8 | `POST /api/clientes/${cliente_id}/crear_vehiculo/` | `{"modelo_id":${modelo_id},"propietario":${cliente_id},"año":2020,"dominio":"${patente_cliente}"}` | 201. `id > 0` y `mensaje == "vehiculo creado"`. | Crea un vehículo adicional del cliente de la ruta. El serializer exige `propietario` y el método del modelo asigna el titular desde la ruta. Genera una patente determinística por hilo con prefijo `X` y seis posiciones en base 36. El vehículo queda creado. `BACKEND/usuarios/views.py:301–319`, `BACKEND/usuarios/models/cliente.py:49–54`, `BACKEND/vehiculos/serializers.py:14–28`, `BACKEND/vehiculos/models/vehiculo.py:6–26`. |

### Grupo 02 · taller

**Preparación de datos.** El seed prepara el vehículo `AUX00PF` de un cliente fuera del CSV y conserva su permiso para el taller. #13 verifica la presencia de ese vehículo, incluso cuando 01 concede o revoca permisos durante la misma prueba. #12 verifica una OT finalizada del taller.

**Altas y bajas de prueba.** Un contador atómico de la JVM asigna a cada iteración un sufijo de seis posiciones en base 36. #17 usa prefijo `Y` y #18 usa `Z`. #19 y #20 usan exclusivamente el ID nuevo de #17. #20 se ejecuta aunque falle #19. El vehículo de #18 permanece creado. Para repetir una corrida con los mismos datos iniciales, restaurar la base de ensayo. Los prefijos `X`, `Y` y `Z` quedan reservados para las altas del plan.

| # | Método y ruta exacta | Cuerpo JSON y datos | HTTP y aserción de contenido | Mutación y referencia |
| ---: | --- | --- | --- | --- |
| 9 | `GET /api/clientes/` | Sin cuerpo. `cliente_id` y `vehiculo_id`. | 200. Lista con el `id` del cliente y su `vehiculo_id` en `mis_vehiculos[].id`. | Lectura del selector del personal del taller. `BACKEND/usuarios/views.py:46–68`, `BACKEND/usuarios/serializers.py:142–157`. |
| 10 | `GET /api/clientes/${cliente_id}/` | Sin cuerpo. `cliente_id` y `vehiculo_id`. | 200. `id == cliente_id` y `mis_vehiculos` contiene el vehículo del CSV. | Lectura de la ficha del cliente. `BACKEND/usuarios/views.py:46–68`, `BACKEND/usuarios/serializers.py:142–157`. |
| 11 | `GET /api/talleres/${taller_id}/clientes/` | Sin cuerpo. `taller_id` y `cliente_id`. | 200. Lista con `id == cliente_id`, asociado al taller mediante las OT del seed. | Lectura. `BACKEND/talleres/views.py:39–48`, `BACKEND/talleres/models/taller.py:23–33`. |
| 12 | `GET /api/tecnicos/${tecnico_id}/vehiculo/${vehiculo_id}/ordenes/` | Sin cuerpo. `tecnico_id`, `vehiculo_id`, `taller_id`. | 200. Una OT con `vehiculo == vehiculo_id`, `taller == taller_id` y `estado == "finalizada"`. | Lectura de historial desde la ficha de vehículo del taller. `BACKEND/usuarios/views.py:345–367,389–392`. |
| 13 | `GET /api/tecnicos/vehiculos-autorizados/` | Sin cuerpo. JWT de `tecnico_perf` y `vehiculo_autorizado_id` de preparación. | 200. Lista que contiene `id == vehiculo_autorizado_id`. | Lectura. `BACKEND/usuarios/views.py:370–380`, `BACKEND/usuarios/models/admin_tecnico.py:192–203`. |
| 14 | `GET /api/vehiculo/` | Sin cuerpo. `vehiculo_id` y `cliente_id`. | 200. Lista con `id == vehiculo_id` y `propietario == cliente_id`. | Lectura del selector para crear OT. `BACKEND/vehiculos/views.py:17–21`, `BACKEND/vehiculos/serializers.py:14–28`, `FRONTEND/src/app/components/registro/form-ordenes/form-ordenes.ts:233`. |
| 15 | `GET /api/agendas/` | Sin cuerpo. `agenda_id` y `taller_id`. | 200. Lista con una agenda con ambos IDs en `id` y `taller`. | Lectura de configuración. `BACKEND/agendas/views.py:12–17`, `BACKEND/agendas/serializers.py:6–12`. |
| 16 | `GET /api/agendas/${agenda_id}/` | Sin cuerpo. `agenda_id` y `taller_id`. | 200. `id == agenda_id`, `taller == taller_id`, `horario_desde == "07:00:00"` y `horario_hasta == "18:00:00"` en la agenda nueva del seed. | Lectura. `BACKEND/agendas/views.py:12–17`, `BACKEND/agendas/serializers.py:6–12`, `BACKEND/agendas/models/agendas.py:82–100`. |
| 17 | `POST /api/vehiculo/` | `{"modelo_id":${modelo_id},"propietario":${cliente_id},"año":2020,"dominio":"${patente_taller}"}` | 201. `id > 0`, `dominio == patente_taller`, `propietario == cliente_id`. Guardar `vehiculo_nuevo_id` para #19 y #20. | Crea un vehículo descartable para edición y baja. `BACKEND/vehiculos/views.py:17–21`, `BACKEND/vehiculos/serializers.py:14–28`, `BACKEND/vehiculos/models/vehiculo.py:6–26`. |
| 18 | `POST /api/tecnicos/${tecnico_id}/crear_vehiculo/` | `{"modelo_id":${modelo_id},"propietario":${cliente_id},"año":2020,"dominio":"${patente_tecnico}"}` | 201. `id > 0`, `dominio == patente_tecnico`, `propietario == cliente_id`. | Crea otro vehículo con patente distinta que queda en la base. `BACKEND/usuarios/views.py:484–495`, `BACKEND/usuarios/models/admin_tecnico.py:52–60`, `BACKEND/vehiculos/serializers.py:14–28`. |
| 19 | `PATCH /api/vehiculo/${vehiculo_nuevo_id}/` | `{"intervalo_servicio_km":12000}`. ID extraído en #17. | 200. `id == vehiculo_nuevo_id` e `intervalo_servicio_km == 12000`. | Actualiza el intervalo del descartable. Ejecutar solo tras #17 exitoso. `BACKEND/vehiculos/views.py:17–21`, `BACKEND/vehiculos/serializers.py:25–28`, `BACKEND/vehiculos/models/vehiculo.py:10–12`. |
| 20 | `DELETE /api/vehiculo/${vehiculo_nuevo_id}/` | Sin cuerpo. ID del vehículo creado en #17. | 204. Cuerpo vacío. | Borra el vehículo descartable de esta iteración. Es independiente del éxito de #19. `BACKEND/vehiculos/views.py:17–21`, `BACKEND/ordenes/models/ordenDeTrabajo.py:39–42`, `BACKEND/usuarios/models/pemisoAcceso.py:8–10`. |
| 21 | `GET /api/tecnicos/${tecnico_id}/ordenes_del_taller/` | Sin cuerpo. `tecnico_id`, `orden_id` de la creación actual y `taller_id`. | 200. Lista que contiene `id == orden_id` y `taller == taller_id`. | Lectura del listado que incluye OT de vehículos autorizados. `BACKEND/usuarios/views.py:557–590`, `BACKEND/usuarios/models/admin_tecnico.py:151–160`. |
| 22 | `GET /api/tecnicos/${tecnico_id}/orden/${orden_id}/` | Sin cuerpo. `tecnico_id`, `orden_id` actual y `taller_id`. | 200. `id == orden_id` y `taller == taller_id`. | Lectura del detalle bajo el taller del técnico. `BACKEND/usuarios/views.py:592–609`, `BACKEND/usuarios/models/admin_tecnico.py:185–190`. |
| 23 | `PATCH /api/ordenes/${orden_id}/` | `{"observaciones_tecnicas":"Control de frenos verificado"}`. ID de una OT recién creada, sin entrega. | 200. `id == orden_id` y `observaciones_tecnicas == "Control de frenos verificado"`. | Edita exclusivamente la OT del hilo. El guardado preventivo vuelve a escribir los valores de mantenimiento calculados por el POST. `BACKEND/ordenes/views.py:22–29,74–89`, `BACKEND/ordenes/serializers.py:30–56`, `BACKEND/ordenes/models/ordenDeTrabajo.py:167–190`. |
| 24 | `POST /api/ordenes/${orden_id}/anular/` | `{}`. ID de una OT recién creada, en proceso y sin entrega. | 200. `status == "ok"` y `estado == "anulada"`. | Cierra solo la OT de esa iteración. Ejecutar al final de la rama de esa OT, una vez por ID. Una segunda anulación devuelve un error de validación. `BACKEND/ordenes/views.py:114–134`, `BACKEND/ordenes/models/ordenDeTrabajo.py:102–124,139–151,186–190`. |

**Órdenes de trabajo.** El POST existente crea la primera OT de cada hilo a las 10:00 del día hábil anterior en Buenos Aires. En las iteraciones siguientes usa un turno futuro a partir de los 30 días. El backend acepta el turno pasado en el horario configurado y presenta `estado_actual == "en_proceso"` antes de la anulación. Tras crear la OT, primero se consultan su detalle y los turnos asignados. Después se ejecutan #21–#23. #24 usa el estado del detalle para anular únicamente la primera OT de cada hilo. La agenda nueva tiene capacidad 0 (sin límite). Referencias en `BACKEND/ordenes/serializers.py:23–28,50–71`, `BACKEND/ordenes/models/ordenDeTrabajo.py:102–124,139–151` y `BACKEND/agendas/models/agendas.py:95–100,117–153`.

**Verificación.** Se comprobó que el XML está bien formado y se compilaron 54 scripts y condiciones Groovy del plan. Se validaron los códigos y las aserciones de contenido de los 24 samplers nuevos con el cliente de pruebas de DRF, JWT de cada perfil y una base SQLite migrada en memoria con el seed actualizado. Se comprobó que ambas bajas se ejecutan tras errores simulados en el GET del permiso y el PATCH del vehículo. La prueba de carga en JMeter queda pendiente.

## Fuera de alcance

Los siguientes ocho endpoints de negocio quedan sin sampler en el plan. Todos permanecen en el cálculo de 42.

| Endpoint | Motivo |
| --- | --- |
| `POST /api/vehiculo/{vehiculo_id}/transferir-titularidad/` | Cambia el dueño y revoca permisos del vehículo. En un vehículo del CSV rompe el historial y el service del cliente anterior y puede interferir con 02. Reservar para un escenario de una sola ejecución con dos clientes aislados, vehículo dedicado y restauración de la base. `BACKEND/vehiculos/views.py:23–71`. |
| `DELETE /api/clientes/orden/{orden_id}/eliminar/` | El grupo cliente necesitaría una OT futura exclusiva. Las del seed son pasadas y las de 02 se consultan en paralelo. Medir en un escenario que prepare una OT por cliente antes de borrarla. `BACKEND/usuarios/views.py:190–224`, `seed_rendimiento.py:87–96`. |
| `PUT /api/ordenes/{orden_id}/` | El flujo real envía PATCH. PUT exige reenviar los campos requeridos y puede revalidar la disponibilidad de un turno compartido. Si se mide, usar exclusivamente una OT descartable recién creada y datos de agenda controlados. `BACKEND/ordenes/views.py:74–89`, `BACKEND/ordenes/serializers.py:30–69`, `FRONTEND/src/app/services/ordenes/orden.service.ts:41–44`. |
| `DELETE /api/ordenes/{orden_id}/` | Acción destructiva heredada, sin guardia de estado en la vista; quitaría la OT de consultas de agenda y de historial. El flujo de carga conserva la evidencia de edición/anulación y los resultados se comparan desde una base restaurada. Una medición de baja requiere otra OT propia y descartable. `BACKEND/ordenes/views.py:17–51,74–115`, `BACKEND/agendas/models/agendas.py:106–115`. |
| `PUT /api/vehiculo/{vehiculo_id}/` | El reemplazo completo exige repetir modelo, titular y dominio. El plan cubre la ficha, alta, edición parcial y baja con un vehículo descartable. Usar otro descartable y valores propios para medir PUT. `BACKEND/vehiculos/views.py:17–21`, `BACKEND/vehiculos/serializers.py:14–28`. |
| `PUT /api/agendas/{agenda_id}/` | Cambiar horario o capacidad de la agenda 1 afecta las altas de OT y turnos de los demás hilos. Medir con una agenda de un taller aislado y restaurar su configuración. `BACKEND/agendas/views.py:12–17`, `BACKEND/agendas/models/agendas.py:117–153`. |
| `PATCH /api/agendas/{agenda_id}/` | Comparte la configuración de agenda 1 con todos los hilos del taller. Una agenda aislada permite probar el cambio parcial de configuración sin interferencia. `BACKEND/agendas/views.py:12–17`, `BACKEND/agendas/models/agendas.py:117–153`. |
| `DELETE /api/agendas/{agenda_id}/` | Borra la agenda compartida y desvincula sus turnos por `SET_NULL`. Si el POST de OT recrea la agenda, puede generarse otro ID y romper las consultas del grupo 02. Usar una agenda descartable en otro taller. `BACKEND/agendas/views.py:12–17`, `BACKEND/ordenes/models/ordenDeTrabajo.py:14–17`, `BACKEND/ordenes/serializers.py:50–53`. |

El plan usa operaciones locales. Google requiere su verificación externa y queda en el inventario de soporte. Para la base de ensayo, mantener el proceso de notificaciones de WhatsApp fuera de la corrida. Las OT preventivas actualizan los datos que consume la sincronización de jobs, y el envío ocurre por el comando de gestión. Referencias en `BACKEND/auth/views.py:33–44`, `BACKEND/ordenes/models/ordenDeTrabajo.py:186–190`, `BACKEND/notificaciones/management/commands/sync_mantenimiento_jobs.py:21–43` y `BACKEND/notificaciones/management/commands/send_due_notifications.py:34,88`.
