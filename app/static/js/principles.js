function collectPrincipleForm(form) {
  const checks = {};
  form.querySelectorAll('input[data-check]').forEach((input) => {
    checks[input.dataset.check] = input.checked;
  });
  return {
    why_hold: form.querySelector('[name="why_hold"]').value,
    story_changed: form.querySelector('[name="story_changed"]').checked,
    story_note: form.querySelector('[name="story_note"]').value,
    status_before: form.querySelector('[name="status_before"]').value,
    status_search: form.querySelector('[name="status_search"]').value,
    status_fundamentals: form.querySelector('[name="status_fundamentals"]').value,
    status_avoid: form.querySelector('[name="status_avoid"]').value,
    status_hold: form.querySelector('[name="status_hold"]').value,
    checks,
  };
}

async function savePrincipleForm(form) {
  const ticker = form.dataset.ticker;
  const msg = form.querySelector('.principle-msg');
  msg.textContent = '保存中…';
  try {
    const response = await fetch(`/api/principles/${encodeURIComponent(ticker)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(collectPrincipleForm(form)),
    });
    if (!response.ok) {
      msg.textContent = '保存失败，请稍后重试。';
      return;
    }
    msg.textContent = '已保存';
  } catch (err) {
    msg.textContent = '保存失败，请稍后重试。';
  }
}

document.addEventListener('submit', (event) => {
  const form = event.target.closest('form.principle-form');
  if (!form) return;
  event.preventDefault();
  savePrincipleForm(form);
});
