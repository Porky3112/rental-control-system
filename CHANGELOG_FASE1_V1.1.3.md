# Control de Alquileres — Fase 1.1.3

## Cambios
- Se limita el listado de pagos de propietarios a pagos asociados a contratos de sus propias propiedades.
- Se mantiene el listado global únicamente para Super Administrador y Administrador.
- Se agregan pruebas unitarias para el aislamiento del listado de pagos por rol.
- Se fija explícitamente el alcance de event loop de fixtures async de pytest para eliminar la advertencia de configuración.

## Instalación
Copiar el contenido de este ZIP sobre `C:\\rental-control-system` y elegir reemplazar los archivos existentes. No se incluyen `.env`, `.venv` ni `.git`.
