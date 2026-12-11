from rest_framework.decorators import api_view
from rest_framework.response import Response
from services.http import ProviderError
from services.planner import build_plan
from .serializers import PlanInput


@api_view(["GET"])
def health(request):
    return Response({"ok": True, "service": "routecast", "version": "1.0.0"})


@api_view(["POST"])
def plan(request):
    serializer = PlanInput(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        return Response(build_plan(serializer.validated_data))
    except ProviderError as exc:
        return Response({"detail": str(exc)}, status=502)


@api_view(["POST"])
def demo(request):
    from services.demo import build_demo

    serializer = PlanInput(data={**request.data, "origin": "Chicago, IL", "destination": "Denver, CO"})
    serializer.is_valid(raise_exception=True)
    return Response(build_demo(serializer.validated_data))
