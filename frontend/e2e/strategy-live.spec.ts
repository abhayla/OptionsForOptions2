// W-065 AC-4 (REQ-035 AC-4; ADR-068 (2), ADR-077, REQ-049 AC-5; ADR-008): the Strategy Builder's LTP and Unrealized
// P&L follow the server's pushes over /api/strategies/live, through the preview's same-origin proxy, on the TEST-ONLY
// replay (APP_ENV=test + OUTCOME_REPLAY=1: each connection replays the recorded 2026-10-08 frames in real time). When
// the socket is killed, the page shows the REST route's not-live answer (the server's AC-5 text with the last price
// time); when the socket is allowed back, pushes resume. Expected text is always read from the server's own messages.
// Each viewport project uses its own two legs, so the two projects (run in parallel) never release each other's legs,
// and no other spec uses these legs.
import { test, expect, type Page, type APIRequestContext, type WebSocketRoute } from '@playwright/test'
import { findClippedElements, describeClipped } from './clipping-check'
import { AC5 } from './support/ac5'
import { openFullTable } from './pages/builder.page'
import { noKeptDraft } from './support/quiet-live'

test.beforeEach(async ({ page }) => noKeptDraft(page)) // REQ-154: no kept builder draft leaks between tests

const REPLAY_URL = process.env.REPLAY_URL || 'http://127.0.0.1:4175'
const CAPTURED_AT = '2026-10-08T09:20:09+05:30'
// NIFTY 13-Oct, 1 lot: desktop a 22850/22950 CE spread, mobile a 22750/22300 PE spread (legs that tick often in the recording)
const LEGS: Record<string, [string, string][]> = {
  'desktop-1280': [['NSE_FO:44626', 'SELL'], ['NSE_FO:44630', 'BUY']],
  'mobile-390': [['NSE_FO:44623', 'SELL'], ['NSE_FO:44599', 'BUY']],
}

/** The draft: each leg's planned entry is its LTP in the replay snapshot, read back from the REST route. */
async function draftFor(request: APIRequestContext, legs: [string, string][]) {
  const probe = { underlying: 'NIFTY', legs: legs.map(([instrument_id, action]) => ({ instrument_id, action, lots: 1, planned_entry: '100.00', captured_at: CAPTURED_AT })) }
  const res = await request.post(`${REPLAY_URL}/api/strategies/outcome`, { data: probe })
  expect(res.ok(), await res.text()).toBeTruthy()
  const out = await res.json()
  // a retry may find the legs released by the previous attempt (REST not live then): fall back to the probe's own value
  return { underlying: 'NIFTY', legs: probe.legs.map((l, i) => ({ ...l, planned_entry: out.legs[i].ltp ?? '100.00' })) }
}

const cell = (page: Page, row: string, col: string) => page.locator(`[data-testid="cell"][data-row="${row}"][data-col="${col}"]`)
const display = (push: any, row: string, col: string) => push.table.rows.find((r: any) => r.row_id === row).cells[col].display

/** Intercepts the page's live socket: forwards everything, records the server's pushes, and can kill / refuse it. */
function socketControl(page: Page) {
  const ctl = { pushes: [] as any[], urls: [] as string[], refuse: false, current: null as WebSocketRoute | null, opened: 0,
    server: null as WebSocketRoute | null }
  return {
    ctl,
    install: () => page.routeWebSocket('**/api/strategies/live', (ws) => {
      ctl.urls.push(ws.url())
      if (ctl.refuse) {
        ws.close() // the browser sees its socket close (as when the network drops)
        return
      }
      ctl.opened += 1
      ctl.current = ws
      const server = ws.connectToServer()
      ctl.server = server
      ws.onMessage((m) => server.send(m))
      server.onMessage((m) => {
        ctl.pushes.push(JSON.parse(String(m)))
        ws.send(m)
      })
    }),
    kill: async () => {
      ctl.refuse = true
      await ctl.server?.close() // the server side first (the API releases the legs), then the page's socket
      await ctl.current?.close()
      ctl.current = ctl.server = null
    },
  }
}

test('AC-4: LTP and Unrealised P&L change with the pushes; a socket kill shows the not-live label; reconnect resumes', async ({ page, request }, testInfo) => {
  test.setTimeout(60000)
  const legs = LEGS[testInfo.project.name]
  expect(legs, `no legs for project ${testInfo.project.name}`).toBeTruthy()
  const sock = socketControl(page)
  await sock.install()
  const draft = await draftFor(request, legs)
  await page.goto(`${REPLAY_URL}/strategy/builder?${new URLSearchParams({ draft: JSON.stringify(draft) })}`)
  const builder = page.getByTestId('strategy-builder')

  // 1. three pushes, each shown exactly as the server sent it: the LTP and P&L cells follow, and they change
  await expect.poll(() => sock.ctl.pushes.length, { timeout: 15000 }).toBeGreaterThanOrEqual(4)
  await expect(builder).toHaveAttribute('data-live', 'live')
  await openFullTable(page) // ADR-194: the full table sits behind the P&L Table tab's Full table switch
  const shownLtp: string[] = []
  const shownPnl: string[] = []
  for (let k = 0; k < 3; k++) {
    const n = sock.ctl.pushes.length
    await expect.poll(() => sock.ctl.pushes.length, { timeout: 5000 }).toBeGreaterThan(n)
    const p = sock.ctl.pushes.at(-1)
    expect(p.state).toBe('COMPUTED')
    // the page may already show a newer push; read both cells and accept only text some push carried for that row
    await expect(cell(page, '1', 'ltp')).toHaveText(display(p, '1', 'ltp'), { timeout: 1500 }).catch(() => {})
    const ltp = (await cell(page, '1', 'ltp').textContent())!.trim()
    const pnl = (await cell(page, 'TOTAL', 'unrealized_pnl').textContent())!.trim()
    expect(sock.ctl.pushes.map((q) => display(q, '1', 'ltp'))).toContain(ltp)
    expect(sock.ctl.pushes.map((q) => display(q, 'TOTAL', 'unrealized_pnl'))).toContain(pnl)
    shownLtp.push(ltp)
    shownPnl.push(pnl)
  }
  const pushedLtp = new Set(sock.ctl.pushes.map((q) => display(q, '1', 'ltp')))
  const pushedPnl = new Set(sock.ctl.pushes.map((q) => display(q, 'TOTAL', 'unrealized_pnl')))
  expect(pushedLtp.size, [...pushedLtp].join(' | ')).toBeGreaterThanOrEqual(3)
  expect(pushedPnl.size, [...pushedPnl].join(' | ')).toBeGreaterThanOrEqual(3)
  expect(new Set([...shownLtp, ...shownPnl]).size).toBeGreaterThan(2) // the screen itself changed, not only the wire
  // no credential or query string on the socket URL; it is the page's own origin
  for (const u of sock.ctl.urls) expect(u).toBe(`${REPLAY_URL.replace(/^http/, 'ws')}/api/strategies/live`)
  expect(await findClippedElements(page), describeClipped('/strategy/builder live', page.viewportSize()!.width, await findClippedElements(page))).toEqual([])

  // 2. kill the socket and refuse reconnects: the REST answer is shown, with the server's not-live label (AC-5 + time).
  // Each drop (the kill, then each refused retry) asks REST; the API may still be closing the old socket when the first
  // one arrives, so wait for the first not-live answer rather than assume it is the first answer.
  const restAnswers: any[] = []
  page.on('response', async (r) => {
    if (r.url().endsWith('/api/strategies/outcome') && r.request().method() === 'POST') restAnswers.push(await r.json())
  })
  await sock.kill()
  // Every leg of this draft carries a planned entry, so (REQ-077 AC-9) the answer is FROM_ENTRIES: AC-5's message as the
  // status label, the from-your-prices label as the output label, and no live number.
  await expect.poll(() => restAnswers.some((a) => a.state === 'FROM_ENTRIES'), { timeout: 10000 }).toBe(true)
  const rest = restAnswers.find((a) => a.state === 'FROM_ENTRIES')
  expect(rest.status_label).toMatch(AC5)
  expect(rest.output_label).toBeTruthy()
  expect(rest).not.toHaveProperty('leg_quotes')
  expect(rest.legs.every((l: any) => l.ltp == null)).toBe(true)
  await expect(builder).toHaveAttribute('data-state', 'from-entries')
  await expect(page.getByTestId('status-label')).toHaveText(rest.status_label)
  await expect(page.getByTestId('output-label')).toHaveText(rest.output_label)
  await expect(builder).toHaveAttribute('data-live', 'down')
  await expect(page.getByTestId('advanced-details')).toHaveCount(0) // no Bid/Ask block
  // no live number (REQ-049 AC-4): the LTP column is absent, or its cell carries no digit
  await expect.poll(async () => (await cell(page, '1', 'ltp').count()) === 0 || !/\d/.test((await cell(page, '1', 'ltp').textContent()) ?? '')).toBe(true)
  await expect(page.getByTestId('state-not-connected')).toHaveCount(0)
  expect(await findClippedElements(page), describeClipped('/strategy/builder from-entries', page.viewportSize()!.width, await findClippedElements(page))).toEqual([])

  // 3. allow the socket back: the next backoff attempt reconnects, the strategy is sent again, pushes resume
  const before = sock.ctl.pushes.length
  const opened = sock.ctl.opened
  sock.ctl.refuse = false
  await expect.poll(() => sock.ctl.opened, { timeout: 20000 }).toBeGreaterThan(opened)
  await expect.poll(() => sock.ctl.pushes.length, { timeout: 10000 }).toBeGreaterThan(before + 1)
  await expect(builder).toHaveAttribute('data-live', 'live')
  await expect(builder).toHaveAttribute('data-state', 'computed')
  const latest = sock.ctl.pushes.map((q) => display(q, '1', 'ltp'))
  expect(latest).toContain((await cell(page, '1', 'ltp').textContent())!.trim())
})

test('AC-4 two holders (ADR-077): another socket holds the same legs, this page\'s socket is killed - the page shows the not-live message, never live numbers', async ({ page, context, request }, testInfo) => {
  test.setTimeout(60000)
  const legs = LEGS[testInfo.project.name]
  const sock = socketControl(page)
  await sock.install()
  const draft = await draftFor(request, legs)
  // another browser tab / user: a second socket on the same origin subscribes to the same contracts and stays open
  const other = await context.newPage()
  await other.goto(`${REPLAY_URL}/health`)
  const otherFirst = await other.evaluate((body) => new Promise<string>((resolve, reject) => {
    const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/strategies/live`)
    ;(window as any).__otherSocket = ws
    ws.onopen = () => ws.send(JSON.stringify(body))
    ws.onmessage = (ev) => resolve(String(ev.data))
    ws.onerror = () => reject(new Error('second socket failed'))
  }), { ...draft })
  expect(JSON.parse(otherFirst).state).toBe('COMPUTED') // the second holder is really streaming these legs

  await page.goto(`${REPLAY_URL}/strategy/builder?${new URLSearchParams({ draft: JSON.stringify(draft) })}`)
  const builder = page.getByTestId('strategy-builder')
  await expect(builder).toHaveAttribute('data-live', 'live')
  await expect(builder).toHaveAttribute('data-state', 'computed')

  const restBodies: any[] = []
  const restAnswers: any[] = []
  // Only answers to requests this listener saw being sent count: a non-fallback refresh the page sent before the
  // listener attached can be answered after it, and the server (correctly) answers that one COMPUTED while the other
  // socket still holds the legs (log: ["COMPUTED","NOT_CONNECTED"]). Every request seen is still asserted fallback=true.
  const seenRequests = new Set<unknown>()
  page.on('request', (r) => {
    if (r.url().endsWith('/api/strategies/outcome') && r.method() === 'POST') {
      restBodies.push(r.postDataJSON())
      seenRequests.add(r)
    }
  })
  page.on('response', async (r) => {
    if (seenRequests.has(r.request())) restAnswers.push(await r.json())
  })
  await sock.kill()
  await expect.poll(() => restAnswers.length, { timeout: 10000 }).toBeGreaterThan(0)
  await expect(builder).toHaveAttribute('data-state', 'from-entries')
  await expect(builder).toHaveAttribute('data-live', 'down')
  await expect(page.getByTestId('status-label')).toHaveText(AC5)
  await expect(page.getByTestId('output-label')).toHaveText(restAnswers[0].output_label)
  await expect(page.getByTestId('advanced-details')).toHaveCount(0) // no Bid/Ask block, no live number (REQ-049 AC-4)
  // every refresh after the drop said so, and every answer was the from-your-prices one (every leg has an entry), though
  // the other socket still holds the legs: no live quote of any leg
  expect(restBodies.length).toBeGreaterThan(0)
  expect(restBodies.every((b) => b.fallback === true), JSON.stringify(restBodies.map((b) => b.fallback))).toBe(true)
  expect(restAnswers.every((a) => a.state === 'FROM_ENTRIES' && !('leg_quotes' in a) && a.legs.every((l: any) => l.ltp == null)),
    JSON.stringify(restAnswers.map((a) => a.state))).toBe(true)
  expect(await findClippedElements(page), describeClipped('/strategy/builder two holders', page.viewportSize()!.width, await findClippedElements(page))).toEqual([])
  await other.evaluate(() => (window as any).__otherSocket.close())
})

test('REQ-049 AC-5 twin: a draft whose legs have no planned entry is never followed live: unpriced, no socket, no outcome request', async ({ page }, testInfo) => {
  // The page sends only legs that carry a planned entry (buildDraft), so the server's NOT_CONNECTED answer for "a leg
  // without an entry" cannot be reached from this page; what the page really shows for such a draft is the unpriced state.
  const legs = LEGS[testInfo.project.name]
  const sock = socketControl(page)
  await sock.install()
  const outcomeRequests: string[] = []
  page.on('request', (r) => {
    if (r.url().endsWith('/api/strategies/outcome') && r.method() === 'POST') outcomeRequests.push(r.url())
  })
  const draft = { underlying: 'NIFTY', legs: legs.map(([instrument_id, action]) => ({ instrument_id, action, lots: 1, planned_entry: null, captured_at: null })) }
  await page.goto(`${REPLAY_URL}/strategy/builder?${new URLSearchParams({ draft: JSON.stringify(draft) })}`)
  await expect(page.getByTestId('strategy-builder')).toHaveAttribute('data-state', 'unpriced')
  await expect(page.getByTestId('state-unpriced')).toBeVisible()
  await expect(page.getByTestId('strategy-table')).toHaveCount(0)
  await expect(page.getByTestId('output-label')).toHaveCount(0)
  expect(sock.ctl.opened).toBe(0)
  expect(outcomeRequests).toEqual([])
})

test('REQ-077 AC-9 twin: a draft with one priced leg and one unpriced leg is never followed or priced: unpriced, no socket, no outcome request, no number', async ({ page, request }, testInfo) => {
  // buildDraft sends nothing when any included leg has no entry, so the priced leg's own P&L is never shown as the strategy's.
  const legs = LEGS[testInfo.project.name]
  const full = await draftFor(request, legs)
  const draft = { underlying: 'NIFTY', legs: [full.legs[0], { ...full.legs[1], planned_entry: null, captured_at: null }] }
  const sock = socketControl(page)
  await sock.install()
  const outcomeRequests: string[] = []
  page.on('request', (r) => {
    if (r.url().endsWith('/api/strategies/outcome') && r.method() === 'POST') outcomeRequests.push(r.url())
  })
  await page.goto(`${REPLAY_URL}/strategy/builder?${new URLSearchParams({ draft: JSON.stringify(draft) })}`)
  await expect(page.getByTestId('strategy-builder')).toHaveAttribute('data-state', 'unpriced')
  await expect(page.getByTestId('state-unpriced')).toBeVisible()
  await expect(page.getByTestId('strategy-table')).toHaveCount(0)
  await expect(page.getByTestId('output-label')).toHaveCount(0)
  expect(sock.ctl.opened).toBe(0)
  expect(outcomeRequests).toEqual([])
})
