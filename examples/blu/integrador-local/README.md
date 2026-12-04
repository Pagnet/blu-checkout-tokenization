# Integrador local

Exemplo de um lojista integrado ao checkout da Blu no ambiente de homologação. Um checkout básico
com dois modos, escolhidos no topo da página: **Antifraude** e **3DS**. Os campos já vêm
preenchidos com dados que geram uma cobrança válida; para testar outro resultado, mude o campo
que decide (por exemplo, o final do CPF).

A página usa o SDK (`dist/` deste repositório) para tokenizar o cartão e o backend do integrador
(`server.py`) chama a API de checkout (Pagnet) com o token de acesso só no servidor.

```
navegador ── SDK ──► Malga (token do cartão)
navegador ──► server.py ── Bearer ──► Pagnet /api/checkout/...
                  /api/3ds/session   → sessão 3DS
                  /api/charge        → cobrança (POST) e consulta (GET /api/charge/:id)
```

## Como rodar

Com o SDK compilado (`pnpm build`):

```sh
CLIENT_UUID=<client do Pagnet> \
ACCESS_TOKEN=<token de um usuário com a role user no client> \
MALGA_API_KEY=<chave de API do merchant> \
MALGA_CLIENT_ID=<client id do merchant> \
PAGNET_URL=<url do Pagnet; padrão http://localhost:3000> \
python3 examples/blu/integrador-local/server.py
```

Para apontar para a borda de homologação (sem `CLIENT_UUID`, o client é inferido do token):

```sh
API_MODE=borda PAGNET_URL=https://api-hlg.blu.com.br \
ACCESS_TOKEN=<token> MALGA_API_KEY=<chave> MALGA_CLIENT_ID=<client id> \
python3 examples/blu/integrador-local/server.py
```

No modo `borda` as rotas são `POST /b2b/checkout`, `GET /b2b/checkout/{id}` e
`POST /b2b/checkout/3ds/sessions`.

Abra http://localhost:5300. A página mostra o cartão a digitar nos campos seguros (a Malga não
permite preenchê-los por script) e consulta a cobrança a cada 5 segundos até sair de `pending`.

## Fluxo de cada modo

- **Antifraude:** token do cartão → cobrança com `fraud_analysis` → consulta.
- **3DS:** token do cartão → sessão 3DS → coleta de dispositivo (POST do JWT na `collect_url`,
  num iframe oculto, esperando o aviso da Cardinal) → cobrança com `three_d_secure` → consulta.
  Se a cobrança pedir desafio, a página abre uma nova aba com o POST do JWT na `challenge_url`
  (e mostra um botão para reabrir, caso o navegador bloqueie a aba). Conclua o desafio nela; a
  `redirect_url` aponta para `/retorno`, que só avisa que pode fechar a aba.

## O que mudar para testar outros resultados

| Quero testar | Mude |
|---|---|
| Antifraude pendente (aprova ou reprova depois de ~2 min) | CPF terminado em `0` (aprova) ou `9` (reprova) |
| Análise que falha, com erro ou reprovada | CPF terminado em `2`, `3` ou `5` |
| Cartão recusado | cartão terminado em `2` (não autorizado), `3` (expirado), `5` (bloqueado) |
| 3DS com desafio | cartão `4456530000001096` |
| 3DS sem sucesso | cartão `4456530000001013` ou portador `FAILED` |

Mais casos e o resultado esperado de cada um: README do `ms-checkout-gateway`.
