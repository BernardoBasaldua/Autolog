import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map, of, switchMap } from 'rxjs';

import { Agenda, DiaSemana } from '../../models/turnos/agenda.model';
import { AuthService } from '../auth/auth.service';

// En el orden de Date.getDay()
const DIAS_POR_GETDAY: DiaSemana[] =
  ['domingo', 'lunes', 'martes', 'miercoles', 'jueves', 'viernes', 'sabado'];

/** Días y horarios de turnos del taller (RF-TU-01). */
@Injectable({ providedIn: 'root' })
export class AgendaService {
  private http = inject(HttpClient);
  private auth = inject(AuthService);
  private url = 'http://127.0.0.1:8000/api/agendas/';

  /** Agenda del taller que inició sesión. */
  getMiAgenda(): Observable<Agenda> {
    const tallerId = this.auth.getTallerId();
    const taller$ = tallerId
      ? of(tallerId)
      : this.auth.fetchTecnicoMe().pipe(map((me) => me.taller_id as number));

    return taller$.pipe(
      switchMap((id) => this.http.get<Agenda[]>(this.url, { params: { taller: id } })),
      map((agendas) => {
        if (!agendas.length) throw new Error('El taller no tiene agenda');
        return agendas[0];
      })
    );
  }

  actualizar(id: number, cambios: Partial<Agenda>): Observable<Agenda> {
    return this.http.patch<Agenda>(`${this.url}${id}/`, cambios);
  }

  atiende(agenda: Agenda, dia: Date): boolean {
    return agenda[DIAS_POR_GETDAY[dia.getDay()]];
  }

  /** Horas de turno: de la apertura al último turno, inclusive. */
  horas(agenda: Agenda): number[] {
    const desde = parseInt(agenda.horario_desde, 10);
    const hasta = parseInt(agenda.horario_hasta, 10);
    return Array.from({ length: hasta - desde + 1 }, (_, i) => desde + i);
  }
}
