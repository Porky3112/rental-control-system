# Instrucciones permanentes del proyecto

Antes de trabajar, lee este archivo y `docs/PROJECT_CONTEXT.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, `docs/CHANGELOG.md` y `docs/OPERATIONS.md`. Después contrasta la documentación con el código y el estado real de Git; la documentación no sustituye la inspección del repositorio.

## Forma de trabajo

- Trabaja en `C:\rental-control-system`; no crees una segunda copia del proyecto.
- Avanza por bloques completos: inspección, plan breve, implementación, verificación e informe. No solicites intervención manual para tareas técnicas que puedas resolver con las herramientas disponibles.
- Toda funcionalidad nueva debe funcionar de extremo a extremo en Backend y Frontend, con persistencia y control por rol donde corresponda. No se considera terminada porque exista solo un endpoint, una pantalla o una prueba con mocks.
- Antes de modificar un archivo existente, inspecciona sus cambios locales y crea un respaldo seguro cuando proceda. Conserva todos los respaldos y datos históricos.
- No afirmes que una fase está completa sin contrastar sus criterios de aceptación y evidencias de pruebas y experiencia web.
- No ejecutes pruebas, migraciones ni comandos que puedan conectarse a una base de datos sin verificar previamente su destino.
- Al terminar cada fase o bloque aceptado, actualiza `docs/CHANGELOG.md`, `docs/PROJECT_CONTEXT.md` y `docs/ROADMAP.md`. Actualiza también `docs/ARCHITECTURE.md` u `docs/OPERATIONS.md` cuando cambien esos aspectos. Registra alcance, pruebas y su resultado exacto, archivos cambiados, versión/despliegue si aplica, decisiones, pendientes y siguiente objetivo.
- No guardes contraseñas, tokens, URLs con credenciales ni otros secretos en documentación o informes.

## Protección de datos y acciones

- La base original/local `alquileres` en el puerto 5432 está protegida: nunca la uses para pruebas ni ejecutes migraciones sobre ella.
- Las pruebas PostgreSQL autorizadas usan exclusivamente `127.0.0.1:55432/alquileres_test`, después de comprobar el contenedor y el volumen aislados. Si no puedes demostrar el destino, detente sin intentar conectarte.
- Usa `scripts/run_patch009_integration.ps1` para la suite protegida. Usa `scripts/migrate_phase2_test_db.ps1` solo cuando una migración en la base de pruebas sea necesaria y autorizada.
- No elimines datos, respaldos ni volúmenes Docker. No recrees ni alteres el contenedor original.
- El usuario ha solicitado mantener un commit y push por cada parche terminado, no acumular varios parches en un solo commit. Al cerrar un parche, revisa el diff y el estado Git; incluye solo los archivos de ese parche y excluye `.env`, datos, respaldos y artefactos ajenos. Si el árbol mezcla parches anteriores que no se pueden separar con seguridad o el destino remoto no coincide con la rama esperada, detente y aclara el bloqueo.
- No modifiques credenciales o secretos ni publiques/despliegues sin autorización expresa. La autorización de commit/push indicada arriba no autoriza despliegues ni otras operaciones sensibles.
- PATCH 009 y PATCH 010 constan aceptados con el alcance descrito en `docs/CHANGELOG.md`. El usuario autorizó iniciar Fase 3 el 14-12-2026; continúa desde el diagnóstico financiero registrado y confirma las decisiones de negocio abiertas antes de implementar asignación, mora o conciliación.

## Cierre de tarea

Informa con precisión qué cambió, qué se verificó, qué no se pudo verificar y qué queda pendiente. Informa el estado de Git y del despliegue cuando sea relevante. No presentes la base de pruebas como datos reales ni incluyas sus credenciales.
