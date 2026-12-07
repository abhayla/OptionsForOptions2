import fs from 'node:fs'
const src = fs.readFileSync(process.argv[2], 'utf8')
const m = src.match(/export function isOutcome[\s\S]*?\n}\n/)
const isOutcome = new Function(m[0].replace('export ', '') + '; return isOutcome')()
for (const s of ['COMPUTED','FROM_ENTRIES','NOT_CONNECTED','REFUSED']) console.log(s, isOutcome({state: s}))
