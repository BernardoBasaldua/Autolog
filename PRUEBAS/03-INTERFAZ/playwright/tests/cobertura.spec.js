/**
 * PRUEBAS DE INTERFAZ — COBERTURA DE PANTALLAS Y FLUJO DE LA ORDEN DE TRABAJO
 * Casos: CP-CL-10, CP-CL-11, CP-TA-15 al CP-TA-24 y CP-REG-08
 *
 * Cada caso crea los datos que modifica, para no gastar los de seed_interfaz.py.
 */

const { test, expect } = require('@playwright/test');
const { CLIENTE, TECNICO, VEHICULO } = require('./datos-prueba');

const uid = () => Date.now().toString().slice(-6);
const NOMBRE_CLIENTE = `${CLIENTE.nombre} ${CLIENTE.apellido}`;

async function login(page, { username, password }, destino) {
  await page.goto('/login');
  await page.locator('#login-username').fill(username);
  await page.locator('#login-password').fill(password);
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(destino, { timeout: 10_000 });
}
const loginCliente = (page) => login(page, CLIENTE, /\/cliente/);
const loginTecnico = async (page) => {
  await login(page, TECNICO, /\/taller/);
  // Clientes y vehículos necesitan que el taller ya esté cargado (se ve en el menú)
  await expect(page.locator('#parte-superior')).toContainText(TECNICO.direccionTaller);
};

// Martes de la semana indicada (-1 = pasada, 2 = dentro de dos), en formato YYYY-MM-DD
function martes(semanas) {
  const d = new Date();
  d.setDate(d.getDate() - d.getDay() + 2 + 7 * semanas);
  return d.toLocaleDateString('sv');
}

// Crea una OT desde el formulario, como lo hace el taller, y devuelve la respuesta del backend
async function crearOrden(page, datos) {
  await completarOrden(page, datos);
  const respuesta = page.waitForResponse(
    (r) => r.url().endsWith('/api/ordenes/') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Confirmar orden' }).click();
  expect((await respuesta).status()).toBe(201);
  await expect(page).toHaveURL(/\/taller\/ordenes$/);
  return (await respuesta).json();
}

async function completarOrden(page, { fecha, hora, km, tipo = 'Correctivo', detalle }) {
  await page.goto('/taller/ordenes');
  await page.getByRole('button', { name: 'Nueva Orden' }).click();

  await page.getByPlaceholder(/buscar.*marca.*modelo.*patente/i).fill(VEHICULO.patente);
  await page.getByRole('button', { name: new RegExp(VEHICULO.patente) }).click();
  // Al elegir el vehículo, el cliente se completa solo con su titular
  await expect(page.getByPlaceholder(/buscar cliente/i)).toHaveValue(new RegExp(NOMBRE_CLIENTE));

  await page.locator('[name="fechaTurno"]').fill(fecha);
  await page.locator('[name="horaTurno"]').selectOption(hora);
  await page.locator('[name="mantenimiento"]').selectOption({ label: tipo });
  await page.locator('[name="responsableTecnicoTexto"]').fill('Juan Pérez');
  await page.locator('[name="kilometraje"]').fill(String(km));
  await page.locator('[name="observacionesTecnicas"]').fill(detalle);
}

function filaOrden(page, id) {
  return page.locator('tr.orders-row').filter({ has: page.getByText(`#${id}`, { exact: true }) });
}

async function completarVehiculo(page, patente) {
  await page.locator('#vehiculo-marca').selectOption({ label: 'FORD' });
  await page.locator('#vehiculo-modelo').selectOption({ label: 'Ranger' });
  await page.locator('#vehiculo-dominio').fill(patente);
  await page.locator('#vehiculo-anio').fill('2022');
}

async function completarUsuario(page, id) {
  await page.locator('#cliente-username').fill(`pw_${id}`);
  await page.locator('#cliente-nombre').fill('Ana');
  await page.locator('#cliente-apellido').fill(`Prueba ${id}`);
  await page.locator('#cliente-dni').fill(`5${id}`);
  await page.locator('#cliente-telefono').fill(`+543512${id}`);
  await page.locator('#cliente-email').fill(`pw_${id}@test.com`);
}

// ─────────────────────────────────────────────────────────────────────────────
test.describe('Cliente — pantallas sin cubrir', () => {

  test.beforeEach(async ({ page }) => { await loginCliente(page); });

  // Pantalla: /cliente/seleccion-usuario/:vehiculoId
  test('CP-CL-10 | Otorgar y revocar el permiso de un taller sobre un vehículo', async ({ page }) => {
    await page.locator('div.card').filter({ hasText: 'PW002AA' }).first()
      .getByRole('button', { name: 'Administrar permisos' }).click();
    await page.getByRole('button', { name: /nuevo permiso/i }).click();
    await expect(page).toHaveURL(/\/cliente\/seleccion-usuario\/\d+/);

    await page.getByRole('button', { name: 'Talleres existentes' }).click();
    const tarjeta = page.locator('.card-usuario').filter({ hasText: TECNICO.nombreTaller });
    await expect(tarjeta).toContainText(TECNICO.cuitTaller);
    await tarjeta.getByRole('button', { name: 'Otorgar permiso' }).click();

    await expect(page.getByText('Permiso creado con éxito')).toBeVisible();
    // No se puede otorgar dos veces el mismo permiso
    await expect(tarjeta.getByRole('button', { name: 'Otorgar permiso' })).toHaveCount(0);

    await page.getByRole('button', { name: /volver/i }).click();
    await expect(page.getByText(TECNICO.nombreTaller)).toBeVisible();

    await page.getByRole('button', { name: 'Revocar' }).click();
    await expect(page.getByText('Permiso revocado con éxito')).toBeVisible();
    await expect(page.getByText('No hay permisos otorgados.')).toBeVisible();
  });

  // Pantalla: /cliente/vehiculos/seleccion-vehiculo
  test('CP-CL-11 | El cliente agrega un vehículo y lo ve en su inicio', async ({ page }) => {
    const patente = `C${uid()}`;
    await page.getByRole('button', { name: 'Agregar Vehículo' }).click();
    await expect(page).toHaveURL(/\/cliente\/vehiculos\/seleccion-vehiculo/);
    await expect(page.getByText(`Patente: ${VEHICULO.patente}`)).toBeVisible();

    await page.getByRole('button', { name: 'Crear nuevo vehículo' }).click();
    const guardar = page.getByRole('button', { name: 'Registrar vehículo' });
    await expect(guardar).toBeDisabled();
    await expect(page.locator('#vehiculo-propietario')).toBeDisabled(); // siempre es él mismo
    await completarVehiculo(page, patente);
    await guardar.click();

    await expect(page).toHaveURL(/\/cliente$/);
    await expect(page.locator('div.card').filter({ hasText: patente }).first()).toContainText(/Ford Ranger/i);
  });

});

// ─────────────────────────────────────────────────────────────────────────────
test.describe('Taller — pantallas sin cubrir', () => {

  test.beforeEach(async ({ page }) => { await loginTecnico(page); });

  // Pantalla: /taller/vehiculos/:vehiculoId/ordenes
  test('CP-TA-15 | "Ver detalles" muestra las órdenes de ese vehículo', async ({ page }) => {
    await page.locator('a[href="/taller/vehiculos"]').click();
    await page.locator('.card-vehiculo').filter({ hasText: 'PW002AA' })
      .getByRole('button', { name: 'Ver detalles' }).click();

    await expect(page).toHaveURL(/\/taller\/vehiculos\/\d+\/ordenes/);
    await expect(page.getByRole('heading', { name: /Órdenes de: Volkswagen Gol/i })).toContainText('PW002AA');
    const service = page.locator('.card').filter({ hasText: 'Service general' });
    await expect(service).toContainText('72.000 km');
    await expect(service).toContainText(TECNICO.nombreTaller);
    await expect(service).toContainText(NOMBRE_CLIENTE);
    // Esa orden es del otro vehículo
    await expect(page.getByText('Alineación y balanceo')).toHaveCount(0);
  });

  // Pantalla: /taller/clientes/seleccion-usuario
  test('CP-TA-16 | "Agregar cliente" lista los usuarios existentes y permite buscarlos', async ({ page }) => {
    await page.locator('a[href="/taller/clientes"]').click();
    await page.getByRole('button', { name: /agregar cliente/i }).click();
    await expect(page).toHaveURL(/\/taller\/clientes\/seleccion-usuario/);

    const buscador = page.getByPlaceholder(/buscar por nombre/i);
    await buscador.fill(CLIENTE.nombre);
    await expect(page.locator('.card-usuario')).toHaveCount(1);
    await expect(page.locator('.card-usuario')).toContainText(CLIENTE.email);

    await buscador.fill('nadie se llama así');
    await expect(page.getByText('No se encontraron usuarios.')).toBeVisible();
  });

  // Pantallas: /taller/vehiculos/seleccion-vehiculo y /taller/form-cliente
  test('CP-TA-17 | Alta de un cliente y de su vehículo desde el taller', async ({ page }) => {
    const id = uid();
    await page.locator('a[href="/taller/vehiculos"]').click();
    await page.getByRole('button', { name: /agregar vehículo/i }).click();
    await expect(page).toHaveURL(/\/taller\/vehiculos\/seleccion-vehiculo/);

    // Alta del cliente
    await page.getByRole('button', { name: 'Crear nuevo vehículo' }).click();
    await page.getByRole('button', { name: 'Nuevo cliente' }).click();
    await expect(page).toHaveURL(/\/taller\/form-cliente/);
    await expect(page.locator('#cliente-password')).toHaveCount(0); // el taller no define la contraseña
    await completarUsuario(page, id);
    await page.locator('app-form-clientes button[type="submit"]').click();

    // Alta del vehículo, con ese cliente como titular
    await expect(page).toHaveURL(/\/taller\/vehiculos\/seleccion-vehiculo/);
    await page.locator('#vehiculo-propietario').selectOption({ label: `Ana Prueba ${id} - +543512${id}` });
    await completarVehiculo(page, `T${id}`);
    await page.getByRole('button', { name: 'Registrar vehículo' }).click();

    // Vuelve al listado, donde se lo puede buscar por patente
    await expect(page.getByText(`Patente: T${id}`)).toBeVisible();
    await page.getByPlaceholder(/buscar por patente/i).fill(`T${id}`);
    await expect(page.locator('.card-vehiculo')).toHaveCount(1);
    await expect(page.locator('.card-vehiculo')).toContainText(/Ford Ranger/i);
  });

  // Pantalla: /taller/form-vehiculo
  test('CP-TA-18 | Alta de un cliente y de su vehículo sin perder la nueva orden', async ({ page }) => {
    const id = uid();
    const fecha = martes(2);
    await page.getByRole('button', { name: 'Nueva Orden' }).click();
    await page.locator('[name="fechaTurno"]').fill(fecha);
    await page.locator('[name="horaTurno"]').selectOption('09:00');

    // Al crear el cliente vuelve a la orden, con él elegido y el mismo turno
    await page.getByTitle('Crear nuevo cliente').click();
    await completarUsuario(page, id);
    await page.locator('app-form-clientes button[type="submit"]').click();
    await expect(page).toHaveURL(/\/taller\/form-orden/);
    await expect(page.getByPlaceholder(/buscar cliente/i)).toHaveValue(new RegExp(`Ana Prueba ${id}`));
    await expect(page.locator('[name="fechaTurno"]')).toHaveValue(fecha);
    await expect(page.locator('[name="horaTurno"]')).toHaveValue('09:00');

    // Lo mismo con el vehículo, que ya viene con ese propietario
    await page.getByTitle('Crear nuevo vehículo').click();

    await expect(page).toHaveURL(/\/taller\/form-vehiculo/);
    const titular = page.locator('#vehiculo-propietario');
    await expect(titular).toBeDisabled();
    await expect(titular.locator('option:checked')).toContainText(`Ana Prueba ${id}`);
    await completarVehiculo(page, `V${id}`);
    await page.getByRole('button', { name: 'Registrar vehículo' }).click();
    await expect(page).toHaveURL(/\/taller\/form-orden/);
    await expect(page.getByPlaceholder(/buscar.*marca.*modelo.*patente/i)).toHaveValue(new RegExp(`V${id}`));

    await page.getByRole('button', { name: 'Confirmar orden' }).click();
    await expect(page).toHaveURL(/\/taller\/ordenes$/);
    await expect(page.locator('tr.orders-row').filter({ hasText: `V${id}` })).toContainText('Pendiente');
  });

});

// ─────────────────────────────────────────────────────────────────────────────
test.describe('OT — Ciclo de vida de la orden', () => {

  test.beforeEach(async ({ page }) => { await loginTecnico(page); });

  test('CP-TA-19 | Crear una OT futura: nace Pendiente y aparece en la agenda', async ({ page }) => {
    const fecha = martes(2);
    const detalle = `Alta E2E ${uid()}`;
    const orden = await crearOrden(page, { fecha, hora: '15:00', km: 56500, detalle });

    const fila = filaOrden(page, orden.id);
    await expect(fila).toContainText('Pendiente');
    await expect(fila).toContainText(NOMBRE_CLIENTE);
    await expect(fila).toContainText(VEHICULO.patente);
    await expect(fila).toContainText(`${fecha.split('-').reverse().join('/')}, 15:00`);

    await fila.click();
    const ficha = page.locator('.orders-detail');
    await expect(ficha).toContainText('56500 km');
    await expect(ficha).toContainText('Juan Pérez');
    await expect(ficha).toContainText(detalle);
    await expect(ficha.getByRole('button', { name: 'Editar orden' })).toBeVisible();
    await expect(ficha.getByRole('button', { name: 'Eliminar orden' })).toBeVisible();
    await expect(ficha.getByRole('button', { name: 'Finalizar' })).toHaveCount(0);
    await expect(ficha.getByRole('button', { name: 'Anular orden' })).toHaveCount(0);

    await page.goto('/taller/turnos');
    await page.locator('input[type="date"]').fill(fecha);
    await expect(page.locator('.event').filter({ hasText: `#ORD-${orden.id} ` })).toBeVisible();
  });

  test('CP-TA-20 | Finalizar una OT preventiva calcula el próximo service', async ({ page }) => {
    // Con un turno pasado, la orden nace En proceso
    const orden = await crearOrden(page, {
      fecha: martes(-1), hora: '11:00', km: 60000, tipo: 'Preventivo', detalle: 'Service E2E',
    });
    const fila = filaOrden(page, orden.id);
    await expect(fila).toContainText('En proceso');
    await fila.click();

    const ficha = page.locator('.orders-detail');
    await ficha.getByRole('button', { name: 'Finalizar' }).click();
    const modal = page.locator('.fixed.inset-0');
    await expect(modal.locator('input[type="date"]')).toHaveValue(new Date().toLocaleDateString('sv'));
    await modal.getByRole('button', { name: 'Finalizar' }).click();

    await expect(page.getByText('Orden finalizada.')).toBeVisible();
    await expect(fila).toContainText('Finalizada');
    await expect(ficha).toContainText('70000'); // 60000 km + intervalo de 10000
    await expect(ficha.getByRole('button', { name: /editar|finalizar|anular|eliminar/i })).toHaveCount(0);
  });

  test('CP-TA-21 | Confirmar la anulación deja la OT Anulada y sin acciones', async ({ page }) => {
    const orden = await crearOrden(page, {
      fecha: martes(-1), hora: '12:00', km: 60100, detalle: 'Para anular E2E',
    });
    const fila = filaOrden(page, orden.id);
    await fila.click();
    await page.getByRole('button', { name: 'Anular orden' }).click();
    await page.locator('.fixed.inset-0').getByRole('button', { name: 'Anular' }).click();

    await expect(page.getByText('Orden anulada.')).toBeVisible();
    await page.reload(); // el cambio quedó guardado, no solo en pantalla
    await expect(fila).toContainText('Anulada');
    await fila.click();
    await expect(page.locator('.orders-detail').getByRole('button', { name: /editar|finalizar|anular|eliminar/i })).toHaveCount(0);
  });

  test('CP-TA-22 | Eliminar una OT pendiente la quita del listado', async ({ page }) => {
    const orden = await crearOrden(page, {
      fecha: martes(3), hora: '16:00', km: 60200, detalle: 'Para eliminar E2E',
    });
    const fila = filaOrden(page, orden.id);
    await fila.click();
    await page.getByRole('button', { name: 'Eliminar orden' }).click();
    await page.locator('.fixed.inset-0').getByRole('button', { name: 'Eliminar orden' }).click();

    await expect(page.getByText('Orden eliminada.')).toBeVisible();
    await page.reload();
    await expect(page.locator('tr.orders-row').first()).toBeVisible();
    await expect(fila).toHaveCount(0);
  });

  test('CP-TA-23 | Un doble clic en "Confirmar orden" crea una sola OT', async ({ page }) => {
    const detalle = `Doble clic ${uid()}`;
    await completarOrden(page, { fecha: martes(2), hora: '17:00', km: 60300, detalle });
    let envios = 0;
    page.on('request', (r) => { if (r.method() === 'POST' && r.url().endsWith('/api/ordenes/')) envios++; });
    await page.getByRole('button', { name: 'Confirmar orden' }).dblclick();

    await expect(page).toHaveURL(/\/taller\/ordenes$/);
    await expect(page.locator('tr.orders-row').first()).toBeVisible();
    expect(envios).toBe(1);
  });

  test('CP-TA-24 | No se puede crear una OT ya entregada con el turno en el futuro', async ({ page }) => {
    const fecha = martes(3);
    await completarOrden(page, { fecha, hora: '17:00', km: 60400, detalle: 'Entrega inválida E2E' });
    await page.locator('[name="fechaEntrega"]').fill(fecha);
    await page.getByRole('button', { name: 'Confirmar orden' }).click();
    await expect(page.getByText(/El turno todavía no ocurrió/)).toBeVisible();
    await expect(page).toHaveURL(/form-orden/);

    // Al borrar la fecha de entrega, la orden se crea
    await page.locator('[name="fechaEntrega"]').fill('');
    await page.getByRole('button', { name: 'Confirmar orden' }).click();
    await expect(page).toHaveURL(/\/taller\/ordenes$/);
  });

});

// ─────────────────────────────────────────────────────────────────────────────
test('CP-REG-08 | Registro completo de un establecimiento e ingreso con su usuario', async ({ page }) => {
  const id = uid();
  await page.goto('/registrarse');
  await page.getByRole('button', { name: /registrar establecimiento/i }).click();
  await page.locator('#taller-nombre').fill(`Taller ${id}`);
  await page.locator('#taller-cuit').fill(`20777${id}`);
  await page.locator('#taller-telefono').fill(`+543514${id}`);
  await page.locator('#taller-direccion').fill('Calle Nueva 100');
  await completarUsuario(page, id);
  await page.locator('#cliente-password').fill(TECNICO.password);
  await page.locator('#cliente-confirm-password').fill(TECNICO.password);
  await page.getByRole('button', { name: /registrarse como establecimiento/i }).click();
  await expect(page).toHaveURL(/\/login/);

  await login(page, { username: `pw_${id}`, password: TECNICO.password }, /\/taller/);
  await expect(page.getByText('No hay órdenes para mostrar.')).toBeVisible();
});
