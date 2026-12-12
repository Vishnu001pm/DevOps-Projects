
#!/bin/sh
set -e

echo "Waiting for database..."

until python -c "import os, psycopg; psycopg.connect(dbname=os.environ['POSTGRES_DB'], user=os.environ['POSTGRES_USER'], password=os.environ['POSTGRES_PASSWORD'], host=os.getenv('POSTGRES_HOST', 'db'), port=os.getenv('POSTGRES_PORT', '5432')).close()" 2>/dev/null
do
	    sleep 2
    done

    echo "Database is ready."

    python manage.py migrate --noinput

    exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3

