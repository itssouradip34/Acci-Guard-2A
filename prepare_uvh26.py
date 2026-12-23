"""Convert UVH-26 COCO labels to YOLO format. Works on a partial download.

Usage: python prepare_uvh26.py data/uvh26
"""
import json
import sys
from pathlib import Path


def convert(root: Path, split: str) -> tuple[list[str], int]:
    folder = root / f"UVH-26-{split}"
    ann_file = folder / f"UVH-26-MV-{split}.json"
    if not ann_file.exists():
        sys.exit(f"Missing {ann_file}. Check the download step.")
    coco = json.loads(ann_file.read_text(encoding="utf-8"))

    cats = sorted(coco["categories"], key=lambda c: c["id"])
    class_index = {c["id"]: i for i, c in enumerate(cats)}
    on_disk = {p.name: p for p in (folder / "images").rglob("*.png")}

    boxes: dict[int, list[dict]] = {}
    for ann in coco["annotations"]:
        boxes.setdefault(ann["image_id"], []).append(ann)

    written = 0
    for image in coco["images"]:
        path = on_disk.get(Path(image["file_name"]).name)
        if path is None:
            continue  # not downloaded
        width, height = image["width"], image["height"]
        lines = []
        for ann in boxes.get(image["id"], []):
            x, y, w, h = ann["bbox"]
            x1, y1 = max(x, 0), max(y, 0)
            x2, y2 = min(x + w, width), min(y + h, height)
            if x2 <= x1 or y2 <= y1:
                continue
            lines.append(
                f"{class_index[ann['category_id']]} "
                f"{(x1 + x2) / 2 / width:.6f} {(y1 + y2) / 2 / height:.6f} "
                f"{(x2 - x1) / width:.6f} {(y2 - y1) / height:.6f}"
            )
        rel = path.relative_to(folder / "images").with_suffix(".txt")
        label = folder / "labels" / rel
        label.parent.mkdir(parents=True, exist_ok=True)
        label.write_text("\n".join(lines), encoding="utf-8")
        written += 1
    return [c["name"] for c in cats], written


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Usage: python prepare_uvh26.py <dataset folder>")
    root = Path(sys.argv[1]).resolve()

    train_names, train_count = convert(root, "Train")
    val_names, val_count = convert(root, "Val")
    if train_names != val_names:
        sys.exit("Train and Val class lists differ. Stop and check the files.")
    if not train_count or not val_count:
        sys.exit("No images found for Train or Val. Check the download step.")

    yaml = [
        f"path: {json.dumps(root.as_posix())}",
        "train: UVH-26-Train/images",
        "val: UVH-26-Val/images",
        "names:",
    ]
    yaml += [f"  {i}: {json.dumps(n)}" for i, n in enumerate(train_names)]
    (root / "data.yaml").write_text("\n".join(yaml) + "\n", encoding="utf-8")
    print(f"Train images: {train_count}  Val images: {val_count}")
    print(f"Wrote {root / 'data.yaml'}")


if __name__ == "__main__":
    main()
