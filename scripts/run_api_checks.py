
import requests
from uuid import uuid4
from bson import ObjectId

BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 10

passed = 0
failed = 0


def test(name, response, expected):
    global passed, failed

    ok = response.status_code == expected

    if ok:
        passed += 1
        print(f"PASS - {name}: {response.status_code}")
    else:
        failed += 1
        print(f"FAIL - {name}: Expected {expected}, got {response.status_code}")
        print("Details:", response.text)

    return ok


def main():
    global passed, failed

    created_id = None

    unique_code = f"AUTO{uuid4().hex[:12].upper()}"

    formation = {
        "code": unique_code,
        "title": "Formation Automatique",
        "description": "Test CRUD automatique",
        "level": "Débutant",
        "duration": 12,
        "skills_taught": ["Python"],
        "prerequisites": [],
        "tags": ["test"]
    }

    updated_formation = {
        **formation,
        "title": "Formation Automatique Modifiée",
        "description": "Test de modification PUT",
        "duration": 15
    }

    print("\n========== CRUD API TESTS ==========\n")

    try:
        # 1. GET all formations
        r = requests.get(
            f"{BASE_URL}/formations",
            timeout=TIMEOUT
        )
        test("GET all formations", r, 200)

        # 2. POST new formation
        r = requests.post(
            f"{BASE_URL}/formations",
            json=formation,
            timeout=TIMEOUT
        )

        if test("POST new formation", r, 201):
            data = r.json()
            created_id = data.get("id")
            print("Created ID:", created_id)

        # Stop dependent tests if creation failed
        if not created_id:
            print("\nCreation failed. Dependent tests skipped.")

        else:
            # 3. GET formation by ID
            r = requests.get(
                f"{BASE_URL}/formations/{created_id}",
                timeout=TIMEOUT
            )
            test("GET formation by ID", r, 200)

            # 4. PUT update formation
            r = requests.put(
                f"{BASE_URL}/formations/{created_id}",
                json=updated_formation,
                timeout=TIMEOUT
            )

            if test("PUT update formation", r, 200):
                if r.json().get("title") == updated_formation["title"]:
                    passed += 1
                    print("PASS - Verify updated data")
                else:
                    failed += 1
                    print("FAIL - Verify updated data")

            # 5. POST duplicate code
            r = requests.post(
                f"{BASE_URL}/formations",
                json=formation,
                timeout=TIMEOUT
            )
            test("POST duplicate code", r, 409)

            # 6. GET invalid ID
            r = requests.get(
                f"{BASE_URL}/formations/invalid-id",
                timeout=TIMEOUT
            )
            test("GET invalid ID", r, 400)

            # 7. GET non-existing ID
            missing_id = str(ObjectId())

            r = requests.get(
                f"{BASE_URL}/formations/{missing_id}",
                timeout=TIMEOUT
            )
            test("GET non-existing ID", r, 404)

            # 8. DELETE formation
            r = requests.delete(
                f"{BASE_URL}/formations/{created_id}",
                timeout=TIMEOUT
            )

            deleted = test("DELETE formation", r, 204)

            # 9. Verify deletion
            if deleted:
                r = requests.get(
                    f"{BASE_URL}/formations/{created_id}",
                    timeout=TIMEOUT
                )
                test("GET deleted formation", r, 404)

    except requests.exceptions.ConnectionError:
        failed += 1
        print("\nFAIL - API server is not running.")

    except requests.exceptions.RequestException as e:
        failed += 1
        print("\nFAIL - Request error:", e)

    finally:
        # Cleanup if an earlier test failed before DELETE
        if created_id:
            try:
                requests.delete(
                    f"{BASE_URL}/formations/{created_id}",
                    timeout=TIMEOUT
                )
            except requests.exceptions.RequestException:
                pass

    print("\n========== TEST SUMMARY ==========")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Total:  {passed + failed}")

    if failed == 0:
        print("\nALL TESTS PASSED!")


if __name__ == "__main__":
    main()
