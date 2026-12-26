/* Progressive enhancement only: every form works unchanged without this file.
   It announces that a submitted form is in progress and ignores a second submit. */
(() => {
  'use strict';
  const RELEASE_MS = 20000;
  const status = document.createElement('p');
  status.className = 'form-progress';
  status.setAttribute('role', 'status');
  document.body.append(status);
  const release = form => {
    form.removeAttribute('aria-busy');
    status.textContent = '';
  };
  document.addEventListener('submit', event => {
    const form = event.target;
    if (event.defaultPrevented) return;
    if (form.getAttribute('aria-busy') === 'true') {
      event.preventDefault();
      return;
    }
    form.setAttribute('aria-busy', 'true');
    status.textContent = form.method === 'post' ? 'در حال ارسال؛ لطفاً صبر کنید…' : 'در حال بارگذاری…';
    // A stopped navigation or a download never replaces the page.
    window.setTimeout(release, RELEASE_MS, form);
  });
  // Returning with the back button can restore this page exactly as it was left.
  window.addEventListener('pageshow', event => {
    if (event.persisted) document.querySelectorAll('form[aria-busy]').forEach(release);
  });
})();
