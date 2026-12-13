using System;
using Microsoft.Xrm.Sdk;
using Microsoft.Xrm.Sdk.Query;

namespace Sanic.DistriBac.Plugins
{
    /// <summary>
    /// Fase 2: cuando llegan fotos a un evento Pendiente (Update de foto1/foto2/foto3), vuelve a evaluar las fotos obligatorias de la accion.
    ///   - Estan todas las obligatorias -> Aceptado y la asignacion avanza (<see cref="AplicarEvento.Mover"/>).
    ///   - Ya llegaron todas las declaradas (nfotos) y igual falta una obligatoria -> Rechazado con motivo (no se lanza excepcion: el
    ///     registro ya existe en el servidor y revertir solo la foto lo dejaria Pendiente para siempre).
    ///   - Faltan fotos declaradas -> sigue Pendiente (esperando).
    /// Registro: PostOperation sincrono, Update de sanic_dbac_tbl_evento, filtro de atributos foto1,foto2,foto3.
    /// </summary>
    public sealed class CompletarFotos : PluginBase
    {
        public CompletarFotos() : base() { }
        public CompletarFotos(string noSegura, string segura) : base(noSegura) { }

        protected override string Nombre { get { return "CompletarFotos"; } }

        protected override void Ejecutar(LocalContext local)
        {
            local.ExigirRegistro(Esquema.Evento, Esquema.EtapaPostOperation, Esquema.Update);
            var id = local.ObtenerTarget().Id;
            var ev = local.Sistema.Retrieve(Esquema.Evento, id, new ColumnSet(Esquema.EventoEstado, Esquema.EventoAccionCodigo, Esquema.EventoNFotos,
                Esquema.EventoFoto1, Esquema.EventoFoto2, Esquema.EventoFoto3));
            var estado = ev.GetAttributeValue<OptionSetValue>(Esquema.EventoEstado);
            if (estado == null || estado.Value != Esquema.EstadoPendiente) return;

            var codigo = ev.GetAttributeValue<string>(Esquema.EventoAccionCodigo);
            var faltan = new System.Collections.Generic.List<string>();
            foreach (var rq in Requisitos.Obligatorios(local, codigo))
            {
                var slot = (rq.GetAttributeValue<string>(Esquema.RequisitoSlot) ?? "").Trim().ToLowerInvariant();
                string col = slot == "foto1" ? Esquema.EventoFoto1 : slot == "foto2" ? Esquema.EventoFoto2 : slot == "foto3" ? Esquema.EventoFoto3 : null;
                if (col != null && !Requisitos.TieneValor(ev, col)) faltan.Add(rq.GetAttributeValue<string>(Esquema.RequisitoNombre) ?? slot);
            }
            var cambio = new Entity(Esquema.Evento, id);
            if (faltan.Count == 0)
            {
                cambio[Esquema.EventoEstado] = new OptionSetValue(Esquema.EstadoAceptado);
                cambio[Esquema.EventoFechaServidor] = DateTime.UtcNow;
                local.Sistema.Update(cambio);
                AplicarEvento.Mover(local, id);
                return;
            }
            int declaradas = ev.GetAttributeValue<int?>(Esquema.EventoNFotos) ?? 0;
            if (Requisitos.ContarFotos(ev) >= declaradas)
            {
                cambio[Esquema.EventoEstado] = new OptionSetValue(Esquema.EstadoRechazado);
                cambio[Esquema.EventoMotivo] = "Falta lo obligatorio de la accion: " + string.Join("; ", faltan) + ".";
                cambio[Esquema.EventoFechaServidor] = DateTime.UtcNow;
                local.Sistema.Update(cambio);
            }
        }
    }
}
