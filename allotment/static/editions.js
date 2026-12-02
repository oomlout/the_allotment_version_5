document.addEventListener('click', async event => {
  const titleButton = event.target.closest('[data-copy-title]');
  if (titleButton) {
    const status = titleButton.parentElement.querySelector('[data-edition-status]');
    try {
      await navigator.clipboard.writeText(titleButton.dataset.copyTitle);
      status.textContent = 'Saved title copied.';
    } catch {
      status.textContent = 'Copy unavailable. Select the title above.';
    }
    return;
  }
  const button = event.target.closest('[data-edition-copy]');
  if (!button) return;
  const status = button.parentElement.querySelector('[data-edition-status]');
  try {
    const response = await fetch(button.dataset.editionCopy);
    if (!response.ok) throw new Error();
    const body = await response.json();
    await navigator.clipboard.write([new ClipboardItem({
      'text/html': new Blob([body.html], {type: 'text/html'}),
      'text/plain': new Blob([body.plain], {type: 'text/plain'})
    })]);
    status.textContent = 'Saved body copied. Paste it into the editor.';
  } catch {
    status.textContent = 'Copy unavailable. Download the draft for its Markdown and HTML.';
  }
});

const guide = document.querySelector('[data-edition-guide]');
if (guide) {
  const form = guide.closest('form');
  const refreshGuide = () => {
    const url = new URL(guide.href);
    url.searchParams.set('format_mode', form.elements.format_mode.value);
    url.searchParams.set('selection', '1');
    url.searchParams.delete('destinations');
    for (const key of new FormData(form).getAll('destinations')) url.searchParams.append('destinations', key);
    guide.href = url.toString();
  };
  form.addEventListener('change', refreshGuide);
  refreshGuide();
}
document.querySelector('[data-platform-text-form]')?.addEventListener('input',event=>{
  const editor=event.target.closest('[data-copy-editor]');
  if(editor)editor.closest('[data-platform-copy]').querySelector('[name=platforms]').checked=true;
});
