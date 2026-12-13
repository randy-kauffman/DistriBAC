using System;
using Microsoft.Xrm.Sdk;
using Microsoft.Xrm.Sdk.Query;

namespace Sanic.DistriBac.Plugins
{
    /// <summary>
    /// Si el evento quedo Aceptado, mueve la asignacion a la etapa destino de la accion (y la cierra si la etapa es terminal).
    /// Registro: PostOperation sincrono, Create de sanic_dbac_tbl_evento.
    /// </summary>
    public sealed class AplicarEvento : PluginBase
    {
        public AplicarEvento() : base() { }
        public AplicarEvento(string noSegura, string segura) : base(noSegura) { }

        protected override string Nombre { get { return "AplicarEvento"; } }

        protected override void Ejecutar(LocalContext local)
        {
            local.ExigirRegistro(Esquema.Evento, Esquema.EtapaPostOperation, Esquema.Create);
            Mover(local, local.ObtenerTarget().Id);
        }

        internal static void Mover(LocalContext local, Guid eventoId)
        {
            var ev = local.Sistema.Retrieve(Esquema.Evento, eventoId,
                new ColumnSet(Esquema.EventoEstado, Esquema.EventoAsignacion, Esquema.EventoAccion));
            var estado = ev.GetAttributeValue<OptionSetValue>(Esquema.EventoEstado);
            if (estado == null || estado.Value != Esquema.EstadoAceptado) { local.Trace("evento no aceptado: no se mueve la asignacion"); return; }
            var accion = local.Sistema.Retrieve(Esquema.Accion, ev.GetAttributeValue<EntityReference>(Esquema.EventoAccion).Id,
                new ColumnSet(Esquema.AccionEtapaDestino));
            var destino = accion.GetAttributeValue<EntityReference>(Esquema.AccionEtapaDestino);
            if (destino == null) return;
            var etapa = local.Sistema.Retrieve(Esquema.Etapa, destino.Id, new ColumnSet(Esquema.EtapaCodigo, Esquema.EtapaTerminal));
            var cambio = new Entity(Esquema.Asignacion, ev.GetAttributeValue<EntityReference>(Esquema.EventoAsignacion).Id);
            cambio[Esquema.AsignacionEtapa] = new EntityReference(Esquema.Etapa, destino.Id);
            cambio[Esquema.AsignacionEtapaCodigo] = etapa.GetAttributeValue<string>(Esquema.EtapaCodigo);
            cambio[Esquema.AsignacionAbierta] = !etapa.GetAttributeValue<bool>(Esquema.EtapaTerminal);
            local.Sistema.Update(cambio);
        }
    }
}
