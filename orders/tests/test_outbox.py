from unittest.mock import patch

from django.test import TestCase

from accounts.models import CustomUser
from orders.models import Order, OutboxEvent, OutboxDelivery
from orders.services.outbox import record_outbox_event
from orders.tasks import dispatch_outbox_events_task, process_outbox_event_task, dispatch_outbox_deliveries_task, send_outbox_delivery_task


class TransactionalOutboxTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="outbox-user",
            email="outbox@example.com",
            password="Strong-test-password-123",
        )
        self.order = Order.objects.create(user=self.user)

    def test_event_is_persisted_with_aggregate_reference(self):
        event = record_outbox_event(
            event_type="order.created",
            order=self.order,
            payload={"source": "test"},
        )
        self.assertEqual(event.aggregate_type, "order")
        self.assertEqual(event.aggregate_id, self.order.pk)
        self.assertEqual(event.payload["order_id"], self.order.pk)
        self.assertEqual(event.payload["source"], "test")
        self.assertEqual(event.status, OutboxEvent.STATUS_PENDING)

    @patch("orders.tasks.process_outbox_event_task.delay")
    def test_dispatch_publishes_pending_event(self, mocked_publish):
        event = record_outbox_event(
            event_type="order.created", order=self.order
        )

        result = dispatch_outbox_events_task.run(batch_size=10)

        event.refresh_from_db()
        self.assertEqual(mocked_publish.call_count, 1)
        self.assertEqual(mocked_publish.call_args.args[0], str(event.event_id))
        self.assertEqual(event.status, OutboxEvent.STATUS_PUBLISHED)
        self.assertIsNotNone(event.published_at)
        self.assertEqual(result["published"], 1)

    @patch("orders.tasks.process_outbox_event_task.delay", side_effect=RuntimeError("broker down"))
    def test_dispatch_retries_when_broker_is_unavailable(self, mocked_publish):
        event = record_outbox_event(
            event_type="order.created", order=self.order
        )

        result = dispatch_outbox_events_task.run(batch_size=10)

        event.refresh_from_db()
        self.assertEqual(event.status, OutboxEvent.STATUS_PENDING)
        self.assertEqual(event.attempts, 1)
        self.assertIn("broker down", event.last_error)
        self.assertEqual(result["failed"], 1)


    @patch("orders.tasks.send_outbox_delivery_task.delay")
    def test_event_fanout_creates_one_delivery_per_channel(self, mocked_queue):
        event = record_outbox_event(event_type="order.created", order=self.order)

        first = process_outbox_event_task.run(str(event.event_id))
        second = process_outbox_event_task.run(str(event.event_id))

        self.assertEqual(first["deliveries"], 2)
        self.assertEqual(second["deliveries"], 2)
        self.assertEqual(OutboxDelivery.objects.filter(event=event).count(), 2)

    @patch("orders.tasks.send_outbox_delivery_task.delay")
    def test_delivery_dispatch_queues_each_channel(self, mocked_queue):
        event = record_outbox_event(event_type="order.created", order=self.order)
        process_outbox_event_task.run(str(event.event_id))

        result = dispatch_outbox_deliveries_task.run(batch_size=10)

        self.assertEqual(result["queued"], 2)
        self.assertEqual(mocked_queue.call_count, 2)
        self.assertEqual(
            OutboxDelivery.objects.filter(
                event=event, status=OutboxDelivery.STATUS_QUEUED
            ).count(),
            2,
        )

    @patch("orders.tasks.send_mail", return_value=1)
    @patch("orders.tasks.render_to_string", return_value="<p>order</p>")
    def test_sent_email_delivery_is_not_sent_twice(self, mocked_template, mocked_send):
        event = record_outbox_event(event_type="order.created", order=self.order)
        delivery = OutboxDelivery.objects.create(
            event=event, channel=OutboxDelivery.CHANNEL_EMAIL,
            status=OutboxDelivery.STATUS_QUEUED,
        )

        first = send_outbox_delivery_task.run(delivery.pk)
        second = send_outbox_delivery_task.run(delivery.pk)

        self.assertEqual(first["status"], "sent")
        self.assertEqual(second["status"], "skipped")
        self.assertEqual(mocked_send.call_count, 1)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, OutboxDelivery.STATUS_SENT)
