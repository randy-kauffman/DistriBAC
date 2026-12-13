import { chromium } from 'playwright';
const estado = `${process.env.HOME}/.local/share/distribac-poc/user11-sesion.json`;
const b = await chromium.launch({ headless: true });
const ctx = await b.newContext({ storageState: estado });
const p = await ctx.newPage();
await p.goto('https://org36e60d9d.crm.dynamics.com/api/data/v9.2/WhoAmI', { waitUntil: 'load', timeout: 60000 });
const host = new URL(p.url()).host;
let quien = null;
if (host.startsWith('org36e60d9d')) {
  const id = JSON.parse(await p.innerText('body')).UserId;
  const r = await p.request.get(`https://org36e60d9d.crm.dynamics.com/api/data/v9.2/systemusers(${id})?$select=domainname`);
  quien = (await r.json()).domainname?.split('@')[0];
}
console.log(JSON.stringify({ host, usuario: quien }));
await b.close();
