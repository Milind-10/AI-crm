from fastapi import APIRouter, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.integrations import crm_api
from app.services.analytics_service import get_metrics, track_event

router = APIRouter(tags=["dashboard"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request) -> HTMLResponse:
    metrics = get_metrics()
    leads = crm_api.list_leads()
    conversations = []
    whatsapp_leads = 0
    instagram_leads = 0

    for lead in leads:
        lead_id = str(lead.get("id") or "")
        messages = sorted(
            crm_api.list_messages(lead_id=lead_id),
            key=lambda item: item.get("timestamp"),
        )
        source = str(lead.get("source", "")).lower()
        if source == "whatsapp":
            whatsapp_leads += 1
        elif source == "instagram":
            instagram_leads += 1

        conversations.append(
            {
                "lead": lead,
                "messages": messages,
                "is_converted": str(lead.get("status", "")).upper() == "CONVERTED",
            }
        )

    total_leads = whatsapp_leads + instagram_leads
    whatsapp_pct = int(round((whatsapp_leads / total_leads) * 100)) if total_leads else 0
    instagram_pct = 100 - whatsapp_pct if total_leads else 0

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "metrics": metrics,
            "conversations": conversations,
            "platform_interactions": {
                "whatsapp": whatsapp_leads,
                "instagram": instagram_leads,
                "total": total_leads,
                "whatsapp_pct": whatsapp_pct,
                "instagram_pct": instagram_pct,
            },
        },
    )


@router.post("/dashboard/leads/{lead_id}/convert")
def mark_lead_converted(lead_id: str) -> RedirectResponse:
    crm_api.update_lead_status(lead_id=lead_id, status="CONVERTED")
    track_event("lead_converted", lead_id=lead_id, metadata={})
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)
