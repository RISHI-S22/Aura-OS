import base64
import os
from typing import Any, Dict, List, Optional

class SetOfMarksAnnotator:
    """Renders numbered visual markers onto screenshots and encodes multimodal VLM payloads."""

    @staticmethod
    def annotate_image(
        image_path: str,
        marks: List[Dict[str, Any]],
        output_path: Optional[str] = None,
    ) -> Optional[str]:
        if not image_path or not os.path.exists(image_path):
            return None
        try:
            from PIL import Image, ImageDraw

            img = Image.open(image_path).convert("RGB")
            draw = ImageDraw.Draw(img)

            for item in marks:
                bbox = item.get("bbox")
                mark_id = item.get("mark_id")
                if not bbox or len(bbox) != 4 or mark_id is None:
                    continue
                x, y, w, h = [int(v) for v in bbox]
                draw.rectangle([x, y, x + w, y + h], outline=(0, 229, 255), width=2)
                badge_w = 24
                badge_h = 16
                draw.rectangle([x, max(0, y - badge_h), x + badge_w, y], fill=(0, 229, 255))
                draw.text((x + 3, max(0, y - badge_h + 2)), str(mark_id), fill=(0, 0, 0))

            target = output_path or f"{os.path.splitext(image_path)[0]}_som.png"
            img.save(target)
            return target
        except Exception:
            return None

    @staticmethod
    def encode_base64_png(image_path: Optional[str]) -> Optional[str]:
        if not image_path or not os.path.exists(image_path):
            return None
        try:
            with open(image_path, "rb") as f:
                return base64.b64encode(f.read()).decode("ascii")
        except Exception:
            return None
