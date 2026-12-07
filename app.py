"""Loopback invoice review server. Requires Poppler and Tesseract English data."""
import hashlib
import json
import re
import subprocess
import tempfile
import unicodedata
from datetime import datetime
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIMIT = 10 * 1024 * 1024
HOST = '127.0.0.1:8765'
AMOUNT = r'(?:GBP\s*|£\s*)?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}'
ROW = re.compile(rf'^(.+?)\s+(\d+(?:\.\d+)?)\s+({AMOUNT})\s+({AMOUNT})$')


def money(value):
    return Decimal(re.sub(r'GBP|£|,|\s', '', value))


def normalize_date(value):
    for pattern in ('%Y-%m-%d', '%d %b %Y', '%d %B %Y', '%d/%m/%Y'):
        try:
            parsed = datetime.strptime(value, pattern).date()
            if pattern == '%d/%m/%Y' and parsed.day <= 12:
                return ''
            return parsed.isoformat()
        except ValueError:
            continue
    return ''


def extract(text):
    lines = [' '.join(line.split()) for line in text.splitlines() if line.strip()]
    fields, evidence, issues, items = {}, {}, [], []
    labels = {
        'vendor': r'(?:vendor|supplier|from)\s*:',
        'number': r'invoice\s*(?:no\.?|number|#)\s*[:#]?',
        'issued': r'(?:invoice|issue) date\s*:',
        'due': r'(?:due date|payment due)\s*:',
        'subtotal': r'(?:subtotal|net total)\s*:',
        'tax': r'(?:vat|tax)(?: total)?\s*:',
        'total': r'(?:grand total|invoice total|total amount|amount due|total)\s*:',
    }
    for key, label in labels.items():
        matches = [(line, match.group(1)) for line in lines
                   if (match := re.fullmatch(label + r'\s*(.+)', line, re.I))]
        if not matches:
            fields[key] = ''
            continue
        evidence[key], value = matches[0]
        if len({match[1] for match in matches}) > 1:
            issues.append(f'Conflicting values for {key}. Check the source.')
        if key in ('subtotal', 'tax', 'total'):
            value = str(money(value.upper())) if re.fullmatch(AMOUNT, value.upper()) else ''
        if key in ('issued', 'due'):
            value = normalize_date(value)
        fields[key] = value

    if not fields['vendor']:
        fields['vendor'] = next(iter(lines), '')
        if fields['vendor']:
            evidence['vendor'] = fields['vendor']
            issues.append('Vendor inferred from the first line.')
    fields['currency'] = 'GBP' if re.search(r'£|\bGBP\b', text, re.I) else ''
    if re.search(r'[$€]|\b(?:USD|EUR|CAD|AUD)\b', text, re.I):
        fields['currency'] = ''
        issues.append('Currency is unsupported or mixed. The review supports GBP.')
    for line in lines:
        match = ROW.fullmatch(line)
        if match:
            description, quantity, unit, amount = match.groups()
            items.append(dict(description=description, quantity=quantity,
                              unit=str(money(unit)), amount=str(money(amount)), source=line))
    return fields, evidence, issues, items


def run(*command):
    completed = subprocess.run(command, capture_output=True, check=True, timeout=15)
    return completed.stdout.decode('utf-8', errors='replace')


def read_invoice(data):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'invoice'
        path.write_bytes(data)
        if data.startswith(b'%PDF-'):
            info = run('pdfinfo', str(path))
            match = re.search(r'^Pages:\s+(\d+)', info, re.M)
            if not match:
                raise ValueError('The PDF page count could not be read.')
            pages = int(match[1])
            if pages > 5:
                raise ValueError('Upload a PDF of five pages or fewer.')
            texts, methods = [], set()
            for page in range(1, pages + 1):
                content = run('pdftotext', '-f', str(page), '-l', str(page),
                              '-layout', str(path), '-')
                if len(re.findall(r'\w', content)) >= 25:
                    methods.add('PDF text')
                else:
                    output = Path(folder) / 'page'
                    run('pdftoppm', '-f', str(page), '-l', str(page), '-scale-to', '2400',
                        '-singlefile', '-gray', '-png', str(path), str(output))
                    content = run('tesseract', str(output.with_suffix('.png')), 'stdout', '--psm', '6')
                    methods.add('AI OCR')
                texts.append(content)
            return '\n'.join(texts), ' + '.join(sorted(methods))
        if data.startswith((b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff')):
            return run('tesseract', str(path), 'stdout', '--psm', '6'), 'AI OCR'
        raise ValueError('Upload a PDF, PNG or JPEG invoice.')


def analyze(data):
    text, method = read_invoice(data)
    fields, evidence, issues, items = extract(text)
    if 'OCR' in method:
        issues.append('AI OCR was used. Compare amounts, dates and invoice number with the original.')
    return dict(fields=fields, evidence=evidence, issues=issues, items=items,
                text=text, method=method, hash=hashlib.sha256(data).hexdigest())


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, media):
        self.send_response(status)
        self.send_header('Content-Type', media)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; object-src blob:; img-src 'self' blob:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(content)

    def json(self, status, result):
        self.respond(status, json.dumps(result).encode(), 'application/json')

    def do_GET(self):
        assets = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
                  '/style.css': ('style.css', 'text/css')}
        if self.headers.get('Host') != HOST:
            return self.json(403, {'error': 'Open Invoice Desk at http://' + HOST})
        if self.path in assets:
            name, media = assets[self.path]
            self.respond(200, (ROOT / 'static' / name).read_bytes(), media + '; charset=utf-8')
        elif self.path == '/sample':
            self.respond(200, (ROOT / 'fixtures' / '01-clean.pdf').read_bytes(), 'application/pdf')
        else:
            self.json(404, {'error': 'Page not found.'})

    def do_POST(self):
        if self.path != '/extract':
            return self.json(404, {'error': 'Page not found.'})
        if (self.headers.get('Host') != HOST or self.headers.get('Origin') != f'http://{HOST}'
                or self.headers.get('Content-Type') != 'application/octet-stream'):
            return self.json(403, {'error': 'Open Invoice Desk locally and upload from the page.'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= LIMIT:
                raise ValueError('Choose a non-empty file of 10 MB or less.')
            self.connection.settimeout(15)
            data = self.rfile.read(size)
            if len(data) != size:
                raise ValueError('Upload ended early. Try again.')
            self.json(200, analyze(data))
        except ValueError as error:
            self.json(400, {'error': str(error)})
        except (subprocess.SubprocessError, OSError):
            self.json(422, {'error': 'The invoice could not be read. Try an unlocked, clearer copy.'})


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 8765), Handler) as server:
        print(f'Invoice Desk is ready at http://{HOST}', flush=True)
        server.serve_forever()
