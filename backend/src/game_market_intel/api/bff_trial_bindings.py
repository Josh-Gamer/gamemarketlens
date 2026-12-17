"""Accounted preparation reads using the existing strict source projections."""

from __future__ import annotations

import sys
from contextlib import AbstractAsyncContextManager
from functools import partial
from typing import Any, Literal
from uuid import UUID, uuid4

import httpx

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_standing_preparation import Preparation
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.critic_cross_id import (
    verified_base_steam_cross_id,
    wikidata_critic_cross_id,
)
from game_market_intel.research_reports.edition_bindings import (
    inherit_subject,
    label_base,
)
from game_market_intel.research_reports.joint_contract import (
    BindingExclusion,
    JointBinding,
    JointMissing,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.steam_catalog_binding import (
    can_reconcile_catalog_title,
)
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    ordinary_source_failure,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceWaitRejected, SourceWork
from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from game_market_intel.sources.opencritic_critic import (
    OpenCriticCriticSource,
    OpenCriticSourceError,
)
from game_market_intel.storage.postgresql.research_trial import (
    ResearchTrialAdmission,
    TrialPermissions,
)

type DiscoveryProvider = Literal["itad", "opencritic"]


class TrialBindingTransport(httpx.AsyncBaseTransport):
    """A closed request set with committed permits and bounded response bytes."""

    def __init__(
        self,
        admission: ResearchTrialAdmission,
        owner: UUID,
        provider: Literal["itad", "opencritic", "steam"],
        *,
        isolate_provider_failures: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
        source_gate: SourceAcquisitionGate | None = None,
        source_deadline: float | None = None,
        preparation: Preparation | None = None,
    ) -> None:
        self.source_gate, self.source_deadline = source_gate, source_deadline
        self._source_scope: AbstractAsyncContextManager[None] | None = None
        self._begun = False
        self.isolate_provider_failures = isolate_provider_failures
        self.admission, self.owner, self.provider = admission, owner, provider
        self.preparation = preparation
        self.operation = (
            preparation.operation(owner, provider) if preparation else uuid4()
        )
        self.inner = transport or httpx.AsyncHTTPTransport(retries=0)
        self.failed = False
        self.requests = 0
        self.failure: JointStop | JointMissing | SessionAuthorizationRequired | None = (
            None
        )

    async def command(self, action: str, **values: Any) -> dict[str, Any]:
        return await await_worker(
            partial(
                self.admission.discovery, self.owner, self.operation, action, **values
            )
        )

    async def begin(self) -> None:
        if self._begun:
            raise RuntimeError("A binding lifecycle cannot be entered twice.")
        self._begun = True
        gate = self.source_gate
        admitted = False
        try:
            # The durable queue validates this logical parent. Creating it grants
            # no provider permit and sends no HTTP; waiting remains unstarted.
            if await self.command("begin") != {"outcome": "admitted"}:
                raise JointStop("internal_contract")
            admitted = True
            if gate is not None and gate.scheduled:
                if self.source_deadline is None:
                    raise RuntimeError(
                        "Scheduled preparation needs its parent deadline."
                    )
                scope = gate.provider(
                    SourceWork(
                        self.owner,
                        self.operation,
                        self.provider,
                        "prepare",
                        self.source_deadline,
                        14.0 if self.provider == "steam" else 22.0,
                        operation=self.operation,
                    )
                )
                await scope.__aenter__()
                self._source_scope = scope
        except BaseException:
            try:
                if admitted and await self.command("close", failed=False) != {
                    "outcome": "completed"
                }:
                    raise JointStop("dispatch_unknown")
            finally:
                try:
                    await self.inner.aclose()
                finally:
                    await self._close_source_scope()
            raise

    async def aclose(self) -> None:
        # Source-owned clients do not own the preparation operation.
        return None

    async def close_owned(self) -> None:
        try:
            if await self.command("close", failed=self.failed) != {
                "outcome": "completed"
            }:
                raise JointStop("dispatch_unknown")
        finally:
            try:
                await self.inner.aclose()
            finally:
                await self._close_source_scope()

    async def _close_source_scope(self) -> None:
        scope, self._source_scope = self._source_scope, None
        if scope is not None:
            await scope.__aexit__(*sys.exc_info())

    def _require_dispatch(self) -> None:
        if self.source_gate is not None:
            self.source_gate.require_dispatch(
                self.owner, self.provider, requests=(self.operation,)
            )

    def boundary(self, request: httpx.Request) -> tuple[str, int]:
        url = request.url
        if url.scheme != "https" or url.port not in (None, 443) or url.userinfo:
            raise JointStop("internal_contract")
        if self.provider == "steam" and url.host == "store.steampowered.com":
            parts = url.path.split("/")
            if (
                request.method == "GET"
                and len(parts) == 4
                and parts[:2] == ["", "app"]
                and parts[3] == ""
                and parts[2].isascii()
                and parts[2].isdecimal()
                and not parts[2].startswith("0")
                and 0 < int(parts[2]) <= 4_294_967_295
                and not url.query
                and not url.fragment
            ):
                return "steam:store", 1_048_576
        if self.provider == "itad" and url.host == "api.isthereanydeal.com":
            allowed = {
                ("GET", "/games/lookup/v1"): ("lookup", 65536),
                ("GET", "/games/info/v2"): ("info", 262144),
                ("POST", "/games/prices/v3"): ("prices", 131072),
            }
            result = allowed.get((request.method, url.path))
            if result is not None:
                return "itad:" + result[0], result[1]
        if (
            self.provider == "opencritic"
            and url.host == "opencritic-api.p.rapidapi.com"
        ):
            if request.method == "GET" and url.path == "/game/search":
                return "opencritic:search", 65536
            parts = url.path.split("/")
            if (
                request.method == "GET"
                and len(parts) == 3
                and parts[:2] == ["", "game"]
                and parts[2].isascii()
                and parts[2].isdecimal()
                and not parts[2].startswith("0")
            ):
                return "opencritic:detail", 262144
        raise JointStop("internal_contract")

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        try:
            if self.failure is not None:
                raise self.failure
            key, maximum = self.boundary(request)
            self._require_dispatch()
            if self.preparation is not None:
                self.preparation.check(
                    self.owner,
                    self.operation,
                    self.provider,
                    key,
                    maximum,
                    sending=False,
                )
            request.headers["Accept-Encoding"] = "identity"
            permit = uuid4()
            try:
                receipt = await self.command(
                    "permit", permit=permit, key=key, maximum_bytes=maximum
                )
            except JointStop as error:
                if self.preparation is not None and error.reason == "quota_exhausted":
                    self.preparation.refused(key)
                raise
            if receipt.get("outcome") != "permitted":
                raise JointStop("internal_contract")
            self.requests += 1
            try:
                # A permit commit may await storage; recheck the local turn
                # immediately before dispatch. Durable fencing is additional.
                self._require_dispatch()
                if self.preparation is not None:
                    self.preparation.check(
                        self.owner,
                        self.operation,
                        self.provider,
                        key,
                        maximum,
                        sending=True,
                    )
                response = await self.inner.handle_async_request(request)
            except BaseException:
                self.failed = not self.isolate_provider_failures
                await self.command("finish", permit=permit)
                raise
            received = 0
            chunks: list[bytes] = []
            denied: JointMissing | None = None
            try:
                if response.status_code in (401, 403):
                    if not self.isolate_provider_failures:
                        raise JointStop("source_permission")
                    denied = JointMissing("provider_permission")
                elif (
                    response.status_code == 429
                    and receipt.get("remaining_requests") == 0
                ):
                    if not self.isolate_provider_failures:
                        raise JointStop("quota_exhausted")
                    denied = JointMissing("provider_quota")
                # Only standing companions need independent byte reconciliation
                # for a complete refusal. Never publish the denial as a binding.
                if denied is not None and self.preparation is None:
                    raise denied
                if (
                    not (self.provider == "steam" and response.status_code != 200)
                    and response.headers.get("content-encoding", "identity")
                    != "identity"
                ):
                    raise JointMissing("invalid_upstream_response")
                if self.provider == "steam" and response.status_code != 200:
                    # Redirect/challenge headers suffice. Never read their body,
                    # follow a redirect, send cookies or answer an age challenge.
                    pass
                elif response.is_stream_consumed:
                    received = len(response.content)
                    if denied is None:
                        chunks.append(response.content)
                else:
                    async for chunk in response.aiter_raw():
                        received += len(chunk)
                        if received > maximum:
                            raise JointMissing("invalid_upstream_response")
                        if denied is None:
                            chunks.append(chunk)
                if received > maximum:
                    raise JointMissing("invalid_upstream_response")
            except BaseException as error:
                if self.isolate_provider_failures and isinstance(
                    error, (JointMissing, httpx.TransportError)
                ):
                    self.failure = (
                        error
                        if isinstance(error, JointMissing)
                        else JointMissing("upstream_unavailable")
                    )
                else:
                    self.failed = True
                    self.failure = (
                        error
                        if isinstance(error, JointStop)
                        else JointStop("dispatch_unknown")
                    )
                await self.command("finish", permit=permit)
                raise self.failure from None
            else:
                acknowledgement = await self.command(
                    "observe", permit=permit, maximum_bytes=received
                )
                if self.preparation is not None and acknowledgement != {
                    "outcome": "completed"
                }:
                    self.failed = True
                    raise JointStop("dispatch_unknown")
                if denied is not None:
                    self.failure = denied
                    raise denied
            finally:
                await response.aclose()
            # Only a successful transport reaches the source adapter.
            return httpx.Response(
                response.status_code,
                headers=response.headers,
                stream=httpx.ByteStream(b"".join(chunks)),
                request=request,
            )
        except (JointStop, SessionAuthorizationRequired) as error:
            if (
                self.isolate_provider_failures
                and isinstance(error, JointStop)
                and error.reason in {"source_permission", "quota_exhausted"}
            ):
                self.failure = JointMissing(
                    "provider_permission"
                    if error.reason == "source_permission"
                    else "provider_quota"
                )
                raise self.failure from None
            self.failure = error
            raise


async def discover_bindings(
    admission: ResearchTrialAdmission,
    owner: UUID,
    scope: JointScope,
    permissions: TrialPermissions,
    resources: JointCollectorResources,
    observation: BffResearchObservation | None = None,
    *,
    auxiliary_conflicts: bool = False,
    verified_bindings: tuple[JointBinding, ...] = (),
    source_gate: SourceAcquisitionGate | None = None,
    source_deadline: float | None = None,
    preparation: Preparation | None = None,
) -> tuple[
    tuple[JointBinding, ...], int, tuple[BindingExclusion, ...], JointBinding | None
]:
    steam = next(
        (
            b
            for b in (*scope.bindings, *verified_bindings)
            if b.stream in {"steam_store", "steam_reviews"}
        ),
        None,
    )
    igdb = next((b for b in scope.bindings if b.stream == "igdb"), None)
    # Automatic discovery uses an available exact cross-ID. Already verified
    # native bindings remain usable without this discovery path.
    if steam is None:
        return (), 0, (), None
    base_subject = (
        scope.edition_base
        if scope.edition_base is not None
        and set(scope.edition_base.evidence_references).issubset(
            steam.evidence_references
        )
        else scope.base_for(steam.stream)
    )
    source_title = (
        steam.selected_title
        or (igdb.selected_title if igdb is not None else None)
        or scope.research_object.title
    )
    source_igdb_id = (
        str(base_subject.igdb_id)
        if base_subject
        else scope.subject_igdb_id(steam.stream)
    )
    uses = {u.stream: u for u in permissions.use_versions}
    selected = scope.research_object
    bindings: list[JointBinding] = []
    catalog_binding: JointBinding | None = None
    exclusions: list[BindingExclusion] = []
    count = 0
    # The exact Wiki chain already identifies the selected game's critic entry.
    # Collection still validates its detail; a second search must not shadow it.
    critic_base = (
        scope.edition_base
        if scope.edition_base is not None
        and any(
            binding.stream == "opencritic"
            and set(scope.edition_base.evidence_references).issubset(
                binding.evidence_references
            )
            for binding in verified_bindings
        )
        else scope.base_for("opencritic")
    )
    own_critic = wikidata_critic_cross_id(
        (*scope.bindings, *verified_bindings),
        str(critic_base.igdb_id)
        if critic_base is not None
        else scope.subject_igdb_id("opencritic"),
        base=critic_base,
    )
    # Keep one verified source-local title alongside the selected title.
    # Base-game critic labels must never supply an edition price identity.
    title_binding = next(
        (b for b in (*scope.bindings, *verified_bindings) if b.stream == "opencritic"),
        None,
    )
    alternate_title = (
        title_binding.selected_title
        if own_critic
        and title_binding is not None
        and base_subject is None
        and critic_base is None
        and scope.steam_edition is None
        else None
    )
    providers: tuple[DiscoveryProvider, ...] = (
        ("itad",)
        if own_critic or scope.steam_edition is not None
        else ("opencritic", "itad")
    )
    for provider in providers:
        use = uses.get(provider)
        if (
            provider not in scope.requested_streams
            or any(b.stream == provider for b in scope.bindings)
            or provider not in permissions.providers
            or provider not in resources.configured_streams
            or use is None
            or not all((use.storage, use.display, use.export))
        ):
            continue
        transport = TrialBindingTransport(
            admission,
            owner,
            provider,
            isolate_provider_failures=auxiliary_conflicts,
            source_gate=source_gate,
            source_deadline=source_deadline,
            preparation=preparation,
            transport=resources.transport_factory(provider)
            if resources.transport_factory
            else None,
        )
        begun = False
        try:
            try:
                await transport.begin()
                begun = True
                if provider == "opencritic" and resources.critic_key is not None:
                    critic = await OpenCriticCriticSource(
                        resources.critic_key(),
                        transport=transport,
                        on_rejection=observation.opencritic_rejected
                        if observation is not None
                        else None,
                    ).discover_binding(
                        igdb_id=int(source_igdb_id) if source_igdb_id else None,
                        steam_app_id=int(steam.provider_id),
                        title=source_title,
                        revision=selected.revision,
                        verified_steam_base=verified_base_steam_cross_id(
                            scope, verified_bindings
                        ),
                        selected_game_type=base_subject.game_type
                        if base_subject is not None
                        else igdb.game_type
                        if igdb is not None
                        else "base_game",
                    )
                    identity = str(critic.opencritic_game_id)
                    verified_title = source_title
                elif provider == "itad" and resources.itad_key is not None:
                    price = await ItadPriceSource(
                        resources.itad_key(),
                        transport=transport,
                    ).acquire(
                        igdb_id=int(
                            scope.steam_edition.igdb_id
                            if scope.steam_edition is not None
                            else source_igdb_id or ""
                        )
                        if igdb is not None
                        else None,
                        steam_app_id=int(steam.provider_id),
                        title=scope.steam_edition.title
                        if scope.steam_edition is not None
                        else source_title,
                        revision=selected.revision,
                        alternate_title=alternate_title,
                        verified_title_aliases=steam.verified_title_aliases
                        if steam.method == "official_cross_id"
                        and scope.steam_edition is None
                        else (),
                        reconcile_steam_catalog_title=auxiliary_conflicts
                        and can_reconcile_catalog_title(scope, steam),
                        allow_addon=any(
                            b.stream == "igdb"
                            and b.game_type
                            in {"dlc", "expansion", "standalone_expansion", "episode"}
                            for b in scope.bindings
                        ),
                    )
                    identity = price.binding.itad_id
                    verified_title = price.title
                else:
                    raise JointStop("source_permission")
                binding = JointBinding(
                    stream=provider,
                    provider_id=identity,
                    selected_title=verified_title
                    if scope.research_object.canonical_source != "IGDB"
                    or verified_title != selected.title
                    else None,
                    method="official_cross_id",
                    evidence_references=(
                        f"steam:{steam.provider_id}/{provider}:{identity}",
                    ),
                    game_type="base_game",
                    platform="provider_native",
                    region="US" if provider == "itad" else "provider_native",
                )
                if (
                    provider == "itad"
                    and auxiliary_conflicts
                    and can_reconcile_catalog_title(scope, steam)
                ):
                    # Keep the verified native label before subject attribution.
                    catalog_binding = binding
                inherited = (
                    label_base(binding, base_subject)
                    if base_subject is not None
                    else inherit_subject(scope, binding, steam.stream)
                )
                bindings.append(inherited)
            except (
                JointMissing,
                OpenCriticSourceError,
                ItadSourceError,
                JointStop,
                TimeoutError,
                httpx.TransportError,
                SourceWaitRejected,
            ) as error:
                if transport.failure is not None and not isinstance(
                    transport.failure, JointMissing
                ):
                    raise transport.failure
                reason = ordinary_source_failure(
                    transport.failure or error,
                    auxiliary=auxiliary_conflicts,
                    provider_failures=auxiliary_conflicts,
                )
                if observation is not None:
                    observation.joint_source_failure(
                        provider, "admission", reason, transport.failure or error
                    )
                if auxiliary_conflicts:
                    exclusions.append(
                        BindingExclusion.model_validate(
                            {"stream": provider, "reason": reason}
                        )
                    )
            if transport.failure is not None and not isinstance(
                transport.failure, JointMissing
            ):
                raise transport.failure
        except JointStop as error:
            if observation is not None:
                observation.joint_source_stop(provider, "admission", error.reason)
            raise
        finally:
            count += transport.requests
            if begun:
                await transport.close_owned()
    return tuple(bindings), count, tuple(exclusions), catalog_binding
