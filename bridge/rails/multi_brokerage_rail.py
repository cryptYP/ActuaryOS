"""
Multi-brokerage rail — aggregate stock positions from Alpaca, Schwab, IBKR,
and read-only brokerages (Robinhood, Fidelity, Merrill Lynch) via Plaid Investments.

Robinhood, Fidelity, and Merrill Lynch have NO public stock trading API.
Plaid Investments provides READ-ONLY portfolio views from these brokerages.
Users must connect Schwab, IBKR, or Alpaca directly for escrow execution.
"""

from __future__ import annotations

import abc
import datetime as _dt
from typing import Any, Optional

import httpx
import structlog

from blockchain.bridge.config import BlockchainConfig

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from blockchain.bridge.privacy import PrivacyLayer

log = structlog.get_logger(__name__)


def _mask(value: str, keep_start: int = 4, keep_end: int = 4) -> str:
    """Mask sensitive string: 'abcdef1234' -> 'abcd...1234'"""
    if not value or len(value) <= keep_start + keep_end:
        return "***"
    return f"{value[:keep_start]}...{value[-keep_end:]}"


# ═══════════════════════════════════════════════════════════════════════════
# Base provider
# ═══════════════════════════════════════════════════════════════════════════


class BrokerageProvider(abc.ABC):
    """Uniform interface for any brokerage data source."""

    provider_name: str = "base"
    tradeable: bool = True  # Can execute sells (False for Plaid read-only)

    @abc.abstractmethod
    async def get_positions(self, user_id: str) -> list[dict[str, Any]]:
        """Return normalised position dicts with at least:
        ticker, shares, market_value_usd, source, tradeable.
        """

    @abc.abstractmethod
    async def sell_shares(
        self, user_id: str, ticker: str, shares: float
    ) -> dict[str, Any]:
        """Execute equity escrow throughput.  Read-only providers must raise ValueError."""

    @abc.abstractmethod
    async def get_price(self, ticker: str) -> float:
        """Return the latest price for *ticker*."""

    async def close(self) -> None:  # noqa: D102
        pass


# ═══════════════════════════════════════════════════════════════════════════
# Plaid Investments provider (read-only)
# ═══════════════════════════════════════════════════════════════════════════


class PlaidInvestmentsProvider(BrokerageProvider):
    """Read-only brokerage aggregation via Plaid /investments/holdings/get.

    Supports Robinhood, Fidelity, Merrill Lynch, and any Plaid-connected
    brokerage.  Escrow execution is NOT possible — users must connect a
    tradeable broker (Alpaca, Schwab, or IBKR) for that.
    """

    provider_name: str = "plaid_investments"
    tradeable: bool = False

    _PLAID_ENVS = {
        "sandbox": "https://sandbox.plaid.com",
        "development": "https://development.plaid.com",
        "production": "https://production.plaid.com",
    }

    def __init__(
        self,
        config: BlockchainConfig,
        privacy: Optional["PrivacyLayer"] = None,
    ) -> None:
        self._config = config
        self._http: Optional[httpx.AsyncClient] = None
        self._privacy = privacy

    async def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            base = self._PLAID_ENVS.get(
                self._config.PLAID_ENV, self._PLAID_ENVS["sandbox"]
            )
            self._http = httpx.AsyncClient(base_url=base, timeout=30.0)
        return self._http

    # ── positions ────────────────────────────────────────────────────────

    async def get_positions(self, user_id: str) -> list[dict[str, Any]]:
        """Fetch holdings via Plaid Investments API."""
        plaid_body = {
            "client_id": self._config.PLAID_CLIENT_ID,
            "secret": self._config.PLAID_SECRET,
            "access_token": user_id,  # per-user Plaid access token
        }
        if self._privacy is not None:
            base = self._PLAID_ENVS.get(
                self._config.PLAID_ENV, self._PLAID_ENVS["sandbox"]
            )
            resp = await self._privacy.secure_client.post(
                f"{base}/investments/holdings/get",
                json=plaid_body,
            )
        else:
            client = await self._client()
            resp = await client.post(
                "/investments/holdings/get",
                json=plaid_body,
            )
        resp.raise_for_status()
        data = resp.json()

        # Build a security-id → ticker map
        securities: dict[str, dict[str, Any]] = {
            s["security_id"]: s for s in data.get("securities", [])
        }

        positions: list[dict[str, Any]] = []
        for h in data.get("holdings", []):
            sec = securities.get(h.get("security_id", ""), {})
            ticker = sec.get("ticker_symbol", "UNKNOWN")
            positions.append(
                {
                    "ticker": ticker,
                    "shares": float(h.get("quantity", 0)),
                    "market_value_usd": float(h.get("institution_value", 0)),
                    "cost_basis_usd": float(h.get("cost_basis", 0)),
                    "source": self.provider_name,
                    "tradeable": False,
                    "institution": h.get("institution_id", "plaid"),
                }
            )

        log.info(
            "plaid_positions_fetched",
            user_id=_mask(user_id),
            count=len(positions),
        )
        return positions

    # ── escrow (not supported) ───────────────────────────────────────────

    async def sell_shares(
        self, user_id: str, ticker: str, shares: float
    ) -> dict[str, Any]:
        raise ValueError(
            f"Cannot escrow {ticker} via Plaid Investments (read-only). "
            "Please connect Schwab, IBKR, or Alpaca for escrow execution."
        )

    # ── price ────────────────────────────────────────────────────────────

    async def get_price(self, ticker: str) -> float:
        """Plaid does not provide real-time quotes; raise so the caller
        falls back to a tradeable provider or market-data service."""
        raise NotImplementedError(
            "Plaid Investments does not provide real-time price quotes."
        )

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()


# ═══════════════════════════════════════════════════════════════════════════
# Schwab provider
# ═══════════════════════════════════════════════════════════════════════════


class SchwabProvider(BrokerageProvider):
    """Charles Schwab Trader API — OAuth 2.0 + REST.

    Auth flow:
        1. User authorises via Schwab OAuth → redirect with *code*.
        2. Call ``exchange_auth_code(code)`` to obtain access/refresh tokens.
        3. Tokens auto-refresh via ``_refresh_token()``.
    """

    provider_name: str = "schwab"
    tradeable: bool = True

    _AUTH_URL = "https://api.schwabapi.com/v1/oauth/token"
    _BASE_URL = "https://api.schwabapi.com"

    def __init__(
        self,
        config: BlockchainConfig,
        privacy: Optional["PrivacyLayer"] = None,
    ) -> None:
        self._config = config
        self._http: Optional[httpx.AsyncClient] = None
        self._privacy = privacy
        self._access_token: str = ""
        self._refresh_token_value: str = ""
        self._token_expires_at: _dt.datetime = _dt.datetime.min.replace(
            tzinfo=_dt.timezone.utc
        )

    async def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                base_url=self._BASE_URL, timeout=30.0
            )
        return self._http

    def _auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._access_token}"}

    # ── OAuth 2.0 ────────────────────────────────────────────────────────

    async def exchange_auth_code(self, code: str) -> dict[str, Any]:
        """Exchange an authorization code for access + refresh tokens."""
        client = await self._client()
        resp = await client.post(
            self._AUTH_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._config.SCHWAB_REDIRECT_URI,
                "client_id": self._config.SCHWAB_CLIENT_ID,
                "client_secret": self._config.SCHWAB_CLIENT_SECRET,
            },
        )
        resp.raise_for_status()
        tokens = resp.json()
        self._store_tokens(tokens)
        log.info("schwab_auth_code_exchanged")
        return tokens

    async def _refresh_token(self) -> None:
        """Refresh the access token using the stored refresh token."""
        if not self._refresh_token_value:
            raise ValueError("No Schwab refresh token available — re-auth required.")
        client = await self._client()
        resp = await client.post(
            self._AUTH_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": self._refresh_token_value,
                "client_id": self._config.SCHWAB_CLIENT_ID,
                "client_secret": self._config.SCHWAB_CLIENT_SECRET,
            },
        )
        resp.raise_for_status()
        self._store_tokens(resp.json())
        log.info("schwab_token_refreshed")

    async def _get_token(self) -> str:
        """Return a valid access token, refreshing if expired."""
        now = _dt.datetime.now(_dt.timezone.utc)
        if now >= self._token_expires_at:
            await self._refresh_token()
        return self._access_token

    def _store_tokens(self, data: dict[str, Any]) -> None:
        self._access_token = data["access_token"]
        self._refresh_token_value = data.get("refresh_token", self._refresh_token_value)
        expires_in = int(data.get("expires_in", 1800))
        self._token_expires_at = _dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(
            seconds=expires_in - 60  # refresh 60s early
        )

    # ── positions ────────────────────────────────────────────────────────

    async def get_positions(self, user_id: str) -> list[dict[str, Any]]:
        token = await self._get_token()
        if self._privacy is not None:
            resp = await self._privacy.secure_client.get(
                f"{self._BASE_URL}/trader/v1/accounts",
                params={"fields": "positions"},
                headers={"Authorization": f"Bearer {token}"},
            )
        else:
            client = await self._client()
            resp = await client.get(
                "/trader/v1/accounts",
                params={"fields": "positions"},
                headers={"Authorization": f"Bearer {token}"},
            )
        resp.raise_for_status()
        accounts = resp.json()

        positions: list[dict[str, Any]] = []
        for acct in accounts:
            acct_data = acct.get("securitiesAccount", {})
            for pos in acct_data.get("positions", []):
                inst = pos.get("instrument", {})
                ticker = inst.get("symbol", "UNKNOWN")
                qty = float(pos.get("longQuantity", 0)) - float(
                    pos.get("shortQuantity", 0)
                )
                mkt_val = float(pos.get("marketValue", 0))
                positions.append(
                    {
                        "ticker": ticker,
                        "shares": qty,
                        "market_value_usd": mkt_val,
                        "cost_basis_usd": float(pos.get("averagePrice", 0)) * qty,
                        "source": self.provider_name,
                        "tradeable": True,
                        "account_hash": acct_data.get("accountNumber", ""),
                    }
                )

        log.info("schwab_positions_fetched", user_id=_mask(user_id), count=len(positions))
        return positions

    # ── escrow execution ─────────────────────────────────────────────────

    async def sell_shares(
        self, user_id: str, ticker: str, shares: float
    ) -> dict[str, Any]:
        token = await self._get_token()
        auth_headers = {"Authorization": f"Bearer {token}"}

        # Get first account hash
        if self._privacy is not None:
            acct_resp = await self._privacy.secure_client.get(
                f"{self._BASE_URL}/trader/v1/accounts",
                headers=auth_headers,
            )
        else:
            client = await self._client()
            acct_resp = await client.get(
                "/trader/v1/accounts",
                headers=auth_headers,
            )
        acct_resp.raise_for_status()
        accounts = acct_resp.json()
        if not accounts:
            raise ValueError("No Schwab accounts found")
        acct_hash = accounts[0].get("securitiesAccount", {}).get(
            "accountNumber", ""
        )

        order_body = {
            "orderType": "MARKET",
            "session": "NORMAL",
            "duration": "DAY",
            "orderStrategyType": "SINGLE",
            "orderLegCollection": [
                {
                    "instruction": "SELL",
                    "quantity": shares,
                    "instrument": {
                        "symbol": ticker,
                        "assetType": "EQUITY",
                    },
                }
            ],
        }

        if self._privacy is not None:
            resp = await self._privacy.secure_client.post(
                f"{self._BASE_URL}/trader/v1/accounts/{acct_hash}/orders",
                headers=auth_headers,
                json=order_body,
            )
        else:
            resp = await client.post(
                f"/trader/v1/accounts/{acct_hash}/orders",
                headers=auth_headers,
                json=order_body,
            )
        resp.raise_for_status()

        # Schwab returns 201 with Location header; no JSON body on success
        order_id = resp.headers.get("Location", "").rsplit("/", 1)[-1] or "pending"
        order = {"id": order_id, "status": "submitted", "provider": self.provider_name}

        log.info(
            "schwab_sell_order",
            ticker=_mask(ticker, 2, 0),
            order_id=order_id,
        )
        log.info("schwab_sell_quantity", shares=shares)
        return order

    # ── price ────────────────────────────────────────────────────────────

    async def get_price(self, ticker: str) -> float:
        token = await self._get_token()
        if self._privacy is not None:
            resp = await self._privacy.secure_client.get(
                f"{self._BASE_URL}/marketdata/v1/quotes",
                params={"symbols": ticker},
                headers={"Authorization": f"Bearer {token}"},
            )
        else:
            client = await self._client()
            resp = await client.get(
                f"/marketdata/v1/quotes",
                params={"symbols": ticker},
                headers={"Authorization": f"Bearer {token}"},
            )
        resp.raise_for_status()
        quotes = resp.json()
        quote = quotes.get(ticker, {}).get("quote", {})
        price = float(quote.get("lastPrice", 0))
        if price <= 0:
            raise ValueError(f"No Schwab quote available for {ticker}")
        return price

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()


# ═══════════════════════════════════════════════════════════════════════════
# Interactive Brokers provider
# ═══════════════════════════════════════════════════════════════════════════


class IBKRProvider(BrokerageProvider):
    """Interactive Brokers Client Portal REST API.

    Requires the IBKR Client Portal Gateway running locally or on a server.
    Endpoints hit the gateway at ``IBKR_GATEWAY_URL``.
    """

    provider_name: str = "ibkr"
    tradeable: bool = True

    def __init__(
        self,
        config: BlockchainConfig,
        privacy: Optional["PrivacyLayer"] = None,
    ) -> None:
        self._config = config
        self._http: Optional[httpx.AsyncClient] = None
        self._privacy = privacy

    async def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            base = self._config.IBKR_GATEWAY_URL or "https://localhost:5000/v1/api"
            # Use configured CA bundle for IBKR gateway's self-signed cert.
            # If IBKR_CA_BUNDLE is set, use that path; otherwise use system default.
            # NEVER disable TLS verification entirely (verify=False).
            verify: str | bool = self._config.IBKR_CA_BUNDLE or True
            self._http = httpx.AsyncClient(
                base_url=base,
                timeout=30.0,
                verify=verify,
            )
        return self._http

    @property
    def _account_id(self) -> str:
        if not self._config.IBKR_ACCOUNT_ID:
            raise ValueError("IBKR_ACCOUNT_ID is not configured")
        return self._config.IBKR_ACCOUNT_ID

    # ── positions ────────────────────────────────────────────────────────

    async def get_positions(self, user_id: str) -> list[dict[str, Any]]:
        if self._privacy is not None:
            base = self._config.IBKR_GATEWAY_URL or "https://localhost:5000/v1/api"
            resp = await self._privacy.secure_client.get(
                f"{base}/portfolio/{self._account_id}/positions/0",
            )
        else:
            client = await self._client()
            resp = await client.get(f"/portfolio/{self._account_id}/positions/0")
        resp.raise_for_status()
        raw_positions = resp.json()

        positions: list[dict[str, Any]] = []
        for pos in raw_positions:
            ticker = pos.get("ticker", pos.get("contractDesc", "UNKNOWN"))
            positions.append(
                {
                    "ticker": ticker,
                    "shares": float(pos.get("position", 0)),
                    "market_value_usd": float(pos.get("mktValue", 0)),
                    "cost_basis_usd": float(pos.get("avgCost", 0))
                    * float(pos.get("position", 0)),
                    "source": self.provider_name,
                    "tradeable": True,
                    "conid": pos.get("conid"),
                }
            )

        log.info("ibkr_positions_fetched", user_id=_mask(user_id), count=len(positions))
        return positions

    # ── contract lookup ──────────────────────────────────────────────────

    async def _resolve_conid(self, ticker: str) -> int:
        """Resolve a ticker symbol to an IBKR contract ID via secdef/search."""
        if self._privacy is not None:
            base = self._config.IBKR_GATEWAY_URL or "https://localhost:5000/v1/api"
            resp = await self._privacy.secure_client.get(
                f"{base}/iserver/secdef/search",
                params={"symbol": ticker},
            )
        else:
            client = await self._client()
            resp = await client.get(
                "/iserver/secdef/search",
                params={"symbol": ticker},
            )
        resp.raise_for_status()
        results = resp.json()
        if not results:
            raise ValueError(f"No IBKR contract found for {ticker}")
        # First result, first section
        entry = results[0]
        conid = entry.get("conid")
        if conid is None:
            # Some responses nest under "sections"
            sections = entry.get("sections", [])
            if sections:
                conid = sections[0].get("conid")
        if conid is None:
            raise ValueError(f"Could not resolve IBKR conid for {ticker}")
        return int(conid)

    # ── escrow execution ─────────────────────────────────────────────────

    async def sell_shares(
        self, user_id: str, ticker: str, shares: float
    ) -> dict[str, Any]:
        conid = await self._resolve_conid(ticker)
        order_body = {
            "orders": [
                {
                    "conid": conid,
                    "orderType": "MKT",
                    "side": "SELL",
                    "quantity": shares,
                    "tif": "DAY",
                }
            ]
        }

        if self._privacy is not None:
            base = self._config.IBKR_GATEWAY_URL or "https://localhost:5000/v1/api"
            resp = await self._privacy.secure_client.post(
                f"{base}/iserver/account/{self._account_id}/orders",
                json=order_body,
            )
        else:
            client = await self._client()
            resp = await client.post(
                f"/iserver/account/{self._account_id}/orders",
                json=order_body,
            )
        resp.raise_for_status()
        result = resp.json()

        # IBKR may return a confirmation prompt; handle the first entry
        order_data = result[0] if isinstance(result, list) and result else result
        order_id = order_data.get("order_id", order_data.get("id", "pending"))

        log.info(
            "ibkr_sell_order",
            ticker=_mask(ticker, 2, 0),
            conid=conid,
            order_id=order_id,
        )
        log.info("ibkr_sell_quantity", shares=shares)
        return {
            "id": str(order_id),
            "status": "submitted",
            "provider": self.provider_name,
            "conid": conid,
        }

    # ── price ────────────────────────────────────────────────────────────

    async def get_price(self, ticker: str) -> float:
        conid = await self._resolve_conid(ticker)
        if self._privacy is not None:
            base = self._config.IBKR_GATEWAY_URL or "https://localhost:5000/v1/api"
            resp = await self._privacy.secure_client.get(
                f"{base}/iserver/marketdata/snapshot",
                params={"conids": str(conid), "fields": "31"},
            )
        else:
            client = await self._client()
            resp = await client.get(
                "/iserver/marketdata/snapshot",
                params={"conids": str(conid), "fields": "31"},  # 31 = last price
            )
        resp.raise_for_status()
        data = resp.json()
        if not data:
            raise ValueError(f"No IBKR market data for {ticker}")
        price = float(data[0].get("31", 0))
        if price <= 0:
            raise ValueError(f"No IBKR price available for {ticker} (conid={conid})")
        return price

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()


# ═══════════════════════════════════════════════════════════════════════════
# Multi-brokerage aggregation rail
# ═══════════════════════════════════════════════════════════════════════════


class MultiBrokerageRail:
    """Aggregates positions across multiple brokerage providers.

    - Deduplicates holdings: if the same ticker appears from both a read-only
      source (Plaid) and a tradeable source (Schwab/IBKR/Alpaca), the
      tradeable entry wins.
    - Routes escrow orders to the correct provider based on position source.
    """

    def __init__(
        self,
        config: BlockchainConfig,
        privacy: Optional["PrivacyLayer"] = None,
    ) -> None:
        self._config = config
        self._privacy = privacy
        self._providers: dict[str, BrokerageProvider] = {}

    # ── provider management ──────────────────────────────────────────────

    def register_provider(self, provider: BrokerageProvider) -> None:
        """Register a brokerage provider by its name."""
        self._providers[provider.provider_name] = provider
        log.info("provider_registered", provider=provider.provider_name)

    def get_provider(self, name: str) -> BrokerageProvider:
        """Return a registered provider by name."""
        provider = self._providers.get(name)
        if provider is None:
            raise ValueError(
                f"Provider '{name}' not registered. "
                f"Available: {list(self._providers.keys())}"
            )
        return provider

    # ── aggregated positions ─────────────────────────────────────────────

    async def get_all_positions(self, user_id: str) -> list[dict[str, Any]]:
        """Fetch and merge positions from every registered provider.

        Deduplication: if the same ticker appears from both a read-only and a
        tradeable provider, the tradeable entry is preferred so the user can
        act on it.

        FIX: All providers are now fetched in parallel via asyncio.gather()
        instead of sequentially.  With 3 providers this saves ~400-500ms.
        """
        import asyncio

        # FIX: Fetch from all providers in parallel
        provider_names = list(self._providers.keys())
        provider_instances = list(self._providers.values())

        provider_results = await asyncio.gather(
            *[p.get_positions(user_id) for p in provider_instances],
            return_exceptions=True,
        )

        # ticker → best position (tradeable preferred)
        merged: dict[str, dict[str, Any]] = {}

        for name, result in zip(provider_names, provider_results):
            if isinstance(result, Exception):
                log.warning(
                    "provider_positions_failed",
                    provider=name,
                    exc_info=True,
                )
                continue

            for pos in result:
                ticker = pos.get("ticker", "UNKNOWN")
                existing = merged.get(ticker)

                if existing is None:
                    merged[ticker] = pos
                elif pos.get("tradeable") and not existing.get("tradeable"):
                    # Tradeable source wins over read-only
                    merged[ticker] = pos
                # else: keep existing (first tradeable source wins)

        positions = list(merged.values())
        log.info(
            "multi_brokerage_positions",
            user_id=_mask(user_id),
            total=len(positions),
            providers=provider_names,
        )
        return positions

    # ── escrow routing ───────────────────────────────────────────────────

    async def sell_shares(
        self,
        user_id: str,
        ticker: str,
        shares: float,
        source: Optional[str] = None,
    ) -> dict[str, Any]:
        """Route an escrow order to the correct provider.

        If *source* is provided, use that provider directly.  Otherwise,
        look up the ticker in current positions and route to the first
        tradeable provider that holds it.
        """
        if source:
            provider = self.get_provider(source)
            if not provider.tradeable:
                raise ValueError(
                    f"Provider '{source}' is read-only (e.g. Plaid). "
                    "Connect Schwab, IBKR, or Alpaca for escrow execution."
                )
            return await provider.sell_shares(user_id, ticker, shares)

        # Auto-route: find a tradeable provider holding this ticker
        for name, provider in self._providers.items():
            if not provider.tradeable:
                continue
            try:
                positions = await provider.get_positions(user_id)
                for pos in positions:
                    if pos.get("ticker", "").upper() == ticker.upper():
                        log.info(
                            "escrow_auto_routed",
                            ticker=ticker,
                            provider=name,
                        )
                        return await provider.sell_shares(user_id, ticker, shares)
            except Exception:
                log.warning(
                    "escrow_route_provider_failed",
                    provider=name,
                    ticker=ticker,
                    exc_info=True,
                )
                continue

        raise ValueError(
            f"No tradeable provider holds {ticker}. "
            "Connect Schwab, IBKR, or Alpaca to escrow this position."
        )

    # ── price (best-effort across providers) ─────────────────────────────

    async def get_price(self, ticker: str) -> float:
        """Return the price from the first provider that can quote it."""
        errors: list[str] = []
        for name, provider in self._providers.items():
            try:
                return await provider.get_price(ticker)
            except Exception as exc:
                errors.append(f"{name}: {exc}")
                continue
        raise ValueError(
            f"No provider could quote {ticker}. Errors: {'; '.join(errors)}"
        )

    # ── lifecycle ────────────────────────────────────────────────────────

    async def close(self) -> None:
        """Shut down all provider HTTP clients."""
        for provider in self._providers.values():
            try:
                await provider.close()
            except Exception:
                log.warning(
                    "provider_close_failed",
                    provider=provider.provider_name,
                    exc_info=True,
                )
