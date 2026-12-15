// static/script.js
// Small UI helpers: search filter, dynamic order items, subtle animations

// Client-side table search (name column) for medicines
document.addEventListener('DOMContentLoaded', () => {
  // Apply fade-in animation to main content
  const main = document.querySelector('main');
  if (main) {
    main.style.opacity = 0;
    setTimeout(() => {
      main.style.transition = 'opacity 400ms ease';
      main.style.opacity = 1;
    }, 50);
  }

  const searchInput = document.getElementById('searchInput');
  const medTable = document.getElementById('medTable');
  if (searchInput && medTable) {
    searchInput.addEventListener('input', () => {
      const term = searchInput.value.toLowerCase();
      medTable.querySelectorAll('tbody tr').forEach(row => {
        const nameCell = row.querySelector('td:first-child');
        const text = (nameCell?.textContent || '').toLowerCase();
        row.style.display = text.includes(term) ? '' : 'none';
      });
    });
  }
});

// Clone a rendered row so both forms keep their original stock and quantity rules.
function addItemRow(containerId) {
  const container = document.getElementById(containerId);
  const row = container.firstElementChild.cloneNode(true);
  row.querySelector('input').value = row.querySelector('input').defaultValue;
  const select = row.querySelector('select');
  select.selectedIndex = Array.from(select.options).findIndex(option => !option.disabled);
  container.appendChild(row);
  select.focus();
}

function removeItemRow(btn) {
  const row = btn.closest('.item-row, .po-item-row');
  if (row.parentElement.childElementCount > 1) row.remove();
}
