using System;
using System.Security.Cryptography;
using Microsoft.Xrm.Sdk;

namespace Sanic.Dbac.SpikeA06
{
    /// <summary>
    /// Eco del spike S-A06. Entrada: contenido (base64), bytesrespuesta (int, opcional).
    /// Salida: largotexto (largo del base64 recibido), bytes (decodificados, -1 si no es base64),
    /// sha256 (hex de los bytes), respuesta (base64 de bytesrespuesta bytes de relleno, para medir la descarga).
    /// No guarda nada.
    /// </summary>
    public sealed class Eco : IPlugin
    {
        public void Execute(IServiceProvider proveedor)
        {
            var ctx = (IPluginExecutionContext)proveedor.GetService(typeof(IPluginExecutionContext));
            var traza = (ITracingService)proveedor.GetService(typeof(ITracingService));
            var texto = ctx.InputParameters.Contains("contenido") ? ctx.InputParameters["contenido"] as string : null;
            var pedido = ctx.InputParameters.Contains("bytesrespuesta") && ctx.InputParameters["bytesrespuesta"] is int
                ? (int)ctx.InputParameters["bytesrespuesta"] : 0;

            int bytes = -1;
            string hash = "";
            if (texto != null)
            {
                try
                {
                    var datos = Convert.FromBase64String(texto);
                    bytes = datos.Length;
                    using (var sha = SHA256.Create())
                        hash = BitConverter.ToString(sha.ComputeHash(datos)).Replace("-", "").ToLowerInvariant();
                }
                catch (FormatException) { bytes = -1; }
            }
            traza.Trace("largotexto={0} bytes={1} pedido={2}", texto == null ? -1 : texto.Length, bytes, pedido);

            ctx.OutputParameters["largotexto"] = texto == null ? -1 : texto.Length;
            ctx.OutputParameters["bytes"] = bytes;
            ctx.OutputParameters["sha256"] = hash;
            if (pedido > 0)
            {
                var relleno = new byte[pedido];
                for (int i = 0; i < pedido; i++) relleno[i] = (byte)('a' + (i % 26));
                ctx.OutputParameters["respuesta"] = Convert.ToBase64String(relleno);
            }
            else ctx.OutputParameters["respuesta"] = "";
        }
    }
}
