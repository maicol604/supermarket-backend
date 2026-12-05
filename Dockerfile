FROM python:3.11-slim

WORKDIR /app

# Copiar dependencias e instalarlas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Instalar Chromium y todas las dependencias del sistema que necesita Playwright
RUN playwright install --with-deps chromium

# Copiar el código fuente
COPY . .

# Puerto por defecto de la API
EXPOSE 8000

# Comando por defecto: levantar la API
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
