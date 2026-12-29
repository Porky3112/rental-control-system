# Hoja de ruta

## Preparación de servidor Linux

Preparación Linux probada parcialmente en contenedores. Pendientes servidor elegido, ensayo completo de instalación, restauración, capacidad y habilitación bancaria.

## Filtros de usuarios

Filtros verificados a 390 y 1280 px. Siguiente paso, revisión de Linux.

## Registro manual de pagos recibidos

Registro manual con comprobantes integrado y probado. Sigue pendiente la habilitación comercial del QR bancario.

## Título en mayúsculas

Título con remates revisado en Edge. Sigue pendiente la habilitación bancaria.

## Tipografía y menú lateral

Ajuste de tipografía y menú verificado en Edge. Pendiente la habilitación comercial del QR Integrado.

## Comparar propiedades y encabezado

Comparar y banner comprobados en Edge. Continúa pendiente la habilitación comercial del QR Integrado.

## Banner y consulta de caja

Banner y rango único de caja verificados en Edge. Siguiente objetivo pendiente de habilitación comercial del QR Integrado.

## QR Integrado Bancolombia pendiente de activación

Preparación interna probada con banco simulado. Integración abierta hasta obtener contrato técnico, habilitar comercio, implementar emisión y verificación de notificaciones y completar una prueba bancaria de extremo a extremo con recibo único.


## 2026-12-22 — Presentación y documentos de cobro

Implementados diseño de acceso y navegación, filtros de cartera alineados, modelo PDF de empresa y carga múltiple de soportes. Pendiente que el cliente aclare la búsqueda de obligaciones para aprobación manual. Se conserva el flujo de aprobación previo. Continúan pendientes las validaciones externas de mensajería y conciliación.

## 2026-12-19 — Preferencias de entrega y Baileys

Se sustituye el conector genérico de fase 8 por Baileys y se retira SMS. Pendiente validar con un número de empresa autorizado en un piloto Linux, incluidos vinculación, reconexión, reportes y adjuntos. El cambio de referencia y el QR dinámico quedan aplazados hasta la definición del cliente. Pendiente también la validación bancaria real de la fase anterior.

## 2026-12-18 — Mi perfil

Perfil de consulta incorporado. El siguiente objetivo sigue siendo validar los proveedores externos de mensajería y QR.

## Fase 8 · Ajustes del cliente · 18-12-2026

Bloque local de navegación, marca, contratos firmados, estados de cobro, pagos manuales, conceptos, filtros y avisos por canal. Ver evidencias en CHANGELOG.

Siguiente bloque pendiente de proveedor. Obtener la interfaz real de Bybis y SMS, validar entregas y confirmar los buzones IMAP y SMTP. Para Bre-B falta un mecanismo de emisión de QR con importe, referencia y caducidad verificable. La captura recibida ilustra el resultado visual. Se mantienen los destinos configurados y la referencia única por declaración. No usar la cédula sola como prueba de pago. Validar con avisos bancarios anonimizados antes de activar conciliación real.

17-12-2026. Automatización de cobros con reglas generales, saldo acumulado y mora contractual para nuevas obligaciones. Sigue pendiente validar el envío externo con el proveedor del cliente.

17-12-2026. Ampliación de conciliación validada con correo sintético. Falta contrastar formatos bancarios reales.

17-12-2026. Ampliación de fase 2 validada. Detalle de propiedades y guía de asociación de conceptos.

## Estado

Revisión transversal del 16-12-2026 completada. Navegación modular y lista de propiedades paginada validadas en Edge junto con la suite de las siete fases. La verificación local no cubre la configuración externa de cada instalación.

| Fase | Área | Estado registrado | Límite / siguiente evidencia |
|---|---|---|---|
| 1 | Base de aplicación, autenticación, roles y seguridad | Implementada en el código y aceptada como base | Mantener regresión de autenticación, autorización y acceso a recursos |
| 2 | Usuarios, propiedades, contratos, documentos y cargos | Implementada y validada en backend, frontend e integración aislada | Emisión mensual manual o con reglas de correo activas y programador configurado |
| 3 | Finanzas | Funcionalidad financiera y correo saliente por destinatario implementados; suite HTTP/PostgreSQL aprobada; Fase 3 sigue abierta | Configurar SMTP de plataforma, verificar entrega externa, revisión bancaria y separar el parche |
| 4 | Recepción bancaria, conciliación y comprobantes | Cerrada funcionalmente y validada con integraciones simuladas en DB aislada | Configurar SMTP/IMAP por instalación antes de uso operativo; sin validación externa en esta fase |
| 5 | Cartera mensual por propiedad | Cerrada | 122 pruebas aprobadas con PostgreSQL aislado y Edge |
| 6 | Gastos por propiedad | Implementada y validada | Alta, consulta mensual, comprobante, permisos, anulación y auditoría con PostgreSQL y Edge |
| 7 | Flujo de caja por propiedad | Cerrada | Consulta mensual, permisos, totales y CSV validados en PostgreSQL y Edge |

Ampliación de fases 3 y 4 (17-12-2026). Medios de pago configurables y consulta del estado en Pagar. La fase 7 sigue siendo la última fase numerada. Queda pendiente verificar avisos reales anonimizados por entidad, cuenta administrativa y recepción externa de los PDF antes de operar con dinero real.

## Fase 4 — Recepción automatizada de pagos (cerrada)

1. Se completó la lectura periódica IMAP existente: mensajes `UNSEEN` se obtienen con `BODY.PEEK[]`; cada notificación se procesa con la ruta Fase 3 y solo se marca leída tras persistir aviso/resultado. El fingerprint y la restricción única conservan idempotencia.
2. La autenticación DMARC, allowlist, contrato, referencia, importe y declaración pendientes continúan como requisitos de auto-confirmación. Los casos no confiables o inciertos se guardan pendientes; revisión manual conserva sus controles exactos.
3. Confirmar genera el PDF existente y encola el comprobante con deduplicación al inquilino y propietario, más el aviso administrativo. El panel web admin incluye resumen IMAP/outbox, revisión/rechazo, pagos registrados y descarga de PDF.
4. La tabla singleton `imap_worker_status`, migración `e3f4a5b6c702`, persiste último inicio/éxito/error y cantidad procesada para conservar diagnóstico entre reinicios.
5. El admin consulta el detalle sanitizado de correos fallidos y puede volver a encolarlos con auditoría desde la interfaz; la cola existente entrega en su próximo ciclo.
6. Runner protegido: 6 passed, 114 deselected en 4.68 s, revisión `e3f4a5b6c702`. Buzón sintético cubre fallo sin acuse, reintento, estado persistente y dedupe; APScheduler cubre el intervalo periódico; HTTP cubre RBAC, privacidad, conciliación y reintento del outbox; verificaciones de frontend incluidas.
7. Diagnóstico de estado: la instancia de pruebas pausa el scheduler intencionalmente. El panel ya diferencia IMAP configurado de polling activo y comunica la pausa en modo pruebas.
8. La inspección visual del panel financiero fue aprobada por el usuario. No se contactaron buzones bancarios ni SMTP externo; la configuración real se valida por instalación antes de operar auto-confirmación.
9. Historial administrativo por estado: filtra avisos pendientes, conciliados y rechazados; cada conciliado expone su comprobante PDF. Runner dirigido: 2 passed/118 deselected en 3.82 s, revisión `e3f4a5b6c702`; no requiere migración.
10. Historial web de la cola de comprobantes: el panel filtra pending/sending/sent/failed con metadatos sanitizados y reintenta únicamente fallidos; backend/API ya existente. Runner protegido: 2 passed, 118 deselected en 4.32 s, revisión `e3f4a5b6c702`, DB aislada; compileall, node y diff-check aprobados. Sin migración ni envío externo. Commit `5370464` publicado.
11. Descarga del PDF desde la sesión web: UI obtiene el recibo con Bearer y lo descarga como archivo local; prueba HTTP valida generación real y acceso admin/propietario/inquilino, rechazo a otro inquilino y anónimo. Runner: 3 passed, 118 deselected en 6.22 s, DB aislada; sin migración ni correo externo. Commit `fc53a97` publicado.
12. Historial de pagos para inquilinos: API filtra por su propia identidad y la interfaz conserva recibos de contratos terminados. Runner: 3 passed, 118 deselected en 3.43 s, DB aislada; RBAC, URL PDF y cero resultados para otro inquilino comprobados. Sin migración/correo externo. Commit `536056f` publicado.
13. Lectura IMAP por UID: búsqueda, lectura no marcada y acuse usan IDs estables; errores de búsqueda/lectura no se silencian y dejan el mensaje para reintento. Runner sintético: 2 passed, 120 deselected en 1.36 s, revisión `e3f4a5b6c702`, DB aislada. Commit `0cccbc3` publicado.
14. Cierre final: runner protegido **13 passed, 109 deselected en 7.82 s**, revisión `e3f4a5b6c702`. Incluye IMAP, parser/DMARC, conciliación/dedupe, errores, PDF y RBAC, SMTP simulado/outbox/reintento, frontend y aislamiento por rol. Sin migración, servicios externos ni datos bancarios reales. Se genera ZIP de continuidad con SHA-256 sidecar.

## Fase 3 — Finanzas (bloque actual)

El contexto de continuidad menciona liquidación de cánones, saldos, mora configurable, conciliación y auditoría. El usuario definió tasa diaria porcentual por contrato sobre capital pendiente, simple/no capitalizable; empieza el día calendario posterior al vencimiento sin usar `grace_days`; el inquilino declara obligaciones/montos antes de pagar y solo remitente bancario autenticado más referencia e importe exactos auto-confirman; los demás casos se revisan manualmente. Los abonos se aplican primero a capital y la mora permanece separada. Cada usuario registra su dirección receptora para reportes y avisos según rol y recursos. No conecta su buzón ni entrega contraseña. El SMTP es global de plataforma y aún no está configurado en este entorno. Sigue pendiente validarlo; también identificar el buzón/proveedor bancario y su autenticación antes de habilitar auto-confirmación.

1. Backend, persistencia, permisos por rol e interfaz tenant/admin implementados; contratos históricos sin términos financieros expresos quedan bloqueados para nuevas declaraciones hasta actualización contractual y PDF.
2. Migraciones `c1f3e5a7d902` y `f6a2b8d4c901` aplicadas a la base aislada; suite protegida más reciente: 117 passed en 22.01 s. Docker Engine disponible; contenedor de pruebas activo y contenedor original detenido.
3. La revisión administrativa exige referencia presente y exacta. Una referencia ausente produce 409 y no genera pago; la prueba HTTP real cubre este escenario.
4. Edge mostró la interfaz autenticada en `127.0.0.1:18009`, incluido el módulo de correo por usuario; después el proceso dejó de responder; en la última comprobación Edge cargó la pantalla de login en `127.0.0.1:18010`, sin validar un flujo autenticado. SMTP no está configurado: el worker de correo real y el mensaje de verificación aún no se han probado con proveedor externo. El encabezado `From` permitido no acredita autenticidad criptográfica. La auto-confirmación queda bloqueada por defecto sin `IMAP_TRUSTED_AUTHSERV_ID`; antes de configurarlo en producción, confirmar authserv-id real y saneamiento de encabezados. Si no existe esa garantía, mantener revisión manual.
5. Separar el parche antes de commit/push. El árbol contiene trabajo previo sin commit, incluidas dependencias de Fase 2; no enviar un commit mezclado.

## Criterio común de cierre de fase

- Requisitos funcionales acordados y criterios de aceptación trazables.
- Backend y frontend utilizables por los roles previstos.
- Persistencia y migraciones verificadas únicamente en base autorizada de pruebas.
- Pruebas de unidad/mock separadas de integración HTTP/persistencia real, con resultados y límites documentados.
- Recorrido de interfaz comprobado o limitaciones visuales explicitadas.
- Seguridad, auditoría y regresión revisadas.
- Documentación de continuidad actualizada; no hacer commit, push o despliegue sin autorización.

6. Validación de seguimiento del 14-12-2026: **118 pruebas aprobadas** por el script protegido en 22.13 s; revisión `f6a2b8d4c901`, sin migración en esta corrida. `compileall`, sintaxis JS y diff-check aprobados. Docker y volumen de pruebas comprobados; base original detenida y sin acceso. Edge cargó login local y `/health` devolvió `status=ok`, `database=ok`; no se revisó sesión autenticada en esta corrida.
7. Bloqueos para cerrar: SMTP de plataforma aún no está configurado y no se validó entrega real; proveedor IMAP bancario y authserv-id confiable aún no están confirmados/configurados, así que la conciliación automática se mantiene cerrada y los avisos requieren revisión admin. No solicitar ni almacenar credenciales Gmail de usuarios.
8. Git continúa en `feature/fase2-propiedades`, HEAD `f563109`, con cambios de varias fases mezclados. No commit/push ni despliegue. Separar alcance incremental antes de publicar.

9. Decisión confirmada por el usuario: una sola cuenta de correo administrativa servirá como remitente SMTP y buzón IMAP para avisos bancarios. Las direcciones de los demás usuarios son solo destinos. Las variables de cada protocolo se configuran por separado para apuntar a la misma cuenta. SMTP e IMAP siguen sin credenciales/configuración local; Fase 3 permanece abierta hasta la validación externa segura.

10. Validación real limitada (14-12-2026): SMTP Gmail aceptó mensaje neutro; IMAP autenticó en `imap.gmail.com` con selección readonly sin inspeccionar correos. La suite aislada pasó 118/118 en 22.88 s, sin migración y con aviso sintético. La configuración efectiva de la app aún conserva `IMAP_HOST=imap.example.com`, `EMAIL_FROM_ADDRESS` vacío y authserv-id no configurado; por eso el circuito bancario real no queda habilitado. Cada cliente aporta credenciales SMTP/IMAP por instalación y datos verificados del remitente bancario. La Fase 3 permanece abierta.

11. Revisión posterior: `IMAP_HOST` efectivo ya es Gmail; conexión autenticada y selección de carpeta readonly OK. SMTP previamente aceptó mensaje neutro. Suite protegida 118/118, 22.11 s, sin migración. `IMAP_ALLOWED_SENDERS` todavía tiene valores de ejemplo y `IMAP_TRUSTED_AUTHSERV_ID` está vacío; no se procesó correo real de banco y la fase permanece abierta hasta validar ese flujo. Sin cambios a producción ni credenciales.

12. Revisión autorizada readonly de encabezados: ocho candidatos recientes reportaron SPF/DKIM/DMARC pass desde `mx.google.com`. No se mostraron ni guardaron datos personales, y no se alteró el buzón. Allowlist de banco aún placeholder y authserv-id sin configurar; conciliación automática sigue cerrada.

13. El usuario identificó el remitente bancario y los 10 encabezados recientes verificados con From exacto muestran SPF/DKIM/DMARC pass desde `mx.google.com`. Sin cuerpo/adjuntos, cambios al buzón o escritura en base. Allowlist/authserv aún no habilitados; pendiente validación sintética aislada antes de activar conciliación automática.

14. Authserv del buzón Gmail verificado: `mx.google.com`; validador del worker pasó 10/10 encabezados recientes sin duplicados. No cuerpos, adjuntos, escritura a correo ni bases de datos. Valor documentado, todavía no aplicado a configuración; el siguiente paso es allowlist y prueba sintética aislada.

15. Cierre de validación técnica local Fase 3: SMTP aceptó correo neutro, IMAP readonly OK y diez headers del remitente bancario verificados SPF/DKIM/DMARC y authserv. El flujo sintético completo de autorización/conciliación/persistencia pasa. Suite final 118/118 en 22.28 s, únicamente DB aislada y sin migraciones. Sin procesamiento de correo ni pago real. Queda pendiente separar el árbol de Git para commit/push; la configuración de credenciales y remitentes debe repetirse por cliente.

## Paquete de continuidad Fase 4

La instantánea de código está en `deliverables/FASE3_CONTINUIDAD_20261214.zip`. El paquete excluye `.env`, secretos, datos, respaldos y entornos virtuales; contiene un manifiesto y no es un parche diferencial. Usar código y documentación incluidos como contexto de continuidad. La rama local sigue mezclando cambios y no hay commit/push.

## Continuidad Git y siguiente fase (14-12-2026)

El trabajo pendiente que combina entregables de Fase 2 y Fase 3 se publicará mediante un único commit consolidado, autorizado por el usuario. Se conserva el handoff ZIP de Fase 3; secretos locales, respaldos, datos y paquetes históricos de validación quedan fuera del repositorio. Tras confirmar el push de la rama actual, el siguiente objetivo autorizado es iniciar Fase 4. No se ejecutaron pruebas ni operaciones de base de datos al preparar la publicación.

## 2026-12-29 UTC — Despliegue de validación

Siguiente paso tras desplegar c423bf0 en red privada: validar flujos web por rol y comprobantes con el cliente. Antes de producción definir HTTPS, copias externas, restauración y capacidad. QR dinámico aplazado.
