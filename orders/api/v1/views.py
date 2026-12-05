from datetime import timedelta
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from orders.api.v1.serializer import *
from products.models import Product, Discount
from rest_framework.exceptions import ValidationError
from decimal import Decimal
import json
import hashlib
import logging
from django.db import transaction, IntegrityError
from django.db.models import Sum
from accounts.models import Address
from django.conf import settings
from django.shortcuts import redirect
from orders.models import Cart, Order, OrderItem, Receipt, Payment, OrderStatusHistory, Shipment, ReturnRequest, ReturnRequestItem, Refund
from orders.services.zarinpal import (ZarinPalError, request_payment, verify_payment, start_pay_url)



logger = logging.getLogger(__name__)

COOKIE_MAX_AGE = 30 * 24 * 60 * 60  # 30 روز


class CartView(APIView):
    permission_classes = [AllowAny]
    serializer_class = CartSerializer

    def post(self, request):
        user = request.user if request.user.is_authenticated else None
        serializer = self.serializer_class(data=request.data, context={'request': request})
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        product = serializer.validated_data['product']
        quantity = serializer.validated_data['quantity']
        product_id = serializer.validated_data['product_id']

        if user:
            try:
                with transaction.atomic():
                    # Serialize concurrent changes to the same user's product
                    # cart entry by locking the product row first.
                    product = Product.objects.select_for_update().get(pk=product_id)
                    cart_item = (
                        Cart.objects.select_for_update()
                        .filter(user=user, product=product)
                        .first()
                    )

                    if cart_item:
                        new_quantity = cart_item.quantity + quantity
                        if new_quantity <= 0:
                            cart_item.delete()
                        else:
                            cart_item.quantity = new_quantity
                            cart_item.save()
                    elif quantity > 0:
                        Cart.objects.create(
                            user=user, product=product, quantity=quantity
                        )
            except ValidationError as exc:
                return Response(
                    {'error': str(exc)},
                    status=status.HTTP_400_BAD_REQUEST
                )

            cart_items = list(
                Cart.objects.filter(user=user).select_related('product')
            )
            current_item = next(
                (item for item in cart_items if item.product_id == product_id),
                None,
            )

            return Response({
                'item': {
                    'product_id': product_id,
                    'quantity': current_item.quantity if current_item else 0,
                    'product': {'name': product.name, 'price': product.price}
                },
                'total': sum(item.total_price for item in cart_items),
                'items_count': len(cart_items)
            })
        else:
            cart_cookie = request.COOKIES.get('cart', '[]')
            try:
                cart_items = json.loads(cart_cookie)
                if len(cart_items) > 50:
                    return Response({'error': _('سبد خرید بیش از حد بزرگ است.')}, status=status.HTTP_400_BAD_REQUEST)
                for item in cart_items:
                    if item['product_id'] == product_id:
                        item['quantity'] += quantity
                        if item['quantity'] <= 0:
                            cart_items.remove(item)
                        break
                else:
                    if quantity > 0:
                        cart_items.append({'product_id': product_id, 'quantity': quantity})

                current_item = next(
                    (item for item in cart_items if item['product_id'] == product_id),
                    None
                )

                if current_item and current_item['quantity'] > product.stock_remaining:
                    return Response(
                        {'error': _('موجودی محصول کافی نیست. موجودی: %(stock)s') % {'stock': product.stock_remaining}}, status=status.HTTP_400_BAD_REQUEST)
                product_ids = [item['product_id'] for item in cart_items]
                products = Product.objects.filter(id__in=product_ids).prefetch_related('discount')
                product_map = {p.id: p for p in products}
                total = Decimal('0')
                valid_cart_items = []
                for item in cart_items:
                    product = product_map.get(item['product_id'])
                    if product:
                        price = Decimal(product.get_discounted_price())
                        total += price * Decimal(str(item['quantity']))
                        valid_cart_items.append(item)
                    else:
                        continue  # آیتم‌های نامعتبر نادیده گرفته می‌شوند

                response = Response({
                    'item': {
                        'product_id': product_id,
                        'quantity': sum(item['quantity'] for item in valid_cart_items if item['product_id'] == product_id),
                        'product': {'name': product.name, 'price': product.price} if product else {}
                    },
                    'total': total,
                    'items_count': len(valid_cart_items),
                    'items': valid_cart_items
                })
                response.set_cookie('cart', json.dumps(valid_cart_items), max_age=COOKIE_MAX_AGE, httponly=True, samesite='Lax')
                return response
            except json.JSONDecodeError:
                return Response({'error': _('سبد خرید نامعتبر است.')}, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, product_id=None):
        user = request.user if request.user.is_authenticated else None
        if user:
            if product_id:
                try:
                    cart_item = Cart.objects.get(user=user, product_id=product_id)
                    serializer = self.serializer_class(cart_item, context={'request': request})
                    return Response({
                        'item': serializer.data,
                        'total': cart_item.total_price,
                        'items_count': 1
                    })
                except Cart.DoesNotExist:
                    return Response({'error': _('آیتم سبد خرید یافت نشد.')}, status=status.HTTP_404_NOT_FOUND)
            else:
                cart_items = Cart.objects.filter(user=user).select_related('product')
                total = sum(Decimal(item.total_price) for item in cart_items)
                return Response({
                    'items': self.serializer_class(cart_items, many=True, context={'request': request}).data,
                    'total': total,
                    'items_count': cart_items.count()
                })
        else:
            cart_cookie = request.COOKIES.get('cart', '[]')
            try:
                cart_items = json.loads(cart_cookie)
                product_ids = [item['product_id'] for item in cart_items]
                products = Product.objects.filter(id__in=product_ids).prefetch_related('discount')
                product_map = {p.id: p for p in products}
                total = Decimal('0')
                valid_cart_items = []
                items = []
                if product_id:
                    cart_items = [item for item in cart_items if item['product_id'] == int(product_id)]
                    if not cart_items:
                        return Response({'error': _('آیتم سبد خرید یافت نشد.')}, status=status.HTTP_404_NOT_FOUND)
                for item in cart_items:
                    product = product_map.get(item['product_id'])
                    if product:
                        price = Decimal(product.get_discounted_price())
                        item_data = {
                            'product_id': item['product_id'],
                            'quantity': item['quantity'],
                            'product': {
                                'name': product.name,
                                'price': product.price,
                                'product_images': [img.product_image.url for img in product.image_set.all()]
                            },
                            'total_price': price * Decimal(str(item['quantity']))
                        }
                        items.append(item_data)
                        total += price * Decimal(str(item['quantity']))
                        valid_cart_items.append(item)
                response = Response({
                    'items': items,
                    'total': total,
                    'items_count': len(valid_cart_items)
                })
                response.set_cookie('cart', json.dumps(valid_cart_items), max_age=COOKIE_MAX_AGE, httponly=True, samesite='Lax')
                return response
            except json.JSONDecodeError:
                return Response({'error': _('سبد خرید نامعتبر است.')}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, product_id=None):
        user = request.user if request.user.is_authenticated else None
        if user:
            try:
                cart_item = Cart.objects.get(user=user, product_id=product_id)
                cart_item.delete()
                cart_items = Cart.objects.filter(user=user).select_related('product')
                return Response({
                    'item': {'product_id': product_id, 'quantity': 0},
                    'total': sum(item.total_price for item in cart_items),
                    'items_count': cart_items.count()
                }, status=status.HTTP_200_OK)
            except Cart.DoesNotExist:
                return Response({'error': _('آیتم سبد خرید یافت نشد.')}, status=status.HTTP_404_NOT_FOUND)
        else:
            cart_cookie = request.COOKIES.get('cart', '[]')
            try:
                cart_items = json.loads(cart_cookie)
                valid_cart_items = [item for item in cart_items if item['product_id'] != product_id]
                product_ids = [item['product_id'] for item in valid_cart_items]
                products = Product.objects.filter(id__in=product_ids).prefetch_related('discount')
                product_map = {p.id: p for p in products}
                total = Decimal('0')
                for item in valid_cart_items:
                    product = product_map.get(item['product_id'])
                    if product:
                        price = Decimal(product.get_discounted_price())
                        total += price * Decimal(str(item['quantity']))
                response = Response({
                    'item': {'product_id': product_id, 'quantity': 0},
                    'total': total,
                    'items_count': len(valid_cart_items)
                }, status=status.HTTP_200_OK)
                response.set_cookie('cart', json.dumps(valid_cart_items), max_age=COOKIE_MAX_AGE, httponly=True, samesite='Lax')
                return response
            except json.JSONDecodeError:
                return Response({'error': _('سبد خرید نامعتبر است.')}, status=status.HTTP_400_BAD_REQUEST)


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def _build_response(self, order, request, response_status):
        receipt = Receipt.objects.get(order=order)
        response = Response({
            'order': OrderSerializer(order, context={'request': request}).data,
            'receipt': ReceiptSerializer(receipt).data
        }, status=response_status)
        response.set_cookie(
            'cart', '[]',
            max_age=COOKIE_MAX_AGE,
            httponly=True,
            samesite='Lax'
        )
        return response

    def post(self, request):
        user = request.user
        idempotency_key = request.headers.get('Idempotency-Key', '').strip()

        if not idempotency_key or len(idempotency_key) > 64:
            return Response(
                {'error': 'هدر Idempotency-Key الزامی است و حداکثر ۶۴ کاراکتر دارد.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        raw_items = request.data.get('cart_items')
        if not isinstance(raw_items, list) or not raw_items:
            return Response(
                {'error': 'سبد خرید خالی یا نامعتبر است.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        normalized_items = {}
        try:
            for item in raw_items:
                if not isinstance(item, dict):
                    raise ValueError

                raw_product_id = item.get('product_id')
                raw_quantity = item.get('quantity')

                if isinstance(raw_product_id, bool) or isinstance(raw_quantity, bool):
                    raise ValueError

                if not str(raw_product_id).isdigit() or not str(raw_quantity).isdigit():
                    raise ValueError

                product_id = int(raw_product_id)
                quantity = int(raw_quantity)

                if product_id <= 0 or quantity <= 0:
                    raise ValueError

                if product_id in normalized_items:
                    raise ValueError

                normalized_items[product_id] = quantity

        except (TypeError, ValueError, OverflowError):
            return Response(
                {'error': 'شناسه محصول یا تعداد نامعتبر است؛ محصول تکراری نیز مجاز نیست.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        raw_address_id = request.data.get('address_id')
        raw_new_address = request.data.get('new_address')
        raw_discount_code = request.data.get('discount_code')

        if raw_address_id not in (None, ''):
            try:
                if isinstance(raw_address_id, bool):
                    raise ValueError
                address_fingerprint = {'id': int(raw_address_id)}
            except (TypeError, ValueError):
                return Response(
                    {'error': 'شناسه آدرس نامعتبر است.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        elif isinstance(raw_new_address, dict):
            address_fingerprint = {
                'province': str(raw_new_address.get('province', '')).strip(),
                'city': str(raw_new_address.get('city', '')).strip(),
                'street': str(raw_new_address.get('street', '')).strip(),
                'zip_code': str(raw_new_address.get('zip_code', '')).strip(),
                'latitude': raw_new_address.get('latitude'),
                'longitude': raw_new_address.get('longitude'),
            }
        else:
            address_fingerprint = None

        if raw_discount_code is not None and not isinstance(raw_discount_code, str):
            return Response(
                {'error': 'کد تخفیف نامعتبر است.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        normalized_discount_code = (
            raw_discount_code.strip() if raw_discount_code else None
        )

        fingerprint_data = {
            'items': [
                {'product_id': product_id, 'quantity': quantity}
                for product_id, quantity in sorted(normalized_items.items())
            ],
            'address': address_fingerprint,
            'discount_code': normalized_discount_code,
        }

        request_hash = hashlib.sha256(
            json.dumps(
                fingerprint_data,
                sort_keys=True,
                separators=(',', ':'),
                ensure_ascii=False
            ).encode('utf-8')
        ).hexdigest()

        existing_order = Order.objects.filter(
            user=user,
            idempotency_key=idempotency_key
        ).first()

        if existing_order:
            if existing_order.idempotency_request_hash != request_hash:
                return Response(
                    {'error': 'این کلید قبلاً برای درخواست دیگری استفاده شده است.'},
                    status=status.HTTP_409_CONFLICT
                )
            return self._build_response(
                existing_order, request, status.HTTP_200_OK
            )

        serializer = OrderSerializer(
            data=request.data,
            context={'request': request}
        )
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        address_id = serializer.validated_data.get('address_id')
        new_address_data = serializer.validated_data.get('new_address')
        discount_code = serializer.validated_data.get('discount_code')

        try:
            with transaction.atomic():
                product_ids = sorted(normalized_items)

                products = list(
                    Product.objects.select_for_update()
                    .filter(id__in=product_ids)
                    .order_by('id')
                )
                product_map = {product.id: product for product in products}

                if len(product_map) != len(product_ids):
                    raise ValidationError('یک یا چند محصول یافت نشد.')

                for product_id in product_ids:
                    product = product_map[product_id]
                    quantity = normalized_items[product_id]

                    if quantity > product.stock_remaining:
                        raise ValidationError(
                            f'موجودی محصول {product.name} کافی نیست.'
                        )

                if address_id:
                    try:
                        address = Address.objects.get(
                            pk=address_id.pk,
                            user=user
                        )
                    except Address.DoesNotExist:
                        raise ValidationError('آدرس انتخاب‌شده متعلق به کاربر نیست.')
                else:
                    address = Address.objects.create(
                        user=user,
                        **new_address_data
                    )

                order = Order.objects.create(
                    user=user,
                    idempotency_key=idempotency_key,
                    idempotency_request_hash=request_hash,
                    snapping_province=address.province,
                    snapping_city=address.city,
                    snapping_street=address.street,
                    snapping_zip_code=address.zip_code,
                    snapping_latitude=address.latitude,
                    snapping_longitude=address.longitude,
                )

                for product_id in product_ids:
                    OrderItem.objects.create(
                        order=order,
                        product=product_map[product_id],
                        quantity=normalized_items[product_id]
                    )

                if discount_code:
                    try:
                        discount_code = DiscountCode.objects.select_for_update().get(
                            pk=discount_code.pk
                        )
                    except DiscountCode.DoesNotExist:
                        raise ValidationError('کد تخفیف دیگر وجود ندارد.')

                    if not discount_code.is_valid_for_user(user):
                        raise ValidationError(
                            'کد تخفیف دیگر معتبر نیست یا برای شما فعال نیست.'
                        )

                    subtotal = sum(
                        order.orderitem_set.values_list(
                            'discounted_price', flat=True
                        )
                    )

                    if subtotal < discount_code.min_order_amount:
                        raise ValidationError(
                            f'حداقل مبلغ سفارش برای این کد تخفیف '
                            f'{discount_code.min_order_amount:,} تومان است.'
                        )

                    usages = discount_code.receipt_set.exclude(
                        order__status_buy='cancelled'
                    )

                    if (
                        discount_code.max_uses is not None
                        and usages.count() >= discount_code.max_uses
                    ):
                        raise ValidationError('ظرفیت استفاده از این کد تخفیف تمام شده است.')

                    if (
                        discount_code.max_uses_per_user is not None
                        and usages.filter(order__user=user).count()
                        >= discount_code.max_uses_per_user
                    ):
                        raise ValidationError('سقف استفاده شما از این کد تخفیف تمام شده است.')

                Receipt.objects.create(
                    order=order,
                    discount_code=discount_code
                )

                Cart.objects.filter(user=user, product_id__in=product_ids).delete()

                from orders.services.outbox import record_outbox_event
                record_outbox_event(
                    event_type="order.created",
                    order=order,
                    payload={"user_id": user.pk},
                )

            return self._build_response(
                order, request, status.HTTP_201_CREATED
            )

        except IntegrityError:
            existing_order = Order.objects.filter(
                user=user,
                idempotency_key=idempotency_key
            ).first()

            if existing_order:
                if existing_order.idempotency_request_hash != request_hash:
                    return Response(
                        {'error': 'این کلید قبلاً برای درخواست دیگری استفاده شده است.'},
                        status=status.HTTP_409_CONFLICT
                    )
                return self._build_response(
                    existing_order, request, status.HTTP_200_OK
                )

            return Response(
                {'error': 'ثبت سفارش به دلیل تعارض اطلاعات انجام نشد.'},
                status=status.HTTP_409_CONFLICT
            )

        except ValidationError as exc:
            return Response(
                {'error': str(exc.detail)},
                status=status.HTTP_400_BAD_REQUEST
            )


class OrderHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        orders = (
            Order.objects.filter(user=request.user)
            .select_related('receipt', 'shipment')
            .prefetch_related('orderitem_set__product')
            .order_by('-created_at', '-id')[:100]
        )
        serializer = OrderHistorySerializer(orders, many=True)
        return Response({'orders': serializer.data}, status=status.HTTP_200_OK)


class RecentModelViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = RecentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Receipt.objects.filter(
            order__user=self.request.user
        ).select_related('order')

# ---------------------------------------------------------------------
# ZarinPal Payment
# ---------------------------------------------------------------------

class OrderCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, order_id):
        with transaction.atomic():
            # Order is locked first. Checkout/payment start also lock this row.
            order = (
                Order.objects.select_for_update()
                .filter(pk=order_id, user=request.user)
                .first()
            )

            if not order:
                return Response(
                    {"error": "سفارش یافت نشد."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if order.status_buy == "cancelled":
                return Response(
                    {"message": "این سفارش قبلاً لغو شده است."},
                    status=status.HTTP_200_OK,
                )

            if order.status_buy in ("shipped", "delivered"):
                return Response(
                    {"error": "سفارش ارسال‌شده یا تحویل‌شده قابل لغو نیست."},
                    status=status.HTTP_409_CONFLICT,
                )

            if order.status_payment == "Paid":
                return Response(
                    {"error": "سفارش پرداخت‌شده قابل لغو نیست."},
                    status=status.HTTP_409_CONFLICT,
                )

            payments = list(
                Payment.objects.filter(order=order).values_list("status", flat=True)
            )

            if Payment.STATUS_PAID in payments:
                return Response(
                    {"error": "برای این سفارش پرداخت موفق ثبت شده است."},
                    status=status.HTTP_409_CONFLICT,
                )

            if any(
                payment_status in (Payment.STATUS_PENDING, Payment.STATUS_VERIFYING)
                for payment_status in payments
            ):
                return Response(
                    {"error": "ابتدا باید وضعیت پرداخت درگاه مشخص شود؛ سپس سفارش را لغو کنید."},
                    status=status.HTTP_409_CONFLICT,
                )

            if order.stock_released_at is None:
                from orders.services.inventory import release_order_reservation
                release_order_reservation(order)

            previous_status = order.status_buy
            order.status_buy = "cancelled"
            order.save(update_fields=[
                "status_buy",
                "stock_released_at",
                "updated_at",
            ])

            OrderStatusHistory.objects.create(
                order=order,
                from_status=previous_status,
                to_status="cancelled",
                changed_by=request.user,
                note="لغو سفارش توسط کاربر",
            )
            from orders.services.outbox import record_outbox_event
            record_outbox_event(
                event_type="order.cancelled",
                order=order,
                payload={"previous_status": previous_status},
            )

        return Response(
            {
                "message": "سفارش لغو شد و موجودی رزروشده آزاد شد.",
                "order_id": order.pk,
                "status_buy": order.status_buy,
            },
            status=status.HTTP_200_OK,
        )


class ZarinPalPaymentStartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, order_id):
        with transaction.atomic():
            order = (
                Order.objects.select_for_update()
                .filter(pk=order_id, user=request.user)
                .first()
            )

            if not order:
                return Response(
                    {"error": "سفارش یافت نشد."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if order.status_buy == "cancelled":
                return Response(
                    {"error": "برای سفارش لغوشده امکان شروع پرداخت وجود ندارد."},
                    status=status.HTTP_409_CONFLICT,
                )

            if order.status_payment == "Paid":
                return Response(
                    {"error": "این سفارش قبلاً پرداخت شده است."},
                    status=status.HTTP_409_CONFLICT,
                )

            existing_payment = (
                Payment.objects.filter(
                    order=order,
                    status=Payment.STATUS_PENDING,
                )
                .exclude(authority__isnull=True)
                .exclude(authority="")
                .first()
            )

            if existing_payment:
                return Response(
                    {
                        "payment_id": existing_payment.pk,
                        "order_id": order.pk,
                        "amount_toman": existing_payment.amount_toman,
                        "amount_rial": existing_payment.amount_rial,
                        "payment_url": start_pay_url(
                            existing_payment.authority
                        ),
                        "reused": True,
                    },
                    status=status.HTTP_200_OK,
                )

            if Payment.objects.filter(
                order=order,
                status=Payment.STATUS_VERIFYING,
            ).exists():
                return Response(
                    {"error": "پرداخت این سفارش در حال تأیید است."},
                    status=status.HTTP_409_CONFLICT,
                )

            # A worker/process crash between creating the local Payment row
            # and persisting the gateway authority must not block checkout
            # forever. Gateway requests have a bounded 25s timeout; five
            # minutes is a conservative stale-initialization threshold.
            stale_initializations = Payment.objects.filter(
                order=order,
                status=Payment.STATUS_PENDING,
                authority__isnull=True,
                created_at__lt=timezone.now() - timedelta(minutes=5),
            )
            stale_initializations.update(
                status=Payment.STATUS_FAILED,
                gateway_message=(
                    "Payment initialization timed out before authority was saved; "
                    "a new payment attempt is permitted."
                ),
            )

            if Payment.objects.filter(
                order=order,
                status=Payment.STATUS_PENDING,
                authority__isnull=True,
            ).exists():
                return Response(
                    {"error": "درخواست پرداخت این سفارش در حال پردازش است."},
                    status=status.HTTP_409_CONFLICT,
                )

            try:
                receipt = Receipt.objects.get(order=order)
            except Receipt.DoesNotExist:
                return Response(
                    {"error": "رسید سفارش یافت نشد."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            amount_toman = int(receipt.final_price or 0)

            if amount_toman <= 0:
                return Response(
                    {"error": "مبلغ سفارش معتبر نیست."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            payment = Payment.objects.create(
                order=order,
                amount_toman=amount_toman,
                amount_rial=amount_toman * 10,
                status=Payment.STATUS_PENDING,
            )

        callback_url = settings.ZARINPAL_CALLBACK_URL

        try:
            gateway_data = request_payment(payment, callback_url)
        except ZarinPalError as exc:
            payment.status = Payment.STATUS_FAILED
            payment.gateway_message = str(exc)[:255]
            payment.save(update_fields=["status", "gateway_message"])
            return Response(
                {"error": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except Exception:
            logger.exception(
                "Unexpected payment initialization failure: payment=%s order=%s",
                payment.pk, order.pk,
            )
            payment.status = Payment.STATUS_FAILED
            payment.gateway_message = "Unexpected payment gateway initialization failure."
            payment.save(update_fields=["status", "gateway_message"])
            return Response(
                {"error": "خطا در ایجاد درخواست پرداخت؛ دوباره تلاش کنید."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        payment.authority = gateway_data["authority"]
        payment.gateway_code = gateway_data.get("code")
        payment.gateway_message = str(
            gateway_data.get("message", "")
        )[:255]
        payment.save(
            update_fields=[
                "authority",
                "gateway_code",
                "gateway_message",
            ]
        )

        return Response(
            {
                "payment_id": payment.pk,
                "order_id": order.pk,
                "amount_toman": payment.amount_toman,
                "amount_rial": payment.amount_rial,
                "payment_url": start_pay_url(payment.authority),
            },
            status=status.HTTP_201_CREATED,
        )



class ZarinPalCallbackView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    # درخواست HTTP درگاه حداکثر حدود 25 ثانیه طول می‌کشد.
    # دو دقیقه برای بازیابی درخواست‌های رهاشده در نظر گرفته شده است.
    VERIFY_TIMEOUT = timedelta(minutes=2)

    def _redirect(self, result, order_id=None):
        url = f"/order_history/?payment={result}"
        if order_id is not None:
            url += f"&order_id={order_id}"
        return redirect(url)

    def get(self, request):
        authority = request.query_params.get("Authority", "").strip()
        gateway_status = request.query_params.get("Status", "").upper()

        if not authority:
            return self._redirect("invalid")

        # مرحله اول: گرفتن قفل و رزرو Verify
        with transaction.atomic():
            payment = (
                Payment.objects.select_for_update()
                .filter(authority=authority)
                .first()
            )

            if not payment:
                return self._redirect("not_found")

            order_id = payment.order_id

            if payment.status == Payment.STATUS_PAID:
                return self._redirect("success", order_id)

            if gateway_status != "OK":
                # Callback لغو شده نباید Verify در حال اجرا را خراب کند.
                if payment.status == Payment.STATUS_VERIFYING:
                    return self._redirect("processing", order_id)

                if payment.status == Payment.STATUS_PENDING:
                    payment.status = Payment.STATUS_FAILED
                    payment.gateway_message = (
                        "Payment cancelled or not completed."
                    )
                    payment.save(
                        update_fields=["status", "gateway_message"]
                    )

                return self._redirect("failed", order_id)

            if payment.status == Payment.STATUS_FAILED:
                return self._redirect("failed", order_id)

            # مبلغ ذخیره‌شده در Payment باید با رسید فعلی سفارش
            # و تبدیل تومان به ریال مطابقت داشته باشد.
            try:
                receipt = Receipt.objects.get(order_id=payment.order_id)
                expected_amount_toman = int(receipt.final_price or 0)
            except (Receipt.DoesNotExist, TypeError, ValueError):
                expected_amount_toman = 0

            amount_matches = (
                expected_amount_toman > 0
                and payment.amount_toman == expected_amount_toman
                and payment.amount_rial == expected_amount_toman * 10
            )

            if not amount_matches:
                payment.status = Payment.STATUS_FAILED
                payment.verification_started_at = None
                payment.gateway_message = (
                    "Payment amount does not match order total."
                )
                payment.save(
                    update_fields=[
                        "status",
                        "verification_started_at",
                        "gateway_message",
                        "updated_at",
                    ]
                )
                return self._redirect("failed", order_id)

            now = timezone.now()

            if payment.status == Payment.STATUS_VERIFYING:
                started_at = payment.verification_started_at

                if (
                    started_at is not None
                    and now - started_at < self.VERIFY_TIMEOUT
                ):
                    return self._redirect("processing", order_id)

                # Verify قبلی بیش از حد طول کشیده یا پردازش آن متوقف شده.
                # اجازه تلاش مجدد می‌دهیم.

            elif payment.status != Payment.STATUS_PENDING:
                return self._redirect("invalid", order_id)

            payment.status = Payment.STATUS_VERIFYING
            payment.verification_started_at = now
            payment.save(
                update_fields=[
                    "status",
                    "verification_started_at",
                    "updated_at",
                ]
            )

            attempt_started_at = now

        # مرحله دوم: ارتباط با درگاه خارج از تراکنش دیتابیس
        try:
            gateway_data = verify_payment(payment)

        except ZarinPalError:
            # خطای شبکه لزوماً به معنی ناموفق بودن پرداخت نیست.
            # وضعیت را برای تلاش مجدد به pending برمی‌گردانیم.
            with transaction.atomic():
                locked_payment = Payment.objects.select_for_update().get(
                    pk=payment.pk
                )

                if (
                    locked_payment.status == Payment.STATUS_VERIFYING
                    and locked_payment.verification_started_at
                    == attempt_started_at
                ):
                    locked_payment.status = Payment.STATUS_PENDING
                    locked_payment.verification_started_at = None
                    locked_payment.gateway_message = (
                        "Temporary verification error. Retry required."
                    )
                    locked_payment.save(
                        update_fields=[
                            "status",
                            "verification_started_at",
                            "gateway_message",
                            "updated_at",
                        ]
                    )

            return self._redirect("verification_error", order_id)

        # مرحله سوم: بررسی پاسخ درگاه
        code = gateway_data.get("code")
        raw_ref_id = gateway_data.get("ref_id")

        valid_ref_id = (
            isinstance(raw_ref_id, (int, str))
            and not isinstance(raw_ref_id, bool)
            and str(raw_ref_id).isdigit()
            and int(raw_ref_id) > 0
        )

        valid_code = (
            isinstance(code, int)
            and not isinstance(code, bool)
            and code in (100, 101)
        )

        if not valid_code or not valid_ref_id:
            with transaction.atomic():
                locked_payment = Payment.objects.select_for_update().get(
                    pk=payment.pk
                )

                if (
                    locked_payment.status == Payment.STATUS_VERIFYING
                    and locked_payment.verification_started_at
                    == attempt_started_at
                ):
                    locked_payment.status = Payment.STATUS_FAILED
                    locked_payment.gateway_code = (
                        code if isinstance(code, int)
                        and not isinstance(code, bool) else None
                    )
                    locked_payment.verification_started_at = None
                    locked_payment.gateway_message = str(
                        gateway_data.get(
                            "message",
                            "Invalid verification response.",
                        )
                    )[:255]

                    locked_payment.save(
                        update_fields=[
                            "status",
                            "gateway_code",
                            "verification_started_at",
                            "gateway_message",
                            "updated_at",
                        ]
                    )

            return self._redirect("failed", order_id)

        # مرحله چهارم: ثبت اتمیک پرداخت موفق
        with transaction.atomic():
            locked_payment = (
                Payment.objects.select_for_update()
                .select_related("order")
                .get(pk=payment.pk)
            )

            if locked_payment.status == Payment.STATUS_PAID:
                return self._redirect("success", order_id)

            # اگر این درخواست دیگر مالک Verify نیست، نتیجه‌اش را ثبت نکن.
            if (
                locked_payment.status != Payment.STATUS_VERIFYING
                or locked_payment.verification_started_at
                != attempt_started_at
            ):
                return self._redirect("processing", order_id)

            order = Order.objects.select_for_update().get(
                pk=locked_payment.order_id
            )

            another_successful_payment = Payment.objects.filter(
                order_id=locked_payment.order_id,
                status=Payment.STATUS_PAID,
            ).exclude(pk=locked_payment.pk).exists()

            if order.status_payment == "Paid" or another_successful_payment:
                locked_payment.status = Payment.STATUS_FAILED
                locked_payment.verification_started_at = None
                locked_payment.gateway_message = (
                    "Another payment for this order has already succeeded."
                )
                locked_payment.save(update_fields=[
                    "status",
                    "verification_started_at",
                    "gateway_message",
                    "updated_at",
                ])
                return self._redirect("failed", order_id)

            if order.status_buy == "cancelled":
                locked_payment.status = Payment.STATUS_FAILED
                locked_payment.verification_started_at = None
                locked_payment.gateway_message = "Order was cancelled before payment finalization."
                locked_payment.save(update_fields=[
                    "status", "verification_started_at",
                    "gateway_message", "updated_at",
                ])
                return self._redirect("failed", order_id)

            # آخرین کنترل مبلغ، پس از پاسخ درگاه و پیش از ثبت پرداخت
            receipt = Receipt.objects.select_for_update().filter(
                order_id=locked_payment.order_id
            ).first()
            expected_amount = int(receipt.final_price or 0) if receipt else 0

            if not (
                expected_amount > 0
                and locked_payment.amount_toman == expected_amount
                and locked_payment.amount_rial == expected_amount * 10
            ):
                locked_payment.status = Payment.STATUS_FAILED
                locked_payment.verification_started_at = None
                locked_payment.gateway_message = (
                    "Payment amount does not match order total."
                )
                locked_payment.save(update_fields=[
                    "status",
                    "verification_started_at",
                    "gateway_message",
                    "updated_at",
                ])
                return self._redirect("failed", order_id)

            locked_payment.status = Payment.STATUS_PAID
            locked_payment.paid_at = timezone.now()
            locked_payment.gateway_code = code
            locked_payment.ref_id = str(raw_ref_id)
            locked_payment.verification_started_at = None
            locked_payment.gateway_message = str(
                gateway_data.get("message", "Paid")
            )[:255]

            locked_payment.save(
                update_fields=[
                    "status",
                    "paid_at",
                    "gateway_code",
                    "ref_id",
                    "verification_started_at",
                    "gateway_message",
                    "updated_at",
                ]
            )

            order.status_payment = "Paid"
            order.save(update_fields=["status_payment", "updated_at"])
            from orders.services.outbox import record_outbox_event
            record_outbox_event(
                event_type="order.payment_succeeded",
                order=order,
                payload={
                    "payment_id": locked_payment.pk,
                    "ref_id": locked_payment.ref_id,
                    "amount_toman": locked_payment.amount_toman,
                },
            )

        return self._redirect("success", order_id)


class OrderStatusUpdateView(APIView):
    """
    Update an order through the controlled lifecycle:
    pending -> processing -> shipped -> delivered.
    Only operators and superusers may perform this action.
    """

    permission_classes = [IsAuthenticated]

    allowed_transitions = {
        "pending": "processing",
        "processing": "shipped",
        "shipped": "delivered",
    }

    def patch(self, request, order_id):
        user = request.user

        if not (user.is_superuser or getattr(user, "role", None) == "operator"):
            return Response(
                {"detail": "شما مجوز تغییر وضعیت سفارش را ندارید."},
                status=status.HTTP_403_FORBIDDEN,
            )

        new_status = request.data.get("status_buy")
        note = str(request.data.get("note", "")).strip()

        valid_statuses = dict(Order._meta.get_field("status_buy").choices)
        if new_status not in valid_statuses:
            return Response(
                {"detail": "وضعیت ارسال‌شده معتبر نیست."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(note) > 500:
            return Response(
                {"detail": "توضیحات نباید بیشتر از ۵۰۰ کاراکتر باشد."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            try:
                order = Order.objects.select_for_update().get(pk=order_id)
            except Order.DoesNotExist:
                return Response(
                    {"detail": "سفارش پیدا نشد."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            old_status = order.status_buy

            if old_status == new_status:
                return Response({
                    "detail": "وضعیت سفارش تغییری نکرده است.",
                    "status_buy": order.status_buy,
                }, status=status.HTTP_200_OK)

            expected_status = self.allowed_transitions.get(old_status)
            if expected_status != new_status:
                return Response(
                    {"detail": "این انتقال وضعیت مجاز نیست."},
                    status=status.HTTP_409_CONFLICT,
                )

            if new_status in ("processing", "shipped", "delivered") and order.status_payment != "Paid":
                return Response(
                    {"detail": "برای تغییر وضعیت سفارش، پرداخت باید تأیید شده باشد."},
                    status=status.HTTP_409_CONFLICT,
                )

            if new_status == "shipped" and not Shipment.objects.filter(order=order).exists():
                return Response(
                    {"detail": "ابتدا شرکت حمل‌ونقل و کد رهگیری را ثبت کنید."},
                    status=status.HTTP_409_CONFLICT,
                )

            order.status_buy = new_status
            order.save(update_fields=["status_buy", "updated_at"])

            if new_status == "shipped":
                Shipment.objects.filter(order=order, shipped_at__isnull=True).update(
                    shipped_at=timezone.now()
                )
            elif new_status == "delivered":
                Shipment.objects.filter(order=order, delivered_at__isnull=True).update(
                    delivered_at=timezone.now()
                )

            OrderStatusHistory.objects.create(
                order=order,
                from_status=old_status,
                to_status=new_status,
                changed_by=user,
                note=note,
            )

            from orders.services.outbox import record_outbox_event
            record_outbox_event(
                event_type="order.status_changed",
                order=order,
                payload={"from_status": old_status, "to_status": new_status},
            )

        return Response({
            "detail": "وضعیت سفارش با موفقیت تغییر کرد.",
            "status_buy": order.status_buy,
        }, status=status.HTTP_200_OK)


class OrderShipmentUpdateView(APIView):
    """Create or update carrier and tracking details for an order."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, order_id):
        user = request.user
        if not (user.is_superuser or getattr(user, "role", None) == "operator"):
            return Response(
                {"detail": "شما مجوز ثبت اطلاعات ارسال را ندارید."},
                status=status.HTTP_403_FORBIDDEN,
            )

        carrier = str(request.data.get("carrier", "")).strip()
        tracking_number = str(request.data.get("tracking_number", "")).strip()
        note = str(request.data.get("note", "")).strip()

        if not carrier or not tracking_number:
            return Response(
                {"detail": "نام شرکت حمل‌ونقل و کد رهگیری الزامی است."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(carrier) > 100 or len(tracking_number) > 120 or len(note) > 500:
            return Response(
                {"detail": "طول یکی از فیلدهای اطلاعات ارسال بیش از حد مجاز است."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            try:
                order = Order.objects.select_for_update().get(pk=order_id)
            except Order.DoesNotExist:
                return Response(
                    {"detail": "سفارش پیدا نشد."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if order.status_buy in ("pending", "cancelled", "delivered"):
                return Response(
                    {"detail": "برای این وضعیت سفارش امکان ویرایش اطلاعات ارسال وجود ندارد."},
                    status=status.HTTP_409_CONFLICT,
                )

            shipment, created = Shipment.objects.update_or_create(
                order=order,
                defaults={
                    "carrier": carrier,
                    "tracking_number": tracking_number,
                    "note": note,
                },
            )

        return Response({
            "detail": "اطلاعات ارسال با موفقیت ثبت شد.",
            "shipment": {
                "carrier": shipment.carrier,
                "tracking_number": shipment.tracking_number,
                "note": shipment.note,
                "shipped_at": shipment.shipped_at,
                "delivered_at": shipment.delivered_at,
            },
        }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)



class OrderReturnRequestView(APIView):
    """
    Customers can create and view return requests for their own
    delivered and paid orders.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, order_id):
        order = Order.objects.filter(
            pk=order_id,
            user=request.user,
        ).first()

        if not order:
            return Response(
                {"detail": "سفارش یافت نشد."},
                status=status.HTTP_404_NOT_FOUND,
            )

        requests_qs = (
            ReturnRequest.objects
            .filter(order=order)
            .prefetch_related("items__order_item__product")
            .order_by("-created_at", "-id")
        )

        return Response(
            ReturnRequestReadSerializer(requests_qs, many=True).data
        )

    def post(self, request, order_id):
        serializer = ReturnRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            order = (
                Order.objects.select_for_update()
                .filter(pk=order_id, user=request.user)
                .first()
            )

            if not order:
                return Response(
                    {"detail": "سفارش یافت نشد."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if order.status_buy != "delivered":
                return Response(
                    {"detail": "فقط سفارش تحویل‌شده قابل مرجوعی است."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if (
                order.status_payment != "Paid"
                or not Payment.objects.filter(
                    order=order,
                    status=Payment.STATUS_PAID,
                ).exists()
            ):
                return Response(
                    {"detail": "برای این سفارش پرداخت موفق ثبت نشده است."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            requested_items = data["items"]
            item_ids = [item["order_item_id"] for item in requested_items]

            order_items = list(
                OrderItem.objects.select_for_update()
                .filter(order=order, pk__in=item_ids)
            )
            order_item_map = {item.pk: item for item in order_items}

            if len(order_item_map) != len(item_ids):
                return Response(
                    {"detail": "یک یا چند قلم متعلق به این سفارش نیست."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # درخواست‌های فعال، تعداد رزروشده را مصرف می‌کنند.
            # در درخواست‌های دریافت‌شده/تکمیل‌شده فقط تعداد پذیرفته‌شده
            # از سهم قابل مرجوعی کسر می‌شود.
            already_returned = {}

            previous_items = (
                ReturnRequestItem.objects
                .filter(
                    return_request__order=order,
                    order_item_id__in=item_ids,
                )
                .select_related("return_request")
            )

            reserving_statuses = {
                ReturnRequest.STATUS_PENDING,
                ReturnRequest.STATUS_APPROVED,
            }
            finalized_statuses = {
                ReturnRequest.STATUS_RECEIVED,
                ReturnRequest.STATUS_COMPLETED,
            }

            for previous in previous_items:
                previous_status = previous.return_request.status

                if previous_status in reserving_statuses:
                    counted_quantity = previous.requested_quantity
                elif previous_status in finalized_statuses:
                    counted_quantity = previous.accepted_quantity
                else:
                    continue

                already_returned[previous.order_item_id] = (
                    already_returned.get(previous.order_item_id, 0)
                    + counted_quantity
                )

            for item_data in requested_items:
                order_item = order_item_map[item_data["order_item_id"]]
                requested_quantity = item_data["quantity"]
                previous_quantity = already_returned.get(order_item.pk, 0)

                if previous_quantity + requested_quantity > order_item.quantity:
                    return Response(
                        {
                            "detail": (
                                f"تعداد قابل مرجوعی محصول "
                                f"{order_item.product.name} کافی نیست. "
                                f"تعداد خرید: {order_item.quantity}، "
                                f"قبلاً درخواست‌شده/پذیرفته‌شده: "
                                f"{previous_quantity}"
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            return_request = ReturnRequest.objects.create(
                order=order,
                reason=data["reason"],
                customer_note=data.get("customer_note", ""),
            )

            ReturnRequestItem.objects.bulk_create([
                ReturnRequestItem(
                    return_request=return_request,
                    order_item=order_item_map[item_data["order_item_id"]],
                    requested_quantity=item_data["quantity"],
                )
                for item_data in requested_items
            ])

        return_request = (
            ReturnRequest.objects
            .prefetch_related("items__order_item__product")
            .get(pk=return_request.pk)
        )

        return Response(
            ReturnRequestReadSerializer(return_request).data,
            status=status.HTTP_201_CREATED,
        )


class ReturnRequestReviewView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, return_id):
        if not (
            request.user.is_superuser
            or getattr(request.user, "role", None) == "operator"
        ):
            return Response(
                {"detail": "شما مجوز بررسی درخواست مرجوعی را ندارید."},
                status=status.HTTP_403_FORBIDDEN,
            )

        action = request.data.get("action")
        note = str(request.data.get("note", "")).strip()

        if action not in ("approve", "reject"):
            return Response(
                {"detail": "action باید approve یا reject باشد."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(note) > 2000:
            return Response(
                {"detail": "توضیحات بیش از حد مجاز است."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            try:
                return_request = (
                    ReturnRequest.objects.select_for_update()
                    .select_related("order")
                    .get(pk=return_id)
                )
                Order.objects.select_for_update().get(pk=return_request.order_id)
            except (ReturnRequest.DoesNotExist, Order.DoesNotExist):
                return Response(
                    {"detail": "درخواست مرجوعی پیدا نشد."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if return_request.status != ReturnRequest.STATUS_PENDING:
                return Response(
                    {"detail": "این درخواست قبلاً بررسی شده است."},
                    status=status.HTTP_409_CONFLICT,
                )

            return_request.status = (
                ReturnRequest.STATUS_APPROVED
                if action == "approve"
                else ReturnRequest.STATUS_REJECTED
            )
            return_request.decision_note = note
            return_request.reviewed_by = request.user
            return_request.reviewed_at = timezone.now()
            return_request.save(update_fields=[
                "status", "decision_note", "reviewed_by", "reviewed_at",
                "updated_at",
            ])

        return Response({
            "id": return_request.pk,
            "status": return_request.status,
            "decision_note": return_request.decision_note,
        })


class ReturnRequestReceiveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, return_id):
        if not (
            request.user.is_superuser
            or getattr(request.user, "role", None) == "operator"
        ):
            return Response(
                {"detail": "شما مجوز ثبت دریافت کالای مرجوعی را ندارید."},
                status=status.HTTP_403_FORBIDDEN,
            )

        received_items = request.data.get("items")
        if not isinstance(received_items, list) or not received_items:
            return Response(
                {"detail": "لیست اقلام دریافتی الزامی است."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        quantities = {}
        try:
            for row in received_items:
                item_id = int(row["return_item_id"])
                quantity = int(row["accepted_quantity"])
                if item_id <= 0 or quantity < 0 or item_id in quantities:
                    raise ValueError
                quantities[item_id] = quantity
        except (KeyError, TypeError, ValueError):
            return Response(
                {"detail": "اطلاعات اقلام دریافتی معتبر نیست."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            try:
                return_request = (
                    ReturnRequest.objects.select_for_update()
                    .get(pk=return_id)
                )
                order = Order.objects.select_for_update().get(
                    pk=return_request.order_id
                )
            except (ReturnRequest.DoesNotExist, Order.DoesNotExist):
                return Response(
                    {"detail": "درخواست مرجوعی پیدا نشد."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if return_request.status != ReturnRequest.STATUS_APPROVED:
                return Response(
                    {"detail": "فقط درخواست تأییدشده قابل ثبت دریافت است."},
                    status=status.HTTP_409_CONFLICT,
                )

            items = list(
                ReturnRequestItem.objects.select_for_update()
                .filter(return_request=return_request)
                .select_related("order_item")
                .order_by("order_item__product_id", "id")
            )
            item_ids = {item.pk for item in items}
            if set(quantities) - item_ids:
                return Response(
                    {"detail": "شناسه قلمی خارج از این درخواست ارسال شده است."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            accepted_total = 0
            line_value = Decimal("0")
            product_quantities = {}

            for item in items:
                accepted = quantities.get(item.pk, 0)
                if accepted > item.requested_quantity:
                    return Response(
                        {"detail": "تعداد دریافتی نمی‌تواند از تعداد درخواستی بیشتر باشد."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                item.accepted_quantity = accepted
                item.restocked_at = timezone.now() if accepted > 0 else None
                accepted_total += accepted

                if accepted:
                    product_id = item.order_item.product_id
                    product_quantities[product_id] = (
                        product_quantities.get(product_id, 0) + accepted
                    )
                    ordered_quantity = item.order_item.quantity
                    if ordered_quantity <= 0:
                        return Response(
                            {"detail": "تعداد قلم سفارش نامعتبر است."},
                            status=status.HTTP_409_CONFLICT,
                        )
                    line_value += (
                        Decimal(item.order_item.discounted_price)
                        * Decimal(accepted)
                        / Decimal(ordered_quantity)
                    )

            if accepted_total <= 0:
                return Response(
                    {"detail": "حداقل یک قلم باید با تعداد مثبت پذیرفته شود."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                receipt = Receipt.objects.get(order=order)
                payment = (
                    Payment.objects.select_for_update()
                    .filter(order=order, status=Payment.STATUS_PAID)
                    .order_by("-created_at", "-id")
                    .first()
                )
            except Receipt.DoesNotExist:
                payment = None
                receipt = None

            if not receipt or not payment:
                return Response(
                    {"detail": "رسید یا پرداخت موفق سفارش پیدا نشد."},
                    status=status.HTTP_409_CONFLICT,
                )

            if receipt.total_price <= 0 or receipt.final_price <= 0:
                return Response(
                    {"detail": "مبلغ رسید برای محاسبه بازپرداخت معتبر نیست."},
                    status=status.HTTP_409_CONFLICT,
                )

            refund_amount = int(
                (
                    line_value * Decimal(receipt.final_price)
                    / Decimal(receipt.total_price)
                ).to_integral_value(rounding="ROUND_FLOOR")
            )

            reserved_refunds = Refund.objects.filter(
                payment=payment,
                status__in=[
                    Refund.STATUS_PENDING,
                    Refund.STATUS_PROCESSING,
                    Refund.STATUS_PAID,
                ],
            ).aggregate(total=Sum("amount_toman"))["total"] or 0

            remaining_amount = payment.amount_toman - reserved_refunds
            refund_amount = min(refund_amount, remaining_amount)

            if refund_amount <= 0:
                return Response(
                    {"detail": "مبلغ قابل بازپرداخت باقی نمانده است."},
                    status=status.HTTP_409_CONFLICT,
                )

            # Centralized inventory operation; this transaction also contains
            # the return-item and refund state changes below.
            from orders.services.inventory import restock_products
            try:
                restock_products(
                    product_quantities,
                    order_id=order.pk,
                    reference=f"return_request:{return_request.pk}",
                )
            except ValidationError as exc:
                return Response(
                    {"detail": str(exc.detail)},
                    status=status.HTTP_409_CONFLICT,
                )

            for item in items:
                item.save(update_fields=[
                    "accepted_quantity", "restocked_at", "updated_at",
                ])

            refund = Refund.objects.create(
                return_request=return_request,
                payment=payment,
                amount_toman=refund_amount,
                amount_rial=refund_amount * 10,
                method=Refund.METHOD_MANUAL,
                status=Refund.STATUS_PENDING,
                note="بازپرداخت بابت کالای مرجوعی؛ نیازمند واریز و تأیید اپراتور",
            )

            return_request.status = ReturnRequest.STATUS_RECEIVED
            return_request.received_by = request.user
            return_request.received_at = timezone.now()
            return_request.save(update_fields=[
                "status", "received_by", "received_at", "updated_at",
            ])
            from orders.services.outbox import record_outbox_event
            record_outbox_event(
                event_type="order.return_received",
                order=order,
                payload={
                    "return_request_id": return_request.pk,
                    "accepted_quantities": product_quantities,
                    "refund_id": refund.pk,
                },
            )

        return Response({
            "return_request_id": return_request.pk,
            "status": return_request.status,
            "refund": {
                "id": refund.pk,
                "amount_toman": refund.amount_toman,
                "amount_rial": refund.amount_rial,
                "method": refund.method,
                "status": refund.status,
            },
            "restocked_items": len(product_quantities),
        }, status=status.HTTP_201_CREATED)


class RefundStatusUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, refund_id):
        if not (
            request.user.is_superuser
            or getattr(request.user, "role", None) == "operator"
        ):
            return Response(
                {"detail": "شما مجوز ثبت وضعیت بازپرداخت را ندارید."},
                status=status.HTTP_403_FORBIDDEN,
            )

        new_status = request.data.get("status")
        reference = str(request.data.get("reference", "")).strip()
        note = str(request.data.get("note", "")).strip()

        if new_status not in (
            Refund.STATUS_PROCESSING,
            Refund.STATUS_PAID,
            Refund.STATUS_FAILED,
        ):
            return Response(
                {"detail": "وضعیت بازپرداخت معتبر نیست."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(reference) > 100 or len(note) > 2000:
            return Response(
                {"detail": "طول شماره پیگیری یا توضیحات بیش از حد مجاز است."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new_status == Refund.STATUS_PAID and not reference:
            return Response(
                {"detail": "برای تأیید واریز، شماره پیگیری الزامی است."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            try:
                refund = Refund.objects.select_for_update().get(pk=refund_id)
                payment = Payment.objects.select_for_update().get(
                    pk=refund.payment_id
                )
            except Refund.DoesNotExist:
                return Response(
                    {"detail": "بازپرداخت پیدا نشد."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            except Payment.DoesNotExist:
                return Response(
                    {"detail": "پرداخت اصلی پیدا نشد."},
                    status=status.HTTP_409_CONFLICT,
                )

            if refund.method != Refund.METHOD_MANUAL:
                return Response(
                    {"detail": "ثبت خودکار بازپرداخت زرین‌پال هنوز پشتیبانی نمی‌شود."},
                    status=status.HTTP_409_CONFLICT,
                )

            if payment.status != Payment.STATUS_PAID:
                return Response(
                    {"detail": "پرداخت اصلی سفارش موفق نیست."},
                    status=status.HTTP_409_CONFLICT,
                )

            if refund.status == Refund.STATUS_PAID:
                return Response(
                    {"detail": "بازپرداخت نهایی‌شده قابل تغییر نیست."},
                    status=status.HTTP_409_CONFLICT,
                )

            if (
                refund.status == Refund.STATUS_FAILED
                and new_status != Refund.STATUS_PROCESSING
            ):
                return Response(
                    {"detail": "پس از شکست، فقط شروع مجدد پردازش مجاز است."},
                    status=status.HTTP_409_CONFLICT,
                )

            refund.status = new_status
            refund.processed_by = request.user
            refund.processed_at = timezone.now()

            if note:
                refund.note = note

            if new_status in (Refund.STATUS_PAID, Refund.STATUS_FAILED):
                refund.reference = reference

            if new_status == Refund.STATUS_PAID:
                return_request = ReturnRequest.objects.select_for_update().get(
                    pk=refund.return_request_id
                )
                return_request.status = ReturnRequest.STATUS_COMPLETED
                return_request.save(update_fields=["status", "updated_at"])

            refund.save(update_fields=[
                "status",
                "reference",
                "note",
                "processed_by",
                "processed_at",
                "updated_at",
            ])

        return Response({
            "id": refund.pk,
            "status": refund.status,
            "amount_toman": refund.amount_toman,
            "amount_rial": refund.amount_rial,
            "reference": refund.reference,
            "processed_at": refund.processed_at,
        })
