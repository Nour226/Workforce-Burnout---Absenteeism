### Starting Apache Airflow

The Airflow environment is containerized using Docker Compose.

**Prerequisites:**

- Docker Desktop installed and running.
    
- Docker Compose available.
    
- Python installed (for generating the Fernet key).
    
- A local Airflow `.env` configuration file.
    

**Step 1 — Navigate to the Airflow directory**

From the project root:

```
cd workshop2/airflow
```

**Step 2 — Configure environment variables**

Create your local `.env` file from the provided example:

```
copy .env.example .env
```

Generate your own Fernet encryption key:

```
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Replace the placeholder `FERNET_KEY` value in `.env` with the generated key.

Keep this key unchanged between restarts of the same Airflow environment.

**Step 3 — Initialize the Airflow environment**

```
docker compose up airflow-init
```

This initializes the Airflow metadata database and performs the initial environment setup.

**Step 4 — Start Airflow services**

```
docker compose up -d
```

This starts the services defined in `docker-compose.yaml`.

**Step 5 — Access the Airflow web interface**

Open your browser and navigate to:

[http://localhost:8080](http://localhost:8080)

Log in using the administrator credentials configured in the Docker Compose environment.

**Step 6 — Run the HR pipeline**

1. Locate the DAG named `hr_absenteeism_pipeline`.
    
2. Unpause the DAG if necessary.
    
3. Trigger the DAG manually.
    
4. Open the DAG's Graph view to monitor task execution.
    
5. Check individual task logs to inspect execution details.
    

The DAG coordinates staging verification, the three batch-loading procedures, and the final execution audit.

**Stopping Airflow**

To stop the containers while preserving the metadata database:

```
docker compose down
```

To stop the containers and remove their volumes, including the local Airflow metadata database:

```
docker compose down --volumes
```

**Warning:** Removing volumes resets the local Airflow metadata environment. Do not use this command unless you intentionally want to reset it.