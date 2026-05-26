#!/usr/bin/env bash
# Build script for Render deployment
set -e

echo "=== Installing Python dependencies ==="
pip install -r backend/requirements.txt

echo "=== Installing Node dependencies and building React ==="
cd frontend
npm install
npm run build
cd ..

echo "=== Copying React index.html to Django templates ==="
mkdir -p backend/templates
cp backend/static/frontend/index.html backend/templates/index.html

echo "=== Collecting Django static files ==="
cd backend
python manage.py collectstatic --noinput

echo "=== Running database migrations ==="
python manage.py makemigrations --noinput
python manage.py migrate --noinput

echo "=== Creating demo user and loading sample data ==="
python manage.py create_demo

echo "=== Build complete ==="
