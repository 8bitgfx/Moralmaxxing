// Rebuilds everything that has the name or the tagline in it: node brand/logo/build.mjs <folder with node_modules>
// Needs opentype.js, @resvg/resvg-js, @fontsource/geist-sans and @fontsource/geist-mono.
import fs from 'node:fs'
import { createRequire } from 'node:module'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const modules = path.resolve(process.argv[2] ?? '.')
const require = createRequire(pathToFileURL(path.join(modules, 'x.js')))
const opentype = require('opentype.js')
const { Resvg } = require('@resvg/resvg-js')
const brand = path.join(path.dirname(fileURLToPath(import.meta.url)), '..')

const NAME = 'workmaxxing'
const TAGLINE = ['Same model.', 'Fewer TED Talks.']
const COMMAND = 'workmaxxing on'
const INK = '#0B0B0C', PAPER = '#F4F4F2', HALO = '#FFD52E', ASH = '#8A8A86', WHITE = '#FFFFFF'

const font = (file) => {
  const b = fs.readFileSync(path.join(modules, 'node_modules/@fontsource', file))
  return opentype.parse(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength))
}
const semibold = font('geist-sans/files/geist-sans-latin-600-normal.woff')
const medium = font('geist-sans/files/geist-sans-latin-500-normal.woff')
const mono = font('geist-mono/files/geist-mono-latin-400-normal.woff')

const outline = (f, text, x, y, size, letterSpacing) => f.getPath(text, x, y, size, { kerning: true, letterSpacing })
const text = (color, ...args) => `<path fill="${color}" d="${outline(...args).toPathData(2)}"/>`
const width = (...args) => { const b = outline(...args).getBoundingBox(); return b.x2 - b.x1 }

const symbol = (halo, body) =>
  `<path fill="${halo}" fill-rule="evenodd" transform="rotate(-9 128 48)" d="M54 48A74 30 0 1 0 202 48A74 30 0 1 0 54 48ZM76 48A52 14.16 0 1 0 180 48A52 14.16 0 1 0 76 48Z"/>` +
  `<path fill="${body}" fill-rule="evenodd" d="M66 96H190V240H66ZM112 128V168H134V128ZM152 128V168H174V128Z"/>`
const nameAt = [semibold, NAME, 232, 240, 180.8, -0.045]
const logoWidth = Math.ceil(outline(...nameAt).getBoundingBox().x2 - 54)
const logo = (halo, body) => `<g transform="translate(-54 0)">${symbol(halo, body)}${text(body, ...nameAt)}</g>`
const svg = (w, h, body) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}">${body}</svg>`
const rect = (color, x, y, w, h) => `<path fill="${color}" d="M${x} ${y}h${w}v${h}h${-w}Z"/>`

const write = (file, data) => fs.writeFileSync(path.join(brand, file), data)
const png = (file, source, w) => write(file, new Resvg(source, { fitTo: { mode: 'width', value: w } }).render().asPng())

for (const [name, halo, body] of [['on-dark', HALO, PAPER], ['on-light', INK, INK], ['mono-white', WHITE, WHITE]]) {
  const s = svg(logoWidth, 286, logo(halo, body))
  write(`logo/svg/logo-${name}.svg`, s)
  png(`logo/png/logo-${name}.png`, s, 2048)
}

const line = TAGLINE.join(' ')
for (const [name, ground, halo, body, small] of [['dark', INK, HALO, PAPER, ASH], ['light', PAPER, INK, INK, '#62625E']]) {
  const scale = 0.78125
  const s = svg(1600, 400, rect(ground, 0, 0, 1600, 400) +
    `<g transform="translate(${(1600 - logoWidth * scale) / 2} 62) scale(${scale})">${logo(halo, body)}</g>` +
    text(small, medium, line, 800 - width(medium, line, 0, 0, 34, -0.01) / 2, 346, 34, -0.01))
  write(`readme/banner-${name}.svg`, s)
  png(`readme/banner-${name}.png`, s, 1600)
}

png('social/github-card.png', svg(1280, 640, rect(HALO, 0, 0, 1280, 640) +
  `<g transform="translate(742 96) scale(2.5)">${symbol(INK, INK)}</g>` +
  text(INK, semibold, NAME, 74, 134, 64.3, -0.045) +
  TAGLINE.map((t, i) => text(INK, semibold, t, 68, 448 + i * 104, 96, -0.045)).join('')), 1280)

// The sheet has no source file: its name, headline and command are redrawn over the old picture.
const sheet = fs.readFileSync(path.join(brand, 'board/brand-sheet.png')).toString('base64')
const s = 1.19, commandEnd = 192 + width(mono, COMMAND, 0, 0, 56, 0)
png('board/brand-sheet.png', `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 3200 2400">` +
  `<image width="3200" height="2400" xlink:href="data:image/png;base64,${sheet}"/>` +
  rect(INK, 0, 0, 2000, 1200) + `<g transform="translate(${(2000 - logoWidth * s) / 2} 392) scale(${s})">${logo(HALO, PAPER)}</g>` +
  rect(PAPER, 0, 1200, 2000, 600) +
  TAGLINE.map((t, i) => text(INK, semibold, t, 112, 1472 + i * 232, 220, -0.045)).join('') +
  rect(INK, 128, 2104, 1744, 167) + text(PAPER, mono, COMMAND, 192, 2206, 56, 0) +
  `<g transform="translate(${commandEnd} 2128) scale(0.42)">${symbol(HALO, PAPER)}</g></svg>`, 3200)
