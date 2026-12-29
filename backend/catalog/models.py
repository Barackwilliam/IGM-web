from functools import reduce
from operator import or_

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Case, Exists, OuterRef, Q, Subquery, When
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _

from approval.models import NeedsApproval
from sellers.models import Shop


class CategoryQuerySet(models.QuerySet):
    def leaves(self):
        """Zisizo na categories ndani yake; bidhaa zinawekwa kwenye hizi."""
        return self.filter(children=None).select_related("parent__parent")

    def groups_with_products(self):
        """Makundi ya juu yenye angalau bidhaa moja ambayo wateja wanaiona."""
        used = Product.objects.visible().values("category")
        return self.filter(
            Q(pk__in=used) | Q(children__in=used) | Q(children__children__in=used), parent=None
        ).distinct()


class Category(models.Model):
    name_en = models.CharField(_("name (English)"), max_length=60)
    name_sw = models.CharField(_("name (Swahili)"), max_length=60)
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name=_("parent category"),
    )

    objects = CategoryQuerySet.as_manager()

    class Meta:
        verbose_name = _("category")
        verbose_name_plural = _("categories")
        ordering = ["name_en"]
        constraints = [
            models.UniqueConstraint(fields=["parent", "name_en"], name="category_unique_in_parent"),
        ]

    def __str__(self):
        return f"{self.parent} > {self.name}" if self.parent else self.name

    @property
    def name(self):
        return self.name_sw if get_language() == "sw" else self.name_en

    def clean(self):
        ancestor = self.parent
        while ancestor:
            if ancestor == self:
                raise ValidationError({"parent": _("A category cannot be inside itself.")})
            ancestor = ancestor.parent


class ProductQuerySet(models.QuerySet):
    def visible(self):
        """Bidhaa ambazo wateja wanaruhusiwa kuziona."""
        return self.filter(
            status=Product.Status.APPROVED,
            shop__status=Shop.Status.APPROVED,
            shop__owner__is_active=True,
        )

    def in_category(self, category):
        return self.filter(
            Q(category=category)
            | Q(category__parent=category)
            | Q(category__parent__parent=category)
        )

    def search(self, text):
        """Kila neno lipatikane kwenye jina, duka au category (kwa lugha zote mbili)."""
        fields = ["name", "shop__name"]
        for category in ("category", "category__parent"):
            fields += [f"{category}__name_en", f"{category}__name_sw"]
        products = self
        for word in text.split():
            products = products.filter(
                reduce(or_, (Q(**{f"{field}__icontains": word}) for field in fields))
            )
        return products

    def best_match_first(self, text):
        """Jina linaloanza na alichoandika mteja kwanza, kisha lenye maneno hayo popote."""
        match = Case(
            When(name__istartswith=text, then=0),
            When(name__icontains=text, then=1),
            default=2,
        )
        return self.for_cards().order_by(match, "-id")

    def for_cards(self):
        """Kila kinachohitajika kuonyesha bidhaa kwenye orodha ya wateja."""
        variants = ProductVariant.objects.filter(product=OuterRef("pk"))
        # Subquery inahesabiwa kwa bidhaa za ukurasa huu tu, sio soko zima.
        return (
            self.annotate(
                lowest_price=Subquery(variants.order_by("price").values("price")[:1]),
                highest_price=Subquery(variants.order_by("-price").values("price")[:1]),
                in_stock=Exists(variants.filter(stock__gte=OuterRef("min_order_quantity"))),
            )
            .select_related("shop")
            .prefetch_related("images", "variants")
            .order_by("-id")
        )


class Product(NeedsApproval):
    shop = models.ForeignKey(
        Shop, on_delete=models.PROTECT, related_name="products", verbose_name=_("shop")
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products", verbose_name=_("category")
    )
    name = models.CharField(_("product name"), max_length=120)
    description = models.TextField(_("description"), max_length=5000)
    min_order_quantity = models.PositiveIntegerField(_("minimum order quantity"), default=1)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        verbose_name = _("product")
        verbose_name_plural = _("products")

    def __str__(self):
        return self.name

    def clean(self):
        if self.shop.type == Shop.Type.RETAIL and self.min_order_quantity != 1:
            raise ValidationError({"min_order_quantity": _("Retail shops sell from one item.")})
        if self.shop.type == Shop.Type.WHOLESALE and self.min_order_quantity < 2:
            raise ValidationError(
                {"min_order_quantity": _("Wholesale shops sell from two items or more.")}
            )


class ProductVariant(models.Model):
    """Kinachouzwa hasa. Bidhaa isiyo na size wala rangi ina variant moja tupu."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    size = models.CharField(_("size"), max_length=30, blank=True)
    color = models.CharField(_("colour"), max_length=30, blank=True)
    price = models.DecimalField(
        _("price (TSh)"), max_digits=12, decimal_places=2, validators=[MinValueValidator(1)]
    )
    stock = models.PositiveIntegerField(_("stock"))

    class Meta:
        verbose_name = _("option")
        verbose_name_plural = _("options")
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "size", "color"],
                name="variant_unique_in_product",
                violation_error_message=_("This size and colour already exists."),
            ),
            models.CheckConstraint(condition=Q(price__gt=0), name="variant_price_positive"),
        ]

    def __str__(self):
        return self.option_name or self.product.name

    @property
    def option_name(self):
        return " / ".join(filter(None, [self.size, self.color]))

    @property
    def in_stock(self):
        """Stock iliyo chini ya kiwango cha chini cha kuuza haiwezi kununuliwa."""
        return self.stock >= self.product.min_order_quantity


class ProductImage(models.Model):
    """Ya kwanza kwenye mpangilio ndiyo picha kuu ya bidhaa."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(_("photo"), upload_to="products/")
    medium = models.ImageField(_("medium photo"), upload_to="products/medium/")
    thumbnail = models.ImageField(_("small photo"), upload_to="products/thumbnails/")
    position = models.PositiveSmallIntegerField(_("position"))

    class Meta:
        verbose_name = _("photo")
        verbose_name_plural = _("photos")
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.product} #{self.position}"
