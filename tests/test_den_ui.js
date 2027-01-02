// Exercise the list controls without a browser or network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('app.js', 'utf8');
const render = source.slice(source.indexOf('function denUpdated('), source.indexOf('function renderDenMeta(')) + source.slice(source.indexOf('$("den-search").addEventListener'), source.indexOf('function renderAccounts('));
const elements = Object.fromEntries(['den-search', 'den-sort', 'den-order', 'den-prev', 'den-next', 'den-page', 'den-list'].map(id => [id, {
  value: '', disabled: false, textContent: '', innerHTML: '',
  addEventListener(event, fn) { this[event] = fn; },
}]));
elements['den-sort'].value = 'name';
elements['den-order'].value = 'asc';
const dens = Array.from({length: 12}, (_, i) => ({name: `den-${String(i).padStart(2, '0')}`, snapshots: i, head: null, verify_problems: []}));
const context = {document: {querySelectorAll: () => []}, $: id => elements[id], esc: String,
  t: (key, vars = {}) => key === 'pageInfo' ? `${vars.page}/${vars.pages}/${vars.total}` : key,
  openDen: () => {}, cache: {dens}, denPage: 1, DEN_PAGE_SIZE: 10};
vm.createContext(context);
vm.runInContext(render, context);
context.renderDens(dens);
assert.equal(elements['den-page'].textContent, '1/2/12');
assert.equal(elements['den-prev'].disabled, true);
assert.match(elements['den-list'].innerHTML, /den-00/);
assert.doesNotMatch(elements['den-list'].innerHTML, /den-10/);
elements['den-next'].click();
assert.equal(elements['den-page'].textContent, '2/2/12');
assert.equal(elements['den-next'].disabled, true);
assert.match(elements['den-list'].innerHTML, /den-10/);
elements['den-sort'].value = 'snapshots';
elements['den-order'].value = 'desc';
elements['den-sort'].change();
assert.equal(elements['den-page'].textContent, '1/2/12');
assert.ok(elements['den-list'].innerHTML.indexOf('den-11') < elements['den-list'].innerHTML.indexOf('den-10'));
context.renderDens([]);
assert.equal(elements['den-page'].textContent, '1/1/0');
assert.equal(elements['den-next'].disabled, true);

// Filtering resets pagination, ignores case and whitespace, and preserves sorting.
elements['den-search'].value = ' DEN-1 ';
elements['den-search'].input();
assert.equal(elements['den-page'].textContent, '1/1/2');
assert.equal(elements['den-next'].disabled, true);
assert.match(elements['den-list'].innerHTML, /den-11/);
assert.doesNotMatch(elements['den-list'].innerHTML, /den-09/);
assert.ok(elements['den-list'].innerHTML.indexOf('den-11') < elements['den-list'].innerHTML.indexOf('den-10'));
elements['den-search'].value = 'missing';
elements['den-search'].input();
assert.equal(elements['den-page'].textContent, '1/1/0');
assert.match(elements['den-list'].innerHTML, /noDens/);
elements['den-search'].value = '';
elements['den-search'].input();
assert.equal(elements['den-page'].textContent, '1/2/12');

// Update order combines with search, pagination, ties and missing dates.
dens.forEach((d, i) => { d.head = i < 10 ? {time: `2026-12-${String(i + 1).padStart(2, '0')}T00:00:00Z`, message: ''} : null; });
dens[1].head.time = dens[0].head.time;
assert.equal(context.denUpdated({head: {time: '2026-02-30T00:00:00Z'}}), null);
assert.equal(context.denUpdated({head: null}), null);
elements['den-sort'].value = 'updated';
elements['den-order'].value = 'desc';
elements['den-sort'].change();
assert.ok(elements['den-list'].innerHTML.indexOf('den-09') < elements['den-list'].innerHTML.indexOf('den-00'));
assert.ok(elements['den-list'].innerHTML.indexOf('den-00') < elements['den-list'].innerHTML.indexOf('den-01'));
elements['den-next'].click();
assert.match(elements['den-list'].innerHTML, /den-10/);
elements['den-order'].value = 'asc';
elements['den-order'].change();
assert.equal(elements['den-page'].textContent, '1/2/12');
assert.ok(elements['den-list'].innerHTML.indexOf('den-00') < elements['den-list'].innerHTML.indexOf('den-09'));
elements['den-search'].value = 'DEN-1';
elements['den-search'].input();
assert.equal(elements['den-page'].textContent, '1/1/2');
assert.ok(elements['den-list'].innerHTML.indexOf('den-10') < elements['den-list'].innerHTML.indexOf('den-11'));
