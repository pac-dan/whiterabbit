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
const GROUPS = {flow: checkFlow, phone: checkPhone, empty: checkEmpty};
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

// ---------- the walk shared by flow and phone ---------------------------------
// From the packages page to the confirmation page. atStep(page, name) runs on
// each page once it is filled in, just before its button is pressed.
async function walkToConfirmation(page, server, pkg, size, steps, atStep) {
  // 1. The packages page, then the package page.
  await page.goto(server.base + '/packages', {waitUntil: 'load'});
  assert.match(await page.locator('main, #page-content').first().innerText(), new RegExp(pkg.name, "i"));
  if (atStep) await atStep(page, 'packages');
  await page.locator(`a[href="/packages/${pkg.id}"]`).first().click();
  await page.waitForURL(`**/packages/${pkg.id}`);
  await page.screenshot({path: path.join(shots, `${size}-1-package.png`), fullPage: true});
  if (atStep) await atStep(page, 'package');
  steps.push('package');

  // 2. Book this session -> the payment stand-in -> back as a paid order.
  await page.getByRole('link', {name: /Book this session/}).first().click();
  await page.waitForURL('**/__stand-in/checkout/**');
  assert.match(await page.locator('[data-amount]').innerText(), new RegExp(`${pkg.name}: deposit .half.: EUR ${(pkg.price/2).toFixed(2)}`));
  await page.screenshot({path: path.join(shots, `${size}-2-pay-stand-in.png`), fullPage: true});
  if (atStep) await atStep(page, 'pay-stand-in');
  await page.locator('#stand-in-pay').click();
  await page.waitForURL('**/payment/waiver/**');
  steps.push('pay (stand-in)');

  // 3. The waiver.
  await noindex(page);
  assert.match(await page.locator('.workflow-shell').innerText(), new RegExp(`€${(pkg.price/2).toFixed(2)}`));
  const waiverForm = page.locator('form:has([name="legal_name_typed"])');
  await waiverForm.locator('[name="legal_name_typed"]').fill('Flow Check Rider');
  await waiverForm.locator('[name="email"]').fill('rider@booking-check.test');
  await waiverForm.locator('[name="agree_to_terms"]').check();
  assert.equal(await waiverForm.locator('[name="may_post"]').isChecked(), false, 'posting box starts unticked');
  await page.screenshot({path: path.join(shots, `${size}-3-waiver.png`), fullPage: true});
  if (atStep) await atStep(page, 'waiver');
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
  if (atStep) await atStep(page, 'date');
  await page.getByRole('button', {name: /Ask for this day/}).click();
  await page.waitForURL('**/payment/complete/**');
  steps.push('date');

  // 5. The confirmation page: what was bought, the amount, the days, the line.
  await noindex(page);
  const receipt = await page.locator('.workflow-shell').innerText();
  assert.match(receipt, new RegExp(pkg.name, "i"));
  assert.match(receipt, new RegExp(`€${(pkg.price/2).toFixed(2)}`));
  assert.ok(receipt.includes(longDay(first)) && receipt.includes(longDay(second)), `days asked for are shown: ${receipt}`);
  assert.match(receipt, /We will confirm your day by email\. Nothing is fixed until we do\./);
  assert.doesNotMatch(receipt, /confirmed/i);
  await page.screenshot({path: path.join(shots, `${size}-5-confirmation.png`), fullPage: true});
  if (atStep) await atStep(page, 'confirmation');
  steps.push('confirmation');
  return {first, second};
}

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
      const {first, second} = await walkToConfirmation(page, server, pkg, size, steps);
      await context.close();

      // 6. What was stored, and the two captured emails.
      const booking = await (await fetch(server.base + '/__stand-in/booking/1')).json();
      assert.equal(booking.status, 'date_requested');
      assert.equal(booking.amount_cents, Math.round(pkg.price * 50));
      assert.equal(booking.currency, 'eur');
      assert.equal(booking.paid, true);
      assert.equal(booking.first_choice, first);
      assert.equal(booking.second_choice, second);
      assert.equal(booking.riders, 3);
      assert.equal(booking.riding, 'Comfortable on blue and red runs');
      assert.equal(booking.may_post, false);
      assert.ok(booking.guest_email_sent_at && booking.staff_email_sent_at, 'both emails stored as sent');
      const outbox = await (await fetch(server.base + '/__stand-in/outbox')).json();
      assert.deepEqual(outbox.map(m => m.subject).sort(), ['New booking: ' + pkg.name, 'Your booking with Momentum Crew'].sort());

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
      assert.match(rowText, new RegExp(`€${(pkg.price/2).toFixed(2)}`));
      await staff.page.screenshot({path: path.join(shots, `${size}-6-admin-list.png`), fullPage: true});
      await row.getByRole('link').first().click();
      await staff.page.waitForURL('**/admin/bookings/1');
      const detail = await staff.page.locator('body').innerText();
      assert.match(detail, new RegExp(`€${(pkg.price/2).toFixed(2)} · date requested · Payment verified`));
      await staff.page.screenshot({path: path.join(shots, `${size}-7-admin-booking.png`), fullPage: true});
      await staff.context.close();
      steps.push('admin');

      assert.deepEqual(errors, [], 'no console error, page error, failed answer or outside request');
      const line = `PASS flow ${size}: package -> pay (stand-in) -> waiver -> date -> confirmation; booking 1 in admin as date requested, deposit EUR ${(pkg.price/2).toFixed(2)}; ${errors.length} console errors`;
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

// ---------- group: phone -------------------------------------------------------
// At 375x812 every step of the booking fits: no sideways scroll, and every
// visible button (buttons, submit inputs and links drawn as buttons) is at
// least 48 px tall.
const BUTTONS = 'button, input[type="submit"], input[type="button"], [role="button"], summary, .exp-button, .exp-book, #stand-in-pay, [class*="btn"]';

async function measureFit(page) {
  return page.evaluate(selector => {
    const doc = document.documentElement;
    window.scrollTo(10000, window.scrollY);
    const scrolledX = window.scrollX;
    window.scrollTo(0, 0);
    const width = doc.clientWidth;
    const wide = [...document.body.querySelectorAll('*')].filter(el => {
      const r = el.getBoundingClientRect();
      const style = getComputedStyle(el);
      // Off the right edge, unless inside its own sideways-scrolling box
      // (a wide table may scroll inside itself without moving the page).
      let box = el.parentElement, ownScroller = false;
      while (box && box !== document.body) {
        if (['auto', 'scroll'].includes(getComputedStyle(box).overflowX)) { ownScroller = true; break; }
        box = box.parentElement;
      }
      return r.width > 0 && r.height > 0 && style.visibility !== 'hidden' && r.right > width + 1 && !ownScroller && !el.closest('[aria-hidden="true"]');
    }).slice(0, 5).map(el => `${el.tagName.toLowerCase()}.${[...el.classList].join('.')} (right edge ${Math.round(el.getBoundingClientRect().right)})`);
    // Text runs too: a bare text node pushed past the edge is clipped, not scrolled.
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node && wide.length < 5; node = walker.nextNode()) {
      const parent = node.parentElement;
      if (!node.textContent.trim() || !parent || parent.closest('[aria-hidden="true"], script, style, noscript')) continue;
      const style = getComputedStyle(parent);
      if (style.visibility === 'hidden' || style.display === 'none') continue;
      let box = parent, ownScroller = false;
      while (box && box !== document.body) {
        if (['auto', 'scroll'].includes(getComputedStyle(box).overflowX)) { ownScroller = true; break; }
        box = box.parentElement;
      }
      if (ownScroller) continue;
      const range = document.createRange(); range.selectNodeContents(node);
      const r = range.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && r.right > width + 1) wide.push(`text "${node.textContent.trim().slice(0, 30)}" (right edge ${Math.round(r.right)})`);
    }
    const buttons = [...document.querySelectorAll(selector)].filter(el => {
      const r = el.getBoundingClientRect();
      const style = getComputedStyle(el);
      return r.width > 0 && r.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
    }).map(el => ({text: (el.innerText || el.value || el.getAttribute('aria-label') || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 40),
                   height: Math.round(el.getBoundingClientRect().height * 10) / 10}));
    return {viewport: window.innerWidth, clientWidth: width, scrollWidth: doc.scrollWidth, scrolledX, wide, buttons};
  }, BUTTONS);
}

async function checkPhone(browser) {
  const viewport = {width: 375, height: 812};
  const size = `${viewport.width}x${viewport.height}`;
  const server = await startServer();
  const errors = [];
  const steps = [];
  const pages = [];
  try {
    const pkg = server.packages.find(p => p.active && p.price > 0);
    assert.ok(pkg, 'the catalogue has a priced, active package');
    const {context, page} = await openPage(browser, viewport, server.base, errors);
    await walkToConfirmation(page, server, pkg, `phone-${size}`, steps, async (current, name) => {
      const fit = await measureFit(current);
      const short = fit.buttons.filter(b => b.height < 48);
      const line = `  ${name.padEnd(13)} scrollWidth ${fit.scrollWidth} / width ${fit.clientWidth}, sideways scroll ${fit.scrolledX}px; ` +
        `${fit.wide.length} elements off the right edge; ${fit.buttons.length} buttons, smallest ${fit.buttons.length ? Math.min(...fit.buttons.map(b => b.height)) : '-'} px` +
        (fit.buttons.length ? ` (${fit.buttons.map(b => `"${b.text}" ${b.height}`).join(', ')})` : '');
      log(line);
      pages.push({step: name, url: current.url(), ...fit});
      assert.equal(fit.scrolledX, 0, `${name}: the page scrolls sideways by ${fit.scrolledX}px (too wide: ${fit.wide.join(', ')})`);
      assert.ok(fit.scrollWidth <= fit.clientWidth, `${name}: content is ${fit.scrollWidth}px wide on a ${fit.clientWidth}px screen (${fit.wide.join(', ')})`);
      assert.deepEqual(fit.wide, [], `${name}: content runs off the right edge of the screen (clipped, not scrolled)`);
      assert.ok(fit.buttons.length > 0 || name === 'packages', `${name}: no button found to measure`);
      assert.deepEqual(short, [], `${name}: buttons under 48 px tall`);
    });
    await context.close();
    assert.equal(pages.length, 6, `six steps measured: ${pages.map(p => p.step).join(', ')}`);
    assert.deepEqual(errors, [], 'no console error, page error, failed answer or outside request');
    const line = `PASS phone ${size}: ${pages.map(p => p.step).join(' -> ')}; no sideways scroll on any step; every button at least 48 px tall; ${errors.length} console errors`;
    log(line);
    report.results.push({group: 'phone', size, pass: true, steps, pages, line});
  } catch (error) {
    const line = `FAIL phone ${size} after [${steps.join(' -> ')}]: ${error.message}`;
    log(line);
    if (errors.length) log('  errors: ' + errors.join(' | '));
    report.results.push({group: 'phone', size, pass: false, steps, pages, error: error.message, errors});
  } finally {
    await server.stop();
  }
}

// ---------- group: empty -------------------------------------------------------
// With every package inactive: the packages page shows the coming-soon block
// and its Talk to us button, no page links to a checkout, and no address
// starts a payment (no checkout asked of the provider, no order written).
async function probe(base, method, address) {
  const answer = await fetch(base + address, {method, redirect: 'manual'});
  return {method, address, status: answer.status, location: answer.headers.get('location') || ''};
}

async function checkEmpty(browser) {
  const server = await startServer(['--no-packages']);
  const steps = [];
  try {
    assert.ok(server.packages.length > 0, 'the starter packages exist');
    assert.ok(server.packages.every(p => !p.active), 'every package is inactive');
    log(`  packages, all inactive: ${server.packages.map(p => `${p.id} ${p.name}`).join(', ')}`);

    // 1. The packages page in the browser at both sizes.
    for (const viewport of VIEWS) {
      const size = `${viewport.width}x${viewport.height}`;
      const errors = [];
      const {context, page} = await openPage(browser, viewport, server.base, errors);
      await page.goto(server.base + '/packages', {waitUntil: 'load'});
      const block = page.locator('.ap-empty');
      assert.equal(await block.count(), 1, `${size}: the coming-soon block is on the packages page`);
      assert.ok(await block.isVisible(), `${size}: the coming-soon block is visible`);
      const blockText = await block.innerText();
      assert.match(blockText, /Session details are coming soon\./);
      assert.equal(await page.locator('.session-card').count(), 0, `${size}: no package card is shown`);
      const main = await page.locator('main, #page-content').first().innerText();
      for (const p of server.packages) assert.ok(!main.includes(p.name), `${size}: inactive package "${p.name}" is not shown`);
      assert.doesNotMatch(main, /Book this session/);
      const hrefs = await page.locator('a[href]').evaluateAll(links => links.map(a => a.getAttribute('href')));
      const payLinks = hrefs.filter(h => /\/payment\/|\/__stand-in\//.test(h));
      assert.deepEqual(payLinks, [], `${size}: no link on the packages page starts a payment`);
      await page.screenshot({path: path.join(shots, `empty-${size}-packages.png`), fullPage: true});
      const talk = block.getByRole('link', {name: /Talk to us/});
      assert.equal(await talk.count(), 1, `${size}: the coming-soon block has its Talk to us button`);
      await talk.click();
      await page.waitForURL('**/contact**');
      await page.screenshot({path: path.join(shots, `empty-${size}-contact.png`), fullPage: true});
      await context.close();
      assert.deepEqual(errors, [], `${size}: no console error, page error, failed answer or outside request`);
      log(`  ${size}: /packages shows "${blockText.replace(/\s+/g, ' ').trim()}"; 0 package cards; ${hrefs.length} links, 0 to a payment; Talk to us -> ${new URL(page.url()).pathname}; 0 console errors`);
      steps.push(`packages ${size}`);
    }

    // 2. Every address that could start a payment, asked directly.
    const homeLinks = [...(await (await fetch(server.base + '/')).text()).matchAll(/href="([^"]+)"/g)].map(m => m[1]);
    assert.deepEqual(homeLinks.filter(h => /\/payment\/checkout/.test(h)), [], 'no link on the homepage starts a payment');
    const ids = [...server.packages.map(p => String(p.id)), '0', '999', 'basic'];
    const probes = [];
    for (const id of ids) {
      probes.push(await probe(server.base, 'GET', `/payment/checkout/${id}`));
      probes.push(await probe(server.base, 'GET', `/packages/${id}`));
      probes.push(await probe(server.base, 'GET', `/payment/success/${id}?session_id=cs_stand_in_1`));
      probes.push(await probe(server.base, 'GET', `/payment/waiver/${id}`));
    }
    probes.push(await probe(server.base, 'POST', '/booking/create-checkout-session/1'));
    probes.push(await probe(server.base, 'GET', '/booking/1/payment'));
    for (const p of probes) {
      log(`  ${p.method} ${p.address} -> ${p.status}${p.location ? ' ' + p.location : ''}`);
      assert.ok(!/__stand-in|checkout\.stripe/.test(p.location), `${p.address} sends the visitor to a payment`);
      assert.ok(!(p.status >= 200 && p.status < 300) || !p.address.startsWith('/payment/'), `${p.address} answers ${p.status}`);
    }
    for (const p of probes.filter(x => /^\/(payment\/checkout|packages)\//.test(x.address))) {
      assert.equal(p.status, 404, `${p.address} answers 404 when no package is active`);
    }
    const started = await (await fetch(server.base + '/__stand-in/started')).json();
    assert.deepEqual(started, {checkouts: 0, orders: 0}, 'no checkout started and no order written');
    steps.push('addresses');

    const line = `PASS empty: packages page shows the coming-soon block and Talk to us at 1440x900 and 375x812; ${probes.length} addresses asked, ${started.checkouts} checkouts started, ${started.orders} orders written`;
    log(line);
    report.results.push({group: 'empty', pass: true, steps, probes, started, line});
  } catch (error) {
    const line = `FAIL empty after [${steps.join(' -> ')}]: ${error.message}`;
    log(line);
    report.results.push({group: 'empty', pass: false, steps, error: error.message});
  } finally {
    await server.stop();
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
