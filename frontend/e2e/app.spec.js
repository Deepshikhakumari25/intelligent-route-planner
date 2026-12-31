// Playwright E2E specs for the main user workflows.
// Requires: backend on :8000, frontend on :5173, `npx playwright install`.
import { test, expect } from '@playwright/test'

const FRONT = 'http://localhost:5173'

test.beforeAll(async ({ request }) => {
  const health = await request.get('http://localhost:8000/health')
  expect(health.ok()).toBeTruthy()
})

test('dashboard loads graph and computes a route', async ({ page }) => {
  await page.goto(FRONT)
  await expect(page.locator('h1')).toContainText('Intelligent Route Planner')
  const selects = page.locator('.panel select')
  await expect(selects.nth(0).locator('option[value="n0_0"]')).toBeAttached()
  await selects.nth(0).selectOption('n0_0')
  await selects.nth(1).selectOption('n4_4')
  await page.getByRole('button', { name: 'Calculate route' }).click()
  await expect(page.locator('.stats-card.primary')).toBeVisible({ timeout: 15000 })
  await expect(page.locator('.stats-card.primary')).toContainText('astar')
})

test('alternatives returns multiple routes', async ({ page }) => {
  await page.goto(FRONT)
  const selects = page.locator('.panel select')
  await expect(selects.nth(0).locator('option[value="n0_0"]')).toBeAttached()
  await selects.nth(0).selectOption('n0_0')
  await selects.nth(1).selectOption('n4_4')
  await page.getByRole('button', { name: 'Alternatives' }).click()
  await expect(page.locator('.stats-card').nth(1)).toBeVisible({ timeout: 20000 })
})

test('traffic simulation updates state version', async ({ page, request }) => {
  const before = await request.get('http://localhost:8000/graph/info')
  const v0 = (await before.json()).state_version
  await page.goto(FRONT)
  await page.getByRole('button', { name: 'Simulate congestion' }).click()
  await page.waitForTimeout(1000)
  const after = await request.get('http://localhost:8000/graph/info')
  expect((await after.json()).state_version).toBeGreaterThan(v0)
  // recover for cleanliness
  await request.post('http://localhost:8000/traffic/recover', { data: {} })
})
