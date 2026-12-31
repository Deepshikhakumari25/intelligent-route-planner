// Captures a dedicated "closure -> reroute" screenshot from the live app.
import { chromium } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const __dirname = dirname(fileURLToPath(import.meta.url))
const OUT = process.argv[2] || join(__dirname, '..', '..', 'docs', 'screenshots')
mkdirSync(OUT, { recursive: true })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1600, height: 950 } })
await page.goto('http://localhost:5173', { waitUntil: 'networkidle' })
await page.waitForSelector('.leaflet-container', { timeout: 20000 })
await page.waitForTimeout(2000)

const selects = page.locator('.panel select')
await selects.nth(0).selectOption('n0_0')
await selects.nth(1).selectOption('n4_4')
await page.getByRole('button', { name: 'Calculate route' }).click()
await page.waitForSelector('.stats-card.primary', { timeout: 20000 })
await page.waitForTimeout(1200)

// close a middle edge of the computed route via API (edge on the path)
const edgeId = await page.evaluate(async () => {
  const r = await fetch('/api/route', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ source: 'n0_0', destination: 'n4_4', objective: 'fastest' }),
  }).then((x) => x.json())
  return r.edge_ids[Math.floor(r.edge_ids.length / 2)]
})
console.log('closing edge', edgeId)
await page.evaluate(async (eid) => {
  await fetch('/api/roads/close', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ edge_id: eid }),
  })
}, edgeId)
await page.waitForTimeout(800)
await page.getByRole('button', { name: 'Recalculate' }).click()
await page.waitForSelector('.stats-card.primary', { timeout: 20000 })
await page.waitForTimeout(1500)
await page.screenshot({ path: join(OUT, '09_reroute_after_closure.png') })
console.log('saved 09_reroute_after_closure.png')

// reopen for cleanliness
await page.evaluate(async (eid) => {
  await fetch('/api/roads/open', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ edge_id: eid }),
  })
}, edgeId)
await browser.close()
