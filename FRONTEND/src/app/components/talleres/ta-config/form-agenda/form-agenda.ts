import { Component, OnInit, inject, output } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { Agenda, DiaSemana } from '../../../../models/turnos/agenda.model';
import { AgendaService } from '../../../../services/turnos/agenda.service';

/** Días y horarios en que el taller toma turnos (RF-TU-01). */
@Component({
  selector: 'app-form-agenda',
  imports: [FormsModule],
  templateUrl: './form-agenda.html',
  styleUrl: '../ta-config.css',
})
export class FormAgenda implements OnInit {
  private agendaService = inject(AgendaService);

  guardado = output<void>();

  readonly dias: { campo: DiaSemana; nombre: string }[] = [
    { campo: 'lunes', nombre: 'Lunes' },
    { campo: 'martes', nombre: 'Martes' },
    { campo: 'miercoles', nombre: 'Miércoles' },
    { campo: 'jueves', nombre: 'Jueves' },
    { campo: 'viernes', nombre: 'Viernes' },
    { campo: 'sabado', nombre: 'Sábado' },
    { campo: 'domingo', nombre: 'Domingo' },
  ];
  // De 06:00 a 23:00, en punto
  readonly horarios = Array.from({ length: 18 }, (_, i) => `${String(i + 6).padStart(2, '0')}:00`);

  agenda: Agenda | null = null;
  desde = '';
  hasta = '';
  error = '';
  guardando = false;

  ngOnInit(): void {
    this.agendaService.getMiAgenda().subscribe({
      next: (agenda) => {
        this.agenda = agenda;
        this.desde = agenda.horario_desde.slice(0, 5);
        this.hasta = agenda.horario_hasta.slice(0, 5);
      },
      error: () => (this.error = 'No se pudo cargar la agenda del taller. Intentá nuevamente.'),
    });
  }

  guardar(): void {
    const agenda = this.agenda;
    if (!agenda) return;

    if (!this.dias.some((d) => agenda[d.campo])) {
      this.error = 'Elegí al menos un día de atención.';
      return;
    }
    if (this.desde >= this.hasta) {
      this.error = 'El último turno debe ser posterior al primero.';
      return;
    }

    this.error = '';
    this.guardando = true;
    const cambios: Partial<Agenda> = { horario_desde: this.desde, horario_hasta: this.hasta };
    for (const { campo } of this.dias) cambios[campo] = agenda[campo];

    this.agendaService.actualizar(agenda.id, cambios).subscribe({
      next: () => this.guardado.emit(),
      error: () => {
        this.guardando = false;
        this.error = 'No se pudieron guardar los horarios. Intentá nuevamente.';
      },
    });
  }
}
