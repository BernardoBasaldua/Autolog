/**
 * PRUEBAS DE INTERFAZ — MÓDULO CLIENTE
 * Requisitos cubiertos: CL, VH, CM, TU (desde perspectiva cliente)
 * Casos: CP-CL-01 al CP-CL-12
 *
 * Estrategia: Caja Negra
 * Técnica: Clases de equivalencia + Casos de uso
 *
 * Condición inicial: usuario CLIENTE autenticado.
 */

const { test, expect } = require('@playwright/test');
const { CLIENTE, TECNICO, VEHICULO } = require('./datos-prueba');

// Helper: hacer login como cliente antes de cada test
async function loginCliente(page) {
  await page.goto('/login');
  await page.locator('#login-username').fill(CLIENTE.username);
  await page.locator('#login-password').fill(CLIENTE.password);
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/\/cliente/, { timeout: 10_000 });
}

// Tarjeta del vehículo de prueba en el dashboard
function tarjetaVehiculo(page) {
  return page.locator('div.card').filter({ hasText: VEHICULO.patente }).first();
}

test.describe('CL — Dashboard y vehículos del cliente', () => {

  // ─── CP-CL-01 ───────────────────────────────────────────────────────────────
  test('CP-CL-01 | Dashboard /cliente muestra los vehículos con su próximo mantenimiento', async ({ page }) => {
    await loginCliente(page);

    const gol = page.locator('div.card').filter({ hasText: 'PW002AA' }).first();
    await expect(gol).toContainText(/Volkswagen Gol/i);
    await expect(gol).toContainText('Próximo Mantenimiento Sugerido');
    await expect(gol).toContainText('82000'); // service a los 72000 km + intervalo de 10000
    await expect(tarjetaVehiculo(page)).toContainText(/Toyota Corolla/i);
  });

  // ─── CP-CL-02 ───────────────────────────────────────────────────────────────
  test('CP-CL-02 | Acceder a /cliente sin sesión redirige a /login', async ({ page }) => {
    await page.goto('/cliente');
    await expect(page).toHaveURL(/login/, { timeout: 5_000 });
  });

});

test.describe('CL — Historial de vehículo', () => {

  test.beforeEach(async ({ page }) => { await loginCliente(page); });

  // ─── CP-CL-03 ───────────────────────────────────────────────────────────────
  test('CP-CL-03 | La página de historial muestra órdenes de trabajo del vehículo', async ({ page }) => {
    // Se entra desde el dashboard: la pantalla usa los vehículos ya cargados en memoria
    await page.goto('/cliente');
    await tarjetaVehiculo(page).getByRole('button', { name: 'Ver historial' }).click();

    await expect(page).toHaveURL(/\/cliente\/historial\/\d+/);
    await expect(page.getByText(`Dominio: ${VEHICULO.patente}`)).toBeVisible();
    await expect(page.getByRole('heading', { name: /^Orden #\d+/ }).first()).toBeVisible();
  });

});

test.describe('CL — Permisos de acceso', () => {

  test.beforeEach(async ({ page }) => { await loginCliente(page); });

  // ─── CP-CL-04 ───────────────────────────────────────────────────────────────
  test('CP-CL-04 | La pantalla de permisos muestra los permisos otorgados', async ({ page }) => {
    await page.goto('/cliente');
    await tarjetaVehiculo(page).getByRole('button', { name: 'Administrar permisos' }).click();

    await expect(page).toHaveURL(/\/cliente\/permisos\/\d+/);
    await expect(page.getByRole('heading', { name: 'Permisos Otorgados' })).toBeVisible();
    await expect(page.getByRole('button', { name: /nuevo permiso/i })).toBeVisible();
    // seed_interfaz.py no crea permisos
    await expect(page.getByText('No hay permisos otorgados.')).toBeVisible();
  });

});

test.describe('CM — Próximo mantenimiento', () => {

  test.beforeEach(async ({ page }) => { await loginCliente(page); });

  // ─── CP-CL-05 ───────────────────────────────────────────────────────────────
  test('CP-CL-05 | /cliente/pm muestra los turnos próximos y el próximo service de cada vehículo', async ({ page }) => {
    await page.goto('/cliente/pm');

    // Turnos: solo los que todavía no ocurrieron
    const turnos = page.locator('#turnosContent .card');
    const alineacion = turnos.filter({ hasText: 'Alineación y balanceo' });
    await expect(alineacion).toContainText(VEHICULO.patente);
    await expect(alineacion).toContainText(TECNICO.nombreTaller);
    await expect(turnos.filter({ hasText: 'Service general' })).toHaveCount(0);

    // Sugerido: service a los 72000 km + intervalo de 10000
    await page.locator('#sugeridoTab').click();
    const gol = page.locator('#sugeridoContent .card').filter({ hasText: 'PW002AA' });
    await expect(gol).toContainText(/Volkswagen Gol/i);
    await expect(gol).toContainText(/\d{2}\/\d{2}\/\d{4}/);
    await expect(gol).toContainText('82.000 km');
    await expect(page.getByText(/Amarok|BMW/)).toHaveCount(0); // los datos de ejemplo de antes
  });

});

test.describe('TU — Turnos del cliente', () => {

  test.beforeEach(async ({ page }) => { await loginCliente(page); });

  // ─── CP-CL-06 ───────────────────────────────────────────────────────────────
  test('CP-CL-06 | /cliente/turnos filtra los turnos por fecha y por vehículo', async ({ page }) => {
    await page.goto('/cliente/turnos');
    const turnos = page.locator('.card-turno');

    // Por defecto, solo los futuros
    await expect(turnos.filter({ hasText: 'Alineación y balanceo' })).toContainText('Pendiente');
    await expect(turnos.filter({ hasText: 'Service general' })).toHaveCount(0);

    await page.locator('#filtroFecha').selectOption('todas');
    await expect(turnos.filter({ hasText: 'Service general' })).toContainText('Finalizada');

    await page.locator('#filtroVehiculo').selectOption({ label: 'VOLKSWAGEN Gol - PW002AA' });
    await expect(turnos.filter({ hasText: 'Service general' })).toBeVisible();
    await expect(turnos.filter({ hasText: VEHICULO.patente })).toHaveCount(0);
  });

  // ─── CP-CL-07 ───────────────────────────────────────────────────────────────
  test('CP-CL-07 | /cliente/talleres muestra listado de talleres para pedir turno', async ({ page }) => {
    await page.goto('/cliente/talleres');
    await expect(page).toHaveURL(/talleres/);
    await expect(
      page.getByText(/taller|mecánico|sin talleres|no hay/i).first()
    ).toBeVisible({ timeout: 5_000 });
  });

  // ─── CP-CL-08 ───────────────────────────────────────────────────────────────
  // El cliente no pide turnos: el botón "Pedir turno" está retirado y la ERS no lo exige.
  test('CP-CL-08 | El buscador de talleres filtra por nombre', async ({ page }) => {
    await page.goto('/cliente/talleres');
    const buscador = page.getByPlaceholder(/buscar taller/i);
    const taller = page.getByRole('heading', { name: TECNICO.nombreTaller });
    await expect(taller).toBeVisible();

    await buscador.fill('taller que no existe');
    await expect(taller).toHaveCount(0);

    await buscador.fill(TECNICO.nombreTaller);
    await expect(taller).toBeVisible();
  });

});

test.describe('CL — Configuración de cuenta', () => {

  test.beforeEach(async ({ page }) => { await loginCliente(page); });

  // ─── CP-CL-09 ───────────────────────────────────────────────────────────────
  test('CP-CL-09 | /cliente/config permite editar el perfil y guarda los cambios', async ({ page }) => {
    const direccion = `Calle Prueba ${Date.now().toString().slice(-4)}`;
    await expect(page.getByText(CLIENTE.email)).toBeVisible(); // datos del usuario ya cargados
    await page.locator('a[href="/cliente/config"]').click();
    await page.getByRole('button', { name: 'Editar perfil' }).click();

    await expect(page.locator('#cliente-nombre')).toHaveValue(CLIENTE.nombre);
    await expect(page.locator('#cliente-email')).toHaveValue(CLIENTE.email);
    await expect(page.locator('#cliente-dni')).toBeDisabled();
    await page.locator('#cliente-direccion').fill(direccion);
    await page.getByRole('button', { name: 'Guardar cambios' }).click();
    await expect(page.getByRole('button', { name: 'Editar perfil' })).toBeVisible();

    await page.reload(); // el cambio quedó guardado en el servidor
    await expect(page.getByText(CLIENTE.email)).toBeVisible();
    await page.getByRole('button', { name: 'Editar perfil' }).click();
    await expect(page.locator('#cliente-direccion')).toHaveValue(direccion);
  });

});
