# E07-T1 - Deploy a staging con cada push a main: notas

Ticket: [`requirements/0042-deploy-staging-on-push-to-main.md`](../../requirements/0042-deploy-staging-on-push-to-main.md), tag
`v0.7.1`.

## Alternativas y elección

- **Disparador**: cada push a `main` contra solo los tags `v0.E.T`. Se eligió `main`
  porque las apps se prueban contra staging durante el ticket, no recién al final.
- **Acceso al servidor**: SSH con *forced command* contra un runner propio en el
  servidor. Se eligió SSH: ya existía el patrón (`github_user` con
  `command="/usr/local/bin/deploy-staging"`, armado en septiembre para Odoo staging) y
  una clave robada solo puede redesplegar un commit existente.
- **Falla**: volver solo el código contra restaurar también la base. El usuario pidió
  backup de la base antes de actualizar; se acordó restaurar el dump solo cuando la
  revisión de Alembic cambió, para no perder lo escrito si la base no se tocó. Las
  imágenes subidas no se respaldan: un deploy nunca las escribe.

## Instalación y configuración

- Antes del ticket se limpió el servidor con el usuario (13-12-2026): quedaron solo
  staging, el chatbot de iTuc, el portfolio y traefik; el disco pasó de 95 % a 18 %.
  El backup de Magento quedó en el Mac del usuario.
- `checks.yml` y `tests.yml` pasaron a ser reutilizables (`workflow_call`); `deploy.yml`
  los llama y despliega después. `checks.yml` ya no corre en push a `main` (lo corre
  `deploy.yml`).
- `tests.yml` usa `localhost` en lugar de `127.0.0.1` para la base de CI: el test del
  AC-2 no admite IPs en los workflows.

## Problemas y soluciones

- El primer rojo tardaba 4 minutos: el `deploy.sh` viejo reintentaba `/health` 30 veces
  con 2 s de pausa. Ahora `HEALTH_ATTEMPTS` y `HEALTH_PAUSE_SECONDS` se leen del
  entorno y los tests corren en 9 s.
- `deploy.sh` corre desde el clon y su `git checkout` lo reescribe mientras corre (bash
  lee el script de a pedazos). Se copia a una carpeta temporal junto con `lib.sh` y
  corre desde ahí: cada deploy usa el `deploy.sh` del commit que estaba antes. Por eso
  el primer deploy automático necesita que el clon ya tenga el `deploy.sh` nuevo.
- Primer push a `main` (0290a01): `tests` pasó, pero `checks` falló en ruff (I001, orden
  de imports) en tres archivos de tests viejos, así que el deploy no corrió. El error ya
  venía de v0.6.6 y v0.6.7 sin que nadie lo viera: en local la caché de ruff
  (`.ruff_cache`) estaba vieja y lo ocultaba; con `--no-cache` aparece. Con permiso del
  usuario se reordenaron los imports (0e4643d). Para chequear en local igual que CI:
  `ruff check --no-cache .`.

## Verificación en staging (14-12-2026)

- Antes del primer deploy automático: `.deploy/last-healthy` se escribió a mano con el
  commit que corría (e5bef24) y el clon se movió a 0290a01 (sin levantar nada), para que
  el primer deploy usara el `deploy.sh` nuevo.
- AC-12: con la clave de deploy, `whoami`, `main` y `<sha>; id` responden "refused"
  (exit 64); pedir terminal da "PTY allocation request failed"; reenviar puertos da
  "administratively prohibited".
- AC-13: el push de 0e4643d corrió `checks`, `tests` y `deploy` en verde (el deploy en
  1 min). En el servidor quedó el dump `20261214T102248Z-0e4643d….dump`,
  `last-healthy` = 0e4643d, `/health` 200, y el entorno `staging` de GitHub muestra el
  commit.
- AC-14: se armó un commit roto (`raise` en la primera línea de `app/main.py`) con
  `git commit-tree`, sin tocar el working tree, se subió a la rama descartable
  `tmp-rollback-test` y se corrió el comando forzado a mano con su SHA. Resultado:
  exit 1, "database unchanged: only the code is rolled back", vuelta a 0e4643d en 10 s,
  `/health` 200, `last-healthy` sin cambios. La rama se borró después.
- Prueba del usuario (14-12-2026): pusheó a propósito un commit con 11 líneas vacías al
  final de `app/main.py` (42343db): `tests` pasó, `checks` falló en `ruff format` y el
  deploy no corrió; staging siguió en 0e4643d. Después pusheó la corrección (ac048b9):
  todo verde y deploy en 20 s (Docker reutilizó las capas).

## Repaso para el usuario: SSH sin contraseñas (14-12-2026)

Pedido del usuario: al cerrar la E07, mostrar esta lista completa para repasarla. No es
parte del requerimiento 0042; se hizo en el servidor durante el ticket.

### Conceptos que se aclararon

- **SSH** es la conexión; **clave** y **contraseña** son dos formas de probar quién sos
  dentro de SSH. El servidor tenía las dos activas (`PasswordAuthentication yes`, el
  valor por defecto) y no había ningún filtro por IP: ufw inactivo, sin reglas de
  iptables. Llegaban unos 6000 intentos de contraseña por día de bots
  (`root`, `admin`, `ubuntu`…).
- **La consola web de Hetzner no usa SSH**: es como enchufar monitor y teclado. Apagar
  las contraseñas de SSH no la afecta, y sirve de respaldo si se pierde el acceso. Si
  hace falta la contraseña de `root` ahí, el panel tiene "Reset root password".
- **Filtrar por MAC no es posible por internet**: la MAC solo viaja dentro de la red
  local y se reemplaza en cada salto; al servidor llega la del router de Hetzner. Lo que
  identifica a "esta Mac" es la **clave privada** (`~/.ssh/id_rsa`).
- **fail2ban** bloquea por un rato una IP que falla varias veces (por defecto 5 fallos
  en 10 minutos, 10 minutos de bloqueo). No alcanza contra fuerza bruta: los bots rotan
  IPs, algunos prueban despacio por debajo del límite, el bloqueo vence. Reduce ruido,
  no cierra la puerta. Lo que la cierra es apagar las contraseñas.
- **ufw**: el orden importa. Primero `allow OpenSSH`, después `enable`; al revés se
  corta SSH y solo queda la consola de Hetzner.
- **Docker se saltea ufw**: los puertos de `ports:` en un compose quedan abiertos aunque
  ufw los niegue (Docker escribe sus propias reglas de iptables). Se cierran en el
  compose (sacando `ports:` o con `127.0.0.1:PUERTO:PUERTO`).
- Quedó abierto a internet, a sabiendas: MongoDB del portfolio (27017) y su puerto 8000.
  El usuario decidió que no importa (sin datos importantes). ufw y fail2ban no se
  instalaron.

### Pasos que se hicieron, en orden

1. **Mirar el estado antes de tocar** (como `root` en el servidor):
   ```bash
   sshd -T | grep -E "^(passwordauthentication|permitrootlogin|pubkeyauthentication) "
   passwd -S root            # L = contraseña bloqueada
   ls /etc/ssh/sshd_config.d/
   ufw status
   journalctl -u ssh --since "24 hours ago" | grep -c "Failed password"
   ss -tlnH                   # puertos abiertos
   ```
2. **Dejar una sesión de respaldo abierta** (desde la Mac). Alcanza con una terminal
   conectada que no se cierra; recargar SSH no corta las conexiones abiertas. Se usó una
   conexión maestra en segundo plano:
   ```bash
   ssh -i ~/.ssh/id_rsa -o ControlMaster=yes -o ControlPath=~/.ssh/cm-respaldo \
       -o ControlPersist=600 -fN root@<servidor>
   ```
3. **Apagar las contraseñas** (en el servidor). El archivo empieza con `00-` porque SSH
   se queda con el primer valor que lee:
   ```bash
   echo "PasswordAuthentication no" > /etc/ssh/sshd_config.d/00-no-passwords.conf
   ```
4. **Validar antes de recargar**: si `sshd -t` da error, no se recarga y no pasa nada.
   ```bash
   sshd -t && systemctl reload ssh
   sshd -T | grep passwordauthentication     # debe decir "no"
   ```
5. **Probar desde sesiones nuevas** (en la Mac), sin cerrar el respaldo:
   ```bash
   ssh -i ~/.ssh/id_rsa -o ControlPath=none root@<servidor> echo ok
   # -> ok
   ssh -o ControlPath=none -o PubkeyAuthentication=no root@<servidor>
   # -> Permission denied (publickey), sin pedir contraseña
   ```
6. **Recién entonces cerrar el respaldo**:
   ```bash
   ssh -O exit -o ControlPath=~/.ssh/cm-respaldo root@<servidor>
   ```
7. **Confirmar en el log** que los bots ya no llegan a probar contraseñas:
   ```bash
   journalctl -u ssh --since "-10 min" | grep -E "Failed password|preauth"
   # -> solo "Connection closed by authenticating user ... [preauth]"
   ```

Para deshacerlo: `rm /etc/ssh/sshd_config.d/00-no-passwords.conf && systemctl reload ssh`.

### Si algún día se activa ufw (no se hizo)

Con una sesión de respaldo abierta, y en este orden:
```bash
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH          # ANTES de enable
ufw allow 80/tcp
ufw allow 443/tcp
ufw enable
ufw status verbose
```
Después probar `ssh ... echo ok` desde una terminal nueva y abrir las webs.
