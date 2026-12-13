// Abre Chromium con perfil persistente para que el usuario inicie sesión como user11 una sola vez.
import { chromium } from 'playwright';
const perfil = `${process.env.HOME}/.local/share/distribac-poc/navegador-user11`;
const ctx = await chromium.launchPersistentContext(perfil, { headless: false, viewport: null });
const p = ctx.pages()[0] ?? await ctx.newPage();
await p.goto('https://org36e60d9d.crm.dynamics.com/');
await new Promise(r => ctx.on('close', r));
