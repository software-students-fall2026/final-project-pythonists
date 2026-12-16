# Albert Planner

![web-app CI/CD](https://github.com/software-students-fall2026/final-project-pythonists/actions/workflows/web-app.yml/badge.svg)
![engine CI/CD](https://github.com/software-students-fall2026/final-project-pythonists/actions/workflows/engine.yml/badge.svg)
![ingest CI/CD](https://github.com/software-students-fall2026/final-project-pythonists/actions/workflows/ingest.yml/badge.svg)

## What it does

Registering for classes in NYU Albert means adding many courses to a basket without knowing which of them fit together, which sections may fill before your enrollment time, or which of them count toward your major.

Albert Planner lets you:

- build a basket of courses, marking each as must-take or optional
- set preferences: earliest class time, maximum days on campus, fewer gaps between classes
- generate every conflict-free schedule from the basket, including required recitations and labs
- view schedules on a weekly calendar, with open seats and a fill-risk level (low, medium, high) for each section
- open any section to see alternative sections that still fit if it fills
- pick a major (Computer Science BA or Interactive Media Arts BFA) and see which requirements a schedule satisfies

It is a planning tool only. It does not connect to Albert, does not enroll you in anything, and does not replace an official degree audit.

**Live app:** http://68.183.52.223/

## Architecture

| Subsystem | Folder | Role | Container image |
|---|---|---|---|
| Web app | `web-app/` | Flask UI: search, basket, schedule calendar, requirement checklist, section alternatives | [Docker Hub](https://hub.docker.com/r/jl15113/albert-planner-web-app) |
| Engine | `engine/` | Flask JSON API: schedule generation (`POST /schedules`), requirement audit (`POST /audit`), health check (`GET /health`) | [Docker Hub](https://hub.docker.com/r/jl15113/albert-planner-engine) |
| Ingest | `ingest/` | Background service: validates the course, section, and requirement data in `db/seed/` and loads it into MongoDB on startup and every hour | [Docker Hub](https://hub.docker.com/r/jl15113/albert-planner-ingest) |
| Database | — | MongoDB: courses, sections, degree requirements, baskets | official `mongo:7` image |

The web app calls the engine over HTTP at `ENGINE_URL`. The engine and web app read data from MongoDB, which ingest keeps loaded from the seed files.

## Team

- [Ray Yang](https://github.com/rayyang262)
- [Jolie](https://github.com/jl15113)
- [Layan](https://github.com/layan-al)
- [Ryan Lin](https://github.com/ryanwlin)

## Running locally

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (includes Docker Compose), open and running
- Git

Python 3.15 and [pipenv](https://pipenv.pypa.io/) are only needed to run the tests outside Docker.

### 1. Clone the repository

```bash
git clone https://github.com/software-students-fall2026/final-project-pythonists.git
cd final-project-pythonists
```

### 2. Create the `.env` file

```bash
cp env.example .env
```

Open `.env` and set each value:

| Variable | Used by | What to set |
|---|---|---|
| `MONGO_URI` | web-app, engine, ingest | `mongodb://mongo:27017` when running with Docker Compose |
| `MONGO_DB` | web-app, engine, ingest | `albert_planner` |
| `ENGINE_URL` | web-app | `http://engine:5001` when running with Docker Compose |
| `SECRET_KEY` | web-app | Any long random string. Generate one with `python3 -c "import secrets; print(secrets.token_hex(32))"` |
| `DOCKERHUB_USERNAME` | deployment only | Your Docker Hub username; not needed to run locally |

### 3. Start all services

```bash
docker compose up -d --build
```

This starts MongoDB, the engine on port 5001, the web app on port 5050, and ingest. The first build takes a few minutes.

### 4. Starter data

No manual import is needed. On startup, ingest validates the files in `db/seed/` (`courses.json`, `sections.json`, and the program files in `requirements/`) and loads them into MongoDB. Confirm it worked:

```bash
docker compose logs ingest
```

Expected:

```
courses: 3 documents saved
sections: 6 documents saved
requirements: 2 documents saved
```

If any record is invalid, ingest writes nothing and logs every problem instead. After editing the seed files, reload them with `docker compose up -d --build ingest`.

### 5. Open the app

- Web app: http://localhost:5050
- Engine health check: http://localhost:5001/health should return `{"status": "ok"}`

Stop everything with `docker compose down`.

## Running tests

Each subsystem has its own tests, run the same way CI runs them:

```bash
cd web-app
pipenv install --dev
pipenv run python -m pytest --cov=. --cov-report=term-missing --cov-fail-under=80
```

```bash
cd engine
pipenv install --dev
pipenv run python -m pytest --cov=. --cov-report=term-missing --cov-fail-under=80
```

```bash
cd ingest
pipenv install --dev
pipenv run python -m pytest --cov=. --cov-report=term-missing --cov-fail-under=80
```

Each fails if coverage drops below 80%.

## Configuration files not in version control

`.env` is not committed. `env.example` in the repository root lists every variable with dummy values. Copy it to `.env` and fill in the values as described in step 2. The real values have been provided to the course admins.

## Deployment

Each subsystem has its own GitHub Actions workflow (`.github/workflows/web-app.yml`, `.github/workflows/engine.yml`, `.github/workflows/ingest.yml`). On every push or pull request to `main`, the workflow installs dependencies and runs the tests with the 80% coverage requirement. On pushes to `main`, it also builds the subsystem's Docker image, pushes it to Docker Hub, and deploys it to the team's Digital Ocean droplet over SSH with `docker compose -f docker-compose.prod.yml`.

The workflows require these GitHub repository secrets: `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`, `DROPLET_HOST`, `DROPLET_USER`, and `DROPLET_SSH_KEY`. On the droplet, the stack runs from `~/albert-planner` with the same `.env` variables listed above. The seed data is built into the ingest image, so deploying ingest also loads the data on the droplet.