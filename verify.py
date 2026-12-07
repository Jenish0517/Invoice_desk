"""Pass synthetic files through the HTTP handler and the browser's review checks."""
import io
import json
import subprocess
from pathlib import Path

from app import HOST, Handler

ROOT = Path(__file__).resolve().parent


class MemoryConnection:
    def __init__(self, request):
        self.input = io.BytesIO(request)
        self.output = io.BytesIO()

    def makefile(self, *_args):
        return self.input

    def sendall(self, data):
        self.output.write(data)

    def settimeout(self, _timeout):
        pass


class QuietHandler(Handler):
    def log_message(self, *_args):
        pass


def request(path, data=None):
    headers = f'GET {path} HTTP/1.0\r\nHost: {HOST}\r\n'
    if data is not None:
        headers = f'POST {path} HTTP/1.0\r\nHost: {HOST}\r\nOrigin: http://{HOST}\r\n'
        headers += f'Content-Type: application/octet-stream\r\nContent-Length: {len(data)}\r\n'
    connection = MemoryConnection((headers + '\r\n').encode() + (data or b''))
    QuietHandler(connection, ('127.0.0.1', 0), None)
    head, body = connection.output.getvalue().split(b'\r\n\r\n', 1)
    return int(head.split()[1]), body


def verify():
    for path in ['/', '/app.js', '/style.css', '/sample']:
        assert request(path)[0] == 200, path
    assert request('/extract', b'junk')[0] == 400
    assert request('/extract', b'%PDF-broken')[0] == 422
    results = {}
    for fixture in sorted((ROOT / 'fixtures').glob('0*')):
        status, body = request('/extract', fixture.read_bytes())
        assert status == 200, body
        result = json.loads(body)
        print(f'POST /extract   {fixture.name:28} {result["method"]:8} '
              f'{result["fields"]["number"]} · {len(result["items"])} line(s)', flush=True)
        results[fixture.name[:2]] = result
    subprocess.run(['node', '-e', """
const assert = require('node:assert/strict');
const {checks} = require('./static/app.js');
const results = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const expected = {
  vendor: 'Northbridge Office Supply', number: 'NB-1042', issued: '2026-11-13',
  due: '2026-12-13', subtotal: '60.00', tax: '12.00', total: '72.00', currency: 'GBP'
};
const run = (id, history = [], corrections = {}) => {
  const {fields, items, hash} = results[id];
  return checks({...fields, ...corrections}, items, hash, history);
};
const issue = (id, pattern, history = []) => {
  const match = run(id, history).find(item => pattern.test(item));
  assert.ok(match, id + ': ' + pattern);
  console.log('Review check    ' + match);
};
assert.deepEqual(results['01'].fields, expected);
assert.deepEqual(results['01'].items.map(({description, quantity, unit, amount}) =>
  [description, quantity, unit, amount]), [
  ['Recycled paper', '3', '12.00', '36.00'], ['Lever arch files', '4', '6.00', '24.00']
]);
assert.deepEqual(run('01'), []);
console.log('Review check    Clean invoice balances; source confirmation is still required in the UI.');
issue('02', /VAT differs/);
assert.deepEqual(run('02', [], {total: '72.00'}), []);
issue('03', /Invoice date is missing/);
assert.match(results['03'].evidence.issued, /04.05.2026/);
const history = [{hash: results['01'].hash, key: JSON.stringify(['northbridgeofficesupply', 'nb1042'])}];
assert.notEqual(results['01'].hash, results['04'].hash);
issue('01', /exact file/, history);
issue('04', /vendor and invoice number/, history);
assert.deepEqual(results['05'].fields, {...expected, number: 'NB-1045'});
assert.deepEqual(run('05'), []);
assert.match(results['05'].issues.join(), /AI OCR/);
console.log('Review check    Skewed JPEG balances; OCR prompts source comparison.');
issue('06', /Due date is missing/);
issue('06', /Line amounts do not add up/);
assert.match(results['07'].issues.join(), /Conflicting values for total/);
console.log('Review check    Competing totals trigger a source-review warning.');
"""], input=json.dumps(results), text=True, cwd=ROOT, check=True)
    print('Verification passed.', flush=True)


if __name__ == '__main__':
    verify()
