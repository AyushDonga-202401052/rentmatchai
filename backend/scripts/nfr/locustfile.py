"""Load test for the local backend (Locust).

Uses the two tenant accounts created by run_nfr_checks.py. Each simulated user logs in once and then
browses like a tenant: listing page, filters, details, profile, AI search, history, visit questions.

    locust -f scripts/nfr/locustfile.py --host http://127.0.0.1:8001 --headless -u 20 -r 2 -t 2m \
        --csv ../docs/testing/results/nfr/load-20 --html ../docs/testing/results/nfr/load-20.html
"""
import random

from locust import HttpUser, between, task

PASSWORD = "Nfr-Test-Pass-2026"
ACCOUNTS = ["ravi.kumar.pii@example.com", "sara.tenant@example.com"]
QUERIES = ["2 bhk near infocity under 20k", "furnished studio near da-iict", "3 bhk family flat in kudasan with parking",
           "pg near pdeu under 9000", "semi furnished flat in raysan"]


class Tenant(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        r = self.client.post("/api/v1/login", data={"username": random.choice(ACCOUNTS), "password": PASSWORD},
                             name="POST /login")
        self.headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        self.ids = [p["id"] for p in self.client.get("/api/v1/properties/?limit=100", name="GET /properties").json()]

    @task(5)
    def listing(self):
        self.client.get("/api/v1/properties/?limit=20", name="GET /properties")

    @task(3)
    def filtered(self):
        self.client.get("/api/v1/properties/", params={"city": "gandhi", "property_type": "apartment",
                                                       "budget_max": random.choice([15000, 20000, 30000])},
                        name="GET /properties (filters)")

    @task(3)
    def details(self):
        self.client.get(f"/api/v1/properties/{random.choice(self.ids)}", name="GET /properties/{id}")

    @task(2)
    def profile(self):
        self.client.get("/api/v1/profile/", headers=self.headers, name="GET /profile")

    @task(1)
    def ai_search(self):
        self.client.post("/api/v1/ai-search/query", json={"query": random.choice(QUERIES)}, headers=self.headers,
                         name="POST /ai-search/query")

    @task(1)
    def history(self):
        self.client.get("/api/v1/ai-search/history", headers=self.headers, name="GET /ai-search/history")

    @task(1)
    def visit_questions(self):
        self.client.post(f"/api/v1/properties/{random.choice(self.ids)}/visit-questions/generate",
                         name="POST /visit-questions/generate")
