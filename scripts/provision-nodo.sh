#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$#" -ne 4 ]; then
  echo "Uso: $0 <NODE_NAME> <SERVER_ID> <AUTO_INC_OFFSET> <PEER_IP>" >&2
  exit 1
fi

NODE_NAME="$1"
SERVER_ID="$2"
AUTO_INC_OFFSET="$3"
PEER_IP="$4"

MARIADB_CONF="/etc/mysql/mariadb.conf.d/50-server.cnf"

echo "==> [${NODE_NAME}] Instalando paquetes base..."
apt-get update -y
apt-get install -y \
  mariadb-server \
  nginx \
  python3-flask \
  python3-pymysql \
  gunicorn

echo "==> [${NODE_NAME}] Configurando MariaDB para replicacion maestro-maestro..."
sed -i -E 's/^[[:space:]]*bind-address[[:space:]]*=.*/bind-address = 0.0.0.0/' "${MARIADB_CONF}"
sed -i '/^# BEGIN CLUSTER-REPLICATION$/,/^# END CLUSTER-REPLICATION$/d' "${MARIADB_CONF}"

cat <<EOF >> "${MARIADB_CONF}"
# BEGIN CLUSTER-REPLICATION
[mysqld]
bind-address = 0.0.0.0
server-id = ${SERVER_ID}
log_bin = /var/log/mysql/mysql-bin.log
binlog_format = ROW
auto_increment_increment = 2
auto_increment_offset = ${AUTO_INC_OFFSET}
# END CLUSTER-REPLICATION
EOF

systemctl enable mariadb
systemctl restart mariadb

for _ in $(seq 1 30); do
  if mysqladmin ping --silent >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

echo "==> [${NODE_NAME}] Creando usuarios de MariaDB (sin escribir en binlog)..."
mysql -u root <<'SQL'
SET sql_log_bin = 0;
CREATE USER IF NOT EXISTS 'replicador'@'192.168.56.%' IDENTIFIED BY 'replica123';
ALTER USER 'replicador'@'192.168.56.%' IDENTIFIED BY 'replica123';
GRANT REPLICATION SLAVE ON *.* TO 'replicador'@'192.168.56.%';

CREATE USER IF NOT EXISTS 'appuser'@'localhost' IDENTIFIED BY 'app123';
ALTER USER 'appuser'@'localhost' IDENTIFIED BY 'app123';
GRANT ALL PRIVILEGES ON cluster_db.* TO 'appuser'@'localhost';

FLUSH PRIVILEGES;
SET sql_log_bin = 1;
SQL

if [ "${SERVER_ID}" -eq 1 ]; then
  echo "==> [${NODE_NAME}] Inicializando esquema cluster_db y registro de bienvenida..."
  mysql -u root <<SQL
CREATE DATABASE IF NOT EXISTS cluster_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE cluster_db;

CREATE TABLE IF NOT EXISTS registros (
  id INT AUTO_INCREMENT PRIMARY KEY,
  mensaje VARCHAR(255) NOT NULL,
  nodo_origen VARCHAR(50) NOT NULL,
  fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO registros (mensaje, nodo_origen)
SELECT 'Bienvenido al cluster MariaDB maestro-maestro (registro inicial)', '${NODE_NAME}'
WHERE NOT EXISTS (SELECT 1 FROM registros LIMIT 1);
SQL
fi

echo "==> [${NODE_NAME}] Configurando replicacion GTID hacia ${PEER_IP}..."
mysql -u root <<SQL
STOP SLAVE;
CHANGE MASTER TO
  MASTER_HOST='${PEER_IP}',
  MASTER_USER='replicador',
  MASTER_PASSWORD='replica123',
  MASTER_CONNECT_RETRY=5,
  MASTER_USE_GTID=slave_pos;
START SLAVE;
SQL

echo "==> [${NODE_NAME}] Desplegando aplicacion Flask con Gunicorn y Nginx..."
install -d -o www-data -g www-data -m 0755 /opt/cluster-app
install -o www-data -g www-data -m 0644 /vagrant/app/app.py /opt/cluster-app/app.py

cp /vagrant/config/cluster-app.service /etc/systemd/system/cluster-app.service
cp /vagrant/config/nginx-cluster-app.conf /etc/nginx/sites-available/cluster-app
ln -sfn /etc/nginx/sites-available/cluster-app /etc/nginx/sites-enabled/cluster-app
rm -f /etc/nginx/sites-enabled/default

nginx -t

systemctl daemon-reload
systemctl enable cluster-app
systemctl restart cluster-app
systemctl enable nginx
systemctl restart nginx

echo "==> [${NODE_NAME}] Aprovisionamiento completado."
