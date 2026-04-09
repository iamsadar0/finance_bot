import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "http://127.0.0.1:8010"


def request(method: str, path: str, data: dict | None = None, expected_status: int = 200):
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=body,
        headers=headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(req) as response:
            status = response.status
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        status = error.code
        raw = error.read().decode("utf-8")

    if status != expected_status:
        raise AssertionError(
            f"{method} {path} returned {status}, expected {expected_status}. Body: {raw}"
        )

    if not raw:
        return None
    return json.loads(raw)


def wait_until_ready(timeout_seconds: int = 15):
    start = time.time()
    while time.time() - start < timeout_seconds:
        try:
            payload = request("GET", "/", expected_status=200)
            if payload["message"] == "API клининговых объектов запущен":
                return
        except Exception:
            time.sleep(0.2)
    raise TimeoutError("API did not start in time")


def main():
    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / "smoke_test.db"
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"

        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8010"],
            cwd=PROJECT_ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        try:
            wait_until_ready()

            root = request("GET", "/")
            assert root["message"] == "API клининговых объектов запущен"

            users = request("GET", "/users/")
            assert len(users) == 4

            projects = request("GET", "/projects")
            assert len(projects) == 2

            brigadier_projects = request("GET", "/projects?user_id=2")
            assert len(brigadier_projects) == 2

            worker_projects_error = request("GET", "/projects?user_id=3", expected_status=403)
            assert worker_projects_error["detail"] == "Сотрудник может просматривать только свои задачи"

            worker_tasks = request("GET", "/tasks?user_id=3")
            assert len(worker_tasks) == 2
            assert len(worker_tasks[0]["photos"]) >= 1

            openapi = request("GET", "/openapi.json")
            assert "business_center" in openapi["paths"]["/projects/"]["post"]["requestBody"]["content"]["application/json"]["examples"]
            assert "wash_windows" in openapi["paths"]["/tasks/"]["post"]["requestBody"]["content"]["application/json"]["examples"]
            assert "before_photo" in openapi["paths"]["/photos/upload"]["post"]["requestBody"]["content"]["application/json"]["examples"]
            assert "window_cleaning" in openapi["paths"]["/reports/"]["post"]["requestBody"]["content"]["application/json"]["examples"]

            reports = request("GET", "/reports")
            assert len(reports) == 2

            reports_by_project = request("GET", "/reports/project/1")
            assert len(reports_by_project) == 1
            assert reports_by_project[0]["task_status"] == "in_progress"

            reports_by_worker = request("GET", "/reports/worker/3")
            assert len(reports_by_worker) == 2

            created_user = request(
                "POST",
                "/users/",
                {"name": "Временный сотрудник", "role": "worker"},
                expected_status=201,
            )
            user_id = created_user["id"]

            created_project = request(
                "POST",
                "/projects",
                {
                    "name": "Тестовый объект",
                    "address": "Тестовый адрес 1",
                    "status": "active",
                    "brigadier_id": 2,
                },
                expected_status=201,
            )
            project_id = created_project["id"]

            fetched_project = request("GET", f"/projects/{project_id}?user_id=2")
            assert fetched_project["id"] == project_id

            updated_project = request(
                "PUT",
                f"/projects/{project_id}",
                {
                    "name": "Тестовый объект обновлен",
                    "address": "Тестовый адрес 2",
                    "status": "in_progress",
                    "brigadier_id": 2,
                },
            )
            assert updated_project["name"] == "Тестовый объект обновлен"

            created_task = request(
                "POST",
                "/tasks",
                {
                    "project_id": project_id,
                    "title": "Тестовая работа",
                    "description": "Работа создана во время smoke test",
                    "status": "active",
                    "worker_id": user_id,
                },
                expected_status=201,
            )
            task_id = created_task["id"]

            fetched_task = request("GET", f"/tasks/{task_id}?user_id={user_id}")
            assert fetched_task["id"] == task_id
            assert fetched_task["photos"] == []

            created_photo = request(
                "POST",
                "/photos/upload",
                {
                    "task_id": task_id,
                    "url": "https://example.com/photos/smoke-task-before.jpg",
                    "type": "before",
                },
                expected_status=201,
            )
            photo_id = created_photo["id"]
            assert created_photo["task_id"] == task_id
            assert created_photo["type"] == "before"

            updated_task = request(
                "PATCH",
                f"/tasks/{task_id}",
                {
                    "description": "Работа обновлена",
                    "status": "completed",
                },
            )
            assert updated_task["status"] == "completed"
            assert any(item["id"] == photo_id for item in updated_task["photos"])

            created_report = request(
                "POST",
                "/reports",
                {
                    "project_id": project_id,
                    "task_id": task_id,
                    "worker_id": user_id,
                    "comment": "Задача завершена, все зоны убраны",
                },
                expected_status=201,
            )
            report_id = created_report["id"]
            assert created_report["task_status"] == "completed"
            assert created_report["comment"] == "Задача завершена, все зоны убраны"

            project_reports_after_create = request("GET", f"/reports/project/{project_id}")
            assert any(item["id"] == report_id for item in project_reports_after_create)

            worker_reports_after_create = request("GET", f"/reports/worker/{user_id}")
            assert any(item["id"] == report_id for item in worker_reports_after_create)

            updated_user = request(
                "PUT",
                f"/users/{user_id}",
                {
                    "name": "Временный менеджер",
                    "role": "manager",
                },
            )
            assert updated_user["role"] == "manager"

            task_after_role_change = request("GET", f"/tasks/{task_id}?user_id=1")
            assert task_after_role_change["worker_id"] is None

            second_worker = request(
                "POST",
                "/users/",
                {"name": "Удалить меня", "role": "worker"},
                expected_status=201,
            )
            second_worker_id = second_worker["id"]

            second_task = request(
                "POST",
                "/tasks/",
                {
                    "project_id": project_id,
                    "title": "Временная работа",
                    "description": "Временное назначение",
                    "status": "active",
                    "worker_id": second_worker_id,
                },
                expected_status=201,
            )
            second_task_id = second_task["id"]

            request("DELETE", f"/users/{second_worker_id}", expected_status=204)
            second_task_after_user_delete = request("GET", f"/tasks/{second_task_id}?user_id=1")
            assert second_task_after_user_delete["worker_id"] is None

            request("DELETE", f"/tasks/{second_task_id}", expected_status=204)
            request("DELETE", f"/tasks/{task_id}", expected_status=204)
            request("DELETE", f"/projects/{project_id}", expected_status=204)
            request("DELETE", f"/users/{user_id}", expected_status=204)

            print("Smoke test passed")
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


if __name__ == "__main__":
    main()
