const menu = document.querySelector('#menu')
menu.onclick = () => menu.setAttribute('aria-expanded', String(document.querySelector('nav').classList.toggle('open')))
const confirmField = document.querySelector('[name=confirm]')
if (confirmField) {
  confirmField.form.oninput = () => confirmField.setCustomValidity(
    confirmField.value === confirmField.form.elements.password.value ? '' : 'Паролі не збігаються')
}
document.querySelectorAll('textarea,input[name=name]').forEach(field => {
  field.oninput = () => field.setCustomValidity(field.value.trim() ? '' : 'Введіть текст')
})
const dialog = document.querySelector('dialog')
for (const button of document.querySelectorAll('.remove button')) {
  button.onclick = () => {
    dialog.querySelector('#target').textContent = button.dataset.title
    dialog.querySelector('#cancel').onclick = () => dialog.close()
    dialog.querySelector('#yes').onclick = () => button.form.requestSubmit()
    dialog.showModal()
  }
}
