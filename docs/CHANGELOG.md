# Historial de cambios y validación

## Preparación de servidor Linux

Cambios en .gitattributes, deploy/{ubuntu-install.sh,control-alquileres.service,nginx.conf}, docs/SERVIDOR_LINUX.md y los cinco documentos de seguimiento. Imagen Linux Debian construida. Sin red pasaron bash -n, pip check, carga de API con 70 rutas OpenAPI, comprobación de contraseña sintética, sintaxis de server.mjs e importación de Baileys y qrcode en Node 24.24.0. nginx -t correcto. Sin migración, instalación completa de Ubuntu ni despliegue.

## Filtros de usuarios

app/static/{index.html,layout.css}, tests/integration/test_phase3_finance_http.py y CHANGELOG, PROJECT_CONTEXT y ROADMAP. Suite protegida con Edge y PostgreSQL aislado, polish_workflows: 1 passed, 126 deselected in 26.30s. Sin despliegue.

## Registro manual de pagos recibidos

Revisión de pagos muestra el registro manual con búsqueda y adjuntos opcionales. Cambios en app/routers/{files,finance}.py, app/static/{index.html,app.js,layout.css}, tests/integration/test_phase3_finance_http.py y los cinco documentos de seguimiento. Suite protegida polish_workflows con Edge y PostgreSQL aislado: 1 passed, 126 deselected in 23.55s. Pago sin adjuntos, archivo inválido, permisos y dos PDF desde la web. Demo local reiniciada y formulario verificado. Sin migración ni despliegue de producción.

## Título en mayúsculas

app/static/layout.css e index.html y documentos CHANGELOG, PROJECT_CONTEXT y ROADMAP. Vista estática en Edge a 1440 y 390 px sin desbordamiento de cabecera. Sin despliegue.

## Tipografía y menú lateral

Ajuste visual de app/static/layout.css e index.html y actualización de CHANGELOG, PROJECT_CONTEXT y ROADMAP. Vista estática local en Edge a 1440 y 390 px: título visible, cabecera sin desbordamiento horizontal y degradado aplicado en ambos tamaños. Sin cambios de servidor ni despliegue.

## Comparar propiedades y encabezado

Se restauró Comparar en Caja y gastos y se añadió selección múltiple a Cartera. Banner integrado en la navegación con iluminación suave y recursos versionados. Archivos app/static/{index.html,layout.css,app.js,expenses.js}, tests/integration/{test_phase3_finance_http.py,test_phase6_expenses.py}, CHANGELOG, PROJECT_CONTEXT y ROADMAP. Edge y PostgreSQL aislado, expense_lifecycle y polish_workflows: 2 passed, 125 deselected in 35.81s. Captura revisada en 1280 × 720 y HTML de demo comprobado. Sin despliegue.

## Banner y consulta de caja

Se unificaron el banner y la consulta de caja en app/static/{app.js,layout.css,index.html,cash-flow.js,expenses.js}. Se actualizaron tests/integration/{test_phase3_finance_http.py,test_phase6_expenses.py} y los documentos CHANGELOG, PROJECT_CONTEXT y ROADMAP. Suite protegida con Edge y PostgreSQL aislado (expense_lifecycle y polish_workflows): 2 passed, 125 deselected in 35.53s. Sin migración ni despliegue.

## QR Integrado Bancolombia pendiente de activación

Preparación interna sin despliegue ni migración. Cambian app/main.py, app/routers/{bank_qr,finance}.py, app/services/finance.py, app/static/{index.html,app.js,payment-channels.js}, tests/integration/test_phase3_finance_http.py y los cinco documentos de seguimiento. Suite protegida en PostgreSQL aislado con Edge (bank_qr_boundary, channel_to_registered_receipt y payment_declaration_exact_confirmation): 3 passed, 124 deselected in 30.38s. Banco simulado, importe distinto en revisión, reintento sin doble recibo y permisos por cuenta. Edge verificó el estado inactivo. Falta probar emisión y notificación reales.


## 2026-12-22 — Presentación y documentos de cobro

Nueva vista azul de ingreso y navegación con FNGO, filtros de igual tamaño, plantilla PDF para firma en configuración y comprobantes múltiples en referencias y pagos. Aprobación manual sin cambios, pendiente de definición del cliente. Archivos en app/main.py, app/routers/files.py, app/static/{app.js,contracts.js,files.js,fngo.png,index.html,layout.css,modules.js,payment-channels.js}, tests/integration/test_phase3_finance_http.py y cinco documentos principales.

Suite protegida filtrada en alquileres_test con POLISH_EDGE, CHANNELS_EDGE y PHASE5_EDGE. 16 aprobadas, 110 deseleccionadas en 55,65 s. Incluye permisos sobre adjuntos, descarga desde el pago asociado, campos de plantilla, restauración, conservación del firmado, carga web múltiple y geometría de filtros. Demo reiniciada en 18009. Sin migración ni despliegue productivo.

## 2026-12-19 — Preferencias de entrega y Baileys

Separación de teléfono y WhatsApp obligatorio al crear usuarios. Preferencias de recepción, dos correos administrativos con etiquetas sencillas, selección de canales sin SMS, vinculación de empresa por QR y cola de mensajes y PDF con Baileys. No cambia el mecanismo de conciliación bancaria.

Cambios en app/core/config.py, main.py, models/entities.py, routers/{admin,auth,finance,property_admin}.py, schemas.py, services/{collection,email_notifications,installation,scheduler,whatsapp}.py, static/{app,installation,payment-channels,reminders}.js e index.html. También whatsapp/{package.json,pnpm-lock.yaml,server.mjs}, Dockerfile, .dockerignore, .gitignore, migraciones b716ae812cd9 y c63101b7a901, cinco documentos y pruebas de usuarios, permisos, esquemas y finanzas.

Migraciones aplicadas solo a alquileres_test en 55432. Tras corregir una indentación en el cierre de la aplicación, 126 pruebas aprobadas en 94,12 s con Edge. Comprobación final de permisos y pantallas, 2 aprobadas y 124 deseleccionadas en 23,14 s. Proceso Python–Node verificado sin conexión y envío bloqueado en pruebas. Demo reiniciada en 18009. Sin despliegue, compilación Docker ni envío externo. Siguiente paso, piloto autorizado de WhatsApp y validación de correo real.

## 2026-12-18 — Mi perfil

Perfil sin edición con nombre, rol, correo de acceso y fecha de alta en Bogotá. GET /api/auth/me incorpora joined_on. Cambios en app/routers/auth.py, app/static/{app.js,index.html,styles.css}, tests/test_phase2_property_management_api.py y tests/integration/test_phase3_finance_http.py. Suite protegida filtrada con POLISH_EDGE en alquileres_test, 2 aprobadas y 124 deseleccionadas en 22,90 s. Se comprobó el cambio de día UTC y la vista del inquilino en Edge. Demo local reiniciada, sin migración ni despliegue productivo. Pendiente integración externa de fase 8.

## 2026-12-18 — Fase 8, ajustes locales del cliente

- Configuración por rol, marca por instalación, remitente y buzón IMAP separados, avisos multicanal y medios de pago. Indicadores en Propiedades, teléfono identificado como WhatsApp, Contratos oculto en el menú del inquilino.
- Versiones de PDF firmado independientes de la plantilla, cobros con estado y alertas, pago manual con recibo, eliminación de conceptos sin vínculos, cartera ampliada con búsqueda e intervalo y comparación de caja por meses y propiedades. Detalle de transferencia con valor, concepto y referencia copiables.
- Archivos de app: core/config.py, schemas.py, routers/{admin,contracts,finance}.py, services/{collection,email_notifications,finance,imap_worker,installation,scheduler}.py, static/{app,cash-flow,contracts,installation,modules,payment-channels,reminders}.js, static/index.html y static/styles.css. También pyproject.toml, tests/integration/test_phase3_finance_http.py y los cinco documentos principales.
- Suite protegida sobre alquileres_test en 55432, revisión d73be621ac09. Primera pasada 125 correctas. Con Edge se detectó que la carga de perfil ocultaba la vista previa del QR. Tras la corrección, 126 pasaron en 98,03 s con POLISH_EDGE, CHANNELS_EDGE, COLLECTION_EDGE y PHASE5_EDGE. Se ejercitaron el registro manual y recibo, restricciones de acceso, PDF, filtros, caja, configuración, selección de canales y navegación. Demo local reiniciada en 18009, sin despliegue productivo.
- Pendientes: validar la integración específica de Bybis, SMS, IMAP y SMTP con los proveedores. Sin envíos ni transferencias reales. El QR publicado sigue siendo estático. Siguiente objetivo, emisión y expiración verificables de QR Bre-B con el proveedor y contraste del aviso bancario.

## 2026-12-17 — Avisos generales, mora y saldos acumulados

- Reglas generales de correo, emisión mensual programada con reglas activas y SMTP, comprobación de saldo antes de entregar y condiciones de mora por obligación nueva. Migración d73be621ac09 solo en PostgreSQL aislado. Sin despliegue ni correo real.
- Cambios en app/models/entities.py, app/schemas.py, app/routers/{admin,contracts,finance,obligations}.py, app/services/{collection,contract_documents,email_notifications,finance,scheduler}.py, app/static/{app.js,contracts.js,index.html,modules.js,reminders.js}, migración, tests/integration/test_phase3_finance_http.py y cinco documentos.
- Prueba dirigida con Edge, 1 passed y 124 deselected en 13,30 s. La primera suite detectó una carrera al reabrir una propiedad, 124 passed y 1 failed. El editor espera ahora a que recargue la lista y evita el doble envío. Suite protegida final con los cuatro recorridos Edge activos, **125 passed en 87,17 s**. Se verificaron anticipo, repetición, deduplicación, gracia efectiva, condiciones históricas, acumulación y supresión de aviso tras pago.
- Demo actualizada con dos inmuebles de ejemplo y dos reglas pausadas. Pendiente validar con SMTP e IMAP de la instalación de destino.

## 2026-12-17 — Pago sin confirmar

Cambios en app/services/finance.py, app/routers/finance.py, app/static/payment-channels.js, tests/integration/test_phase3_finance_http.py y los cinco documentos. Se alinearon los remitentes de prueba tras detectar un aviso no autorizado. Runner protegido con CHANNELS_EDGE, 1 passed, 123 deselected en 20,26 s. Importe incorrecto y descarte sin abono, dos reportes en cola, confirmación posterior única con PDF. PostgreSQL f70e610a9c25, correo simulado. Sin despliegue. Sigue la automatización de mora y avisos.

## 2026-12-17 — Propiedades y conceptos

Cambios en app/models/entities.py, app/schemas.py, app/routers/admin.py, app/static/{index.html,app.js,contracts.js}, migración f70e610a9c25 y tests/integration/test_phase6_expenses.py. El runner protegido con Edge y PostgreSQL aislado obtuvo 2 passed, 122 deselected en 17,51 s para propiedades y conceptos. Cinco documentos actualizados. Sin despliegue. Sigue la parametrización de cobros.

## 2026-12-17 — Medios de pago y comprobantes

- Alta, edición, activación y ocultación de medios globales con auditoría. Destino copiable, QR y referencias en Pagar. El texto del recibo distingue el registro en la plataforma de la creación de una referencia. La pantalla administrativa muestra el estado del buzón y del remitente.
- Backend en `app/models/entities.py`, `app/schemas.py`, `app/routers/admin.py`, `app/routers/finance.py`, `app/services/finance.py` y `app/services/email_notifications.py`. Pillow declarado en `pyproject.toml`. Migración `migrations/versions/a80ce615db27_payment_channel_details.py` aplicada únicamente en PostgreSQL aislado.
- Interfaz en `app/static/index.html`, `modules.js`, `app.js`, `payment-channels.js` y `styles.css`. Se actualizaron los cinco documentos de continuidad.
- `tests/integration/test_phase3_finance_http.py` cubre publicación desde Edge, lectura por inquilino, referencia, aviso IMAP simulado duplicado, confirmación única, PDF y tres mensajes con el mismo adjunto mediante SMTP simulado. Prueba dirigida **1 passed, 123 deselected en 19,18 s**. Suite protegida con CHANNELS_EDGE, PHASE5_EDGE y PHASE7_EDGE activos **124 passed en 80,26 s** en revisión `a80ce615db27`.
- Demo actualizada con dos ejemplos ficticios. Sin pagos reales, envío externo ni despliegue de producción. Siguiente paso para el cliente, contrastar plantillas bancarias anonimizadas y configurar los proveedores en su instalación.

## 2026-12-16 — Navegación modular y validación de fases 1 a 7

- Cambios estructurales en `app/static/index.html`, `modules.js`, `app.js` y `styles.css`. Una vista activa, navegación por rol, selector móvil y propiedades paginadas con detalle bajo demanda. Sin cambios en backend, migraciones ni despliegue.
- Se adaptaron `scripts/check_phase5_ui.py`, `tests/integration/test_phase3_finance_http.py` y `tests/integration/test_phase6_expenses.py`. Se actualizaron los cinco documentos de continuidad.
- `scripts/run_patch009_integration.ps1` con PHASE5_EDGE y PHASE7_EDGE activos, **123 passed en 62,12 s**, revisión `b6e12a45fc90`, PostgreSQL aislado. En Edge se comprobaron sesión y visibilidad por rol (1), propiedades, paginación, búsqueda, vista móvil de 390 px y contratos (2), saldos de obligaciones (3), aviso conciliado sintético y enlace de recibo (4), cartera y mes vacío (5), registro, PDF y anulación de gastos (6), flujo neto y descarga CSV (7). Pasaron la comprobación de sintaxis de los dos archivos JS modificados o nuevos y la revisión del diff.
- Siguiente paso pendiente de la instalación de destino, validar integraciones externas antes del uso operativo.

## 2026-12-16 — Cierre de Fase 7

- Flujo de caja por inmueble y mes en `app/routers/finance.py`. Suma pagos confirmados una sola vez y descuenta gastos vigentes. Se conservan los permisos de consulta de gastos. Sin nueva migración ni despliegue.
- Interfaz en `app/static/cash-flow.js`, `app/static/expenses.js`, `app/static/index.html` y `app/static/styles.css`. El CSV se genera con los datos de la pantalla. Se actualizaron los cinco documentos de continuidad.
- Se amplió `tests/integration/test_phase6_expenses.py`. El runner protegido con `PHASE7_EDGE=1` obtuvo **123 passed en 48,02 s** en PostgreSQL aislado, revisión `b6e12a45fc90`. Se verificaron permisos, cambio de mes en Bogotá, exclusión de pagos rechazados, anulación, mes vacío y descarga CSV desde Edge. En el caso sintético, ingresos de 50.000,75 COP y egresos de 32.000,25 COP dejaron 18.000,50 COP netos. Tras anular el gasto, el neto volvió a 50.000,75 COP.
- Última fase definida. Pendiente la preparación operativa en el entorno de destino, sin uso de buzones ni pagos reales en esta prueba.

## 2026-12-16 — Cierre de Fase 6

- Gastos por propiedad con concepto, fecha de pago, importe en COP, PDF opcional, historial mensual, total vigente y anulación auditada. Administración registra y anula. El propietario actual consulta sus inmuebles y descarga comprobantes.
- Backend en `app/main.py`, `app/models/entities.py` y `app/routers/expenses.py`. Migración `migrations/versions/b6e12a45fc90_property_expenses.py` aplicada con el script protegido solo en `127.0.0.1:55432/alquileres_test`. Interfaz en `app/static/index.html`, `app/static/app.js` y `app/static/expenses.js`.
- `tests/integration/test_phase6_expenses.py` con Edge, FastAPI y PostgreSQL comprobó alta, lectura, descarga del PDF, permisos, total, anulación y auditoría. Caso dirigido **1 passed, 122 deselected en 15,57 s**. Suite protegida con `PHASE6_EDGE=1` **123 passed en 50,67 s** en la revisión `b6e12a45fc90`. Pasaron la revisión de sintaxis de JavaScript y la comprobación del diff.
- Actualizados contexto, arquitectura, operaciones, hoja de ruta e historial. Sin despliegue. Siguiente objetivo propuesto para Fase 7, flujo de caja por propiedad.

## 2026-12-16 — Cierre de Fase 5

- Cartera administrativa por mes de obligación con facturación, mora, pagos aplicados y saldo por propiedad y total general. Cambios en `app/routers/finance.py`, `app/services/finance.py` y `app/static/{index.html,app.js,styles.css}`.
- Pasaron `compileall`, `node --check app/static/app.js`, `git diff --check`, prueba sin conexión en Edge con `scripts/check_phase5_ui.py` y comprobación HTTP con sesión simulada (403, 422, abono parcial con mora y mes vacío).
- Se amplió `tests/integration/test_phase3_finance_http.py` para comprobar el saldo antes y después de conciliar. Se inicializó únicamente la base aislada de Docker en 127.0.0.1:55432/alquileres_test con el script protegido hasta e3f4a5b6c702. Suite inicial de 122 pruebas aprobadas en 42,42 s. La prueba adicional en Edge detectó que el navegador omitía decimales en COP. Se fijaron dos decimales. Resultado final de scripts/run_patch009_integration.ps1 con PHASE5_EDGE=1, 122 passed en 45.83 s, incluido inicio de sesión, saldo conciliado y cambio de mes en Edge con FastAPI y PostgreSQL. Sin migración nueva ni despliegue.
- Se actualizaron los cinco documentos de continuidad. Siguiente objetivo tras la validación y publicación del bloque: gastos por propiedad.

## 2026-12-14 — Cierre de Fase 4

- Se validó el flujo completo con IMAP/SMTP sintéticos: recepción UID, lectura no marcada hasta persistir, reintento, formato soportado, autenticidad DMARC, conciliación exacta, idempotencia/duplicados, avisos no válidos pendientes, recibo PDF, permisos de descarga, outbox y reintento administrativo; además, historial de pagos y entregas en la web por rol.
- Runner protegido: **13 passed, 109 deselected en 7.82 s**, revisión `e3f4a5b6c702`, destino único `127.0.0.1:55432/alquileres_test`. Sin migraciones durante esta validación, bancos contactados ni correos reales enviados. `compileall`, `node --check app/static/app.js` y `git diff --check` aprobados. La revisión visual administrativa ya fue aprobada por el usuario.
- Fase 4 cerrada funcionalmente. Para la operación de cada instalación falta su configuración autorizada de buzón y SMTP; no es bloqueo del código ni se validó con servicios externos por instrucción.
- Commits/push de Fase 4: `1d79e21`, `95cab80`, `5370464`, `fc53a97`, `536056f`, `0cccbc3`, rama `feature/fase2-propiedades`. No merge ni despliegue.
- Paquete de continuidad: `deliverables/FASE4_CONTINUIDAD_20261214.zip`; SHA-256 en el archivo hermano `.zip.sha256`. El ZIP excluye secretos, bases, almacenamiento, respaldos, entornos virtuales, archivos locales de validación y el paquete previo de Fase 3.

## 2026-12-14 — Fase 4, lectura IMAP con UID estable

- La búsqueda, lectura `BODY.PEEK[]` y confirmación `\Seen` usan ahora UID IMAP estable, evitando confundir números de secuencia si cambia la bandeja durante el ciclo. Errores en búsqueda, lectura o ausencia del cuerpo provocan el fallo del ciclo; el mensaje no se confirma y queda para reintento.
- Pruebas del servicio IMAP sintético verifican fallo durante persistencia con reintento/acuse posterior y errores de búsqueda/lectura sin acuse.
- Runner protegido: **2 passed, 120 deselected en 1.36 s**, revisión `e3f4a5b6c702`, solo base aislada. Sin migración ni contacto con buzón real. `compileall`, `node --check` y `git diff --check` pendientes de la verificación final.
- Archivos: `app/services/imap_worker.py`, prueba HTTP de worker y documentación de operación/arquitectura/contexto/hoja de ruta/changelog. Commit/push se registrarán al cierre.

## 2026-12-14 — Fase 4, historial de pagos para inquilinos

- `GET /api/payments` ahora admite al rol inquilino y filtra por contratos cuyo `tenant_id` coincide con la sesión. Incluye URL de recibo solo cuando el archivo está registrado. Admin/superadmin y propietario conservan su alcance.
- “Mi alquiler” consulta este historial además de los contratos activos; el usuario puede acceder a pagos y recibos de contratos terminados. Sin migración.
- Runner protegido: **3 passed, 118 deselected en 3.43 s**, revisión `e3f4a5b6c702`, DB aislada. Prueba HTTP confirmó historial con contrato terminado, recibo PDF y aislamiento entre inquilinos; prueba de consulta SQL y UI también pasaron. No se enviaron correos externos.
- Archivos: `app/services/payment_access.py`, `app/routers/payments.py`, `app/static/app.js`, pruebas de autorización/HTTP/frontend y documentación. Publicado en `536056f`.

## 2026-12-14 — Fase 4, descarga autenticada de comprobantes

- Los enlaces de comprobante del panel admin, propietario e inquilino descargan el PDF mediante `fetch` con el token Bearer de la sesión y generan una descarga local; muestran el error en la interfaz y liberan la URL temporal. Se elimina la navegación directa que omitía el encabezado JWT.
- Prueba HTTP genera un PDF real en `tmp_path`, confirma el pago y verifica PDF válido para admin, propietario relacionado e inquilino titular; otro inquilino recibe 403 y una petición anónima 401. Selector frontend verifica el envío del token.
- Runner protegido: **3 passed, 118 deselected en 6.22 s**, revisión `e3f4a5b6c702`, solo DB aislada; sin migración ni correo externo. `compileall`, `node --check` y `git diff --check` se verifican antes de publicar.
- Archivos: `app/static/app.js`, pruebas HTTP/frontend y docs de arquitectura, contexto, hoja de ruta y changelog. Sin cambio de esquema. Publicado en `fc53a97`.

## 2026-12-14 — Fase 4, historial de entregas de comprobantes

- El panel financiero ahora consulta las entregas de correo por estado: en cola, en envío, enviadas y fallidas. Presenta destinatario, asunto, intentos, fecha o error; el reintento solo aparece para fallidas. Reutiliza el endpoint admin existente, que omite cuerpo y ruta de adjuntos.
- La prueba HTTP dirigida verificó las cuatro bandejas con filas sintéticas, autorización admin, respuestas sin cuerpo/ruta de adjunto, rechazo de estado inválido y el reintento existente. La prueba estática comprobó el selector y el filtro en la UI.
- Runner protegido: **2 passed, 118 deselected en 4.32 s**, revisión `e3f4a5b6c702`, exclusivamente `127.0.0.1:55432/alquileres_test`, sin migración. `compileall`, `node --check app/static/app.js` y `git diff --check` pasaron. No se contactó buzón real ni se envió correo externo.
- Cambios: `app/static/index.html`, `app/static/app.js`, `tests/integration/test_phase3_finance_http.py`, `tests/test_phase3_finance_frontend.py` y documentación; sin cambios de esquema. Publicado en commit `5370464` en `feature/fase2-propiedades`.

## 2026-12-14 — Fase 4, durabilidad del worker y recuperación de correos

- **Estado durable IMAP:** migración `e3f4a5b6c702` y modelo `ImapWorkerStatus` guardan ciclo, último éxito, tipo de error y cantidad procesada en PostgreSQL. El endpoint admin lee el registro persistente.
- **Reintento de comprobantes:** endpoints admin listan metadatos de entregas fallidas sin cuerpo ni ruta local y permiten reencolarlas; la acción queda en auditoría. La interfaz muestra destinatario, asunto, intentos y tipo de error con botón de reintento.
- **Pruebas dirigidas:** con el runner protegido, **6 passed, 114 deselected en 4.68 s**, revisión `e3f4a5b6c702`. Buzón IMAP sintético fuerza un error, verifica que no se marque leído, reintenta correctamente, conserva el estado entre sesiones DB y no duplica en el siguiente sondeo. El test APScheduler valida polling periódico. Integración HTTP verifica RBAC, sanitización, conciliación y reencolado durable; frontend cubre las rutas nuevas. También pasaron compileall, node check y diff-check.
- **Visual:** Edge abrió `http://127.0.0.1:18019` y muestra el login. No se automatizó la entrada de credenciales; falta sesión admin para revisar el panel financiero.
- **Indicador IMAP:** el administrador aprobó la revisión del panel e informó que “aún no ejecutado” aparecía mientras IMAP figuraba activo. Causa: el entorno aislado activa `PATCH009_TEST_MODE`, que evita programar los workers; el API reportaba configuración como actividad. Ahora informa estado de configuración y job programado por separado y muestra la pausa de pruebas.
- **Verificación:** runner protegido **4 passed, 116 deselected en 3.96 s**, revisión `e3f4a5b6c702`; API confirma polling inactivo y `paused_test_mode`; se ejecutaron pruebas de scheduler, worker y panel. También pasaron compileall, node check y diff-check. La primera corrida falló por una aserción en inglés; corregida al texto español y repetida correctamente.
- Sin correo externo, pagos reales, commit, push ni despliegue todavía.

## 2026-12-14 — Fase 4, historial de avisos en el panel

- La vista administrativa ahora filtra avisos por revisar, conciliados y rechazados mediante el endpoint existente. Los avisos conciliados incluyen el vínculo al pago para abrir el recibo PDF; el cuerpo de correo sigue excluido.
- Prueba HTTP cubre datos relacionados e historial de conciliado/rechazado; el control de acceso admin se conserva. Test estático verifica selector y consulta frontend.
- Runner protegido: **2 passed, 118 deselected en 3.82 s**, revisión `e3f4a5b6c702`; compileall, node check y diff-check aprobados. Primera corrida encontró una aserción estática que esperaba el endpoint fijo; se actualizó para el filtro dinámico y la repetición pasó.
- Archivos: router financiero, UI HTML/JS, pruebas HTTP/frontend y documentación. Sin migración. Commit/push pendientes al cierre.

Este documento registra resultados observados; no sustituye `git log`, `git status` ni los informes técnicos. No registra secretos.

## 2026-12-13 — Continuidad de Fases 1 y 2; aceptación de PATCH 009/010

- **Alcance funcional presente:** gestión de usuarios con límites por rol, identidad enmascarada y desactivación lógica; gestión de propiedades y fotos; contratos y PDF; conceptos y cargos; panel de inquilino/propietario; obligaciones mensuales.
- **Decisiones:** fecha elegible para cargos únicos; configuración por contrato de mes parcial completo o prorrateo por días (predeterminado mes completo); obligaciones generadas por acción administrativa e idempotentes.
- **Pruebas reportadas al cierre del bloque:** suite protegida HTTP/integración con PostgreSQL real, 110 pasadas en 17.05 s. Ejecución dirigida solo a `127.0.0.1:55432/alquileres_test`. También se reportaron `node --check` para los módulos web, `python -m compileall` y `git diff --check` aprobados.
- **Migración de pruebas:** `a71f2d8c9b30` aplicada a la base aislada. No aplicar esta ni otra migración a la base original.
- **UI:** aplicación local servida desde `127.0.0.1:18011` y acceso de la cuenta admin de prueba comprobado. Es un entorno local conectado a datos desechables, no un despliegue.
- **PATCH 009:** aceptación del usuario registrada en `PATCH009_CONTINUIDAD.txt`.
- **PATCH 010:** aceptación del usuario registrada; se refiere al bloque de estabilización UTC y compatibilidad de pruebas. No introduce funciones de Fase 3.
- **Archivos funcionales de Fase 2 destacados:** `app/models/entities.py`, `app/schemas.py`, routers `admin.py`, `property_admin.py`, `contracts.py`, `obligations.py`, `app/main.py`, módulos estáticos, migración `a71f2d8c9b30` y pruebas `tests/integration/`.
- **Pendiente:** conservar generación mensual como acción manual hasta implementar un planificador; liquidación, saldos, mora aplicada y conciliación son parte del trabajo financiero por definir en Fase 3. Revisar y armonizar el README histórico.
- **Git/deploy:** HEAD observado `f563109`; rama `feature/fase2-propiedades`, con cambios locales previos y archivos no rastreados. No se hizo commit/push ni despliegue.

## 2026-12-13 — Fase 3 acordada, no iniciada

El siguiente objetivo acordado es **Finanzas**. El alcance inicial citado en la continuidad del proyecto incluye liquidación de cánones, saldos, mora configurable, conciliación y auditoría. Primer paso: inspección de la implementación financiera existente en backend, frontend y modelos; después, convertir brechas confirmadas en un parche pequeño y completo de extremo a extremo. No marcar Fase 3 como iniciada hasta recibir la indicación del usuario.

## 2026-12-13 — Instrucción Git para el próximo cierre

El usuario pidió mantener **un commit y push por cada parche terminado**, sin acumular parches. Antes de cada envío, inspeccionar rama, upstream y diff; incluir solo el alcance del parche y preservar/excluir respaldos, datos y secretos. Esta instrucción no significa que el bloque documental actual ya esté committed/pushed ni autoriza un despliegue.

## 2026-12-14 — Inicio del diagnóstico de Fase 3 (sin cambios de producto)

- **Estado:** Fase 3 autorizada e iniciada en diagnóstico. Rama observada `feature/fase2-propiedades`, HEAD `f563109`, upstream alineado; permanecen modificaciones y archivos no rastreados de Fase 2/PATCH 009/010. Preservarlos y no agruparlos con commits de Fase 3.
- **Pagos:** `Payment` solo referencia `Contract`; no se vincula a `MonthlyObligation` ni tiene asignaciones. `POST /api/payments` registra directamente como `PAID`, solo desde endpoint administrativo. La pantalla no ofrece un formulario para registrar pagos.
- **Saldos:** las obligaciones guardan importe, periodo y vencimiento, pero carecen de estado, pagos aplicados, saldo, mora calculada o historial de liquidación.
- **Mora:** `grace_days`, `late_fee_enabled`, `late_fee_type` y `late_fee_value` se almacenan, validan y aparecen en PDF/UI; no hay cálculo financiero ni cargo de mora persistido.
- **Conciliación:** el worker IMAP admite un formato canónico de ejemplo y marca automáticamente `PAID` cuando el importe coincide exactamente con el canon; no concilia cargos adicionales, periodos, obligaciones o saldos.
- **Auditoría y datos:** `register_payment()` crea un evento sin `actor_id`; el endpoint manual incluye el ID de actor dentro de `raw`, y `GET /api/payments` expone `raw_notification`, cuyo contenido puede incluir cuerpo de correo.
- **Pruebas:** se encontraron pruebas de esquema y alcance de consulta con mocks; no se encontró una prueba HTTP/persistencia específica de registro, conciliación, asignación o saldo de pagos.
- **Decisiones pendientes preguntadas al usuario:** asignación manual frente a antigüedad automática y reglas para abonos; mora única frente a recurrente; confirmación administrativa frente a autoaplicación de avisos bancarios.
- **Acciones de este diagnóstico:** solo lecturas de repositorio/documentación. No se ejecutaron pytest, SQL, migraciones ni se modificó ninguna base de datos. No hay implementación financiera de Fase 3 todavía.
- **Siguiente paso:** incorporar las reglas funcionales confirmadas, diseñar el primer parche de extremo a extremo y probarlo exclusivamente contra la base PostgreSQL aislada. Commit y push por parche terminado, separando el trabajo previo no confirmado.

### Decisiones iniciales del usuario (14-12-2026)

- El correo bancario auto-confirma solo cuando el remitente está validado y existe coincidencia exacta; los casos no coincidentes quedan pendientes.
- Se permiten abonos parciales y el usuario elige qué obligaciones/montos abonará.
- La mora es porcentual y se mide por día calendario una vez superado el día de pago.
- Precisión posterior: la tasa diaria queda configurable por contrato, se calcula de forma simple sobre capital pendiente, sin capitalización; empieza el día calendario siguiente al vencimiento e ignora `grace_days`. El inquilino declara en la app las obligaciones y los montos de sus abonos antes de pagar. La referencia única y el importe exacto, con remitente validado, permiten confirmación automática; las notificaciones no coincidentes quedan en revisión administrativa.
- El usuario definió que los abonos se aplican primero a capital; la mora acumulada permanece separada y no capitalizable.
- Precaución normativa: la Superintendencia Financiera describe límites para intereses moratorios ligados al IBC y al artículo 884 del Código de Comercio ([SFC](https://www.superfinanciera.gov.co/preguntas-frecuentes/12/12-tasas-de-interes/)). No se concluye automáticamente que esa clasificación o tope aplique igual a cualquier penalidad de arrendamiento; no fijar tasa ni regla legal en código sin validar el criterio aplicable al contrato.
- Sobre imputación de pagos, una fuente oficial que cita el artículo 1653 del Código Civil indica la regla general de imputar primero a intereses y después a capital, salvo aceptación expresa de imputar a capital ([Consejo de Estado / Función Pública](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=22026)). La regla del producto será capital primero conforme a la decisión del usuario; los documentos de nuevos contratos deben dejar constancia expresa. Preservar sin cambios los contratos ya firmados hasta que exista actualización contractual autorizada.
- No se cambió código ni se ejecutaron pruebas, migraciones o consultas de base al registrar estas decisiones.

## Evidencia histórica previa

- Los informes `validation_reports/PATCH010_ESTABILIZACION_20261213.txt` y `PATCH009_INFRA_HTTP_20261213.txt` conservan ejecuciones previas con 108 pasadas (y una ejecución anterior con 102). Son resultados anteriores al último bloque de Fase 2; no deben confundirse con la ejecución más reciente reportada de 110 pasadas.
- `PATCH009_CONTINUIDAD.txt` mantiene el detalle de las decisiones e hitos originales de PATCH 009/010.

## 2026-12-14 — Fase 3, primer bloque implementado y validado (parche sigue abierto)

- **Alcance preparado:** modelos/migración para mora diaria, declaraciones, referencias y asignaciones; endpoints financieros; saldo y reservas; aplicación capital primero con mora separada; revisión/conciliación IMAP; asignación de pagos históricos; interfaz de inquilino y administración. Los listados no devuelven `raw_notification`, la auditoría manual identifica actor y `database.py` rechaza el destino local original.
- **Prueba añadida:** `tests/integration/test_phase3_finance_http.py` cubre HTTP/persistencia, permisos, cálculo de mora, aplicación capital-first, remitente exacto y aviso pendiente. Solo reemplaza la escritura del PDF para no dejar artefactos; PostgreSQL permanece real.
- **Verificación ejecutada:** revisión `c1f3e5a7d902` aplicada por `scripts/migrate_phase2_test_db.ps1`; suite `scripts/run_patch009_integration.ps1`: **114 passed en 19.55 s**. Incluye HTTP/PostgreSQL real, autenticación/roles, saldos, asignaciones, confirmación exacta IMAP, parser, cláusula PDF y smoke estático del frontend. `compileall`, `node --check`, 9 rutas OpenAPI y `git diff --check` también pasaron.
- **HTTP/UI:** health check de la aplicación local en `127.0.0.1:18009` confirmó app y base; Edge mostró la pantalla login con CSS servido. No se automatizó autenticación, por lo que no se hizo revisión visual de paneles autenticados.
- **Docker/datos:** Engine 29.10.1; `rental-control-system-test-db` corre con el volumen dedicado y publicación exclusiva `127.0.0.1:55432`; el contenedor original continúa detenido con volumen separado. Migración y pruebas afectaron solo la base aislada autorizada; no hubo conexión a la original.
- **Configuración efectiva observada (sin credenciales):** `localhost:5432/alquileres`; el guard añadido bloquea el uso desde la aplicación. Las herramientas de prueba solo pueden iniciar con URL explícita y validada de la base aislada.
- **Riesgo:** la configuración antigua de mora no se traduce a tasa diaria. Contratos históricos sin tasa/imputación nuevas requieren actualización administrativa y PDF antes de aceptar declaraciones; no alterar términos históricos de forma silenciosa.
- **Riesgo IMAP:** la lista de permitidos valida el texto de `From`, no autenticidad criptográfica del emisor. Antes de habilitar auto-confirmación en producción debe agregarse validación confiable de firma/autenticación del proveedor; mientras tanto, es una integración de desarrollo y no prueba bancaria definitiva.
- **Archivos de Fase 3 preparados:** `app/main.py`, `app/models/entities.py`, `app/schemas.py`, `app/routers/admin.py`, `app/routers/contracts.py`, `app/routers/payments.py`, `app/routers/finance.py`, `app/services/contract_documents.py`, `app/services/finance.py`, `app/services/imap_worker.py`, `app/services/payments.py`, `app/static/app.js`, `app/static/contracts.js`, `app/static/index.html`, `migrations/versions/c1f3e5a7d902_phase3_payment_intents.py` y `tests/integration/test_phase3_finance_http.py`. Varios archivos mezclan cambios anteriores; revisar hunks antes de separar o enviar.
- **Git/despliegue:** rama `feature/fase2-propiedades`, HEAD `f563109` y upstream alineado al comienzo del bloque. Árbol ya mezclaba cambios previos no publicados. Sin commit, push ni despliegue.
- **Siguiente:** completar revisión visual autenticada y evaluación final del flujo IMAP; separar los cambios Fase 3 de los cambios previos no publicados antes de cerrar/commitear. El servidor y el contenedor aislados quedan activos para revisión local.

## 2026-12-14 — Revisión de cierre Fase 3 (parche abierto)

- **Corrección:** la revisión administrativa de avisos ahora exige referencia presente y coincidente exactamente con la declaración; sin referencia se responde 409 y no se registra el pago.
- **Prueba:** ampliada la integración HTTP/PostgreSQL real con el caso sin referencia.
- **Verificación:** `scripts/run_patch009_integration.ps1`: **114 passed en 20.59 s**, exclusivamente contra `127.0.0.1:55432/alquileres_test`, revisión `c1f3e5a7d902`. Engine disponible, contenedor de pruebas aislado activo, contenedor original detenido y sin tocar. Se intentó iniciar la aplicación web de revisión; aunque Uvicorn informó arranque completo, la conexión HTTP no quedó disponible desde otra sesión, por lo que no se afirma que la app siga activa.
- **Pendiente:** revisión visual autenticada; confirmar authserv-id y saneamiento de encabezados en un mensaje real antes de habilitar auto-confirmación en producción; separar archivos de Fase 3 del trabajo anterior mezclado antes de commit/push. Sin commit, push ni despliegue.

## Plantilla para cierres siguientes

Para cada cierre, registrar fecha, fase/parche, alcance terminado, pruebas y resultado exacto, archivos nuevos/modificados, decisión funcional, versión/despliegue (o “no aplica”), pendientes, estado de Git y objetivo siguiente. Distinguir claramente pruebas con mocks, HTTP/persistencia real y revisión manual de interfaz.

## 2026-12-14 — Protección de auto-confirmación IMAP (Fase 3 abierta)

- **Cambio:** se añadió `IMAP_TRUSTED_AUTHSERV_ID`, vacío por defecto. El worker requiere allowlist `From`, DMARC pass en `Authentication-Results` de ese authserv-id, dominio `header.from` exactamente alineado y coincidencia de la declaración (contrato, referencia e importe). Sin resultado confiable, el aviso permanece pendiente.
- **Cobertura añadida:** aceptación/rechazo de DMARC pass, authserv-id desconocido, dominio desalineado y aviso con `From` permitido pero sin autenticación. suite protegida: **115 passed en 20.26 s** contra `127.0.0.1:55432/alquileres_test`, revisión `c1f3e5a7d902`. Incluye DMARC/authserv-id/alineación/duplicados y confirma por HTTP/PostgreSQL que un `From` permitido sin autenticación queda pendiente.
- **Riesgo residual operativo:** antes de poblar la variable debe verificarse que el proveedor de correo sanea encabezados `Authentication-Results` aportados por el remitente. El proveedor del buzón bancario no está confirmado; mantenerla vacía y conservar revisión manual.
- **Pendientes:** comprobar operación web desde el host/navegador real y separar los archivos del parche del trabajo previo antes de commit/push. La suite protegida sí se ejecutó y pasó; no se ejecutaron migraciones en esta corrida.

## 2026-12-14 — Fase 3: destino de reportes por usuario (parche abierto)

- **Decisión confirmada:** cada superadministrador, administrador, propietario e inquilino configura el correo donde quiere recibir sus reportes. Gmail es una dirección receptora, no una cuenta que se conecta ni cuya contraseña se solicita. El SMTP es remitente global de plataforma y distinto de IMAP bancario.
- **Implementación:** campos y verificación de correo por usuario; outbox durable con deduplicación, reintentos y adjuntos PDF limitados a almacenamiento de contratos/recibos; eventos para verificación, contrato, referencias, obligaciones, pagos/recibos y avisos bancarios pendientes. El frontend incluye el módulo para todas las cuentas autenticadas y explica el estado de verificación/configuración. Cambiar dirección cancela trabajos pendientes del destino anterior.
- **Migración:** `f6a2b8d4c901` aplicada por el script protegido exclusivamente a `127.0.0.1:55432/alquileres_test`.
- **Pruebas HTTP y persistencia:** `scripts/run_patch009_integration.ps1`: **117 passed en 22.01 s**, revisión Alembic `f6a2b8d4c901`. Incluye persistencia y consumo único del token, aislamiento de perfil, cancelación del enlace anterior, entrega simulada del outbox, eventos financieros con destinatarios por rol y cableado frontend. El dispatcher sustituye el transporte SMTP; no hubo envío externo. Las primeras corridas detectaron y corrigieron mocks heredados incompletos; la corrida final pasó completa.
- **Otras verificaciones:** `compileall`, `node --check app/static/app.js` y `git diff --check` pasaron. Durante la revisión en Edge, la app respondió en `http://127.0.0.1:18009` y mostró el módulo autenticado de correo y la vista financiera. El proceso de `18009` dejó de responder después; una comprobación posterior de Edge cargó la pantalla de login en `18010` (sin validar sesión autenticada).
- **Limitación real:** SMTP no está configurado en el entorno local. Guardar una dirección y encolar un mensaje funciona; no se puede entregar el enlace de verificación ni reportes reales hasta configurar un remitente SMTP de plataforma. No pedir la contraseña Gmail del cliente. No se validó entrega a proveedor SMTP externo.
- **Archivos del bloque:** `app/core/config.py`, `app/models/entities.py`, `app/routers/auth.py`, `app/routers/admin.py`, `app/routers/contracts.py`, `app/routers/contract_reconstruction.py`, `app/routers/obligations.py`, `app/schemas.py`, `app/services/email_notifications.py`, `app/services/finance.py`, `app/services/payments.py`, `app/services/scheduler.py`, `app/static/app.js`, `app/static/index.html`, `app/static/styles.css`, migración `f6a2b8d4c901`, `.env.example`, `tests/integration/test_phase3_finance_http.py`, `tests/integration/test_phase3_report_email_http.py`, `tests/test_phase3_finance_frontend.py` y fixtures de pruebas previas actualizados. Varios archivos ya incluían cambios de bloques anteriores.
- **Git/publicación:** rama `feature/fase2-propiedades`, árbol de trabajo con cambios ajenos/anteriores mezclados. No se hizo commit, push ni despliegue. Separar el parche por bloques antes de registrar cambios.
- **Pendiente/siguiente:** configurar SMTP seguro de plataforma y probar entrega a buzones de prueba autorizados; confirmar proveedor y frontera de confianza IMAP bancaria; seguir validando criterios de cierre de Fase 3 y separar cambios antes de commit/push.


## 2026-12-14 — Aclaración funcional de correo por usuario

- Cada usuario (superadministrador, administrador, propietario e inquilino) indica en su perfil el Gmail u otra dirección donde desea recibir la información que le corresponde. El sistema distribuye avisos y reportes de acuerdo con el rol y la relación del usuario con la operación.
- La aplicación no inicia sesión en el Gmail del usuario, no lee su bandeja y nunca solicita su contraseña. SMTP de plataforma es el canal saliente común; el buzón IMAP bancario es una integración distinta.
- Esta aclaración coincide con el bloque implementado y validado por HTTP/PostgreSQL. SMTP local sigue sin configurar, así que la entrega real de mensajes queda pendiente; `IMAP_TRUSTED_AUTHSERV_ID` continúa vacío.
## Seguimiento de validación Fase 3 (14-12-2026)

- Última suite protegida: **118/118**, 22.13 s, PostgreSQL real únicamente en `127.0.0.1:55432/alquileres_test`, revisión `f6a2b8d4c901`; esta corrida no ejecutó migraciones. Añadida cobertura de UI para seleccionar obligaciones y cambiar montos parciales. `compileall`, `node --check` y `git diff --check` aprobados.
- Docker Engine verificado: contenedor de pruebas activo con publicación loopback y volumen de pruebas dedicado; contenedor original detenido y con volumen separado. El servidor local respondió desde Edge en `127.0.0.1:18010` con el login; no se completó autenticación ni health check HTTP desde PowerShell.
- `DATABASE_URL` normal apunta a `localhost:5432/alquileres`; la barrera de seguridad impide conectarse. La suite usó el script protegido y destino aislado explícito.
- Queda bloqueada la evidencia de entrega externa: SMTP no está configurado. La auto-confirmación de correo bancario también queda inactiva porque IMAP y el authserv-id confiable no están configurados. Mantener revisión manual; solicitar detalles del proveedor solo cuando el operador pueda aprovisionarlos con secretos fuera del repositorio.
- La rama sigue con trabajo mixto desde `f563109`; no hacer commit/push mezclado. No hay despliegue. La Fase 3 sigue abierta.

## 2026-12-14 — Buzón administrativo central

- El usuario confirmó que la misma cuenta administrativa será remitente de correo saliente y buzón de entrada para avisos bancarios. Los otros usuarios solo configuran destinos de reportes, sin conectar sus bandejas.
- `.env.example` y la documentación operativa/arquitectónica ahora reflejan la configuración única de cuenta con variables de transporte separadas SMTP e IMAP. No se escribieron secretos ni se hizo conexión externa.
- SMTP/IMAP no están configurados localmente; la entrega real y la auto-confirmación con autenticación bancaria confiable siguen pendientes. Sin commit, push ni despliegue.

## Revisión SMTP/IMAP real (14-12-2026)

- SMTP Gmail aceptó un mensaje neutro de prueba a la dirección autorizada. IMAP autenticó en `imap.gmail.com:993` y seleccionó INBOX como solo lectura; no se inspeccionaron ni marcaron mensajes.
- Configuración local efectiva: SMTP listo (`smtp.gmail.com:587`) con `EMAIL_FROM_ADDRESS` vacío y fallback al username. IMAP presenta credenciales, pero `IMAP_HOST=imap.example.com`, por lo que el worker de la app aún no apunta al proveedor correcto.
- Suite `scripts/run_patch009_integration.ps1`: **118 passed en 22.88 s** solo contra la base aislada, revisión `f6a2b8d4c901`, sin migraciones. Los avisos se procesaron con fixtures sintéticos; no se consultó la bandeja real ni se simuló una confirmación bancaria real.
- `IMAP_TRUSTED_AUTHSERV_ID` sigue vacío. La auto-confirmación permanece desactivada; mantener revisión admin hasta confirmar el authserv-id de Gmail y la autenticidad del mensaje bancario.
- Modelo de entrega por cliente: configuración independiente por instalación; el cliente proporciona endpoint SMTP/IMAP, cuenta administrativa, credenciales de cada protocolo, allowlist bancaria y authserv-id verificado. No se fijan credenciales en código. Sin cambios a base original, producción o secretos.

## Estado más reciente de correo (14-12-2026)

- Configuración local SMTP e IMAP Gmail completa y autenticada; IMAP probado en readonly. SMTP aceptó el mensaje de prueba anterior. `EMAIL_FROM_ADDRESS` está vacío y usa fallback al login SMTP.
- Suite aislada más reciente: 118/118 en 22.11 s, revisión `f6a2b8d4c901`, sin migración.
- El allowlist bancario aún tiene valores de ejemplo y el authserv-id confiable no está configurado; no se procesa correo real ni se activa auto-confirmación. Falta validar con remitente de banco real autorizado. La fase no se cierra hasta cumplir ese criterio de forma segura.

## Resultado de revisión de encabezados IMAP (14-12-2026)

- Se hizo una consulta autorizada en modo readonly con `BODY.PEEK[HEADER.FIELDS]`, sin leer cuerpo ni adjuntos y sin alterar mensajes.
- Ocho candidatos recientes por asunto reportan SPF, DKIM y DMARC pass bajo `mx.google.com`. No se persistió ningún encabezado ni dato de cuenta.
- Ningún remitente candidato coincide con la allowlist efectiva de ejemplo; `IMAP_TRUSTED_AUTHSERV_ID` está vacío. Auto-confirmación sigue bloqueada. Para habilitarla se necesita el remitente oficial exacto del banco, verificado fuera del chat, y confirmar la confianza del resultado de autenticación de Google.

## Remitente Bancolombia verificado en encabezados (14-12-2026)

- Búsqueda exacta IMAP por el remitente indicado: 52 coincidencias. Los 10 encabezados más recientes tenían From exacto y `mx.google.com` reportó SPF, DKIM y DMARC pass.
- Consulta readonly con BODY.PEEK; no se leyó cuerpo/adjuntos ni se alteraron mensajes. No se consultó la base de datos y no se conservaron datos de cuenta.
- El valor de allowlist local sigue siendo de ejemplo y `IMAP_TRUSTED_AUTHSERV_ID` está vacío. No se activó auto-confirmación. Próximo paso es validar configuración de confianza y probar con una declaración de pago sintética en `alquileres_test`, nunca aplicar el correo real del usuario a una obligación.

## Authserv ID de Gmail identificado (14-12-2026)

- `IMAP_TRUSTED_AUTHSERV_ID` correcto para el buzón probado: `mx.google.com`, según encabezados autenticados recibidos.
- El validador del worker dio true para los 10 últimos encabezados del remitente identificado (SPF, DKIM y DMARC pass; cero duplicados de Authentication-Results). Consulta IMAP readonly/PEEK; sin cuerpos/adjuntos, sin cambios de mensaje y sin acceso a DB.
- Solo se identificó el valor. No se aplicó a config ni se activó la conciliación; falta configurar la allowlist del remitente y ejecutar una prueba sintética aislada.

## Cierre técnico de validación Fase 3 (14-12-2026)

- `IMAP_ALLOWED_SENDERS` y `IMAP_TRUSTED_AUTHSERV_ID=mx.google.com` configurados localmente tras validar encabezados. SMTP Gmail aceptó un mensaje neutro; IMAP Gmail autenticó con readonly; no se leyó/alteró ningún mensaje real.
- El test HTTP/PostgreSQL del aviso ahora construye un aviso sintético con cabeceras SPF/DKIM/DMARC, pasa por parser y validador real, y persiste la conciliación exacta; fallos quedan pendientes. Suite protegida final: **118 passed en 22.28 s**, `127.0.0.1:55432/alquileres_test`, revisión `f6a2b8d4c901`, sin migraciones.
- La fase técnica local queda validada en backend/frontend. No se aplicó pago real. No hubo cambio a DB original ni producción. En despliegues de clientes se configura su cuenta y remitente/authserv específicos; no se fija correo de cliente en código.
- No commit/push: el árbol sigue mezclando cambios de fases previas; separación segura antes de publicar.

## Handoff preparado para Fase 4

- Paquete local: `deliverables/FASE3_CONTINUIDAD_20261214.zip`, con código fuente y dependencias de las Fases 2/3 requeridas, docs, migraciones, pruebas y scripts. Sin `.env`, credenciales, bases, respaldos, datos ni entornos virtuales. Incluye manifiesto de alcance y evidencia.
- Suite final 118/118 en 22.28 s, exclusivamente base aislada; SMTP/IMAP validación local; flujo sintético bancario validado; ninguna transferencia real procesada.
- No commit/push: el worktree todavía mezcla fases previas. Fase 4 puede tomar como base la instantánea validada; resolver separación/publicación de parches según la regla de Git antes de publicar.

## 2026-12-14 — Publicación Git consolidada de trabajo pendiente

- Por autorización expresa del usuario, el trabajo local pendiente de Fase 2, PATCH 009/010 y Fase 3 se registra en un único commit consolidado para publicar la base actual y continuar con Fase 4.
- Incluye código de backend y frontend, migraciones, pruebas, scripts operativos y documentación de continuidad. La instantánea `deliverables/FASE3_CONTINUIDAD_20261214.zip` y su SHA-256 se incluyen como handoff.
- Se excluyen `.env`, respaldos, volcados y datos de bases, archivos de almacenamiento, entornos virtuales y ZIP históricos de reportes.
- Evidencia previa de Fase 3: suite protegida 118/118 en 22.28 s, solo `127.0.0.1:55432/alquileres_test`, sin migración en esa corrida. No se repitieron pruebas durante la operación Git.
- No hubo cambios de base de datos ni despliegue en este bloque. La rama destino es `feature/fase2-propiedades`; antes de registrar el commit, la referencia remota estaba sincronizada con la local.
# 2026-12-14 — Fase 4, recepción fiable y visibilidad administrativa

- **Implementado:** el worker IMAP ahora obtiene mensajes sin marcarlos como leídos, procesa avisos de forma individual y confirma el mensaje únicamente después de persistir el resultado. Duplicados se reconocen por fingerprint; fallos se registran por tipo y quedan disponibles para reintento.
- **Interfaz/API:** nuevo `GET /api/finance/processing-status` (solo admin/superadmin) informa configuración activa, último ciclo/error y conteos persistentes de avisos y outbox. El panel “Revisión de pagos” presenta ese resumen junto a la revisión, los pagos y los recibos PDF ya existentes.
- **Persistencia/migración:** el primer subbloque reutiliza avisos, conciliación, recibos y outbox Fase 3; el subbloque de durabilidad añade `e3f4a5b6c702` para estado del worker.
- **Pruebas:** `scripts/run_patch009_integration.ps1` verificó contenedor, volumen y base aislada, leyó revisión `f6a2b8d4c901` y ejecutó **119 passed en 21.30 s**. Incluye nuevo caso que comprueba acuse posterior a persistencia y autorización del resumen HTTP. No hubo migración, conexión IMAP/SMTP ni envío externo. `compileall`, `node --check` y `git diff --check` pasan.
- **Archivos:** `app/services/imap_worker.py`, `app/routers/finance.py`, `app/static/app.js`, `app/static/index.html`, `tests/integration/test_phase3_finance_http.py`, `tests/test_phase3_finance_frontend.py` y documentación de contexto/arquitectura/operación/hoja de ruta.
- **Pendiente al comienzo del subbloque siguiente:** revisar panel autenticado en navegador. Polling y reintentos se validaron con servicio IMAP sintético local; sin conexión a buzones reales. Estado operativo persistente en PostgreSQL. Sin despliegue.

## 2026-12-29 UTC — Despliegue de validación

Se desplegó c423bf0 en Ubuntu 24.04 para validación privada. PostgreSQL 16 nuevo, respaldo inicial con índice legible y Alembic c63101b7a901 (head). nginx -t correcto. Desde Windows, HTML y JS accesibles y /health con aplicación y base ok. Login y /api/auth/me locales HTTP 200. Proxy desde loopback 403. Sin suite de integración ni validación visual autenticada. Solo cambian CHANGELOG, PROJECT_CONTEXT, ROADMAP y OPERATIONS en docs.
