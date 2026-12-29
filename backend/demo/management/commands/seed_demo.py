import uuid
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from approval.services import approve
from catalog.images import prepare_image, prepare_proof
from catalog.models import Category, Product, ProductImage
from catalog.services import add_product
from delivery.models import Address, DeliveryRate
from demo import content
from orders.cart import add_to_cart
from orders.models import Cart, Commission, ShopOrder
from orders.problems import answer, report_problem
from orders.services import advance, confirm_received, place_order
from orders.summary import summarize
from payments.models import Payment
from payments.services import check_payment, start_payment
from payouts import services as payouts
from payouts.accounts import approve_account, submit_account
from sellers.models import Shop
from sellers.services import open_shop, submit_for_review

PHOTOS = Path(__file__).resolve().parents[2] / "photos"
Status = ShopOrder.Status


class Command(BaseCommand):
    help = "Jaza data ya kubuni ya maonyesho. Ni salama kuirudia kila server ikiwaka."

    def handle(self, **options):
        if not settings.DEMO_PASSWORD:
            raise CommandError("DEMO_PASSWORD inahitajika.")
        # Hash moja kwa wote: kila moja ni sekunde kadhaa kwenye CPU ndogo ya server ya bure.
        password = make_password(settings.DEMO_PASSWORD)
        people = {person[0]: self.person(*person, password) for person in content.PEOPLE}
        if not Shop.objects.exists():
            self.report("Najaza maduka, bidhaa na orders za mfano. Inachukua dakika chache.")
            self.fill(people)
        self.update_products(people["0700000002"])
        self.report("Nakagua picha.")
        restore_photos()
        self.report("Data ya maonyesho iko tayari.")

    def report(self, text):
        self.stdout.write(text)
        self.stdout.flush()  # ionekane kwenye logs za server hapohapo

    def person(self, phone, name, role, password):
        user = User.objects.filter(phone=f"+255{phone[1:]}").first()
        user = user or User.objects.create_user(phone, full_name=name, role=role)
        user.password = password
        user.phone_verified_at = user.phone_verified_at or timezone.now()
        user.save()
        return user

    @transaction.atomic
    def fill(self, people):
        staff, customer = people["0700000002"], people["0700000025"]
        call_command("load_categories")
        Commission(percent=content.COMMISSION_PERCENT).save()
        for region, (same, other) in content.DELIVERY.items():
            DeliveryRate.objects.create(region=region, same_region=same, other_region=other)

        for number, shop in enumerate(content.SHOPS):
            approve(new_shop(people, *shop, number), staff)
        new_shop(people, *content.WAITING_SHOP, len(content.SHOPS))
        self.update_products(staff)
        self.report("Bidhaa zimewekwa. Naandaa orders.")
        new_product(*content.WAITING_PRODUCT)

        Address.objects.create(customer=customer, **content.ADDRESS)
        for days, name in content.HISTORY:
            past_sale(customer, name, days)
        buy(customer, "Khanga doti moja", "Simu janja 128GB")
        done = buy(customer, "Earphone za Bluetooth").shop_orders.get()
        send(done)
        confirm_received(done, customer)
        pay(done.shop, staff, people["0700000001"])
        send(buy(customer, "T-shirt ya pamba").shop_orders.get())
        wrong = buy(customer, "Raba za kutembea").shop_orders.get()
        send(wrong)
        photo = prepare_proof(read_photo("sneakers"))
        report_problem(
            wrong, customer, problem="wrong_product", text=content.COMPLAINT, photos=[photo]
        )
        answer(wrong, wrong.shop.owner, text=content.SHOP_ANSWER)

    @transaction.atomic
    def update_products(self, staff):
        """Database ya maonyesho iliyopo nayo inafuata `content`."""
        for product in content.PRODUCTS:
            shop, _photos, _category, name, _description, _minimum, variants = product
            existing = Product.objects.filter(shop__name=shop, name=name).first()
            if not existing:
                approve(new_product(*product), staff)
                continue
            for variant, (size, color, price, _stock) in zip(
                existing.variants.order_by("pk"), variants, strict=False
            ):
                variant.size, variant.color, variant.price = size, color, price
                variant.save()
        retired = Product.objects.filter(name__in=content.RETIRED_PRODUCTS)
        ProductImage.objects.filter(product__in=retired).delete()
        retired.update(status=Product.Status.DRAFT)


def new_shop(people, phone, name, type, region, latitude, longitude, number):
    shop = open_shop(
        people[phone],
        name=name,
        type=type,
        region=region,
        latitude=latitude,
        longitude=longitude,
        show_exact_location=type == Shop.Type.RETAIL,
    )
    return submit_for_review(shop, national_id=f"{19900101000000000000 + number}")


def new_product(shop, photos, category, name, description, minimum, variants):
    return add_product(
        Shop.objects.get(name=shop),
        photos=[read_photo(photo) for photo in photos],
        category=Category.objects.get(name_en=category),
        name=name,
        description=description,
        min_order_quantity=minimum,
        variants=[
            {"size": size, "color": color, "price": price, "stock": stock}
            for size, color, price, stock in variants
        ],
    )


def read_photo(name):
    return ContentFile((PHOTOS / f"{name}.jpg").read_bytes(), name=f"{name}.jpg")


def buy(customer, *names):
    cart = Cart.objects.get_or_create(customer=customer)[0]
    for name in names:
        add_to_cart(cart, Product.objects.get(name=name).variants.first())
    total = summarize(cart, content.ADDRESS["region"]).total
    address = Address(customer=customer, **content.ADDRESS)
    order = place_order(customer, address, checkout_key=uuid.uuid4(), seen_total=total)
    payment = start_payment(order, customer.phone)
    Payment.objects.filter(pk=payment.pk).update(created_at=timezone.now() - timedelta(minutes=1))
    payment.refresh_from_db()
    check_payment(payment)
    return order


def past_sale(customer, name, days):
    """Saa inarudishwa nyuma, ili historia na daftari viwe na tarehe ya siku hiyo."""
    when = timezone.now() - timedelta(days=days)
    with patch("django.utils.timezone.now", return_value=when):
        part = buy(customer, name).shop_orders.get()
        send(part)
        confirm_received(part, customer)


def pay(shop, staff, admin):
    owner = shop.owner
    account = submit_account(
        shop, provider="mpesa", number=owner.phone, holder_name=owner.full_name
    )
    approve_account(account, admin)
    for payout in payouts.prepare_payouts(staff):
        payouts.approve(payout, admin)
        payouts.mark_sent(payout, staff, "MFANO-0001")


def send(part):
    seller = part.shop.owner
    advance(part, Status.ACCEPTED, seller)
    advance(part, Status.PACKED, seller)
    advance(
        part, Status.ON_THE_WAY, seller, carrier="Boda ya mfano", carrier_contact="0700 000 099"
    )


def restore_photos():
    """Disk ya server ya maonyesho inafutwa ikizima; picha za mfano zinarudishwa hapa."""
    for shop, photos, _category, name, *_rest in [*content.PRODUCTS, content.WAITING_PRODUCT]:
        product = Product.objects.filter(shop__name=shop, name=name).first()
        if not product:
            continue
        for image, photo in zip(product.images.all(), photos, strict=False):
            if image.image.storage.exists(image.image.name):
                continue
            fields = (image.image, image.medium, image.thumbnail)
            for field, version in zip(fields, prepare_image(read_photo(photo)), strict=True):
                field.storage.save(field.name, version)
