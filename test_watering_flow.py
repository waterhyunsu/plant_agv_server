"""Run the published FastAPI application against a temporary SQLite database."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db
from app.main import app


class WateringFlowTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(db, "DB_PATH", str(Path(folder) / "test.db")))
        self.client = self.enterContext(TestClient(app))

    def post(self, path, **body):
        response = self.client.post("/api/" + path, json=body)
        response.raise_for_status()
        return response.json()

    def get(self, path):
        response = self.client.get("/api/" + path)
        response.raise_for_status()
        return response.json()

    def test_repeated_dry_report_does_not_duplicate_active_task(self):
        self.assertTrue(self.post("plants/1/moisture", moisture=20)["task_created"])
        self.assertFalse(self.post("plants/1/moisture", moisture=18)["task_created"])
        self.post("plants/1/moisture", moisture=60)
        self.assertFalse(self.post("plants/1/moisture", moisture=20)["task_created"])
        self.assertEqual(len(self.get("watering/tasks")), 1)

    def test_arrived_is_a_task_status_only(self):
        response = self.client.post("/api/agv/telemetry", json={"task_id": 1, "state": "ARRIVED"})
        self.assertEqual(response.status_code, 422)

    def test_stop_water_complete_and_return(self):
        task = self.post("plants/1/moisture", moisture=20)["task_id"]
        self.assertEqual(self.get("agv/command"), {"command": "GO", "task_id": task, "plant_id": 1})
        self.assertEqual(self.get("watering/command"), {"command": "WAIT"})
        self.post("agv/telemetry", task_id=task, state="STOP")
        self.assertEqual(self.get("watering/tasks")[0]["status"], "ARRIVED")
        water = self.get("watering/command")
        self.assertEqual((water["command"], water["task_id"]), ("WATER", task))
        self.post("watering/telemetry", task_id=task, state="WATERING")
        self.post("watering/telemetry", task_id=task, state="COMPLETED")
        retry = self.post("watering/telemetry", task_id=task, state="COMPLETED")
        self.assertEqual(retry["note"], "already completed")
        self.assertEqual(self.get("watering/tasks")[0]["status"], "COMPLETED")
        log = self.get("watering/log")
        self.assertEqual([(row["task_id"], row["result"]) for row in log], [(task, "SUCCESS")])
        self.assertEqual(self.get("agv/command"), {"command": "RETURN", "task_id": task})


if __name__ == "__main__":
    unittest.main()
