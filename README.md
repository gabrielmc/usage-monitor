# AI Usage Monitor

Mini tela que mostra, numa lista com barras, o consumo das suas ferramentas de IA:

- **Cotas**: GitHub Copilot Business, JetBrains AI, Antigravity e Codex. Verde até 70%, amarelo até 90%, vermelho acima disso.
- **Tokens por agente**: Claude Code, OpenCode e Codex, com os modelos usados, por dia, 7 dias ou mês. Os dados vêm do ai-memory.

A tela se atualiza sozinha a cada 30 segundos. Cada coletor roda no seu próprio intervalo e grava o histórico em SQLite.

## De onde vem cada número

| Item | Como é lido | Observação |
|---|---|---|
| GitHub Copilot Business | Playwright na página de uso do Copilot nas configurações do GitHub | As APIs oficiais de consumo por usuário são só para donos da organização e administradores do enterprise. Como usuário, você vê pela página. |
| JetBrains AI | Playwright na página de conta (`air.jetbrains.cloud/.../account`) | Lê "18.86 / 20 monthly credits used" e "Renews on ...". |
| Antigravity | Manual: botão ✎ na tela ou `main.py set` | Não há página nem API pública com a cota. Informe o "% left" de Model → View Usage. |
| Codex | Arquivos locais `~/.codex/sessions/**/rollout-*.jsonl` | Mostra as janelas de 5 h e semanal. É um formato não oficial: se mudar, a tela mostra erro em vez de número errado. |
| Tokens por agente | Banco do ai-memory, somente leitura | Precisa do ai-memory com os hooks instalados. "Total" = entrada nova + saída; o cache aparece à parte. |

## Instalação (Ubuntu)

```bash
cd ai-usage-monitor
bash install.sh                 # cria .venv, instala dependências e o Chromium do Playwright
nano config.toml                # ajuste a url da JetBrains (copie da barra do navegador)
```

## Login (uma vez por site)

O navegador abre visível. Entre na conta, espere a página de consumo aparecer, volte ao terminal e tecle Enter.

```bash
.venv/bin/python main.py login copilot
.venv/bin/python main.py login jetbrains
```

A sessão fica num perfil próprio em `~/.local/share/ai-usage-monitor/profiles/<id>` (permissão 700). Nenhuma senha vai para o `config.toml`. Quando o login expirar, a tela avisa: "login necessário: python main.py login <id>".

## Uso

```bash
.venv/bin/python main.py check          # roda todos os coletores uma vez e imprime o resultado
.venv/bin/python main.py                # sobe o monitor e abre a mini janela
.venv/bin/python main.py run --no-window  # só o servidor (abra http://127.0.0.1:8585)
.venv/bin/python main.py set antigravity 35 --reset "em 3d 18h"   # 35% restante
```

A mini janela abre como app do Chrome/Chromium (sem abas, 480×860). Sem Chrome, abre no navegador padrão.

## Se um site mudar o layout

```bash
.venv/bin/python main.py probe jetbrains   # imprime o texto da página
```

Ajuste o `pattern` da cota no `config.toml`. Ele é uma expressão regular com os grupos `(?P<used>...)` e `(?P<limit>...)`, ou só `(?P<percent>...)`. Não precisa mexer no código.

## Iniciar junto com o Ubuntu (opcional)

```bash
mkdir -p ~/.config/autostart
cat > ~/.config/autostart/ai-usage-monitor.desktop <<EOF
[Desktop Entry]
Type=Application
Name=AI Usage Monitor
Exec=$PWD/.venv/bin/python $PWD/main.py
Path=$PWD
X-GNOME-Autostart-enabled=true
EOF
```

## Acrescentar outra ferramenta

Adicione um bloco `[[quota]]` no `config.toml`. Para uma página web, use `collector = "playwright"` com `url` e `pattern`. Para algo sem página, use `collector = "manual"`. Para uma fonte nova (uma API, por exemplo), crie `app/collectors/<nome>.py` com uma função `collect(quota) -> dict` e registre em `app/collectors/__init__.py`.

## Estrutura

```
ai-usage-monitor/
├── main.py                  # CLI: run, check, login, probe, set
├── config.example.toml      # copie para config.toml
├── install.sh
├── requirements.txt
└── app/
    ├── config.py            # leitura do config e caminhos
    ├── db.py                # histórico SQLite (~/.local/share/ai-usage-monitor/monitor.sqlite)
    ├── scheduler.py         # roda os coletores em segundo plano
    ├── server.py            # FastAPI: /, /api/status, /api/refresh, /api/manual/{id}
    ├── tokens.py            # tokens por agente e modelo (ai-memory)
    ├── static/index.html    # a tela
    └── collectors/
        ├── playwright_page.py   # páginas logadas (Copilot, JetBrains)
        ├── codex_local.py       # limites do Codex
        ├── manual.py            # valores informados à mão
        └── common.py            # regex e números (1.900 / 18,86 / 1,234.5)
```

## Cuidados

- O Playwright usa a **sua** sessão para ler as **suas** páginas, em intervalos longos (10 a 15 min). Não diminua demais o intervalo, para não sobrecarregar os sites.
- O servidor escuta só em `127.0.0.1`. Não exponha a porta na rede: a tela mostra dados da sua conta.
- Se a empresa tiver regra sobre automação de navegador em portais corporativos, confirme antes de usar.
