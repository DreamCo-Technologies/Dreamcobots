"""Fail-closed discovery and eligibility gate for free resources and samples.

The explicit endpoint resolver performs bounded read-only HTTP verification;
injected adapters supply source records and must attach its result before the
cost, freshness, expiry, and eligibility gates can surface a resource.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterable
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

logger = logging.getLogger(__name__)

# Only aggregators whose records can be cross-checked against official source
# references are accepted. Additions require code review and source verification.
OFFICIAL_PROVIDER_DOMAINS = {
    "open-meteo": "open-meteo.com",
    "noaa-weather": "weather.gov",
    "aws": "aws.amazon.com",
    "google-cloud": "cloud.google.com",
    "microsoft-azure": "azure.microsoft.com",
    "cloudflare": "cloudflare.com",
    "confluent": "confluent.io",
    "pinecone": "pinecone.io",
    "algolia": "algolia.com",
    "elevenlabs": "elevenlabs.io",
    "jetbrains": "jetbrains.com",
    "twilio": "twilio.com",
    "sovereign-tech-fund": "sovereign.tech",
    "nlnet": "nlnet.nl",
    "numfocus": "numfocus.org",
    "openssf": "openssf.org",
    "world-bank": "worldbank.org",
    "imf": "imf.org",
    "who": "who.int",
    "fred": "stlouisfed.org",
    "rest-countries": "restcountries.com",
    "coingecko": "coingecko.com",
    "mapbox": "mapbox.com",
    "unsplash": "unsplash.com",
    "tmdb": "themoviedb.org",
    "jsonplaceholder": "jsonplaceholder.typicode.com",
    "grants-gov": "grants.gov",
    "sam-gov": "sam.gov",
    "usajobs": "usajobs.gov",
}
TRUSTED_AGGREGATOR_DOMAINS = frozenset(
    {
        "grants.gov",
        "sam.gov",
        "usajobs.gov",
        "europa.eu",
    }
)
SHORTENER_DOMAINS = frozenset(
    {
        "bit.ly",
        "tinyurl.com",
        "t.co",
        "goo.gl",
        "ow.ly",
        "buff.ly",
        "rebrand.ly",
        "cutt.ly",
        "shorturl.at",
    }
)
REDIRECT_KEYS = frozenset(
    {
        "url",
        "u",
        "redirect",
        "redirect_url",
        "target",
        "dest",
        "destination",
        "aff",
        "affiliate",
        "ref",
        "referrer",
    }
)
VALID_VALUE_TYPES = frozenset(
    {
        "ongoing_free_tier",
        "free_trial",
        "verified_free_sample",
        "open_source",
        "grant",
        "credit_program",
        "educational_asset",
        "dataset",
        "evaluation_kit",
    }
)
VALID_STATUS = frozenset({"open", "rolling", "closed", "unverified"})


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return (
            parsed.replace(tzinfo=UTC)
            if parsed.tzinfo is None
            else parsed.astimezone(UTC)
        )
    except ValueError:
        return None


def _host(value: Any) -> str | None:
    try:
        parsed = urlparse(str(value))
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            return None
        host = parsed.hostname.lower().rstrip(".")
        if host in SHORTENER_DOMAINS or any(
            host.endswith("." + item) for item in SHORTENER_DOMAINS
        ):
            return None
        if parsed.port not in (None, 443):
            return None
        if any(key.lower() in REDIRECT_KEYS for key in parse_qs(parsed.query)):
            return None
        if parsed.path.lower().startswith(("/redirect", "/out", "/click", "/go/")):
            return None
        return host
    except (TypeError, ValueError):
        return None


def _same_domain(host: str, domain: str) -> bool:
    normalized = domain.lower().strip().rstrip(".")
    return bool(normalized) and (host == normalized or host.endswith("." + normalized))


class _SameDomainRedirectHandler(HTTPRedirectHandler):
    def __init__(self, expected_domain: str):
        super().__init__()
        self.expected_domain = expected_domain

    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> Any:
        destination = _host(newurl)
        if destination is None or not _same_domain(destination, self.expected_domain):
            raise HTTPError(
                newurl, code, "redirect left reviewed provider domain", headers, fp
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _fetch_same_domain(
    url: str, expected_domain: str, *, timeout_seconds: int, opener: Any = None
) -> tuple[int, str]:
    user_agent = os.environ.get(
        "MONEY_OS_HTTP_USER_AGENT", "DreamCo-MoneyOS-ResourceVerifier/1.0"
    )
    request = Request(
        url,
        headers={"User-Agent": user_agent, "Accept": "application/json,text/html,*/*"},
        method="GET",
    )
    fetch = opener or build_opener(_SameDomainRedirectHandler(expected_domain)).open
    response = fetch(request, timeout=max(1, min(int(timeout_seconds), 20)))
    try:
        status_value = getattr(response, "status", None)
        if status_value is None:
            status_value = response.getcode()
        status = int(status_value)
        final_url = str(response.geturl())
    finally:
        response.close()
    final_host = _host(final_url)
    if final_host is None or not _same_domain(final_host, expected_domain):
        raise ValueError("final redirect destination left the reviewed provider domain")
    if not 200 <= status < 300:
        raise ValueError(f"official source returned HTTP {status}")
    return status, final_url


def resolve_official_endpoint(
    resource: dict[str, Any],
    *,
    timeout_seconds: int = 10,
    opener: Any = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Resolve both the provider URL and its terms URL on the same allowlisted domain.

    The redirect handler validates each destination BEFORE issuing the redirected
    request, preventing an allowlisted URL from being used as an SSRF hop.
    """
    result = deepcopy(resource) if isinstance(resource, dict) else {}
    provider = result.get("provider_id")
    expected = (
        OFFICIAL_PROVIDER_DOMAINS.get(provider) if isinstance(provider, str) else None
    )
    checked_at = now or datetime.now(UTC)
    checked_at = (
        checked_at.replace(tzinfo=UTC)
        if checked_at.tzinfo is None
        else checked_at.astimezone(UTC)
    )
    stamp = checked_at.isoformat().replace("+00:00", "Z")
    official_host = _host(result.get("official_url"))
    if (
        official_host is None
        or not expected
        or not _same_domain(official_host, expected)
    ):
        result.update(
            {
                "http_status": None,
                "resolved_url": None,
                "resolution_error": "source URL is not on a reviewed official provider domain",
            }
        )
        return result
    try:
        status, final_url = _fetch_same_domain(
            str(result["official_url"]),
            expected,
            timeout_seconds=timeout_seconds,
            opener=opener,
        )
        result.update(
            {"http_status": status, "resolved_url": final_url, "last_checked_at": stamp}
        )
        result.pop("resolution_error", None)
    except Exception as exc:  # noqa: BLE001
        # The failure is reported in the returned result.
        result.update(
            {
                "http_status": None,
                "resolved_url": None,
                "last_checked_at": stamp,
                "resolution_error": str(exc)[:300],
            }
        )
        return result
    api_url = result.get("api_base_url")
    if api_url:
        api_host = _host(api_url)
        if api_host is None or not _same_domain(api_host, expected):
            result.update(
                {
                    "api_http_status": None,
                    "api_resolved_url": None,
                    "api_resolution_error": "API endpoint is not on the reviewed provider domain",
                }
            )
        else:
            try:
                api_status, api_final = _fetch_same_domain(
                    str(api_url),
                    expected,
                    timeout_seconds=timeout_seconds,
                    opener=opener,
                )
                result.update(
                    {
                        "api_http_status": api_status,
                        "api_resolved_url": api_final,
                        "api_checked_at": stamp,
                    }
                )
                result.pop("api_resolution_error", None)
            except Exception as exc:  # noqa: BLE001
                # The failure is reported in the returned result.
                result.update(
                    {
                        "api_http_status": None,
                        "api_resolved_url": None,
                        "api_checked_at": stamp,
                        "api_resolution_error": str(exc)[:300],
                    }
                )
    terms_host = _host(result.get("terms_source_url"))
    if terms_host is None or not _same_domain(terms_host, expected):
        result.update(
            {
                "terms_http_status": None,
                "terms_resolved_url": None,
                "terms_resolution_error": "terms URL is not on the reviewed official provider domain",
            }
        )
        return result
    try:
        terms_status, terms_final = _fetch_same_domain(
            str(result["terms_source_url"]),
            expected,
            timeout_seconds=timeout_seconds,
            opener=opener,
        )
        result.update(
            {
                "terms_http_status": terms_status,
                "terms_resolved_url": terms_final,
                "terms_checked_at": stamp,
            }
        )
        result.pop("terms_resolution_error", None)
    except Exception as exc:  # noqa: BLE001
        # The failure is reported in the returned result.
        result.update(
            {
                "terms_http_status": None,
                "terms_resolved_url": None,
                "terms_checked_at": stamp,
                "terms_resolution_error": str(exc)[:300],
            }
        )
    return result


def _deadline_state(deadline: Any, now: datetime) -> tuple[str, date | None]:
    if deadline == "rolling":
        return "rolling", None
    if not isinstance(deadline, str):
        return "unverified", None
    try:
        expiry = date.fromisoformat(deadline)
    except ValueError:
        return "unverified", None
    return ("closed" if expiry < now.date() else "open"), expiry


def validate_free_resource(resource: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(resource, dict):
        return ["resource must be an object"]
    for key in ("resource_id", "title", "category"):
        if not isinstance(resource.get(key), str) or not resource[key].strip():
            errors.append(f"{key} is required")
    host = _host(resource.get("official_url"))
    if host is None:
        errors.append(
            "official_url must be a canonical HTTPS URL, not a shortener or redirect"
        )
    provider_id = resource.get("provider_id")
    official_domain = resource.get("official_domain")
    expected_domain = (
        OFFICIAL_PROVIDER_DOMAINS.get(provider_id)
        if isinstance(provider_id, str)
        else None
    )
    direct_ok = bool(
        expected_domain
        and isinstance(official_domain, str)
        and official_domain.lower() == expected_domain
        and host is not None
        and _same_domain(host, expected_domain)
    )
    aggregator_url = resource.get("verified_aggregator_url")
    aggregator_host = _host(aggregator_url) if aggregator_url else None
    aggregator_ok = bool(
        direct_ok
        and aggregator_host
        and any(_same_domain(aggregator_host, d) for d in TRUSTED_AGGREGATOR_DOMAINS)
    )
    if not direct_ok:
        errors.append(
            "provider_id and official_domain must match the reviewed provider-domain registry and official_url host"
        )
    resolved_host = _host(resource.get("resolved_url"))
    if (
        resolved_host is None
        or not expected_domain
        or not _same_domain(resolved_host, expected_domain)
    ):
        errors.append(
            "resolved_url must prove the final HTTP destination remains on the reviewed provider domain"
        )
    http_status = resource.get("http_status")
    if (
        not isinstance(http_status, int)
        or isinstance(http_status, bool)
        or not 200 <= http_status < 300
    ):
        errors.append(
            "http_status must be a successful 2xx response from the resolved official URL"
        )
    if resource.get("verified_aggregator_url") and not aggregator_ok:
        errors.append(
            "verified_aggregator_url must use an explicitly trusted aggregator domain"
        )
    if resource.get("api_base_url") is not None:
        api_host = _host(resource.get("api_base_url"))
        if (
            api_host is None
            or not expected_domain
            or not _same_domain(api_host, expected_domain)
        ):
            errors.append("api_base_url must remain on the reviewed provider domain")
    if resource.get("value_type") not in VALID_VALUE_TYPES:
        errors.append("value_type is not supported")
    if resource.get("status") not in VALID_STATUS:
        errors.append("status must be open, rolling, closed, or unverified")
    if not isinstance(resource.get("requires_credit_card"), bool):
        errors.append("requires_credit_card must be explicit")
    if not isinstance(resource.get("requires_api_key"), bool):
        errors.append("requires_api_key must be explicit")
    if not isinstance(resource.get("requires_account"), bool):
        errors.append("requires_account must be explicit")
    shipping = resource.get("shipping_cost_usd")
    if (
        not isinstance(shipping, (int, float))
        or isinstance(shipping, bool)
        or shipping < 0
    ):
        errors.append("shipping_cost_usd must be a non-negative number")
    if not isinstance(resource.get("auto_renews_paid"), bool):
        errors.append("auto_renews_paid must be explicit")
    if not isinstance(resource.get("commercial_use_allowed"), bool):
        errors.append(
            "commercial_use_allowed must explicitly disclose commercial-use rights"
        )
    terms_url = _host(resource.get("terms_source_url"))
    terms_resolved_host = _host(resource.get("terms_resolved_url"))
    terms_status = resource.get("terms_http_status")
    terms_checked = _parse_datetime(resource.get("terms_checked_at"))
    if (
        terms_url is None
        or not expected_domain
        or not _same_domain(terms_url, expected_domain)
    ):
        errors.append("terms_source_url must be on the reviewed provider domain")
    if (
        terms_resolved_host is None
        or not expected_domain
        or not _same_domain(terms_resolved_host, expected_domain)
    ):
        errors.append(
            "terms_resolved_url must prove the terms page stayed on the reviewed provider domain"
        )
    if (
        not isinstance(terms_status, int)
        or isinstance(terms_status, bool)
        or not 200 <= terms_status < 300
    ):
        errors.append("terms_http_status must be a successful 2xx response")
    if terms_checked is None:
        errors.append("terms_checked_at must be an ISO-8601 timestamp")
    if resource.get("api_base_url"):
        api_resolved_host = _host(resource.get("api_resolved_url"))
        api_status = resource.get("api_http_status")
        api_checked = _parse_datetime(resource.get("api_checked_at"))
        if (
            api_resolved_host is None
            or not expected_domain
            or not _same_domain(api_resolved_host, expected_domain)
        ):
            errors.append(
                "api_resolved_url must prove the API endpoint stayed on the reviewed provider domain"
            )
        if (
            not isinstance(api_status, int)
            or isinstance(api_status, bool)
            or not 200 <= api_status < 300
        ):
            errors.append("api_http_status must be a successful 2xx response")
        if api_checked is None:
            errors.append("api_checked_at must be an ISO-8601 timestamp")
    if (
        not isinstance(resource.get("terms_summary"), str)
        or not resource["terms_summary"].strip()
    ):
        errors.append("terms_summary is required")
    disclosures = resource.get("required_disclosures")
    if not isinstance(disclosures, list) or any(
        not isinstance(x, str) or not x.strip() for x in disclosures
    ):
        errors.append("required_disclosures must be an explicit list")
    eligibility = resource.get("eligibility")
    if (
        not isinstance(eligibility, list)
        or not eligibility
        or any(not isinstance(x, str) or not x.strip() for x in eligibility)
    ):
        errors.append("eligibility must contain explicit eligibility tags")
    uses = resource.get("use_case_tags")
    if not isinstance(uses, list) or any(
        not isinstance(x, str) or not x.strip() for x in uses
    ):
        errors.append("use_case_tags must be a list of strings")
    checked = _parse_datetime(resource.get("last_checked_at"))
    if checked is None:
        errors.append("last_checked_at must be an ISO-8601 timestamp")
    terms_reviewed = _parse_datetime(resource.get("terms_reviewed_at"))
    if terms_reviewed is None:
        errors.append(
            "terms_reviewed_at must identify when cost and eligibility terms were reviewed"
        )
    if resource.get("deadline") != "rolling":
        try:
            date.fromisoformat(resource.get("deadline", ""))
        except (TypeError, ValueError):
            errors.append("deadline must be rolling or an ISO date")
    return errors


def evaluate_free_resource(
    resource: dict[str, Any],
    *,
    user_eligibility_tags: Iterable[str],
    now: datetime | None = None,
    max_age_days: int = 7,
    commercial_use_required: bool = False,
) -> dict[str, Any]:
    """Return a normalized resource with computed cost, freshness, and visibility.

    Caller-supplied status/is_truly_free/verified flags are never trusted.
    A card-required trial is never described as 100% free.
    """
    result = (
        deepcopy(resource) if isinstance(resource, dict) else {"_invalid_input": True}
    )
    current = now or datetime.now(UTC)
    current = (
        current.replace(tzinfo=UTC)
        if current.tzinfo is None
        else current.astimezone(UTC)
    )
    errors = validate_free_resource(result)
    checked = _parse_datetime(result.get("last_checked_at"))
    terms_reviewed = _parse_datetime(result.get("terms_reviewed_at"))
    terms_checked = _parse_datetime(result.get("terms_checked_at"))
    api_checked = (
        _parse_datetime(result.get("api_checked_at"))
        if result.get("api_base_url")
        else None
    )
    endpoint_fresh = (
        checked is not None
        and checked <= current + timedelta(minutes=5)
        and current - checked <= timedelta(days=max_age_days)
    )
    terms_endpoint_fresh = (
        terms_checked is not None
        and terms_checked <= current + timedelta(minutes=5)
        and current - terms_checked <= timedelta(days=max_age_days)
    )
    terms_fresh = (
        terms_reviewed is not None
        and terms_reviewed <= current + timedelta(minutes=5)
        and current - terms_reviewed <= timedelta(days=max_age_days)
    )
    api_fresh = not result.get("api_base_url") or (
        api_checked is not None
        and api_checked <= current + timedelta(minutes=5)
        and current - api_checked <= timedelta(days=max_age_days)
    )
    fresh = endpoint_fresh and terms_endpoint_fresh and terms_fresh and api_fresh
    deadline_status, _expiry = _deadline_state(result.get("deadline"), current)
    eligible_tags = {
        tag for tag in user_eligibility_tags if isinstance(tag, str) and tag.strip()
    }
    required_tags = (
        set(result.get("eligibility", []))
        if isinstance(result.get("eligibility"), list)
        else set()
    )
    eligible = bool(required_tags) and required_tags.issubset(eligible_tags)
    cost_valid = (
        isinstance(result.get("requires_credit_card"), bool)
        and isinstance(result.get("auto_renews_paid"), bool)
        and isinstance(result.get("shipping_cost_usd"), (int, float))
        and not isinstance(result.get("shipping_cost_usd"), bool)
        and result.get("shipping_cost_usd") == 0
    )
    truly_free = (
        not errors
        and fresh
        and deadline_status in {"open", "rolling"}
        and result.get("status") in {"open", "rolling"}
        and eligible
        and cost_valid
        and result["requires_credit_card"] is False
        and result["auto_renews_paid"] is False
        and result["value_type"]
        in {
            "ongoing_free_tier",
            "verified_free_sample",
            "open_source",
            "educational_asset",
            "dataset",
        }
    )
    source_status = result.get("status")
    if errors or source_status == "unverified":
        status = "unverified"
    elif deadline_status == "closed" or source_status == "closed":
        status = "closed"
    elif not fresh:
        status = "unverified"
    else:
        status = deadline_status
    sample_category = (
        result.get("category") in {"product_sample", "hardware_kit"}
        or result.get("value_type") == "verified_free_sample"
    )
    sample_cost_gate = not sample_category or truly_free
    commercial_eligible = result.get("commercial_use_allowed") is True
    commercial_gate = not commercial_use_required or commercial_eligible
    visible = (
        not errors
        and fresh
        and status in {"open", "rolling"}
        and eligible
        and sample_cost_gate
        and commercial_gate
    )
    reasons = list(errors)
    if sample_category and not truly_free:
        reasons.append(
            "sample is hidden unless card, auto-renewal, and shipping costs are all explicitly zero"
        )
    if commercial_use_required and not commercial_eligible:
        reasons.append(
            "provider terms do not permit commercial use; excluded from paid client fulfillment"
        )
    if not fresh:
        reasons.append(
            "endpoint or cost-terms review is stale, missing, or future-dated"
        )
    if status == "closed":
        reasons.append("deadline has expired")
    if not eligible:
        reasons.append(
            "user eligibility tags do not satisfy all required eligibility tags"
        )
    if result.get("requires_credit_card") is True:
        reasons.append("credit card required; this is not a $0 no-card resource")
    if result.get("auto_renews_paid") is True:
        reasons.append("paid auto-renewal after trial is disclosed")
    if (
        isinstance(result.get("shipping_cost_usd"), (int, float))
        and result.get("shipping_cost_usd", 0) > 0
    ):
        reasons.append("shipping or handling cost is non-zero")
    result["status"] = status
    result["is_truly_free"] = bool(truly_free)
    if result.get("value_type") == "free_trial":
        if (
            result.get("requires_credit_card") is True
            and result.get("auto_renews_paid") is True
        ):
            cost_classification = "free_trial_card_required_auto_renews"
        elif result.get("requires_credit_card") is True:
            cost_classification = "free_trial_card_required"
        elif result.get("auto_renews_paid") is True:
            cost_classification = "free_trial_auto_renews_paid"
        else:
            cost_classification = "free_trial_no_card"
    else:
        cost_classification = (
            "100_percent_free_no_card" if truly_free else "costs_or_terms_apply"
        )
    result["cost_classification"] = cost_classification
    result["last_checked_at"] = (
        checked.isoformat().replace("+00:00", "Z")
        if checked
        else result.get("last_checked_at")
    )
    result["eligibility_match"] = eligible
    result["commercial_eligible"] = commercial_eligible
    result["visible"] = visible
    result["hide_reasons"] = reasons
    result["verified_source_type"] = (
        "official"
        if direct_source_verified(result)
        else (
            "trusted_aggregator" if aggregator_source_verified(result) else "unverified"
        )
    )
    return result


def direct_source_verified(resource: dict[str, Any]) -> bool:
    provider = resource.get("provider_id")
    expected = (
        OFFICIAL_PROVIDER_DOMAINS.get(provider) if isinstance(provider, str) else None
    )
    host = _host(resource.get("official_url"))
    resolved_host = _host(resource.get("resolved_url"))
    status = resource.get("http_status")
    return bool(
        expected
        and resource.get("official_domain") == expected
        and host
        and _same_domain(host, expected)
        and resolved_host
        and _same_domain(resolved_host, expected)
        and isinstance(status, int)
        and not isinstance(status, bool)
        and 200 <= status < 300
    )


def aggregator_source_verified(resource: dict[str, Any]) -> bool:
    aggregator_host = _host(resource.get("verified_aggregator_url"))
    return bool(
        direct_source_verified(resource)
        and aggregator_host
        and any(_same_domain(aggregator_host, d) for d in TRUSTED_AGGREGATOR_DOMAINS)
    )


def resource_feed_sections(
    resources: Iterable[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Split already evaluated resources into the three user-facing feeds."""
    sections = {
        "free_software_api_credits": [],
        "free_trials_terms_apply": [],
        "active_non_dilutive_grants": [],
        "verified_zero_dollar_samples": [],
    }
    for item in resources:
        if not isinstance(item, dict) or not item.get("visible"):
            continue
        category = item.get("category")
        if category == "software_trial" or item.get("value_type") == "free_trial":
            sections["free_trials_terms_apply"].append(item)
        elif category in {
            "free_api",
            "cloud_credit",
            "ai_credit",
            "dataset",
            "educational_asset",
            "open_source_grant",
        }:
            sections["free_software_api_credits"].append(item)
        elif category in {"cash_grant", "startup_program"}:
            sections["active_non_dilutive_grants"].append(item)
        elif category in {"product_sample", "hardware_kit"} and item.get(
            "is_truly_free"
        ):
            sections["verified_zero_dollar_samples"].append(item)
    return sections


def enrich_opportunity_with_free_resources(
    card: dict[str, Any],
    resources: Iterable[dict[str, Any]],
    *,
    user_eligibility_tags: Iterable[str],
    now: datetime | None = None,
    commercial_use_required: bool = False,
) -> dict[str, Any]:
    """Attach eligible no-cost alternatives before a paid stack is selected."""
    result = deepcopy(card)
    required = (
        set(result.get("resource_use_case_tags", []))
        if isinstance(result.get("resource_use_case_tags"), list)
        else set()
    )
    eligible = scout_free_resources(
        [_StaticResourceAdapter(list(resources))],
        user_eligibility_tags=user_eligibility_tags,
        now=now,
        commercial_use_required=commercial_use_required,
    )
    matches = [
        r
        for r in eligible
        if not required or required.intersection(set(r.get("use_case_tags", [])))
    ]
    result["free_resource_alternatives"] = matches
    result["free_resource_check_performed"] = True
    result["paid_stack_selection_deferred"] = True
    result["fulfillment_stack_decision"] = {
        "strategy": "verified_free_first" if matches else "no_verified_free_match",
        "selected_free_resource_ids": [item["resource_id"] for item in matches],
        "paid_options_evaluated": False,
        "paid_spend_authorized": False,
        "requires_human_review_for_paid_alternatives": not bool(matches),
    }
    return result


class _StaticResourceAdapter:
    def __init__(self, records: list[dict[str, Any]]):
        self.records = records

    def discover(self):
        return self.records


def scout_free_resources(
    adapters: Iterable[Any],
    *,
    user_eligibility_tags: Iterable[str],
    now: datetime | None = None,
    commercial_use_required: bool = False,
) -> list[dict[str, Any]]:
    """Collect, validate, and return only eligible, fresh, open/rolling resources."""
    output: dict[str, dict[str, Any]] = {}
    for adapter in adapters:
        discover = getattr(adapter, "discover", None)
        if not callable(discover):
            continue
        try:
            records = discover()
            if not isinstance(records, (list, tuple)):
                continue
            for record in records:
                if not isinstance(record, dict):
                    continue
                evaluated = evaluate_free_resource(
                    record,
                    user_eligibility_tags=user_eligibility_tags,
                    now=now,
                    commercial_use_required=commercial_use_required,
                )
                if evaluated["visible"]:
                    output[evaluated["resource_id"]] = evaluated
        except Exception:
            logger.warning("Skipped a source adapter that failed", exc_info=True)
            continue
    return list(output.values())
