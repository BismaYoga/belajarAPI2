# Menggunakan base image Python resmi
FROM python:3.10-slim

# Menetapkan direktori kerja di dalam kontainer
WORKDIR /app

# Menyalin file requirements.txt ke direktori kerja
COPY requirements.txt .

# Menginstal uv di dalam kontainer
RUN pip install uv

# Menginstal dependensi menggunakan uv dan flag --system
RUN uv pip install -r requirements.txt --system

# Menyalin seluruh kode aplikasi dari direktori lokal ke dalam kontainer
COPY . .

# Mengekspos port 8000
EXPOSE 8000

# Menjalankan aplikasi menggunakan uvicorn saat kontainer dimulai
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]