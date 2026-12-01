"""Importadores de escaneos 3D → Room25D.

API pública: `import_file(filename, data)`. Cualquier problema con el contenido del archivo
se reporta como `ValueError` con un mensaje en español (el API lo convierte en 422).
"""

from pathlib import PurePath

from app.core.room25d import Room25D

MAX_BYTES = 200 * 1024 * 1024
MESH_EXTS = {".glb", ".gltf", ".obj", ".ply"}


def import_file(filename: str, data: bytes) -> Room25D:
    """Convierte un escaneo (GLB/glTF/OBJ/PLY, RoomPlan JSON) en un Room25D validado."""
    # Solo se usa el nombre para la extensión y el título: nunca se abre ni se escribe esa ruta.
    path = PurePath(filename.replace("\\", "/"))
    ext = path.suffix.lower()
    name = path.stem[:100] or "Salón importado"
    if not data:
        raise ValueError("El archivo está vacío")
    if len(data) > MAX_BYTES:
        raise ValueError(f"El archivo supera el límite de {MAX_BYTES // 2**20} MB")
    if ext in MESH_EXTS:
        from app.importers.mesh import import_mesh

        return import_mesh(name, ext[1:], data)
    if ext == ".json":
        from app.importers.roomplan import import_roomplan_json

        return import_roomplan_json(name, data)
    if ext == ".usdz":
        raise ValueError(
            "USDZ de RoomPlan no está soportado todavía: exporta el CapturedRoom como JSON "
            "(JSONEncoder sobre CapturedRoom) o el modelo como GLB/OBJ"
        )
    raise ValueError(
        f"Formato '{ext or 'sin extensión'}' no soportado. Usa .glb, .gltf, .obj, .ply o .json"
    )


__all__ = ["import_file"]
