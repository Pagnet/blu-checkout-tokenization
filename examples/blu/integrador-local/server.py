#!/usr/bin/env python3
"""Backend do integrador (exemplo local).

Serve a página, o SDK (dist/ do repositório) e repassa a cobrança à API de checkout da Blu
(Pagnet), com o token de acesso só no servidor. Configuração por variáveis de ambiente:

  API_MODE        pagnet (padrão) ou borda
  PAGNET_URL      pagnet: padrão http://localhost:3000; borda: https://api-hlg.blu.com.br
  CLIENT_UUID     pagnet: client do Pagnet que identifica o lojista (na borda o client sai do token)
  ACCESS_TOKEN    token de acesso de um usuário com a role `user` nesse client
  MALGA_API_KEY   chave de API do merchant (tokenização, vai ao navegador)
  MALGA_CLIENT_ID client id do merchant (tokenização, vai ao navegador)
  PORT            padrão 5300
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
SDK = os.path.join(HERE, '..', '..', '..', 'dist', 'index.js')
API_MODE = os.environ.get('API_MODE', 'pagnet')
PAGNET_URL = os.environ.get('PAGNET_URL', 'http://localhost:3000').rstrip('/')
CLIENT_UUID = os.environ.get('CLIENT_UUID', '')
ACCESS_TOKEN = os.environ['ACCESS_TOKEN']

if API_MODE == 'borda':
    CREATE_URL = f'{PAGNET_URL}/b2b/checkout'
    SESSION_URL = f'{PAGNET_URL}/b2b/checkout/3ds/sessions'
    FIND_URL = f'{PAGNET_URL}/b2b/checkout'
else:
    CREATE_URL = f'{PAGNET_URL}/api/checkout/charge/{CLIENT_UUID}'
    SESSION_URL = f'{PAGNET_URL}/api/checkout/three_d_secure/sessions/{CLIENT_UUID}'
    FIND_URL = f'{PAGNET_URL}/api/checkout/charge'


def checkout_headers():
    return {
        'Authorization': f'Bearer {ACCESS_TOKEN}',
        'Accept': 'application/json; version=1',
        'Content-Type': 'application/json',
        'User-Agent': 'integrador-local/1.0',
    }


def call_checkout(url, body=None):
    request = urllib.request.Request(url, data=body, headers=checkout_headers(), method='POST' if body else 'GET')

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, content_type='application/json'):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path

        if path == '/':
            with open(os.path.join(HERE, 'index.html'), 'rb') as page:
                return self.send(200, page.read(), 'text/html; charset=utf-8')

        if path == '/retorno':
            page = b'<p style="font-family:system-ui">Desafio concluido. Pode fechar esta aba e voltar ao checkout.</p>'
            return self.send(200, page, 'text/html; charset=utf-8')

        if path == '/sdk/index.js':
            with open(SDK, 'rb') as sdk:
                return self.send(200, sdk.read(), 'text/javascript')

        if path == '/config':
            config = {'apiKey': os.environ['MALGA_API_KEY'], 'clientId': os.environ['MALGA_CLIENT_ID']}
            return self.send(200, json.dumps(config).encode())

        if path.startswith('/api/charge/'):
            charge_id = path.rsplit('/', 1)[1]
            query = '' if API_MODE == 'borda' else '?' + urllib.parse.urlencode({'client_uuid': CLIENT_UUID})
            status, body = call_checkout(f'{FIND_URL}/{charge_id}{query}')
            return self.send(status, body)

        self.send(404, b'{"error":"not_found"}')

    def do_POST(self):
        routes = {'/api/charge': CREATE_URL, '/api/3ds/session': SESSION_URL}
        url = routes.get(urllib.parse.urlparse(self.path).path)

        if url is None:
            return self.send(404, b'{"error":"not_found"}')

        length = int(self.headers.get('Content-Length', 0))
        status, body = call_checkout(url, self.rfile.read(length))
        self.send(status, body)

    def log_message(self, fmt, *args):
        print('[integrador]', fmt % args)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5300))
    print(f'Integrador local em http://localhost:{port} (modo {API_MODE}, checkout: {CREATE_URL})')
    ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()
