import { api, art, h, money } from './shared.js'

const page = document.getElementById('page')
let token = '', skus = new Map()
const call = (path, method, body) => api(path, { method, body, headers: { Authorization: 'Bearer ' + token } })

function signIn(message) {
  const email = h('input', { id: 'e', type: 'email', autocomplete: 'username' }), pw = h('input', { id: 'p', type: 'password', autocomplete: 'current-password' })
  const form = h('form', { class: 'sign' }, h('h1', {}, 'Staff sign-in'), h('label', { for: 'e' }, 'Email'), email, h('label', { for: 'p' }, 'Password'), pw, message && h('p', { class: 'bad', role: 'alert', style: 'margin-top:1rem' }, message), h('button', { class: 'main mid', style: 'margin-top:1.2rem' }, 'Sign in'))
  form.addEventListener('submit', async e => { e.preventDefault(); try { token = (await api('/auth/token', { method: 'POST', body: new URLSearchParams({ username: email.value, password: pw.value }) })).access_token; draw() } catch (x) { signIn(x.message) } })
  page.replaceChildren(form)
}
async function act(path, body) { let m; try { await call(path, 'POST', body) } catch (x) { m = x.message } await draw(m) }

async function draw(message) {
  let sales, orders, low, all
  try { [sales, orders, low, all] = await Promise.all([call('/staff/sales'), call('/staff/orders'), call('/staff/low-stock'), api('/products?size=100')]) } catch (x) { return signIn(x.status === 401 ? 'Please sign in again.' : x.message) }
  all.items.forEach(p => { skus.set(p.id, p.sku); skus.set(p.name, p.sku) })
  const next = { new: ['packed', 'Pack'], packed: ['shipped', 'Ship'] }, top = sales.best_sellers[0]?.sold ?? 1
  page.replaceChildren(
    h('header', {}, h('span', { class: 'brand' }, 'Pebblewick'), h('button', { class: 'quiet', onclick: () => { token = ''; signIn() } }, 'Sign out')),
    message ? h('p', { class: 'bad', role: 'alert', style: 'margin-bottom:18px' }, message) : '',
    h('div', { class: 'cols' },
      h('div', {}, h('section', { class: 'panel money' }, h('div', {}, h('p', {}, `Sales in ${sales.days} days`), h('strong', {}, money(sales.revenue_cents).replace(/\B(?=(\d{3})+(?!\d))/g, ','))), h('div', {}, h('b', {}, sales.orders), 'orders')),
        h('section', { class: 'panel' }, h('h2', {}, 'Orders'), orders.map(o => h('div', { class: 'o' }, h('span', { class: 'thumbs' }, o.items.slice(0, 2).map(i => art(skus.get(i.product_id)))),
          h('span', {}, h('b', {}, o.customer_name), h('small', {}, o.items.map(i => `${i.quantity} × ${i.name}`).join(', '))), h('b', {}, money(o.total_cents)), h('span', { class: 'st ' + o.status }, o.status),
          next[o.status] ? h('button', { class: 'act', onclick: () => act(`/staff/orders/${o.id}/status`, { status: next[o.status][0] }) }, next[o.status][1]) : h('span'))))),
      h('div', { class: 'right' },
        h('section', { class: 'panel' }, h('h2', {}, 'Best sellers'), sales.best_sellers.map(b => h('div', { class: 'best' }, art(skus.get(b.name)), h('span', {}, h('b', {}, b.name), h('i', { style: `width:${b.sold / top * 100}%` })), h('b', {}, b.sold)))),
        h('section', { class: 'panel' }, h('h2', {}, 'Running low'), low.length ? low.map(p => h('div', { class: 'low' }, art(p.sku), h('span', {}, h('b', {}, p.name), h('small', {}, p.stock ? `${p.stock} left` : 'Sold out')), h('button', { onclick: () => act(`/products/${p.id}/stock`, { change: 10, reason: 'New delivery' }) }, 'Add 10'))) : h('p', { class: 'lead' }, 'Everything is well stocked.')))))
}
signIn()
