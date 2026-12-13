using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Security.Cryptography;
using Microsoft.Xrm.Sdk;
using Microsoft.Xrm.Sdk.Query;

namespace Sanic.DistriBac.Spike
{
    /// <summary>
    /// Custom API sanic_dbac_s1_Conciliar (spike C-01). Unica via de efectos (D-07, D-29 de definicion.md):
    ///  1. Calcula la huella SHA-256 de cada evidencia cuya imagen ya llego (lectura de la imagen COMPLETA con
    ///     InitializeFileBlocksDownload/DownloadBlock, no la miniatura: prueba A-01).
    ///  2. Por asignacion, recorre los eventos pendientes o recuperables en orden (secuencia local, fecha del dispositivo).
    ///     Un evento no se aplica hasta que el anterior este resuelto.
    ///  3. Si faltan fotos y vencio el plazo: "Para revision: foto faltante". Si no vencio: espera.
    ///  4. Un evento posterior a uno en revision queda "Para revision: depende de un evento en revision".
    ///  5. Valido: deriva la etapa destino y "en etapa desde" en la asignacion.
    /// Corre con el contexto del invocador (en el diseno, la cuenta de servicio). Nunca traza valores de negocio.
    /// </summary>
    public sealed class Conciliar : IPlugin
    {
        private const string P = "sanic_dbac_s1_";
        private const int Base = 159460000;
        private const int HPendiente = Base, HValidado = Base + 1, HRevision = Base + 2;
        private const int EConciliada = Base + 1;
        public const string MotivoFotoFaltante = "foto faltante";
        public const string MotivoDepende = "depende de un evento en revision";

        public void Execute(IServiceProvider serviceProvider)
        {
            var context = (IPluginExecutionContext)serviceProvider.GetService(typeof(IPluginExecutionContext));
            var tracing = (ITracingService)serviceProvider.GetService(typeof(ITracingService));
            var factory = (IOrganizationServiceFactory)serviceProvider.GetService(typeof(IOrganizationServiceFactory));
            var svc = factory.CreateOrganizationService(context.UserId);
            var reloj = Stopwatch.StartNew();

            int presupuestoSeg = Entero(context, "PresupuestoSegundos", 90);
            int plazoMin = Entero(context, "PlazoMinutos", 120);
            var ahora = DateTime.UtcNow;

            int asignaciones = 0, eventos = 0, validados = 0, revision = 0, esperando = 0, huellas = 0;
            long bytesLeidos = 0;
            bool cortado = false;

            try
            {
                var candidatos = Candidatos(svc);
                var porAsignacion = candidatos
                    .Where(h => h.GetAttributeValue<EntityReference>(P + "hi_asignacionid") != null)
                    .GroupBy(h => h.GetAttributeValue<EntityReference>(P + "hi_asignacionid").Id);

                foreach (var grupo in porAsignacion)
                {
                    if (reloj.Elapsed.TotalSeconds >= presupuestoSeg) { cortado = true; break; }
                    asignaciones++;
                    var asignacion = svc.Retrieve(P + "asignacion", grupo.Key,
                        new ColumnSet(P + "as_etapacodigo", P + "as_tipocodigo"));
                    string etapa = asignacion.GetAttributeValue<string>(P + "as_etapacodigo");
                    string tipo = asignacion.GetAttributeValue<string>(P + "as_tipocodigo");
                    bool bloqueado = false;

                    var orden = grupo
                        .OrderBy(h => h.GetAttributeValue<int?>(P + "hi_secuencia") ?? int.MaxValue)
                        .ThenBy(h => h.GetAttributeValue<DateTime?>(P + "hi_fechadispositivo") ?? DateTime.MaxValue);

                    foreach (var h in orden)
                    {
                        eventos++;
                        var hid = h.Id;
                        int declaradas = h.GetAttributeValue<int?>(P + "hi_evidencias") ?? 0;
                        DateTime sync = h.GetAttributeValue<DateTime?>(P + "hi_fechasync") ?? h.GetAttributeValue<DateTime>("createdon");

                        int presentes = 0;
                        foreach (var ev in Evidencias(svc, hid))
                        {
                            bool tieneImagen = ev.GetAttributeValue<Guid?>(P + "ev_imagenid").HasValue;
                            if (!tieneImagen) continue;
                            presentes++;
                            if (!string.IsNullOrEmpty(ev.GetAttributeValue<string>(P + "ev_huella"))) continue;
                            var datos = DescargarCompleta(svc, ev.ToEntityReference(), P + "ev_imagen");
                            bytesLeidos += datos.Length;
                            string huella;
                            using (var sha = SHA256.Create())
                                huella = BitConverter.ToString(sha.ComputeHash(datos)).Replace("-", "").ToLowerInvariant();
                            var upd = new Entity(P + "evidencia", ev.Id);
                            upd[P + "ev_huella"] = huella;
                            upd[P + "ev_bytes"] = datos.Length;
                            upd[P + "ev_estado"] = new OptionSetValue(EConciliada);
                            svc.Update(upd);
                            huellas++;
                        }

                        if (bloqueado)
                        {
                            Marcar(svc, h, HRevision, MotivoDepende);
                            revision++;
                            continue;
                        }

                        if (presentes < declaradas)
                        {
                            if ((ahora - sync).TotalMinutes >= plazoMin)
                            {
                                Marcar(svc, h, HRevision, MotivoFotoFaltante);
                                revision++;
                                bloqueado = true;
                                continue;
                            }
                            esperando++;
                            break; // espera las fotos; los eventos posteriores tambien esperan
                        }

                        string origen = h.GetAttributeValue<string>(P + "hi_origencodigo");
                        string accion = h.GetAttributeValue<string>(P + "hi_accioncodigo");
                        if (!string.Equals(origen, etapa, StringComparison.Ordinal))
                        {
                            Marcar(svc, h, HRevision, MotivoDepende);
                            revision++;
                            bloqueado = true;
                            continue;
                        }
                        var ad = AccionDisponible(svc, tipo, etapa, accion);
                        if (ad == null)
                        {
                            Marcar(svc, h, HRevision, "accion fuera de etapa");
                            revision++;
                            bloqueado = true;
                            continue;
                        }
                        int minimo = ad.GetAttributeValue<int?>(P + "ad_minfotos") ?? 0;
                        if (presentes < minimo)
                        {
                            Marcar(svc, h, HRevision, "fotos insuficientes");
                            revision++;
                            bloqueado = true;
                            continue;
                        }

                        // Efectos: una sola funcion, una sola via.
                        string destino = ad.GetAttributeValue<string>(P + "ad_destinocodigo");
                        var a = new Entity(P + "asignacion", grupo.Key);
                        a[P + "as_etapacodigo"] = destino;
                        a[P + "as_enetapadesde"] = ahora;
                        svc.Update(a);
                        etapa = destino;
                        var hv = new Entity(P + "historial", hid);
                        hv[P + "hi_estado"] = new OptionSetValue(HValidado);
                        hv[P + "hi_motivo"] = null;
                        hv[P + "hi_fechasync"] = sync;
                        svc.Update(hv);
                        validados++;
                    }
                }
            }
            catch (InvalidPluginExecutionException) { throw; }
            catch (Exception ex)
            {
                tracing.Trace("Conciliar: error inesperado de tipo {0}", ex.GetType().Name);
                throw new InvalidPluginExecutionException("Conciliar fallo de forma inesperada. Avise a TI.");
            }

            context.OutputParameters["Asignaciones"] = asignaciones;
            context.OutputParameters["Eventos"] = eventos;
            context.OutputParameters["Validados"] = validados;
            context.OutputParameters["Revision"] = revision;
            context.OutputParameters["Esperando"] = esperando;
            context.OutputParameters["Huellas"] = huellas;
            context.OutputParameters["BytesLeidos"] = (int)Math.Min(bytesLeidos, int.MaxValue);
            context.OutputParameters["Milisegundos"] = (int)reloj.ElapsedMilliseconds;
            context.OutputParameters["Cortado"] = cortado;
            tracing.Trace("Conciliar: asignaciones={0} eventos={1} validados={2} revision={3} esperando={4} huellas={5} ms={6}",
                asignaciones, eventos, validados, revision, esperando, huellas, reloj.ElapsedMilliseconds);
        }

        private static int Entero(IPluginExecutionContext c, string nombre, int defecto)
        {
            if (c.InputParameters.Contains(nombre) && c.InputParameters[nombre] is int) return (int)c.InputParameters[nombre];
            return defecto;
        }

        private static List<Entity> Candidatos(IOrganizationService svc)
        {
            var q = new QueryExpression(P + "historial")
            {
                ColumnSet = new ColumnSet(P + "hi_asignacionid", P + "hi_secuencia", P + "hi_fechadispositivo", P + "hi_evidencias",
                    P + "hi_fechasync", P + "hi_origencodigo", P + "hi_accioncodigo", P + "hi_estado", P + "hi_motivo", "createdon"),
                PageInfo = new PagingInfo { Count = 5000, PageNumber = 1 }
            };
            var f = new FilterExpression(LogicalOperator.Or);
            f.AddCondition(P + "hi_estado", ConditionOperator.Equal, HPendiente);
            var rec = new FilterExpression(LogicalOperator.And);
            rec.AddCondition(P + "hi_estado", ConditionOperator.Equal, HRevision);
            rec.AddCondition(P + "hi_motivo", ConditionOperator.In, MotivoFotoFaltante, MotivoDepende);
            f.AddFilter(rec);
            q.Criteria.AddFilter(f);
            q.AddOrder(P + "hi_asignacionid", OrderType.Ascending);
            return svc.RetrieveMultiple(q).Entities.ToList();
        }

        private static IEnumerable<Entity> Evidencias(IOrganizationService svc, Guid historial)
        {
            var q = new QueryExpression(P + "evidencia")
            {
                ColumnSet = new ColumnSet(P + "ev_imagenid", P + "ev_huella", P + "ev_estado")
            };
            q.Criteria.AddCondition(P + "ev_historialid", ConditionOperator.Equal, historial);
            return svc.RetrieveMultiple(q).Entities;
        }

        private static Entity AccionDisponible(IOrganizationService svc, string tipo, string etapa, string accion)
        {
            var q = new QueryExpression(P + "acciondisp")
            {
                ColumnSet = new ColumnSet(P + "ad_destinocodigo", P + "ad_minfotos"),
                TopCount = 1
            };
            q.Criteria.AddCondition(P + "ad_tipocodigo", ConditionOperator.Equal, tipo ?? "");
            q.Criteria.AddCondition(P + "ad_etapacodigo", ConditionOperator.Equal, etapa ?? "");
            q.Criteria.AddCondition(P + "ad_accioncodigo", ConditionOperator.Equal, accion ?? "");
            return svc.RetrieveMultiple(q).Entities.FirstOrDefault();
        }

        /// <summary>Idempotente: si el evento ya tiene ese estado y motivo, no escribe.</summary>
        private static void Marcar(IOrganizationService svc, Entity actual, int estado, string motivo)
        {
            var e = actual.GetAttributeValue<OptionSetValue>(P + "hi_estado");
            if (e != null && e.Value == estado && actual.GetAttributeValue<string>(P + "hi_motivo") == motivo) return;
            var h = new Entity(P + "historial", actual.Id);
            h[P + "hi_estado"] = new OptionSetValue(estado);
            h[P + "hi_motivo"] = motivo;
            svc.Update(h);
        }

        /// <summary>Imagen COMPLETA por bloques (InitializeFileBlocksDownload + DownloadBlock). Por la Web API sin ?size=full vendria la miniatura.</summary>
        private static byte[] DescargarCompleta(IOrganizationService svc, EntityReference registro, string columna)
        {
            var ini = new OrganizationRequest("InitializeFileBlocksDownload");
            ini["Target"] = registro;
            ini["FileAttributeName"] = columna;
            var r = svc.Execute(ini);
            string token = (string)r["FileContinuationToken"];
            long total = Convert.ToInt64(r["FileSizeInBytes"]);
            bool trozos = !r.Results.Contains("IsChunkingSupported") || (bool)r["IsChunkingSupported"];
            long bloque = trozos ? 4L * 1024 * 1024 : total;
            var salida = new List<byte>((int)Math.Min(total, int.MaxValue));
            for (long off = 0; off < total; off += bloque)
            {
                var d = new OrganizationRequest("DownloadBlock");
                d["FileContinuationToken"] = token;
                d["Offset"] = off;
                d["BlockLength"] = Math.Min(bloque, total - off);
                var resp = svc.Execute(d);
                salida.AddRange((byte[])resp["Data"]);
            }
            return salida.ToArray();
        }
    }
}
