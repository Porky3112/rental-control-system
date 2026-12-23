# Arquitectura técnica

## Preparación de servidor Linux

Instalación nativa Linux con servicio de usuario y grupo alquileres, almacenamiento privado y Nginx con límite de 52 MiB por solicitud para cinco adjuntos. Se mantiene un único proceso.

## Registro manual de pagos recibidos

POST /api/finance/manual-payment/with-proofs recibe declaration y confirmation como campos JSON y files multipart. Valida antes de registrar. Los metadatos de adjuntos se relacionan con la declaración y se confirman junto con el pago. El sistema de archivos permanece fuera de la transacción SQL. Se conserva la ruta JSON sin adjuntos.

## QR Integrado Bancolombia pendiente de activación

El adaptador de app/routers/bank_qr.py está desconectado. Sus modelos son internos. La orden enlaza AuditEvent con PaymentIntent del inquilino por operación y comercio. Se compara referencia, COP, vigencia y valor. La transacción identifica reintentos en BankPaymentNotice. El adaptador debe autenticar al banco y verificar abono definitivo antes de conciliar. El documento solo ayuda a identificar al titular en revisión.


## 2026-12-22 — Presentación y documentos de cobro

El router files usa permisos por rol y visibilidad del contrato o referencia. Las versiones de plantilla y los soportes se indexan en AuditEvent mediante identificadores generados en servidor. Un pago asociado a una declaración usa el mismo conjunto de soportes antes y después de la confirmación. La descarga para firma rellena los campos de texto PDF compatibles mediante pypdf sin alterar el archivo de origen. No cambia la emisión automática, el histórico ni la lógica financiera.

## 2026-12-19 — Preferencias de entrega y Baileys

Esta sección sustituye la descripción anterior del adaptador HTTP y SMS. La cola outbound_emails sirve para ambos canales. Las claves wa: separan los mensajes móviles del correo. El despachador vuelve a validar destinatario, preferencia y estado de la obligación. Los recordatorios usan la intersección de canales elegidos por la regla y la persona. Los correos de verificación siguen por correo. Se comprueban los límites del almacenamiento privado para los adjuntos.

FastAPI inicia un proceso Node local por instalación y se comunica mediante flujos privados. Baileys conecta WhatsApp Web, verifica que el número vinculado coincida con el remitente y conserva la sesión en almacenamiento privado. SQLite marca cada clave antes del envío. Un resultado ambiguo queda en review para prevenir duplicados. La aceptación por WhatsApp no acredita lectura. Sin proveedor SMS. La conciliación IMAP sigue independiente.

## Fase 8 · 18-12-2026

- La configuración pública de marca y las preferencias privadas de instalación usan un archivo JSON reemplazado atómicamente en el directorio privado de contratos. Un cliente por instalación. Las claves permanecen en la configuración del servidor.
- Los PDF firmados se validan con pypdf, conservan los bytes recibidos y se versionan en signed por contrato. Un evento de auditoría identifica la última versión. Descarga por administradores o propietario relacionado. El sistema no verifica la validez jurídica ni criptográfica de las firmas.
- El pago manual reutiliza la reserva con bloqueo del contrato y la confirmación en una transacción. Registra al administrador, imputación, recibo y notificación. Se protege el saldo reservado. Los conceptos con vínculos contractuales se conservan.
- Cartera filtra las obligaciones del administrador por periodo, titular, propiedad, contrato e importes. La comparación de caja agrupa por mes de Bogotá y propiedad autorizada, sin duplicar ingresos por asignación. Máximo 36 meses por consulta.
- Las reglas globales admiten correo, WhatsApp y SMS. La cola SMTP conserva su verificación de correo. Mensajería móvil usa un adaptador HTTP con clave de idempotencia por canal, contrato y día. La aceptación del adaptador queda en auditoría y no certifica entrega al teléfono.

## Automatización de cobros

`d73be621ac09` guarda en `monthly_obligations` la tasa y la gracia de cada emisión. La migración toma la tasa efectiva previa y gracia cero para las obligaciones existentes. No reescribe PDF ni modifica sus importes. Los contratos previos conservan su criterio hasta actualizar expresamente la gracia. Al desactivar recargos la tasa de las nuevas obligaciones es cero.

`/api/alert-rules` permite consultar y crear reglas de correo y PUT por ID permite editar y pausar. `app/services/collection.py` usa la generación mensual idempotente. Prepara el mes actual y anticipa los siguientes solo hasta el horizonte del aviso más temprano. Calcula saldos al día, omite contratos con pagos sin asignar y consolida recordatorios por contrato y fecha local. El aviso de emisión y el recibo de pago son mensajes separados. Antes de despachar recordatorios se comprueba de nuevo el saldo y la regla. Los reportes de conciliación que ya no aplican se cancelan.

`notify_unconfirmed` vincula avisos autenticados a una referencia pendiente y contrato coincidente. Encola correo sin adjunto para el inquilino verificado por aviso y estado. La API de referencias devuelve `review_status` sin exponer mensajes ni motivos internos.

La columna JSON opcional `properties.features` conserva las características. El inquilino se consulta según el contrato activo dentro de las propiedades autorizadas, sin duplicar datos personales.

## Medios de pago y confirmación de recaudo

`payment_channels` conserva los datos anteriores y añade `destination` y `qr_image` mediante `a80ce615db27`. El destino es texto para conservar ceros iniciales, llaves y teléfonos. La imagen se almacena como URI de datos PNG o JPEG comprobada por Pillow. Se valida el formato, no la identidad del beneficiario ni el contenido bancario del QR. Cada medio es común a toda la instalación.

`POST /api/payment-channels` y `PUT /api/payment-channels/{id}` requieren admin o superadmin y registran el actor en auditoría. `GET /api/payment-channels` lista medios activos a usuarios autenticados. Solo administración puede incluir los inactivos con `include_inactive=true`. El formulario usa `qr_image` para cargar archivos. Las rutas históricas en `image_path` se siguen leyendo en registros existentes.

El módulo Pagar muestra referencias pendientes y el último pago confirmado por referencia. Actualiza la consulta cada 30 segundos mientras está visible. Las transferencias se realizan en la aplicación bancaria. Crear una referencia, copiar la llave o ver el QR no acredita dinero. El servicio financiero registra el pago, asigna los importes y encola las notificaciones antes del commit. El envío SMTP ocurre después en un ciclo independiente. Un fallo de entrega del correo no anula un pago persistido.

## Navegación de módulos

`app/static/modules.js` mantiene una sola sección activa y sincroniza el menú lateral y el selector móvil. Observa el atributo `hidden` que gestionan los módulos existentes según el perfil y la disponibilidad de datos. El servidor conserva el control de permisos. La sesión vuelve al resumen al salir.

La paginación de propiedades se realiza en el navegador sobre la lista autorizada completa. El filtro y la búsqueda se aplican antes de paginar. Se renderizan hasta diez filas y se solicitan las fotos al desplegar el inmueble. La paginación no reduce el tamaño de la respuesta de la API.

## Fase 7 — Flujo de caja mensual

`GET /api/finance/properties/{property_id}/cash-flow?year=2026&month=12` comparte el control de acceso de gastos. Administración y el propietario actual del inmueble pueden consultar sus movimientos. Los inquilinos no tienen acceso.

La consulta usa `UNION ALL` para leer pagos confirmados y gastos vigentes en una sola sentencia. Cada pago cuenta una vez por su fecha efectiva, incluso si aún no se ha distribuido entre obligaciones. Se usa un intervalo desde medianoche de Bogotá hasta el inicio del siguiente mes, sin incluir ese extremo. Los gastos usan su fecha de pago. Los totales en COP se calculan con Decimal y se entregan como cadenas. El flujo neto equivale a ingresos menos egresos. La página genera el CSV con la misma respuesta consultada.

## Fase 6 — Gastos pagados

La tabla `property_expenses` (revisión `b6e12a45fc90`, sucesora de `e3f4a5b6c702`) vincula cada gasto a una propiedad. El importe usa `NUMERIC(14,2)` en COP. La fecha de pago determina el mes y se compara con el día actual en Bogotá. El comprobante opcional se almacena en PostgreSQL como BYTEA con carga diferida. El listado solo consulta su existencia.

- `GET /api/properties/{property_id}/expenses?year=2026&month=12` devuelve el historial del mes y la suma de los gastos vigentes. El propietario actual puede consultar únicamente sus inmuebles. Administración puede consultar todos. Los inquilinos carecen de acceso.
- `POST /api/properties/{property_id}/expenses` recibe concepto, importe, fecha de pago y PDF opcional mediante formulario. Solo admin y superadmin pueden registrar gastos.
- `GET /api/properties/{property_id}/expenses/{expense_id}/receipt` aplica el mismo control de lectura y entrega el PDF como adjunto sin caché.
- `POST /api/properties/{property_id}/expenses/{expense_id}/void` requiere administración y motivo. Bloquea la fila y rechaza una segunda anulación con HTTP 409. Tanto el alta como la anulación registran el actor en `audit_events` dentro de la misma transacción.

## Cartera mensual

`GET /api/finance/monthly-summary?year=2026&month=12` admite admin y superadmin. Agrupa las obligaciones del periodo por ID de propiedad y calcula el total general. Reutiliza `obligation_balance` sin reservas y suma las asignaciones de pagos confirmados hasta la fecha local. Los importes viajan como cadenas decimales. Se excluyen propiedades sin obligaciones en el periodo y pagos sin asignación. La consulta es de lectura y no requiere migración.

## Vista general

```text
Navegador
  ├─ HTML/CSS/JavaScript (app/static)
  └─ JSON/HTTP con JWT
       ↓
FastAPI (app/main.py)
  ├─ routers: autenticación, administración, propiedades, contratos,
  │  reconstrucción documental, obligaciones, pagos y finanzas
  ├─ dependencies: sesión y control de acceso por rol
  ├─ services: pagos, acceso a recursos, PDFs, fotos, IMAP y correo saliente
  └─ SQLAlchemy asíncrono
       ↓
PostgreSQL ← esquema versionado por Alembic
```

## Componentes

- `app/main.py`: crea la aplicación, monta routers y archivos estáticos, comprueba conectividad en el arranque y crea el administrador bootstrap si no existe. No crea tablas; el esquema corresponde a Alembic.
- `app/routers/auth.py`: inicio de sesión JWT y perfil.
- `app/routers/admin.py`: usuarios/administración, propiedades, conceptos y cargos, canales, alertas, dashboard y cuenta.
- `app/routers/property_admin.py`: gestión y ciclo de vida de usuarios, propietarios, inquilinos y propiedades.
- `app/routers/contracts.py` y `contract_reconstruction.py`: contratos, historial, terminación y documentos.
- `app/routers/obligations.py`: generación y consulta de obligaciones mensuales.
- `app/routers/payments.py` y `app/services/payments.py`: compatibilidad de registro, historial acotado por rol y recibos; admin/superadmin consultan globalmente, propietario por inmuebles propios e inquilino por sus contratos, incluidos los terminados. Las respuestas no exponen el cuerpo bruto de avisos.
- Descarga web del recibo: los enlaces no navegan directamente a la ruta JWT; el frontend hace `fetch` con Bearer, valida `application/pdf` y descarga un `Blob` local. El endpoint mantiene autorización por contrato: admin global, propietario asociado o inquilino titular.
- `app/routers/finance.py` y `app/services/finance.py`: saldos, mora diaria simple, declaraciones, asignación capital/mora y conciliación.
- `app/services/imap_worker.py`: usa UID IMAP estable para búsqueda, lectura/acuso; captura errores de búsqueda/lectura sin confirmar el mensaje. Huella por mensaje; auto-confirmación exige remitente permitido, DMARC pass, `Authentication-Results` del authserv-id confiable configurado y dominio DMARC alineado, más contrato, referencia e importe exactos. Si no se configura el authserv-id, los avisos quedan pendientes. El cuerpo no se persiste.
- `app/services/email_notifications.py`: guarda correos salientes en `outbound_emails`, con deduplicación, reintentos y envío SMTP TLS. Cada `User` tiene un destinatario de reportes independiente, pendiente de verificación. El usuario no autoriza acceso a su buzón ni entrega su contraseña; el SMTP pertenece a la plataforma. Se notifican documentos de contrato y recibos al inquilino y propietario relacionados, y eventos financieros a administradores activos con correo verificado. Las obligaciones se informan a inquilino, propietario y administradores; referencias de pago al inquilino; avisos bancarios en revisión a administradores.
- `app/models/entities.py`: entidades SQLAlchemy, incluidos `User`, `Property`, `Contract`, `ChargeConcept`, `ContractCharge`, `MonthlyObligation`, `Payment`, `AuditEvent` y `Notification`.
- `app/static/index.html`, `app.js`, `contracts.js`, `styles.css` y `contracts.css`: interfaz servida por la misma aplicación.
- `migrations/versions/`: historial de esquema. La migración `a71f2d8c9b30` añade política de prorrateo y obligaciones; su padre es `f2a8c6d9e410`.

## Persistencia y seguridad

- FastAPI consume PostgreSQL con SQLAlchemy asíncrono (`asyncpg`). Alembic es el mecanismo de cambios de esquema.
- `PATCH009_TEST_MODE=1` exige que `DATABASE_URL` sea explícita y apunte exactamente a `127.0.0.1:55432/alquileres_test` antes de crear el motor de pruebas.
- `app/core/database.py` también bloquea la base local protegida `localhost/127.0.0.1:5432/alquileres` al importar la aplicación, incluso fuera de pytest; `migrations/env.py` conserva una barrera independiente.
- `migrations/env.py` rechaza la base local protegida `alquileres` en el puerto 5432 y aplica la validación estricta de base de pruebas cuando está activo el modo de pruebas.
- El test runner y los scripts de migración comprueban nombre, puerto, contenedor y volumen aislado. No relajar estas verificaciones.
- Los roles, estado del usuario y pertenencia de recursos deben verificarse en backend en cada petición; ocultar botones en el frontend no sustituye autorización.
- El correo de destino solo recibe datos tras verificación. Los trabajos de envío se persisten dentro de la misma transacción de negocio, no envían en línea al responder HTTP, y no se despachan en `PATCH009_TEST_MODE`. Si falta SMTP global, la cola queda pendiente y el perfil informa que el envío no está configurado.
- La auditoría registra acciones de dominio. No debe guardar rutas internas de archivos ni documentos de identidad completos en respuestas o auditoría expuesta.

## Flujo de obligaciones

El administrador solicita año y mes; se crean filas de obligación únicas por contrato y periodo. El cálculo contempla canon, cargos recurrentes, cargos únicos con su fecha seleccionada y regla de mes parcial del contrato. Las filas conservan un desglose.

## Flujo financiero (en validación)

- El inquilino reserva abonos por obligación con una referencia única; las reservas reducen temporalmente el disponible.
- La mora diaria simple se aplica al capital pendiente después de la gracia efectiva de cada obligación, sin capitalizar intereses.
- Los pagos confirmados registran el desglose de capital/mora y aplican capital primero conforme a los términos expresos del contrato.
- Los avisos IMAP solo se auto-confirman con remitente permitido y coincidencia exacta de contrato, referencia e importe. La revisión manual también exige referencia presente y exacta. Los demás quedan en revisión administrativa sin persistir el cuerpo ni el asunto del correo.
- Los pagos históricos sin asignación quedan disponibles para conciliación por administradores. Migración `c1f3e5a7d902` y validación HTTP contra PostgreSQL aislado completadas; suite 115/115.

## Integraciones externas y límites

El worker IMAP solo se programa con configuración completa. La conciliación es una regla de negocio basada en avisos; no equivale a una confirmación directa del banco ni a una pasarela. La allowlist `From` no demuestra autenticidad por sí sola. El auto-confirm requiere además `IMAP_TRUSTED_AUTHSERV_ID`, DMARC pass y dominio alineado. No se ha confirmado el proveedor IMAP que recibe los avisos bancarios. El correo que registra cada usuario es el destinatario de reportes salientes y no identifica el origen de los avisos bancarios. Solo configurar el authserv-id tras confirmar que la ruta elimina encabezados `Authentication-Results` inyectados por remitentes y agrega sus propios resultados; si no puede demostrarse esa frontera de confianza, dejar la variable vacía y mantener revisión manual. No presentar la integración como productiva sin proveedor, autenticación, trazabilidad y pruebas reales autorizadas.

El SMTP saliente es una integración global de plataforma; cada cuenta registra únicamente su dirección destinataria. Variables `EMAIL_SMTP_HOST`, `EMAIL_SMTP_PORT`, `EMAIL_SMTP_USERNAME`, `EMAIL_SMTP_PASSWORD`, `EMAIL_FROM_ADDRESS`, `EMAIL_SMTP_USE_SSL` y `EMAIL_POLL_SECONDS`. La entrega externa requiere configurar el remitente y probar TLS con el proveedor autorizado. No pedir ni almacenar contraseñas de Gmail de clientes. Migración del outbox: `f6a2b8d4c901`; validación HTTP y persistencia contra la base de pruebas, 117/117.

### Buzón central de plataforma

El buzón del administrador es el punto único de la plataforma: SMTP lo usa como remitente de reportes; IMAP lee avisos bancarios recibidos en esa misma cuenta. Los destinos por usuario permanecen separados y solo son receptores verificados. La configuración usa variables SMTP e IMAP distintas, ya que son conexiones diferentes aunque compartan la dirección de correo.
# Recepción de pagos bancarios — Fase 4 (14-12-2026)

- El worker IMAP consulta mensajes `UNSEEN` con `BODY.PEEK[]`, conserva el fingerprint SHA-256 como clave idempotente y procesa cada aviso a través de la conciliación Fase 3.
- El mensaje solo se marca `\Seen` después de que el aviso o su duplicado quedó confirmado en la base. Errores de lectura, persistencia o acuse quedan registrados en `imap_worker_status` y el mensaje permanece elegible para reintento cuando no se confirmó el procesamiento.
- `GET /api/finance/processing-status` expone a administradores conteos de avisos y cola de correo, configuración activa y estado del último ciclo; no devuelve contenido de mensajes ni datos sensibles de configuración.
- Distingue credenciales IMAP configuradas (`imap_configured`) de polling realmente programado (`imap_polling`). En `PATCH009_TEST_MODE`, el panel reporta “pausado en modo de pruebas”; no presenta la mera presencia de configuración como worker activo.
- `imap_worker_status` es una fila singleton administrada por Alembic; el worker persiste inicio, éxito, cantidad procesada y último tipo de error. El detalle no contiene cuerpo del correo, credenciales ni texto arbitrario de excepciones.
- `GET /api/finance/email-deliveries?status=failed` lista metadatos sanitizados y `POST /api/finance/email-deliveries/{id}/retry` permite al admin reencolar manualmente un envío fallido con auditoría.
- La pantalla administrativa consulta `/api/finance/bank-notices` por estado (`pending`, `matched`, `rejected`); el historial conciliado incluye enlace al recibo asociado y los listados no exponen contenido bruto.
- El panel admin integra ese resumen con la revisión de avisos, pagos y enlaces a recibos PDF. La creación del recibo y el encolado deduplicado a inquilino, propietario y administradores siguen en los servicios transaccionales existentes.
- La migración `e3f4a5b6c702` crea el estado durable del worker. La ejecución de pruebas se aísla con `PATCH009_TEST_MODE=1`, que impide iniciar workers IMAP/SMTP.
