import { IInputs, IOutputs } from "./generated/ManifestTypes";

// Spike S-A06. Todo el estado visible queda tambien en <pre data-s6="estado"> para que Playwright lo lea.
const API = "sanic_dbac_s6_Eco";

export class CargaArchivo implements ComponentFramework.StandardControl<IInputs, IOutputs> {
    private ctx!: ComponentFramework.Context<IInputs>;
    private avisar!: () => void;
    private raiz!: HTMLDivElement;
    private pre!: HTMLPreElement;
    private b64 = "";
    private nombre = "";
    private bytes = 0;
    private resultadoA = "";
    private ultimaDescarga = "";
    private estado: Record<string, unknown> = {};

    public init(context: ComponentFramework.Context<IInputs>, notifyOutputChanged: () => void,
                _state: ComponentFramework.Dictionary, container: HTMLDivElement): void {
        this.ctx = context;
        this.avisar = notifyOutputChanged;
        this.raiz = document.createElement("div");
        this.raiz.style.cssText = "font:12px Segoe UI,sans-serif;display:flex;flex-direction:column;gap:6px";

        const archivo = document.createElement("input");
        archivo.type = "file";
        archivo.accept = ".csv,.xlsx,.txt";
        archivo.setAttribute("data-s6", "archivo");
        archivo.onchange = () => { void this.leer(archivo.files?.[0]); };

        const botonA = this.boton("Enviar por camino A (fetch)", "enviarA", () => { void this.caminoA(); });
        const botonD = this.boton("Descargar respuesta A", "descargarA", () => {
            const r = this.estado.respuestaA as string | undefined;
            if (r) this.descargar(r, "respuesta-a.txt", "A");
        });
        this.pre = document.createElement("pre");
        this.pre.setAttribute("data-s6", "estado");
        this.pre.style.cssText = "white-space:pre-wrap;margin:0;max-height:160px;overflow:auto";

        this.raiz.append(archivo, botonA, botonD, this.pre);
        container.appendChild(this.raiz);
        this.anotar({ listo: true, origen: window.location.origin, urlCliente: this.urlCliente(),
                      enIframe: window.self !== window.top });
    }

    private boton(texto: string, id: string, accion: () => void): HTMLButtonElement {
        const b = document.createElement("button");
        b.textContent = texto;
        b.setAttribute("data-s6", id);
        b.onclick = (e) => { e.preventDefault(); accion(); };
        return b;
    }

    private urlCliente(): string {
        const pagina = (this.ctx as unknown as { page?: { getClientUrl?: () => string } }).page;
        try { return pagina?.getClientUrl?.() ?? window.location.origin; } catch { return window.location.origin; }
    }

    private anotar(cambios: Record<string, unknown>): void {
        this.estado = { ...this.estado, ...cambios };
        const visible = { ...this.estado };
        delete visible.respuestaA;
        this.pre.textContent = JSON.stringify(visible, null, 1);
    }

    private async leer(f?: File): Promise<void> {
        if (!f) return;
        const t0 = performance.now();
        this.anotar({ leyendo: f.name, leido: false, errorLectura: undefined });
        try {
            const buf = new Uint8Array(await f.arrayBuffer());
            let bin = "";
            const PASO = 0x8000;
            for (let i = 0; i < buf.length; i += PASO) bin += String.fromCharCode(...buf.subarray(i, i + PASO));
            this.b64 = btoa(bin);
            this.nombre = f.name;
            this.bytes = buf.length;
            this.anotar({ leido: true, nombre: f.name, bytes: buf.length, largoB64: this.b64.length,
                          msLectura: Math.round(performance.now() - t0) });
            this.avisar();
        } catch (e) {
            this.anotar({ leido: false, errorLectura: String(e).slice(0, 300) });
        }
    }

    private async caminoA(): Promise<void> {
        const url = `${this.urlCliente()}/api/data/v9.2/${API}`;
        const t0 = performance.now();
        this.anotar({ a: "enviando", aUrl: url, aStatus: undefined, aError: undefined, aBytes: undefined });
        try {
            const r = await fetch(url, {
                method: "POST", credentials: "include",
                headers: { "Content-Type": "application/json; charset=utf-8", "OData-Version": "4.0",
                           "OData-MaxVersion": "4.0", Accept: "application/json" },
                body: JSON.stringify({ contenido: this.b64, bytesrespuesta: 2048 }),
            });
            const txt = await r.text();
            let j: Record<string, unknown> = {};
            try { j = JSON.parse(txt) as Record<string, unknown>; } catch { /* no es JSON */ }
            const ms = Math.round(performance.now() - t0);
            if (r.ok) {
                this.anotar({ a: "ok", aStatus: r.status, aMs: ms, aBytes: j.bytes, aSha: j.sha256, respuestaA: j.respuesta });
            } else {
                const err = (j.error as { message?: string } | undefined)?.message ?? txt;
                this.anotar({ a: "error", aStatus: r.status, aMs: ms, aError: String(err).slice(0, 300) });
            }
        } catch (e) {
            this.anotar({ a: "excepcion", aMs: Math.round(performance.now() - t0), aError: String(e).slice(0, 300) });
        }
        this.resultadoA = JSON.stringify({ a: this.estado.a, status: this.estado.aStatus, bytes: this.estado.aBytes, error: this.estado.aError });
        this.avisar();
    }

    private descargar(b64: string, nombre: string, origen: string): void {
        try {
            const bin = atob(b64);
            const buf = new Uint8Array(bin.length);
            for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
            const url = URL.createObjectURL(new Blob([buf], { type: "application/octet-stream" }));
            const a = document.createElement("a");
            a.href = url; a.download = nombre; a.style.display = "none";
            document.body.appendChild(a); a.click(); a.remove();
            setTimeout(() => URL.revokeObjectURL(url), 10000);
            this.anotar({ ["descarga" + origen]: `${buf.length} bytes como ${nombre}` });
        } catch (e) {
            this.anotar({ ["errorDescarga" + origen]: String(e).slice(0, 300) });
        }
    }

    public updateView(context: ComponentFramework.Context<IInputs>): void {
        this.ctx = context;
        const d = context.parameters.descarga?.raw ?? "";
        if (d && d !== this.ultimaDescarga) {
            this.ultimaDescarga = d;
            this.descargar(d, context.parameters.descargaNombre?.raw || "respuesta-b.txt", "B");
        }
    }

    public getOutputs(): IOutputs {
        return { contenido: this.b64, nombre: this.nombre, bytes: this.bytes, resultadoA: this.resultadoA };
    }

    public destroy(): void {
        this.b64 = "";
    }
}
