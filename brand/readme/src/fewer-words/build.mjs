// Rebuilds brand/readme/fewer-words.gif and .png: node build.mjs <folder with node_modules>
// Needs opentype.js, @resvg/resvg-js, @fontsource/geist-sans, @fontsource/geist-mono, and ffmpeg on PATH.
// answers.json holds one real vanilla/installed pair from benchmarks/coding/run.py (task "pushback"), verbatim.
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import { createRequire } from 'node:module'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const require = createRequire(pathToFileURL(path.join(path.resolve(process.argv[2] ?? '.'), 'x.js')))
const opentype = require('opentype.js')
const { Resvg } = require('@resvg/resvg-js')
const here = path.dirname(fileURLToPath(import.meta.url))
const readme = path.join(here, '..', '..')
const data = JSON.parse(fs.readFileSync(path.join(here, 'answers.json'), 'utf8'))

const INK = '#0B0B0C', PAPER = '#F4F4F2', HALO = '#FFD52E', ASH = '#8A8A86'
const W = 1200, H = 600, FPS = 20
const font = (pkg, file) => {
  const b = fs.readFileSync(require.resolve(`@fontsource/${pkg}/files/${file}.woff`))
  return opentype.parse(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength))
}
const semibold = font('geist-sans', 'geist-sans-latin-600-normal')
const medium = font('geist-sans', 'geist-sans-latin-500-normal')
const mono = font('geist-mono', 'geist-mono-latin-400-normal')

const width = (f, s, size) => f.getAdvanceWidth(s, size)
const text = (f, s, x, y, size, fill) => `<path fill="${fill}" d="${f.getPath(s, x, y, size).toPathData(2)}"/>`
const rect = (x, y, w, h, fill) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}"/>`

// The little markdown in the answers (fences, `code`, [links](url)), laid out as lines of styled runs.
const SIZE = 22, LINE = 32, COL = 528, ROWS = 10
function layout(markdown) {
  const lines = []
  let fenced = false
  for (const raw of markdown.split('\n')) {
    if (raw.startsWith('```')) { fenced = !fenced; continue }
    const tokens = []
    if (fenced) {
      // Code wraps at spaces, keeping them, with the rest indented.
      // A word too wide for the column also breaks after "." or "(".
      for (const word of raw.match(/\s*\S+/g) ?? []) {
        const parts = width(mono, word, SIZE) > COL - 60 ? word.split(/(?<=[.(])(?=[A-Za-z])/) : [word]
        parts.forEach((t, i) => tokens.push({ t, f: mono }))
      }
    } else {
      const plain = raw.replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
      plain.split('`').forEach((part, i) => {
        for (const t of part.match(/\s*\S+|\s+$/g) ?? []) tokens.push({ t, f: i % 2 ? mono : medium })
      })
    }
    let line = [], x = 0
    const push = () => { lines.push({ runs: line, code: fenced }); line = []; x = 0 }
    for (const tok of tokens) {
      let t = line.length ? tok.t : (fenced ? tok.t : tok.t.trimStart())
      if (line.length && x + width(tok.f, t, SIZE) > COL - (fenced ? 24 : 0)) {
        push()
        t = (fenced ? '  ' : '') + tok.t.trimStart()
      }
      line.push({ t, f: tok.f, x })
      x += width(tok.f, t, SIZE)
    }
    push()
  }
  for (const l of lines) l.chars = l.runs.reduce((n, r) => n + r.t.length, 0)
  return lines
}

const START = 0.3, TYPE = 5.0, HOLD = 2.3, CLEAR = 0.4
const sides = [
  { name: 'Vanilla', x: 40, ...data.vanilla, mascot: false },
  { name: 'Workmaxxing', x: 632, ...data.installed, mascot: true },
].map((s) => {
  const lines = layout(s.answer)
  return { ...s, lines, chars: lines.reduce((n, l) => n + (l.chars || 1), 0) } // a blank line costs one, as in body()
})
const speed = Math.max(...sides.map((s) => s.chars)) / TYPE // the same for both
const END = START + TYPE, TOTAL = END + HOLD + CLEAR

const face = (name) => fs.readFileSync(path.join(readme, '..', 'faces', `${name}.svg`), 'utf8')
  .replace(/<svg[^>]*>|<\/svg>|<path fill="#0B0B0C"[^>]*\/>/g, '')
const faces = { side: face('side'), shut: face('shut') }

function body(s, typed) {
  let left = typed, shown = []
  for (const l of s.lines) {
    if (left <= 0) break
    shown.push({ ...l, take: Math.min(left, l.chars) })
    left -= l.chars || 1
  }
  // Scrolls a whole line at a time, like a terminal, so no line is ever cut in half.
  const rows = shown.slice(-ROWS)
  let svg = '', cursor = [s.x, 192]
  rows.forEach((l, i) => {
    const y = 192 + i * LINE
    if (l.code && l.take) svg += rect(s.x, y, COL, LINE, '#19191B')
    const x0 = s.x + (l.code ? 12 : 0)
    let n = l.take, end = x0
    for (const r of l.runs) {
      if (n <= 0) break
      const t = r.t.slice(0, n)
      n -= r.t.length
      svg += text(r.f, t, x0 + r.x, y + 23, SIZE, PAPER)
      end = x0 + r.x + width(r.f, t, SIZE)
    }
    cursor = [end, y]
  })
  if (typed > 0 && typed < s.chars) svg += rect(cursor[0] + 3, cursor[1] + 5, 11, 22, PAPER)
  return svg
}

function frame(t) {
  const clearing = t >= END + HOLD
  // The answers leave in the last CLEAR seconds, so the loop's last frame meets its empty first one.
  const alpha = clearing ? Math.max(0, 1 - (t - END - HOLD) / (CLEAR - 1 / FPS)) : 1
  let svg = rect(0, 0, W, H, INK)
  svg += rect(40, 24, W - 80, 60, '#19191B') + text(mono, '>', 60, 62, 24, ASH) + text(medium, data.question, 90, 62, 24, PAPER)
  svg += rect(599, 108, 2, 414, '#2A2A2C')
  let moving = ''
  for (const s of sides) {
    const typed = Math.min(s.chars, Math.max(0, Math.floor((t - START) * speed)))
    const done = typed === s.chars && !clearing
    let x = s.x
    if (s.mascot) {
      const name = done ? 'shut' : 'side'
      svg += `<svg x="${x - 13}" y="96" width="84" height="84" viewBox="0 0 256 256">${faces[name]}</svg>`
      x += 74
    }
    svg += text(semibold, s.name, x, 164, 34, PAPER)
    const count = String(Math.round((s.words * typed) / s.chars))
    const label = text(medium, 'words', s.x + COL - width(medium, 'words', 24), 164, 24, ASH)
    const num = text(semibold, count, s.x + COL - width(medium, 'words', 24) - 10 - width(semibold, count, 56), 164, 56,
      done && s.mascot ? HALO : PAPER)
    moving += num + label + body(s, typed)
  }
  svg += `<g opacity="${alpha}">${moving}</g>`
  svg += rect(40, 540, W - 80, 2, '#2A2A2C') + text(semibold, 'Same model. Fewer TED Talks.', 40, 576, 24, PAPER)
  if (t >= END) {
    const { vanilla, installed, tasks } = data.average
    const caption = `Average of ${tasks} tasks: ${vanilla} vs ${installed} words`
    svg += `<g opacity="${alpha}">${text(medium, caption, W - 40 - width(medium, caption, 22), 576, 22, ASH)}</g>`
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${svg}</svg>`
}

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'fewer-words-'))
const png = (t) => new Resvg(frame(t)).render().asPng()
const frames = Math.round(TOTAL * FPS)
for (let i = 0; i < frames; i++) fs.writeFileSync(path.join(tmp, `${String(i).padStart(4, '0')}.png`), png(i / FPS))
fs.writeFileSync(path.join(readme, 'fewer-words.png'), png(END + HOLD - 0.1))
execFileSync('ffmpeg', ['-v', 'error', '-y', '-framerate', String(FPS), '-i', path.join(tmp, '%04d.png'), '-filter_complex',
  'scale=1000:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle',
  '-loop', '0', path.join(readme, 'fewer-words.gif')])
fs.rmSync(tmp, { recursive: true })
console.log(`${frames} frames, ${TOTAL}s at ${FPS} fps`)
