for (const picker of document.querySelectorAll('[data-category-picker]')) {
  const full = picker.querySelector('[name]');
  const group = picker.querySelector('[data-category-group]');
  const child = picker.querySelector('[data-category-child]');
  const groups = new Map(Array.from(full.querySelectorAll('optgroup'), g => [g.label, g]));
  group.add(new Option('Choose category', ''));
  for (const label of groups.keys()) group.add(new Option(label, label));
  for (const option of full.children) {
    if (option.tagName === 'OPTION' && option.value) group.add(new Option(option.text, option.value));
  }
  function showSelection() {
    const selected = full.selectedOptions[0];
    const branch = selected.closest('optgroup');
    group.value = branch ? branch.label : selected.value;
    child.replaceChildren(new Option('Choose subcategory', group.value));
    if (branch) {
      for (const option of branch.children) {
        if (option.value !== group.value) child.add(new Option(option.text, option.value));
      }
    }
    child.disabled = !branch;
    child.value = selected.value;
  }
  function saveChoice(value) {
    full.value = value;
    full.dispatchEvent(new Event('change', {bubbles: true}));
  }
  full.addEventListener('change', showSelection);
  group.addEventListener('change', () => saveChoice(group.value));
  child.addEventListener('change', () => saveChoice(child.value));
  showSelection();
  window.addEventListener('pageshow', showSelection);
  picker.querySelector('[data-category-complete]').hidden = true;
  picker.querySelector('[data-category-controls]').hidden = false;
}
