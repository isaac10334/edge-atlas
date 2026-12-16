import { chromium, expect } from '@playwright/test';
import { readFile } from 'node:fs/promises';

// No server or profile required. Fail closed on requests outside the fixture.
const base = 'http://127.0.0.1:5178';
function dataset(id, count) {
  return { id, name:id, kind:'session', notes:['Synthetic records'], diagnostics:{}, source:'fixture',
    workspaces:[{id:'a',name:'Research'}], windows:[{id:'1',name:'First'}], groups:[{id:'g',name:'Reading'}],
    tabs:Array.from({length:count}, (_,i) => ({id:String(i), title:`Item ${i}`, index:i,
      url:i === 3 ? 'javascript:void(0)' : `https://example.invalid/${i}`, workspaceId:'a', groupId:i%2 ? 'g' : null, windowId:'1'})) };
}
const data = { exportedAt:'2025-01-01T00:00:00Z', datasets:[dataset('Alpha',102),dataset('Beta',4)] };
const browser = await chromium.launch({channel:'msedge',headless:true});
try {
  const page = await browser.newPage({viewport:{width:1440,height:960}, serviceWorkers:'block'});
  const errors = [];
  let indexed = false;
  page.on('pageerror',e => errors.push(e.message));
  await page.route('**/*',route => {
    const url = new URL(route.request().url());
    if (url.origin === base) {
      if (url.pathname === '/') return route.fulfill({path:'dist/index.html'});
      if (/^\/assets\/[\w.-]+\.(js|css)$/.test(url.pathname)) return route.fulfill({path:'dist'+url.pathname});
      if (url.pathname === '/api/data') return route.fulfill(indexed ? {json:data} : {status:503,json:{error:'No index'}});
      if (url.pathname === '/api/reindex') {
        if (indexed) return route.fulfill({status:409,json:{error:'Previous index preserved'}});
        indexed = true;
        return route.fulfill({json:{data,message:'Indexed'}});
      }
    }
    errors.push(url.pathname); return route.abort();
  });
  const button = name => page.getByRole('button',{name,exact:true});
  const rows = page.locator('tbody tr');
  const first = rows.first().locator('[data-field=title]');
  async function download(scope) {
    await button('Export ↓').click();
    if (scope) await page.getByLabel('Include',{exact:true}).selectOption(scope);
    const event = page.waitForEvent('download');
    await button('Download JSON').click();
    return JSON.parse(await readFile(await (await event).path(),'utf8'));
  }
  await page.goto(base);
  await expect(page.getByRole('alert')).toHaveText('No index');
  await button('Re-index Edge').click();
  await expect(rows).toHaveCount(100);
  await expect(rows.nth(3).locator('a')).toHaveCount(0);
  await rows.first().locator('.grip').dragTo(rows.nth(2));
  await expect(first).toHaveText('Item 1');
  const headers = page.locator('th .grip');
  await headers.first().dragTo(headers.nth(1));
  await expect(page.locator('th .sort').first()).toContainText('URL');
  await page.locator('th .sort').filter({hasText:'Title'}).click();
  await expect(first).toHaveText('Item 0');
  const view = await download('view');
  expect(view.rows).toHaveLength(102);
  expect(Object.keys(view.rows[0])).toEqual(['url','title','workspace','group','source']);
  await button('Clear sort: Title ↑ ×').click();
  await rows.first().locator('.grip').press('Alt+ArrowDown');
  await expect(first).toHaveText('Item 2');
  await page.getByLabel('Include Beta').check();
  await page.getByRole('combobox',{name:'Group',exact:true}).selectOption({label:'Reading · Beta (2)'});
  await expect(rows).toHaveCount(2);
  await page.getByRole('searchbox').fill('example.invalid/1');
  await expect(rows).toHaveCount(1);
  await rows.first().locator('input').check();
  expect((await download()).rows.map(r => r.source)).toEqual(['Beta']);
  expect((await download('source')).datasets).toEqual(data.datasets);
  await button('Cards').click();
  await expect(page.locator('article')).toHaveCount(1);
  await button('Re-index Edge').click();
  await expect(page.getByRole('alert')).toContainText('preserved');
  await expect(page.locator('article')).toHaveCount(1);
  await page.reload();
  await expect(page.locator('th .sort').first()).toContainText('URL');
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  expect(errors).toEqual([]);
  console.log('Synthetic Edge UI checks passed');
} finally { await browser.close(); }
