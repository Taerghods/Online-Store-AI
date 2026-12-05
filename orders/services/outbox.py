"""Transactional outbox write API. Call only inside the business transaction."""
from orders.models import OutboxEvent


def record_outbox_event(*, event_type, order, payload=None):
    return OutboxEvent.objects.create(
        event_type=event_type,
        aggregate_type="order",
        aggregate_id=order.pk,
        payload={"order_id": order.pk, **(payload or {})},
    )
