# Albert Planner

![web-app CI/CD](https://github.com/software-students-fall2026/final-project-pythonists/actions/workflows/[WEB-APP-WORKFLOW-FILE].yml/badge.svg)
![engine CI/CD](https://github.com/software-students-fall2026/final-project-pythonists/actions/workflows/[ENGINE-WORKFLOW-FILE].yml/badge.svg)

## What it does

Registering for classes in NYU Albert means adding many courses to a basket without knowing which of them fit together, which sections may fill before your enrollment time, or which of them count toward your major.

Albert Planner takes a basket of courses and:

- generates every conflict-free schedule, including required recitations and labs
- shows open seats and a fill-risk level for each section
- suggests alternative sections that still fit if one fills
- checks which major requirements a schedule satisfies

It is a planning tool only. It does not connect to Albert or enroll you in anything, and it does not replace an official degree audit.

**Live app:** :

## Architecture

| Subsystem | Folder | Role | Container image |
|---|---|---|---|
| Web app | `web-app/` | Flask UI: search, basket, schedule calendar, requirement checklist | [DOCKER-HUB-LINK-WEB-APP] |
| Engine | `engine/` | JSON API: schedule generation and requirement audit | [DOCKER-HUB-LINK-ENGINE] |
| Database | — | MongoDB: courses, sections, requirements, baskets | official `mongo` image |

## Team

- [Ray Yang](https://github.com/rayyang262)
- [Jolie](https://github.com/jl15113)
- [Layan](https://github.com/layan-al)
- [Ryan](https://github.com/ryanwlin)

## Running locally

### Prerequisites

[DOCKER VERSION, PYTHON 3.15, PIPENV]

### 1. Configure environment variables

[COPY env.example TO .env; TABLE OF EACH VARIABLE AND WHAT TO SET]

### 2. Start all services

[DOCKER COMPOSE COMMAND]

### 3. Import starter data

[SEED IMPORT COMMAND]

### 4. Open the app

[LOCAL URL]

## Running tests

[PER-SUBSYSTEM TEST COMMANDS]

## Configuration files not in version control

`.env` is not committed. `env.example` in the repository root lists every variable with dummy values; copy it to `.env` and replace the values as described in step 1. The real values have been provided to the course admins.

## Deployment

[HOW CI/CD DEPLOYS TO DIGITAL OCEAN]