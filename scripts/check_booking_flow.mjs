/**
 * The whole booking in a real browser (GAPS.md G-04, G-05, G-14).
 *
 *   node scripts/check_booking_flow.mjs --group flow|phone|empty|all
 *
 * Starts scripts/serve_booking_check.py itself (free port, empty SQLite file in
 * a new temp folder, payment stand-in and captured email living only in that
 * script), drives installed Google Chrome through Playwright at 1440x900 and
 * 375x812, stops the server and removes the temp folder. Exits non-zero on any
 * failed step, any console error, any page error or any 4xx/5xx answer.
 * Talks to nothing but 127.0.0.1. Runs from any working folder.
 */
import fs from 'node:fs/promises';
import {existsSync, readdirSync} from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {spawn} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const python = 'C:/Users/Dan/dan_file/white-rabbit/.venv/Scripts/python.exe';
const out = path.join(root, '.runs/2026-12-01-run/evidence');
const shots = path.join(out, 'shots/booking-flow');
await fs.mkdir(shots, {recursive: true});

const flagAt = process.argv.indexOf('--group');
const group = flagAt > -1 ? process.argv[flagAt + 1] : 'all';
const GROUPS = {flow: checkFlow};
const chosen = group === 'all' ? Object.keys(GROUPS) : [group];
if (!chosen.every(name => GROUPS[name])) {
  console.error(`Unknown group "${group}". Groups: ${Object.keys(GROUPS).join(', ')}, all`);
  process.exit(2);
}

let pw;
try { pw = await import('playwright'); } catch {
  const cache = path.join(process.env.LOCALAPPDATA, 'npm-cache/_npx');
  const found = readdirSync(cache).map(x => path.join(cache, x, 'node_modules/playwright/index.mjs')).find(existsSync);
  assert.ok(found, 'Playwright not found (no npm install is allowed; it is looked up as scripts/check_video_journey.mjs does)');
  pw = await import(pathToFileURL(found));
}

const VIEWS = [{width: 1440, height: 900}, {width: 375, height: 812}];
const report = {group, date: new Date().toISOString(), browser: 'Installed Google Chrome, headless', results: [], errors: [], pass: false};
const log = line => { console.log(line); };

// ---------- the local server -------------------------------------------------
async function startServer(extra = []) {
  const dbDir = await fs.mkdtemp(path.join(os.tmpdir(), 'booking-check-'));
  const child = spawn(python, [path.join(root, 'scripts/serve_booking_check.py'), '--db-dir', dbDir, ...extra],
    {cwd: root, stdio: ['ignore', 'pipe', 'pipe'], env: {...process.env, PYTHONIOENCODING: 'utf-8', FLASK_ENV: 'development'}});
  let serverLog = '';
  const ready = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('Server did not start in 60 s:\n' + serverLog.slice(-3000))), 60000);
    const read = chunk => {
      serverLog += chunk.toString();
      const line = serverLog.split(/\r?\n/).find(l => l.startsWith('READY '));
      if (line) { clearTimeout(timer); resolve(JSON.parse(line.slice(6))); }
    };
    child.stdout.on('data', read);
    child.stderr.on('data', chunk => { serverLog += chunk.toString(); });
    child.on('exit', code => { clearTimeout(timer); reject(new Error(`Server exited with ${code}:\n` + serverLog.slice(-3000))); });
  });
  for (let i = 0; i < 100; i++) {
    try { if ((await fetch(ready.base + '/health')).ok) break; } catch { /* not listening yet */ }
    await new Promise(r => setTimeout(r, 150));
  }
  const stop = async () => {
    child.removeAllListeners('exit');
    child.kill();
    await new Promise(r => setTimeout(r, 400));
    for (let i = 0; i < 10; i++) {
      try { await fs.rm(dbDir, {recursive: true, force: true}); break; } catch { await new Promise(r => setTimeout(r, 300)); }
    }
  };
  return {...ready, dbDir, stop};
}

// ---------- the browser --------------------------------------------------------
async function openPage(browser, viewport, base, errors) {
  const context = await browser.newContext({viewport});
  const page = await context.newPage();
  page.on('pageerror', e => errors.push(`page error ${e.message}`));
  page.on('console', m => { if (m.type() === 'error') errors.push(`console error ${m.text()} (${page.url()})`); });
  page.on('response', r => { if (r.status() >= 400) errors.push(`HTTP ${r.status()} ${r.url()}`); });
  page.on('request', r => {
    const host = new URL(r.url()).hostname;
    if (!['127.0.0.1', 'localhost'].includes(host) && !r.url().startsWith('data:')) {
      errors.push(`outside request ${r.url()}`);
    }
  });
  // Nothing leaves this computer: any request to another host is refused.
  await context.route(url => !['127.0.0.1', 'localhost'].includes(new URL(url).hostname), route => route.abort());
  return {context, page};
}

async function noindex(page) {
  const robots = await page.locator('meta[name="robots"]').getAttribute('content');
  assert.match(robots || '', /noindex/, `${page.url()} must carry noindex`);
}

const isoDay = offset => {
  const d = new Date(); d.setDate(d.getDate() + offset);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};
const longDay = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', {day: '2-digit', month: 'long', year: 'numeric'});

// ---------- group: flow --------------------------------------------------------
async function checkFlow(browser) {
  for (const viewport of VIEWS) {
    const size = `${viewport.width}x${viewport.height}`;
    const server = await startServer();
    const errors = [];
    const steps = [];
    try {
      const pkg = server.packages.find(p => p.active && p.price > 0);
      assert.ok(pkg, 'the catalogue has a priced, active package');
      const {context, page} = await openPage(browser, viewport, server.base, errors);

      // 1. The packages page, then the package page.
      await page.goto(server.base + '/packages', {waitUntil: 'load'});
      assert.match(await page.locator('main, #page-content').first().innerText(), new RegExp(pkg.name, "i"));
      await page.locator(`a[href="/packages/${pkg.id}"]`).first().click();
      await page.waitForURL(`**/packages/${pkg.id}`);
      await page.screenshot({path: path.join(shots, `${size}-1-package.png`), fullPage: true});
      steps.push('package');

      // 2. Book this session -> the payment stand-in -> back as a paid order.
      await page.getByRole('link', {name: /Book this session/}).first().click();
      await page.waitForURL('**/__stand-in/checkout/**');
      assert.match(await page.locator('[data-amount]').innerText(), new RegExp(`${pkg.name}: EUR ${pkg.price.toFixed(2)}`));
      await page.screenshot({path: path.join(shots, `${size}-2-pay-stand-in.png`), fullPage: true});
      await page.locator('#stand-in-pay').click();
      await page.waitForURL('**/payment/waiver/**');
      steps.push('pay (stand-in)');

      // 3. The waiver.
      await noindex(page);
      assert.match(await page.locator('.workflow-shell').innerText(), new RegExp(`€${pkg.price.toFixed(2)}`));
      const waiverForm = page.locator('form:has([name="legal_name_typed"])');
      await waiverForm.locator('[name="legal_name_typed"]').fill('Flow Check Rider');
      await waiverForm.locator('[name="email"]').fill('rider@booking-check.test');
      await waiverForm.locator('[name="agree_to_terms"]').check();
      assert.equal(await waiverForm.locator('[name="may_post"]').isChecked(), false, 'posting box starts unticked');
      await page.screenshot({path: path.join(shots, `${size}-3-waiver.png`), fullPage: true});
      await waiverForm.locator('[type="submit"], button').last().click();
      await page.waitForURL('**/payment/book-time/**');
      steps.push('waiver');

      // 4. The date page.
      await noindex(page);
      const first = isoDay(12), second = isoDay(13);
      await page.locator('[name="first_choice"]').fill(first);
      await page.locator('[name="second_choice"]').fill(second);
      await page.locator('[name="riders"]').fill('3');
      await page.getByLabel('Comfortable on blue and red runs').check();
      await page.locator('[name="phone"]').fill('+359 000 000 000');
      await page.locator('[name="notes"]').fill('Two of us ride switch.');
      await page.screenshot({path: path.join(shots, `${size}-4-date.png`), fullPage: true});
      await page.getByRole('button', {name: /Ask for this day/}).click();
      await page.waitForURL('**/payment/complete/**');
      steps.push('date');

      // 5. The confirmation page: what was bought, the amount, the days, the line.
      await noindex(page);
      const receipt = await page.locator('.workflow-shell').innerText();
      assert.match(receipt, new RegExp(pkg.name, "i"));
      assert.match(receipt, new RegExp(`€${pkg.price.toFixed(2)}`));
      assert.ok(receipt.includes(longDay(first)) && receipt.includes(longDay(second)), `days asked for are shown: ${receipt}`);
      assert.match(receipt, /We will confirm your day by email\. Nothing is fixed until we do\./);
      assert.doesNotMatch(receipt, /confirmed/i);
      await page.screenshot({path: path.join(shots, `${size}-5-confirmation.png`), fullPage: true});
      steps.push('confirmation');
      await context.close();

      // 6. What was stored, and the two captured emails.
      const booking = await (await fetch(server.base + '/__stand-in/booking/1')).json();
      assert.equal(booking.status, 'date_requested');
      assert.equal(booking.amount_cents, Math.round(pkg.price * 100));
      assert.equal(booking.currency, 'eur');
      assert.equal(booking.paid, true);
      assert.equal(booking.first_choice, first);
      assert.equal(booking.second_choice, second);
      assert.equal(booking.riders, 3);
      assert.equal(booking.riding, 'Comfortable on blue and red runs');
      assert.equal(booking.may_post, false);
      assert.ok(booking.guest_email_sent_at && booking.staff_email_sent_at, 'both emails stored as sent');
      const outbox = await (await fetch(server.base + '/__stand-in/outbox')).json();
      assert.deepEqual(outbox.map(m => m.subject).sort(), ['New booking: ' + pkg.name, 'Your booking with Momentum Clips'].sort());

      // 7. The admin: the booking shows as date requested with the right amount.
      const staff = await openPage(browser, viewport, server.base, errors);
      await staff.page.goto(server.base + '/auth/login', {waitUntil: 'load'});
      const loginForm = staff.page.locator('form:has([name="password"])');
      await loginForm.locator('[name="email"]').fill(server.staff_email);
      await loginForm.locator('[name="password"]').fill(server.staff_password);
      await loginForm.getByRole('button', {name: /Sign in/}).click();
      await staff.page.waitForURL(u => !u.pathname.startsWith('/auth/login'));
      await staff.page.goto(server.base + '/admin/bookings', {waitUntil: 'load'});
      const row = staff.page.locator('tr', {hasText: `MC-1 · ${pkg.name}`});
      assert.equal(await row.count(), 1, 'booking 1 is listed in the admin');
      const rowText = await row.innerText();
      assert.match(rowText, /date requested/);
      assert.match(rowText, new RegExp(`€${pkg.price.toFixed(2)}`));
      await staff.page.screenshot({path: path.join(shots, `${size}-6-admin-list.png`), fullPage: true});
      await row.getByRole('link').first().click();
      await staff.page.waitForURL('**/admin/bookings/1');
      const detail = await staff.page.locator('body').innerText();
      assert.match(detail, new RegExp(`€${pkg.price.toFixed(2)} · date requested · Payment verified`));
      await staff.page.screenshot({path: path.join(shots, `${size}-7-admin-booking.png`), fullPage: true});
      await staff.context.close();
      steps.push('admin');

      assert.deepEqual(errors, [], 'no console error, page error, failed answer or outside request');
      const line = `PASS flow ${size}: package -> pay (stand-in) -> waiver -> date -> confirmation; booking 1 in admin as date requested, EUR ${pkg.price.toFixed(2)}; ${errors.length} console errors`;
      log(line);
      log(`  booking: status=${booking.status}, first_choice=${booking.first_choice}, second_choice=${booking.second_choice}, riders=${booking.riders}, riding=${booking.riding}, may_post=${booking.may_post}, guest_email_sent_at=${booking.guest_email_sent_at}, staff_email_sent_at=${booking.staff_email_sent_at}`);
      log(`  emails captured, none sent: ${outbox.map(m => `"${m.subject}" to ${m.to.join(', ')}`).join('; ')}`);
      report.results.push({group: 'flow', size, pass: true, steps, booking, outbox, line});
    } catch (error) {
      const line = `FAIL flow ${size} after [${steps.join(' -> ')}]: ${error.message}`;
      log(line);
      if (errors.length) log('  errors: ' + errors.join(' | '));
      report.results.push({group: 'flow', size, pass: false, steps, error: error.message, errors});
    } finally {
      await server.stop();
    }
  }
}

// ---------- run ------------------------------------------------------------------
const browser = await pw.chromium.launch({channel: 'chrome', headless: true});
try {
  for (const name of chosen) await GROUPS[name](browser);
} catch (error) {
  report.errors.push(error.stack || String(error));
  console.error(error);
} finally {
  await browser.close();
}
report.pass = report.errors.length === 0 && report.results.length > 0 && report.results.every(r => r.pass);
await fs.writeFile(path.join(out, `booking-flow-${group}.json`), JSON.stringify(report, null, 2));
log(`${report.pass ? 'PASS' : 'FAIL'} ${group}: ${report.results.filter(r => r.pass).length}/${report.results.length} checks passed; screenshots in ${shots}`);
process.exit(report.pass ? 0 : 1);
