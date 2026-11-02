"""Full SC47 worker with large fictional mixed inputs and unchanged protections.

No live sources/models. Synthetic output text and usage prove byte handling and
accounting, not that a real model can emit this envelope within its token budget.
"""

from __future__ import annotations

import argparse
import json
import os
from contextlib import nullcontext
from functools import partial
from pathlib import Path
from unittest.mock import patch

import httpx

from tools.verification import commercial_product_pipeline as pipeline
from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.event_capacity_lock_probe import observe_locks
from tools.verification.event_product_accounting_fixture import AccountedEventSources
from tools.verification.event_product_pipeline_fixture import activate_events
from tools.verification.event_status_read_recovery import StatusReadRecovery
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database


def repeated(value, length):
    return (value * (length // len(value) + 1))[:length]


def wording():
    return dict(
        en=repeated("The fictional update describes a practice area. ", 1600),
        zh_cn=repeated("虚构更新介绍练习区域，此处只检查输入保存边界。", 1600),
        zh_tw=repeated("虛構更新介紹練習區域，此處只檢查輸入儲存邊界。", 1600),
    )


class LargeSources(AccountedEventSources):
    delayed_log_timestamps = True
    extract_urls = tuple(
        "https://studio.example.com/news/update-" + str(index) for index in range(3)
    )

    def transport(self, stream):
        original = super().transport(stream)
        if stream not in {"steam_news", "official_web"}:
            return original

        async def respond(request):
            response = await original.handle_async_request(request)
            if response.status_code != 200:
                return response
            value = response.json()
            if stream == "steam_news":
                first = value["appnews"]["newsitems"][0]
                value["appnews"]["newsitems"] = [
                    dict(
                        first,
                        gid=first["gid"] + str(index),
                        title=repeated("虚构更新标题", 500),
                        contents=repeated("虚构更新介绍练习区域和来源局限。", 1200),
                    )
                    for index in range(10)
                ]
            elif request.url.path == "/search":
                value["results"] = [
                    dict(
                        value["results"][0],
                        url="https://studio.example.com/news/update-" + str(index),
                    )
                    for index in range(3)
                ]
            else:
                urls = json.loads(request.content)["urls"]
                assert len(urls) == 3
                value["results"] = [
                    dict(
                        url=url,
                        raw_content=repeated("虚构更新介绍练习区域和来源局限。", 4000),
                    )
                    for url in urls
                ]
            return httpx.Response(200, json=value)

        return httpx.MockTransport(respond)


class LargeWire(NewsWire):
    capacity = []

    def create(self, **request):
        response = super().create(**request)
        name = request["text"]["format"]["name"]
        if name not in {"NewsEventDraft", "NewsEventReview"}:
            return response
        payload = json.loads(request["input"])
        content = response["output"][0]["content"][0]
        value = json.loads(content["text"])
        if name == "NewsEventDraft":
            value["events"] = value["events"][:20]
            for event in value["events"]:
                event["title"] = wording()
                event["summary"] = wording()
                for quote in event["quotes"]:
                    quote["text"] = quote["text"][:1200]
        else:
            for decision in value["decisions"]:
                decision["reason"] = wording()
        value["limitations"] = wording()
        content["text"] = json.dumps(value)
        self.capacity.append(
            dict(
                role=name,
                input_bytes=len(request["input"].encode()),
                request_bytes=len(json.dumps(request).encode()),
                output_bytes=len(content["text"].encode()),
                maximum_output_tokens=request["max_output_tokens"],
                records=len(payload["records"]),
                synthetic_usage=response["usage"],
            )
        )
        return response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--status-recovery", action="store_true")
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[2]
    assert_canonical_offline_child_environment(os.environ, backend)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
        (
            StatusReadRecovery(
                resources[0], resources[-1][1], args.output, LargeWire
            ).running()
            if args.status_recovery
            else nullcontext(None)
        ) as status_recovery,
        observe_locks(
            resources[0], args.output.parent / (args.output.name + "-locks.json")
        ),
        patch.object(pipeline, "NewsWire", LargeWire),
        patch(
            "tools.verification.event_product_accounting_fixture.AccountedEventSources",
            LargeSources,
        ),
        patch(
            "tools.verification.event_product_pipeline_fixture.activate_events",
            partial(activate_events, expanded_input=True),
        ),
    ):
        attest_offline_cli_guards()
        pipeline.verify(
            resources,
            args.output,
            ["normal"],
            official_web=True,
            verified_web_receipts=True,
            assessed_web_budget=True,
            status_reader=status_recovery.read if status_recovery else None,
        )
        if status_recovery is not None:
            status_recovery.verify()
        assert len(LargeWire.capacity) == 2
        assert all(row["records"] == 23 for row in LargeWire.capacity)
        assert LargeWire.capacity[1]["input_bytes"] > 524288
        saved = json.loads((args.output / "mixed-independent.json").read_text("utf-8"))
        assert saved["passed"] is True
        record = saved["saved"][0]["content"]
        assert len(record["artifact"]["records"]) == 23
        assert len(record["artifact"]["draft"]["events"]) == 20
        pipeline.save(
            args.output,
            "large-input-measurement.json",
            dict(
                roles=LargeWire.capacity,
                scope="full worker/native save/owned reopen with fictional replies",
                real_token_reachability=False,
                real_model_quality=False,
                delayed_supplier_log_timestamps=True,
                production_changes=0,
            ),
        )


if __name__ == "__main__":
    main()
