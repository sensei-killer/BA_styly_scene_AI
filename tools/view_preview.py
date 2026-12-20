"""Small local derivatives of completed renders. No image bytes in the JSON reply."""

from pathlib import Path

from check_release import without_comments
from evidence import digest


def thumbnail(source, max_edge, budget):
    """Scale an independent copy of the display image without a second view transform."""
    import bpy

    source = Path(source)
    target = source.with_name(source.stem + ".preview.jpg")
    if target.exists():
        raise ValueError("Use a fresh preview path")
    image = bpy.data.images.load(str(source), check_existing=False)
    try:
        width, height = image.size
        image.file_format = "JPEG"
        edge = min(max_edge, max(width, height))
        while edge >= 32:
            scale = edge / max(width, height)
            size = [max(1, round(d * scale)) for d in (width, height)]
            if list(image.size) != size:
                image.scale(*size)
            for quality in (84, 65):
                image.save(filepath=str(target), quality=quality, save_copy=True)
                data = without_comments(target.read_bytes())
                if len(data) <= budget:
                    target.write_bytes(data)
                    return dict(path=str(target), size=size, bytes=len(data), sha256=digest(target))
            edge = edge * 3 // 4
        target.unlink(missing_ok=True)
        raise RuntimeError("Could not fit a thumbnail within the requested byte budget")
    finally:
        bpy.data.images.remove(image)


def previews(images, request):
    """Share a fixed total budget across the requested passes, including pairs."""
    if not images or not request.get("preview", True):
        return {}
    edge = request.get("preview_max_edge", 640)
    budget = request.get("preview_max_bytes", 96 * 1024) // len(images)
    return {key: thumbnail(path, edge, budget) for key, path in images.items()}
