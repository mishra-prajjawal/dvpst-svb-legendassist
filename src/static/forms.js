for (const input of document.querySelectorAll('main input[type=password]')) {
  const wrapper = document.createElement('div');
  wrapper.className = 'secret';
  input.before(wrapper);
  const button = document.createElement('button');
  button.type = 'button';
  button.setAttribute('aria-controls', input.id);
  function mask(hidden) {
    input.type = hidden ? 'password' : 'text';
    button.textContent = hidden ? 'Show' : 'Hide';
    button.setAttribute('aria-label', button.textContent + ' ' + input.labels[0].textContent.trim());
  }
  wrapper.append(input, button);
  mask(true);
  button.onclick = () => mask(input.type !== 'password');
}
const confirmation = document.querySelector('#id_password2');
if (confirmation) {
  const first = document.querySelector('#id_password1');
  const hint = document.querySelector('#id_password2_helptext');
  hint.setAttribute('aria-live', 'polite');
  const rules = document.querySelectorAll('#id_password1_helptext li');
  function validate() {
    const value = first.value;
    const mismatch = confirmation.value && confirmation.value !== value;
    confirmation.setCustomValidity(mismatch ? 'Passwords do not match.' : '');
    hint.textContent = !confirmation.value ? 'Repeat your password.' :
      mismatch ? 'Passwords do not match.' : 'Passwords match.';
    hint.classList.toggle('text-brand-orange', !!mismatch);
    rules[1]?.classList.toggle('met', Array.from(value).length >= 8);
    rules[3]?.classList.toggle('met', /[^0-9]/.test(value));
  }
  first.addEventListener('input', validate);
  confirmation.addEventListener('input', validate);
}
for (const button of document.querySelectorAll('[data-actor]')) {
  button.onclick = () => {
    const password = document.querySelector('#id_password');
    document.querySelector('#id_username').value = button.dataset.actor;
    password.value = button.closest('details').dataset.password;
    button.closest('details').open = false;
    password.form.querySelector('[type=submit]').focus();
  };
}
