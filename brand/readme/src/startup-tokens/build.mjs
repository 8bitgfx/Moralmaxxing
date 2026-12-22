// Renders index.html to ../../startup-tokens.gif and .png (the held end state).
// node build.mjs <folder with node_modules>   needs puppeteer-core, Chrome (CHROME=path) and ffmpeg
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { createRequire } from 'node:module'
import { fileURLToPath, pathToFileURL } from 'node:url'

if (!process.argv[2]) throw new Error('usage: node build.mjs <folder with node_modules>')
const puppeteer = createRequire(path.resolve(process.argv[2], 'x.js'))('puppeteer-core')
const here = path.dirname(fileURLToPath(import.meta.url))
const out = path.join(here, '../../startup-tokens')
const chrome = process.env.CHROME || {
  win32: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  darwin: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
}[process.platform] || '/usr/bin/google-chrome'

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'startup-tokens-'))
const browser = await puppeteer.launch({ executablePath: chrome, args: ['--allow-file-access-from-files'] })
try {
  const page = await browser.newPage()
  await page.setViewport({ width: 1200, height: 600 })
  await page.goto(pathToFileURL(path.join(here, 'index.html')).href)
  await page.evaluate(() => Promise.all([...document.fonts].map(f => f.load())))
  const { duration, fps } = await page.evaluate(() => window.__drip)
  const shot = async (t, file) => {
    await page.evaluate(s => window.__drip.seek(s), t)
    await page.screenshot({ path: file })
  }
  for (let i = 0; i < duration * fps; i++) await shot(i / fps, path.join(tmp, `${String(i).padStart(4, '0')}.png`))
  await shot(6, `${out}.png`)
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(fps), '-i', path.join(tmp, '%04d.png'),
    '-vf', 'scale=1000:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=48:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle',
    '-loop', '0', `${out}.gif`])
} finally {
  await browser.close()
  fs.rmSync(tmp, { recursive: true, force: true })
}
