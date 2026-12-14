inventory & Warehouse Management System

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


## CI/CD Pipeline

GitHub Actions is used to automate the Continuous Integration and Continuous Deployment (CI/CD) process through YAML-based workflows.

### Continuous Integration (CI)

Whenever code changes are pushed to the repository or a pull request is created, the CI workflow automates the validation process.

- Checks out the latest source code from GitHub.
- Sets up the required environment.
- Starts the application services using Docker Compose.
- Runs automated backend tests using Pytest.
- Builds Docker images to validate the application containers.

### Continuous Deployment (CD)

After the required CI checks pass, the deployment workflow automates the application deployment to AWS EC2.

- Connects securely to the EC2 instance using SSH.
- Retrieves the latest project code.
- Deploys the updated application using Docker Compose.
- Rebuilds and starts the required containers.
- Makes the updated application available through the Nginx reverse proxy.

### CI/CD Workflow

`Code Push / Pull Request` → `GitHub Actions` → `Automated Tests` → `Docker Image Build` → `AWS EC2 Deployment` → `Application Running`

### DevOps Practices

- Workflow automation using GitHub Actions.
- Containerization using Docker.
- Multi-container orchestration using Docker Compose.
- Automated application testing.
- Secure deployment using SSH and GitHub Secrets.
- Cloud deployment on AWS EC2.

Project Structure
'''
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
'''
Container Orchestration

All four services are defined and managed using Docker Compose. Each service has its own container and responsibilities, while the services communicate through the Docker network.

The PostgreSQL database uses a named Docker volume to retain application data across container restarts and recreation.
