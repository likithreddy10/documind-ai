from io import BytesIO
import os
import pytest
import pymupdf
from PIL import Image, ImageDraw, ImageFont
from app.extraction import extract


@pytest.mark.skipif(os.getenv('RUN_OCR_TEST') != '1', reason='Runs the bundled OCR model')
def test_real_image_and_scanned_pdf(tmp_path):
    image = Image.new('RGB', (1100, 260), 'white')
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=42)
    draw.text((35, 35), 'Departure from Bengaluru', font=font, fill='black')
    draw.text((35, 110), 'Train departs at 08:30 AM', font=font, fill='black')
    image_path = tmp_path / 'ticket.png'
    image.save(image_path)
    assert 'Bengaluru' in extract(image_path, '.png')[0][1]
    pdf = pymupdf.open()
    page = pdf.new_page(width=550, height=130)
    buffer = BytesIO(); image.save(buffer, format='PNG')
    page.insert_image(page.rect, stream=buffer.getvalue())
    pdf_path = tmp_path / 'scanned.pdf'; pdf.save(pdf_path); pdf.close()
    assert 'Bengaluru' in extract(pdf_path, '.pdf')[0][1]
