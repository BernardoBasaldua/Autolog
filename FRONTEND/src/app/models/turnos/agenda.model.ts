export type DiaSemana =
  'lunes' | 'martes' | 'miercoles' | 'jueves' | 'viernes' | 'sabado' | 'domingo';

export interface Agenda extends Record<DiaSemana, boolean> {
  id: number;
  taller: number;
  horario_desde: string; // "HH:mm:ss"
  horario_hasta: string; // "HH:mm:ss", hora del último turno
  turnos_maximos_por_hora: number;
}
