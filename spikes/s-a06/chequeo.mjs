import { chromium } from 'playwright';
const estado = `${process.env.HOME}/.local/share/distribac-poc/user11-sesion.json`;
const base = 'https://org36e60d9d.crm.dynamics.com/api/data/v9.2';
const b = await chromium.launch({ headless: true });
const ctx = await b.newContext({ storageState: estado });
const p = await ctx.newPage();
await p.goto(`${base}/WhoAmI`, { waitUntil: 'load', timeout: 60000 });
const id = JSON.parse(await p.innerText('body')).UserId;
const get = async u => { const r = await p.request.get(base + u); return { s: r.status(), j: r.ok() ? await r.json() : (await r.text()).slice(0, 300) }; };
const roles = await get(`/systemusers(${id})/systemuserroles_association?$select=name`);
const org = await get(`/organizations?$select=iscustomcontrolsincanvasappsenabled`);
console.log(JSON.stringify({
  roles: roles.s === 200 ? roles.j.value.map(r => r.name) : roles,
  org: org.s === 200 ? org.j.value[0] : org,
}, null, 1));
await b.close();
