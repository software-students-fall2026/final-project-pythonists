# Testing the requirement checker

The engine accepts a program ID and the distinct course codes for a proposed schedule. It checks that schedule against the major rules. The result describes the proposed courses only.

## Run the tests

From the repository root with Python 3.15 and Pipenv installed, run

```sh
cd engine
pipenv install --dev --deploy
pipenv run python -m pytest --cov=. --cov-report=term-missing --cov-fail-under=80
```

The tests use the seed files from the checkout and run without a database server.

## Try the API locally

Start a local MongoDB instance on port 27017. From the repository root, load the two program documents into a fresh test database using MongoDB Database Tools. Each JSON file contains one document for the `requirements` collection. The `courses` collection supplies credits, so credit totals require course records keyed by course code with an integer `credits` field. A missing record contributes zero credits.

```sh
export MONGO_URI=mongodb://127.0.0.1:27017
export MONGO_DB=albert_planner_demo
for file in db/seed/requirements/*.json
do
  mongoimport --uri "$MONGO_URI" --db "$MONGO_DB" --collection requirements --file "$file"
done
cd engine
pipenv run gunicorn -b 127.0.0.1:5001 'app:create_app()'
```

In another terminal, request a checklist with

```sh
curl -sS http://127.0.0.1:5001/audit -H 'Content-Type: application/json' \
  -d '{"program_id":"cs-ba-cas","course_codes":["CSCI-UA 202","MATH-UA 120"]}'
```

Operating Systems and Discrete Mathematics should both be met. Remove CSCI-UA 202 from the request and Operating Systems should change to unmet. See the [CS BA notes](../db/seed/requirements/cs-ba-cas.md) and [IMA BFA notes](../db/seed/requirements/ima-bfa-tisch.md) for assumptions. A double-count warning means a course matched separate requirements and needs review.
