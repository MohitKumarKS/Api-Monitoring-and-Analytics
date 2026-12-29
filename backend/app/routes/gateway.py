import time
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import config
from app.core.gateway_auth import resolve_gateway_caller
from app.database import get_db, utcnow
from app.models.log import Log
from app.models.settings import Settings
from app.services.proxy_service import forward_request
from app.services.rate_limiter import compute_risk, maybe_create_alert
from app.services.redis_limiter import check_rate_limit
from app.services.ssrf import SSRFBlockedError

router = APIRouter(prefix="/gateway", tags=["gateway"])

_ALLOWED_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]


def _extract_client_ip(request: Request) -> str:
    if config.TRUST_PROXY_HEADERS:
        forwarded_for = request.headers.get("x-forwarded-for", "")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


def _rate_limit_response(
    *,
    db: Session,
    api,
    api_key,
    current_user,
    logged_path: str,
    method: str,
    client_ip: str,
    decision,
    reason: str,
    block_threshold: float,
    warning_threshold: float,
    alerts_enabled: bool,
):
    if api_key is not None:
        api_key.last_used_at = utcnow()

    if decision.service_unavailable:
        return JSONResponse(
            status_code=503,
            content={"detail": "Rate limiting backend unavailable."},
            headers={
                "Retry-After": str(decision.retry_after_seconds),
                "X-RateLimit-Backend": decision.backend,
            },
        )

    db.add(
        Log(
            api_id=api.id,
            api_key_id=api_key.id if api_key else None,
            endpoint=logged_path,
            method=method,
            status_code=429,
            response_time=0,
            ip_address=client_ip,
            region="Gateway",
            risk_score=max(block_threshold, 70.0),
            risk_reason=reason,
            is_simulated=False,
            source="gateway",
            timestamp=utcnow(),
        )
    )
    db.commit()
    maybe_create_alert(
        db=db,
        risk_score=max(block_threshold, 70.0),
        risk_reason=reason,
        api_name=api.name,
        ip_address=client_ip,
        user_id=current_user.id,
        api_id=api.id,
        warning_threshold=warning_threshold,
        block_threshold=block_threshold,
        alerts_enabled=alerts_enabled,
    )
    return JSONResponse(
        status_code=429,
        content={"detail": reason},
        headers={
            "X-RateLimit-Limit": str(decision.limit),
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Backend": decision.backend,
            "Retry-After": str(max(1, decision.retry_after_seconds)),
        },
    )


@router.api_route("/{api_id}", methods=_ALLOWED_METHODS, include_in_schema=False)
@router.api_route("/{api_id}/{path:path}", methods=_ALLOWED_METHODS, include_in_schema=True)
async def proxy_gateway(
    api_id: int,
    request: Request,
    path: str = "",
    db: Session = Depends(get_db),
):
    """
    Authenticated reverse-proxy gateway route.

    Defense layers executed before contacting the upstream service:
      1. Authentication (per-API X-API-Key OR owner Bearer JWT)
      2. Per-API-key RPM limit (atomic Redis Lua script or explicit outage policy)
      3. Per-API global RPM limit (atomic Redis Lua script or explicit outage policy)
      4. Deterministic IP risk scoring engine (blocks at user's alert_threshold)
      5. SSRF validation, IP pinning (HTTP), redirect denial, header redaction
    """
    caller = resolve_gateway_caller(api_id, request, db)
    api = caller.api
    current_user = caller.user
    api_key = caller.api_key
    client_ip = _extract_client_ip(request)
    logged_path = f"/{path.lstrip('/')}" if path else "/"

    user_settings = (
        db.query(Settings).filter(Settings.user_id == current_user.id).first()
    )
    block_threshold = (
        user_settings.alert_threshold if user_settings else config.RISK_BLOCK_THRESHOLD
    )
    warning_threshold = min(config.RISK_WARNING_THRESHOLD, max(0.0, block_threshold - 1))
    alerts_enabled = user_settings.alerts_enabled if user_settings else True

    rate_limit_headers: dict[str, str] = {}
    window_start = utcnow() - timedelta(seconds=60)

    # Layer 2: Per-API-key RPM limit
    if api_key is not None:
        key_decision = check_rate_limit(
            key=f"rl:key:{api_key.id}",
            limit=api_key.rate_limit_rpm,
            window_seconds=60,
            db_count_fn=lambda: (
                db.query(func.count(Log.id))
                .filter(
                    Log.api_key_id == api_key.id,
                    Log.timestamp >= window_start,
                    Log.status_code != 429,
                    Log.is_simulated.is_(False),
                )
                .scalar()
                or 0
            ),
        )
        if not key_decision.allowed:
            return _rate_limit_response(
                db=db,
                api=api,
                api_key=api_key,
                current_user=current_user,
                logged_path=logged_path,
                method=request.method,
                client_ip=client_ip,
                decision=key_decision,
                reason="API key rate limit exceeded",
                block_threshold=block_threshold,
                warning_threshold=warning_threshold,
                alerts_enabled=alerts_enabled,
            )
        rate_limit_headers = {
            "X-RateLimit-Limit": str(key_decision.limit),
            "X-RateLimit-Remaining": str(key_decision.remaining),
            "X-RateLimit-Backend": key_decision.backend,
        }

    # Layer 3: Per-API global RPM limit
    api_rpm = api.rate_limit_rpm or config.DEFAULT_API_RATE_LIMIT_RPM
    api_decision = check_rate_limit(
        key=f"rl:api:{api.id}",
        limit=api_rpm,
        window_seconds=60,
        db_count_fn=lambda: (
            db.query(func.count(Log.id))
            .filter(
                Log.api_id == api.id,
                Log.timestamp >= window_start,
                Log.status_code != 429,
                Log.is_simulated.is_(False),
                Log.source == "gateway",
            )
            .scalar()
            or 0
        ),
    )
    if not api_decision.allowed:
        return _rate_limit_response(
            db=db,
            api=api,
            api_key=api_key,
            current_user=current_user,
            logged_path=logged_path,
            method=request.method,
            client_ip=client_ip,
            decision=api_decision,
            reason="API rate limit exceeded",
            block_threshold=block_threshold,
            warning_threshold=warning_threshold,
            alerts_enabled=alerts_enabled,
        )
    if not rate_limit_headers:
        rate_limit_headers = {
            "X-RateLimit-Limit": str(api_decision.limit),
            "X-RateLimit-Remaining": str(api_decision.remaining),
            "X-RateLimit-Backend": api_decision.backend,
        }

    # Layer 4: Pre-flight IP risk check BEFORE contacting upstream
    pre_start = time.perf_counter()
    pre_risk, pre_reason = compute_risk(db, api.id, client_ip, status_code=200)
    if pre_risk >= block_threshold:
        elapsed_ms = max(0, int((time.perf_counter() - pre_start) * 1000))
        if api_key is not None:
            api_key.last_used_at = utcnow()
        db.add(
            Log(
                api_id=api.id,
                api_key_id=api_key.id if api_key else None,
                endpoint=logged_path,
                method=request.method,
                status_code=429,
                response_time=elapsed_ms,
                ip_address=client_ip,
                region="Gateway",
                risk_score=pre_risk,
                risk_reason=pre_reason,
                is_simulated=False,
                source="gateway",
                timestamp=utcnow(),
            )
        )
        db.commit()
        maybe_create_alert(
            db=db,
            risk_score=pre_risk,
            risk_reason=pre_reason,
            api_name=api.name,
            ip_address=client_ip,
            user_id=current_user.id,
            api_id=api.id,
            warning_threshold=warning_threshold,
            block_threshold=block_threshold,
            alerts_enabled=alerts_enabled,
        )
        return JSONResponse(
            status_code=429,
            content={
                "detail": "Request blocked by API Sentinel rate limiter.",
                "risk_score": pre_risk,
                "risk_reason": pre_reason,
            },
            headers={
                "X-Gateway-Latency-Ms": str(elapsed_ms),
                "X-Gateway-Risk-Score": f"{pre_risk:.1f}",
                **rate_limit_headers,
            },
        )

    # Layer 5: Enforce body size guard & forward upstream safely
    body = await request.body()
    if len(body) > config.GATEWAY_MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="Request payload too large.")

    timeout = min(float(api.timeout_seconds or config.GATEWAY_TIMEOUT_SECONDS), 60.0)
    try:
        result = await forward_request(
            method=request.method,
            base_url=api.base_url,
            subpath=path,
            query_params=dict(request.query_params),
            headers=dict(request.headers),
            body=body,
            timeout_seconds=timeout,
        )
    except SSRFBlockedError as exc:
        raise HTTPException(status_code=403, detail=str(exc))

    # Re-evaluate risk with actual upstream status code
    risk_score, risk_reason = compute_risk(
        db, api.id, client_ip, status_code=result.status_code
    )

    if api_key is not None:
        api_key.last_used_at = utcnow()

    db.add(
        Log(
            api_id=api.id,
            api_key_id=api_key.id if api_key else None,
            endpoint=result.upstream_path,
            method=request.method,
            status_code=result.status_code,
            response_time=result.elapsed_ms,
            ip_address=client_ip,
            region="Gateway",
            risk_score=risk_score,
            risk_reason=risk_reason,
            is_simulated=False,
            source="gateway",
            timestamp=utcnow(),
        )
    )
    db.commit()

    if risk_score >= warning_threshold:
        maybe_create_alert(
            db=db,
            risk_score=risk_score,
            risk_reason=risk_reason,
            api_name=api.name,
            ip_address=client_ip,
            user_id=current_user.id,
            api_id=api.id,
            warning_threshold=warning_threshold,
            block_threshold=block_threshold,
            alerts_enabled=alerts_enabled,
        )

    obs_headers = {
        "X-Gateway-Latency-Ms": str(result.elapsed_ms),
        "X-Gateway-Risk-Score": f"{risk_score:.1f}",
        **rate_limit_headers,
    }

    if result.error_detail:
        return JSONResponse(
            status_code=result.status_code,
            content={"detail": result.error_detail},
            headers=obs_headers,
        )

    response_headers = {**result.headers, **obs_headers}
    content = b"" if result.status_code in {204, 304} else result.body
    return Response(
        content=content,
        status_code=result.status_code,
        headers=response_headers,
    )
