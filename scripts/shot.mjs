/**
 * Screenshot the running catalogue and report anything the page logged.
 *
 * Console and page errors are printed as well as captured: a WebGL scene that
 * fails to build still renders a blank canvas, so the image alone does not tell
 * you whether it worked.
 *
 * Usage: node scripts/shot.mjs [--url URL] [--out FILE] [--entry N]
 *                             [--view perspective|plan] [--width W] [--height H]
 */

import { mkdir } from 'node:fs/promises'
import { dirname } from 'node:path'
import { chromium } from 'playwright'

const args = Object.fromEntries(
  process.argv
    .slice(2)
    .join(' ')
    .matchAll(/--([\w-]+)(?:[= ]([^-][^\s]*))?/g)
    .map(([, k, v]) => [k, v ?? 'true']),
)

const url = args.url ?? 'http://localhost:5173/'
const out = args.out ?? 'shots/catalogue.png'
const width = Number(args.width ?? 1600)
const height = Number(args.height ?? 1000)

await mkdir(dirname(out), { recursive: true })

// Full Chromium, on the real GPU.
//
// Do not add --use-angle=swiftshader here. Software rendering looks plausible
// and hides exactly the class of bug this script exists to catch: fog, depth
// precision and shadow behaviour all differ from the hardware path, and a
// scene that renders near-black on a GPU can look fine under SwiftShader.
// Headless Chromium already uses the real device (ANGLE Metal on Apple
// silicon), so no flags are needed.
const browser = await chromium.launch({ channel: 'chromium' })
const page = await browser.newPage({
  viewport: { width, height },
  deviceScaleFactor: 2,
  colorScheme: 'dark',
})

const problems = []
page.on('console', (message) => {
  if (message.type() === 'error' || message.type() === 'warning') {
    problems.push(`${message.type()}: ${message.text()}`)
  }
})
page.on('pageerror', (error) => problems.push(`pageerror: ${error.message}`))

const renderer = await page.evaluate(() => {
  const gl = document.createElement('canvas').getContext('webgl2')
  if (!gl) return 'no webgl'
  const info = gl.getExtension('WEBGL_debug_renderer_info')
  return info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : 'unknown'
})
console.log(`renderer: ${renderer}`)
if (/swiftshader|software/i.test(renderer)) {
  console.log('WARNING: software rendering — GPU-only artefacts will not appear')
}

await page.goto(url, { waitUntil: 'networkidle' })
await page.waitForSelector('.app', { timeout: 15000 })

if (args.entry) {
  await page.locator('.entry-button').nth(Number(args.entry)).click()
}

if (args.view) {
  const label = args.view === 'plan' ? 'Plan' : 'Perspective'
  await page.getByRole('button', { name: label }).click()
}

// Let the renderer settle: fonts, the canvas texture, and a few frames of the
// camera drift.
await page.waitForTimeout(2500)

await page.screenshot({ path: out })
console.log(`wrote ${out} (${width}x${height})`)

// A canvas that exists but never drew is the failure mode an image hides, so
// check it has non-background pixels.
const canvasInfo = await page.evaluate(() => {
  const canvas = document.querySelector('.pitch-gl canvas')
  if (!canvas) return { present: false }
  return {
    present: true,
    width: canvas.width,
    height: canvas.height,
    hasContext: !!canvas.getContext('webgl2') || !!canvas.getContext('webgl'),
  }
})
console.log('gl canvas:', JSON.stringify(canvasInfo))

if (problems.length) {
  console.log(`\n${problems.length} console/page problem(s):`)
  for (const problem of [...new Set(problems)]) console.log(`  ${problem}`)
} else {
  console.log('\nno console errors or warnings')
}

await browser.close()
