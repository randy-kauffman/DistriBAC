using System;
using System.Linq;
using Microsoft.Crm.Sdk.Messages;
using Microsoft.Xrm.Sdk;
using Microsoft.Xrm.Sdk.Query;

namespace Sanic.Dbac.SpikeAsg
{
    /// <summary>
    /// Sonda del spike S-ASG. Registrada (PreOperation, sincrona) sobre Assign y Update(ownerid) de las tablas
    /// sanic_dbac_s2_item, _padre e _hijo. En cada invocacion escribe una fila en sanic_dbac_s2_log con el mensaje,
    /// la etapa, la profundidad y el contexto padre, para saber QUE mensaje dispara un cambio de propietario.
    /// Ademas, en la primera invocacion sobre un item con modo:
    ///   arrastrar         -> AssignRequest del padre y de los items hermanos (mismo padre) al nuevo propietario (E-13)
    ///   arrastrar_update  -> lo mismo con Update de ownerid
    ///   fallar            -> arrastra y despues lanza: todo tiene que revertirse (una sola transaccion)
    /// Nunca traza valores de negocio. Codigo descartable.
    /// </summary>
    public sealed class Sonda : IPlugin
    {
        private const string P = "sanic_dbac_s2_";
        private const string Hecho = "s2_hecho";

        public void Execute(IServiceProvider serviceProvider)
        {
            var ctx = (IPluginExecutionContext)serviceProvider.GetService(typeof(IPluginExecutionContext));
            var factory = (IOrganizationServiceFactory)serviceProvider.GetService(typeof(IOrganizationServiceFactory));
            var svc = factory.CreateOrganizationService(ctx.UserId);

            Guid id;
            EntityReference nuevo = null;
            string atributos = "";
            if (ctx.MessageName == "Assign")
            {
                var t = (EntityReference)ctx.InputParameters["Target"];
                id = t.Id;
                nuevo = ctx.InputParameters.Contains("Assignee") ? (EntityReference)ctx.InputParameters["Assignee"] : null;
            }
            else
            {
                var t = (Entity)ctx.InputParameters["Target"];
                id = t.Id;
                nuevo = t.GetAttributeValue<EntityReference>("ownerid");
                atributos = string.Join(",", t.Attributes.Keys.OrderBy(k => k));
            }

            var padre = ctx.ParentContext;
            var log = new Entity(P + "log");
            log[P + "nombre"] = ctx.MessageName + " " + ctx.PrimaryEntityName + " d" + ctx.Depth;
            log[P + "mensaje"] = ctx.MessageName;
            log[P + "entidad"] = ctx.PrimaryEntityName;
            log[P + "etapa"] = ctx.Stage;
            log[P + "profundidad"] = ctx.Depth;
            log[P + "padremensaje"] = padre == null ? "" : padre.MessageName;
            log[P + "padreentidad"] = padre == null ? "" : padre.PrimaryEntityName;
            log[P + "registro"] = id.ToString();
            log[P + "nuevopropietario"] = nuevo == null ? "" : nuevo.Id.ToString();
            log[P + "iniciador"] = ctx.InitiatingUserId.ToString();
            log[P + "atributos"] = atributos.Length > 500 ? atributos.Substring(0, 500) : atributos;
            svc.Create(log);

            if (ctx.PrimaryEntityName != P + "item" || nuevo == null) return;
            if (YaHecho(ctx)) return;
            ctx.SharedVariables[Hecho] = true;

            var item = svc.Retrieve(P + "item", id, new ColumnSet(P + "modo", P + "padreid"));
            string modo = item.GetAttributeValue<string>(P + "modo") ?? "";
            if (modo == "") return;
            var padreRef = item.GetAttributeValue<EntityReference>(P + "padreid");
            bool porUpdate = modo == "arrastrar_update";

            if (padreRef != null)
            {
                var q = new QueryExpression(P + "item") { ColumnSet = new ColumnSet("ownerid") };
                q.Criteria.AddCondition(P + "padreid", ConditionOperator.Equal, padreRef.Id);
                q.Criteria.AddCondition(P + "itemid", ConditionOperator.NotEqual, id);
                foreach (var h in svc.RetrieveMultiple(q).Entities)
                {
                    if (h.GetAttributeValue<EntityReference>("ownerid").Id == nuevo.Id) continue;
                    CambiarPropietario(svc, h.ToEntityReference(), nuevo, porUpdate);
                }
                CambiarPropietario(svc, padreRef, nuevo, porUpdate);
            }

            if (modo == "fallar") throw new InvalidPluginExecutionException("S2-FALLA: reversion de prueba");
        }

        private static bool YaHecho(IExecutionContext c)
        {
            for (var x = c; x != null; x = (x as IPluginExecutionContext)?.ParentContext)
                if (x.SharedVariables.Contains(Hecho)) return true;
            return false;
        }

        private static void CambiarPropietario(IOrganizationService svc, EntityReference registro, EntityReference nuevo, bool porUpdate)
        {
            if (porUpdate)
            {
                var e = new Entity(registro.LogicalName, registro.Id);
                e["ownerid"] = nuevo;
                svc.Update(e);
            }
            else
            {
                svc.Execute(new AssignRequest { Target = registro, Assignee = nuevo });
            }
        }
    }
}
