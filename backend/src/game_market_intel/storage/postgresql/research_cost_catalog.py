"""Exact G18M catalog fingerprint, independent of data or task login names.

Generated expectations are reviewed against the frozen Alembic DDL. Never learn
an expected fingerprint at startup. Old catalog compatibility is handled by the
existing admission owner and never grants access to the new cost execution path.
"""

from __future__ import annotations

import hashlib
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

COST_TABLES = frozenset(
    {
        "research_cost_control",
        "research_cost_owners",
        "research_cost_operations",
    }
)
COST_FUNCTIONS = frozenset(
    {
        "research_cost_command",
        "configure_research_cost",
        "research_cost_revision",
    }
)
COST_CATALOG_SHA256 = "c8a4779ac4b7c459b2cd6cf9138d23dcd572bb3a43245f6d392420494839e433"

# Each subquery retains one extra row beyond the bounded expected object count.
# Names, columns, ACLs, constraints, indexes, policies and function bodies are all
# included; a present-but-incompatible object cannot masquerade as this revision.
CATALOG_SQL = """
SELECT jsonb_build_object(
 'tables', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name) FROM (
    SELECT c.relname AS name,c.relkind,c.relrowsecurity,c.relforcerowsecurity,
      pg_get_userbyid(c.relowner) AS owner,c.relacl::text AS acl
    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables) LIMIT 4) x),
 'columns', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name,attnum) FROM (
    SELECT c.relname AS name,a.attnum,a.attname,
      format_type(a.atttypid,a.atttypmod) AS type,
      a.attnotnull,a.attidentity,a.attgenerated,a.attndims,a.attacl::text AS acl,
      coll.collname AS collation,pg_get_expr(d.adbin,d.adrelid) AS default_expression
    FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum
    LEFT JOIN pg_collation coll ON coll.oid=a.attcollation
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables) AND a.attnum>0
      AND NOT a.attisdropped LIMIT 40) x),
 'constraints', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name,conname) FROM (
    SELECT c.relname AS name,k.conname,k.contype,k.condeferrable,k.condeferred,
      k.convalidated,pg_get_constraintdef(k.oid) AS definition
    FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables) LIMIT 57) x),
 'indexes', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name,definition) FROM (
    SELECT c.relname AS name,i.indisvalid,i.indisready,
      pg_get_indexdef(i.indexrelid) AS definition
    FROM pg_index i JOIN pg_class c ON c.oid=i.indrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables) LIMIT 8) x),
 'policies', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name,polname) FROM (
    SELECT c.relname AS name,p.polname,p.polcmd,p.polpermissive,
      ARRAY(SELECT CASE WHEN r=0 THEN 'PUBLIC' ELSE pg_get_userbyid(r) END
        FROM unnest(p.polroles) r ORDER BY 1) AS roles,
      pg_get_expr(p.polqual,p.polrelid) AS using_expression,
      pg_get_expr(p.polwithcheck,p.polrelid) AS check_expression
    FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables) LIMIT 8) x),
 'triggers', (SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname=ANY(:tables) AND NOT t.tgisinternal),
 'functions', (SELECT jsonb_agg(to_jsonb(x) ORDER BY name,args) FROM (
    SELECT p.proname AS name,p.prokind,p.prosecdef,p.proleakproof,p.proisstrict,
      p.provolatile,p.proparallel,p.proretset,p.proconfig,p.prosrc,
      p.proacl::text AS acl,
      pg_get_userbyid(p.proowner) AS owner,l.lanname AS language,
      oidvectortypes(p.proargtypes) AS args,pg_get_function_result(p.oid) AS result
    FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
    JOIN pg_language l ON l.oid=p.prolang
    WHERE n.nspname='gmi' AND p.proname=ANY(:functions) LIMIT 4) x),
 'revision_read', has_column_privilege('gmi_auth_function_owner',
    'public.gmi_alembic_version','version_num','SELECT')
)
"""


def cost_catalog_snapshot(connection: Connection) -> object:
    return connection.execute(
        text(CATALOG_SQL),
        {"tables": sorted(COST_TABLES), "functions": sorted(COST_FUNCTIONS)},
    ).scalar_one()


def catalog_fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("utf-8")
    ).hexdigest()


DISABLEMENT_COST_CATALOG_SHA256 = (
    "498f0da6fabe01373dad029b2128f8d94d5e275d45cbf0dac1f88d29984ed2fb"
)


def admit_cost_catalog(connection: Connection) -> None:
    revision = connection.execute(
        text("SELECT gmi.research_cost_revision()")
    ).scalar_one()
    profiles = {
        "g18m0014": COST_CATALOG_SHA256,
        "r4ad0015": DISABLEMENT_COST_CATALOG_SHA256,
    }
    if revision not in profiles:
        raise ValueError("Research cost revision is incompatible.")
    if catalog_fingerprint(cost_catalog_snapshot(connection)) != profiles[revision]:
        raise ValueError("Research cost catalog is incompatible.")
