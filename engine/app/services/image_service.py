from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError


def encode_image(file, size=512):
    if not file:
        raise ValueError('Izaberite sliku.')
    raw = file.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise ValueError('Slika ne sme biti veća od 5 MB.')
    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format not in ('PNG', 'JPEG', 'WEBP') or image.width * image.height > 20_000_000:
                raise ValueError('Dozvoljene su PNG, JPEG i WebP slike do 20 megapiksela.')
            image = ImageOps.exif_transpose(image).convert('RGB')
            image.thumbnail((size, size))
            output = BytesIO()
            image.save(output, format='JPEG', quality=88)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError('Fajl nije ispravna slika.') from None

