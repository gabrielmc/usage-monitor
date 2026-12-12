#!/usr/bin/env bash
# Instala o AI Usage Monitor numa venv local (Ubuntu/Linux).
set -euo pipefail
cd "$(dirname "$0")"

command -v python3 >/dev/null || { echo "instale o python3"; exit 1; }
python3 -c 'import venv' 2>/dev/null || { echo "rode: sudo apt install python3-venv"; exit 1; }

python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -m playwright install chromium   # navegador usado pelos coletores

[ -f config.toml ] || cp config.example.toml config.toml

cat <<'EOF'

Instalado. Próximos passos:
  1. Edite config.toml (principalmente a url da JetBrains).
  2. Faça login uma vez em cada site:
       .venv/bin/python main.py login copilot
       .venv/bin/python main.py login jetbrains
  3. Teste:   .venv/bin/python main.py check
  4. Rode:    .venv/bin/python main.py
EOF
