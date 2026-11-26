#!/usr/bin/env bash
set -euo pipefail
# Deploy Athena to an AWS EC2 instance (Amazon Linux 2023 / Ubuntu).
# Usage: ./scripts/deploy_ec2.sh user@host
HOST="${1:?host required}"
APP_DIR="/opt/athena"
echo "Deploying to $HOST"
ssh "$HOST" "mkdir -p $APP_DIR"
rsync -avz --exclude '.git' --exclude '__pycache__' --exclude '*.db' ./ "$HOST:$APP_DIR/"
ssh "$HOST" "cd $APP_DIR && python3 -m pip install -r requirements.txt && python3 scripts/seed_db.py"
ssh "$HOST" "cd $APP_DIR && sudo tee /etc/systemd/system/athena.service >/dev/null <<'EOF'
[Unit]
Description=Athena WhatsApp Commerce Engine
After=network.target

[Service]
User=ec2-user
WorkingDirectory=/opt/athena
EnvironmentFile=/opt/athena/.env
ExecStart=/usr/bin/python3 -m uvicorn athena.main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now athena"
echo "Deployed. Check: ssh $HOST 'systemctl status athena'"