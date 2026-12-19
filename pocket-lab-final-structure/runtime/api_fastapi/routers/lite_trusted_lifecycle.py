"""Authenticated same-origin lifecycle review and consent records."""
import re

from fastapi import APIRouter, HTTPException, Request, Response

from .. import deps
from ..services import lite_lifecycle_authority as lifecycle
from ..services import lite_policy_opa
from ..services import lite_lifecycle_candidate_consent as candidate

router = APIRouter(prefix="/api/lite/lifecycle", tags=["lite-trusted-lifecycle"])


def _record_denial(context, exc, write):
    if not write:
        return
    reason = getattr(exc, "reason_code", str(exc))
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,79}", reason):
        reason = "lifecycle_review_required"
    decision = getattr(exc, "decision", {}) or {}
    try:
        lifecycle.record_denial(context, reason, decision.get("decision_id"))
    except Exception:
        # Never turn a denied request into an allowed action because evidence
        # persistence is unavailable; the original denial remains authoritative.
        import logging
        logging.getLogger(__name__).warning("Lifecycle denial evidence unavailable")

def _call(request, response, operation, *args, write=False):
    response.headers["Cache-Control"] = "no-store"
    context = deps.require_auth(request, write=write)
    try:
        return operation(context, *args)
    except PermissionError as exc:
        _record_denial(context, exc, write)
        raise HTTPException(403, detail={"reason_code": (str(exc) if re.fullmatch(r"[a-z][a-z0-9_]{0,79}", str(exc)) else "lifecycle_review_required"), "message": "Current Owner authority is required."}) from exc
    except lite_policy_opa.PolicyDecisionError as exc:
        _record_denial(context, exc, write)
        raise HTTPException(exc.status_code, detail={"reason_code": exc.reason_code, "message": exc.message}) from exc
    except ValueError as exc:
        _record_denial(context, exc, write)
        raise HTTPException(409, detail={"reason_code": (str(exc) if re.fullmatch(r"[a-z][a-z0-9_]{0,79}", str(exc)) else "lifecycle_review_required"), "message": "Review the current lifecycle state before continuing."}) from exc


@router.get("/summary")
def summary(request: Request, response: Response):
    return _call(request, response, lifecycle.summary)


@router.post("/preferences/review")
def review_preferences(payload: lifecycle.PreferenceRequest, request: Request, response: Response):
    return _call(request, response, lifecycle.preview, "lifecycle.preferences.manage", payload, write=True)


@router.put("/preferences")
def preferences(payload: lifecycle.PreferenceRequest, request: Request, response: Response):
    return _call(request, response, lifecycle.save_profile, payload, write=True)


@router.post("/boundary/review")
def review_boundary(payload: lifecycle.GrantRequest, request: Request, response: Response):
    return _call(request, response, lifecycle.preview, "lifecycle.authority.manage", payload, write=True)


@router.post("/boundary")
def issue_boundary(payload: lifecycle.GrantRequest, request: Request, response: Response):
    return _call(request, response, lifecycle.issue, payload, write=True)


@router.post("/boundary/revoke")
def revoke_boundary(payload: lifecycle.RevokeRequest, request: Request, response: Response):
    return _call(request, response, lifecycle.revoke, payload, write=True)


@router.post("/candidate/consent/review")
def review_candidate_consent(payload: candidate.CandidateConsentRequest, request: Request, response: Response):
    return _call(request, response, candidate.preview, payload, write=True)


@router.post("/candidate/consent")
def record_candidate_consent(payload: candidate.CandidateConsentRequest, request: Request, response: Response):
    return _call(request, response, candidate.record, payload, write=True)


@router.post("/candidate/consent/revoke")
def revoke_candidate_consent(payload: candidate.CandidateRevokeRequest, request: Request, response: Response):
    return _call(request, response, candidate.revoke, payload, write=True)


from ..services import lite_lifecycle_policy_execution as execution


@router.post("/policy/execution/review")
def review_policy_execution(payload: execution.PolicyExecutionRequest, request: Request, response: Response):
    return _call(request, response, execution.preview, payload, write=True)


@router.post("/policy/execution")
def admit_policy_execution(payload: execution.PolicyExecutionRequest, request: Request, response: Response):
    return _call(request, response, execution.admit, payload, write=True)


@router.post("/policy/execution/revoke")
def revoke_policy_execution(payload: execution.PolicyExecutionRevoke, request: Request, response: Response):
    return _call(request, response, execution.revoke, payload, write=True)


from ..services import lite_lifecycle_release_execution as release_execution


@router.post("/release/preparation/review")
def review_release_preparation(payload: release_execution.ReleasePreparationRequest, request: Request, response: Response):
    return _call(request, response, release_execution.preview, payload, write=True)


@router.post("/release/preparation")
def admit_release_preparation(payload: release_execution.ReleasePreparationRequest, request: Request, response: Response):
    return _call(request, response, release_execution.admit, payload, write=True)


@router.post("/release/qualification/preparation")
def admit_machine_release_preparation(payload: release_execution.ReleasePreparationRequest, request: Request, response: Response):
    # No browser cookie, role field or Owner assurance fallback.
    from ..services import lite_harness
    response.headers["Cache-Control"] = "no-store"
    try:
        context = lite_harness.authenticate_request(request)
        return release_execution.admit_machine(context, payload)
    except lite_harness.HarnessError as exc:
        raise HTTPException(exc.status_code, detail={"reason_code":exc.reason_code,
            "message":"Qualification machine authorization is required."}) from None
    except lite_policy_opa.PolicyDecisionError as exc:
        raise HTTPException(exc.status_code, detail={"reason_code":exc.reason_code,
            "message":"Qualification machine authorization is required."}) from None
    except (PermissionError, ValueError, KeyError, TypeError):
        raise HTTPException(403, detail={"reason_code":"qualification_machine_authority_unproved",
            "message":"Qualification machine authorization is required."}) from None


@router.post("/release/preparation/revoke")
def revoke_release_preparation(payload: release_execution.ReleasePreparationRevoke, request: Request, response: Response):
    return _call(request, response, release_execution.revoke, payload, write=True)


from ..services import lite_lifecycle_capability_activation as capability_activation


@router.post("/capability/activation/review")
def review_capability_activation(payload: capability_activation.CapabilityActivationRequest, request: Request, response: Response):
    return _call(request, response, capability_activation.preview, payload, write=True)


@router.post("/capability/activation")
def activate_capability(payload: capability_activation.CapabilityActivationRequest, request: Request, response: Response):
    return _call(request, response, capability_activation.activate, payload, write=True)


@router.post("/capability/activation/revoke")
def revoke_capability(payload: capability_activation.CapabilityActivationRevoke, request: Request, response: Response):
    return _call(request, response, capability_activation.revoke, payload, write=True)
