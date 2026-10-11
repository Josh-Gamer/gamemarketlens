"""Owner notice HTTP over native sessions, RLS and the authenticated SQL family."""

import json
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.allowance_notifications import (
    AllowanceNoticeAcknowledgement,
    AllowanceNoticePage,
)
from game_market_intel.api.bff_allowance_notice_http import NOTICE_PATH
from tools.verification.native_identity_pg import snapshot_data


async def page(client, headers, cursor=None):
    response = await client.post(
        NOTICE_PATH + "/read", headers=headers, json=cursor or {}
    )
    assert response.status_code == 200, ("notice/read", response.status_code)
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers
    return AllowanceNoticePage.model_validate_json(json.dumps(response.json()["data"]))


async def own(admin, client, headers, owner, request_id):
    before = snapshot_data(admin)
    first = await page(client, headers)
    notice = next(item for item in first.items if item.notification_id == request_id)
    assert notice.acknowledged_at is None and first.unread_count > 0
    repeated = await page(client, headers)
    assert repeated.items == first.items and repeated.unread_count == first.unread_count
    cursor = {
        "before_created_at": notice.created_at.isoformat(),
        "before_notification_id": str(notice.notification_id),
    }
    earlier = await page(client, headers, cursor)
    assert earlier.items == tuple(
        item
        for item in first.items
        if (item.created_at, item.notification_id)
        < (notice.created_at, notice.notification_id)
    )
    assert snapshot_data(admin) == before

    results = []
    for _ in range(2):
        response = await client.post(
            NOTICE_PATH + "/acknowledge",
            headers=headers,
            json={"notification_id": str(request_id)},
        )
        assert response.status_code == 200, ("notice/ack", response.status_code)
        assert "set-cookie" not in response.headers
        results.append(
            AllowanceNoticeAcknowledgement.model_validate_json(
                json.dumps(response.json()["data"])
            )
        )
    assert results[0] == results[1] and results[0].notification_id == request_id
    after = await page(client, headers)
    assert after.unread_count == first.unread_count - 1
    updated = next(item for item in after.items if item.notification_id == request_id)
    assert updated == notice.model_copy(
        update={"acknowledged_at": results[0].acknowledged_at}
    )
    with admin.connect() as connection:
        stored = connection.execute(
            text(
                "SELECT owner_user_id,acknowledged_at FROM "
                "gmi.administration_allowance_notifications "
                "WHERE notification_id=:notice"
            ),
            dict(notice=request_id),
        ).one()
    assert stored[0] == owner and stored[1] == results[0].acknowledged_at
    final = snapshot_data(admin)
    omitted = {"administration_allowance_notifications"}
    assert {key: value for key, value in final.items() if key not in omitted} == {
        key: value for key, value in before.items() if key not in omitted
    }


async def foreign(admin, client, headers, request_id):
    before = snapshot_data(admin)
    items = (await page(client, headers)).items
    assert all(item.notification_id != request_id for item in items)
    for key in (request_id, uuid4()):
        response = await client.post(
            NOTICE_PATH + "/acknowledge",
            headers=headers,
            json={"notification_id": str(key)},
        )
        assert response.status_code == 403 and "set-cookie" not in response.headers
        assert response.json() == {
            "data": None,
            "warnings": [],
            "errors": [{"code": "access_denied"}],
        }
    assert snapshot_data(admin) == before
