# Phase 6G — R5.1: Render Paid-Instance Performance Optimization

## Authority and baseline

The author approved this independent slice after the R5 public-test capacity
implementation was delivered and reconciled at d4b44ca. Capacity material154152e
passed CI36079234143; its17 PG gates passed. Its production r5pc0023/all-user
3000/24 adoption still awaits its separate section7 confirmation. Do not confuse
that boundary with completed code delivery or reopen registration.

This slice targets the existing USD7/month,0.5CPU,512MB,one-instance service.
No additional paid plan, service, disk or instance. Code, configuration, tests,
documentation and Git are authorized; production performance adoption requires
one final exact section7 confirmation. Since main uses checksPass, hold the
performance main push until that production confirmation rather than silently
causing an automatic deployment. Local commits are allowed meanwhile.

Native Render baseline on2026-09-25 approximately05:20-05:36 UTC:

| Item | Observed baseline |
| --- | --- |
| Service | srv-daj0dkm7bikc73aac6g0, Oregon, gamemarketlens.com |
| Plan / instances | 0.5c-512mb,USD7/month,0.5CPU,512MB,manual1 |
| Live source | 154152e / dep-daqscqavcj2c739pnvg0 |
| Blueprint | exs-dairu8p5efls73en668g,Sync paused; initialization mode disabled |
| Deployment | main/checksPass,existing five document exclusions; no pre-deploy hook |
| Application | workers1,reloadfalse,request drain25s; platform default30s |
| Database engines | each pool5 + overflow5,wait30s,pre-ping,recycle1800s |
| Health / maintenance | TCP,maintenance disabled |
| Edge caching | None,after the explicit restoration described below |
| Metrics limits | CPU/memory graphs available; response percentiles require Pro,not purchased |
| Security | required compensation,600s freshness; login/session/research/signup boundaries preserved |

The author's first settings authorization preceded the independent slice request.
Common static files was saved at approximately05:29 UTC. Existing code still
marked all public files no-store; no benefit was claimed. At05:33 UTC the author
required complete header coverage or restoration. Because authenticated download
and redirect coverage was incomplete, None was saved and read back. That is the
current setting. No further production save/restart/Blueprint sync is authorized
before this slice's final table. Local cache/plan checkpoint5440eb3 was isolated;
86ace65 reapplies it on this slice after capacity closure.

## Measurement and adoption rules

Compare one and two actual processes using identical synthetic identities,
reports, workload, provider delays and cache state. Measure throughput,latency
P50/P95,CPU,peak memory,failures/timeouts,pool waits,total DB connections and
mock token acquisition. Bound resources where supported and state differences
from Linux Render and remote Neon. External provider/model/network calls remain
blocked; only the explicitly owned local PostgreSQL fixture may be used.

Use normal accesses,simultaneous sign-in,600s observation expiry and real worker
replacement. Verify cross-process same-user coalescing,revocation,rate and durable
budget accounting. Keep24 tokens/day. Do not raise pool limits without measured
pool queuing and demonstrated DB headroom. Measure connection acquisition,
query/lock waits and wake-up separately; local PG cannot establish Neon wake-up.
Include new/old deployment overlap when calculating connection demand.

Only admitted content-hashed public assets may be cached. Shell,stable-name
assets,session/auth/private reports,downloads,redirects and errors must have
explicit safe policies. Inspect CDN-Cache-Control precedence and actual response
headers. Verify user isolation,new-build/old-page behavior and rollback. Native
anonymous evidence cannot claim successful authenticated production coverage.

Review graceful shutdown against request/cleanup duration,finite HTTP readiness
without provider traffic,and paid private ingress. Preserve exact host,session,
CSRF,TLS and check-gated deployment. Never sync the old initialization Blueprint.
Every adopted setting must have an exact rollback value and measured rationale.

## Execution status

Local preparation only. Six-file cache/plan checkpoint passed563 focused tests
before isolation; it has not passed the complete performance acceptance or been
pushed/deployed. Existing complete capacity CI is not performance acceptance.
Docker Desktop was initially stopped; starting the existing installation restored
the existing PostgreSQL18.6 image. No software/dependency installation occurred.

The full measurement results,cache matrix,configuration decisions,verification,
production confirmation table and Git receipt will be added before completion.
No performance guarantee or public launch is asserted.
