FROM node:24-bookworm-slim AS messaging
WORKDIR /opt/whatsapp
COPY whatsapp/package.json whatsapp/pnpm-lock.yaml ./
RUN npm install -g pnpm@11.25.0 && pnpm install --prod --frozen-lockfile --ignore-scripts

FROM python:3.12-slim-bookworm
COPY --from=messaging /usr/local/bin/node /usr/local/bin/node
COPY --from=messaging /opt/whatsapp/node_modules /app/whatsapp/node_modules
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
RUN pip install --no-cache-dir .
COPY . .
RUN mkdir -p storage/uploads storage/receipts
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
