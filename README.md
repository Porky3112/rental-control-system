# Control de Alquileres

Aplicación inicial funcional con FastAPI, PostgreSQL, SQLAlchemy 2, RBAC, administración de propiedades/contratos, conceptos configurables, canales de pago, reglas de alertas, auditoría de pagos, recibos PDF y worker IMAP extensible.

## Alcance implementado y límites deliberados

- Roles: `super_admin`, `admin`, `owner`, `tenant`.
- Propiedades con múltiples fotos JPG/PNG/WEBP (máx. 8 MB por archivo) y contratos con fecha de inicio/vencimiento, canon, día de pago y reglas de mora.
- Conceptos adicionales configurables mediante `charge_concepts` y `contract_charges`.
- Canales de pago configurables; se muestran como instrucciones/datos/QR, sin pasarela externa.
- Registro de pagos con restricción única de origen + identificador externo, auditoría y PDF obligatorio.
- IMAP con lista de remitentes permitidos y parser de formato canónico de ejemplo. Debe adaptarse al formato oficial del banco y probarse con notificaciones reales antes de producción.
- Reglas de alertas persistidas. Los adaptadores de Email/WhatsApp/Baileys/SMS/llamada deben configurarse con proveedores reales; no se simula un envío exitoso.

**Seguridad financiera:** el correo no es una fuente universal ni suficiente para confirmar abonos. El worker de ejemplo solo procesa remitentes allowlisted, notificaciones con estructura exacta, fecha con zona horaria, contrato activo e importe exacto igual al canon. Los casos que no cumplen no se registran como pagos ni generan recibo. No se debe ampliar el parser sin validar firma/identidad del emisor y conciliación con extracto o API bancaria cuando exista. En el modelo no hay estado de pago `por_confirmar`.

## 1. Windows local

Requisitos: Python 3.11+, Docker Desktop (recomendado para PostgreSQL) o PostgreSQL 15+ instalado.

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\windows-setup.ps1
docker compose up -d db
notepad .env
.\.venv\Scripts\alembic.exe revision --autogenerate -m "initial"
.\.venv\Scripts\alembic.exe upgrade head
.\scripts\windows-run.ps1
```

Abrir `http://127.0.0.1:8000`. Usuario inicial definido en `.env` (`BOOTSTRAP_ADMIN_EMAIL` y `BOOTSTRAP_ADMIN_PASSWORD`). Cambiar la contraseña y `SECRET_KEY` antes de usar datos reales.

> El arranque de la aplicación no crea ni modifica tablas. Alembic es el único responsable del esquema. Después de iniciar PostgreSQL, ejecuta `alembic upgrade head` antes de iniciar Uvicorn. La aplicación comprueba la conexión y crea el superadministrador inicial si no existe.

## 2. Ubuntu

1. Copiar el proyecto a `/opt/control-alquileres`.
2. Instalar PostgreSQL, Python 3.11+, Nginx y crear rol/base de datos con contraseña robusta.
3. Crear `.venv`, instalar `pip install .`, configurar `.env` con `DATABASE_URL` `postgresql+asyncpg://...` y secretos.
4. Ejecutar `alembic revision --autogenerate -m "initial"`, revisar el archivo generado y `alembic upgrade head`.
5. Instalar `deploy/control-alquileres.service` en systemd y `deploy/nginx.conf` en Nginx; ajustar dominio y habilitar TLS con Certbot.
6. Crear directorios `storage/uploads` y `storage/receipts` con permisos exclusivos para el usuario del servicio.
7. Habilitar servicio: `sudo systemctl daemon-reload && sudo systemctl enable --now control-alquileres`.

El archivo `deploy/ubuntu-install.sh` instala paquetes y configura los esqueletos de servicio; requiere completar previamente la copia del código, base de datos y `.env`.

## 3. Migraciones y pruebas

```bash
alembic current
alembic upgrade head
pytest -q
```

No se incluye una migración inicial generada automáticamente porque debe generarse contra la versión real del modelo y revisarse antes de producción.

## 4. API principal

- `POST /api/auth/login`
- `POST /api/users` (admin)
- `POST /api/properties` y `POST /api/properties/{id}/photos` (admin)
- `POST /api/contracts` (admin)
- `POST /api/payment-channels`, `GET /api/payment-channels`
- `POST /api/alert-rules`
- `POST /api/payments` (registro administrativo trazable)
- `GET /api/payments`, `GET /api/payments/{id}/receipt`
- `GET /api/dashboard`, `GET /api/my-account`
- `GET /health`, `/docs`

## 5. Variables y operación

`.env.example` documenta configuración. No subir `.env` al repositorio. Usa secretos dedicados, TLS, copias de seguridad cifradas y rotación. En producción, configura rate limiting en Nginx, CORS si el frontend se separa, política de retención, antivirus/validación de imágenes y monitoreo.

### IMAP

Configura buzón dedicado, contraseña de aplicación, host y remitentes autorizados. El ejemplo espera en el cuerpo:

`CONTRATO:123 IMPORTE:250000.00 REF:ABC123 FECHA:2026-12-10T10:00:00-05:00`

Es solo un adaptador de referencia: reemplazar el parser por uno específico de cada entidad financiera. Confirmar el formato, autenticidad, ID de transacción, moneda, importe y conciliación. La clave única evita duplicados. El worker no marca mensajes no verificables como pagados.

### Recibos y notificaciones

El recibo se genera en PDF al crear el pago. El almacenamiento local funciona para una sola instancia; para alta disponibilidad usar almacenamiento de objetos privado y copias de seguridad. El envío de PDF por email/WhatsApp queda preparado por configuración, pero requiere conectar un proveedor real (SMTP o API WhatsApp oficial/Baileys autoalojado). Baileys no es una API oficial de WhatsApp y puede implicar restricciones operativas/terminación de sesión; validar términos y riesgos antes de producción.

## 6. Arquitectura y seguridad de la Fase 1

- El esquema se administra exclusivamente con Alembic; el lifespan no ejecuta `metadata.create_all`.
- Los JWT identifican al usuario por ID y el rol/estado se consulta nuevamente en PostgreSQL en cada petición.
- En producción se exige una clave JWT propia de al menos 32 caracteres y una contraseña de bootstrap distinta de la predeterminada.
- Un administrador no puede crear superadministradores ni otros administradores. La asignación de propietario e inquilino se valida por rol.
- Los listados de pagos para propietarios se limitan a sus propiedades y no exponen el cuerpo bruto de notificaciones.
- Los importes, fechas, correos y parámetros de mora se validan en los esquemas de entrada.

## 7. Pendientes antes de producción

- Adaptadores concretos de correo bancario por banco y pruebas de conciliación reales.
- CRUD completo de usuarios, propietarios, contratos, conceptos, reglas y configuración global.
- Motor de generación de obligaciones mensuales, cálculo de saldo por periodo, aplicación de mora y ejecución de alertas según reglas (modelos y reglas base ya están definidos).
- Conectores de entrega de PDF por correo y WhatsApp, además de SMS/voz, con registro de intentos y reintentos.
- Frontend completo de administración (el frontend incluido es un shell de acceso y resumen; API documentada en `/docs`).
- Migración inicial revisada, pruebas de integración PostgreSQL, hardening, backups y TLS.

Este repositorio es una base ejecutable y extensible, no debe presentarse como una solución financiera certificada ni desplegarse para recaudo real sin completar los puntos anteriores.
