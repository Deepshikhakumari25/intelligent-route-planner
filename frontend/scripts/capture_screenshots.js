// Captures real screenshots of the running app for documentation.
// Requires backend (:8000) and frontend (:5173) running.
// Usage: node scripts/capture_screenshots.js
import { chromium } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const __dirname = dirname(fileURLToPath(import.meta.url))
const OUT = join(__dirname, '..', '..', 'docs', 'screenshots')
mkdirSync(OUT, { recursive: true })

const FRONT = 'http://localhost:5173'
const shot = (page, name) =>
  page.screenshot({ path: join(OUT, name), fullPage: false })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1600, height: 950 } })
page.on('console', (m) => { if (m.type() === 'error') console.log('console.error:', m.text()) })
page.on('pageerror', (e) => console.log('pageerror:', e.message))

await page.goto(FRONT, { waitUntil: 'networkidle' })
await page.waitForSelector('.leaflet-container', { timeout: 20000 })
await page.waitForTimeout(2500) // tiles + fitBounds animation

// 1. Main dashboard (network overview)
await shot(page, '01-dashboard.png')

// 2. Full road network — zoom out to see everything
await page.evaluate(() => window.__irpMap?.zoomOut())
await page.waitForTimeout(600)
await shot(page, '02-network.png')
await page.evaluate(() => window.__irpMap?.zoomIn())
await page.waitForTimeout(600)

// 3. Fastest route
const selects = page.locator('.panel select')
await selects.nth(0).selectOption('n0_0')
await selects.nth(1).selectOption('n4_4')
await page.getByRole('button', { name: 'Calculate route' }).click()
await page.waitForSelector('.stats-card.primary', { timeout: 20000 })
await page.waitForTimeout(1500) // flyToBounds
await shot(page, '03-fastest-route.png')

// 4. Alternatives comparison
await page.getByRole('button', { name: 'Alternatives' }).click()
await page.waitForTimeout(2500)
await shot(page, '04-alternatives.png')

// 5. Traffic congestion + recalculation
await page.getByRole('button', { name: 'Simulate congestion' }).click()
await page.waitForTimeout(1200)
await page.getByRole('button', { name: 'Recalculate' }).click()
await page.waitForSelector('.stats-card.primary', { timeout: 20000 })
await page.waitForTimeout(1500)
await shot(page, '05-congestion-recalc.png')
await page.getByRole('button', { name: 'Recover all' }).click()
await page.waitForTimeout(1000)

// 6. Road closure + reopening: click the midpoint of a real edge polyline
const pt = await page.evaluate(() => {
  const map = window.__irpMap
  // find an interactive polyline path and click its midpoint via map coords
  const paths = [...document.querySelectorAll('path.leaflet-interactive')]
  if (!paths.length) return null
  // pick a path and get a point exactly on its stroke (mid-length)
  const p = paths[Math.floor(paths.length / 2)]
  const len = p.getTotalLength()
  const pt = p.getPointAtLength(len / 2)
  const ctm = p.getScreenCTM()
  const sp = new DOMPoint(pt.x, pt.y).matrixTransform(ctm)
  return { x: sp.x, y: sp.y }
})
console.log('edge click point:', pt)
if (pt) {
  await page.mouse.click(pt.x, pt.y)
  await page.waitForTimeout(600)
  const edgeInfo = await page.locator('.edge-info').textContent().catch(() => '')
  console.log('selected edge:', edgeInfo)
  await shot(page, '06-edge-selected.png')
  const closeBtn = page.getByRole('button', { name: 'Close road' })
  if (await closeBtn.count()) {
    await closeBtn.click()
    await page.waitForTimeout(1200)
    await shot(page, '07-road-closed.png')
    await page.getByRole('button', { name: 'Reopen' }).click()
    await page.waitForTimeout(1200)
    await shot(page, '08-road-reopened.png')
  } else {
    console.log('WARN: edge not selected; skipping close/reopen shots')
  }
}

await browser.close()
console.log('Screenshots written to', OUT)
