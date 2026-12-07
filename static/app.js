const definitions = {
  vendor: 'Vendor', number: 'Invoice number', issued: 'Invoice date',
  due: 'Due date', currency: 'Currency', subtotal: 'Subtotal',
  tax: 'VAT', total: 'Invoice total'
};
const itemFields = {description: 'Description', quantity: 'Quantity', unit: 'Unit price', amount: 'Amount'};
const ledgerKey = 'invoice-desk-approvals-v1';

function cents(value) {
  return /^\d{1,12}\.\d{2}$/.test(value) ? BigInt(value.replace('.', '')) : null;
}

function identity(fields) {
  const normalize = value => value.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
  return JSON.stringify([normalize(fields.vendor), normalize(fields.number)]);
}

function checks(fields, items, hash, ledger) {
  const issues = [];
  for (const [key, label] of Object.entries(definitions)) {
    if (!fields[key].trim()) issues.push(label + ' is missing or could not be read.');
  }
  if (fields.currency && fields.currency !== 'GBP') issues.push('Currency must be GBP.');
  for (const key of ['issued', 'due']) {
    const parsed = new Date(fields[key]);
    if (fields[key] && (!/^\d{4}-\d{2}-\d{2}$/.test(fields[key]) ||
        !Number.isFinite(+parsed) || parsed.toISOString().slice(0, 10) !== fields[key])) {
      issues.push(definitions[key] + ' must be a valid date in YYYY-MM-DD format.');
    }
  }
  if (fields.issued && fields.due && fields.due < fields.issued) issues.push('Due date precedes invoice date.');
  const [subtotal, tax, total] = ['subtotal', 'tax', 'total'].map(key => cents(fields[key]));
  if ([subtotal, tax, total].includes(null)) issues.push('Enter subtotal, VAT and total with two decimal places.');
  else if (subtotal + tax !== total) issues.push('Subtotal plus VAT differs from the invoice total.');
  if (total === 0n) issues.push('Invoice total must be greater than zero.');
  if (!items.length) issues.push('No line items were extracted. Enter them from the source.');
  let sum = 0n;
  let allAmountsValid = true;
  items.forEach(({description, quantity, unit, amount}, index) => {
    const price = cents(unit);
    const line = cents(amount);
    const validQuantity = /^\d{1,8}(?:\.\d{1,4})?$/.test(quantity) && Number(quantity) > 0;
    if (!description.trim() || !validQuantity || price === null || line === null) {
      issues.push('Line ' + (index + 1) + ' needs a description, positive quantity and two-decimal prices.');
    } else {
      const digits = BigInt(quantity.replace('.', ''));
      const scale = 10n ** BigInt(quantity.split('.')[1]?.length ?? 0);
      if ((price * digits + scale / 2n) / scale !== line) {
        issues.push('Line ' + (index + 1) + ' amount differs from quantity × unit price.');
      }
    }
    if (line === null) allAmountsValid = false;
    else sum += line;
  });
  if (items.length && allAmountsValid && subtotal !== null && sum !== subtotal) {
    issues.push('Line amounts do not add up to the subtotal.');
  }
  if (ledger.some(entry => entry.hash === hash)) issues.push('This exact file already has a recorded approval.');
  else if (fields.vendor && fields.number && ledger.some(entry => entry.key === identity(fields))) {
    issues.push('This vendor and invoice number already have a recorded approval.');
  }
  return issues;
}

if (typeof module !== 'undefined') module.exports = {checks, definitions};
if (typeof document !== 'undefined') {
  const byId = id => document.getElementById(id);
  const fieldInputs = {};
  let current, approved, previewUrl, request = 0;

  function ledger() {
    const records = JSON.parse(localStorage.getItem(ledgerKey) ?? '[]');
    if (!Array.isArray(records)) throw new Error('Invalid approval history.');
    return records;
  }

  function values() {
    return {
      fields: Object.fromEntries(Object.entries(fieldInputs).map(([key, input]) => [key, input.value.trim()])),
      items: Array.from(byId('items').rows, row => Object.fromEntries(
        Array.from(row.querySelectorAll('input'), input => [input.name, input.value.trim()])))
    };
  }

  function validation(records) {
    const {fields, items} = values();
    return checks(fields, items, current.hash, records);
  }

  function renderStatus() {
    if (!current) return;
    let blockers = [];
    try { blockers = validation(ledger()); }
    catch { blockers = ['Approval history is unavailable in this browser.']; }
    const status = byId('status');
    status.dataset.ready = String(Boolean(approved) || !blockers.length && byId('confirm').checked);
    status.textContent = approved ? 'Review approval recorded' : blockers.length ? 'Needs correction' :
      byId('confirm').checked ? 'Ready to record approval' : current.issues.length ?
        'Needs a human look' : 'Checks passed · verify against the source';
    byId('issues').replaceChildren(...(approved ? [] : [...blockers, ...current.issues]).map(issue => {
      const li = document.createElement('li');
      li.textContent = issue;
      return li;
    }));
    byId('approve').disabled = Boolean(approved) || blockers.length > 0 || !byId('confirm').checked;
    byId('export').disabled = !approved;
  }

  function edited() {
    byId('confirm').checked = false;
    renderStatus();
  }

  function addLine(item = {}) {
    const row = byId('items').insertRow();
    row.title = item.source ?? '';
    for (const [key, label] of Object.entries(itemFields)) {
      const input = document.createElement('input');
      input.name = key;
      input.value = item[key] ?? '';
      input.setAttribute('aria-label', label);
      if (key !== 'description') input.inputMode = 'decimal';
      row.insertCell().append(input);
      input.addEventListener('input', edited);
    }
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'secondary';
    remove.textContent = '×';
    remove.setAttribute('aria-label', 'Remove line');
    remove.addEventListener('click', () => { row.remove(); edited(); });
    row.insertCell().append(remove);
  }

  function reset() {
    current = approved = null;
    byId('review').hidden = byId('document').hidden = true;
    byId('empty').hidden = false;
    byId('saved').textContent = '';
    byId('preview').replaceChildren();
    if (previewUrl) URL.revokeObjectURL(previewUrl);
  }

  async function load(getFile) {
    const id = ++request;
    reset();
    byId('progress').textContent = 'Reading invoice…';
    try {
      const file = await getFile();
      if (!file.size || file.size > 10 * 1024 * 1024) throw new Error('Choose a non-empty file of 10 MB or less.');
      const response = await fetch('/extract', {
        method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: file
      });
      const result = await response.json();
      if (id !== request) return;
      if (!response.ok) throw new Error(result.error);
      current = result;
      byId('filename').textContent = file.name;
      byId('source-text').textContent = result.text;
      const pdf = /\.pdf$/i.test(file.name);
      const media = pdf ? 'application/pdf' : /\.png$/i.test(file.name) ? 'image/png' : 'image/jpeg';
      previewUrl = URL.createObjectURL(new Blob([file], {type: media}));
      const source = document.createElement(pdf ? 'object' : 'img');
      if (pdf) {
        source.data = previewUrl;
        source.type = media;
        source.setAttribute('aria-label', 'Original invoice PDF');
        const link = document.createElement('a');
        link.href = previewUrl;
        link.download = file.name;
        link.textContent = 'Download original PDF';
        source.append(link);
      } else {
        source.src = previewUrl;
        source.alt = 'Original invoice scan';
      }
      byId('preview').append(source);
      byId('progress').textContent = 'Extraction complete · ' + result.method;
      byId('fields').replaceChildren();
      for (const [key, label] of Object.entries(definitions)) {
        const wrapper = document.createElement('label');
        wrapper.className = 'field';
        wrapper.textContent = label;
        const input = document.createElement('input');
        fieldInputs[key] = input;
        input.value = result.fields[key];
        input.addEventListener('input', edited);
        const evidence = document.createElement('small');
        evidence.textContent = result.evidence[key] ?? (input.value ? '' : 'No value extracted');
        wrapper.append(input, evidence);
        byId('fields').append(wrapper);
      }
      byId('items').replaceChildren();
      result.items.forEach(addLine);
      byId('add').disabled = byId('confirm').disabled = false;
      byId('confirm').checked = false;
      byId('empty').hidden = true;
      byId('review').hidden = byId('document').hidden = false;
      renderStatus();
    } catch (error) {
      if (id === request) byId('progress').textContent = error.message;
    }
  }

  byId('file').addEventListener('change', event => {
    const file = event.target.files[0];
    if (file) load(() => file);
    event.target.value = '';
  });
  byId('sample').addEventListener('click', () => load(async () => {
    const response = await fetch('/sample');
    if (!response.ok) throw new Error('Sample invoice is unavailable.');
    return new File([await response.blob()], 'Northbridge sample.pdf');
  }));
  byId('add').addEventListener('click', () => { addLine(); edited(); });
  byId('confirm').addEventListener('change', renderStatus);
  window.addEventListener('storage', renderStatus);
  byId('review').addEventListener('submit', async event => {
    event.preventDefault();
    const invoice = current;
    if (!invoice || approved) return;
    try {
      await navigator.locks.request(ledgerKey, () => {
        if (current !== invoice || approved || !byId('confirm').checked) return;
        const records = ledger();
        if (validation(records).length) return;
        const data = values();
        const approvedAt = new Date().toISOString();
        records.push({key: identity(data.fields), hash: invoice.hash, approvedAt});
        localStorage.setItem(ledgerKey, JSON.stringify(records));
        approved = {...data, approvedAt, sourceSha256: invoice.hash, extractionMethod: invoice.method};
        byId('review').querySelectorAll('input, #add, #items button').forEach(control => {
          control.disabled = true;
        });
        byId('saved').textContent = 'Approval saved in this browser. JSON is ready to download.';
      });
    } catch {
      byId('saved').textContent = 'Approval could not be saved. Check that this browser supports local storage and Web Locks.';
    }
    renderStatus();
  });
  byId('export').addEventListener('click', () => {
    if (!approved) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(approved, null, 2)], {type: 'application/json'}));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'reviewed-invoice.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
}
