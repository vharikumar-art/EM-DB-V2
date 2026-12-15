import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from bson import ObjectId

from app.campaigns import scheduler, service
from app.campaign_engine import worker
from app.campaigns.model import CampaignStatus


CAMPAIGN_ID = "507f1f77bcf86cd799439011"


def test_scheduled_resume_advances_execution_generation(monkeypatch):
    campaign = {
        "_id": ObjectId(CAMPAIGN_ID),
        "employeeId": "employee-1",
        "status": CampaignStatus.PAUSED.value,
        "processingStartedAt": datetime.now(timezone.utc),
        "scheduledFor": datetime.now(timezone.utc),
        "executionGeneration": 1,
    }

    class FakeCampaigns:
        async def find_one(self, *_args, **_kwargs):
            return campaign

        async def find_one_and_update(self, _query, update, **_kwargs):
            campaign.update(update["$set"])
            for key, amount in update["$inc"].items():
                campaign[key] = campaign.get(key, 0) + amount
            for key in update["$unset"]:
                campaign.pop(key, None)
            return campaign

    monkeypatch.setattr(service, "_get_campaign_owned", AsyncMock(return_value=campaign))
    monkeypatch.setattr(service, "get_collection", lambda _name: FakeCampaigns())

    resumed, should_start_worker, is_scheduled_execution = asyncio.run(
        service.resume_campaign(CAMPAIGN_ID, "employee-1", False)
    )

    assert resumed["status"] == CampaignStatus.PROCESSING.value
    assert resumed["executionGeneration"] == 2
    assert should_start_worker is True
    assert is_scheduled_execution is True


def test_scheduler_does_not_finalize_an_older_execution(monkeypatch):
    class FakeCampaigns:
        updates = 0

        async def find_one(self, *_args, **_kwargs):
            return {
                "_id": ObjectId(CAMPAIGN_ID),
                "status": CampaignStatus.PROCESSING.value,
                "executionGeneration": 2,
            }

        async def update_one(self, *_args, **_kwargs):
            self.updates += 1

    campaigns = FakeCampaigns()
    monkeypatch.setattr(scheduler, "get_collection", lambda _name: campaigns)

    asyncio.run(
        scheduler.finalize_campaign_execution(
            CAMPAIGN_ID,
            True,
            execution_generation=1,
        )
    )

    assert campaigns.updates == 0


def test_resumed_scheduler_execution_retries_after_worker_lock_contention(monkeypatch):
    class FakeCampaigns:
        async def find_one(self, *_args, **_kwargs):
            return {
                "status": CampaignStatus.PROCESSING.value,
                "executionGeneration": 2,
            }

    execute = AsyncMock(side_effect=[(None, None), (True, None)])
    finalize = AsyncMock()
    monkeypatch.setattr(scheduler, "get_collection", lambda _name: FakeCampaigns())
    monkeypatch.setattr(scheduler, "execute_campaign", execute)
    monkeypatch.setattr(scheduler, "finalize_campaign_execution", finalize)
    monkeypatch.setattr(scheduler.asyncio, "sleep", AsyncMock())

    asyncio.run(
        scheduler._execute_and_finalize(
            CAMPAIGN_ID,
            "Campaign",
            execution_generation=2,
        )
    )

    assert execute.await_count == 2
    finalize.assert_awaited_once_with(CAMPAIGN_ID, True, None, 2)


def test_stale_running_campaign_is_dispatched_for_recovery(monkeypatch):
    campaign = {
        "_id": ObjectId(CAMPAIGN_ID),
        "campaignName": "Stuck campaign",
        "scheduledFor": None,
        "processingStartedAt": None,
    }

    class FakeCursor:
        def limit(self, value):
            assert value == 100
            return self

        def __aiter__(self):
            async def iterate():
                yield campaign

            return iterate()

    class FakeCampaigns:
        query = None

        def find(self, query, projection):
            self.query = query
            assert projection == {
                "_id": 1,
                "campaignName": 1,
                "scheduledFor": 1,
                "processingStartedAt": 1,
                "executionGeneration": 1,
            }
            return FakeCursor()

    campaigns = FakeCampaigns()
    run_campaign = AsyncMock(return_value=True)
    monkeypatch.setattr(scheduler, "get_collection", lambda _name: campaigns)
    monkeypatch.setattr(scheduler, "run_campaign", run_campaign)

    async def recover():
        dispatched = await scheduler.recover_stalled_campaigns()
        await asyncio.sleep(0)
        return dispatched

    assert asyncio.run(recover()) == 1
    assert campaigns.query["status"] == {
        "$in": [
            CampaignStatus.RUNNING.value,
            CampaignStatus.PROCESSING.value,
        ]
    }
    stale_before = next(
        term["workerLockAt"]["$lt"]
        for term in campaigns.query["$or"]
        if isinstance(term.get("workerLockAt"), dict)
        and "$lt" in term["workerLockAt"]
    )
    assert timedelta(minutes=29) < datetime.now(timezone.utc) - stale_before < timedelta(minutes=31)
    run_campaign.assert_awaited_once_with(CAMPAIGN_ID)


def test_stale_scheduled_campaign_uses_scheduler_finalizer(monkeypatch):
    campaign = {
        "_id": ObjectId(CAMPAIGN_ID),
        "campaignName": "Scheduled campaign",
        "scheduledFor": datetime.now(timezone.utc),
        "processingStartedAt": datetime.now(timezone.utc),
        "executionGeneration": 3,
    }

    class FakeCursor:
        def limit(self, _value):
            return self

        def __aiter__(self):
            async def iterate():
                yield campaign

            return iterate()

    class FakeCampaigns:
        def find(self, _query, _projection):
            return FakeCursor()

    finalize_wrapper = AsyncMock()
    run_campaign = AsyncMock()
    monkeypatch.setattr(scheduler, "get_collection", lambda _name: FakeCampaigns())
    monkeypatch.setattr(scheduler, "_execute_and_finalize", finalize_wrapper)
    monkeypatch.setattr(scheduler, "run_campaign", run_campaign)

    async def recover():
        dispatched = await scheduler.recover_stalled_campaigns()
        await asyncio.sleep(0)
        return dispatched

    assert asyncio.run(recover()) == 1
    finalize_wrapper.assert_awaited_once_with(
        CAMPAIGN_ID,
        "Scheduled campaign",
        3,
    )
    run_campaign.assert_not_awaited()


def test_scheduled_finalizer_accepts_recovered_running_campaign(monkeypatch):
    class FakeCampaigns:
        async def find_one(self, *_args, **_kwargs):
            return {
                "status": CampaignStatus.RUNNING.value,
                "executionGeneration": 3,
            }

    execute = AsyncMock(return_value=(True, None))
    finalize = AsyncMock()
    monkeypatch.setattr(scheduler, "get_collection", lambda _name: FakeCampaigns())
    monkeypatch.setattr(scheduler, "execute_campaign", execute)
    monkeypatch.setattr(scheduler, "finalize_campaign_execution", finalize)

    asyncio.run(
        scheduler._execute_and_finalize(
            CAMPAIGN_ID,
            "Scheduled campaign",
            execution_generation=3,
        )
    )

    execute.assert_awaited_once_with(CAMPAIGN_ID)
    finalize.assert_awaited_once_with(CAMPAIGN_ID, True, None, 3)


def test_run_campaign_passes_lease_token_and_releases_lock(monkeypatch):
    claim = AsyncMock(return_value=True)
    release = AsyncMock()
    run = AsyncMock()
    monkeypatch.setattr(worker.campaign_service, "claim_campaign_worker", claim)
    monkeypatch.setattr(worker.campaign_service, "release_campaign_worker", release)
    monkeypatch.setattr(worker, "_run", run)

    assert asyncio.run(worker.run_campaign(CAMPAIGN_ID)) is True

    worker_token = claim.await_args.args[1]
    run.assert_awaited_once_with(CAMPAIGN_ID, worker_token)
    release.assert_awaited_once_with(CAMPAIGN_ID, worker_token)


def test_worker_heartbeat_stops_after_losing_lease(monkeypatch):
    refresh = AsyncMock(side_effect=[True, False])
    monkeypatch.setattr(
        worker.campaign_service,
        "refresh_campaign_worker_lock",
        refresh,
    )
    monkeypatch.setattr(worker, "WORKER_HEARTBEAT_SECONDS", 0)

    asyncio.run(worker._maintain_worker_lease(CAMPAIGN_ID, "worker-token"))

    assert refresh.await_count == 2

