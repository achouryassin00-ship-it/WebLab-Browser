"""Génération déterministe des images réelles logo.png et rs.jpg de l'exercice social.html."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


def ensure_demo_images(static_dir: Path | None = None) -> tuple[Path, Path]:
    target_dir = static_dir or (Path(__file__).resolve().parent / "static")
    target_dir.mkdir(parents=True, exist_ok=True)

    logo_path = target_dir / "logo.png"
    rs_path = target_dir / "rs.jpg"

    if not logo_path.exists():
        img = Image.new("RGBA", (240, 176), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)
        tiles = [
            ((18, 28, 108, 86), (37, 99, 235, 255), "fb"),
            ((118, 16, 214, 76), (14, 165, 233, 255), "tw"),
            ((32, 98, 122, 156), (236, 72, 153, 255), "fr"),
            ((130, 88, 224, 148), (30, 64, 175, 255), "digg"),
        ]
        for box, color, label in tiles:
            draw.rounded_rectangle(box, radius=14, fill=color, outline=(255, 255, 255, 230), width=3)
            cx = (box[0] + box[2]) // 2 - len(label) * 5
            cy = (box[1] + box[3]) // 2 - 7
            draw.text((cx, cy), label.upper(), fill=(255, 255, 255, 255))
        img.save(logo_path, format="PNG")

    if not rs_path.exists():
        img = Image.new("RGB", (760, 360), (248, 250, 252))
        draw = ImageDraw.Draw(img)
        # Fond subtil en grille
        for x in range(0, 760, 38):
            draw.line([(x, 0), (x, 360)], fill=(235, 240, 246), width=1)
        for y in range(0, 360, 38):
            draw.line([(0, y), (760, y)], fill=(235, 240, 246), width=1)

        cards = [
            ((50, 50, 200, 140), (220, 38, 38), "YouTube"),
            ((230, 45, 380, 135), (29, 78, 216), "Facebook"),
            ((410, 50, 550, 140), (2, 132, 199), "LinkedIn"),
            ((580, 55, 715, 145), (14, 165, 233), "Twitter"),
            ((75, 185, 225, 285), (234, 88, 12), "RSS / Blog"),
            ((255, 180, 415, 290), (16, 185, 129), "WebLab Cloud"),
            ((445, 185, 585, 285), (124, 58, 237), "Instagram"),
            ((605, 190, 720, 285), (3, 105, 161), "Skype"),
        ]
        for box, color, title in cards:
            # Ombre douce
            shadow = (box[0] + 4, box[1] + 5, box[2] + 4, box[3] + 5)
            draw.rounded_rectangle(shadow, radius=18, fill=(203, 213, 225))
            draw.rounded_rectangle(box, radius=18, fill=color)
            tx = (box[0] + box[2]) // 2 - len(title) * 3
            ty = (box[1] + box[3]) // 2 - 6
            draw.text((tx, ty), title, fill=(255, 255, 255))

        draw.rounded_rectangle((12, 12, 748, 348), radius=14, outline=(148, 163, 184), width=2)
        draw.text((255, 320), "Ecosysteme Web & Reseaux Sociaux — Exercice ISIMS", fill=(71, 85, 105))
        img.save(rs_path, format="JPEG", quality=92)

    return logo_path, rs_path
