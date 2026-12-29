# Operación local, pruebas y datos

## Preparación de servidor Linux

Usar [requisitos e instalación](SERVIDOR_LINUX.md). El instalador prepara dependencias y registra la unidad sin arrancar la aplicación. No ejecutar sobre una instalación existente sin revisar permisos y respaldos.

## Registro manual de pagos recibidos

En Revisión de pagos, buscar y seleccionar la obligación, ajustar el abono y la hora local, adjuntar opcionalmente hasta cinco PDF, JPG o PNG de 10 MB cada uno y confirmar solo dinero recibido. Para agregar archivos después, abrir los comprobantes del pago registrado.

## QR Integrado Bancolombia pendiente de activación

Solicitar al gerente de cuenta QR Integrado, notificaciones por URL, condiciones de comisión, especificación técnica y entorno de pruebas. Sin adaptador, emisión y notificación devuelven 503. Antes de activar, implementar autenticación bancaria y verificación JWT según el banco, comprobar referencias y reintentos, vencimiento y coexistencia con IMAP en pruebas. No guardar secretos en Git.


## 2026-12-22 — Presentación y documentos de cobro

Respaldar junto con auditoría las carpetas privadas templates bajo CONTRACT_DIR y proofs bajo RECEIPT_DIR. Sin migración. El administrador puede descargar la plantilla activa o restaurar la predeterminada. Campos de texto de formulario admitidos en PDF sin contraseña: contrato, propiedad, direccion, propietario, inquilino, inicio, fin, canon, dia_pago. Los PDF planos se entregan intactos. Revisar el resultado antes de firmar. Comprobantes PDF, JPG y PNG de hasta 10 MB cada uno, cinco por carga. Ajustar el límite de petición del proxy para admitir 50 MB más la envoltura multipart.

## 2026-12-19 — Preferencias de entrega y Baileys

Reemplaza las instrucciones anteriores de SMS y adaptador HTTP. En Linux instalar Node 24 y pnpm 11, ejecutar pnpm --dir whatsapp install --prod --frozen-lockfile --ignore-scripts y usar un solo proceso de aplicación por instalación. Dockerfile incorpora Node y las dependencias. Antes del despliegue respaldar datos y aplicar las migraciones b716ae812cd9 y c63101b7a901 en el entorno autorizado. Mantener privado, persistente y fuera del repositorio el subdirectorio .whatsapp de CONTRACT_DIR. Contiene credenciales de dispositivo y registro de entregas. Usar HTTPS y restringir permisos al servicio.

En Usuarios registrar el número internacional con +. Confirmar que pertenece al destinatario antes de activar reportes sensibles. En Configuración, superadministración guarda el número de la empresa y muestra el QR de vinculación. Escanear desde Dispositivos vinculados en ese mismo número. Para revocar acceso desvincular desde el teléfono. Baileys es una biblioteca no oficial. No se ha comprobado entrega real ni se garantiza continuidad del servicio. La demo bloquea vinculación y envíos. Ante un resultado ambiguo verificar el chat antes de reintentar. Nunca compartir QR de sesión.

Revisar las preferencias de recepción y los canales por regla. Si no hay coincidencia no se envía ese recordatorio. Las reglas antiguas exclusivas de SMS dejan de generar envíos. Los correos de recepción requieren verificación. La lectura bancaria y el envío saliente siguen requiriendo las respectivas credenciales en el servidor.

## Fase 8 · Configuración por instalación · 18-12-2026

Actualizar dependencias de pyproject.toml, mantener privado y respaldar el directorio de contratos, incluidos installation.json y signed. No requiere nueva migración. PDF sin contraseña hasta 10 MB. Logo PNG/JPEG de hasta 2 MB y 8 megapíxeles. Configurar las direcciones en Configuración con superadministración. IMAP usa el usuario indicado y la clave de servidor. SMTP conserva su usuario de autenticación y debe permitir el remitente elegido. Los campos vacíos restauran los valores del entorno. Reiniciar al habilitar una tarea antes inactiva.

Para mensajería externa se requiere un adaptador HTTPS de confianza configurado mediante MESSAGING_RELAY_URL y MESSAGING_RELAY_TOKEN en el servidor. El adaptador recibe POST JSON con channel (whatsapp o sms), from (número de WhatsApp o null para SMS), to internacional y text. Debe autenticar Bearer, deduplicar Idempotency-Key y responder 2xx solo al aceptar. Usar números autorizados en formato internacional. Confirmar previamente proveedor, tarifas y entrega. Sin adaptador no hay envíos móviles. Revisar en auditoría collection.accepted, collection.invalid_phone, collection.unconfigured y collection.failed. El modo de prueba mantiene el programador pausado.

Para repetir los recorridos de Edge activar POLISH_EDGE, CHANNELS_EDGE, COLLECTION_EDGE y PHASE5_EDGE con valor 1 antes de ejecutar el script protegido de integración.

## Avisos de cobro y mora

En Avisos de cobro, administración crea o pausa reglas generales antes, el día o después del vencimiento, o al iniciar la mora. Cero en repetición indica un único aviso por obligación. Por ejemplo, tres días antes de un vencimiento el día 5 corresponde al día 2. El primer día con recargo se determina por el contrato. No configurar un porcentaje sin acordarlo con las partes.

En Contratos → Editar, elegir acumulación sin recargo o porcentaje diario simple y días de gracia. Formalizar la nueva versión. Para vencimiento el día 5 y dos días de gracia, los días 6 y 7 no generan cargo y el primero es el día 8. Las obligaciones emitidas conservan su cálculo. En Obligaciones se ve el total por contrato y se pueden seleccionar varios periodos al pagar.

Con SMTP configurado, una sola instancia del programador y reglas activas, se revisan los cobros cada hora de 08:00 a 20:00 de Bogotá. El programador se pausa en modo de pruebas. Activar COLLECTION_EDGE, CHANNELS_EDGE, PHASE5_EDGE y PHASE7_EDGE con valor 1 para la suite protegida completa. Una instalación apagada durante todo el día no recupera automáticamente los avisos de esa fecha. El destinatario debe ser un inquilino activo con correo de reportes verificado.

Si una transferencia no se confirma, consultar Pagar y Revisión de pagos. No repetir transferencias hasta revisar el comprobante. Sin aviso identificable solo administración puede investigar. No se infiere rechazo del banco por ausencia de correo.

Tras la migración protegida `f70e610a9c25`, editar características en Propiedades. Buscar por inquilino, dirección o nombre. En Contratos → Gestionar cargos, elegir 0 para añadir un concepto activo y definir importe y frecuencia.

## Configurar un destino de pago y la confirmación

1. Como administrador o superadministrador, abrir **Medios de pago**, agregar un nombre y completar destino, instrucciones o imagen. Los PNG y JPEG se limitan a 2 MiB y 2048 píxeles por lado. Verificar titular y destino con el banco antes de publicar. Para ocultar un medio, editarlo y desmarcar **Mostrar a inquilinos**.
2. En la instalación, configurar la misma cuenta administrativa para IMAP, SMTP y remitente. Revisar `IMAP_FOLDER`, `IMAP_ALLOWED_SENDERS`, `IMAP_TRUSTED_AUTHSERV_ID` y `EMAIL_FROM_ADDRESS`. El remitente se configura en el entorno del servidor. Cada usuario debe verificar su dirección en **Correo de reportes**. Para que el administrador reciba copia debe verificar también su dirección como destinatario.
3. El inquilino entra en **Pagar**, elige obligaciones, crea la referencia y transfiere desde el banco. Incluir la referencia y el valor exacto. Si el banco omite los datos necesarios, consultar **Revisión de pagos** y comprobar el abono en el banco antes de confirmar manualmente.
4. El analizador actual espera texto con CONTRATO, IMPORTE, REF y FECHA con zona horaria, en ese orden, además de autenticación del remitente. Validar una muestra anonimizada por entidad. Un QR o una llave Bre-B no garantizan que la entidad envíe ese formato. La aplicación no consulta el saldo del banco.
5. Para la prueba protegida, instalar las dependencias actualizadas, aplicar la migración con `scripts/migrate_phase2_test_db.ps1` si procede y activar `$env:CHANNELS_EDGE='1'` antes de `scripts/run_patch009_integration.ps1`. El buzón y SMTP son simulados. En la demo local el programador está pausado y los ejemplos no sirven para transferencias reales.

## Validación conjunta de las siete fases

Con Docker, la base de prueba aislada en revisión `b6e12a45fc90`, Playwright y Edge disponibles, ejecutar desde la raíz del proyecto en una sesión de PowerShell.

```powershell
$env:PHASE5_EDGE = '1'
$env:PHASE7_EDGE = '1'
.\scripts\run_patch009_integration.ps1
```

El primer recorrido usa FastAPI mediante TestClient y el segundo inicia un servidor temporal en la interfaz local. Ambos usan el PostgreSQL de prueba. La recepción bancaria y el correo se prueban con datos sintéticos. En pantallas de hasta 900 px, cambiar de sección desde el selector Módulo. En Propiedades, pulsar la fila para ver detalles, fotos y acciones disponibles.

## Fase 7 — Consultar y descargar el flujo de caja

Seleccionar inmueble y mes en **Flujo de caja por propiedad**. Los filtros también controlan la lista de gastos. El botón **Actualizar** recupera pagos recientes. Registrar o anular un gasto actualiza los totales automáticamente. **Descargar CSV** guarda el informe mostrado con identificador de propiedad, periodo, movimientos y totales. El archivo usa UTF-8 con BOM, separador de punto y coma y coma decimal. Contiene datos financieros y debe conservarse en un lugar privado.

Con Playwright y Edge instalados, definir `$env:PHASE7_EDGE='1'` y ejecutar `.\scripts\run_patch009_integration.ps1`. El recorrido amplía la prueba de gastos con consulta como propietario, descarga y lectura del archivo, cambio de periodo y actualización tras anular. No requiere migración adicional a `b6e12a45fc90`.

## Fase 6 — Gastos por propiedad

En una base aislada con revisión anterior a `b6e12a45fc90`, aplicar `scripts/migrate_phase2_test_db.ps1` tras verificar el destino autorizado. Para incluir el recorrido de navegador, instalar Playwright para Python en el entorno virtual y contar con Edge. Ejecutar en PowerShell desde la raíz del proyecto.

```powershell
$env:PHASE6_EDGE = '1'
.\scripts\run_patch009_integration.ps1
```

La prueba abre un servidor temporal en la interfaz local sin iniciar los servicios programados. Usa usuarios de prueba, verifica el PDF descargado y retira solo los registros sintéticos del caso.

En **Gastos por propiedad**, seleccionar el inmueble y el mes. Administración registra pagos efectuados y puede adjuntar un PDF de hasta 5 MiB. La aplicación comprueba tamaño y marcas de inicio y fin del PDF. No realiza análisis antivirus. Los respaldos de PostgreSQL incluyen los comprobantes. Para corregir un gasto, anularlo con motivo y registrar el correcto. El motivo queda visible para el propietario.

## Prueba de interfaz de cartera

Para validar el flujo completo con Edge y Playwright, usar `$env:PHASE5_EDGE='1'` en la sesión de PowerShell antes de ejecutar `.\scripts\run_patch009_integration.ps1`. El navegador envía sus solicitudes a FastAPI mediante TestClient, con la base aislada del runner. El caso comprueba acceso administrativo, saldo tras conciliación y cambio de mes.

Con Edge y Playwright para Python instalados, ejecutar `.\.venv\Scripts\python.exe scripts/check_phase5_ui.py`. El navegador intercepta las solicitudes y usa respuestas locales simuladas. La integración HTTP con datos persistentes se comprueba aparte con el runner protegido.

## Worker de pagos IMAP (Fase 4)

- En producción, el scheduler activa el ciclo según `IMAP_POLL_SECONDS` únicamente cuando host, usuario, secreto y allowlist están configurados. `IMAP_TRUSTED_AUTHSERV_ID` sigue siendo obligatorio para auto-confirmar: sin DMARC confiable, el aviso se persiste para revisión.
- El worker lee con `BODY.PEEK[]` y confirma con `\Seen` solo después de la persistencia. Si falla la conexión o el procesamiento, registra el tipo de error sin cuerpo/credenciales en `imap_worker_status` y deja el mensaje sin acuse para el siguiente ciclo. La clave fingerprint evita aplicar el mismo pago dos veces.
- El estado del panel deriva “activo” de la presencia del job `imap-payments` en el scheduler en ejecución. En pruebas, `PATCH009_TEST_MODE=1` pausa los workers aunque IMAP esté configurado; por eso `last_run_at` puede seguir vacío y el panel lo identifica como pausa deliberada.
- El panel administrativo “Revisión de pagos” muestra el ciclo más reciente, avisos persistidos por estado y correos pendientes, fallidos y enviados. `imap_worker_status` conserva último ciclo/error tras reinicios; solo guarda el tipo de excepción para no filtrar contenido del mensaje ni datos de transporte.
- Los administradores pueden consultar destinatario/asunto/intentos/error de los fallos y solicitar un reintento. La acción reinicia el contador de intentos, limpia el error anterior, devuelve el correo a `pending` y genera evento de auditoría; el envío ocurre en el próximo ciclo SMTP configurado.
- Nunca probar conectividad IMAP/SMTP real en suites. El runner protegido valida primero contenedor, puerto, base y volumen y activa `PATCH009_TEST_MODE`; no ejecutar pytest directamente ni usar la configuración normal para pruebas.

## Principios obligatorios

- No usar la base original/local `alquileres` en puerto 5432 para pruebas. No ejecutar allí migraciones.
- El único destino autorizado para integración local es PostgreSQL `127.0.0.1:55432/alquileres_test`, dentro de `rental-control-system-test-db` y el volumen dedicado `rental-control-system_test_postgres_data`.
- Antes de ejecutar, comprobar que Docker Engine responde y que nombre, estado, puerto y volumen coinciden. Si el cliente Docker no permite demostrarlo, detenerse y no probar con otro destino.
- Nunca imprimir `.env`, credenciales, tokens ni valores secretos de configuración. Los informes solo pueden mostrar host, puerto y nombre de la base.
- No crear/eliminar contenedores ni volúmenes, ni modificar la base original, salvo autorización explícita para una operación sensible.

## Herramientas de validación disponibles

- `scripts/run_patch009_integration.ps1`: valida el contenedor/volumen/puerto/identidad aislados, fija `PATCH009_TEST_MODE=1` y una URL explícita de pruebas, lee la revisión Alembic y ejecuta pytest.
- `scripts/migrate_phase2_test_db.ps1`: valida el mismo destino y ejecuta `alembic upgrade head` exclusivamente en la base aislada. Ejecutarlo solo cuando la migración de pruebas forme parte del alcance autorizado.
- `scripts/start_patch009_web.ps1`: inicia FastAPI en modo de prueba contra la base aislada tras las verificaciones. Predetermina el puerto 18009; comprobar disponibilidad desde el mismo entorno de red antes de iniciar.
- `app/core/test_db_safety.py`, `app/core/database.py` y `migrations/env.py`: barreras fail-closed para los flujos protegidos.

No usar `docker-compose.yml` para ejecutar pruebas: declara el servicio local `db` en puerto 5432 y volumen `postgres_data`, que pertenece al entorno original/local. No copiar valores de `.env` a scripts ni al chat.

## Estado operativo anotado (13-12-2026)

- Docker Desktop aparecía con Engine running.
- Contenedor aislado `rental-control-system-test-db`: activo, publica solo `127.0.0.1:55432` y usa el volumen dedicado esperado.
- Contenedor original `rental-control-system-db-1`: activo y saludable en 5432. No se usó para ejecutar la aplicación ni pruebas.
- Aplicación local: `http://127.0.0.1:18011`, dirigida al contenedor aislado. Confirmar que siga activa al retomar; no asumir persistencia de ese proceso entre sesiones.
- No hay despliegue registrado.

## Datos y archivos

- `.env` contiene configuración local sensible: no leerlo para mostrar valores ni incluirlo en informes, paquetes o documentación.
- `storage/` contiene archivos de la aplicación. No borrar contratos, recibos, fotos, datos ni respaldos como parte de limpieza rutinaria.
- Los archivos `_backups/` y respaldos con sufijo `.backup_*` son evidencia/datos protegidos; no eliminarlos ni sobrescribirlos.

## Incidentes y recuperación

Si Docker Engine no responde, distinguir estado de la interfaz Docker Desktop del acceso del cliente Docker. Diagnosticar primero servicio/proceso, logs y disponibilidad del motor sin revelar secretos. No reiniciar ni recrear contenedores por defecto: confirmar su estado y preservar volúmenes. Si se requiere reinicio, limitarlo al componente que falle y nunca usar la base original para recuperar pruebas.

### Estado observado 2026-12-14

- En el primer intento el proceso restringido recibió acceso denegado al pipe. Con acceso de solo lectura autorizado se verificó Docker Engine 29.10.1 y la configuración de ambos contenedores.
- Se inició solo `rental-control-system-test-db`: running, publica `127.0.0.1:55432`, usa `rental-control-system_test_postgres_data` y `pg_isready` responde. El contenedor original `rental-control-system-db-1` permanece exited, monta `rental-control-system_postgres_data` y no fue iniciado ni modificado.
- La revisión Alembic `c1f3e5a7d902` y la suite 115/115 (última corrida: 20.26 s) se ejecutaron solo en `127.0.0.1:55432/alquileres_test` mediante scripts protegidos.
- La configuración efectiva normal de la app es `localhost:5432/alquileres` (no se consultó ni se conectó); `app/core/database.py` ahora rechaza ese destino. La aplicación de revisión en `127.0.0.1:18009` no respondió en la última comprobación; intentos desde una sesión diferente informaron Uvicorn listo, pero no dejaron HTTP accesible. No afirmar disponibilidad mientras health no responda desde el navegador/host del usuario.
- No hay despliegue registrado. El contenedor aislado de pruebas permanece activo; la app web no se verificó accesible en la última sesión.

### Validación de remitente IMAP

El ciclo identifica mensajes por UID IMAP, no por número de secuencia. Las búsquedas y lecturas fallidas registran el tipo de error del ciclo y no marcan el mensaje como leído; se vuelve a evaluar en el siguiente sondeo. El mensaje se confirma con UID solo después de persistir aviso/duplicado.

- `IMAP_TRUSTED_AUTHSERV_ID` está vacío por defecto; con ese valor los mensajes se guardan para revisión y nunca se auto-confirman.
- Para habilitar auto-confirmación, el proveedor del buzón que recibe avisos bancarios aún no está confirmado. El Gmail del cliente para recibir reportes es otro flujo y no debe usarse como authserv-id IMAP. El resultado debe incluir `dmarc=pass` y `header.from` exactamente alineado con el dominio de `From`, además de allowlist y coincidencia exacta de contrato, referencia e importe.
- Si no se confirma el saneamiento de encabezados o el authserv-id observado, mantener el valor vacío y usar revisión administrativa.

### Correo saliente de reportes

- Cada persona configura su propia dirección receptora desde el perfil. Gmail es un destino válido, no una cuenta que la persona deba conectar. No pedir contraseñas ni permisos OAuth de sus buzones.
- El envío sale por el SMTP institucional configurado por el operador (`EMAIL_SMTP_HOST`, `EMAIL_SMTP_PORT`, `EMAIL_SMTP_USERNAME`, `EMAIL_SMTP_PASSWORD`, `EMAIL_FROM_ADDRESS`, `EMAIL_SMTP_USE_SSL`, `EMAIL_POLL_SECONDS`). Mantener secretos únicamente en el entorno seguro de ejecución, nunca en `.env.example`, documentación, scripts versionados ni informes.
- El sistema no encola reportes sensibles para direcciones sin verificar. La cola `outbound_emails` es durable y reintenta fallos limitadamente. El cambio de destino cancela notificaciones y verificaciones pendientes del destino anterior.
- `PATCH009_TEST_MODE=1` no inicia trabajadores de correo externos. Las pruebas del dispatcher sustituyen el transporte SMTP; no se envía correo real desde la suite.
- Estado de validación 14-12-2026: SMTP no configurado en el entorno local. La migración `f6a2b8d4c901` y suite (117 passed en 22.01 s) usan exclusivamente la base aislada de pruebas. Antes de dar por operativa la entrega hay que configurar un remitente de plataforma y validar el mensaje de verificación y un reporte de extremo a extremo con buzones de prueba autorizados. IMAP de avisos bancarios es configuración separada.

### Seguimiento operativo (14-12-2026)

- Docker Engine 29.10.1 respondió. El contenedor de pruebas está activo y aislado en loopback `127.0.0.1:55432` con volumen `rental-control-system_test_postgres_data`. El contenedor original `rental-control-system-db-1` permanece Exited y su volumen `rental-control-system_postgres_data` separado. No iniciar/recrear ninguno durante pruebas.
- Suite protegida más reciente: 118 passed en 22.13 s, solo `127.0.0.1:55432/alquileres_test`, revisión `f6a2b8d4c901`; no hubo migración en esa corrida.
- La configuración normal de `DATABASE_URL` apunta a `localhost:5432/alquileres`; no conectarse. La aplicación bloquea ese destino y el script fija y verifica el destino de pruebas.
- Estado SMTP/IMAP local no configurado; ningún correo externo fue enviado. Mantener cola SMTP sin despacho hasta que se configure el remitente global. Mantener la confirmación automática IMAP deshabilitada y los avisos en revisión hasta validar proveedor y autenticación confiable.
- Edge cargó la pantalla de login en `127.0.0.1:18010`; no hubo sesión autenticada. Edge recibió `status=ok`, `database=ok` desde `/health`; la consulta directa de PowerShell expiró, mientras que los logs registraron la petición desde el navegador.

### Cuenta administrativa central de correo

Configurar la misma dirección administrativa en `EMAIL_SMTP_USERNAME`/`EMAIL_FROM_ADDRESS` e `IMAP_USERNAME`; completar servidor, puerto y autenticación con el mecanismo seguro que admita el proveedor. No usar las contraseñas de los destinatarios ni guardar secretos en documentación. La habilitación de SMTP no activa por sí sola auto-confirmación bancaria: primero confirmar que IMAP limpia encabezados falsificados y entrega `Authentication-Results` con un `authserv-id` estable. Hasta entonces mantener `IMAP_TRUSTED_AUTHSERV_ID` vacío y resolver avisos manualmente.

### Resultado de pruebas reales SMTP/IMAP (14-12-2026)

- SMTP real aceptó un mensaje neutro de prueba. IMAP Gmail autenticó y seleccionó INBOX en modo readonly; no se leyó cuerpo ni se cambió estado de mensaje.
- Variables visibles (sin secretos): SMTP está listo para `smtp.gmail.com:587`; falta fijar explícitamente `EMAIL_FROM_ADDRESS`. El host IMAP efectivo sigue `imap.example.com`; corregirlo a `imap.gmail.com` antes de usar el worker.
- La suite protegida pasó 118/118 en 22.88 s contra `127.0.0.1:55432/alquileres_test`, revisión `f6a2b8d4c901`, sin migraciones. Esas pruebas procesan avisos sintéticos; no tocaron la bandeja bancaria real.
- No configurar `IMAP_TRUSTED_AUTHSERV_ID` hasta confirmar la frontera de autenticación y el mensaje legítimo del banco. La revisión manual sigue siendo el comportamiento seguro.

### Estado local tras corregir IMAP_HOST (14-12-2026)

- SMTP e IMAP autentican en Gmail con secretos presentes; login IMAP y selección readonly aprobados. SMTP aceptó el mensaje neutro previo. No se leyeron correos.
- Suite protegida: 118 passed en 22.11 s contra la DB aislada, sin migraciones.
- Reemplazar valores de ejemplo en `IMAP_ALLOWED_SENDERS` por el remitente bancario real autorizado. Validar `Authentication-Results` y authserv-id de un aviso de prueba antes de establecer `IMAP_TRUSTED_AUTHSERV_ID`. Mantener modo manual hasta entonces.

### Revisión de encabezados de prueba autorizada

- IMAP readonly + BODY.PEEK recuperó únicamente encabezados seleccionados. Ocho avisos recientes candidatos reportan SPF/DKIM/DMARC pass desde `mx.google.com`.
- No se leyeron cuerpos ni adjuntos ni se modificó el buzón. No se consultó la base de datos.
- La allowlist sigue siendo de ejemplo y no coincide; authserv-id no configurado. Mantener revisión administrativa hasta identificar el remitente bancario real y configurar ambos valores.

### Remitente Bancolombia: encabezados verificados

- 52 resultados por From exacto; se revisaron los 10 más recientes. Todos confirmaron From exacto y SPF/DKIM/DMARC pass en `mx.google.com`.
- Lectura limitada a headers con BODY.PEEK/readonly: sin cuerpo, adjuntos ni cambios al buzón.
- No se configuró aún la allowlist ni el authserv-id de confianza. Mantener la conciliación automática cerrada hasta completar el bloque sintético aislado.

### Authserv Gmail validado en encabezados

- Valor de `IMAP_TRUSTED_AUTHSERV_ID`: `mx.google.com`.
- El validador del worker aceptó diez encabezados recientes; SPF/DKIM/DMARC pass y sin duplicados. IMAP usó readonly + BODY.PEEK; ninguna base de datos fue importada o consultada.
- Aún no configurado en entorno; mantener auto-confirmación deshabilitada hasta actualizar allowlist y pasar prueba sintética aislada.

## Cierre técnico local de Fase 3

- SMTP Gmail real: aceptación del correo neutro de prueba. IMAP Gmail real: autenticación y selección readonly. El aviso Bancolombia se revisó por headers solamente; SPF/DKIM/DMARC y la función de confianza dieron pass.
- El test sintético de persistencia ahora verifica el flujo de cabecera a conciliación exacta. Suite protegida: 118/118 en 22.28 s. Sin migraciones ni correo externo durante pytest.
- La config específica del remitente local se conserva en `.env` local; respaldo cifrado DPAPI, secretos no registrados. Cada cliente debe colocar sus credenciales/host, allowlist y authserv en su instalación.
- No procesar ni reconciliar la transferencia real. Sin cambios de producción. Mantener Git sin commit hasta separar parches mezclados.

### Entrega de continuidad

Se generó `deliverables/FASE3_CONTINUIDAD_20261214.zip`, instantánea completa de código con fuentes, pruebas, scripts y docs; se excluyeron `.env`, credenciales, datos, almacenamiento, respaldos, `.git` y entornos virtuales. El manifiesto documenta que es snapshot y contiene hash. Antes de producción, cada cliente deberá configurar su propia cuenta de correo y base.

## 2026-12-29 UTC — Despliegue de validación

Instalación privada c423bf0 en /opt/control-alquileres. Unidad control-alquileres habilitada con un proceso y Nginx en 8080 restringido por IP de destino Tailscale y rango de origen. HTTP dentro del túnel, sin TLS. PostgreSQL 16 por socket con autenticación peer en alquileres_validacion. Backend y PostgreSQL escuchan TCP solo en loopback. Python 3.12 con bcrypt<5, Node 24 y pnpm con lockfile. Revisar systemctl is-active control-alquileres, nginx -t y /health. Respaldo inicial vacío verificado con pg_restore -l, sin prueba de restauración. No se configuraron canales externos.
