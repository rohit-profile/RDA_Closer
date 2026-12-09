
const $ = id => document.getElementById(id);

let items = [];

const say = message => {
  $('status').textContent = message;
  $('stats').dataset.msg = message;
};

// --------------------------------------
// UPLOAD: ZIP, FOLDER, BEFORE, AFTER
// --------------------------------------

$('uploads').addEventListener('change', async e => {
  const input = e.target;

  if (!input.files || !input.files.length) return;

  const data = new FormData();

  for (const file of input.files) {
    data.append(
      input.name,
      file,
      file.webkitRelativePath || file.name
    );
  }

  say('Uploading and processing photos...');

  try {
    const response = await fetch('/scan', {
      method: 'POST',
      body: data
    });

    const result = await response.json();

    if (!response.ok || result.error) {
      throw new Error(result.error || 'Upload failed.');
    }

    if (!Array.isArray(result.items)) {
      throw new Error('Invalid response from server.');
    }

    items.push(...result.items);

    say(
      `${result.items.length} photos uploaded successfully. ` +
      `${result.skipped || 0} files skipped.`
    );

    show();

  } catch (error) {
    say('Upload failed: ' + error.message);
  }

  input.value = '';
});

// --------------------------------------
// STATISTICS
// --------------------------------------

function stats() {

  const missing = items.filter(i => !i.num).length;

  const check = items.filter(
    i => i.num && i.status === 'check'
  ).length;

  const has = kind => new Set(
    items
      .filter(i => i.kind === kind && i.num)
      .map(i => Number(i.num))
  );

  const before = has('before');
  const after = has('after');

  const noAfter = [...before].filter(n => !after.has(n));
  const noBefore = [...after].filter(n => !before.has(n));

  $('stats').textContent =
    `${items.length} photos | ` +
    `No number: ${missing} | ` +
    `Doubtful: ${check} | ` +
    `Missing After: ${noAfter.join(', ') || '-'} | ` +
    `Missing Before: ${noBefore.join(', ') || '-'}`;
}

// --------------------------------------
// DISPLAY PHOTOS
// --------------------------------------

function show() {

  const box = $('photos');

  box.textContent = '';

  const byNum = $('sort').value === 'num';

  const list = [...items].sort((x, y) => {

    const kindSort = x.kind.localeCompare(y.kind);

    if (kindSort !== 0) return kindSort;

    if (byNum) {
      return (x.num || 999999) - (y.num || 999999);
    }

    return x.name.localeCompare(y.name);
  });

  for (const item of list) {

    if ($('only').checked && item.status === 'ok') {
      continue;
    }

    const card = document.createElement('div');

    card.className =
      'photo ' +
      (item.num
        ? (item.status === 'check' ? 'check' : '')
        : 'missing');

    const img = document.createElement('img');

    img.src = 'data:image/jpeg;base64,' + item.thumb;
    img.alt = item.name || 'Photo';

    const controls = document.createElement('div');

    const numberInput = document.createElement('input');

    numberInput.type = 'number';
    numberInput.min = '1';
    numberInput.placeholder = item.suggest
      ? item.suggest + '?'
      : 'No.';

    numberInput.value = item.num || '';

    const select = document.createElement('select');

    select.innerHTML = `
      <option value="before">Before</option>
      <option value="after">After</option>
    `;

    select.value = item.kind;

    const del = document.createElement('button');

    del.type = 'button';
    del.textContent = '✕';

    controls.append(numberInput, select, del);

    const filename = document.createElement('p');

    filename.textContent = item.name || '';

    card.append(img, filename, controls);

    // Number update
    numberInput.oninput = () => {

      item.num = Number(numberInput.value) || null;

      item.status = item.num ? 'ok' : 'none';

      card.className =
        'photo ' + (item.num ? '' : 'missing');

      stats();
    };

    // Enter moves to next number input
    numberInput.onkeydown = event => {

      if (event.key === 'Enter') {

        const all = [
          ...document.querySelectorAll('#photos input[type="number"]')
        ];

        all[all.indexOf(numberInput) + 1]?.focus();
      }
    };

    // Before / After change
    select.onchange = () => {

      item.kind = select.value;

      stats();
    };

    // Delete
    del.onclick = () => {

      items = items.filter(x => x !== item);

      show();
    };

    // Zoom
    img.onclick = () => card.classList.toggle('zoom');

    box.append(card);
  }

  stats();
}

// --------------------------------------
// FILTERS
// --------------------------------------

$('only').onchange = show;

$('sort').onchange = show;

// --------------------------------------
// APPLY SUGGESTIONS
// --------------------------------------

$('suggest').onclick = () => {

  let count = 0;

  for (const item of items) {

    if (!item.num && item.suggest) {

      item.num = item.suggest;

      item.status = 'ok';

      count++;
    }
  }

  show();

  say(count + ' suggested numbers applied. Please verify.');
};

// --------------------------------------
// RECHECK NUMBERS
// --------------------------------------

$('recheck').onclick = async () => {

  try {

    const response = await fetch('/validate', {
      method: 'POST',

      headers: {
        'Content-Type': 'application/json'
      },

      body: JSON.stringify(items)
    });

    if (!response.ok) {
      throw new Error(await response.text());
    }

    items = await response.json();

    show();

    say('Numbers re-checked.');

  } catch (error) {

    say('Re-check failed: ' + error.message);
  }
};

// --------------------------------------
// PREVIEW / PPT / PDF
// --------------------------------------

async function make(what) {

  if (!items.length) {
    return say('Please upload photos first.');
  }

  const missing = items.filter(i => !i.num).length;

  if (
    missing &&
    !confirm(
      missing +
      ' photos have no number and will NOT appear in the report. Continue?'
    )
  ) {
    return;
  }

  const data = new FormData($('settings'));

  data.append(
    'items',
    JSON.stringify(
      items.map(({ id, kind, num }) => ({
        id,
        kind,
        num
      }))
    )
  );

  say(
    what === 'preview'
      ? 'Creating preview...'
      : 'Generating ' + what.toUpperCase() + '...'
  );

  try {

    const response = await fetch('/make/' + what, {
      method: 'POST',
      body: data
    });

    if (!response.ok) {

      const message = await response.text();

      throw new Error(message);
    }

    if (what === 'preview') {

      const pages = await response.json();

      if (!Array.isArray(pages) || pages.length === 0) {
        throw new Error('No preview pages returned by server.');
      }

      const preview = $('pv');

      preview.textContent = '';

      pages.forEach((page, index) => {

        const wrapper = document.createElement('div');

        wrapper.className = 'preview-page';

        const heading = document.createElement('p');

        heading.textContent = 'Page ' + (index + 1);

        const image = document.createElement('img');

        image.src = 'data:image/jpeg;base64,' + page;

        image.alt = 'Report page ' + (index + 1);

        wrapper.append(heading, image);

        preview.append(wrapper);
      });

      preview.scrollIntoView({
        behavior: 'smooth',
        block: 'start'
      });

    } else {

      const blob = await response.blob();

      const url = URL.createObjectURL(blob);

      const link = document.createElement('a');

      const location =
        $('settings').elements.namedItem('location').value || 'Store';

      link.href = url;

      link.download =
        location.replace(/[^\w\- ]/g, '_') +
        '_RDA_Closer.' + what;

      document.body.append(link);

      link.click();

      link.remove();

      setTimeout(() => URL.revokeObjectURL(url), 30000);
    }

    say('Done successfully.');

  } catch (error) {

    say('Generation failed: ' + error.message);
  }
}

// --------------------------------------
// BUTTONS
// --------------------------------------

for (const type of ['preview', 'pptx', 'pdf']) {

  $(type).onclick = () => make(type);
}

// --------------------------------------
// CLEAR
// --------------------------------------

$('clear').onclick = async () => {

  items = [];

  $('pv').textContent = '';

  $('photos').textContent = '';

  try {
    await fetch('/clear', { method: 'POST' });
  } catch (error) {
    console.error(error);
  }

  show();

  say('All photos cleared.');
};

// --------------------------------------
// INITIALIZE
// --------------------------------------

show();
