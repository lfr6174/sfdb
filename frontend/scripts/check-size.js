// Runs after every build. Fails it, and so the deploy, when opening the home
// page would download more than 100 KB of code. The site stays light on purpose.
import { readFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'

const LIMIT_KB = 100
const DIST = new URL('../dist/', import.meta.url)

const html = readFileSync(new URL('index.html', DIST), 'utf8')
const assets = [...html.matchAll(/(?:src|href)="\/(assets\/[^"]+)"/g)].map((match) => match[1])
if (!assets.length) throw new Error('No assets found in dist/index.html; update this script.')

const bytes = ['index.html', ...assets]
  .map((file) => gzipSync(readFileSync(new URL(file, DIST))).length)
  .reduce((sum, size) => sum + size, 0)
const kb = Math.round(bytes / 1000)

console.log(`Home page: ${kb} KB (limit ${LIMIT_KB} KB)`)
if (kb > LIMIT_KB) process.exit(1)
