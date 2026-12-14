#!/bin/sh
set -e

echo "Waiting for database..."

until python -c "import os, psycopg; psycopg.connect(dbname=os.environ['DB_NAME'], user=os.environ['DB_USER'], password=os.environ['DB_PASSWORD'], host=os.environ.get('DB_HOST', 'db'), port=os.environ.get('DB_PORT', '5432')).close()"
do
    echo "Database not ready, retrying..."
    sleep 2
done

echo "Database is ready."

python manage.py migrate --noinput

exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --access-logfile -
