"""Picha kwenye Supabase Storage, kupitia S3 API yake."""

from botocore.config import Config

S3 = "storages.backends.s3.S3Storage"
ONE_YEAR = 60 * 60 * 24 * 365


def bucket_storages(*, endpoint, region, access_key, secret_key):
    """`products` ni bucket ya public; `private` haina URL ya wazi, view inakagua ruhusa."""
    endpoint = endpoint.rstrip("/")
    public_files = endpoint.removesuffix("/s3").removeprefix("https://") + "/object/public"
    options = {
        "endpoint_url": endpoint,
        "region_name": region,
        "access_key": access_key,
        "secret_key": secret_key,
        "client_config": Config(
            s3={"addressing_style": "path"},
            signature_version="s3v4",
            connect_timeout=5,
            read_timeout=20,
            # Checksum mpya za boto3 hazikubaliwi na kila S3 isiyo ya AWS.
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    }
    products = {
        **options,
        "bucket_name": "products",
        "custom_domain": f"{public_files}/products",
        # Jina la kila picha ni la kipekee, kwa hiyo browser inaweza kuihifadhi muda mrefu.
        "object_parameters": {"CacheControl": f"public, max-age={ONE_YEAR}, immutable"},
    }
    private = {**options, "bucket_name": "private"}
    return {
        "default": {"BACKEND": S3, "OPTIONS": products},
        "private": {"BACKEND": S3, "OPTIONS": private},
    }
