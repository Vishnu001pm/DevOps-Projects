nventory & Warehouse Management System

A containerized Inventory & Warehouse Management System designed to manage products, categories, stock quantities, and warehouse operations.

The application uses a four-container architecture built with Docker Compose, separating the frontend, backend, database, and reverse proxy into independent services.

The application consists of four Docker services:

## Architecture

The application consists of four Docker services:

### 1. Frontend
- Technology: HTML, CSS, JavaScript
- Responsibility: Provides the user interface and communicates with the backend API.

### 2. Backend
- Technology: Python, Django REST Framework
- Responsibility: Handles application logic, authentication, API requests, and inventory operations.

### 3. Database
- Technology: PostgreSQL
- Responsibility: Stores application data, including products, categories, and stock movements.

### 4. Reverse Proxy
- Technology: Nginx
- Responsibility: Serves the frontend and routes API requests to the backend.


How the Architecture Works

* Users access the application through the Nginx reverse proxy.
* Nginx serves the frontend interface.
* Frontend JavaScript sends API requests through Nginx.
* Nginx forwards /api/ requests to the Django REST Framework backend.
* The backend processes requests and communicates with PostgreSQL.
* PostgreSQL stores and retrieves the application’s data.

Architecture Diagram

Technologies & Tools

* Docker
* Docker Compose
* Git
* GitHub
* GitHub Actions
* AWS EC2
* Nginx
* PostgreSQL
* Python
* Django REST Framework
* Pytest
* HTML5
* CSS3
* JavaScript

Project Structure

inventory-warehouse-management/
├── backend/
│   ├── config/
│   ├── inventory/
│   │   ├── migrations/
│   │   └── tests/
│   ├── Dockerfile
│   ├── entrypoint.sh
│   ├── manage.py
│   ├── pytest.ini
│   └── requirements.txt
│
├── frontend/
│   ├── Dockerfile
│   ├── app.js
│   ├── index.html
│   └── styles.css
│
├── nginx/
│   └── default.conf
│
├── docker-compose.yml
└── README.md

Container Orchestration

All four services are defined and managed using Docker Compose. Each service has its own container and responsibilities, while the services communicate through the Docker network.

The PostgreSQL database uses a named Docker volume to retain application data across container restarts and recreation.
