// Techo de la Custom API sin PCF: user11 llama sanic_dbac_s6_Eco por la Web API con su sesion del navegador.
import { chromium } from 'playwright';
import { createHash } from 'node:crypto';
import { writeFileSync } from 'node:fs';
const estado = `${process.env.HOME}/.local/share/distribac-poc/user11-sesion.json`;
const org = 'https://org36e60d9d.crm.dynamics.com';
const b = await chromium.launch({ headless: true });
const ctx = await b.newContext({ storageState: estado });
const p = await ctx.newPage();
await p.goto(`${org}/api/data/v9.2/WhoAmI`, { waitUntil: 'load', timeout: 60000 });
const MB = 1024 * 1024;
const tamanos = [100 * 1024, 1 * MB, 2 * MB, 5 * MB, 10 * MB, 20 * MB, 30 * MB, 50 * MB, 80 * MB];
const res = [];
for (const n of tamanos) {
  const datos = Buffer.alloc(n);
  for (let i = 0; i < n; i++) datos[i] = 32 + (i * 7919 % 95);
  const b64 = datos.toString('base64');
  const t0 = Date.now();
  let fila;
  try {
    const r = await p.request.post(`${org}/api/data/v9.2/sanic_dbac_s6_Eco`, {
      data: { contenido: b64 }, headers: { 'Content-Type': 'application/json' }, timeout: 180000 });
    const txt = await r.text();
    let j = {}; try { j = JSON.parse(txt); } catch {}
    fila = { bytes: n, status: r.status(), ms: Date.now() - t0,
      eco: j.bytes, hashOk: j.sha256 === createHash('sha256').update(datos).digest('hex'),
      error: r.ok() ? undefined : (j.error?.message ?? txt).slice(0, 200) };
  } catch (e) { fila = { bytes: n, ms: Date.now() - t0, excepcion: String(e).slice(0, 200) }; }
  console.log(JSON.stringify(fila)); res.push(fila);
  if (!fila.status || fila.status >= 400) break;
}
writeFileSync(`resultados-servidor-${new Date().toISOString().replace(/[:.]/g, '')}.json`, JSON.stringify(res, null, 1));
await b.close();
