# rental-analytics-warehouse## Local setup

### 1. Source database (Pagila in Docker)
```powershell
git clone -c core.autocrlf=false https://github.com/devrimgunduz/pagila.git
cd pagila
git checkout 6ea53f8
```
In `docker-compose.yml`, change the pagila port mapping from `5432:5432` to `5433:5432`, then:
```powershell
docker compose up -d --build pagila
```
The first start loads the data and takes a few minutes.

### 2. Python environment (Python 3.11)
```powershell
py -3.11 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
Copy `.env.example` to `.env` and fill in the password from Pagila's `docker-compose.yml`.

### 3. Check the connection
```powershell
python scripts/check_source.py
```
Expected: customer 999, film 1,000, rental 51,805, payment 51,061, inventory 4,581.