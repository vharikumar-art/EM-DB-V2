import asyncio
from unittest.mock import AsyncMock, patch

from app.email_accounts.schema import EmailAccountCreate
from app.email_accounts import service


def test_email_account_create_accepts_employee_id_in_body():
    payload = EmailAccountCreate(
        email="admin@example.com",
        appPassword="secret",
        employeeId="emp_123",
    )

    assert payload.employeeId == "emp_123"


class FakeAccountCursor:
    def __init__(self, documents):
        self.documents = documents

    def sort(self, *_args):
        return self

    def __aiter__(self):
        async def iterate():
            for document in self.documents:
                yield document
        return iterate()


class FakeAccountCollection:
    def __init__(self):
        self.query = None

    def find(self, query):
        self.query = query
        return FakeAccountCursor([])


def test_list_accounts_filters_by_branch_employee_ids():
    collection = FakeAccountCollection()
    with (
        patch.object(service, "get_collection", return_value=collection),
        patch(
            "app.employees.service.get_employee_ids_for_branch",
            new_callable=AsyncMock,
            return_value={"employee-north", "unknown-north"},
        ),
    ):
        result = asyncio.run(
            service.list_accounts(
                employee_id=None,
                is_admin=True,
                branch="North",
            )
        )

    assert result == []
    assert collection.query == {
        "employeeId": {
            "$in": ["employee-north", "unknown-north"]
        }
    }
