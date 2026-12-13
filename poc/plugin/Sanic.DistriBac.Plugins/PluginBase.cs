using System;
using Microsoft.Xrm.Sdk;

namespace Sanic.DistriBac.Plugins
{
    /// <summary>
    /// Base comun. Reglas de seguridad: nunca se traza ni se pone en un mensaje el VALOR de una columna (solo nombres e ids);
    /// de una excepcion inesperada solo se traza su tipo.
    /// </summary>
    public abstract class PluginBase : IPlugin
    {
        protected abstract string Nombre { get; }

        protected abstract void Ejecutar(LocalContext local);

        private readonly string configuracion;

        protected PluginBase() : this(null) { }

        protected PluginBase(string configuracion)
        {
            this.configuracion = configuracion;
        }

        public void Execute(IServiceProvider serviceProvider)
        {
            if (serviceProvider == null) throw new ArgumentNullException("serviceProvider");
            var context = (IPluginExecutionContext)serviceProvider.GetService(typeof(IPluginExecutionContext));
            var tracing = (ITracingService)serviceProvider.GetService(typeof(ITracingService));
            var factory = (IOrganizationServiceFactory)serviceProvider.GetService(typeof(IOrganizationServiceFactory));
            var local = new LocalContext(Nombre, context, tracing, factory, ConfiguracionPaso.Leer(configuracion));
            try
            {
                local.Trace("inicio. mensaje={0} entidad={1} etapa={2} profundidad={3} modo={4} fotos={5}",
                    context.MessageName, context.PrimaryEntityName, context.Stage, context.Depth,
                    local.Config.Rechazar ? "rechazar" : "marcar", local.Config.ValidarFotos ? 1 : 0);
                Ejecutar(local);
            }
            catch (InvalidPluginExecutionException)
            {
                throw;
            }
            catch (Exception ex)
            {
                local.Trace("error inesperado de tipo {0}", ex.GetType().Name);
                throw new InvalidPluginExecutionException("Ocurrio un error inesperado al validar el evento. Avise al administrador.");
            }
        }
    }

    /// <summary>Configuracion no segura del paso: "modo=rechazar|marcar;fotos=1|0". Cambia sin recompilar (herramientas/configurar_plugin.py).</summary>
    public sealed class ConfiguracionPaso
    {
        public bool Rechazar = true;      // true: lanza excepcion (el servidor rechaza). false: acepta el registro marcado como Rechazado.
        public bool ValidarFotos = true;  // false: no exige las fotos en el Create (por si la sincronizacion las sube en un paso aparte).

        public static ConfiguracionPaso Leer(string texto)
        {
            var c = new ConfiguracionPaso();
            if (string.IsNullOrWhiteSpace(texto)) return c;
            foreach (var parte in texto.Split(new[] { ';', ',' }, StringSplitOptions.RemoveEmptyEntries))
            {
                var kv = parte.Split('=');
                if (kv.Length != 2) continue;
                var k = kv[0].Trim().ToLowerInvariant();
                var v = kv[1].Trim().ToLowerInvariant();
                if (k == "modo") c.Rechazar = v != "marcar";
                else if (k == "fotos") c.ValidarFotos = v != "0" && v != "no" && v != "false";
            }
            return c;
        }
    }

    public sealed class LocalContext
    {
        private readonly string nombre;
        private readonly ITracingService tracing;
        private readonly IOrganizationServiceFactory factory;
        private IOrganizationService servicioSistema;

        public LocalContext(string nombre, IPluginExecutionContext context, ITracingService tracing,
            IOrganizationServiceFactory factory, ConfiguracionPaso config)
        {
            this.nombre = nombre;
            Context = context;
            this.tracing = tracing;
            this.factory = factory;
            Config = config;
        }

        public IPluginExecutionContext Context { get; private set; }
        public ConfiguracionPaso Config { get; private set; }

        /// <summary>Servicio del SISTEMA: hace falta para leer la asignacion aunque ya no sea del usuario (el rol solo lee lo propio) y la configuracion.</summary>
        public IOrganizationService Sistema
        {
            get
            {
                if (servicioSistema == null) servicioSistema = factory.CreateOrganizationService(null);
                return servicioSistema;
            }
        }

        public void Trace(string formato, params object[] args)
        {
            if (tracing != null) tracing.Trace(nombre + ": " + formato, args);
        }

        public InvalidPluginExecutionException Error(string mensaje)
        {
            return new InvalidPluginExecutionException(mensaje);
        }

        public Entity ObtenerTarget()
        {
            var inputs = Context.InputParameters;
            if (inputs != null && inputs.Contains("Target"))
            {
                var t = inputs["Target"] as Entity;
                if (t != null) return t;
            }
            throw new InvalidPluginExecutionException(nombre + ": el contexto no trae un Target.");
        }

        public void ExigirRegistro(string entidad, int etapa, string mensaje)
        {
            if (!string.Equals(Context.PrimaryEntityName, entidad, StringComparison.Ordinal)
                || Context.Stage != etapa
                || !string.Equals(Context.MessageName, mensaje, StringComparison.Ordinal))
            {
                throw new InvalidPluginExecutionException(nombre + ": registro incorrecto del paso. Se espera " + mensaje
                    + " sobre " + entidad + " en la etapa " + etapa + ".");
            }
        }
    }
}
