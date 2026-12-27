import { execFileSync } from 'node:child_process'
import { writeFileSync } from 'node:fs'

const today = new Date().toISOString().slice(0, 10)
const months = Array.from({ length: 12 }, (_, i) => {
  const d = new Date(today.slice(0, 7) + '-01T00:00:00Z')
  d.setUTCMonth(d.getUTCMonth() - 11 + i)
  return d.toISOString().slice(0, 7)
})
const days = new Map()
const counts = months.map(() => 0)
const headers = { Accept: 'application/vnd.github+json' }
if (process.env.GITHUB_TOKEN) headers.Authorization = 'Bearer ' + process.env.GITHUB_TOKEN

async function search(first, last) {
  const url = new URL('https://api.github.com/search/commits')
  url.searchParams.set('q', 'author:sunflower224234 is:public author-date:' + first + '..' + last)
  url.searchParams.set('per_page', '100')
  const res = await fetch(url, { headers })
  if (!res.ok) throw Error('GitHub Search HTTP ' + res.status + ': ' + await res.text())
  const data = await res.json()
  if (!data.incomplete_results && data.items.length === data.total_count)
    return data.items.map(entry => new Date(entry.commit.author.date).toISOString().slice(0, 10))

  // Search can time out or cap a result page. Split into disjoint UTC dates.
  if (first === last) throw Error('Incomplete public commit search on ' + first)
  const middle = new Date((Date.parse(first) + Date.parse(last)) / 2)
  const earlier = await search(first, middle.toISOString().slice(0, 10))
  middle.setUTCDate(middle.getUTCDate() + 1)
  return earlier.concat(await search(middle.toISOString().slice(0, 10), last))
}

const dates = await search(months[0] + '-01', today)
const total = dates.length
for (const day of dates) {
  const month = months.indexOf(day.slice(0, 7))
  if (month === -1 || day > today) throw Error('Unexpected author date ' + day)
  days.set(day, days.has(day) ? days.get(day) + 1 : 1)
  counts[month]++
}
console.log({months, counts, total, days: days.size})
const ink = '#412e36'
const red = '#a3364e'
const muted = '#785b60'
const max = Math.max(1, ...counts)
function chart(mobile) {
  const width = mobile ? 660 : 1200
  const height = mobile ? 458 : 320
  const left = mobile ? 36 : 54
  const right = width - left
  const start = mobile ? left : 437
  const step = (right - start) / 12
  const baseline = height - 64
  const bars = counts.map((n, i) => {
    const x = start + step * (i + 0.5)
    const h = n / max * (mobile ? 106 : 118)
    const y = baseline - h
    const bar = n === 0
      ? '<circle cy="-4" r="4" fill="#e2c9be"/>'
      : `<rect y="${-h}" x="-12" width="24" height="${h}" rx="4" fill="${n === max ? red : '#d58a91'}"/>
         <text y="${y-baseline-11}" fill="${ink}" font-size="${mobile ? 24 : 20}">${n}</text>`
    return `<g transform="translate(${x} ${baseline})" text-anchor="middle">
      ${bar}<text y="36" font-size="${mobile ? 22 : 19}" fill="${muted}">${months[i].slice(5)}</text></g>`
  }).join('')
  const period = months[0].replace('-', '.') + ' — ' + months[11].replace('-', '.')
  const countY = mobile ? 170 : 204
  const descY = mobile ? 211 : 249
  const gap = mobile ? 301 : 176
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
  <title>公开仓库默认分支提交 · ${period} UTC · ${total} 次 · ${days.size} 天</title>
  <style>text{font-family:Consolas,monospace}.cn{font-family:"Microsoft YaHei","PingFang SC",sans-serif}.serif{font-family:Georgia,serif;font-style:italic}</style>
  <rect width="100%" height="100%" fill="#fff9f0"/>
  <g fill="${red}"><text x="${left}" y="58" class="serif" font-size="34">01</text>
  <text class="cn" x="${left+62}" y="57" font-size="31" font-weight="bold" letter-spacing="2">提交手记</text>
  ${mobile ? '' : '<text x="279" y="55" font-size="19" letter-spacing="3">COMMIT LOG</text>'}</g>
  <text x="${right}" y="55" font-size="${mobile?22:20}" text-anchor="end" fill="${muted}">${period} · UTC</text>
  <path d="M${left} 80H${right}" stroke="#bf9f92" stroke-width="1.2"/>
  <g fill="${red}" font-size="78" class="serif">
    <text x="${left}" y="${countY}" class="serif">${total}</text>
    <text x="${left+gap}" y="${countY}" class="serif">${days.size}</text>
  </g>
  <g fill="${ink}" font-size="${mobile?26:23}">
    <text class="cn" x="${left}" y="${descY}">公开提交</text>
    <text class="cn" x="${left+gap}" y="${descY}">提交天数</text>
  </g>
  <path d="M${start} ${baseline+2}H${right}" stroke="#d4bbae"/>
  ${bars}
</svg>\n`
}
writeFileSync('assets/commits.svg', chart(false))
writeFileSync('assets/commits-mobile.svg', chart(true))

execFileSync('python', ['.github/snake.py'], {
  input: JSON.stringify({first: months[0] + '-01', last: today, days: Object.fromEntries(days)})
})
