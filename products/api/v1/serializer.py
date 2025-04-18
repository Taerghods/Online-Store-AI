from rest_framework import serializers
from products.models import *
from django.utils import timezone


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.SerializerMethodField()
    subcategories = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'parent', 'is_sub_category',
                 'product_count', 'subcategories']

    def get_product_count(self, obj):
        return obj.get_product_count()

    def get_subcategories(self, obj):
        subcategories = obj.category_set.filter(is_deleted=False)
        return CategorySerializer(subcategories, many=True).data


class DiscountSerializer(serializers.ModelSerializer):
    expires_in = serializers.SerializerMethodField()
    product_name = serializers.CharField(source='product.name', read_only=True)
    discount = serializers.SerializerMethodField()

    class Meta:
        model = Discount
        fields = ['id', 'product_name', 'discount', 'expires_at', 'expires_in']

    def get_discount(self, obj):
        return f"{obj.discount}%" if obj.discount is not None else None

    def get_expires_in(self, obj):
        try:
            expires_at = obj.expires_at
            if not expires_at:
                return None

            now = timezone.now()
            delta = expires_at - now

            if delta.total_seconds() <= 0:
                return "منقضی شده"

            days = delta.days
            hours = delta.seconds // 3600

            if days > 0:
                return f"{days} روز مانده"
            elif hours > 0:
                return f"{hours} ساعت مانده"
            else:
                minutes = (delta.seconds % 3600) // 60
                return f"{minutes} دقیقه مانده"
        except Discount.DoesNotExist:
            return None


class ProductSerializer(serializers.ModelSerializer):
    images_1 = serializers.ImageField(write_only=True, required=False)
    images_2 = serializers.ImageField(write_only=True, required=False)
    images_3 = serializers.ImageField(write_only=True, required=False)
    images_4 = serializers.ImageField(write_only=True, required=False)
    images_5 = serializers.ImageField(write_only=True, required=False)
    product_images = serializers.SerializerMethodField()
    discount = serializers.SerializerMethodField()
    expires_in = serializers.SerializerMethodField()
    comments = serializers.IntegerField(source='comment_set.count', read_only=True)
    rating = serializers.IntegerField(source='comment_set.rating', read_only=True)
    product_comments = serializers.SerializerMethodField()
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all())

    class Meta:
        model = Product
        fields = ['id', 'name', 'brand', 'stock', 'stock_remaining', 'price', 'category', 'discount',
                  'expires_in', 'rating', 'comments', 'product_comments', 'product_images', 'images_1', 'images_2', 'images_3', 'images_4', 'images_5']

    def validate(self, data):
        images = [data.get(f'images{i}') for i in range(1, 6)]
        images = [img for img in images if img]  # حذف None‌ها
        if len(images) > 5:
            raise serializers.ValidationError("You can upload a maximum of 10 images per product.")
        return data

    def create(self, validated_data):
        # استخراج تصاویر از داده‌ها
        images = [validated_data.pop(f'images_{i}', None) for i in range(1, 6)]
        product = Product.objects.create(**validated_data)

        # ذخیره تصاویر در مدل Image
        for img in images:
            if img:
                Image.objects.create(product=product, product_image=img)
        return product

    def get_product_images(self, product, request=None):
        if not request:
            request = self.context.get('request')   #URL کامل سایت برای عکس
        images = Image.objects.filter(product=product)  # اطمینان از اینکه ارتباط با پست به درستی انجام می‌شود
        image_urls = []
        for image in images:
            image_urls.append(request.build_absolute_uri(image.product_image.url))
        return image_urls if image_urls else None

    def get_discount(self, obj):
        try:
            discount_value = obj.discount.discount
            return f"{discount_value}%" if discount_value is not None else None
        except Discount.DoesNotExist:
            return None

    def get_expires_in(self, obj):
        try:
            expires_at = obj.discount.expires_at
            if not expires_at:
                return None

            now = timezone.now()
            delta = expires_at - now

            if delta.total_seconds() <= 0:
                return "منقضی شده"

            days = delta.days
            hours = delta.seconds // 3600

            if days > 0:
                return f"{days} روز مانده"
            elif hours > 0:
                return f"{hours} ساعت مانده"
            else:
                minutes = (delta.seconds % 3600) // 60
                return f"{minutes} دقیقه مانده"
        except Discount.DoesNotExist:
            return None


    def get_product_comments(self, product):
        comments = []
        for comment in product.comment_set.all():
            comments.append({
                'product_id': comment.product.id,
                'username' : comment.user.username,
                'text': comment.text,
                'rating': comment.rating,
                'created_at': comment.created_at,
            })
        return comments


class ProductShowSerializer(serializers.ModelSerializer):
    images_1 = serializers.ImageField(write_only=True, required=False)
    images_2 = serializers.ImageField(write_only=True, required=False)
    images_3 = serializers.ImageField(write_only=True, required=False)
    images_4 = serializers.ImageField(write_only=True, required=False)
    images_5 = serializers.ImageField(write_only=True, required=False)
    product_images = serializers.SerializerMethodField()
    discount = serializers.SerializerMethodField()
    expires_in = serializers.SerializerMethodField()
    comments = serializers.IntegerField(source='comment_set.count', read_only=True)
    rating = serializers.IntegerField(source='comment_set.rating', read_only=True)
    product_comments = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ['name', 'brand', 'stock_remaining', 'price', 'discount',
                  'expires_in', 'rating', 'comments', 'product_comments', 'product_images', 'images_1', 'images_2', 'images_3', 'images_4', 'images_5']

    def validate(self, data):
        images = [data.get(f'images{i}') for i in range(1, 6)]
        images = [img for img in images if img]  # حذف None‌ها
        if len(images) > 5:
            raise serializers.ValidationError("You can upload a maximum of 10 images per product.")
        return data

    def create(self, validated_data):
        # استخراج تصاویر از داده‌ها
        images = [validated_data.pop(f'images_{i}', None) for i in range(1, 6)]
        product = Product.objects.create(**validated_data)

        # ذخیره تصاویر در مدل Image
        for img in images:
            if img:
                Image.objects.create(product=product, product_image=img)
        return product

    def get_product_images(self, product, request=None):
        if not request:
            request = self.context.get('request')   #URL کامل سایت برای عکس
        images = Image.objects.filter(product=product)  # اطمینان از اینکه ارتباط با پست به درستی انجام می‌شود
        image_urls = []
        for image in images:
            image_urls.append(request.build_absolute_uri(image.product_image.url))
        return image_urls if image_urls else None

    def get_discount(self, obj):
        try:
            discount_value = obj.discount.discount
            return f"{discount_value}%" if discount_value is not None else None
        except Discount.DoesNotExist:
            return None

    def get_expires_in(self, obj):
        try:
            expires_at = obj.discount.expires_at
            if not expires_at:
                return None

            now = timezone.now()
            delta = expires_at - now

            if delta.total_seconds() <= 0:
                return "منقضی شده"

            days = delta.days
            hours = delta.seconds // 3600

            if days > 0:
                return f"{days} روز مانده"
            elif hours > 0:
                return f"{hours} ساعت مانده"
            else:
                minutes = (delta.seconds % 3600) // 60
                return f"{minutes} دقیقه مانده"
        except Discount.DoesNotExist:
            return None


    def get_product_comments(self, product):
        comments = []
        for comment in product.comment_set.all():
            comments.append({
                'product_id': comment.product.id,
                'username' : comment.user.username,
                'text': comment.text,
                'rating': comment.rating,
                'created_at': comment.created_at,
            })
        return comments