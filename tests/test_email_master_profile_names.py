import asyncio
from bson import ObjectId

from app.email_master import service


class FakeCollection:
    def __init__(self, documents):
        self.documents = documents

    def find(self, query, projection=None):
        async def matching_documents():
            if "masterEmailId" in query:
                master_ids = query["masterEmailId"]["$in"]
                matches = [
                    doc for doc in self.documents
                    if doc.get("masterEmailId") in master_ids
                ]
            else:
                profile_ids = query["_id"]["$in"]
                matches = [
                    doc for doc in self.documents
                    if doc.get("_id") in profile_ids
                ]
            for doc in matches:
                yield doc

        return matching_documents()


class FakeUploaderCollection:
    def __init__(self, documents):
        self.documents = documents

    def find(self, query, projection=None):
        async def matching_documents():
            if "$or" in query:
                user_ids = query["$or"][0]["userId"]["$in"]
                employee_ids = query["$or"][1]["_id"]["$in"]
                matches = [
                    doc for doc in self.documents
                    if doc.get("userId") in user_ids or doc.get("_id") in employee_ids
                ]
            else:
                ids = query["_id"]["$in"]
                matches = [doc for doc in self.documents if doc.get("_id") in ids]
            for doc in matches:
                yield doc

        return matching_documents()


def test_enriches_email_master_rows_with_current_profile_names(monkeypatch):
    first_master_id = str(ObjectId())
    second_master_id = str(ObjectId())
    profile_id = ObjectId()
    deleted_profile_id = ObjectId()
    profile_email_docs = [
        {"masterEmailId": first_master_id, "profileId": str(profile_id)},
        {"masterEmailId": second_master_id, "profileId": str(deleted_profile_id)},
    ]
    profiles = [{"_id": profile_id, "profileName": "Active Profile"}]
    collections = {
        "profile_emails": FakeCollection(profile_email_docs),
        "profiles": FakeCollection(profiles),
    }
    monkeypatch.setattr(service, "get_collection", lambda name: collections[name])
    docs = [
        {"id": first_master_id, "inProfileEmails": False},
        {
            "id": second_master_id,
            "inProfileEmails": True,
            "profileNames": ["Previously Used Profile"],
        },
        {"id": str(ObjectId()), "inProfileEmails": True},
    ]

    result = asyncio.run(service._enrich_emails_with_profile_names(docs))

    assert result[0]["profileNames"] == ["Active Profile"]
    assert result[0]["inProfileEmails"] is True
    assert result[1]["profileNames"] == ["Previously Used Profile"]
    assert result[1]["inProfileEmails"] is False
    assert result[2]["profileNames"] == []
    assert result[2]["inProfileEmails"] is False


def test_appends_uploader_branch_to_display_name_without_duplicates(monkeypatch):
    user_id = ObjectId()
    employee_id = ObjectId()
    user_without_employee_id = ObjectId()
    collections = {
        "employees": FakeUploaderCollection([
            {
                "_id": employee_id,
                "userId": str(user_id),
                "branch": "Vellore",
            },
        ]),
        "users": FakeUploaderCollection([
            {
                "_id": user_id,
                "name": "Harikumar",
                "branch": "Other Branch",
            },
            {
                "_id": user_without_employee_id,
                "name": "Sowmiya",
                "branch": "Chennai",
            },
        ]),
    }

    def fake_get_collection(name):
        return collections[name]

    monkeypatch.setattr(service, "get_collection", fake_get_collection)
    docs = [
        {"uploadedBy": str(user_id), "uploadedByName": "Harikumar"},
        {"uploadedBy": str(user_id), "uploadedByName": "Harikumar,Vellore"},
        {"uploadedBy": str(user_without_employee_id)},
    ]

    result = asyncio.run(service._enrich_uploaded_by_names_with_branch(docs))

    assert [doc["uploadedByName"] for doc in result] == [
        "Harikumar,Vellore",
        "Harikumar,Vellore",
        "Sowmiya,Chennai",
    ]


def test_mark_used_in_profile_persists_profile_name(monkeypatch):
    class UpdatingCollection:
        async def update_many(self, query, update):
            self.query = query
            self.update = update

    collection = UpdatingCollection()
    monkeypatch.setattr(service, "get_collection", lambda _name: collection)
    master_id = str(ObjectId())

    asyncio.run(
        service.mark_used_in_profile(
            [master_id],
            profile_id="profile-1",
            employee_id="employee-1",
            profile_name="Campaign Profile",
        )
    )

    assert collection.query == {"_id": {"$in": [ObjectId(master_id)]}}
    assert collection.update["$addToSet"]["profileNames"] == "Campaign Profile"
    assert collection.update["$addToSet"]["usedInProfiles"]["profileId"] == "profile-1"


def test_stored_profile_name_remains_after_profile_email_is_cleared(monkeypatch):
    collections = {
        "profile_emails": FakeCollection([]),
        "profiles": FakeCollection([]),
    }
    monkeypatch.setattr(service, "get_collection", lambda name: collections[name])
    docs = [{
        "id": str(ObjectId()),
        "inProfileEmails": False,
        "profileNames": ["Completed Campaign"],
    }]

    result = asyncio.run(service._enrich_emails_with_profile_names(docs))

    assert result[0]["profileNames"] == ["Completed Campaign"]
    assert result[0]["inProfileEmails"] is False
