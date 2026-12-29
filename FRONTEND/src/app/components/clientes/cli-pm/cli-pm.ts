import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { forkJoin, of, throwError } from 'rxjs';
import { catchError } from 'rxjs/operators';

import { Taller } from '../../../models/talleres/taller.model';
import { Turno } from '../../../models/turnos/turno.model';
import { Vehiculo } from '../../../models/vehiculo/vehiculo.model';
import { TalleresService } from '../../../services/talleres/talleres.service';
import { TurnoService } from '../../../services/turnos/turno.service';
import { ClienteService } from '../../../services/usuarios/clientes/cliente.service';

@Component({
  selector: 'app-cli-pm',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './cli-pm.html',
  styleUrl: './cli-pm.css'
})
export class CliPm implements OnInit {
  private clienteService = inject(ClienteService);
  private turnoService = inject(TurnoService);
  private talleresService = inject(TalleresService);

  activeTab = signal<'turnos' | 'sugerido'>('turnos');
  cargando = signal(true);
  error = signal(false);

  private vehiculos = signal<Vehiculo[]>([]);
  private talleres = signal<Taller[]>([]);
  private ordenes = signal<Turno[]>([]);

  /** Turnos pendientes que todavía no ocurrieron, del más cercano al más lejano. */
  turnos = computed(() =>
    this.ordenes()
      .filter(o => (o.estado_actual ?? o.estado) === 'pendiente' && new Date(o.fecha_turno) >= new Date())
      .sort((a, b) => a.fecha_turno.localeCompare(b.fecha_turno))
  );

  /** Vehículos propios según su próximo service; los que no tienen estimación van al final. */
  sugeridos = computed(() =>
    [...this.vehiculos()].sort((a, b) =>
      (a.fecha_prox_servicio ?? '9999').localeCompare(b.fecha_prox_servicio ?? '9999'))
  );

  ngOnInit(): void {
    forkJoin({
      cliente: this.clienteService.getMiCliente(),
      // El backend responde 404 cuando el cliente todavía no tiene vehículos u órdenes
      ordenes: this.turnoService.getHistorialTodos().pipe(
        catchError(e => e.status === 404 ? of([] as Turno[]) : throwError(() => e))),
      talleres: this.talleresService.getTalleres(),
    }).subscribe({
      next: ({ cliente, ordenes, talleres }) => {
        this.vehiculos.set(cliente.mis_vehiculos ?? []);
        this.ordenes.set(ordenes);
        this.talleres.set(talleres);
        this.cargando.set(false);
      },
      error: () => {
        this.error.set(true);
        this.cargando.set(false);
      },
    });
  }

  setTab(tab: 'turnos' | 'sugerido') {
    this.activeTab.set(tab);
  }

  vehiculo(id: number): Vehiculo | undefined {
    return this.vehiculos().find(v => v.id === id);
  }

  nombreTaller(id: number): string {
    return this.talleres().find(t => t.id === id)?.nombre ?? '-';
  }
}
