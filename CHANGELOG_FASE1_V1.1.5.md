# Fase 1 v1.1.5 — Consultas seguras de propiedades y contratos

## Cambios
- Añade GET /api/properties y GET /api/properties/{property_id}.
- Añade GET /api/contracts y GET /api/contracts/{contract_id}.
- SUPER_ADMIN y ADMIN pueden consultar el conjunto global.
- OWNER solo consulta propiedades propias y contratos asociados a sus propiedades.
- TENANT solo consulta sus propios contratos; no puede listar propiedades.
- Las consultas individuales devuelven 404 cuando el recurso no está dentro del ámbito visible del usuario, evitando revelar registros ajenos.
- Limita los listados a 200 registros y ordena por ID ascendente.
- Añade pruebas unitarias de los constructores de consultas y sus restricciones por rol.

## Archivos incluidos
- app/routers/admin.py
- app/services/resource_access.py (nuevo)
- tests/test_phase1_resource_access.py (nuevo)

## Instalación
Copiar el contenido del ZIP sobre la carpeta existente C:\\rental-control-system y reemplazar los archivos coincidentes.
No borrar la carpeta del proyecto ni modificar .env, .venv o .git.
