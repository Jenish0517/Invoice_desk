"""Regenerate the synthetic QA invoices. Scan generation requires Pillow."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).parent
BASE = [
    "Vendor: Northbridge Office Supply", "Invoice Number: NB-1042",
    "Invoice Date: 2026-11-13", "Due Date: 2026-12-13", "Currency: GBP", "",
    "Description                 Qty       Unit       Amount",
    "Recycled paper               3       12.00       36.00",
    "Lever arch files             4        6.00       24.00", "",
    "Subtotal: 60.00", "VAT: 12.00", "Invoice Total: 72.00",
]


def pdf(name, lines, note=""):
    entries = ["BT /F1 14 Tf 45 780 Td 27 TL"]
    for line in lines:
        entries.append(f"({line}) Tj T*")
    stream = ("\n".join(entries) + "\nET\n" + note).encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources "
        b"<< /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream",
    ]
    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, entry in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{index} 0 obj\n".encode() + entry + b"\nendobj\n"
    xref = len(data)
    data += b"xref\n0 6\n0000000000 65535 f \n"
    for offset in offsets[1:]:
        data += f"{offset:010d} 00000 n \n".encode()
    data += f"trailer\n<< /Root 1 0 R /Size 6 >>\nstartxref\n{xref}\n%%EOF\n".encode()
    (ROOT / name).write_bytes(data)


def scan(lines):
    image = Image.new("RGB", (1450, 1040), "#eae8df")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("DejaVuSansMono.ttf", 32)
    for index, line in enumerate(lines):
        draw.text((80, 85 + index * 61), line, font=font, fill="#414141")
    return image.rotate(2, resample=Image.Resampling.BICUBIC,
                        fillcolor="#d9d7ce").filter(ImageFilter.GaussianBlur(0.85))


pdf("01-clean.pdf", BASE)
pdf("02-mismatch.pdf", [line.replace("NB-1042", "NB-1043").replace("72.00", "73.00") for line in BASE])
pdf("03-ambiguous-date.pdf", [line.replace("NB-1042", "NB-1044").replace("2026-11-13", "04/05/2026")
                              for line in BASE])
pdf("04-resaved-duplicate.pdf", BASE, "% Re-saved copy with different bytes")
scan([line.replace("NB-1042", "NB-1045") for line in BASE]).save(ROOT / "05-skewed.jpg", quality=46)
scan([line.replace("NB-1042", "NB-1046") for line in BASE if not line.startswith("Due Date")]).save(
    ROOT / "06-scan-missing-date.pdf", resolution=120)
pdf("07-conflicting-total.pdf", [line.replace("NB-1042", "NB-1047") for line in BASE] + ["Amount Due: 92.00"])
