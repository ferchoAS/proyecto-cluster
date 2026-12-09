# Clúster Web de Alta Disponibilidad con MariaDB Maestro-Maestro

Infraestructura reproducible como código (IaC) con **Vagrant** y **VirtualBox** que despliega automáticamente un clúster web tolerante a fallos compuesto por un balanceador de carga **HAProxy** y dos nodos espejo con **Nginx**, **Gunicorn**, **Flask** y **MariaDB** con replicación bidireccional basada en **GTID**.

El repositorio incluye un archivo `.gitattributes` configurado con saltos de línea `LF` para scripts y archivos de configuración, garantizando que el despliegue funcione de forma idéntica tanto en **Windows** como en **Linux**.

---

## Arquitectura

### Diagrama de flujo

```text
                       ┌────────────────────────────────────┐
                       │         Cliente (Equipo Host)      │
                       │  http://192.168.56.10              │
                       │  http://192.168.56.10:8404/stats   │
                       └─────────────────┬──────────────────┘
                                         │ HTTP (:80 / :8404)
                                         ▼
                       ┌────────────────────────────────────┐
                       │      balanceador (HAProxy)         │
                       │         192.168.56.10              │
                       │  Round-Robin + Check GET /health   │
                       └────────┬──────────────────┬────────┘
                                │                  │
                    HTTP (:80)  │                  │  HTTP (:80)
                                ▼                  ▼
     ┌───────────────────────────────────┐  ┌───────────────────────────────────┐
     │             nodo1                 │  │             nodo2                 │
     │         192.168.56.11             │  │         192.168.56.12             │
     │  Nginx (:80) -> Gunicorn/Flask    │  │  Nginx (:80) -> Gunicorn/Flask    │
     │                 (127.0.0.1:5000)  │  │                 (127.0.0.1:5000)  │
     │                                   │  │                                   │
     │  MariaDB (server-id=1, IDs 1,3,5) │◄═╪═► MariaDB (server-id=2, IDs 2,4,6)│
     └───────────────────────────────────┘  └───────────────────────────────────┘
                       Replicación bidireccional MariaDB GTID
                              (Red privada 192.168.56.0/24)
```

### Tabla de nodos

El clúster opera sobre una red privada Host-Only (`192.168.56.0/24`) con tres máquinas virtuales Ubuntu 22.04 (`ubuntu/jammy64`, `1 vCPU` y `1024 MB` de RAM por defecto):

| Nodo | IP | Rol | Servicios principales |
| :--- | :--- | :--- | :--- |
| `balanceador` | `192.168.56.10` | Balanceador de carga | HAProxy (`:80` round-robin con healthcheck `GET /health`, panel `:8404/stats`) |
| `nodo1` | `192.168.56.11` | Nodo espejo 1 (`server-id=1`, IDs impares) | Nginx (`:80`), Gunicorn + Flask (`127.0.0.1:5000`), MariaDB maestro-maestro |
| `nodo2` | `192.168.56.12` | Nodo espejo 2 (`server-id=2`, IDs pares) | Nginx (`:80`), Gunicorn + Flask (`127.0.0.1:5000`), MariaDB maestro-maestro |

### Características clave

- **Balanceo y detección de fallos:** HAProxy distribuye peticiones HTTP con `roundrobin` y verifica la salud de cada nodo mediante `GET /health` cada `2s` (marca un nodo caído tras `2` fallos consecutivos y lo reincorpora tras `2` éxitos consecutivos).
- **Replicación bidireccional MariaDB (GTID):** ambos nodos escriben y leen sobre `cluster_db.registros` evitando colisiones de llaves primarias mediante `auto_increment_increment = 2` y `auto_increment_offset` (`1` en `nodo1`, `2` en `nodo2`).
- **Aprovisionamiento idempotente:** los scripts en `scripts/` pueden volver a ejecutarse de forma segura con `vagrant provision` sin romper la replicación ni duplicar registros iniciales.

### Estructura del repositorio

```text
proyecto-cluster/
├── .gitattributes                 # Fuerza saltos de línea LF en scripts y configs (compatibilidad Windows/Linux)
├── .gitignore                     # Ignora archivos locales de Vagrant (.vagrant/), cachés y logs
├── README.md                      # Documentación del proyecto
├── Vagrantfile                    # Definición de las 3 VMs, red privada y aprovisionamiento
├── app/
│   └── app.py                     # Aplicación web Flask (endpoints / y /health) conectada a MariaDB local
├── config/
│   ├── cluster-app.service        # Unidad systemd para ejecutar Flask con Gunicorn en 127.0.0.1:5000
│   ├── haproxy.cfg                # Configuración de HAProxy (round-robin, healthcheck y panel :8404/stats)
│   └── nginx-cluster-app.conf     # Proxy inverso Nginx (:80 -> 127.0.0.1:5000)
└── scripts/
    ├── provision-balanceador.sh   # Instala y configura HAProxy en el nodo balanceador
    └── provision-nodo.sh          # Instala MariaDB (GTID maestro-maestro), Nginx, Gunicorn y Flask en nodo1/nodo2
```

---

## Requisitos previos

Antes de empezar, asegúrate de cumplir con lo siguiente en tu equipo anfitrión (host):

- **Software requerido:**
  - [Git](https://git-scm.com/)
  - [VirtualBox](https://www.virtualbox.org/) (7.0 o superior recomendado)
  - [Vagrant](https://developer.hashicorp.com/vagrant) (2.4 o superior recomendado)
- **Recursos de hardware:**
  - Al menos **4 GB de RAM libre** en el host (cada VM usa `1024 MB` por defecto; 3 GB en total para el clúster más margen para el sistema operativo anfitrión).
  - Aproximadamente **8 GB de espacio libre en disco** (para la imagen base `ubuntu/jammy64` y los discos virtuales de las tres VMs).
  - **Virtualización por hardware habilitada en BIOS/UEFI:** `Intel VT-x` o `AMD-V`.

### Instalación rápida de dependencias

#### Windows (PowerShell como Administrador con `winget`)

```powershell
winget install --id Git.Git -e --source winget
winget install --id Oracle.VirtualBox -e --source winget
winget install --id Hashicorp.Vagrant -e --source winget
```

> Tras instalar VirtualBox y Vagrant en Windows, **reinicia tu equipo** (o al menos abre una nueva terminal) para que las variables de entorno `PATH` y los controladores de red de VirtualBox queden activos.

#### Ubuntu / Debian

```bash
sudo apt-get update
sudo apt-get install -y git virtualbox curl gnupg lsb-release

# Repositorio oficial de HashiCorp para instalar la versión más reciente de Vagrant
wget -O- https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor -o /usr/share/keyrings/hashicorp-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/hashicorp.list
sudo apt-get update && sudo apt-get install -y vagrant
```

Verifica que las herramientas quedaron disponibles:

```bash
git --version
VBoxManage --version
vagrant --version
```

---

## Cómo levantar el clúster

1. Clona el repositorio y entra al directorio del proyecto:

```bash
git clone https://github.com/ferchoAS/proyecto-cluster.git
cd proyecto-cluster
```

2. Levanta y aprovisiona automáticamente las tres máquinas virtuales:

```bash
vagrant up
```

> **Tiempo estimado:** la **primera ejecución tarda entre 5 y 10 minutos**, dependiendo de tu conexión a internet y tu equipo, mientras Vagrant descarga la imagen base `ubuntu/jammy64`, crea las tres máquinas virtuales e instala/configura MariaDB, Nginx, Gunicorn, Flask y HAProxy. Las ejecuciones posteriores serán mucho más rápidas.

### Ajustar la memoria RAM de las VMs (`VM_MEM`)

Por defecto cada máquina virtual utiliza `1024 MB` de RAM. Si deseas asignar una cantidad diferente (por ejemplo `2048 MB`), define la variable de entorno `VM_MEM` según tu sistema operativo y terminal:

- **Linux / macOS / Git Bash:**
  ```bash
  VM_MEM=2048 vagrant up
  ```

- **Windows PowerShell:**
  ```powershell
  $env:VM_MEM=2048; vagrant up
  ```

- **Windows CMD (Símbolo del sistema):**
  ```cmd
  set VM_MEM=2048 && vagrant up
  ```

---

## URLs de acceso y verificación

Una vez finalizado `vagrant up` sin errores, abre en tu navegador:

- **Aplicación web (a través del balanceador HAProxy):** [http://192.168.56.10](http://192.168.56.10)
  - Recarga la página varias veces para observar cómo el balanceador alterna entre `nodo1` y `nodo2`.
  - Guarda nuevos mensajes desde el formulario y comprueba que aparecen de inmediato al alternar de nodo (con IDs impares para `nodo1` y pares para `nodo2`).
- **Panel de estadísticas de HAProxy:** [http://192.168.56.10:8404/stats](http://192.168.56.10:8404/stats)
  - **Usuario:** `admin`
  - **Contraseña:** `admin123`

### Verificar la replicación MariaDB Maestro-Maestro

Comprueba el estado de la replicación bidireccional GTID en ambos nodos ejecutando desde la raíz del proyecto:

```bash
vagrant ssh nodo1 -c "sudo mysql -e 'SHOW SLAVE STATUS\G'"
vagrant ssh nodo2 -c "sudo mysql -e 'SHOW SLAVE STATUS\G'"
```

En la salida de **ambos** nodos, verifica los siguientes campos clave:

- `Master_Host`: `192.168.56.12` (en `nodo1`) y `192.168.56.11` (en `nodo2`)
- `Slave_IO_Running: Yes`
- `Slave_SQL_Running: Yes`
- `Seconds_Behind_Master: 0`
- `Using_Gtid: Slave_Pos`
- `Last_Error:` *(vacío)*

---

## Prueba paso a paso de tolerancia a fallos

Sigue estos pasos para validar el failover automático y la resincronización por GTID:

1. **Simula la caída de `nodo1`:**
   ```bash
   vagrant halt nodo1
   ```

2. **Comprueba la detección automática en HAProxy:**
   - Abre [http://192.168.56.10:8404/stats](http://192.168.56.10:8404/stats) y verifica que `nodo1` cambia a estado **DOWN** (en rojo) en pocos segundos, mientras `nodo2` permanece **UP**.

3. **Escribe un registro mientras `nodo1` está apagado:**
   - Abre [http://192.168.56.10](http://192.168.56.10). La aplicación seguirá operando sin interrupciones, atendida únicamente por `nodo2`.
   - Inserta un mensaje de prueba (por ejemplo: `"Mensaje creado con nodo1 apagado"`).

4. **Vuelve a encender `nodo1`:**
   ```bash
   vagrant up nodo1
   ```

5. **Verifica la recuperación y sincronización automática:**
   - En [http://192.168.56.10:8404/stats](http://192.168.56.10:8404/stats), `nodo1` volverá automáticamente a estado **UP** tras superar 2 comprobaciones consecutivas de `GET /health`.
   - Recarga [http://192.168.56.10](http://192.168.56.10) varias veces hasta que responda `nodo1` y confirma que el mensaje creado durante su ausencia ya aparece replicado mediante GTID.

---

## Guía rápida: correr todo y detener todo

Si ya tienes instalados Git, VirtualBox y Vagrant, este es el flujo completo de principio a fin:

### 1. Correr todo el clúster

```bash
# Clonar y entrar al proyecto (solo la primera vez)
git clone https://github.com/ferchoAS/proyecto-cluster.git
cd proyecto-cluster

# Levantar y aprovisionar balanceador, nodo1 y nodo2
vagrant up

# Confirmar que las 3 VMs estén en estado "running"
vagrant status
```

Con las 3 máquinas activas, abre en tu navegador `http://192.168.56.10` (aplicación web) y `http://192.168.56.10:8404/stats` (usuario `admin`, contraseña `admin123`).

### 2. Detener todo al terminar

Elige la opción según lo que necesites después de probar el proyecto:

- **Apagar para continuar después (recomendado):** detiene ordenadamente las 3 VMs y libera RAM, conservando la configuración y los datos guardados en MariaDB.
  ```bash
  vagrant halt
  ```
  *Para volver a encenderlo después, entra a la carpeta del proyecto y ejecuta `vagrant up` (arrancará en menos de un minuto).*

- **Pausar el estado actual:** congela las 3 VMs exactamente como están en RAM para reanudarlas rápido después.
  ```bash
  vagrant suspend
  ```
  *Para continuar ejecuta `vagrant resume`.*

- **Eliminar las máquinas virtuales (liberar espacio en disco):** borra por completo las 3 VMs creadas en VirtualBox.
  ```bash
  vagrant destroy -f
  ```

- **Limpieza total (opcional):** si ya no volverás a usar el proyecto y quieres borrar también la imagen base de Ubuntu (`ubuntu/jammy64`) que descarga Vagrant:
  ```bash
  vagrant box remove ubuntu/jammy64
  ```

---

## Comandos útiles de administración

Ejecuta estos comandos desde el directorio raíz del proyecto (`proyecto-cluster`):

| Comando | Descripción |
| :--- | :--- |
| `vagrant status` | Muestra el estado actual (`running`, `poweroff`, `not created`) de las tres VMs |
| `vagrant halt` | Apaga ordenadamente todas las máquinas virtuales (conservando datos y configuración) |
| `vagrant up` | Inicia las VMs apagadas (o las crea y aprovisiona si aún no existen) |
| `vagrant provision` | Vuelve a ejecutar los scripts de aprovisionamiento de forma idempotente |
| `vagrant ssh <nodo>` | Abre una sesión SSH en `balanceador`, `nodo1` o `nodo2` |
| `vagrant destroy -f` | Elimina por completo las tres VMs y libera el espacio en disco |

---

## Solución de problemas comunes

### Windows: VirtualBox no arranca o va extremadamente lento

Esto suele deberse a que la virtualización está desactivada en BIOS/UEFI o a un conflicto con **Hyper-V / Integridad de memoria** de Windows (en VirtualBox se identifica por un ícono de **tortuga verde** en la barra inferior de la VM):

1. **Verifica la virtualización en BIOS/UEFI:** asegúrate de tener habilitado `Intel Virtualization Technology (VT-x)` o `AMD-V / SVM Mode` en la BIOS. Puedes confirmarlo en el *Administrador de tareas → Rendimiento → CPU → Virtualización: Habilitado*.
2. **Desactiva Integridad de memoria (Aislamiento del núcleo):**
   - Ve a *Seguridad de Windows → Seguridad del dispositivo → Detalles de aislamiento del núcleo* y desactiva **Integridad de memoria**.
3. **Desactiva el hipervisor de Windows si persiste el conflicto con Hyper-V:**
   - Abre PowerShell como **Administrador** y ejecuta:
     ```powershell
     bcdedit /set hypervisorlaunchtype off
     ```
   - Reinicia Windows. *(Si necesitas volver a usar WSL2 o Docker Desktop con Hyper-V más adelante, reactívalo con `bcdedit /set hypervisorlaunchtype auto` y reinicia).*

### Windows: El Firewall bloquea el acceso a `192.168.56.10`

Si `vagrant up` termina bien pero el navegador no logra abrir `http://192.168.56.10` (tiempo de espera agotado):

- Comprueba en PowerShell si hay conectividad básica:
  ```powershell
  Test-NetConnection -ComputerName 192.168.56.10 -Port 80
  ```
- Windows suele clasificar el adaptador `VirtualBox Host-Only Network` como red **Pública**, aplicando reglas estrictas. Cámbialo a red **Privada** en PowerShell (como Administrador):
  ```powershell
  Get-NetConnectionProfile | Where-Object { $_.InterfaceAlias -like "*VirtualBox*" } | Set-NetConnectionProfile -NetworkCategory Private
  ```
- Si utilizas un antivirus o firewall de terceros, permite el tráfico hacia la subred `192.168.56.0/24` (puertos `80` y `8404`).

### Linux: Error `VT-x is being used by another hypervisor` (o `AMD-V`)

En distribuciones Linux modernas (Ubuntu 24.04+, Fedora, kernel 6.12+), el módulo **KVM** suele estar cargado por defecto e impide que VirtualBox utilice la virtualización por hardware.

Descarga el módulo KVM correspondiente a tu procesador antes de ejecutar `vagrant up`:

- **Procesadores Intel:**
  ```bash
  sudo modprobe -r kvm_intel
  ```
- **Procesadores AMD:**
  ```bash
  sudo modprobe -r kvm_amd
  ```

*(Si el sistema indica que el módulo está en uso por QEMU/libvirt, detén primero esos procesos o servicios con `sudo systemctl stop libvirtd`).*

### Conflicto de red privada (`vboxnet0` o rango `192.168.56.0/24`)

Si Vagrant falla al configurar la red privada con errores relacionados con el adaptador Host-Only `vboxnet0` o con permisos de rango de IP:

1. **Adaptador `vboxnet0` ocupado o con otra IP:**
   - Lista los adaptadores Host-Only actuales:
     ```bash
     VBoxManage list hostonlyifs
     ```
   - Si existe un `vboxnet0` antiguo con una configuración distinta y ninguna otra VM lo está usando, elimínalo para que Vagrant lo recree limpio:
     ```bash
     VBoxManage hostonlyif remove vboxnet0
     ```
   - En Windows también puedes administrarlo desde la interfaz gráfica de VirtualBox: *Archivo → Herramientas → Administrador de redes → Redes solo-anfitrión*.
2. **Error `VERR_ACCESS_DENIED` / rango no permitido en Linux (VirtualBox 6.1.28+ / 7.x):**
   - Asegúrate de que la subred `192.168.56.0/24` esté permitida en `/etc/vbox/networks.conf`:
     ```bash
     sudo mkdir -p /etc/vbox
     echo "* 192.168.56.0/24" | sudo tee -a /etc/vbox/networks.conf
     ```
