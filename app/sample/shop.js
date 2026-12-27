import { api, art, h, money } from './shared.js'

const $ = id => document.getElementById(id)
const sheet = $('sheet')
let category = '', products = new Map(), bag = new Map(), key = '', timer = 0

const total = () => [...bag].reduce((t, [id, q]) => t + products.get(id).price_cents * q, 0)
const pieces = () => [...bag.values()].reduce((a, b) => a + b, 0)
function show(...kids) { clearInterval(timer); sheet.replaceChildren(h('div', {}, ...kids)); sheet.hidden = false; sheet.scrollTop = 0; $('bar').hidden = true }
function close() { clearInterval(timer); sheet.hidden = true; refresh() }
const back = (label = 'Back to shop') => h('button', { class: 'quiet', style: 'align-self:flex-start', onclick: close }, label)

function refresh() {
  $('count').textContent = pieces()
  $('bar').hidden = !pieces() || !sheet.hidden
  $('bar').replaceChildren(h('span', {}, `See bag (${pieces()})`), h('span', {}, money(total())))
}
async function load() {
  const page = await api('/products?size=100' + (category ? '&category=' + encodeURIComponent(category) : ''))
  page.items.forEach(p => products.set(p.id, p))
  $('grid').replaceChildren(...page.items.map(p => h('button', { class: 'item', disabled: p.stock === 0, onclick: () => open(p) }, art(p.sku), h('b', {}, p.name),
    h('span', {}, money(p.price_cents), p.stock <= 5 && h('small', {}, p.stock ? `Only ${p.stock} left` : 'Sold out')))))
  $('cats').replaceChildren(...['', 'kitchen', 'home', 'lighting'].map(c => h('button', { 'aria-pressed': String(c === category), onclick: () => { category = c; load() } }, c || 'All')))
}
function open(p) {
  let q = 1
  const n = h('b', {}, '1'), sum = h('span', {}, money(p.price_cents))
  const set = v => { q = Math.min(p.stock, Math.max(1, v)); n.textContent = q; sum.textContent = money(p.price_cents * q) }
  show(back(), art(p.sku, 'big'), h('h1', {}, p.name), h('p', { class: 'lead' }, p.stock <= 5 ? `Only ${p.stock} left` : 'In stock'),
    h('div', { class: 'qty' }, h('button', { 'aria-label': 'One less', onclick: () => set(q - 1) }, '−'), n, h('button', { 'aria-label': 'One more', onclick: () => set(q + 1) }, '+')), h('div', { class: 'grow' }),
    h('button', { class: 'main', onclick: () => { bag.set(p.id, Math.min(p.stock, (bag.get(p.id) ?? 0) + q)); key = ''; close() } }, 'Add to bag', sum))
}
function showBag() {
  if (!bag.size) return show(back(), h('h1', {}, 'Your bag is empty'), h('p', { class: 'lead' }, 'Add something you like from the shop.'))
  const name = h('input', { id: 'name', autocomplete: 'name' }), email = h('input', { id: 'email', type: 'email', autocomplete: 'email' }), err = h('p', { class: 'bad', role: 'alert', hidden: true, style: 'margin-top:1rem' })
  const go = h('button', { class: 'main', style: 'margin-top:1rem' }, 'Place order', h('span', {}, money(total())))
  const form = h('form', { novalidate: true, style: 'display:contents' }, h('label', { for: 'name' }, 'Name'), name, h('label', { for: 'email' }, 'Email'), email, err, h('div', { class: 'grow' }), go)
  form.addEventListener('submit', async e => {
    e.preventDefault(); go.disabled = true; err.hidden = true
    key ||= crypto.randomUUID()                 // one key per order, kept for retries
    try {
      const o = await api('/orders', { method: 'POST', headers: { 'Idempotency-Key': key }, body: { customer_name: name.value, customer_email: email.value, items: [...bag].map(([product_id, quantity]) => ({ product_id, quantity })) } })
      const first = products.get([...bag.keys()][0]); bag.clear(); key = ''; placed(o, first)
    } catch (x) {
      go.disabled = false
      if (x.status === 409) { const p = [...bag.keys()].map(i => products.get(i)).find(p => x.message.includes(p.name)); soldOut(x.message, p) } else { err.textContent = x.message; err.hidden = false }
    }
  })
  show(back(), h('h1', {}, 'Your bag'), h('div', { style: 'margin:.6rem 0' }, [...bag].map(([id, q]) => { const p = products.get(id); return h('div', { class: 'row' }, art(p.sku), h('div', {}, h('b', {}, p.name), h('small', {}, `Quantity ${q}`)), h('b', {}, money(p.price_cents * q))) })), form)
}
function placed(o, p) {
  const steps = h('ol', { class: 'steps' })
  const draw = s => steps.replaceChildren(...['new', 'packed', 'shipped'].map((k, i, a) => h('li', { class: i <= a.indexOf(s) ? 'on' : '' }, ['Received', 'Packed', 'Shipped'][i])))
  draw(o.status)
  show(art(p?.sku, 'big'), h('h1', {}, 'Order placed'), h('p', { class: 'lead' }, "It's yours. We'll pack it soon."), h('div', { class: 'code' }, h('span', {}, 'Order ', h('b', {}, o.code)), h('b', {}, money(o.total_cents))), steps, h('div', { class: 'grow' }), h('button', { class: 'main mid', onclick: () => { close(); load() } }, 'Keep shopping'))
  timer = setInterval(() => api('/orders/' + o.code).then(x => draw(x.status), () => {}), 3000)
}
async function soldOut(message, p) {
  if (p) bag.delete(p.id)
  key = ''
  show(art(p?.sku, 'big gone'), h('h1', {}, message.includes('sold out') ? 'Just sold out' : 'Not enough left'), h('p', { class: 'lead' }, message + ' Nothing was ordered.'), h('div', { class: 'grow' }), h('button', { class: 'main mid', onclick: () => { close(); load() } }, 'See other products'))
}
$('hero').replaceChildren(art('LAMP-DESK', '').firstChild)
$('bag').onclick = $('bar').onclick = showBag
load().then(refresh)
