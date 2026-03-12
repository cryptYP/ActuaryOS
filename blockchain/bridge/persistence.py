"""
Transaction persistence layer for the gethr blockchain bridge.

Provides async storage for authorizations, settlements, credit positions,
collateral events, and repayments. Two backends:

1. **InMemoryStore** — dict-based, for testing and local dev.
2. **SupabaseStore** — talks to Ashmit's Supabase Postgres (41+ tables).

Usage:
    from blockchain.bridge.persistence import create_store

    store = create_store(backend="memory")           # testing
    store = create_store(backend="supabase", url=..., key=...)  # production

Tables matched from Ashmit's schema:
    - payment_authorizations
    - transactions
    - credit_positions
    - collateral_reservations
    - collateral_events
    - ledger_journals_v2
"""

from __future__ import annotations

import abc
import copy
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import structlog

log = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Abstract base
# ---------------------------------------------------------------------------

class TransactionStore(abc.ABC):
    """Async transaction persistence.

    Supports two backends:
    1. Supabase (production) -- matches Ashmit's schema
    2. In-memory (testing/dev) -- for running without DB
    """

    # --- Writes ---

    @abc.abstractmethod
    async def store_authorization(
        self,
        auth_id: str,
        user_id: str,
        amount: int,
        collateral_reservations: List[Dict[str, Any]],
        decision: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Persist an authorization hold."""
        ...

    @abc.abstractmethod
    async def store_settlement(
        self,
        auth_id: str,
        settlement_result: Dict[str, Any],
        fee_breakdown: Dict[str, int],
    ) -> Dict[str, Any]:
        """Persist a settled transaction + update the authorization."""
        ...

    @abc.abstractmethod
    async def store_repayment(
        self,
        position_id: str,
        amount: int,
        source: str,
        result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Persist a loan repayment event."""
        ...

    # --- Reads ---

    @abc.abstractmethod
    async def get_authorization(self, auth_id: str) -> Optional[Dict[str, Any]]:
        """Lookup an authorization by auth_id."""
        ...

    @abc.abstractmethod
    async def get_user_positions(self, user_id: str) -> List[Dict[str, Any]]:
        """Return all active credit positions for a user."""
        ...

    @abc.abstractmethod
    async def get_settlement_history(
        self, user_id: str, limit: int = 50, offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Paginated settlement history for a user."""
        ...

    # --- Idempotency ---

    @abc.abstractmethod
    async def check_idempotency(self, key: str) -> Optional[Dict[str, Any]]:
        """Return existing result if this key was already processed, else None."""
        ...


# ---------------------------------------------------------------------------
# In-memory backend
# ---------------------------------------------------------------------------

class InMemoryStore(TransactionStore):
    """Dict-backed store for testing and local development."""

    def __init__(self) -> None:
        # Core tables
        self.authorizations: Dict[str, Dict[str, Any]] = {}
        self.transactions: Dict[str, Dict[str, Any]] = {}
        self.credit_positions: Dict[str, Dict[str, Any]] = {}
        self.collateral_reservations: Dict[str, Dict[str, Any]] = {}
        self.collateral_events: List[Dict[str, Any]] = []
        self.ledger_entries: List[Dict[str, Any]] = []
        self.repayments: List[Dict[str, Any]] = []

        # Idempotency cache: key -> result dict
        self._idempotency: Dict[str, Dict[str, Any]] = {}

        # Indexes
        self._user_auths: Dict[str, List[str]] = defaultdict(list)       # user_id -> [auth_id]
        self._user_positions: Dict[str, List[str]] = defaultdict(list)    # user_id -> [position_id]
        self._user_transactions: Dict[str, List[str]] = defaultdict(list) # user_id -> [tx_id]

    # --- Writes ---

    async def store_authorization(
        self,
        auth_id: str,
        user_id: str,
        amount: int,
        collateral_reservations: List[Dict[str, Any]],
        decision: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        now = _now_iso()
        record = {
            "id": auth_id,
            "auth_id": auth_id,
            "user_id": user_id,
            "amount_cents": amount,
            "decision": decision,
            "collateral_reservations": copy.deepcopy(collateral_reservations),
            "metadata": metadata or {},
            "status": "pending" if decision == "approved" else "declined",
            "created_at": now,
            "updated_at": now,
        }
        self.authorizations[auth_id] = record
        self._user_auths[user_id].append(auth_id)

        # Store each collateral reservation individually
        for res in collateral_reservations:
            res_id = res.get("reservation_id") or res.get("id") or str(uuid.uuid4())
            self.collateral_reservations[res_id] = {
                "id": res_id,
                "auth_id": auth_id,
                "user_id": user_id,
                **res,
                "status": "reserved",
                "created_at": now,
            }

        # Audit trail
        self.collateral_events.append({
            "id": str(uuid.uuid4()),
            "auth_id": auth_id,
            "user_id": user_id,
            "event_type": "reservation",
            "decision": decision,
            "amount_cents": amount,
            "created_at": now,
        })

        # Idempotency
        self._idempotency[f"auth:{auth_id}"] = {"decision": decision, "auth_id": auth_id}

        return record

    async def store_settlement(
        self,
        auth_id: str,
        settlement_result: Dict[str, Any],
        fee_breakdown: Dict[str, int],
    ) -> Dict[str, Any]:
        now = _now_iso()
        tx_id = settlement_result.get("settlement_id") or str(uuid.uuid4())
        auth = self.authorizations.get(auth_id, {})
        user_id = auth.get("user_id", "")

        record = {
            "id": tx_id,
            "auth_id": auth_id,
            "user_id": user_id,
            "settlement_result": copy.deepcopy(settlement_result),
            "fee_breakdown": fee_breakdown,
            "amount_cents": auth.get("amount_cents", settlement_result.get("amount_cents", 0)),
            "status": "settled",
            "created_at": now,
        }
        self.transactions[tx_id] = record
        self._user_transactions[user_id].append(tx_id)

        # Update authorization status
        if auth_id in self.authorizations:
            self.authorizations[auth_id]["status"] = "settled"
            self.authorizations[auth_id]["settlement"] = settlement_result
            self.authorizations[auth_id]["updated_at"] = now

        # Credit position tracking
        position_id = settlement_result.get("credit_position_id")
        if position_id:
            self.credit_positions[position_id] = {
                "id": position_id,
                "user_id": user_id,
                "auth_id": auth_id,
                "amount_cents": auth.get("amount_cents", 0),
                "gusd_minted": settlement_result.get("gusd_minted", 0),
                "status": "active",
                "created_at": now,
                "updated_at": now,
            }
            self._user_positions[user_id].append(position_id)

        # Double-entry ledger
        self.ledger_entries.append({
            "id": str(uuid.uuid4()),
            "journal_type": "settlement",
            "auth_id": auth_id,
            "transaction_id": tx_id,
            "debit_account": f"user:{user_id}:collateral",
            "credit_account": f"merchant:settlement",
            "amount_cents": record["amount_cents"],
            "fees": fee_breakdown,
            "created_at": now,
        })

        # Idempotency
        self._idempotency[f"clear:{auth_id}"] = {
            "settlement_id": tx_id,
            "auth_id": auth_id,
        }
        # Also store reversal idempotency if this is a reversal
        if settlement_result.get("type") == "reversal":
            self._idempotency[f"reversal:{auth_id}"] = {
                "auth_id": auth_id,
                "reversed": True,
            }

        return record

    async def store_repayment(
        self,
        position_id: str,
        amount: int,
        source: str,
        result: Dict[str, Any],
    ) -> Dict[str, Any]:
        now = _now_iso()
        repayment_id = result.get("repayment_id") or str(uuid.uuid4())
        record = {
            "id": repayment_id,
            "position_id": position_id,
            "amount_cents": amount,
            "source": source,
            "result": copy.deepcopy(result),
            "created_at": now,
        }
        self.repayments.append(record)

        # Update position
        if position_id in self.credit_positions:
            pos = self.credit_positions[position_id]
            pos["amount_cents"] = max(0, pos["amount_cents"] - amount)
            pos["updated_at"] = now
            if pos["amount_cents"] == 0:
                pos["status"] = "closed"

        # Ledger
        self.ledger_entries.append({
            "id": str(uuid.uuid4()),
            "journal_type": "repayment",
            "position_id": position_id,
            "debit_account": "user:repayment",
            "credit_account": f"position:{position_id}",
            "amount_cents": amount,
            "source": source,
            "created_at": now,
        })

        return record

    # --- Reads ---

    async def get_authorization(self, auth_id: str) -> Optional[Dict[str, Any]]:
        record = self.authorizations.get(auth_id)
        return copy.deepcopy(record) if record else None

    async def get_user_positions(self, user_id: str) -> List[Dict[str, Any]]:
        position_ids = self._user_positions.get(user_id, [])
        return [
            copy.deepcopy(self.credit_positions[pid])
            for pid in position_ids
            if pid in self.credit_positions and self.credit_positions[pid].get("status") == "active"
        ]

    async def get_settlement_history(
        self, user_id: str, limit: int = 50, offset: int = 0,
    ) -> List[Dict[str, Any]]:
        tx_ids = self._user_transactions.get(user_id, [])
        # Newest first
        ordered = list(reversed(tx_ids))
        page = ordered[offset : offset + limit]
        return [
            copy.deepcopy(self.transactions[tid])
            for tid in page
            if tid in self.transactions
        ]

    # --- Idempotency ---

    async def check_idempotency(self, key: str) -> Optional[Dict[str, Any]]:
        return self._idempotency.get(key)


# ---------------------------------------------------------------------------
# Supabase backend
# ---------------------------------------------------------------------------

class SupabaseStore(TransactionStore):
    """Production store backed by Supabase Postgres.

    Matches Ashmit's schema tables:
    - payment_authorizations
    - transactions
    - credit_positions
    - collateral_reservations
    - collateral_events
    - ledger_journals_v2
    """

    def __init__(self, url: str, service_key: str) -> None:
        try:
            from supabase import create_client
        except ImportError:
            raise ImportError(
                "Install supabase-py: pip install supabase"
            )
        self.client = create_client(url, service_key)
        self._idempotency_cache: Dict[str, Dict[str, Any]] = {}

    # --- Writes ---

    async def store_authorization(
        self,
        auth_id: str,
        user_id: str,
        amount: int,
        collateral_reservations: List[Dict[str, Any]],
        decision: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        now = _now_iso()

        # payment_authorizations
        auth_row = {
            "id": auth_id,
            "user_id": user_id,
            "amount_cents": amount,
            "decision": decision,
            "status": "pending" if decision == "approved" else "declined",
            "metadata": metadata or {},
            "created_at": now,
            "updated_at": now,
        }
        resp = self.client.table("payment_authorizations").upsert(auth_row).execute()
        _check_supabase(resp, "payment_authorizations")

        # collateral_reservations
        for res in collateral_reservations:
            res_id = res.get("reservation_id") or res.get("id") or str(uuid.uuid4())
            row = {
                "id": res_id,
                "auth_id": auth_id,
                "user_id": user_id,
                "asset": res.get("asset", ""),
                "rail": res.get("rail", ""),
                "usd_value_cents": res.get("usd_value_cents", 0),
                "quantity": res.get("quantity", 0),
                "status": "reserved",
                "created_at": now,
            }
            r = self.client.table("collateral_reservations").upsert(row).execute()
            _check_supabase(r, "collateral_reservations")

        # collateral_events (audit)
        event_row = {
            "id": str(uuid.uuid4()),
            "auth_id": auth_id,
            "user_id": user_id,
            "event_type": "reservation",
            "decision": decision,
            "amount_cents": amount,
            "created_at": now,
        }
        r = self.client.table("collateral_events").insert(event_row).execute()
        _check_supabase(r, "collateral_events")

        # Idempotency
        self._idempotency_cache[f"auth:{auth_id}"] = {"decision": decision, "auth_id": auth_id}

        return auth_row

    async def store_settlement(
        self,
        auth_id: str,
        settlement_result: Dict[str, Any],
        fee_breakdown: Dict[str, int],
    ) -> Dict[str, Any]:
        now = _now_iso()
        tx_id = settlement_result.get("settlement_id") or str(uuid.uuid4())

        # Fetch auth to get user_id
        auth_resp = self.client.table("payment_authorizations").select("*").eq("id", auth_id).execute()
        auth_data = auth_resp.data[0] if auth_resp.data else {}
        user_id = auth_data.get("user_id", "")
        amount_cents = auth_data.get("amount_cents", settlement_result.get("amount_cents", 0))

        # transactions table
        tx_row = {
            "id": tx_id,
            "auth_id": auth_id,
            "user_id": user_id,
            "amount_cents": amount_cents,
            "settlement_result": settlement_result,
            "fee_breakdown": fee_breakdown,
            "status": "settled",
            "created_at": now,
        }
        r = self.client.table("transactions").upsert(tx_row).execute()
        _check_supabase(r, "transactions")

        # Update authorization status
        self.client.table("payment_authorizations").update({
            "status": "settled",
            "updated_at": now,
        }).eq("id", auth_id).execute()

        # Credit position
        position_id = settlement_result.get("credit_position_id")
        if position_id:
            pos_row = {
                "id": position_id,
                "user_id": user_id,
                "auth_id": auth_id,
                "amount_cents": amount_cents,
                "gusd_minted": settlement_result.get("gusd_minted", 0),
                "status": "active",
                "created_at": now,
                "updated_at": now,
            }
            r = self.client.table("credit_positions").upsert(pos_row).execute()
            _check_supabase(r, "credit_positions")

        # Double-entry ledger
        ledger_row = {
            "id": str(uuid.uuid4()),
            "journal_type": "settlement",
            "auth_id": auth_id,
            "transaction_id": tx_id,
            "debit_account": f"user:{user_id}:collateral",
            "credit_account": "merchant:settlement",
            "amount_cents": amount_cents,
            "fees": fee_breakdown,
            "created_at": now,
        }
        r = self.client.table("ledger_journals_v2").insert(ledger_row).execute()
        _check_supabase(r, "ledger_journals_v2")

        # Idempotency
        self._idempotency_cache[f"clear:{auth_id}"] = {"settlement_id": tx_id, "auth_id": auth_id}
        if settlement_result.get("type") == "reversal":
            self._idempotency_cache[f"reversal:{auth_id}"] = {"auth_id": auth_id, "reversed": True}

        return tx_row

    async def store_repayment(
        self,
        position_id: str,
        amount: int,
        source: str,
        result: Dict[str, Any],
    ) -> Dict[str, Any]:
        now = _now_iso()
        repayment_id = result.get("repayment_id") or str(uuid.uuid4())

        # Insert repayment (stored in transactions table with type=repayment)
        row = {
            "id": repayment_id,
            "position_id": position_id,
            "amount_cents": amount,
            "source": source,
            "result": result,
            "status": "completed",
            "created_at": now,
        }
        r = self.client.table("transactions").insert({
            **row,
            "settlement_result": {"type": "repayment", **result},
            "fee_breakdown": {},
        }).execute()
        _check_supabase(r, "transactions (repayment)")

        # Update credit position balance
        pos_resp = self.client.table("credit_positions").select("*").eq("id", position_id).execute()
        if pos_resp.data:
            pos = pos_resp.data[0]
            new_amount = max(0, pos.get("amount_cents", 0) - amount)
            update = {"amount_cents": new_amount, "updated_at": now}
            if new_amount == 0:
                update["status"] = "closed"
            self.client.table("credit_positions").update(update).eq("id", position_id).execute()

        # Ledger
        self.client.table("ledger_journals_v2").insert({
            "id": str(uuid.uuid4()),
            "journal_type": "repayment",
            "transaction_id": repayment_id,
            "debit_account": "user:repayment",
            "credit_account": f"position:{position_id}",
            "amount_cents": amount,
            "created_at": now,
        }).execute()

        return row

    # --- Reads ---

    async def get_authorization(self, auth_id: str) -> Optional[Dict[str, Any]]:
        resp = self.client.table("payment_authorizations").select("*").eq("id", auth_id).execute()
        if not resp.data:
            return None
        row = resp.data[0]
        # Attach collateral reservations
        res_resp = self.client.table("collateral_reservations").select("*").eq("auth_id", auth_id).execute()
        row["collateral_reservations"] = res_resp.data or []
        return row

    async def get_user_positions(self, user_id: str) -> List[Dict[str, Any]]:
        resp = (
            self.client.table("credit_positions")
            .select("*")
            .eq("user_id", user_id)
            .eq("status", "active")
            .execute()
        )
        return resp.data or []

    async def get_settlement_history(
        self, user_id: str, limit: int = 50, offset: int = 0,
    ) -> List[Dict[str, Any]]:
        resp = (
            self.client.table("transactions")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        return resp.data or []

    # --- Idempotency ---

    async def check_idempotency(self, key: str) -> Optional[Dict[str, Any]]:
        # Use in-memory cache (sufficient for single-process; use Redis for multi-node)
        return self._idempotency_cache.get(key)


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def create_store(
    backend: str = "memory",
    url: str = "",
    key: str = "",
) -> TransactionStore:
    """Create a TransactionStore instance.

    Args:
        backend: ``"memory"`` or ``"supabase"``.
        url: Supabase project URL (required for supabase backend).
        key: Supabase service role key (required for supabase backend).
    """
    if backend == "supabase":
        if not url or not key:
            raise ValueError("Supabase backend requires url and key")
        return SupabaseStore(url=url, service_key=key)
    return InMemoryStore()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _check_supabase(resp: Any, table: str) -> None:
    """Log errors from Supabase responses (supabase-py v2 style)."""
    # supabase-py v2 raises on error; this is a safety net for v1
    if hasattr(resp, "error") and resp.error:
        log.error("supabase.error", table=table, error=str(resp.error))
