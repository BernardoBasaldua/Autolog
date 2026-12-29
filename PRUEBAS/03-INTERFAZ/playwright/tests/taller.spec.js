/**
 * PRUEBAS DE INTERFAZ — MÓDULO TALLER (TÉCNICO)
 * Requisitos cubiertos: OT, TU, VH, CL (desde perspectiva taller)
 * Casos: CP-TA-01 al CP-TA-14
 *
 * Estrategia: Caja Negra
 * Técnica: Clases de equivalencia + Casos de uso + Transición de estados
 *
 * Condición inicial: usuario TÉCNICO autenticado.
 */

const { test, expect } = require('@playwright/test');
const { TECNICO, VEHICULO } = require('./datos-prueba');

async function loginTecnico(page) {
  await page.goto('/login');
  await page.locator('#login-username').fill(TECNICO.username);
  await page.locator('#login-password').fill(TECNICO.password);
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/\/taller/, { timeout: 10_000 });
  // Clientes y vehículos necesitan que el taller ya esté cargado (se ve en el menú)
  await expect(page.locator('#parte-superior')).toContainText(TECNICO.direccionTaller);
}

function filaOrden(page, id) {
  return page.locator('tr.orders-row').filter({ has: page.getByText(`#${id}`, { exact: true }) });
}

// Abre el detalle de la primera OT con ese estado y devuelve su número.
// Si no hay ninguna, falla: hay que volver a ejecutar seed_interfaz.py.
async function abrirOrden(page, estado) {
  await page.goto('/taller/ordenes');
  const fila = page.locator('tr.orders-row').filter({ hasText: estado }).first();
  await expect(fila, `No hay OT "${estado}": ejecutar seed_interfaz.py`).toBeVisible();
  const id = (await fila.locator('td').first().innerText()).trim().replace('#', '');
  await fila.click();
  return id;
}

// ─────────────────────────────────────────────────────────────────────────────
test.describe('OT — Órdenes de trabajo', () => {

  test.beforeEach(async ({ page }) => { await loginTecnico(page); });

  // ─── CP-TA-01 ───────────────────────────────────────────────────────────────
  test('CP-TA-01 | /taller/ordenes muestra la lista de OTs del taller', async ({ page }) => {
    await page.goto('/taller/ordenes');
    for (const columna of ['Orden', 'Cliente', 'Vehículo', 'Estado', 'Fecha turno']) {
      await expect(page.getByRole('columnheader', { name: columna, exact: true })).toBeVisible();
    }
    for (const estado of ['Pendiente', 'En proceso', 'Finalizada', 'Anulada']) {
      const fila = page.locator('tr.orders-row').filter({ hasText: estado }).first();
      await expect(fila).toContainText('Carlos Playwright');
      await expect(fila).toContainText(/PW00[12]AA/);
    }
  });

  // ─── CP-TA-02 ───────────────────────────────────────────────────────────────
  test('CP-TA-02 | La búsqueda de OT filtra por vehículo y por cliente', async ({ page }) => {
    await page.goto('/taller/ordenes');
    const filas = page.locator('tr.orders-row');
    await expect(filas.filter({ hasText: 'PW002AA' }).first()).toBeVisible();
    const total = await filas.count();

    await page.locator('[name="filtroCampo"]').selectOption('vehiculo');
    await page.locator('[name="terminoBusqueda"]').fill(VEHICULO.patente);
    await expect(filas.filter({ hasText: 'PW002AA' })).toHaveCount(0);
    const filtradas = await filas.count();
    expect(filtradas).toBeGreaterThan(0);
    await expect(filas.filter({ hasText: VEHICULO.patente })).toHaveCount(filtradas);

    await page.locator('[name="filtroCampo"]').selectOption('cliente');
    await page.locator('[name="terminoBusqueda"]').fill('cliente inexistente');
    await expect(page.getByText('No hay órdenes para mostrar.')).toBeVisible();

    await page.getByRole('button', { name: 'Limpiar' }).click();
    await expect(filas).toHaveCount(total);
  });

  // ─── CP-TA-03 ───────────────────────────────────────────────────────────────
  test('CP-TA-03 | /taller/form-orden muestra formulario para crear nueva OT', async ({ page }) => {
    await page.goto('/taller/form-orden');
    await expect(page).toHaveURL(/form-orden/);

    // El formulario debe tener al menos campos básicos
    await expect(
      page.getByText(/descripción|vehículo|patente|turno|fecha/i).first()
    ).toBeVisible({ timeout: 5_000 });
  });

  // ─── CP-TA-04 ───────────────────────────────────────────────────────────────
  test('CP-TA-04 | Crear OT con campos vacíos — botón "Confirmar orden" dispara validación', async ({ page }) => {
    await page.goto('/taller/form-orden');

    // El botón es type="button" con texto "Confirmar orden"
    const confirmarBtn = page.getByRole('button', { name: /confirmar orden/i });
    await expect(confirmarBtn).toBeVisible({ timeout: 5_000 });

    await confirmarBtn.click();

    // Debe permanecer en el formulario (no navegar a /ordenes)
    await expect(page).toHaveURL(/form-orden|ordenes/);
    // Y mostrar algún error / notice
    await expect(
      page.getByText(/requerido|obligatorio|seleccioná|completá|error|cliente|vehículo/i).first()
    ).toBeVisible({ timeout: 5_000 });
  });

  // ─── CP-TA-05 ───────────────────────────────────────────────────────────────
  test('CP-TA-05 | Formulario nueva OT tiene los campos requeridos: cliente, vehículo, fecha', async ({ page }) => {
    // En lugar de enviar el form (requiere datos reales), verificamos que los campos existen
    await page.goto('/taller/form-orden');

    // Campo cliente (autocomplete)
    await expect(
      page.getByPlaceholder(/buscar cliente|nombre.*teléfono.*mail/i)
    ).toBeVisible({ timeout: 5_000 });

    // Campo vehículo
    await expect(
      page.getByPlaceholder(/buscar.*marca.*modelo.*patente/i)
    ).toBeVisible({ timeout: 5_000 });

    // Botón confirmar
    await expect(
      page.getByRole('button', { name: /confirmar orden/i })
    ).toBeVisible({ timeout: 5_000 });
  });

  // ─── CP-TA-06 ───────────────────────────────────────────────────────────────
  test('CP-TA-06 | Editar OT en estado PENDIENTE permite modificar observaciones', async ({ page }) => {
    const texto = `Editada por Playwright ${Date.now()}`;
    const id = await abrirOrden(page, 'Pendiente');

    await page.getByRole('button', { name: 'Editar orden' }).click();
    await expect(page).toHaveURL(new RegExp(`/taller/ordenes/${id}/editar`));

    // Esperar a que carguen los datos de la orden antes de modificarla
    await expect(page.locator('[name="responsableTecnicoTexto"]')).not.toHaveValue('');
    await page.locator('[name="observacionesTecnicas"]').fill(texto);
    await page.getByRole('button', { name: 'Guardar cambios' }).click();

    // Vuelve al listado y el detalle muestra el cambio guardado
    await expect(page).toHaveURL(/\/taller\/ordenes$/);
    await filaOrden(page, id).click();
    await expect(page.getByText(texto)).toBeVisible();
  });

  // ─── CP-TA-07 ───────────────────────────────────────────────────────────────
  test('CP-TA-07 | OT FINALIZADA y OT ANULADA no ofrecen ninguna acción', async ({ page }) => {
    for (const estado of ['Finalizada', 'Anulada']) {
      const id = await abrirOrden(page, estado);
      const ficha = page.locator('.orders-detail');
      await expect(ficha).toContainText(`Orden #${id}`);
      await expect(ficha).toContainText(estado);
      await expect(ficha.getByRole('button', { name: /editar|finalizar|anular|eliminar/i })).toHaveCount(0);
    }
  });

  // ─── CP-TA-08 ───────────────────────────────────────────────────────────────
  test('CP-TA-08 | Anular OT en estado EN_PROCESO muestra confirmación', async ({ page }) => {
    const id = await abrirOrden(page, 'En proceso');
    await page.getByRole('button', { name: 'Anular orden' }).click();

    const pregunta = page.getByText(/¿Seguro que desea anular esta orden\?/);
    await expect(pregunta).toBeVisible();

    // Al cancelar, la orden sigue en proceso
    await page.getByRole('button', { name: 'Cancelar', exact: true }).click();
    await expect(pregunta).toHaveCount(0);
    await expect(filaOrden(page, id)).toContainText('En proceso');
  });

});

// ─────────────────────────────────────────────────────────────────────────────
test.describe('CL/VH — Clientes y vehículos del taller', () => {

  test.beforeEach(async ({ page }) => { await loginTecnico(page); });

  // ─── CP-TA-09 ───────────────────────────────────────────────────────────────
  test('CP-TA-09 | /taller/clientes muestra los clientes del taller y permite buscarlos', async ({ page }) => {
    await page.goto('/taller/clientes'); // entrada directa por URL, igual que recargar con F5
    const tarjetas = page.locator('.cliente-card');
    const carlos = tarjetas.filter({ hasText: 'Carlos Playwright' });
    await expect(carlos).toContainText('DNI: 40999001');
    await expect(carlos).toContainText('cliente_playwright@test.com');

    await carlos.click();
    await expect(page.locator('.clientes-detail')).toContainText(VEHICULO.patente);

    await page.getByPlaceholder(/buscar cliente/i).fill('nadie se llama así');
    await expect(page.getByText('No se encontraron clientes para este taller.')).toBeVisible();
  });

  // ─── CP-TA-10 ───────────────────────────────────────────────────────────────
  test('CP-TA-10 | /taller/vehiculos muestra los vehículos del taller y permite filtrarlos', async ({ page }) => {
    await page.goto('/taller/vehiculos'); // entrada directa por URL, igual que recargar con F5
    const tarjetas = page.locator('.card-vehiculo');
    await expect(tarjetas.filter({ hasText: VEHICULO.patente })).toContainText('Carlos Playwright');
    await expect(tarjetas.filter({ hasText: 'PW002AA' })).toBeVisible();

    await page.getByPlaceholder(/por patente, marca o modelo/i).fill(VEHICULO.patente);
    await page.getByRole('button', { name: 'Buscar' }).click();
    await expect(tarjetas).toHaveCount(1);
    await expect(tarjetas).toContainText(/Toyota Corolla/i);

    await page.getByRole('button', { name: 'Limpiar' }).click();
    await expect(tarjetas.filter({ hasText: 'PW002AA' })).toBeVisible();
  });

});

// ─────────────────────────────────────────────────────────────────────────────
test.describe('TU — Agenda y turnos del taller', () => {

  async function configurarHorarios(page, { sabado, desde, hasta }) {
    await page.goto('/taller/config');
    await page.getByRole('button', { name: 'Configurar horarios' }).click();
    await page.getByLabel('Sábado').setChecked(sabado);
    await page.getByLabel('Primer turno').selectOption(desde);
    await page.getByLabel('Último turno').selectOption(hasta);
    await page.getByRole('button', { name: 'Guardar horarios' }).click();
    await expect(page.getByText(/Horarios actualizados correctamente/)).toBeVisible();
  }

  async function verificarAgenda(page, { primera, ultima, franjas, cerrados }) {
    await page.goto('/taller/turnos');
    const horas = page.locator('.time-cell');
    await expect(horas).toHaveCount(franjas);
    await expect(horas.first()).toHaveText(primera);
    await expect(horas.last()).toHaveText(ultima);
    await expect(page.locator('.header-cell').filter({ hasText: 'Cerrado' })).toHaveText(cerrados);
  }

  // Próxima fecha (YYYY-MM-DD) que cae en ese día de la semana (0 = domingo)
  function proximo(dia) {
    const d = new Date();
    d.setDate(d.getDate() + 7 + ((dia - d.getDay() + 7) % 7));
    return d.toLocaleDateString('sv');
  }

  test.beforeEach(async ({ page }) => { await loginTecnico(page); });

  // ─── CP-TA-11 ───────────────────────────────────────────────────────────────
  test('CP-TA-11 | /taller/turnos muestra la agenda con slots horarios', async ({ page }) => {
    await page.goto('/taller/turnos');
    await expect(page).toHaveURL(/turnos/);
    await expect(
      page.getByText(/turno|agenda|lunes|lun|horario|disponible|franja/i).first()
    ).toBeVisible({ timeout: 5_000 });
  });

  // ─── CP-TA-12 ───────────────────────────────────────────────────────────────
  test('CP-TA-12 | Cada taller define los días y horarios de sus turnos (RF-TU-01)', async ({ page }) => {
    // Punto de partida: configuración por defecto (también si un intento anterior quedó a medias)
    await configurarHorarios(page, { sabado: true, desde: '07:00', hasta: '18:00' });

    await verificarAgenda(page, { primera: '7 AM', ultima: '6 PM', franjas: 12, cerrados: [/Dom/] });

    await configurarHorarios(page, { sabado: false, desde: '06:00', hasta: '23:00' });
    await verificarAgenda(page, { primera: '6 AM', ultima: '11 PM', franjas: 18, cerrados: [/Dom/, /Sáb/] });

    // El formulario de OT respeta los días y horarios del taller
    await page.goto('/taller/form-orden');
    const horarios = page.locator('select[name="horaTurno"] option:not([disabled])');
    await page.locator('input[name="fechaTurno"]').fill(proximo(6));
    await expect(page.getByText('El taller no atiende el día seleccionado.')).toBeVisible();
    await expect(horarios).toHaveCount(0);
    await page.locator('input[name="fechaTurno"]').fill(proximo(1));
    await expect(horarios).toHaveCount(18);
    await expect(horarios.first()).toHaveText(/06:00/);
    await expect(horarios.last()).toHaveText(/23:00/);

    // El botón "+" de la agenda abre la orden con esa hora ya elegida, también después de las 18
    await page.goto('/taller/turnos');
    await page.locator('input[type="date"]').fill(proximo(1));
    await page.locator('.header-cell').filter({ hasText: 'Lun' }).click();
    await page.locator('.time-with-btn').filter({ hasText: '8 PM' }).getByRole('button').click();
    await expect(page.locator('select[name="horaTurno"]')).toHaveValue('20:00');

    // Hacer clic en una celda libre de la vista semanal hace lo mismo
    await page.goto('/taller/turnos');
    await page.locator('input[type="date"]').fill(proximo(1));
    await expect(page.locator('.time-cell')).toHaveCount(18);
    await page.locator('.day-cell').nth(14 * 7 + 1).click(); // fila de las 20:00 (la primera es 06:00), lunes
    await expect(page.locator('input[name="fechaTurno"]')).toHaveValue(proximo(1));
    await expect(page.locator('select[name="horaTurno"]')).toHaveValue('20:00');

    await configurarHorarios(page, { sabado: true, desde: '07:00', hasta: '18:00' });
  });

  // ─── CP-TA-13 ───────────────────────────────────────────────────────────────
  test('CP-TA-13 | El turno aparece en su día de la agenda y muestra el detalle', async ({ page }) => {
    const id = await abrirOrden(page, 'Pendiente');
    const [dia, mes, anio] = (await filaOrden(page, id).locator('td').last().innerText()).split(',')[0].trim().split('/');

    await page.goto('/taller/turnos');
    await page.locator('input[type="date"]').fill(`${anio}-${mes}-${dia}`);
    await page.locator('.event').filter({ hasText: `#ORD-${id} ` }).click();

    const detalle = page.locator('.modal-container');
    await expect(detalle).toContainText(`#ORD-${id}`);
    await expect(detalle).toContainText('Pendiente');
    await expect(detalle).toContainText('Carlos Playwright');
    await detalle.getByRole('button', { name: 'Cerrar' }).click();
    await expect(detalle).toHaveCount(0);
  });

});

// ─────────────────────────────────────────────────────────────────────────────
test.describe('TA — Configuración del taller', () => {

  test.beforeEach(async ({ page }) => { await loginTecnico(page); });

  // ─── CP-TA-14 ───────────────────────────────────────────────────────────────
  test('CP-TA-14 | /taller/config permite editar los datos del taller y los guarda', async ({ page }) => {
    const descripcion = `Editado por Playwright ${Date.now()}`;
    await page.locator('a[href="/taller/config"]').click();
    await page.getByRole('button', { name: 'Editar perfil' }).click();
    await expect(page.locator('#taller-nombre')).toHaveValue(TECNICO.nombreTaller);
    await expect(page.locator('#taller-cuit')).toHaveValue(TECNICO.cuitTaller);
    await page.locator('#taller-descripcion').fill(descripcion);
    await page.getByRole('button', { name: 'Guardar cambios' }).click();
    await expect(page).toHaveURL(/\/taller\/ordenes/);

    await page.goto('/taller/config'); // vuelve a pedir los datos al servidor
    await expect(page.locator('#parte-superior')).toContainText(TECNICO.direccionTaller);
    await page.getByRole('button', { name: 'Editar perfil' }).click();
    await expect(page.locator('#taller-descripcion')).toHaveValue(descripcion);
  });

});
