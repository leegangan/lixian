# 一键本地启动脚本（需 Python 3.10+）
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "==> Checking Python..."
PYTHON=$(command -v python3.10 || command -v python3 || echo "")
if [ -z "$PYTHON" ]; then
    echo "ERROR: Python 3.10+ not found. Install it or use Docker instead."
    exit 1
fi
echo "    Using: $PYTHON ($($PYTHON --version))"

echo "==> Setting up virtual environment..."
if [ ! -d ".venv" ]; then
    $PYTHON -m venv .venv
fi
source .venv/bin/activate

echo "==> Installing dependencies..."
pip install --upgrade pip -q
pip install paddlepaddle==3.1.0 -q
pip install -r requirements.txt -q

echo "==> Starting server..."
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
