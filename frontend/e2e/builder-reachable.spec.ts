// GC-6 BUILDER-WIRE (F-49): Strategies > Strategy Builder opens the real Builder page, not the placeholder.
import { test, expect } from '@playwright/test'
import { NavPage } from './pages/nav.page'
import { noKeptDraft } from './support/quiet-live'

test.beforeEach(async ({ page }) => noKeptDraft(page)) // REQ-154: no kept builder draft leaks between tests

const TITLE = 'Strategy Builder'

for (const [name, size] of [
  ['desktop', { width: 1280, height: 800 }],
  ['mobile 390', { width: 390, height: 844 }],
] as const) {
  test.describe(name, () => {
    test.use({ viewport: size })

    test('the nav item opens the Builder page', async ({ page }) => {
      await page.goto('/')
      const nav = new NavPage(page)
      // ADR-313: a section link opens the section's first built page; the other pages are reached through its menu
      await page.getByTestId('nav-menu-toggle-strategies').click()
      await page.getByTestId('nav-menu-item').filter({ has: page.getByText(TITLE, { exact: true }) }).click()
      await expect(nav.title).toHaveText(TITLE)
      await expect(page.getByTestId('strategy-builder')).toBeVisible()
    })

    test('/strategy/builder opens the same page', async ({ page }) => {
      await page.goto('/strategy/builder')
      await expect(new NavPage(page).title).toHaveText(TITLE)
      await expect(page.getByTestId('strategy-builder')).toBeVisible()
    })
  })
}
