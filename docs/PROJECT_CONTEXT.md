# Contexto del proyecto

## Preparación de servidor Linux

Consultar [ficha de servidor](SERVIDOR_LINUX.md). Capacidad estimada para un VPS por empresa, sin prueba de carga.

## Filtros de usuarios

Buscar usuario, Rol y Estado tienen la misma anchura y 44 px de altura. En móvil se apilan.

## Registro manual de pagos recibidos

Administración registra pagos recibidos en Revisión de pagos. Se buscan obligaciones de contratos activos con saldo disponible. Admite abonos, saldo completo y comprobantes opcionales. Las referencias pendientes se confirman en su propia declaración.

## Título en mayúsculas

La marca se presenta en mayúsculas con Rockwell en negrita o una fuente serif disponible en el dispositivo.

## Tipografía y menú lateral

La cabecera usa tipografía de sistema seminegrita y la barra de módulos continúa el degradado azul con texto claro.

## Comparar propiedades y encabezado

En Caja y gastos y Cartera se puede elegir una propiedad, varias con Ctrl o todas y pulsar Comparar. Caja muestra movimientos por fecha de pago y Cartera las obligaciones que cumplen los filtros.

## Banner y consulta de caja

El banner azul agrupa marca y sesión. Caja y gastos usa Desde y Hasta para una o varias propiedades. El mismo mes en ambos campos con una propiedad abre el detalle directamente. Para varios resultados, Ver mes conserva los filtros y abre los movimientos, CSV y gastos de esa fila.

## QR Integrado Bancolombia pendiente de activación

El comercio aún no tiene habilitado QR Integrado. Configuración informa el estado. Administración ve nombre, contrato y terminación del documento cuando existe. La referencia única distingue cobros del mismo inquilino. Se conserva el correo y el QR estático sin recargo adicional.


## 2026-12-22 — Presentación y documentos de cobro

Configuración permite a los dos roles administrativos activar una plantilla PDF sin firmar por instalación. Contratos → Para firmar aplica la plantilla vigente al descargar. Se conservan el documento original automático y las versiones firmadas. En Pagar y Revisión de pagos se pueden adjuntar varios soportes de transferencia. Adjuntar no acredita el pago. El inicio y el menú lateral mantienen el azul de la aplicación e incluyen el crédito discreto de FNGO.

## 2026-12-19 — Preferencias de entrega y Baileys

Los cuatro roles nuevos requieren WhatsApp internacional independiente del teléfono contractual. Cuentas anteriores mantienen teléfono y comienzan con WhatsApp vacío, sin inferir consentimiento. Configuración ofrece recepción por correo, WhatsApp o ambos. Si cambia el número se restaura el correo. Administración y superadministración gestionan los dos correos del sistema. Solo superadministración vincula WhatsApp y administra la marca. Se conserva la conciliación automática anterior, sin usar cédulas ni cambiar el QR bancario.

## 2026-12-18 — Mi perfil

Configuración → Mi perfil muestra los datos de la sesión en solo lectura para los cuatro roles. La fecha corresponde al alta de la cuenta en Colombia. El correo de reportes sigue separado.

## Ajustes de presentación y cobro · 18-12-2026

La entrada de administración y propietarios es Propiedades, con los indicadores de Resumen. El inquilino entra a Mi alquiler sin menú Contratos. Configuración reúne el correo personal y, según el rol, los medios de pago y avisos. Solo superadministración cambia la marca por instalación, el buzón lector, el remitente y el número de WhatsApp. El teléfono de usuario debe incluir indicativo para los avisos móviles.

Contratos conserva por separado la plantilla y el último PDF firmado aportado. Revisión de pagos admite abonos manuales de contratos activos sin declaración previa por el saldo libre. Para dinero ya reservado se confirma la declaración existente. La fecha de vencimiento determina la alerta de cobro, independientemente de la gracia para mora. Cartera toma saldos actuales y Caja compara fechas de movimientos.

## Cobro automatizado (17-12-2026)

Las reglas de correo son generales para todos los contratos activos. La mora es contractual y solo cambia para obligaciones nuevas. Las condiciones anteriores quedan congeladas por obligación. El saldo acumulado suma periodos pendientes sin crear otra deuda por el arrastre. Esta decisión sustituye la descripción histórica que ignoraba la gracia.

## Pagos sin confirmar (17-12-2026)

El inquilino puede distinguir en Pagar una referencia pendiente de un aviso en revisión o descartado. Ninguno acredita fondos. Un aviso válido posterior puede confirmar la referencia.

## Propiedades (17-12-2026)

El detalle incluye tipo, área, habitaciones, baños, parqueaderos e inquilino del contrato activo. Los conceptos se asignan como cargos al contrato y se reflejan al generar obligaciones.

## Medios de pago (17-12-2026)

Ampliación de las fases 3 y 4 sin pasarela bancaria. Administración gestiona destinos globales y el inquilino consulta QR, llave, cuenta o teléfono en Pagar. El recibo indica que el abono ya se registró en la plataforma. Se envía a las direcciones verificadas de inquilino, propietario y administradores activos. La prueba local cubre el recorrido con correo simulado. Falta validar los formatos reales de cada entidad y la entrega externa en la instalación del cliente.

## Navegación modular y revisión de fases 1 a 7 (16-12-2026)

Después de iniciar sesión se abre Resumen. Cada módulo ocupa su propia vista. El menú se adapta al rol y en móvil se utiliza un selector. Propiedades muestra diez filas por página con búsqueda, filtro de estado y detalle desplegable. Cartera y Revisión de pagos se consultan por separado. El propietario accede a Pagos recibidos desde su propio módulo. No cambian las reglas financieras, las rutas de API ni el esquema.

La suite protegida con ambos recorridos de Edge pasó 123 pruebas en 62,12 s. Validación local con datos sintéticos. Quedan fuera el uso de proveedores reales y el despliegue.

## Fase 7 — Flujo de caja por propiedad (16-12-2026)

Administración y propietarios disponen de ingresos, egresos y flujo neto mensual en COP, con detalle y exportación CSV. La cartera de fase 5 agrupa por periodo de obligación y el flujo de caja por fecha de pago. Un pago atrasado puede aparecer en meses distintos en cada informe. Se reutilizan los pagos y gastos persistidos. No se modifican las reglas de conciliación ni se requieren credenciales externas para la consulta.

## Fase 6 — Gastos por propiedad (16-12-2026)

Administración registra gastos pagados, con comprobante PDF opcional. El propietario actual consulta el historial mensual de sus propiedades y descarga los comprobantes. Las anulaciones conservan el gasto y el motivo, y se excluyen del total. Estos gastos no modifican las obligaciones del inquilino ni el cálculo de mora. Se aplicó la revisión `b6e12a45fc90` solo en PostgreSQL aislado. El siguiente bloque previsto es el flujo de caja por fecha efectiva de recaudo y pago.

## Fase 5 — Cartera mensual (16-12-2026)

Administración puede consultar en Revisión de pagos la cartera por inmueble del mes seleccionado. El saldo se calcula al día actual de Bogotá. El periodo corresponde a la obligación. Los pagos posteriores aplicados a esa obligación actualizan su saldo. Fase cerrada con 122 pruebas aprobadas en 45,83 s, incluida la comprobación autenticada en Edge con PostgreSQL aislado.

## Fase 4 — cierre (14-12-2026)

- Cierre de validación: runner protegido **13 passed, 109 deselected en 7.82 s**, revisión `e3f4a5b6c702`, exclusivamente `127.0.0.1:55432/alquileres_test`. Cubrió IMAP sintético, parseo/DMARC, conciliación y duplicados, notificaciones inválidas, PDF real en temporal y RBAC de recibos, cola/reintento con SMTP simulado, UI y permisos/historial por rol. Sin migración ni contacto externo. `compileall`, `node --check` y `git diff --check` aprobados.
- Fase 4 cerrada funcionalmente; no se integraron transferencias reales ni se enviaron correos. Para operar, cada instalación configura sus proveedores y destinatarios. La inspección visual administrativa fue aprobada por el usuario.
- Commits publicados: `1d79e21` estado IMAP durable; `95cab80` historial de avisos; `5370464` historial outbox; `fc53a97` descarga de PDF autenticada; `536056f` historial de pagos de inquilino; `0cccbc3` IMAP por UID estable.
- Paquete de continuidad: `deliverables/FASE4_CONTINUIDAD_20261214.zip`; suma SHA-256 en `deliverables/FASE4_CONTINUIDAD_20261214.zip.sha256`.

- Bloque outbox web (14-12-2026): el panel financiero filtra entregas de comprobantes en cola, enviándose, enviadas o fallidas; muestra fecha/estado y detalle del error y ofrece reintento solo para fallos. Reutiliza `/api/finance/email-deliveries`, RBAC admin y cola durable; sin migración. Runner protegido: **2 passed, 118 deselected en 4.32 s**, revisión `e3f4a5b6c702`, base aislada; `compileall`, `node --check` y `git diff --check` pasaron. Sin correo externo. Publicado en `5370464`.
- Bloque descarga PDF (14-12-2026): la interfaz ahora adjunta Bearer al descargar PDF protegido; prueba HTTP genera recibo real en directorio temporal y valida admin/propietario/inquilino (200), otro inquilino (403) y anónimo (401). Runner protegido **3 passed, 118 deselected en 6.22 s**, `e3f4a5b6c702`, sin migración. Sin correo externo. Publicado en `fc53a97`.
- Bloque historial de inquilino (14-12-2026): `/api/payments` incluye al rol inquilino limitado por `Contract.tenant_id`, y “Mi alquiler” muestra el historial con enlaces de recibo incluso si el contrato terminó. Runner protegido **3 passed, 118 deselected en 3.43 s**, DB aislada; verificó contrato inactivo y otro inquilino sin acceso. Sin migración/correo externo. Publicado en `536056f`.
- Bloque UID IMAP (14-12-2026): búsqueda/fetch/acuse usan UID estable; errores de búsqueda o fetch quedan visibles como error de ciclo y no confirman mensajes. Runner protegido **2 passed, 120 deselected en 1.36 s**, DB aislada; sintéticos verifican persistencia/reintento y fallos de búsqueda/lectura sin acuse. Sin migración ni buzón real. Publicado en `0cccbc3`.

- Se cerró el primer bloque de integración: worker IMAP con lectura `BODY.PEEK[]`, acuse posterior a persistencia, reintento implícito por mensaje no confirmado, fingerprint idempotente y captura de errores sin guardar contenido bancario. Conciliación, revisión admin, recibo PDF y cola se reutilizan de Fase 3.
- API admin `/api/finance/processing-status` y panel muestran estado durable, avisos y estados de outbox. Migración `e3f4a5b6c702` crea `imap_worker_status`; no guarda payload ni credenciales.
- El admin puede consultar entregas fallidas con metadatos sanitizados y reintentarlas; la acción se audita y vuelve a la cola existente.
- Diagnóstico del indicador: la instancia de revisión usa `PATCH009_TEST_MODE=1`, que evita programar IMAP/SMTP. El panel confundía configuración presente con polling activo; ahora consulta el job `imap-payments` y etiqueta la pausa deliberada, explicando por qué no existe `last_run_at`.
- Verificación del diagnóstico: **4 passed, 116 deselected en 3.96 s** tras aplicar `e3f4a5b6c702`; compileall, node check y diff-check aprobados.
- Runner protegido después de `e3f4a5b6c702`: **6 passed, 114 deselected en 4.68 s**; cubrió test de worker IMAP con fallo/reintento y persistencia, configuración APScheduler periódica, flujo de pagos con lectura/conciliación y reintento HTTP, y selectores estáticos frontend. También pasaron compileall, node check y diff-check.
- La inspección visual del panel financiero fue aprobada por el usuario. IMAP sintético no contacta servicios externos. Configurar host/allowlist/autenticación por instalación antes de auto-confirmar.
- Bloque de historial: filtro de avisos por estado y enlace al recibo para conciliaciones, validado por 2 passed/118 deselected en 3.82 s en la base de pruebas aislada. Sin migración; commit/push se registran al cierre.
- Git: rama esperada `feature/fase2-propiedades`, HEAD base `b2bf6c8`; cambios Fase 4 locales sin commit. Conservar informes y respaldos preexistentes ajenos.

## Propósito

Control de Alquileres es una aplicación web para administrar usuarios y roles, propiedades, contratos, cargos, obligaciones mensuales, pagos y documentos asociados a alquileres.

## Stack confirmado en el repositorio

- Backend: Python 3.11+, FastAPI, SQLAlchemy 2 asíncrono, Pydantic Settings y Uvicorn.
- Persistencia: PostgreSQL; Alembic administra el esquema.
- Frontend: HTML, CSS y JavaScript sin framework, servido por FastAPI desde `app/static`.
- Documentos: PDF mediante ReportLab; archivos persistentes bajo `storage/`.
- Automatización existente: APScheduler para el worker IMAP cuando se configura.
- Pruebas: pytest, pytest-asyncio y HTTPX/TestClient; hay pruebas unitarias con sesiones simuladas y pruebas de integración HTTP con PostgreSQL real.

## Roles

`super_admin`, `admin`, `owner` y `tenant`. Los permisos y el alcance de los recursos se validan en el backend; la interfaz adapta acciones al rol.

## Estado de continuidad (14-12-2026)

- Rama: `feature/fase2-propiedades`.
- HEAD observado: `f563109` (`Fase 2.3: generación y almacenamiento obligatorio del PDF`). La rama local aparecía alineada con su upstream.
- El árbol de trabajo ya estaba sucio antes de preparar esta documentación: hay cambios locales y respaldos/archivos no rastreados de trabajo previo. Preservarlos; no atribuirlos a este cambio documental ni limpiarlos. Consultar `git status` antes de cualquier operación.
- PATCH 009: aceptación registrada en la continuidad existente; incorpora gestión segura de usuarios y validación HTTP/persistencia.
- PATCH 010: aceptación registrada; estabiliza defaults UTC, sin iniciar Fase 3.
- Fases 1 y 2: el código actual incluye autenticación/roles y flujos de usuarios, propiedades, contratos, documentos, cargos y obligaciones. La última ejecución de integración reportada en la conversación fue **110 passed en 17.05 s**, contra la base de pruebas aislada. Los informes persistidos anteriores registran 108 pasadas; conservar la distinción entre evidencias y actualizar el informe persistente en una próxima corrida autorizada.
- La aplicación local se dejó activa en `http://127.0.0.1:18011`, validada contra PostgreSQL aislado en `127.0.0.1:55432/alquileres_test`. Docker Desktop mostraba tanto el contenedor aislado como el contenedor original activos; la aplicación de desarrollo usa únicamente el aislado. Confirmar de nuevo al retomar.
- No hay despliegue verificado. No se realizó commit ni push.
- El usuario pidió un commit y push por cada parche terminado. Revisar diff, rama/upstream y separar el alcance de cada parche; excluir `.env`, datos, respaldos y artefactos ajenos. El árbol actual aún mezcla trabajo previo sin commit desde `f563109`; no asumir que todo debe enviarse como un único parche.
- **Fase 3 — Finanzas** sigue en implementación; la validación HTTP/PostgreSQL ya pasó en la base aislada. Incluye cálculo de saldos, mora diaria simple, referencias y asignaciones, conciliación de avisos y UI tenant/admin. Reglas: mora porcentual diaria sobre capital pendiente, sin capitalización, inicia el día siguiente al vencimiento e ignora `grace_days`; auto-confirmación por remitente permitido y coincidencia exacta; los demás avisos quedan pendientes; abonos primero a capital. Contratos históricos sin tasa/imputación explícitas requieren actualización de sus términos/PDF antes de admitir nuevas declaraciones.
- **Bloque Fase 3 (14-12-2026):** revisión Alembic `c1f3e5a7d902` aplicada exclusivamente a `127.0.0.1:55432/alquileres_test`; suite protegida más reciente: **115 passed en 20.26 s**. Incluye HTTP/PostgreSQL real, parser, cláusula de mora/imputación en PDF, cableado estático de frontend y rechazo de conciliación manual sin referencia exacta. `compileall`, `node --check`, carga de 9 rutas OpenAPI y `git diff --check` pasaron. La última aplicación local de revisión en `http://127.0.0.1:18009` dejó de responder; el intento de arranque posterior anunció Uvicorn activo, pero no fue posible verificar el puerto/health desde otra sesión. No se considera una app disponible. Edge confirmó visualmente la pantalla de inicio; no se automatizó login, por lo que la revisión visual autenticada queda pendiente. Docker Engine responde; el contenedor de pruebas está running con el volumen dedicado y el original permanece exited con su volumen separado. La configuración efectiva normal es `localhost:5432/alquileres`; `app/core/database.py` bloquea ese destino antes de crear el motor. No se conectó ni modificó la base original.

## Decisiones de negocio registradas

- Los cargos únicos permiten que el usuario elija la fecha de cobro (`charge_date`).
- Para meses parciales, cada contrato configura `full_month` o `by_days`; por omisión es `full_month`.
- La generación de obligaciones es explícita y administrativa, e idempotente por contrato y periodo. No hay programación automática mensual documentada.
- Canales de pago informativos no equivalen a una pasarela ni a conciliación bancaria.

## Discrepancias que deben tenerse presentes

`README.md` conserva texto histórico que dice que el frontend es un shell y que faltan varias funciones. La UI y pruebas locales posteriores ampliaron esa cobertura. Antes de usar el README como estado vigente, contrastarlo con el código y actualizarlo en un bloque documental separado.

El metadato de `pyproject.toml` indica versión `1.0.0`, mientras `app/main.py` declara `1.1.2`. No asumir que alguna de estas versiones fue desplegada; alinear metadatos cuando se acuerde una release.

- **Seguridad IMAP (14-12-2026):** `IMAP_TRUSTED_AUTHSERV_ID` nuevo, vacío por defecto. El worker solo marca autenticación válida cuando encuentra `dmarc=pass` en `Authentication-Results` del authserv-id configurado y `header.from` coincide exactamente con el dominio del remitente. Sin configuración, avisos quedan pendientes. La confianza depende de que el proveedor de entrada elimine encabezados de autenticación falsificados; no hay proveedor IMAP bancario confirmado. La mención de Gmail del usuario corresponde al destino para reportes salientes, no al buzón de avisos bancarios.

- **Aclaración de correo (14-12-2026):** el usuario dijo Gmail para indicar la dirección destino donde cada cliente quiere recibir reportes del sistema. Esto no confirma el proveedor del buzón de avisos bancarios; `IMAP_TRUSTED_AUTHSERV_ID` sigue vacío. El usuario aclaró que cada rol configura su dirección receptora; SMTP global es el transporte del sistema. Esta interpretación quedó implementada en el bloque de correo de reportes descrito abajo.

- **Correo de reportes Fase 3 (14-12-2026):** cada superadministrador, administrador, propietario e inquilino puede registrar desde su perfil su dirección de destino (Gmail u otro proveedor); no conecta su cuenta ni comparte contraseña. El backend verifica el destino y encola notificaciones por rol/propiedad: enlace de verificación, documentos PDF de contrato, referencia de declaración, recibo y confirmación de pago, obligaciones mensuales y avisos bancarios pendientes a administradores. El envío saliente usa un SMTP global de la plataforma, separado de IMAP bancario. Migración `f6a2b8d4c901` aplicada solo a `127.0.0.1:55432/alquileres_test`; suite protegida **117 passed en 22.01 s**. La interfaz autenticada fue comprobada en Edge. La pestaña de Edge respondió en `http://127.0.0.1:18010` y mostró la pantalla de inicio de sesión (sin autenticar). No se validó un recorrido autenticado en esta última comprobación. En esta máquina SMTP no está configurado: el flujo persistente está implementado, pero aún no se ha probado entrega a buzón real ni se pueden enviar enlaces de verificación. No desplegado.
- Edge permitió revisar la interfaz autenticada mientras el servidor local respondió en `http://127.0.0.1:18009`; después dejó de responder; la comprobación posterior en Edge confirmó la pantalla de inicio en `http://127.0.0.1:18010`, sin login autenticado. La base de pruebas contiene datos sintéticos acumulados por validaciones previas; no son datos de clientes. No usar ni limpiar esa base indiscriminadamente.
- SMTP requiere configuración de plataforma mediante variables `EMAIL_SMTP_*` y dirección `EMAIL_FROM_ADDRESS`; no solicitar a los usuarios sus contraseñas Gmail. No guardar secretos en docs. El envío real queda pendiente de configurar y validar el proveedor remitente.

## Seguimiento técnico Fase 3 (14-12-2026)

- Estado Git comprobado: rama `feature/fase2-propiedades`, HEAD `f563109`, árbol con cambios previos de fases 2/3 mezclados y muchos archivos no rastreados. No se hizo commit/push por no poder separar con seguridad el parche.
- Docker Engine 29.10.1 responde. El contenedor `rental-control-system-test-db` está running, publica exclusivamente `127.0.0.1:55432` y usa `rental-control-system_test_postgres_data`; el contenedor original `rental-control-system-db-1` está Exited y tiene el volumen independiente `rental-control-system_postgres_data`. `pg_isready` respondió en el contenedor aislado.
- Sin exponer credenciales, la configuración efectiva normal se reduce a host `localhost`, puerto `5432`, base `alquileres`. No se conectó a ese destino; la barrera de `app/core/database.py` lo rechaza. El runner fijó la URL autorizada a `127.0.0.1:55432/alquileres_test` y verificó la revisión `f6a2b8d4c901`.
- Suite protegida repetida sin migraciones: **118 passed en 22.13 s**. Añadida aserción de frontend para selector de obligaciones y edición de montos parciales, además de los casos HTTP/persistencia existentes. `compileall`, `node --check app/static/app.js` y `git diff --check` pasaron.
- La pestaña local de Edge mostró el login en `127.0.0.1:18010`; los logs del servidor registraron respuestas 200 para HTML/CSS/JS. La ruta `/health` consultada desde Edge devolvió `status=ok` y `database=ok`. No se autenticó en esta comprobación. Una consulta PowerShell directa a HTTP agotó el tiempo; navegador y app sí confirmaron respuesta.
- Configuración saliente SMTP: ausente. Configuración IMAP: ausente; `IMAP_TRUSTED_AUTHSERV_ID` también está vacío. Por seguridad, no se afirma entrega a Gmail ni auto-confirmación bancaria real. No se modificaron secretos ni se enviaron mensajes externos.
- El requisito de correo por usuario queda entendido e implementado como dirección de destino elegida por cada rol; el sistema envía por SMTP propio de plataforma. No se conecta al buzón personal ni se solicita su contraseña. La integración bancaria por IMAP es distinta.
- Sin despliegue. La Fase 3 permanece abierta hasta configurar y validar el transporte SMTP de plataforma y confirmar proveedor/autenticación del buzón bancario; conservar revisión manual mientras IMAP no esté configurado y validado.

## Decisión de buzón central (14-12-2026)

- El usuario confirmó que una única cuenta de correo del administrador será tanto el remitente de la plataforma como el buzón de entrada para avisos bancarios.
- SMTP envía reportes y avisos a las direcciones destino verificadas que registren inquilinos, propietarios y administradores. IMAP lee únicamente el buzón central para procesar avisos bancarios. Son protocolos separados; pueden apuntar a la misma dirección administrativa y usar credenciales aprobadas por el proveedor.
- El correo configurado por cada usuario es solo destinatario. No se conecta ni se lee la bandeja de esas cuentas.
- El entorno actual no tiene SMTP ni IMAP configurados. La lógica segura de auto-confirmación permanece bloqueada hasta que se configure el buzón y se confirme el authserv-id confiable.

## Validación de correo SMTP/IMAP (14-12-2026)

- El usuario configuró credenciales localmente y autorizó pruebas reales. La lectura de configuración fue sanitizada: SMTP listo, servidor Gmail y puerto 587; IMAP tiene usuario y secreto presentes, pero el host efectivo del proyecto sigue siendo `imap.example.com` (no es el host de Gmail). `EMAIL_FROM_ADDRESS` no está explícito y el sender usa el username SMTP como fallback. No se mostraron usuarios ni secretos.
- Prueba externa SMTP: el servidor aceptó el mensaje neutro de prueba a la dirección de validación previamente proporcionada. No se incluyeron adjuntos, datos financieros ni información de clientes.
- Prueba externa IMAP: se autenticó con éxito en `imap.gmail.com:993` y se seleccionó INBOX en modo solo lectura. No se descargó, leyó ni marcó ningún mensaje. Esto valida la cuenta y contraseña de aplicación en el endpoint Gmail, pero no la configuración efectiva `IMAP_HOST` de la aplicación.
- Suite protegida repetida: **118 passed en 22.88 s**, revisión `f6a2b8d4c901`, exclusivamente `127.0.0.1:55432/alquileres_test`. `PATCH009_TEST_MODE` evita iniciar trabajadores/canales SMTP/IMAP; la lógica de avisos se cubre con datos sintéticos y no con mensajes reales del banco. Sin migraciones.
- No se procesaron mensajes de la bandeja. `IMAP_TRUSTED_AUTHSERV_ID` no está configurado; no se puede probar ni habilitar auto-confirmación bancaria real. Se mantiene revisión manual hasta verificar authserv-id, remitente autorizado real y saneamiento de encabezados.
- Preparación por cliente: cada instalación debe aportar sus propios hosts/puertos SMTP e IMAP, dirección administrativa, usuario y credencial SMTP, usuario y credencial IMAP, allowlist del remitente bancario y authserv-id verificado. Secretos deben inyectarse por entorno seguro del despliegue (o `.env` local protegido y excluido de Git), no por el repositorio ni el chat. Destinos de usuarios finales continúan como destinatarios verificados únicamente.
- El entorno no queda listo para producción hasta corregir el host IMAP efectivo a Gmail, declarar explícitamente el remitente From y validar el flujo bancario auténtico. Sin cambio de código, migración, producción ni despliegue.

## Seguimiento de instalación de correo (14-12-2026, revisión posterior)

- La lectura sanitizada ahora confirma SMTP listo en Gmail (`smtp.gmail.com:587`) e IMAP listo en Gmail (`imap.gmail.com:993`); el host IMAP ya no es el valor de ejemplo. `EMAIL_FROM_ADDRESS` continúa vacío y el sistema usa el usuario SMTP como From. No se imprimieron valores de usuario ni secretos.
- Se repitió login IMAP y selección de la carpeta configurada en modo readonly: OK. No se buscó, abrió ni alteró ningún mensaje.
- SMTP ya había aceptado un único mensaje neutral de prueba en la corrida inmediatamente anterior; no se volvió a enviar correo en esta comprobación.
- Suite protegida más reciente: **118 passed en 22.11 s**, revisión `f6a2b8d4c901`, exclusivamente `127.0.0.1:55432/alquileres_test`; sin migraciones. Los workers están deshabilitados en test mode; el procesamiento bancario de la suite usa avisos sintéticos.
- La lista de remitentes bancarios contiene aún valores de ejemplo y `IMAP_TRUSTED_AUTHSERV_ID` permanece vacío. No procesar mensajes reales ni habilitar auto-confirmación. Cada instalación debe configurar remitente(s) real(es) y authserv-id solo tras validar la frontera de confianza del proveedor. La revisión administrativa sigue disponible.
- Fase 3: implementación y regresión pasan; se mantiene abierta la validación bancaria externa. No cambios de código, producción, datos originales, secretos, commit o push en este bloque.

## Revisión autorizada de encabezados de banco (14-12-2026)

- Bajo autorización expresa, se consultó INBOX por IMAP readonly y se descargaron únicamente encabezados seleccionados mediante `BODY.PEEK[HEADER.FIELDS]`; no se pidió cuerpo ni adjuntos y ningún mensaje se marcó, modificó o eliminó. No se consultó ninguna base de datos.
- Se localizaron 8 mensajes recientes con asuntos relacionados con transacciones. En todos los encabezados candidatos, Google reportó SPF=pass, DKIM=pass y DMARC=pass bajo `mx.google.com`. No se guardaron ni presentaron remitentes, asuntos, fechas o datos bancarios personales.
- La lista efectiva de remitentes autorizados sigue conteniendo un valor de ejemplo, así que ninguno de los candidatos coincide con la allowlist. El `IMAP_TRUSTED_AUTHSERV_ID` también sigue vacío. Sin identificación única del remitente bancario real, no se configura allowlist ni se habilita auto-confirmación.
- Próximo requisito operativo: el administrador debe identificar el remitente oficial del banco (solo dirección/dominio; sin datos de cuenta) para incorporarlo al entorno local y validar que el aviso legítimo mantiene los resultados autenticados. Mantener revisión manual mientras tanto.

## Verificación del remitente de banco identificado (14-12-2026)

- El usuario identificó el banco/remitente; una búsqueda IMAP exacta localizó 52 mensajes con ese `From`. Se revisaron solo los 10 más recientes con `BODY.PEEK` y campos de autenticación; el `From` coincidió exactamente y los 10 reportan SPF=pass, DKIM=pass y DMARC=pass bajo `mx.google.com`.
- No se leyó contenido ni adjuntos; los mensajes no se marcaron ni modificaron. No se consultó base de datos. No registrar ni mostrar la dirección de envío bancaria.
- Gmail indica que sus mensajes pueden comprobarse en `Authentication-Results` y que SPF/DKIM/DMARC son señales de autenticación; pass no sustituye por sí solo la coincidencia exacta de remitente/referencia/importe implementada por la aplicación.
- No se cambió allowlist ni `IMAP_TRUSTED_AUTHSERV_ID`; ambos siguen en valores no productivos. No se habilitó conciliación automática en esta operación. Próximo bloque: validar/configurar la fuente de confianza localmente y probar solo una declaración sintética en la base aislada, sin procesar el correo real de transferencia.

## Valor confiable IMAP verificado (14-12-2026)

- Valor identificado para `IMAP_TRUSTED_AUTHSERV_ID`: `mx.google.com`, observado directamente en encabezados Gmail de los mensajes del remitente que el usuario identificó.
- En 10 encabezados recientes consultados por IMAP readonly con `BODY.PEEK`, SPF/DKIM/DMARC pasaron; la función real `sender_has_trusted_dmarc_pass` se extrajo de forma aislada (sin importar database.py) y devolvió true para los 10, sin resultados duplicados para ese authserv-id. No se consultó ninguna base de datos ni se cambió el buzón.
- Google documenta revisar `Authentication-Results` para los resultados SPF/DKIM en mensajes Gmail; su guía también explica autenticación de mensajes. No guardar remitentes ni datos bancarios.
- Esta verificación identifica el valor; no lo escribe en la configuración ni habilita workers por sí sola. La allowlist efectiva aún es un ejemplo y la conciliación automática sigue cerrada hasta aplicar la configuración local y validar un caso sintético aislado.

## Cierre técnico de validación Fase 3 (14-12-2026)

- Configuración local protegida: remitente bancario exacto en allowlist y `IMAP_TRUSTED_AUTHSERV_ID=mx.google.com`. Credenciales preexistentes se conservaron intactas; se creó respaldo DPAPI cifrado del `.env`. SMTP/IMAP Gmail habían autenticado; SMTP aceptó mensaje neutro; IMAP solo se probó readonly.
- El aviso bancario real se inspeccionó exclusivamente por headers. 10/10 encabezados recientes del remitente identificado devolvieron SPF/DKIM/DMARC pass; el validador de la aplicación aceptó los 10 con mx.google.com y sin duplicados. No se procesó el mensaje real ni se escribió información suya a la base.
- Cobertura HTTP/PostgreSQL extendida: el aviso sintético ahora pasa por parser de correo, validador SPF/DKIM/DMARC, allowlist, coincidencia exacta de declaración y persistencia; el caso de autenticación inválida permanece pendiente de revisión. No se fija el remitente real del cliente en el código o tests.
- Suite protegida final: **118 passed en 22.28 s**, revisión `f6a2b8d4c901`, solo `127.0.0.1:55432/alquileres_test`; sin migraciones. `PATCH009_TEST_MODE` evitó workers SMTP/IMAP. No uso de DB original, no cambio de producción ni despliegue.
- Backend, reglas financieras, persistencia, permisos y UI quedaron implementados y cubiertos por integración HTTP y frontend. Validación manual previa mostró la interfaz de administración; última health check local reportó app y DB OK.
- No se hizo commit/push: rama `feature/fase2-propiedades`, HEAD `f563109`, y árbol con múltiples fases anteriores/archivos ajenos mezclados. Separación segura pendiente conforme a AGENTS.md.
- Estado: **validación técnica local Fase 3 completada**. Para cada instalación, el operador configura sus credenciales/endpoints y remite remitente/authserv propios; no reutilizar la cuenta local. La auto-confirmación es válida solo en una instalación con allowlist y authserv confiables configurados. Ningún aviso real se concilió en el sistema.

## Paquete de continuidad preparado (14-12-2026)

- Se preparó `deliverables/FASE3_CONTINUIDAD_20261214.zip`: instantánea de código fuente completa con dependencias previas requeridas, frontend, backend, migraciones, pruebas, scripts y documentación para iniciar Fase 4.
- Se excluyeron `.env`, secretos, `.git`, respaldos, datos/`storage`, bases, entornos virtuales y artefactos temporales. El ZIP incluye un manifiesto con alcance y evidencia; SHA-256 se entrega junto con el paquete.
- Evidencia incluida: suite protegida final 118 passed en 22.28 s contra `127.0.0.1:55432/alquileres_test`, revisión `f6a2b8d4c901`, sin migraciones; SMTP de prueba aceptado, IMAP Gmail readonly y headers bancarios autenticados; flujo bancario sintético HTTP/persistencia aprobado. No se procesó ni pagó un correo real.
- La instantánea representa el árbol validado de Fase 2+3, no un diff mínimo de Fase 3. Rama base `feature/fase2-propiedades`, HEAD `f563109`, árbol mezclado; no hubo commit/push/despliegue. Separar los parches antes de publicar.

## Estado de publicación consolidada (14-12-2026)

El usuario autorizó un commit universal para publicar el trabajo acumulado de Fase 2, PATCH 009/010 y Fase 3. El alcance incluye backend, frontend, migraciones, pruebas, scripts y documentación; excluye `.env`, respaldos, dumps, datos, almacenamiento local, entornos virtuales y ZIP históricos de validación. Se conserva el paquete de continuidad de Fase 3 con su hash. La evidencia de validación anotada es 118/118 en 22.28 s contra la base aislada; no se ejecutaron pruebas ni migraciones durante el cierre Git. No hay despliegue.

## 2026-12-29 UTC — Despliegue de validación

Versión c423bf0 activa para validación privada en Ubuntu con base independiente sin importación de clientes. Acceso por Tailscale, sin HTTPS ni integración bancaria dinámica. No se ha validado la operación real.
