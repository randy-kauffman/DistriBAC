namespace Sanic.DistriBac.Plugins
{
    /// <summary>Nombres logicos de tablas y columnas que usan los plugins (un solo lugar).</summary>
    public static class Esquema
    {
        public const int EtapaPreOperation = 20;
        public const int EtapaPostOperation = 40;
        public const string Create = "Create";
        public const string Update = "Update";

        public const string Evento = "sanic_dbac_tbl_evento";
        public const string EventoAsignacion = "sanic_dbac_ev_asignacionid";
        public const string EventoAccion = "sanic_dbac_ev_accionid";
        public const string EventoLatitud = "sanic_dbac_ev_latitud";
        public const string EventoLongitud = "sanic_dbac_ev_longitud";
        public const string EventoComentario = "sanic_dbac_ev_comentario";
        public const string EventoNFotos = "sanic_dbac_ev_nfotos";
        public const string EventoFoto1 = "sanic_dbac_ev_foto1";
        public const string EventoFoto2 = "sanic_dbac_ev_foto2";
        public const string EventoFoto3 = "sanic_dbac_ev_foto3";
        public const string EventoEstado = "sanic_dbac_ev_estadovalidacion";
        public const string EventoMotivo = "sanic_dbac_ev_motivorechazo";
        public const string EventoFechaServidor = "sanic_dbac_ev_fechaservidor";
        public const string EventoAccionCodigo = "sanic_dbac_ev_accioncodigo";

        public const int EstadoPendiente = 159460000;
        public const int EstadoAceptado = 159460001;
        public const int EstadoRechazado = 159460002;

        public const string Asignacion = "sanic_dbac_tbl_asignacion";
        public const string AsignacionTipoCodigo = "sanic_dbac_as_tipocodigo";
        public const string AsignacionEtapa = "sanic_dbac_as_etapaid";
        public const string AsignacionEtapaCodigo = "sanic_dbac_as_etapacodigo";
        public const string AsignacionAbierta = "sanic_dbac_as_abierta";

        public const string Accion = "sanic_dbac_tbl_accion";
        public const string AccionCodigo = "sanic_dbac_ac_codigo";
        public const string AccionTipoCodigo = "sanic_dbac_ac_tipocodigo";
        public const string AccionEtapaDestino = "sanic_dbac_ac_etapadestinoid";

        public const string Etapa = "sanic_dbac_tbl_etapa";
        public const string EtapaCodigo = "sanic_dbac_et_codigo";
        public const string EtapaTerminal = "sanic_dbac_et_terminal";

        public const string Requisito = "sanic_dbac_tbl_requisito";
        public const string RequisitoAccionCodigo = "sanic_dbac_rq_accioncodigo";
        public const string RequisitoSlot = "sanic_dbac_rq_slot";
        public const string RequisitoObligatorio = "sanic_dbac_rq_obligatorio";
        public const string RequisitoNombre = "sanic_dbac_rq_nombre";
    }
}
