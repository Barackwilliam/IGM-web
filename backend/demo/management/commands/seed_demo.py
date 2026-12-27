import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from approval.services import approve
from catalog.images import prepare_image
from catalog.models import Category, Product
from catalog.services import add_product
from delivery.models import Address, DeliveryRate
from demo import content
from orders.cart import add_to_cart
from orders.models import Cart, Commission, ShopOrder
from orders.services import advance, confirm_received, place_order
from orders.summary import summarize
from payments.models import Payment
from payments.services import check_payment, start_payment
from sellers.models import Shop
from sellers.services import open_shop, submit_for_review

PHOTOS = Path(__file__).resolve().parents[2] / "photos"
Status = ShopOrder.Status


class Command(BaseCommand):
    help = "Jaza data ya kubuni ya maonyesho. Ni salama kuirudia kila server ikiwaka."

    def handle(self, **options):
        if not settings.DEMO_PASSWORD:
            raise CommandError("DEMO_PASSWORD inahitajika.")
        people = {phone: self.person(phone, name, role) for phone, name, role in content.PEOPLE}
        if not Shop.objects.exists():
            self.fill(people)
        restore_photos()
        self.stdout.write("Data ya maonyesho iko tayari.")

    def person(self, phone, name, role):
        user = User.objects.filter(phone=f"+255{phone[1:]}").first()
        user = user or User.objects.create_user(phone, full_name=name, role=role)
        user.set_password(settings.DEMO_PASSWORD)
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
        for product in content.PRODUCTS:
            approve(new_product(*product), staff)
        new_product(*content.WAITING_PRODUCT)

        Address.objects.create(customer=customer, **content.ADDRESS)
        buy(customer, "Khanga doti moja", "Simu janja 128GB")
        done = buy(customer, "Earphone za Bluetooth").shop_orders.get()
        send(done)
        confirm_received(done, customer)
        send(buy(customer, "T-shirt ya pamba").shop_orders.get())


def new_shop(people, phone, name, type, region, latitude, longitude, number):
    shop = open_shop(
        people[phone],
        name=name,
        type=type,
        region=region,
        latitude=latitude,
        longitude=longitude,
        show_exact_location=bool(latitude),
    )
    return submit_for_review(shop, national_id=f"{19900101000000000000 + number}")


def new_product(shop, photo, category, name, description, minimum, variants):
    with open(PHOTOS / f"{photo}.jpg", "rb") as file:
        return add_product(
            Shop.objects.get(name=shop),
            photos=[File(file)],
            category=Category.objects.get(name_en=category),
            name=name,
            description=description,
            min_order_quantity=minimum,
            variants=[
                {"size": size, "color": color, "price": price, "stock": stock}
                for size, color, price, stock in variants
            ],
        )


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


def send(part):
    seller = part.shop.owner
    advance(part, Status.ACCEPTED, seller)
    advance(part, Status.PACKED, seller)
    advance(
        part, Status.ON_THE_WAY, seller, carrier="Boda ya mfano", carrier_contact="0700 000 099"
    )


def restore_photos():
    """Disk ya server ya maonyesho inafutwa ikizima; picha za mfano zinarudishwa hapa."""
    for _shop, photo, _category, name, *_rest in [*content.PRODUCTS, content.WAITING_PRODUCT]:
        product = Product.objects.filter(name=name).first()
        image = product and product.images.first()
        if not image or image.image.storage.exists(image.image.name):
            continue
        with open(PHOTOS / f"{photo}.jpg", "rb") as file:
            versions = prepare_image(File(file))
        for field, version in zip(
            (image.image, image.medium, image.thumbnail), versions, strict=True
        ):
            field.storage.save(field.name, version)
