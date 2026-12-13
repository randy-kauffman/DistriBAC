import { chromium } from 'playwright';
const estado = `${process.env.HOME}/.local/share/distribac-poc/user11-sesion.json`;
const b = await chromium.launch({ headless: true });
const ctx = await b.newContext({ storageState: estado, viewport: { width: 1400, height: 900 } });
const p = await ctx.newPage();
ctx.on('page', np => console.log('popup:', np.url().slice(0, 100)));
await p.goto('https://org36e60d9d.crm.dynamics.com/main.aspx?appid=a4b8857c-0ef7-f111-a2ce-000d3a5afe7a', { waitUntil: 'load', timeout: 90000 });
await p.waitForTimeout(8000);
const sign = p.getByRole('button', { name: 'Sign In' });
if (await sign.count()) {
  const pop = ctx.waitForEvent('page', { timeout: 30000 }).catch(() => null);
  await sign.click();
  const np = await pop;
  if (np) { await np.waitForTimeout(15000); console.log('popup final:', np.isClosed() ? 'cerrado' : np.url().slice(0, 120)); if (!np.isClosed()) await np.screenshot({ path: 'popup.png' }); }
}
let hallado = null;
for (let i = 0; i < 45 && !hallado; i++) {
  await p.waitForTimeout(2000);
  for (const f of p.frames()) { try { if (await f.locator('[data-s6="estado"]').count()) { hallado = f; break; } } catch {} }
}
if (hallado) console.log('PCF en', hallado.url().slice(0, 80), '\n', await hallado.locator('[data-s6="estado"]').innerText());
else console.log('PCF no encontrado');
await p.screenshot({ path: 'explorar.png' });
await ctx.storageState({ path: `${process.env.HOME}/.local/share/distribac-poc/user11-sesion.json` });
await b.close();
