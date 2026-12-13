using System;
using System.Collections.Generic;
using Microsoft.Xrm.Sdk;
using Microsoft.Xrm.Sdk.Query;

namespace Sanic.DistriBac.Plugins
{
    /// <summary>
    /// Fase 1: validacion en el servidor de un evento de accion al CREARLO (sin conexion o en linea). El servidor manda; la app solo anticipa.
    ///   Caso A (reasignacion): la asignacion ya no pertenece al usuario que ejecuto la accion.
    ///   Caso B (requisito incumplido): falta el GPS o el comentario obligatorios, o la app declara menos fotos (nfotos) que las
    ///          obligatorias de la accion.
    /// Dataverse NO permite subir columnas Image no primarias durante el Create: las fotos llegan en Update(s) posteriores. Por eso el
    /// evento nace Pendiente si todavia espera fotos y <see cref="CompletarFotos"/> lo resuelve cuando llegan.
    /// Modo "rechazar" (por defecto): lanza excepcion (el reproductor offline revierte el registro local y escribe un Sync Error).
    /// Modo "marcar": acepta el registro con estado Rechazado y el motivo (patron de cobranza-movil).
    /// Registro: PreOperation sincrono, Create de sanic_dbac_tbl_evento. Configuracion no segura: "modo=rechazar;fotos=1".
    /// </summary>
    public sealed class ValidarEvento : PluginBase
    {
        public ValidarEvento() : base() { }
        public ValidarEvento(string noSegura, string segura) : base(noSegura) { }

        protected override string Nombre { get { return "ValidarEvento"; } }

        protected override void Ejecutar(LocalContext local)
        {
            local.ExigirRegistro(Esquema.Evento, Esquema.EtapaPreOperation, Esquema.Create);
            var target = local.ObtenerTarget();
            bool esperaFotos;
            string motivo = Evaluar(local, target, out esperaFotos);
            if (motivo != null)
            {
                local.Trace("evento no valido: {0}", motivo);
                if (local.Config.Rechazar) throw local.Error(motivo);
                target[Esquema.EventoEstado] = new OptionSetValue(Esquema.EstadoRechazado);
                target[Esquema.EventoMotivo] = motivo;
            }
            else
            {
                target[Esquema.EventoEstado] = new OptionSetValue(esperaFotos ? Esquema.EstadoPendiente : Esquema.EstadoAceptado);
                target[Esquema.EventoMotivo] = null;
            }
            target[Esquema.EventoFechaServidor] = DateTime.UtcNow;
        }

        internal static string Evaluar(LocalContext local, Entity target, out bool esperaFotos)
        {
            esperaFotos = false;
            var asigRef = target.GetAttributeValue<EntityReference>(Esquema.EventoAsignacion);
            var accionRef = target.GetAttributeValue<EntityReference>(Esquema.EventoAccion);
            if (asigRef == null || accionRef == null) return "El evento debe indicar la asignacion y la accion.";

            var asig = local.Sistema.Retrieve(Esquema.Asignacion, asigRef.Id,
                new ColumnSet("ownerid", Esquema.AsignacionTipoCodigo, Esquema.AsignacionAbierta));
            var duenio = asig.GetAttributeValue<EntityReference>("ownerid");
            if (duenio == null || duenio.Id != local.Context.InitiatingUserId)
                return "La tarjeta ya no esta asignada a usted: fue reasignada por el supervisor. La accion no se registro.";
            if (!asig.GetAttributeValue<bool>(Esquema.AsignacionAbierta)) return "La asignacion ya esta cerrada.";

            var accion = local.Sistema.Retrieve(Esquema.Accion, accionRef.Id, new ColumnSet(Esquema.AccionCodigo, Esquema.AccionTipoCodigo));
            var codigo = accion.GetAttributeValue<string>(Esquema.AccionCodigo);
            if (!string.Equals(accion.GetAttributeValue<string>(Esquema.AccionTipoCodigo),
                               asig.GetAttributeValue<string>(Esquema.AsignacionTipoCodigo), StringComparison.Ordinal))
                return "La accion no corresponde al tipo de la asignacion.";
            target[Esquema.EventoAccionCodigo] = codigo;

            var faltan = new List<string>();
            int fotosObligatorias = 0;
            foreach (var rq in Requisitos.Obligatorios(local, codigo))
            {
                var slot = (rq.GetAttributeValue<string>(Esquema.RequisitoSlot) ?? "").Trim().ToLowerInvariant();
                if (slot.StartsWith("foto")) { fotosObligatorias++; continue; }
                if (!Requisitos.CumpleNoFoto(target, slot)) faltan.Add(rq.GetAttributeValue<string>(Esquema.RequisitoNombre) ?? slot);
            }
            if (faltan.Count > 0) return "Falta lo obligatorio de la accion: " + string.Join("; ", faltan) + ".";

            if (local.Config.ValidarFotos && fotosObligatorias > 0)
            {
                int declaradas = target.GetAttributeValue<int?>(Esquema.EventoNFotos) ?? Requisitos.ContarFotos(target);
                if (declaradas < fotosObligatorias)
                    return "Falta lo obligatorio de la accion: la accion exige " + fotosObligatorias + " foto(s) y el evento trae " + declaradas + ".";
                esperaFotos = Requisitos.ContarFotos(target) < fotosObligatorias;
            }
            return null;
        }
    }

    internal static class Requisitos
    {
        public static IEnumerable<Entity> Obligatorios(LocalContext local, string codigoAccion)
        {
            var q = new QueryExpression(Esquema.Requisito) { ColumnSet = new ColumnSet(Esquema.RequisitoSlot, Esquema.RequisitoNombre) };
            q.Criteria.AddCondition(Esquema.RequisitoAccionCodigo, ConditionOperator.Equal, codigoAccion);
            q.Criteria.AddCondition(Esquema.RequisitoObligatorio, ConditionOperator.Equal, true);
            return local.Sistema.RetrieveMultiple(q).Entities;
        }

        public static bool CumpleNoFoto(Entity target, string slot)
        {
            switch (slot)
            {
                case "gps": return TieneValor(target, Esquema.EventoLatitud) && TieneValor(target, Esquema.EventoLongitud);
                case "comentario": return TieneValor(target, Esquema.EventoComentario);
                default: return true;
            }
        }

        public static int ContarFotos(Entity e)
        {
            int n = 0;
            foreach (var c in new[] { Esquema.EventoFoto1, Esquema.EventoFoto2, Esquema.EventoFoto3 }) if (TieneValor(e, c)) n++;
            return n;
        }

        public static bool TieneValor(Entity e, string columna)
        {
            if (!e.Attributes.Contains(columna)) return false;
            var v = e[columna];
            if (v == null) return false;
            var s = v as string;
            if (s != null) return s.Trim().Length > 0;
            var b = v as byte[];
            if (b != null) return b.Length > 0;
            return true;
        }
    }
}
