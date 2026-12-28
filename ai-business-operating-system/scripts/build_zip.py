from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import hashlib

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "AI_Business_Operating_System.zip"
EXCLUDED_DIRS = {
    "node_modules",
    ".venv",
    "__pycache__",
    "dist",
    ".gradle",
    "build",
    "storage",
    ".git",
    ".pytest_cache"
}
EXCLUDED_FILES = {
    ".env",
    ".DS_Store",
    "AI_Business_Operating_System.zip"
}
REQUIRED = [
    "apps/api/app/main.py",
    "apps/api/pyproject.toml",
    "apps/web/src/main.tsx",
    "apps/web/package.json",
    "android/app/src/main/AndroidManifest.xml",
    "android/gradlew",
    "capacitor.config.ts",
    "docker-compose.yml",
    ".env.example",
    "README.md",
    "MANUS_BUILD_INSTRUCTIONS.md",
    "docs/INTEGRATIONS.md",
    "docs/API.md",
    "resources/icon.png",
    "resources/splash.png"
]


def included(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    if any(part in EXCLUDED_DIRS or part.endswith(".egg-info") for part in relative.parts):
        return False
    if path.name in EXCLUDED_FILES or path.suffix in {".pyc", ".db", ".log", ".tsbuildinfo"}:
        return False
    if path.name == ".env" or path.name.endswith(".env"):
        return False
    return path.is_file()


def main() -> None:
    files = sorted(path for path in ROOT.rglob("*") if included(path))
    for required in REQUIRED:
        if not (ROOT / required).is_file():
            raise SystemExit(f"Missing required file: {required}")
    if not list((ROOT / "apps/api/alembic/versions").glob("*.py")):
        raise SystemExit("Missing database migration")
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            archive.write(path, Path(ROOT.name) / path.relative_to(ROOT))
    with ZipFile(OUTPUT) as archive:
        bad = archive.testzip()
        if bad:
            raise SystemExit(f"ZIP integrity check failed: {bad}")
        names = set(archive.namelist())
        for required in REQUIRED:
            if f"{ROOT.name}/{required}" not in names:
                raise SystemExit(f"ZIP is missing {required}")
        if any(name.endswith("/.env") for name in names):
            raise SystemExit("ZIP contains a forbidden .env file")
    digest = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    print(f"Created {OUTPUT}")
    print(f"Files: {len(files)}")
    print(f"Size: {OUTPUT.stat().st_size} bytes")
    print(f"SHA256: {digest}")


if __name__ == "__main__":
    main()
