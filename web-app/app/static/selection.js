const query = document.querySelector('input[type=search]')
const subject = document.querySelector('#subject')
const only = document.querySelector('#only')
const rows = [...document.querySelectorAll('article')]
const normalize = s => s.toLowerCase().replace(/[^a-z0-9]/g, '')
function filter() {
  const terms = query.value.toLowerCase().trim().split(/\s+/).map(normalize)
  let count = 0, sections = 0
  for (const row of rows) {
    const text = normalize(row.dataset.search) + normalize(row.dataset.code.replace(/-[A-Z]+/, ''))
    row.hidden = (subject.value && row.dataset.subject !== subject.value) ||
      (only.checked && !row.querySelector('[type=checkbox]').checked) || !terms.every(term => text.includes(term))
    if (!row.hidden) {
      count++
      sections += row.querySelectorAll('.section').length
    }
  }
  document.querySelector('#count').textContent = count + (count === 1 ? ' course, ' : ' courses, ') + sections + (sections === 1 ? ' section' : ' sections')
  document.querySelector('#none').hidden = count > 0
}
query.addEventListener('input', filter)
subject.addEventListener('change', filter)
only.addEventListener('change', filter)
document.querySelector('#clear').onclick = document.querySelector('#all').onclick = () => {
  query.value = subject.value = ''
  only.checked = false
  filter()
  query.focus()
}
const key = 'afterSelection'
const pending = JSON.parse(sessionStorage.getItem(key) || 'null')
if (pending) {
  sessionStorage.removeItem(key)
  query.value = pending.query
  subject.value = pending.subject
  only.checked = pending.only
}
filter()
if (pending) {
  const focusRow = rows.find(row => row.dataset.code === pending.focus)
  if (focusRow && !focusRow.hidden) focusRow.querySelector('input[type=checkbox]').focus({preventScroll:true})
  window.scrollTo(0,pending.scroll)
}
for (const row of rows) {
  row.querySelector('input[type=checkbox]').onchange = e => {
    sessionStorage.setItem(key, JSON.stringify({
      scroll: window.scrollY, query: query.value, subject: subject.value, only: only.checked, focus: row.dataset.code
    }))
    e.target.form.requestSubmit()
  }
}
window.addEventListener('pageshow', e => {
  if (e.persisted) window.location.reload()
})
