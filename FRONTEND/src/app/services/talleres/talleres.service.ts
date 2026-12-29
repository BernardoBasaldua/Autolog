import { computed, Injectable, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { RegistroTecnicoTaller, Taller } from '../../models/talleres/taller.model';
import { Observable, of, pipe } from 'rxjs';
import { map, switchMap, tap } from 'rxjs/operators';
import { AdministradorTecnicoModel, ClienteModel, UsuarioModel } from '../../models/usuarios/usuario.model';
import { Vehiculo } from '../../models/vehiculo/vehiculo.model';

@Injectable({
  providedIn: 'root'
})
export class TalleresService {
  private apiTalleresUrl = 'http://127.0.0.1:8000/api/talleres/';
  private apiTecnicos = 'http://127.0.0.1:8000/api/tecnicos/registrar-establecimiento/';
  
  readonly listaTalleres = signal<Taller[]>([]);
  readonly tallerActual = signal<Taller | null>(null);
  readonly clientesTaller = signal<ClienteModel[]>([]);
  readonly vehiculosTaller = signal<Vehiculo[]>([]);
  taller = this.tallerActual();
  readonly tallerId = computed(() => this.tallerActual()?.id);

  constructor(private http: HttpClient) {}

  //CREA DESDE LA API ADMINTEC UN TECNICO Y UN TALLER  Y LOS ASOCIA
  crearEstablecimiento(usuario:UsuarioModel, taller:Taller): Observable<AdministradorTecnicoModel> {

    const establecimiento: RegistroTecnicoTaller = {
      usuario : usuario,
      taller : taller
    };
    return this.http.post<AdministradorTecnicoModel>(this.apiTecnicos, establecimiento);
  }

  // Trae los talleres del backend y los guarda en el signal
  getTalleres(): Observable<Taller[]> {
    const url = this.apiTalleresUrl;
    return this.http.get<Taller[]>(url).pipe(
      tap((talleres) => {
        this.listaTalleres.set(talleres);
      })
    );
  }

  // detalle de un taller por id
  getTallerById(id: number): Observable<Taller> {
    const url = `${this.apiTalleresUrl}${id}/`;
    return this.http.get<Taller>(url).pipe(
      tap((taller) => this.tallerActual.set(taller))
    );
  }

  updateTaller(taller: Taller): Observable<Taller>{
    const tallerActual = this.tallerActual();

    if(!tallerActual || !tallerActual.id){
      throw new Error('No se puede actualizar un taller sin id');
    }
    const idTaller = tallerActual.id;
    const url = `${this.apiTalleresUrl}${idTaller}/`;
    return this.http.patch<Taller>(url,taller).pipe(
      tap((tallerActualizado)=> this.tallerActual.set(tallerActualizado))
    );
  }

  deleteTaller(): Observable<void>{
    const tallerActual = this.tallerActual();

    if(!tallerActual || !tallerActual.id){
      throw new Error('No se puede eliminar un taller sin id');
    }
    const idTaller = tallerActual.id;
    const url = `${this.apiTalleresUrl}${idTaller}/`;
    return this.http.delete<void>(url);
  }
  // Al recargar o entrar por URL el taller todavía no está en memoria: se lo pide al backend
  private idDelTaller(): Observable<number> {
    const id = this.tallerId();
    return id ? of(id) : this.http.get<{ taller_id: number }>('http://127.0.0.1:8000/api/tecnicos/me/').pipe(
      map(me => me.taller_id)
    );
  }

  //DEVUELVE LOS CLIENTES QUE TIENEN ASOCIADA UNA ORDEN AL TALLER
  getClientesDeTaller() {
    return this.idDelTaller().pipe(
      switchMap(id => this.http.get<ClienteModel[]>(`${this.apiTalleresUrl}${id}/clientes/`)),
      tap(clientes => this.clientesTaller.set(clientes))
    );
  }
  //DEVUELVE LOS VEHICULOS QUE TIENEN ASOCIADA UNA ORDEN AL TALLER
  getVehiculosDeTaller() {
    return this.idDelTaller().pipe(
      switchMap(id => this.http.get<Vehiculo[]>(`${this.apiTalleresUrl}${id}/vehiculos/`)),
      tap(vehiculos => this.vehiculosTaller.set(vehiculos))
    );
  }
  // talleres.service.ts
  getVehiculosAutorizadosTec(): Observable<Vehiculo[]> {
    return this.http.get<Vehiculo[]>('http://127.0.0.1:8000/api/tecnicos/vehiculos-autorizados/');
  }
  getClienteById(id: number) {
    return this.http.get<any>(`http://127.0.0.1:8000/api/clientes/${id}`);
  }
    getVehiculoById(id: number): Observable<Vehiculo> {
    return this.http.get<Vehiculo>(`http://127.0.0.1:8000/vehiculo/${id}/`);
  }

}
