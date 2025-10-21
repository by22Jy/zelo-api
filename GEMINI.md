# Project Overview

This project is a FastAPI-based API for a salon management system. It provides endpoints for managing appointments, customers, professionals, services, and salons.

**Key Technologies:**

*   **FastAPI:** A modern, fast (high-performance) web framework for building APIs with Python 3.7+ based on standard Python type hints.
*   **SQLAlchemy:** The Python SQL toolkit and Object Relational Mapper that gives application developers the full power and flexibility of SQL.
*   **Alembic:** A lightweight database migration tool for usage with the SQLAlchemy Database Toolkit for Python.
*   **Pydantic:** Data validation and settings management using Python type annotations.
*   **Uvicorn:** A lightning-fast ASGI server implementation, using uvloop and httptools.

**Architecture:**

The project follows a tiered architecture, separating concerns into the following directories:

*   `app/api/v1/endpoints`: Contains the API endpoints for different resources.
*   `app/services`: Contains the business logic for each resource.
*   `app/models`: Contains the SQLAlchemy models for the database tables.
*   `app/schemas`: Contains the Pydantic schemas for data validation.

# Configuration

The application's configuration is managed in the `app/core/config.py` file using Pydantic's `BaseSettings`. It loads environment variables from a `.env` file in the project's root directory. An example of the required variables can be found in the `.env.example` file.

# Building and Running

**1. Install Dependencies:**

```bash
pip install -r requirements.txt
```

**2. Configure Environment:**

Create a `.env` file in the project's root directory and populate it with the necessary environment variables. You can use the `.env.example` file as a template.

**3. Run the Application:**

```bash
uvicorn app.main:app --reload
```

This will start the development server at `http://127.0.0.1:8000`.

**4. Database Migrations:**

The project uses Alembic for database migrations. The database URL is configured in the `alembic.ini` file, which reads it from the `env.py` file. To apply migrations, run the following command:

```bash
alembic upgrade head
```

# Development Conventions

*   **Code Style:** The project uses `ruff` for linting and code formatting.
*   **Testing:** The project uses `pytest` for testing.
*   **Database Migrations:** All database schema changes should be done through Alembic migrations.
*   **API Versioning:** The API is versioned, with the current version being v1.