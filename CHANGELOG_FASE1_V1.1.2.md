# Control de Alquileres — Fase 1 v1.1.2

Entrega incremental. Copiar el contenido del ZIP sobre `C:\rental-control-system` y aceptar reemplazar los archivos existentes. No elimina archivos no incluidos.

## Archivos incluidos
- `app/main.py`
- `app/core/config.py`
- `app/core/security.py`
- `app/dependencies.py`
- `app/routers/auth.py`
- `app/routers/admin.py`
- `app/routers/payments.py`
- `app/services/scheduler.py`
- `app/services/imap_worker.py`
- `app/schemas.py`
- `tests/test_phase1_schemas.py`
- `scripts/windows-setup.ps1`
- `README.md`

## Cambios
- Alembic queda como único responsable de crear/evolucionar el esquema; FastAPI ya no ejecuta `create_all` al arrancar.
- El inicio comprueba conectividad PostgreSQL y crea el superadministrador inicial solo si no existe, después de aplicar migraciones.
- JWT usa ID de usuario; el rol y estado activo se consultan desde PostgreSQL en cada solicitud.
- Se impide que un administrador cree administradores o superadministradores.
- Se valida que propiedades se asignen a propietarios activos y contratos a inquilinos activos.
- Se limita la consulta de pagos de propietarios a sus propias propiedades y se excluye el cuerpo bruto de notificaciones.
- Se refuerzan validaciones de fechas, importes, zonas horarias, mora y datos de usuario.
- El scheduler IMAP no se inicia si no hay configuración completa.
- Se endurecen secretos requeridos en entorno de producción y se corrige el acceso a SecretStr en IMAP.
- Se actualizan instrucciones Windows para Python 3.13 y el flujo Alembic.
- Se agregan pruebas de validación de esquemas.

## Validación realizada en entorno de preparación
- Compilación/AST Python: correcta.
- `python -m pytest -q tests/test_phase1_schemas.py`: 4 aprobadas.
- No se ejecutaron pruebas de integración PostgreSQL ni suite completa: requieren el entorno local y dependencias completas.
