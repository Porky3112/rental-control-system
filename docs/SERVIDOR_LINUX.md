# Control de Alquileres · Ficha de servidor Linux

Para cotizar el uso diario de una empresa, recomendamos un VPS Linux de 4 vCPU, 8 GB de RAM y 120 GB SSD ampliables. La aplicación, los documentos y PostgreSQL compartirían el servidor.

| Uso | CPU | RAM | Disco SSD |
| --- | --- | --- | --- |
| Demostración con datos de prueba | 2 vCPU | 4 GB | 50 GB |
| Operación inicial | 4 vCPU | 8 GB | 120 GB |

Son estimaciones iniciales, sin prueba de carga. Ajustar según usuarios simultáneos y volumen de documentos. Como referencia, 500 pagos mensuales con un adjunto medio de 2 MB consumen unos 12 GB al año solo en comprobantes.

## Qué solicitar al proveedor

- Ubuntu Server 24.04 LTS de 64 bits x86, acceso SSH con sudo y almacenamiento persistente ampliable.
- Para acceso por internet, IP pública estable, dominio o subdominio, certificado HTTPS con renovación y acceso web por 443. Reservar 80 para redirección o emisión del certificado.
- Copia diaria fuera del servidor de PostgreSQL y documentos, con retención propuesta de 30 días y restauración de prueba. Incluir la sesión privada de WhatsApp y custodiar aparte la configuración.
- Salida a internet para WhatsApp y los servicios del correo contratado si se utilizan. Confirmar con el proveedor que permite SMTP e IMAP.
- Supervisión de disco, memoria, disponibilidad y copias. Mantener PostgreSQL y el puerto de la aplicación fuera del acceso público.

## Preparación técnica de una instalación nueva

1. En Ubuntu, disponer de Node.js 24 con npm en la ruta del sistema. Colocar el proyecto limpio en /opt/control-alquileres, accesible al servicio y escribible por la cuenta de instalación. Excluir entornos virtuales, node_modules y datos de Windows.
2. Ejecutar bash deploy/ubuntu-install.sh como usuario con sudo. Prepara Python 3.12, dependencias de WhatsApp mediante pnpm 11, PostgreSQL, Nginx y la unidad systemd. El script deja la aplicación sin activar. Docker es opcional. El compose del repositorio es de desarrollo.
3. Preparar PostgreSQL 16 con usuario dedicado y base propia, por ejemplo alquileres_prod. Configurar .env privado con ENVIRONMENT=production, DATABASE_URL para asyncpg, SECRET_KEY, BOOTSTRAP_ADMIN_EMAIL, BOOTSTRAP_ADMIN_PASSWORD y PUBLIC_BASE_URL con HTTPS. Nunca usar los valores de ejemplo. Verificar permisos de lectura de código y escritura en storage para alquileres.
4. Con respaldo verificado, destino confirmado y autorización de despliegue, aplicar las migraciones con .venv/bin/alembic upgrade head desde la raíz con el entorno de producción cargado. Activar con sudo systemctl enable --now control-alquileres. Mantener un proceso para evitar duplicar tareas programadas.
5. Comprobar /health localmente. Adaptar deploy/nginx.conf al dominio, completar TLS y redirección, habilitar el sitio, validar con nginx -t y recargar Nginx. Probar acceso, adjuntos, descarga de recibos y canales autorizados antes de abrir el servicio a usuarios.

El tamaño recomendado no implica una garantía de capacidad. Falta la puesta en marcha y la validación integral en el servidor elegido.
