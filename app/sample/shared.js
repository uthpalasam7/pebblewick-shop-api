// Small helpers shared by the sample shop and the staff page. Both only talk to the API.
export const money = c => '$' + (c / 100).toFixed(2).replace(/\.00$/, '')

/** Build an element. Text is always added as text, never as HTML. */
export function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag)
  for (const [k, v] of Object.entries(props)) k.startsWith('on') ? e.addEventListener(k.slice(2), v) : v === true ? e.setAttribute(k, '') : v !== false && v != null && e.setAttribute(k, v)
  e.append(...kids.flat().filter(k => k != null && k !== false))
  return e
}

export async function api(path, { method = 'GET', body, headers = {} } = {}) {
  const form = body instanceof URLSearchParams
  const r = await fetch(path, { method, headers: { ...(body && !form ? { 'Content-Type': 'application/json' } : {}), ...headers }, body: body && !form ? JSON.stringify(body) : body })
  const data = await r.json().catch(() => ({}))
  if (!r.ok) throw Object.assign(new Error(typeof data.detail === 'string' ? data.detail : 'Please check what you typed.'), { status: r.status })
  return data
}

const TILE = { MUG: '#ffd9d2', BOWL: '#ffe3a6', BOARD: '#d5ecdb', CANDLE: '#e3d7ff', THROW: '#ffe3a6', VASE: '#d5e6fb', LAMP: '#e3d7ff', LANTERN: '#ffd9d2' }
const DRAW = {
  MUG: '<path d="M137 84h14a24 24 0 0 1 0 52h-16" fill="none" stroke="#2f5fc4" stroke-width="13" stroke-linecap="round"/><path d="M52 66h90v66a28 28 0 0 1-28 28H80a28 28 0 0 1-28-28z" fill="#3f78e0"/><path d="M52 66h90v24c-14 10-24-4-38 4s-28 6-52-2z" fill="#1f418f"/><ellipse cx="97" cy="66" rx="45" ry="10" fill="#5b3421"/><path d="M66 104v32" stroke="#fff" stroke-opacity=".45" stroke-width="7" stroke-linecap="round"/>',
  BOWL: '<path d="M34 88h132c0 42-26 70-66 70s-66-28-66-70z" fill="#f4ead9"/><path d="M34 88h132c0 8-1 15-3 22-20 8-30-6-52 2s-46 8-74-2c-2-7-3-14-3-22z" fill="#c98f52"/><ellipse cx="100" cy="88" rx="66" ry="15" fill="#e2c79f"/><ellipse cx="100" cy="90" rx="52" ry="9" fill="#a8713a"/><rect x="76" y="154" width="48" height="10" rx="5" fill="#c98f52"/>',
  BOARD: '<g transform="rotate(14 100 100)"><rect x="60" y="54" width="80" height="116" rx="16" fill="#b9743a"/><rect x="88" y="22" width="24" height="42" rx="12" fill="#b9743a"/><circle cx="100" cy="35" r="5" fill="#d5ecdb"/><path d="M76 66c4 34-4 60 2 92M100 72c-6 30 6 50 0 86M123 66c-4 34 5 56-1 92" stroke="#8f5526" stroke-width="4" fill="none" stroke-linecap="round"/></g>',
  CANDLE: '<path d="M100 30c12 15 15 22 15 30a15 15 0 0 1-30 0c0-8 6-15 15-30z" fill="#ffb01f"/><path d="M100 48c5 7 6 10 6 13a6 6 0 0 1-12 0c0-3 2-6 6-13z" fill="#fff3cf"/><path d="M100 74v14" stroke="#33215c" stroke-width="4"/><rect x="58" y="86" width="84" height="80" rx="14" fill="#6d3bf0"/><path d="M58 100a14 14 0 0 1 14-14h56a14 14 0 0 1 14 14v6H58z" fill="#fbeedd"/><rect x="74" y="120" width="52" height="28" rx="6" fill="#fff"/><path d="M84 134h32" stroke="#6d3bf0" stroke-width="5" stroke-linecap="round"/>',
  THROW: '<rect x="38" y="112" width="124" height="40" rx="16" fill="#c43d55"/><rect x="38" y="82" width="124" height="40" rx="16" fill="#e4566d"/><rect x="38" y="52" width="124" height="40" rx="16" fill="#f47a8a"/><path d="M58 52v100M82 52v100" stroke="#fff" stroke-opacity=".65" stroke-width="7"/><path d="M50 152v14M66 152v14M82 152v14M98 152v14M114 152v14M130 152v14M146 152v14" stroke="#c43d55" stroke-width="5" stroke-linecap="round"/>',
  VASE: '<path d="M100 74C92 48 74 40 62 24M100 74c0-26 6-38 4-58M100 74c6-22 22-28 36-40" stroke="#3b7d58" stroke-width="5" fill="none" stroke-linecap="round"/><g fill="#4fa377"><ellipse cx="62" cy="26" rx="9" ry="16" transform="rotate(-38 62 26)"/><ellipse cx="104" cy="20" rx="9" ry="16"/><ellipse cx="136" cy="34" rx="9" ry="16" transform="rotate(48 136 34)"/><ellipse cx="82" cy="50" rx="7" ry="13" transform="rotate(-55 82 50)"/></g><path d="M84 70h32c-2 18 26 30 26 58 0 26-18 42-42 42s-42-16-42-42c0-28 28-40 26-58z" fill="#d9683c"/><path d="M61 118c26 9 52 9 78 0" stroke="#fbeedd" stroke-width="6" fill="none"/><path d="M59 132c26 9 56 9 82 0" stroke="#fbeedd" stroke-width="3" fill="none"/>',
  LAMP: '<path d="M62 92L82 34h36l20 58z" fill="#ffb01f"/><path d="M62 92L82 34h12L82 92z" fill="#ffd36e"/><ellipse cx="100" cy="92" rx="38" ry="7" fill="#fff3cf"/><path d="M100 98v56" stroke="#9a6a14" stroke-width="8"/><path d="M118 98v22" stroke="#9a6a14" stroke-width="3"/><circle cx="118" cy="123" r="5" fill="#9a6a14"/><rect x="66" y="150" width="68" height="16" rx="8" fill="#c98a1b"/>',
  LANTERN: '<path d="M74 56a26 26 0 0 1 52 0" fill="none" stroke="#2b1259" stroke-width="7"/><path d="M70 54h60l10 16H60z" fill="#3a1a78"/><rect x="64" y="70" width="72" height="84" rx="6" fill="#ffe9b5"/><path d="M100 92c10 13 12 18 12 24a12 12 0 0 1-24 0c0-6 5-12 12-24z" fill="#ff9d1f"/><rect x="88" y="128" width="24" height="26" rx="3" fill="#fff"/><path d="M64 70v84M136 70v84" stroke="#3a1a78" stroke-width="7"/><rect x="58" y="150" width="84" height="14" rx="6" fill="#3a1a78"/>',
}
const kind = sku => (sku || '').split('-')[0]
export function art(sku, cls = 'tile') {
  const box = h('span', { class: cls, 'aria-hidden': 'true', style: `background:${TILE[kind(sku)] ?? '#ece6f7'}` })
  // Safe: this markup is only ever one of the fixed drawings above.
  box.innerHTML = `<svg viewBox="0 0 200 200"><ellipse cx="100" cy="168" rx="58" ry="9" fill="#2b1259" opacity=".12"/>${DRAW[kind(sku)] ?? '<rect x="52" y="62" width="96" height="96" rx="12" fill="#6d3bf0"/>'}</svg>`
  return box
}
