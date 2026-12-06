"""Assemble the submission folder.

  python scripts/package_submission.py
Writes submission/:
  code.zip                  project code, patches, configs, docs and results (no raw data, no venv, no ONNX weights)
  dataset_stress_split.zip  dataset document, inventory, and per-variant stress manifests + associations + preview
                            (images are regenerated with eval/generate_stress.py from the public TUM sequence)
  report.pdf, presentation.pptx
"""
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "submission"
SKIP_DIRS = {"data", ".venv-win", "__pycache__", "submission", ".git", "models"}
SKIP_SUFFIX = {".onnx", ".pyc", ".zip"}


def code_files():
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT)
        if p.is_dir() or any(part in SKIP_DIRS for part in rel.parts) or p.suffix in SKIP_SUFFIX:
            continue
        yield p, rel


def main():
    OUT.mkdir(exist_ok=True)
    n = 0
    with zipfile.ZipFile(OUT / "code.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p, rel in code_files():
            z.write(p, Path("project") / rel)
            n += 1
    print(f"code.zip: {n} files, {(OUT / 'code.zip').stat().st_size / 1e6:.1f} MB")

    with zipfile.ZipFile(OUT / "dataset_stress_split.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(ROOT / "docs" / "dataset.md", "dataset.md")
        z.write(ROOT / "data" / "dataset_inventory.csv", "dataset_inventory.csv")
        z.write(ROOT / "eval" / "generate_stress.py", "generate_stress.py")
        for d in sorted((ROOT / "data" / "stress").iterdir()):
            if d.is_dir():
                for f in ("manifest.json", "associations.txt"):
                    if (d / f).exists():
                        z.write(d / f, f"stress/{d.name}/{f}")
            elif d.suffix == ".png":
                z.write(d, f"stress/{d.name}")
    print(f"dataset_stress_split.zip: {(OUT / 'dataset_stress_split.zip').stat().st_size / 1e6:.1f} MB")

    for src in (ROOT / "docs" / "report" / "report.pdf", ROOT / "docs" / "slides" / "presentation.pptx"):
        shutil.copy2(src, OUT / src.name)
    print("copied report.pdf, presentation.pptx ->", OUT)


if __name__ == "__main__":
    main()
