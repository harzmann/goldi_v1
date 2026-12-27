"""Bounded raster decoding and metadata-free JPEG storage."""
import base64,io,warnings,threading
from PIL import Image,ImageOps,UnidentifiedImageError
from fastapi import HTTPException
Image.MAX_IMAGE_PIXELS=8_000_000
lock=threading.Lock()
def prepare_photo(encoded):
    try:
        raw=base64.b64decode(encoded,validate=True)
        if len(raw)>2_000_000:raise ValueError()
        with lock,warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as image:
                if image.format not in ('JPEG','PNG','WEBP') or getattr(image,'n_frames',1)!=1:raise ValueError()
                image=ImageOps.exif_transpose(image);image.thumbnail((1280,1280));rgb=Image.new('RGB',image.size,'white')
                rgb.paste(image,mask=image.getchannel('A') if 'A' in image.getbands() else None)
                output=io.BytesIO();rgb.save(output,format='JPEG',quality=82,optimize=True)
                if output.tell()>512_000:
                    rgb.thumbnail((900,900));output=io.BytesIO();rgb.save(output,format='JPEG',quality=70,optimize=True)
                if output.tell()>512_000:raise ValueError()
                return output.getvalue()
    except (ValueError,OSError,UnidentifiedImageError,Image.DecompressionBombWarning,Image.DecompressionBombError):
        raise HTTPException(422,'Bitte ein gültiges JPG-, PNG- oder WebP-Bild verwenden (max. 2 MB, 8 Megapixel).') from None
