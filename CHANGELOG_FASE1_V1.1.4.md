# Control de Alquileres — Fase 1.1.4

## Corrección de autenticación en Swagger

- Se conserva `POST /api/auth/login` para la interfaz web, con JSON (`email`, `password`).
- Se incorpora `POST /api/auth/token` para el flujo OAuth2 de Swagger, con formulario (`username`, `password`).
- Ambos endpoints reutilizan la misma validación de usuario activo, correo normalizado y contraseña.
- Ambos endpoints generan el mismo tipo de JWT con el ID del usuario como `sub`.
- `OAuth2PasswordBearer` ahora declara `/api/auth/token` como `tokenUrl`.
- Se agregan pruebas para los dos formatos, credenciales incorrectas y configuración OpenAPI.

No se modifican usuarios, contraseñas almacenadas, tablas ni migraciones.
