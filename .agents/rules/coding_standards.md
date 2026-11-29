---
trigger: always_on
---

# Workspace Rule: Coding Principles, Service Layer, and Testing Standards

This workspace rule provides persistent guidelines and best practices that all AI agents must follow when modifying the Coach Pearl codebase.

---

## 1. Core Architectural & Coding Principles

### Service Layer Pattern (Thin Views)
*   **Thin Views**: Django REST Framework (DRF) views must remain thin. Views should only handle request parsing, calling the appropriate service(s), and formatting the final HTTP response.
*   **Service Layer**: All core business logic, complex database queries, validation logic, and third-party integrations must reside in a `services/` directory inside each application (e.g., `apps/<app_name>/services/`).
    *   *Example:* Do not implement business actions directly in views. Instead, write modular service functions in `apps/<app_name>/services/<feature>.py` and call them from the view.

### Django & DRF Best Practices
*   **ORM Usage**: Always use Django’s ORM for database operations. Avoid raw SQL queries.
*   **Timezone Awareness**: Always use `django.utils.timezone.now()` instead of standard Python `datetime` to ensure timezone-aware datetimes.
*   **Serializers**: Use DRF `ModelSerializer` or `Serializer` for data validation, parsing, and serialization. Do not perform manual dictionary-based input validation in views or services unless absolutely necessary.
*   **HTTP Status Codes**: Use explicit and correct HTTP status codes from `rest_framework.status` (e.g., `HTTP_201_CREATED` for creation, `HTTP_400_BAD_REQUEST` for validation failures, `HTTP_200_OK` for standard retrieval).
*   **Authentication & Permissions**: Always protect endpoints with appropriate DRF permissions classes (e.g., `IsAuthenticated`) and utilize request context (`request.user`) securely.

### General Code Quality
*   **PEP 8 Compliance**: Follow PEP 8 guidelines for formatting. Use `snake_case` for variables and functions, and `PascalCase` for classes.
*   **Type Hinting**: Provide type hints for all function parameters and return values (e.g., `def handle_logout(request: Request) -> Response:`).
*   **DRY (Don't Repeat Yourself)**: Extract common logic into helper functions or base classes.
*   **Exception Handling**: Wrap database transactions or network-bound operations in try-except blocks. Return informative JSON errors with proper DRF validation error structures.

---

## 2. Testing Guidelines

*   **When to Write Tests**: Write comprehensive test cases whenever creating new models, services, or endpoints, or when specifically requested.
*   **Structure**: Keep tests inside the `tests/` directory of the corresponding app.
*   **Test Cases**:
    *   **Unit Tests**: Test individual services or models in isolation.
    *   **Integration Tests**: Test API endpoints using DRF's `APITestCase`.
    *   **Scenarios**: Test success paths (happy paths) and boundary/unhappy paths (invalid payloads, unauthorized access, expired tokens/OTPs).
*   **Mocking**: Mock external dependencies (e.g., mail dispatchers, external HTTP clients) using `unittest.mock` to ensure tests run fast and deterministically.

---

## 3. Documentation Guidelines

*   **API Registry**: When creating or changing endpoints, always register/update them in [docs/ENDPOINT_LIST.md](file:///home/mahmud/Projects/coach_pearl/docs/ENDPOINT_LIST.md).
*   **Endpoint Details**: Create or update the corresponding Markdown documentation in `docs/endpoints/<app_name>.md` detailing:
    *   HTTP method and URL.
    *   Headers and authentication requirements.
    *   Request body structure (with examples).
    *   Response formats (success and failure payloads with HTTP status codes).
Maintain service layer, and update docs when API response changes or new API added
---

## 4. Verification Workflow

Before submitting a change:
1.  Run `python manage.py check` to verify configuration validity.
2.  If models were changed, run `python manage.py makemigrations` and `python manage.py migrate` to ensure database stability.
3.  Run `python manage.py test --no-input --parallel auto` to ensure all tests pass.