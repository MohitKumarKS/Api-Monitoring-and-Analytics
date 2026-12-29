import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import config
from app.core.deps import get_current_user
from app.database import get_db, utcnow
from app.models.api import API
from app.models.log import Log
from app.models.settings import Settings
from app.models.user import User
from app.services.proxy_service import forward_request
from app.services.rate_limiter import compute_risk, maybe_create_alert
from app.services.ssrf import SSRFBlockedError

router = APIRouter(prefix="/gateway", tags=["gateway"])

_ALLOWED_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]


def _extract_client_ip(request: Request) -> str:
    if config.TRUST_PROXY_HEADERS:
        forwarded_for = request.headers.get("x-forwarded-for", "")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


@router.api_route("/{api_id}", methods=_ALLOWED_METHODS, include_in_schema=False)
@router.api_route("/{api_id}/{path:path}", methods=_ALLOWED_METHODS, include_in_schema=True)
async def proxy_gateway(
    api_id: int,
    request: Request,
    path: str = "",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Authenticated reverse-proxy gateway route.

    Forwards GET/POST/PUT/PATCH/DELETE requests to a registered upstream API
    owned by the caller, enforces SSRF protections, strips sensitive auth/cookie
    headers, measures genuine end-to-end latency with time.perf_counter(),
    evaluates rule-based IP risk scoring, and logs the real transaction.
    """
    api = (
        db.query(API)
        .filter(API.id == api_id, API.created_by == current_user.id)
        .first()
    )
    if not api:
        raise HTTPException(status_code=404, detail="API not found")

    client_ip = _extract_client_ip(request)

    user_settings = (
        db.query(Settings).filter(Settings.user_id == current_user.id).first()
    )
    block_threshold = (
        user_settings.alert_threshold if user_settings else config.RISK_BLOCK_THRESHOLD
    )
    warning_threshold = min(config.RISK_WARNING_THRESHOLD, max(0.0, block_threshold - 1))
    alerts_enabled = user_settings.alerts_enabled if user_settings else True

    # Pre-flight risk / rate-limit check BEFORE contacting upstream
    pre_start = time.perf_counter()
    pre_risk, pre_reason = compute_risk(db, api.id, client_ip, status_code=200)
    if pre_risk >= block_threshold:
        elapsed_ms = max(0, int((time.perf_counter() - pre_start) * 1000))
        logged_path = f"/{path.lstrip('/')}" if path else "/"
        db.add(
            Log(
                api_id=api.id,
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
            },
        )

    # Enforce body size guard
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

    db.add(
        Log(
            api_id=api.id,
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
    }

    if result.error_detail:
        return JSONResponse(
            status_code=result.status_code,
            content={"detail": result.error_detail},
            headers=obs_headers,
        )

    response_headers = {**result.headers, **obs_headers}
    # Starlette forbids a body on 204/304 responses
    content = b"" if result.status_code in {204, 304} else result.body
    return Response(
        content=content,
        status_code=result.status_code,
        headers=response_headers,
    )
