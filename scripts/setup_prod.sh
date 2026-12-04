#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:?Set APP_DIR to the deployed application directory}"
APP_USER="${SUDO_USER:-$(whoami)}"
SERVICE_NAME="${SERVICE_NAME:-market-mart}"
DOMAIN="${1:-localhost}"
ENV_FILE="${ENV_FILE:-$APP_DIR/.env}"

case "$DOMAIN" in
    localhost|127.0.0.1)
        echo "Production setup requires a real HTTPS domain" >&2
        exit 1
        ;;
esac

echo "Installing dependencies..."
cd "$APP_DIR"
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
.venv/bin/pip install -q gunicorn

echo "Running migrations..."
.venv/bin/alembic upgrade head

cat > /etc/systemd/system/${SERVICE_NAME}.service << EOF
[Unit]
Description=IdeaMart FastAPI Application
After=network.target

[Service]
Type=notify
User=${APP_USER}
WorkingDirectory=${APP_DIR}
EnvironmentFile=${ENV_FILE}
ExecStart=${APP_DIR}/.venv/bin/gunicorn -c ${APP_DIR}/gunicorn.conf.py app.main:app
ExecReload=/bin/kill -s HUP \$MAINPID
KillMode=mixed
TimeoutStopSec=5
PrivateTmp=true
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"
systemctl restart "${SERVICE_NAME}"
echo "systemd service started: systemctl status ${SERVICE_NAME}"
#ngixn
if command -v nginx &>/dev/null; then
    cat > /etc/nginx/sites-available/${SERVICE_NAME} << EOF
server {
    listen 80;
    server_name ${DOMAIN};

    client_max_body_size 20M;

    location /media/ {
        alias ${APP_DIR}/media/;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 120;
    }
}
EOF
    ln -sf /etc/nginx/sites-available/${SERVICE_NAME} /etc/nginx/sites-enabled/
    nginx -t && systemctl reload nginx
    echo "Nginx configured for domain: ${DOMAIN}"
    echo "Run: sudo certbot --nginx -d ${DOMAIN} and set DEBUG=false with an https APP_BASE_URL"
fi

echo ""
echo "Production setup complete"
echo "Service: systemctl {start|stop|restart|status} ${SERVICE_NAME}"
echo "Logs:    journalctl -u ${SERVICE_NAME} -f"
