from django.http import StreamingHttpResponse, HttpResponseForbidden
from events.sse import sse_manager


async def sse_events(request):
    user = await request.auser()
    if not user.is_authenticated or user.is_banned:
        return HttpResponseForbidden()
    response = StreamingHttpResponse(sse_manager.stream(user), content_type="text/event-stream")
    response["Cache-Control"] = "private, no-store"
    response["X-Accel-Buffering"] = "no"
    return response
