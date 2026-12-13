// S-A06: mide como user11, en la pagina publicada, la lectura, el camino A (fetch), el camino B (Power Fx) y las descargas.
import { chromium } from 'playwright';
import { writeFileSync, mkdirSync, chmodSync } from 'node:fs';
const SES = `${process.env.HOME}/.local/share/distribac-poc/user11-sesion.json`;
const TMP = '/tmp/claude-1000/s/910152252574/scratchpad/s-a06'; mkdirSync(TMP, { recursive: true });
const MB = 1024 * 1024;
const TAM = (process.argv[2] ?? '0.1,1,2,5,10,20,30').split(',').map(Number);
const b = await chromium.launch({ headless: true });
const ctx = await b.newContext({ storageState: SES, viewport: { width: 1400, height: 900 }, acceptDownloads: true });
const p = await ctx.newPage();
await p.goto('https://org36e60d9d.crm.dynamics.com/main.aspx?appid=a4b8857c-0ef7-f111-a2ce-000d3a5afe7a', { waitUntil: 'load', timeout: 90000 });
let f = null;
for (let i = 0; i < 60 && !f; i++) { await p.waitForTimeout(2000); for (const x of p.frames()) { try { if (await x.locator('[data-s6="estado"]').count()) { f = x; break; } } catch {} } }
if (!f) { console.log('PCF no encontrado'); await p.screenshot({ path: 'medir-error.png' }); process.exit(1); }
const est = async () => JSON.parse(await f.locator('[data-s6="estado"]').innerText());
const espera = async (cond, ms) => { const t = Date.now(); while (Date.now() - t < ms) { const e = await est(); if (cond(e)) return e; await p.waitForTimeout(250); } return await est(); };
const etiquetaB = () => f.getByText(/^(ok bytes=|error ms=|enviando)/).first();
const res = [];
for (const mb of TAM) {
  const n = Math.round(mb * MB);
  const ruta = `${TMP}/carga-${mb}mb.csv`;
  const linea = 'cedula,nombre,telefono,direccion\n'; const fila = '001-010190-0000A,NOMBRE APELLIDO PRUEBA,88888888,DE LA ROTONDA 2C AL SUR 1C ABAJO\n';
  writeFileSync(ruta, (linea + fila.repeat(Math.ceil(n / fila.length))).slice(0, n));
  const r = { mb, bytes: n };
  // lectura
  await f.locator('[data-s6="archivo"]').setInputFiles(ruta);
  let e = await espera(x => x.leido === true && x.bytes === n || x.errorLectura, 120000);
  Object.assign(r, { leido: e.leido, msLectura: e.msLectura, errorLectura: e.errorLectura });
  if (!e.leido) { res.push(r); console.log(JSON.stringify(r)); break; }
  // camino A
  await f.locator('[data-s6="enviarA"]').click();
  e = await espera(x => ['ok', 'error', 'excepcion'].includes(x.a), 240000);
  Object.assign(r, { A: e.a, aStatus: e.aStatus, aMs: e.aMs, aBytes: e.aBytes, aError: e.aError });
  if (e.a === 'ok') {
    const d = p.waitForEvent('download', { timeout: 20000 }).catch(() => null);
    await f.locator('[data-s6="descargarA"]').click();
    const dl = await d; r.descargaA = dl ? dl.suggestedFilename() : 'sin evento';
  }
  // camino B
  const antes = await etiquetaB().innerText().catch(() => '');
  const dB = p.waitForEvent('download', { timeout: 240000 }).catch(() => null);
  await f.getByText('Enviar por camino B').click();
  let tB = '';
  const t0 = Date.now();
  while (Date.now() - t0 < 240000) {
    tB = await etiquetaB().innerText().catch(() => '');
    if (tB && tB !== antes && !tB.startsWith('enviando')) break;
    await p.waitForTimeout(300);
  }
  r.B = tB.slice(0, 250);
  if (tB.startsWith('ok')) { const dl = await Promise.race([dB, p.waitForTimeout(15000).then(() => null)]); r.descargaB = dl ? dl.suggestedFilename() : 'sin evento'; }
  res.push(r); console.log(JSON.stringify(r));
}
writeFileSync(`resultados-pagina-${new Date().toISOString().replace(/[:.]/g, '')}.json`, JSON.stringify(res, null, 1));
await p.screenshot({ path: 'medir-final.png' });
await ctx.storageState({ path: SES }); chmodSync(SES, 0o600);
await b.close();
