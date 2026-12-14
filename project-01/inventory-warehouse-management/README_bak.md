# Inventory & Warehouse Management System

A containerized inventory management application built with a vanilla HTML/CSS/JavaScript frontend, Django REST Framework API, PostgreSQL, and Nginx reverse proxy.

## Architecture

- **Frontend:** Static HTML, CSS and JavaScript served by Nginx.
- **Backend:** Django + Django REST Framework.
- **Database:** PostgreSQL.
- **Reverse proxy:** Nginx serves the frontend and routes `/api/` requests to Django.
- **CI-ready tests:** Pytest and pytest-django.

## Features

- JWT login and token refresh.
- Dashboard with product count, low-stock count, inventory value and recent stock movements.
- Product and category management.
- Stock-in and stock-out operations with quantity validation.
- Search and filtering for products.
- Movement history with timestamps and notes.
- Responsive interface for desktop and mobile.
- PostgreSQL persistence through a named Docker volume.

## Run on an EC2 instance

Prerequisites: Docker Engine and the Docker Compose plugin.

```bash
cp .env.example .env
nano .env
```

Change `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, and `DJANGO_SUPERUSER_PASSWORD` before exposing the application to the internet. For a tighter host check, set `DJANGO_ALLOWED_HOSTS` to your EC2 public IP or domain instead of `*`.

Start the stack:

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f
```

Open `http://YOUR_EC2_PUBLIC_IP/`.

The default admin user is created from `.env` on first startup. Change the example credentials before deployment.

## Useful commands

```bash
# View logs
docker compose logs -f backend

# Run tests
docker compose exec backend pytest

# Create another admin user
docker compose exec backend python manage.py createsuperuser

# Stop containers (database data is retained)
docker compose down

# Stop containers and delete database data
docker compose down -v
```

## API overview

All API endpoints except obtaining/refreshing JWT tokens require authentication.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/token/` | Obtain access and refresh tokens |
| POST | `/api/auth/token/refresh/` | Refresh access token |
| GET | `/api/dashboard/` | Dashboard metrics and recent movements |
| GET, POST | `/api/categories/` | List/create categories |
| GET, POST | `/api/products/` | List/create products |
| GET, PUT, PATCH, DELETE | `/api/products/{id}/` | Manage a product |
| POST | `/api/products/{id}/stock/` | Record stock-in or stock-out |
| GET | `/api/movements/` | Stock movement history |

### Example product payload

```json
{
  "name": "Wireless Keyboard",
  "sku": "KB-WL-001",
  "category": 1,
  "description": "Wireless office keyboard",
  "unit_price": "29.99",
  "quantity": 25,
  "reorder_level": 5
}
```

### Example stock operation

```json
{
  "movement_type": "OUT",
  "quantity": 2,
  "notes": "Issued to office"
}
```

## Project structure

```text
.
├── backend/
│   ├── config/
│   ├── inventory/
│   ├── Dockerfile
│   ├── entrypoint.sh
│   └── requirements.txt
├── frontend/
│   ├── Dockerfile
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── nginx/
│   └── default.conf
├── .env.example
└── docker-compose.yml
```

## Production notes

This is a portfolio project and a learning deployment baseline. Before production use, add HTTPS/TLS, backups, monitoring, rate limiting, stronger operational secret management, and a formal deployment process. Do not use the example credentials in a public deployment.
